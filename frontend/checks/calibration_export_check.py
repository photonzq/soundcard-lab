"""Checks of the physical units in the exported traces (scm_client/calexport.py; interfaces.md, Section 22.6), through a
stand-in calibration with input 1 at K = 2 V/FS and L_FS = 120 dB SPL, input 2 without factors and output 1 at
K = 1.5 V/FS: the scope's V and Pa columns, the spectrum's dBV, dBu and dB SPL columns with the stand-in for a value
that is not positive kept, the meters' table rows, the frequency response in V/V and Pa/V, the lock-in's X and Y in
V rms through a complex factor, and the CSV text naming the calibration. Each check prints its value, the reference,
the error and the tolerance.

    python frontend/checks/calibration_export_check.py"""
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import calexport as CX  # noqa: E402
from scm_client import datafiles as DF  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


class StandIn:
    """The parts of CalibrationService that calexport reads."""

    def __init__(self, cal_factor=None):
        self.cal = {"name": "bench", "f_cal_hz": 1000.0,
                    "inputs": [{"channel": 0, "k_v_per_fs": 2.0, "fs_spl_db": 120.0},
                               {"channel": 1, "k_v_per_fs": None, "fs_spl_db": None}],
                    "outputs": [{"channel": 0, "k_v_per_fs": 1.5}]}
        self.gw = SimpleNamespace(lockin=SimpleNamespace(snapshot={"demods": [
            {"x": 0.1, "y": 0.0, "cal": cal_factor}, {"x": 0.2, "y": 0.1, "cal": None}]}))

    def k(self, kind, ch):
        for e in self.cal["outputs" if kind == "output" else "inputs"]:
            if e["channel"] == ch:
                return e.get("k_v_per_fs")
        return None

    def fs_spl(self, ch):
        for e in self.cal["inputs"]:
            if e["channel"] == ch:
                return e.get("fs_spl_db")
        return None

    def volume_status(self):
        return False, "Windows' volume differs"

    def compensation_on(self):
        return False


