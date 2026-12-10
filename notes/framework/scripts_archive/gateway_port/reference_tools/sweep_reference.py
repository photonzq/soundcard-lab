"""Generate reference test data for the C++ sweeper port (sweep_calc + sweeper) from frontend/scm_client/sweeper.py."""
import asyncio
import base64
import json
import math
import pathlib
import struct
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))

from scm_client import layout as L
from scm_client import measure
from scm_client import sweeper as SW


def b64_f64(arr):
    return base64.b64encode(np.asarray(arr, dtype=np.float64).tobytes()).decode("ascii")


def b64_f32(arr):
    return base64.b64encode(np.asarray(arr, dtype=np.float32).tobytes()).decode("ascii")


def b64_bytes(b):
    return base64.b64encode(b).decode("ascii")


def sanitize(v):
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, float):
        return None if not math.isfinite(v) else v
    if isinstance(v, np.floating):
        fv = float(v)
        return None if not math.isfinite(fv) else fv
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, list):
        return [sanitize(x) for x in v]
    if isinstance(v, tuple):
        return [sanitize(x) for x in v]
    if isinstance(v, dict):
        return {k: sanitize(val) for k, val in v.items()}
    return v


def build_calc_cases():
    out = {}

    # 1. Window & power_spectrum & measure_point
    out["window_256"] = [float(v) for v in SW.window(256)]
    out["window_257"] = [float(v) for v in SW.window(257)]

    fs = 48000.0
    n = 4096
    t = np.arange(n, dtype=np.float64) / fs
    rng = np.random.default_rng(12345)
    sig = (0.5 * np.sin(2.0 * math.pi * 1000.0 * t + 0.3)
           + 0.005 * np.sin(2.0 * math.pi * 2000.0 * t + 0.7)
           + 0.002 * np.sin(2.0 * math.pi * 3000.0 * t + 1.1)
           + 1e-5 * rng.standard_normal(n))
    p, enbw = SW.power_spectrum(sig)
    m_hit = SW.measure_point(sig, fs, 1000.0, 20.0, 20000.0, 9)
    m_miss = SW.measure_point(sig, fs, 5000.0, 20.0, 20000.0, 9)
    out["spectrum_case"] = {
        "fs": fs, "n": n, "freq_hz": 1000.0, "f_lo": 20.0, "f_hi": 20000.0,
        "sig_f64_b64": b64_f64(sig),
        "enbw": float(enbw),
        "p_sample_idx": [0, 1, 85, 86, 171, 256, n // 2],
        "p_sample_val": [float(p[i]) for i in [0, 1, 85, 86, 171, 256, n // 2]],
        "measure_hit": sanitize(m_hit),
        "measure_miss": m_miss is not None,
    }

    # 2. level_list, freq_list, effective_order, step_list
    lv_cases = []
    for name, args in [
        ("rising", (-60.0, 0.0, 10.0)),
        ("short_end", (-60.0, -5.0, 10.0)),
        ("single", (-20.0, -20.0, None)),
        ("nan_start", (float("nan"), 0.0, 5.0)),
        ("inverted", (-10.0, -20.0, 5.0)),
        ("too_low", (-150.0, 0.0, 10.0)),
        ("too_high", (-20.0, 1.0, 5.0)),
        ("bad_step", (-20.0, 0.0, 0.0)),
        ("too_many", (-140.0, 0.0, 0.05)),
    ]:
        try:
            res = SW.level_list(*args)
            lv_cases.append({"name": name, "args": sanitize(list(args)), "ok": True, "values": res})
        except ValueError as e:
            lv_cases.append({"name": name, "args": sanitize(list(args)), "ok": False, "error": str(e)})
    out["level_list"] = lv_cases

    fq_cases = []
    for name, args in [
        ("single_none", (1000.0, None, None)),
        ("single_eq", (1000.0, 1000.0, 10.0)),
        ("log_3dec", (20.0, 20000.0, 6.0)),
        ("zero_start", (0.0, 1000.0, 6.0)),
        ("stop_le_start", (1000.0, 500.0, 6.0)),
        ("bad_ppd", (20.0, 20000.0, 0.5)),
        ("too_many", (20.0, 20000.0, 1000.0)),
    ]:
        try:
            res = SW.freq_list(*args)
            fq_cases.append({"name": name, "args": sanitize(list(args)), "ok": True, "values": res})
        except ValueError as e:
            fq_cases.append({"name": name, "args": sanitize(list(args)), "ok": False, "error": str(e)})
    out["freq_list"] = fq_cases

    # 3. twin_tones & stimulus_rms
    twins = []
    for stim, f, lv, rate in [
        ("tone", 1000.0, -12.0, 48000.0),
        ("smpte", 7000.0, -6.0, 48000.0),
        ("din", 8000.0, -10.0, 96000.0),
        ("aes17", 7993.0, -3.0, 48000.0),
        ("ccif", 19000.0, -12.0, 48000.0),
    ]:
        entry = {"stimulus": stim, "freq": f, "level": lv, "fs": rate,
                 "period": SW.twin_period(rate),
                 "rms": SW.stimulus_rms(stim, lv, f, rate)}
        if stim != "tone":
            entry["tones"] = SW.twin_tones(stim, f, lv, rate)
        twins.append(entry)
    out["twins"] = twins

    # 4. harmonics_iarg & harmonics_rows
    class FakeResult:
        def __init__(self, raw, values, flag_set=0):
            self.raw = raw
            self.values = values
            self.flag_set = flag_set

    raw_hdr = bytearray(256)
    struct.pack_into("<Q", raw_hdr, SW.HARM_INFO_OFFSET, 42)
    hvals = np.zeros((2, 25), dtype=np.float64)
    hvals[0, 0] = 1.0
    hvals[0, 1] = 1000.0
    hvals[0, 2] = 24000.0
    hvals[0, 3] = 500.0
    hvals[0, 4] = 0.012
    hvals[0, 5] = 0.5
    hvals[0, 6] = 0.25
    hvals[0, 7] = 0.005
    hvals[0, 8] = -0.4
    hvals[0, 9] = 0.002
    hvals[0, 10] = 1.1
    hvals[1, 0] = 1.0
    hvals[1, 1] = 1000.0
    hvals[1, 5] = 0.25
    hvals[1, 6] = -0.1
    fres = FakeResult(bytes(raw_hdr), hvals)
    out["harmonics"] = {
        "iarg_raw_periods": SW.harmonics_iarg(0b11, "periods", False),
        "iarg_flt_hann": SW.harmonics_iarg(0b01, "hann", True),
        "raw_hdr_b64": b64_bytes(bytes(raw_hdr)),
        "values_f64_b64": b64_f64(hvals),
        "rows_match": SW.harmonics_rows(fres, 42),
        "rows_mismatch_none": SW.harmonics_rows(fres, 99) is None,
    }

    # 5. fill_harmonics + readings + all_readings + stop_rule
    rec0 = SW.blank_point(0, 0, -6.0, 1000.0, 5)
    amps = [0.5, 0.005, 0.002, 0.0005, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    SW.fill_harmonics(rec0, amps, 4.0, 5, 48000.0, 1000.0)
    SW.fill_spectrum(rec0, m_hit)
    out["fill_case"] = sanitize(rec0)

    # Synthetic 1D level sweep points showing DR near -60 dBFS, compression, THD+N target, clipping
    pts = []
    levels_grid = [-80.0, -60.0, -40.0, -20.0, -10.0, -5.0, -2.0, 0.0]
    gains = [-0.2, 0.0, 0.05, 0.0, -0.3, -0.8, -1.6, -3.0]
    snrs = [25.0, 45.0, 65.0, 82.0, 86.0, 84.0, 75.0, 60.0]
    thdns = [-24.0, -44.0, -64.0, -78.0, -72.0, -48.0, -32.0, -20.0]
    for idx, (lv, g, snr, td) in enumerate(zip(levels_grid, gains, snrs, thdns)):
        p = SW.blank_point(idx, 0, lv, 1000.0, 5)
        p["input_dbfs"] = lv + g
        p["gain_db"] = g
        p["snr_db"] = snr
        p["thdn_db"] = td
        p["thdn_pct"] = 100.0 * 10.0 ** (td / 20.0)
        p["clipped"] = (lv == 0.0)
        if lv == 0.0:
            p["stopped_by"] = "clip"
        pts.append(p)
    plan_lv = {"order": "levels_inner", "levels": levels_grid, "freqs": [1000.0], "thdn_target_pct": 1.0}
    out["readings_level"] = {
        "points": sanitize(pts),
        "levels": levels_grid,
        "freqs": [1000.0],
        "thdn_target_pct": 1.0,
        "readings": sanitize(SW.all_readings(pts, plan_lv)),
    }

    # Stop rule checks
    stops_cfg = {"thdn_db": -30.0, "compression_db": 1.0}
    sr_cases = []
    for name, rec, earlier, lk in [
        ("clip", pts[-1], pts[:-1], True),
        ("thdn", {**pts[6], "thdn_db": -25.0}, pts[:6], True),
        ("compression", pts[6], pts[:6], True),
        ("too_few_clear", pts[6], pts[:3], True),
        ("freq_kind_no_comp", pts[6], pts[:6], False),
        ("none", pts[4], pts[:4], True),
    ]:
        # Replicate SweepService._stop_rule directly
        rule = None
        if rec["clipped"]:
            rule = "clip"
        elif rec["thdn_db"] is not None and rec["thdn_db"] > stops_cfg["thdn_db"]:
            rule = "thdn"
        elif lk and rec["gain_db"] is not None:
            base = [q for q in earlier if SW._clear(q)]
            if len(base) >= 3 and rec["gain_db"] - float(np.median([q["gain_db"] for q in base])) < -stops_cfg["compression_db"]:
                rule = "compression"
        sr_cases.append({"name": name, "rule": rule or ""})
    out["stop_rules"] = sr_cases

    # 6. output_limit_refusal
    ol_steps = SW.step_list([-20.0, -6.0, 0.0], [1000.0], "levels_inner")
    ol_cases = []
    for name, stops, outputs, stim, k_out in [
        ("no_limits", {}, 0b1, "tone", {}),
        ("missing_one", {"max_vrms": 2.0}, 0b1, "tone", {}),
        ("missing_two", {"max_vrms": 2.0}, 0b101, "tone", {}),
        ("missing_load", {"max_w": 1.0}, 0b1, "tone", {0: 4.0}),
        ("exceed_vrms", {"max_vrms": 2.0}, 0b1, "tone", {0: 4.0}),
        ("exceed_watts", {"max_w": 0.5, "load_ohm": 8.0}, 0b1, "tone", {0: 4.0}),
        ("within_limits", {"max_vrms": 5.0, "max_w": 5.0, "load_ohm": 8.0}, 0b1, "tone", {0: 4.0}),
        ("twin_exceed_vrms", {"max_vrms": 1.5}, 0b1, "smpte", {0: 4.0}),
    ]:
        p = {"stops": stops, "outputs": outputs, "stimulus": stim}
        ref = SW.output_limit_refusal(p, ol_steps, k_out, 48000.0)
        ol_cases.append({
            "name": name, "stops": stops, "outputs": outputs, "stimulus": stim,
            "k_out": {str(k): v for k, v in k_out.items()},
            "refusal": ref or "",
        })
    out["output_limits"] = ol_cases

    return out


async def run_service_scenarios():
    """Run SweepService in Python with a mock gateway and record commands, replies, statuses, and results."""
    fs = 48000.0
    dwell_n = 4800   # 100 ms
    settle_n = 1440  # 30 ms

    class FakeCalibration:
        def __init__(self):
            self.k_map = {}

        def k(self, kind, ch):
            return self.k_map.get((kind, ch))

        def eq_response(self, ch, f):
            return np.ones(np.asarray(f).shape, dtype=np.complex128)

        def eq_sos(self, ch):
            return None

        def compensate(self, ch, x, pre):
            return np.asarray(x[pre:], dtype=np.float64)

    class FakeStream:
        def __init__(self, name, rate, channels, gen_fn):
            self.name = name
            self.rate = int(rate)
            self.channels = int(channels)
            self._wc = 100000
            self._gen_fn = gen_fn

        def write_count(self):
            return self._wc

        def advance(self, n):
            self._wc += n

        def copy_range(self, first, end):
            n = end - first
            t = np.arange(n, dtype=np.float64) / self.rate
            return self._gen_fn(t)

    # Monkeypatch SW.copy_range to delegate to our FakeStream
    orig_copy_range = SW.copy_range
    SW.copy_range = lambda stream, first, end: stream.copy_range(first, end)

    class FakeResults:
        def __init__(self):
            self.slots = {"harmonics": True}
            self.next_res = None

        def read(self, slot, newer_than):
            return self.next_res

    class FakeResultObj:
        def __init__(self, req_id, vals, flag_set=0):
            raw = bytearray(256)
            struct.pack_into("<Q", raw, SW.HARM_INFO_OFFSET, req_id)
            self.raw = bytes(raw)
            self.values = vals
            self.flag_set = flag_set

    class FakeGW:
        def __init__(self):
            self.engine = object()
            self.stream = None
            self.results = FakeResults()
            self.state = None
            self.fra_phase = "idle"
            self.meas_cfg = {"f_lo": 20.0, "f_hi": 20000.0, "harmonics": 9}
            self.calibration = FakeCalibration()
            self.tone = {"on": True, "freq_hz": 440.0, "dbfs": -12.0, "channels": 1, "phase_deg": 0.0, "message": ""}
            self.sources = [{"on": False, "message": ""} for _ in range(8)]
            self.source_playing = 0
            self.tasks = set()
            self.state_dirty = False
            self.cmds = []
            self.sent = []
            self.req_counter = 0
            self.current_amp = 0.0
            self.current_freq = 1000.0
            self.current_twin = None

        def _output_slot(self):
            return None, None

        def _fra_shared(self, outputs):
            return {}

        def _filter_correction(self, ch, f):
            return np.ones(np.asarray(f).shape, dtype=np.complex128)

        def _ok(self, r):
            return r["status"] == L.CS_DONE and r["result_code"] == 0

        def _said(self, r):
            return r.get("reply", "")

        async def _broadcast(self, text, view=None, sockets=None):
            self.sent.append({"view": view, "msg": json.loads(text)})

        async def _cmd(self, code, target=0, args=(), iargs=(), text=""):
            self.cmds.append({"code": int(code), "target": int(target),
                              "args": [float(a) for a in args],
                              "iargs": [int(i) for i in iargs], "text": str(text)})
            if code == L.CMD_TONE_SET:
                self.current_freq = float(args[0])
                self.current_amp = float(args[1])
                self.current_twin = None
                self.stream.advance(settle_n + dwell_n + 100)
                return {"status": L.CS_DONE, "result_code": 0, "results": [0, 0, 0, 0], "reply": ""}
            if code == L.CMD_SOURCE_SET:
                parts = [float(x) for x in text.split()]
                self.current_twin = [(parts[0], parts[1]), (parts[2], parts[3])]
                self.stream.advance(settle_n + dwell_n + 100)
                return {"status": L.CS_DONE, "result_code": 0, "results": [0, 0, 0, 0], "reply": ""}
            if code == L.CMD_HARMONICS_MEASURE:
                self.req_counter += 1
                f_req = float(args[0])
                vals = np.zeros((2, 25), dtype=np.float64)
                if self.current_twin is None:
                    # Tone: ch0 gets gain 0 dB with H2=-40 dBc, ch1 ref gets -6 dB
                    a1 = self.current_amp
                    vals[0, 0] = 1.0
                    vals[0, 1] = f_req
                    vals[0, 2] = float(dwell_n)
                    vals[0, 3] = 100.0
                    vals[0, 5] = a1
                    vals[0, 6] = 0.1
                    vals[0, 7] = a1 * 0.01
                    vals[1, 0] = 1.0
                    vals[1, 1] = f_req
                    vals[1, 5] = a1 * 0.5
                else:
                    # Twin tone: match requested tone amplitude
                    amp = 0.0
                    for tf, ta in self.current_twin:
                        if abs(tf - f_req) < 1e-6:
                            amp = ta
                    vals[0, 0] = 1.0
                    vals[0, 1] = f_req
                    vals[0, 2] = float(dwell_n)
                    vals[0, 5] = amp
                    vals[1, 0] = 1.0
                    vals[1, 1] = f_req
                    vals[1, 5] = amp * 0.5
                self.results.next_res = FakeResultObj(self.req_counter, vals)
                return {"status": L.CS_DONE, "result_code": 0,
                        "results": [float(self.req_counter), 0, 0, 0], "reply": ""}
            return {"status": L.CS_DONE, "result_code": 0, "results": [0, 0, 0, 0], "reply": ""}

    scenarios = {}

    # Scenario A: 3-step tone level sweep (levels -20, -10, 0 dBFS at 1 kHz; step at 0 dBFS clips -> stop rule!)
    gw = FakeGW()
    def tone_gen(t):
        a = gw.current_amp
        f = gw.current_freq
        # Level-dependent H2 so THD+N crosses the 1% target cleanly between -20 and -10 dBFS; peak hits 1.0 at 0 dBFS
        h2 = (0.002 + 0.05 * a) * a
        ch0 = a * np.sin(2.0 * math.pi * f * t) + h2 * np.sin(2.0 * math.pi * 2.0 * f * t)
        ch1 = 0.5 * a * np.sin(2.0 * math.pi * f * t)
        return np.column_stack([ch0, ch1]).astype(np.float32)

    gw.stream = FakeStream("scm-str-0", fs, 2, tone_gen)
    svc = SW.SweepService(gw)
    start_msg = {
        "type": "sweep", "action": "start",
        "levels": {"start_dbfs": -20.0, "stop_dbfs": 0.0, "step_db": 10.0},
        "freqs": {"start_hz": 1000.0},
        "order": "levels_inner", "stimulus": "tone",
        "outputs": 1, "response": 0, "reference": 1, "input": "raw",
        "settle_ms": 30.0, "dwell_ms": 100.0, "window": "periods", "harmonics": 4,
        "stops": {}, "thdn_target_pct": 1.0,
    }
    await svc.handle(start_msg)
    if svc.task is not None:
        await svc.task
    scenarios["tone_level_clip"] = {
        "start_msg": start_msg,
        "cmds": gw.cmds,
        "sent": gw.sent,
        "state": svc.state(),
    }

    # Scenario B: 1-step CCIF twin-tone sweep at -12 dBFS, 19 kHz
    gw2 = FakeGW()
    def ccif_gen(t):
        (f1, a1), (f2, a2) = gw2.current_twin
        ch0 = (a1 * np.sin(2.0 * math.pi * f1 * t)
               + a2 * np.sin(2.0 * math.pi * f2 * t)
               + 0.002 * a1 * np.sin(2.0 * math.pi * (f2 - f1) * t)
               + 0.001 * a1 * np.sin(2.0 * math.pi * (2.0 * f1 - f2) * t))
        ch1 = 0.5 * ch0
        return np.column_stack([ch0, ch1]).astype(np.float32)

    gw2.stream = FakeStream("scm-str-0", fs, 2, ccif_gen)
    svc2 = SW.SweepService(gw2)
    ccif_msg = {
        "type": "sweep", "action": "start",
        "levels": {"start_dbfs": -12.0, "stop_dbfs": -12.0, "step_db": 1.0},
        "freqs": {"start_hz": 19000.0},
        "order": "levels_inner", "stimulus": "ccif",
        "outputs": 1, "response": 0, "reference": 1, "input": "raw",
        "settle_ms": 30.0, "dwell_ms": 100.0, "window": "periods", "harmonics": 4,
        "stops": {}, "thdn_target_pct": 1.0,
    }
    await svc2.handle(ccif_msg)
    if svc2.task is not None:
        await svc2.task
    scenarios["twin_ccif"] = {
        "start_msg": ccif_msg,
        "cmds": gw2.cmds,
        "sent": gw2.sent,
        "state": svc2.state(),
    }

    SW.copy_range = orig_copy_range
    return scenarios


def main():
    data = build_calc_cases()
    data["scenarios"] = asyncio.run(run_service_scenarios())
    out_path = ROOT / "gateway" / "checks" / "data" / "sweep_calc.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(sanitize(data), indent=1, allow_nan=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
