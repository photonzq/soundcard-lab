"""Write reference values of the main page's part for gateway/checks/main_check.cpp, from the Python code it ports:
scm_client/processing.py (helpers, Spectrogram, Scope, Spectrum, fractional-octave bands), scm_client/measure.py (the
spectrum and waveform measurements, intermodulation, multitone, crosstalk) and gateway.py (the commands' arguments,
the handling of the main page's messages with the commands they send and the state fields that follow, and the
readout of a spectrum result). Run on a desktop computer with the Python gateway's packages, from the repository root:

    python gateway/tools/main_reference.py

It writes gateway/checks/data/main_processing.json, main_measure.json and main_gateway.json. Arrays of numbers are
stored as base 64 of their little-endian bytes ({"f32": ...} or {"f64": ...}) so that float32 values reach the check
exactly. The base-64 alphabet is the standard one with N, S, U, n, s and u replaced by ! # $ % & *, so that the
encoded data cannot spell words. No engine is needed: the gateway's commands go to a stand-in that records them and answers as the check's
stand-in does."""
import asyncio
import base64
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client import measure  # noqa: E402
from scm_client import processing as P  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"
RATE = 48000


ALPHABET = str.maketrans("NSUnsu", "!#$%&*")


def b64(raw):
    return base64.b64encode(raw).decode("ascii").translate(ALPHABET)


def f32(a):
    return {"f32": b64(np.ascontiguousarray(a, dtype="<f4").tobytes())}


def f64(a):
    return {"f64": b64(np.ascontiguousarray(a, dtype="<f8").tobytes())}


