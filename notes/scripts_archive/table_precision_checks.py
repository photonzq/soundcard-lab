"""Check runner and figure (a few seconds): is a cosine table precise enough for a lock-in reference?

A 64-bit integer oscillator A(n) = n D (mod 2^64) drives the reference. Variants of the phase-to-amplitude step:

  table 4096, truncated     index = top 12 bits of A
  table 4096, rounded       index = top 12 bits of A + half a table step
  table 4096, interpolated  top 12 bits select an entry, the next bits interpolate linearly to the next entry
  table 65536, rounded      index = top 16 bits of A, rounded
  sin and cos               exact in 64-bit floats (the reference for all errors)

For 200 reference frequencies spread at random over 10 Hz to 20 kHz (f_s = 192 kHz), each variant's cosine output is
compared with the exact cosine over 2^18 samples:
  spur level    largest spectral line of the error signal, away from f_r, relative to the reference amplitude (dBc);
                Hann window, error lines measured against the window's coherent gain
  lock-in bias  amplitude and phase error of the complex demodulation (I + jQ) of a full-scale input tone at f_r
The worst case and the median over the 200 frequencies are printed. A numba loop times the mixing core of each
variant (as phase_overhead_benchmark.py), standing in for C.

Writes ../research_records/table_precision_checks_output.txt and figures/table_spurs.png (600 dpi) and .pdf.
Run:  python table_precision_checks.py
"""
import platform
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numba  # noqa: E402
import numpy as np  # noqa: E402

FS = 192_000
N = 2 ** 18
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "research_records" / "table_precision_checks_output.txt"
FIG = HERE.parent / "figures" / "table_spurs"
TAB12 = np.cos(2 * np.pi * np.arange(4097) / 4096)          # one guard entry for interpolation
TAB16 = np.cos(2 * np.pi * np.arange(65536) / 65536)


def phases_u64(d, n):
    """A(n) = n d mod 2^64 as uint64, exact."""
    return (np.arange(n, dtype=np.uint64) * np.uint64(d))


def ref_exact(a):
    return np.cos(a.astype(np.float64) * (2 * np.pi / 2.0 ** 64)), np.sin(a.astype(np.float64) * (2 * np.pi / 2.0 ** 64))


def t12_trunc(a):
    i = (a >> np.uint64(52)).astype(np.int64)
    return TAB12[i], TAB12[(i - 1024) & 4095]


def t12_round(a):
    i = ((a + np.uint64(1 << 51)) >> np.uint64(52)).astype(np.int64) & 4095
    return TAB12[i], TAB12[(i - 1024) & 4095]


def t12_interp(a):
    i = (a >> np.uint64(52)).astype(np.int64)
    frac = ((a << np.uint64(12)) >> np.uint64(12)).astype(np.float64) / 2.0 ** 52
    c = TAB12[i] + frac * (TAB12[i + 1] - TAB12[i])
    j = (i - 1024) & 4095
    s = TAB12[j] + frac * (TAB12[j + 1] - TAB12[j])
    return c, s


def t16_round(a):
    i = ((a + np.uint64(1 << 47)) >> np.uint64(48)).astype(np.int64) & 65535
    return TAB16[i], TAB16[(i - 16384) & 65535]


VARIANTS = [("table 4096, truncated", t12_trunc), ("table 4096, rounded", t12_round),
            ("table 4096, interpolated", t12_interp), ("table 65536, rounded", t16_round)]


def spur_dbc(err, fr):
    w = np.hanning(N)
    spec = np.abs(np.fft.rfft(err * w)) * 2 / w.sum()
    k = int(round(fr / FS * N))
    spec[max(0, k - 4):k + 5] = 0.0                     # the line at f_r is the bias, reported separately
    return 20 * np.log10(max(spec.max(), 1e-300))


@numba.njit
def mix_interp(x, d, tab):
    i_acc = 0.0
    q_acc = 0.0
    a = np.uint64(0)
    for n in range(x.size):
        idx = np.int64(a >> np.uint64(52))
        frac = np.float64((a << np.uint64(12)) >> np.uint64(12)) * (1.0 / 4503599627370496.0)
        c = tab[idx] + frac * (tab[idx + 1] - tab[idx])
        j = (idx - 1024) & 4095
        s = tab[j] + frac * (tab[j + 1] - tab[j])
        i_acc += x[n] * c
        q_acc += x[n] * s
        a += d
    return i_acc, q_acc


@numba.njit
def mix_round16(x, d, tab):
    i_acc = 0.0
    q_acc = 0.0
    a = np.uint64(0)
    half = np.uint64(1 << 47)
    for n in range(x.size):
        idx = np.int64((a + half) >> np.uint64(48)) & 65535
        i_acc += x[n] * tab[idx]
        q_acc += x[n] * tab[(idx - 16384) & 65535]
        a += d
    return i_acc, q_acc


@numba.njit
def mix_round12(x, d, tab):
    i_acc = 0.0
    q_acc = 0.0
    a = np.uint64(0)
    half = np.uint64(1 << 51)
    for n in range(x.size):
        idx = np.int64((a + half) >> np.uint64(52)) & 4095
        i_acc += x[n] * tab[idx]
        q_acc += x[n] * tab[(idx - 1024) & 4095]
        a += d
    return i_acc, q_acc


