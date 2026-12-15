#!/usr/bin/env python
"""Draws the design diagram (browser -> Flask route -> inference module -> model) to docs/design_diagram.png.

Run from the repository root:  python scripts/make_diagram.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "design_diagram.png"

BLUE, GREEN, ORANGE, GREY = "#dbe7fb", "#e1f2e6", "#fdebd0", "#eceff3"
EDGE = "#3b4658"

fig, ax = plt.subplots(figsize=(10.6, 6.6), dpi=200)
ax.set_xlim(0, 10.6)
ax.set_ylim(0, 6.6)
ax.axis("off")


def layer(y, h, title):
    ax.add_patch(FancyBboxPatch((0.1, y), 10.4, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc="#fafbfc", ec="#c5ccd8", lw=1))
    ax.text(0.45, y + h / 2, title, fontsize=9.5, fontweight="bold", color="#5a6270", va="center", ha="center",
            rotation=90, linespacing=1.3)


def box(x, y, w, h, text, fc, size=8.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1", fc=fc, ec=EDGE, lw=1.1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, linespacing=1.35)


def arrow(x, y1, y2, label=None):
    ax.annotate("", xy=(x, y2), xytext=(x, y1), arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.4, shrinkA=0, shrinkB=0))
    if label:
        ax.text(x + 0.1, (y1 + y2) / 2, label, fontsize=8.3, color="#2b3342", ha="left", va="center", style="italic")


# four layers (left band = layer name)
layer(5.45, 1.05, "Browser")
layer(3.95, 1.1, "Flask\napp.py")
layer(2.0, 1.75, "Inference\nsrc/")
layer(0.1, 1.55, "Exported\nmodel/")

# 1 browser
box(1.0, 5.57, 3.7, 0.8, "Input form (HTML/CSS)\nthe user types a customer message", BLUE)
box(5.5, 5.57, 4.0, 0.8, "Result page\nintent, domain, confidence, top 3,\nor 'Not sure: escalate to a human agent'", BLUE, size=8.5)
# 2 flask
box(1.0, 4.07, 3.7, 0.8, "POST /   read the message\nvalidate: empty, too long, no words", GREEN)
box(5.5, 4.07, 4.0, 0.8, "router.predict(message)\nrender_template('index.html')", GREEN)
# 3 inference
box(1.0, 2.35, 2.9, 1.1, "preprocessing.py\nstrip, lower-case,\ntokenise (max_length)", ORANGE, size=8.6)
box(4.2, 2.35, 2.9, 1.1, "model.py\nDistilBERT + classification\nhead (eval mode, CPU)", ORANGE, size=8.6)
box(7.4, 2.35, 2.9, 1.1, "decision rule (inference.py)\nsoftmax(logits / T);\nescalate if max p < threshold", ORANGE, size=8.4)
ax.text(3.2, 3.6, "loaded once at start-up  ·  CPU only  ·  no internet", fontsize=8.3, style="italic", color="#5a6270", va="center")
# 4 exported files, each under the module that reads it
box(1.0, 0.25, 2.9, 1.1, "tokenizer/\n(vocabulary files)", GREY, size=8.6)
box(4.2, 0.25, 1.4, 1.1, "hf_config/\n(architecture)", GREY, size=8.3)
box(5.7, 0.25, 1.4, 1.1, "best_model.pth\n(weights)", GREY, size=8.3)
box(7.4, 0.25, 1.4, 1.1, "classes.json\n(label order)", GREY, size=8.3)
box(8.9, 0.25, 1.4, 1.1, "config.json\n(max_length,\nT, threshold)", GREY, size=8.1)

# request goes down, response comes up
arrow(2.45, 5.57, 4.87, "message")
arrow(2.45, 4.07, 3.45, "text")
ax.annotate("", xy=(4.2, 2.9), xytext=(3.9, 2.9), arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.4))
ax.annotate("", xy=(7.4, 2.9), xytext=(7.1, 2.9), arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.4))
arrow(8.85, 3.45, 4.07, "result")
arrow(7.5, 4.87, 5.57, "HTML")
# files feed the modules (read once, at start-up)
for x, label in [(2.45, None), (4.9, None), (6.4, None), (8.1, None), (9.6, None)]:
    top_target = 2.35
    arrow(x, 1.35, top_target)

fig.savefig(OUT, bbox_inches="tight", facecolor="white")
print("Saved", OUT)
