"""The noise floor of one harmonic read two ways, on blocks that hold a tone and white noise but no distortion:
the gateway's lobe sum (levelsweep.measure_point -> measure.spectrum, 7-term Blackman-Harris) and a coherent Hann
demodulation at k f (the method of the engine's fra_stepped_point). The mean reading in power over many blocks is the
floor; Eq. (113) of framework_plan.md predicts 10 log10(15 / 1.5) = 10.0 dB between them.
Run:  python harmonic_floor_check.py"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "frontend"))
from scm_client import levelsweep as LS  # noqa: E402

FS, T, F, A, SIGMA, TRIALS = 48000, 0.5, 1000.0, 0.1, 1e-4, 200
n = np.arange(int(FS * T))
w = 0.5 - 0.5 * np.cos(2 * np.pi * (n + 0.5) / len(n))  # Hann over the window
rng = np.random.default_rng(7)


def coherent(x, f):
    """Amplitude of the component at f by Hann-weighted demodulation, scaled so a sine of amplitude a reads a."""
    z = np.sum(w * x * np.exp(-2j * np.pi * f * n / FS))
    return 2.0 * abs(z) / np.sum(w)


lobe, coh = [], []
for _ in range(TRIALS):
    x = A * np.sin(2 * np.pi * F * n / FS) + SIGMA * rng.standard_normal(len(n))
    m = LS.measure_point(x, FS, F, 20.0, 20000.0)
    h3 = next(h["dbc"] for h in m["harmonics"] if h["n"] == 3)
    lobe.append(10 ** (h3 / 10))
    coh.append((coherent(x, 3 * F) / coherent(x, F)) ** 2)
lobe_db = 10 * math.log10(np.mean(lobe))
coh_db = 10 * math.log10(np.mean(coh))
bin_hz = FS / len(n)
expect_coh = 10 * math.log10(SIGMA ** 2 * 1.5 * bin_hz / (FS / 2) / (A ** 2 / 2))
expect_lobe = 10 * math.log10(SIGMA ** 2 * 15 * bin_hz / (FS / 2) / (A ** 2 / 2))
print(f"third harmonic, no distortion, {TRIALS} blocks of {T} s, noise {SIGMA} FS rms, tone {A} FS peak:")
print(f"  lobe sum (gateway)     mean {lobe_db:7.2f} dBc   expected from 15 bins of noise  {expect_lobe:7.2f} dBc")
print(f"  coherent Hann (engine) mean {coh_db:7.2f} dBc   expected from 1.5 bins of noise {expect_coh:7.2f} dBc")
print(f"  difference {lobe_db - coh_db:.2f} dB (Eq. 113: 10.00 dB)")
