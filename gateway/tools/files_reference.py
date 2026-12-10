"""Reference values for the compiled gateway's Files part (gateway/checks/files_check.cpp), from the Python code it
ports: frontend/scm_client/filesweb.py (FilesService), datafiles.py (trace_csv, History, StreamHistory, listing) and
calexport.py (annotate).

Writes four files into gateway/checks/data/:

  files_traces.json         the inputs of every trace (the input frames and the scope's and spectrum's results, the
                            readout, the output monitor's samples and spectrum, the stepped-sine and gated results, the
                            impulse, the lock-in's snapshot rows and stream frames, the meters' rows), and for them the
                            CSV text FilesService gives for each trace, the state's files record, and the same CSV texts
                            with a calibration loaded from a file in the data folder.
  files_snapshots.json      a sequence of the page's messages to the service (snapshots with and without autosave, save,
                            save_all, discard, ids that are not found or not numbers, deletions, POST /api/snapshot)
                            with a fixed clock and a fixed state message, and after each the message, level and files
                            record; then the files written into snapshots/ and the snapshots' part of the listing. The
                            data folder's path is written as <DATA>.
  files_calexport.json      synthetic traces of every kind annotated through a stand-in calibration (as
                            frontend/checks/calibration_export_check.py makes it), with and without factors: the CSV
                            text after annotate.
  files_lockin_history.json the lock-in history ring through a sequence of additions and lengths (as
                            frontend/checks/files_check.py drives it), and the service's length limits and state record.

HDF5 is left out (h5py set to None), as in a compiled gateway built without the HDF5 library.

    python gateway/tools/files_reference.py"""
import asyncio
import json
import math
import sys
import tempfile
import time as _time
import types
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import calexport as CX  # noqa: E402
from scm_client import calibration as C  # noqa: E402
from scm_client import datafiles as DF  # noqa: E402
from scm_client import filesweb as FW  # noqa: E402
from scm_client import layout as L  # noqa: E402

DF.h5py = None  # no HDF5, before the gateway makes its history
import gateway  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"
T0 = 1765400000.75  # the fixed clock (time.time) of the snapshots
RATE = 48000


def f32(v):
    return float(np.float32(v))


def floats(a):
    return [float(v) for v in np.asarray(a, dtype=np.float64).ravel()]


def dumps(obj):
    return json.dumps(obj, indent=None)


# ---- the inputs ----------------------------------------------------------------------------------------------------

FRAMES = 40
X = np.array([[f32(0.1 * i - 0.3 * c + 0.05) for c in range(2)] for i in range(FRAMES)], dtype=np.float32)
SCOPE = {"first_index": 3, "end_index": 27, "x0": -0.0000625, "triggered": True}
SPEC_VALUES = np.array([[-20.5, -21.25, -300.0, np.nan, -3.0], [-30.0, -31.125, -32.0, -33.0, -34.0],
                        [-40.0, -300.0, -41.5, -42.0, 0.1]], dtype=np.float32)
SPEC = {"x0": 0.0, "dx": 6000.0, "nfft": 8, "window": 3, "segments": 4, "enbw_bins": 3.7702, "sample_rate": 48000.0,
        "cross": True}
READOUT = json.dumps({
    "type": "readout", "peaks": [], "triggered": True, "missed_frames": 0, "segments": 4, "run_state": "running",
    "measurements": {
        "waveform": [{"mean": 0.001, "rms": 0.35355339059327373, "rms_dbfs": -9.030899869919436, "ac_rms": 0.3535,
                      "max": 0.5, "min": -0.5, "pp": 1.0, "crest": 1.4142135623730951, "freq_hz": 1000.0}, None],
        "spectrum": [{"f1_hz": 1000.0, "level_dbfs": -6.02, "thd_pct": 0.001, "thd_db": -100.0, "thdn_pct": 0.002,
                      "thdn_db": -93.97940008672037, "sinad_db": 93.97940008672037, "snr_db": 95.5, "enob": 15.3,
                      "noise_dbfs": -101.5, "noise_density_db": -140.25,
                      "harmonics": [{"n": 2, "dbc": -110.5, "freq_hz": 2000.0}, {"n": 3, "dbc": -120.0}]},
                     {},
                     {"f1_hz": 1000, "level_dbfs": None, "thd_pct": None, "enob": True, "harmonics": []}]},
    "source": "engine"})
