"""Checks of the gateway's calibration (scm_client/calibrationweb.py; interfaces.md, Section 22) through stand-ins for
the engine and the input, without sound or a browser: the tone and the reading of it, the factors and offsets of
Eqs. (77) and (79), a curve read from REW's example file and its equaliser loaded with the input filter (the filter's
sections first, then the equaliser's, under the channel's own mask) or switched off, the FRA and lock-in corrections,
the Windows volume warning, and the calibration file and its CSV parts written and read back. Each check prints its
value, the reference, the error and the tolerance.

    python frontend/checks/calibration_gateway_check.py"""
import asyncio
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import calibrationweb as CW  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="scm-cal-check-"))
CW.CalibrationService.folder = property(lambda self: TMP / "calibration")
import gateway  # noqa: E402
from scm_client import calibration as C  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


class FakeStream:
    def __init__(self):
        self.rate, self.channels, self.count = 48000, 2, 10 ** 6
        self.amp = 0.25

    def write_count(self):
        return self.count


def fake_copy(stream, first, end):
    t = np.arange(first, end) / stream.rate
    out = np.zeros((end - first, 2), dtype=np.float32)
    out[:, 1] = stream.amp * np.sin(2 * math.pi * 1000.0 * t)
    return out


def status(db, mute):
    return {"volume_known": 1, "volume_db": db, "volume_mute": int(mute), "device_id": b"id\0", "device_name": b"card\0",
            "sample_rate": 48000}


