using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace CodeQuality.Analyzer;

/// <summary>
/// Анализ одного исходного текста: метрики + диагностики. Потокобезопасен — один экземпляр
/// используется параллельно для многих файлов. Переиспользуется в приложении (глава 4).
/// </summary>
public sealed class SourceAnalyzer
{
    private static readonly CSharpParseOptions ParseOptions = new(LanguageVersion.Latest);

    private readonly DiagnosticsRunner runner;

    public SourceAnalyzer(bool useStyleCop, bool nullable = false, bool useQualityRules = true)
    {
        runner = new DiagnosticsRunner(useStyleCop, nullable, useQualityRules);
    }

    /// <summary>Число загруженных анализаторов (StyleCop + NetAnalyzers).</summary>
    public int AnalyzerCount => runner.AnalyzerCount;

    /// <summary>Число включённых правил NetAnalyzers.</summary>
    public int QualityRuleCount => runner.QualityRuleCount;

    /// <summary>Названия правил StyleCop и NetAnalyzers по идентификатору.</summary>
    public IReadOnlyDictionary<string, string> RuleTitles => runner.RuleTitles;

    public async Task<FileReport> AnalyzeAsync(string id, string source, CancellationToken ct = default)
    {
        try
        {
            var tree = CSharpSyntaxTree.ParseText(source, ParseOptions, cancellationToken: ct);
            var syntaxErrors = tree.GetDiagnostics(ct).Count(d => d.Severity == DiagnosticSeverity.Error);
            var metrics = MetricsCalculator.Calculate(tree);
            var diag = await runner.RunAsync(tree, ct);

            return new FileReport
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
                MaxMethodTokens = metrics.MaxMethodTokens,
                MaxLineLength = metrics.MaxLineLength,
                AvgMethodLines = metrics.AvgMethodLines,
                Halstead = metrics.Halstead,
                MaintainabilityIndex = metrics.MaintainabilityIndex,
                MinMaintainabilityIndex = metrics.MinMaintainabilityIndex,
                StyleWarnings = diag.StyleWarnings,
                StyleRulesViolated = diag.StyleRulesViolated,
                QualityWarnings = diag.QualityWarnings,
                StyleGroups = diag.StyleGroups,
                EmptyCatches = metrics.EmptyCatches,
                Diagnostics = diag.ById,
            };
        }
        catch (Exception ex)
        {
            // Любая ошибка, включая таймаут (отмену токена), — запись об ошибке для этого файла,
            // а не исключение: один «тяжёлый» файл не должен прерывать разметку всего датасета.
            return Failed(id, ex is OperationCanceledException ? "Timeout" : $"{ex.GetType().Name}: {ex.Message}");
        }
    }

    public static FileReport Failed(string id, string error) => new()
    {
        Id = id,
        Lines = new LineStats(0, 0, 0, 0),
        Complexity = new ComplexityStats(0, 0, 0),
        Halstead = new HalsteadStats(0, 0, 0, 0),
        Diagnostics = new SortedDictionary<string, int>(),
        Error = error,
    };
}
