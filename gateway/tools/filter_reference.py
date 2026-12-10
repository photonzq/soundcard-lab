"""Write the reference values of the input filter and of the meters from the Python code (frontend/scm_client/
input_filter.py, meters.py, SciPy, NumPy, and frontend/gateway.py run without its loop) into gateway/checks/data/
filter_*.json, for gateway/checks/filter_check.cpp and meters_check.cpp. Run on a desktop computer with the Python
gateway's packages, from the repository root:

    python gateway/tools/filter_reference.py

Files written:
  filter_design.json    SciPy's designs (butter, bessel, besselap, zpk2sos), input_filter.py's designs and responses at
                        44.1, 48, 96 and 192 kHz, filter_signal, sosfilt with sosfilt_zi, lfilter, lfilter_zi, brentq,
                        numpy.roots and the array helpers.
  filter_analysis.json  input_filter.analysis (the Filters page's plots) for representative designs.
  filter_messages.json  the gateway's filter messages through a stand-in for the engine: the commands, the state's
                        field "filter", the filter_view messages, the request line.
  filter_meters.json    meters.decode on synthetic results, and the gateway's meters messages through the stand-in.
"""
import asyncio
import json
import math
import sys
import types
from pathlib import Path

import numpy as np
from scipy import optimize, signal
from scipy.signal import _filter_design as FD

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import meters as MT  # noqa: E402
import gateway  # noqa: E402

DATA = ROOT / "gateway" / "checks" / "data"
RATES = (44100.0, 48000.0, 96000.0, 192000.0)


def cl(z):
    return [[float(np.real(v)), float(np.imag(v))] for v in np.atleast_1d(np.asarray(z, dtype=complex))]


def arr(a):
    return np.asarray(a, dtype=float).tolist()


def write(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    p = DATA / name
    p.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"wrote {p.relative_to(ROOT)}: {p.stat().st_size} bytes")


# ---- SciPy and NumPy ---------------------------------------------------------------------------------------------------

