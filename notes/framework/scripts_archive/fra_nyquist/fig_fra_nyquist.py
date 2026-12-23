"""Figures of plan Section 144: a Nyquist pop-up for the FRA page.

  framework_fra_nyquist_flow: what the pop-up would draw and where each part comes from in the page as it is (the
      history's shown measurements, the 1k Norm switch, the reference, the curve fit, the loop margins), with
      flow_style.py, whose layout check must pass.
  framework_fra_nyquist_example: the E2x2 loop measured on the FRA page and its automatic fit
      (frontend/examples/fra_loopback_e2x2.py), (a) as the Loop plot panel draws it with Range on All points, whose view
      reaches at least +-1.32 so that the unit circle and the critical point show, and (b) as the pop-up would draw it
      with the view fitted to the curves, the fit's response and marks at each decade of frequency.
  framework_fra_nyquist_colour: the same measurement coloured by frequency, as the pop-up's option would draw
      it (Section 144.4): each segment in the colour of its frequency on a logarithmic scale through viridis,
      one of the colour maps the pages already hold (frontend/web/colormaps.js), with the scale beside the
      plot and the marks at each decade.

PNGs at 600 dpi go to ../figures/, PDFs with editable text to ../research_records/fra_nyquist/local/, which git does
not keep. The example's numbers are printed. Run:  python fig_fra_nyquist.py
"""
import runpy
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)
from matplotlib.ticker import ScalarFormatter  # noqa: E402

ROOT = HERE.parents[3]
FIG = HERE.parents[1] / "figures"
LOCAL = HERE.parents[1] / "research_records" / "fra_nyquist" / "local"
EXAMPLE = ROOT / "frontend" / "examples" / "fra_loopback_e2x2.py"

FONT_SIZE = 8.0
LINEWIDTH = 1.5


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print(f"{name}: saved")


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "page": ("The FRA page as it is", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("New for the pop-up", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, cell_w=1.16, cell_h=0.84, gap_x=0.30, gap_y=0.44, legend_rows=1, legend_ncol=4,
                verdict="Open: a pop-up that draws what the page already holds; nothing new from the gateway",
                verdict_kind="open")
    d.block("hist", 0, 0, "History", ["the measurements", "shown, their", "colours"], role="page")
    d.block("norm", 1, 0, "1k Norm", ["each measurement's", "gain as the switch", "shows it"], role="page")
    d.block("ref", 2, 0, "Ref", ["each relative to", "the reference", "when one is marked"], role="page")
    d.block("reim", 3, 0, "Re and Im", ["of every point,", "from its gain", "and phase"], role="new")
    d.block("pop", 4, 0, "Nyquist pop-up", ["equal scales, Range,", "zoom, frequency", "marks, readout"], role="new")
    d.block("fit", 3, 1, "Curve fit", ["the response of the", "fit of the one", "picked last"], role="page")
    d.block("margins", 4, 1, "Loop margins", ["the critical point:", "-1, or +1 when", "unstable at 0 deg"],
            role="page")
    d.link("hist", "norm")
    d.link("norm", "ref")
    d.link("ref", "reim")
    d.link("reim", "pop")
    d.link("fit", "reim", sa="t", sb="b")
    d.link("margins", "pop", sa="t", sb="b", kind="control")
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"framework_fra_nyquist_flow: {len(problems)} layout problems")
    save(d.fig, "framework_fra_nyquist_flow")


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


def at_frequency(f, h, fd):
    """H at the frequency fd, interpolated against log f between the two measured points around it."""
    i = int(np.searchsorted(f, fd))
    if i <= 0:
        return h[0]
    if i >= len(f):
        return h[-1]
    t = (np.log(fd) - np.log(f[i - 1])) / (np.log(f[i]) - np.log(f[i - 1]))
    return h[i - 1] + t * (h[i] - h[i - 1])


