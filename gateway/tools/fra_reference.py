"""Reference values for the compiled gateway's FRA part (gateway/checks/fra_check.cpp), from the Python code it ports:
frontend/scm_client/fra.py (ImpulseResponse.gate, ImpulseResponse.wav, smooth_fractional_octave) and frontend/gateway.py
(_thd_follows, _renormalize, _gate_divide).

Writes gateway/checks/data/fra_calc.json.

    python gateway/tools/fra_reference.py"""
import base64
import json
import math
import struct
import sys
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
import gateway as GW  # noqa: E402
from scm_client import fra as FRA  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"


def make_impulse(samples, rate=48000, first=-240, peak=48, low_hz=20.0, high_hz=20000.0, run=7):
    raw = bytearray(256)
    FRA.IMPULSE_INFO.pack_into(raw, 152, run, -12.0, low_hz, high_hz, 2.0, 0.5, first, peak, 0, 0, -1, 0)
    res = types.SimpleNamespace(raw=bytes(raw), sample_rate=float(rate),
                                values=np.asarray(samples, dtype=np.float32)[None, :])
    return FRA.ImpulseResponse(res)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rate = 48000
    n = 4096
    first = -240
    peak = 48
    # Synthetic impulse: damped resonant burst at `peak` plus a secondary reflection at peak + 120.
    t = np.arange(n, dtype=np.float64) + first
    ir = np.zeros(n, dtype=np.float64)
    k0 = peak - first
    tau = np.arange(n - k0, dtype=np.float64) / rate
    ir[k0:] = np.exp(-tau / 0.004) * np.cos(2 * np.pi * 1200.0 * tau)
    k1 = k0 + 120
    tau1 = np.arange(n - k1, dtype=np.float64) / rate
    ir[k1:] += 0.35 * np.exp(-tau1 / 0.006) * np.cos(2 * np.pi * 2700.0 * tau1 + 0.4)
    samples = ir.astype(np.float32)

    imp = make_impulse(samples, rate=rate, first=first, peak=peak)

    # Gate at reference origin and at peak.
    g_ref = imp.gate(-2.0, 20.0, 1.0, False)
    g_peak = imp.gate(-2.0, 20.0, 1.0, True)
    # Gate not containing peak (centre = start + n // 2).
    g_late = imp.gate(2.0, 22.0, 0.5, False)

    # Gate errors.
    gate_errors = []
    for name, args in [
        ("nan", (float("nan"), 10.0, 1.0, False)),
        ("outside", (-100.0, 10.0, 1.0, False)),
        ("inverted", (10.0, 5.0, 1.0, False)),
        ("too_short", (0.0, 0.2, 0.0, False)),
        ("taper_too_big", (0.0, 2.0, 1.5, False)),
    ]:
        try:
            imp.gate(*args)
            err = ""
        except ValueError as e:
            err = str(e)
        gate_errors.append({"name": name, "args": [None if not math.isfinite(x) else x for x in args[:3]],
                            "at_peak": args[3], "error": err})

    # _gate_divide with a real 2nd-order Butterworth high-pass at 80 Hz.
    fcfg = IF.normalize({"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 80.0},
                         "lowpass": {"on": False}})
    fdes = IF.design(fcfg, rate)
    ratio = lambda f: IF.response(fdes, np.atleast_1d(np.asarray(f, dtype=float)), rate)
    g_div = GW._gate_divide(g_ref, ratio)

    # _thd_follows and _renormalize on synthetic 10-row stepped-sine result.
    f_step = np.array([100.0, 500.0, 1000.0, 5000.0, 10000.0], dtype=float)
    measured = np.array([
        f_step,
        [-1.0, -0.5, 0.0, -2.0, -6.0],
        [10.0, -20.0, 0.0, -45.0, -170.0],
        [-0.9, -0.4, 0.1, -1.9, -5.8],
        [11.0, -19.0, 1.0, -44.0, 175.0],
        [0.99, 0.995, 1.0, 0.98, 0.95],
        [-50.0, -55.0, -60.0, -58.0, float("nan")],
        [-54.0, -60.0, -65.0, -60.0, float("nan")],
        [-58.0, -62.0, -66.0, -65.0, float("nan")],
        [-65.0, -70.0, -75.0, float("nan"), float("nan")],
    ], dtype=float)
    corrected = measured.copy()
    corrected[7] += np.array([3.0, 2.0, 1.0, -2.0, 0.0])
    corrected[8] += np.array([1.5, -1.0, 0.5, 0.0, 0.0])
    thd_out = GW._thd_follows(measured, corrected)

    h1k = complex(0.7, -0.5)
    renorm_out = GW._renormalize(measured, h1k)

    # smooth_fractional_octave.
    sm_f = np.geomspace(20.0, 20000.0, 200)
    sm_db = 10.0 * np.exp(-0.5 * (np.log2(sm_f / 1000.0) / 0.03) ** 2) - 2.0 * np.sin(np.log2(sm_f / 20.0) * 5.0)
    sm_db[100] = float("nan")
    sm_3 = FRA.smooth_fractional_octave(sm_f, sm_db, 3.0)
    sm_12 = FRA.smooth_fractional_octave(sm_f, sm_db, 12.0)

    def clean(arr):
        return [None if (v is None or not math.isfinite(float(v))) else float(v) for v in arr]

    def clean2d(arr):
        return [clean(r) for r in arr]

    payload = {
        "impulse": {
            "run": imp.run, "rate": imp.rate, "first": imp.first, "peak": imp.peak,
            "low_hz": imp.low_hz, "high_hz": imp.high_hz,
            "samples_f32_b64": base64.b64encode(samples.tobytes()).decode("ascii"),
            "wav_b64": base64.b64encode(imp.wav()).decode("ascii"),
            "message": imp.message(),
        },
        "gate_ref": g_ref,
        "gate_peak": g_peak,
        "gate_late": g_late,
        "gate_errors": gate_errors,
        "gate_divide": {"hp_corner_hz": 80.0, "hp_order": 2, "result": g_div},
        "thd_follows": {"measured": clean2d(measured), "corrected_in": clean2d(corrected), "out": clean2d(thd_out)},
        "renormalize": {"in": clean2d(measured), "h1k_re": h1k.real, "h1k_im": h1k.imag, "out": clean2d(renorm_out)},
        "smooth": {"f": clean(sm_f), "db": clean(sm_db), "s3": clean(sm_3), "s12": clean(sm_12)},
    }

    dst = OUT / "fra_calc.json"
    dst.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
    print(f"wrote {dst} ({dst.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
