"""Write the reference values of the generator part's checks (gateway/checks/gen_check.cpp) from the Python gateway:
gateway/checks/data/gen_design.json (scm_client/genfilter.py's designs, plots, poles and zeros, and the SciPy pieces
they use) and gateway/checks/data/gen_messages.json (the Python Gateway object run without its loop through a list
of page messages and calls, with a stand-in for the engine that records the commands and answers them). Run on a
desktop computer with the Python gateway's packages, from the repository root:

    python gateway/tools/gen_reference.py

The stand-in answers every command with status done, result code 0 and the reply "ok", unless a step asked it to
refuse a code; its results are [4096, args[1], bits, 0], code 43 [playing, 0, bits, 0], code 45 target 0
[2, 960, 1000.5, 3] and target 1 [900, 40, 30, 1]. gen_check.cpp answers in the same way."""
import asyncio
import json
import math
import re
import sys
import types
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
import gateway  # noqa: E402
from scm_client import genfilter as GF  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.processing import snap_to_fft_bin  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"


def cplx(v):
    return [float(np.real(v)), float(np.imag(v))]


def design_record(blocks, fs):
    d = GF.design(blocks, fs)
    rec = {"blocks_in": blocks, "fs": fs, "ok": d["ok"], "problems": d["problems"], "summary": d["summary"],
           "blocks": d["blocks"], "sos": np.asarray(d["sos"]).tolist(), "par": np.asarray(d["par"]).tolist(),
           "taps": np.asarray(d["taps"]).tolist(), "sections": d["sections"], "parallel": d["parallel"],
           "length": d["length"], "delay_ms": d["delay_ms"], "streaming_ok": d["streaming_ok"],
           "sos_block": [int(b) for b in d["sos_block"]], "par_block": int(d["par_block"]), "active": GF.active(d)}
    if GF.active(d):
        rec["plots"] = GF.plots(d)
        rec["roots"] = json.loads(json.dumps(GF.roots(d)))
        f = [15.0, 100.0, 1000.0, 5000.0, 0.4 * fs]
        rec["response_f"] = f
        rec["response"] = [cplx(h) for h in GF.response(d, f)]
        rec["rows"] = [list(r) for r in GF.rows(d)]
        rec["tap_groups"] = [[g[0], list(g[1])] for g in GF.tap_groups(d)]
    return rec


