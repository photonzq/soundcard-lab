"""Reference values for the compiled gateway's impedance page (gateway/checks/impedance_check.cpp), from the Python
code it ports: frontend/scm_client/impedance.py (the formulas) and frontend/scm_client/impedanceweb.py (the service).

Writes two files into gateway/checks/data/:

  impedance_formulas.json  every formula of impedance.py on representative inputs: the element impedances of Eq. (30),
                           the raw impedance (Eqs. 1, 2), the coordinate, the parameters of both modes in every branch
                           of the stand-ins (Table 3), the corrected impedance (Eqs. 28, 29), Eq. (5), the interpolation
                           (linear and PCHIP, with missing points and frequencies outside the range), the whole
                           correction for every combination of skipped steps in both modes with its flags and the checks
                           of Section 5.7, the representations of Eq. (27) for resistors, capacitors, inductors and
                           complex loads, the swap check, the resistance text, the flag names, the ZMA and CSV texts and
                           the stepped sine's rows.
  impedance_service.json   a sequence of page messages, FRA results and statuses and lock-in snapshots given to the
                           ImpedanceService with a small stand-in for the gateway (no event loop of the gateway, no
                           engine), and after each the service's state, its latest result, status and spot messages and
                           the engine commands it sent; at some points the CSV, ZMA, Files-page trace and current set.

The fixtures are simulated as frontend/checks/impedance_check.py simulates them (random values for testing the
algebra). The clock is fixed so that the times in the state agree.

    python gateway/tools/impedance_reference.py"""
import asyncio
import itertools
import json
import math
import random
import sys
import tempfile
import time as _time
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
from scm_client import impedance as IM  # noqa: E402
from scm_client import impedanceweb as W  # noqa: E402
from scm_client import layout as L  # noqa: E402
import impedance_check as IC  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"
T0 = 1765400000.25  # the fixed clock (time.time) of the service


def c(a):
    a = np.asarray(a, dtype=complex)
    return {"re": [float(v) for v in a.real.ravel()], "im": [float(v) for v in a.imag.ravel()]}


def r(a):
    return [float(v) for v in np.asarray(a, dtype=float).ravel()]


def copt(a):
    return None if a is None else c(a)


# ---- the formulas ------------------------------------------------------------------------------------------------------

def devices(f):
    """Representative loads: resistors, a capacitor, an inductor with its resistance, series and parallel RLC, a
    loudspeaker's electrical model, a negative resistance."""
    w = 2 * np.pi * f
    spk_re, spk_le, f_s, q_ms, r_es = 6.1, 0.4e-3, 55.0, 3.0, 40.0
    z_mot = r_es / (1 + 1j * q_ms * (f / f_s - f_s / f))
    return {
        "resistor 47 ohm": np.full(f.shape, 47.0 + 0j),
        "resistor 0.05 ohm": np.full(f.shape, 0.05 + 0j),
        "resistor 220 kohm": np.full(f.shape, 2.2e5 + 0j),
        "capacitor 1 uF": 1 / (1j * w * 1e-6),
        "inductor 10 mH + 2 ohm": 2.0 + 1j * w * 10e-3,
        "series RLC": 10.0 + 1j * w * 1e-3 + 1 / (1j * w * 2.2e-6),
        "parallel RC": 1 / (1 / 1e3 + 1j * w * 100e-9),
        "loudspeaker": spk_re + 1j * w * spk_le + z_mot,
        "negative resistance": -20.0 + 1j * w * 1e-4,
    }


