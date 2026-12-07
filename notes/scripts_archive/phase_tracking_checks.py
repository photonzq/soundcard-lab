"""Check runner and figure: how a lock-in reference keeps its phase over long runs (a few seconds of computation).

The reference phase of sample n is phi(n) = 2 pi f_r n / f_s + phi_0. Four ways of producing it are compared at
f_s = 192 kHz and a reference frequency f_r = 1234.5678 Hz (not a round fraction of f_s):

  integer NCO, 64-bit   A(n) = n * D mod 2^64, D = round(f_r / f_s * 2^64); exact by construction, taken as the truth
                        (the requested f_r is met to f_s / 2^65)
  integer NCO, 32-bit   A(n) = n * D32 mod 2^32; its frequency is off by up to f_s / 2^33, so its phase drifts linearly
  float64 accumulator   phi += dphi, wrapped into [0, 2 pi) at every step
  float32 accumulator   the same in 32-bit floats
  float64 direct        phi = 2 pi * frac(f_r * n / f_s) computed in 64-bit floats from the sample index

The accumulators are run sample by sample for one hour of samples (691.2 million steps, numba); their errors against
the 64-bit NCO are recorded at log-spaced sample counts. The checks print value, reference, error and tolerance.
It also prints how long 32-bit and 64-bit frame counters last before they wrap.

Writes figures/phase_error_growth.png (600 dpi) and .pdf, and ../research_records/phase_tracking_checks_output.txt.
Run:  python phase_tracking_checks.py
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numba  # noqa: E402
import numpy as np  # noqa: E402

FS = 192_000
FR = 1234.5678
TWO_PI = 2 * np.pi
HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures" / "phase_error_growth"
OUT = HERE.parent / "research_records" / "phase_tracking_checks_output.txt"
N_HOUR = FS * 3600

D64 = int(round(FR / FS * 2 ** 64))
D32 = int(round(FR / FS * 2 ** 32))
F64 = D64 * FS / 2 ** 64          # frequency the 64-bit NCO actually makes (the truth here)
F32 = D32 * FS / 2 ** 32


def exact_phase(n):
    """Phase of the 64-bit NCO at sample n, in radians, from exact integer arithmetic."""
    return (int(n) * D64 % 2 ** 64) / 2 ** 64 * TWO_PI


def wrap(x):
    return (x + np.pi) % TWO_PI - np.pi


@numba.njit
def run_accumulators(n_total, checkpoints, d32, d64):
    out32 = np.empty(checkpoints.size)
    out64 = np.empty(checkpoints.size)
    acc32 = np.float32(0.0)
    acc64 = 0.0
    two_pi32 = np.float32(2 * np.pi)
    two_pi64 = 2 * np.pi
    k = 0
    for n in range(1, n_total + 1):
        acc32 = acc32 + d32
        if acc32 >= two_pi32:
            acc32 = acc32 - two_pi32
        acc64 = acc64 + d64
        if acc64 >= two_pi64:
            acc64 = acc64 - two_pi64
        if k < checkpoints.size and n == checkpoints[k]:
            out32[k] = acc32
            out64[k] = acc64
            k += 1
    return out32, out64


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    lines = []

    def say(s=""):
        print(s)
        lines.append(s)

    ok = True

    def check(name, value, ref, tol):
        nonlocal ok
        err = abs(value - ref)
        good = err <= tol
        ok &= good
        say(f"  {'ok  ' if good else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.2g}, "
            f"tolerance {tol:.2g}")

    say(f"f_s = {FS} Hz, f_r requested = {FR} Hz")
    say(f"64-bit NCO: D = {D64}, frequency {F64:.15f} Hz (resolution f_s/2^64 = {FS / 2 ** 64:.3e} Hz)")
    say(f"32-bit NCO: D = {D32}, frequency {F32:.9f} Hz (resolution f_s/2^32 = {FS / 2 ** 32:.3e} Hz), "
        f"offset from the 64-bit NCO {F32 - F64:.3e} Hz")
    say()
    say("Frame counters: time to wrap at 192 kHz, T = 2^B / f_s")
    say(f"   32-bit: {2 ** 32 / FS:.1f} s = {2 ** 32 / FS / 3600:.2f} h")
    say(f"   64-bit: {2 ** 64 / FS / 3.15576e7:.3e} years")
    say()
    say("check runner")
    check("32-bit counter wrap time (h)", 2 ** 32 / FS / 3600, 6.2138, 1e-3)
    check("worst 32-bit NCO frequency error f_s/2^33 (Hz)", FS / 2 ** 33, 2.2352e-5, 1e-8)
    check("this case's 32-bit NCO offset, against the bound f_s/2^33 (Hz)", abs(F32 - F64), 0.0, FS / 2 ** 33)
    check("64-bit NCO offset from the request, against the bound f_s/2^65 (Hz)", abs(F64 - FR), 0.0, FS / 2 ** 65)

    cps = np.unique(np.round(np.logspace(3, np.log10(N_HOUR), 40)).astype(np.int64))
    d32 = np.float32(TWO_PI * D64 / 2 ** 64)
    d64 = TWO_PI * D64 / 2 ** 64
    a32, a64 = run_accumulators(N_HOUR, cps, d32, d64)
    exact = np.array([exact_phase(n) for n in cps])
    err32 = np.abs(wrap(a32.astype(np.float64) - exact))
    err64 = np.abs(wrap(a64 - exact))
    nco32 = np.abs(wrap(np.array([(int(n) * D32 % 2 ** 32) / 2 ** 32 * TWO_PI for n in cps]) - exact))
    direct64 = np.abs(wrap(np.array([TWO_PI * (F64 * n / FS % 1.0) for n in cps]) - exact))
    t = cps / FS

    say()
    say("Phase error against the 64-bit NCO (rad)")
    say(f"{'time (s)':>12s} {'float32 acc':>14s} {'float64 acc':>14s} {'32-bit NCO':>14s} {'float64 direct':>15s}")
    for i in np.unique(np.r_[np.searchsorted(cps, [FS, 10 * FS, 60 * FS, 600 * FS]), len(cps) - 1]):
        say(f"{t[i]:12.1f} {err32[i]:14.3e} {err64[i]:14.3e} {nco32[i]:14.3e} {direct64[i]:15.3e}")
    n_day = FS * 86400
    day_nco32 = abs(wrap((n_day * D32 % 2 ** 32) / 2 ** 32 * TWO_PI - exact_phase(n_day)))
    day_direct = abs(wrap(TWO_PI * (F64 * n_day / FS % 1.0) - exact_phase(n_day)))
    say(f"{86400.0:12.1f} {'(not run)':>14s} {'(not run)':>14s} {day_nco32:14.3e} {day_direct:15.3e}")
    say()
    pred = TWO_PI * abs(F32 - F64) * 3600
    check("32-bit NCO error after 1 h equals 2 pi |df| t (rad)", nco32[-1], wrap(pred) if pred > np.pi else pred, 1e-6)

    fig_plot(t, err32, err64, nco32, direct64)
    say(f"\nsaved {FIG.with_suffix('.png').name} | checks {'passed' if ok else 'FAILED'}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fig_plot(t, err32, err64, nco32, direct64):
    colors = {"primary": "#385C9E", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95", "grey": "#6F6F6F",
              "text": "#272727"}
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "legend.frameon": False,
        "savefig.facecolor": "white", "savefig.bbox": "tight", "text.color": colors["text"],
        "axes.labelcolor": colors["text"],
    })
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    notes.axis("off")
    floor = 1e-16
    ax.loglog(t, np.maximum(err32, floor), color=colors["warm"], lw=1.5, label="float32 accumulator")
    ax.loglog(t, np.maximum(err64, floor), color=colors["primary"], lw=1.5, label="float64 accumulator")
    ax.loglog(t, np.maximum(nco32, floor), color=colors["purple"], lw=1.5, linestyle=(0, (5, 2)),
              label="32-bit integer NCO")
    ax.loglog(t, np.maximum(direct64, floor), color=colors["cool"], lw=1.5, linestyle=":",
              label="float64 from the\nsample index")
    tt = np.array([t[0], t[-1]])
    ax.loglog(tt, 2 * np.pi * FS / 2 ** 65 * tt, color=colors["grey"], lw=1.5, linestyle=(0, (1, 1)),
              label="64-bit NCO: bound for\nthe requested frequency")
    ax.set_xlabel(r"Time since the start, $t$ (s)")
    ax.set_ylabel(r"Phase error, $|\delta\varphi|$ (rad)")
    ax.set_ylim(1e-17, 10)
    notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0, 1), borderaxespad=0,
                 borderpad=0, labelspacing=1.0)
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG.with_suffix(".png"), dpi=600)
    fig.savefig(FIG.with_suffix(".pdf"))
    plt.close(fig)


if __name__ == "__main__":
    main()
