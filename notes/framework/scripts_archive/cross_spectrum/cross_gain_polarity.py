"""Two inputs of unequal gain or opposite polarity in the cross-spectrum (framework_plan.md, Section 85).

Synthetic frames run through the program's own formulas:
  - the averaged cross-spectrum conj(X_a) X_b of engine/src/spectrum.cpp (process_segment, welch_cross), compared
    with scipy.signal.csd;
  - the cross row's two spectral forms of engine/src/live.cpp (magnitude; real part, with a value that is not
    positive written as -300 dB, which the page draws below its scale);
  - the page's level offset of the cross row, frontend/web/app.js crossOffset: the mean of the two channels' offsets;
  - the correlation against lag of spectrum.cpp (welch_correlation), plain and phase transform, and the gateway's
    peak finder, gateway/src/measure.cpp meas_correlation_peak (the largest value, refused when it is not positive).

Prints the checks and Table 192 and draws Figure 215 (../../figures/framework_cross_gain.png and .pdf).
Light: about 2 million frames per case, a few seconds.

Run:  python cross_gain_polarity.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"

# ---- the case ---------------------------------------------------------------------------------------------------
FS = 48000.0          # Hz, the sample rate
NFFT = 1024           # frames per segment
HOP = 512             # 50 % overlap, the main page's default
M = 4000              # segments averaged
N = NFFT + (M - 1) * HOP
G_CC = 1e-12          # V^2/Hz, the common signal's one-sided density (white): -120 dB re 1 V^2/Hz
SIGMA_C = np.sqrt(G_CC * FS / 2.0)   # V rms: a white signal of variance s^2 has the one-sided density 2 s^2 / fs
K_A = 1.0                            # FS per volt, channel a (gain 0 dB)
K_B = 10.0 ** (-10.0 / 20.0)         # FS per volt, channel b (10 dB less gain)
CONV_DB = 6.0                        # each converter's own noise, dB above K^2 G_cc at K = 1 FS/V, in FS
SIGMA_E = SIGMA_C * 10.0 ** (CONV_DB / 20.0)  # FS rms, the same in both channels
DELAY = 37                           # frames, channel b behind channel a in the correlation case

WINDOW = signal.get_window("hann", NFFT)  # periodic Hann, as window_fill_d: w_j = (1 - cos(2 pi j / N)) / 2
SUM_W2 = float(np.sum(WINDOW ** 2))
BINS = NFFT // 2 + 1
INNER = slice(1, BINS - 1)  # bins without 0 Hz and fs/2 (0 Hz is removed by the mean, both are not doubled)

RESULTS = []


def check(name, value, ref, tol, unit=""):
    err = value - ref
    ok = abs(err) <= tol
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {value:.6g}{unit} against {ref:.6g}{unit}, "
          f"error {err:+.3g}{unit}, tolerance {tol:g}{unit}")


def frames(polarity, delay, rng, scale_b_after=1.0, common=True):
    """Channel a and b in FS as float32, as the engine reads them: K c plus the converter's own noise."""
    c = rng.standard_normal(N + delay) * SIGMA_C if common else np.zeros(N + delay)
    xa = K_A * c[delay:] + rng.standard_normal(N) * SIGMA_E
    xb = polarity * K_B * c[:N] + rng.standard_normal(N) * SIGMA_E
    return xa.astype(np.float32), (xb * scale_b_after).astype(np.float32)


def transforms(x):
    """The windowed segments' transforms, segment by segment on the hop grid, the mean removed (detrend_mean)."""
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(M)[:, None]
    seg = x.astype(np.float64)[idx]
    seg = seg - seg.mean(axis=1, keepdims=True)
    return np.fft.rfft(seg * WINDOW, axis=1)


def one_sided():
    f = np.full(BINS, 2.0)
    f[0] = f[-1] = 1.0
    return f


def welch(xa, xb):
    """G_aa, G_bb (densities, FS^2/Hz) and G_ab (complex, FS^2/Hz), linear means of M segments."""
    Xa, Xb = transforms(xa), transforms(xb)
    scale = one_sided() / (FS * SUM_W2)
    gaa = np.mean(np.abs(Xa) ** 2, axis=0) * scale
    gbb = np.mean(np.abs(Xb) ** 2, axis=0) * scale
    gab = np.mean(np.conj(Xa) * Xb, axis=0) * scale
    return gaa, gbb, gab, Xa, Xb


def cross_row_db(gab, form):
    """live.cpp: magnitude or the real part; a value not above 1e-30 is written as -300 dB."""
    g = np.abs(gab) if form == "magnitude" else gab.real
    out = np.full(g.shape, -300.0)
    pos = g > 1e-30
    out[pos] = 10.0 * np.log10(g[pos])
    return out