OUT_RAW = np.array([[f32(0.25 - 0.0625 * i), f32(-0.125 + 0.03 * i)] for i in range(12)], dtype=np.float32)
OUT_X0 = -0.0001
OUT_DB = np.array([[0.0, -10.0, -20.0, -30.0, -300.0], [10.0, -40.0, -50.0, -60.0, -70.0]], dtype=np.float32)
OUT_SPEC = {"nfft": 8, "window_kind": "blackmanharris7", "segments": 3}
FRA_RESULT = json.dumps({"type": "fra_result", "run": 7, "level_dbfs": -20.0, "settle_ms": 50.0, "dwell_ms": 100.0,
                         "offset_frames": 12, "sample_rate": 48000, "output": 0, "response": 0, "reference": -1,
                         "normalized": False,
                         "rows": [[100.0, 1000.0, 10000.0], [-1.5, -0.25, None], [10.0, -5.0, None],
                                  [None, None, None], [None, None, None], [None, None, None],
                                  [-80.0, -90.5, None], [-85.0, None, None], [-95.0, None, None], [None, None, None]],
                         "filtered": False}, allow_nan=False)
IMPULSE = {"run": 8, "level_dbfs": -20.0, "low_hz": 20.0, "high_hz": 20000.0, "sweep_s": 1.0, "tail_s": 0.5,
           "first_frame": -5, "peak_frame": 0, "sample_rate": 48000, "output": 0, "response": 0, "reference": -1,
           "excitation": 1, "samples": [f32(0.5 * (-0.7) ** k) for k in range(20)]}
FRA_GATED = json.dumps({"type": "fra_gate", "run": 8, "level_dbfs": -20.0, "low_hz": 20.0, "high_hz": 20000.0,
                        "sweep_s": 1.0, "tail_s": 0.5, "first_frame": -5, "end_frame": 15, "peak_frame": 0,
                        "sample_rate": 48000, "output": 0, "response": 0, "reference": -1, "excitation": 1,
                        "method": "impulse", "start_ms": -0.1, "end_ms": 0.3, "taper_ms": 0.05, "at_peak": False,
                        "gate_resolution_hz": 2500.0,
                        "rows": [[2500.0, 5000.0, 7500.0], [-6.5, -7.25, None], [10.0, -170.0, None]],
                        "unwrapped_phase_deg": [10.0, -170.0, None]}, allow_nan=False)


def lockin_rows():
    """13 rows of 16 values (eight demodulators, two PLLs, two fast demodulators, the controller)."""
    rows = np.zeros((13, 16))
    for j in range(8):
        flags = (1 | 2) if j in (0, 2) else (4 if j == 5 else 0)
        rows[j] = [flags, 0.01 * (j + 1), -0.002 * j, 0.0101 * (j + 1), 0.1 * j - 0.3, 0.01, 0.0, 1e-4, 2e-4,
                   1000.0 * (j + 1), 0.1, 4, 1.25, 100.0, 5000 + j, 3]
    rows[8] = [3, 997.5, 0.001, 0.25, 10.0, 0, 0, 1.5, 0, 0, 0, 0, 0, 0, 0, 0]
    rows[9] = [0, 1000.0, 0.0, 0.0, 10.0, 1, 0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0]
    return rows


LOCKIN_ROWS = lockin_rows()
LOCKIN_DX = 0.01
LOCKIN_FIRST, LOCKIN_FRAMES = 300, 50


def lockin_frames():
    return np.array([[f32((i * 16 + k) * 0.001) for k in range(16)] for i in range(LOCKIN_FIRST,
                                                                                  LOCKIN_FIRST + LOCKIN_FRAMES)],
                    dtype=np.float32)


def meter_rows():
    rows = np.zeros((2, 48), dtype=np.float32)
    for c in range(2):
        for k in range(48):
            rows[c, k] = f32(0.01 * (k + 1) * (c + 1) - 0.2)
        rows[c, 0] = 1 if c == 0 else 7
        rows[c, 16] = -999.0  # L_Aeq: no signal
        rows[c, 26] = 3 if c == 0 else 2  # a reading on channel 1 only
        rows[c, 30] = -60.5
        rows[c, 33] = -999.0  # harmonic 4: below the floor
        rows[c, 35] = 4
    return rows


METER_ROWS = meter_rows()
METER_H = {"first_index": 4800, "end_index": 9600, "sample_rate": 48000.0, "dx": 0.1}

