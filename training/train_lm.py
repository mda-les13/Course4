"""Дообучение языковой модели UniXcoder на оценку кода по четырём критериям (глава 3).

Архитектура: кодировщик microsoft/unixcoder-base (RoBERTa, ~125 млн параметров) → усреднение скрытых состояний
по токенам → dropout → линейный слой на 4 выхода (корректность, сложность, стиль, надёжность). Цели делятся
на 10 (шкала 0–1), функция потерь — MSE с маской: надёжность у некомпилируемого кода не определена.
Итоговая оценка вычисляется из предсказанных критериев по формуле разметки — как у базовых методов.

Длинный код обрезается «по краям»: первые --head и последние (max_len − head) токенов. В олимпиадных
решениях начало часто занимает заготовка (using, ввод-вывод), а основная логика — в конце файла.

Рассчитано на видеокарту с 4 ГБ: fp16, градиентный чекпоинтинг, накопление градиентов, замороженные эмбеддинги
(эмбеддинги — 40 млн из 126 млн параметров; их градиенты и состояние Adam не помещались в память).

  # быстрый замер памяти и скорости
  python training/train_lm.py --max-steps 30 --run bench
  # обучение
  python training/train_lm.py --epochs 1 --train-limit 40000 --run u40k

Результаты: results/unixcoder_<run>.md/.json; веса — models/unixcoder_<run>/model.safetensors (в git не входят).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn
from safetensors.torch import save_model
from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

from data import RESULTS, ROOT, evaluate, load_code, load_dataset, overall_from_criteria
from labeling import CRITERIA

MODEL_NAME = "microsoft/unixcoder-base"  # 6 языков без C#; unixcoder-base-nine — ещё C, C++ и C# (D-017)
MODELS = ROOT / "models"


class CodeScorer(nn.Module):
    """Кодировщик UniXcoder + регрессионная голова на len(CRITERIA) выходов."""

    def __init__(self, name: str = MODEL_NAME, dropout: float = 0.1):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(name)
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Linear(self.encoder.config.hidden_size, len(CRITERIA))

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
        return self.head(self.dropout(pooled))


def encode(tokenizer, codes: list[str], max_len: int, head: int, chunk: int = 1000) -> list[np.ndarray]:
    """Токенизация в формате UniXcoder: <s> <encoder-only> </s> код </s>, обрезка «по краям».

    Порциями и в массивы int32 — чтобы не держать в памяти миллионы питоновских чисел.
    """
    prefix = [tokenizer.cls_token_id]
    enc_only = tokenizer.convert_tokens_to_ids("<encoder-only>")
    if enc_only is not None and enc_only != tokenizer.unk_token_id:
        prefix += [enc_only, tokenizer.sep_token_id]
    budget = max_len - len(prefix) - 1
    tail = budget - head
    out = []
    for i in range(0, len(codes), chunk):
        for ids in tokenizer(codes[i:i + chunk], add_special_tokens=False)["input_ids"]:
            if len(ids) > budget:
                ids = ids[:head] + ids[-tail:]
            out.append(np.array(prefix + ids + [tokenizer.sep_token_id], dtype=np.int32))
    return out


def batches(ids: list[list[int]], targets: np.ndarray | None, batch_size: int, pad_id: int, shuffle: bool, seed: int = 0):
    """Батчи с динамическим дополнением до самой длинной последовательности в батче."""
    order = list(range(len(ids)))
    if shuffle:
        random.Random(seed).shuffle(order)
    for i in range(0, len(order), batch_size):
        idx = order[i:i + batch_size]
        width = max(len(ids[j]) for j in idx)
        x = torch.full((len(idx), width), pad_id, dtype=torch.long)
        m = torch.zeros((len(idx), width), dtype=torch.long)
        for row, j in enumerate(idx):
            x[row, :len(ids[j])] = torch.from_numpy(ids[j].astype(np.int64))
            m[row, :len(ids[j])] = 1
        y = None if targets is None else torch.tensor(targets[idx], dtype=torch.float32)
        yield idx, x, m, y


def masked_mse(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    mask = ~torch.isnan(target)
    diff = torch.where(mask, pred.float() - torch.nan_to_num(target), torch.zeros_like(pred, dtype=torch.float32))
    return (diff ** 2).sum() / mask.sum().clamp(min=1)


@torch.no_grad()
def predict(model: CodeScorer, ids: list[list[int]], batch_size: int, pad_id: int, device: str) -> np.ndarray:
    model.eval()
    out = np.zeros((len(ids), len(CRITERIA)), dtype=np.float32)
    for idx, x, m, _ in batches(ids, None, batch_size, pad_id, shuffle=False):
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device == "cuda"):
            p = model(x.to(device), m.to(device))
        out[idx] = p.float().cpu().numpy() * 10
    model.train()
    return out


def to_frame(pred: np.ndarray, part: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame(np.clip(pred, 0, 10), columns=CRITERIA)
    df["reliability"] = np.where(part.reliability.notna(), df.reliability, np.nan)
    df["overall"] = overall_from_criteria(df)
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_all")
    ap.add_argument("--run", default="run")
    ap.add_argument("--model", default=MODEL_NAME, help="предобученная модель с Hugging Face")
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max-steps", type=int, default=0, help="остановиться после N шагов оптимизатора (замер)")
    ap.add_argument("--train-limit", type=int, default=0, help="случайная подвыборка train (0 — весь)")
    ap.add_argument("--eval-limit", type=int, default=0, help="ограничить val/test при оценке (0 — целиком)")
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--head", type=int, default=128, help="сколько токенов брать из начала длинного кода")
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--warmup", type=float, default=0.06)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-checkpointing", action="store_true")
    ap.add_argument("--train-embeddings", action="store_true", help="не замораживать эмбеддинги (нужно больше памяти)")
    ap.add_argument("--freeze-layers", type=int, default=0, help="заморозить N нижних слоёв кодировщика")
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    t0 = time.time()
    # Сначала выбираем решения, потом загружаем код только для них — экономия памяти.
    df = load_dataset(args.name, with_code=False)
    train = df[df.split == "train"]
    if args.train_limit:
        train = train.sample(n=min(args.train_limit, len(train)), random_state=args.seed)
    train = train.reset_index(drop=True)
    parts = {p: df[df.split == p].reset_index(drop=True) for p in ["val", "test"]}
    if args.eval_limit:
        parts = {p: d.sample(n=min(args.eval_limit, len(d)), random_state=args.seed).reset_index(drop=True)
                 for p, d in parts.items()}
    code = load_code(args.name, set(train.s_id) | set().union(*(set(d.s_id) for d in parts.values())))
    train["code"] = train.s_id.map(code)
    for d in parts.values():
        d["code"] = d.s_id.map(code)
    del df, code

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    train_ids = encode(tokenizer, train.code.tolist(), args.max_len, args.head)
    part_ids = {p: encode(tokenizer, d.code.tolist(), args.max_len, args.head) for p, d in parts.items()}
    targets = train[CRITERIA].to_numpy(dtype=np.float32) / 10
    train = train.drop(columns="code")
    parts = {p: d.drop(columns="code") for p, d in parts.items()}
    truncated = np.mean([len(x) >= args.max_len for x in train_ids])
    print(f"Данные за {time.time() - t0:.0f} с: train {len(train):,} (обрезано {truncated:.1%}), "
          f"val {len(parts['val']):,}, test {len(parts['test']):,}; устройство {device}")

    model = CodeScorer(args.model).to(device)
    if not args.no_checkpointing:
        model.encoder.gradient_checkpointing_enable()
    if not args.train_embeddings:
        model.encoder.embeddings.requires_grad_(False)
    for layer in model.encoder.encoder.layer[:args.freeze_layers]:
        layer.requires_grad_(False)
    trainable = [p for p in model.parameters() if p.requires_grad]
    print(f"Обучаемых параметров: {sum(p.numel() for p in trainable) / 1e6:.1f} млн "
          f"из {sum(p.numel() for p in model.parameters()) / 1e6:.1f} млн")
    optimizer = torch.optim.AdamW(trainable, lr=args.lr, weight_decay=0.01)
    steps_per_epoch = math.ceil(len(train_ids) / (args.batch_size * args.accum))
    total_steps = args.max_steps or max(1, int(steps_per_epoch * args.epochs))
    scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps * args.warmup), total_steps)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    pad_id = tokenizer.pad_token_id

    model.train()
    step, micro, running, seen = 0, 0, 0.0, 0
    logged = 0  # шаг последней записи в журнал: среднее считается по фактическому числу шагов
    t_train = time.time()
    epoch = 0
    while step < total_steps:
        for _, x, m, y in batches(train_ids, targets, args.batch_size, pad_id, shuffle=True, seed=args.seed + epoch):
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device == "cuda"):
                pred = model(x.to(device), m.to(device))
            loss = masked_mse(pred, y.to(device)) / args.accum
            scaler.scale(loss).backward()
            running += loss.item()
            micro += 1
            seen += len(y)
            if micro % args.accum == 0:
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                scheduler.step()
                step += 1
                if step % 50 == 0 or step == total_steps:
                    elapsed = time.time() - t_train
                    mem = torch.cuda.max_memory_allocated() / 2**30 if device == "cuda" else 0
                    print(f"шаг {step}/{total_steps}  loss {running / (step - logged):.4f}  {seen / elapsed:.1f} прим/с  "
                          f"GPU макс {mem:.2f} ГБ  осталось ~{(total_steps - step) * elapsed / step / 60:.0f} мин",
                          flush=True)
                    running, logged = 0.0, step
                if step >= total_steps:
                    break
        epoch += 1

    train_time = time.time() - t_train
    out_dir = MODELS / f"unixcoder_{args.run}"
    out_dir.mkdir(parents=True, exist_ok=True)
    # torch.save на Windows иногда пишет файл не до конца («unexpected pos ...») — используем safetensors.
    save_model(model, str(out_dir / "model.safetensors"))
    (out_dir / "args.json").write_text(json.dumps(vars(args), ensure_ascii=False, indent=1), encoding="utf-8")

    results = []
    for p, ids in part_ids.items():
        t_pred = time.time()
        pred = to_frame(predict(model, ids, args.batch_size * 4, pad_id, device), parts[p])
        speed = len(ids) / (time.time() - t_pred)
        pred.assign(s_id=parts[p].s_id).to_csv(out_dir / f"pred_{p}.csv", index=False)
        m = evaluate(parts[p], pred)
        m.insert(0, "part", p)
        results.append(m)
        print(f"{p}: предсказание {speed:.0f} прим/с")
    res = pd.concat(results, ignore_index=True)
    res.insert(0, "method", f"UniXcoder ({args.run})")

    RESULTS.mkdir(exist_ok=True)
    res.to_json(RESULTS / f"unixcoder_{args.run}.json", orient="records", force_ascii=False, indent=1)
    lines = [f"# UniXcoder, запуск `{args.run}`\n",
             f"Train {len(train):,} (обрезано по длине {truncated:.1%}), шагов {step}, эпох {args.epochs}, "
             f"обучение {train_time / 60:.0f} мин, max_len {args.max_len}, batch {args.batch_size}×{args.accum}, "
             f"lr {args.lr}. Val/test: {len(parts['val']):,} / {len(parts['test']):,}.\n"]
    for metric in ["MAE", "Spearman"]:
        t = res.pivot(index="part", columns="criterion", values=metric)[[*CRITERIA, "overall"]]
        lines.append(f"\n## {metric}\n")
        lines.append(t.to_markdown(floatfmt=".3f"))
    text = "\n".join(lines)
    (RESULTS / f"unixcoder_{args.run}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
