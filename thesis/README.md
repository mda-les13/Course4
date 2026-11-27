# Черновики текста курсовой

Текст пишется здесь в Markdown, а в Word переносится в конце (по образцу из `Пример/`).

| Файл | Раздел | Статус |
|---|---|---|
| `00-introduction.md` | Введение | ⬜ |
| `01-problem.md` | Глава 1. Состояние проблемы, цель и задачи исследования | ⬜ |
| `02-dataset.md` | Глава 2. Формирование и разметка набора данных | 📝 черновик 27.11 (TODO: 2 рисунка, ручная проверка, гипотеза о компиляторах) |
| `03-model.md` | Глава 3. Разработка и обучение языковой модели | 📝 черновик 27.11 (TODO: рисунок 3.1, примеры ошибок) |
| `04-app.md` | Глава 4. Разработка приложения | ⬜ |
| `05-conclusion.md` | Заключение | ⬜ |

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