def formulas():
    random.seed(23)
    out = {}
    f = np.geomspace(20, 20e3, 9)

    out["element_z"] = []
    for spec in ({"ohm": 100.0, "extra": "none", "c_pf": 0.0, "l_nh": 0.0},
                 {"ohm": 1e5, "extra": "c", "c_pf": 2.5, "l_nh": 0.0},
                 {"ohm": 0.5, "extra": "l", "c_pf": 0.0, "l_nh": 120.0},
                 {"ohm": 1e3, "extra": "c", "c_pf": 0.0, "l_nh": 7.0}):
        out["element_z"].append({"spec": spec, "f": r(f), "z": c(IM.element_z(spec, f))})

    h_cases = np.array([0.0741 * np.exp(1j * np.radians(2.0)), 0.5 - 0.2j, 1.0 + 0j, 0j, 2.0 + 1.0j, -0.3 + 0.01j,
                        complex(np.nan, 0.0), 1e-9 + 1e-12j])
    z_r = IM.element_z({"ohm": 100.0, "extra": "c", "c_pf": 1.5}, np.geomspace(20, 20e3, h_cases.size))
    out["raw_z"] = [{"mode": m, "h": c(h_cases), "r": c(z_r), "z": c(IM.raw_z(h_cases, z_r, m))} for m in IM.MODES]
    out["coordinate"] = [{"h_m": c(h_cases), "h_thru": c(np.full(h_cases.shape, 0.98 + 0.01j)),
                          "out": c(IM.coordinate(h_cases, np.full(h_cases.shape, 0.98 + 0.01j)))}]
    out["parallel"] = [{"a": c(z_r), "b": c(h_cases * 300), "out": c(IM.parallel(z_r, h_cases * 300))}]

    # the parameters in every branch: coordinates from simulated fixtures, each subset of open, short and load
    out["series_parameters"], out["shunt_parameters"], out["corrected"], out["osl"] = [], [], [], []
    for mode in IM.MODES:
        fx = IC.Fixture(f, mode)
        spec, z_std = IC.random_std(f)
        h_thru = fx.g * (1 + fx.k) * np.ones(f.shape)
        st = fx.steps(z_std)
        coords = {k: IM.coordinate(st[k]["h"], h_thru) for k in ("open", "short", "load")}
        z_rr = IM.element_z(fx.r_spec, f)
        for input_type in ("line", "mic"):
            y_in2 = 1.0 / IM.INPUT_TYPES[input_type]
            for keep in itertools.product((False, True), repeat=3):
                w = {k: (coords[k] if kp else None) for k, kp in zip(("open", "short", "load"), keep)}
                fn = IM.series_parameters if mode == "series" else IM.shunt_parameters
                p = fn(w, z_std, z_rr, y_in2)
                out[f"{mode}_parameters"].append({
                    "w": {k: copt(v) for k, v in w.items()}, "z_std": c(z_std), "z_r": c(z_rr), "y_in2": y_in2,
                    "out": {k: c(v) for k, v in p.items()}})
                if input_type == "line":
                    h_m = fx.measured(devices(f)["loudspeaker"])
                    out["corrected"].append({"mode": mode, "h_m": c(h_m), "h_thru": c(h_thru),
                                             "p": {k: c(v) for k, v in p.items()},
                                             "z": c(IM.corrected(mode, h_m, h_thru, p))})
        h_x = fx.measured(devices(f)["series RLC"])
        out["osl"].append({"m_o": c(st["open"]["h"]), "m_s": c(st["short"]["h"]), "m_l": c(st["load"]["h"]),
                           "m_x": c(h_x), "z_std": c(z_std),
                           "z": c(IM.osl(st["open"]["h"], st["short"]["h"], st["load"]["h"], h_x, z_std))})

    # the interpolation
    out["interpolate"] = []
    fc = np.geomspace(30, 15e3, 11)
    vals = (0.3 + 0.1 * np.log(fc)) * np.exp(1j * np.sin(np.log(fc)))
    vals_nan = vals.copy()
    vals_nan[4] = complex(np.nan, 0.0)
    fq = np.concatenate([[0.0, -5.0, 10.0, 30.0], np.geomspace(31, 14e3, 9), [15e3, 15e3 * (1 + 1e-12), 4e4]])
    fc_unsorted = fc[[3, 0, 7, 1, 10, 2, 5, 4, 9, 6, 8]]
    for method in ("linear", "pchip"):
        for name, fcal, v in (("sorted", fc, vals), ("missing point", fc, vals_nan),
                              ("unsorted", fc_unsorted, vals[[3, 0, 7, 1, 10, 2, 5, 4, 9, 6, 8]]),
                              ("one point", fc[:1], vals[:1]), ("two points", fc[:2], vals[:2]),
                              ("monotone steps", fc, np.array([0, 0, 1, 1, 1, 3, 3, 2, 2, 2, 5]) + 1j * np.arange(11)),
                              ("no points", fc[:0], vals[:0])):
            o, outside = IM.interpolate(fcal, v, fq, method)
            out["interpolate"].append({"name": name, "method": method, "f_cal": r(fcal), "values": c(v), "f": r(fq),
                                       "out": c(o), "outside": [bool(x) for x in outside]})

    # the whole correction: both modes, every combination of skipped steps, both interpolations; the steps on their own
    # grid, the device on a wider one (some frequencies outside), a missing point in a step and in the device
    out["correct"] = []
    f_steps = np.geomspace(20, 20e3, 17)
    f_dev = np.geomspace(10, 30e3, 23)
    loads = list(devices(f_dev).items())
    case = 0
    for mode in IM.MODES:
        seed = 100 + len(mode)
        random.seed(seed)
        fx_s = IC.Fixture(f_steps, mode)
        random.seed(seed)
        fx_d = IC.Fixture(f_dev, mode)
        std_spec = ({"ohm": 1000.0, "extra": "c", "c_pf": 0.5, "l_nh": 0.0} if mode == "series"
                    else {"ohm": 1e5, "extra": "l", "c_pf": 0.0, "l_nh": 30.0})
        steps_all = fx_s.steps(IM.element_z(std_spec, f_steps))
        steps_all["short"]["h"] = steps_all["short"]["h"].copy()
        steps_all["short"]["h"][5] = complex(np.nan, np.nan)
        r_spec = dict(fx_s.r_spec, l_nh=0.0)
        for skip in itertools.product((False, True), repeat=4):
            for method in ("linear", "pchip"):
                name, z_dev = loads[case % len(loads)]
                case += 1
                h_m = fx_d.measured(z_dev)
                h_m[7] = complex(np.nan, np.nan)
                steps = {s: (None if sk else {"f": steps_all[s]["f"], "h": steps_all[s]["h"]})
                         for s, sk in zip(IM.STEPS, skip)}
                input_type = ("line", "mic", "instrument")[case % 3]
                res = IM.correct(mode, f_dev, h_m, steps, r_spec, std_spec, input_type, method)
                coherence = np.linspace(0.8, 1.0, f_dev.size)
                coherence[3] = np.nan
                rate = (48000, None, 96000)[case % 3]
                limits = {"compensation": 0.05} if case % 5 == 0 else None
                bits = IM.flags(mode, f_dev, res, r_spec["ohm"], coherence=coherence if case % 4 else None,
                                sample_rate=rate, limits=limits)
                measured = [s for s in IM.STEPS if steps[s] is not None]
                checks = IM.step_checks(mode, res, r_spec, input_type, measured)
                out["correct"].append({
                    "load": name, "mode": mode, "method": method, "f": r(f_dev), "h_m": c(h_m),
                    "steps": {s: (None if v is None else {"f": r(v["f"]), "h": c(v["h"])}) for s, v in steps.items()},
                    "r_spec": r_spec, "std_spec": std_spec, "input_type": input_type,
                    "out": {"z": c(res["z"]), "z_raw": c(res["z_raw"]), "h_thru": c(res["h_thru"]), "x": c(res["x"]),
                            "r_eff": c(res["r_eff"]), "y": c(res["y"]), "z_l": c(res["z_l"]),
                            "outside": [bool(x) for x in res["outside"]],
                            "coords": {k: copt(v) for k, v in res["coords"].items()}},
                    "coherence": r(coherence) if case % 4 else None, "sample_rate": rate, "limits": limits,
                    "flags": [int(b) for b in bits], "measured": measured, "step_checks": checks})

    # the representations
    out["representations"] = []
    fr = np.geomspace(20, 20e3, 7)
    for name, z in devices(fr).items():
        rep = IM.representations(fr, z)
        out["representations"].append({"load": name, "f": r(fr), "z": c(z), "out": {k: r(v) for k, v in rep.items()}})
    zz = np.array([0j, complex(np.inf, 0), complex(np.nan, 1.0), 5 + 0j, 1j, -1j, complex(3, np.inf)])
    fz = np.full(zz.shape, 1000.0)
    out["representations"].append({"load": "edge values", "f": r(fz), "z": c(zz),
                                   "out": {k: r(v) for k, v in IM.representations(fz, zz).items()}})

    out["swap_check"] = []
    ho, hs = np.full(5, 0.98 + 0.01j), np.full(5, 0.02 + 0.001j)
    for mode in IM.MODES:
        for a, b in ((ho, hs), (hs, ho), (np.full(5, np.nan + 0j), hs), (ho, ho)):
            out["swap_check"].append({"mode": mode, "h_open": c(a), "h_short": c(b), "out": IM.swap_check(mode, a, b)})

    out["ohm"] = [{"v": v, "out": IM._ohm(v)} for v in (0.0, 1e-5, 4.2e-4, 0.0033, 0.5, 1.0, 47.0, 999.95, 4700.0,
                                                         -2200.0, 6.8e4, 1e6, 3.3e7, math.inf, -math.inf, math.nan)]
    out["flag_text"] = [{"bits": b, "out": IM.flag_text(b)} for b in (0, 1, 2, 3, 64 + 8, 512 + 256 + 1, 1023)]

    # files
    cc = out["correct"][3]
    f_c = np.array(cc["f"])
    z_c = np.array(cc["out"]["z"]["re"]) + 1j * np.array(cc["out"]["z"]["im"])
    h_c = np.array(cc["h_m"]["re"]) + 1j * np.array(cc["h_m"]["im"])
    coh_c = np.linspace(0.8, 1.0, f_c.size)
    coh_c[2] = np.nan
    bits_c = np.array(cc["flags"])
    header = ["impedance sweep, run 4, measured 2026-01-01T00:00:00", "mode: series; R: 100 Ω", "", "flags: 1=ratio"]
    out["zma"] = [{"f": r(f_c), "z": c(z_c), "out": IM.zma_text(f_c, z_c)},
                  {"f": [], "z": c(np.zeros(0)), "out": IM.zma_text([], np.zeros(0, complex))}]
    out["csv"] = [{"f": r(f_c), "z": c(z_c), "h_m": c(h_c), "coherence": r(coh_c), "flags": [int(b) for b in bits_c],
                   "header": header, "out": IM.csv_text(f_c, z_c, h_c, coh_c, bits_c, header)},
                  {"f": r(f_c), "z": c(z_c), "h_m": c(h_c), "coherence": None, "flags": [int(b) for b in bits_c],
                   "header": [], "out": IM.csv_text(f_c, z_c, h_c, None, bits_c, [])}]

    rows = [[20.0, 200.0, 2000.0, 20000.0], [-3.0, None, 0.5, -40.0], [10.0, 20.0, None, -170.0],
            [-3.0, None, 0.5, -40.0], [10.0, 20.0, None, -170.0], [0.99, 0.5, None, 1.0]]
    out["from_fra_rows"] = []
    for rr in (rows, rows[:3]):
        fv, hv, coh = IM.from_fra_rows(rr)
        out["from_fra_rows"].append({"rows": rr, "f": r(fv), "h": c(hv), "coherence": r(coh)})
    return out