def correlation(Xa, Xb, phat=False):
    """spectrum.cpp welch_correlation, plain form or phase transform: lags -NFFT/4 .. NFFT/4."""
    xacc = np.mean(np.conj(Xa) * Xb, axis=0)
    if phat:  # unit magnitude; a bin below 1e-12 of the largest is set to zero
        mag = np.abs(xacc)
        keep = mag > 1e-12 * mag.max()
        xacc = np.where(keep, xacc / np.where(keep, mag, 1.0), 0.0)
    r = np.fft.irfft(xacc, NFFT)  # (1/N) sum_k X_k e^{+2 pi i k n / N}
    norm = 1.0
    if not phat:
        pa = np.mean(np.abs(Xa) ** 2, axis=0)
        pb = np.mean(np.abs(Xb) ** 2, axis=0)
        pa = pa[0] + pa[-1] + 2.0 * np.sum(pa[1:-1])
        pb = pb[0] + pb[-1] + 2.0 * np.sum(pb[1:-1])
        norm = np.sqrt((pa / NFFT) * (pb / NFFT))
    W = np.fft.rfft(WINDOW)
    wcorr = np.fft.irfft(np.abs(W) ** 2, NFFT)
    wcorr = wcorr / wcorr[0]
    quarter = NFFT // 4
    j = (np.arange(BINS) + NFFT - quarter) % NFFT
    return r[j] / norm / np.maximum(wcorr[j], 1e-3), quarter


def peak(r, center):
    """measure.cpp meas_correlation_peak: the largest value, a parabola through it; None when it is not positive."""
    i = int(np.argmax(r))
    if not r[i] > 0.0:
        return None, None
    delta, top = 0.0, r[i]
    if 0 < i < len(r) - 1:
        a, b, c = r[i - 1], r[i], r[i + 1]
        den = a - 2.0 * b + c
        if den < 0.0:
            delta = 0.5 * (a - c) / den
            top = b - 0.25 * (a - c) * delta
    return i - center + delta, top


def db_mean(x):
    return 10.0 * np.log10(np.mean(x[INNER]))


