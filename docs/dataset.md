# Данные

## Project CodeNet (C#)

**Что это:** датасет IBM Research — около 14 млн решений 4053 задач с онлайн-судей AIZU и AtCoder на 55 языках.
У каждого решения есть вердикт тестирования, время работы, память и автор
(Puri R. et al. Project CodeNet, NeurIPS Datasets and Benchmarks, 2021). Лицензия оригинала — CDLA-Permissive-2.0.

**Откуда берём:** официальный архив IBM (`dax-cdn.cdn.appdomain.cloud`, ~8 ГБ) на 2026-11-21 недоступен:
доменное имя не резолвится. Используется зеркало на Hugging Face —
[`iNeil77/CodeNet`](https://huggingface.co/datasets/iNeil77/CodeNet), папка `C#`: два parquet-файла,
223 МБ, 233 983 решения. Зеркало удобнее оригинала: код и метаданные уже в одной таблице,
и не нужно скачивать архив целиком (на диске свободно ~14 ГБ).

**Скачать** (в `data/raw/`, в git не попадает):

```bash
mkdir -p data/raw/codenet_csharp && cd data/raw/codenet_csharp
curl -L -o train-00000-of-00002.parquet "https://huggingface.co/datasets/iNeil77/CodeNet/resolve/main/C%23/train-00000-of-00002.parquet"
curl -L -o train-00001-of-00002.parquet "https://huggingface.co/datasets/iNeil77/CodeNet/resolve/main/C%23/train-00001-of-00002.parquet"
```

**Поля:** `s_id` (решение), `p_id` (задача), `u_id` (автор), `date`, `language`, `original_language`,
`filename_ext`, `status` (вердикт), `cpu_time`, `memory`, `code_size`, `code`.

## Пайплайн разметки

```bash
# Python-окружение (один раз)
python -m venv .venv
.venv/Scripts/python -m pip install -r training/requirements.txt

# 1. выборка задач -> data/processed/<name>.jsonl + <name>_meta.csv
.venv/Scripts/python training/prepare_codenet.py --problems 50 --name codenet_p50

# 2. разметка метриками -> <name>_metrics.jsonl
dotnet analyzer/CodeQuality.Analyzer/bin/Release/net10.0/cq-analyze.dll --jsonl data/processed/codenet_p50.jsonl -o data/processed/codenet_p50_metrics.jsonl

# 3. сопоставление с вердиктами -> <name>_report.md, <name>_hist.png
.venv/Scripts/python training/explore_metrics.py --name codenet_p50

# 4. оценки по критериям -> <name>_labels.csv, <name>_labels_report.md, <name>_labels_hist.png
.venv/Scripts/python training/labeling.py --name codenet_p50

# 5. разбиение train/val/test без утечек -> <name>_split.csv, <name>_split_report.md
.venv/Scripts/python training/split.py --name codenet_p50 --mode both
```

Весь датасет — то же самое с `prepare_codenet.py --all --name codenet_all` (около часа на шаг 2).

Формат `<name>_labels.csv`: `s_id, p_id, u_id, status, correctness, complexity, style, reliability, overall,
labeling_version`. Формула — [labeling-criteria.md](labeling-criteria.md).

Выборка задач случайная (`--seed 42`) среди задач, у которых не меньше 10 принятых и 10 отклонённых решений.
Так результаты воспроизводимы, а в каждой задаче есть с чем сравнивать.
