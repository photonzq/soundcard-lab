"""Numbers of the lock-in design (framework_plan.md, the lock-in section).

Check runner: each line prints the value, the reference it is compared with, the error and the tolerance. The
references are closed forms; the values are computed independently (numerical integration, root finding, a simulated
loop), so a mistake in either shows.

  1. Equivalent noise bandwidth of n cascaded first-order low-pass sections of time constant tau, one-sided,
     ENBW = integral_0^inf (1 + (2 pi f tau)^2)^-n df = Gamma(n - 1/2) / (4 sqrt(pi) Gamma(n) tau).
  2. Settling of the step response 1 - exp(-x) sum_{k<n} x^k / k!, x = t / tau, to 99 % and 99.9 %.
  3. Attenuation of the 2 f component, |H(2 f)| = (1 + (4 pi f tau)^2)^(-n/2), for two cases.
  4. Noise of one quadrature for a white input density S: sqrt(S * ENBW), by a simulated demodulator.
  5. PLL coefficients for a loop noise bandwidth B_L with damping 1/sqrt(2), and the phase error after a frequency
     step, by simulating the discrete loop.
  6. Phase walk of a fixed oscillator against a source on another clock.
  7. What that walk does through the filter.
  8. The lowest output rate for -40 dB of the filter at half of it.
  9. The phase jitter of a PLL on a noisy reference, simulated against sigma^2 = N0 B_L / P_r.
  10. The common-mode rejection of a difference input with mismatched gains.

Run:  python lockin_numbers.py
"""
import math
import sys

import numpy as np
from scipy import integrate, optimize, special

sys.stdout.reconfigure(encoding="utf-8")
failures = 0


def check(name, value, ref, tol):
    global failures
    err = abs(value - ref)
    ok = err <= tol
    failures += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.2g}, tolerance {tol:.2g}")


print("1. equivalent noise bandwidth, tau = 1 s")
for n in range(1, 5):
    num, _ = integrate.quad(lambda f: (1 + (2 * math.pi * f) ** 2) ** -n, 0, np.inf)
    ref = special.gamma(n - 0.5) / (4 * math.sqrt(math.pi) * special.gamma(n))
    check(f"n = {n}: ENBW (Hz), closed form 1/4, 1/8, 3/32, 5/64", num, ref, 1e-9)

print("2. settling of the step response (multiples of tau)")
for n in range(1, 5):
    for level in (0.99, 0.999):
        def step(x):
            return 1 - math.exp(-x) * sum(x ** k / math.factorial(k) for k in range(n)) - level
        x = optimize.brentq(step, 1e-6, 50)
        ref = special.gammaincinv(n, level)
        check(f"n = {n}: to {level * 100:g} %", x, ref, 1e-9)

print("3. attenuation of the 2f component (dB)")
for f, tau, n in ((1000.0, 0.01, 4), (10.0, 0.1, 4), (10.0, 0.1, 2)):
    att = -10 * n * math.log10(1 + (4 * math.pi * f * tau) ** 2)  # 20 log10 |H|, |H| = (1 + x^2)^(-n/2)
    print(f"  f = {f:g} Hz, tau = {tau:g} s, n = {n}: |H(2f)| = {att:.1f} dB")

print("4. noise of one quadrature against sqrt(S * ENBW), simulated (fs = 48 kHz, tau = 10 ms, n = 2)")
rng = np.random.default_rng(1)
fs, tau, n = 48000.0, 0.01, 2
sigma = 1e-3
S = 2 * sigma ** 2 / fs  # one-sided density of white noise of variance sigma^2
N = int(fs * 60)
x = rng.normal(0, sigma, N)
t = np.arange(N) / fs
z = math.sqrt(2) * x * np.exp(-2j * math.pi * 1000.0 * t)
a = 1 - math.exp(-1 / (fs * tau))
from scipy.signal import lfilter
for _ in range(n):
    z = lfilter([a], [1, -(1 - a)], z)
X = z.real[int(fs):]  # drop the first second (settling)
enbw = special.gamma(n - 0.5) / (4 * math.sqrt(math.pi) * special.gamma(n) * tau)
check("std(X) / sqrt(S ENBW)", X.std() / math.sqrt(S * enbw), 1.0, 0.03)
print(f"  (example: a floor of S = 1e-15 FS^2/Hz, -150 dB re FS^2/Hz, with tau = 1 s and four poles, ENBW = 5/64 Hz: "
      f"{math.sqrt(1e-15 * 5 / 64):.2e} FS rms, {20 * math.log10(math.sqrt(1e-15 * 5 / 64)):.1f} dBFS)")

print("5. PLL with loop noise bandwidth B_L and damping 1/sqrt(2), fs = 48 kHz")
fs = 48000.0
for BL in (0.1, 1.0, 10.0):
    zeta = 1 / math.sqrt(2)
    wn = 2 * BL / (zeta + 1 / (4 * zeta))
    kp = 2 * zeta * wn / (2 * math.pi * fs)
    ki = wn ** 2 / (2 * math.pi * fs ** 2)
    print(f"  B_L = {BL:g} Hz: omega_n = {wn:.4g} rad/s, kp = {kp:.4g} cycles per frame per rad, ki = {ki:.4g}")
