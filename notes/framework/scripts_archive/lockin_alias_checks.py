"""Check runner for the aliasing analysis of framework_plan.md, Section 26: what the lock-in's decimation does to a
component that its filter leaves, and what a zoom spectrum needs from its filter. Checks 9 to 13: K means over the D
frames before each output (a CIC decimator, Eqs. 55 and 56) with their delay and noise bandwidth, the value that the
feedback controller reads at each render block, the synchronous mean rounded to whole frames, and K = 2 from two sums per block.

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

print("9. A cascade of K means over the D frames before each output (a CIC decimator of order K), after one section")


def h_cic(g, K):  # |H| of K means over D frames at offset g (Hz), at fs
    x = math.pi * g / fs
    return abs(math.sin(D * x) / (D * math.sin(x))) ** K


fr9, B9 = 225.0, 1.0  # the interferer's second residue folds to 49 Hz, away from the 1 Hz under test
tau9 = math.sqrt(100 ** 2 - 1) / (math.pi * fout)  # one section at the rule's limit for 100 Hz
t9 = np.arange(int(18 * fs)) / fs
x9 = B9 * np.cos(2 * math.pi * (fr9 + 1.01 * fout) * t9)  # 1 Hz above one output rate from the reference
w9 = lockin(x9, fs, fr9, tau9, 1)
skip = int(6 * fs)  # 19 time constants: the start-up transient below 1e-8 of the line
for K in (0, 1, 2):
    v = w9
    for _ in range(K):
        v = lfilter(np.ones(D) / D, [1.0], v)
    yk = v[skip:][::D][:1000]  # 10 s of outputs at 100 Hz, ten whole periods of 1 Hz
    tk = np.arange(len(yk)) / fout
    amp = abs(np.mean(yk * np.exp(-2j * math.pi * 1.0 * tk))) / (B9 / math.sqrt(2.0))
    ref = h_digital(1.01 * fout, fs, tau9, 1) * (h_cic(1.01 * fout, K) if K else 1.0)
    label = "picking" if K == 0 else f"K = {K}"
    check(f"{label}: the 1 Hz wobble from a line at f_r + 1.01 f_out, relative (dB)", db(amp), db(ref), 0.05)
for K in (1, 2, 3):  # near k f_out, |H| is about (pi delta / f_out)^K / (pi k)^K... here the exact sinc ratio
    x = 0.01  # delta / f_out
    approx = (math.sin(math.pi * x) / (math.pi * (1 + x))) ** K
    check(f"K = {K}: the CIC's own |H| at 1.01 f_out against sin(pi x)/(pi (1 + x)) to the K (dB)",
          db(h_cic(1.01 * fout, K)), db(approx), 0.01 * K)  # the approximation ignores D's finite size
hk = np.ones(1)
for _ in range(2):
    hk = np.convolve(hk, np.ones(D) / D)
check("K = 2: group delay of the cascade (frames), K (D - 1) / 2", float(np.sum(np.arange(len(hk)) * hk)), 2 * (D - 1) / 2,
      1e-9)
check("K = 1: droop at f_out / 6, the corner of four sections at the rule's limit (dB)", db(h_cic(fout / 6, 1)), -0.40,
      0.01)

print("10. The feedback path: two sections of 0.5 ms at f_r = 1 kHz, read every 480 frames at 48 kHz")
fsf, frf, tauf = 48000.0, 1000.0, 0.5e-3
tf = np.arange(int(0.4 * fsf)) / fsf
xf = A * np.cos(2 * math.pi * frf * tf + psi)
nf = np.arange(len(tf))
zf = math.sqrt(2.0) * xf * np.exp(-1j * 2 * math.pi * frf * nf / fsf)
af = 1.0 - math.exp(-1.0 / (fsf * tauf))
wf = zf
for _ in range(2):
    wf = lfilter([af], [1.0, -(1.0 - af)], wf)
sk = int(0.1 * fsf)
read = wf[sk:][::480]  # the newest value at each render block of 10 ms
hdf = abs(af / (1.0 - (1.0 - af) * np.exp(-2j * math.pi * 2 * frf / fsf))) ** 2  # the two sections at 48 kHz
check("relative error of the value the controller reads (the sections' |H| at 2 f_r)",
      abs(np.mean(read) - true_Z) / abs(true_Z), hdf, 1e-4 * hdf)
check("the same in dB, the 2f term of Section 24.1", db(abs(np.mean(read) - true_Z) / abs(true_Z)), -32.1, 0.05)
blk = lfilter(np.ones(480) / 480, [1.0], wf)[sk:][::480]  # the mean over each block before it is read
check("a mean over the block removes it (relative)", abs(np.mean(blk) - true_Z) / abs(true_Z), 0.0, 1e-9)
L1 = int(round(fsf / frf))  # one period of the reference: 48 frames
per = lfilter(np.ones(L1) / L1, [1.0], zf)  # a mean over one period, then one section
per = lfilter([af], [1.0, -(1.0 - af)], per)[sk:][::480]
check("a mean over one period of f_r, then one section, removes it (relative)",
      abs(np.mean(per) - true_Z) / abs(true_Z), 0.0, 1e-9)
check("delay of the one-period mean (ms), (L - 1) / (2 fs)", (L1 - 1) / (2 * fsf) * 1e3, 0.49, 0.005)
check("delay of the block mean (ms), (480 - 1) / (2 fs)", (480 - 1) / (2 * fsf) * 1e3, 4.99, 0.005)
check("the block mean's delay as a share of the 134.5 ms loop of Section 24.1 (%)", 4.9896 / 134.5 * 100, 3.7, 0.05)
check("the block mean's delay as a share of a 13.0 ms loop (%)", 4.9896 / 13.0 * 100, 38.4, 0.05)

print("11. The delay and the noise bandwidth that K means over D frames add, at the limit of the rate rule")
from scipy.signal import group_delay  # noqa: E402

for n in (1, 2, 3, 4):
    tau_n = math.sqrt(100 ** (2.0 / n) - 1.0) / (math.pi * fout)  # the rule's limit for f_out = 100 Hz
    a_n = 1.0 - math.exp(-1.0 / (fs * tau_n))
    b_c, a_c = np.array([1.0]), np.array([1.0])
    for _ in range(n):
        b_c, a_c = np.convolve(b_c, [a_n]), np.convolve(a_c, [1.0, -(1.0 - a_n)])
    gd = float(group_delay((b_c, a_c), w=[1e-6])[1][0]) / fs  # the sections' delay at 0 Hz (s)
    check(f"n = {n}: the sections' delay at 0 Hz against n tau (s)", gd, n * tau_n, n / fs)
    share = (D - 1) / (2 * fs) / gd
    ref = math.pi * (D - 1) / D / (2 * n * math.sqrt(100 ** (2.0 / n) - 1.0))
    check(f"n = {n}: delay of one mean over D frames as a share of the sections' delay", share, ref, 0.002)
for n in (1, 4):
    tau_n = math.sqrt(100 ** (2.0 / n) - 1.0) / (math.pi * fout)
    a_n = 1.0 - math.exp(-1.0 / (fs * tau_n))
    imp = np.zeros(int(40 * fs * tau_n) + 4 * D)
    imp[0] = 1.0
    hs = imp
    for _ in range(n):
        hs = lfilter([a_n], [1.0, -(1.0 - a_n)], hs)
    fgr = np.linspace(0.0, fs / 2, 400001)
    hs_f = np.abs(a_n / (1.0 - (1.0 - a_n) * np.exp(-2j * math.pi * fgr / fs))) ** (2 * n)
    e0_t, e0_f = (fs / 2) * np.sum(hs ** 2), np.trapezoid(hs_f, fgr)
    for K in (1, 2):
        hk_t = hs
        for _ in range(K):
            hk_t = lfilter(np.ones(D) / D, [1.0], hk_t)
        x = np.pi * fgr / fs
        with np.errstate(invalid="ignore", divide="ignore"):
            cic = np.where(fgr == 0, 1.0, np.sin(D * x) / (D * np.sin(x))) ** (2 * K)
        rt = (fs / 2) * np.sum(hk_t ** 2) / e0_t
        rf = np.trapezoid(hs_f * cic, fgr) / e0_f
        check(f"n = {n}, K = {K}: noise bandwidth with the means over that of the sections (time against frequency)",
              rt, rf, 1e-4)

print("12. The synchronous mean when its length L = round(m fs / f_d) is not a whole number of periods")
fsm = 48000.0
for fd in (1003.0, 48000.0 / 47.5):  # 47.86 frames per period; and the worst case, 47.5 frames rounded to 48
    L = int(math.floor(1 * fsm / fd + 0.5))  # llround in lockin.cpp: halves round away from zero, 47.5 to 48
    eps = L * fd / fsm - 1.0
    tm = np.arange(int(0.05 * fsm)) / fsm
    xm = A * np.cos(2 * math.pi * fd * tm + psi)
    zm = math.sqrt(2.0) * xm * np.exp(-1j * 2 * math.pi * fd * np.arange(len(tm)) / fsm)
    wm = lfilter(np.ones(L) / L, [1.0], zm)[L:]
    resid = float(np.mean(np.abs(wm - true_Z))) / (A / math.sqrt(2.0))
    ref = abs(math.sin(2 * math.pi * eps)) / (L * abs(math.sin(2 * math.pi * fd / fsm)))
    check(f"f_d = {fd:.3f} Hz, L = {L}, eps = {eps:.6f}: the 2f residue relative to the line", resid, ref, 1e-9)
    print(f"       in dB: {db(resid):.2f}")
check("the worst case 1 / (2 L cos(pi f_d / fs)) for L = 48 (dB)",
      db(1.0 / (2 * 48 * math.cos(math.pi * (48000.0 / 47.5) / fsm))), -39.6, 0.05)

print("13. K = 2 from two sums per block, (D S_this - P_this + P_last) / D^2, against two means in cascade")
rng = np.random.default_rng(1)
w13 = rng.standard_normal(20 * D) + 1j * rng.standard_normal(20 * D)
two = lfilter(np.ones(D) / D, [1.0], lfilter(np.ones(D) / D, [1.0], w13))
pos = np.arange(D)
worst = 0.0
for m in range(2, 20):  # the output at the last frame of block m, from block m and block m - 1
    this, last = w13[m * D:(m + 1) * D], w13[(m - 1) * D:m * D]
    y = (D * np.sum(this) - np.sum(pos * this) + np.sum(pos * last)) / D ** 2
    worst = max(worst, abs(y - two[(m + 1) * D - 1]))
check("largest difference over 18 outputs (random input)", worst, 0.0, 1e-12)

print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
