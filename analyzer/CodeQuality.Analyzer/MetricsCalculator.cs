using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace CodeQuality.Analyzer;

/// <summary>
/// Вычисление метрик кода по синтаксическому дереву: строки, цикломатическая сложность,
/// вложенность, длина методов, метрики Холстеда, индекс сопровождаемости.
/// Формулы описаны в docs/analyzer.md.
/// </summary>
public static class MetricsCalculator
{
    public sealed record Result(
        LineStats Lines,
        int Types,
        int Methods,
        ComplexityStats Complexity,
        int MaxNesting,
        int MaxMethodLines,
        double AvgMethodLines,
        HalsteadStats Halstead,
        double MaintainabilityIndex,
        double MinMaintainabilityIndex,
        int EmptyCatches,
        int MaxMethodTokens,
        int MaxLineLength);

    public static Result Calculate(SyntaxTree tree)
    {
        var root = tree.GetCompilationUnitRoot();
        var (lines, codeLineSet) = CountLines(tree);

        var types = root.DescendantNodes().OfType<BaseTypeDeclarationSyntax>().Count()
                    + root.DescendantNodes().OfType<DelegateDeclarationSyntax>().Count();

        var members = GetMethodLikeMembers(root).ToList();
        var complexities = members.Select(CyclomaticComplexity).ToList();
        var methodLines = members.Select(m => LineSpan(tree, m)).ToList();

        // Длина метода в токенах не зависит от форматирования: сжатый в одну строку код её не обманет.
        var methodTokens = members.Select(m => m.DescendantTokens().Count()).ToList();
        var maxNesting = members.Count == 0 ? 0 : members.Max(MaxNestingDepth);

        // Код верхнего уровня (top-level statements) тоже считаем «методом».
        var globals = root.Members.OfType<GlobalStatementSyntax>().ToList();
        if (globals.Count > 0)
        {
            complexities.Add(1 + globals.Sum(g => DecisionPoints(g)));
            methodLines.Add(globals.Sum(g => LineSpan(tree, g)));
            methodTokens.Add(globals.Sum(g => g.DescendantTokens().Count()));
            maxNesting = Math.Max(maxNesting, globals.Max(MaxNestingDepth));
        }

        var complexity = complexities.Count == 0
            ? new ComplexityStats(0, 0, 0)
            : new ComplexityStats(complexities.Sum(), complexities.Max(), Math.Round(complexities.Average(), 2));

        var halstead = Halstead(root);

        // Индекс сопровождаемости считается по каждому методу (как в Visual Studio), затем усредняется.
        // Расчёт по файлу целиком некорректен: индекс падает с ростом длины файла.
        var memberMi = members
            .Select((m, i) => MaintainabilityIndex(Halstead(m).Volume, complexities[i], CodeLinesIn(tree, m, codeLineSet)))
            .ToList();
        if (globals.Count > 0)
        {
            var volume = globals.Sum(g => Halstead(g).Volume);
            var loc = globals.Sum(g => CodeLinesIn(tree, g, codeLineSet));
            memberMi.Add(MaintainabilityIndex(volume, complexities[^1], loc));
        }

        var mi = memberMi.Count == 0 ? 100 : Math.Round(memberMi.Average(), 2);
        var minMi = memberMi.Count == 0 ? 100 : memberMi.Min();

        return new Result(
            lines,
            types,
            complexities.Count,
            complexity,
            maxNesting,
            methodLines.Count == 0 ? 0 : methodLines.Max(),
            methodLines.Count == 0 ? 0 : Math.Round(methodLines.Average(), 2),
            halstead,
            mi,
            minMi,
            root.DescendantNodes().OfType<CatchClauseSyntax>().Count(c => c.Block.Statements.Count == 0),
            methodTokens.Count == 0 ? 0 : methodTokens.Max(),
            tree.GetText().Lines.Count == 0 ? 0 : tree.GetText().Lines.Max(l => l.Span.Length));
    }

    private static int CodeLinesIn(SyntaxTree tree, SyntaxNode node, HashSet<int> codeLines)
    {
        var span = tree.GetLineSpan(node.Span);
        var count = 0;
        for (var l = span.StartLinePosition.Line; l <= span.EndLinePosition.Line; l++)
        {
            if (codeLines.Contains(l))
            {
                count++;
            }
        }

        return count;
    }

    /// <summary>Методы, конструкторы, деструкторы, операторы, аксессоры с телом и локальные функции.</summary>
    private static IEnumerable<SyntaxNode> GetMethodLikeMembers(SyntaxNode root) =>
        root.DescendantNodes().Where(n => n switch
        {
            BaseMethodDeclarationSyntax m => m.Body is not null || m.ExpressionBody is not null,
            AccessorDeclarationSyntax a => a.Body is not null || a.ExpressionBody is not null,
            PropertyDeclarationSyntax p => p.ExpressionBody is not null,
            LocalFunctionStatementSyntax => true,
            _ => false,
        });

    /// <summary>Цикломатическая сложность по Маккейбу: 1 + число точек ветвления.</summary>
    private static int CyclomaticComplexity(SyntaxNode member) => 1 + DecisionPoints(member);

