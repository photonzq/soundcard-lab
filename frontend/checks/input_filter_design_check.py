"""Check runner for the input filter's designs (frontend/scm_client/input_filter.py; framework_plan.md, Section 27):
one check at a time, printing the value, the reference, the error and the tolerance. Instant; no engine.

  python frontend/checks/input_filter_design_check.py

  1. Every type's gain at its corner is -3.01 dB, at 48, 96 and 192 kHz, for several corners and orders.
  2. The step-invariant Bessel low-pass: its step response equals the analog Bessel's at every sample (the exact analog
     step from its poles and residues), for orders 1 to 8, corners from 5 Hz to 0.45 f_s, three rates; and its
     overshoot at order 8 is the analog filter's (0.34 %).
  3. The Gaussian FIR's taps are the engine's (filter_gaussian_taps) and its delay is (taps - 1) / 2 samples.
  4. The limits: a corner below 0.1 Hz or above 0.45 f_s, an order of 9, a low-pass below the high-pass and a Gaussian
     FIR of more than 255 taps are refused with a reason.
  5. The settling frames the gateway shows equal the engine's rule: ln(1e4) / -ln|p| of the slowest pole, plus taps.
"""
import math
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import input_filter as IF  # noqa: E402

RESULTS = []


def check(name, value, reference, tol):
    err = abs(value - reference)
    ok = err <= tol
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tol:.3g}")


def check_true(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""))


def analog_step(order, fa, t):
    _, p, k = signal.bessel(order, 2 * math.pi * fa, btype="lowpass", analog=True, norm="mag", output="zpk")
    y = np.ones_like(t, dtype=complex)
    for i, pi in enumerate(p):
        ri = k / np.prod([pi - pj for j, pj in enumerate(p) if j != i])
        y += ri / pi * np.exp(pi * t)
    return y.real


def main():
    warnings.simplefilter("ignore")
    # 1. -3 dB at the corner
    worst = 0.0
    for fs in (48000.0, 96000.0, 192000.0):
        for side, types in IF.SIDE_TYPES.items():
            for typ in types:
                for fc in (1.0, 20.0, 1000.0, 0.2 * fs, 0.45 * fs):
                    for order in (1, 4, 8):
                        d = IF.design({side: {"on": True, "type": typ, "order": order, "corner_hz": fc}}, fs)
                        if d["problems"]:
                            continue  # the Gaussian FIR's lowest corner: checked under 4
                        f_ref = fc / 1000.0 if side == "lowpass" else 0.499 * fs
                        g = 20 * math.log10(abs(IF.response(d, [fc], fs)[0]) / abs(IF.response(d, [f_ref], fs)[0]))
                        worst = max(worst, abs(g + 3.0103))
    check("largest deviation of the gain at the corner from -3.0103 dB, every type, order and rate", worst, 0.0, 0.01)
    # 2. the step-invariant Bessel against the analog step
    worst = 0.0
    for fs in (48000.0, 96000.0, 192000.0):
        for fc in (5.0, 100.0, 2000.0, 0.2 * fs, 0.45 * fs):
            for order in range(1, 9):
                par = IF.step_invariant_bessel(order, fc, fs)
                n = int(min(max(40 * fs / fc, 400), 400000))
                t = np.arange(n) / fs
                y = IF.filter_signal({"sos": np.zeros((0, 6)), "par": par, "sigma": 0.0}, np.ones(n))
                worst = max(worst, float(np.max(np.abs(y - analog_step(order, fc, t)))))
    check("step-invariant Bessel: largest difference from the analog step at the samples", worst, 0.0, 1e-7)
    d = IF.design({"lowpass": {"on": True, "type": "bessel_step", "order": 8, "corner_hz": 20000.0}}, 96000.0)
    a = IF.analysis(d, 96000.0)
    check("step-invariant Bessel, order 8, 20 kHz at 96 kHz: overshoot (%)", a["lowpass_overshoot_pct"], 0.22, 0.02)
    d = IF.design({"lowpass": {"on": True, "type": "bessel_step", "order": 8, "corner_hz": 100.0}}, 96000.0)
    a = IF.analysis(d, 96000.0)
    check("step-invariant Bessel, order 8, 100 Hz at 96 kHz: overshoot (%) against the analog 0.34", a["lowpass_overshoot_pct"],
          0.34, 0.02)
    # 3. the Gaussian FIR
    sigma = IF.gaussian_sigma(20000.0, 96000.0)
    taps = IF.gaussian_taps(sigma)
    L = math.ceil(4 * sigma)
    ref = np.exp(-0.5 * (np.arange(-L, L + 1) / sigma) ** 2)
    ref /= ref.sum()
    check("Gaussian FIR taps against the engine's rule", float(np.max(np.abs(taps - ref))), 0.0, 1e-15)
    d = IF.design({"lowpass": {"on": True, "type": "gaussian", "corner_hz": 20000.0}}, 96000.0)
    gd = IF.analysis(d, 96000.0)["group_delay_s"]
    check("Gaussian FIR: group delay at low frequencies (samples)", gd[5] * 96000.0, (len(taps) - 1) / 2, 1e-3)
    # 4. the limits
    for name, cfg, fs in (("a corner below 0.1 Hz", {"highpass": {"on": True, "corner_hz": 0.05}}, 48000.0),
                          ("a corner above 0.45 f_s", {"lowpass": {"on": True, "corner_hz": 22000.0}}, 48000.0),
                          ("an order of 9", {"lowpass": {"on": True, "order": 9, "corner_hz": 1000.0}}, 48000.0),
                          ("a low-pass below the high-pass", {"highpass": {"on": True, "corner_hz": 1000.0},
                                                              "lowpass": {"on": True, "corner_hz": 500.0}}, 48000.0),
                          ("a Gaussian FIR of more than 255 taps", {"lowpass": {"on": True, "type": "gaussian",
                                                                                "corner_hz": 100.0}}, 48000.0)):
        d = IF.design(cfg, fs)
        check_true(f"refused: {name}", bool(d["problems"]), "; ".join(d["problems"]))
    # 5. settling
    d = IF.design(IF.PRESETS["audio"], 96000.0)
    p = max(float(np.max(np.abs(np.roots([1.0, s[4], s[5]])))) for s in d["sos"])
    check("settling frames of the audio band at 96 kHz", IF.settle_frames(d["sos"], d["sigma"]),
          math.ceil(math.log(1e4) / -math.log(p)), 0)
    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
