"""Write the reference values of the lock-in part (gateway/checks/lockin_check.cpp) from the Python code: the offset's
estimation (frontend/scm_client/delta.py), the snapshot decoding and the commands of frontend/scm_client/lockin.py, and
the Python gateway's handling of "lockin" and "delta" page messages (frontend/gateway.py) with a stand-in for the
engine's commands, including a whole offset measurement on synthetic rings. Run on a desktop computer with the Python
gateway's packages, from the repository root:

    python gateway/tools/lockin_reference.py

Signals come from a 64-bit linear congruential generator that the check reproduces bit for bit, so that the files hold
the settings and the results, not the signals. Writes gateway/checks/data/lockin_delta.json, lockin_snapshot.json,
lockin_commands.json and lockin_messages.json."""
import asyncio
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
import gateway  # noqa: E402
from scm_client import delta as D  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import lockin as LK  # noqa: E402

DATA = ROOT / "gateway" / "checks" / "data"
M64 = (1 << 64) - 1


class Lcg:
    """Uniform values in [-1, 1): state = state * 6364136223846793005 + 1442695040888963407 (mod 2^64), value from the
    top 53 bits. lockin_check.cpp has the same generator."""

    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return ((self.s >> 11) / 9007199254740992.0) * 2.0 - 1.0

    def array(self, n):
        return np.array([self.next() for _ in range(n)], dtype=np.float64)


def jnum(v):
    """A number for JSON: infinities as strings, which the check reads back."""
    if isinstance(v, float) and math.isinf(v):
        return "inf" if v > 0 else "-inf"
    return v


def clean(v):
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating,)):
        return jnum(float(v))
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, float):
        return jnum(v)
    return v


def delayed(base, offset, k, a, noise, scale):
    """y[i] = (1 - a) base[i - k] + a base[i - k - 1] + scale noise[i], base indexed from -offset."""
    n = len(noise)
    y = np.empty(n)
    for i in range(n):
        y[i] = (1.0 - a) * base[i - k + offset] + a * base[i - k - 1 + offset] + scale * noise[i]
    return y


# ---- the cross-correlation and the phase slope ------------------------------------------------------------------------

def correlate_cases():
    out = []
    # each case: x from seed sx (nx values); y from a base noise (seed sb, delayed by k + a) plus noise (seed sn) * scale
    specs = [
        dict(name="integer lag 37", nx=1000, ny=1300, sb=11, k=37, a=0.0, sn=12, scale=0.1, lo=0, hi=300, guard=4,
             sign=1.0),
        dict(name="fractional lag 123.4", nx=1500, ny=2000, sb=21, k=123, a=0.4, sn=22, scale=0.05, lo=0, hi=500,
             guard=4, sign=1.0),
        dict(name="inverted, lag 80.75", nx=800, ny=1200, sb=31, k=80, a=0.75, sn=32, scale=0.2, lo=0, hi=400, guard=16,
             sign=-1.0),
        dict(name="peak outside the window (edge)", nx=600, ny=1000, sb=41, k=300, a=0.0, sn=42, scale=0.05, lo=0,
             hi=100, guard=4, sign=1.0),
        dict(name="guard covers every lag", nx=500, ny=520, sb=51, k=10, a=0.25, sn=52, scale=0.05, lo=0, hi=20,
             guard=40, sign=1.0),
        dict(name="negative lags searched", nx=700, ny=700, sb=61, k=-25, a=0.5, sn=62, scale=0.1, lo=-100, hi=100,
             guard=4, sign=1.0),
    ]
    for s in specs:
        off = 2000
        base = Lcg(s["sb"]).array(s["ny"] + 2 * off)
        x = np.array([base[m + off] for m in range(s["nx"])])
        y = s["sign"] * delayed(base, off, s["k"], s["a"], Lcg(s["sn"]).array(s["ny"]), s["scale"])
        r = D.correlate(x, y, s["lo"], s["hi"], s["guard"])
        out.append(dict(s, result=clean(r), x_head=[float(v) for v in x[:3]], y_head=[float(v) for v in y[:3]]))
    return out


