"""Check runner for the aliasing analysis of framework_plan.md, Section 26: what the lock-in's decimation does to a
component that its filter leaves, and what a zoom spectrum needs from its filter.

The lock-in is copied from engine/src/lockin.cpp: z = sqrt(2) x exp(-i theta), n first-order sections
w += alpha (z - w) with alpha = 1 - exp(-1/(fs tau)) on every frame, and an output at every frame whose index is a
multiple of D (the filter's value is picked, not averaged). Each check prints its value, the reference, the error and
the tolerance. The sample rate is 4800 Hz to keep the arrays small; every result depends only on frequencies relative
to fs and to the output rate fs/D.
Run:  python lockin_alias_checks.py
"""
import math

import numpy as np
from scipy.signal import lfilter

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def lockin(x, fs, fr, tau, poles, psi_ref=0.0):
    """The demodulated, filtered signal on every frame (before decimation)."""
    n = np.arange(len(x))
    z = math.sqrt(2.0) * x * np.exp(-1j * (2 * math.pi * fr * n / fs + psi_ref))
    a = 1.0 - math.exp(-1.0 / (fs * tau))
    w = z
    for _ in range(poles):
        w = lfilter([a], [1.0, -(1.0 - a)], w)
    return w


def h_digital(f, fs, tau, poles):
    """|H| of n first-order sections on the frame rate, at frequency f."""
    a = 1.0 - math.exp(-1.0 / (fs * tau))
    return abs(a / (1.0 - (1.0 - a) * np.exp(-2j * math.pi * f / fs))) ** poles


def h_complex(f, fs, tau, poles):
    """H of n first-order sections on the frame rate, at frequency f (complex, f may be negative)."""
    a = 1.0 - math.exp(-1.0 / (fs * tau))
    return (a / (1.0 - (1.0 - a) * np.exp(-2j * math.pi * f / fs))) ** poles


def h_analog(f, tau, poles):
    return (1.0 + (2 * math.pi * f * tau) ** 2) ** (-poles / 2.0)


def db(x):
    return 20.0 * math.log10(x)


fs = 4800.0
D = 48
fout = fs / D  # 100 Hz
A = 1.0
psi = 0.7
true_Z = A / math.sqrt(2.0) * np.exp(1j * psi)

print("1. The 2f term lands on 0 Hz: f_r = 50 Hz, output rate 100 Hz, one pole, tau = 1 s")
fr, tau, poles = 50.0, 1.0, 1
t = np.arange(int(60 * fs)) / fs
x = A * np.cos(2 * math.pi * fr * t + psi)
w = lockin(x, fs, fr, tau, poles)
settled = int(30 * fs)  # 30 time constants
y = w[settled:][::D]  # indices settled, settled + D, ... are multiples of D
bias = abs(np.mean(y) - true_Z) / abs(true_Z)
ref = h_digital(2 * fr, fs, tau, poles)
check("bias of the decimated mean, relative to |Z| (the filter's |H| at 2 f_r)", bias, ref, 1e-3 * ref)
check("the same in dB", db(bias), db(h_analog(2 * fr, tau, poles)), 0.01)
full = w[settled:settled + int(20 * fs)]  # 20 s, a whole number of 100 Hz periods
check("without decimation the mean over whole periods of 2 f_r has no bias (relative)",
      abs(np.mean(full) - true_Z) / abs(true_Z), 0.0, 1e-6)