CAL_FILE = {"format": C.FORMAT, "name": "bench", "note": "", "created": "2026-12-01 10:00:00", "f_cal_hz": 997.0,
            "devices": {}, "volume": {}, "instruments": "", "compensation": {"on": False, "tolerance_db": 0.1},
            "outputs": [{"channel": 0, "k_v_per_fs": 1.5, "v_dmm": None, "a_fs": None, "date": None}],
            "inputs": [{"channel": 0, "k_v_per_fs": 2.0, "v_dmm": None, "x_rms_fs": None, "fs_spl_db": 120.0,
                        "l_cal_db": None, "s_v_per_pa": None, "date": None, "curve": None},
                       {"channel": 1, "k_v_per_fs": None, "v_dmm": None, "x_rms_fs": None, "fs_spl_db": None,
                        "l_cal_db": None, "s_v_per_pa": None, "date": None, "curve": None}]}

STATE = json.dumps({"type": "state", "status": "engine running", "level": "ok", "running": True,
                    "scope": {"span": 0.01, "mode": "auto", "channel": 0}, "events": [{"t": 1.5, "text": "x"}],
                    "lockin": {"history_s": 600.0, "history_kept": 0}, "list": [1, 2.5, None, True, "té"],
                    "nested": {"a": {"b": [1e-05, 1e+16, -0.0]}}})


# ---- the stand-ins of the gateway --------------------------------------------------------------------------------

class Results:
    """A results mapping with the scope's, spectrum's, lock-in's and meters' slots."""
    slots = {"scope": None, "spectrum": None, "lockin": None, "meters": None}

    def published(self, slot):
        return 1

    def read(self, slot, newer_than=0):
        if slot == "meters":
            return SimpleNamespace(h=dict(METER_H), values=METER_ROWS.copy())
        if slot == "lockin":
            return SimpleNamespace(values=LOCKIN_ROWS.ravel().copy(), raw=bytes(256), dx=LOCKIN_DX, number=1)
        return None


def make_gateway(tmp):
    gw = gateway.Gateway(30.0)  # its loop is not started: no engine is looked for
    gw.recordings.cfg["dir"] = str(tmp)
    gw.calibration._load_current()  # the data folder has no calibration: a new file
    FW.copy_range = lambda stream, a, b: X[a:b]
    gw.results = Results()
    gw.stream = SimpleNamespace(rate=RATE)
    gw.scope_res = SimpleNamespace(first_index=SCOPE["first_index"], end_index=SCOPE["end_index"], x0=SCOPE["x0"],
                                   flag_set=L.RESF_TRIGGERED if SCOPE["triggered"] else 0)
    gw.spec_res = SimpleNamespace(values=SPEC_VALUES, flag_set=L.RESF_CROSS if SPEC["cross"] else 0, x0=SPEC["x0"],
                                  dx=SPEC["dx"], nfft=SPEC["nfft"], window=SPEC["window"], segments=SPEC["segments"],
                                  enbw_bins=SPEC["enbw_bins"], sample_rate=SPEC["sample_rate"])
    gw._readout = lambda: READOUT
    gw.outmon = SimpleNamespace(rate=RATE, scope=SimpleNamespace(last_raw=OUT_RAW, last=(OUT_X0,)),
                                spectrum=SimpleNamespace(dbfs=lambda: (OUT_DB, False), **OUT_SPEC))
    gw.fra_result = FRA_RESULT
    imp = dict(IMPULSE)
    samples = np.array(imp.pop("samples"), dtype=np.float32)
    message = {"type": "fra_impulse", "run": imp["run"], "level_dbfs": imp["level_dbfs"], "low_hz": imp["low_hz"],
               "high_hz": imp["high_hz"], "sweep_s": imp["sweep_s"], "tail_s": imp["tail_s"],
               "first_frame": imp["first_frame"], "end_frame": imp["first_frame"] + len(samples),
               "peak_frame": imp["peak_frame"], "sample_rate": imp["sample_rate"], "output": imp["output"],
               "response": imp["response"], "reference": imp["reference"], "excitation": imp["excitation"]}
    gw.impulse = SimpleNamespace(run=imp["run"], first=imp["first_frame"], rate=imp["sample_rate"], samples=samples,
                                 message=lambda: dict(message))
    gw.fra_gated = json.loads(FRA_GATED)
    read_lockin(gw)
    gw.files.lockin_history.add(LOCKIN_FIRST, 100, lockin_frames())
    gw._state_message = lambda: STATE
    return gw


