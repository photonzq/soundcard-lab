"""Every number that the manual's Chapter 25 (room acoustics and speech intelligibility) substitutes into its equations,
computed again from the equations and the constants they name, each printed with the value the chapter writes, the
error and the tolerance (the chapter's rounding). Numbers the chapter quotes from measurements or other programs (the
1000 rooms of Table 110, MATLAB's results, the checks' errors) are the design log's and are not recomputed here.

Usage: python ch25_numbers.py
"""
import math

results = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    results.append(ok)
    print(f"{'ok  ' if ok else 'OFF '} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


# ---- the room parameters -------------------------------------------------------------------------------------------
ratio = 10 ** 0.15 - 10 ** -0.15                       # an octave's width over its midband, Eq. room-octave
check("octave width over midband 10^0.15 - 10^-0.15", ratio, 0.7046, 5e-5)
fm = {m: 1000 * 10 ** (0.3 * m) for m in range(-4, 4)}
check("lowest midband 1000 x 10^-1.2 (Hz)", fm[-4], 63.1, 0.05)
check("highest midband 1000 x 10^0.9 (Hz)", fm[3], 7943, 0.5)
check("125 Hz octave's width (Hz)", ratio * fm[-3], 88.7, 0.05)
check("1 kHz octave's width (Hz)", ratio * fm[0], 704.6, 0.05)
check("B T >= 4 at 125 Hz: T >= 4 / 88.7 (ms)", 4 / (ratio * fm[-3]) * 1000, 45, 0.5)
check("10 log10(e) of the end-of-record test (dB)", 10 * math.log10(math.e), 4.34, 0.005)
check("the test's largest bound, B T_h held at 1: 3 sqrt(2) x 4.34 (dB)", 3 * math.sqrt(2) * 4.34, 18.4, 0.05)
B63 = ratio * 63.10
check("63 Hz octave's B = 0.7046 x 63.10 (Hz)", B63, 44.46, 0.005)
check("63 Hz octave's B T at T = 0.8 s", B63 * 0.8, 35.57, 0.005)
check("sigma_T30 / T at 63 Hz = 0.50 / sqrt(35.57)", 0.50 / math.sqrt(35.57), 0.084, 0.0005)
check("1 kHz octave's B T at T = 0.8 s", 704.6 * 0.8, 563.7, 0.05)
check("sigma_T30 / T at 1 kHz = 0.50 / sqrt(563.7) (%)", 100 * 0.50 / math.sqrt(563.7), 2.1, 0.05)
check("Jensen's term k_T30^2", 0.50 ** 2, 0.25, 1e-12)
check("bias at 63 Hz = 0.92 / 35.57 (%)", 100 * 0.92 / 35.57, 2.6, 0.05)
tol250 = 0.0043 + 4 * 0.0429 / math.sqrt(32)
check("tolerance at 250 Hz, N = 32: 0.0043 + 4 x 0.0429 / sqrt(32)", tol250, 0.0346, 0.00005)
check("  times T = 0.8 s (s)", tol250 * 0.8, 0.0277, 0.00005)
check("2 P(Z > 4)", math.erfc(4 / math.sqrt(2)), 6.3e-5, 0.05e-5)

# ---- decay views ---------------------------------------------------------------------------------------------------
check("Room case's resolution 1 / (0.1 + 0.5) (Hz)", 1 / 0.6, 1.67, 0.005)
check("Speaker case's first slice 1 / 0.011 (Hz)", 1 / 0.011, 90.9, 0.05)
check("Speaker case's last slice 1 / 0.002 (Hz)", 1 / 0.002, 500, 1e-9)
check("Room slices 300 ms / 50 (ms)", 300 / 50, 6, 1e-12)
check("Speaker slices 9 ms / 50 (ms)", 9 / 50, 0.18, 1e-12)
d3 = 2 ** (1 / 6) - 2 ** (-1 / 6)
d6 = 2 ** (1 / 12) - 2 ** (-1 / 12)
check("2^(1/6) - 2^(-1/6)", d3, 0.23156, 0.000005)
check("sqrt(ln 2)", math.sqrt(math.log(2)), 0.83255, 0.000005)
check("sigma_t f for 1/3 octave (periods)", math.sqrt(math.log(2)) / (math.pi * d3), 1.144, 0.0005)
check("2^(1/12) - 2^(-1/12)", d6, 0.11559, 0.000005)
check("sigma_t f for 1/6 octave (periods)", math.sqrt(math.log(2)) / (math.pi * d6), 2.293, 0.0005)
k = 20 * math.pi / math.log(10)
check("20 pi / ln 10 (dB per period times Q)", k, 27.29, 0.005)
check("Q = 10: dB per period", k / 10, 2.73, 0.005)
check("Q = 2: dB per period", k / 2, 13.6, 0.05)
sigma = math.pi * 1000 / 20
check("sigma of a 1 kHz resonance with Q = 20 (1/s)", sigma, 157.08, 0.005)
rate = 20 * math.log10(math.e) * sigma
check("its decay 20 log10(e) sigma (dB/s)", rate, 1364.4, 0.05)
check("its T60 = 60 / rate (ms)", 60 / rate * 1000, 44.0, 0.05)
check("20 pi / ln 10 to three decimals", k, 27.288, 0.0005)
check("27.288 / 20 (dB per period)", k / 20, 1.3644, 0.00005)
check("burst decay's top at 48 kHz, 1/3 octave (Hz)", 0.45 * 48000 * 2 ** (-1 / 6), 19243, 0.5)

# ---- the STI ---------------------------------------------------------------------------------------------------------
check("lowest modulation frequency 10^-0.2 (Hz)", 10 ** -0.2, 0.631, 0.0005)
check("highest modulation frequency 10^1.1 (Hz)", 10 ** 1.1, 12.589, 0.0005)
a1 = 6 * math.log(10)
check("6 ln 10", a1, 13.82, 0.005)
m = lambda F, T: 1 / math.sqrt(1 + (2 * math.pi * F * T / a1) ** 2)  # Eq. sti-mtf-decay
check("m(1 Hz) at T = 1 s", m(1, 1), 0.910, 0.0005)
check("m(12.5 Hz) at T = 1 s", m(12.5, 1), 0.173, 0.0005)
omega = (2 - 0.5) / ratio
check("Omega at the next octave's centre", omega, 2.129, 0.0005)
check("10^0.15", 10 ** 0.15, 1.41254, 0.000005)
check("10^-0.15", 10 ** -0.15, 0.70795, 0.000005)
check("order 3 at the next centre (dB)", 10 * math.log10(1 + omega ** 6), 19.7, 0.05)
check("order 8 at the next centre (dB)", 10 * math.log10(1 + omega ** 16), 52.5, 0.05)
check("order 7 at the next centre (dB)", 10 * math.log10(1 + omega ** 14), 45.9, 0.05)
omega_b10 = (10 ** 0.3 - 10 ** -0.3) / ratio  # the next base-10 centre, 10^0.3 f_m
check("Omega at the next base-10 centre", omega_b10, 2.1205, 0.00005)
check("order 3 there (dB)", 10 * math.log10(1 + omega_b10 ** 6), 19.6, 0.05)
check("order 7 there (dB)", 10 * math.log10(1 + omega_b10 ** 14), 45.7, 0.05)
check("order 8 there (dB)", 10 * math.log10(1 + omega_b10 ** 16), 52.2, 0.05)
f2_8k = fm[3] * 10 ** 0.15
check("8 kHz octave's upper edge (Hz)", f2_8k, 11220, 0.5)
check("twice it, the rate refused at and below (Hz)", 2 * f2_8k, 22440, 0.5)
check("125 Hz octave's lower edge (Hz)", fm[-3] * 10 ** -0.15, 89.1, 0.05)
check("the highest rate whose 0.45 fs lies under 11 220 Hz: floor(f2 / 0.45) (Hz)", math.floor(f2_8k / 0.45), 24933, 0)
LS = 10 * math.log10(10 ** 5.0 - 10 ** 4.8)
check("A-21 125 Hz: L_S = 10 log10(10^5 - 10^4.8) (dB)", LS, 45.67, 0.005)
check("  rho = L_S - 48 (dB)", LS - 48, -2.33, 0.005)
check("  noise factor 1 / (1 + 10^(-rho/10))", 1 / (1 + 10 ** (-(LS - 48) / 10)), 0.369, 0.0005)
check("masking pieces meet at 63 dB: 0.5 x 63 - 65", 0.5 * 63 - 65, -33.5, 1e-12)
check("  and 1.8 x 63 - 146.9", 1.8 * 63 - 146.9, -33.5, 1e-9)
check("masking pieces meet at 67 dB: 1.8 x 67 - 146.9", 1.8 * 67 - 146.9, -26.3, 1e-9)
check("  and 0.5 x 67 - 59.8", 0.5 * 67 - 59.8, -26.3, 1e-9)
check("the third piece at 100 dB: 0.5 x 100 - 59.8", 0.5 * 100 - 59.8, -9.8, 1e-9)
alpha = [0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173]
beta = [0.085, 0.078, 0.065, 0.011, 0.047, 0.095]
check("sum of alpha", sum(alpha), 1.381, 1e-9)
check("sum of beta", sum(beta), 0.381, 1e-9)
check("the largest sum, MTI 1 but 0 at 250 Hz", sum(alpha) - 0.127 - (sum(beta) - 0.085 - 0.078), 1.036, 1e-9)
# the factor by which an octave's MTI must lie below both neighbours' for |dSTI/dMTI_k| to exceed alpha_k
beta_side = [beta[0]] + [beta[k - 1] + beta[k] for k in range(1, 6)] + [beta[5]]
ratios = [(4 * a / b) ** 2 for a, b in zip(alpha, beta_side)]
check("that factor at 250 Hz, the least", ratios[1], 9.7, 0.05)
check("  the least of the seven", min(ratios), 9.7, 0.05)
check("  the least of the others (125 Hz)", ratios[0], 16, 0.5)
check("  the largest (2 kHz)", max(ratios), 454, 0.5)
# Table A.4 A-weighted at the nominal centres, IEC 61672-1 Annex E's poles as the engine's meters use them
poles = (20.598997, 107.65265, 737.86223, 12194.217)


def a_weight(f):
    f2 = f * f
    ra = (poles[3] ** 2 * f2 * f2) / ((f2 + poles[0] ** 2) * math.sqrt((f2 + poles[1] ** 2) * (f2 + poles[2] ** 2))
                                      * (f2 + poles[3] ** 2))
    ra1k = (poles[3] ** 2 * 1e12) / ((1e6 + poles[0] ** 2) * math.sqrt((1e6 + poles[1] ** 2) * (1e6 + poles[2] ** 2))
                                     * (1e6 + poles[3] ** 2))
    return 20 * math.log10(ra / ra1k)  # 0 dB at 1 kHz


centres = [125, 250, 500, 1000, 2000, 4000, 8000]
speech = [-2.5, 0.5, 0, -6, -12, -18, -24]
for f, ref in zip(centres, [-16.19, -8.67, -3.25, 0.0, 1.20, 0.96, -1.15]):
    check(f"A-weighting at {f} Hz (dB)", a_weight(f), ref, 0.005)
total = 10 * math.log10(sum(10 ** ((s + a_weight(f)) / 10) for s, f in zip(speech, centres)))
check("Table A.4's A-weighted sum (dB)", total, -0.016, 0.0005)
check("the subtraction's gain at 0.1 dB: 1 / (1 - 10^-0.01)", 1 / (1 - 10 ** -0.01), 43.9, 0.05)
check("  10^-0.01", 10 ** -0.01, 0.97724, 0.000005)
# the test noise, Eq. sti-testnoise
df = 48000 / 65536
check("bin spacing 48000 / 65536 (Hz)", df, 0.732421875, 1e-12)
lo, hi = 1000 * 10 ** -0.15, 1000 * 10 ** 0.15
bins = [kk for kk in range(1, 65536 // 2) if lo <= kk * df < hi]
check("1 kHz octave's lower edge (Hz)", lo, 707.95, 0.005)
check("1 kHz octave's upper edge (Hz)", hi, 1412.54, 0.005)
check("its first bin", bins[0], 967, 0)
check("its last bin", bins[-1], 1928, 0)
s1k = sum(1 / kk for kk in bins)
check("its sum of 1/k", s1k, 0.690816, 0.0000005)
check("10^-0.6", 10 ** -0.6, 0.251189, 0.0000005)
check("g at -6 dB", math.sqrt(10 ** -0.6 / s1k), 0.603002, 0.0000005)
check("0.3 ln 10", 0.3 * math.log(10), 0.690776, 0.0000005)
df4 = 48000 / 4096
lo125, hi125 = fm[-3] * 10 ** -0.15, fm[-3] * 10 ** 0.15
b4 = [kk for kk in range(1, 2048) if lo125 <= kk * df4 < hi125]
check("N = 4096: the 125 Hz octave's first bin", b4[0], 8, 0)
check("N = 4096: its last bin", b4[-1], 15, 0)
s4 = sum(1 / kk for kk in b4)
check("its sum of 1/k", s4, 0.725372, 0.0000005)
check("the error with 0.3 ln 10 in its place (dB)", 10 * math.log10(s4 / (0.3 * math.log(10))), 0.21, 0.005)
# Eq. sti-noise-spread
B125 = ratio * fm[-3]
c = 10 * math.log10(math.e)
check("s_random, 125 Hz, 10 s (dB)", c / math.sqrt(B125 * 10), 0.146, 0.0005)
period = 65536 / 48000
Tp = 10 - math.floor(10 / period) * period
check("the period at 48 kHz (s)", period, 1.3653, 0.00005)
check("whole periods in 10 s", math.floor(10 / period), 7, 0)
check("T_p (s)", Tp, 0.4427, 0.00005)
check("s_periodic, 125 Hz, 10 s (dB)", c / 10 * math.sqrt(Tp / B125), 0.031, 0.0005)
# Eq. sti-level-scatter and Table sti-level-scatter
Bs = [95.2, 190.0, 379.1, 756.3, 1508.4, 3004.9, 5959.8]
table = [[0.445, 0.257, 0.141, 0.081, 0.057], [0.315, 0.182, 0.100, 0.058, 0.041], [0.223, 0.129, 0.071, 0.041, 0.029],
         [0.158, 0.091, 0.050, 0.029, 0.020], [0.112, 0.065, 0.035, 0.020, 0.014], [0.079, 0.046, 0.025, 0.014, 0.010],
         [0.056, 0.032, 0.018, 0.010, 0.007]]
for b, row, name in zip(Bs, table, ["125", "250", "500", "1k", "2k", "4k", "8k"]):
    for T, ref in zip([1, 3, 10, 30, 60], row):
        check(f"sigma_L {name} over {T} s (dB)", c / math.sqrt(b * T), ref, 0.0005)
check("B_s over the 125 Hz octave's width", 95.2 / B125, 1.07, 0.005)
eps = 1 / math.sqrt(95.2 * 10)
check("epsilon at 125 Hz over 10 s", eps, 0.0324, 0.00005)
# Eq. sti-snr-scatter
g3 = 1 / (1 - 10 ** -0.3)
fac3 = math.sqrt(g3 ** 2 + (g3 - 1) ** 2)
check("g at D = 3 dB", g3, 2.0048, 0.00005)
check("the factor at D = 3 dB", fac3, 2.2425, 0.00005)
check("sigma_S at 125 Hz, 10 s, D = 3 dB: 0.141 x factor (dB)", 0.141 * fac3, 0.316, 0.0005)


# Eq. sti-index-scatter: the bound with D in every octave over T
def bound(D, T):
    g = 1 / (1 - 10 ** (-D / 10))
    fac = math.sqrt(g ** 2 + (g - 1) ** 2)
    return math.sqrt(sum((a * c / math.sqrt(b * T) * fac) ** 2 for a, b in zip(alpha, Bs))) / 30


check("bound, D = 3 dB, 10 s", bound(3, 10), 0.0022, 0.00005)
check("bound, D = 1 dB, 10 s", bound(1, 10), 0.0061, 0.00005)
check("bound, D = 10 dB, 10 s", bound(10, 10), 0.0011, 0.00005)
check("bound, D = 1 dB, 1 s", bound(1, 1), 0.0192, 0.00005)
check("bound, D = 3 dB, 1 s", bound(3, 1), 0.0069, 0.00005)
check("bound, D = 10 dB, 1 s", bound(10, 1), 0.0035, 0.00005)

print(f"{sum(results)} of {len(results)} within tolerance; {len(results) - sum(results)} off")
