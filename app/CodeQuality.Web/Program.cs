using System.Diagnostics;
using CodeQuality.Analyzer;
using CodeQuality.Web;

// Веб-приложение оценки C#-кода (глава 4).
//
// Поток обработки запроса POST /api/evaluate:
//   1) код анализируется утилитой на Roslyn (та же, что размечала набор данных): компилируемость, метрики,
//      нарушения правил StyleCop и NetAnalyzers;
//   2) код и отчёт анализатора отправляются в сервис предсказаний (app/inference/server.py), который
//      возвращает оценки дообученной языковой модели и оценки по формуле разметки;
//   3) клиенту возвращаются оценки, метрики и список нарушенных правил с названиями.
// Если сервис предсказаний недоступен, возвращается только результат анализа.
//
// POST /api/format — автоформатирование кода форматтером Roslyn (страница затем оценивает код заново,
// чтобы показать, как форматирование меняет оценки).

var builder = WebApplication.CreateBuilder(args);

// Загрузка анализаторов занимает около секунды — один экземпляр на всё приложение (он потокобезопасен).
builder.Services.AddSingleton(_ => new SourceAnalyzer(useStyleCop: true));
builder.Services.AddSingleton<CodeFormatter>();
builder.Services.AddHttpClient("inference", (sp, client) =>
{
    client.BaseAddress = new Uri(builder.Configuration["Inference:Url"] ?? "http://localhost:8000");
    client.Timeout = TimeSpan.FromSeconds(60);
});

var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

var maxChars = builder.Configuration.GetValue("Analysis:MaxChars", 50_000);
var analysisTimeout = TimeSpan.FromSeconds(builder.Configuration.GetValue("Analysis:TimeoutSeconds", 30));

app.MapPost("/api/evaluate", async (EvaluateRequest request, SourceAnalyzer analyzer, IHttpClientFactory http,
    ILogger<Program> log, CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(request.Code))
    {
        return Results.BadRequest(new { error = "Пустой код." });
    }

    if (request.Code.Length > maxChars)
    {
        return Results.BadRequest(new { error = $"Код длиннее {maxChars} символов." });
    }

    var sw = Stopwatch.StartNew();
    using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
    timeout.CancelAfter(analysisTimeout);
    FileReport report;
    try
    {
        report = await analyzer.AnalyzeAsync("input.cs", request.Code, timeout.Token);
    }
    catch (OperationCanceledException) when (!ct.IsCancellationRequested)
    {
        return Results.Problem("Анализ кода не уложился в отведённое время.", statusCode: 422);
    }

    var analysisMs = sw.Elapsed.TotalMilliseconds;

    InferenceResponse? scores = null;
    string? inferenceError = null;
    try
    {
        var response = await http.CreateClient("inference")
            .PostAsJsonAsync("/score", new { code = request.Code, report }, ct);
        response.EnsureSuccessStatusCode();
        scores = await response.Content.ReadFromJsonAsync<InferenceResponse>(ct);
    }
    catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
    {
        log.LogWarning(ex, "Сервис предсказаний недоступен");
        inferenceError = "Сервис предсказаний модели недоступен — показан только результат статического анализа.";
    }

    // Нарушенные правила: сначала самые частые; для CSxxxx названий нет — это диагностики компилятора.
    var diagnostics = report.Diagnostics
        .OrderByDescending(kv => kv.Value)
        .ThenBy(kv => kv.Key, StringComparer.Ordinal)
        .Select(kv => new DiagnosticInfo(
            kv.Key,
            kv.Value,
            analyzer.RuleTitles.TryGetValue(kv.Key, out var title) ? title
                : CompilerTitles.TryGetValue(kv.Key, out var cs) ? cs : "Диагностика компилятора C#",
            kv.Key[..2] switch { "SA" => "style", "CA" => "reliability", _ => "compiler" }))
        .ToList();

    return Results.Ok(new EvaluateResponse(
        report.Compiles,
        report.SyntaxErrors,
        report.CompilerErrors,
        new Metrics(report.Lines.Code, report.Methods, report.Complexity.Max, report.MaxNesting,
            report.MaxMethodTokens, report.MaxLineLength, Math.Round(report.MinMaintainabilityIndex, 1),
            report.StyleWarnings, report.QualityWarnings + report.CompilerWarnings, report.EmptyCatches),
        scores,
        diagnostics,
        Math.Round(analysisMs, 1),
        inferenceError ?? report.Error));
});

app.MapPost("/api/format", (EvaluateRequest request, CodeFormatter formatter, CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(request.Code) || request.Code.Length > maxChars)
    {
        return Results.BadRequest(new { error = "Пустой или слишком длинный код." });
    }

    // Переводы строк приводятся к LF — так их отдаёт и textarea в браузере.
    var source = request.Code.Replace("\r\n", "\n");
    var formatted = formatter.Format(source, ct);
    return Results.Ok(new { code = formatted, changed = formatted != source });
});

app.MapGet("/api/health", async (IHttpClientFactory http, CancellationToken ct) =>
{
    try
    {
        var inference = await http.CreateClient("inference").GetFromJsonAsync<Dictionary<string, object>>("/health", ct);
        return Results.Ok(new { status = "ok", inference });
    }
    catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
    {
        return Results.Ok(new { status = "degraded", inference = (object?)null });
    }
});

app.Run();

/// <summary>Названия частых предупреждений компилятора (у диагностик CSxxxx нет описаний в анализаторах).</summary>
internal partial class Program
{
    public static readonly Dictionary<string, string> CompilerTitles = new()
    {
        ["CS0108"] = "Member hides inherited member; missing new keyword",
        ["CS0162"] = "Unreachable code detected",
        ["CS0164"] = "Label is not referenced",
        ["CS0168"] = "Variable is declared but never used",
        ["CS0169"] = "Field is never used",
        ["CS0219"] = "Variable is assigned but its value is never used",
        ["CS0414"] = "Private field is assigned but its value is never used",
        ["CS0649"] = "Field is never assigned to",
        ["CS1998"] = "Async method lacks await operators",
    };
}

/// <summary>Запрос на оценку фрагмента кода.</summary>
public sealed record EvaluateRequest(string Code);

/// <summary>Оценки от сервиса предсказаний: модель и формула разметки (шкала 0–10, null — не определена).</summary>
public sealed record InferenceResponse(
    Dictionary<string, double?> Model,
    Dictionary<string, double?>? Formula,
    int Tokens,
    bool Truncated,
    double ElapsedMs);

public sealed record Metrics(
    int CodeLines,
    int Methods,
    int MaxComplexity,
    int MaxNesting,
    int MaxMethodTokens,
    int MaxLineLength,
    double MinMaintainabilityIndex,
    int StyleWarnings,
    int ReliabilityWarnings,
    int EmptyCatches);

public sealed record DiagnosticInfo(string Id, int Count, string Title, string Group);

public sealed record EvaluateResponse(
    bool Compiles,
    int SyntaxErrors,
    int CompilerErrors,
    Metrics Metrics,
    InferenceResponse? Scores,
    List<DiagnosticInfo> Diagnostics,
    double AnalysisMs,
    string? Warning);