def clean(v):
    """JSON-ready: numpy scalars as Python numbers, NaN as None."""
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating,)):
        v = float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def signal(n, seed=1):
    """Two channels: a 1000.3 Hz sine with a little third harmonic and noise, and a 440 Hz sine with noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / RATE
    a = 0.5 * np.sin(2 * np.pi * 1000.3 * t) + 0.01 * np.sin(2 * np.pi * 3000.9 * t) + 1e-3 * rng.standard_normal(n)
    b = 0.3 * np.sin(2 * np.pi * 440.0 * t + 0.7) + 2e-3 * rng.standard_normal(n)
    return np.stack([a, b], axis=1).astype(np.float32)


# The calls of feed: (first index, frames, pieces), the frames taken from the signal from BASE on; the second call has a
# break inside it, the third starts 100 frames after the second ends (a gap).
BASE = 5000
CALLS = [(5000, 12000, [(5000, 12000, True)]),
         (17000, 9000, [(17000, 4000, False), (21000, 5000, True)]),
         (26100, 12000, [(26100, 12000, False)])]


def call_data(x, first, n):
    return x[first - BASE:first - BASE + n]


def processing_refs():
    x = signal(40000)
    out = {"signal": f32(x), "channels": 2, "rate": RATE, "base": BASE,
           "calls": [{"first": a, "frames": n, "pieces": [list(p) for p in ps]} for a, n, ps in CALLS]}
    # helpers
    out["hop"] = [[8192, o, P.hop_from_overlap(8192, o)] for o in (0.0, 0.25, 0.5, 0.6667, 0.75, 0.875, 0.99, 1.0)]
    out["segments"] = [[s, r, n, h, P.segments_for_seconds(s, r, n, h)]
                       for s, r, n, h in ((1.0, 48000, 8192, 4096), (0.01, 48000, 8192, 4096), (2.5, 44100, 1024, 256),
                                          (0.5, 48000, 16384, 2048))]
    out["enbw"] = {k: P.window_enbw_bins(k) for k in P.WINDOWS}
    out["lobe"] = dict(P.LOBE_HALF_WIDTH)
    out["windows16"] = {k: f64(P.window(k, 16)) for k in P.WINDOWS}
    snaps = []
    for f, fs, n in ((1000.0, 48000.0, 8192), (10.0, 48000.0, 8192), (30000.0, 48000.0, 8192), (float("nan"), 48000.0, 8192),
                     (1000.0, 0.0, 8192), (1000.0, 48000.0, 2), (17.578125, 48000.0, 4096), (-5.0, 44100.0, 1024)):
        v, k = P.snap_to_fft_bin(f, fs, n)
        snaps.append([f if math.isfinite(f) else None, fs, n, v if math.isfinite(v) else None, -1 if k is None else k])
    out["snap"] = snaps

    # spectrogram
    sg_out = []
    for cfg in ({"nfft": 1024, "window": "blackmanharris", "overlap": 0.75, "channel": 1},
                {"nfft": 2048, "window": "hann", "overlap": 0.5, "channel": 0},
                {"nfft": 256, "window": "flattop", "overlap": 0.875, "channel": 7}):
        sg = P.Spectrogram(RATE, 2)
        sg.configure(cfg["nfft"], cfg["window"], cfg["overlap"], cfg["channel"])
        takes = []
        for first, n, ps in CALLS:
            sg.feed(first, call_data(x, first, n), ps)
            r = sg.take()
            if r is None:
                takes.append(None)
            else:
                pick = sorted(set(np.linspace(0, r[0].shape[0] - 1, min(6, r[0].shape[0])).round().astype(int)))
                takes.append({"pick": [int(i) for i in pick], "rows": f32(r[0][pick]), "n": int(r[0].shape[0]),
                              "flags": [int(v) for v in r[1]], "t0": r[2]})
        sg_out.append({"cfg": cfg, "nfft": sg.nfft, "hop": sg.hop, "average": sg.average, "bins": sg.bins,
                       "row_interval": sg.row_interval, "takes": takes})
    out["spectrogram"] = sg_out

    # scope: chunks of 1200 frames, a break at chunk 10 and a gap of 50 frames before chunk 20
    chunks = []
    idx = BASE
    for i in range(28):
        if i == 20:
            idx += 50
        chunks.append((idx, 1200, i == 10))
        idx += 1200
    out["scope_chunks"] = [list(c) for c in chunks]
    scopes = []
    for cfg, pixels, actions in (
            ({"span": 0.004, "mode": "auto", "level": 0.1, "channel": 0, "slope": "rising", "position": 0.25,
              "holdoff": 0.0021}, 50, {}),
            ({"span": 0.001, "mode": "free", "level": 0.0, "channel": 0, "slope": "rising", "position": 0.1,
              "holdoff": 0.0}, 100, {12: "single", 18: "run"}),
            ({"span": 0.003, "mode": "normal", "level": -0.2, "channel": 1, "slope": "falling", "position": 0.5,
              "holdoff": 0.0}, 2000, {15: "single", 25: "run", 27: "stop"}),
            ({"span": 0.002, "mode": "auto", "level": 0.9, "channel": 0, "slope": "rising", "position": 0.0,
              "holdoff": 0.0}, 400, {})):
        sc = P.Scope(RATE, 2)
        sc.configure(**cfg)
        steps = []
        for i, (first, n, brk) in enumerate(chunks):
            a = actions.get(i)
            if a == "single":
                sc.single()
            elif a == "run":
                sc.run()
            elif a == "stop":
                sc.stop()
            sc.feed(first, x[first - BASE:first - BASE + n], [(first, n, brk)])
            tr = sc.trace(pixels)
            st = {"action": a, "run_state": sc.run_state, "triggered": bool(sc.triggered), "seq": sc.last_seq,
                  "first": -1 if sc.last_first_index is None else int(sc.last_first_index)}
            if tr is not None:
                x0, dx, v, mm = tr
                st.update(x0=x0, dx=dx, minmax=bool(mm), channels=int(v.shape[0]), points=int(v.shape[1]),
                          values=f32(v))
            steps.append(st)
        scopes.append({"cfg": cfg, "pixels": pixels, "steps": steps})
    out["scope"] = scopes

    # spectrum
    specs = []
    for cfg, hold_after in (
            ({"nfft": 4096, "window_kind": "hann", "overlap": 0.5, "mode": "linear", "length_by": "count", "count": 5,
              "cross": "magnitude", "pair": (0, 1)}, None),
            ({"nfft": 2048, "window_kind": "flattop", "overlap": 0.25, "mode": "exponential", "length_by": "count",
              "count": 3, "cross": "real", "pair": (1, 0)}, None),
            ({"nfft": 1024, "window_kind": "blackmanharris7", "overlap": 0.875, "mode": "peak"}, None),
            ({"nfft": 4096, "window_kind": "rect", "overlap": 0.0, "mode": "none", "cross": "magnitude"}, None),
            ({"nfft": 2048, "window_kind": "blackmanharris", "overlap": 0.5, "mode": "linear", "length_by": "seconds",
              "seconds": 0.2}, None),
            ({"nfft": 1024, "window_kind": "hann", "overlap": 0.5, "mode": "linear"}, 0)):
        sp = P.Spectrum(RATE, 2)
        sp.configure(**cfg)
        steps = []
        for i, (first, n, ps) in enumerate(CALLS):
            sp.feed(first, call_data(x, first, n), ps)
            st = {"segments": sp.segments, "total": sp.total, "target": sp.target, "complete": sp.complete,
                  "equivalent_segments": sp.equivalent_segments, "data_seconds": sp.data_seconds}
            p = sp.power()
            if p is not None:
                if i == len(CALLS) - 1:
                    st["power"] = f64(p)
                db, cross = sp.dbfs()
                if i == 0:
                    st["dbfs"] = f32(db)
                st["rows"] = int(db.shape[0])
                st["cross"] = bool(cross)
                g = sp.cross_power()
                if g is not None and i == len(CALLS) - 1:
                    st["cross_power"] = f64(np.stack([g.real, g.imag], axis=1).ravel())
                st["peaks"] = [clean(sp.peak(p, c)) for c in range(2)]
            steps.append(st)
            if hold_after == i:
                sp.hold = True
        trig = sp.feed_triggered(x[:sp.nfft])
        st = {"triggered_ok": bool(trig), "segments": sp.segments, "total": sp.total}
        p = sp.power()
        if p is not None:
            st["power"] = f64(p)
        steps.append(st)
        specs.append({"cfg": clean(dict(cfg)), "nfft": sp.nfft, "hop": sp.hop, "enbw_bins": float(sp.enbw_bins),
                      "pair": list(sp.pair), "cross_kind": sp.cross, "hold_after": -1 if hold_after is None else hold_after,
                      "steps": steps})
    out["spectrum"] = specs

    # configure's checks of its arguments: a mono spectrum, a pair outside the channels, invalid values
    cfgs = []
    for ch, cfg in ((1, {"cross": "magnitude", "pair": (0, 1), "nfft": 100}),
                    (2, {"pair": (0, 2), "count": 0, "seconds": 1e9, "overlap": 0.9, "nfft": 1 << 19}),
                    (4, {"pair": (3, 1), "count": 2.7e7, "seconds": 1e-9, "overlap": 0.125, "nfft": 512.9,
                         "mode": "peak", "length_by": "count", "window_kind": "bogus"})):
        sp = P.Spectrum(RATE, ch)
        sp.configure(**cfg)
        cfgs.append({"channels": ch, "cfg": clean(dict(cfg)), "nfft": sp.nfft, "window": sp.window_kind,
                     "overlap": sp.overlap, "mode": sp.mode, "length_by": sp.length_by, "count": sp.count,
                     "seconds": sp.seconds, "cross": sp.cross, "pair": list(sp.pair)})
    out["spectrum_configure"] = cfgs

    # fractional-octave bands of a spectrum
    sp = P.Spectrum(RATE, 2)
    sp.configure(nfft=8192, window_kind="hann", mode="linear", overlap=0.5)
    sp.feed(CALLS[0][0], call_data(x, CALLS[0][0], CALLS[0][1]), CALLS[0][2])
    p0 = sp.power()[0].astype(np.float32).astype(np.float64)
    bands = []
    for b, fmin, fmax in ((3, 10.0, None), (12, 100.0, 5000.0), (1, 10.0, None), (24, 900.0, 1100.0), (6, 30000.0, None)):
        fc, lo, hi, db = P.fractional_octave_bands(p0, RATE, 8192, sp.enbw_bins, b, fmin, fmax)
        bands.append({"b": b, "f_min": fmin, "f_max": fmax, "fc": f64(fc), "lo": f64(lo), "hi": f64(hi), "db": f64(db),
                      "n": len(fc)})
    out["bands"] = {"p": f32(p0), "enbw": float(sp.enbw_bins), "cases": bands}
    return out


def tone_spectrum(y, window, nfft):
    """The averaged one-sided power spectrum (FS^2 per bin) of the channels of y, and the window's ENBW in bins."""
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 1:
        y = y[:, None]
    sp = P.Spectrum(RATE, y.shape[1])
    sp.configure(nfft=nfft, window_kind=window, mode="linear", overlap=0.5)
    sp.feed(0, y, [(0, len(y), True)])
    return sp.power(), float(sp.enbw_bins)


