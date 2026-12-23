"""Figures 429 to 431 of plan Section 146, the curve fit over a band taken from the zoom.

Figure 429: the made-up response of fit_band_trial.py (two resonances, 300 Hz with Q 8 and 2.4 kHz with Q 6, a delay of
1 ms, SNR 60 dB) with the gateway's own fits (pzfit_check --reply, the dialog's defaults) over the bands 200 to 450 Hz
and 1.5 to 3.8 kHz, as the page would draw them: (a) the first fit picked, its band shaded, each fit dashed outside its
band; (b) the second fit picked, each fit drawn inside its band only.
Figure 430: the spread of the fitted resonance's frequency and Q over 40 noise draws, with the delay fitted, off or
entered, at SNR 60 and 40 dB, from fit_band_noise.py's draws (research_records/fit_band/local/band_noise_draws.json).
Figure 431: the design's parts and their sources (flow_style.py, whose layout check must pass).
The PNGs (600 dpi) go to notes/framework/figures, the PDFs to the ignored research_records/fit_band/local/.

Run:  python fig_fit_band.py PZFIT_CHECK
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fit_band_trial as trial  # noqa: E402
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "fit_band" / "local"
FONT_SIZE = 8.0
FIT_COLOURS = {"A": COLORS["warm_accent"], "B": COLORS["cool_accent"]}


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print(f"{name}: saved")


def example(exe):
    """Figure 429: the two fits of the made-up response as the page would draw them."""
    configure_plot_style()
    trial.SNR_DB = 60.0
    f, h, snr = trial.made_up(seed=146, delay=1e-3)
    fits = {}
    for name, f0, q in trial.TRUE:
        rep = trial.fit(exe, f, h, snr, trial.BANDS[name], "fitted", 0.0)
        assert rep.get("ok") and rep.get("why") == "good", rep.get("error") or rep.get("why")
        hm = np.asarray(rep["synth"]["re"], dtype=float) + 1j * np.asarray(rep["synth"]["im"], dtype=float)
        pair = min((r for r in rep["poles"] if r[1]), key=lambda r: abs(trial.natural(r)[0] - f0))
        fits[name] = (hm, trial.natural(pair))
        print(f"fit {name}: f0 {fits[name][1][0]:.2f} Hz, Q {fits[name][1][1]:.3f}")
    db = lambda x: 20 * np.log10(np.abs(x))
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.75), sharey=True, constrained_layout=True)
    for k, (ax, picked, outside) in enumerate(zip(axes, ("A", "B"), (True, False))):
        lo, hi = trial.BANDS[picked]
        ax.axvspan(lo, hi, color=_tint(FIT_COLOURS[picked], 0.80), zorder=0, linewidth=0)
        ax.semilogx(f, db(h), color=COLORS["neutral"], linewidth=1.0, zorder=2)
        for name, (hm, _) in fits.items():
            b0, b1 = trial.BANDS[name]
            inside = (f >= b0) & (f <= b1)
            ax.semilogx(f[inside], db(hm[inside]), color=FIT_COLOURS[name], linewidth=2.0, zorder=3)
            if outside:
                for part in (f <= b0, f >= b1):
                    ax.semilogx(f[part], db(hm[part]), color=FIT_COLOURS[name], linewidth=1.2,
                                linestyle=(0, (4, 2)), zorder=3)
        ax.set_xlim(10, 20000)
        ax.set_ylim(-100, 30)
        ax.set_xlabel(r"Frequency, $f$ (Hz)")
        ax.set_title(("(a) Fit A picked, each fit dashed outside its band" if outside else
                      "(b) Fit B picked, each fit inside its band only"), loc="left")
    axes[0].set_ylabel(r"Gain, $|H|$ (dB re FS/FS)")
    (fa0, qa), (fb0, qb) = fits["A"][1], fits["B"][1]
    handles = [Line2D([], [], color=COLORS["neutral"], linewidth=1.0, label="Made-up measurement"),
               Line2D([], [], color=FIT_COLOURS["A"], linewidth=2.0,
                      label=rf"Fit A, 200 to 450 Hz: $f_0$ {fa0:.1f} Hz, $Q$ {qa:.2f}"),
               Line2D([], [], color=FIT_COLOURS["B"], linewidth=2.0,
                      label=rf"Fit B, 1.5 to 3.8 kHz: $f_0$ {fb0:.0f} Hz, $Q$ {qb:.2f}"),
               Patch(color=_tint(COLORS["neutral"], 0.82), label="The band of the fit picked, in its colour")]
    fig.legend(handles=handles, loc="outside lower center", ncol=2)
    save(fig, "framework_fit_band_example")


def noise():
    """Figure 430: the spread of the fitted f0 and Q per delay setting, band and SNR."""
    configure_plot_style()
    data = json.loads((LOCAL / "band_noise_draws.json").read_text(encoding="utf-8"))
    groups = [(snr, name) for name in ("A", "B") for snr in ("60", "40")]
    modes = [("entered", "Delay entered (known)", COLORS["cool_accent"]),
             ("fitted", "Delay fitted (the default)", COLORS["primary"]),
             ("none", "Delay off", COLORS["warm_accent"])]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.6), constrained_layout=True)
    width = 0.26
    for ax, key, label, title in zip(axes, ("f0_sd", "q_sd"), (r"Spread of $f_0$ (% of the true $f_0$)",
                                                               r"Spread of $Q$ (% of the true $Q$)"),
                                     ("(a) The resonance's frequency", "(b) Its Q")):
        ax.set_title(title, loc="left")
        for j, (mode, _, colour) in enumerate(modes):
            vals = [data[f"{snr} {name} {mode}"]["summary"][key] for snr, name in groups]
            ax.bar(np.arange(len(groups)) + (j - 1) * width, vals, width, color=colour, edgecolor="none")
        ax.set_yscale("log")
        ax.set_xticks(np.arange(len(groups)))
        ax.set_xticklabels([f"{name}\n{snr} dB" for snr, name in groups])
        ax.set_ylabel(label)
        ax.set_xlabel("Resonance and SNR")
    handles = [Patch(color=c, label=t) for _, t, c in modes]
    fig.legend(handles=handles, loc="outside lower center", ncol=3)
    save(fig, "framework_fit_band_noise")


def flow():
    """Figure 431: the parts of the design and where each comes from."""
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "page": ("The FRA page as it is", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("The fit's data",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("A choice or a view",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, cell_w=1.16, cell_h=0.84, gap_x=0.30, gap_y=0.44, legend_rows=1, legend_ncol=4,
                verdict="Open: the band from the zoom, several fits in the list, each band shown; five cases",
                verdict_kind="open")
    d.block("zoom", 0, 0, "Zoom", ["a rectangle over", "the plots: the", "frequency view"], role="page")
    d.block("view", 1, 0, "From the view", ["the region's ends", "from the zoomed", "view, in Hz"], role="new")
    d.block("fit", 2, 0, "Fit", ["the gateway fits", "the points in the", "band only"], role="page")
    d.block("add", 3, 0, "Add to the list", ["an entry with its", "table and band,", "named by its band"],
            role="new")
    d.block("list", 4, 0, "The list", ["shown as a trace;", "Ref, Save, Delete;", "one picked last"], role="page")
    d.block("undo", 0, 1, "Undo, Home", ["the view before", "or the whole span,", "the fits kept"], role="page")
    d.block("outside", 3, 1, "Outside its band", ["each fit dashed", "there, or not", "drawn at all"], role="new")
    d.block("plots", 4, 1, "The plots", ["the picked fit's", "band shaded: gain,", "phase, delay"], role="new")
    d.link("zoom", "view")
    d.link("view", "fit")
    d.link("fit", "add")
    d.link("add", "list")
    d.link("zoom", "undo", sa="b", sb="t", kind="control")
    d.link("list", "plots", sa="b", sb="t")
    d.link("outside", "plots", kind="control")
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"framework_fit_band_flow: {len(problems)} layout problems")
    save(d.fig, "framework_fit_band_flow")


def main():
    which = sys.argv[2:] or ["example", "noise", "flow"]
    if "example" in which:
        example(sys.argv[1])
    if "noise" in which:
        noise()
    if "flow" in which:
        flow()


if __name__ == "__main__":
    main()
