"""Разбиение размеченного датасета на train / val / test без утечек.

Две возможные утечки:
  * задача — решения одной задачи похожи, модель может «запомнить» задачу (особенно для корректности);
  * автор — у одного участника во всех решениях часто один и тот же шаблон (ввод-вывод, утилиты),
    модель может «запомнить» стиль автора.

Режимы (--mode):
  problem — по задачам: все решения задачи в одной части; авторы пересекаются;
  author  — по авторам: все решения автора в одной части; задачи пересекаются;
  both    — задачи и авторы делятся на части независимо, остаются только решения, у которых задача и автор
            попали в одну и ту же часть. Утечек нет, но часть данных отбрасывается.

Пример:
  python training/split.py --name codenet_all --mode both

Вход:  data/processed/<name>_labels.csv
Выход: data/processed/<name>_split.csv (s_id, split) и отчёт <name>_split_report.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
PARTS = np.array(["train", "val", "test"])


def assign_groups(df: pd.DataFrame, key: str, fractions: tuple[float, float, float], seed: int) -> pd.Series:
    """Группы (задачи или авторы) перемешиваются и набираются в части, пока доля решений не достигнет нужной."""
    sizes = df.groupby(key).size().sample(frac=1.0, random_state=seed)
    bounds = np.cumsum(fractions)[:-1] * sizes.sum()
    midpoints = sizes.cumsum().to_numpy() - sizes.to_numpy() / 2
    part = pd.Series(PARTS[np.searchsorted(bounds, midpoints)], index=sizes.index)
    return df[key].map(part)


def leakage(df: pd.DataFrame) -> dict[str, float]:
    """Доля решений val/test, у которых задача или автор встречаются в train."""
    train = df[df.split == "train"]
    rest = df[df.split != "train"]
    return {
        "задача есть в train": rest.p_id.isin(set(train.p_id)).mean(),
        "автор есть в train": rest.u_id.isin(set(train.u_id)).mean(),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_all")
    ap.add_argument("--mode", choices=["problem", "author", "both"], default="both")
    ap.add_argument("--fractions", type=float, nargs=3, metavar=("TRAIN", "VAL", "TEST"),
                    help="доли частей по каждому измерению (по умолчанию 0.8 0.1 0.1; для both — 0.7 0.15 0.15)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    fractions = tuple(args.fractions or ((0.7, 0.15, 0.15) if args.mode == "both" else (0.8, 0.1, 0.1)))

    df = pd.read_csv(PROC / f"{args.name}_labels.csv")
    total = len(df)
    if args.mode == "problem":
        df["split"] = assign_groups(df, "p_id", fractions, args.seed)
    elif args.mode == "author":
        df["split"] = assign_groups(df, "u_id", fractions, args.seed)
    else:
        by_problem = assign_groups(df, "p_id", fractions, args.seed)
        by_author = assign_groups(df, "u_id", fractions, args.seed + 1)
        df = df[by_problem == by_author].assign(split=by_problem)

    lines = [f"# Разбиение `{args.name}`\n",
             f"Режим `{args.mode}`, доли {fractions}, seed {args.seed}.\n",
             f"Осталось решений: {len(df):,} из {total:,} ({len(df) / total:.1%}).\n",
             "Утечки (доля решений val/test): "
             + "; ".join(f"{k}: {v:.1%}" for k, v in leakage(df).items()) + ".\n"]

    stats = df.groupby("split").agg(
        решений=("s_id", "size"),
        задач=("p_id", "nunique"),
        авторов=("u_id", "nunique"),
        доля_Accepted=("status", lambda s: (s == "Accepted").mean()),
        корректность=("correctness", "mean"),
        сложность=("complexity", "mean"),
        стиль=("style", "mean"),
        надёжность=("reliability", "mean"),
        итог=("overall", "mean"),
    ).reindex(PARTS)
    lines.append(stats.to_markdown(floatfmt=".3f"))
    lines.append("\nСредние оценки в частях должны быть близки — тогда части сопоставимы.")

    df[["s_id", "split"]].to_csv(PROC / f"{args.name}_split.csv", index=False)
    text = "\n".join(lines)
    (PROC / f"{args.name}_split_report.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
