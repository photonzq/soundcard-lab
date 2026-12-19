"""Numbers for the plan's section on modulation in the generator (framework_plan.md, Section 100). Prints, with each
formula's inputs:

1. Amplitude modulation of a carrier of peak A by a sine of depth m, A (1 + m sin(theta_m)) sin(theta_c): the two
   sidebands at f_c +- f_m of A m / 2 each, so 20 log10(m / 2) dBc; the peak A (1 + m), 20 log10(1 + m) dB above
   the carrier's; the rms A / sqrt(2) * sqrt(1 + m^2 / 2).
2. Angle modulation by a sine, sin(theta_c + beta sin(theta_m)) = sum_n J_n(beta) sin(theta_c + n theta_m) (the
   Jacobi-Anger expansion, DLMF 10.12.1): for each index beta, the highest order n whose line |J_n(beta)| is still at
   or above a floor L (dBc), for L = -100, -120, -140 and -150 dB, so that the lines above L span f_c +- N_L f_m;
   then the zeros of J_0 (the carrier's nulls) and of J_1 (the first sidebands' nulls).
3. Small indices: the first sidebands' level 20 log10(J_1(beta) / J_0(beta)) against the small-angle value
   20 log10(beta / 2); and a sinusoidal jitter of peak J seconds on a tone f_c as a phase modulation of index
   beta = 2 pi f_c J, at the J-test's tones fs / 4 for 44.1 and 48 kHz.
4. The band rule: the largest modulating frequency f_m for which every line above L = -140 dBc stays below
   0.45 fs, f_m <= (0.45 fs - f_c) / N_L(beta), for carriers of 1 kHz and 10 kHz at 48 kHz, and the frequency
   deviation Delta f = beta f_m this allows.
5. A phase modulator as a block after the source, for any signal: the analytic signal's rotation
   y = x cos(beta s) - H{x} sin(beta s) needs a Hilbert transformer H; an FIR one (odd length N, antisymmetric, the
   ideal taps 2 / (pi k) at odd k times a Kaiser window) for each band [f_lo, fs / 2 - f_lo] and error eps: the
   shortest N (searched by doubling and bisection, each candidate's response on a 2^21-point grid), its delay
   (N - 1) / 2 frames, and its multiplies per frame ((N + 1) / 4 symmetric pairs of nonzero taps); the error of y is
   about eps |sin(beta s)|, so eps sets the modulated output's floor.
6. A time-base modulation (a variable delay) as a block for any signal: a windowed-sinc interpolator of 2 Z taps, a
   Kaiser window of beta_K over +-Z frames and a cutoff of 0.45 fs (the generator's band-limited-edge kernel has
   Z = 48, beta_K = 14.5); its largest error |H_d(f) - exp(-i 2 pi f d)| over 0 to 0.40 fs and over 0 to 0.45 fs, for
   fractional delays d over one frame; and its multiplies per frame, 2 Z.
7. Amplitude modulation by a square that is not band-limited, s = sign(sin theta_m) = (4 / pi) sum_k odd sin(k theta_m)
   / k: the lines at f_c +- k f_m of A m 2 / (pi k); the first odd k whose upper line passes fs / 2 folds back, at
   20 log10(2 m / (pi k)) dBc, for a 1 kHz carrier at 48 kHz, full depth, and f_m = 1, 10 and 100 Hz.
8. Frequency modulation by another row's samples needs the running integral of the modulating signal: a running sum
   (rectangle rule) has the gain 1 / (2 sin(w / 2)) at w = 2 pi f / fs, the integral 1 / w, so the sum's deviation is
   (w / 2) / sin(w / 2) times the one set, about 1 + w^2 / 24; the trapezoid rule's gain (1 / 2) cot(w / 2) gives
   (w / 2) cot(w / 2), about 1 - w^2 / 12. Printed for modulating components of 10 Hz to 10 kHz at 48 kHz.
9. A corrected integrator for FM by another row or an input: the running sum 1 / (1 - z^-1) followed by a symmetric
   FIR C of even length L, so that the whole is an integrator delayed by L / 2 - 1 frames, the FIR's (L - 1) / 2
   less the half frame by which the sum leads (framework_plan.md, Section 105). The sum's response is
   exp(i w / 2) / (2 i sin(w / 2)), the integral's 1 / (i w), so C must approximate 2 sin(w / 2) / w (times the delay)
   over the modulating band; C is fitted by least squares on a dense grid from 0 to the band's top (0.10, 0.20, 0.30
   and 0.40 fs), and its largest relative error over that band is printed with its delay, for L = 2, 4, 8, 16 and 32.

Run:  python modulation_design_numbers.py      (about a minute: part 5 searches the Hilbert lengths on long grids)
"""
import numpy as np
from scipy import special