def read_lockin(gw):
    """The snapshot as the gateway reads it (gateway.py, _send_lockin): the calibration's factor per demodulator."""
    gw.lockin.n = 0
    snap = gw.lockin.read_snapshot(gw.results)
    for d, cal in zip(snap["demods"], gw.calibration.lockin_cal(snap["demods"], gw.lockin_cfg["demods"])):
        d["cal"] = cal
    snap["calibration"] = gw.calibration.cal.get("name", "")


def all_csv(gw):
    out = {}
    for key in FW.TRACES:
        t = gw.files.traces((key,)).get(key)
        out[key] = None if t is None else DF.trace_csv(t)
    return out


def traces_reference(gw, tmp):
    plain = all_csv(gw)
    state = gw.files.state()
    lockin_state = gw.files.lockin_history_state()
    # a calibration in the data folder, loaded as the gateway loads it at start
    (tmp / "calibration").mkdir()
    (tmp / "calibration" / "bench.json").write_text(json.dumps(CAL_FILE, indent=1), encoding="utf-8")
    (tmp / "calibration" / "current.txt").write_text("bench", encoding="utf-8")
    gw.calibration._load_current()
    calibrated = all_csv(gw)
    # and without it again, for the snapshots
    (tmp / "calibration" / "current.txt").unlink()
    gw.calibration._load_current()
    return {
        "inputs": {
            "rate": RATE, "frames": [floats(r) for r in X], "scope": SCOPE,
            "spectrum": dict(SPEC, values=[floats(r) for r in SPEC_VALUES]),
            "readout": READOUT, "out_raw": [floats(r) for r in OUT_RAW], "out_x0": OUT_X0,
            "out_db": [floats(r) for r in OUT_DB], "out_spectrum": OUT_SPEC, "fra_result": FRA_RESULT,
            "impulse": IMPULSE, "fra_gated": FRA_GATED, "lockin_rows": floats(LOCKIN_ROWS), "lockin_dx": LOCKIN_DX,
            "lockin_first": LOCKIN_FIRST, "lockin_frames": LOCKIN_FRAMES, "meter_rows": [floats(r) for r in METER_ROWS],
            "meter_h": METER_H, "calibration_file": json.dumps(CAL_FILE, indent=1)},
        "csv": plain, "csv_calibrated": calibrated, "files_state": state, "lockin_state": lockin_state}


# ---- snapshots ------------------------------------------------------------------------------------------------------

def snapshots_reference(gw, tmp):
    fs = gw.files
    clock = types.SimpleNamespace(time=lambda: T0, strftime=_time.strftime, localtime=_time.localtime,
                                  gmtime=_time.gmtime)
    DF.time = clock
    data = str(Path(tmp))

    def hide(v):
        if isinstance(v, str):
            return v.replace(data, "<DATA>")
        if isinstance(v, dict):
            return {k: hide(x) for k, x in v.items()}
        if isinstance(v, list):
            return [hide(x) for x in v]
        return v

    steps = []
    first = None
    messages = [{"action": "options", "formats": ["csv", "hdf5"]},
                {"action": "snapshot"},
                {"action": "snapshot"},
                {"action": "options", "autosave": False},
                {"action": "snapshot"},
                {"action": "save", "id": 3},
                {"action": "save", "id": 3},
                {"action": "snapshot"},
                {"action": "discard", "id": 4},
                {"action": "discard", "id": 99},
                {"action": "save", "id": "x"},
                {"action": "save", "id": "7"},
                "POST",
                {"action": "snapshot"},
                {"action": "save_all"},
                {"action": "save_all"},
                {"action": "options", "formats": ["wav", 3], "autosave": 1},
                {"action": "delete_snapshot", "name": "FIRST"},
                {"action": "delete_snapshot", "name": "../take-1"},
                {"action": "delete_snapshot"},
                {"action": "unknown"}]
    for m in messages:
        reply = None
        if m == "POST":
            asyncio.run(fs.handle({"action": "snapshot"}))
            reply = json.dumps({"message": fs.message, "level": fs.level})
            sent = "POST"
        else:
            if m.get("name") == "FIRST":
                m = dict(m, name=first)
            sent = m
            asyncio.run(fs.handle(dict(m)))
        if first is None and fs.history.items and fs.history.items[0]["saved"]:
            first = fs.history.items[0]["snap"]["name"]
        steps.append({"message": sent, "reply": hide(reply), "state": hide(fs.state())})
    files = {}
    for d in sorted((tmp / "snapshots").iterdir()):
        files[d.name] = {p.name: p.read_bytes().decode("utf-8") for p in sorted(d.iterdir())}
    listing = DF.listing(tmp)["snapshots"]
    for s in listing:
        s.pop("mtime")
    listing.sort(key=lambda s: s["name"])
    return {"t0": T0, "state_text": STATE, "steps": steps, "files": files, "listing": listing}