def measure_refs():
    rng = np.random.default_rng(7)
    n = 65536
    t = np.arange(n) / RATE

    def nl(x):  # a mild nonlinearity, for harmonics and intermodulation products
        return x + 0.02 * x * x + 0.004 * x ** 3

    sigs = {
        "thd": 0.5 * np.sin(2 * np.pi * 1000 * t) + 5e-4 * np.sin(2 * np.pi * 2000 * t) + 1.6e-4 * np.sin(2 * np.pi * 3000 * t)
        + 1e-5 * rng.standard_normal(n),
        "smpte": nl(0.4 * np.sin(2 * np.pi * 60 * t) + 0.1 * np.sin(2 * np.pi * 7000 * t)) + 1e-6 * rng.standard_normal(n),
        "ccif": nl(0.25 * np.sin(2 * np.pi * 19000 * t) + 0.25 * np.sin(2 * np.pi * 20000 * t)) + 1e-6 * rng.standard_normal(n),
        "power": nl(0.3 * np.sin(2 * np.pi * 1000 * t) + 0.3 * np.sin(2 * np.pi * 3500 * t)) + 1e-6 * rng.standard_normal(n),
        "multitone": sum(0.05 * np.sin(2 * np.pi * f * t + k) for k, f in enumerate(np.geomspace(50, 15000, 12)))
        + 1e-5 * rng.standard_normal(n),
        "minus60": 1e-3 * np.sin(2 * np.pi * 997 * t) + 1e-6 * rng.standard_normal(n),
        "noise": 1e-3 * rng.standard_normal(n),
    }
    cases = []
    for name, y in sigs.items():
        for window, lobe, nfft, f_lo, f_hi, harm in (("flattop", 5, 4096, 20.0, 20000.0, 9),
                                                     ("blackmanharris7", 7, 8192, 100.0, 10000.0, 5),
                                                     ("hann", 2, 2048, 900.0, 1100.0, 9)):
            p, enbw = tone_spectrum(y, window, nfft)
            p = p[0].astype(np.float32).astype(np.float64)  # the check's input, exactly
            cases.append({"name": f"{name}/{window}", "p": f32(p), "fs": float(RATE), "nfft": nfft, "enbw": enbw,
                          "lobe": lobe, "f_lo": f_lo, "f_hi": f_hi, "harmonics": harm,
                          "spectrum": clean(measure.spectrum(p, RATE, nfft, enbw, lobe, f_lo, f_hi, harm)),
                          "intermod": clean(measure.intermod(p, RATE, nfft, enbw, lobe, f_lo, f_hi)),
                          "multitone": clean(measure.multitone_tdn(p, RATE, nfft, enbw, lobe, f_lo, f_hi))})
    # The standard twin tones at a resolution that keeps their lobes and products apart and inside the band.
    for name in ("smpte", "ccif"):
        p, enbw = tone_spectrum(sigs[name], "flattop", 16384)
        p = p[0].astype(np.float32).astype(np.float64)
        cases.append({"name": f"{name}/flattop/16384", "p": f32(p), "fs": float(RATE), "nfft": 16384, "enbw": enbw,
                      "lobe": 5, "f_lo": 20.0, "f_hi": 22000.0, "harmonics": 9,
                      "spectrum": clean(measure.spectrum(p, RATE, 16384, enbw, 5, 20.0, 22000.0, 9)),
                      "intermod": clean(measure.intermod(p, RATE, 16384, enbw, 5, 20.0, 22000.0)),
                      "multitone": clean(measure.multitone_tdn(p, RATE, 16384, enbw, 5, 20.0, 22000.0))})
    xt = []
    for name, lvl1 in (("leak", 1e-3), ("loud", 0.2), ("none", 0.0)):
        y = np.stack([0.5 * np.sin(2 * np.pi * 1000 * t) + 1e-6 * rng.standard_normal(n),
                      lvl1 * np.sin(2 * np.pi * 1000 * t) + 1e-6 * rng.standard_normal(n),
                      0.05 * np.sin(2 * np.pi * 300 * t) + 1e-6 * rng.standard_normal(n)], axis=1)
        p, enbw = tone_spectrum(y, "flattop", 4096)
        p = p.astype(np.float32).astype(np.float64)
        xt.append({"name": name, "p": f32(p), "channels": 3, "fs": float(RATE), "nfft": 4096, "enbw": enbw, "lobe": 5,
                   "result": clean(measure.crosstalk(p, RATE, 4096, enbw, 5))})
    waves = []
    m = 2400
    tw = np.arange(12000) / RATE
    wsig = np.stack([0.4 * np.sin(2 * np.pi * 1000.3 * tw) + 0.05 + 1e-3 * rng.standard_normal(12000),
                     1e-3 * np.sin(2 * np.pi * 1000 * tw) + 0.05 * np.sin(2 * np.pi * 40 * tw),
                     0.2 * np.sin(2 * np.pi * 20 * tw) + 0.01 * np.sin(2 * np.pi * 2000 * tw),
                     np.full(12000, 0.25), np.zeros(12000), 1e-2 * rng.standard_normal(12000)], axis=1).astype(np.float32)
    for name, frames, hints in (("short", m, [1000.3, None, None, None, None, None]),
                                ("short_nohint", m, None),
                                ("long", 12000, [None, 1000.0, 20.0]),
                                ("tiny", 10, None),
                                ("hint_short", 60, [1000.0, 5.0])):
        x = wsig[:frames]
        waves.append({"name": name, "frames": frames, "channels": int(x.shape[1]), "hints": hints,
                      "result": clean(measure.waveform(x, RATE, hints))})
    freqs = []
    for k in range(wsig.shape[1]):
        for frames in (2400, 12000):
            y = wsig[:frames, k].astype(np.float64)
            freqs.append({"channel": k, "frames": frames, "peak": clean(measure.peak_frequency(y, RATE)),
                          "crossing": clean(measure.crossing_frequency(y, RATE))})
    aw = [[f, float(measure.a_weighting_power(f))] for f in (0.0, 10.0, 20.0, 100.0, 997.0, 1000.0, 4000.0, 12500.0, 20000.0)]
    return {"cases": cases, "crosstalk": xt, "waveform": {"signal": f32(wsig), "cases": waves}, "freqs": freqs,
            "a_weighting": aw}