    private static int DecisionPoints(SyntaxNode node)
    {
        var count = 0;
        foreach (var n in node.DescendantNodes(d => d == node || d is not LocalFunctionStatementSyntax))
        {
            count += n switch
            {
                IfStatementSyntax => 1,
                WhileStatementSyntax => 1,
                DoStatementSyntax => 1,
                ForStatementSyntax => 1,
                ForEachStatementSyntax => 1,
                CaseSwitchLabelSyntax => 1,
                CasePatternSwitchLabelSyntax => 1,
                SwitchExpressionArmSyntax arm when arm.Pattern is not DiscardPatternSyntax => 1,
                CatchClauseSyntax => 1,
                ConditionalExpressionSyntax => 1,
                BinaryExpressionSyntax b when b.IsKind(SyntaxKind.LogicalAndExpression)
                                           || b.IsKind(SyntaxKind.LogicalOrExpression)
                                           || b.IsKind(SyntaxKind.CoalesceExpression) => 1,
                AssignmentExpressionSyntax a when a.IsKind(SyntaxKind.CoalesceAssignmentExpression) => 1,
                _ => 0,
            };
        }

        return count;
    }

    /// <summary>Максимальная глубина вложенности управляющих конструкций (if/циклы/switch/try/using/lock).</summary>
    private static int MaxNestingDepth(SyntaxNode member)
    {
        static bool IsNesting(SyntaxNode n) => n is IfStatementSyntax or WhileStatementSyntax or DoStatementSyntax
            or ForStatementSyntax or ForEachStatementSyntax or SwitchStatementSyntax or TryStatementSyntax
            or UsingStatementSyntax or LockStatementSyntax;

        var max = 0;
        foreach (var n in member.DescendantNodes().Where(IsNesting))
        {
            // else if не увеличивает вложенность — считаем его продолжением цепочки.
            var depth = n.AncestorsAndSelf()
                .TakeWhile(a => a != member)
                .Count(a => IsNesting(a) && !(a is IfStatementSyntax && a.Parent is ElseClauseSyntax));
            max = Math.Max(max, depth);
        }

        return max;
    }

    private static int LineSpan(SyntaxTree tree, SyntaxNode node)
    {
        var span = tree.GetLineSpan(node.Span);
        return span.EndLinePosition.Line - span.StartLinePosition.Line + 1;
    }

    /// <summary>Строки: код — есть хотя бы один токен; комментарий — только комментарии; пустые — остальное.</summary>
    private static (LineStats Stats, HashSet<int> CodeLines) CountLines(SyntaxTree tree)
    {
        var text = tree.GetText();
        var total = text.Lines.Count;
        var root = tree.GetRoot();

        var codeLines = new HashSet<int>();
        foreach (var token in root.DescendantTokens())
        {
            if (token.IsKind(SyntaxKind.EndOfFileToken))
            {
                continue;
            }

            var span = tree.GetLineSpan(token.Span);
            for (var l = span.StartLinePosition.Line; l <= span.EndLinePosition.Line; l++)
            {
                codeLines.Add(l);
            }
        }

        var commentLines = new HashSet<int>();
        foreach (var trivia in root.DescendantTrivia(descendIntoTrivia: true))
        {
            if (trivia.IsKind(SyntaxKind.SingleLineCommentTrivia) || trivia.IsKind(SyntaxKind.MultiLineCommentTrivia)
                || trivia.IsKind(SyntaxKind.SingleLineDocumentationCommentTrivia)
                || trivia.IsKind(SyntaxKind.MultiLineDocumentationCommentTrivia))
            {
                var span = tree.GetLineSpan(trivia.FullSpan);
                for (var l = span.StartLinePosition.Line; l <= span.EndLinePosition.Line; l++)
                {
                    if (!codeLines.Contains(l))
                    {
                        commentLines.Add(l);
                    }
                }
            }
        }

        // Документирующий комментарий может «захватить» хвостовую пустую строку — её не считаем.
        commentLines.RemoveWhere(l => l >= total || string.IsNullOrWhiteSpace(text.Lines[l].ToString()));

        var code = codeLines.Count;
        var comment = commentLines.Count;
        return (new LineStats(total, code, comment, total - code - comment), codeLines);
    }

    /// <summary>Метрики Холстеда: операнды — идентификаторы и литералы, операторы — все прочие токены.</summary>
    private static HalsteadStats Halstead(SyntaxNode root)
    {
        var operators = new Dictionary<string, int>();
        var operands = new Dictionary<string, int>();

        foreach (var token in root.DescendantTokens())
        {
            if (token.IsKind(SyntaxKind.EndOfFileToken) || token.Span.IsEmpty)
            {
                continue;
            }

            var isOperand = token.Kind() is SyntaxKind.IdentifierToken or SyntaxKind.NumericLiteralToken
                or SyntaxKind.StringLiteralToken or SyntaxKind.CharacterLiteralToken
                or SyntaxKind.InterpolatedStringTextToken or SyntaxKind.TrueKeyword
                or SyntaxKind.FalseKeyword or SyntaxKind.NullKeyword;

            var dict = isOperand ? operands : operators;
            var key = token.Text;
            dict[key] = dict.GetValueOrDefault(key) + 1;
        }

        var n1 = operators.Count;
        var n2 = operands.Count;
        var length = operators.Values.Sum() + operands.Values.Sum();
        var vocabulary = n1 + n2;
        var volume = vocabulary > 1 ? length * Math.Log2(vocabulary) : 0;
        return new HalsteadStats(n1, n2, length, Math.Round(volume, 2));
    }

    /// <summary>
    /// Индекс сопровождаемости (вариант Visual Studio):
    /// MI = max(0, (171 − 5.2·ln V − 0.23·CC − 16.2·ln LOC) · 100 / 171).
    /// </summary>
    private static double MaintainabilityIndex(double volume, int cyclomatic, int codeLines)
    {
        if (codeLines == 0 || volume <= 0)
        {
            return 100;
        }

        var mi = (171 - 5.2 * Math.Log(volume) - 0.23 * cyclomatic - 16.2 * Math.Log(codeLines)) * 100 / 171;
        return Math.Round(Math.Clamp(mi, 0, 100), 2);
    }
}
