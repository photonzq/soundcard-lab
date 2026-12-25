"""Figures of the plan's section on the scope's trace between and around its samples and on the Meters page's true peaks
(framework_plan.md, Section 155): four plots of what the trace and the meters show now and what a band-limited
reconstruction gives, and a flow diagram for each design the section weighs.
  framework_scopeint_short: a 15.37 kHz tone over 0.5 ms at 48 kHz (24 frames on a plot 1200 px wide): the samples,
      the straight lines drawn now, the reconstruction by a Kaiser-windowed sinc of 32 taps (H = 16, beta 5; plan
      Eq. 211's form) and the tone itself.
  framework_scopeint_moire: a 15.95 kHz tone (50 Hz below f_s/3) over 200 ms on 1200 columns, 8 frames a column:
      each column's extremes from the raw samples (now) and from the reconstruction read 4 points a frame with a
      parabola through the largest point and its neighbours.
  framework_scopeint_underread: the true peak of a tone missed at worst against its frequency, read at points 1/L
      frame apart (L = 1, the samples; 2; 4), by ITU-R BS.1770-4's 20 log10 cos(pi f / L), and with a parabola through
      the largest point and its neighbours (plan Eq. 550), with a search over the peak's place as a check.
  framework_scopeint_now, _page, _trace, _summary, _ets: the scope's designs A (as now), B, C, D and E.
  framework_meterpeak_range: the Meters page's peak of a single peak, the lowest and the highest reading over the
      peak's place against the tone's frequency, for 4x and a parabola by the 32-tap sinc, the same in two half-band
      steps, and BS.1770-4's printed 48-tap FIR (scope_interp/meter_peak_numbers.py does the reading).
  framework_meterpeak_now, _parabola, _oversample, _candidates: the meters' designs P-a (as now), P-b, P-c and P-d.
In the plan, in the order the section first cites them: Figure 454 _scopeint_now, 455 _scopeint_short, 456
_scopeint_moire, 457 _scopeint_underread, 458 _scopeint_page, 459 _scopeint_trace, 460 _scopeint_summary, 461
_scopeint_ets, 462 _meterpeak_now, 463 _meterpeak_parabola, 464 _meterpeak_oversample, 465 _meterpeak_range and 466
_meterpeak_candidates.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. Plots in the plotting guide's
style: Arial, 8 pt, the restrained palette, 600 dpi PNG. Every PNG goes to notes/framework/figures/ (the plan embeds
it) and every PDF to the git-ignored research_records/scope_interp/local/.
Run:  python fig_scope_interp.py [figure name ...]   (all of them without a name)
"""
import math
import shutil
import sys
from pathlib import Path

import flow_style
import matplotlib.pyplot as plt
import numpy as np
from flow_style import COLORS, Diagram, _tint
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "scope_interp" / "local"
FS = 48000.0

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "data": ("Samples, trace or picture", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=3, top_extra=0.06)


# ---- the reconstruction ---------------------------------------------------------------------------------------------

def kernel(u, H=16, beta=5.0):
    """Plan Eq. 211's form: sinc(u) times Kaiser's window over |u| < H."""
    u = np.asarray(u, dtype=float)
    w = np.where(np.abs(u) < H, np.i0(beta * np.sqrt(np.clip(1 - (u / H) ** 2, 0, None))) / np.i0(beta), 0.0)
    return np.sinc(u) * w


def reconstruct(x, t, H=16, beta=5.0):
    """The samples x (at whole frames 0 .. len - 1) read at the times t (frames)."""
    n = np.arange(len(x))
    return np.array([np.sum(x * kernel(tt - n, H, beta)) for tt in t])


# ---- plots ------------------------------------------------------------------------------------------------------------

def configure_plots():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def add_notes(ax, notes, lines):
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)


def save_plot(fig, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)


def short():
    configure_plots()
    f, A, phi = 15370.0 / FS, 0.8, 0.4
    pad = 40  # frames beyond each edge, so that the reconstruction inside the span has its taps
    n = np.arange(-pad, 24 + pad)
    x = A * np.cos(2 * math.pi * f * n + phi)
    t = np.linspace(0, 23, 1200)
    y = reconstruct(x, t + pad)
    true = A * np.cos(2 * math.pi * f * t + phi)
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    notes.axis("off")
    us = 1e6 / FS
    ax.plot(t * us, true, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)), label="The tone itself")
    ax.plot(np.arange(24) * us, x[pad:pad + 24], color=COLORS["warm_accent"], linewidth=1.5, label="Lines, as now")
    ax.plot(t * us, y, color=COLORS["primary"], linewidth=1.5, label="Windowed sinc, 32 taps")
    ax.plot(np.arange(24) * us, x[pad:pad + 24], "o", markersize=3, color=COLORS["text"], label="Samples")
    ax.set_xlim(0, 23 * us)
    ax.set_ylim(-1.0, 1.0)
    ax.set_xlabel(r"Time, $t$ ($\mu$s)")
    ax.set_ylabel("Value (FS)")
    worst = float(np.max(np.abs(y - true)))
    add_notes(ax, notes, ["15.37 kHz at 48 kHz, 0.8 FS", "3.1 samples a period",
                          "24 samples on 1200 px", f"reconstruction off by at", f"most {worst:.1e} FS here"])
    save_plot(fig, "framework_scopeint_short")
    print(f"short: the reconstruction differs from the tone by at most {worst:.2e} FS")