# ---- calexport ------------------------------------------------------------------------------------------------------

class StandIn:
    """The parts of CalibrationService that calexport reads (frontend/checks/calibration_export_check.py)."""

    def __init__(self, src):
        self.src = src
        self.cal = {"name": src["name"], "f_cal_hz": src["f_cal_hz"], "inputs": src["inputs"],
                    "outputs": src["outputs"]}
        self.gw = SimpleNamespace(lockin=SimpleNamespace(snapshot={"demods": [{"cal": c} for c in src["demods"]]}))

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
        return self.src["volume_ok"], self.src["volume_message"]

    def compensation_on(self):
        return self.src["compensation_on"]


h30 = 2 * complex(math.cos(math.pi / 6), math.sin(math.pi / 6))
SOURCES = {
    "bench": {"name": "bench", "f_cal_hz": 1000.0, "volume_ok": False, "volume_message": "Windows' volume differs",
              "compensation_on": False,
              "inputs": [{"channel": 0, "k_v_per_fs": 2.0, "fs_spl_db": 120.0},
                         {"channel": 1, "k_v_per_fs": None, "fs_spl_db": None},
                         {"channel": 2, "k_v_per_fs": 0.5, "fs_spl_db": None}],
              "outputs": [{"channel": 0, "k_v_per_fs": 1.5}, {"channel": 1, "k_v_per_fs": 0.0}],
              "demods": [[h30.real, h30.imag], None, [0.5, -0.25], None, None, None, None, None]},
    "unsaved": {"name": "", "f_cal_hz": 997.5, "volume_ok": True, "volume_message": "", "compensation_on": True,
                "inputs": [{"channel": 1, "k_v_per_fs": 0.25, "fs_spl_db": 94.0}],
                "outputs": [], "demods": []},
    "empty": {"name": "none", "f_cal_hz": 1000.0, "volume_ok": True, "volume_message": "", "compensation_on": False,
              "inputs": [{"channel": 0, "k_v_per_fs": None, "fs_spl_db": None}], "outputs": [],
              "demods": [None] * 8},
}


def cell(v):
    if v is None:
        return {"t": "n"}
    if isinstance(v, bool):
        return {"t": "b", "v": v}
    if isinstance(v, int):
        return {"t": "i", "v": v}
    if isinstance(v, float):
        return {"t": "r", "v": v}
    return {"t": "s", "v": v}


