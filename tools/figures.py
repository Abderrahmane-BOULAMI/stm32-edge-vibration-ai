"""Figures du README : signature de chaque état et matrice de confusion du réseau int8."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import evai_ref as R  # noqa: E402
import simulate as S  # noqa: E402

BG, PANEL, RULE, INK, INK2 = "#0c1217", "#131b22", "#243340", "#e4ecf1", "#93a7b4"
COLORS = ["#3ddc97", "#f5a524", "#ff8a4c", "#ff5d73", "#e9d24a", "#b18cff"]
NAMES = S.LABELS_FR + ["Défaut inconnu (pale)"]


def style(ax):
    ax.set_facecolor(PANEL)
    for s in ax.spines.values():
        s.set_color(RULE)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(color=RULE, lw=0.6, alpha=0.8)


def signatures(out: Path) -> None:
    rng = np.random.default_rng(3)
    fig, axes = plt.subplots(2, 6, figsize=(15, 4.6), facecolor=BG, gridspec_kw={"height_ratios": [1, 1.2]})
    for k, kind in enumerate(S.CLASSES + [S.UNKNOWN]):
        x = S.window(kind, rng, severity=0.8) - 1.0
        t = np.arange(256) / S.FS * 1000
        ax = axes[0, k]
        style(ax)
        ax.plot(t, x[:256] * 1000, color=COLORS[k], lw=1.1)
        ax.set_title(NAMES[k], color=INK, fontsize=10.5, loc="left")
        ax.set_xlabel("ms", color=INK2, fontsize=8)
        feats = R.features(np.stack([S.to_raw(S.window(kind, rng, severity=0.8)) for _ in range(40)]))
        bands = feats[:, 5:37].mean(axis=0)
        ax = axes[1, k]
        style(ax)
        centers = (np.arange(32) * 8 + 4) * S.FS / S.N
        ax.bar(centers, bands - bands.min() + 0.2, width=22, color=COLORS[k], alpha=0.9)
        ax.set_xlabel("Hz", color=INK2, fontsize=8)
        ax.set_yticks([])
    axes[0, 0].set_ylabel("accélération (mg)", color=INK2, fontsize=8)
    axes[1, 0].set_ylabel("énergie par bande (log)", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=150, facecolor=BG)


def confusion(out: Path) -> None:
    m = json.loads((ROOT / "artifacts" / "metrics.json").read_text(encoding="utf-8"))
    cm = np.array(m["confusion_int8"])
    fig, ax = plt.subplots(figsize=(6.2, 5.2), facecolor=BG)
    ax.set_facecolor(PANEL)
    ax.imshow(cm / cm.sum(axis=1, keepdims=True), cmap="viridis", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=11, color=INK if i != j else "#0c1217")
    ax.set_xticks(range(5), S.LABELS_FR, rotation=30, ha="right", color=INK2, fontsize=9)
    ax.set_yticks(range(5), S.LABELS_FR, color=INK2, fontsize=9)
    ax.set_xlabel("prédit par le réseau int8", color=INK2)
    ax.set_ylabel("état réel", color=INK2)
    ax.set_title(f"{m['accuracy_int8'] * 100:.1f} % de bonnes réponses sur {m['test_windows']} fenêtres",
                 color=INK, fontsize=11, loc="left")
    for s in ax.spines.values():
        s.set_color(RULE)
    fig.tight_layout()
    fig.savefig(out, dpi=150, facecolor=BG)


if __name__ == "__main__":
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    signatures(docs / "signatures.png")
    confusion(docs / "confusion.png")
    print("docs/signatures.png, docs/confusion.png")
