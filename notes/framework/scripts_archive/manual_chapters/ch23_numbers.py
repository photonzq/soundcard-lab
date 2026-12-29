"""Works out the numbers that the manual's Chapter 23 (the frequency response) quotes in its substitutions, each
beside the value the chapter or the design log states, with the difference and a tolerance, so that every worked
example can be checked again after an edit. Nothing is read or written; it only prints.

Usage: python ch23_numbers.py
"""
import math

rows = []


def check(name, value, reference, tol):
    err = value - reference
    rows.append((name, value, reference, err, tol, abs(err) <= tol))


def db(x):
    return 10.0 * math.log10(x)


def q_tail(k):
    """Upper tail of the standard normal distribution."""
    return 0.5 * math.erfc(k / math.sqrt(2.0))


# --- The pilot: acceptance 6/sqrt(N) and the weakest pilot it finds, b = k^2/(N - k^2) ---------------------------
k = 6.0
for fs, T, thr_ref, b_ref in [(48000, 0.35, 0.0463, -26.7), (48000, 1.0, 0.0274, -31.2),
                              (48000, 3.0, None, -36.0), (48000, 10.0, None, -41.2),
                              (192000, 0.35, 0.0231, -32.7), (192000, 1.0, None, None),
                              (192000, 3.0, None, None), (192000, 10.0, None, -47.3)]:
    N = T * fs
    thr = k / math.sqrt(N)
    b = k * k / (N - k * k)
    print(f"pilot {T:5.2f} s at {fs} Hz: N = {N:.0f}, 6/sqrt(N) = {thr:.5f}, b = {b:.4e} = {db(b):.2f} dB")
    if thr_ref is not None:
        check(f"6/sqrt(N), {T} s, {fs} Hz", thr, thr_ref, 6e-5)
    if b_ref is not None:
        check(f"weakest pilot (dB), {T} s, {fs} Hz", db(b), b_ref, 0.06)

# Largest of N_l noise lags, sqrt(2 ln N_l)/sqrt(N), and the lags above the former limit 0.02, 2 N_l Q(0.02 sqrt N)
N_l = 0.6 * 48000
N = 0.35 * 48000
check("largest noise q, 0.35 s pilot, 0.6 s of lags", math.sqrt(2 * math.log(N_l)) / math.sqrt(N), 0.0350, 6e-5)
check("noise lags above 0.02", 2 * N_l * q_tail(0.02 * math.sqrt(N)), 275, 3)
check("Q(6)", q_tail(6.0), 9.87e-10, 5e-13)
check("false alarm 2 N_l Q(6)", 2 * N_l * q_tail(6.0), 5.7e-5, 1e-6)
# A pilot 3 dB above the weakest: q = sqrt(rho/(1+rho)) at rho = 2 rho_min, in standard deviations 1/sqrt(N) above 6
for T in (0.35, 1.0):
    Np = T * 48000
    rho = 2 * 36 / (Np - 36)
    z = math.sqrt(rho / (1 + rho)) * math.sqrt(Np) - 6
    check(f"3 dB stronger pilot, {T} s: q sqrt(N)", math.sqrt(rho / (1 + rho)) * math.sqrt(Np), 8.49, 0.02)
    check(f"3 dB stronger pilot, {T} s: share found", 1 - q_tail(z), 0.99, 0.01)

# --- A wrong offset: 360 deg f d / fs --------------------------------------------------------------------------------
check("half a frame at 1 kHz, 48 kHz (deg)", 360 * 1000 * 0.5 / 48000, 3.75, 1e-9)
check("one frame at 10 kHz, 48 kHz (deg)", 360 * 10000 * 1 / 48000, 75.0, 1e-9)
check("echo bias 0.018 frame at 80 kHz, 192 kHz (deg)", 360 * 80000 * 0.018 / 192000, 2.7, 1e-9)
check("48 frames at 1 kHz, 192 kHz (deg)", 360 * 1000 * 48 / 192000, 90.0, 1e-9)

# --- The first window with and without a kept delay (frames at 48 kHz, settle 70 ms) --------------------------------
check("first window, own pilot (frames)", round(0.35 * 48000) + round(0.10 * 48000) + round(0.070 * 48000), 24960, 0)
check("first window, kept delay (frames)", round(0.10 * 48000) + round(0.070 * 48000), 8160, 0)