def calexport_cases():
    nan = float("nan")
    time_trace = lambda cols: {"kind": "time", "title": "Scope", "unit": "FS", "x0": -0.001, "dx": 1 / 48000,
                               "columns": cols,
                               "values": [[0.5, -0.25, 0.1, nan], [0.1, 0.1, -0.3, 0.7], [1.0, 0.0, -1.0, 0.25]][:len(cols)],
                               "info": {"source": "engine"}}
    freq = lambda cols: {"kind": "frequency", "title": "Spectrum", "unit": "dBFS", "x0": 0.0, "dx": 1000.0,
                         "columns": cols,
                         "values": [[-20.0, -300.0, -299.5, nan, 3.0], [-40.0, -40.0, -300.0, -1.0, 0.0],
                                    [-10.0, -11.0, -12.0, -13.0, -14.0]][:len(cols)],
                         "info": {"nfft": 8}}
    table_rows = [["rms (FS)", 0.25, 0.5, 2], ["crest factor", 1.41, 1.41, 1.41],
                  ["fundamental level (dBFS)", -6.0, None, -6.5],
                  ["L_AF (dB re a full-scale sine)", -6.0, -7.0, None], ["noise density (dB re FS^2/Hz)", -140.0, nan, -150.0],
                  ["valid", 1, 1, 0], ["enob (bits)", True, 15.5, 14.0], ["peak (FS)", None, None, None],
                  ["DC (FS)", "text", 0.1, -0.1]]
    traces = [
        ("scope", time_trace(["ch1", "ch2", "ch3"])),
        ("out_scope", time_trace(["out1", "out2"])),
        ("spectrum", freq(["ch1", "ch2", "cross"])),
        ("out_spectrum", freq(["out1", "out2"])),
        ("measurements", {"kind": "table", "title": "Measurements", "unit": "",
                          "columns": ["quantity", "ch1", "ch2", "ch3"], "rows": table_rows, "info": {}}),
        ("meters", {"kind": "table", "title": "Meters", "unit": "", "columns": ["quantity", "ch1", "ch2", "ch3"],
                    "rows": table_rows[:6], "info": {"first_index": 1}}),
        ("fra", {"kind": "table", "title": "FRA", "unit": "",
                 "columns": ["frequency_hz", "gain_db", "phase_deg", "unused_db"],
                 "rows": [[1000.0, -1.0, 10.0, None], [2000.0, None, None, None], [3000.0, 0.5, 1.0, None]],
                 "info": {"run": 7, "output": 0, "response": 0, "reference": -1, "normalized": False}}),
        ("fra", {"kind": "table", "title": "FRA", "unit": "",
                 "columns": ["frequency_hz", "h1_db", "h1_phase_deg", "h2_db", "h2_phase_deg", "coherence"],
                 "rows": [[1000.0, 0.0, 0.0, -0.5, 1.0, 0.99], [2000.0, None, None, 0.25, None, 0.5]],
                 "info": {"output": 0, "response": 0, "reference": 2, "normalized": False}}),
        ("fra", {"kind": "table", "title": "FRA", "unit": "", "columns": ["frequency_hz", "relative_gain_db"],
                 "rows": [[1000.0, 0.0]], "info": {"output": 0, "response": 0, "reference": -1, "normalized": True}}),
        ("fra", {"kind": "table", "title": "FRA", "unit": "", "columns": ["frequency_hz", "gain_db"],
                 "rows": [[1000.0, -3.0]], "info": {"output": 1, "response": 0, "reference": -1, "normalized": False}}),
        ("fra_gated", {"kind": "table", "title": "Gated", "unit": "",
                       "columns": ["frequency_hz", "gain_db", "phase_deg", "unwrapped_phase_deg"],
                       "rows": [[2500.0, -6.5, 10.0, 10.0], [5000.0, None, None, None]],
                       "info": {"run": 8, "output": 0, "response": 0, "reference": -1}}),
        ("fra_gated", {"kind": "table", "title": "Gated", "unit": "", "columns": ["frequency_hz", "gain_db"],
                       "rows": [[2500.0, -6.5]], "info": {"run": 8}}),
        ("fra_impulse", {"kind": "time", "title": "Impulse", "unit": "FS", "x0": -0.0001, "dx": 1 / 48000,
                         "columns": ["impulse"], "values": [[0.5, -0.35, 0.245, 0.0]],
                         "info": {"run": 8, "output": 0, "response": 2, "reference": 0}}),
        ("lockin", {"kind": "table", "title": "Lock-in", "unit": "FS rms, rad",
                    "columns": ["enabled", "x", "y", "r", "phase", "poles", "cal"],
                    "rows": [[True, 0.1, 0.0, 0.1, 0.0, 4, None], [False, 0.2, 0.1, 0.2236, 0.4636, 4, None],
                             [True, 0.3, -0.2, 0.36, -0.588, 2, None], [True, None, 0.1, None, None, 1, None]],
                    "info": {"rate": 100.0}}),
        ("lockin_stream", {"kind": "time", "title": "History", "unit": "FS rms", "x": [3.0, 3.01, 3.05],
                           "x0": 3.0, "dx": 0.01, "columns": ["X1", "Y1", "X3", "Y3", "X2", "Y2"],
                           "values": [[0.1, 0.2, 0.3], [0.0, -0.1, 0.05], [1.0, 2.0, 3.0], [-1.0, 0.5, 0.25],
                                      [0.7, 0.8, 0.9], [0.1, 0.1, 0.1]], "float32": True, "info": {"frames": 3}}),
        ("impedance", {"kind": "table", "title": "Impedance", "unit": "", "columns": ["frequency_hz", "re_ohm"],
                       "rows": [[100.0, 8.0], [1000.0, 8.5]], "info": {"mode": "series"}}),
    ]
    cases = [(key, t, src) for src in ("bench", "unsaved", "empty") for key, t in traces]
    out = []
    for key, t, src in cases:
        t = json.loads(json.dumps(t))  # a fresh copy, NaN kept
        typed = dict(t)
        if t["kind"] == "table":
            typed["rows"] = [[cell(v) for v in r] for r in t["rows"]]
        py = dict(t)
        if t["kind"] != "table":
            py["values"] = np.array(t["values"], dtype=np.float32 if t.get("float32") else np.float64)
        CX.annotate(StandIn(SOURCES[src]), key, py)
        out.append({"key": key, "source": src, "trace": typed, "csv": DF.trace_csv(py)})
    # Python's repr of floats (the CSV's numbers) and json.dumps's refusal of a value that is not finite
    values = [0.1, 1e-05, 1e16, 1.5e-07, 123456789012345680.0, 5e-324, 1.7976931348623157e308, -0.0, 0.0001,
              1e15, 9999999999999998.0, 2.5e-05, 100.0, 1 / 3, -2.2250738585072014e-308, 0.30000000000000004,
              float(np.float32(0.1)), 1234.5, -1e-4]
    errors = []
    for info in ({"x": [1.0, float("inf")]}, {"a": {"b": float("nan")}}, {"c": -math.inf}):
        try:
            DF.trace_csv({"kind": "table", "title": "t", "unit": "", "columns": [], "rows": [], "info": info})
            errors.append({"info": info, "error": None})
        except ValueError as e:
            errors.append({"info": info, "error": str(e)})
    return {"sources": SOURCES, "cases": out, "repr": [[v, repr(v)] for v in values], "errors": errors}


