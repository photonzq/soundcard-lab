"""How much of the analysis band option D would shade (fra_impulse_review.md, the design of B and D): for a unity
loopback in the model of band_edge_cases.py, the frequencies at each end of the default band 100 Hz to 10 kHz where the
gate's own error exceeds a threshold, for the default gate (5 ms before the peak, 50 ms after, 1 ms tapers), with the
excitation as now and with it widened as option B would. Run with no argument; a few seconds."""
import numpy as np

from band_edge_cases import B_sweep, M, fs, rise

A = (100, 10000)


def extent(ex, pre_ms=5, post_ms=50, taper_ms=1):
    lo, hi = int(np.ceil(A[0] * M / fs)), int(np.floor(A[1] * M / fs))
    bins = np.unique(np.rint(np.geomspace(lo, hi, 1800)).astype(int))
    lag = np.arange(int(-pre_ms * 48), int(post_ms * 48))
    w = rise((np.minimum(lag - lag[0], lag[-1] - lag) + 0.5) / (48 * taper_ms))
    gated = np.zeros(M)
    gated[lag] = np.fft.irfft(B_sweep(*ex))[lag].astype('float32') * w
    H = np.fft.rfft(gated)[bins]
    f = bins * fs / M
    db, deg = 20 * np.log10(abs(H)), np.angle(H, deg=True)
    out = []
    for tdb, tdeg in ((0.1, 1.0), (0.5, 5.0), (1.0, 10.0)):
        bad = (abs(db) > tdb) | (abs(deg) > tdeg)
        low = f[bad & (f < 1000)]
        high = f[bad & (f > 1000)]
        lo_txt = f"up to {low.max():.1f} Hz" if low.size else "none at the bottom"
        hi_txt = f"from {high.min():.1f} Hz" if high.size else "none at the top"
        out.append(f"{tdb} dB / {tdeg:g} deg: shaded {lo_txt}, {hi_txt}")
    return out


for label, ex, pre in (("excitation 100 Hz to 10 kHz (as now), 5 ms before the peak", A, 5),
                       ("excitation 50 Hz to 14 kHz (option B), 5 ms before the peak", (50, 14000), 5),
                       ("excitation 50 Hz to 14 kHz (option B), 20 ms before the peak", (50, 14000), 20),
                       ("excitation 100 Hz to 10 kHz (as now), 20 ms before the peak", A, 20)):
    print(label)
    for line in extent(ex, pre_ms=pre):
        print("   ", line)
