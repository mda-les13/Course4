"""Сопоставление метрик cq-analyze с вердиктами тестирования CodeNet.

Отвечает на вопросы этапа 2:
  1. Согласуется ли компилируемость по Roslyn с вердиктом Compile Error?
  2. Различаются ли метрики у принятых (Accepted) и отклонённых решений?
  3. Насколько метрики связаны между собой (не дублируют ли друг друга)?

Пример:
  python training/explore_metrics.py --name codenet_p50
Результат печатается и сохраняется в data/processed/<name>_report.md (+ графики <name>_*.png).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

# Признаки для сравнения; нормированные на 100 строк кода — чтобы не зависеть от длины решения.
FEATURES = {
    "code_lines": "Строк кода",
    "cc_max": "Цикломатическая сложность (макс.)",
    "cc_avg": "Цикломатическая сложность (средн.)",
    "max_nesting": "Глубина вложенности",
    "max_method_lines": "Длина самого длинного метода",
    "mi_avg": "Индекс сопровождаемости (средн.)",
    "mi_min": "Индекс сопровождаемости (мин.)",
    "style_per_100": "Замечаний StyleCop на 100 строк",
    "warn_per_100": "Предупреждений компилятора на 100 строк",
}


def load(name: str) -> pd.DataFrame:
    rows = []
    with (PROC / f"{name}_metrics.jsonl").open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            code = max(r["lines"]["code"], 1)
            rows.append({
                "s_id": r["id"],
                "error": r.get("error"),
                "syntax_errors": r["syntaxErrors"],
                "compiles": r["compiles"],
                "code_lines": r["lines"]["code"],
                "methods": r["methods"],
                "cc_max": r["complexity"]["max"],
                "cc_avg": r["complexity"]["avg"],
                "max_nesting": r["maxNesting"],
                "max_method_lines": r["maxMethodLines"],
                "mi_avg": r["maintainabilityIndex"],
                "mi_min": r["minMaintainabilityIndex"],
                "style_per_100": 100 * r["styleWarnings"] / code,
                "warn_per_100": 100 * r["compilerWarnings"] / code,
                "diagnostics": r["diagnostics"],
            })
    metrics = pd.DataFrame(rows)
    meta = pd.read_csv(PROC / f"{name}_meta.csv")
    return meta.merge(metrics, on="s_id", how="inner", validate="one_to_one")


def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Размер эффекта Клиффа: P(a > b) − P(a < b), от −1 до 1. |δ| < 0.147 — пренебрежимо, < 0.33 — мал."""
    u = stats.mannwhitneyu(a, b, alternative="two-sided").statistic
    return float(2 * u / (len(a) * len(b)) - 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="codenet_p50")
    args = ap.parse_args()

    df = load(args.name)
    out: list[str] = [f"# Отчёт по выборке `{args.name}`\n"]

    def emit(s: str = "") -> None:
        print(s)
        out.append(s)

    failed = df.error.notna()
    emit(f"Решений: {len(df):,}; задач: {df.p_id.nunique()}; не обработано утилитой: {failed.sum()} "
         f"({', '.join(sorted(set(str(e).split(':')[0] for e in df.error.dropna()))) or '—'})")
    df = df[~failed]

    # --- 1. Компилируемость vs вердикт Compile Error
    emit("\n## 1. Компилируемость (Roslyn) и вердикт Compile Error\n")
    ct = pd.crosstab(df.status.eq("Compile Error").map({True: "Compile Error", False: "прочие вердикты"}),
                     df.compiles.map({True: "компилируется", False: "не компилируется"}))
    emit(ct.to_markdown())
    ce = df[df.status.eq("Compile Error")]
    ok = df[~df.status.eq("Compile Error")]
    if len(ce):
        emit(f"\nИз решений с вердиктом Compile Error Roslyn тоже не компилирует: {(~ce.compiles).mean():.1%}")
    emit(f"Из остальных решений Roslyn компилирует: {ok.compiles.mean():.1%}")
    top_errors = (pd.Series([k for d in ok.loc[~ok.compiles, "diagnostics"] for k, v in d.items() if k.startswith("CS")])
                  .value_counts().head(8))
    if len(top_errors):
        emit("\nСамые частые диагностики CS у «ложно некомпилируемых» решений:\n")
        emit(top_errors.to_frame("решений").to_markdown())

    # --- 2. Accepted vs отклонённые (среди компилируемых по CodeNet)
    emit("\n## 2. Принятые и отклонённые решения (без Compile Error)\n")
    acc = ok[ok.status.eq("Accepted")]
    rej = ok[~ok.status.eq("Accepted")]
    emit(f"Accepted: {len(acc):,}; отклонённые: {len(rej):,} "
         f"({', '.join(f'{s} {n}' for s, n in rej.status.value_counts().items())})\n")
    table = []
    for col, title in FEATURES.items():
        a, b = acc[col].to_numpy(), rej[col].to_numpy()
        p = stats.mannwhitneyu(a, b, alternative="two-sided").pvalue
        table.append({"Признак": title, "Медиана Accepted": np.median(a), "Медиана отклонённых": np.median(b),
                      "δ Клиффа": cliffs_delta(a, b), "p (Манна–Уитни)": p})
    t = pd.DataFrame(table)
    emit(t.to_markdown(index=False, floatfmt=".3g"))
    emit("\nδ > 0 — у принятых значение больше. |δ| < 0,147 — эффект пренебрежимо мал, < 0,33 — мал, "
         "< 0,474 — средний, иначе большой.")

    # Внутри одной задачи: сравнение относительно медианы задачи убирает влияние сложности самой задачи.
    emit("\n### Внутри задач (отклонение от медианы задачи)\n")
    rows = []
    for col, title in FEATURES.items():
        centered = ok[col] - ok.groupby("p_id")[col].transform("median")
        a = centered[ok.status.eq("Accepted")].to_numpy()
        b = centered[~ok.status.eq("Accepted")].to_numpy()
        rows.append({"Признак": title, "δ Клиффа": cliffs_delta(a, b)})
    emit(pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f"))

    # --- 3. Корреляции между метриками
    emit("\n## 3. Корреляции Спирмена между метриками\n")
    corr = ok[list(FEATURES)].corr(method="spearman")
    emit(corr.rename(index=FEATURES).round(2).to_markdown())

    # --- графики
    fig, axes = plt.subplots(3, 3, figsize=(13, 10))
    for ax, (col, title) in zip(axes.flat, FEATURES.items()):
        hi = ok[col].quantile(0.98)
        bins = np.linspace(ok[col].min(), hi if hi > ok[col].min() else ok[col].min() + 1, 30)
        ax.hist(acc[col].clip(upper=hi), bins=bins, alpha=0.6, density=True, label="Accepted")
        ax.hist(rej[col].clip(upper=hi), bins=bins, alpha=0.6, density=True, label="отклонённые")
        ax.set_title(title, fontsize=9)
    axes.flat[0].legend()
    fig.tight_layout()
    png = PROC / f"{args.name}_hist.png"
    fig.savefig(png, dpi=120)
    emit(f"\nГистограммы: `{png.relative_to(ROOT)}`")

    (PROC / f"{args.name}_report.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