@numba.njit
def mix_sincos(x, d, k):
    i_acc = 0.0
    q_acc = 0.0
    a = np.uint64(0)
    for n in range(x.size):
        phi = a * k
        i_acc += x[n] * np.cos(phi)
        q_acc += x[n] * np.sin(phi)
        a += d
    return i_acc, q_acc


def best_ns(fn, *args):
    fn(*args)
    t = []
    for _ in range(7):
        t0 = time.perf_counter()
        fn(*args)
        t.append(time.perf_counter() - t0)
    return min(t) / args[0].size * 1e9


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    rng = np.random.default_rng(13)
    freqs = np.exp(rng.uniform(np.log(10.0), np.log(20_000.0), 200))
    res = {name: {"spur": [], "amp": [], "phase": []} for name, _ in VARIANTS}
    for fr in freqs:
        d = int(round(fr / FS * 2 ** 64))
        a = phases_u64(d, N)
        c0, s0 = ref_exact(a)
        x = c0 * np.cos(0.3) - s0 * np.sin(0.3)          # input tone cos(phi + 0.3) at f_r
        z0 = np.mean(x * (c0 - 1j * s0))
        for name, fn in VARIANTS:
            c, s = fn(a)
            res[name]["spur"].append(spur_dbc(c - c0, fr))
            z = np.mean(x * (c - 1j * s))
            res[name]["amp"].append(abs(abs(z) / abs(z0) - 1))
            res[name]["phase"].append(abs(np.angle(z / z0)))

    lines = [f"Python {platform.python_version()} | numpy {np.__version__} | numba {numba.__version__} | "
             f"CPU: {platform.processor()}",
             f"200 reference frequencies, log-uniform over 10 Hz to 20 kHz, f_s = {FS} Hz, {N} samples each",
             f"{'variant':<28s} {'worst spur':>11s} {'median spur':>12s} {'worst amp. error':>17s} "
             f"{'worst phase error':>18s}"]
    for name, _ in VARIANTS:
        r = res[name]
        lines.append(f"{name:<28s} {max(r['spur']):8.1f} dBc {np.median(r['spur']):8.1f} dBc "
                     f"{max(r['amp']):17.2e} {max(r['phase']):14.2e} rad")

    x = np.cos(2 * np.pi * 1234.5678 * np.arange(FS * 10) / FS)
    d = np.uint64(int(round(1234.5678 / FS * 2 ** 64)))
    timing = [("table 4096, rounded", best_ns(mix_round12, x, d, TAB12[:4096].copy())),
              ("table 4096, interpolated", best_ns(mix_interp, x, d, TAB12)),
              ("table 65536, rounded", best_ns(mix_round16, x, d, TAB16)),
              ("sin and cos", best_ns(mix_sincos, x, d, 2 * np.pi / 2.0 ** 64))]
    lines.append("mixing core, ns per sample (numba, fastest of 7 over 10 s at 192 kHz):")
    for name, t in timing:
        lines.append(f"   {name:<28s} {t:6.2f} ns  ({100 * t * FS / 1e9:.3f} % of one core)")
    lines.append("checks:")
    tr = res["table 4096, truncated"]
    lines.append(f"   truncation phase bias against pi/4096 = {np.pi / 4096:.4e} rad: worst {max(tr['phase']):.4e}, "
                 f"median {np.median(tr['phase']):.4e}")
    ro = res["table 4096, rounded"]
    lines.append(f"   rounding removes the bias: worst phase error {max(ro['phase']):.2e} rad "
                 f"(ok if below pi/4096/10 = {np.pi / 4096 / 10:.2e}): {'ok' if max(ro['phase']) < np.pi / 40960 else 'FAIL'}")
    step = 2 * np.pi / 4096
    lines.append(f"   interpolation error bound (pi/4096)^2 / 2 = {(step / 2) ** 2 / 2:.3e} "
                 f"= {20 * np.log10((step / 2) ** 2 / 2):.1f} dB; worst measured spur "
                 f"{max(res['table 4096, interpolated']['spur']):.1f} dBc")
    text = "\n".join(lines)
    print(text)
    OUT.write_text(text + "\n", encoding="utf-8")
    plot(res, timing)


def plot(res, timing):
    colors = ["#9E403D", "#385C9E", "#477A57", "#6B5B95"]
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
        "legend.frameon": False,
    })
    fig = plt.figure(figsize=(5.8, 2.6), constrained_layout=True)
    ax, notes = fig.subplots(2, 1, height_ratios=[2.2, 0.4])
    notes.axis("off")
    names = [n for n, _ in VARIANTS]
    y = np.arange(len(names))[::-1]
    for yi, name, c in zip(y, names, colors):
        s = np.array(res[name]["spur"])
        ax.plot(s, np.full(s.size, yi) + np.random.default_rng(1).uniform(-0.15, 0.15, s.size), ".", ms=2,
                color=c, alpha=0.6)
        ax.plot(s.max(), yi, "|", ms=12, mew=2, color=c)
    ax.axvline(-117, color="#767676", linestyle=(0, (5, 2)), lw=1.5,
               label="Converter noise in 20 kHz, relative to full scale (CS5381, Table 7)")
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlabel("Largest spur of the reference, 200 frequencies (dBc); bar: worst case")
    ax.set_xlim(-200, -40)
    notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0, 1), borderaxespad=0,
                 borderpad=0)
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG.with_suffix(".png"), dpi=600)
    fig.savefig(FIG.with_suffix(".pdf"))
    plt.close(fig)


if __name__ == "__main__":
    main()
