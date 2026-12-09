"""Checks of the FRA's corrections for a measurement on the filtered input (interfaces.md, Section 20.4) in the gateway,
without the engine or a browser: a flat device measured through a known filter comes out flat, also normalized at
1 kHz; the THD row follows the corrected harmonics with the 5th as measured; the gated spectrum of an impulse measured
on the filtered input is divided by the filter's response as it was when the impulse arrived. Each check prints its
value, the reference, the error and the tolerance.

    python frontend/checks/fra_filtered_check.py
"""
import math
import sys
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


FS = 48000.0
gw = gateway.Gateway(30.0)
gw.filt_fs = FS
gw.filt_design = {0: IF.design({"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 2000.0}}, FS)}
f = np.array([100.0, 300.0, 1000.0, 3000.0, 10000.0])
hf = IF.response(gw.filt_design[0], f, FS)


def rows_of(h, thd=None, hd=None):
    """An FRA result's ten rows for a single-channel response h at f, with THD and HD2 to HD4 in dB if given."""
    rows = np.full((10, f.size), np.nan)
    rows[0] = f
    rows[1] = 20 * np.log10(np.abs(h))
    rows[2] = np.degrees(np.angle(h))
    if thd is not None:
        rows[6] = thd
        rows[7:10] = hd
    return rows


print("a flat device on the filtered input, generator reference")
out = gw._fra_unfilter(rows_of(hf), 0, -1, False)
check("gain after the correction, largest deviation from 0 dB", float(np.max(np.abs(out[1]))), 0.0, 1e-9)
check("phase after the correction, largest deviation from 0 degrees", float(np.max(np.abs(out[2]))), 0.0, 1e-9)

print("the same, normalized at 1 kHz (the result is H / H(1 kHz))")
h1k = IF.response(gw.filt_design[0], np.array([1000.0]), FS)[0]
out = gw._fra_unfilter(rows_of(hf / h1k), 0, -1, True)
check("gain after the correction, largest deviation from 0 dB", float(np.max(np.abs(out[1]))), 0.0, 1e-9)
check("the 1 kHz point stays at 0 dB", float(out[1][2]), 0.0, 1e-9)
check("phase after the correction, largest deviation from 0 degrees", float(np.max(np.abs(out[2]))), 0.0, 1e-9)
unnorm = gw._fra_unfilter(rows_of(hf / h1k), 0, -1, False)
print(f"  (without the normalization's share the 1 kHz point would read {unnorm[1][2]:.3f} dB)")

print("the THD row follows the corrected harmonics; the 5th stays as measured")
r2, r3, r4, r5 = 0.01, 0.003, 0.001, 0.002  # measured harmonic ratios
thd = 10 * math.log10(r2 ** 2 + r3 ** 2 + r4 ** 2 + r5 ** 2)
hd = np.array([[20 * math.log10(r)] * f.size for r in (r2, r3, r4)])
measured = rows_of(hf, thd, hd)
corrected = gw._fra_unfilter(measured, 0, -1, False)
followed = gateway._thd_follows(measured, corrected)
c = [10 ** (corrected[k][0] / 20) for k in (7, 8, 9)]
ref = 10 * math.log10(c[0] ** 2 + c[1] ** 2 + c[2] ** 2 + r5 ** 2)
check("THD at 100 Hz from the corrected 2nd to 4th and the measured 5th (dB)", float(followed[6][0]), ref, 1e-9)
check("the uncorrected THD differed (dB, 1 = yes)", float(abs(thd - ref) > 1.0), 1.0, 0)
check("a result with no correction keeps its THD (dB)", float(gateway._thd_follows(measured, measured)[6][0]), thd, 1e-12)

print("an impulse on the filtered input: the gated spectrum divided by the filter as it was")
ratio = gw._filter_ratio(0, -1)
gw.filt_design = {}  # a later change of the filter does not change the frozen ratio
gate = {"rows": [f.tolist(), (20 * np.log10(np.abs(hf))).tolist(), np.degrees(np.angle(hf)).tolist()],
        "unwrapped_phase_deg": np.degrees(np.angle(hf)).tolist()}
g = gateway._gate_divide(gate, ratio)
check("gated gain after the division, largest deviation from 0 dB", float(np.max(np.abs(g["rows"][1]))), 0.0, 1e-9)
check("gated phase after the division, largest deviation from 0 degrees", float(np.max(np.abs(g["rows"][2]))), 0.0, 1e-9)
check("unwrapped phase after the division, largest deviation", float(np.max(np.abs(g["unwrapped_phase_deg"]))), 0.0, 1e-9)

print("_renormalize: a correction's value at 1 kHz divides out")
h = np.exp(1j * 0.3) * 2.0
r = gateway._renormalize(rows_of(np.full(f.size, h)), h)
check("gain after dividing by the 1 kHz value (dB)", float(np.max(np.abs(r[1]))), 0.0, 1e-9)
check("phase after it (degrees)", float(np.max(np.abs(r[2]))), 0.0, 1e-9)

print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
sys.exit(1 if FAILED else 0)
