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
        "SA1649", // имя файла совпадает с именем типа — в датасетах файлы называются произвольно (s123.cs)
        "SA1027"); // табуляция вместо пробелов — настройка редактора; считается построчно и раздувает счётчик (D-007)

    private static readonly Lazy<ImmutableArray<MetadataReference>> References = new(LoadFrameworkReferences);

    /// <summary>
    /// Правила NetAnalyzers, которые включаются при анализе. Выбор — docs/decisions.md (D-010):
    /// категории «Reliability» и «Usage» целиком (ошибки, а не стиль или производительность)
    /// и отдельные правила из других категорий, указывающие на вероятные ошибки.
    /// </summary>
    public static readonly ImmutableHashSet<string> EnabledQualityCategories = ImmutableHashSet.Create("Reliability", "Usage");

    public static readonly ImmutableHashSet<string> EnabledQualityRules = ImmutableHashSet.Create(
        "CA1806", // результат вызова игнорируется (например, s.Trim() без присваивания)
        "CA1031", // перехват общего Exception
        "CA1821"); // пустой финализатор

    /// <summary>
    /// Правила из включённых категорий, которые являются рекомендациями по проектированию библиотек
    /// или по стилю, а не признаками ошибок (D-010).
    /// </summary>
    public static readonly ImmutableHashSet<string> ExcludedQualityRules = ImmutableHashSet.Create(
        "CA2007", // ConfigureAwait — рекомендация для библиотек
        "CA2211", // открытые нестатические-константные поля — проектирование API (типично для олимпиадного кода)
        "CA2216", // финализатор у disposable-типов — проектирование
        "CA2225", // именованные альтернативы перегруженным операторам — проектирование API
        "CA2227", // свойства-коллекции только для чтения — проектирование API
        "CA2234", // System.Uri вместо строк — проектирование API
        "CA2235", // сериализация полей
        "CA2237", // сериализация типов
        "CA2249", // string.Contains вместо IndexOf — стиль
        "CA2251", // string.Equals вместо Compare — стиль
        "CA2263", // обобщённая перегрузка — стиль
        "CA2266"); // file-based programs — неприменимо к фрагментам

    private readonly ImmutableArray<DiagnosticAnalyzer> _analyzers;
    private readonly ImmutableDictionary<string, ReportDiagnostic> _specificOptions;
    private readonly NullableContextOptions _nullable;

    /// <param name="useStyleCop">Запускать правила StyleCop.</param>
    /// <param name="nullable">
    /// Включить nullable-контекст. По умолчанию выключен — как в C# без настроек проекта: иначе код,
    /// написанный до C# 8, получает массу предупреждений CS86xx, не связанных с качеством (D-008).
    /// </param>
    /// <param name="useQualityRules">Запускать выбранные правила NetAnalyzers (CAxxxx).</param>
    public DiagnosticsRunner(bool useStyleCop, bool nullable = false, bool useQualityRules = true)
    {
        var analyzers = ImmutableArray.CreateBuilder<DiagnosticAnalyzer>();
        if (useStyleCop)
        {
            analyzers.AddRange(LoadAnalyzers("StyleCop.Analyzers.dll"));
        }

        var specific = ImmutableDictionary.CreateBuilder<string, ReportDiagnostic>();
        if (useQualityRules)
        {
            // Правила NetAnalyzers по большей части выключены по умолчанию: включаем выбранные явно,
            // а анализаторы, у которых нет ни одного выбранного правила, не загружаем вовсе.
            foreach (var analyzer in LoadAnalyzers("Microsoft.CodeAnalysis.NetAnalyzers.dll", "Microsoft.CodeAnalysis.CSharp.NetAnalyzers.dll"))
            {
                if (!analyzer.SupportedDiagnostics.Any(IsEnabledQualityRule))
                {
                    continue;
                }

                analyzers.Add(analyzer);
                foreach (var d in analyzer.SupportedDiagnostics)
                {
                    specific[d.Id] = IsEnabledQualityRule(d) ? ReportDiagnostic.Warn : ReportDiagnostic.Suppress;
                }
            }

            QualityRuleCount = specific.Count(kv => kv.Value == ReportDiagnostic.Warn);
        }

        _analyzers = analyzers.ToImmutable();
        _specificOptions = specific.ToImmutable();
        RuleTitles = _analyzers
            .SelectMany(a => a.SupportedDiagnostics)
            .GroupBy(d => d.Id)
            .ToImmutableDictionary(g => g.Key, g => g.First().Title.ToString());
        _nullable = nullable ? NullableContextOptions.Enable : NullableContextOptions.Disable;
    }

    public int AnalyzerCount => _analyzers.Length;

    /// <summary>Названия правил загруженных анализаторов (SAxxxx, CAxxxx) — для пояснений в приложении.</summary>
    public ImmutableDictionary<string, string> RuleTitles { get; }

    /// <summary>Число включённых правил NetAnalyzers.</summary>
    public int QualityRuleCount { get; }

    private static bool IsEnabledQualityRule(DiagnosticDescriptor d) =>
        d.Id.StartsWith("CA", StringComparison.Ordinal)
        && !ExcludedQualityRules.Contains(d.Id)
        && (EnabledQualityCategories.Contains(d.Category) || EnabledQualityRules.Contains(d.Id));

    /// <summary>Все правила NetAnalyzers (для выбора и документации): id, категория, включено ли у нас, название.</summary>
    public static IEnumerable<(string Id, string Category, string Title, bool Enabled)> ListQualityRules() =>
        LoadAnalyzers("Microsoft.CodeAnalysis.NetAnalyzers.dll", "Microsoft.CodeAnalysis.CSharp.NetAnalyzers.dll")
            .SelectMany(a => a.SupportedDiagnostics)
            .Where(d => d.Id.StartsWith("CA", StringComparison.Ordinal))
            .GroupBy(d => d.Id)
            .Select(g => g.First())
            .OrderBy(d => d.Id, StringComparer.Ordinal)
            .Select(d => (d.Id, d.Category, d.Title.ToString(), IsEnabledQualityRule(d)));

    public sealed record Result(
        bool Compiles,
        int Errors,
        int Warnings,
        int StyleWarnings,
        int StyleRulesViolated,
        int QualityWarnings,
        SortedDictionary<string, int> StyleGroups,
        SortedDictionary<string, int> ById);

    /// <summary>
    /// Категория правила StyleCop по номеру: SA10xx — пробелы, SA11xx — читаемость, SA12xx — порядок,
    /// SA13xx — именование, SA14xx — сопровождаемость, SA15xx — разметка (скобки, пустые строки), SA16xx — документация.
    /// </summary>
    public static string StyleGroup(string id) => id.Length >= 4 ? id[..4] switch
    {
        "SA10" => "spacing",
        "SA11" => "readability",
        "SA12" => "ordering",
        "SA13" => "naming",
        "SA14" => "maintainability",
        "SA15" => "layout",
        "SA16" => "documentation",
        _ => "other",
    } : "other";

    public async Task<Result> RunAsync(SyntaxTree tree, CancellationToken ct)
    {
        var compilation = CSharpCompilation.Create(
            "Snippet",
            new[] { tree },
            References.Value,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, nullableContextOptions: _nullable)
                .WithSpecificDiagnosticOptions(_specificOptions));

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
        var styleIds = byId.Where(kv => kv.Key.StartsWith("SA", StringComparison.Ordinal)).ToList();
        var groups = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var (id, count) in styleIds)
        {
            var g = StyleGroup(id);
            groups[g] = groups.GetValueOrDefault(g) + count;
        }

        var quality = relevant.Count(d => d.Id.StartsWith("CA", StringComparison.Ordinal));

        return new Result(errors == 0, errors, warnings, styleIds.Sum(kv => kv.Value), styleIds.Count, quality, groups, byId);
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

    /// <summary>Загружает все C#-анализаторы из указанных сборок в папке analyzers/ рядом с утилитой.</summary>
    private static ImmutableArray<DiagnosticAnalyzer> LoadAnalyzers(params string[] fileNames)
    {
        var result = ImmutableArray.CreateBuilder<DiagnosticAnalyzer>();
        foreach (var fileName in fileNames)
        {
            var path = Path.Combine(AppContext.BaseDirectory, "analyzers", fileName);
            if (!File.Exists(path))
            {
                throw new FileNotFoundException($"Не найдена сборка {fileName} рядом с утилитой.", path);
            }

            var assembly = Assembly.LoadFrom(path);
            Type[] types;
            try
            {
                types = assembly.GetTypes();
            }
            catch (ReflectionTypeLoadException ex)
            {
                // В сборках NetAnalyzers есть и исправления кода (code fixes), которым нужна библиотека
                // Microsoft.CodeAnalysis.Workspaces. Анализаторам она не нужна — берём загрузившиеся типы.
                types = ex.Types.Where(t => t is not null).ToArray()!;
            }

            result.AddRange(types
                .Where(t => !t.IsAbstract && typeof(DiagnosticAnalyzer).IsAssignableFrom(t)
                            && t.GetCustomAttribute<DiagnosticAnalyzerAttribute>()?.Languages.Contains(LanguageNames.CSharp) == true)
                .Select(t => (DiagnosticAnalyzer)Activator.CreateInstance(t)!));
        }

        return result.ToImmutable();
    }
}
