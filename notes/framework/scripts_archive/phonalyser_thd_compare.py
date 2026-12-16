"""Numbers and Figure 212 of framework_plan.md, Section 82: Phonalyser's coherent THD against lock-in demodulation at
the harmonics. Phonalyser [M21] is read at commit 2a3b4c91; its windows are rebuilt here from the formulas of
FftAnalyzer.buildWindow, buildKaiserWindow and buildChebyshevWindow (modules/phonalyser-core/.../fft/FftAnalyzer.java),
the coefficients being the published ones those methods quote (Harris 1978 for BH4, the 7-term set the code calls
Nuttall 1981, the SR785 flat top, Heinzel et al. 2002 for HFT248D).

1. Each window's response between bins, R(delta), and the error of Phonalyser's harmonic level, the powers of the two
   bins around h kappa weighted by the offset (FftAnalyzer.detectHarmonics; Eq. 307), against the offset; the
   fundamental's level is its peak bin (refLin = amplLinear[fundBin]), which loses 20 log10 R(delta_1). Figure 212,
   Table 185.
2. The far response of the Dolph-Chebyshev window as buildChebyshevWindow makes it (DFT samples T_{N-1}(x0 cos(pi k/N))
   filled symmetrically, then shifted by N/2), against the textbook window, at whole bins and halfway between bins.
3. The noise of a coherent FFT average and of a lock-in of the same noise bandwidth (Eqs. 305 and 306), by Monte Carlo,
   against S_e B: plain checks that print value, reference, error and tolerance.
4. The rejection of the fundamental in a lock-in channel at harmonic h for the engine's filters (Eqs. 309 and 310):
   n first-order sections of tau, or the mean over m periods of h f (engine/src/lockin.cpp, line 380).
5. The loss of a vector average when the harmonic's phase moves against the fundamental's (Eq. 308).

Usage: python phonalyser_thd_compare.py  (writes ../figures/framework_phonalyser_thd.png and .pdf beside this folder)
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import lfilter
from scipy.signal.windows import chebwin

FIGURES = Path(__file__).resolve().parent.parent / "figures"

# ---- the windows as Phonalyser builds them -------------------------------------------------------------------------


def cosine_sum(n, coeffs, periodic, alternate):
    """sum_k s_k a_k cos(k t), t = 2 pi i / (N - 1) (symmetric) or 2 pi i / N (periodic); s_k = (-1)^k when the signs
    alternate (Harris's form), 1 when they sit in the coefficients (Heinzel's form)."""
    t = 2.0 * np.pi * np.arange(n) / (n if periodic else n - 1)
    w = np.zeros(n)
    for k, a in enumerate(coeffs):
        w += ((-1.0) ** k if alternate else 1.0) * a * np.cos(k * t)
    return w


def phonalyser_chebyshev(n, atten_db):
    """buildChebyshevWindow: W[k] = T_{N-1}(x0 cos(pi k/N)) for k = 0..N/2, W[N-k] = W[k], IDFT, shift by N/2, peak 1."""
    beta = 10.0 ** (atten_db / 20.0)
    x0 = np.cosh(np.arccosh(beta) / (n - 1))
    k = np.arange(n // 2 + 1)
    x = x0 * np.cos(np.pi * k / n)
    t = np.where(x > 1.0, np.cosh((n - 1) * np.arccosh(np.maximum(x, 1.0))),
                 np.where(x < -1.0, (1.0 if (n - 1) % 2 == 0 else -1.0) * np.cosh((n - 1) * np.arccosh(np.maximum(-x, 1.0))),
                          np.cos((n - 1) * np.arccos(np.clip(x, -1.0, 1.0)))))
    spec = np.zeros(n)
    spec[: n // 2 + 1] = t
    spec[n - k[1:n // 2]] = t[1:n // 2]
    w = np.real(np.fft.ifft(spec))
    w = np.roll(w, n // 2)
    return w / w.max()


def hft(n, coeffs):
    w = cosine_sum(n, coeffs, periodic=True, alternate=False)
    return w / w.max()


HFT248D = [1.0, -1.985844164102, 1.791176438506, -1.282075284005, 0.667777530266, -0.240160796576, 0.056656381764,
           -0.008134974479, 0.000624544650, -0.000019808998, 0.000000132974]

WINDOWS = {
    "Hann": lambda n: cosine_sum(n, [0.5, 0.5], False, True),
    "BH4": lambda n: cosine_sum(n, [0.35875, 0.48829, 0.14128, 0.01168], False, True),
    "BH7": lambda n: cosine_sum(n, [0.2712203606, 0.4334446123, 0.2180041184, 0.0657853433, 0.0107618673,
                                    0.0007700127, 0.0000136547], False, True),
    "KB24": lambda n: np.kaiser(n, 24.0),
    "DC200": lambda n: phonalyser_chebyshev(n, 200.0),
    "FT": lambda n: cosine_sum(n, [0.21557895, 0.41663158, 0.27726316, 0.08357895, 0.00694737], True, True),
    "HFT248D": lambda n: hft(n, HFT248D),
}


def response(w, pad):
    """|sum w[i] exp(-i 2 pi d i / N)| / sum w at d = j / pad bins, j = 0 .. N pad / 2."""
    spec = np.abs(np.fft.rfft(w, len(w) * pad))
    return spec / spec[0]


# ---- 1. the harmonic level between bins ----------------------------------------------------------------------------

N, PAD = 4096, 64
offsets = np.arange(PAD // 2 + 1) / PAD  # 0 .. 0.5 bin
print("1. Phonalyser's harmonic level between bins (N = %d)" % N)
print("   window   ENBW (bins)  peak-bin loss at 0.5 bin (dB)  two-bin estimate, worst (dB) at offset")
curves = {}
for name, make in WINDOWS.items():
    w = make(N)
    r = response(w, PAD)
    enbw = N * np.sum(w ** 2) / np.sum(w) ** 2
    near, far = r[: PAD // 2 + 1], r[PAD: PAD // 2 - 1: -1]  # R(d) and R(1 - d) for d = 0 .. 0.5
    two_bin = 10.0 * np.log10((1.0 - offsets) * near ** 2 + offsets * far ** 2)
    curves[name] = two_bin
    worst = np.argmin(two_bin)
    print(f"   {name:8s} {enbw:8.3f}     {20 * np.log10(near[-1]):10.3f}                 "
          f"{two_bin[worst]:8.3f} at {offsets[worst]:.3f}")

# ---- 2. the Dolph-Chebyshev window's far response ------------------------------------------------------------------

print("\n2. Far response (dB re the peak) of the 200 dB Dolph-Chebyshev window, bins 500 to 1500 away")
for n2 in (4096, 65536):
    for label, w in (("as buildChebyshevWindow makes it", phonalyser_chebyshev(n2, 200.0)),
                     ("textbook (scipy chebwin, symmetric)", chebwin(n2, 200.0, sym=True))):
        pad2 = 16
        r = response(w, pad2)
        lo, hi = 500 * pad2, 1500 * pad2
        whole = r[lo:hi:pad2]
        half = r[lo + pad2 // 2:hi:pad2]
        print(f"   N = {n2:6d}, {label:36s}: at whole bins {20 * np.log10(whole.max() + 1e-300):7.1f}, "
              f"halfway {20 * np.log10(half.max() + 1e-300):7.1f}")

print("\n2b. First null and highest sidelobe beyond it of the 7-term window: Phonalyser's 'BH7' set against Albrecht's")
print("    (A13), as framework_plan.md, Table 123, row 8 gives it")
ALBRECHT7 = [2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, 6.578534329560609e-002,
             1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005]
for label, coeffs in (("Phonalyser (FftAnalyzer.java, line 1795)", [0.2712203606, 0.4334446123, 0.2180041184,
                                                                    0.0657853433, 0.0107618673, 0.0007700127,
                                                                    0.0000136547]),
                      ("Albrecht 7-term (A13, Table 1)", ALBRECHT7)):
    pad2 = 64
    r = response(cosine_sum(N, coeffs, False, True), pad2)
    start = 6 * pad2  # the first local minimum after 6 bins is the main lobe's first null
    null = start + next(i for i in range(1, len(r) - start - 1)
                        if r[start + i] <= r[start + i - 1] and r[start + i] <= r[start + i + 1])
    j = null + np.argmax(r[null:])
    print(f"   {label:42s}: first null at {null / pad2:.2f} bins; highest sidelobe {20 * np.log10(r[j]):7.1f} dB at "
          f"{j / pad2:.2f} bins; edge value {sum(((-1) ** k) * a for k, a in enumerate(coeffs)):.2e}")

# ---- 3. noise of a coherent FFT average and of a lock-in of the same bandwidth -------------------------------------

print("\n3. Noise of the two estimators for white noise (plain checks)")
rng = np.random.default_rng(20261216)
fs, sigma2 = 48000.0, 1.0
s_e = 2.0 * sigma2 / fs  # one-sided density of the noise, FS^2/Hz
nf, frames, trials, kbin = 1024, 8, 400, 85  # bin 85: 3984 Hz
w = WINDOWS["BH4"](nf)
enbw = nf * np.sum(w ** 2) / np.sum(w) ** 2
b_rf = enbw * fs / (nf * frames)  # Eq. (305): the noise bandwidth of M frames
basis = np.exp(-2j * np.pi * kbin * np.arange(nf) / nf)
est = np.empty(trials, complex)
for t in range(trials):
    x = rng.normal(0.0, np.sqrt(sigma2), (frames, nf))
    z = np.sqrt(2.0) * (x * w) @ basis / np.sum(w)  # rms amplitude, one frame each; hop = N, bin exact: no rotation
    est[t] = z.mean()
value, reference = np.var(est), s_e * b_rf
print(f"   coherent FFT average, BH4, M = {frames}: var {value:.4e}, S_e B {reference:.4e}, "
      f"error {100 * (value / reference - 1):+.1f} %, tolerance 20 %")
tau = 5.0 / (32.0 * b_rf)  # Eq. (306): four sections with the same bandwidth
alpha = -np.expm1(-1.0 / (fs * tau))
spacing = int(round(25 * tau * fs))
samples = 400
x = rng.normal(0.0, np.sqrt(sigma2), spacing * (samples + 1))
u = x * np.exp(-2j * np.pi * (kbin * fs / nf) * np.arange(x.size) / fs)
for _ in range(4):
    u = lfilter([alpha], [1.0, alpha - 1.0], u)
z = np.sqrt(2.0) * u[spacing::spacing][:samples]
value = np.var(z)
print(f"   lock-in, four sections, tau = {1000 * tau:.2f} ms: var {value:.4e}, S_e B {reference:.4e}, "
      f"error {100 * (value / reference - 1):+.1f} %, tolerance 20 %")
h = np.zeros(int(40 * tau * fs))
h[0] = 1.0
for _ in range(4):
    h = lfilter([alpha], [1.0, alpha - 1.0], h)
print(f"   the same filter's fs sum h^2 = {fs * np.sum(h ** 2):.4f} Hz against 5/(32 tau) = {5 / (32 * tau):.4f} Hz")

# ---- 4. the fundamental in a lock-in channel at harmonic h ---------------------------------------------------------

print("\n4. The fundamental's level in the channel at h f, f = 1 kHz, fs = 48 kHz (dB re the fundamental)")
f0 = 1000.0
for h in (2, 3):
    df = (h - 1) * f0
    for n_poles, tau in ((1, 0.1), (4, 0.003), (4, 0.01), (4, 0.1)):
        rej = -10.0 * n_poles * np.log10(1.0 + (2.0 * np.pi * df * tau) ** 2)
        print(f"   h = {h}, {n_poles} section(s) of {1000 * tau:5.1f} ms: {rej:8.1f}")
    for m in (99, 100, 101, 102):
        length = int(round(m * fs / (h * f0)))
        lk = abs(np.sin(np.pi * df * length / fs) / (length * np.sin(np.pi * df / fs)))
        print(f"   h = {h}, mean over m = {m} periods of h f ({length} frames): "
              f"{20 * np.log10(lk) if lk > 1e-15 else -300.0:8.1f}")



def choose_d(fs_hz, need):
    """lockin.cpp choose_D: the largest divisor D of fs with fs / D at least the rate needed."""
    fs_i, best = int(round(fs_hz)), 1
    for d in range(1, fs_i + 1):
        if fs_i % d:
            continue
        if fs_i / d + 1e-9 < need:
            break
        best = d
    return best


def chain_leak(fs_hz, f, h, filt, rate=100.0, k_means=2):
    """The fundamental's level in the channel at h f through the whole chain (dB re the fundamental): the filter, then
    k_means means over D frames (lockin.h), D chosen as choose_D does for the rate asked for; the worse of the two
    offsets at which the fundamental lands, (h - 1) f and (h + 1) f."""
    if filt[0] == "mean":
        length = max(2, int(round(filt[1] * fs_hz / (h * f))))
        need = max(rate, 2.0 * fs_hz / length)
        resp = lambda d: abs(np.sin(np.pi * d * length / fs_hz) / (length * np.sin(np.pi * d / fs_hz)))
    else:
        n_poles, tau = filt[1], filt[2]
        a = -np.expm1(-1.0 / (fs_hz * tau))
        need = max(rate, np.sqrt(100.0 ** (2.0 / n_poles) - 1.0) / (np.pi * tau))
        resp = lambda d: abs(a / (1.0 - (1.0 - a) * np.exp(-2j * np.pi * d / fs_hz))) ** n_poles
    d_frames = choose_d(fs_hz, need)
    means = (lambda d: abs(np.sin(np.pi * d * d_frames / fs_hz) / (d_frames * np.sin(np.pi * d / fs_hz))) ** k_means) \
        if d_frames > 1 else (lambda d: 1.0)
    worst = max(resp(d) * means(d) for d in ((h - 1) * f, (h + 1) * f))
    return (20.0 * np.log10(worst) if worst > 1e-15 else -300.0), d_frames


print("\n4b. The fundamental's level in the channel at h f through the whole chain, 100 Sa/s asked for, K = 2, fs = 48 kHz")
for f in (1000.0, 997.0):
    for h in (2, 3, 5):
        cells = []
        for filt in (("rc", 4, 0.1), ("rc", 1, 0.1), ("rc", 4, 0.01), ("mean", 1), ("mean", h), ("mean", 99),
                     ("mean", 100), ("mean", 10 * h)):
            leak, d_frames = chain_leak(48000.0, f, h, filt)
            label = f"{filt[1]}x{1000 * filt[2]:g} ms" if filt[0] == "rc" else f"m={filt[1]}"
            cells.append(f"{label} {leak:7.1f} (D {d_frames})")
        print(f"   f = {f:6.1f} Hz, h = {h}: " + "; ".join(cells))

print("\n4c. The synchronous mean over m = 1 period of h f at h = 2, f = 997 Hz, step by step, and what the statistics' mean")
print("    of X and Y over the page's default 30 s leaves of the fundamental at worst")
fs_c, f_c, h_c, m_c = 48000.0, 997.0, 2, 1
length = int(round(m_c * fs_c / (h_c * f_c)))
d_frames = choose_d(fs_c, max(100.0, 2.0 * fs_c / length))
rate = fs_c / d_frames
for df in ((h_c - 1) * f_c, (h_c + 1) * f_c):
    mean_part = abs(np.sin(np.pi * df * length / fs_c) / (length * np.sin(np.pi * df / fs_c)))
    means_part = abs(np.sin(np.pi * df * d_frames / fs_c) / (d_frames * np.sin(np.pi * df / fs_c))) ** 2
    print(f"   at {df:6.0f} Hz: the mean over L = {length} frames (zeros every {fs_c / length:.0f} Hz) "
          f"{20 * np.log10(mean_part):6.1f} dB, the two means over D = {d_frames} frames "
          f"{20 * np.log10(means_part):6.1f} dB, together {20 * np.log10(mean_part * means_part):6.1f} dB")
ripple = abs(np.sin(np.pi * f_c * length / fs_c) / (length * np.sin(np.pi * f_c / fs_c))) * \
    abs(np.sin(np.pi * f_c * d_frames / fs_c) / (d_frames * np.sin(np.pi * f_c / fs_c))) ** 2
alias = abs(((f_c + rate / 2.0) % rate) - rate / 2.0)  # the ripple's frequency among the outputs
n_out = int(round(30.0 * rate))
bound = 1.0 / (n_out * np.sin(np.pi * alias / rate))  # the largest a mean of n_out outputs leaves of a sinusoid
print(f"   output rate {rate:.0f} Sa/s; the ripple at {alias:.0f} Hz among the outputs; a mean over {n_out} outputs leaves "
      f"at most {20 * np.log10(bound):.1f} dB of it, {20 * np.log10(bound * ripple):.1f} dB re the fundamental")

# ---- 5. a vector average of a moving phase -------------------------------------------------------------------------

print("\n5. Loss of a vector average whose phase moves (dB)")
for s in (5, 10, 20, 30):
    print(f"   Gaussian wander, rms {s:2d} deg: {20 * np.log10(np.exp(-0.5 * np.radians(s) ** 2)):6.2f}")
for d in (45, 90, 180, 270):
    x = np.radians(d) / 2.0
    print(f"   steady drift, {d:3d} deg over the average: {20 * np.log10(abs(np.sin(x) / x)):6.2f}")

# ---- Figure 212 ----------------------------------------------------------------------------------------------------

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"], "axes.edgecolor": COLORS["axes"],
    "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
    "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
    "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
    "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
    "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
    "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})

fig = plt.figure(figsize=(4.2 + 1.8, 3.24), constrained_layout=True)
ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 1.8])
notes_ax.axis("off")
order = [("Hann", COLORS["neutral"]), ("BH4", COLORS["primary"]), ("BH7", COLORS["warm_accent"]),
         ("KB24", COLORS["cool_accent"]), ("DC200", COLORS["purple_accent"]), ("FT", COLORS["teal_accent"]),
         ("HFT248D", COLORS["brown_accent"])]
for name, colour in order:
    ax.plot(offsets, curves[name], color=colour, linewidth=1.5, label=name)
ax.axhline(0.0, color=COLORS["grey_accent"], linewidth=1.5, linestyle=(0, (5, 2)), label="Lock-in at $hf$")
ax.set_xlim(0.0, 0.5)
ax.set_xlabel(r"Offset of the harmonic from its nearest bin, $|h\kappa - \mathrm{round}(h\kappa)|$ (bins)")
ax.set_ylabel("Error of the harmonic's level (dB)")
leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                      borderaxespad=0.0, borderpad=0.0)
notes_ax.annotate("Two-bin estimate,\nFftAnalyzer.detectHarmonics\n$N = 4096$", xy=(0.0, 0.0), xycoords=leg,
                  xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
FIGURES.mkdir(parents=True, exist_ok=True)
stem = FIGURES / "framework_phonalyser_thd"
fig.savefig(stem.with_suffix(".png"), dpi=600)
fig.savefig(stem.with_suffix(".pdf"))
plt.close(fig)
print(f"\nFigure written: {stem.name}.png and .pdf")