# --- The two-input silence test: 4 segments of 1e-6 FS --------------------------------------------------------------
check("silence threshold, 4 segments of 1e-6 FS", 4 * (1e-6) ** 2, 4e-12, 1e-24)

# --- The dwell: T_k = max(T_min, 16/f_k) on the example's grid (1 Hz to 10 kHz, 20 points plus 1 kHz) --------------
grid = [1.0 * (10000.0 / 1.0) ** (i / 19) for i in range(20)]
grid[-1] = 10000.0
grid.append(1000.0)
grid.sort()
dwells = [max(0.240, 16.0 / f) for f in grid]
T_pre, T_s, T_r, T_g = 0.45, 0.070, 0.005, 0.020
check("sum of dwells (s)", sum(dwells), 44.00, 0.005)
check("run, a dwell for each point (s)", T_pre + sum(T_s + d + T_r + T_g for d in dwells), 46.4, 0.05)
check("run, one dwell for the run (s)", T_pre + 21 * (T_s + max(0.240, 16.0 / 1.0) + T_r + T_g), 338.4, 0.05)
check("16 periods at 1.62 Hz (s)", 16.0 / grid[1], 9.85, 0.01)
check("frequency above which 240 ms rules (Hz)", 16.0 / 0.240, 66.7, 0.05)
check("SNR lost at 240 ms against 16 s (dB)", db(0.240 / 16.0), -18.2, 0.05)

# --- The regularised division: B = |X|^2/(|X|^2 + 1e-8 max) at bins below the strongest -----------------------------
for below, ref in [(40, 0.0009), (60, 0.09), (80, 6.02)]:
    x2 = 10 ** (-below / 10)
    B = x2 / (x2 + 1e-8)
    check(f"loss of a bin {below} dB down (dB)", -20 * math.log10(B), ref, 0.005 if below < 80 else 0.01)

# --- The synchronised sweep: n, L and frames for the page's default (2 s, 100 Hz to 10 kHz, 48 kHz) -----------------
f1, f2, T = 100.0, 10000.0, 2.0
n = max(1, round(f1 * T / math.log(f2 / f1)))
L = n / f1
check("sweep n", n, 43, 0)
check("sweep L (s)", L, 0.43, 1e-12)
check("sweep length played (s)", round(L * math.log(f2 / f1) * 48000) / 48000, 1.980, 0.0005)
n_short = max(1, round(20.0 * 0.5 / math.log(1000.0)))
check("0.5 s from 20 Hz to 20 kHz: n", n_short, 1, 0)
check("its H2 lead (ms)", 1000 * (n_short / 20.0) * math.log(2), 35, 0.5)
for kk, ref in [(2, 298), (3, 472), (4, 596), (5, 692)]:
    check(f"H{kk} lead, default sweep (ms)", 1000 * L * math.log(kk), ref, 0.5)
check("time the sweep plays 1 kHz (s)", L * math.log(1000 / f1), 0.990, 0.0005)
beta = (f2 - f1) / T
check("linear sweep rate (Hz/s)", beta, 4950, 0)
check("linear sweep, H2 lead at 100 Hz (ms)", 1000 * 100 / beta, 20, 0.3)
check("linear sweep, H2 lead at 5 kHz (s)", 5000 / beta, 1.01, 0.005)

# The harmonic windows (Eq. fr-hwindow) and limits (Eq. fr-hlimits) for the default sweep
K = min(5, math.floor(f2 / f1))
w = min(0.8 * L * math.log(K / (K - 1)), 0.1)
p = w / 5
check("gap between H5 and H4 (ms)", 1000 * L * math.log(K / (K - 1)), 96, 0.5)
check("window w (ms)", 1000 * w, 76.8, 0.05)
check("taper p (ms)", 1000 * p, 15.4, 0.05)
check("resolution 1/(w+p) (Hz)", 1 / (w + p), 10.9, 0.05)
check("lowest frequency read (Hz)", max(f1 * math.exp(0.02 / L), f1 + 5 / (w + p)), 154.3, 0.05)
check("highest frequency read times k (Hz)", f2 * math.exp(-0.02 / L), 9546, 0.5)
check("lead kept, max(0.1, L ln(K+1)) (s)", max(0.1, L * math.log(K + 1)), 0.77, 0.005)
# The floor of an 8 s sweep against a 2 s sweep (Eq. fr-hfloor): 10 log10(L ratio) - 10 log10(window ratio)
n8 = max(1, round(f1 * 8.0 / math.log(f2 / f1)))
L8 = n8 / f1
w8 = min(0.8 * L8 * math.log(K / (K - 1)), 0.1)
check("8 s sweep L (s)", L8, 1.74, 1e-12)
check("8 s sweep window w + p (ms)", 1000 * 1.2 * w8, 120, 1e-9)
check("2 s sweep window w + p (ms)", 1000 * 1.2 * w, 92.1, 0.05)
check("floor lowered by the 8 s sweep (dB)", db(L8 / L) - db(1.2 * w8 / (1.2 * w)), 4.9, 0.05)