# ---- the gateway: arguments, messages, readout ---------------------------------------------------------------------------

class FakeResults:
    """A results mapping with the main page's slots and nothing published."""
    slots = {"scope": {}, "spectrum": {}, "persist": {}}

    def published(self, slot):
        return 0

    def read(self, slot, newer_than=0):
        return None

    def close(self):
        pass


def answer(code, iargs):
    """The stand-in engine's answer, as the check's: refused (result 3, "no") for the persistence's command with the
    channel mask 2 and for the cross-spectrum in its real form; done ("ok") otherwise."""
    if (code == L.CMD_PERSIST_SET and len(iargs) > 3 and iargs[3] == 2) or (code == L.CMD_SPECTRUM_CROSS and iargs[0] == 2):
        return {"status": L.CS_DONE, "result_code": 3, "results": [0.0] * 4, "reply": "no"}
    return {"status": L.CS_DONE, "result_code": 0, "results": [0.0] * 4, "reply": "ok"}


def make_gateway():
    import gateway
    gw = gateway.Gateway(30.0)
    gw.sent = []

    async def cmd(code, target=0, args=(), iargs=(), text=""):
        gw.sent.append({"code": int(code), "target": int(target), "args": [float(a) for a in args],
                        "iargs": [int(i) for i in iargs]})
        return answer(code, list(iargs))
    gw._cmd = cmd
    return gw


