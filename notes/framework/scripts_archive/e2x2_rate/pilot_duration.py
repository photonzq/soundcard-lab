"""Section 24.6. Offline fractional-delay fit for longer broadband pilots.

Run from any directory with NumPy. The integer peak and polarity are given.
This isolates the phase fit in the Python reference for delay_fraction.h.
No sound card, measured recording, or files written.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend"))
from scm_client.delta import phase_slope_fraction  # noqa: E402

FS = 192000
FRACTION = 0.30
TRIALS = 128


def trial_set(seconds):
    n = round(seconds * FS)
    rng = np.random.default_rng(20261213 + n)
    # 5 ms raised cosine at each end, as in the FRA. Apply the exact
    # fractional delay in the DFT domain, with a real Nyquist coefficient.
    ramp = round(0.005 * FS)
    edge = 0.5 - 0.5 * np.cos(np.pi * np.arange(ramp) / ramp)
    omega = 2 * np.pi * np.fft.rfftfreq(n)
    shift = np.exp(-1j * FRACTION * omega)
    shift[-1] = shift[-1].real
    echo = 1 + 0.12 * np.exp(-2j * omega)
    errors = []
    for _ in range(TRIALS):
        x = rng.uniform(-1, 1, n)
        x[:ramp] *= edge
        x[-ramp:] *= edge[::-1]
        X = np.fft.rfft(x)
        # Independent, zero-mean Gaussian noise at 20 dB nominal power SNR.
        noise = np.fft.rfft(rng.normal(0, np.sqrt(np.mean(x*x)) / 10, n))
        row = []
        for response in (shift, shift * echo):
            cross = X.conj() * (X * response + noise)
            estimate = phase_slope_fraction(cross, 0, n)
            if estimate is None:
                raise ValueError("Phase fit refused")
            row.append(estimate - FRACTION)
        errors.append(row)
    return np.array(errors)


if __name__ == "__main__":
    print("seconds, samples, mean error and sample SD in frames for delay only, then delay plus echo")
    for duration in (0.0875, 0.35, 0.7, 1.4):
        err = trial_set(duration)
        print(duration, round(duration * FS), *(f"{v:.8f}" for col in err.T
                                               for v in (np.mean(col), np.std(col, ddof=1))))
