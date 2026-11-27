"""Базовые методы для сравнения с языковой моделью (глава 3).

  B0  const           — среднее по train для каждого критерия (нижняя граница);
  B1  tfidf_ridge     — TF-IDF по токенам кода (1–2-граммы) + гребневая регрессия. На вход только текст кода,
                        как у языковой модели, — честная точка отсчёта;
  B2  metrics_gbm     — градиентный бустинг по метрикам cq-analyze. Для корректности — настоящий базовый метод;
                        для сложности, стиля и надёжности — «потолок»: метки этих критериев вычисляются из тех же
                        метрик, поэтому модель по сути восстанавливает формулу разметки (D-013).

Итоговая оценка у всех методов вычисляется из предсказанных критериев по формуле разметки.

  python training/baselines.py --name codenet_all

Результаты: results/baselines.md и results/baselines.json (коммитятся — это материал главы 3).
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge

from data import RESULTS, evaluate, load_dataset, overall_from_criteria
from labeling import CRITERIA

# Токены кода: идентификаторы, числа и отдельные символы-операторы (пробелы и форматирование теряются).
TOKEN_PATTERN = r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]"

METRIC_FEATURES = [
    "compiles", "code_lines", "methods", "cc_max", "cc_avg", "max_nesting", "max_method_lines",
    "max_method_tokens", "max_line_length", "style_rules", "style_per_100", "warn_per_100", "empty_catches",
    "halstead_volume", "mi_avg", "mi_min", "syntax_errors", "compiler_errors",
]


def fit_predict_per_criterion(make_model, x_train, train: pd.DataFrame, x_eval) -> pd.DataFrame:
    """Отдельная модель на каждый критерий; обучение только на примерах, где метка есть."""
    out = {}
    for c in CRITERIA:
        mask = train[c].notna().to_numpy()
        model = make_model()
        model.fit(x_train[mask], train[c].to_numpy()[mask])
        out[c] = model.predict(x_eval)
    return pd.DataFrame(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_all")
    ap.add_argument("--max-features", type=int, default=100_000)
    args = ap.parse_args()

    t0 = time.time()
    df = load_dataset(args.name, with_code=True, with_features=True)
    train = df[df.split == "train"].reset_index(drop=True)
    parts = {p: df[df.split == p].reset_index(drop=True) for p in ["val", "test"]}
    print(f"Загружено за {time.time() - t0:.0f} с: train {len(train):,}, val {len(parts['val']):,}, "
          f"test {len(parts['test']):,}")

    predictions: dict[str, dict[str, pd.DataFrame]] = {}

    # B0 — константа
    means = train[CRITERIA].mean()
    predictions["B0 const"] = {p: pd.DataFrame({c: np.full(len(d), means[c]) for c in CRITERIA})
                               for p, d in parts.items()}

    # B1 — TF-IDF + Ridge
    t0 = time.time()
    vec = TfidfVectorizer(token_pattern=TOKEN_PATTERN, lowercase=False, ngram_range=(1, 2),
                          max_features=args.max_features, min_df=3, sublinear_tf=True, dtype=np.float32)
    x_train = vec.fit_transform(train.code)
    x_parts = {p: vec.transform(d.code) for p, d in parts.items()}
    predictions["B1 tfidf_ridge"] = {
        p: fit_predict_per_criterion(lambda: Ridge(alpha=1.0), x_train, train, x) for p, x in x_parts.items()}
    print(f"B1 за {time.time() - t0:.0f} с (словарь {len(vec.vocabulary_):,})")

    # B2 — бустинг по метрикам
    t0 = time.time()
    f_train = train[METRIC_FEATURES].astype(float).to_numpy()
    predictions["B2 metrics_gbm"] = {
        p: fit_predict_per_criterion(lambda: HistGradientBoostingRegressor(max_iter=300, random_state=42),
                                     f_train, train, d[METRIC_FEATURES].astype(float).to_numpy())
        for p, d in parts.items()}
    print(f"B2 за {time.time() - t0:.0f} с")

    # Оценка
    results = []
    for method, by_part in predictions.items():
        for p, pred in by_part.items():
            pred = pred.copy()
            pred["overall"] = overall_from_criteria(pred.assign(
                reliability=np.where(parts[p].reliability.notna(), pred.reliability, np.nan)))
            m = evaluate(parts[p], pred)
            m.insert(0, "part", p)
            m.insert(0, "method", method)
            results.append(m)
    res = pd.concat(results, ignore_index=True)

    RESULTS.mkdir(exist_ok=True)
    res.to_json(RESULTS / "baselines.json", orient="records", force_ascii=False, indent=1)
    lines = ["# Базовые методы\n",
             f"Датасет `{args.name}`, разбиение D-012: train {len(train):,}, val {len(parts['val']):,}, "
             f"test {len(parts['test']):,}. Метрики считаются по шкале 0–10.\n"]
    for metric in ["MAE", "Spearman"]:
        for p in ["test", "val"]:
            t = res[res.part == p].pivot(index="method", columns="criterion", values=metric)[[*CRITERIA, "overall"]]
            lines.append(f"\n## {metric}, {p}\n")
            lines.append(t.to_markdown(floatfmt=".3f"))
    lines.append("\nB2 для сложности, стиля и надёжности — «потолок»: метки этих критериев вычисляются из тех же метрик.")
    text = "\n".join(lines)
    (RESULTS / "baselines.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