def hr(title):
    print()
    print("=" * 100)
    print(title)
    print("=" * 100)


# ---- 1. amplitude modulation ----------------------------------------------------------------------------------------
hr("1. Amplitude modulation by a sine of depth m: sidebands, peak and rms")
print("sideband = 20 log10(m / 2) dBc; peak = 20 log10(1 + m) dB above the carrier's peak; "
      "rms ratio = sqrt(1 + m^2 / 2)")
print(f"{'m':>6} {'sideband dBc':>13} {'peak dB':>8} {'rms ratio':>10} {'rms dB':>7}")
for m in (0.001, 0.01, 0.1, 0.3, 0.5, 0.8, 1.0):
    sb = 20 * np.log10(m / 2)
    pk = 20 * np.log10(1 + m)
    rr = np.sqrt(1 + m * m / 2)
    print(f"{m:6.3f} {sb:13.2f} {pk:8.2f} {rr:10.5f} {20 * np.log10(rr):7.3f}")

# ---- 2. angle modulation: lines above a floor ------------------------------------------------------------------------
hr("2. Angle modulation by a sine of index beta: the highest order N_L with |J_n(beta)| >= 10^(L/20)")
FLOORS = (-100.0, -120.0, -140.0, -150.0)
BETAS = (1e-4, 1e-3, 0.01, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 1000.0)


def n_above(beta, floor_db):
    """Highest n >= 0 with |J_n(beta)| >= 10^(floor_db / 20); the lines then span f_c +- n f_m."""
    lim = 10.0 ** (floor_db / 20.0)
    n_max = int(beta + 60 + 10 * np.sqrt(beta + 1))
    n = np.arange(0, n_max + 1)
    j = np.abs(special.jv(n, beta))
    above = np.nonzero(j >= lim)[0]
    if above[-1] >= n_max - 1:
        raise RuntimeError("search range too short")
    return int(above[-1])


print(f"{'beta':>8} " + " ".join(f"{'N(' + str(int(L)) + ' dB)':>12}" for L in FLOORS) + f" {'2(beta+1)':>10}")
NTAB = {}
for b in BETAS:
    row = [n_above(b, L) for L in FLOORS]
    NTAB[b] = row
    print(f"{b:8.4g} " + " ".join(f"{v:12d}" for v in row) + f" {2 * (b + 1):10.4g}")
print("(2(beta + 1) is the number of lines usually quoted for 98 % of the power, for comparison only)")
print()
print("zeros of J_0 (the carrier vanishes):", ", ".join(f"{z:.4f}" for z in special.jn_zeros(0, 3)))
print("zeros of J_1 (the first sidebands vanish):", ", ".join(f"{z:.4f}" for z in special.jn_zeros(1, 3)))

# ---- 3. small indices and jitter -------------------------------------------------------------------------------------
hr("3. Small indices: first sidebands, exact against the small-angle value; jitter as phase modulation")
print(f"{'beta':>8} {'20log10(J1/J0)':>15} {'20log10(beta/2)':>16} {'difference dB':>14}")
for b in (1e-4, 1e-3, 0.01, 0.1, 0.3, 0.5, 1.0):
    ex = 20 * np.log10(special.jv(1, b) / special.jv(0, b))
    ap = 20 * np.log10(b / 2)
    print(f"{b:8.4g} {ex:15.4f} {ap:16.4f} {ex - ap:14.5f}")
print()
print("A sinusoidal jitter of peak J on a tone f_c: beta = 2 pi f_c J; sidebands 20 log10(beta / 2) dBc")
for fs in (44100.0, 48000.0):
    fc = fs / 4
    for J in (1e-12, 1e-10, 1e-9, 1e-8):
        b = 2 * np.pi * fc * J
        print(f"  fs {fs:7.0f}  f_c = fs/4 = {fc:8.2f} Hz  J = {J:7.0e} s  beta = {b:.4e} rad  "
              f"sidebands {20 * np.log10(b / 2):8.2f} dBc")

# ---- 4. the band rule ------------------------------------------------------------------------------------------------
hr("4. The band rule at 48 kHz: every line above -140 dBc below 0.45 fs, f_m <= (0.45 fs - f_c) / N")
fs = 48000.0
top = 0.45 * fs
print(f"0.45 fs = {top:.0f} Hz")
print("Lines below 0 Hz are not aliases: they fold about 0 Hz into the real signal's spectrum, which the samples still")
print("give exactly; the last two columns give the f_m and Delta f up to which no line above -140 dBc folds, f_c / N.")
print(f"{'f_c Hz':>8} {'beta':>8} {'N(-140)':>8} {'f_m max Hz':>11} {'Delta f max Hz':>15} "
      f"{'no fold: f_m':>13} {'Delta f':>9}")