def example():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        g = runpy.run_path(str(EXAMPLE), run_name="example")
    f, h = g["f_hz"], g["H"]
    ok = ~np.isnan(h)
    f, h = f[ok], h[ok]
    lo, hi = g["region_hz"]
    fm = np.geomspace(lo, hi, 4000)  # the fit's response, drawn finer than the measurement
    w = 2 * np.pi * fm
    s = 1j * w
    hm = (g["k"] * np.prod(s[:, None] - g["z"][None, :], axis=1) / np.prod(s[:, None] - g["p"][None, :], axis=1)
          * np.exp(-1j * w * g["T"]))
    reach = 1.1 * max(1.2, np.max(np.abs(h.real)), np.max(np.abs(h.imag)))
    print(f"measurement: {len(f)} points, {f[0]:g} to {f[-1]:g} Hz, |H| {np.abs(h).min():.4g} to "
          f"{np.abs(h).max():.4g}; the panel's All points view reaches +-{reach:.3g} before rounding up")
    decades = [d for d in (1, 10, 100, 1000, 10000) if f[0] <= d <= f[-1]]
    marks = [(d, at_frequency(f, h, d)) for d in decades]
    for d, v in marks:
        print(f"  mark {d:g} Hz: {v.real:.4g} {v.imag:+.4g}j")

    configure_plot_style()
    fig = plt.figure(figsize=(6.6, 3.9), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[3.1, 0.5])
    ax_a, ax_b = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    notes = fig.add_subplot(grid[1, :])
    notes.axis("off")
    meas_style = dict(color=COLORS["primary"], linewidth=LINEWIDTH, marker="o", markersize=2.2)
    fit_style = dict(color=COLORS["neutral"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)))
    circle = np.exp(1j * np.linspace(0, 2 * np.pi, 400))

    # (a) the panel as it is: All points, a view of at least +-1.32 rounded up to +-1.5
    r = 1.5
    ax_a.plot(circle.real, circle.imag, color=COLORS["annotation"], linewidth=1.0, linestyle=(0, (4, 4)),
              label="Unit circle")
    ax_a.plot(h.real, h.imag, label="Measurement (H1)", **meas_style)
    ax_a.plot([-1], [0], marker="+", markersize=9, markeredgewidth=1.6, color=COLORS["warm_accent"],
              linestyle="none", label="Critical point, -1")
    ax_a.set_xlim(-r, r)
    ax_a.set_ylim(-r, r)
    ax_a.set_aspect("equal")
    ax_a.set_title("(a) The Loop plot panel, Range All points", loc="left")

    # (b) the pop-up: the view fitted to the curves, the fit's response, a mark at each decade
    ax_b.plot(h.real, h.imag, **meas_style)
    ax_b.plot(hm.real, hm.imag, label="The fit's response", **fit_style)
    xs = np.concatenate([h.real, hm.real])
    ys = np.concatenate([h.imag, hm.imag])
    cx, cy = (xs.max() + xs.min()) / 2, (ys.max() + ys.min()) / 2
    half = 0.55 * max(xs.max() - xs.min(), ys.max() - ys.min())
    ax_b.set_xlim(cx - half, cx + half)
    ax_b.set_ylim(cy - half, cy + half)
    ax_b.set_aspect("equal")
    for i, (d, v) in enumerate(marks):
        ax_b.plot([v.real], [v.imag], marker="o", markersize=4.5, color=COLORS["text"], linestyle="none",
                  label="A decade of frequency" if i == 0 else "_nolegend_", zorder=5)
        text = f"{d / 1000:g} kHz" if d >= 1000 else f"{d:g} Hz"
        # the marks of the flat band (100 Hz to 10 kHz) lie close together: their labels are staggered
        offset = {1: (5, 4), 10: (6, 4), 100: (8, -2), 1000: (6, -11), 10000: (6, 6)}.get(d, (5, 4))
        ax_b.annotate(text, (v.real, v.imag), xytext=offset, textcoords="offset points", color=COLORS["text"])
    ax_b.set_title("(b) The pop-up, the view fitted to the curves", loc="left")
    for ax in (ax_a, ax_b):
        ax.set_xlabel("Re, FS/FS")
        ax.set_ylabel("Im, FS/FS")
        for axis in (ax.xaxis, ax.yaxis):
            fmt = ScalarFormatter(useMathText=True)
            fmt.set_powerlimits((-2, 3))
            axis.set_major_formatter(fmt)
    handles, labels = [], []
    for ax in (ax_a, ax_b):
        hs, ls = ax.get_legend_handles_labels()
        handles += hs
        labels += ls
    notes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, ncol=3)
    save(fig, "framework_fra_nyquist_example")




def colour():
    """The example coloured by frequency (Section 144.4)."""
    from matplotlib.collections import LineCollection
    from matplotlib.colors import LogNorm
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        g = runpy.run_path(str(EXAMPLE), run_name="example")
    f, h = g["f_hz"], g["H"]
    ok = ~np.isnan(h)
    f, h = f[ok], h[ok]
    configure_plot_style()
    fig, ax = plt.subplots(figsize=(4.6, 3.4), constrained_layout=True)
    pts = np.column_stack([h.real, h.imag])
    segs = np.stack([pts[:-1], pts[1:]], axis=1)
    fmid = np.sqrt(f[:-1] * f[1:])  # each segment in the colour of its middle frequency on a log scale
    norm = LogNorm(vmin=f[0], vmax=f[-1])
    lines = LineCollection(segs, cmap="viridis", norm=norm, linewidth=LINEWIDTH)
    lines.set_array(fmid)
    ax.add_collection(lines)
    ax.scatter(h.real, h.imag, c=f, cmap="viridis", norm=norm, s=6, zorder=3)
    decades = [d for d in (1, 10, 100, 1000, 10000) if f[0] <= d <= f[-1]]
    for d in decades:
        v = at_frequency(f, h, d)
        ax.plot([v.real], [v.imag], marker="o", markersize=4.5, markerfacecolor="none", markeredgewidth=1.2,
                color=COLORS["text"], linestyle="none", zorder=5)
        text = f"{d / 1000:g} kHz" if d >= 1000 else f"{d:g} Hz"
        offset = {1: (5, 4), 10: (6, 4), 100: (8, -2), 1000: (6, -11), 10000: (6, 6)}.get(d, (5, 4))
        ax.annotate(text, (v.real, v.imag), xytext=offset, textcoords="offset points", color=COLORS["text"])
    cx, cy = (h.real.max() + h.real.min()) / 2, (h.imag.max() + h.imag.min()) / 2
    half = 0.55 * max(np.ptp(h.real), np.ptp(h.imag))
    ax.set_xlim(cx - half, cx + half)
    ax.set_ylim(cy - half, cy + half)
    ax.set_aspect("equal")
    ax.set_xlabel("Re, FS/FS")
    ax.set_ylabel("Im, FS/FS")
    for axis in (ax.xaxis, ax.yaxis):
        fmt = ScalarFormatter(useMathText=True)
        fmt.set_powerlimits((-2, 3))
        axis.set_major_formatter(fmt)
    bar = fig.colorbar(lines, ax=ax, shrink=0.85)
    bar.set_label("Frequency, $f$ (Hz)")
    save(fig, "framework_fra_nyquist_colour")


if __name__ == "__main__":
    flow()
    example()
    colour()
