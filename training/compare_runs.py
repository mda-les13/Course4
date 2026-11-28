"""Сравнение двух запусков дообучения на одной части данных: разности MAE и Спирмена с доверительными
интервалами парного бутстрепа (одни и те же решения в каждой выборке бутстрепа).

  python training/compare_runs.py full1 nine1 --part test

Результат: results/compare_<A>_<B>.md
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from data import RESULTS, load_dataset
from labeling import CRITERIA
from train_lm import MODELS


def metrics(t: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    return float(np.mean(np.abs(t - p))), float(spearmanr(t, p).statistic)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--name", default="codenet_all")
    ap.add_argument("--part", default="test", choices=["val", "test"])
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    df = load_dataset(args.name, with_code=False)
    preds = {r: pd.read_csv(MODELS / f"unixcoder_{r}" / f"pred_{args.part}.csv") for r in (args.a, args.b)}
    ids = preds[args.a].s_id
    df = df.set_index("s_id").loc[ids].reset_index()
    pa, pb = (preds[r].set_index("s_id").loc[ids].reset_index() for r in (args.a, args.b))

    rng = np.random.default_rng(args.seed)
    rows = []
    for c in [*CRITERIA, "overall"]:
        mask = df[c].notna().to_numpy()
        t = df[c].to_numpy(float)[mask]
        a = np.clip(pa[c].to_numpy(float)[mask], 0, 10)
        b = np.clip(pb[c].to_numpy(float)[mask], 0, 10)
        (mae_a, rho_a), (mae_b, rho_b) = metrics(t, a), metrics(t, b)
        d_mae, d_rho = [], []
        for _ in range(args.boot):
            k = rng.integers(0, len(t), len(t))
            ma, ra = metrics(t[k], a[k])
            mb, rb = metrics(t[k], b[k])
            d_mae.append(mb - ma)
            d_rho.append(rb - ra)
        lo_m, hi_m = np.percentile(d_mae, [2.5, 97.5])
        lo_r, hi_r = np.percentile(d_rho, [2.5, 97.5])
        rows.append({
            "criterion": c, "n": int(mask.sum()),
            f"MAE {args.a}": mae_a, f"MAE {args.b}": mae_b, "ΔMAE": mae_b - mae_a, "ΔMAE 95% ДИ": f"[{lo_m:+.3f}; {hi_m:+.3f}]",
            f"ρ {args.a}": rho_a, f"ρ {args.b}": rho_b, "Δρ": rho_b - rho_a, "Δρ 95% ДИ": f"[{lo_r:+.3f}; {hi_r:+.3f}]",
        })
    table = pd.DataFrame(rows)
    out = RESULTS / f"compare_{args.a}_{args.b}.md"
    out.write_text(
        f"# Сравнение запусков `{args.a}` и `{args.b}`, часть {args.part}\n\n"
        f"Δ = {args.b} − {args.a}. Доверительные интервалы — парный бутстреп, {args.boot} выборок. "
        "Если интервал содержит 0, различие не значимо.\n\n"
        + table.to_markdown(index=False, floatfmt=".3f") + "\n",
        encoding="utf-8",
    )
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