def design_cases():
    peak = {"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0, "bypass": False}
    cases = []
    for fs in (48000.0, 44100.0):
        for kind, extra in (("peaking", {"gain_db": -9.0}), ("notch", {}), ("lowshelf", {"gain_db": 4.5}),
                            ("highshelf", {"gain_db": -7.0})):
            cases.append(([{"kind": kind, "freq_hz": 1234.0, "q": 0.9, **extra}], fs))
    for typ in ("butterworth", "bessel"):
        for order in range(1, 9):
            cases.append(([{"kind": "highpass", "type": typ, "order": order, "corner_hz": 20.0}], 48000.0))
            cases.append(([{"kind": "lowpass", "type": typ, "order": order, "corner_hz": 10000.0}], 48000.0))
        cases.append(([{"kind": "highpass", "type": typ, "order": 3, "corner_hz": 1000.0}], 96000.0))
        cases.append(([{"kind": "lowpass", "type": typ, "order": 5, "corner_hz": 40000.0}], 96000.0))
    for order in range(1, 9):
        cases.append(([{"kind": "lowpass", "type": "bessel_step", "order": order, "corner_hz": 15000.0}], 48000.0))
    cases.append(([{"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 200.0}], 48000.0))
    for fc in (5000.0, 15000.0, 21000.0, 100.0):
        cases.append(([{"kind": "lowpass", "type": "gaussian", "corner_hz": fc}], 48000.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 1,
                    "gains_db": [3.0, -2.0, 0.0, 6.0, 0.0, -12.0, 1.5, 0.0, 4.0, -3.0]}], 48000.0))
    gains3 = [((k % 7) - 3) * 1.5 for k in range(31)]
    cases.append(([{"kind": "graphic", "bands_per_octave": 3, "gains_db": gains3}], 44100.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31}], 32000.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 1, "gains_db": [0.0] * 9}], 48000.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 1, "gains_db": [0.0] * 9 + [19.0]}], 48000.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 2, "gains_db": [0.0] * 10}], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 31}], 48000.0))
    cases.append(([{"kind": "response", "points": [[1000.0, -3.0]], "taps": 15}], 48000.0))
    cases.append(([{"kind": "response", "points": [[20.0, 3.0], [200.0, 0.0], [2000.0, -10.0], [20000.0, 6.0]]}],
                  44100.0))
    cases.append(([{"kind": "response", "points": [[50.0, 0.0], [15000.0, -20.0]], "taps": 4095}], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0, 0.0]], "taps": 16}], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0, 0.0], [50.0, 1.0]], "taps": 31}], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0, 70.0]], "taps": 31}], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0]], "taps": 31}], 48000.0))
    whole = [peak, {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 15000.0, "bypass": False},
             {"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 31, "bypass": False}]
    cases.append((whole, 48000.0))
    cases.append(([{"kind": "lowpass", "type": "gaussian", "corner_hz": 8000.0},
                   {"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 63},
                   {"kind": "highpass", "type": "butterworth", "order": 2, "corner_hz": 30.0}], 48000.0))
    cases.append(([dict(peak, bypass=True), {"kind": "notch", "bypass": 1}], 48000.0))
    cases.append(([], 48000.0))
    cases.append(({"kind": "peaking"}, 48000.0))
    cases.append(([{"kind": "bandpass"}], 48000.0))
    cases.append(([{"kind": None}], 48000.0))
    cases.append(([5], 48000.0))
    cases.append(([{"kind": "peaking", "freq_hz": "abc"}], 48000.0))
    cases.append(([{"kind": "peaking", "freq_hz": "2000", "q": True, "gain_db": None}], 48000.0))
    cases.append(([{"kind": "peaking", "freq_hz": "2000", "q": True}], 48000.0))
    cases.append(([{"kind": "highpass", "type": "gaussian", "corner_hz": 100.0}], 48000.0))
    cases.append(([{"kind": "highpass", "type": 3, "corner_hz": 100.0}], 48000.0))
    cases.append(([{"kind": "lowpass", "type": "bessel_step", "order": 2},
                   {"kind": "lowpass", "type": "bessel_step", "order": 3}], 48000.0))
    cases.append(([{"kind": "graphic", "bands_per_octave": 3, "gains_db": [1.0] * 31},
                   {"kind": "lowpass", "order": 8}, {"kind": "highpass", "order": 8}] +
                  [dict(peak, freq_hz=500.0 + 100 * k) for k in range(12)], 48000.0))
    cases.append(([{"kind": "response", "points": [[100.0, 0.0]], "taps": 4095},
                   {"kind": "lowpass", "type": "gaussian", "corner_hz": 5000.0}], 48000.0))
    cases.append(([{"kind": "highpass", "corner_hz": 0.05}], 48000.0))
    cases.append(([{"kind": "lowpass", "order": 9}], 48000.0))
    cases.append(([{"kind": "peaking", "q": 200.0}], 48000.0))
    cases.append(([{"kind": "peaking", "gain_db": 31.0}], 48000.0))
    cases.append(([{"kind": "notch", "freq_hz": 22000.0}], 48000.0))
    cases.append(([peak], 0.0))
    cases.append(([{"kind": "graphic", "gains_db": "x"}], 48000.0))
    cases.append(([{"kind": "graphic", "gains_db": [1, "y"]}], 48000.0))
    cases.append(([{"kind": "response", "points": [[0.0, 0.0], [10.0, 1.0]], "taps": 31}], 48000.0))
    return cases


def pieces():
    out = {"bessel": [], "butter": [], "iir": [], "step": [], "sigma": [], "roots": [], "snap": [], "cookbook": [],
           "fir": []}
    for n in range(1, 9):
        _, p, k = signal.besselap(n, norm="mag")
        out["bessel"].append({"n": n, "p": [cplx(v) for v in p], "k": float(k)})
        _, p, k = signal.buttap(n)
        out["butter"].append({"n": n, "p": [cplx(v) for v in p]})
    for bessel in (False, True):
        for hp in (False, True):
            for n in (1, 2, 5, 8):
                for fc, fs in ((20.0, 48000.0), (3000.0, 44100.0)):
                    f = signal.bessel if bessel else signal.butter
                    kw = {"norm": "mag"} if bessel else {}
                    sos = f(n, fc, btype="highpass" if hp else "lowpass", fs=fs, output="sos", **kw)
                    out["iir"].append({"bessel": bessel, "highpass": hp, "n": n, "fc": fc, "fs": fs,
                                       "sos": np.asarray(sos).tolist()})
    for n, fa, fs in ((1, 1000.0, 48000.0), (4, 15000.0, 48000.0), (7, 300.0, 96000.0)):
        out["step"].append({"n": n, "fa": fa, "fs": fs, "rows": IF.step_invariant_bessel(n, fa, fs).tolist()})
    for fc, fs in ((5000.0, 48000.0), (15000.0, 48000.0), (100.0, 48000.0), (1000.0, 44100.0)):
        s = IF.gaussian_sigma(fc, fs)
        out["sigma"].append({"fc": fc, "fs": fs, "sigma": None if s is None else float(s)})
    rng = np.random.default_rng(7)
    polys = [[1.0, 2.0, 1.0], [1.0, -2.0, 1.0], [1.0, -3.0, 2.0], [1.0, 3.0, 2.0], [2.0, 0.0, -2.0], [1.0, 0.5, 0.9],
             [0.0, 1.0, 0.5], [1.0, 0.25, 0.0], [3.0, 1.0], [0.0, 0.0, 2.0], [1e-3, 1.0, 1e3], [1.0, -1.999, 0.999]]
    polys += [list(rng.normal(size=3)) for _ in range(20)]
    for c in polys:
        out["roots"].append({"c": c, "roots": [cplx(v) for v in np.roots(c)]})
    for fr, fs, n in ((1000.0, 48000.0, 8192), (999.0, 44100.0, 4096), (10.0, 48000.0, 256), (30000.0, 48000.0, 1024),
                      (1000.0, 0.0, 8192), (1000.0, 48000.0, 2), (float("nan"), 48000.0, 8192), (5.859375, 48000.0, 8192)):
        f, k = snap_to_fft_bin(fr, fs, n)
        out["snap"].append({"freq": fr if math.isfinite(fr) else None, "fs": fs, "nfft": n, "f": f if math.isfinite(f) else None,
                            "bin": k})
    for kind in ("peaking", "notch", "lowshelf", "highshelf"):
        out["cookbook"].append({"kind": kind, "row": GF.cookbook(kind, 2500.0, 3.0, 9.0, 48000.0)})
    out["fir"].append({"points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 31, "fs": 48000.0,
                       "taps_out": GF.response_fir([[100.0, 0.0], [10000.0, -6.0]], 31, 48000.0).tolist()})
    return out


def source_cases():
    base = gateway._source_defaults()
    cases = [dict(base, kind="white", sub=1, level_db=-15.0, seed=7, channels=3, ramp_ms=0.0),
             dict(base, kind="pink", level_db=-6.0, seed=11),
             dict(base, kind="wave", sub=2, freq=440.0, duty=0.3, phase_deg=45.0, level_db=-3.0),
             dict(base, kind="dc", value=-0.25),
             dict(base, kind="sweep", sub=1, freq=20.0, freq2=20000.0, length=2.5, fade_ms=5.0, repeat=1.0),
             dict(base, kind="sweep", fade_ms=0.0),
             dict(base, kind="periodic", period=4096, seed=3, level_db=-10.0),
             dict(base, kind="multitone", period=8192, tones=[[100.0, -10.0], [1234.5678, -20.0], [3000.0, -6.0],
                                                             [5000.0, 0.0], [7000.0, -1.0]]),
             dict(base, kind="mls", order=12, ramp_ms=-1.0),
             dict(base, kind="pass", sub=1, gain_db=-6.0, input=1, channels=2),
             dict(base, kind="control", sub=3, demod=2, scale=0.5, offset=0.1, channels=1)]
    out = []
    gw = gateway.Gateway(30.0)
    for s in cases:
        args, iargs, text = gw._source_command(s)
        out.append({"source": s, "args": list(args), "iargs": list(iargs), "text": text})
    return out


# ---- the message scenario -------------------------------------------------------------------------------------------

BLOCKS_A = [{"kind": "peaking", "freq_hz": 1000.0, "q": 2.0, "gain_db": 6.0, "bypass": False},
            {"kind": "lowpass", "type": "bessel_step", "order": 4, "corner_hz": 15000.0, "bypass": False},
            {"kind": "response", "points": [[100.0, 0.0], [10000.0, -6.0]], "taps": 31, "bypass": False}]
BLOCKS_B = [{"kind": "highpass", "type": "butterworth", "order": 3, "corner_hz": 50.0},
            {"kind": "notch", "freq_hz": 50.0, "q": 5.0}]

STEPS = [
    {"msg": {"type": "tone", "freq_hz": 1500, "dbfs": -10, "channels": 1, "phase_deg": 370, "on": True}},
    {"msg": {"type": "tone", "index": 2, "freq_hz": 2500, "dbfs": -12, "phase_deg": -30, "on": True}},
    {"msg": {"type": "tone", "index": 1, "channels": "abc"}},
    {"msg": {"type": "tone", "dbfs": None}},
    {"msg": {"type": "tone", "dbfs": -10, "on": False}},
    {"msg": {"type": "source", "slot": 0, "kind": "white", "sub": 1, "level_db": -15, "seed": 7, "on": True}},
    {"msg": {"type": "source", "slot": 1, "kind": "multitone", "tones": [[100, -10], [200, "x"], [300]], "period": 4096,
             "on": True}},
    {"msg": {"type": "source", "slot": 2, "kind": "sweep", "freq": 20, "freq2": 20000, "length": 2, "fade_ms": 5,
             "repeat": 1, "on": True}},
    {"msg": {"type": "source", "slot": 3, "kind": "dc", "value": 0.25, "on": True}},
    {"msg": {"type": "source", "slot": 4, "kind": "mls", "order": 12, "ramp_ms": 0, "on": True}},
    {"msg": {"type": "source", "slot": 5, "kind": "control", "sub": 2, "demod": 1, "scale": 0.5, "offset": 0.1,
             "on": True}},
    {"msg": {"type": "source", "slot": 6, "kind": "wave", "gain_db": -3, "input": 1, "on": True}},
    {"msg": {"type": "source", "slot": 9, "kind": "bogus", "freq": "1e3"}},
    {"msg": {"type": "source", "slot": 0, "burst": True, "burst_period": 0.5, "burst_on": 0.1}},
    {"msg": {"type": "source", "slot": 3, "burst": True, "burst_period": 0.1, "burst_on": 0.5}},
    {"msg": {"type": "source", "slot": 0, "level_db": -12}},
    {"refuse": {"42": 3}},
    {"msg": {"type": "source", "slot": 0, "level_db": -11}},
    {"refuse": {}},
    {"msg": {"type": "source", "slot": 4, "on": False}},
    {"msg": {"type": "source", "slot": "x"}},
    {"msg": {"type": "source", "slot": 2, "kind": ["a"]}},
    {"msg": {"type": "passthrough", "margin_ms": 3, "latency_ms": 10, "gain_limit_db": -6}},
    {"refuse": {"44": 3}},
    {"msg": {"type": "passthrough", "margin_ms": 5}},
    {"refuse": {}},
    {"call": "poll", "playing": 77, "bits": 0},
    {"msg": {"type": "fra_outputs", "mask": 3}},
    # no mask: ignored by the gateway; a mask of 0 was ignored as well until it became the FRA's external mode
    # (framework_plan.md, Section 176.11), and this step then took this form, its recorded state unchanged
    {"msg": {"type": "fra_outputs"}},
    {"msg": {"type": "counters", "action": "reset", "streams": "output"}},
    {"msg": {"type": "counters", "action": "reset"}},
    {"msg": {"type": "input", "action": "sysfx_off"}},
    {"msg": {"type": "input", "action": "sysfx_off", "consent": True}},
    {"msg": {"type": "input", "action": "raw", "device": "abc"}},
    {"msg": {"type": "input", "action": "exclusive", "device": "x" * 64}},
    {"msg": {"type": "devices", "action": "refresh"}},
    {"msg": {"type": "genfilter", "slot": "source3", "action": "apply", "blocks": BLOCKS_A}},
    {"msg": {"type": "genfilter", "slot": "source3", "action": "preview", "blocks": BLOCKS_A}},
    {"msg": {"type": "genfilter", "slot": "tone1", "action": "preview", "blocks": [{"kind": "peaking", "q": 0.01}]}},
    {"msg": {"type": "genfilter", "slot": "tone1", "action": "apply", "blocks": [dict(BLOCKS_A[0], bypass=True)]}},
    {"msg": {"type": "genfilter", "slot": "source0", "action": "apply", "blocks": [{"kind": "bandpass"}]}},
    {"refuse": {"95": 3}},
    {"msg": {"type": "genfilter", "slot": "source3", "action": "apply", "blocks": BLOCKS_B}},
    {"refuse": {}},
    {"msg": {"type": "genfilter", "slot": "source5", "action": "apply", "blocks": BLOCKS_B}},
    {"msg": {"type": "genfilter", "slot": "tone1", "action": "off"}},
    {"msg": {"type": "genfilter", "slot": "fra", "action": "preview",
             "blocks": [{"kind": "lowpass", "type": "butterworth", "order": 3, "corner_hz": 8000.0}]}},
    {"msg": {"type": "genfilter", "slot": "fra", "action": "apply",
             "blocks": [{"kind": "lowpass", "type": "gaussian", "corner_hz": 8000.0}]}},
    {"msg": {"type": "genfilter", "slot": ["a"], "action": "off"}},
    {"msg": {"type": "generator_rows", "action": "remove", "slot": {"a": 1}}},
    {"msg": {"type": "generator_rows", "action": "remove", "slot": 5}},
    {"msg": {"type": "counters", "action": "reset", "streams": ["input"]}},
    {"msg": {"type": "genfilter", "slot": "nowhere", "action": "off"}},
    {"msg": {"type": "genfilter", "slot": "tone2", "action": "bogus"}},
    {"msg": {"type": "genfilter", "slot": "tone2", "action": "apply"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "remove", "slot": "source3"}},
    {"msg": {"type": "generator_rows", "action": "remove", "slot": "tone0"}},
    {"msg": {"type": "generator_rows", "action": "remove", "slot": "source7"}},
    {"msg": {"type": "generator_rows", "action": "convert", "slot": "tone1", "kind": "white"}},
    {"msg": {"type": "generator_rows", "action": "convert", "slot": "source0", "kind": "sine"}},
    {"msg": {"type": "generator_rows", "action": "convert", "slot": "source5", "kind": "sine"}},
    {"msg": {"type": "generator_rows", "action": "convert", "slot": "tone0", "kind": "white"}},
    {"msg": {"type": "generator_rows", "action": "convert", "slot": "tone2", "kind": "bogus"}},
    {"msg": {"type": "generator_rows", "action": "bogus"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"msg": {"type": "generator_rows", "action": "add"}},
    {"call": "output", "generation": 2},
    {"call": "check_genfilters"},
    {"call": "poll", "playing": 1, "bits": 4097},
    {"call": "engine_setup"},
    {"msg": {"type": "output", "mode": "exclusive", "device": "dev"}},
    {"msg": {"type": "tone", "index": 3, "on": True, "freq_hz": 700}},
    {"call": "stop_output"},
    {"call": "engine_lost"},
    {"msg": {"type": "tone", "on": True}},
    {"msg": {"type": "source", "slot": 2, "on": True}},
    {"msg": {"type": "passthrough", "margin_ms": 4}},
    {"msg": {"type": "genfilter", "slot": "source2", "action": "apply", "blocks": BLOCKS_B}},
    {"msg": {"type": "genfilter", "slot": "source2", "action": "preview", "blocks": BLOCKS_B}},
    {"call": "reconnect", "generation": 3},
    {"call": "check_genfilters"},
    {"msg": {"type": "tone", "index": 1, "freq_hz": 3000, "on": True}},
    {"msg": {"type": "source", "slot": 7, "on": True}},
    {"call": "shutdown"},
]

FIELDS = ("tone", "tones", "sources", "passthrough", "fra_out", "generator")


def norm_time(s):
    return re.sub(r"\d\d:\d\d:\d\d", "T", s)


def make_state(generation):
    rec = np.zeros((), dtype=L.STATE_FIELDS)
    rec["stream_count"] = 2
    o = rec["streams"][1]
    o["in_use"], o["direction"], o["sample_rate"], o["channels"], o["generation"] = 1, 1, 48000, 2, generation
    o["stream_mapping"] = b"scm-out-1"
    o["device_name"] = b"Speakers (stand-in)"
    return rec[()]


def in_stream():
    return types.SimpleNamespace(rate=48000, channels=2, name="scm-in-1", close=lambda: None)


class StandIn:
    def __init__(self, gw):
        self.gw = gw
        self.sent, self.refuse, self.bits, self.playing = [], {}, 0, 0
        self.pages = []

        async def broadcast(data, view=None, sockets=None):
            if isinstance(data, str):
                m = json.loads(data)
                if m.get("type") in ("generator_rows_reply", "genfilter_view"):
                    self.pages.append(m)
        gw._broadcast = broadcast
        gw._cmd = self.cmd

    def answer(self, code, target, args):
        if code in self.refuse:
            return {"status": L.CS_DONE, "result_code": self.refuse[code], "results": [0.0] * 4,
                    "reply": "a streaming source plays"}
        if code == L.CMD_SOURCE_STATUS:
            res = [float(self.playing), 0.0, float(self.bits), 0.0]
        elif code == L.CMD_PASS_STATUS:
            res = [2.0, 960.0, 1000.5, 3.0] if target == 0 else [900.0, 40.0, 30.0, 1.0]
        else:
            res = [4096.0, float(args[1]) if len(args) > 1 else 0.0, float(self.bits), 0.0]
        return {"status": L.CS_DONE, "result_code": 0, "results": res, "reply": "ok"}

    async def cmd(self, code, target=0, args=(), iargs=(), text=""):
        return self.command(code, target=target, args=args, iargs=iargs, text=text)

    def command(self, code, target=0, args=(), iargs=(), text="", timeout=None):
        self.sent.append([int(code), int(target), [float(a) for a in args], [int(i) for i in iargs], text])
        return self.answer(code, target, args)

    def engine(self):
        return types.SimpleNamespace(pid=0, heartbeat_ms=0, command=self.command, close=lambda: None)


async def settle(gw):
    while gw.tasks:
        await asyncio.gather(*list(gw.tasks))


async def run_scenario():
    gw = gateway.Gateway(30.0)
    eng = StandIn(gw)
    gw.engine = eng.engine()
    gw.state = make_state(1)
    # an input stream of 48 kHz as the tone's FFT bins see it (gateway.py, _resolve_tone_freq: without one, the Python
    # code reads the state record through an attribute it lacks)
    gw.stream = in_stream()
    out = []
    for step in STEPS:
        eng.sent, eng.pages = [], []
        gw.request_message = ""
        if "msg" in step:
            m = dict(step["msg"])
            try:
                await gw.handle(m)
            except (TypeError, ValueError, KeyError, IndexError) as e:
                gw.request_message = (f"{time_text()}: a {m.get('type', 'page')} request was not understood "
                                      f"({type(e).__name__}: {e})")
            await settle(gw)
        elif "refuse" in step:
            eng.refuse = {int(k): v for k, v in step["refuse"].items()}
        else:
            c = step["call"]
            if c == "poll":
                eng.playing, eng.bits = step["playing"], step["bits"]
                await gw._poll_sources()
                await gw._poll_pass()
            elif c == "output":
                gw.state = make_state(step["generation"])
            elif c == "check_genfilters":
                gw._check_genfilters()
                await settle(gw)
            elif c == "engine_setup":  # the generator's part of _engine_setup
                if any(gw.passthrough[k] != gateway._pass_defaults()[k] for k in ("margin_ms", "latency_ms",
                                                                                  "gain_limit_db")):
                    await gw._pass_send()
            elif c == "stop_output":  # the generator's part of POST /stop (make_app's stop_control)
                gw.tone.update(on=False, applied_dbfs=None)
                for tone in gw.tones:
                    tone.update(on=False, applied_dbfs=None)
                for source in gw.sources:
                    source.update(on=False, applied_db=None)
                gw.source_playing = 0
            elif c == "engine_lost":
                gw._disconnect("the engine stopped")
            elif c == "reconnect":
                gw.engine = eng.engine()
                gw.state = make_state(step["generation"])
                gw.stream = in_stream()
            elif c == "shutdown":
                await gw.shutdown()
        state = json.loads(gw._state_message())
        rec = {"step": step, "commands": eng.sent, "pages": eng.pages,
               "fields": {k: state[k] for k in FIELDS},
               "request_message": norm_time(gw.request_message), "counters_message": norm_time(gw.counters_message),
               "input_message": gw.input_message, "output_message": gw.output_message,
               "fra_warning": gw._fra_warning(3)}
        out.append(rec)
    return out


def time_text():
    import time
    return time.strftime("%H:%M:%S")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    design = {"designs": [design_record(b, fs) for b, fs in design_cases()], "pieces": pieces(),
              "sources": source_cases(),
              "tones": [{"tone": {"freq_hz": 1234.5, "dbfs": -7.5, "phase_deg": 123.0, "channels": 5},
                         "args": [1234.5, 10.0 ** (-7.5 / 20.0), math.radians(123.0)], "iargs": [5]}],
              "pass": [{"margin_ms": 3.0, "latency_ms": 12.5, "gain_limit_db": -6.0,
                        "args": [0.003, 0.0125, -6.0]}]}
    (OUT / "gen_design.json").write_text(json.dumps(design), encoding="utf-8")
    msgs = asyncio.run(run_scenario())
    (OUT / "gen_messages.json").write_text(json.dumps({"steps": msgs}), encoding="utf-8")
    print(f"wrote {len(design['designs'])} designs and {len(msgs)} message steps to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