def moire():
    configure_plots()
    f, A = 15950.0 / FS, 1.0
    cols, k = 1200, 8
    frames = cols * k
    pad = 40
    n = np.arange(-pad, frames + pad)
    x = A * np.cos(2 * math.pi * f * n + 0.7)
    raw = x[pad:pad + frames].reshape(cols, k)
    lo_raw, hi_raw = raw.min(axis=1), raw.max(axis=1)
    # 4 points a frame over each column, the largest and smallest refined by a parabola through their neighbours
    L = 4
    tt = np.arange(-1, frames * L + 1) / L  # one point beyond each end for the parabola
    yy = np.empty(len(tt))
    for i0 in range(0, len(tt), 4096):
        seg = tt[i0:i0 + 4096]
        base = np.floor(seg).astype(int)
        acc = np.zeros(len(seg))
        for kk in range(-15, 17):
            idx = base + kk + pad
            acc += x[idx] * kernel(seg - (base + kk))
        yy[i0:i0 + 4096] = acc

    def refine(ym, y0, yp, sign):
        # only at a point that is a true extreme among its neighbours: at a column's edge on a slope the point itself
        # is the column's extreme, and a parabola there would reach outside the column
        den = ym - 2 * y0 + yp
        ok = (sign * den < 0) & (sign * (y0 - ym) >= 0) & (sign * (y0 - yp) >= 0)
        out = y0.copy()
        out[ok] = y0[ok] - (yp[ok] - ym[ok]) ** 2 / (8 * den[ok])
        return out

    hi_rec, lo_rec = np.empty(cols), np.empty(cols)
    for c in range(cols):
        a = 1 + c * k * L
        seg = yy[a:a + k * L]
        i = int(np.argmax(seg))
        hi_rec[c] = refine(yy[a + i - 1:a + i], yy[a + i:a + i + 1], yy[a + i + 1:a + i + 2], 1)[0]
        j = int(np.argmin(seg))
        lo_rec[c] = refine(yy[a + j - 1:a + j], yy[a + j:a + j + 1], yy[a + j + 1:a + j + 2], -1)[0]
    fig = plt.figure(figsize=(6.1, 3.6), constrained_layout=True)
    axs = fig.subplots(2, 1, sharex=True)
    tc = (np.arange(cols) + 0.5) * k / FS * 1e3
    for ax, lo, hi, colour, title in ((axs[0], lo_raw, hi_raw, COLORS["warm_accent"],
                                       "Each column's extremes from the raw samples, as now"),
                                      (axs[1], lo_rec, hi_rec, COLORS["primary"],
                                       "From the reconstruction, 4 points a frame and a parabola")):
        ax.vlines(tc, lo, hi, color=colour, linewidth=0.5)
        ax.set_ylim(-1.15, 1.15)
        ax.set_ylabel("Value (FS)")
        ax.set_title(title, loc="left")
    axs[1].set_xlim(0, cols * k / FS * 1e3)
    axs[1].set_xlabel(r"Time, $t$ (ms); 15.95 kHz, 1 FS, 8 frames a column")
    save_plot(fig, "framework_scopeint_moire")
    print(f"moire: raw tops from {hi_raw.min():.3f} to {hi_raw.max():.3f}; reconstructed tops from {hi_rec.min():.4f} "
          f"to {hi_rec.max():.4f}")


