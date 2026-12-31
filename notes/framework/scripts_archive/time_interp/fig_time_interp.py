"""The Time response of the FRA page computed as fra_time_from_response computes it (gateway/src/fra_calc.cpp) and four
times as finely, for framework_plan.md, Section 180: the figure framework_time_interp and the numbers of Table 412.

time_response() follows fra_time_from_response step by step, with one addition, `over`, the factor of Eq. (579): the
half spectrum is filled on the grid df = fs / N up to fs / 2 exactly as the gateway fills it, then padded with zeros to
over * N points, so that the inverse transform gives the same band-limited response at over * fs. The gateway's steps:
  - the points kept: finite, frequency above 0, sorted, a frequency within a relative 1e-12 of the one before dropped;
  - the phase unwrapped by taking each step into (-180, 180];
  - fs: the result's rate when above 2.05 f_hi, else max(48 kHz, 2.5 f_hi); pre and post clamped to 0..500 ms and
    0.1..2000 ms;
  - N: the power of two from 2048 to 131072 covering max(2 (pre + post), min(1 s, 2 / f_lo));
  - below f_lo the lowest gain held (DC Hold) with the phase eased from the nearest multiple of pi, or a half Hann taper
    (Taper (AC)); from f_lo to f_hi the gain in dB linear in log10 f and the phase linear in f; above f_hi a half Hann
    taper to hf_stop = min(fs / 2, max(1.25 f_hi, f_hi + 4 df)), the phase continued with its last slope; 0 beyond;
  - the window: n_pre = min(N / 4, round(pre fs)), n_post = min(N / 2, max(1, round(post fs))), the impulse times fs,
    the step the running sum, every stride-th sample kept when the window holds more than 4096 (here 4096 * over).
The figure uses the result of the manual's Chapter 9 example (a stepped sine of 100 Hz to 60 kHz through an RC network,
192 kHz; the take that ch09_rc_numbers.py reads), with the page's defaults: DC Hold, Span 50 ms (5 ms before t = 0).

Usage: python fig_time_interp.py <result json> [--info]
The PNG goes into ../../figures/, the PDF into ../../research_records/time_interp/local/ (git-ignored).
"""
import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "time_interp" / "local"
NAME = "framework_time_interp"

# The plotting guide's style (python_plotting_guide_to_AI.md): palette, font size, line width
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
LINEWIDTH = 1.5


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