# ---- the service ------------------------------------------------------------------------------------------------------

class StandIn:
    """What ImpedanceService uses of the gateway, without an engine: commands are recorded and answered with a run
    number; the tone and the lock-in do nothing (their parts are not part of this check); input_info is empty, as the
    compiled gateway's is without an engine's state."""

    def __init__(self, folder):
        self.state_dirty = False
        self.sent = []
        self.run_no = 0
        self.files = types.SimpleNamespace(folder=folder)
        self.lockin_cfg = {"demods": [{"on": False} for _ in range(8)], "stats_window": 30.0, "message": ""}
        self.tone = {"on": False, "freq_hz": 1000.0, "message": ""}
        self.fra_phase = "idle"
        self.fra_outputs = 1

    async def _cmd(self, code, target=0, args=(), iargs=(), text=""):
        self.sent.append({"code": code, "target": target, "args": [float(a) for a in args],
                          "iargs": [int(i) for i in iargs]})
        self.run_no += 1
        return {"status": L.CS_DONE, "result_code": 0, "results": [float(self.run_no), 21.0, 0.0, 0.0], "reply": "ok"}

    @staticmethod
    def _ok(res):
        return res["status"] == L.CS_DONE and res["result_code"] == 0

    async def _broadcast(self, data, view=None, sockets=None):
        pass

    def input_info(self):
        return {}

    def _fra_warning(self, mask):
        return ""

    async def _tone(self, m):
        pass

    async def _lockin_message(self, m):
        pass


