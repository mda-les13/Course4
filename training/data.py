"""Загрузка размеченного и разбитого датасета для обучения и оценки моделей.

Общий модуль для базовых методов (baselines.py) и дообучения языковой модели: везде одни и те же
решения, метки и части train/val/test (D-012).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from labeling import CRITERIA, WEIGHTS, features_from_report

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RESULTS = ROOT / "results"


def load_code(name: str, ids: set[str]) -> dict[str, str]:
    """Код только для указанных решений (весь файл с кодом — ~0,9 ГБ, в память целиком не загружается)."""
    code = {}
    with (PROC / f"{name}.jsonl").open(encoding="utf-8") as f:
        for line in f:
            # Быстрая проверка id по началу строки, чтобы не разбирать JSON ненужных решений.
            start = line.find('"id": "') + 7
            if line[start:line.find('"', start)] in ids:
                r = json.loads(line)
                code[r["id"]] = r["code"]
    return code


def load_dataset(name: str = "codenet_all", with_code: bool = True, with_features: bool = False) -> pd.DataFrame:
    """Метки + часть разбиения (+ код, + признаки cq-analyze) для решений, попавших в разбиение."""
    labels = pd.read_csv(PROC / f"{name}_labels.csv")
    split = pd.read_csv(PROC / f"{name}_split.csv")
    df = labels.merge(split, on="s_id", how="inner", validate="one_to_one")
    ids = set(df.s_id)

    if with_code:
        code = load_code(name, ids)
        df["code"] = df.s_id.map(code)

    if with_features:
        rows = []
        with (PROC / f"{name}_metrics.jsonl").open(encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["id"] in ids:
                    feats = features_from_report(r)
                    feats.update({
                        "methods": r["methods"],
                        "cc_avg": r["complexity"]["avg"],
                        "halstead_volume": r["halstead"]["volume"],
                        "mi_avg": r["maintainabilityIndex"],
                        "mi_min": r["minMaintainabilityIndex"],
                        "syntax_errors": r["syntaxErrors"],
                        "compiler_errors": r["compilerErrors"],
                    })
                    rows.append(feats)
        feats = pd.DataFrame(rows).drop(columns=["error"]).rename(columns={"s_id": "s_id"})
        df = df.merge(feats, on="s_id", how="left", validate="one_to_one")

    return df


def overall_from_criteria(pred: pd.DataFrame) -> np.ndarray:
    """Итоговая оценка из оценок по критериям — та же формула, что в labeling.py (веса нормируются по доступным)."""
    w = np.stack([np.where(pred[c].notna(), WEIGHTS[c], 0.0) for c in CRITERIA], axis=1)
    v = np.nan_to_num(pred[CRITERIA].to_numpy(dtype=float))
    return (v * w).sum(axis=1) / w.sum(axis=1)


def evaluate(true: pd.DataFrame, pred: pd.DataFrame) -> pd.DataFrame:
    """MAE, RMSE и корреляция Спирмена по каждому критерию и итоговой оценке (пропуски в метках не считаются)."""
    from scipy.stats import spearmanr

    rows = []
    for c in [*CRITERIA, "overall"]:
        mask = true[c].notna().to_numpy()
        t = true[c].to_numpy(dtype=float)[mask]
        p = np.clip(pred[c].to_numpy(dtype=float)[mask], 0, 10)
        rows.append({
            "criterion": c,
            "n": int(mask.sum()),
            "MAE": float(np.mean(np.abs(t - p))),
            "RMSE": float(np.sqrt(np.mean((t - p) ** 2))),
            "Spearman": float(spearmanr(t, p).statistic) if np.std(p) > 0 and np.std(t) > 0 else float("nan"),
        })
    return pd.DataFrame(rows)
