# CLAUDE.md

Курсовая (4 курс, ФПМИ БГУ, кафедра ИСУ), которая потом станет дипломом:
**«Языковая модель для оценки программного кода на языке C#»**.
Модель получает фрагмент C#-кода и выставляет оценку качества по критериям; в дипломе она также будет писать текстовые замечания.

> **Срок сдачи курсовой — 11 декабря 2026 года.** Даты в `План курсовой работы.md` и в бланке задания
> (февраль–май 2027) неверны. Приоритет — то, без чего работу не сдать: текст всех глав, базовые методы и одна
> дообученная модель, минимальное приложение. Остальное (Qwen + LoRA, расширенная ручная проверка) — в диплом.

Общение и документация — на русском. Идентификаторы в коде — на английском, комментарии в коде — на русском.

## Где что лежит

| Путь | Что там |
|---|---|
| `План курсовой работы.md` | Полный план: структура глав, разделение «курсовая / диплом», риски |
| `docs/schedule.md` | **График до сдачи 11.12.2026** — что и когда делаем, что переносится в диплом |
| `docs/progress.md` | **Журнал работы** — что сделано, что дальше. Читать в начале сессии |
| `docs/decisions.md` | Журнал решений (D-001, D-002, …) с обоснованиями — материал для текста работы |
| `docs/analyzer.md` | Утилита `cq-analyze`: запуск, формат вывода, формулы метрик, тесты |
| `docs/dataset.md` | Источник данных (CodeNet с Hugging Face) и пайплайн разметки |
| `docs/labeling-criteria.md` | Критерии оценки кода и черновик схемы разметки (требует согласования с руководителем) |
| `docs/sources.md` | Таблица источников для главы 1 |
| `docs/app.md` | Приложение: состав, запуск, API, замеры, ограничения |
| `analyzer/` | Решение `CodeQuality.slnx`: утилита разметки на Roslyn 5.0 со StyleCop и NetAnalyzers (`CodeQuality.Analyzer`, бинарник `cq-analyze`) и тесты (`CodeQuality.Analyzer.Tests`) |
| `data/samples/` | Небольшие примеры кода для проверки утилиты (коммитятся) |
| `data/raw/`, `data/processed/` | Датасет (в git **не** коммитится) |
| `training/` | Python: `prepare_codenet.py` (выборка), `explore_metrics.py` (анализ метрик), `labeling.py` (формула оценок по критериям, версионируется), `split.py` (train/val/test без утечек по задачам и авторам), `data.py` (общая загрузка данных и метрики качества), `baselines.py` (базовые методы B0–B2), `train_lm.py` (дообучение UniXcoder, D-014), `analyze_errors.py` (разбор ошибок модели по группам), `plot_loss.py` (график функции потерь), `compare_runs.py` (сравнение двух запусков, бутстреп), `make_figures.py` (рисунки для текста → `thesis/figures/`). Зависимости — `requirements.txt`, окружение — `.venv/` |
| `app/` | Приложение (D-016): `CodeQuality.Web` — ASP.NET Core + страница, подключает `CodeQuality.Analyzer` как проект; `inference/server.py` — сервис предсказаний на FastAPI (модель + формула разметки) |
| `results/` | Результаты экспериментов для текста (коммитятся): `baselines.md/json`, `unixcoder_<run>.md/json`, `unixcoder_<run>_errors.md` |
| `models/` | Веса дообученных моделей (в git **не** коммитятся); основная — `models/unixcoder_full1/` (D-015); `unixcoder_nine1/` — вариант с C# в предобучении, выигрыша нет (D-017) |
| `thesis/` | Черновики текста глав в Markdown; ссылки на источники — метки `[src:Ключ]`, записи по ГОСТ — `06-references.md` (см. `thesis/README.md`) |
| `Пример/` | Прошлая курсовая и бланк задания — образец оформления. В git не входит, не изменять |

## Команды