MAIN_FIELDS = ("scope", "spectrum", "spectrogram", "measure", "persist")


def fields(gw):
    st = json.loads(gw._state_message())
    return {k: st[k] for k in MAIN_FIELDS}


def attach(gw, rate, channels, results):
    """What _check_stream does for a new input stream (and a results mapping), for the main page's part."""
    from scm_client.processing import Scope, Spectrogram, Spectrum
    import gateway
    gw.stream = SimpleNamespace(rate=rate, channels=channels, name="stand-in-str-0")
    gw.scope = Scope(rate, channels)
    gw.scope.configure(**{k: gw.scope_cfg[k] for k in gateway.SCOPE_KEYS})
    gw.spectrum = Spectrum(rate, channels)
    gw._configure_spectrum()
    gw._resolve_tone_freq()
    gw.spectrogram = Spectrogram(rate, channels)
    gw._configure_spectrogram()
    if results:
        gw.results = FakeResults()


SCENARIOS = {
    "nostream": {"stream": None, "messages": [
        {"type": "scope", "span": 0.02, "level": 0.3, "mode": "normal", "slope": "falling", "trigger": "window",
         "window_when": "enter", "channel": 1, "gen_tone": 5, "pixels": 50, "delta": 12.5, "position": 1.5,
         "holdoff": -1, "hysteresis": -0.2},
        {"type": "scope", "span": "x", "low": "-0.25", "pulse_negative": 1, "pulse_condition": "inside", "mode": "bogus"},
        {"type": "spectrum", "nfft": 4096, "window": "hann", "overlap": 0.9, "average": "linear", "length_by": "count",
         "count": 0, "seconds": 1e9, "cross": "magnitude", "pair": [1, 1], "triggered": True},
        {"type": "spectrum", "pair": [1, 0], "action": "restart", "nfft": 1000},
        {"type": "spectrogram", "nfft": 100, "channel": 3, "window": "flattop", "overlap": 0.3},
        {"type": "measure", "f_lo": -5, "f_hi": "abc", "harmonics": 70.6},
        {"type": "measure", "f_lo": 1000, "harmonics": 0},
        {"type": "persist", "on": True, "count": "sample", "length_by": "seconds", "length": 0.001, "width": 203,
         "height": 5000, "seq": "7", "ranges": [[-1, 1], [0.5, 0.2], [-0.5, 0.5], "x"]},
        {"type": "persist", "seq": "bad", "width": 3},
    ]},
    "live": {"stream": [48000, 2], "results": True, "setup": True, "messages": [
        {"type": "scope", "span": 0.005, "trigger": "pulse", "pulse_condition": "outside", "pulse_negative": True,
         "gen_phase_deg": -30, "slope": "either"},
        {"type": "scope", "action": "single", "mode": "free"},
        {"type": "scope", "action": "stop"},
        {"type": "scope", "level": 0.2},
        {"type": "persist", "on": True, "width": 401, "height": 200, "ranges": [[-1, 1], [-0.5, 0.5], [0, 1]], "seq": 3},
        {"type": "scope", "action": "run", "gen_tone": 2, "trigger": "window", "low": -0.1, "high": 0.4},
        {"type": "persist", "ranges": [[-1, 1], [-1, 1], [-0.5, 0.5]], "length_by": "infinite"},
        {"type": "persist", "on": False},
        {"type": "spectrum", "nfft": 16384, "average": "exponential", "count": 7, "cross": "real", "pair": [1, 0]},
        {"type": "spectrum", "cross": "magnitude"},
        {"type": "spectrum", "action": "stop"},
        {"type": "spectrum", "length_by": "seconds", "seconds": 0.5, "average": "linear", "action": "continue"},
        {"type": "spectrum", "action": "restart"},
        {"type": "spectrum", "triggered": True, "window": "blackmanharris7", "overlap": 0.75},
        {"type": "spectrogram", "nfft": 4096, "window": "blackmanharris7", "overlap": 0.875, "channel": 5},
        {"type": "spectrogram", "nfft": 300, "overlap": 0.6},
        {"type": "measure", "f_lo": 100, "f_hi": 50, "harmonics": 3},
        {"type": "scope", "action": "single"},
    ]},
    "mono": {"stream": [44100, 1], "results": False, "messages": [
        {"type": "spectrum", "cross": "magnitude", "pair": [0, 1], "average": "linear", "length_by": "count", "count": 4},
        {"type": "spectrum", "action": "stop"},
        {"type": "scope", "action": "single", "delta": 3.5},
        {"type": "spectrogram", "channel": 1, "nfft": 512},
        {"type": "persist", "on": True},
    ]},
}


