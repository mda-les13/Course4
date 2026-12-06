"""Рисунки для текста работы: схемы (2.1, 3.1, 4.1) и гистограммы оценок (2.2).

Схемы рисуются matplotlib-ом из описания блоков — чтобы их можно было перерисовать после правок без
графического редактора. Гистограммы строятся по реальной разметке data/processed/<name>_labels.csv.

  python training/make_figures.py            # все рисунки → thesis/figures/*.png
"""

from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from data import PROC, ROOT
from labeling import CRITERIA

OUT = ROOT / "thesis" / "figures"
BOX = "#e8f0f8"
EDGE = "#2a6fb0"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})


def flow(blocks: list[tuple[str, float, float]], arrows: list[tuple[int, int]], size: tuple[float, float],
         name: str, box_w: float = 2.6, box_h: float = 0.9, fontsize: float = 12) -> None:
    """Схема из блоков (текст, x центра, y центра) и стрелок (индекс начала, индекс конца).

    Размеры — в дюймах, рисунок вставляется в текст шириной 16,5 см (≈ 6,5 дюйма), то есть почти 1:1:
    fontsize — это реальный размер шрифта на странице (12 пт — читается так же, как основной текст).
    """
    fig, ax = plt.subplots(figsize=size)
    ax.set_xlim(0, size[0])
    ax.set_ylim(0, size[1])
    ax.axis("off")
    for text, x, y in blocks:
        ax.add_patch(FancyBboxPatch((x - box_w / 2, y - box_h / 2), box_w, box_h,
                                    boxstyle="round,pad=0.04", facecolor=BOX, edgecolor=EDGE, linewidth=1.4))
        ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, linespacing=1.25)
    for a, b in arrows:
        (_, x1, y1), (_, x2, y2) = blocks[a], blocks[b]
        # Стрелка от края блока до края блока — по горизонтали или по вертикали.
        if abs(x2 - x1) >= abs(y2 - y1):
            dx = box_w / 2 + 0.06
            start, end = (x1 + dx * (1 if x2 > x1 else -1), y1), (x2 - dx * (1 if x2 > x1 else -1), y2)
        else:
            dy = box_h / 2 + 0.06
            start, end = (x1, y1 + dy * (1 if y2 > y1 else -1)), (x2, y2 - dy * (1 if y2 > y1 else -1))
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=16, color="#333", linewidth=1.4))
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(OUT / name, dpi=250)
    plt.close(fig)


# Три колонки по 2,0 дюйма на холсте 6,6 дюйма — крупный шрифт без переполнения блоков.
COLS = (1.0, 3.3, 5.6)


def fig_pipeline() -> None:
    """Рисунок 2.1 — подготовка и разметка набора данных."""
    blocks = [
        ("Project CodeNet\n233 983 решения\nна C#", COLS[0], 2.55),
        ("prepare_codenet.py\nвыборка решений\nи вердиктов", COLS[1], 2.55),
        ("cq-analyze\n(Roslyn, StyleCop,\nNetAnalyzers)", COLS[2], 2.55),
        ("labeling.py\nоценки\nпо 4 критериям", COLS[2], 0.8),
        ("split.py\ntrain / val / test\nбез утечек", COLS[1], 0.8),
        ("Набор данных\n123 689\nрешений", COLS[0], 0.8),
    ]
    flow(blocks, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)], (6.6, 3.35), "fig2_1_pipeline.png",
         box_w=1.75, box_h=1.2, fontsize=12)


def fig_histograms(name: str) -> None:
    """Рисунок 2.2 — распределение оценок по критериям на размеченном наборе."""
    labels = pd.read_csv(PROC / f"{name}_labels.csv")
    cols = [*CRITERIA, "overall"]
    titles = {"correctness": "Корректность", "complexity": "Сложность", "style": "Стиль", "reliability": "Надёжность", "overall": "Итоговая"}
    fig, axes = plt.subplots(1, len(cols), figsize=(12, 2.8), sharey=False)
    for ax, c in zip(axes, cols):
        v = labels[c].dropna()
        ax.hist(v, bins=20, range=(0, 10), color=EDGE, alpha=0.85)
        ax.set_title(titles[c], fontsize=10)
        ax.set_xlim(0, 10)
        ax.set_xlabel("Оценка")
        ax.spines[["top", "right"]].set_visible(False)
        ax.ticklabel_format(axis="y", style="plain")
    axes[0].set_ylabel("Число решений")
    fig.tight_layout()
    fig.savefig(OUT / "fig2_2_histograms.png", dpi=200)
    plt.close(fig)


def fig_model() -> None:
    """Рисунок 3.1 — архитектура модели оценки кода."""
    blocks = [
        ("Код на C#", COLS[0], 2.55),
        ("Токенизатор\n(не более\n512 токенов)", COLS[1], 2.55),
        ("Кодировщик\nUniXcoder\n(12 слоёв)", COLS[2], 2.55),
        ("Усреднение\nпо токенам", COLS[2], 0.8),
        ("Линейный слой\n(4 выхода)", COLS[1], 0.8),
        ("4 оценки →\nитоговая\nпо формуле (2.5)", COLS[0], 0.8),
    ]
    flow(blocks, [(i, i + 1) for i in range(5)], (6.6, 3.35), "fig3_1_model.png", box_w=1.75, box_h=1.2, fontsize=13)


def fig_app() -> None:
    """Рисунок 4.1 — архитектура приложения."""
    blocks = [
        ("Браузер\n(страница\nоценки)", COLS[0], 2.45),
        ("ASP.NET Core\n/api/evaluate\n/api/format", COLS[1], 2.45),
        ("Анализатор\n(Roslyn, StyleCop,\nNetAnalyzers)", COLS[1], 0.75),
        ("Сервис\nпредсказаний\n(FastAPI)", COLS[2], 2.45),
        ("UniXcoder\n+ формула\nразметки", COLS[2], 0.75),
    ]
    flow(blocks, [(0, 1), (1, 2), (1, 3), (3, 4)], (6.6, 3.2), "fig4_1_app.png", box_w=1.75, box_h=1.15, fontsize=12)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="codenet_all")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    fig_pipeline()
    fig_histograms(args.name)
    fig_model()
    fig_app()
    print("Рисунки:", ", ".join(sorted(p.name for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
