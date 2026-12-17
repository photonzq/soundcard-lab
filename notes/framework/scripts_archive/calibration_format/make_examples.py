"""The two example files of calibration_file_format.md, written as the gateway writes them.

- example_impedance_set.json: a fixture calibration set (format soundcard-impedance-calibration, version 1), the
  present steps of the gateway check's reference data (gateway/checks/data/impedance_service.json, event 12, a
  simulated series fixture measured without an engine), shortened to three of its 21 frequencies (20 Hz, 632 Hz and
  20 kHz), named "example" with a comment that says so.
- example_calibration.json: a Calibration page file (format scm-calibration-1) built with the program's own
  calibration module (frontend/scm_client/calibration.py): output 1's factor from a DMM reading and the tone's peak
  (plan Eq. 77), input 1's factor from a DMM reading and the program's reading, and input 2 as a microphone channel,
  its SPL offset from the microphone's sensitivity and its factor (plan Eq. 79), its curve read from a short synthetic
  microphone file in REW's format and the equaliser the module designs for it at 48 kHz. The readings are made up
  for the example and the file says so in its note.

Both files are written with one space of indentation, ASCII only (other characters as \\u escapes), as the gateway's
writers do, the calibration file with LF line ends and the set with LF (the gateway uses CRLF for a saved set on
Windows only). Plain checks print the factors against their equations.

    python make_examples.py   (from this folder; writes ../../research_records/calibration_format/)
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
OUT = HERE.parent.parent / "research_records" / "calibration_format"
sys.path.insert(0, str(REPO / "frontend"))
from scm_client import calibration as cal  # noqa: E402  the program's calibration module

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference) / abs(reference) if reference else abs(value)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.9g}, reference {reference:.9g}, error {err:.2e}, "
          f"tolerance {tolerance:.0e}")


def write(path, obj):
    text = json.dumps(obj, indent=1, ensure_ascii=True)  # the gateway's py_dump and serialize_cal_file
    path.write_bytes(text.encode("ascii"))
    print(f"  wrote {path.relative_to(REPO).as_posix()} ({len(text)} bytes)")


def impedance_example():
    data = json.loads((REPO / "gateway/checks/data/impedance_service.json").read_text(encoding="utf-8"))
    s = data["events"][12]["current_set"]
    keep = (0, 10, 20)  # 20 Hz, 632 Hz, 20 kHz of the 21 log-spaced frequencies
    out = dict(s)
    out["name"] = "example"
    out["comment"] = ("shortened from gateway/checks/data/impedance_service.json (a simulated fixture, no engine): "
                      "3 of 21 frequencies")
    steps = {}
    for k, v in s["steps"].items():
        if v is None:
            steps[k] = None
            continue
        st = dict(v)
        for key in ("f", "re", "im", "coherence"):
            st[key] = [v[key][i] for i in keep]
        steps[k] = st
    out["steps"] = steps
    return out


def calibration_example():
    f = cal.new_file("example", 1000.0)
    f["created"] = "2026-12-16 10:00:00"
    f["note"] = "an example for calibration_file_format.md; the readings are made up"
    f["instruments"] = "true-rms DMM (example)"
    # output 1 (channel 0): the tone played at a peak of 0.5 FS (-6.02 dBFS), the DMM reads 0.3500 V rms
    a_fs, v_out = 0.5, 0.35
    k_out = cal.k_output(v_out, a_fs)
    check("K_out = sqrt(2) V_DMM / a (plan Eq. 77)", k_out, math.sqrt(2) * v_out / a_fs, 1e-12)
    cal.channel_entry(f["outputs"], 0, cal.OUTPUT_DEFAULTS).update(
        {"k_v_per_fs": k_out, "v_dmm": v_out, "a_fs": a_fs, "date": "2026-12-16 10:01:00"})
    # input 1 (channel 0): the DMM reads 0.3500 V rms across the input, the program reads 0.24 FS rms
    v_in, x_rms = 0.35, 0.24
    k_in = cal.k_input(v_in, x_rms)
    check("K_in = V_DMM / x_rms (plan Eq. 77)", k_in, v_in / x_rms, 1e-12)
    cal.channel_entry(f["inputs"], 0, cal.INPUT_DEFAULTS).update(
        {"k_v_per_fs": k_in, "v_dmm": v_in, "x_rms_fs": x_rms, "date": "2026-12-16 10:02:00"})
    # input 2 (channel 1): a microphone of 12.5 mV/Pa on an input of K = 1.25 V/FS, and its correction file
    k_mic, s_mic = 1.25, 0.0125
    l_fs = cal.fs_spl_from_sensitivity(k_mic, s_mic)
    check("L_FS = 20 log10((K/sqrt 2)/(S p0)) (plan Eq. 79)", l_fs,
          20 * math.log10((k_mic / math.sqrt(2)) / (s_mic * 20e-6)), 1e-12)
    # the microphone file without a sensitivity line: its L_FS comes from S and K above, as set_sensitivity sets it
    mic_text = "\n".join(["20 -1.5", "100 -0.2", "1000 0.0", "5000 0.8", "10000 2.0", "20000 -1.0", ""])
    curve = cal.read_curve(mic_text)
    design = cal.design_equaliser(curve["points"], 48000.0, f_cal=1000.0, range_rule="taper",
                                  boost_limit_db=None, tolerance_db=0.1)
    sos = [[float(x) for x in row] for row in design["sos"]]
    print(f"  equaliser: {len(sos)} sections, largest error {design['max_error_db']:.4f} dB within the curve's range")
    cal.channel_entry(f["inputs"], 1, cal.INPUT_DEFAULTS).update(
        {"k_v_per_fs": k_mic, "fs_spl_db": l_fs, "s_v_per_pa": s_mic, "date": "2026-12-16 10:03:00",
         "curve": {"source": "mic", "file": "example_mic.txt",
                   "points": [[float(p) for p in pt] for pt in curve["points"]],
                   "range_rule": "taper", "boost_limit_db": None,
                   "sensitivity_dbfs": curve["sensitivity_dbfs"], "sens_factor_db": curve["sens_factor_db"],
                   "sos": sos, "max_error_db": float(design["max_error_db"]), "fs": 48000.0}})
    cal.check_file(f)
    return f


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print("The impedance set")
    write(OUT / "example_impedance_set.json", impedance_example())
    print("The Calibration page's file")
    write(OUT / "example_calibration.json", calibration_example())
    print("\nFAILED: " + ", ".join(FAILED) if FAILED else "\nAll checks passed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