def rows_of(f, h, coherence=0.999, missing=()):
    """The stepped sine's rows as the gateway hands them over (fra_result's rows), None where no value."""
    db = list(map(float, 20 * np.log10(np.abs(h))))
    deg = list(map(float, np.degrees(np.angle(h))))
    coh = [float(coherence)] * len(f)
    for i in missing:
        db[i] = deg[i] = coh[i] = None
    return [list(map(float, f)), db, deg, list(db), list(deg), coh]


def service():
    W.time = types.SimpleNamespace(time=lambda: T0, strftime=_time.strftime, localtime=_time.localtime)
    tmp = tempfile.mkdtemp(prefix="impedance-reference-")
    gw = StandIn(tmp)
    svc = W.ImpedanceService(gw)
    events = []
    last = {"result": None}

    def snapshot(ev, extra=False):
        ev["state"] = json.loads(json.dumps(svc.state()))
        result = svc.result if svc.result is not None else {"type": "impedance_result", "f": []}
        text = json.dumps(result)
        ev["result"] = "same" if text == last["result"] else json.loads(text)  # "same": as at the event before
        last["result"] = text
        ev["spot"] = svc.spot_last
        ev["status"] = svc.last_status
        if extra:
            ev["csv"] = svc.csv() if svc.result_arrays is not None else None
            ev["zma"] = svc.zma() if svc.result_arrays is not None else None
            ev["trace"] = svc.trace()
            text = json.dumps(svc.set_record(svc.cfg["set_name"] or "unsaved", svc.cfg["set_comment"]), indent=1,
                              allow_nan=False)  # as /impedance/set/current.json sends it
            ev["current_set"] = json.loads(text)
            ev["current_set_text"] = text
            if svc.cfg["set_name"]:  # the saved set's file as written (CRLF on Windows)
                p = Path(tmp) / "impedance_sets" / f"{svc.cfg['set_name']}.json"
                ev["set_file"] = {"name": svc.cfg["set_name"],
                                  "text": p.read_bytes().decode("utf-8") if p.exists() else None}
        events.append(ev)

    async def msg(m, page=0, extra=False):
        n = len(gw.sent)
        mm = dict(m, type="impedance")
        if page:
            mm["_socket"] = page
        await svc.handle(mm)
        snapshot({"kind": "msg", "msg": dict(m, type="impedance"), "page": page, "commands": gw.sent[n:]}, extra)

    async def fra_result(rows, reference=0, response=1, run=None):
        run = svc.pending["run"] if run is None else run
        try:
            await svc.on_fra_result(run, rows, {"reference": reference, "response": response})
            raised = ""
        except ValueError as e:  # an error in the correction after the step was stored (not caught there)
            raised = str(e)
        snapshot({"kind": "fra_result", "run": run, "rows": rows, "reference": reference, "response": response,
                  "commands": [], "raised": raised})

    async def fra_status(status):
        await svc.on_fra_status(dict(status))
        snapshot({"kind": "fra_status", "status_in": json.dumps(status), "commands": []})

    async def lockin(snap):
        await svc.on_lockin(snap)
        snapshot({"kind": "lockin", "snap": json.loads(json.dumps(snap)), "commands": []})  # a copy: the caller
        # changes its snapshot afterwards

    async def spot_on(on):
        svc.spot["on"] = on
        snapshot({"kind": "spot_on", "on": on, "commands": []})

    async def measure_and_read(role, h, f, **kw):
        await msg({"action": "measure", "role": role})
        await fra_result(rows_of(f, h, **kw))

    async def run():
        for mode in ("series", "shunt"):
            f = np.geomspace(20, 20e3, 21)
            random.seed(31 if mode == "series" else 37)
            fx = IC.Fixture(f, mode)
            std_spec = ({"ohm": 1000.0, "extra": "c", "c_pf": 0.5, "l_nh": 0.0} if mode == "series"
                        else {"ohm": 1e5, "extra": "c", "c_pf": 0.5, "l_nh": 0.0})
            z_std = IM.element_z(std_spec, f)
            z_dev = devices(f)["loudspeaker" if mode == "series" else "parallel RC"]
            readings = {"thru": fx.g * (1 + fx.k) * np.ones(f.shape), "open": fx.measured(None),
                        "short": fx.measured(np.zeros(f.shape)), "load": fx.measured(z_std),
                        "device": fx.measured(z_dev)}
            await msg({"action": "settings", "mode": mode, "u1": 0, "u2": 1, "input_type": "line", "points": 21,
                       "low_hz": 20, "high_hz": 20000, "r": fx.r_spec, "std": std_spec,
                       "skip": {s: False for s in IM.STEPS}})
            await msg({"action": "measure", "role": "thru"})
            await fra_status({"type": "fra_status", "run": svc.pending["run"], "phase": "measuring", "done": 3,
                              "total": 21, "message": "ok"})
            await fra_result(rows_of(f, readings["thru"]))
            for role in ("open", "short", "load"):
                await measure_and_read(role, readings[role], f)
            await measure_and_read("device", readings["device"], f, missing=(4,))
            await msg({"action": "hello"}, page=3, extra=True)
            # Section 5.6: the step that shows a swap is refused
            role = "short" if mode == "series" else "open"
            await measure_and_read(role, 1 / readings[role], f)
            await msg({"action": "settings", "skip": {"short": True}})
            await msg({"action": "settings", "skip": {"short": False}, "interp": "pchip"})
            # a failed run, and a result whose inputs are not the ones asked for
            await msg({"action": "measure", "role": "device"})
            await fra_status({"type": "fra_status", "run": svc.pending["run"], "phase": "failed", "done": 0,
                              "total": 21, "message": "no signal"})
            await msg({"action": "measure", "role": "device"})
            await fra_result(rows_of(f, readings["device"]), reference=1, response=0)
            await fra_status({"type": "fra_status", "run": 999, "phase": "done", "done": 21, "total": 21,
                              "message": "done"})
            # calibration sets
            name = f"bench {mode}"
            await msg({"action": "set_save", "name": " " + name + " ", "comment": "check set"}, extra=True)
            for s in IM.STEPS:
                await msg({"action": "clear", "role": s})
            await msg({"action": "set_load", "name": name})
            await msg({"action": "set_load", "name": name, "keep_thru": True}, extra=True)
            data = json.loads((Path(tmp) / "impedance_sets" / f"{name}.json").read_text(encoding="utf-8"))
            await msg({"action": "set_import", "data": data, "name": name})
            await msg({"action": "set_import", "data": dict(data, name="from file"), "name": ""})
            await msg({"action": "set_import", "data": {"format": "other"}, "name": "x"})
            await msg({"action": "set_save", "name": "../escape", "comment": ""})
            await msg({"action": "set_save", "name": ".hidden", "comment": ""})
            await msg({"action": "set_delete", "name": f"{name}-2"})
            await msg({"action": "set_delete", "name": "from file"})
            await msg({"action": "set_delete", "name": "nope"})
            await msg({"action": "set_load", "name": "nope"})
            # refusals of the sweep
            await msg({"action": "measure", "role": "bogus"})
            await msg({"action": "settings", "u2": 0})
            await msg({"action": "measure", "role": "device"})
            await msg({"action": "settings", "u2": 1, "low_hz": 5000, "high_hz": 1000})
            await msg({"action": "measure", "role": "device"})
            await msg({"action": "settings", "low_hz": 20, "high_hz": 20000})
            # settings out of range or of the wrong type; outputs -1 is every output (the packed mask's sign bit)
            await msg({"action": "settings", "dbfs": "-30", "points": 500, "outputs": -1, "mode": "bogus",
                       "input_type": "mic", "spot_hz": "abc", "settle_ms": 1, "dwell_ms": 1e9,
                       "r": {"ohm": "220", "extra": "x", "c_pf": "2"}, "std": "not a spec",
                       "skip": {"thru": 1, "open": 0, "bogus": True}, "interp": "cubic"})
            await msg({"action": "measure", "role": "device"})
            await fra_result(rows_of(f, readings["device"]))
            await msg({"action": "settings", "outputs": 0, "points": 1.9, "input_type": "line", "r": fx.r_spec,
                       "skip": {"thru": False}, "dbfs": -20})
            await msg({"action": "settings", "outputs": 2.7})
            await msg({"action": "cancel"})
            # the spot mode: the tone part does nothing here, so it does not start
            await msg({"action": "spot_start", "spot_hz": 1000.0, "spot_tau": 0.2})
            await spot_on(True)
            await msg({"action": "measure", "role": "thru"})
            h1 = complex(np.interp(np.log(1000.0), np.log(f), readings["device"].real) +
                         1j * np.interp(np.log(1000.0), np.log(f), readings["device"].imag))
            demods = [{"enabled": False, "settled": False, "overload": False, "ref_missing": False, "x": 0.0,
                       "y": 0.0, "mean_x": 0.0, "mean_y": 0.0, "std_x": 0.0, "std_y": 0.0, "ref_hz": 0.0}
                      for _ in range(8)]
            demods[6].update(enabled=True, settled=True, x=h1.real * 1.001, y=h1.imag, mean_x=h1.real,
                             mean_y=h1.imag, std_x=1e-5, std_y=2e-5, ref_hz=1000.0)
            await lockin({"demods": demods})
            demods[6]["enabled"] = False
            await lockin({"demods": demods})
            await spot_on(False)
            await msg({"action": "spot_stop"})
            # the thru and load alone: the parameters are not physical; the checks of Section 5.7 fail
            await msg({"action": "clear", "role": "open"})
            await msg({"action": "clear", "role": "short"})
            await msg({"action": "settings", "skip": {"thru": True}, "input_type": "mic"})
            await msg({"action": "settings", "skip": {"thru": False}, "r": {"ohm": fx.r_spec["ohm"] * 1.3}})
            await measure_and_read("thru", readings["thru"] * 2.0, f)
            await measure_and_read("open", readings["open"], f)
            await msg({"action": "settings", "r": fx.r_spec, "input_type": "line"}, extra=True)
            # a thru of no signal at all: the correction fails at 1 kHz (math.log10 of 0)
            await msg({"action": "measure", "role": "thru"})
            await fra_result(rows_of(f, np.zeros(f.shape, complex)))
            await msg({"action": "settings", "interp": "linear"})
            await msg({"action": "clear", "role": "thru"})
            await msg({"action": "clear", "role": "device"}, extra=True)
            for s in IM.STEPS:
                await msg({"action": "clear", "role": s})

    asyncio.run(run())

    def no_folder(v):  # the temporary folder's path left out of the texts (the check compares them up to the path)
        if isinstance(v, str):
            return v.replace(repr(tmp)[1:-1], "<data folder>").replace(tmp, "<data folder>")
        if isinstance(v, list):
            return [no_folder(x) for x in v]
        if isinstance(v, dict):
            return {k: no_folder(x) for k, x in v.items()}
        return v
    return {"t0": T0, "events": no_folder(events)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with np.errstate(all="ignore"):
        fo = formulas()
        sv = service()
    (OUT / "impedance_formulas.json").write_text(json.dumps(fo), encoding="utf-8")
    (OUT / "impedance_service.json").write_text(json.dumps(sv), encoding="utf-8")
    print(f"formulas: {sum(len(v) for v in fo.values())} cases; service: {len(sv['events'])} events")


if __name__ == "__main__":
    main()