async def run_scenario(spec):
    gw = make_gateway()
    steps = []
    if spec["stream"] is not None:
        attach(gw, spec["stream"][0], spec["stream"][1], spec.get("results", False))
    if spec.get("setup"):
        gw.sent = []
        await gw._engine_setup()
        steps.append({"message": None, "commands": gw.sent, "fields": fields(gw)})
    else:
        steps.append({"message": None, "commands": [], "fields": fields(gw)})
    for m in spec["messages"]:
        gw.sent = []
        await gw.handle(dict(m))
        steps.append({"message": m, "commands": gw.sent, "fields": fields(gw)})
    return steps


def args_refs():
    import gateway
    gw = make_gateway()
    base = dict(gw.scope_cfg)
    scope = []
    variants = [{}, {"type": "window", "window_when": "enter", "low": -0.3, "high": 0.7, "slope": "falling"},
                {"type": "pulse", "pulse_condition": "longer", "pulse_negative": True, "width_min": 1e-4,
                 "width_max": 3e-3},
                {"type": "generator", "gen_tone": 3, "gen_phase_deg": 359.99, "pixels": 5000, "channel": 3},
                {"gen_phase_deg": -90.0, "pixels": 1, "slope": "either", "span": 0.5, "holdoff": 0.25},
                {"gen_phase_deg": 1e-9}, {"gen_phase_deg": -1e-12}]
    for v in variants:
        cfg = dict(base, **v)
        for mode in ("auto", "normal", "single", "free"):
            gw.scope_cfg = dict(cfg)
            a, i = gw._scope_args(mode)
            scope.append({"cfg": cfg, "mode": mode, "args": [float(x) for x in a], "iargs": [int(x) for x in i]})
    for state, mode in (("armed", "free"), ("armed", "auto"), ("running", "normal"), ("stopped", "free")):
        scope.append({"state": state, "cfg_mode": mode,
                      "mode": ("free" if mode == "free" else "single") if state == "armed" else mode})
    spectrum = []
    for v in ({}, {"average": "linear", "length_by": "count", "count": 12, "cross": "magnitude", "pair": [1, 0]},
              {"average": "exponential", "length_by": "seconds", "seconds": 2.0, "overlap": 0.75, "nfft": 2048,
               "window": "hann", "triggered": True, "cross": "real"},
              {"average": "linear", "length_by": "unbounded"}, {"average": "peak", "length_by": "seconds"},
              {"average": "linear", "length_by": "seconds", "seconds": 0.01, "nfft": 65536, "overlap": 0.875}):
        g2 = make_gateway()
        g2.stream = SimpleNamespace(rate=44100, channels=2)
        g2.results = FakeResults()
        g2.spec_cfg.update(v)
        cfg = json.loads(json.dumps(g2.spec_cfg))
        asyncio.run(g2._spectrum_set())
        spectrum.append({"cfg": cfg, "fs": 44100.0, "count": g2._spectrum_count(44100), "commands": g2.sent,
                         "message": g2.spec_cfg["message"]})
    persist = []
    for v, ranges in (({"on": False}, []), ({"on": True, "width": 400, "height": 200}, []),
                      ({"on": True, "width": 400, "height": 8}, [(-1.0, 1.0)]),
                      ({"on": True, "width": 400, "height": 200, "count": "sample", "length_by": "seconds",
                        "length": 2.5}, [(-1.0, 1.0), (-1.0, 1.0), (0.0, 0.5), (-1.0, 1.0)]),
                      ({"on": True, "width": 1600, "height": 800, "length_by": "infinite"},
                       [(-1.0, 1.0), (-0.5, 0.5), (0.0, 1.0), (-0.5, 0.5), (0.1, 0.2), (0.1, 0.2), (0.3, 0.4),
                        (0.5, 0.6), (0.7, 0.8)])):
        g3 = make_gateway()
        g3.results = FakeResults()
        g3.persist_cfg.update(v)
        g3.persist_cfg["ranges"] = ranges
        g3.persist_tag = 4
        asyncio.run(g3._persist_set())
        persist.append({"cfg": {k: x for k, x in g3.persist_cfg.items() if k != "ranges"}, "ranges": [list(r) for r in ranges],
                        "tag": 5.0, "commands": g3.sent, "message": g3.persist_cfg["message"]})
    del gateway
    return {"scope": scope, "spectrum": spectrum, "persist": persist}


