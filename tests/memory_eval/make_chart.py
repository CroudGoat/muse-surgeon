#!/usr/bin/env python3
"""MuseMemoryEval Tier 3 v2 — white background.
Baseline = baseline_stream (entries + Stream fallback). Original baseline arm removed.
Surgeon = surgeon_lookup.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.patches import Patch
import numpy as np

plt.rcParams["font.family"] = "Noto Sans CJK JP"
SERIF = "Noto Serif CJK JP"

BG = "#FFFFFF"
INK = "#141414"
MUTED = "#8A8A84"
LINE = "#D9D9D4"
BASE_C = "#B9B9B1"
SURG_C = "#C8A24A"
ARMS = ["Baseline", "Surgeon"]
COLORS = [BASE_C, SURG_C]

# Tier 3 adversarial v2 (RESULTS.md)
ACC = [0.72, 0.86]  # baseline_stream, surgeon_lookup
TOKENS = {  # Packet, Surface, Storage
    "Baseline": [160.4, 544, 1804],
    "Surgeon": [101.0, 161, 335],
}
CAT_LABELS = ["Precise\nday", "Duration", "Counting", "Multi-\nhop", "One-off", "Gist", "Trap", "Negation"]
CAT_BASE = [5/6, 1/6, 3/5, 4/8, 7/8, 4/5, 6/6, 6/6]
CAT_SURG = [6/6, 3/6, 4/5, 7/8, 6/8, 5/5, 6/6, 6/6]

fig = plt.figure(figsize=(15, 7.6), dpi=200)
fig.patch.set_facecolor(BG)

# Header
fig.text(0.045, 0.93, "Base vs Surgeon on MuseMemoryEval", fontsize=27, color=INK,
         fontfamily=SERIF, fontweight="bold", va="center")
fig.text(0.045, 0.875, "Tier 3 — Adversarial v2  ·  50 questions  ·  LLM answerer",
         fontsize=12.5, color=MUTED, va="center")
legend = [Patch(facecolor=BASE_C, label="Baseline"),
          Patch(facecolor=SURG_C, label="Surgeon")]
fig.legend(handles=legend, loc="upper right", bbox_to_anchor=(0.965, 0.965),
           frameon=False, fontsize=12.5, handlelength=1.2, handleheight=1.2,
           labelcolor=INK)

gs = gridspec.GridSpec(1, 3, width_ratios=[1.0, 1.55, 2.3], wspace=0.28,
                       left=0.045, right=0.965, top=0.80, bottom=0.16)

def style_ax(ax, title):
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_color(LINE); s.set_linewidth(0.8)
    ax.tick_params(colors=MUTED, labelsize=10.5)
    ax.set_title(title, color=INK, fontsize=14, fontfamily=SERIF, pad=12, loc="left")
    ax.grid(axis="y", color=LINE, lw=0.5, alpha=0.7)
    ax.set_axisbelow(True)

# Panel 1: Accuracy
ax = fig.add_subplot(gs[0])
style_ax(ax, "Accuracy")
x = np.arange(2)
ax.bar(x, ACC, width=0.52, color=COLORS)
ax.set_ylim(0, 1.0)
ax.set_xticks(x); ax.set_xticklabels(ARMS, color=INK, fontsize=11.5)
ax.set_yticks([0, .25, .5, .75, 1.0])
ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
for xi, v in zip(x, ACC):
    ax.text(xi, v + 0.025, f"{v:.2f}", ha="center", fontsize=13.5,
            color=INK, fontweight="bold")

# Panel 2: Token efficiency
ax = fig.add_subplot(gs[1])
style_ax(ax, "Token efficiency  (lower is better)")
groups = ["Packet\n(avg / question)", "Surface", "Storage"]
xg = np.arange(3); w = 0.34
for i, arm in enumerate(ARMS):
    vals = TOKENS[arm]
    bars = ax.bar(xg + (i - 0.5) * w, vals, width=w, color=COLORS[i], label=arm)
    for xi, v in zip(xg + (i - 0.5) * w, vals):
        label = f"{v:.1f}" if v < 200 and v != int(v) else f"{v:,.0f}"
        ax.text(xi, v + 55, label, ha="center", fontsize=10.5, color=INK,
                fontweight="bold")
ax.set_ylim(0, 2050)
ax.set_xticks(xg); ax.set_xticklabels(groups, color=INK, fontsize=10.5)
ax.set_yticks([0, 500, 1000, 1500, 2000])
ax.set_yticklabels(["0", "500", "1,000", "1,500", "2,000"])

# Panel 3: Accuracy by category
ax = fig.add_subplot(gs[2])
style_ax(ax, "Accuracy by category")
xg = np.arange(len(CAT_LABELS)); w = 0.36
ax.bar(xg - w/2, CAT_BASE, width=w, color=BASE_C)
ax.bar(xg + w/2, CAT_SURG, width=w, color=SURG_C)
ax.set_ylim(0, 1.0)
ax.set_xticks(xg); ax.set_xticklabels(CAT_LABELS, color=INK, fontsize=10)
ax.set_yticks([0, .25, .5, .75, 1.0])
ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])

# Footnote
fig.text(0.045, 0.055,
         "McNemar exact test (Baseline vs Surgeon):  b = 3,  c = 10,  p = 0.092 — not significant at .05.",
         fontsize=11, color=MUTED, va="center")
fig.text(0.045, 0.022,
         "Baseline = consolidated entries + Stream fallback.  Surgeon = claim ledger with lookup.  "
         "Storage counts statement text only; ledger JSON overhead excluded.",
         fontsize=11, color=MUTED, va="center")

import os
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chart_tier3_v2.png")
fig.savefig(out, facecolor=BG)
print("saved", out)