# Simulate the linearised discrete loop for B_L = 1 Hz: a frequency step of 0.05 Hz (50 ppm of 1 kHz) at t = 0.
BL = 1.0
zeta = 1 / math.sqrt(2)
wn = 2 * BL / (zeta + 1 / (4 * zeta))
kp, ki = 2 * zeta * wn / (2 * math.pi * fs), wn ** 2 / (2 * math.pi * fs ** 2)
df = 0.05 / fs  # cycles per frame
theta_ref = theta = acc = 0.0
peak = 0.0
steps = int(fs * 20)
for i in range(steps):
    e = 2 * math.pi * (theta_ref - theta)  # rad
    peak = max(peak, abs(e))
    acc += e
    theta += kp * e + ki * acc
    theta_ref += df
e_end = 2 * math.pi * (theta_ref - theta)
check("PLL, B_L = 1 Hz: phase error 20 s after a 0.05 Hz step (rad)", abs(e_end), 0.0, 1e-6)
# For a type-2 loop the peak error after a frequency step df_hz is about (2 pi df_hz / omega_n) * 0.46 for zeta = 0.707.
print(f"  (peak phase error during the pull-in of a 0.05 Hz step: {peak:.3g} rad)")

print("6. a fixed oscillator against a source on another clock")
for f, ppm in ((1000.0, 50.0), (10000.0, 50.0)):
    d = f * ppm * 1e-6
    print(f"  f = {f:g} Hz, offset {ppm:g} ppm: {d:.3g} Hz, one cycle of phase every {1 / d:.3g} s")

print("7. a fixed oscillator 0.05 Hz off (50 ppm of 1 kHz) seen through tau = 1 s, four poles")
h = (1 + (2 * math.pi * 0.05 * 1.0) ** 2) ** -2
print(f"  |H(0.05 Hz)| = {h:.4f} ({20 * math.log10(h):.2f} dB), and X, Y rotate once every 20 s")

print("8. the lowest output rate at which the filter's response at f_out / 2 is -40 dB: f_out >= sqrt(100^(2/n) - 1) / (pi tau)")
for n in range(1, 5):
    k = math.sqrt(100 ** (2 / n) - 1) / math.pi
    att = -10 * n * math.log10(1 + (math.pi * k) ** 2)
    check(f"n = {n}: f_out tau = {k:.3g}; response at f_out / 2 (dB)", att, -40.0, 1e-9)

print("9. phase jitter of a PLL on a noisy reference: sigma^2 = N0 B_L / P_r, simulated (fs = 8 kHz)")
rng = np.random.default_rng(7)
fs, fr, A, BL = 8000.0, 500.0, 0.5, 2.0
N0 = 1e-6  # one-sided density of the reference channel's noise, FS^2/Hz (large, so the jitter is measurable)
sw = math.sqrt(N0 * fs / 2)
zeta = 1 / math.sqrt(2)
wn = 2 * BL / (zeta + 1 / (4 * zeta))
kp, ki = 2 * zeta * wn / (2 * math.pi * fs), wn ** 2 / (2 * math.pi * fs ** 2)
steps = int(fs * 40)
noise = rng.normal(0, sw, steps)
theta, acc, delta0 = 0.0, 0.0, fr / fs
zr = zi = 0.0
apd = 1 - math.exp(-2 * math.pi * 100.0 / fs)  # phase detector: two poles at 100 Hz, far above B_L, far below 2 fr
z2r = z2i = 0.0
errs = []
for i in range(steps):
    ref = A * math.cos(2 * math.pi * fr * i / fs) + noise[i]
    c, sn = math.cos(2 * math.pi * theta), math.sin(2 * math.pi * theta)
    pr, pi_ = ref * c, -ref * sn
    zr += apd * (pr - zr); zi += apd * (pi_ - zi)
    z2r += apd * (zr - z2r); z2i += apd * (zi - z2i)
    e = math.atan2(z2i, z2r)
    acc += e
    theta += delta0 + kp * e + ki * acc
    theta -= math.floor(theta)
    if i > fs * 5:
        true = (fr * i / fs) % 1.0
        d = (theta - true + 0.5) % 1.0 - 0.5
        errs.append(2 * math.pi * d)
errs = np.array(errs)
sim = errs.std()
ref_sigma = math.sqrt(N0 * BL / (A * A / 2))
check("PLL phase jitter: simulated / sqrt(N0 B_L / P_r)", sim / ref_sigma, 1.0, 0.1)
print(f"  (example: N0 = 1e-15 FS^2/Hz, B_L = 1 Hz, A = 0.5: sigma = {math.sqrt(1e-15 * 1.0 / 0.125):.2e} rad)")

print("10. common-mode rejection of a difference input a - b with gains g (1 + e/2) and g (1 - e/2): g / (g e)")
for db in (0.1, 0.01):
    e = 10 ** (db / 20) - 1
    print(f"  gains matched to {db:g} dB (e = {e:.3g}): rejection {20 * math.log10(1 / e):.1f} dB")

print("all checks passed" if failures == 0 else "SOME CHECKS FAILED")
sys.exit(1 if failures else 0)