# ---- the lock-in history ---------------------------------------------------------------------------------------------

def history_reference():
    def frames(a, n):
        return np.stack([np.arange(a, a + n), -np.arange(a, a + n)], axis=1).astype(np.float32)

    h = DF.StreamHistory(0.1, 2, 1000)
    ops = [("add", 0, 100.0, 6), ("add", 6, 100.0, 6), ("add", 20, 100.0, 2), ("seconds", 0.05), ("seconds", 0.3),
           ("add", 22, 100.0, 3), ("add", 5, 100.0, 3), ("add", 8, 2000.0, 4), ("add", 100, 2000.0, 700),
           ("seconds", 3600), ("seconds", 0.0001), ("add", 900, 2000.0, 5), ("seconds", 0.00025),
           ("seconds", 0.00075)]
    steps = []
    for op in ops:
        if op[0] == "add":
            h.add(op[1], op[2], frames(op[1], op[3]))
        else:
            h.set_seconds(op[1])
        idx, v = h.frames()
        steps.append({"op": list(op), "capacity": int(h.capacity), "n": int(h.n), "rate": h.rate,
                      "index": [int(i) for i in idx], "values": floats(v)})
    return {"steps": steps}


def service_history_reference(gw):
    """The service's length limits and state record, on the gateway that holds the traces' lock-in frames."""
    fs = gw.files
    service = []
    for s in (5, 120, "x", 1e9, 600):
        if s == "x":  # gateway.py: _num(m["history_s"], self.files.lockin_history.seconds)
            fs.set_lockin_history(fs.lockin_history.seconds)
        else:
            fs.set_lockin_history(s)
        service.append({"history_s": s, "state": fs.lockin_history_state()})
    data = np.zeros((50, 16), dtype=np.float32)
    data[:, 0] = 0.001 * np.arange(50)
    data[:, 1] = -0.001 * np.arange(50)
    fs.lockin_history.add(1000, 100, data)
    after_add = fs.lockin_history_state()
    return {"service": service, "after_add": after_add}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scm-files-ref-") as d:
        tmp = Path(d)
        gw = make_gateway(tmp)
        traces = traces_reference(gw, tmp)
        snaps = snapshots_reference(gw, tmp)
        history = history_reference()
        history.update(service_history_reference(gw))
    for name, obj in (("files_traces.json", traces), ("files_snapshots.json", snaps),
                      ("files_calexport.json", calexport_cases()), ("files_lockin_history.json", history)):
        (OUT / name).write_text(json.dumps(obj, indent=1), encoding="utf-8")
        print(f"wrote {name}")


if __name__ == "__main__":
    main()