def scipy_part():
    out = {"zpk": [], "besselap": [], "bessel_analog": []}
    for fs in RATES:
        for n in range(1, 9):
            for family, band, fc in (("butter", "lowpass", 0.1 * fs), ("butter", "highpass", 25.0),
                                     ("bessel", "lowpass", 0.2 * fs), ("bessel", "highpass", 30.0)):
                if family == "butter":
                    z, p, k = signal.butter(n, fc, btype=band, fs=fs, output="zpk")
                    sos = signal.butter(n, fc, btype=band, fs=fs, output="sos")
                else:
                    z, p, k = signal.bessel(n, fc, btype=band, norm="mag", fs=fs, output="zpk")
                    sos = signal.bessel(n, fc, btype=band, norm="mag", fs=fs, output="sos")
                out["zpk"].append({"family": family, "band": band, "n": n, "fc": fc, "fs": fs, "z": cl(z), "p": cl(p),
                                   "k": float(k), "sos": arr(sos)})
    for n in range(1, 9):
        _, p, k = FD.besselap(n, norm="mag")
        out["besselap"].append({"n": n, "p": cl(p), "k": float(k)})
        wn = 2 * math.pi * 1000.0
        _, p, k = signal.bessel(n, wn, btype="lowpass", analog=True, norm="mag", output="zpk")
        out["bessel_analog"].append({"n": n, "wn": wn, "p": cl(p), "k": float(k)})

    rng = np.random.default_rng(20261210)
    sos = signal.butter(4, 3000.0, btype="lowpass", fs=48000.0, output="sos")
    x = rng.standard_normal(200) + 0.5
    zi = signal.sosfilt_zi(sos) * x[0]
    y, zf = signal.sosfilt(sos, x, zi=zi)
    out["sosfilt"] = {"sos": arr(sos), "x": arr(x), "zi_unit": arr(signal.sosfilt_zi(sos).ravel()), "y": arr(y),
                      "zf": arr(zf.ravel()), "y_rest": arr(signal.sosfilt(sos, x))}
    b, a = signal.butter(3, 0.2, output="ba")
    a2 = a * 2.0  # a[0] = 2: lfilter normalises
    b2 = b * 2.0
    out["lfilter"] = {"b": arr(b2), "a": arr(a2), "x": arr(x), "y": arr(signal.lfilter(b2, a2, x)),
                      "zi": arr(signal.lfilter_zi(b2, a2))}
    f = np.array([1.0, 100.0, 1000.0, 5000.0, 12000.0, 23000.0])
    _, h = signal.freqz(b2, a2, worN=f, fs=48000.0)
    _, hs = signal.sosfreqz(sos, worN=f, fs=48000.0)
    out["freqz"] = {"f": arr(f), "h": cl(h), "hsos": cl(hs)}

    def brent(name, fn, a, b, xtol=2e-12):
        try:
            x, r = optimize.brentq(fn, a, b, xtol=xtol, full_output=True, disp=False)
            return {"name": name, "a": a, "b": b, "xtol": xtol, "root": float(x), "converged": bool(r.converged),
                    "iterations": int(r.iterations)}
        except ValueError as e:
            return {"name": name, "a": a, "b": b, "xtol": xtol, "error": str(e)}
    out["brentq"] = [brent("cubic", lambda x: x ** 3 - 2 * x - 5, 2.0, 3.0),
                     brent("cosx", lambda x: math.cos(x) - x, 0.0, 1.0),
                     brent("exp", lambda x: math.exp(x) - 10.0, 0.0, 5.0, 1e-6),
                     brent("triple", lambda x: (x - 1.0) ** 3, 0.0, 3.0),
                     brent("sign", lambda x: x * x + 1.0, 0.0, 1.0)]
    polys = [[1.0, -3.0, 2.0], [1.0, 0.0, 1.0], [1.0, 2.0, 3.0, 4.0], [2.0, -3.0, 0.0, 5.0, -1.0, 0.0, 0.0],
             [0.0, 0.0, 1.0, -1.0], [1.0, 10.0, 45.0, 105.0, 105.0], [1.0, -1.9, 0.9024], [1.0, -0.5, 0.06],
             [3.0, 1.0, -4.0, 2.0, 7.0, -1.0]]
    out["roots"] = [{"c": c, "roots": cl(np.roots(c))} for c in polys]
    p = np.cumsum(np.concatenate(([0.0], rng.uniform(-2.5, 2.5, 50))))
    p = np.angle(np.exp(1j * p))
    xg = np.cumsum(rng.uniform(0.1, 1.0, 40))
    fg = np.sin(xg)
    xi = np.linspace(xg[0] - 1, xg[-1] + 1, 37)
    out["arrays"] = {"wrapped": arr(p), "unwrap": arr(np.unwrap(p)), "xg": arr(xg), "fg": arr(fg),
                     "gradient": arr(np.gradient(fg, xg)), "xi": arr(xi), "interp": arr(np.interp(xi, xg, fg)),
                     "geomspace": arr(np.geomspace(0.05, 31.75, 400)), "logspace": arr(np.logspace(0.3, 4.6, 600)),
                     "linspace": arr(np.linspace(0.0, 24000.0, 2049)), "trapezoid": float(np.trapezoid(fg, xg))}
    return out


# ---- input_filter.py -----------------------------------------------------------------------------------------------------