def underread():
    configure_plots()
    f = np.linspace(0.005, 0.45, 400)
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    notes.axis("off")
    styles = {1: COLORS["warm_accent"], 2: COLORS["brown_accent"], 4: COLORS["primary"]}
    names = {1: "Samples", 2: "2 points a frame", 4: "4 points a frame"}
    for L, col in styles.items():
        a = np.pi * f / L
        ax.plot(f, -20 * np.log10(np.cos(a)), color=col, linewidth=1.5, label=names[L])
        ax.plot(f, -20 * np.log10(np.cos(a) * (1 + 0.5 * np.sin(a) ** 2)), color=col, linewidth=1.5,
                linestyle=(0, (5, 2)), label=f"{names[L]}, parabola")
    # the check: 4 points a frame with the parabola, worst over the peak's place, by search
    fp = np.linspace(0.05, 0.45, 9)
    wp = []
    t = np.arange(-3, 4) / 4  # points a quarter frame apart around the peak
    for ff in fp:
        worst = 1.0
        for dl in np.linspace(0, 0.25, 400, endpoint=False):  # the peak's place between two points
            y = np.cos(2 * math.pi * ff * (t - dl))
            i = int(np.argmax(y[1:-1])) + 1
            ym, y0, yp = y[i - 1], y[i], y[i + 1]
            den = ym - 2 * y0 + yp
            worst = min(worst, y0 - (yp - ym) ** 2 / (8 * den) if den < 0 else y0)
        wp.append(-20 * math.log10(worst))
    ax.plot(fp, wp, "o", markersize=3, color=COLORS["text"], label="Search, 4 points")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(0, 0.45)
    ax.set_ylim(1e-5, 30)
    ax.set_xlabel(r"Tone's frequency, $f/f_s$")
    ax.set_ylabel("True peak missed at worst (dB)")
    add_notes(ax, notes, ["solid: the largest point,", r"$20\log_{10}\cos(\pi f/(L f_s))$", "dashed: a parabola through",
                          "it and its neighbours"])
    save_plot(fig, "framework_scopeint_underread")
    print("underread: search at 4 points with the parabola, dB:", " ".join(f"{v:.4f}" for v in wp))


def meter_range():
    configure_plots()
    sys.path.insert(0, str(HERE / "scope_interp"))
    import meter_peak_numbers as mp
    fgrid = np.round(np.arange(0.005, 0.4501, 0.005), 3)
    deltas = np.linspace(0, 1, 80, endpoint=False)
    rows = (("4x+par", "4 points a frame, parabola", COLORS["primary"], "-"),
            ("halfband+par", "the same in two half-band steps", COLORS["cool_accent"], (0, (4, 2))),
            ("BS.1770", "BS.1770-4's printed filter", COLORS["warm_accent"], "-"))
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    notes.axis("off")
    for m, label, col, ls in rows:
        lo, hi = [], []
        for ff in fgrid:
            r = []
            for d in deltas:
                x = np.cos(2 * math.pi * ff * (mp.N - d))
                tt, yy = mp.points(m, x, d)
                r.append(mp.peak(tt, yy, d, m.endswith("+par")))
            lo.append(20 * math.log10(min(r)))
            hi.append(20 * math.log10(max(r)))
        ax.fill_between(fgrid, lo, hi, color=col, alpha=0.25, linewidth=0)
        ax.plot(fgrid, lo, color=col, linewidth=1.5, linestyle=ls, label=label)
        ax.plot(fgrid, hi, color=col, linewidth=1.5, linestyle=ls)
        print(f"meter_range {m}: lowest {min(lo):+.3f} dB, highest {max(hi):+.3f} dB; at 0.45 fs {lo[-1]:+.3f} to "
              f"{hi[-1]:+.3f} dB")
    ax.axhline(0, color=COLORS["annotation"], linewidth=0.8)
    ax.set_xlim(0, 0.45)
    ax.set_ylim(-0.6, 0.3)
    ax.set_xlabel(r"Tone's frequency, $f/f_s$")
    ax.set_ylabel("Reading against the true peak (dB)")
    add_notes(ax, notes, ["a single peak; each band", "from the lowest to the", "highest reading over the",
                          "peak's place; the printed", "filter falls to −3.1 dB", "at 0.45 fs, off the plot"])
    save_plot(fig, "framework_meterpeak_range")


# ---- flow diagrams ----------------------------------------------------------------------------------------------------

