using CodeQuality.Analyzer;
using Microsoft.CodeAnalysis.CSharp;

namespace CodeQuality.Analyzer.Tests;

/// <summary>Проверка метрик на маленьких фрагментах с заранее посчитанными вручную значениями.</summary>
public class MetricsCalculatorTests
{
    private static MetricsCalculator.Result Calc(string code) =>
        MetricsCalculator.Calculate(CSharpSyntaxTree.ParseText(code));

    [Fact]
    public void LinearMethod_HasComplexityOne()
    {
        var r = Calc("class C { int F(int a) { var b = a + 1; return b; } }");

        Assert.Equal(1, r.Methods);
        Assert.Equal(1, r.Complexity.Max);
        Assert.Equal(0, r.MaxNesting);
    }

    [Fact]
    public void Complexity_CountsAllDecisionPoints()
    {
        // if (+1), && (+1), for (+1), ?: (+1), ?? (+1), case x2 (+2), catch (+1) => 1 + 8 = 9
        const string code = """
            class C
            {
                int F(int a, string? s)
                {
                    if (a > 0 && a < 10) { a++; }
                    for (var i = 0; i < a; i++) { a += i > 5 ? 1 : 2; }
                    var t = s ?? "x";
                    switch (a) { case 1: a = 0; break; case 2: a = 1; break; default: break; }
                    try { a /= a; } catch (System.DivideByZeroException) { a = -1; }
                    return a + t.Length;
                }
            }
            """;

        Assert.Equal(9, Calc(code).Complexity.Max);
    }

    [Fact]
    public void ElseIfChain_DoesNotIncreaseNesting()
    {
        const string code = """
            class C
            {
                int F(int a)
                {
                    if (a == 1) { return 1; }
                    else if (a == 2) { return 2; }
                    else if (a == 3) { return 3; }
                    return 0;
                }
            }
            """;

        var r = Calc(code);
        Assert.Equal(1, r.MaxNesting);
        Assert.Equal(4, r.Complexity.Max);
    }

    [Fact]
    public void NestedLoops_IncreaseNesting()
    {
        const string code = """
            class C
            {
                void F(int[][] m)
                {
                    foreach (var row in m)
                    {
                        for (var j = 0; j < row.Length; j++)
                        {
                            if (row[j] < 0) { row[j] = 0; }
                        }
                    }
                }
            }
            """;

        Assert.Equal(3, Calc(code).MaxNesting);
    }

    [Fact]
    public void Lines_SplitIntoCodeCommentBlank()
    {
        const string code = "// комментарий\n\nclass C\n{\n    /* ещё */\n    int x;\n}\n";

        var lines = Calc(code).Lines;
        Assert.Equal(4, lines.Code);
        Assert.Equal(2, lines.Comment);
        Assert.Equal(lines.Total, lines.Code + lines.Comment + lines.Blank);
    }

    [Fact]
    public void TopLevelStatements_CountAsOneMethod()
    {
        var r = Calc("var n = int.Parse(System.Console.ReadLine()!);\nif (n > 0) System.Console.WriteLine(n);\n");

        Assert.Equal(1, r.Methods);
        Assert.Equal(2, r.Complexity.Max);
    }

    [Fact]
    public void MethodTokens_DoNotDependOnFormatting()
    {
        const string spread = """
            class C
            {
                int F(int a)
                {
                    if (a > 0)
                    {
                        return a * 2;
                    }

                    return -a;
                }
            }
            """;
        const string minified = "class C { int F(int a) { if (a > 0) { return a * 2; } return -a; } }";

        var r1 = Calc(spread);
        var r2 = Calc(minified);

        Assert.Equal(r1.MaxMethodTokens, r2.MaxMethodTokens);
        Assert.True(r1.MaxMethodLines > r2.MaxMethodLines);
        Assert.Equal(minified.Length, r2.MaxLineLength);
    }

    [Fact]
    public void MaintainabilityIndex_IsPerMethod_NotPenalizedByFileLength()
    {
        // Десять одинаковых простых методов: индекс по методам не должен падать по сравнению с одним методом.
        const string method = "int M{0}(int a) {{ if (a > 0) {{ return a * 2; }} return -a; }}\n";
        var one = Calc("class C {\n" + string.Format(method, 0) + "}");
        var ten = Calc("class C {\n" + string.Concat(Enumerable.Range(0, 10).Select(i => string.Format(method, i))) + "}");

        Assert.Equal(one.MaintainabilityIndex, ten.MaintainabilityIndex, precision: 0);
        Assert.InRange(ten.MaintainabilityIndex, 0, 100);
    }
}