def main():
    rng = np.random.default_rng(85)
    # Volts per FS and the page's offsets: a channel's row in dB re 1 V^2/Hz is its dBFS row plus 20 log10(v)
    v_a, v_b = 1.0 / K_A, 1.0 / K_B
    o_a, o_b = 20.0 * np.log10(v_a), 20.0 * np.log10(v_b)
    o_x = (o_a + o_b) / 2.0  # crossOffset
    ref_db = 10.0 * np.log10(G_CC)
    print(f"Case: fs {FS:g} Hz, nfft {NFFT}, hop {HOP}, {M} segments; G_cc {ref_db:.1f} dB re 1 V^2/Hz; "
          f"gains 0 and {20 * np.log10(K_B):.1f} dB; converter noise {CONV_DB:g} dB above G_cc at 0 dB gain")
    print(f"Offsets: channel a {o_a:+.2f} dB, channel b {o_b:+.2f} dB, cross row {o_x:+.2f} dB\n")

    # 1. b in phase and b inverted, no delay
    xa, xb = frames(+1, 0, rng)
    gaa, gbb, gab_in, _, _ = welch(xa, xb)
    _, csd = signal.csd(xa.astype(np.float64), xb.astype(np.float64), fs=FS, window="hann", nperseg=NFFT,
                           noverlap=NFFT - HOP, detrend="constant", scaling="density")
    rel = np.max(np.abs(csd[INNER] - gab_in[INNER])) / np.max(np.abs(gab_in[INNER]))
    check("G_ab against scipy.signal.csd, largest relative difference", rel, 0.0, 1e-9)

    xa2, xb2 = frames(-1, 0, rng)
    gaa2, gbb2, gab_inv, _, _ = welch(xa2, xb2)

    row_a = db_mean(gaa) + o_a - ref_db
    row_b = db_mean(gbb) + o_b - ref_db
    exp_a = 10.0 * np.log10(1.0 + 10.0 ** (CONV_DB / 10.0))  # c plus channel a's own noise, input-referred
    exp_b = 10.0 * np.log10(1.0 + 10.0 ** (CONV_DB / 10.0) / K_B ** 2)
    check("channel a's row, input-referred, dB re G_cc", row_a, exp_a, 0.05, " dB")
    check("channel b's row, input-referred, dB re G_cc", row_b, exp_b, 0.05, " dB")

    re_in = 10.0 * np.log10(np.mean(gab_in.real[INNER])) + o_x - ref_db
    mag_in = db_mean(np.abs(gab_in)) + o_x - ref_db
    mag_inv = db_mean(np.abs(gab_inv)) + o_x - ref_db
    neg_inv = float(np.mean(gab_inv.real[INNER] <= 1e-30))
    drawn_inv = float(np.mean(cross_row_db(gab_inv, "real")[INNER] > -300.0))
    re_inv_signed = 10.0 * np.log10(-np.mean(gab_inv.real[INNER])) + o_x - ref_db
    check("cross real part, b in phase, mean over bins, dB re G_cc", re_in, 0.0, 0.1, " dB")
    check("cross magnitude, b inverted, against b in phase", mag_inv, mag_in, 0.1, " dB")
    check("cross real part, b inverted: share of bins not positive", neg_inv, 1.0, 0.0)
    check("cross real part, b inverted: share of bins the row draws", drawn_inv, 0.0, 0.0)
    check("-Re G_ab, b inverted, dB re G_cc (the level the real part would show with the sign undone)",
          re_inv_signed, 0.0, 0.1, " dB")
    std_re = np.std(gab_in.real[INNER] * 10 ** (o_x / 10.0)) / G_CC
    print(f"      spread of the real part across bins: {std_re:.3f} of G_cc, "
          f"{10 * np.log10(1 + std_re):+.2f} / {10 * np.log10(1 - std_re):+.2f} dB")

    # 2. no common signal: the residue of the two converters' noise, unequal input-referred levels
    xa3, xb3 = frames(+1, 0, rng, common=False)
    gaa3, gbb3, gab3, _, _ = welch(xa3, xb3)
    ratio = np.mean(np.abs(gab3[INNER]) / np.sqrt(gaa3[INNER] * gbb3[INNER]))
    pred = np.sqrt(np.pi / (4.0 * M))
    check("residue |G_ab| / sqrt(G_aa G_bb), no common signal, dB against sqrt(pi/(4m))",
          10 * np.log10(ratio), 10 * np.log10(pred), 0.3, " dB")
    floor_in = 10 * np.log10(pred) + 0.5 * (10 * np.log10(np.mean(gaa3[INNER])) + o_a
                                            + 10 * np.log10(np.mean(gbb3[INNER])) + o_b) - ref_db
    print(f"      the residue, input-referred: {floor_in:+.2f} dB re G_cc, i.e. sqrt(pi/(4m)) times the geometric "
          f"mean of the two input-referred noise floors ({CONV_DB:.1f} and {CONV_DB - 20 * np.log10(K_B):.1f} dB)")

    # 3. the correlation, channel b DELAY frames late, in phase, inverted, and scaled after its noise
    rows = []
    for name, pol, scale in (("in phase", +1, 1.0), ("inverted", -1, 1.0), ("in phase, b scaled by 0.316", +1, K_B)):
        rng_c = np.random.default_rng(850)  # the same frames for the three, so that the scaled case compares exactly
        xa4, xb4 = frames(pol, DELAY, rng_c, scale_b_after=scale)
        _, _, _, Xa, Xb = welch(xa4, xb4)
        r, center = correlation(Xa, Xb)
        lag, top = peak(r, center)
        rp, _ = correlation(Xa, Xb, phat=True)
        lag_p, top_p = peak(rp, center)
        rows.append((name, r, lag, top, r[center + DELAY], lag_p, top_p, rp[center + DELAY]))
    rho = K_A * K_B / np.sqrt((K_A ** 2 + 10 ** (CONV_DB / 10)) * (K_B ** 2 + 10 ** (CONV_DB / 10)))
    check("correlation, b in phase: the peak's lag (frames)", rows[0][2], DELAY, 0.05)
    check("correlation, b in phase: the peak's height", rows[0][3], rho, 0.01)
    check("correlation, b inverted: the value at the true lag", rows[1][4], -rho, 0.01)
    lag_inv = rows[1][2]
    print(f"      correlation, b inverted: the gateway's finder returns lag {lag_inv:+.2f} frames, height "
          f"{rows[1][3]:+.4f} (the true lag is {DELAY}, where the correlation is {rows[1][4]:+.4f})")
    RESULTS.append(lag_inv is None or abs(lag_inv - DELAY) > 1.0)
    print(f"{'PASS' if RESULTS[-1] else 'FAIL'}  the finder misses the inverted peak (the defect this section reports)")
    check("phase transform, b in phase: the peak's lag (frames)", rows[0][5], DELAY, 0.05)
    print(f"      phase transform, b in phase: height {rows[0][6]:+.4f}; b inverted: the finder returns lag "
          f"{rows[1][5]:+.2f} frames, height {rows[1][6]:+.4f}; the value at lag {DELAY} is {rows[1][7]:+.4f}")
    RESULTS.append(rows[1][5] is None or abs(rows[1][5] - DELAY) > 1.0)
    print(f"{'PASS' if RESULTS[-1] else 'FAIL'}  the finder misses the inverted phase-transform peak too")
    check("correlation, b scaled after its noise: largest difference from unscaled",
          float(np.max(np.abs(rows[2][1] - rows[0][1]))), 0.0, 1e-6)

    # Table 192
    print("\nTable 192 (dB re the common signal's density, input-referred through the page's offsets)")
    print(f"| Channel a's row | {row_a:+.2f} dB (expected {exp_a:+.2f}) |")
    print(f"| Channel b's row | {row_b:+.2f} dB (expected {exp_b:+.2f}) |")
    print(f"| Cross, real part, b in phase | {re_in:+.2f} dB, spread +-{std_re:.2f} of G_cc |")
    print(f"| Cross, magnitude, b in phase | {mag_in:+.2f} dB |")
    print(f"| Cross, magnitude, b inverted | {mag_inv:+.2f} dB |")
    print(f"| Cross, real part, b inverted | {100 * neg_inv:.0f} % of bins not positive; {100 * drawn_inv:.0f} % drawn |")
    pred_in = 10 * np.log10(pred) + 0.5 * (CONV_DB + (CONV_DB - 20 * np.log10(K_B)))  # the two noise-only floors
    print(f"| Residue, no common signal | {floor_in:+.2f} dB (prediction {pred_in:+.2f}) |")
    print(f"| Correlation peak, b in phase | lag {rows[0][2]:+.2f}, height {rows[0][3]:.4f} (rho {rho:.4f}) |")
    print(f"| Correlation peak, b inverted | finder lag {lag_inv:+.2f}, height {rows[1][3]:+.4f}; "
          f"at lag {DELAY}: {rows[1][4]:+.4f} |")
    print(f"| Phase transform, b in phase | lag {rows[0][5]:+.2f}, height {rows[0][6]:.4f} |")
    print(f"| Phase transform, b inverted | finder lag {rows[1][5]:+.2f}, height {rows[1][6]:+.4f}; "
          f"at lag {DELAY}: {rows[1][7]:+.4f} |")

    figure(gaa, gbb, gab_in, gab_inv, o_a, o_b, o_x, ref_db, floor_in)
    print(f"\n{sum(RESULTS)} of {len(RESULTS)} checks pass")


