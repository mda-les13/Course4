"""Подготовка выборки C#-решений из Project CodeNet для разметки утилитой cq-analyze.

Источник: зеркало CodeNet на Hugging Face (iNeil77/CodeNet, конфигурация C#), два parquet-файла
в data/raw/codenet_csharp/. Подробности — docs/dataset.md.

Выход:
  data/processed/<name>.jsonl     — {"id": s_id, "code": ...} — вход для cq-analyze --jsonl
  data/processed/<name>_meta.csv  — s_id, p_id, u_id, status, cpu_time, memory, code_size, date

Пример:
  python training/prepare_codenet.py --problems 50 --name codenet_p50
  python training/prepare_codenet.py --all --name codenet_all
  python training/prepare_codenet.py --stats-only
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "codenet_csharp"
OUT = ROOT / "data" / "processed"
META_COLUMNS = ["s_id", "p_id", "u_id", "status", "cpu_time", "memory", "code_size", "date"]


def load(columns: list[str] | None = None) -> pd.DataFrame:
    files = sorted(RAW.glob("*.parquet"))
    if not files:
        raise SystemExit(f"Нет parquet-файлов в {RAW}. См. docs/dataset.md — как скачать.")
    return pd.concat((pd.read_parquet(f, columns=columns) for f in files), ignore_index=True)


def print_stats(meta: pd.DataFrame) -> None:
    print(f"Решений: {len(meta):,}; задач: {meta.p_id.nunique():,}; авторов: {meta.u_id.nunique():,}")
    print("\nВердикты:")
    counts = meta.status.value_counts()
    for status, n in counts.items():
        print(f"  {status:<25} {n:>8,}  {n / len(meta):6.1%}")
    per_problem = meta.groupby("p_id").size()
    print(f"\nРешений на задачу: медиана {per_problem.median():.0f}, "
          f"среднее {per_problem.mean():.1f}, максимум {per_problem.max()}")


def select_problems(meta: pd.DataFrame, n: int, min_each: int, seed: int) -> list[str]:
    """Случайные задачи, у которых есть не меньше min_each принятых и min_each отклонённых решений."""
    accepted = meta.status.eq("Accepted")
    g = meta.assign(acc=accepted, rej=~accepted).groupby("p_id")[["acc", "rej"]].sum()
    eligible = g[(g.acc >= min_each) & (g.rej >= min_each)].index.to_series()
    if len(eligible) < n:
        print(f"Внимание: подходящих задач только {len(eligible)}, берём все.")
        n = len(eligible)
    return sorted(eligible.sample(n=n, random_state=seed).tolist())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--problems", type=int, default=50, help="сколько задач взять (по умолчанию 50)")
    ap.add_argument("--min-each", type=int, default=10,
                    help="минимум принятых и отклонённых решений у задачи (по умолчанию 10)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--name", default="codenet_p50", help="префикс выходных файлов")
    ap.add_argument("--stats-only", action="store_true", help="только статистика по всему датасету")
    ap.add_argument("--all", action="store_true", help="все задачи и все решения (без отбора)")
    args = ap.parse_args()

    meta = load(META_COLUMNS)
    print_stats(meta)
    if args.stats_only:
        return

    problems = sorted(meta.p_id.unique()) if args.all else select_problems(meta, args.problems, args.min_each, args.seed)
    subset_ids = set(meta.loc[meta.p_id.isin(problems), "s_id"])

    full = load(["s_id", "code"])
    full = full[full.s_id.isin(subset_ids)]
    sub_meta = meta[meta.s_id.isin(subset_ids)].sort_values(["p_id", "s_id"])
    code_by_id = dict(zip(full.s_id, full.code))

    OUT.mkdir(parents=True, exist_ok=True)
    jsonl_path = OUT / f"{args.name}.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as f:
        for s_id in sub_meta.s_id:
            f.write(json.dumps({"id": s_id, "code": code_by_id[s_id]}, ensure_ascii=False) + "\n")
    sub_meta.to_csv(OUT / f"{args.name}_meta.csv", index=False)

    print(f"\nВыбрано задач: {len(problems)}; решений: {len(sub_meta):,}")
    print(sub_meta.status.value_counts().to_string())
    print(f"\n-> {jsonl_path.relative_to(ROOT)}\n-> {(OUT / f'{args.name}_meta.csv').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