for fc in (1000.0, 10000.0):
    for b in (0.01, 0.1, 1.0, 10.0, 100.0):
        N = n_above(b, -140.0)
        fm = (top - fc) / N
        f0 = fc / N
        print(f"{fc:8.0f} {b:8.4g} {N:8d} {fm:11.1f} {b * fm:15.1f} {f0:13.1f} {b * f0:9.1f}")

# ---- 5. a Hilbert transformer for a phase-modulating block -----------------------------------------------------------
hr("5. A phase modulator as a block after the source: the FIR Hilbert transformer it needs")
NFFT = 1 << 21


def hilbert_taps(N, beta_k):
    """Odd length N, antisymmetric: h[k] = 2 / (pi k) for odd k, 0 for even k, times a Kaiser window."""
    M = (N - 1) // 2
    k = np.arange(-M, M + 1)
    h = np.zeros(N)
    odd = (k % 2) != 0
    h[odd] = 2.0 / (np.pi * k[odd])
    return h * np.kaiser(N, beta_k)


def hilbert_error(N, beta_k, flo_norm):
    """Largest | |H(f)| - 1 | over [flo, 0.5 - flo] (cycles per frame); the phase is exactly -90 degrees."""
    h = hilbert_taps(N, beta_k)
    Hf = np.abs(np.fft.rfft(h, NFFT))
    f = np.arange(Hf.size) / NFFT
    band = (f >= flo_norm) & (f <= 0.5 - flo_norm)
    return float(np.max(np.abs(Hf[band] - 1.0)))


def kaiser_beta(a_db):
    return 0.1102 * (a_db - 8.7) if a_db > 50 else 0.5842 * (a_db - 21) ** 0.4 + 0.07886 * (a_db - 21)


def shortest_hilbert(flo_norm, eps):
    """Shortest odd N with error <= eps, Kaiser beta from the target with a margin of 6 dB scanned."""
    a = -20 * np.log10(eps)
    best = None
    for extra in (0.0, 3.0, 6.0):
        bk = kaiser_beta(a + extra)
        lo, hi = 3, 3
        while hilbert_error(hi, bk, flo_norm) > eps:
            lo, hi = hi, 2 * hi + 1
            if hi > 400001:
                hi = None
                break
        if hi is None:
            continue
        while hi - lo > 4:  # odd lengths
            mid = (lo + hi) // 2
            mid += 1 - (mid % 2)
            if mid >= hi:
                break
            if hilbert_error(mid, bk, flo_norm) <= eps:
                hi = mid
            else:
                lo = mid
        if best is None or hi < best[0]:
            best = (hi, bk)
    return best


print(f"fs = 48 kHz; band [f_lo, fs/2 - f_lo]; grid of 2^21 points ({48000 / NFFT * 1000:.2f} mHz)")
print(f"{'f_lo Hz':>8} {'eps':>8} {'eps dB':>7} {'N':>7} {'delay frames':>13} {'delay ms':>9} "
      f"{'mult/frame':>11} {'M mult/s':>9}")
for flo in (1000.0, 100.0, 20.0):
    for eps in (1e-4, 1e-5, 1e-6):
        N, bk = shortest_hilbert(flo / 48000.0, eps)
        d = (N - 1) // 2
        mults = (N + 1) // 4  # nonzero taps at odd distances, paired by antisymmetry
        print(f"{flo:8.0f} {eps:8.0e} {20 * np.log10(eps):7.0f} {N:7d} {d:13d} {d / 48.0:9.2f} {mults:11d} "
              f"{mults * 48000 / 1e6:9.1f}")
print("At 192 kHz the same band edges in hertz need about four times the length, delay in frames and multiplies "
      "per frame.")

# ---- 6. a variable delay as a block ----------------------------------------------------------------------------------
hr("6. A time-base modulator as a block: the windowed-sinc interpolator's error")


def frac_delay_error(Z, beta_k, fc, f_top, n_d=64):
    """Largest |H_d(f) - exp(-i 2 pi f d)| over 0..f_top (cycles per frame) and fractional delays d in [0, 1)."""
    f = np.linspace(0.0, f_top, 2001)
    worst = 0.0
    k = np.arange(-Z + 1, Z + 1)  # 2 Z taps around the delayed instant
    for d in np.arange(n_d) / n_d:
        t = k - d
        w = special.i0(beta_k * np.sqrt(np.clip(1.0 - (t / Z) ** 2, 0.0, None))) / special.i0(beta_k)
        h = 2 * fc * np.sinc(2 * fc * t) * w
        H = np.exp(-2j * np.pi * np.outer(f, k)) @ h
        err = np.abs(H - np.exp(-2j * np.pi * f * d))
        worst = max(worst, float(err.max()))
    return worst