# --- Periodic stimuli: Eq. fr-periodic-multisine and run lengths ----------------------------------------------------
Np, Kb, r, sigma = 16384, 3379, 0.0707, 1e-3
check("rms error of one period", math.sqrt(2 * Kb * sigma ** 2 / (1 * Np * r ** 2)), 9.08e-3, 5e-5)
check("bins from 100 Hz to 10 kHz, N = 16384 at 48 kHz",
      math.floor(10000 * Np / 48000) - math.ceil(100 * Np / 48000) + 1, 3379, 0)
check("64 periods of order 17 (s)", (64 + 1) * 2 ** 17 / 48000, 177, 0.6)
check("1000 periods of order 10 (s)", (1000 + 1) * 2 ** 10 / 48000, 21.4, 0.05)
check("white noise peak at -20 dBFS rms (dBFS)", -20 - 3.0103 + 11.55, -11.46, 0.01)

# --- The SNR: Eq. fr-snr-sigma ---------------------------------------------------------------------------------------
# The scatter of v-hat at one standard deviation, 10 log10(1 +- 1/sqrt(M - 1)), and of the estimate, which goes as 1/v-hat
for M, up_ref, down_ref in [(4, 2.0, -3.7), (16, 1.0, -1.3)]:
    up, down = 10 * math.log10(1 + 1 / math.sqrt(M - 1)), 10 * math.log10(1 - 1 / math.sqrt(M - 1))
    check(f"v-hat scatter up, M = {M} (dB)", up, up_ref, 0.05)
    check(f"v-hat scatter down, M = {M} (dB)", down, down_ref, 0.05)
    check(f"estimate scatter up, M = {M} (dB)", -down, -down_ref, 0.05)
    check(f"estimate scatter down, M = {M} (dB)", -up, -up_ref, 0.05)
for snr_db, g_ref, ph_ref in [(20, 0.61, 4.1), (40, 0.061, 0.41), (60, 0.0061, 0.041)]:
    s = 10 ** (snr_db / 10)
    check(f"gain sigma at {snr_db} dB (dB)", 20 / math.log(10) / math.sqrt(2 * s), g_ref, 0.006 * g_ref / 0.61)
    check(f"phase sigma at {snr_db} dB (deg)", 180 / math.pi / math.sqrt(2 * s), ph_ref, 0.05 * ph_ref / 4.1)
# The sweep's noise record: E = L_n + latency, L_n = b' + search + tail (b' = b for the linear sweep), added to the
# record R = b + search + sweep + tail
b_log = max(0.1, L * math.log(K + 1))
check("noise span L_n, logarithmic sweep (s)", b_log + 0.53 + 1.0, 2.30, 0.005)
check("record R, logarithmic sweep (s)", 0.1 + 0.53 + 1.98 + 1.0, 3.61, 1e-9)
check("run with the noise record, logarithmic sweep (s)", 0.1 + 0.53 + 1.98 + 1.0 + b_log + 0.53 + 1.0, 5.9, 0.05)
check("noise span L_n, linear sweep (s)", 0.1 + 0.53 + 1.0, 1.63, 1e-9)
check("run with the noise record, linear sweep (s)", 0.1 + 0.53 + 2.0 + 1.0 + 0.1 + 0.53 + 1.0, 5.3, 0.05)