def llround(x):
    """std::llround: halves away from zero."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def time_response(freq, db, deg, sample_rate, dc_hold=True, pre_ms=5.0, post_ms=50.0, over=1, cap=4096):
    """fra_time_from_response with the spectrum padded to `over` times its length (Eq. 579); returns a dict."""
    pts = sorted((f, d, p) for f, d, p in zip(freq, db, deg)
                 if f is not None and d is not None and p is not None and
                 math.isfinite(f) and f > 0 and math.isfinite(d) and math.isfinite(p))
    uniq = []
    for p in pts:
        if not uniq or p[0] > uniq[-1][0] * (1.0 + 1e-12):
            uniq.append(p)
    fv = np.array([p[0] for p in uniq])
    dbv = np.array([p[1] for p in uniq])
    phi = np.empty(len(uniq))
    phi[0] = uniq[0][2]
    for i in range(1, len(uniq)):
        d = math.fmod(uniq[i][2] - phi[i - 1] + 180.0, 360.0)
        if d <= 0.0:
            d += 360.0
        phi[i] = phi[i - 1] + d - 180.0
    phi *= math.pi / 180.0
    logf = np.log10(fv)
    m = len(fv)
    f_lo, f_hi = fv[0], fv[-1]
    fs = sample_rate if (math.isfinite(sample_rate) and sample_rate > 2.05 * f_hi) else max(48000.0, 2.5 * f_hi)
    pre = min(max(pre_ms, 0.0), 500.0)
    post = min(max(post_ms, 0.1), 2000.0)
    need_s = max((pre + post) * 0.002, min(1.0, 2.0 / max(f_lo, 1.0)))
    n_fft = 2048
    while n_fft < 131072 and n_fft / fs < need_s:
        n_fft <<= 1
    n_half = n_fft // 2 + 1
    df = fs / n_fft
    phi_dc = round(phi[0] / math.pi) * math.pi
    hf_stop = min(0.5 * fs, max(f_hi * 1.25, f_hi + 4.0 * df))
    slope_hi = (phi[-1] - phi[-2]) / (fv[-1] - fv[-2]) if fv[-1] > fv[-2] else 0.0
    spec = np.zeros(n_half, complex)
    seg = 0
    for k in range(n_half):
        fk = df * k
        if fk <= 0.0:
            mag, ph = (10 ** (dbv[0] / 20) if dc_hold else 0.0), phi_dc
        elif fk < f_lo:
            u = fk / f_lo
            if dc_hold:
                mag, ph = 10 ** (dbv[0] / 20), phi_dc + u * (phi[0] - phi_dc)
            else:
                mag, ph = 0.5 * (1 - math.cos(math.pi * u)) * 10 ** (dbv[0] / 20), phi[0]
        elif fk <= f_hi:
            while seg + 2 < m and fv[seg + 1] < fk:
                seg += 1
            lf = math.log10(fk)
            u_log = (lf - logf[seg]) / (logf[seg + 1] - logf[seg]) if logf[seg + 1] > logf[seg] else 0.0
            u_lin = (fk - fv[seg]) / (fv[seg + 1] - fv[seg]) if fv[seg + 1] > fv[seg] else 0.0
            mag = 10 ** ((dbv[seg] + u_log * (dbv[seg + 1] - dbv[seg])) / 20)
            ph = phi[seg] + u_lin * (phi[seg + 1] - phi[seg])
        elif fk < hf_stop:
            u = (fk - f_hi) / (hf_stop - f_hi)
            mag, ph = 0.5 * (1 + math.cos(math.pi * u)) * 10 ** (dbv[-1] / 20), phi[-1] + slope_hi * (fk - f_hi)
        else:
            mag, ph = 0.0, 0.0
        spec[k] = mag * math.cos(ph) if k in (0, n_half - 1) else mag * complex(math.cos(ph), math.sin(ph))
    # Eq. (579): the same half spectrum, then zeros, over * N points in all; the bin at fs / 2, the Nyquist bin of the
    # N-point transform and an ordinary bin of the longer one, is split in two halves (it is 0 here: hf_stop <= fs / 2)
    n_long = over * n_fft
    padded = np.zeros(n_long // 2 + 1, complex)
    padded[:n_half] = spec
    if over > 1:
        padded[n_half - 1] *= 0.5
    h = np.fft.irfft(padded, n=n_long)  # with numpy's 1/n, as fft_reald_inverse's 1/N
    fs_long = over * fs
    n_pre = min(n_long // 4, llround(pre * fs_long / 1000.0))
    n_post = min(n_long // 2, max(1, llround(post * fs_long / 1000.0)))
    total = n_pre + n_post + 1
    src = (np.arange(total) - n_pre) % n_long
    h_win = h[src] * fs_long
    s_win = np.cumsum(h[src])
    cap_long = cap * over
    stride = -(-total // cap_long) if total > cap_long else 1
    n_out = -(-total // stride)
    idx = np.minimum(np.arange(n_out) * stride, total - 1)
    peak = int(np.argmax(np.abs(h_win)))  # as the gateway's peak_impulse: over the whole window, before the stride
    return {"fs": fs, "fs_long": fs_long, "n_fft": n_fft, "n_long": n_long, "total": total, "stride": stride,
            "dt_us": stride * 1e6 / fs_long, "t_ms": (idx - n_pre) * 1000.0 / fs_long, "impulse": h_win[idx],
            "step": s_win[idx], "f_lo": f_lo, "f_hi": f_hi, "hf_stop": hf_stop, "h_raw": h, "n_pre": n_pre,
            "peak": h_win[peak], "peak_ms": (peak - n_pre) * 1000.0 / fs_long}


def main():
    path = Path(sys.argv[1])
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data["rows"]
    f, db = rows[0], rows[1]
    deg = data.get("unwrapped_phase_deg") or rows[2]
    rate = data.get("sample_rate") or 48000.0
    now = time_response(f, db, deg, rate, over=1)
    four = time_response(f, db, deg, rate, over=4)
    # Eq. (579): every 4th sample of the long transform is a quarter of the N-point one's, the impulse times fs the same
    same = np.max(np.abs(four["h_raw"][::4] * 4 - now["h_raw"])) / np.max(np.abs(now["h_raw"]))
    print(f"result: {len(f)} points, {min(f):.6g} to {max(f):.6g} Hz, sample_rate {rate}, keys {sorted(data)[:12]}")
    for label, r in (("now", now), ("four times", four)):
        print(f"{label}: fs {r['fs_long']:.0f} Hz, N {r['n_long']}, window {r['total']} samples, stride {r['stride']},"
              f" spacing {r['dt_us']:.3f} us, points {len(r['t_ms'])}, hf_stop {r['hf_stop']:.1f} Hz")
    print(f"largest difference of 4 h4[4n] from h[n], relative to max|h|: {same:.2e}")
    for label, r in (("now", now), ("four times", four)):
        shown = int(np.argmax(np.abs(r["impulse"])))
        print(f"{label}: peak (gateway, whole window) {r['peak']:.6g} 1/s at {r['peak_ms'] * 1000:.3f} us; largest"
              f" point drawn {r['impulse'][shown]:.6g} 1/s at {r['t_ms'][shown] * 1000:.3f} us")
    if "--info" in sys.argv[2:]:
        return
    configure_plot_style()
    LOCAL.mkdir(parents=True, exist_ok=True)
    t_peak = four["peak_ms"]
    lo, hi = t_peak - 0.06, t_peak + 0.30  # the onset and the first 0.3 ms of the decay, in ms
    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    sel4 = (four["t_ms"] >= lo) & (four["t_ms"] <= hi)
    sel1 = (now["t_ms"] >= lo) & (now["t_ms"] <= hi)
    scale = 1e-3  # the impulse in 1/ms rather than 1/s, so that the axis reads without a factor
    ax.plot((four["t_ms"][sel4] - 0) * 1000, four["impulse"][sel4] * scale, color=COLORS["primary"],
            linewidth=LINEWIDTH, label=f"Four times: {four['dt_us']:.2f} µs apart")
    ax.plot(now["t_ms"][sel1] * 1000, now["impulse"][sel1] * scale, color=COLORS["warm_accent"], linewidth=LINEWIDTH,
            linestyle=(0, (5, 2)), marker="o", markersize=3, label=f"Now: {now['dt_us']:.2f} µs apart")
    ax.set_xlabel(r"Time, $t$ (µs)")
    ax.set_ylabel(r"Impulse response, $h(t)$ (1/ms)")
    ax.legend(loc="upper right")
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    print(f"written {FIG / (NAME + '.png')}")


if __name__ == "__main__":
    main()