def save_diagram(d, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.save(LOCAL / name)
    shutil.move(str(LOCAL / f"{name}.png"), str(FIG / f"{name}.png"))


def now():
    d = Diagram(cols=4, rows=2, verdict="Case A, as now: the samples joined or dotted; long spans from the raw "
                "samples' extremes", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input samples", ["the span around", "the trigger, at its", "fractional time"], role="data")
    d.block("eng", 1, 0, "Scope trace", ["the samples, or", "each column's raw", "extremes"], role="eng")
    d.block("pg", 2, 0, "Page", ["lines or dots", "between the", "samples"], role="page")
    d.block("short", 3, 0, "Short spans", ["straight lines,", "not the waveform"], role="limit")
    d.block("long", 0, 1, "Long spans", ["raw extremes miss", "the peaks: moire"], role="limit")
    d.block("per", 1, 1, "Persistence", ["counts the same", "samples' lines", "and extremes"], role="eng")
    d.link("in", "eng")
    d.link("eng", "pg")
    d.link("pg", "short")
    d.link("eng", "per", sa="b", sb="t", fa=0.6, fb=0.6)
    d.link("eng", "long", sa="b", sb="t", fa=0.2)
    d.link("per", "pg", sa="r", sb="b")
    return d


def page():
    d = Diagram(cols=4, rows=2, verdict="Case B: the page reconstructs short spans; long spans and persistence stay "
                "as now", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input samples", ["the span and a", "few frames past", "each end"], role="data")
    d.block("eng", 1, 0, "Scope trace", ["the samples, or", "each column's raw", "extremes"], role="eng")
    d.block("pg", 2, 0, "Page", ["windowed sinc", "at the plot's", "pixels, any zoom"], role="page")
    d.block("draw", 3, 0, "Drawn trace", ["smooth at short", "spans"], role="data")
    d.block("long", 0, 1, "Long spans", ["the raw extremes'", "moire stays"], role="limit")
    d.block("per", 1, 1, "Persistence", ["still counts the", "samples' lines"], role="limit")
    d.link("in", "eng")
    d.link("eng", "pg")
    d.link("pg", "draw")
    d.link("eng", "per", sa="b", sb="t", fa=0.6, fb=0.6)
    d.link("eng", "long", sa="b", sb="t", fa=0.2)
    return d


def trace():
    d = Diagram(cols=4, rows=2, verdict="Case C: the engine reconstructs each trace, between the samples or as true "
                "extremes", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Input samples", ["the span and a", "few frames past", "each end"], role="data")
    d.block("rec", 1, 0, "Reconstruction", ["windowed sinc,", "a few points", "a frame"], role="eng")
    d.block("tr", 2, 0, "Scope trace", ["points, or each", "column's true", "extremes"], role="eng")
    d.block("pg", 3, 0, "Page", ["draws them as", "now"], role="page")
    d.block("cost", 1, 1, "Cost per trace", ["grows with the", "span"], role="limit")
    d.block("per", 2, 1, "Persistence", ["counts the same", "reconstruction"], role="eng")
    d.link("in", "rec")
    d.link("rec", "tr")
    d.link("tr", "pg")
    d.link("rec", "cost", sa="b", sb="t")
    d.link("tr", "per", sa="b", sb="t")
    d.link("per", "pg", sa="r", sb="b")
    return d


def summary():
    d = Diagram(cols=4, rows=2, verdict="Case D: as case C, with long spans' true extremes kept once per input frame",
                verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Input samples", ["as they arrive,", "every block"], role="data")
    d.block("sum", 1, 0, "Peak summary", ["each short block's", "reconstructed", "extremes"], role="eng")
    d.block("tr", 2, 0, "Scope trace", ["long spans: the", "columns from the", "summary"], role="eng")
    d.block("pg", 3, 0, "Page", ["draws them as", "now"], role="page")
    d.block("cost", 1, 1, "Cost", ["once per frame,", "whatever the", "traces"], role="eng")
    d.block("short", 2, 1, "Short spans", ["reconstructed per", "trace, as case C"], role="eng")
    d.link("in", "sum")
    d.link("sum", "tr")
    d.link("tr", "pg")
    d.link("sum", "cost", sa="b", sb="t", kind="control")
    d.link("tr", "short", sa="b", sb="t", kind="control")
    return d


def ets():
    d = Diagram(cols=4, rows=2, verdict="Case E: equivalent-time sampling could add only what the converter's filter "
                "leaves above half the rate", verdict_kind="bad", **GRID)
    d.block("in", 0, 0, "Repeated signal", ["triggers at many", "fractions of a", "frame"], role="data")
    d.block("tdc", 1, 0, "Trigger time", ["from the samples,", "or from the", "tone's phase"], role="eng")
    d.block("merge", 2, 0, "Merge", ["the samples of", "many triggers on", "a fine grid"], role="eng")
    d.block("pg", 3, 0, "Page", ["a denser trace", "after many", "triggers"], role="page")
    d.block("below", 1, 1, "Below half rate", ["one trace already", "determines the", "signal"], role="limit")
    d.block("above", 2, 1, "Above half rate", ["only the filter's", "transition band,", "folded"], role="limit")
    d.link("in", "tdc")
    d.link("tdc", "merge")
    d.link("merge", "pg")
    d.link("merge", "below", sa="b", sb="t", fa=0.25)
    d.link("merge", "above", sa="b", sb="t", fa=0.6, fb=0.6)
    return d


def peak_now():
    d = Diagram(cols=4, rows=2, verdict="Case P-a, as now: the meters' peaks are the largest samples",
                verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input samples", ["every frame of", "every channel"], role="data")
    d.block("bank", 1, 0, "Meter bank", ["each interval's", "largest and", "smallest sample"], role="eng")
    d.block("hold", 2, 0, "Holds", ["the largest since", "the reset"], role="eng")
    d.block("pg", 3, 0, "Meters page", ["Peak, Max, Min,", "Pk-pk, Crest", "and the holds"], role="page")
    d.block("miss", 0, 1, "Between samples", ["transients and", "high tones", "read low"], role="limit")
    d.block("clip", 1, 1, "Clipped flag", ["a sample at", "full scale"], role="eng")
    d.link("in", "bank")
    d.link("bank", "hold")
    d.link("hold", "pg")
    d.link("bank", "miss", sa="b", sb="t", fa=0.2)
    d.link("bank", "clip", sa="b", sb="t", fa=0.6, fb=0.6)
    d.link("clip", "pg", sa="r", sb="b")
    return d


def peak_parabola():
    d = Diagram(cols=4, rows=2, verdict="Case P-b: a parabola through each local largest sample; next to free",
                verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input samples", ["every frame of", "every channel"], role="data")
    d.block("loc", 1, 0, "Local largest", ["a sample above", "both neighbours,", "near the peak"], role="eng")
    d.block("par", 2, 0, "Parabola", ["through it and", "its neighbours"], role="eng")
    d.block("pg", 3, 0, "Meters page", ["the peaks, set", "by the gear"], role="page")
    d.block("hi", 2, 1, "High frequencies", ["three samples", "too far apart"], role="limit")
    d.link("in", "loc")
    d.link("loc", "par")
    d.link("par", "pg")
    d.link("par", "hi", sa="b", sb="t")
    return d


def peak_oversample():
    d = Diagram(cols=4, rows=2, verdict="Case P-c: four points a frame and a parabola: close to the true peak",
                verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Input samples", ["every frame of", "every channel"], role="data")
    d.block("ovs", 1, 0, "Oversampling", ["four points a", "frame, one step", "or two"], role="eng")
    d.block("par", 2, 0, "Largest point", ["and a parabola", "through its", "neighbours"], role="eng")
    d.block("pg", 3, 0, "Meters page", ["the peaks, set", "by the gear"], role="page")
    d.block("cost", 1, 1, "Cost", ["multiply-adds on", "every frame"], role="limit")
    d.block("lag", 2, 1, "Lag", ["each interval's", "peaks read a few", "frames later"], role="eng")
    d.link("in", "ovs")
    d.link("ovs", "par")
    d.link("par", "pg")
    d.link("ovs", "cost", sa="b", sb="t")
    d.link("par", "lag", sa="b", sb="t", kind="control")
    return d


def peak_candidates():
    d = Diagram(cols=4, rows=2, verdict="Case P-d: oversampling near the peak only; the worst case costs as P-c",
                verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input samples", ["every frame of", "every channel"], role="data")
    d.block("gate", 1, 0, "Gate", ["samples within a", "margin of the", "running peak"], role="eng")
    d.block("ovs", 2, 0, "Oversampling", ["around them only,", "with the parabola"], role="eng")
    d.block("pg", 3, 0, "Meters page", ["the peaks, set", "by the gear"], role="page")
    d.block("tone", 1, 1, "A loud high tone", ["passes the gate", "at every frame"], role="limit")
    d.link("in", "gate")
    d.link("gate", "ovs")
    d.link("ovs", "pg")
    d.link("gate", "tone", sa="b", sb="t")
    return d


DIAGRAMS = {"framework_scopeint_now": now, "framework_scopeint_page": page, "framework_scopeint_trace": trace,
            "framework_scopeint_summary": summary, "framework_scopeint_ets": ets,
            "framework_meterpeak_now": peak_now, "framework_meterpeak_parabola": peak_parabola,
            "framework_meterpeak_oversample": peak_oversample, "framework_meterpeak_candidates": peak_candidates}
PLOTS = {"framework_scopeint_short": short, "framework_scopeint_moire": moire,
         "framework_scopeint_underread": underread, "framework_meterpeak_range": meter_range}


def main():
    names = sys.argv[1:] or list(PLOTS) + list(DIAGRAMS)
    for name in names:
        if name in PLOTS:
            PLOTS[name]()
        else:
            save_diagram(DIAGRAMS[name](), name)
        print("made", name)


if __name__ == "__main__":
    main()
