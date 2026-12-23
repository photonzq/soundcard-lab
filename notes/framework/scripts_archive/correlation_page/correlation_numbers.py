"""The numbers plan Section 145 quotes (a correlation page of its own, design): the lag ranges of the spectrum's
correlation and of a zero-padded linear one, the circular autocorrelation of the engine's periodic cosine-sum windows
(Eq. 526) for Hann and the main page's default flat top HFT144D, checked against the direct sum, the share of a core
a correlation averager of its own would take by Eq. 509 with the transform costs Section 132 measured, and an echo's
autocorrelation peak. Prints each value with how it was computed. No arguments.

Window coefficients: engine/src/spectrum.cpp (hann, hft144d; w[i] = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi i / N).
Transform costs c(N) with FFTW on the Linux test computer: framework_plan.md, Section 132, Eq. 510 and the text
under it (32.2 us at 8192 points, 2.86 us at 1024, 3.247 ms at 524 288)."""
import numpy as np

HANN = [0.5, 0.5]
HFT144D = [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]
FS = 48000.0
C_FFTW = {1024: 2.86e-6, 8192: 32.2e-6, 524288: 3.247e-3}  # s per channel's segment (Section 132, Eq. 510)


def window(a, n):
    x = 2 * np.pi * np.arange(n) / n
    return sum(((-1) ** k) * ak * np.cos(k * x) for k, ak in enumerate(a))


def cw_closed(a, tau, n):
    """Eq. 526: the circular autocorrelation of a periodic cosine sum over its value at lag 0."""
    a = np.asarray(a)
    num = a[0] ** 2 + 0.5 * sum(a[k] ** 2 * np.cos(2 * np.pi * k * tau / n) for k in range(1, len(a)))
    den = a[0] ** 2 + 0.5 * np.sum(a[1:] ** 2)
    return num / den


def cw_direct(a, tau, n):
    w = window(a, n)
    return np.sum(w * np.roll(w, -tau)) / np.sum(w * w)


print("== the lag ranges")
for n in (8192, 524288):
    quarter = n / 4
    limit = 0.7 * quarter
    print(f"N = {n}: the spectrum's correlation holds lags -N/4..N/4 = +-{quarter:.0f} frames; sought within 0.7 N/4 = "
          f"{limit:.1f} frames = {1e3 * limit / FS:.2f} ms at 48 kHz; one record lasts N/fs = {n / FS:.3f} s; a "
          f"zero-padded linear correlation of the same record reaches N - 1 = {n - 1} frames = {1e3 * (n - 1) / FS:.1f} ms;"
          f" ratio of the reaches (N - 1)/(0.7 N/4) = {(n - 1) / limit:.2f}")

print("\n== Eq. 526, the windows' circular autocorrelation c_w(tau)")
n = 8192
for name, a in (("Hann", HANN), ("HFT144D", HFT144D)):
    den = a[0] ** 2 + 0.5 * sum(x * x for x in a[1:])
    print(f"{name}: denominator a0^2 + (1/2) sum a_k^2 = {den:.4f}")
    for frac in (1 / 16, 1 / 8, 3 / 16, 1 / 4):
        tau = int(n * frac)
        c, d = cw_closed(a, tau, n), cw_direct(a, tau, n)
        print(f"  tau = {frac:.4f} N: closed {c:+.4f}, direct sum {d:+.4f}, difference {abs(c - d):.1e}")
taus = np.arange(0, n // 4 + 1)
c = cw_closed(HFT144D, taus, n)
zero = taus[np.argmax(c <= 0)]
print(f"HFT144D: c_w first at or below 0 at tau = {zero} frames = {zero / n:.4f} N "
      f"(c_w({zero - 1}) = {c[zero - 1]:+.5f}, c_w({zero}) = {c[zero]:+.5f}); smallest over 0..N/4: {c.min():+.4f} "
      f"at {taus[np.argmin(c)] / n:.4f} N; at 0.7 N/4 = 0.175 N: {cw_closed(HFT144D, 0.175 * n, n):+.4f}")
print(f"Hann: c_w = (2 + cos(2 pi tau / N)) / 3, at N/4 {cw_closed(HANN, n / 4, n):.4f}, at 0.175 N "
      f"{cw_closed(HANN, 0.175 * n, n):.4f}; never below 1/3")

print("\n== Eq. 509, the share of a core a correlation averager of its own would take (FFTW)")
cases = [(2, 48000, 8192, 4096, "the pair at 48 kHz, 8192 points, 50 % overlap"),
         (2, 48000, 524288, 262144, "the pair at 48 kHz, 524 288 points, 50 % overlap"),
         (4, 48000, 8192, 4096, "four inputs at 48 kHz, 8192 points, 50 % overlap"),
         (8, 192000, 8192, 256, "eight inputs at 192 kHz, 8192 points, the pages' highest overlap (hop N/32)")]
for ch, fs, n, hop, what in cases:
    eta = ch * fs * C_FFTW[n] / hop
    print(f"{what}: eta = {ch} x {fs:.0f} x {C_FFTW[n] * 1e6:.1f} us / {hop} = {100 * eta:.3f} % of a core")
for n in (8192, 524288):
    r = 2 * n * np.log2(2 * n) / (n * np.log2(n))
    print(f"a transform of 2N instead of N points (the zero-padded linear form) at N = {n}: N log N scaling gives "
          f"{r:.3f} times (a scaling, not timed)")

print("\n== an echo's autocorrelation peak")
for g in (0.5, 0.25, 1.0):
    print(f"white signal plus its echo g = {g}: rho(d) = g / (1 + g^2) = {g / (1 + g * g):.4f}")
