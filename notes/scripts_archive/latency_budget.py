"""Latency budget from the converter to the screen for three displays, with a check runner and a figure.

The latency of a displayed result is the sum of the stages it passes:

    tau = tau_conv + tau_drv + tau_blk + tau_meas + tau_ipc + tau_draw + tau_frame

  tau_conv   group delay of the converter's decimation filter: 5/fs = 26 us for the CS5381 at 192 kHz (Table 7)
  tau_drv    the driver's buffering, taken as one device period of 10 ms, the Windows default (Microsoft, Low
             Latency Audio)
  tau_blk    the processing block, 10 ms
  tau_meas   the measurement's own time: for a Welch spectrum the segment length N/fs; for a lock-in the time its
             low-pass needs to settle to 1 % after a step (computed here for a 4th-order Butterworth at 100 Hz); for
             a pulse the trapezoid's rise and flat top (20.8 us + 40 us)
  tau_ipc    hand-over between processes: median of the shared-memory test of latency_ipc_benchmark.py
  tau_draw   PyQtGraph set-data-and-paint, median of the same benchmark (the lock-in strip chart is taken as costing
             what the two 4096-point spectra cost; it was not timed separately)
  tau_frame  one display frame at 60 Hz

Prints each budget and writes figures/latency_budget.png (600 dpi) and .pdf.
Run:  python latency_budget.py
"""

import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import scipy.signal as sig  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "latency_budget"

FS = 192_000.0


def lockin_lowpass_times(fc=100.0, order=4, level=0.01):
    """Group delay at low frequency and the time to settle within `level` after a step, in seconds."""
    sos = sig.butter(order, fc, fs=FS, output="sos")
    b, a = sig.sos2tf(sos)
    with warnings.catch_warnings():   # the transfer-function form warns near DC; the check below confirms it
        warnings.simplefilter("ignore", UserWarning)
        w, gd = sig.group_delay((b, a), w=[1.0], fs=FS)
    n = int(0.2 * FS)
    step = sig.sosfilt(sos, np.ones(n))
    outside = np.flatnonzero(np.abs(step - 1.0) > level)
    t_settle = (outside[-1] + 1) / FS
    return gd[0] / FS, t_settle


def budgets():
    gd, t_settle = lockin_lowpass_times()
    common = dict(conv=5 / FS, drv=10e-3, blk=10e-3, ipc=0.127e-3, frame=1 / 60)
    rows = {
        "Welch spectrum, 16 384-point segments": dict(common, meas=16384 / FS, draw=6.09e-3),
        "Lock-in, 4th-order 100 Hz low-pass": dict(common, meas=t_settle, draw=6.09e-3),
        "Pulse into the MCA histogram": dict(common, meas=20.8e-6 + 40e-6, draw=5.51e-3),
    }
    return rows, gd, t_settle


STAGES = [("conv", "Converter's decimation filter"), ("drv", "Driver buffer, one device period"),
          ("blk", "Processing block"), ("meas", "The measurement's own time"),
          ("ipc", "Hand-over between processes"), ("draw", "Drawing (PyQtGraph)"),
          ("frame", "One display frame at 60 Hz"), ("total", "Total")]


def checks(rows, gd, t_settle):
    print("check runner")
    ok = True

    def check(name, value, ref, tol):
        nonlocal ok
        err = abs(value - ref)
        good = err <= tol
        ok &= good
        print(f"  {'ok  ' if good else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, "
              f"error {err:.2g}, tolerance {tol:.2g}")

    # Analog Butterworth prototype: poles p_k = wc exp(j pi (2k + n - 1) / (2n)), k = 1..n, all on |p| = wc.
    # The group delay of prod 1/(s - p_k) at w = 0 is sum_k (-Re p_k) / |p_k|^2 = (1/wc) sum_k sin((2k-1) pi/(2n)),
    # which for n = 4 is 2.6131 / wc. The digital filter (bilinear, fc << fs) must agree.
    n, wc = 4, 2 * np.pi * 100.0
    poles = wc * np.exp(1j * np.pi * (2 * np.arange(1, n + 1) + n - 1) / (2 * n))
    tau_analog = float(np.sum(-poles.real / np.abs(poles) ** 2))
    check("group delay of the digital filter against the analog prototype (s)", gd, tau_analog, 2e-5)
    check("analog prototype against (1/wc) sum sin((2k-1) pi/8) (s)", tau_analog,
          sum(np.sin((2 * k - 1) * np.pi / 8) for k in range(1, 5)) / wc, 1e-12)
    check("Welch segment length 16384/fs (ms)", rows["Welch spectrum, 16 384-point segments"]["meas"] * 1e3,
          85.333, 1e-3)
    return ok


def main():
    rows, gd, t_settle = budgets()
    ok = checks(rows, gd, t_settle)
    print(f"\nlock-in low-pass: group delay at low frequency {gd * 1e3:.2f} ms, 1 % settling {t_settle * 1e3:.2f} ms\n")
    for name, r in rows.items():
        r["total"] = sum(r[k] for k, _ in STAGES if k != "total")
        print(name)
        for k, label in STAGES:
            print(f"   {label:<36s} {r[k] * 1e3:9.3f} ms")
        print()

    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    fig = plt.figure(figsize=(6.2, 3.1), constrained_layout=True)
    ax, notes_ax = fig.subplots(2, 1, height_ratios=[2.7, 0.4])
    notes_ax.axis("off")
    y = np.arange(len(STAGES))[::-1]
    styles = [("o", COLORS["primary"]), ("s", COLORS["warm_accent"]), ("^", COLORS["cool_accent"])]
    offsets = [0.18, 0.0, -0.18]
    for (name, r), (marker, color), dy in zip(rows.items(), styles, offsets):
        ax.plot([r[k] * 1e3 for k, _ in STAGES], y + dy, linestyle="none", marker=marker, markersize=4,
                color=color, label=name)
    ax.axvline(100, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.5,
               label="0.1 s, the limit for an instantaneous feel")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 1000)
    ax.xaxis.set_major_locator(FixedLocator([0.01, 0.1, 1, 10, 100, 1000]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_yticks(y)
    ax.set_yticklabels([s[1] for s in STAGES])
    ax.set_ylim(-0.6, len(STAGES) - 0.4)
    ax.set_xlabel("Latency (ms)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                    borderaxespad=0.0, borderpad=0.0, ncol=2)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"), "| checks", "passed" if ok else "FAILED")


if __name__ == "__main__":
    main()
