"""Figures of the input filter (framework_plan.md, the section on a digital filter ahead of the measurements).

  framework_filter_stream: a filtered ring beside the raw ring, written in the capture thread (built).
  framework_filter_ingest: the filter inside ingest, so that the ring holds filtered frames only (limited).
  framework_filter_reader: a filter inside each reader (rejected).
  framework_filter_bode: an example of what the Filters page plots: the audio band of 20 Hz to 20 kHz with
      Butterworth and with Bessel filters at 96 kHz, magnitude, phase and group delay against log frequency, and the
      impulse response and the step response against time.
  framework_filter_precision: why the coefficients must be 64-bit: the relative pole error of a second-order
      high-pass against its corner with the coefficients rounded to 32-bit and to 64-bit float, and the response
      that 32-bit coefficients give at a low corner.
  framework_filter_page: a sketch of the Filters page.

The filters are designed as the engine would design them: the analog prototype (Butterworth, or Bessel normalised to
-3 dB at its corner) by the bilinear transform prewarped to the corner, in second-order sections (scipy.signal.butter
and scipy.signal.bessel with norm="mag", which do exactly that). The precision panel computes the exact coefficients
and the poles in 60-digit arithmetic (mpmath), so that only the rounding of the coefficients is measured.

Diagrams with flow_style.py (the layout check must pass); the plots in the style of the other figure scripts: Arial,
8 pt, legend and notes outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_input_filter.py   (a few seconds; the printed numbers are kept in
      ../research_records/input_filter_numbers_output.txt)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mpmath as mp
import numpy as np
from matplotlib.patches import Rectangle
from scipy import signal

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or coefficients",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=1, legend_ncol=4)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


# ---- the three designs ------------------------------------------------------------------------------------------
def stream():
    d = Diagram(cols=6, rows=2, verdict="Chosen: a filtered ring beside the raw ring; each reader takes one, and "
                                         "the raw frames stay", verdict_kind="good", **{**GRID, "legend_ncol": 5})
    d.block("adc", 0, 0, "Converter", ["ADC and its", "decimation filter,", "fixed in the chip"], role="hw")
    d.block("ingest", 1, 0, "Ingest", ["float samples,", "gaps and breaks", "marked"], role="native")
    d.block("raw", 2, 0, "Raw ring", ["every frame as", "the converter", "gave it"], role="native")
    d.block("filt", 3, 0, "Filter stage", ["high- and low-", "pass sections in", "64-bit float"], role="native")
    d.block("fring", 4, 0, "Filtered ring", ["the same indices", "and breaks as", "the raw ring"], role="native")
    d.block("live", 5, 0, "Scope, spectrum", ["and meters read", "the filtered", "ring"], role="native")
    chain(d, ["adc", "ingest", "raw", "filt", "fring", "live"])
    d.block("rawr", 2, 1, "Raw readers", ["recorder, FRA,", "lock-in and", "feedback"], role="native")
    d.link("raw", "rawr", sa="b", sb="t")
    d.block("gw", 3, 1, "Gateway", ["designs (SciPy),", "loads sections,", "reads the slot"], role="ui")
    d.block("page", 4, 1, "Filters page", ["settings, Bode", "plot, impulse", "and step"], role="ui")
    d.link("gw", "filt", sa="t", sb="b", fa=0.3, fb=0.3, kind="control")
    d.link("filt", "gw", sa="b", sb="t", fa=0.7, fb=0.7)
    d.link("page", "gw", sa="l", sb="r", fa=0.3, fb=0.3, kind="control")
    d.link("gw", "page", sa="r", sb="l", fa=0.7, fb=0.7)
    return d


def ingest():
    d = Diagram(cols=4, rows=1, verdict="Limited: no second ring, but every reader loses the raw frames", verdict_kind="limited",
                **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 0, "Converter", ["ADC and its", "decimation filter"], role="hw")
    d.block("ingest", 1, 0, "Ingest and filter", ["the filter runs", "before the ring", "is written"], role="native")
    d.block("ring", 2, 0, "Input ring", ["filtered frames", "only"], role="native")
    d.block("all", 3, 0, "Every reader", ["scope, spectrum,", "meters, FRA,", "lock-in, recorder"], role="native")
    chain(d, ["adc", "ingest", "ring", "all"])
    return d


def reader():
    d = Diagram(cols=5, rows=3, verdict="Rejected: each reader's filter starts again at its own breaks, so the "
                                         "readers disagree", verdict_kind="bad",
                **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 1, "Converter", ["ADC and its", "decimation filter"], role="hw")
    d.block("ingest", 1, 1, "Ingest", ["float samples,", "gaps and breaks"], role="native")
    d.block("raw", 2, 1, "Raw ring", ["every frame as", "the converter", "gave it"], role="native")
    chain(d, ["adc", "ingest", "raw"])
    names = [("f0", "s0", "Scope's filter", "Scope"), ("f1", "s1", "Spectrum's filter", "Spectrum"),
             ("f2", "s2", "Meters' filter", "Meters")]
    for row, (fk, sk, ftitle, stitle) in enumerate(names):
        d.block(fk, 3, row, ftitle, ["its own state", "and its own", "restarts"], role="native")
        d.block(sk, 4, row, stitle, ["filtered frames", "of this reader", "only"], role="native")
        d.link(fk, sk)
    d.link("raw", "f1")
    raw = d.blocks["raw"]
    xm = raw.x + raw.w + d.gx / 2
    for fk, fa in (("f0", 0.75), ("f2", 0.25)):
        f = d.blocks[fk]
        d.link("raw", fk, sa="r", sb="l", fa=fa, via=[(xm, raw.y + fa * raw.h), (xm, f.y + f.h / 2)])
    return d


# ---- the filters as the engine would design them ------------------------------------------------------------------
def design(kind, order, fc, fs, btype):
    if kind == "butter":
        return signal.butter(order, fc, btype=btype, fs=fs, output="sos")
    return signal.bessel(order, fc, btype=btype, norm="mag", fs=fs, output="sos")


def response(sos_list, f, fs):
    h = np.ones_like(f, dtype=complex)
    for sos in sos_list:
        _, hh = signal.sosfreqz(sos, worN=f, fs=fs)
        h *= hh
    return h


def phase_deg(h, f, f_mid=1000.0):
    """Unwrapped phase in degrees, shifted by whole turns so that it lies within +-180 degrees at f_mid (the
    passband), as the page shows it."""
    ph = np.degrees(np.unwrap(np.angle(h)))
    i = int(np.argmin(np.abs(f - f_mid)))
    return ph - 360.0 * np.round(ph[i] / 360.0)


def group_delay(sos_list, f, fs):
    """Group delay in s from the unwrapped phase on a dense grid, interpolated to f."""
    fd = np.logspace(np.log10(f[0]) - 0.05, np.log10(fs / 2) - 1e-4, 40000)
    ph = np.unwrap(np.angle(response(sos_list, fd, fs)))
    tau = -np.gradient(ph, 2 * np.pi * fd)
    return np.interp(f, fd, tau)


def plot_style():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.bbox": "tight", "savefig.facecolor": "white"})


FS_EX, HP_EX, LP_EX, NHP_EX, NLP_EX = 96000.0, 20.0, 20000.0, 4, 8


def example_filters(kind):
    return [design(kind, NHP_EX, HP_EX, FS_EX, "highpass"), design(kind, NLP_EX, LP_EX, FS_EX, "lowpass")]


def time_responses(sos_list, fs, seconds):
    """Impulse response h[n] and step response (its running sum) of the cascade, computed by running the sections
    on a unit impulse, as the page would."""
    x = np.zeros(int(round(seconds * fs)))
    x[0] = 1.0
    h = signal.sosfilt(np.vstack(sos_list), x)
    t = np.arange(x.size) / fs
    return t, h, np.cumsum(h)


def bode_figure():
    plot_style()
    w, h, panel = 2.15, 2.3, 1.35
    fig = plt.figure(figsize=(3 * w + panel, 2 * h), constrained_layout=True)
    gs = fig.add_gridspec(2, 4, width_ratios=[w, w, w, panel])
    a1, a2, a3 = (fig.add_subplot(gs[0, k]) for k in range(3))
    a4 = fig.add_subplot(gs[1, 0])
    a5 = fig.add_subplot(gs[1, 1:3])
    notes = fig.add_subplot(gs[:, 3])
    notes.axis("off")
    f = np.logspace(0, np.log10(FS_EX / 2) - 1e-3, 1200)
    styles = {"butter": (COLORS["primary"], "-", "Butterworth"), "bessel": (COLORS["warm_accent"], (0, (4, 2)),
                                                                            "Bessel")}
    for kind, (col, ls, name) in styles.items():
        sos = example_filters(kind)
        hh = response(sos, f, FS_EX)
        a1.plot(f, 20 * np.log10(np.abs(hh)), color=col, linestyle=ls, linewidth=1.5, label=name)
        a2.plot(f, phase_deg(hh, f), color=col, linestyle=ls, linewidth=1.5)
        a3.plot(f, 1e3 * group_delay(sos, f, FS_EX), color=col, linestyle=ls, linewidth=1.5)
        t, hi, st = time_responses(sos, FS_EX, 1.0)
        k = t <= 0.25e-3
        a4.plot(1e3 * t[k], FS_EX / 1e3 * hi[k], color=col, linestyle=ls, linewidth=1.2, marker="o", markersize=2.5)
        a5.plot(t[1:], st[1:], color=col, linestyle=ls, linewidth=1.5)
    for ax in (a1, a2, a3):
        ax.set_xscale("log")
        ax.set_xlim(1, FS_EX / 2)
        ax.set_xlabel("Frequency (Hz)")
        for fc in (HP_EX, LP_EX):
            ax.axvline(fc, color=COLORS["annotation"], linewidth=0.6, linestyle=(0, (2, 2)))
    a1.axhline(-3, color=COLORS["annotation"], linewidth=0.6)
    a1.set_ylim(-100, 5)
    a1.set_ylabel("Gain (dB)")
    a1.set_title("(a) magnitude", loc="left")
    a2.set_ylabel("Phase (degrees)")
    a2.set_title("(b) phase", loc="left")
    a3.set_yscale("log")
    a3.set_ylim(1e-3, 100)
    a3.set_ylabel("Group delay (ms)")
    a3.set_title("(c) group delay", loc="left")
    a4.axhline(0, color=COLORS["annotation"], linewidth=0.6)
    a4.set_xlim(0, 0.25)
    a4.set_xlabel("Time (ms)")
    a4.set_ylabel("Impulse response (1/ms)")
    a4.set_title("(d) impulse response", loc="left", pad=16)
    top4 = a4.secondary_xaxis("top", functions=(lambda ms: ms * FS_EX / 1e3, lambda n: n * 1e3 / FS_EX))
    top4.set_xlabel("Samples", labelpad=2)
    for yv in (0.0, 1.0):
        a5.axhline(yv, color=COLORS["annotation"], linewidth=0.6)
    a5.set_xscale("log")
    a5.set_xlim(1e-5, 1.0)
    a5.set_ylim(-0.45, 1.3)
    a5.set_xlabel("Time (s)")
    a5.set_ylabel("Step response")
    a5.set_title("(e) step response", loc="left", pad=16)
    top5 = a5.secondary_xaxis("top", functions=(lambda s: s * FS_EX, lambda n: n / FS_EX))
    top5.set_xlabel("Samples", labelpad=2)
    hnd, lab = a1.get_legend_handles_labels()
    leg = notes.legend(hnd, lab, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(["High-pass 20 Hz,", "fourth order;", "low-pass 20 kHz,", "eighth order;",
                              "sampled at 96 kHz.", "(a)-(c) Dotted lines:", "the corners; line at",
                              "-3 dB in (a).", "(d), (e) Time below,", "samples above.",
                              "(d) h[n] times the", "sample rate, one", "point per sample.",
                              "(e) Logarithmic time:", "the low-pass sets the", "rise, the high-pass", "the decay."]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    fig.savefig(FIG / "framework_filter_bode.png", dpi=600)
    fig.savefig(FIG / "framework_filter_bode.pdf")
    plt.close(fig)


# ---- the precision of the coefficients ----------------------------------------------------------------------------
mp.mp.dps = 60
FS_P = 192000.0


def hp2_exact(fc, fs):
    """Second-order Butterworth high-pass by the prewarped bilinear transform, in 60-digit arithmetic:
    H(z) = b0 (1 - z^-1)^2 / (1 + a1 z^-1 + a2 z^-2) with K = tan(pi fc / fs)."""
    k = mp.tan(mp.pi * mp.mpf(fc) / mp.mpf(fs))
    r2 = mp.sqrt(2)
    n = 1 + r2 * k + k * k
    return 1 / n, 2 * (k * k - 1) / n, (1 - r2 * k + k * k) / n


def poles(a1, a2):
    a1, a2 = mp.mpf(a1), mp.mpf(a2)
    s = mp.sqrt(a1 * a1 - 4 * a2)  # complex for complex poles
    return (-a1 + s) / 2, (-a1 - s) / 2


def rounded(x, dtype):
    return mp.mpf(float(dtype(float(x))))


def pole_error(fc, fs, dtype):
    """|p_rounded - p| / |1 - p| for the upper pole, and whether the rounded filter is still stable."""
    _, a1, a2 = hp2_exact(fc, fs)
    p = poles(a1, a2)[0]
    pq = poles(rounded(a1, dtype), rounded(a2, dtype))
    stable = max(abs(z) for z in pq) < 1
    e = abs(pq[0] - p) / abs(1 - p)
    e2 = abs(pq[1] - p) / abs(1 - p)
    return float(min(e, e2)), stable


def precision_numbers():
    fcs = np.logspace(-2, 4, 61)
    out = {}
    for dtype in (np.float32, np.float64):
        errs, stab = zip(*(pole_error(fc, FS_P, dtype) for fc in fcs))
        out[dtype] = (np.array(errs), np.array(stab))
    return fcs, out


def precision_figure(fcs, out, fc_case=3.0):
    plot_style()
    w, h, panel = 2.9, 2.4, 1.6
    fig = plt.figure(figsize=(2 * w + panel, h), constrained_layout=True)
    a1, a2, notes = fig.subplots(1, 3, width_ratios=[w, w, panel])
    notes.axis("off")
    cols = {np.float32: (COLORS["warm_accent"], "32-bit coefficients"),
            np.float64: (COLORS["primary"], "64-bit coefficients")}
    for dtype, (col, name) in cols.items():
        e, st = out[dtype]
        e = np.clip(e, 1e-18, 10)
        a1.plot(fcs, e, color=col, linewidth=1.5, label=name)
        if (~st).any():
            a1.plot(fcs[~st], e[~st], linestyle="none", marker="x", markersize=4, color=col)
    a1.axvline(fc_case, color=COLORS["annotation"], linewidth=0.6, linestyle=(0, (2, 2)))
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xlim(fcs[0], fcs[-1])
    a1.set_ylim(1e-14, 10)
    a1.set_xlabel("Corner frequency (Hz)")
    a1.set_ylabel("Relative pole error")
    a1.set_title("(a) error of the realised pole", loc="left")
    # (b) the response at one corner, designed and with 32-bit coefficients
    b0, a1x, a2x = hp2_exact(fc_case, FS_P)
    f = np.logspace(-1, np.log10(FS_P / 2) - 1e-3, 1500)
    z = np.exp(-1j * 2 * np.pi * f / FS_P)

    def h_of(b, c1, c2):
        return b * (1 - z) ** 2 / (1 + c1 * z + c2 * z * z)

    hd = h_of(float(b0), float(a1x), float(a2x))
    hq = h_of(float(np.float32(float(b0))), float(np.float32(float(a1x))), float(np.float32(float(a2x))))
    a2.plot(f, 20 * np.log10(np.abs(hd)), color=COLORS["primary"], linewidth=1.5, label="designed")
    a2.plot(f, 20 * np.log10(np.abs(hq)), color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (4, 2)),
            label="32-bit coefficients")
    a2.axvline(fc_case, color=COLORS["annotation"], linewidth=0.6, linestyle=(0, (2, 2)))
    a2.axhline(-3, color=COLORS["annotation"], linewidth=0.6)
    a2.set_xscale("log")
    a2.set_xlim(0.1, 1000)
    a2.set_ylim(-80, 20)
    a2.set_xlabel("Frequency (Hz)")
    a2.set_ylabel("Gain (dB)")
    a2.set_title(f"(b) high-pass at {fc_case:g} Hz", loc="left")
    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    leg = notes.legend(h1 + h2, ["(a) " + x for x in l1] + ["(b) " + x for x in l2], loc="upper left",
                       bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(["Second-order", "Butterworth high-", "pass at 192 kHz.",
                              "(a) Crosses: the", "rounded filter is", "unstable."]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    fig.savefig(FIG / "framework_filter_precision.png", dpi=600)
    fig.savefig(FIG / "framework_filter_precision.pdf")
    plt.close(fig)


# ---- a sketch of the page --------------------------------------------------------------------------------------
def page_figure():
    plot_style()
    W, H = 7.2, 4.6
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    edge, fill, txt = COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.92), COLORS["text"]

    def box(x, y, w, h, fc="#FFFFFF", ec=edge, lw=0.8):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw))

    def text(x, y, s, **kw):
        kw.setdefault("ha", "left")
        kw.setdefault("va", "center")
        ax.text(x, y, s, color=kw.pop("color", txt), fontsize=kw.pop("size", 8), **kw)

    def button(x, y, w, s, primary=False):
        box(x, y - 0.11, w, 0.22, fc=_tint(COLORS["primary"], 0.80) if primary else "#FFFFFF",
            ec=COLORS["primary"] if primary else edge)
        text(x + w / 2, y, s, ha="center")

    def field(x, y, w, s):
        box(x, y - 0.1, w, 0.2)
        text(x + 0.05, y, s)

    # header
    box(0.05, H - 0.42, W - 0.10, 0.36, fc=fill)
    for x, name in ((0.15, "Scope and spectrum"), (1.42, "Generator"), (2.17, "Lock-in"), (2.80, "FRA"),
                    (3.27, "Meters"), (3.90, "Files"), (4.42, "Filters")):
        text(x, H - 0.24, name, weight="bold" if name == "Filters" else "normal")
    button(W - 1.05, H - 0.24, 0.9, "Stop output")
    # left column: the two sides, channels, presets, buttons
    lx, lw = 0.05, 2.35
    top = H - 0.55
    for i, (title, on, kind, order, corner) in enumerate((("High-pass", True, "Butterworth", "4", "20 Hz"),
                                                          ("Low-pass", True, "Butterworth", "8", "20 kHz"))):
        y0 = top - i * 1.08
        box(lx, y0 - 1.0, lw, 1.0)
        text(lx + 0.08, y0 - 0.14, title, weight="bold")
        text(lx + lw - 0.08, y0 - 0.14, "[x] On" if on else "[ ] On", ha="right")
        text(lx + 0.08, y0 - 0.40, "Type")
        field(lx + 0.75, y0 - 0.40, 1.5, kind + "  v")
        text(lx + 0.08, y0 - 0.63, "Order")
        field(lx + 0.75, y0 - 0.63, 0.5, order + "  v")
        text(lx + 0.08, y0 - 0.86, "Corner (-3 dB)")
        field(lx + 1.15, y0 - 0.86, 1.1, corner)
    y0 = top - 2.16
    box(lx, y0 - 1.17, lw, 1.17)
    text(lx + 0.08, y0 - 0.14, "Channels and presets", weight="bold")
    text(lx + 0.08, y0 - 0.38, "[x] The same filter on every channel")
    text(lx + 0.08, y0 - 0.62, "Preset")
    field(lx + 0.75, y0 - 0.62, 1.5, "Audio band, 20 Hz-20 kHz  v")
    button(lx + 0.08, y0 - 0.93, 0.62, "Apply", primary=True)
    button(lx + 0.78, y0 - 0.93, 0.62, "Revert")
    button(lx + 1.48, y0 - 0.93, 0.79, "All off")
    # right column: the plots, the readout line and the status
    px, pw = 2.55, W - 2.6
    box(px, 0.05, pw, top - 0.05)
    text(px + 0.08, top - 0.14, "Response", weight="bold")
    text(px + pw - 0.08, top - 0.14, "[x] Phase  [ ] Group delay  [ ] Impulse  [ ] Step", ha="right")
    sos_app = example_filters("butter")
    sos_pre = [design("butter", NHP_EX, 40.0, FS_EX, "highpass"), design("butter", NLP_EX, LP_EX, FS_EX, "lowpass")]
    f = np.logspace(0, np.log10(FS_EX / 2) - 1e-3, 800)
    axes = []
    for k, (y_lo, height) in enumerate(((2.12, 1.64), (1.02, 0.92))):
        a = fig.add_axes([(px + 0.55) / W, y_lo / H, (pw - 0.75) / W, height / H])
        axes.append(a)
    for sos, col, ls in ((sos_app, COLORS["primary"], "-"), (sos_pre, COLORS["warm_accent"], (0, (4, 2)))):
        hh = response(sos, f, FS_EX)
        axes[0].plot(f, 20 * np.log10(np.abs(hh)), color=col, linestyle=ls, linewidth=1.2)
        axes[1].plot(f, phase_deg(hh, f), color=col, linestyle=ls, linewidth=1.2)
    for a in axes:
        a.set_xscale("log")
        a.set_xlim(1, FS_EX / 2)
        for fc in (40.0, LP_EX):
            a.axvline(fc, color=COLORS["cool_accent"], linewidth=1.0)
    axes[0].set_ylim(-100, 5)
    axes[0].set_ylabel("Gain (dB)")
    axes[0].tick_params(labelbottom=False)
    axes[1].set_ylabel("Phase (deg)")
    axes[1].set_xlabel("Frequency (Hz)", labelpad=1)
    axes[0].text(46, -88, "drag to 40 Hz", color=COLORS["cool_accent"], fontsize=8)
    axes[0].text(LP_EX * 0.93, -88, "drag", color=COLORS["cool_accent"], fontsize=8, ha="right")
    axes[0].text(1.3, -12, "applied", color=COLORS["primary"], fontsize=8)
    axes[0].text(1.3, -30, "preview", color=COLORS["warm_accent"], fontsize=8)
    ro = readouts(sos_app, 1000.0, FS_EX)
    text(px + 0.08, 0.44, f"Applied, at the cursor {ro['f'] / 1e3:.2f} kHz: {round(ro['db'], 2) + 0.0:.2f} dB, "
                          f"{ro['deg']:.1f} deg, group delay {ro['tau'] * 1e6:.0f} us.", size=8)
    text(px + 0.08, 0.28, f"Noise bandwidth {ro['enbw'] / 1e3:.2f} kHz. Settles to -80 dB in {ro['settle']:.2f} s.",
         size=8)
    text(px + 0.08, 0.12, "Preview differs from the applied filter: Apply restarts every average.",
         color=COLORS["warm_accent"], size=8)
    fig.savefig(FIG / "framework_filter_page.png", dpi=600)
    fig.savefig(FIG / "framework_filter_page.pdf")
    plt.close(fig)


def readouts(sos_list, f_cursor, fs):
    """What the page's readout line shows: gain, phase and group delay at the cursor, the noise bandwidth of the
    cascade (the integral of |H|^2 from 0 to fs/2, the passband gain being 1) and the time for the slowest pole to
    decay by 80 dB."""
    fd = np.linspace(0, fs / 2, 400001)[1:]
    enbw = float(np.trapezoid(np.abs(response(sos_list, fd, fs)) ** 2, fd))
    fgrid = np.logspace(0, np.log10(fs / 2) - 1e-3, 4000)
    i = int(np.argmin(np.abs(fgrid - f_cursor)))
    hh = response(sos_list, fgrid, fs)
    pmax = max(np.max(np.abs(signal.sos2zpk(sos)[1])) for sos in sos_list)
    return {"f": fgrid[i], "db": float(20 * np.log10(np.abs(hh[i]))), "deg": float(phase_deg(hh, fgrid)[i]),
            "tau": float(group_delay(sos_list, fgrid[i:i + 1], fs)[0]), "enbw": enbw,
            "settle": float(np.log(1e4) / (-fs * np.log(pmax)))}


# ---- the numbers the plan quotes ----------------------------------------------------------------------------------
def report(fcs, out):
    print("== Butterworth group delay at dc, tau = 1 / (2 pi fc sin(pi / 2n)), against the realised filter")
    for n, fc, fs in ((4, 20000.0, 96000.0), (8, 20000.0, 96000.0), (8, 20000.0, 48000.0)):
        tau = 1 / (2 * np.pi * fc * np.sin(np.pi / (2 * n)))
        gd = group_delay([design("butter", n, fc, fs, "lowpass")], np.array([10.0]), fs)[0]
        print(f"  n={n} fc={fc:g} fs={fs:g}: analog {tau * 1e6:.2f} us, realised at 10 Hz {gd * 1e6:.2f} us")
    print("== Butterworth noise bandwidth B = fc (pi / 2n) / sin(pi / 2n)")
    for n in (1, 2, 4, 8):
        x = np.pi / (2 * n)
        print(f"  n={n}: B / fc = {x / np.sin(x):.4f}")
    fs = 96000.0
    sos = [design("butter", 8, 20000.0, fs, "lowpass")]
    fd = np.linspace(0, fs / 2, 2_000_001)
    p = np.abs(response(sos, fd[1:], fs)) ** 2
    print(f"  realised eighth-order 20 kHz low-pass at 96 kHz: B = {np.trapezoid(p, fd[1:]):.1f} Hz")
    print("== phase lead of an n-th order Butterworth high-pass far above its corner, (fc / f) / sin(pi / 2n)")
    for n, fc, f in ((2, 1.0, 100.0), (4, 1.0, 100.0), (4, 20.0, 1000.0)):
        approx = (fc / f) / np.sin(np.pi / (2 * n))
        real = np.angle(response([design("butter", n, fc, fs, "highpass")], np.array([f]), fs)[0])
        print(f"  n={n} fc={fc:g} f={f:g}: approx {np.degrees(approx):.3f} deg, realised {np.degrees(real):.3f} deg")
    print("== phase lag of the 20 kHz eighth-order low-pass at 1 kHz (96 kHz)")
    print(f"  {np.degrees(np.angle(response(sos, np.array([1000.0]), fs)[0])):.2f} deg")
    print("== settling to -80 dB from the slowest digital pole, t = ln(1e4) / (-fs ln|p|)")
    for n, fc, bt, fsx in ((4, 20.0, "highpass", 96000.0), (2, 1.0, "highpass", 96000.0), (1, 1.0, "highpass", 96000.0),
                           (8, 20000.0, "lowpass", 96000.0)):
        z, pz, k = signal.butter(n, fc, btype=bt, fs=fsx, output="zpk")
        t = np.log(1e4) / (-fsx * np.log(np.max(np.abs(pz))))
        sigma = 2 * np.pi * fc * np.sin(np.pi / (2 * n))
        print(f"  n={n} fc={fc:g} {bt}: digital {t:.4g} s, analog ln(1e4)/sigma_min {np.log(1e4) / sigma:.4g} s")
    print("== relative pole error of the second-order high-pass at 192 kHz")
    for dtype in (np.float32, np.float64):
        e, st = out[dtype]
        for fc in (0.01, 0.1, 1.0, 10.0, 100.0, 1000.0):
            i = int(np.argmin(np.abs(fcs - fc)))
            print(f"  {np.dtype(dtype).name} fc={fcs[i]:.3g} Hz: error {e[i]:.3g}, stable {bool(st[i])}")
        bad = fcs[~st]
        print(f"  {np.dtype(dtype).name}: unstable below {bad.max():.3g} Hz" if bad.size else
              f"  {np.dtype(dtype).name}: stable over the whole range")
    print("== (omega_c T)^2 at 192 kHz, against the unit roundoff of 32- and 64-bit float")
    for fc in (0.1, 1.0, 10.0, 100.0):
        d = 2 * np.pi * fc / FS_P
        print(f"  fc={fc:g} Hz: omega_c T = {d:.3e}, squared {d * d:.3e}")
    print(f"  unit roundoff: 32-bit {np.finfo(np.float32).eps / 2:.3e}, 64-bit {np.finfo(np.float64).eps / 2:.3e}")
    print("== roundoff in 64-bit: G = sum of h^2 of 1 / A(z) for the second-order high-pass at 192 kHz, and the")
    print("   bound sigma <= (u / sqrt 3) sqrt(9 G) with all nine operations of one update rounding (states of size 1)")
    for fc in (0.1, 1.0, 20.0):
        _, a1, a2 = (float(v) for v in hp2_exact(fc, FS_P))
        g = (1 + a2) / ((1 - a2) * ((1 + a2) ** 2 - a1 ** 2))
        u = np.finfo(np.float64).eps / 2
        noise = u / np.sqrt(3) * np.sqrt(9 * g)
        print(f"  fc={fc:g}: G = {g:.3e}, sigma <= {noise:.3e} ({20 * np.log10(noise):.1f} dB)")
    print("== the coefficient bound of the text, 1.5 u / (omega_c T)^2, at 192 kHz")
    for fc in (0.01, 0.1, 1.0, 100.0):
        d2 = (2 * np.pi * fc / FS_P) ** 2
        print(f"  fc={fc:g}: 32-bit {1.5 * np.finfo(np.float32).eps / 2 / d2:.3g}, "
              f"64-bit {1.5 * np.finfo(np.float64).eps / 2 / d2:.3g}")
    print("== step overshoot of low-passes (%): analog, and by the bilinear transform at corner/rate")
    cases = ((20000.0, 48000.0), (20000.0, 96000.0), (20000.0, 192000.0), (5000.0, 96000.0), (2000.0, 96000.0))
    print("   " + " ".join(f"{fc / 1e3:g}k@{fsx / 1e3:g}k" for fc, fsx in cases))
    for kind in ("butter", "bessel"):
        for n in (2, 4, 8):
            if kind == "butter":
                ba = signal.butter(n, 1.0, analog=True)
            else:
                ba = signal.bessel(n, 1.0, analog=True, norm="mag")
            _, ya = signal.step(ba, T=np.linspace(0, 60, 60000))
            row = [(ya.max() - 1) * 100]
            for fc, fsx in cases:
                y = signal.sosfilt(design(kind, n, fc, fsx, "lowpass"), np.ones(int(fsx * 0.01) + 2000))
                row.append((y.max() - 1) * 100)
            print(f"  {kind} n={n}: analog {row[0]:.2f}; " + " ".join(f"{v:.2f}" for v in row[1:]))
    print("== the example of the Bode figure (96 kHz): impulse peak, low-pass rise and overshoot, high-pass undershoot")
    for kind in ("butter", "bessel"):
        t, hi, st = time_responses(example_filters(kind), FS_EX, 1.0)
        lp = signal.sosfilt(design(kind, NLP_EX, LP_EX, FS_EX, "lowpass"), np.ones(2000))
        hp = signal.sosfilt(design(kind, NHP_EX, HP_EX, FS_EX, "highpass"), np.ones(int(FS_EX)))
        r10, r90 = np.argmax(lp >= 0.1), np.argmax(lp >= 0.9)
        print(f"  {kind}: impulse peak {hi.max():.3f} at {t[hi.argmax()] * 1e6:.1f} us; low-pass rise 10-90 % "
              f"{(r90 - r10) / FS_EX * 1e6:.1f} us, overshoot {(lp.max() - 1) * 100:.1f} %; high-pass step "
              f"undershoot {hp.min() * 100:.1f} % at {hp.argmin() / FS_EX * 1e3:.1f} ms; largest |h| after 1 ms "
              f"{np.abs(hi[int(1e-3 * FS_EX):]).max():.2e}")
    print("== a fourth-order 20 Hz Butterworth high-pass at a lock-in's reference (96 kHz)")
    hp4 = [design("butter", 4, 20.0, FS_EX, "highpass")]
    for fr in (25.0, 30.0, 50.0, 100.0, 1000.0):
        hr = response(hp4, np.array([fr]), FS_EX)[0]
        gd = group_delay(hp4, np.array([fr]), FS_EX)[0]
        print(f"  {fr:g} Hz: gain {20 * np.log10(abs(hr)):.2f} dB, phase {np.degrees(np.angle(hr)):.1f} deg, "
              f"group delay {gd * 1e3:.2f} ms")
    print("== the page sketch's readouts for the applied example (96 kHz)")
    print("  ", readouts(example_filters("butter"), 1000.0, FS_EX))
    print("== the 3 Hz high-pass at 192 kHz with 32-bit coefficients (Figure: precision, panel b)")
    b0, a1, a2 = (float(v) for v in hp2_exact(3.0, FS_P))
    q = [float(np.float32(v)) for v in (b0, a1, a2)]
    f = np.logspace(-1, 3, 20000)
    z = np.exp(-1j * 2 * np.pi * f / FS_P)
    gq = 20 * np.log10(np.abs(q[0] * (1 - z) ** 2 / (1 + q[1] * z + q[2] * z * z)))
    print(f"  peak {gq.max():.2f} dB at {f[gq.argmax()]:.2f} Hz; -3 dB at {f[np.argmax(gq > -3.0103)]:.2f} Hz "
          f"(designed: 3 Hz, no peak)")
    print("== rounding of the filtered ring's 32-bit samples, rms relative to the sample: 2^-24 / sqrt(3)")
    r = 2.0 ** -24 / np.sqrt(3)
    print(f"  {r:.3e} ({20 * np.log10(r):.1f} dB)")
    print("== cost: biquad updates per second for 8 sections, 2 channels at 192 kHz")
    print(f"  {8 * 2 * 192000:.3e} per second")
    import time
    sos8 = np.vstack([signal.butter(8, 20.0, "highpass", fs=FS_P, output="sos"),
                      signal.butter(8, 20000.0, "lowpass", fs=FS_P, output="sos")])
    x = np.random.default_rng(1).standard_normal((2, int(FS_P)))
    signal.sosfilt(sos8, x, axis=-1)
    ts = []
    for _ in range(5):
        t0 = time.perf_counter()
        signal.sosfilt(sos8, x, axis=-1)
        ts.append(time.perf_counter() - t0)
    print(f"  scipy.signal.sosfilt (64-bit, direct form II transposed), {sos8.shape[0]} sections, 2 channels, "
          f"1 s at 192 kHz: best {min(ts) * 1e3:.2f} ms, {min(ts) / (sos8.shape[0] * 2 * FS_P) * 1e9:.2f} ns "
          f"per section update")


DIAGRAMS = {"framework_filter_stream": stream, "framework_filter_ingest": ingest, "framework_filter_reader": reader}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    bode_figure()
    print("saved framework_filter_bode")
    fcs, out = precision_numbers()
    precision_figure(fcs, out)
    print("saved framework_filter_precision")
    page_figure()
    print("saved framework_filter_page")
    report(fcs, out)
    print("total problems:", total)
