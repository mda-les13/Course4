namespace CodeQuality.Analyzer;

/// <summary>Результат анализа одного файла .cs — одна строка выходного JSONL.</summary>
public sealed record FileReport
{
    /// <summary>Путь относительно корня анализа (идентификатор примера в датасете).</summary>
    public required string Id { get; init; }

    public required LineStats Lines { get; init; }

    /// <summary>Число синтаксических ошибок (код не разбирается парсером).</summary>
    public int SyntaxErrors { get; init; }

    /// <summary>Компилируется ли файл как самостоятельная библиотека (нет ошибок CS*).</summary>
    public bool Compiles { get; init; }

    public int CompilerErrors { get; init; }

    public int CompilerWarnings { get; init; }

    public int Types { get; init; }

    public int Methods { get; init; }

    public required ComplexityStats Complexity { get; init; }

    /// <summary>Максимальная глубина вложенности управляющих конструкций в методе.</summary>
    public int MaxNesting { get; init; }

    public int MaxMethodLines { get; init; }

    /// <summary>Длина самого длинного метода в токенах — не зависит от форматирования.</summary>
    public int MaxMethodTokens { get; init; }

    /// <summary>Длина самой длинной строки в символах — признак сжатого (минифицированного) кода.</summary>
    public int MaxLineLength { get; init; }

    public double AvgMethodLines { get; init; }

    public required HalsteadStats Halstead { get; init; }

    /// <summary>Средний по методам индекс сопровождаемости, шкала 0–100 (вариант Visual Studio).</summary>
    public double MaintainabilityIndex { get; init; }

    /// <summary>Минимальный по методам индекс сопровождаемости — «худший» метод файла.</summary>
    public double MinMaintainabilityIndex { get; init; }

    /// <summary>Число предупреждений StyleCop после исключения «шумных» правил.</summary>
    public int StyleWarnings { get; init; }

    /// <summary>Число различных нарушенных правил StyleCop — не зависит от длины кода и «построчных» правил.</summary>
    public int StyleRulesViolated { get; init; }

    /// <summary>Замечания StyleCop по категориям (spacing, readability, ordering, naming, maintainability, layout, documentation).</summary>
    public SortedDictionary<string, int> StyleGroups { get; init; } = new();

    /// <summary>Число срабатываний выбранных правил NetAnalyzers (CAxxxx) — вероятные ошибки (D-010).</summary>
    public int QualityWarnings { get; init; }

    /// <summary>Пустые блоки catch — ошибки «глотаются» молча.</summary>
    public int EmptyCatches { get; init; }

    /// <summary>Количество срабатываний по идентификаторам диагностик (CSxxxx, SAxxxx).</summary>
    public required SortedDictionary<string, int> Diagnostics { get; init; }

    /// <summary>Текст ошибки, если файл не удалось проанализировать.</summary>
    public string? Error { get; init; }
}

public sealed record LineStats(int Total, int Code, int Comment, int Blank);

public sealed record ComplexityStats(int Total, int Max, double Avg);

public sealed record HalsteadStats(int DistinctOperators, int DistinctOperands, int Length, double Volume);
