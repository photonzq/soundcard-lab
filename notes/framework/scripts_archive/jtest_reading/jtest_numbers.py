"""Numbers of the plan's section on reading the J-test (framework_plan.md, Section 87): the J-test's lines beside the
tone relative to the tone (Eq. 187 of Section 48.3, as dBc), the floor per bin of an input whose noise is white over
20 kHz at a dynamic range D (a case, not a measured device), the jitter that floor can resolve (Eq. 188), and the
leakage of the high-level tone at the nearest J-test line for the 7-term Blackman-Harris window and HFT144D with the
engine's coefficients (framework_plan.md, Table 123).

Run: python jtest_numbers.py   (prints everything; no files written)
"""
import numpy as np

# Eq. (187): the high-level tone and the LSB square wave's odd harmonic k, dBFS as a sine's peak
def tone_dbfs():
    return 20 * np.log10(np.sqrt(2) / 2)


def line_dbfs(k, bits, P=192):
    a = 2.0 ** (-bits)
    return 20 * np.log10(4 * a / (P * np.sin(np.pi * k / P)))


print("Lines relative to the tone (dBc), Eq. (187) minus the tone's -3.0103 dBFS")
for k in (1, 3, 33, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61, 63):
    print(f"  k = {k:2d}: 16 bit {line_dbfs(k, 16) - tone_dbfs():8.2f} dBc, 24 bit {line_dbfs(k, 24) - tone_dbfs():8.2f} dBc")

# the floor per bin: noise density N0 = -D - 10 log10(B) dBFS/Hz for white noise over B; per bin + 10 log10(ENBW in Hz)
B = 20000.0
NENBW = {"blackmanharris7": 2.6319050, "hft144d": 4.5386048}
print("\nFloor per bin (dBFS) = -D - 10 log10(B) + 10 log10(NENBW fs / N), B = 20 kHz")
rows = []
for D in (110.0, 120.0):
    n0 = -D - 10 * np.log10(B)
    for fs in (44100.0, 48000.0):
        for N in (65536, 262144):
            for w, nb in NENBW.items():
                enbw_hz = nb * fs / N
                floor = n0 + 10 * np.log10(enbw_hz)
                rows.append((D, fs, N, w, n0, enbw_hz, floor))
                print(f"  D {D:.0f} dB, fs {fs:.0f}, N {N}, {w:15s}: N0 {n0:7.2f} dBFS/Hz, ENBW {enbw_hz:6.3f} Hz, "
                      f"floor {floor:8.2f} dBFS per bin")

# Eq. (188): R_j = 20 log10(J w_i / 4), so a sideband at the floor (relative to the tone) bounds J
print("\nJitter at the floor, Eq. (188): J = 4 10^(R/20) / (2 pi fs/4), R = floor - tone (dBc)")
for D, fs, N, w, n0, enbw_hz, floor in rows:
    if w != "blackmanharris7":
        continue
    R = floor - tone_dbfs()
    J = 4 * 10 ** (R / 20) / (2 * np.pi * fs / 4)
    print(f"  D {D:.0f} dB, fs {fs:.0f}, N {N}: R {R:8.2f} dBc, J {J * 1e12:7.3f} ps peak to peak")

# the 16- and 24-bit lines beside the tone against the floor (k = 47, 49) at D = 120 dB, 48 kHz
print("\nLines k = 47 and 49 (dBFS) against the floor at D = 120 dB, 48 kHz, 7-term window")
for bits in (16, 24):
    for N in (65536, 262144):
        floor = (-120 - 10 * np.log10(B)) + 10 * np.log10(NENBW["blackmanharris7"] * 48000 / N)
        for k in (47, 49):
            print(f"  {bits} bit, N {N}, k {k}: line {line_dbfs(k, bits):8.2f} dBFS, above the floor by "
                  f"{line_dbfs(k, bits) - floor:7.2f} dB")

# the leakage of the tone at the nearest line, offset fs/192 = N/192 bins, from the windows' coefficients
COEF = {
    "blackmanharris7": [0.27105140069342, -0.43329793923448, 0.21812299954311, -0.06592544638803,
                        0.01081174209837, -0.00077658482522, 0.00001388721735],
    "hft144d": [1, -1.96760033, 1.57983607, -0.81123644, 0.22583558, -0.02773848, 0.00090360],
}


def window_response_db(coef, N, offset_bins):
    """|W(v)| / |W(0)| in dB at v bins from the peak: the transform of the window as the engine builds it,
    w[n] = sum_k a_k cos(2 pi k n / N) for n = 0 .. N - 1 (the coefficients with their signs), summed directly."""
    n = np.arange(N)
    w = sum(a * np.cos(2 * np.pi * k * n / N) for k, a in enumerate(coef))
    W0 = abs(w.sum())
    Wv = abs(np.sum(w * np.exp(-2j * np.pi * offset_bins * n / N)))
    return 20 * np.log10(max(Wv, 1e-300) / W0)


print("\nThe tone's leakage at the nearest J-test line (offset N/192 bins), relative to the tone")
for N in (16384, 65536):
    off = N / 192
    for w, c in COEF.items():
        print(f"  N {N} ({off:.1f} bins), {w:15s}: {window_response_db(c, N, off):8.1f} dB")