# --- Normalisation at 1 kHz (Eq. fr-norm-interp) on the default grid ------------------------------------------------
g20 = [100.0 * 100.0 ** (i / 19) for i in range(20)]
fa, fb = g20[9], g20[10]
t = math.log(1000 / fa) / math.log(fb / fa)
check("grid point below 1 kHz (Hz)", fa, 885.87, 0.005)
check("grid point above 1 kHz (Hz)", fb, 1128.84, 0.005)
check("t", t, 0.5, 1e-12)
lp = lambda f: -10 * math.log10(1 + (f / 1000) ** 2)
check("LP1 interpolated at 1 kHz (dB)", lp(fa) + t * (lp(fb) - lp(fa)), -3.042, 0.0005)
check("LP1 true at 1 kHz (dB)", lp(1000), -3.010, 0.0005)


def res(f, q, f0=1000.0):
    """Second-order low-pass resonance, unity at DC, |H| in dB."""
    x = f / f0
    return -10 * math.log10((1 - x * x) ** 2 + (x / q) ** 2)


check("Q=5 interpolated at 1 kHz (dB)", res(fa, 5) + t * (res(fb, 5) - res(fa, 5)), 10.042, 0.0005)
check("Q=5 true at 1 kHz (dB)", res(1000, 5), 13.979, 0.0005)
check("Q=1 interpolated at 1 kHz (dB)", res(fa, 1) + t * (res(fb, 1) - res(fa, 1)), -0.249, 0.0005)

# --- Group delay and margins: Eq. fr-interp-error -------------------------------------------------------------------
lnr60 = math.log(20000 / 100) / 59
check("ln r, 60 points from 100 Hz to 20 kHz", lnr60, 0.0898, 5e-5)
check("phase error bound at 1 kHz, 125 us (deg)", lnr60 ** 2 / 8 * 360 * 1000 * 125e-6, 0.045, 0.0005)
lnr20 = math.log(100) / 19
check("ln r, default grid", lnr20, 0.242, 0.0005)
check("phase error bound, default grid (deg)", lnr20 ** 2 / 8 * 360 * 1000 * 125e-6, 0.33, 0.005)
check("sensitivity peak for d_min = 0.5 (dB)", -20 * math.log10(0.5), 6.02, 0.005)

# --- Refinement: the noise margin --------------------------------------------------------------------------------------
check("6.142 = 20/(ln 10 sqrt 2)", 20 / math.log(10) / math.sqrt(2), 6.142, 0.0005)
snr_needed = (3 * math.sqrt(2) * 20 / math.log(10) / math.sqrt(2) / 2) ** 2
check("SNR for 3 sigma_delta < 2 dB (dB)", db(snr_needed), 22.3, 0.05)
check("default grid's last step (Hz)", 10000 - g20[-2], 2152, 0.5)
check("phase turn of 1 ms over it (deg)", 360 * 1e-3 * (10000 - g20[-2]), 775, 0.5)

# --- Automatic level: Eq. fr-clip-share and Eq. fr-level-units ------------------------------------------------------
for over, ref in [(0.1, 0.096), (1, 0.300), (2, 0.416), (3, 0.499)]:
    A = 10 ** (over / 20)
    check(f"share clipped at +{over} dBFS", 1 - 2 / math.pi * math.asin(1 / A), ref, 0.0006)
check("(2/pi) arcsin(1/1.122)", 2 / math.pi * math.asin(1 / 10 ** (1 / 20)), 0.7003, 0.00005)
check("amplitude at the cap share 0.99936 (dBFS)", 20 * math.log10(1 / math.sin(math.pi * (1 - 0.99936) / 2)), 60, 0.1)
dc = 20 * math.log10(1.0 / math.sqrt(2))
check("-10 dBV as dBFS with K = 1 V/FS", -10 - dc, -6.9897, 5e-5)
check("-15.5 dBFS as dBV with K = 1 V/FS", -15.5 + dc, -18.51, 0.005)
check("dBu above dBV", 20 * math.log10(1 / math.sqrt(0.6)), 2.2185, 5e-5)

# --- Print ---------------------------------------------------------------------------------------------------------
width = max(len(r[0]) for r in rows)
bad = 0
for name, value, reference, err, tol, ok in rows:
    bad += not ok
    print(f"{name:<{width}}  value {value:<14.6g} reference {reference:<12.6g} error {err:<+12.3g} "
          f"tolerance {tol:<10.3g} {'ok' if ok else 'OFF'}")
print(f"{len(rows)} numbers, {bad} off")