def phase_slope_cases():
    """delta.phase_slope_fraction on cross-spectra of a few kinds: broadband (a fraction), narrowband (too few bins)."""
    out = []
    for name, seed, k, a, n, lag, narrow in (("broadband, fraction 0.3", 71, 40, 0.3, 1024, 40, False),
                                              ("broadband, fraction -0.2 seen as lag 41", 72, 40, 0.8, 1024, 41, False),
                                              ("narrowband: too few bins", 73, 40, 0.3, 1024, 40, True)):
        off = 100
        base = Lcg(seed).array(n + 2 * off)
        if narrow:  # a sine with an exact number of periods: one bin
            base = np.sin(2 * np.pi * 8 * np.arange(len(base)) / n)
        x = np.array([base[m + off] for m in range(n // 2)])
        y = delayed(base, off, k, a, np.zeros(n // 2), 0.0)
        S = np.conj(np.fft.rfft(x, n)) * np.fft.rfft(y, n)
        f = D.phase_slope_fraction(S, lag, n)
        out.append(dict(name=name, seed=seed, k=k, a=a, n=n, lag=lag, narrow=narrow, frac=f))
    return out


# ---- block records ----------------------------------------------------------------------------------------------------

def rec(first, pos, qpc, frames, flags=0):
    return dict(first_index=first, device_position=pos, qpc_100ns=qpc, frames=frames, flags=flags)


def as_records(lst):
    a = np.zeros(len(lst), dtype=L.BLOCK_RECORD)
    for i, r in enumerate(lst):
        for k, v in r.items():
            a[i][k] = v
    return a


class FakeStream:
    """A stream mapping as scm_client.delta and scm_client.reader read it: capacity, largest_write, samples, blocks."""

    def __init__(self, rate, channels, capacity, largest, block_capacity, samples, wc, records):
        self.rate, self.channels, self.capacity, self.largest_write = rate, channels, capacity, largest
        self.block_capacity = block_capacity
        self.samples = samples
        self.wc = wc
        self.blocks = np.zeros(block_capacity, dtype=L.BLOCK_RECORD)
        for i, r in enumerate(records):  # records in the order written; record i has sequence number i
            for k, v in r.items():
                self.blocks[i & (block_capacity - 1)][k] = v
        self.bc = len(records)

    def write_count(self):
        return self.wc

    def block_count(self):
        return self.bc

    def close(self):
        pass


def record_cases():
    """coarse_offset and output_queue on record lists (oldest first, as written)."""
    cases = []
    out1 = [rec(1000 + 480 * i, 600 + 480 * i + (7 * i) % 13, 10_000_000 + 600_000 * i, 480) for i in range(9)]
    out1.append(rec(5800, 0, 0, 480, L.BLK_GAP))  # the newest: a gap record, skipped
    in1 = [rec(2000 + 480 * i, 0, 10_100_000 + 600_000 * i, 480) for i in range(10)]
    in1.append(rec(6800, 0, 16_200_000, 0))  # the newest: no frames, skipped
    cases.append(dict(name="usable records behind a gap and an empty record", out=out1, inp=in1, rate=48000.0))
    out2 = [rec(100 + 256 * i, 50 + 256 * i + i, 50_000_000 + 53_333 * i, 256) for i in range(6)]
    in2 = [rec(300 + 256 * i, 0, 50_020_000 + 53_333 * i, 256) for i in range(5)]
    cases.append(dict(name="six output records (even count for the median)", out=out2, inp=in2, rate=48000.0))
    cases.append(dict(name="no input record", out=out2, inp=[], rate=44100.0))
    out3 = [rec(10 * i, 0, 0, 10) for i in range(4)]  # no time stamps
    cases.append(dict(name="no output time stamps", out=out3, inp=in2, rate=44100.0))
    for c in cases:
        so = FakeStream(c["rate"], 1, 1024, 16, 64, None, 0, c["out"])
        si = FakeStream(c["rate"], 1, 1024, 16, 64, None, 0, c["inp"])
        c["coarse"] = D.coarse_offset(so, si, c["rate"])
        c["queue"] = D.output_queue(so, c["rate"])
        c["recent_out"] = len(D.recent_records(so))
    # the loop estimate of Eqs. (41) and (42)
    loops = [dict(t_q=tq, t_x=tx, result=list(D.loop_estimate(tq, tx))) for tq, tx in ((0.01, 0.005), (0.0213, -0.0004))]
    # recent_records after the block ring wrapped: capacity 8, 20 records written, at most 7 kept (cap - 1)
    wrap = [rec(i, i, 1 + i, 1) for i in range(20)]
    sw = FakeStream(48000, 1, 1024, 16, 8, None, 0, wrap)
    wrap_firsts = [int(r["first_index"]) for r in D.recent_records(sw)]
    return cases, loops, dict(records=wrap, block_capacity=8, firsts=wrap_firsts)


# ---- a whole measurement on synthetic rings ---------------------------------------------------------------------------

MEAS = dict(rate=8000, out_channels=2, in_channels=2, capacity=65536, largest=256, block_capacity=64, wc_out=40000,
            wc_in=40000, base_seed=101, out0_seed=102, in0_seed=103, noise_seed=104, base_offset=5000, k=1234, a=0.37,
            noise_scale=0.05, source_start=20000)


def meas_streams():
    """The output ring: channel 1 the base noise, channel 0 other noise; the input ring: channel 1 the base noise
    delayed by k + a frames plus noise, channel 0 other noise. Records with time stamps that put the coarse offset some
    50 frames from the true one."""
    m = MEAS
    n_base = m["capacity"] + 2 * m["base_offset"]
    base = Lcg(m["base_seed"]).array(n_base)
    cap = m["capacity"]
    out = np.zeros((cap, m["out_channels"]), dtype=np.float32)
    inn = np.zeros((cap, m["in_channels"]), dtype=np.float32)
    o0 = Lcg(m["out0_seed"]).array(m["wc_out"])
    i0 = Lcg(m["in0_seed"]).array(m["wc_in"])
    nz = Lcg(m["noise_seed"]).array(m["wc_in"])
    for i in range(m["wc_out"]):
        out[i % cap, 0] = o0[i]
        out[i % cap, 1] = base[i + m["base_offset"]]
    k, a = m["k"], m["a"]
    for i in range(m["wc_in"]):
        inn[i % cap, 0] = i0[i]
        v = (1.0 - a) * base[i - k + m["base_offset"]] + a * base[i - k - 1 + m["base_offset"]] + m["noise_scale"] * nz[i]
        inn[i % cap, 1] = v
    out_recs = [rec(38000 + 200 * j, 37600 + 200 * j - (j % 3) * 5, 9_990_000_000 + 250_000 * j, 200) for j in range(8)]
    in_recs = [rec(38200 + 200 * j, 0, 9_990_100_000 + 250_000 * j, 200) for j in range(8)]
    return out, inn, out_recs, in_recs


# ---- the gateway with a stand-in for the engine -----------------------------------------------------------------------

class StandIn:
    """Replaces the gateway's command call: records (code, target, args, iargs) and answers CS_DONE with result code 0,
    results [0.25, 1.5, 100.0, 0.0] (code 40: the burst's first output index) and reply "ok", or for a code in `refuse`
    the result code and reply given. lockin_check.cpp answers the same."""

    def __init__(self, gw):
        self.sent, self.refuse = [], {}
        gw._cmd = self.cmd
        gw.engine = object()  # the handlers ask only whether there is one

    async def cmd(self, code, target=0, args=(), iargs=(), text=""):
        self.sent.append([int(code), int(target), [float(v) for v in args], [int(v) for v in iargs]])
        if code in self.refuse:
            rc, reply = self.refuse[code]
            return {"status": L.CS_DONE, "result_code": rc, "results": [0.0] * 4, "reply": reply}
        results = [float(MEAS["source_start"]), 0.0, 0.0, 0.0] if code == L.CMD_SOURCE_SET else [0.25, 1.5, 100.0, 0.0]
        return {"status": L.CS_DONE, "result_code": 0, "results": results, "reply": "ok"}


def state_record(in_name, out_name, gen_in=3, sess_in=1, gen_out=5, sess_out=2):
    """The engine's state record as the gateway reads it, with an input (slot 0) and an output (slot 1)."""
    return {"stream_count": 2, "streams": [
        {"in_use": 1, "direction": 0, "stream_mapping": in_name.encode() + b"\0", "generation": gen_in,
         "session": sess_in, "sample_rate": MEAS["rate"], "channels": MEAS["in_channels"]},
        {"in_use": 1, "direction": 1, "stream_mapping": out_name.encode() + b"\0", "generation": gen_out,
         "session": sess_out, "sample_rate": MEAS["rate"], "channels": MEAS["out_channels"]}]}


IN_NAME, OUT_NAME = "scm-chk-lockin-in", "scm-chk-lockin-out"  # the check adds its process number

STEPS = [
    {"msg": {"type": "lockin", "action": "set", "index": 0,
             "settings": {"freq_hz": 1234.5, "tau": 0.05, "poles": 3, "ref": "generator", "a": 1, "phase_deg": 30,
                          "on": False, "unknown": 7, "input": "difference", "b": 0}}},
    {"msg": {"type": "lockin", "action": "set", "index": 3, "rate": 250, "settings": {"harmonic": "2", "periods": 2.7,
                                                                                       "poles": 0, "ratio_to": 0}}},
    {"msg": {"type": "lockin", "action": "set", "index": 5, "settings": {"tau": 0.2}}, "refuse": {"50": [3, "tau too short"]}},
    {"msg": {"type": "lockin", "action": "set", "index": 0, "settings": {"tau": "x"}}, "refuse": {"50": [3, "no input 1"]}},
    {"msg": {"type": "lockin", "action": "set", "index": 1, "means": 1, "settings": {"freq_hz": 50.0}}},
    {"msg": {"type": "lockin", "action": "autophase", "index": 1}},
    {"msg": {"type": "lockin", "action": "reset", "index": 3}},
    {"msg": {"type": "lockin", "action": "off", "index": 3}},
    {"msg": {"type": "lockin", "action": "off", "index": 2}, "refuse": {"51": [2, ""]}},
    {"msg": {"type": "lockin", "action": "stats", "window": 12.5, "reset": True}},
    {"msg": {"type": "lockin", "action": "stats", "window": 7}, "refuse": {"65": [4, "no lock-in"]}},
    {"msg": {"type": "lockin", "action": "stats", "window": -3}, "refuse": {"65": [4, "busy"]}},
    {"msg": {"type": "lockin", "action": "set", "index": 9, "rate": 0.5}},
    {"msg": {"type": "lockin", "action": "pll_set", "index": 1, "settings": {"channel": 1, "f_start": 440, "bandwidth": 5}}},
    {"msg": {"type": "lockin", "action": "pll_set", "index": 0, "settings": {"lock_limit": 0.1}},
     "refuse": {"54": [3, "bandwidth too wide"]}},
    {"msg": {"type": "lockin", "action": "pll_off", "index": 1}},
    {"msg": {"type": "lockin", "action": "fast_set", "index": 1,
             "settings": {"input": 1, "ref": "oscillator", "tone": 2, "freq_hz": 2000, "phase_deg": -45, "poles": 1,
                          "tau": 0.001, "harmonic": 2}}},
    {"msg": {"type": "lockin", "action": "fast_set", "index": 0, "settings": {"tau": 0.0}},
     "refuse": {"56": [3, "tau must be positive"]}},
    {"msg": {"type": "lockin", "action": "fast_off", "index": 1}},
    {"msg": {"type": "lockin", "action": "ctl_set",
             "settings": {"quantity": "phase", "actuator": "frequency", "setpoint": 90, "kp": 0.5, "ki": 2,
                          "out_min": -10, "out_max": 10, "slew": 1.5, "demod": 1, "tone": 1}}},
    {"msg": {"type": "lockin", "action": "ctl_set", "settings": {"quantity": "r", "setpoint": 0.02}},
     "refuse": {"58": [3, "no fast demodulator"]}},
    {"msg": {"type": "lockin", "action": "ctl_off"}},
    {"msg": {"type": "lockin", "action": "set", "index": 2, "means": 2,
             "settings": {"ref": "pll", "ref_index": 1, "freq_hz": 100}}},
    {"msg": {"type": "delta", "action": "set", "frames": "abc"}},
    {"msg": {"type": "delta", "action": "set", "frames": 123.456, "level_db": -80, "seconds": 5, "outputs": 3.9,
             "input": -2}},
    {"msg": {"type": "delta", "action": "set", "frames": 7}, "refuse": {"35": [3, "outside the ring"]}},
    {"state": {"sess_in": 4}},
    {"msg": {"type": "delta", "level_db": -3, "seconds": 0.01}},
    {"msg": {"type": "delta", "action": "measure", "outputs": 2, "input": 1, "seconds": 0.5, "level_db": -20}},
]


def message_steps():
    out_s, in_s, out_recs, in_recs = meas_streams()
    m = MEAS
    fakes = {OUT_NAME: FakeStream(m["rate"], m["out_channels"], m["capacity"], m["largest"], m["block_capacity"], out_s,
                                  m["wc_out"], out_recs),
             IN_NAME: FakeStream(m["rate"], m["in_channels"], m["capacity"], m["largest"], m["block_capacity"], in_s,
                                 m["wc_in"], in_recs)}
    gateway.StreamMapping = lambda name: fakes[name]

    async def run():
        gw = gateway.Gateway(30.0)
        si = StandIn(gw)
        gw.state = state_record(IN_NAME, OUT_NAME)
        steps = []
        for st in STEPS:
            si.sent = []
            si.refuse = {int(k): v for k, v in st.get("refuse", {}).items()}
            if "state" in st:
                gw.state = state_record(IN_NAME, OUT_NAME, **st["state"])
            else:
                msg = st["msg"]
                if msg["type"] == "lockin":
                    await gw._lockin_message(msg)
                else:
                    await gw._delta_message(msg)
                while gw.tasks:
                    await asyncio.gather(*list(gw.tasks))
            lockin = dict(gw.lockin_cfg, **gw.files.lockin_history_state())
            delta = gw._delta_state()
            steps.append(clean(dict(st, sent=si.sent, lockin=json.loads(json.dumps(lockin)),
                                    delta=json.loads(json.dumps(clean(delta), default=str)))))
        return steps

    return asyncio.run(run())


# ---- the snapshot -----------------------------------------------------------------------------------------------------

class FakeResult:
    def __init__(self, number, values, raw, dx):
        self.number, self.values, self.raw, self.dx = number, values, raw, dx


class FakeResults:
    def __init__(self, r):
        self.r = r
        self.slots = {"lockin": None}

    def read(self, name, newer_than):
        return self.r if self.r.number > newer_than else None


def snapshot_values(rows):
    """Row j, column c: the flags column 0 counts through 0..63; columns that are ints in the snapshot carry fractions
    and signs that int() truncates; the others a smooth function."""
    v = np.zeros((rows, 16))
    for j in range(rows):
        for c in range(16):
            v[j, c] = math.sin(0.7 * j + 0.31 * c) * 10 ** ((c % 5) - 2)
        v[j, 0] = float((j * 13 + 5) % 64)
        for c in (5, 7, 8, 9, 10, 11, 14, 15):
            if j >= 8 or c in (11, 14, 15):
                v[j, c] = round(v[j, c] * 100.0, 3) - 0.5 * (j % 2)
    if rows >= 13:
        v[11, 6] = 1.0  # fast demodulator 2 referenced to the generator
        v[12, 8], v[12, 9] = 3.0, 7.0  # the controller: phase, an unknown actuator
    return v


def snapshot_cases():
    out = []
    for rows, name, dx in ((10, "", 0.01), (13, "scm-chk-no-such-lockin-stream", 0.0025), (13, "", 0.0)):
        vals = snapshot_values(rows)
        raw = bytearray(256)
        nb = name.encode()
        raw[160:160 + len(nb)] = nb
        res = FakeResults(FakeResult(7, vals.ravel(), bytes(raw), dx))
        lk = LK.Lockin()
        snap = lk.read_snapshot(res)
        out.append(dict(rows=rows, name=name, dx=dx, values=vals.ravel().tolist(), snapshot=clean(snap)))
    return out


def calibration_case():
    """calibrationweb.lockin_cal with a stand-in factor: [1 + 0.1 ch + f / 1e4, -0.05 ch] for channels 0 to 2, none for
    channel 3 or f <= 0; channels 4 and 5 differ by 0.5 %, 4 and 6 by 2 %."""
    from scm_client.calibrationweb import CalibrationService

    def factor(ch, f):
        if ch == 3 or not (f and f > 0):
            return None
        if ch in (4, 5, 6):
            return [1.0 + {4: 0.0, 5: 0.005, 6: 0.02}[ch], 0.0]
        return [1.0 + 0.1 * ch + f / 1e4, -0.05 * ch]

    cs = CalibrationService.__new__(CalibrationService)
    cs.lockin_factor = factor
    demods = [{"ref_hz": f} for f in (1000.0, 250.0, 0.0, 400.0, 600.0, 700.0, 800.0, 900.0)]
    cfg = [dict(on=True, a=0, input="single", ratio_to=-1), dict(on=True, a=1, b=2, input="difference", ratio_to=-1),
           dict(on=True, a=1, input="single", ratio_to=-1), dict(on=True, a=3, input="single", ratio_to=-1),
           dict(on=True, a=4, b=5, input="difference", ratio_to=-1), dict(on=True, a=4, b=6, input="difference", ratio_to=-1),
           dict(on=True, a=2, input="single", ratio_to=1), dict(on=False, a=2, input="single", ratio_to=-1)]
    return dict(ref_hz=[d["ref_hz"] for d in demods], cfg=cfg, cal=cs.lockin_cal(demods, cfg))


# ---- the commands -----------------------------------------------------------------------------------------------------

def command_cases():
    demods = [{}, {"input": "difference", "a": 2, "b": 3, "ref": "pll", "ref_index": 1, "harmonic": 3, "poles": 0,
                   "periods": 5, "ratio_to": 2, "freq_hz": 997.0, "phase_deg": 123.4, "tau": 0.02, "rate": 400.0,
                   "window": 9.0, "means": 1},
              {"input": "nonsense", "ref": "nonsense", "a": 1.9, "poles": 4.2, "phase_deg": -720.5, "means": 2}]
    fasts = [{}, {"input": 1, "ref": "oscillator", "tone": 3, "harmonic": 2, "poles": 0, "freq_hz": 12.5,
                  "phase_deg": 90.0, "tau": 0.5}, {"ref": "?", "harmonic": 1.7}]
    ctls = [{}, {"quantity": "phase", "actuator": "phase", "setpoint": 45.0, "demod": 1, "tone": 2, "kp": 1.0, "ki": 3.0,
                 "out_min": -1.0, "out_max": 1.0, "slew": 0.25},
            {"quantity": "y", "actuator": "frequency", "setpoint": -0.3}, {"quantity": "q", "actuator": "q"}]
    out = {"demod": [], "fast": [], "ctl": []}
    for s in demods:
        a, i = LK.demod_command(s)
        out["demod"].append(dict(settings=s, args=list(a), iargs=list(i)))
    for s in fasts:
        a, i = LK.fast_command(s)
        out["fast"].append(dict(settings=s, args=list(a), iargs=list(i)))
    for s in ctls:
        a, i = LK.ctl_command(s)
        out["ctl"].append(dict(settings=s, args=list(a), iargs=list(i)))
    return out


def write(name, obj):
    p = DATA / name
    p.write_text(json.dumps(obj, indent=1, allow_nan=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {p.relative_to(ROOT)}")


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    cases, loops, wrap = record_cases()
    write("lockin_delta.json", clean(dict(correlate=correlate_cases(), phase_slope=phase_slope_cases(), records=cases,
                                          loops=loops, wrap=wrap, meas=MEAS)))
    write("lockin_snapshot.json", clean(dict(cases=snapshot_cases(), calibration=calibration_case())))
    write("lockin_commands.json", clean(command_cases()))
    write("lockin_messages.json", dict(in_name=IN_NAME, out_name=OUT_NAME, steps=message_steps(),
                                       streams=dict(meas_records()), defaults=json.loads(json.dumps(clean(
                                           gateway.Gateway(30.0)._delta_state()), default=str))))


def meas_records():
    _, _, out_recs, in_recs = meas_streams()
    return [("out_records", out_recs), ("in_records", in_recs)]


if __name__ == "__main__":
    main()
