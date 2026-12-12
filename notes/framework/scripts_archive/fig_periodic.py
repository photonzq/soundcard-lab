"""Figures of the plan's section on the impulse methods' periodic excitations (framework_plan.md, Section 40).
  framework_periodic_average: one lead-in period, then P periods read one at a time, averaged frame by frame and
      divided on the period's own bins (chosen).
  framework_periodic_whole: the whole record of the train divided at once, as the sweeps are (replaced).
  framework_periodic_noise: the noise left on the response by each method against the measuring time, from the
      output of the check program engine_diagnostics/fra_periodic_checks.cpp (its table lines and its ratio checks),
      saved in engine_diagnostics/data/fra_periodic_checks_output.txt.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_periodic.py
"""
import re
from pathlib import Path

import flow_style
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
DATA = HERE / "engine_diagnostics" / "data" / "fra_periodic_checks_output.txt"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gen": ("Generator and output", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "dev": ("Device measured", COLORS["neutral"], "#FFFFFF", "-"),
    "cap": ("Capture", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "new": ("The run's processing", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "out": ("Result", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Signal",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Reference",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def averaged():
    d = Diagram(cols=5, rows=2, verdict="Chosen: a lead-in period, then the periods averaged and divided on their bins",
                verdict_kind="good", **GRID)
    d.block("gen", 0, 0, "Generator", ["lead-in period,", "then P periods"], role="gen")
    d.block("dev", 1, 0, "Device", ["settles in the", "lead-in period"], role="dev")
    d.block("cap", 2, 0, "Capture", ["one period", "at a time"], role="cap")
    d.block("mean", 3, 0, "Mean period", ["response and", "reference, frame", "by frame"], role="new")
    d.block("div", 4, 0, "Division", ["on the period's", "own bins"], role="new")
    d.block("ring", 2, 1, "Output ring", ["the stimulus", "as rendered"], role="gen")
    d.block("imp", 4, 1, "Impulse", ["one period", "long"], role="out")
    d.link("gen", "dev")
    d.link("dev", "cap")
    d.link("cap", "mean")
    d.link("mean", "div")
    d.link("gen", "ring", sa="b", sb="l", kind="control")
    d.link("ring", "mean", sa="r", sb="b", kind="control")
    d.link("div", "imp", sa="b", sb="t")
    return d


def whole_record():
    d = Diagram(cols=5, rows=1, verdict="Replaced: the whole record divided at once; its noise does not fall with P",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("gen", 0, 0, "Generator", ["P periods,", "no lead-in"], role="gen")
    d.block("dev", 1, 0, "Device", ["starts from", "rest"], role="dev")
    d.block("cap", 2, 0, "Capture", ["the whole", "record"], role="cap")
    d.block("div", 3, 0, "Division", ["of the whole", "record, padded"], role="new")
    d.block("imp", 4, 0, "Impulse", ["cut from the", "linear response"], role="out")
    d.link("gen", "dev")
    d.link("dev", "cap")
    d.link("cap", "div")
    d.link("div", "imp")
    return d


def noise_plot(path_stem):
    text = DATA.read_text(encoding="utf-8")
    rows = []
    for m in re.finditer(r"table: P (\d+), T ([\d.]+) s;.*?all ([\d.e+-]+) / ([\d.e+-]+) / ([\d.e+-]+)\)", text):
        rows.append(tuple(float(v) for v in m.groups()))
    ratios = {int(m.group(1)): float(m.group(2)) for m in re.finditer(
        r"periodic white noise, (\d+) period\(s\): rms error of H .*?\(ratio\): value ([\d.e+-]+)", text)}
    if not rows or any(int(r[0]) not in ratios for r in rows):
        raise SystemExit("the check's output lacks its table or its ratio lines")
    P = [int(r[0]) for r in rows]
    T = [r[1] for r in rows]
    avg = [r[2] for r in rows]
    pred = [r[2] / ratios[p] for r, p in zip(rows, P)]
    whole = [r[3] for r in rows]
    sweep = [r[4] for r in rows]

    flow_style.configure()
    plt.rcParams.update({  # the plotting guide's axes: ticks inside on all four sides, no legend frame
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.formatter.use_mathtext": True,
        "savefig.bbox": "tight"})
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    ax.plot(T, whole, color=COLORS["warm_accent"], lw=1.5, marker="s", ms=3.5, label="Whole record at once (before)")
    ax.plot(T, sweep, color=COLORS["cool_accent"], lw=1.5, marker="^", ms=3.5,
            label="Synchronized sweep, same length and rms")
    ax.plot(T, avg, color=COLORS["primary"], lw=0, marker="o", ms=4, label="Averaged periods")
    ax.plot(T, pred, color=COLORS["neutral"], lw=1.2, ls=(0, (4, 2)), label="Expected noise of the averaged periods")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Measuring time (s)")
    ax.set_ylabel("RMS error of the response")
    ax.set_ylim(1e-3, 0.15)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, handlelength=2.6)
    fig.savefig(path_stem.with_suffix(".png"), dpi=600)
    fig.savefig(path_stem.with_suffix(".pdf"))
    plt.close(fig)


DIAGRAMS = {"framework_periodic_average": averaged, "framework_periodic_whole": whole_record}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    noise_plot(FIG / "framework_periodic_noise")
    print("saved framework_periodic_noise")
    print("total layout problems:", total)