ybox = w[settled - D + 1:].reshape(-1)  # the mean of the D frames up to each output instead of the pick
nb = (len(ybox) // D) * D
box = ybox[:nb].reshape(-1, D).mean(axis=1)
check("averaging the D frames before each output removes the bias (relative)",
      abs(np.mean(box) - true_Z) / abs(true_Z), 0.0, 1e-9)

print("2. Near a multiple of the output rate the term becomes a slow wobble: f_r = 50.3 Hz")
fr2 = 50.3
x2 = A * np.cos(2 * math.pi * fr2 * t + psi)
w2 = lockin(x2, fs, fr2, tau, poles)
y2 = w2[settled:][::D] - A / math.sqrt(2.0) * np.exp(1j * psi)
beat = (2 * fr2) % fout  # 0.6 Hz
tm = np.arange(len(y2)) * D / fs
m = int(len(y2) * beat * D / fs) / (beat * D / fs)  # a whole number of beat periods
k = int(m)
amp = abs(np.mean(y2[:k] * np.exp(2j * math.pi * beat * tm[:k])))  # the image runs at -2 f_r, aliased to -0.6 Hz
check("beat frequency after decimation (Hz)", beat, 0.6, 1e-9)
check("its amplitude relative to |Z| (the filter's |H| at 2 f_r)", amp / abs(true_Z), h_digital(2 * fr2, fs, tau, poles),
      0.02 * h_digital(2 * fr2, fs, tau, poles))

print("3. An interferer one output rate away, four poles at the 40 dB rule")
poles4 = 4
tau4 = math.sqrt(100 ** (2 / poles4) - 1) / (math.pi * fout)  # the lowest tau the rule allows at 100 Hz
fr3, B = 200.0, 1.0
t3 = np.arange(int(4 * fs)) / fs
x3 = B * np.cos(2 * math.pi * (fr3 + fout) * t3)  # no signal at f_r, only the interferer
w3 = lockin(x3, fs, fr3, tau4, poles4)
y3 = w3[int(1 * fs):][::D]
bias3 = abs(np.mean(y3)) / (B / math.sqrt(2.0))
check("|H| at half the output rate under the rule (dB)", db(h_analog(fout / 2, tau4, poles4)), -40.0, 1e-6)
# The interferer at f_r + f_out gives two terms at the outputs: +f_out and -(2 f_r + f_out); both are multiples of the
# output rate, so both land on 0 Hz and add with their phases.
ref3 = abs(h_complex(fout, fs, tau4, poles4) + h_complex(-(2 * fr3 + fout), fs, tau4, poles4))
check("bias from the interferer, relative to its own rms amplitude (both terms)", bias3, ref3, 1e-3 * ref3)
check("the same in dB (analog response at one output rate)", db(bias3), db(h_analog(fout, tau4, poles4)), 0.2)

print("4. The bound at one output rate, for 1 to 4 poles at the rule's limit (analog response)")
for n, refdb in ((1, -46.0), (2, -52.0), (3, -57.6), (4, -62.7)):
    u_half = math.sqrt(100 ** (2 / n) - 1)
    v = (1 + (2 * u_half) ** 2) ** (-n / 2)
    check(f"{n} pole(s): |H(f_out)| (dB)", db(v), refdb, 0.05)

print("5. Noise folding: excess noise density at 0 Hz, 2 sum |H(k f_out)|^2, at the rule's limit")
for n, refdb in ((1, -40.9), (4, -59.7)):
    u_half = math.sqrt(100 ** (2 / n) - 1)
    s = sum((1 + (2 * u_half * k) ** 2) ** (-n) for k in range(1, 100000))
    check(f"{n} pole(s): 10 log10(2 sum) (dB)", 10 * math.log10(2 * s), refdb, 0.1)

print("6. Four poles as the filter of a zoom spectrum")
u01 = math.sqrt(10 ** (0.1 / 40) - 1)  # |H| within 0.1 dB up to u01 times the corner
u80 = math.sqrt(10 ** (80 / 40) - 1)  # 80 dB down at u80 times the corner
check("flat within 0.1 dB up to (times the corner)", u01, 0.076, 0.0005)
check("80 dB down at (times the corner)", u80, 9.95, 0.005)
check("alias-free flat span, both sides, as a share of the output rate", 2 * u01 / (u80 + u01), 0.0152, 0.0003)

print("7. The synchronous mean: a line one output rate from the reference, output rate between the mean's zeros")
fr7, m7 = 100.0, 10  # 10 periods of 100 Hz: L = 480 frames, T = 0.1 s, zeros at multiples of 10 Hz
L7 = int(round(m7 * fs / fr7))
D7 = 192  # 25 Hz: above the rule's 2/T = 20 Hz and between the zeros at 20 and 30 Hz
fout7 = fs / D7
t7 = np.arange(int(4 * fs)) / fs
x7 = B * np.cos(2 * math.pi * (fr7 + fout7) * t7)
n7 = np.arange(len(x7))
z7 = math.sqrt(2.0) * x7 * np.exp(-1j * 2 * math.pi * fr7 * n7 / fs)
w7 = lfilter(np.ones(L7) / L7, [1.0], z7)
y7 = w7[L7 + D7 - (L7 % D7):][::D7] if L7 % D7 else w7[L7:][::D7]
bias7 = abs(np.mean(y7)) / (B / math.sqrt(2.0))


def h_mean(g, L):  # complex response of the mean over L frames at frequency g
    e = np.exp(-2j * math.pi * g / fs)
    return (1 - e ** L) / (L * (1 - e))


ref7 = abs(h_mean(fout7, L7) + h_mean(-(2 * fr7 + fout7), L7))
check("bias from the line, relative to its rms amplitude (both terms)", bias7, ref7, 1e-3 * ref7)
check("the main term alone in dB: the mean's sidelobe at 2.5 / T", db(abs(h_mean(fout7, L7))), -17.9, 0.05)
check("the 2f term of the signal is nulled by the mean (|H| at 2 f_r)", abs(h_mean(2 * fr7, L7)), 0.0, 1e-12)

print("8. A finite-impulse-response filter for the last halving stage of a zoom (rate 2 f_out)")
from scipy.signal import firwin, freqz, kaiserord  # noqa: E402

ntaps, beta = kaiserord(100.0, 0.2)  # 100 dB; transition 0.4 to 0.6 f_out = 0.2 of the stage's Nyquist frequency
ntaps |= 1
taps = firwin(ntaps, 0.5, window=("kaiser", beta))  # cutoff at f_out / 2 of the stage's Nyquist f_out
fgrid, resp = freqz(taps, worN=8192, fs=2.0)  # frequency in units of f_out
mag = 20 * np.log10(np.maximum(np.abs(resp), 1e-300))
check("taps of the Kaiser design", ntaps, 65, 2)
check("largest passband deviation up to 0.4 f_out (dB)", float(np.max(np.abs(mag[fgrid <= 0.4]))), 0.0, 0.001)
check("largest response from 0.6 f_out on (dB), at most -100", min(float(np.max(mag[fgrid >= 0.6])), -100.0),
      float(np.max(mag[fgrid >= 0.6])), 0.0)

print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
