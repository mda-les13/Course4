using System.Collections.Immutable;
using System.Reflection;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Diagnostics;

namespace CodeQuality.Analyzer;

/// <summary>
/// Компилирует файл как отдельную библиотеку (со ссылками на сборки .NET) и запускает
/// диагностики компилятора и правила StyleCop.
/// </summary>
public sealed class DiagnosticsRunner
{
    /// <summary>
    /// Правила StyleCop, которые не несут информации о качестве отдельного файла или
    /// срабатывают практически на любом коде. Обоснование — docs/decisions.md (D-005).
    /// </summary>
    public static readonly ImmutableHashSet<string> IgnoredStyleRules = ImmutableHashSet.Create(
        "SA0001", // анализ XML-комментариев отключён (настройка проекта, а не кода)
        "SA1101", // обязательный префикс this. — спорное правило, противоречит стилю Microsoft
        "SA1200", // using внутри namespace — дело вкуса
        "SA1309", // запрет префикса _ у полей — противоречит стилю Microsoft
        "SA1413", // завершающая запятая в многострочных инициализаторах
        "SA1633", // заголовок файла с копирайтом
        "SA1600", // документирование элементов — для фрагментов кода и олимпиадных решений неуместно
        "SA1601",
        "SA1602",
        "SA1652",
        "SA1649"); // имя файла совпадает с именем типа — в датасетах файлы называются произвольно (s123.cs)

    private static readonly Lazy<ImmutableArray<MetadataReference>> References = new(LoadFrameworkReferences);

    private readonly ImmutableArray<DiagnosticAnalyzer> _analyzers;

    public DiagnosticsRunner(bool useStyleCop)
    {
        _analyzers = useStyleCop ? LoadStyleCopAnalyzers() : ImmutableArray<DiagnosticAnalyzer>.Empty;
    }

    public int AnalyzerCount => _analyzers.Length;

    public sealed record Result(bool Compiles, int Errors, int Warnings, int StyleWarnings, SortedDictionary<string, int> ById);

    public async Task<Result> RunAsync(SyntaxTree tree, CancellationToken ct)
    {
        var compilation = CSharpCompilation.Create(
            "Snippet",
            new[] { tree },
            References.Value,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, nullableContextOptions: NullableContextOptions.Enable));

        var compilerDiagnostics = compilation.GetDiagnostics(ct);
        var all = compilerDiagnostics.AsEnumerable();

        if (!_analyzers.IsEmpty)
        {
            var withAnalyzers = compilation.WithAnalyzers(_analyzers, new CompilationWithAnalyzersOptions(
                AnalyzerOptions(), onAnalyzerException: null, concurrentAnalysis: false, logAnalyzerExecutionTime: false));
            var analyzerDiagnostics = await withAnalyzers.GetAnalyzerDiagnosticsAsync(ct);
            all = all.Concat(analyzerDiagnostics);
        }

        var relevant = all
            .Where(d => d.Severity != DiagnosticSeverity.Hidden && !IgnoredStyleRules.Contains(d.Id))
            .ToList();

        var byId = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var d in relevant)
        {
            byId[d.Id] = byId.GetValueOrDefault(d.Id) + 1;
        }

        var errors = relevant.Count(d => d.Severity == DiagnosticSeverity.Error && d.Id.StartsWith("CS", StringComparison.Ordinal));
        var warnings = relevant.Count(d => d.Severity == DiagnosticSeverity.Warning && d.Id.StartsWith("CS", StringComparison.Ordinal));
        var style = relevant.Count(d => d.Id.StartsWith("SA", StringComparison.Ordinal));

        return new Result(errors == 0, errors, warnings, style, byId);
    }

    private static AnalyzerOptions AnalyzerOptions() => new(ImmutableArray<AdditionalText>.Empty);

    /// <summary>Ссылки на все сборки текущей среды выполнения .NET (BCL), чтобы проверить компилируемость.</summary>
    private static ImmutableArray<MetadataReference> LoadFrameworkReferences()
    {
        var tpa = (string?)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") ?? string.Empty;
        return tpa.Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries)
            .Where(p => Path.GetFileName(p).StartsWith("System", StringComparison.Ordinal)
                        || Path.GetFileName(p).Equals("mscorlib.dll", StringComparison.OrdinalIgnoreCase)
                        || Path.GetFileName(p).Equals("netstandard.dll", StringComparison.OrdinalIgnoreCase))
            .Select(p => (MetadataReference)MetadataReference.CreateFromFile(p))
            .ToImmutableArray();
    }

    /// <summary>Загружает все анализаторы из StyleCop.Analyzers.dll, скопированной в analyzers/.</summary>
    private static ImmutableArray<DiagnosticAnalyzer> LoadStyleCopAnalyzers()
    {
        var path = Path.Combine(AppContext.BaseDirectory, "analyzers", "StyleCop.Analyzers.dll");
        if (!File.Exists(path))
        {
            throw new FileNotFoundException("Не найдена сборка StyleCop.Analyzers.dll рядом с утилитой.", path);
        }

        var assembly = Assembly.LoadFrom(path);
        return assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(DiagnosticAnalyzer).IsAssignableFrom(t)
                        && t.GetCustomAttribute<DiagnosticAnalyzerAttribute>()?.Languages.Contains(LanguageNames.CSharp) == true)
            .Select(t => (DiagnosticAnalyzer)Activator.CreateInstance(t)!)
            .ToImmutableArray();
    }
}