async def run():
    gw = gateway.Gateway(30.0)
    gw.engine = object()
    gw.stream = FakeStream()
    CW.copy_range = fake_copy
    sent, pages = [], []
    vol = {"input": (0.0, False), "output": (-6.0, False)}
    gw._input_slot = lambda: (0, status(*vol["input"]))
    gw._output_slot = lambda: (1, status(*vol["output"]))

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        return {"status": L.CS_DONE, "result_code": 0, "reply": "", "results": [0.0, args[1] if len(args) > 1 else 0.0,
                                                                                 0.0, 0.0]}

    async def fake_broadcast(data, view=None, sockets=None):
        pages.append(json.loads(data))

    gw._cmd = fake_cmd
    gw._broadcast = fake_broadcast
    cal = gw.calibration

    print("1. The tone, the reading and the factors (Eqs. 77 and 79)")
    await cal.handle({"action": "tone", "output": 1, "dbfs": -12.0})
    tone = [s for s in sent if s[0] == L.CMD_TONE_SET][-1]
    check("tone 0 on output 2 (mask 2)", tone[3][0], 2, 0)
    check("at -12 dBFS peak (amplitude)", tone[2][1], 10 ** (-12 / 20), 1e-12)
    await cal.handle({"action": "read", "input": 1, "freq_hz": 1000.0, "seconds": 1.0})
    check("the reading's level, 20 log10(0.25) dBFS", cal.reading["level_dbfs"], 20 * math.log10(0.25), 0.001)
    check("its rms, 0.25 / sqrt 2 FS", cal.reading["x_rms_fs"], 0.25 / math.sqrt(2), 1e-4)
    await cal.handle({"action": "set_output", "output": 1, "v_dmm": 0.5, "a_fs": 10 ** (-12 / 20)})
    check("K_out = sqrt 2 x 0.5 / 10^(-12/20)", cal.k("output", 1), math.sqrt(2) * 0.5 / 10 ** (-12 / 20), 1e-12)
    await cal.handle({"action": "set_input", "input": 1, "v_dmm": 1.0})
    check("K_in = 1.0 V / the reading's rms", cal.k("input", 1), 1.0 / cal.reading["x_rms_fs"], 1e-12)
    await cal.handle({"action": "set_spl", "input": 1, "l_cal_db": 94.0})
    check("L_FS = 94 dB - the reading's level", cal.fs_spl(1), 94.0 - cal.reading["level_dbfs"], 1e-12)
    await cal.handle({"action": "set_sensitivity", "input": 1, "s_v_per_pa": 0.02})
    check("L_FS from S = 20 mV/Pa and K_in", cal.fs_spl(1), C.fs_spl_from_sensitivity(cal.k("input", 1), 0.02), 1e-12)

    print("2. A curve and its equaliser, loaded with the input filter")
    rew = "SPL Meter Calibration data\n20 -15.38\n50 -3.69\n100 -1.34\n200 -0.62\n500 -0.26\n1000 0.0\n2000 1.80\n" \
          "5000 3.95\n10000 -0.71\n20000 -6.28\n"
    await cal.handle({"action": "curve_csv", "input": 1, "source": "mic", "file": "rew.cal", "text": rew})
    n_eq = len(cal.eq[1]["sos"])
    check("the curve's equaliser was designed (biquads, 2 to 16)", min(max(n_eq, 2), 16), n_eq, 0)
    sent.clear()
    await cal.handle({"action": "compensation", "on": True})
    loads = [s for s in sent if s[0] == L.CMD_FILTER_LOAD]
    applies = [s for s in sent if s[0] == L.CMD_FILTER_APPLY]
    check("one section loaded per biquad", len(loads), n_eq, 0)
    ap = [a for a in applies if a[3][2] == 2]
    check("applied under input 2's own mask, with its biquads", ap[-1][3][0] if ap else -1, n_eq, 0)
    check("the first loaded section is the equaliser's first biquad (b0)", loads[0][2][0], cal.eq[1]["sos"][0][0], 1e-15)
    sent.clear()
    gw.filt_applied[1] = IF.normalize({"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 20.0},
                                       "lowpass": {"on": False}})
    await cal.handle({"action": "compensation", "on": True})
    loads = [s for s in sent if s[0] == L.CMD_FILTER_LOAD]
    hp = IF.design(gw.filt_applied[1], 48000.0)
    check("with a high-pass: its one section first, then the biquads", len(loads), 1 + len(cal.eq[1]["sos"]), 0)
    check("the first section is the high-pass's (b0)", loads[0][2][0], hp["sos"][0][0], 1e-15)
    # The Filters page's own apply (message type "filter") goes through the same per-channel loading.
    sent.clear()
    await gw.handle({"type": "filter", "action": "apply", "channels": [1],
                     "highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 20.0},
                     "lowpass": {"on": False}})
    loads = [s for s in sent if s[0] == L.CMD_FILTER_LOAD]
    check("the Filters page's apply: the high-pass's section, then the equaliser's biquads", len(loads),
          1 + len(cal.eq[1]["sos"]), 0)
    check("its reply says applied", float(gw.filt_message.startswith("applied")), 1.0, 0)
    sent.clear()
    gw.filt_applied.pop(1, None)
    gw.filt_design.pop(1, None)
    await cal.handle({"action": "compensation", "on": False})
    offs = [s for s in sent if s[0] == L.CMD_FILTER_OFF]
    check("compensation off: the inputs' filters switched off (code 92 sent)", float(len(offs) >= 1), 1.0, 0)

    print("3. The corrections of raw readings")
    await cal.handle({"action": "compensation", "on": True})
    f = [100.0, 1000.0, 5000.0]
    rows = [f, [0.0] * 3, [0.0] * 3, [None] * 3, [None] * 3, [None] * 3, [-60.0] * 3, [-70.0] * 3, [-80.0] * 3,
            [-90.0] * 3]
    out = cal.fra_correct(rows, 1, -1, False)
    h = cal.eq_response(1, f)
    check("FRA gain at 5 kHz raised by the equaliser's dB", out[1][2], 20 * math.log10(abs(h[2])), 1e-9)
    check("FRA on the filtered input left as it is", cal.fra_correct(rows, 1, -1, True)[1][2], 0.0, 0)
    fac = cal.lockin_factor(1, 5000.0)
    check("lock-in factor at 5 kHz: |K H_eq|", abs(complex(*fac)), cal.k("input", 1) * abs(h[2]), 1e-9)
    demods = [{"ref_hz": 5000.0}] * 5
    cfg = [{"on": True, "input": "single", "a": 1, "ratio_to": -1},
           {"on": True, "input": "single", "a": 1, "ratio_to": 0},
           {"on": True, "input": "single", "a": 0, "ratio_to": -1},
           {"on": True, "input": "difference", "a": 1, "b": 0, "ratio_to": -1},
           {"on": False, "input": "single", "a": 1, "ratio_to": -1}]
    lc = cal.lockin_cal(demods, cfg)
    check("snapshot factor of a demodulator on input 2 = the lock-in factor", abs(complex(*lc[0]) - complex(*fac)),
          0.0, 1e-12)
    check("a ratio demodulator has no factor", float(lc[1] is None), 1.0, 0)
    check("an input without K has no factor", float(lc[2] is None and cal.k("input", 0) is None), 1.0, 0)
    check("a difference with an input without K has no factor", float(lc[3] is None), 1.0, 0)
    check("a demodulator the gateway has not set has no factor", float(lc[4] is None), 1.0, 0)
    gated = {"response": 1, "reference": -1, "rows": [f, [0.0] * 3, [0.0] * 3], "unwrapped_phase_deg": [0.0, 0.0, None]}
    g = cal.gate_correct(gated, False)
    check("gated response at 5 kHz raised by the equaliser's dB", g["rows"][1][2], 20 * math.log10(abs(h[2])), 1e-9)
    check("its phase turned by the equaliser's", g["rows"][2][2], math.degrees(np.angle(h[2])), 1e-9)
    check("an empty unwrapped phase stays empty", float(g["unwrapped_phase_deg"][2] is None), 1.0, 0)
    check("a gated response of the filtered input left as it is", cal.gate_correct(gated, True)["rows"][1][2], 0.0, 0)
    fs_ = 48000.0
    n_ = np.arange(int(0.3 * fs_))
    tone = 0.1 * np.sin(2 * math.pi * 5000.0 * n_ / fs_)
    pre = int(0.1 * fs_)
    y = cal.compensate(1, tone, pre)
    check("the level sweep's block through the equaliser: its length after the pre-roll", len(y), len(tone) - pre, 0)
    check("its 5 kHz rms is |H_eq(5 kHz)| times the raw rms", float(np.sqrt(np.mean(y ** 2))),
          abs(h[2]) * 0.1 / math.sqrt(2), 2e-4 * abs(h[2]))
    check("an input without an equaliser: the block from the pre-roll on as it is",
          float(np.max(np.abs(cal.compensate(0, tone, pre) - tone[pre:]))), 0.0, 0)
    fc = gw._filter_state()["compensation"]
    check("the state's filter.compensation: input 2 loaded with its biquads",
          float(fc.get("1", {}).get("on") is True and fc["1"]["biquads"] == len(cal.eq[1]["sos"])), 1.0, 0)

    print("4. Windows' volume against the calibration's")
    ok, _ = cal.volume_status()
    check("the same volume: no warning", float(ok), 1.0, 0)
    vol["output"] = (-10.0, False)
    ok, msg = cal.volume_status()
    print(f"   {msg}")
    check("the output moved by 4 dB: a warning", float(ok), 0.0, 0)
    vol["output"] = (-6.0, False)

    print("5. The file and its CSV parts")
    await cal.handle({"action": "file", "op": "save", "name": "bench state 1", "note": "check"})
    k_in = cal.k("input", 1)
    await cal.handle({"action": "file", "op": "new"})
    check("a new calibration has no factor", float(cal.k("input", 1) is None), 1.0, 0)
    await cal.handle({"action": "file", "op": "load", "name": "bench state 1"})
    check("loaded back: K_in", cal.k("input", 1), k_in, 0)
    check("loaded back: the equaliser's biquads", len(cal.eq[1]["sos"]), n_eq, 0)
    text = cal.csv_part("inputs")
    await cal.handle({"action": "file", "op": "new"})
    await cal.handle({"action": "import_csv", "part": "factors", "text": text})
    check("the inputs' CSV imported back: K_in", cal.k("input", 1), k_in, 1e-9)
    curve = C.read_curve(CW.CalibrationService.csv_part(gw.calibration, "curve-1") or "1 0\n2 0\n")
    check("the curve's CSV export, when there is no curve, refused (None)", float(cal.csv_part("curve-1") is None), 1.0, 0)
    st = cal.state()
    check("the state lists the saved file", float("bench state 1" in st["files"]), 1.0, 0)
    check("pages that show the calibration got its view", float(any(p.get("type") == "calibration_view"
                                                                    for p in pages)), 1.0, 0)


asyncio.run(run())
print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
sys.exit(1 if FAILED else 0)