def main():
    cal = StandIn()
    dbv = 20 * math.log10(2.0 / math.sqrt(2))  # +3.0103 dB for K = 2 V/FS (Eq. 76)

    print("Scope: a sample of 0.5 FS on input 1")
    t = {"kind": "time", "title": "Scope", "unit": "FS", "x0": 0.0, "dx": 1e-3, "columns": ["ch1", "ch2"],
         "values": np.array([[0.5, -0.25], [0.1, 0.1]]), "info": {}}
    CX.annotate(cal, "scope", t)
    check("columns added (ch1_V, ch1_Pa; none for ch2)", len(t["columns"]), 4, 0)
    check("ch1_V = 0.5 x 2", t["values"][t["columns"].index("ch1_V")][0], 1.0, 1e-12)
    check("ch1_Pa of 0.5 FS = 0.5 sqrt2 p0 10^6", t["values"][t["columns"].index("ch1_Pa")][0],
          0.5 * math.sqrt(2) * 20e-6 * 1e6, 1e-9)
    check("the info names the calibration", t["info"]["calibration"]["name"] == "bench", True, 0)
    check("the info carries the volume warning", t["info"]["calibration"]["volume_ok"], False, 0)

    print("Spectrum: -20 dBFS on input 1, the stand-in -300 kept")
    t = {"kind": "frequency", "title": "Spectrum", "unit": "dBFS", "x0": 0.0, "dx": 1.0, "columns": ["ch1", "ch2"],
         "values": np.array([[-20.0, -300.0], [-40.0, -40.0]]), "info": {}}
    CX.annotate(cal, "spectrum", t)
    col = {n: t["values"][i] for i, n in enumerate(t["columns"])}
    check("ch1_dBV = -20 + 3.0103", col["ch1_dBV"][0], -20 + dbv, 1e-9)
    check("ch1_dBu = ch1_dBV + 2.2185", col["ch1_dBu"][0] - col["ch1_dBV"][0], 2.2185, 1e-4)
    check("ch1_dBSPL = -20 + 120", col["ch1_dBSPL"][0], 100.0, 1e-9)
    check("the stand-in -300 stays", col["ch1_dBV"][1], -300.0, 0)
    check("no columns for input 2", sum(n.startswith("ch2_") for n in t["columns"]), 0, 0)

    print("Meters: a table of quantities by channel")
    t = {"kind": "table", "title": "Meters", "unit": "", "columns": ["quantity", "ch1", "ch2"],
         "rows": [["rms (FS)", 0.25, 0.5], ["crest factor", 1.41, 1.41], ["L_AF (dB re a full-scale sine)", -6.0, -6.0],
                  ["valid", 1, 1]], "info": {}}
    CX.annotate(cal, "meters", t)
    rows = {r[0]: r for r in t["rows"]}
    check("rms (V) of input 1 = 0.25 x 2", rows["rms (V)"][1], 0.5, 1e-12)
    check("rms (V) of input 2 is empty", rows["rms (V)"][2] is None, True, 0)
    check("L_AF (dB SPL) of input 1 = -6 + 120", rows["L_AF (dB SPL)"][1], 114.0, 1e-9)
    check("L_AF (dBu) of input 1", rows["L_AF (dBu)"][1], -6 + dbv + CX.DBU, 1e-9)
    check("the crest factor gains no row", sum(r[0].startswith("crest") for r in t["rows"]), 1, 0)

    print("Frequency response against the generator: input 1 from output 1")
    t = {"kind": "table", "title": "FRA", "unit": "", "columns": ["frequency_hz", "gain_db", "phase_deg"],
         "rows": [[1000.0, -1.0, 10.0], [2000.0, None, None]],
         "info": {"response": 0, "reference": -1, "output": 0, "normalized": False}}
    CX.annotate(cal, "fra", t)
    j = t["columns"].index("gain_v_db")
    check("gain in V/V = -1 + 20 log10(2/1.5)", t["rows"][0][j], -1 + 20 * math.log10(2 / 1.5), 1e-9)
    check("an empty gain stays empty", t["rows"][1][j] is None, True, 0)
    j = t["columns"].index("gain_pa_per_v_db")
    check("gain in Pa/V = -1 + 20 log10(sqrt2 p0 10^6 / 1.5)", t["rows"][0][j],
          -1 + 20 * math.log10(math.sqrt(2) * 20e-6 * 1e6 / 1.5), 1e-9)
    t = {"kind": "table", "title": "FRA", "unit": "", "columns": ["frequency_hz", "h1_db", "h1_phase_deg"],
         "rows": [[1000.0, 0.0, 0.0]], "info": {"response": 0, "reference": 1, "output": 0, "normalized": False}}
    CX.annotate(cal, "fra", t)
    check("with a reference input without K, no V/V column", "h1_v_db" in t["columns"], False, 0)

    print("Lock-in: X + iY = 0.1 FS rms through the factor 2 e^{i 30 deg}")
    h = 2 * complex(math.cos(math.pi / 6), math.sin(math.pi / 6))
    cal = StandIn([h.real, h.imag])
    t = {"kind": "table", "title": "Lock-in", "unit": "FS rms, rad", "columns": ["x", "y", "r", "phase", "cal"],
         "rows": [[0.1, 0.0, 0.1, 0.0, None], [0.2, 0.1, 0.2236, 0.4636, None]], "info": {}}
    CX.annotate(cal, "lockin", t)
    c = t["columns"]
    check("the factor column is removed", "cal" in c, False, 0)
    check("x_v = Re(0.1 h)", t["rows"][0][c.index("x_v")], (0.1 * h).real, 1e-12)
    check("y_v = Im(0.1 h)", t["rows"][0][c.index("y_v")], (0.1 * h).imag, 1e-12)
    check("r_v = 0.2", t["rows"][0][c.index("r_v")], 0.2, 1e-12)
    check("phase_v_rad = 0 + 30 deg", t["rows"][0][c.index("phase_v_rad")], math.pi / 6, 1e-12)
    check("a demodulator without a factor stays empty", t["rows"][1][c.index("x_v")] is None, True, 0)

    print("The CSV text names the units and the calibration")
    t = {"kind": "time", "title": "Scope", "unit": "FS", "x0": 0.0, "dx": 1e-3, "columns": ["ch1"],
         "values": np.array([[0.5]]), "info": {}}
    CX.annotate(cal, "scope", t)
    text = DF.trace_csv(t)
    check("the unit line names V", "_V in V" in text.splitlines()[1], True, 0)
    check("the title names the calibration", "calibration bench" in text.splitlines()[0], True, 0)
    check("the header has ch1_V", "ch1_V" in text.splitlines()[3], True, 0)

    print("FAILED: " + ", ".join(FAILED) if FAILED else "all checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
