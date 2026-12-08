"""Verify gated phase before and after logarithmic plot sampling using analytical impulses."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend"))
from scm_client.fra import ImpulseResponse


def impulse(rate=48000, peak=0):
    result = ImpulseResponse.__new__(ImpulseResponse)
    result.run, result.level_dbfs, result.low_hz, result.high_hz = 1, -24, 100, min(10000, rate / 2 - 10)
    result.sweep_s, result.tail_s = 1, 1
    result.first, result.end, result.peak, result.rate = -rate // 10, rate, peak, rate
    result.output, result.response, result.reference, result.excitation = 0, 0, -1, 0
    result.samples = np.zeros(result.end - result.first, dtype="<f4")
    result.samples[peak - result.first] = 1
    return result


def check_delay(ms):
    result = impulse(peak=round(ms * 48))
    for at_peak in (False, True):
        gate = result.gate(ms - 10, ms + 40, 1, at_peak)
        f, gain, wrapped = np.asarray(gate["rows"])
        phase = np.asarray(gate["unwrapped_phase_deg"])
        true = np.zeros_like(f) if at_peak else -0.36 * f * ms
        true += 360 * np.rint((wrapped[0] - true[0]) / 360)
        np.testing.assert_allclose(phase, true, rtol=0, atol=1e-8)
        np.testing.assert_allclose(gain, 0, rtol=0, atol=1e-8)
        np.testing.assert_allclose((phase - wrapped + 180) % 360 - 180, 0, rtol=0, atol=1e-8)


if __name__ == "__main__":
    for delay in (-25, 2, 40, 100, 500):
        check_delay(delay)
        print(f"{delay} ms: correct phase on the display grid in both reference modes")
    result = impulse(rate=4096)
    result.samples[4 - result.first] = 1
    gate = result.gate(-4, 10, 0, False)
    notch = gate["rows"][0].index(512)
    assert gate["rows"][2][notch] is None and gate["unwrapped_phase_deg"][notch] is None
    print("Exact spectral null: phase is undefined on both grids")
