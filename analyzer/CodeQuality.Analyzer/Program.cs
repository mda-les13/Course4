using System.Diagnostics;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using CodeQuality.Analyzer;

// cq-analyze — утилита для автоматической разметки C#-кода (см. docs/analyzer.md).
//
//   cq-analyze <файл.cs | папка>  [опции]   — анализ файлов .cs
//   cq-analyze --jsonl <in.jsonl> [опции]   — анализ кода из JSONL, строки вида {"id": "...", "code": "..."}
//
// Опции: -o out.jsonl, --no-stylecop, --no-quality (без правил NetAnalyzers), --nullable (включить nullable-контекст),
//        --threads N (по умолчанию — число ядер),
//        --max-chars N (длиннее — пропуск, по умолчанию 50000), --timeout S (на файл, по умолчанию 60).
// Порядок строк в выводе совпадает с порядком входных данных.

Console.OutputEncoding = Encoding.UTF8;
const string Usage = "Использование: cq-analyze <файл.cs | папка> | --jsonl <in.jsonl> "
                     + "[-o out.jsonl] [--no-stylecop] [--no-quality] [--nullable] [--threads N] [--max-chars N] [--timeout S] | --list-rules";

if (args.Contains("--list-rules"))
{
    // Справка по правилам NetAnalyzers: id, категория, включено ли у нас, название.
    foreach (var (id, category, title, enabled) in DiagnosticsRunner.ListQualityRules())
    {
        Console.WriteLine($"{id}\t{category}\t{(enabled ? "on" : "off")}\t{title}");
    }

    return 0;
}

if (args.Length == 0 || args.Contains("-h") || args.Contains("--help"))
{
    Console.Error.WriteLine(Usage);
    return args.Length == 0 ? 1 : 0;
}

string? Option(string name) => Array.IndexOf(args, name) is var i and >= 0 && i + 1 < args.Length ? args[i + 1] : null;

var outputPath = Option("-o");
var jsonlInput = Option("--jsonl");
var threads = int.TryParse(Option("--threads"), out var t) ? t : Environment.ProcessorCount;
var maxChars = int.TryParse(Option("--max-chars"), out var mc) ? mc : 50_000;
var timeout = TimeSpan.FromSeconds(int.TryParse(Option("--timeout"), out var ts) ? ts : 60);

var readOptions = new JsonSerializerOptions { PropertyNameCaseInsensitive = true };
var writeOptions = new JsonSerializerOptions
{
    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    DictionaryKeyPolicy = null,
    Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
};

// Источник входных данных: последовательность (id, функция чтения кода).
IEnumerable<(string Id, Func<Task<string>> Read)> inputs;
if (jsonlInput is not null)
{
    if (!File.Exists(jsonlInput))
    {
        Console.Error.WriteLine($"Файл не найден: {jsonlInput}");
        return 1;
    }

    inputs = File.ReadLines(jsonlInput)
        .Where(l => !string.IsNullOrWhiteSpace(l))
        .Select((line, n) =>
        {
            var item = JsonSerializer.Deserialize<InputItem>(line, readOptions)
                       ?? throw new InvalidDataException($"Пустая строка JSON №{n + 1}");
            var code = item.Code ?? string.Empty;
            return (item.Id ?? $"line-{n + 1}", (Func<Task<string>>)(() => Task.FromResult(code)));
        });
}
else
{
    var input = Path.GetFullPath(args[0]);
    string[] files;
    string baseDir;
    if (File.Exists(input))
    {
        files = new[] { input };
        baseDir = Path.GetDirectoryName(input)!;
    }
    else if (Directory.Exists(input))
    {
        var sep = Path.DirectorySeparatorChar;
        files = Directory.EnumerateFiles(input, "*.cs", SearchOption.AllDirectories)
            .Where(f => !f.Contains($"{sep}obj{sep}") && !f.Contains($"{sep}bin{sep}"))
            .Order(StringComparer.Ordinal)
            .ToArray();
        baseDir = input;
    }
    else
    {
        Console.Error.WriteLine($"Путь не найден: {input}");
        return 1;
    }

    inputs = files.Select(f => (Path.GetRelativePath(baseDir, f).Replace('\\', '/'), (Func<Task<string>>)(() => File.ReadAllTextAsync(f))));
}

var analyzer = new SourceAnalyzer(
    useStyleCop: !args.Contains("--no-stylecop"),
    nullable: args.Contains("--nullable"),
    useQualityRules: !args.Contains("--no-quality"));

await using var writer = outputPath is null
    ? new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false))
    : new StreamWriter(outputPath, append: false, new UTF8Encoding(false));

var sw = Stopwatch.StartNew();
int total = 0, failed = 0;
const int BatchSize = 512;

// Пакетами: внутри пакета — параллельно, вывод — в исходном порядке.
foreach (var batch in inputs.Chunk(BatchSize))
{
    var reports = new FileReport[batch.Length];
    await Parallel.ForEachAsync(
        Enumerable.Range(0, batch.Length),
        new ParallelOptions { MaxDegreeOfParallelism = threads },
        async (i, _) =>
        {
            var (id, read) = batch[i];
            var source = await read();
            if (source.Length > maxChars)
            {
                reports[i] = SourceAnalyzer.Failed(id, $"TooLarge: {source.Length} символов");
                return;
            }

            using var cts = new CancellationTokenSource(timeout);
            reports[i] = await analyzer.AnalyzeAsync(id, source, cts.Token);
        });

    foreach (var r in reports)
    {
        if (r.Error is not null)
        {
            failed++;
        }

        await writer.WriteLineAsync(JsonSerializer.Serialize(r, writeOptions));
    }

    total += batch.Length;
    if (total % (BatchSize * 10) == 0)
    {
        Console.Error.WriteLine($"... {total} файлов, {sw.Elapsed.TotalSeconds:F0} c");
    }
}

await writer.FlushAsync();
Console.Error.WriteLine(
    $"Проанализировано: {total} (ошибок: {failed}) за {sw.Elapsed.TotalSeconds:F1} c; "
    + $"потоков: {threads}; анализаторов: {analyzer.AnalyzerCount}; правил NetAnalyzers: {analyzer.QualityRuleCount}.");
return 0;

/// <summary>Строка входного JSONL.</summary>
internal sealed record InputItem(string? Id, string? Code);
