# Черновики текста курсовой

Текст пишется здесь в Markdown, а в Word собирается скриптом `build_docx.py` (оформление снято с образца из
`Пример/`: поля 30/10/20/20 мм, Times New Roman 14, интервал 1,5): `.venv/Scripts/python thesis/build_docx.py` →
`Курсовая работа.docx` в корне проекта. Метки `[src:…]` заменяются номерами по порядку упоминания, список
источников строится из `06-references.md`, строки `> …` пропускаются, `[TODO: …]` выделяются жёлтым.
Оглавление скрипт заполняет сам через установленный Microsoft Word (документ при сборке должен быть закрыт);
без Word — `--no-word`, и Word предложит обновить оглавление при открытии.
Править текст — только в `.md`, затем пересобирать.

| Файл | Раздел | Статус |
|---|---|---|
| `00-introduction.md` | Перечень сокращений и введение | 📝 черновик 28.11 |
| `01-problem.md` | Глава 1. Состояние проблемы, цель и задачи исследования | 📝 черновик 28.11 |
| `02-dataset.md` | Глава 2. Формирование и разметка набора данных | 📝 черновик 27.11, рисунки и TODO закрыты 28.11 |
| `03-model.md` | Глава 3. Разработка и обучение языковой модели | 📝 черновик 27.11, сравнение с `nine1` и примеры ошибок 28.11 |
| `04-app.md` | Глава 4. Разработка приложения | 📝 черновик 28.11, скриншот 4.2 |
| `05-conclusion.md` | Заключение | 📝 черновик 28.11 |
| `06-references.md` | Список использованных источников | 📝 23 записи по ГОСТ, выходные данные проверены 28.11 |
| `07-appendix.md` | Приложение А: 7 листингов (код вставляется из файлов проекта при сборке, `@listing`) | ✅ 28.11 |
| `figures/` | Рисунки 2.1, 2.2, 3.1, 4.1 — `training/make_figures.py`; 4.2 — скриншот (`/?example=bad`, headless Chrome) | ✅ |

Правила оформления — в скилле `thesis-chapter` (`.claude/skills/thesis-chapter/SKILL.md`).

## Ссылки на источники в черновиках

Пока главы пишутся не по порядку, ссылки записываются метками `[src:Ключ]` (ключи — в `docs/sources.md`).
При сборке метки заменяются номерами по порядку первого упоминания.

| Метка | Источник |
|---|---|
| `[src:CodeNet]` | Puri R. et al. Project CodeNet, 2021 |
| `[src:ISO25010]` | ISO/IEC 25010:2023 |
| `[src:Roslyn]` | Microsoft Learn: .NET Compiler Platform SDK |
| `[src:McCabe]` | McCabe T. A Complexity Measure, 1976 |
| `[src:Halstead]` | Halstead M. Elements of Software Science, 1977 |
| `[src:VSMetrics]` | Microsoft Learn: Code metrics values |
| `[src:StyleCop]` | StyleCop.Analyzers (GitHub, документация правил) — добавить в sources.md |
| `[src:NetAnalyzers]` | Microsoft Learn: Code analysis rules (CAxxxx) — добавить в sources.md |
| `[src:Sonar]` | Документация правил SonarQube (S134, S138) — добавить в sources.md |
| `[src:Transformer]` | Vaswani A. et al. Attention Is All You Need, 2017 |
| `[src:CodeBERT]` | Feng Z. et al. CodeBERT, 2020 |
| `[src:UniXcoder]` | Guo D. et al. UniXcoder, 2022 |
| `[src:Qwen25Coder]` | Hui B. et al. Qwen2.5-Coder Technical Report, 2024 |
| `[src:StarCoder2]` | Lozhkov A. et al. StarCoder 2 and The Stack v2, 2024 |
| `[src:LoRA]` | Hu E. et al. LoRA, 2022 |
| `[src:RoBERTa]` | Liu Y. et al. RoBERTa, 2019 |
| `[src:AdamW]` | Loshchilov I., Hutter F. Decoupled Weight Decay Regularization, 2019 |
