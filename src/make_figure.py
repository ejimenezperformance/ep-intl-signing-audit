"""Field reliability figure (EP brand). Verdict is written next to each row,
never encoded by color alone; filled vs. hollow marker repeats it."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NAVY, GOLD, OFF, GRAY, INK = "#0B1B33", "#B8862A", "#F5F3EC", "#8A8F98", "#1E2530"

rel = pd.read_csv(ROOT / "output" / "field_reliability.csv").sort_values("pass_rate")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
fig, ax = plt.subplots(figsize=(10, 5.4), dpi=170)
fig.patch.set_facecolor(OFF)
ax.set_facecolor(OFF)

y = range(len(rel))
for yi, r in zip(y, rel.itertuples()):
    ax.plot([r.ci_low * 100, r.ci_high * 100], [yi, yi], color=NAVY, lw=2,
            solid_capstyle="round")
    filled = r.verdict == "RELIABLE"
    ax.scatter(r.pass_rate * 100, yi, s=70, zorder=3, color=NAVY if filled else OFF,
               edgecolor=NAVY, linewidth=2)
    ax.text(102, yi, f"{r.pass_rate*100:.0f}%  ·  {r.verdict}", va="center",
            fontsize=9.5, color=INK, fontweight="bold" if not filled else "normal")

ax.axvline(95, color=GOLD, lw=1.5, ls="--")
ax.text(95, len(rel) - 0.35, "95% bar", color=INK, fontsize=8.5, ha="center")
ax.set_yticks(list(y))
ax.set_yticklabels(rel.field, color=INK)
ax.set_xlim(0, 101.5)
ax.set_xlabel("Pass rate, with bootstrap 95% CI (%)", color=INK)
for s in ["top", "right", "left"]:
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(GRAY)
ax.tick_params(colors=INK, length=0)
ax.grid(axis="x", color=GRAY, alpha=0.25, lw=0.8)
ax.set_axisbelow(True)
fig.suptitle("Which fields of public international-signing data can a model trust?",
             x=0.02, ha="left", fontsize=13, fontweight="bold", color=NAVY)
fig.text(0.02, 0.905, "MLB Pipeline Top 50 signing trackers 2023–2026 (n = 200) checked "
         "against MLB Stats API and the Chadwick register  ·  Emerson Performance",
         fontsize=8.5, color=INK)
fig.subplots_adjust(left=0.33, right=0.80, top=0.84, bottom=0.12)
out = ROOT / "figures" / "field_reliability.png"
fig.savefig(out, facecolor=OFF)
print(out)
