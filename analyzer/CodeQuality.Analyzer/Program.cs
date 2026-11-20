using System.Diagnostics;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using CodeQuality.Analyzer;
using Microsoft.CodeAnalysis.CSharp;

// cq-analyze — утилита для автоматической разметки C#-кода.
// Использование: cq-analyze <файл.cs | папка> [-o out.jsonl] [--no-stylecop]
// Для каждого .cs-файла выводит одну строку JSON с метриками и диагностиками (см. docs/analyzer.md).

Console.OutputEncoding = Encoding.UTF8;

if (args.Length == 0 || args.Contains("-h") || args.Contains("--help"))
{
    Console.Error.WriteLine("Использование: cq-analyze <файл.cs | папка> [-o out.jsonl] [--no-stylecop]");
    return args.Length == 0 ? 1 : 0;
}

var input = Path.GetFullPath(args[0]);
var outIndex = Array.IndexOf(args, "-o");
var outputPath = outIndex >= 0 && outIndex + 1 < args.Length ? args[outIndex + 1] : null;
var useStyleCop = !args.Contains("--no-stylecop");

string[] files;
string baseDir;
if (File.Exists(input))
{
    files = new[] { input };
    baseDir = Path.GetDirectoryName(input)!;
}
else if (Directory.Exists(input))
{
    files = Directory.EnumerateFiles(input, "*.cs", SearchOption.AllDirectories)
        .Where(f => !f.Contains($"{Path.DirectorySeparatorChar}obj{Path.DirectorySeparatorChar}")
                    && !f.Contains($"{Path.DirectorySeparatorChar}bin{Path.DirectorySeparatorChar}"))
        .Order(StringComparer.Ordinal)
        .ToArray();
    baseDir = input;
}
else
{
    Console.Error.WriteLine($"Путь не найден: {input}");
    return 1;
}

var jsonOptions = new JsonSerializerOptions
{
    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    DictionaryKeyPolicy = null,
    Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
};

var runner = new DiagnosticsRunner(useStyleCop);
var parseOptions = new CSharpParseOptions(LanguageVersion.Latest);

await using var writer = outputPath is null
    ? new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false))
    : new StreamWriter(outputPath, append: false, new UTF8Encoding(false));

var sw = Stopwatch.StartNew();
var failed = 0;
foreach (var file in files)
{
    var id = Path.GetRelativePath(baseDir, file).Replace('\\', '/');
    FileReport report;
    try
    {
        var source = await File.ReadAllTextAsync(file);
        var tree = CSharpSyntaxTree.ParseText(source, parseOptions, path: file);
        var syntaxErrors = tree.GetDiagnostics().Count(d => d.Severity == Microsoft.CodeAnalysis.DiagnosticSeverity.Error);
        var metrics = MetricsCalculator.Calculate(tree);
        var diag = await runner.RunAsync(tree, CancellationToken.None);

        report = new FileReport
        {
            Id = id,
            Lines = metrics.Lines,
            SyntaxErrors = syntaxErrors,
            Compiles = diag.Compiles,
            CompilerErrors = diag.Errors,
            CompilerWarnings = diag.Warnings,
            Types = metrics.Types,
            Methods = metrics.Methods,
            Complexity = metrics.Complexity,
            MaxNesting = metrics.MaxNesting,
            MaxMethodLines = metrics.MaxMethodLines,
            AvgMethodLines = metrics.AvgMethodLines,
            Halstead = metrics.Halstead,
            MaintainabilityIndex = metrics.MaintainabilityIndex,
            MinMaintainabilityIndex = metrics.MinMaintainabilityIndex,
            StyleWarnings = diag.StyleWarnings,
            Diagnostics = diag.ById,
        };
    }
    catch (Exception ex)
    {
        failed++;
        report = new FileReport
        {
            Id = id,
            Lines = new LineStats(0, 0, 0, 0),
            Complexity = new ComplexityStats(0, 0, 0),
            Halstead = new HalsteadStats(0, 0, 0, 0),
            Diagnostics = new SortedDictionary<string, int>(),
            Error = $"{ex.GetType().Name}: {ex.Message}",
        };
    }

    await writer.WriteLineAsync(JsonSerializer.Serialize(report, jsonOptions));
}

await writer.FlushAsync();
Console.Error.WriteLine(
    $"Проанализировано файлов: {files.Length} (ошибок: {failed}) за {sw.Elapsed.TotalSeconds:F1} c; правил StyleCop: {runner.AnalyzerCount}.");
return 0;
