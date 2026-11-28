# ПРИЛОЖЕНИЕ А

> Листинги вставляются из исходного кода проекта при сборке (`build_docx.py`, строки `@listing путь | начало | конец`:
> берутся строки от первой, подходящей под регулярное выражение «начало», до первой, подходящей под «конец»,
> не включая её; без «конца» — до конца файла). Поэтому листинги всегда совпадают с актуальным кодом.

В приложении приведены основные фрагменты программного кода работы: формула автоматической разметки
(листинг А.1), вычисление метрик сложности в утилите разметки (листинг А.2), модель оценки кода и подготовка
входных данных (листинги А.3 и А.4), сервис предсказаний (листинг А.5), обработка запроса в веб-приложении
(листинг А.6) и автоформатирование кода (листинг А.7). Полный исходный код размещён в репозитории проекта.

Листинг А.1 – Формула оценки кода по критериям (`training/labeling.py`)

@listing training/labeling.py | ^VERDICT_SCORE = \{ | ^def load\(

Листинг А.2 – Цикломатическая сложность и глубина вложенности метода (`analyzer/CodeQuality.Analyzer/MetricsCalculator.cs`)

@listing analyzer/CodeQuality.Analyzer/MetricsCalculator.cs | private static int CyclomaticComplexity | private static int LineSpan

Листинг А.3 – Модель оценки кода и токенизация с обрезкой «по краям» (`training/train_lm.py`)

@listing training/train_lm.py | ^class CodeScorer | ^def batches

Листинг А.4 – Функция потерь с маской (`training/train_lm.py`)

@listing training/train_lm.py | ^def masked_mse | ^@torch\.no_grad

Листинг А.5 – Метод сервиса предсказаний `/score` (`app/inference/server.py`)

@listing app/inference/server.py | ^@app\.post\("/score"\)

Листинг А.6 – Обработка запроса на оценку кода в веб-приложении (`app/CodeQuality.Web/Program.cs`)

@listing app/CodeQuality.Web/Program.cs | ^app\.MapPost\("/api/evaluate" | ^app\.MapPost\("/api/format"

Листинг А.7 – Автоформатирование кода средствами Roslyn (`app/CodeQuality.Web/CodeFormatter.cs`)

@listing app/CodeQuality.Web/CodeFormatter.cs | ^/// <summary> 
