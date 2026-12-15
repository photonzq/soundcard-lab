"""Figure 2 of hp_dsa_comparison.md: the SR785's capabilities of its Table 3, counted by area and by the mark in the
column "Here" (Built, Partly, Missing, Hardware), read from the note itself so that the figure cannot disagree with the
table. The same drawing as fig_hp_dsa_gaps.py (Figure 1, Table 1), in the style of the plotting guide
(python_plotting_guide_to_AI.md): Arial at 8 pt, its colours, ticks inside on all four sides, the legend outside the
data box.
Run:  python fig_sr785_gaps.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
NOTE = HERE.parent / "hp_dsa_comparison.md"
OUT = HERE.parent / "figures" / "sr785_gaps"

COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "grey_accent": "#6F6F6F",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
MARKS = [("Built", COLORS["cool_accent"]), ("Partly", COLORS["primary"]), ("Missing", COLORS["warm_accent"]),
         ("Hardware", COLORS["grey_accent"])]

rows = []
in_table = False
for line in NOTE.read_text(encoding="utf-8").splitlines():
    if line.startswith("| Area | SR785 capability"):
        in_table = True
        continue
    if in_table and line.startswith("|---"):
        continue
    if in_table and line.startswith("|"):
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append((cells[0], cells[3]))
    elif in_table:
        break
if not rows:
    raise SystemExit("Table 3 (header '| Area | SR785 capability') not found")
areas = list(dict.fromkeys(a for a, _ in rows))
counts = {a: {m: sum(1 for x, y in rows if x == a and y == m) for m, _ in MARKS} for a in areas}
unknown = [y for _, y in rows if y not in dict(MARKS)]
if unknown:
    raise SystemExit(f"marks the figure does not know: {unknown}")

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "axes.linewidth": 0.8,
    "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.facecolor": "white", "pdf.fonttype": 42})

fig, (ax, leg) = plt.subplots(1, 2, figsize=(5.6, 2.4), gridspec_kw={"width_ratios": [4.2, 1.4]},
                              constrained_layout=True)
y = list(range(len(areas)))[::-1]
left = [0] * len(areas)
for mark, color in MARKS:
    vals = [counts[a][mark] for a in areas]
    ax.barh(y, vals, left=left, color=color, height=0.6, label=f"{mark}")
    for yi, l, v in zip(y, left, vals):
        if v:
            ax.text(l + v / 2, yi, str(v), ha="center", va="center", color="white")
    left = [l + v for l, v in zip(left, vals)]
ax.set_yticks(y, areas)
ax.set_xlabel("Capabilities of the SR785 (count)")
ax.set_xlim(0, max(left) + 1)
leg.axis("off")
handles, labels = ax.get_legend_handles_labels()
leg.legend(handles, ["Built here", "Partly built", "Missing", "Decided by the hardware"], loc="upper left")
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT.with_suffix(".png"), dpi=600)
fig.savefig(OUT.with_suffix(".pdf"))
print({a: counts[a] for a in areas}, "rows", len(rows))
