"""Figure 15 of the frame-drops note (e2x2_frame_drops.md, Section 11.4): how many of the 80 Linux openings of 500 s
without the playback-first flag (the night's 64, the control's 8 and the capture-first start's 8) had 0, 1, 2, 3 or
4 and more later playback events (at or after 20 s), against the numbers two models fitted to the 100 openings of
500 s and longer predict: (i) one rate decaying in time since the stream started, lambda0 exp(-t/tau), the note's
Eq. (13); (ii) a constant rate lambda1 until an opening's first later event and a constant lambda2 after it. The
events, exposures, fits and count distributions come from review_check/stats_common.py and stats_models.py beside
this script (the same definitions as the project's slip_lattice.py and slip_runs_compare.py: steps within 0.1 s that
agree modulo the tone's period of 192 frames are one event, playback path unless an analog input holds a run of exact
zeros). The 1200-s run's numbers are printed and written in the notes panel. The plot follows the plotting note
(Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

Outputs: ../../figures/framework_e2x2_slip_state.png, which the note embeds, and the PDF in
../../research_records/e2x2_link/slip_test/local/figures/, which .gitignore keeps out of the repository.

    python fig_slip_state.py SLIP_TEST_DIR"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "review_check"))
import stats_common as sc  # noqa: E402
import stats_models as sm  # noqa: E402

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "e2x2_link" / "slip_test" / "local" / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}  # the plotting note's palette
LABELS = ["0", "1", "2", "3", "4+"]


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def table(rows, mi, mii):
    """Observed openings with 0..3 and 4+ later events, and the numbers models (i) and (ii) expect."""
    obs = np.zeros(5)
    exp_i, exp_ii = np.zeros(5), np.zeros(5)
    for o in rows:
        k = min(len(sc.later(o)), 4)
        obs[k] += 1
        a, b = max(sc.LATER_S, o["from"]), o["to"]
        exp_i += np.array(sm.count_dist(mi, a, b))
        exp_ii += np.array(sm.count_dist(mii, a, b))
    return obs, exp_i, exp_ii


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    style()
    runs = sc.load_runs(root)
    pool = sc.pooled(runs)  # the 100 openings of 500 s and longer without the flag (Table 13's last row)
    seg1, ev1 = sm.segments(pool, two_states=False)
    seg2, ev2 = sm.segments(pool, two_states=True)
    mi = sm.fit(seg1, ev1, [1])
    mii = sm.fit(seg2, ev2, [1, 2], free_beta=False)
    rows500 = runs["500s"] + runs["control"] + runs["capture_first"]
    obs, e_i, e_ii = table(rows500, mi, mii)
    o12, i12, ii12 = table(runs["1200s"], mi, mii)
    for lab, a, b, c in (("500 s (80 openings)", obs, e_i, e_ii), ("1200 s (20 openings)", o12, i12, ii12)):
        print(lab, "observed", a.astype(int).tolist(), "model (i)", np.round(b, 1).tolist(), "model (ii)",
              np.round(c, 1).tolist())
    print(f"model (i): lambda0 {mi['rates'][1]:.4e} per s, tau {1 / mi['beta']:.1f} s, log L {mi['ll']:.3f}; "
          f"model (ii): lambda1 {mii['rates'][1]:.4e}, lambda2 {mii['rates'][2]:.4e} per s, log L {mii['ll']:.3f}")

    fig = plt.figure(figsize=(4.2 + 2.3, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.3])
    notes.axis("off")
    x = np.arange(5)
    w = 0.27
    ax.bar(x - w, obs, w, color=COLORS["neutral"], label="Observed")
    ax.bar(x, e_i, w, color=COLORS["primary"], label="(i) One rate decaying in time")
    ax.bar(x + w, e_ii, w, color=COLORS["warm_accent"], label="(ii) One rate before the first\nlater slip, one after it")
    ax.set_xticks(x, LABELS)
    ax.set_xlabel("Later slips in one opening (from 20 s on)")
    ax.set_ylabel("Openings of 500 s")
    ax.set_ylim(0, 70)
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    lines = ["80 openings of 500 s, Linux,",
             "flag cleared; both models fitted",
             "to the 100 openings of 500 s",
             "and 1200 s (103 later slips).",
             f"(i): $\\tau$ = {1 / mi['beta']:.0f} s.",
             f"(ii): {1000 * mii['rates'][1]:.2f} per 1000 s before,",
             f"{1000 * mii['rates'][2]:.2f} per 1000 s after.",
             "1200 s (20 openings), 0 to 4+:",
             f"observed {', '.join(str(int(v)) for v in o12)};",
             f"(i) {', '.join(f'{v:.1f}' for v in i12)};",
             f"(ii) {', '.join(f'{v:.1f}' for v in ii12)}."]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_slip_state.png", dpi=600)
    fig.savefig(LOCAL / "framework_e2x2_slip_state.pdf")
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_slip_state.png", "and", LOCAL / "framework_e2x2_slip_state.pdf")


if __name__ == "__main__":
    main()