print("For Z < 48 the window's beta_K is the one of a scan (2 to 16 in steps of 0.5) that gives the smallest error to")
print("0.40 fs; at the cutoff 0.45 fs the response is one half, so the interpolator serves the band up to 0.40 fs.")
print(f"{'Z':>4} {'beta_K':>7} {'cutoff':>7} {'err to 0.40 fs':>15} {'dB':>8} {'err to 0.45 fs':>15} {'dB':>8} "
      f"{'mult/frame':>11}")
for Z in (8, 16, 32, 48):
    if Z == 48:
        bk = 14.5
    else:
        scan = [(frac_delay_error(Z, b, 0.45, 0.40, n_d=16), b) for b in np.arange(2.0, 16.01, 0.5)]
        bk = min(scan)[1]
    e40 = frac_delay_error(Z, bk, 0.45, 0.40)
    e45 = frac_delay_error(Z, bk, 0.45, 0.45)
    print(f"{Z:4d} {bk:7.1f} {0.45:7.2f} {e40:15.3e} {20 * np.log10(e40):8.1f} {e45:15.3e} {20 * np.log10(e45):8.1f} "
          f"{2 * Z:11d}")
print("(Z = 48 and beta_K = 14.5 are the generator's band-limited-edge kernel, generator.cpp kZ and kBeta)")

# ---- 7. AM by a square that is not band-limited ----------------------------------------------------------------------
hr("7. AM by a square that is not band-limited: the first line that folds back")
fs = 48000.0
fc = 1000.0
m = 1.0
print(f"carrier {fc:.0f} Hz at {fs:.0f} Hz, depth m = {m}; line amplitude 2 m / (pi k) for odd k")
print(f"{'f_m Hz':>8} {'first odd k past fs/2':>22} {'line at Hz':>11} {'folds to Hz':>12} {'level dBc':>10}")
for fm in (1.0, 10.0, 100.0):
    k = int(np.floor((fs / 2 - fc) / fm)) + 1
    if k % 2 == 0:
        k += 1
    f_line = fc + k * fm
    print(f"{fm:8.0f} {k:22d} {f_line:11.0f} {fs - f_line:12.0f} {20 * np.log10(2 * m / (np.pi * k)):10.2f}")

# ---- 8. the running integral for FM by another row ---------------------------------------------------------------------
hr("8. FM by another row's samples: the running integral's gain against the integral's")
print(f"{'f Hz':>8} {'w rad/frame':>12} {'rectangle ratio':>16} {'error %':>9} {'trapezoid ratio':>16} {'error %':>9}")
for f in (10.0, 100.0, 1000.0, 3000.0, 10000.0):
    w = 2 * np.pi * f / fs
    rect = (w / 2) / np.sin(w / 2)
    trap = (w / 2) / np.tan(w / 2)
    print(f"{f:8.0f} {w:12.6f} {rect:16.8f} {100 * (rect - 1):9.4f} {trap:16.8f} {100 * (trap - 1):9.4f}")

# ---- 9. a corrected integrator ------------------------------------------------------------------------------------------
hr("9. FM by another row or an input: the running sum corrected by a symmetric FIR of even length L")
print("C fitted by least squares to 2 sin(w/2) / w from 0 to the band's top; the whole is an integrator L/2 - 1 frames late")
print(f"{'L':>4} {'delay frames':>13} " + " ".join(f"{'err to ' + format(b, '.2f') + ' fs':>16}" for b in (0.10, 0.20, 0.30, 0.40)))
for L in (2, 4, 8, 16, 32):
    errs = []
    for top in (0.10, 0.20, 0.30, 0.40):
        w = np.linspace(1e-6, 2 * np.pi * top, 4000)
        target = 2 * np.sin(w / 2) / w
        # symmetric, even length L: A(w) = sum_{k=0}^{L/2-1} 2 c_k cos(w (k + 1/2))
        M = np.stack([2 * np.cos(w * (k + 0.5)) for k in range(L // 2)], axis=1)
        c, *_ = np.linalg.lstsq(M, target, rcond=None)
        err = np.max(np.abs(M @ c / target - 1.0))
        errs.append(err)
    print(f"{L:4d} {L / 2 - 1:13.1f} " + " ".join(f"{e:16.2e}" for e in errs))
