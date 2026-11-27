"""Формула автоматической разметки: оценки 0–10 по четырём критериям и итоговая оценка.

Модуль используется и как библиотека (будет нужен при обучении модели), и как скрипт:

  python training/labeling.py --name codenet_p50

Вход:  data/processed/<name>_metrics.jsonl (cq-analyze) и <name>_meta.csv (вердикты).
Выход: data/processed/<name>_labels.csv, отчёт <name>_labels_report.md, гистограммы <name>_labels_hist.png.

Обоснование критериев, порогов и весов — docs/labeling-criteria.md и docs/decisions.md (D-009, D-011).
Версия формулы хранится в LABELING_VERSION: при любом изменении порогов или весов её нужно увеличивать,
чтобы не смешивать разметки разных версий.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

LABELING_VERSION = "1.1"

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

CRITERIA = ["correctness", "complexity", "style", "reliability"]
CRITERIA_RU = {
    "correctness": "Корректность",
    "complexity": "Сложность и сопровождаемость",
    "style": "Читаемость и стиль",
    "reliability": "Надёжность",
    "overall": "Итоговая оценка",
}

# Корректность — только по вердикту судьи (метрики корректность не предсказывают, см. progress.md).
# Пустое значение (NaN) — вердикт не о качестве кода (сбой судьи и т. п.), такие примеры не размечаются.
VERDICT_SCORE = {
    "Accepted": 10.0,
    "WA: Presentation Error": 8.0,  # логика верна, ошибка только в формате вывода
    "Time Limit Exceeded": 4.0,  # часто верный, но неэффективный алгоритм
    "Memory Limit Exceeded": 4.0,
    "Output Limit Exceeded": 2.0,
    "Wrong Answer": 2.0,
    "Runtime Error": 1.0,
    "Compile Error": 0.0,
}

# Пороги: (значение, при котором 10 баллов; значение, при котором 0 баллов), между ними — линейно.
THRESHOLDS = {
    # Сложность — ориентиры из литературы и инструментов статического анализа:
    "cc_max": (5, 20),  # цикломатическая сложность метода: 1–10 простой, 11–20 умеренный (SEI), > 20 — сложный
    "max_nesting": (2, 6),  # SonarQube S134: вложенность больше 3 — замечание
    # Длина метода в токенах, а не в строках: сжатый код не обманывает (v1.1). ~7 токенов на строку на codenet_p50,
    # т. е. 200 → 800 токенов соответствует прежним 30 → 120 строкам (SonarQube S138: метод длиннее ~80 строк).
    "max_method_tokens": (200, 800),
    # Стиль — общепринятых порогов нет; границы выбраны около 10-го и выше 90-го процентиля codenet_p50:
    "style_rules": (3, 25),  # число различных нарушенных правил StyleCop
    "style_per_100": (15, 200),  # замечаний StyleCop на 100 строк кода
    "max_line_length": (120, 400),  # самая длинная строка: > 120 символов — плохо читается, сотни — сжатый код (v1.1)
    # Надёжность:
    # Предупреждения компилятора + выбранные правила NetAnalyzers (CAxxxx) на 100 строк кода (v1.1, D-010).
    "warn_per_100": (0, 10),
}
EMPTY_CATCH_PENALTY = 3.0  # баллов за каждый пустой catch

# Веса итоговой оценки (предварительные, до согласования с руководителем).
WEIGHTS = {"correctness": 0.40, "complexity": 0.25, "style": 0.20, "reliability": 0.15}


def linear_score(x: pd.Series | np.ndarray, good: float, bad: float) -> np.ndarray:
    """10 баллов при x ≤ good, 0 при x ≥ bad, линейно между ними."""
    x = np.asarray(x, dtype=float)
    return np.clip(10 * (bad - x) / (bad - good), 0, 10)


def features_from_report(r: dict) -> dict:
    """Признаки для формулы из одной записи cq-analyze."""
    code = max(r["lines"]["code"], 1)
    return {
        "s_id": r["id"],
        "error": r.get("error"),
        "compiles": r["compiles"],
        "code_lines": r["lines"]["code"],
        "cc_max": r["complexity"]["max"],
        "max_nesting": r["maxNesting"],
        "max_method_lines": r["maxMethodLines"],
        "max_method_tokens": r.get("maxMethodTokens", 0),
        "max_line_length": r.get("maxLineLength", 0),
        "style_rules": r.get("styleRulesViolated", 0),
        "style_per_100": 100 * r["styleWarnings"] / code,
        "warn_per_100": 100 * (r["compilerWarnings"] + r.get("qualityWarnings", 0)) / code,
        "empty_catches": r.get("emptyCatches", 0),
    }


def score(df: pd.DataFrame) -> pd.DataFrame:
    """Добавляет к таблице признаков оценки по критериям и итоговую. status — вердикт (может отсутствовать)."""
    out = df.copy()
    t = THRESHOLDS

    if "status" in out:
        out["correctness"] = out["status"].map(VERDICT_SCORE)
    else:
        out["correctness"] = np.nan

    out["complexity"] = np.mean([
        linear_score(out.cc_max, *t["cc_max"]),
        linear_score(out.max_nesting, *t["max_nesting"]),
        linear_score(out.max_method_tokens, *t["max_method_tokens"]),
    ], axis=0)

    # Длинная строка — ограничение сверху, а не слагаемое: у 98% файлов она даёт 10 баллов и при усреднении
    # только размывала бы оценку; а сжатый в несколько строк код должен получать низкий стиль (v1.1).
    out["style"] = np.minimum(
        np.mean([
            linear_score(out.style_rules, *t["style_rules"]),
            linear_score(out.style_per_100, *t["style_per_100"]),
        ], axis=0),
        linear_score(out.max_line_length, *t["max_line_length"]),
    )

    # Предупреждения компилятора осмысленны только для компилируемого кода.
    reliability = linear_score(out.warn_per_100, *t["warn_per_100"]) - EMPTY_CATCH_PENALTY * out.empty_catches
    out["reliability"] = np.where(out.compiles, np.clip(reliability, 0, 10), np.nan)

    # Итог — взвешенное среднее по доступным критериям (веса нормируются на те, что есть).
    w = pd.DataFrame({c: np.where(out[c].notna(), WEIGHTS[c], 0.0) for c in CRITERIA}, index=out.index)
    values = out[CRITERIA].fillna(0)
    out["overall"] = (values * w).sum(axis=1) / w.sum(axis=1)

    for c in [*CRITERIA, "overall"]:
        out[c] = out[c].round(2)
    return out


def load(name: str) -> pd.DataFrame:
    with (PROC / f"{name}_metrics.jsonl").open(encoding="utf-8") as f:
        feats = pd.DataFrame(features_from_report(json.loads(line)) for line in f)
    meta = pd.read_csv(PROC / f"{name}_meta.csv", usecols=["s_id", "p_id", "u_id", "status"])
    return meta.merge(feats, on="s_id", how="inner", validate="one_to_one")


def report(df: pd.DataFrame, name: str) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    lines = [f"# Разметка `{name}` (формула v{LABELING_VERSION})\n",
             f"Размечено решений: {len(df):,}; задач: {df.p_id.nunique()}.\n",
             "## Распределение оценок\n"]
    cols = [*CRITERIA, "overall"]
    desc = pd.DataFrame({
        "Критерий": [CRITERIA_RU[c] for c in cols],
        "Есть оценка": [df[c].notna().sum() for c in cols],
        "Среднее": [df[c].mean() for c in cols],
        "Ст. откл.": [df[c].std() for c in cols],
        "P10": [df[c].quantile(.1) for c in cols],
        "Медиана": [df[c].median() for c in cols],
        "P90": [df[c].quantile(.9) for c in cols],
        "Доля = 10": [(df[c] == 10).mean() for c in cols],
        "Доля = 0": [(df[c] == 0).mean() for c in cols],
    })
    lines.append(desc.to_markdown(index=False, floatfmt=".2f"))

    lines.append("\n## Средние оценки по вердиктам\n")
    by_status = df.groupby("status")[cols].mean().round(2)
    by_status.insert(0, "решений", df.groupby("status").size())
    lines.append(by_status.sort_values("решений", ascending=False).rename(columns=CRITERIA_RU).to_markdown())

    lines.append("\n## Корреляции Спирмена между критериями\n")
    lines.append("Низкие значения — критерии измеряют разные стороны качества и не дублируют друг друга.\n")
    lines.append(df[CRITERIA].corr(method="spearman").round(2).rename(index=CRITERIA_RU, columns=CRITERIA_RU)
                 .to_markdown())

    fig, axes = plt.subplots(1, 5, figsize=(18, 3.2))
    for ax, c in zip(axes, cols):
        ax.hist(df[c].dropna(), bins=np.linspace(0, 10, 21))
        ax.set_title(CRITERIA_RU[c], fontsize=9)
    fig.tight_layout()
    png = PROC / f"{name}_labels_hist.png"
    fig.savefig(png, dpi=120)
    lines.append(f"\nГистограммы: `{png.relative_to(ROOT).as_posix()}`")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_p50")
    args = ap.parse_args()

    df = load(args.name)
    skipped = df.error.notna() | df.status.map(VERDICT_SCORE).isna()
    print(f"Пропущено: {skipped.sum()} (ошибка анализа или вердикт не о качестве кода)")
    df = score(df[~skipped])

    keep = ["s_id", "p_id", "u_id", "status", *CRITERIA, "overall"]
    df[keep].assign(labeling_version=LABELING_VERSION).to_csv(PROC / f"{args.name}_labels.csv", index=False)
    text = report(df, args.name)
    (PROC / f"{args.name}_labels_report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
