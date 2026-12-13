"""Figures of the plan's section on the low-hanging additions (framework_plan.md, Section 51).

Flow diagrams with flow_style.py (the layout check must pass; no numbers in the diagrams):
  framework_corr_engine: the correlation from the spectrum's averaged cross-spectrum in the engine (chosen).
  framework_corr_page: the correlation of one trace, worked out in the page (rejected).
  framework_clip_skip: a clipped FFT frame left out of the average and counted, in the engine (chosen).
Plots (the plotting guide's style):
  framework_corr_example: the plain correlation and the phase transform of low-passed noise delayed by 37 frames,
    by the engine's definitions (Eqs. 184 and 187) in numpy, with the peaks' heights and half-height widths printed.
  framework_pulse_levels: the pulse measurements of Eqs. (193) to (196) on the trapezoid train of the gateway's check
    (main_check.cpp), with the levels, the crossings and the values printed.

Run:  python fig_low_hanging.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
LW = 1.5

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "cap": ("Capture", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or spectra",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Count or readout",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def corr_engine():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the correlation from the spectrum's averaged cross-spectrum",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Input pair", ["two channels,", "one stream"], role="cap")
    d.block("seg", 1, 0, "Segments", ["windowed,", "on the hop", "grid"], role="eng")
    d.block("avg", 2, 0, "Average", ["cross products", "and powers"], role="eng")
    d.block("inv", 3, 0, "Inverse FFT", ["plain or", "phase only"], role="eng")
    d.block("win", 4, 0, "Window", ["its own", "autocorrelation", "divided out"], role="eng")
    d.block("pk", 4, 1, "Peak", ["parabola", "through three", "lags"], role="gw")
    d.block("page", 3, 1, "Cross box", ["the lag plot", "and the delay"], role="page")
    d.link("cap", "seg")
    d.link("seg", "avg")
    d.link("avg", "inv")
    d.link("inv", "win")
    d.link("win", "pk", sa="b", sb="t")
    d.link("pk", "page", sa="l", sb="r", kind="control")
    return d


def corr_page():
    d = Diagram(cols=5, rows=1, verdict="Rejected: one trace's correlation in the page, without the average",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("cap", 0, 0, "Input pair", ["two channels"], role="cap")
    d.block("tr", 1, 0, "Scope trace", ["one trace,", "reduced to", "pixels"], role="gw")
    d.block("xc", 2, 0, "Correlation", ["in the page,", "one trace", "at a time"], role="page")
    d.block("pk", 3, 0, "Peak", ["noisy, no", "averaging"], role="page")
    d.link("cap", "tr")
    d.link("tr", "xc")
    d.link("xc", "pk", kind="control")
    return d


def clip_skip():
    d = Diagram(cols=5, rows=2, verdict="Chosen: a clipped frame left out of the average and counted, in the engine",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Input", ["the samples", "as captured"], role="cap")
    d.block("seg", 1, 0, "Segment", ["complete,", "before the", "window"], role="eng")
    d.block("test", 2, 0, "Clip test", ["any sample", "at full scale"], role="eng")
    d.block("avg", 3, 0, "Average", ["the frames", "that pass"], role="eng")
    d.block("cnt", 3, 1, "Count", ["the frames", "left out"], role="eng")
    d.block("page", 4, 1, "Averaging box", ["the count", "on its line"], role="page")
    d.link("cap", "seg")
    d.link("seg", "test")
    d.link("test", "avg")
    d.link("test", "cnt", sa="b", sb="l", kind="control")
    d.link("cnt", "page", kind="control")
    return d


DIAGRAMS = {"framework_corr_engine": corr_engine, "framework_corr_page": corr_page, "framework_clip_skip": clip_skip}


# ---- plots ---------------------------------------------------------------------------------------------------------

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


def figure_with_notes(panel=2.0, axes_size=(4.2, 3.24)):
    w, h = axes_size
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    return fig, ax, notes


def add_notes(ax, notes, lines):
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)


def save(fig, stem):
    fig.savefig(FIG / f"{stem}.png", dpi=600)
    fig.savefig(FIG / f"{stem}.pdf")
    plt.close(fig)
    print("saved", stem)


def correlations(a, b, nfft, hop):
    """Welch's averaged products with Hann windows, then Eqs. (184) and (187): plain and phase-transform correlation
    against lag -nfft/4 .. nfft/4, each divided by the window's circular autocorrelation."""
    w = np.hanning(nfft + 1)[:nfft]  # the periodic Hann window
    starts = range(0, len(a) - nfft + 1, hop)
    G = np.zeros(nfft // 2 + 1, complex)
    Pa = np.zeros(nfft // 2 + 1)
    Pb = np.zeros(nfft // 2 + 1)
    for s in starts:
        xa = np.fft.rfft(w * (a[s:s + nfft] - a[s:s + nfft].mean()))
        xb = np.fft.rfft(w * (b[s:s + nfft] - b[s:s + nfft].mean()))
        G += np.conj(xa) * xb
        Pa += np.abs(xa) ** 2
        Pb += np.abs(xb) ** 2
    m = len(starts)
    G, Pa, Pb = G / m, Pa / m, Pb / m
    cw = np.fft.irfft(np.abs(np.fft.rfft(w)) ** 2, nfft)
    cw /= cw[0]
    mean_power = lambda P: (P[0] + P[-1] + 2 * P[1:-1].sum()) / nfft
    plain = np.fft.irfft(G, nfft) / np.sqrt(mean_power(Pa) * mean_power(Pb) / nfft ** 2) / nfft
    mag = np.abs(G)
    Gp = np.where(mag > 1e-12 * mag.max(), G / np.where(mag > 0, mag, 1), 0)
    phat = np.fft.irfft(Gp, nfft)
    lags = np.arange(-nfft // 4, nfft // 4 + 1)
    c = np.maximum(cw[lags % nfft], 1e-3)
    return lags, plain[lags % nfft] / c, phat[lags % nfft] / c


def half_width(lags, r):
    i = int(np.argmax(r))
    lo, hi = i, i
    while lo > 0 and r[lo] > 0.5 * r[i]:
        lo -= 1
    while hi < len(r) - 1 and r[hi] > 0.5 * r[i]:
        hi += 1
    return hi - lo, lags[i], r[i]


def corr_example():
    rng = np.random.default_rng(13)
    nfft, delay = 4096, 37
    n = nfft * 60 + 2 * 4096
    x = rng.normal(0.0, 0.1, n)
    y = np.zeros(n)
    for i in range(1, n):  # the same first-order low-pass as the engine's check
        y[i] = 0.95 * y[i - 1] + 0.05 * 4.0 * x[i]
    pad = 4096
    a = y[pad:pad + nfft * 60]
    b = y[pad - delay:pad - delay + nfft * 60]
    lags, plain, phat = correlations(a, b, nfft, nfft // 2)
    wp, lp, hp_ = half_width(lags, plain)
    wq, lq, hq = half_width(lags, phat)
    print(f"plain: peak {hp_:.4f} at lag {lp}, half-height width {wp} frames")
    print(f"phase transform: peak {hq:.4f} at lag {lq}, half-height width {wq} frames")
    fig, ax, notes = figure_with_notes(panel=2.0)
    keep = np.abs(lags) <= 200
    ax.plot(lags[keep], plain[keep], color=COLORS["primary"], linewidth=LW, label="Plain, Eq. (184)")
    ax.plot(lags[keep], phat[keep], color=COLORS["warm_accent"], linewidth=LW, linestyle=(0, (5, 2)),
            label="Phase transform, Eq. (187)")
    ax.axvline(delay, color=COLORS["annotation"], linewidth=0.8, linestyle=":")
    ax.set_xlabel(r"Lag, $\tau$ (frames)")
    ax.set_ylabel(r"Correlation, $\rho(\tau)$")
    ax.set_xlim(-200, 200)
    add_notes(ax, notes, [
        "Low-passed noise, channel $b$",
        f"later by {delay} frames; $N = {nfft}$,",
        "Hann, 119 frames averaged",
        f"Plain: peak {hp_:.3f} at {lp},",
        f"half height {wp} frames wide",
        f"Phase transform: peak {hq:.3f}",
        f"at {lq}, {wq} frames wide",
    ])
    save(fig, "framework_corr_example")


def pulse_levels():
    fs, period = 48000.0, 480
    t = np.arange(period * 2)
    tt = t % period
    y = np.full(t.size, -0.4)
    ramp = (tt >= 50) & (tt < 70)
    y[ramp] = -0.4 + (tt[ramp] - 50) / 20.0
    y[tt == 70] = 0.7
    y[(tt > 70) & (tt < 220)] = 0.6
    fall = (tt >= 220) & (tt < 230)
    y[fall] = 0.6 - (tt[fall] - 220) / 10.0
    mn, mx = y.min(), y.max()
    pp = mx - mn
    b = np.clip(np.floor((y - mn) / pp * 100).astype(int), 0, 99)
    hist = np.bincount(b, minlength=100)
    lo, hi = int(np.argmax(hist[:50])), 50 + int(np.argmax(hist[50:]))
    low, high = mn + (lo + 0.5) * pp / 100, mn + (hi + 0.5) * pp / 100
    step = high - low
    lev = lambda f: low + f * step

    def cross(v, up, start):
        for i in range(int(start), len(y) - 1):
            if (y[i] < v <= y[i + 1]) if up else (y[i] > v >= y[i + 1]):
                return i + (v - y[i]) / (y[i + 1] - y[i])
        return None

    r10 = cross(lev(0.1), True, 0)
    r90 = cross(lev(0.9), True, r10)
    f90 = cross(lev(0.9), False, 0)
    f10 = cross(lev(0.1), False, f90)
    u50 = cross(lev(0.5), True, 0)
    d50 = cross(lev(0.5), False, u50)
    settled = np.count_nonzero((np.abs(y - low) <= 0.1 * step) | (np.abs(y - high) <= 0.1 * step)) / len(y)
    print(f"low {low:.4f}, high {high:.4f}, step {step:.4f}; rise {(r90 - r10):.3f} frames, fall {(f10 - f90):.3f}"
          f" frames, width {(d50 - u50):.3f} frames, overshoot {(mx - high) / step * 100:.3f} %,"
          f" settled share {settled:.3f}")
    fig, ax, notes = figure_with_notes(panel=2.1)
    ms = t / fs * 1e3
    ax.plot(ms, y, color=COLORS["primary"], linewidth=LW, label="Trace")
    for f, name in ((0.0, "$L$"), (1.0, "$H$")):
        ax.axhline(lev(f), color=COLORS["neutral"], linewidth=0.8, linestyle=(0, (5, 2)))
        ax.text(ms[-1] + 0.15, lev(f), name, va="center", ha="left")
    for f in (0.1, 0.5, 0.9):
        ax.axhline(lev(f), color=COLORS["annotation"], linewidth=0.6, linestyle=":")
        ax.text(ms[-1] + 0.15, lev(f), f"{int(f * 100)} %", va="center", ha="left", color=COLORS["annotation"])
    pts = [(r10, 0.1), (r90, 0.9), (f90, 0.9), (f10, 0.1), (u50, 0.5), (d50, 0.5)]
    ax.plot([p / fs * 1e3 for p, _ in pts], [lev(f) for _, f in pts], "o", markersize=3.5,
            color=COLORS["warm_accent"], label="Crossings")
    ax.set_xlim(0, ms[-1])
    ax.set_xlabel("Time, $t$ (ms)")
    ax.set_ylabel("Trace, $x$ (FS)")
    add_notes(ax, notes, [
        f"$L = {low:.4f}$ FS, $H = {high:.4f}$ FS",
        f"Rise {(r90 - r10) / fs * 1e6:.1f} µs, fall {(f10 - f90) / fs * 1e6:.1f} µs",
        f"Width {(d50 - u50) / fs * 1e3:.4f} ms",
        f"Overshoot {(mx - high) / step * 100:.2f} %",
        f"Duty cycle {(d50 - u50) / period * 100:.2f} %",
        f"Within $0.1A$ of a level: {settled * 100:.0f} %",
    ])
    save(fig, "framework_pulse_levels")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
    configure_plot_style()
    corr_example()
    pulse_levels()