def figure(gaa, gbb, gab_in, gab_inv, o_a, o_b, o_x, ref_db, floor_in):
    FONT_SIZE = 8.0
    COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
              "purple_accent": "#6B5B95", "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000"}
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
    f_khz = np.arange(BINS) * FS / NFFT / 1000.0
    k = INNER
    width, height, panel = 4.2, 3.24, 2.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    lw = 1.0  # thinner than the guide's 1.5 pt: 511 noisy bins per trace would merge at 1.5 pt
    ax.plot(f_khz[k], 10 * np.log10(gbb[k]) + o_b, color=COLORS["warm_accent"], lw=lw,
            label="Channel b, gain −10 dB")
    ax.plot(f_khz[k], 10 * np.log10(gaa[k]) + o_a, color=COLORS["primary"], lw=lw, label="Channel a, gain 0 dB")
    ax.plot(f_khz[k], cross_row_db(gab_in, "real")[k] + o_x, color=COLORS["cool_accent"], lw=lw,
            label="Cross, real part, b in phase")
    ax.plot(f_khz[k], cross_row_db(gab_inv, "magnitude")[k] + o_x, color=COLORS["purple_accent"], lw=lw,
            linestyle=(0, (5, 2)), label="Cross, magnitude, b inverted")
    ax.axhline(ref_db, color=COLORS["neutral"], lw=1.5, linestyle=(0, (5, 2)), label="Common signal")
    ax.axhline(ref_db + floor_in, color=COLORS["grey_accent"], lw=1.5, linestyle=":",
               label=r"Residue, $\sqrt{\pi/4m}$ of the geometric mean")
    ax.set_xlim(0, FS / 2000.0)
    ax.set_ylim(-130, -100)
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylabel(r"Input-referred density (dB re 1 V$^2$/Hz)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    lines = [f"$m = {M}$ segments, $n_\\mathrm{{fft}} = {NFFT}$, Hann, 50 %",
             "Cross real part, b inverted:",
             "negative in every bin, written",
             "as −300 dB, below the scale"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_cross_gain.png", dpi=600)
    fig.savefig(FIG / "framework_cross_gain.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
