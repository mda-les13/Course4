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
    public async Task StyleRulesViolated_CountsDistinctRules_AndGroupsSumToTotal()
    {
        var r = await Analyzer.AnalyzeAsync("groups", "public class data_holder { public int x; public int y; }");

        Assert.Equal(r.Diagnostics.Keys.Count(k => k.StartsWith("SA")), r.StyleRulesViolated);
        Assert.Equal(r.StyleWarnings, r.StyleGroups.Values.Sum());
        Assert.True(r.StyleGroups.ContainsKey("naming"));
    }

    [Fact]
    public async Task Tabs_AreNotCountedAsStyleWarnings()
    {
        var r = await Analyzer.AnalyzeAsync("tabs", "public static class C\n{\n\tpublic static int F() => 1;\n}\n");

        Assert.False(r.Diagnostics.ContainsKey("SA1027"));
    }

    [Fact]
    public async Task Nullable_IsDisabledByDefault()
    {
        const string code = "public static class C { public static int F() { string s = null; return s.Length; } }";

        var byDefault = await Analyzer.AnalyzeAsync("n0", code);
        var enabled = await new SourceAnalyzer(useStyleCop: false, nullable: true).AnalyzeAsync("n1", code);

        Assert.DoesNotContain(byDefault.Diagnostics.Keys, k => k.StartsWith("CS86"));
        Assert.Contains(enabled.Diagnostics.Keys, k => k.StartsWith("CS86"));
    }

    [Fact]
    public async Task EmptyCatch_IsCounted()
    {
        const string code = "public static class C { public static void F() { try { F(); } catch { } try { F(); } catch (System.Exception) { throw; } } }";

        var r = await Analyzer.AnalyzeAsync("catch", code);

        Assert.Equal(1, r.EmptyCatches);
    }

    [Theory]
    [InlineData("SA1000", "spacing")]
    [InlineData("SA1300", "naming")]
    [InlineData("SA1513", "layout")]
    [InlineData("SA1600", "documentation")]
    [InlineData("SX1101", "other")]
    public void StyleGroup_MapsByRuleNumber(string id, string group) =>
        Assert.Equal(group, DiagnosticsRunner.StyleGroup(id));

    [Fact]
    public async Task Timeout_ReturnsErrorReport_InsteadOfThrowing()
    {
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();

        var r = await Analyzer.AnalyzeAsync("cancel", "class C { }", cts.Token);

        Assert.Equal("Timeout", r.Error);
    }
}
