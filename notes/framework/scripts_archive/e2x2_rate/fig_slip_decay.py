"""Figure 8 of the frame-drops note (e2x2_frame_drops.md, Section 7.7; plan Section 74.7 and Figure 177 before
the move): the slip test's slips per second in spans after the streams
started, for the openings of 500 s and those of 1200 s on the E2x2 at 192 kHz under Linux, each with Garwood's 95 %
interval, and the decaying rate lam0 exp(-t / tau) that slip_runs_compare.py fitted to both from 20 s on. Data: the two
results files in research_records/e2x2_link/slip_test/ and the fit's decay_fit.json. With --control and --refit it also
draws the control run's openings of the note's Section 7.8 (linux_control/slip_results_control.jsonl) and the rate fitted to all
openings without the flag, the control's included (the fit "all without the flag" in linux_control/analysis.json from
slip_control_compare.py). The plot follows the plotting note (Arial, the palette, notes outside the axes, 600 dpi PNG
and PDF).

    python fig_slip_decay.py RESULTS_500S RESULTS_1200S DECAY_FIT_JSON [--control FILE --refit ANALYSIS_JSON]"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import chi2

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
SPANS = [(20, 50), (50, 100), (100, 200), (200, 300), (300, 400), (400, 500), (500, 600), (600, 800), (800, 1000),
         (1000, 1201)]  # spans after the streams started (s); wider ones late, where slips are few


def configure_plot_style():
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


def load(path):
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if "failed" in r:
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1][0]) < 0.1 and (s["frames"] - ev[-1][1]) % period == 0:
                continue
            ev.append([s["t_s"], s["frames"]])
        rows.append((r["recorded_from_s"], r["recorded_from_s"] + r["recorded_s"], [e[0] for e in ev]))
    return rows


def span_rates(rows):
    out = []
    for a, b in SPANS:
        x = sum(max(0.0, min(b, hi) - max(a, lo)) for lo, hi, _ in rows)
        if x < 0.9 * len(rows) * (b - a):  # a span the openings did not record nearly whole is left out
            continue
        n = sum(1 for _, _, ts in rows for t in ts if a <= t < b)
        lo_r = 0.0 if n == 0 else chi2.ppf(0.025, 2 * n) / 2 / x
        hi_r = chi2.ppf(0.975, 2 * n + 2) / 2 / x
        out.append(((a + b) / 2, a, b, n / x, lo_r, hi_r))
    return out


REFIT = "all without the flag: 500 s (64), 1200 s (20), control (8)"  # the fit of slip_control_compare.py drawn
Y_TOP = 16.0  # the rate axis's top with the control drawn (x 1e-3 per s); longer bars are named in the notes


def option(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def main():
    configure_plot_style()
    r500, r1200 = load(sys.argv[1]), load(sys.argv[2])
    fit = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    control = load(option("--control")) if option("--control") else None
    refit = json.loads(Path(option("--refit")).read_text(encoding="utf-8"))["fits"][REFIT] if option("--refit") else None
    fig = plt.figure(figsize=(4.2 + 2.6, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.6])
    notes.axis("off")
    runs = [(r500, COLORS["primary"], "o", "Openings of 500 s (64)", -8),
            (r1200, COLORS["warm_accent"], "s", "Openings of 1200 s (19)", 0)]
    if control is not None:
        runs.append((control, COLORS["cool_accent"], "^", f"Control, 500 s ({len(control)}; Section 7.8)", 8))
    clipped = []  # (label, span start, span end, upper bound) of bars beyond the axis, named in the notes
    for rows, color, marker, label, shift in runs:
        sr = span_rates(rows)
        clipped += [(label, a, b, q_hi) for _, a, b, _, _, q_hi in sr if control is not None and q_hi * 1e3 > Y_TOP]
        mid = np.array([m for m, *_ in sr]) + shift
        rate = np.array([q for *_, q, _, _ in sr]) * 1e3
        lo = np.array([q for *_, q, _ in sr]) * 1e3
        hi = np.array([q for *_, q in sr]) * 1e3
        ax.errorbar(mid, rate, yerr=[rate - lo, hi - rate], fmt=marker, color=color, markersize=3.5,
                    elinewidth=0.8, capsize=2, label=label)
    t = np.linspace(20, 1200, 400)
    ax.plot(t, fit["lam0_per_s"] * np.exp(-t / fit["tau_s"]) * 1e3, color=COLORS["neutral"], linewidth=1.5,
            linestyle=(0, (5, 2)), label=r"Fit $\lambda_0\,e^{-t/\tau}$, both runs")
    if refit is not None:
        ax.plot(t, refit["lam0_per_s"] * np.exp(-t / refit["tau_s"]) * 1e3, color=COLORS["neutral"], linewidth=1.5,
                label="Fit with the control and all\nopenings without the flag")
    ax.set_xlim(0, 1220)
    if control is not None:
        ax.set_ylim(0, Y_TOP)  # the control's few openings give bars too long for the others to be read
    else:
        ax.set_ylim(bottom=0)
    ax.set_xlabel(r"Time after the streams started, $t$ (s)")
    ax.set_ylabel(r"Slips per second ($\times 10^{-3}$)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    lines = [
        "Both runs: " + rf"$\tau = {fit['tau_s']:.0f}$ s ({fit['tau_lo_s']:.0f} to {fit['tau_hi_s']:.0f} s),",
        rf"$\lambda_0 = {fit['lam0_per_s'] * 1e3:.2f} \times 10^{{-3}}$ per s, {fit['events']} slips after "
        rf"{fit['from_s']:.0f} s,",
        "against a constant rate " + fmt_sci(fit["p_const"])]
    if refit is not None:
        lines += [
            "With the control: " + rf"$\tau = {refit['tau_s']:.0f}$ s ({refit['tau_lo_s']:.0f} to "
            rf"{refit['tau_hi_s']:.0f} s),",
            rf"$\lambda_0 = {refit['lam0_per_s'] * 1e3:.2f} \times 10^{{-3}}$ per s, {refit['events']} slips,",
            "against a constant rate " + fmt_sci(refit["p_const"])]
    lines.append("Bars: Garwood's 95 % intervals")
    for label, a, b, q_hi in clipped:
        lines.append(f"Bar beyond the axis: {label.split(',')[0].lower()}, {a:g} to {b:g} s, to "
                     rf"${q_hi * 1e3:.0f} \times 10^{{-3}}$")
    text = "\n".join(lines)
    notes.annotate(text, xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left",
                   va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    for ext, kw in ((".png", {"dpi": 600}), (".pdf", {})):
        fig.savefig(FIG / f"framework_e2x2_slip_decay{ext}", **kw)
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_slip_decay.png")


def fmt_sci(val, precision=1):
    """A number as a times ten to the b in mathtext (the plotting note's fmt_scientific), with p = in front."""
    exponent = int(np.floor(np.log10(abs(val)))) if val != 0 else 0
    coeff = val / (10 ** exponent)
    return rf"$p = {coeff:.{precision}f} \times 10^{{{exponent}}}$"


if __name__ == "__main__":
    main()
