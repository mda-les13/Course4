using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Formatting;
using Microsoft.CodeAnalysis.Formatting;

namespace CodeQuality.Web;

/// <summary>
/// Автоформатирование C#-кода стандартным форматтером Roslyn (тем же, что в Visual Studio).
/// Меняет только пробелы, отступы и переносы строк — имена, порядок членов и логику не трогает.
/// </summary>
public sealed class CodeFormatter : IDisposable
{
    private readonly AdhocWorkspace workspace = new();
    private readonly Microsoft.CodeAnalysis.Options.OptionSet options;

    public CodeFormatter()
    {
#pragma warning disable CS0618 // OptionSet устарел, но это единственный публичный способ задать параметры без проекта
        options = workspace.Options
            // Разносить «однострочники» вида if (x) { a; b; } по строкам: без этого сжатый код почти не меняется.
            .WithChangedOption(CSharpFormattingOptions.WrappingKeepStatementsOnSingleLine, false)
            .WithChangedOption(CSharpFormattingOptions.WrappingPreserveSingleLine, false)
            .WithChangedOption(FormattingOptions.NewLine, LanguageNames.CSharp, "\n");
#pragma warning restore CS0618
    }

    public string Format(string source, CancellationToken ct = default)
    {
        var root = CSharpSyntaxTree.ParseText(source, new CSharpParseOptions(LanguageVersion.Latest), cancellationToken: ct)
            .GetRoot(ct);
#pragma warning disable CS0618
        return Formatter.Format(root, workspace, options, ct).ToFullString();
#pragma warning restore CS0618
    }

    public void Dispose() => workspace.Dispose();
}