def design_cases():
    cases = []
    for fs in RATES:
        for n in range(1, 9):
            cases.append(({"highpass": {"on": True, "type": "butterworth", "order": n, "corner_hz": 20.0}}, fs))
            cases.append(({"lowpass": {"on": True, "type": "butterworth", "order": n, "corner_hz": 0.2 * fs}}, fs))
            cases.append(({"highpass": {"on": True, "type": "bessel", "order": n, "corner_hz": 50.0}}, fs))
            cases.append(({"lowpass": {"on": True, "type": "bessel", "order": n, "corner_hz": 0.1 * fs}}, fs))
            cases.append(({"lowpass": {"on": True, "type": "bessel_step", "order": n, "corner_hz": 0.05 * fs}}, fs))
        cases.append(({"lowpass": {"on": True, "type": "bessel_step", "order": 4, "corner_hz": 0.3 * fs}}, fs))
        cases.append(({"lowpass": {"on": True, "type": "bessel_step", "order": 2, "corner_hz": 0.44 * fs}}, fs))
        for fc in (1000.0, 5000.0, 15000.0, 100.0):
            cases.append(({"lowpass": {"on": True, "type": "gaussian", "corner_hz": fc}}, fs))
        cases.append((IF.PRESETS["audio"], fs))
        cases.append((IF.PRESETS["ac_1hz"], fs))
        cases.append(({"highpass": {"on": True, "type": "bessel", "order": 4, "corner_hz": 30.0},
                       "lowpass": {"on": True, "type": "bessel_step", "order": 6, "corner_hz": 8000.0}}, fs))
        cases.append(({"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 10.0},
                       "lowpass": {"on": True, "type": "gaussian", "corner_hz": 3000.0}}, fs))
    # extremes and refusals
    cases += [({"highpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 0.1}}, 192000.0),
              ({"highpass": {"on": True, "type": "bessel", "order": 8, "corner_hz": 0.1}}, 192000.0),
              ({"lowpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 20000.0}}, 44100.0),
              ({"highpass": {"on": True, "corner_hz": 0.05}}, 48000.0),
              ({"highpass": {"on": True, "order": 0}}, 48000.0),
              ({"highpass": {"on": True, "order": 9}, "lowpass": {"on": True, "order": "x", "corner_hz": 5}},
               48000.0),
              ({"highpass": {"on": True, "corner_hz": 1000.0}, "lowpass": {"on": True, "corner_hz": 500.0}}, 48000.0),
              ({"highpass": {"on": True, "type": "gaussian", "corner_hz": "250"},
                "lowpass": {"on": 1, "type": "nope", "order": 3.7, "corner_hz": "1e4"}}, 96000.0),
              ({"highpass": {"on": False}, "lowpass": {"on": False}}, 48000.0),
              ({}, 48000.0)]
    return cases


def design_part():
    out = []
    rng = np.random.default_rng(7)
    for i, (cfg, fs) in enumerate(design_cases()):
        d = IF.design(cfg, fs)
        e = {"cfg": cfg, "fs": fs, "normalized": d["cfg"], "sos": arr(d["sos"]), "par": arr(d["par"]),
             "sigma": float(d["sigma"]), "problems": d["problems"], "summary": d["summary"],
             "rows": [list(r) for r in IF.sos_rows(d)]}
        if not d["problems"]:
            allsec = np.vstack([d["sos"], d["par"]]) if len(d["par"]) else d["sos"]
            e["max_pole"] = IF._max_pole(allsec) if len(allsec) else 0.0
            e["settle"] = IF.settle_frames(d["sos"], d["sigma"], d.get("par"))
            f = np.unique(np.concatenate((np.logspace(0, math.log10(0.499 * fs), 25),
                                          [s["corner_hz"] for s in d["cfg"].values() if s["on"]])))
            e["f"] = arr(f)
            e["h"] = cl(IF.response(d, f, fs))
            if i % 6 == 0:
                x = rng.standard_normal(200)
                e["x"] = arr(x)
                e["y"] = arr(IF.filter_signal(d, x))
        out.append(e)
    return out


def analysis_part():
    cases = [(IF.PRESETS["audio"], 48000.0, True),
             ({"lowpass": {"on": True, "type": "bessel_step", "order": 4, "corner_hz": 10000.0}}, 96000.0, True),
             ({"lowpass": {"on": True, "type": "gaussian", "corner_hz": 5000.0}}, 44100.0, True),
             ({"highpass": {"on": True, "type": "bessel", "order": 3, "corner_hz": 100.0}}, 192000.0, False),
             (IF.PRESETS["ac_1hz"], 48000.0, True),
             ({"lowpass": {"on": True, "type": "bessel", "order": 8, "corner_hz": 20000.0}}, 192000.0, True),
             ({"highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 10.0},
               "lowpass": {"on": True, "type": "gaussian", "corner_hz": 3000.0}}, 48000.0, True)]
    out = []
    for cfg, fs, tr in cases:
        d = IF.design(cfg, fs)
        out.append({"cfg": cfg, "fs": fs, "time": tr, "plots": IF.analysis(d, fs, time_responses=tr)})
    return out


# ---- the gateway through a stand-in for the engine -----------------------------------------------------------------------

class StandIn:
    """Replaces the gateway's command call: records (code, target, args, iargs) and answers as the engine does (code 91
    with a settling time of 0.125 s); codes in `refuse` are answered with (result_code, reply)."""

    def __init__(self, gw):
        self.sent, self.refuse, self.pages = [], {}, []
        gw._cmd = self.cmd
        gw.engine = object()

        async def broadcast(data, view=None, sockets=None):
            self.pages.append({"view": view, "page": sockets is not None, "data": json.loads(data)})
        gw._broadcast = broadcast

    async def cmd(self, code, target=0, args=(), iargs=(), text=""):
        self.sent.append([int(code), int(target), [float(a) for a in args], [int(i) for i in iargs]])
        if code in self.refuse:
            rc, reply = self.refuse[code]
            return {"status": L.CS_DONE, "result_code": rc, "results": [0.0] * 4, "reply": reply}
        res = [7.0, 1000.0, 0.125, 0.99] if code == L.CMD_FILTER_APPLY else [4096.0, 0.0, 0.0, 0.0]
        return {"status": L.CS_DONE, "result_code": 0, "results": res, "reply": "ok"}


async def settle(gw):
    for _ in range(2000):
        if not gw.tasks:
            return
        await asyncio.sleep(0.005)


def jround(v):
    return json.loads(json.dumps(v))


def new_gateway():
    gw = gateway.Gateway(30.0)
    gw.calibration.cal["compensation"]["on"] = False  # whatever calibration file the computer has
    gw.calibration.eq = {}
    return gw


async def step(gw, eng, s, record):
    """One step: a page message, or a call ("reapply", "engine_setup", ...); the commands it caused and the state."""
    eng.refuse = {int(k): v for k, v in s.get("_refuse", {}).items()}
    n0, p0 = len(eng.sent), len(eng.pages)
    err = None
    if "call" in s:
        await record(s)
    else:
        m = {k: v for k, v in s.items() if not k.startswith("_")}
        if s.get("_page"):
            m["_socket"] = "page"
        try:
            await gw.handle(m)
        except (TypeError, ValueError, KeyError, IndexError) as e:
            err = f"{type(e).__name__}: {e}"
    await settle(gw)
    eng.refuse = {}
    return {"commands": eng.sent[n0:], "pages": eng.pages[p0:], "request_error": err}


async def filter_messages():
    gw = new_gateway()
    eng = StandIn(gw)
    gw.stream = types.SimpleNamespace(rate=48000, channels=2, name="scm-flt-1")
    gw.stream_key = ("scm-str-1", 1)
    eq = {"rows": {}, "on": False}

    async def calls(s):
        c = s["call"]
        if c == "rate":  # a new input stream at another rate: _check_stream spawns the reapply
            gw.stream.rate = s["rate"]
            if (gw.filt_applied and abs(gw.stream.rate - gw.filt_fs) > 0.5) or gw.calibration.needs_reload():
                await gw._filter_reapply()
        elif c == "engine_setup":  # the whole of _engine_setup; the checks keep the meters' and filter's commands
            gw.results = types.SimpleNamespace(slots={"meters": 5, "filter": 6})
            gw.results_name = "scm-res-1"

            async def nothing(*a, **k):
                return None
            gw._scope_set = gw._persist_set = gw._spectrum_set = gw._pass_send = nothing
            await gw._engine_setup()
        elif c == "equaliser":  # the calibration's equalisers (calibrationweb.py) as the hooks give them
            eq["on"] = s["on"]
            eq["rows"] = {int(k): [tuple(r) for r in v] for k, v in s["rows"].items()}
        elif c == "reload":
            gw.filt_problems = []
            s["_result"] = await gw._filter_reload_all()
            s["_problems"] = list(gw.filt_problems)
        elif c == "slot":
            raw = bytearray(256)
            name = s["name"].encode()
            raw[160:160 + len(name)] = name
            vals = np.array(s["values"], dtype=float)
            res = types.SimpleNamespace(number=s["number"], raw=bytes(raw), values=vals)
            gw.results = types.SimpleNamespace(slots={"meters": 5, "filter": 6}, read=lambda slot, newer: res)
            gw._read_filter_slot()

    def eq_rows(c):
        return list(eq["rows"].get(c, [])) if eq["on"] else []
    gw.calibration.eq_rows = eq_rows
    gw.calibration.compensation_on = lambda: eq["on"]
    gw.calibration.needs_reload = lambda: False

    async def refresh():
        return None
    gw.calibration.refresh_for_rate = refresh
    gw.calibration.filter_compensation = lambda: {str(c): {"on": bool(eq_rows(c)), "biquads": len(r),
                                                            "max_error_db": 0.05}
                                                  for c, r in sorted(eq["rows"].items())}

    eq_two = [[0.9, -1.7, 0.81, -1.75, 0.8], [1.1, 0.2, 0.05, 0.3, 0.1]]
    eq_many = [[1.0, 0.1 * k, 0.0, 0.05, 0.0] for k in range(14)]
    slot_values = []
    for c in range(2):
        row = [0.0] * 89
        row[L.FC_FLAGS] = 1 + 2 * c
        row[L.FC_SECTIONS] = 6
        row[L.FC_TAPS] = 0
        row[L.FC_START] = 123456 + c
        row[L.FC_SETTLED] = -1 if c == 0 else 125000
        row[L.FC_SETTLE_S] = 0.0625
        row[L.FC_PARALLEL] = 2 * c
        slot_values.append(row)
    steps = [
        {"type": "filter", "action": "apply", "time": True,
         "highpass": {"on": True, "type": "butterworth", "order": 4, "corner_hz": 20},
         "lowpass": {"on": True, "type": "bessel_step", "order": 4, "corner_hz": 15000}},
        {"type": "filter", "action": "apply", "channels": [1], "time": False, "highpass": {"on": False},
         "lowpass": {"on": True, "type": "gaussian", "corner_hz": 5000}},
        {"type": "filter", "action": "apply", "channels": [0], "highpass": {"on": True, "order": 12}},
        {"type": "filter", "action": "preview", "channels": [1], "time": False, "_page": 1,
         "highpass": {"on": True, "type": "bessel", "order": 3, "corner_hz": "100"}},
        {"type": "filter", "action": "apply", "channels": [1], "time": False,
         "lowpass": {"on": True, "order": 3, "corner_hz": 2000}, "_refuse": {"91": [3, "another rate"]}},
        {"type": "filter", "action": "apply", "channels": [1], "time": False,
         "lowpass": {"on": True, "order": 3, "corner_hz": 2000}, "_refuse": {"90": [3, "not stable"]}},
        {"type": "filter", "action": "apply", "channels": "x"},
        {"type": "filter", "action": "apply", "channels": [None]},
        {"type": "filter", "action": "apply", "channels": 3},
        {"type": "filter", "action": "off", "channels": [0, 5, "1"], "time": False},
        {"type": "filter", "action": "off", "channels": [0], "time": False, "_refuse": {"92": [1, "no input"]}},
        {"type": "filter", "action": "apply", "channels": [0], "time": False,
         "lowpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 1000}},
        {"type": "filter", "action": "apply", "channels": [1], "time": False,
         "highpass": {"on": True, "type": "bessel", "order": 2, "corner_hz": 40}},
        {"call": "rate", "rate": 96000},
        {"call": "engine_setup"},
        {"call": "slot", "name": "Local\\scm-flt-77-1-2", "number": 5, "values": slot_values},
        {"call": "equaliser", "on": True, "rows": {"1": eq_two}},
        {"type": "filter", "action": "apply", "time": False,
         "highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 10}},
        {"type": "filter", "action": "off", "channels": [1], "time": False},
        {"call": "reload"},
        {"call": "equaliser", "on": True, "rows": {"1": eq_many}},
        {"type": "filter", "action": "apply", "time": False,
         "highpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 10}},
        {"call": "reload"},
        # a channel with the Gaussian FIR alone (no sections) beside the other channel's equaliser: a reload must keep
        # it applied with 0 sections and its width, not switch it off (framework_plan.md, Section 36.7, fault 3)
        {"call": "equaliser", "on": True, "rows": {"1": eq_two}},
        {"type": "filter", "action": "apply", "channels": [0], "time": False, "highpass": {"on": False},
         "lowpass": {"on": True, "type": "gaussian", "corner_hz": 5000}},
        {"call": "reload"},
        {"call": "equaliser", "on": False, "rows": {}},
        {"type": "filter", "action": "off", "time": False},
    ]
    out = {"start_state": jround(gw._filter_state()), "steps": []}
    for s in steps:
        # The gateway keeps the plots of the applied design under the key (id(d), fs, time); a new design can get the
        # id of one freed before it, and then the old plots would be sent for it. The reference wants the plots of the
        # design in force, which the compiled gateway gives (it numbers its designs), so the cache starts empty.
        gw.filt_applied_plots = (None, None)
        r = await step(gw, eng, s, calls)
        r["step"] = {k: v for k, v in s.items() if k not in ("_result", "_problems")}
        r["state"] = jround(gw._filter_state())
        if "_result" in s:
            r["reload_result"] = s["_result"]
            r["reload_problems"] = s["_problems"]
        out["steps"].append(r)
    return out


async def meters_messages():
    gw = new_gateway()
    eng = StandIn(gw)
    gw.stream = types.SimpleNamespace(rate=48000, channels=2, name="scm-flt-1")
    gw.stream_key = ("scm-str-1", 1)
    gw.results = types.SimpleNamespace(slots={"meters": 5, "filter": 6})
    gw.results_name = "scm-res-1"
    wanted = {"on": False}
    gw._wanted = lambda v: (["page"] if (v == "meters" and wanted["on"]) else [])

    async def calls(s):
        c = s["call"]
        if c == "check":
            await gw._meters_harm_sync()
        elif c == "new_stream":
            gw.stream_key = ("scm-str-2", 1)
            await gw._meters_harm_sync()
        elif c == "engine_setup":
            async def nothing(*a, **k):
                return None
            gw._scope_set = gw._persist_set = gw._spectrum_set = gw._pass_send = nothing
            await gw._engine_setup()
        elif c == "shutdown":
            disconnect = gw._disconnect
            gw._disconnect = lambda why: None
            await gw.shutdown()
            gw._disconnect = disconnect

    steps = [
        {"type": "meters", "interval_s": 0.5},
        {"type": "meters", "interval_s": 0.05, "_refuse": {"80": [1, "no meters"]}},
        {"type": "meters", "interval_s": "abc"},
        {"type": "meters", "action": "reset"},
        {"type": "meters", "action": "reset", "_refuse": {"81": [1, "no meters"]}},
        {"type": "meters", "harmonics": {"on": True, "tone": 2.7, "window": "hann"}, "_wanted": False},
        {"call": "check", "_wanted": True},
        {"call": "check", "_wanted": True},
        {"type": "meters", "harmonics": {"tone": "1"}, "_wanted": True},
        {"call": "check", "_wanted": False},
        {"call": "check", "_wanted": True, "_refuse": {"82": [1, "meters are off (code 80)"]}},
        {"type": "meters", "harmonics": {"window": "periods", "on": 1}, "_wanted": True},
        {"type": "meters", "harmonics": {"window": "periods", "on": True, "tone": -4}, "_wanted": True},
        {"call": "new_stream", "_wanted": True},
        {"call": "engine_setup", "_wanted": True},
        {"call": "shutdown", "_wanted": True},
        {"type": "meters", "harmonics": {"on": False}, "_wanted": True},
        {"type": "meters", "harmonics": {"on": True, "window": "flat", "tone": 9}, "_wanted": True},
        {"type": "meters", "interval_s": 0},
        {"call": "check", "_wanted": True},
        {"call": "shutdown", "_wanted": True},
    ]
    out = {"steps": []}
    for s in steps:
        if "_wanted" in s:
            wanted["on"] = s["_wanted"]
        r = await step(gw, eng, s, calls)
        r["step"] = s
        r["state"] = jround({"meters_message": gw.meters_message, "meters_interval": gw.meters_interval,
                             "meters_harmonics": dict(gw.meters_harm)})
        out["steps"].append(r)
    return out


def meters_decode_part():
    """meters.decode on synthetic results: 48 columns with a harmonic reading, 48 without one, 32 (layout 2)."""
    rng = np.random.default_rng(11)
    cases = []
    for cols, hflags in ((48, 3), (48, 2), (32, 0)):
        ch = 3
        v = rng.uniform(-1.0, 1.0, (ch, cols)).astype(np.float32)
        for c in range(ch):
            v[c, 0] = [1, 3, 5][c]  # flags: valid, break, clipped
            for i in range(9, 21):
                v[c, i] = np.float32(rng.uniform(-120.0, 0.0))
            v[c, 10] = np.float32(MT.NO_LEVEL)
            v[c, 16] = np.float32(-998.5)
            if cols == 48:
                v[c, 26] = hflags
                v[c, 27] = 997.5
                v[c, 28] = -6.25
                v[c, 29] = 12.5
                v[c, 30] = -80.0 if c != 1 else MT.NO_LEVEL
                v[c, 31:35] = [-90.0, -100.0, MT.NO_LEVEL, -110.5]
                v[c, 35] = 9
                v[c, 36:] = 0
        hdr = {"first_index": 480000 + cols, "end_index": 484800 + cols, "sample_rate": 48000.0, "dx": 0.1}
        res = types.SimpleNamespace(h=hdr, values=v)
        cases.append({"header": hdr, "values": v.astype(float).tolist(), "decoded": jround(MT.decode(res))})
    return cases


def main():
    write("filter_design.json", {"scipy": scipy_part(), "designs": design_part()})
    write("filter_analysis.json", analysis_part())
    write("filter_messages.json", asyncio.run(filter_messages()))
    write("filter_meters.json", {"decode": meters_decode_part(), "messages": asyncio.run(meters_messages())})


if __name__ == "__main__":
    main()