def readout_ref():
    """The readout of a spectrum result of three rows (two channels and a cross row), as _readout makes it."""
    rng = np.random.default_rng(11)
    n = 65536
    t = np.arange(n) / RATE
    y = np.stack([0.5 * np.sin(2 * np.pi * 1000 * t) + 3e-4 * np.sin(2 * np.pi * 2000 * t) + 1e-5 * rng.standard_normal(n),
                  2e-4 * np.sin(2 * np.pi * 1000 * t) + 1e-5 * rng.standard_normal(n)], axis=1).astype(np.float32)
    sp = P.Spectrum(RATE, 2)
    sp.configure(nfft=8192, window_kind="flattop", mode="linear", overlap=0.5, cross="magnitude", pair=(0, 1))
    sp.feed(0, y, [(0, n, True)])
    db, cross = sp.dbfs()
    db = db.astype(np.float32)
    db[1, 5] = -300.0  # a value that is not positive
    hdr = {"kind": 2, "channels": 3, "points": int(db.shape[1]), "flags": L.RESF_CROSS | L.RESF_COMPLETE,
           "first_index": 1000, "end_index": 1000 + n, "x0": 0.0, "dx": RATE / 8192, "sample_rate": float(RATE),
           "segments": int(sp.segments), "window": 3, "average": 0, "average_count": 15, "scaling": 0,
           "enbw_bins": float(sp.enbw_bins), "nfft": 8192, "hop": 4096, "equivalent_segments": float(sp.segments),
           "cross_form": 1, "cross_a": 0, "cross_b": 1}
    gw = make_gateway()
    gw.stream = SimpleNamespace(rate=RATE, channels=2)
    gw.results = FakeResults()
    gw.spec_res = SimpleNamespace(values=db, flag_set=hdr["flags"], **{k: v for k, v in hdr.items() if k != "flags"})
    gw.meas_cfg.update(f_lo=30.0, f_hi=18000.0, harmonics=6)
    out = json.loads(gw._readout())
    return {"header": hdr, "values": f32(db), "measure": dict(gw.meas_cfg), "readout": out}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proc = processing_refs()
    (OUT / "main_processing.json").write_text(json.dumps(clean(proc)), encoding="utf-8")
    meas = measure_refs()
    (OUT / "main_measure.json").write_text(json.dumps(clean(meas)), encoding="utf-8")
    scen = {k: {"stream": v["stream"], "results": v.get("results", False), "setup": v.get("setup", False),
                "steps": asyncio.run(run_scenario(v))} for k, v in SCENARIOS.items()}
    gwref = {"args": args_refs(), "scenarios": scen,
             "readout": readout_ref()}
    (OUT / "main_gateway.json").write_text(json.dumps(clean(gwref)), encoding="utf-8")
    for name in ("main_processing.json", "main_measure.json", "main_gateway.json"):
        print(f"wrote gateway/checks/data/{name}: {(OUT / name).stat().st_size} bytes")


if __name__ == "__main__":
    main()
