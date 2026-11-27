"""График функции потерь при дообучении по журналу train_lm.py (рисунок для раздела 3.2).

train_lm.py печатает строки вида «шаг 50/3543  loss 0.0457 ...». Скрипт извлекает их из сохранённого
вывода, пишет results/unixcoder_<run>_loss.csv и рисует results/unixcoder_<run>_loss.png.

  python training/plot_loss.py --log train_full1.log --run full1
  python training/plot_loss.py --run full1          # только перерисовать по готовому csv
"""

from __future__ import annotations

import argparse
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from data import RESULTS

LINE = re.compile(r"шаг (\d+)/\d+\s+loss ([\d.]+)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", default="full1")
    ap.add_argument("--log", help="файл с выводом train_lm.py; без него берётся готовый csv")
    args = ap.parse_args()

    csv = RESULTS / f"unixcoder_{args.run}_loss.csv"
    if args.log:
        with open(args.log, encoding="utf-8") as f:
            rows = [(int(m[1]), float(m[2])) for m in map(LINE.search, f) if m]
        pd.DataFrame(rows, columns=["step", "loss"]).to_csv(csv, index=False)
    df = pd.read_csv(csv)
    # В журналах до исправления train_lm.py последнее неполное окно делилось на 50 — отбрасываем его
    df = df[df.step % 50 == 0]

    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.plot(df.step, df.loss, color="#2a6fb0", linewidth=1.5)
    ax.set_xlabel("Шаг оптимизатора")
    ax.set_ylabel("MSE (оценки / 10)")
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTS / f"unixcoder_{args.run}_loss.png", dpi=200)
    print(df.iloc[[0, len(df) // 2, -1]].to_string(index=False))


if __name__ == "__main__":
    main()
