using CodeQuality.Analyzer;

namespace CodeQuality.Analyzer.Tests;

/// <summary>Сквозная проверка анализа: компилируемость, диагностики, обработка ошибок.</summary>
public class SourceAnalyzerTests
{
    // StyleCop загружается долго — один экземпляр на все тесты класса.
    private static readonly SourceAnalyzer Analyzer = new(useStyleCop: true);

    [Fact]
    public async Task ValidCode_Compiles()
    {
        var r = await Analyzer.AnalyzeAsync("ok", "public static class C { public static int Twice(int x) => x * 2; }");

        Assert.Null(r.Error);
        Assert.True(r.Compiles);
        Assert.Equal(0, r.CompilerErrors);
    }

    [Fact]
    public async Task TypeError_DoesNotCompile()
    {
        var r = await Analyzer.AnalyzeAsync("bad", "class C { void F() { int y = \"text\"; } }");

        Assert.False(r.Compiles);
        Assert.True(r.Diagnostics.ContainsKey("CS0029"));
    }

    [Fact]
    public async Task UnusedVariable_IsCompilerWarning()
    {
        var r = await Analyzer.AnalyzeAsync("warn", "class C { void F() { int unused = 5; } }");

        Assert.True(r.Compiles);
        Assert.True(r.Diagnostics.ContainsKey("CS0219"));
        Assert.True(r.CompilerWarnings >= 1);
    }

    [Fact]
    public async Task StyleRules_AreLoaded_AndIgnoredRulesExcluded()
    {
        var r = await Analyzer.AnalyzeAsync("style", "public class data_holder { public int x; }");

        Assert.True(Analyzer.StyleRuleCount > 100);
        Assert.True(r.Diagnostics.ContainsKey("SA1300")); // имя типа с маленькой буквы
        Assert.DoesNotContain(r.Diagnostics.Keys, k => DiagnosticsRunner.IgnoredStyleRules.Contains(k));
    }

    [Fact]
    public async Task Timeout_ReturnsErrorReport_InsteadOfThrowing()
    {
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();

        var r = await Analyzer.AnalyzeAsync("cancel", "class C { }", cts.Token);

        Assert.Equal("Timeout", r.Error);
    }
}
