"""Сервис предсказаний: дообученная языковая модель UniXcoder и формула разметки по отчёту cq-analyze (глава 4).

Веб-приложение (app/CodeQuality.Web) анализирует код утилитой на Roslyn и передаёт сюда код вместе с отчётом.
Сервис возвращает две группы оценок:
- model — оценки дообученной модели (основной результат работы, единственный источник оценки корректности);
- formula — оценки сложности, стиля и надёжности по формуле разметки (D-011) из отчёта анализатора, то есть
  то, чему модель обучалась; показываются для сравнения и объяснения оценки.

Код модели и формулы не дублируется — используются training/train_lm.py и training/labeling.py.

  .venv/Scripts/python -m uvicorn server:app --app-dir app/inference --port 8000
  переменные окружения: CQ_MODEL_DIR (по умолчанию models/unixcoder_full1), CQ_DEVICE (cuda / cpu)
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field
from safetensors.torch import load_model
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training"))

from labeling import CRITERIA, LABELING_VERSION, WEIGHTS, features_from_report, score  # noqa: E402
from train_lm import MODEL_NAME, CodeScorer, encode  # noqa: E402

MODEL_DIR = Path(os.environ.get("CQ_MODEL_DIR", ROOT / "models" / "unixcoder_full1"))
DEVICE = os.environ.get("CQ_DEVICE", "cuda" if torch.cuda.is_available() else "cpu")
MAX_LEN, HEAD = 512, 128  # как при обучении (args.json запуска full1)

# Какая предобученная модель лежит в основе — из параметров запуска (в старых запусках поля нет — unixcoder-base).
BASE_MODEL = json.loads((MODEL_DIR / "args.json").read_text(encoding="utf-8")).get("model", MODEL_NAME)
tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
model = CodeScorer(BASE_MODEL)
load_model(model, str(MODEL_DIR / "model.safetensors"))
model.to(DEVICE).eval()

app = FastAPI(title="Оценка качества C#-кода", version="1.0")


class ScoreRequest(BaseModel):
    code: str = Field(description="исходный код на C#")
    report: dict | None = Field(default=None, description="отчёт cq-analyze по этому коду (camelCase JSON)")


def overall(scores: dict[str, float | None]) -> float:
    """Итоговая оценка — взвешенное среднее по доступным критериям, как в формуле разметки."""
    pairs = [(WEIGHTS[c], v) for c, v in scores.items() if c in WEIGHTS and v is not None]
    return round(sum(w * v for w, v in pairs) / sum(w for w, _ in pairs), 2)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": MODEL_DIR.name, "baseModel": BASE_MODEL, "device": DEVICE,
            "labelingVersion": LABELING_VERSION}


@app.post("/score")
@torch.no_grad()
def score_code(req: ScoreRequest) -> dict:
    started = time.perf_counter()
    ids = encode(tokenizer, [req.code], MAX_LEN, HEAD)[0]
    n_tokens = len(tokenizer(req.code, add_special_tokens=False)["input_ids"])
    x = torch.tensor(ids, dtype=torch.long, device=DEVICE).unsqueeze(0)
    with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=DEVICE == "cuda"):
        pred = model(x, torch.ones_like(x)).float().cpu().numpy()[0] * 10
    pred = np.clip(pred, 0, 10)

    compiles = req.report.get("compiles", True) if req.report else True
    model_scores: dict[str, float | None] = {c: round(float(v), 2) for c, v in zip(CRITERIA, pred)}
    if not compiles:
        model_scores["reliability"] = None  # не определена для некомпилируемого кода — как при разметке
    model_scores["overall"] = overall(model_scores)

    formula = None
    if req.report and not req.report.get("error"):
        row = score(pd.DataFrame([features_from_report({"id": "input", **req.report})])).iloc[0]
        formula = {c: (None if pd.isna(row[c]) else float(row[c])) for c in CRITERIA if c != "correctness"}

    return {
        "model": model_scores,
        "formula": formula,
        "tokens": n_tokens,
        "truncated": n_tokens > MAX_LEN - 4,
        "elapsedMs": round((time.perf_counter() - started) * 1000, 1),
    }
