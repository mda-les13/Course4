# Источники

Рабочая таблица источников. Статус: ✅ выходные данные проверены (страница издателя, ACL Anthology, arXiv,
каталог библиотеки), 📖 читается, ⬜ в планах. Записи по ГОСТ — в `thesis/06-references.md`, метки для
черновиков — `[src:Ключ]`. Проверено 28.11.2026; что именно подтверждено — в колонке «Проверка».

| Метка | Источник | Что взять в работу | Глава | Статус | Проверка |
|---|---|---|---|---|---|
| ISO25010 | ISO/IEC 25010:2023 | Модель качества продукта (9 характеристик), сопровождаемость, надёжность | 1.1 | ✅ | iso.org: 2-е изд., ноябрь 2023, заменяет 2011 |
| Martin | Мартин Р. Чистый код, Питер, 2019 | Понятие «читаемого» кода | 1.1 | ✅ | вторичные каталоги; сверить по экземпляру |
| BuseWeimer | Buse, Weimer. Learning a Metric for Code Readability, IEEE TSE 36(4), 2010 | Первая обучаемая метрика читаемости: 120 оценщиков, 100 фрагментов | 1.1, 1.3 | ✅ | DBLP, DOI 10.1109/TSE.2009.70 |
| McCabe | McCabe T. A Complexity Measure, IEEE TSE SE-2(4), 1976, pp. 308–320 | Цикломатическая сложность | 1.2, 2.2 | ✅ | DOI 10.1109/TSE.1976.233837 |
| Halstead | Halstead M. Elements of Software Science, Elsevier, 1977, 127 p. | Метрики Холстеда | 1.2, 2.2 | ✅ | каталог NYPL |
| VSMetrics | Microsoft Learn: How code metrics help identify risks | Индекс сопровождаемости 0–100, зоны 20–100 / 10–19 / 0–9 | 1.2, 2.2 | ✅ | страница открыта 28.11 |
| Roslyn | Microsoft Learn: The .NET Compiler Platform SDK (Roslyn APIs) | Компилятор как платформа, анализаторы | 1.2, 2.2 | ✅ | страница открыта 28.11 |
| NetAnalyzers | Microsoft Learn: Code quality rules overview | Правила CAxxxx, категории | 1.2, 2.2 | ✅ | страница открыта 28.11 |
| StyleCop | GitHub DotNetAnalyzers/StyleCopAnalyzers | Правила стиля C# | 1.2, 2.2 | ✅ | репозиторий открыт 28.11 |
| Sonar | GitHub SonarSource/sonar-dotnet: S134, S138 | Вложенность > 3 (S134), метод > 80 строк (S138) | 1.2, 2.2 | ✅ | порог 3 — описание S134, порог 80 — `MethodsShouldNotHaveTooManyLinesBase.cs` |
| Transformer | Vaswani A. et al. Attention Is All You Need, NIPS 2017 | Архитектура Transformer | 1.3, 3.1 | ✅ | общеизвестные выходные данные |
| RoBERTa | Liu Y. et al. RoBERTa, arXiv:1907.11692, 2019 | Архитектура кодировщика UniXcoder | 1.3, 3.1 | ✅ | arXiv |
| CodeBERT | Feng Z. et al. CodeBERT, Findings of EMNLP 2020, pp. 1536–1547 | Энкодерная модель для кода | 1.3, 3.1 | ✅ | ACL Anthology |
| UniXcoder | Guo D. et al. UniXcoder, ACL 2022, pp. 7212–7225 | Базовая модель; AST и комментарии при предобучении | 1.3, 3.1 | ✅ | ACL Anthology, DOI 10.18653/v1/2022.acl-long.499 |
| UniXcoderRepo | GitHub microsoft/CodeBERT/UniXcoder (README) | Языки предобучения: `unixcoder-base` — 6 без C#, `unixcoder-base-nine` — 9 с C# | 3.1 | ✅ | README открыт 28.11 |
| CodeT5p | Wang Y. et al. CodeT5+, EMNLP 2023, pp. 1069–1088 | Encoder-decoder модели для кода | 1.3 | ✅ | ACL Anthology |
| StarCoder2 | Lozhkov A. et al. StarCoder 2 and The Stack v2, arXiv:2402.19173, 2024 | Генеративные LLM для кода | 1.3 | ✅ | arXiv |
| Qwen25Coder | Hui B. et al. Qwen2.5-Coder Technical Report, arXiv:2409.12186, 2024 | 6 моделей 0,5–32 млрд параметров, 5,5 трлн токенов | 1.3, 3.1 | ✅ | arXiv v3 |
| LoRA | Hu E. et al. LoRA, ICLR 2022 | Эффективное дообучение (диплом) | 1.3 | ✅ | общеизвестные выходные данные |
| LLMJudge | Zheng L. et al. Judging LLM-as-a-Judge, NeurIPS 2023 D&B | LLM как оценщик: согласие с людьми > 80%, смещения | 1.3 | ✅ | proceedings.neurips.cc |
| CodeNet | Puri R. et al. CodeNet, NeurIPS 2021 D&B | Источник данных: 14 млн решений, 55 языков, AIZU и AtCoder | 2.1 | ✅ | arXiv:2105.12655, NeurIPS D&B 2021 |
| AdamW | Loshchilov I., Hutter F. Decoupled Weight Decay Regularization, ICLR 2019 | Оптимизатор | 3.2 | ✅ | общеизвестные выходные данные |
| Goodfellow | Гудфеллоу Я. и др. Глубокое обучение, ДМК Пресс, 2018, 652 с. | Основы глубокого обучения | 1.3 | ✅ | силлабус ВШЭ, ISBN 978-5-97060-618-6 |
