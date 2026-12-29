"""The THD+N floor that the analysis sets for a pure tone through HFT144D, the main page's default window, for the
manual's table tbl:dist-floor (Chapter 21), which the design log's Table 32 gives for five other windows only.

The estimator is the design log's (scripts_archive/distortion_floor.py, thdn_floor_db, P21): the power spectrum of
one windowed record of N = 65 536 frames at 48 kHz, a unit cosine near 1 kHz at a given distance from a bin centre;
the fundamental is the power in the bins within m of the tone, and THD+N the power of every other bin in 20 Hz to
20 kHz over it. The rows of the rectangular and the 7-term Blackman-Harris windows are recomputed first and compared
with Table 32 (-16.3 and -169.1 dB at the distance of 100 ppm, -7.7 and -161.5 dB at half a bin), so that the HFT144D
row comes from the same estimator. Each line prints the value, the reference, the error and the tolerance.
Usage: python ch21_floor_hft144d.py
"""
import numpy as np
from scipy.signal import windows

FS = 48_000.0  # P21, Table 32's conditions
N = 65_536
F_TONE = 1_000.0
BAND = (20.0, 20_000.0)
DELTA_100PPM = F_TONE * 100e-6 / (FS / N)  # Eq. 23 of the design log: 0.1365 bins

# The 7-term Blackman-Harris coefficients as the engine holds them (Kapitanov, blackman_harris_win, README lines
# 45-51; the design log's [D9]), and HFT144D's (Heinzel, Rudiger and Schilling 2002, Section D.3.5, Eq. 178, p. 47).
BH7 = [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837,
       0.00077658482522, 0.00001388721735]
HFT144D = [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]


def thdn_floor_db(win, m, delta):
    """The design log's estimator (distortion_floor.py, thdn_floor_db), unchanged."""
    df = FS / N
    k0 = round(F_TONE / df)
    k = np.arange(N)
    x = np.cos(2 * np.pi * (k0 + delta) * k / N + 0.3)
    p = np.abs(np.fft.rfft(win * x)) ** 2
    lo, hi = int(np.ceil(BAND[0] / df)), int(np.floor(BAND[1] / df))
    lobe = np.zeros(len(p), bool)
    centre = k0 + int(np.round(delta))
    lobe[max(centre - m, 0):centre + m + 1] = True
    band = np.zeros(len(p), bool)
    band[lo:hi + 1] = True
    return 10 * np.log10(max(p[band & ~lobe].sum(), 1e-300) / p[lobe].sum())


def show(name, value, reference, tol):
    print(f"{name}: value {value:.2f} dB, reference {reference:.1f} dB, error {value - reference:+.3f} dB, "
          f"tolerance {tol} dB")


rect = np.ones(N)
bh7 = windows.general_cosine(N, BH7, sym=False)  # scipy applies the alternating signs (-1)^k itself
hft = windows.general_cosine(N, HFT144D, sym=False)
show("rectangular, 100 ppm", thdn_floor_db(rect, 1, DELTA_100PPM), -16.3, 0.05)
show("rectangular, half a bin", thdn_floor_db(rect, 1, 0.5), -7.7, 0.05)
show("7-term Blackman-Harris, 100 ppm", thdn_floor_db(bh7, 7, DELTA_100PPM), -169.1, 0.05)
show("7-term Blackman-Harris, half a bin", thdn_floor_db(bh7, 7, 0.5), -161.5, 0.05)
for d in (0.0, DELTA_100PPM, 0.5):
    print(f"HFT144D (m = 7), {d:.4f} bins from a bin centre: {thdn_floor_db(hft, 7, d):.1f} dB")
