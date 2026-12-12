"""Generate reference test data for the C++ calibration port from frontend/scm_client/calibration.py."""
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))

from scm_client import calibration as C


REW_EXAMPLE = """SPL Meter Calibration data
20 -15.38
50 -3.69
100 -1.34
200 -0.62
500 -0.26
1000 0.0
2000 1.80
5000 3.95
10000 -0.71
20000 -6.28
"""

SMOOTH_PTS = [
    [20.0, -2.0], [50.0, -0.6], [100.0, -0.15], [1000.0, 0.4],
    [5000.0, 1.2], [10000.0, 3.0], [15000.0, 2.0], [20000.0, -1.0],
]


def main():
    fs = 48000.0
    data = {}

    # 1. Conversions
    data["conversions"] = {
        "dbv_1": C.dbv_offset(1.0),
        "dbu_1": C.dbu_offset(1.0),
        "dbv_2p5": C.dbv_offset(2.5),
        "k_output": C.k_output(0.5, 0.5),
        "k_input": C.k_input(0.5, 0.25),
        "fs_spl_cal": C.fs_spl_from_calibrator(94.0, -36.99),
        "fs_spl_sens": C.fs_spl_from_sensitivity(1.0, 0.01),
    }

    # 2. Biquads and their responses
    f_eval = [0.01, 1.0, 200.0, 1000.0, 8000.0, 0.45 * fs, fs / 2.0]
    bq_cases = []
    for kind, f0, g, q in [
        ("peak", 1000.0, 6.0, 1.0),
        ("low_shelf", 200.0, -4.0, 0.707),
        ("high_shelf", 8000.0, 3.0, 0.707),
    ]:
        sos = C.biquad(kind, f0, g, q, fs)
        h = C.response([sos], f_eval, fs)
        bq_cases.append({
            "kind": kind, "f0": f0, "gain_db": g, "q": q, "fs": fs,
            "sos": [float(x) for x in sos],
            "f_eval": f_eval,
            "h_re": [float(z.real) for z in h],
            "h_im": [float(z.imag) for z in h],
            "max_pole": float(C.max_pole_radius([sos])),
        })
    data["biquads"] = bq_cases

    # 3. Curve reading & writing
    curve_texts = [
        ("rew", REW_EXAMPLE),
        ("commas_phase", "* comment\n20, -1.5, 3\n1000, 0, 0\n"),
        ("tabs", '" quoted header\n20\t-1.5\n1000\t0\n'),
        ("semicolons", "# hash comment\n20;-1,5\n1000;0\n"),
        ("sens_line", "Sensitivity -12.34 dBFS\n20 0\n1000 0\n"),
        ("sens_factor", '"Sens Factor =1.2345dB, SERNO: 7001234"\n20 0\n1000 0\n'),
    ]
    curves_out = []
    for name, txt in curve_texts:
        got = C.read_curve(txt)
        curves_out.append({"name": name, "text": txt, "result": got})
    data["curves"] = curves_out

    bad_curves = []
    for name, txt in [
        ("one_point", "20 0\n"),
        ("falling", "1000 0\n20 1\n"),
        ("zero_hz", "0 0\n1000 0\n"),
    ]:
        try:
            C.read_curve(txt)
        except ValueError as e:
            bad_curves.append({"name": name, "text": txt, "error": str(e)})
    data["bad_curves"] = bad_curves

    data["write_curve_2col"] = C.write_curve([[20.0, -1.5], [1000.0, 0.0]], "input 1 curve, csv")
    data["write_curve_3col"] = C.write_curve([[20.0, -1.5, 3.0], [1000.0, 0.0, 0.0]], "input 1 curve, loopback")

    # 4. Factor & SPL CSV
    fac_csv = "kind,channel,fs_sine_vrms,f_cal_hz,note\ninput,0,9.752,1000,bench\noutput,1,1.5,1000,\"with, comma\"\n"
    data["factors_csv"] = {
        "text": fac_csv,
        "rows": C.read_factors(fac_csv),
        "written": C.write_rows(C.FACTOR_COLUMNS, [{"kind": "output", "channel": 1, "k_v_per_fs": 2.5, "f_cal_hz": 1000.0}]),
    }
    spl_csv = "channel,fs_spl_db,l_cal_db,f_cal_hz,reference,date,note\n0,130.99,94,1000,pist,2026-01-01,ok\n"
    data["spl_csv"] = {
        "text": spl_csv,
        "rows": C.read_spl(spl_csv),
        "written": C.write_rows(C.SPL_COLUMNS, C.read_spl(spl_csv)),
    }

    # 5. Equaliser target
    f_t = [5.0, 15.0, 20.0, 100.0, 1000.0, 10000.0, 20000.0, 25000.0, 100000.0]
    data["target"] = {
        "points": SMOOTH_PTS,
        "f": f_t,
        "f_cal": 1000.0,
        "taper": [float(x) for x in C.target_db(SMOOTH_PTS, f_t, 1000.0, "taper", None)],
        "hold": [float(x) for x in C.target_db(SMOOTH_PTS, f_t, 1000.0, "hold", None)],
        "hold_cap1": [float(x) for x in C.target_db(SMOOTH_PTS, f_t, 1000.0, "hold", 1.0)],
    }

    out_path = ROOT / "gateway" / "checks" / "data" / "calibration_calc.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
