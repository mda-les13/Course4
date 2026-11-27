"""Разбор ошибок дообученной модели по группам решений (глава 3, раздел 3.3).

Берёт предсказания models/unixcoder_<run>/pred_test.csv (или pred_val.csv) и считает MAE и Спирмена
отдельно для групп: код обрезан по длине / не обрезан, компилируется / нет, по вердиктам.
Так видно, где модель ошибается и связано ли это с ограничением длины входа (512 токенов).

  python training/analyze_errors.py --run full1 --part test

Результат: results/unixcoder_<run>_errors.md
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
from transformers import AutoTokenizer

from data import RESULTS, evaluate, load_code, load_dataset
from labeling import CRITERIA
from train_lm import MODEL_NAME, MODELS


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_all")
    ap.add_argument("--run", default="full1")
    ap.add_argument("--part", default="test", choices=["val", "test"])
    ap.add_argument("--max-len", type=int, default=512)
    args = ap.parse_args()

    pred = pd.read_csv(MODELS / f"unixcoder_{args.run}" / f"pred_{args.part}.csv")
    df = load_dataset(args.name, with_code=False)
    df = df[df.s_id.isin(set(pred.s_id))].reset_index(drop=True)
    code = load_code(args.name, set(df.s_id))
    df["code"] = df.s_id.map(code)
    pred = df[["s_id"]].merge(pred, on="s_id", how="left")

    # Длина в токенах UniXcoder (без служебных токенов: <s> <encoder-only> </s> ... </s> — ещё 4)
    tok = AutoTokenizer.from_pretrained(MODEL_NAME)
    df["tokens"] = [len(x) for x in tok(df.code.tolist(), add_special_tokens=False)["input_ids"]]
    df["truncated"] = df.tokens > args.max_len - 4
    df["compiles"] = df.reliability.notna()

    groups = {
        "все": np.ones(len(df), bool),
        "не обрезан": ~df.truncated.to_numpy(),
        "обрезан": df.truncated.to_numpy(),
        "компилируется": df.compiles.to_numpy(),
        "не компилируется": ~df.compiles.to_numpy(),
    }
    for v, cnt in df.status.value_counts().items():
        if cnt >= 50:
            groups[f"вердикт: {v}"] = (df.status == v).to_numpy()

    rows = []
    for g, m in groups.items():
        ev = evaluate(df[m].reset_index(drop=True), pred[m].reset_index(drop=True)).set_index("criterion")
        row = {"группа": g, "n": int(m.sum())}
        for c in [*CRITERIA, "overall"]:
            row[f"MAE {c}"] = ev.loc[c, "MAE"]
        for c in [*CRITERIA, "overall"]:
            row[f"ρ {c}"] = ev.loc[c, "Spearman"]
        rows.append(row)
    table = pd.DataFrame(rows)

    # Средняя предсказанная корректность по вердиктам — различает ли модель классы вообще
    by_verdict = (pd.DataFrame({"verdict": df.status, "true": df.correctness, "pred": pred.correctness})
                  .groupby("verdict").agg(n=("true", "size"), true=("true", "mean"), pred=("pred", "mean"))
                  .sort_values("n", ascending=False))

    out = RESULTS / f"unixcoder_{args.run}_errors.md"
    out.write_text(
        f"# Разбор ошибок UniXcoder, запуск `{args.run}`, часть {args.part}\n\n"
        f"Длина входа {args.max_len} токенов; обрезано {df.truncated.mean():.1%} решений, "
        f"медиана длины {int(df.tokens.median())} токенов.\n\n"
        "## MAE и корреляция Спирмена по группам\n\n"
        + table.to_markdown(index=False, floatfmt=".3f")
        + "\n\n## Корректность по вердиктам: средняя метка и среднее предсказание\n\n"
        + by_verdict.to_markdown(floatfmt=".2f") + "\n",
        encoding="utf-8",
    )
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