```bash
# сборка утилиты разметки
dotnet build analyzer/CodeQuality.Analyzer -c Release

# анализ файла или папки -> JSONL (одна строка на .cs-файл)
dotnet analyzer/CodeQuality.Analyzer/bin/Release/net10.0/cq-analyze.dll data/samples -o data/samples/samples.jsonl

# без правил StyleCop (быстрее)
dotnet analyzer/CodeQuality.Analyzer/bin/Release/net10.0/cq-analyze.dll <путь> --no-stylecop

# тесты утилиты
dotnet test analyzer/CodeQuality.slnx -c Release

# пайплайн разметки CodeNet (подробно — docs/dataset.md)
PYTHONIOENCODING=utf8 .venv/Scripts/python training/prepare_codenet.py --problems 50 --name codenet_p50
dotnet analyzer/CodeQuality.Analyzer/bin/Release/net10.0/cq-analyze.dll --jsonl data/processed/codenet_p50.jsonl -o data/processed/codenet_p50_metrics.jsonl
PYTHONIOENCODING=utf8 .venv/Scripts/python training/explore_metrics.py --name codenet_p50
PYTHONIOENCODING=utf8 .venv/Scripts/python training/labeling.py --name codenet_p50
PYTHONIOENCODING=utf8 .venv/Scripts/python training/split.py --name codenet_p50 --mode both

# базовые методы и дообучение UniXcoder (полная эпоха ~3 ч — запускать в фоне)
PYTHONIOENCODING=utf8 .venv/Scripts/python training/baselines.py
cd training && PYTHONIOENCODING=utf8 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True ../.venv/Scripts/python train_lm.py --epochs 1 --run full1
PYTHONIOENCODING=utf8 .venv/Scripts/python training/analyze_errors.py --run full1 --part test

# приложение: сначала сервис предсказаний, затем веб (http://localhost:5080), подробно — docs/app.md
.venv/Scripts/python -m uvicorn server:app --app-dir app/inference --port 8000
dotnet run --project app/CodeQuality.Web -c Release --urls http://localhost:5080

# сборка курсовой в Word по образцу Пример/ → «Курсовая работа.docx» (в git не входит);
# оглавление и номера страниц скрипт обновляет сам через установленный Word (файл должен быть закрыт)
.venv/Scripts/python thesis/build_docx.py
```

Весь датасет размечен как `codenet_all` (`data/processed/codenet_all_*`, ~1,1 ГБ; `cq-analyze` идёт ~40 мин —
запускать в фоне). Основное разбиение — `codenet_all_split.csv` (D-012).

При изменении порогов или весов в `training/labeling.py` повышать `LABELING_VERSION` и записывать решение в `docs/decisions.md`.

В Windows-консоли Python выводит кириллицу кракозябрами — запускать с `PYTHONIOENCODING=utf8`.

После любых изменений в `analyzer/` прогнать тесты и утилиту на `data/samples/`. Ожидаемый порядок значений:
у `good_stack.cs` индекс сопровождаемости выше, а сложность и число замечаний ниже, чем у `bad_processor.cs`;
`broken_syntax.cs` — `compiles: false`.

## Окружение

- Windows 11, .NET SDK 10, Python 3.12, git.
- GPU: RTX 3050 Laptop, **4 ГБ** — хватит для дообучения энкодерных моделей (~125M параметров, fp16, маленький batch).
  Для LLM с LoRA (1.5B и больше) использовать Google Colab или Kaggle.

## Правила работы

- **Документация ведётся параллельно с кодом.** После каждого законченного шага обновлять `docs/progress.md`,
  а при выборе между вариантами — добавлять запись в `docs/decisions.md` (скилл `log-progress`).
  Эти файлы потом напрямую превращаются в текст курсовой, поэтому записывать **почему**, а не только **что**.
- Текст глав пишется по скиллу `thesis-chapter` (стиль и структура — по образцу из `Пример/`).
- Числа и выводы в тексте — только из реально выполненных запусков. Не выдумывать результаты экспериментов.
- Источники перед включением в текст проверять; оформление — ГОСТ, как в `Пример/`.
- Всё, что делается для курсовой, должно переиспользоваться в дипломе: не писать одноразовых скриптов без описания.
- Большие данные и веса моделей в git не класть (см. `.gitignore`).
- `Пример/` и `*.docx` — личные документы пользователя, в git не входят.
- В `analyzer/` StyleCop подключён **не** как анализатор сборки, а как набор правил, которые утилита загружает
  во время выполнения (`analyzers/StyleCop.Analyzers.dll`); так же подключены NetAnalyzers. Не убирать target
  `ExcludeStyleCopFromOwnBuild` из csproj.
