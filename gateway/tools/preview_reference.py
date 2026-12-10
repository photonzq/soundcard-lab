"""Write reference values of the Generator page's preview for gateway/checks/preview_check.cpp, from the Python code it
ports: scm_client/monitor.py (OutputMonitor) and gateway.py (_preview_message, _send_preview, _out_readout,
_check_output and the preview field of _state_message). Run on a desktop computer with the Python gateway's packages,
from the repository root:

    python gateway/tools/preview_reference.py

It writes gateway/checks/data/preview_monitor.json and preview_messages.json.

The monitor reads a synthetic output ring: a stand-in for the stream mapping (FakeRing below) that the cases fill block
by block, with a block record per block, as the engine's output thread does; the check builds the same ring in shared
memory and fills it with the same frames. The frames are computed here and in the check from the same formula (sines
quantised to 16 bits plus integer noise from a hash of the frame index), so that both have the same float32 samples
without storing them. After each step of a case the reference holds what the gateway sends: the binary messages of
kinds 5 and 6 (header and values), the out_readout message and the state message's preview field.

Arrays of numbers are stored as base 64 of their little-endian bytes ({"f32": ...}), so that float32 values reach the
check exactly, with the alphabet of main_reference.py (N, S, U, n, s and u replaced by ! # $ % & *). No engine is
needed."""
import asyncio
import base64
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import layout as L  # noqa: E402
from scm_client.monitor import OutputMonitor  # noqa: E402

OUT = ROOT / "gateway" / "checks" / "data"
HEADER = struct.Struct("<IIIIdd")
ALPHABET = str.maketrans("NSUnsu", "!#$%&*")
M64 = (1 << 64) - 1


def b64(raw):
    return base64.b64encode(raw).decode("ascii").translate(ALPHABET)


def f32(a):
    return {"f32": b64(np.ascontiguousarray(a, dtype="<f4").tobytes())}


def clean(v):
    """JSON-ready: numpy scalars as Python numbers, NaN as None."""
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.floating):
        v = float(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


# ---- the synthetic output -------------------------------------------------------------------------------------------

def noise(first, n, channel, seed, amp):
    """Integer noise in [-amp, amp] (16-bit steps) of frames first .. first + n - 1 of a channel: a hash of the frame
    index in 64-bit arithmetic (preview_check.cpp, noise)."""
    if amp <= 0:
        return np.zeros(n, dtype=np.int64)
    k = np.arange(first, first + n, dtype=np.uint64)
    off = np.uint64(((channel + 1) * 1442695040888963407 + seed) & M64)
    h = k * np.uint64(6364136223846793005) + off
    h ^= h >> np.uint64(29)
    h *= np.uint64(0xBF58476D1CE4E5B9)
    h ^= h >> np.uint64(32)
    return (h % np.uint64(2 * amp + 1)).astype(np.int64) - amp


def synth(case, first, n):
    """Frames first .. first + n - 1 (n x channels, float32): per channel a sin(2 pi f i / rate + phi) + b sin(2 pi 3 f i
    / rate) + dc, quantised to 16 bits (round half to even), plus the noise, clipped, over 32768."""
    i = np.arange(first, first + n, dtype=np.float64)
    rate = float(case["rate"])
    out = np.empty((n, case["channels"]), dtype=np.float32)
    for c, s in enumerate(case["signal"]):
        v = s["a"] * np.sin(2.0 * np.pi * s["f"] * i / rate + s["phi"]) + s["b"] * np.sin(2.0 * np.pi * 3.0 * s["f"] * i / rate) + s["dc"]
        q = np.round(v * 32767.0) + noise(first, n, c, case["seed"], case["noise"])
        out[:, c] = (np.clip(q, -32768.0, 32767.0) / 32768.0).astype(np.float32)
    return out


class FakeRing:
    """A stream mapping as scm_client.reader reads it (capacity, largest_write, block_capacity, samples, blocks,
    write_count, block_count), written as the engine writes its output ring: the frames, then a block record each."""

    def __init__(self, case):
        self.rate, self.channels = case["rate"], case["channels"]
        self.capacity, self.largest_write = case["capacity"], case["largest"]
        self.block_capacity = case["block_capacity"]
        self.samples = np.zeros((self.capacity, self.channels), dtype=np.float32)
        self.blocks = np.zeros(self.block_capacity, dtype=L.BLOCK_RECORD)
        self.wc = self.bc = 0

    def _record(self, frames, flags):
        r = self.blocks[self.bc & (self.block_capacity - 1)]
        r["first_index"], r["device_position"], r["qpc_100ns"], r["frames"], r["flags"] = self.wc, 0, 0, frames, flags
        self.bc += 1

    def _put(self, data):
        for j in range(len(data)):
            self.samples[(self.wc + j) % self.capacity] = data[j]

    def write(self, case, n):
        """n frames of the signal in blocks of case["block"] frames; the first block of all starts the session."""
        while n > 0:
            m = min(n, case["block"])
            self._record(m, L.BLK_SESSION_START if self.wc == 0 else 0)
            self._put(synth(case, self.wc, m))
            self.wc += m
            n -= m

    def gap(self, n):
        """n zero frames with a gap record (the engine's zeros for frames it could not render in time)."""
        self._record(n, L.BLK_GAP)
        self._put(np.zeros((n, self.channels), dtype=np.float32))
        self.wc += n

    def write_count(self):
        return self.wc

    def block_count(self):
        return self.bc

    def close(self):
        pass


# ---- the cases ------------------------------------------------------------------------------------------------------

TWO = [{"a": 0.5, "f": 1000.0, "phi": 0.3, "b": 0.02, "dc": 0.0},
       {"a": 0.3, "f": 440.0, "phi": 1.1, "b": 0.0, "dc": 0.05}]
BASE = {"rate": 48000, "channels": 2, "capacity": 1 << 17, "largest": 480, "block_capacity": 1024, "block": 480,
        "noise": 3, "seed": 11, "signal": TWO}


def case(name, settings, steps, **over):
    c = dict(BASE)
    c.update(over)
    c.update(name=name, settings=settings, steps=steps)
    return c


def ticks(*writes):
    """write n, tick, ... (the first tick of a case starts the reader at the write count)."""
    out = []
    for n in writes:
        out += [{"write": n}, {"tick": True}]
    return out


CASES = [
    case("default settings, two channels",
         {},
         [{"tick": True}] + ticks(7200, 7200, 4800, 9600) + [{"tick": True}, {"message": {"type": "preview", "pixels": 100}},
                                                            {"tick": True}, {"message": {"type": "preview", "trigger": "free"}}]
         + ticks(2400)),
    case("long span with min-max pairs, exponential average, trigger on the second output",
         {"span": 0.1, "channel": 1, "level": 0.1, "nfft": 4096, "window": "hann", "average": 4, "pixels": 800},
         [{"tick": True}] + ticks(12000, 12000, 24000) +
         [{"message": {"type": "preview", "nfft": 2048, "average": 0, "window": "flattop"}}, {"tick": True}] + ticks(6000)),
    case("free running, one channel at 44.1 kHz",
         {"trigger": "free", "span": 0.02, "nfft": 1024, "window": "flattop", "pixels": 100},
         [{"tick": True}] + ticks(5000, 3000, 20000),
         rate=44100, channels=1, signal=[{"a": 0.7, "f": 997.0, "phi": 0.0, "b": 0.01, "dc": -0.01}], noise=5, seed=3),
    case("auto without a crossing: free running after ten updates",
         {"level": 0.9, "span": 0.01, "nfft": 256, "window": "rect", "average": 10},
         [{"tick": True}] + ticks(*([800] * 13))),
    case("a gap and lost frames, small ring",
         {"nfft": 2048, "average": 3, "span": 0.005, "window": "blackmanharris"},
         [{"tick": True}, {"write": 10240}, {"tick": True}, {"gap": 2048}, {"write": 8192}, {"tick": True},
          {"write": 72000}, {"tick": True}, {"write": 4096}, {"tick": True}, {"check": True}],
         capacity=1 << 15, largest=512, block_capacity=256, block=512, seed=5),
    case("channel beyond the stream's outputs, negative level",
         {"channel": 5, "level": -0.2, "span": 0.003, "nfft": 512, "average": 2, "pixels": 400},
         [{"tick": True}] + ticks(3000, 3000, 6000)),
]

# Messages to a fresh gateway with no monitor, the settings after each (gateway.py, _preview_message).
MESSAGES = [
    {"span": 5}, {"span": -1}, {"span": "0.02"}, {"span": "abc"}, {"span": None}, {"span": True}, {"span": 0.0125},
    {"trigger": "normal"}, {"trigger": "free"}, {"trigger": 1}, {"trigger": "auto"},
    {"channel": 70.7}, {"channel": -3}, {"channel": 2.9}, {"channel": "x"},
    {"level": 2}, {"level": -0.25}, {"level": "-7"},
    {"nfft": 1000}, {"nfft": 512}, {"nfft": 131072}, {"nfft": 128}, {"nfft": 256.9}, {"nfft": "2048"}, {"nfft": 65536},
    {"nfft": 1e300}, {"nfft": -512},
    {"window": "bogus"}, {"window": "hann"}, {"window": "blackmanharris7"}, {"window": 3},
    {"average": 1e6}, {"average": 3.7}, {"average": -2},
    {"pixels": 50}, {"pixels": 5000}, {"pixels": 1234.9},
    {"span": 0.05, "trigger": "free", "channel": 1, "level": 0.5, "nfft": 16384, "window": "flattop", "average": 7,
     "pixels": 640, "other": 1},
]


def header_of(data):
    kind, ch, pts, flags, x0, dx = HEADER.unpack_from(data, 0)
    vals = np.frombuffer(data[HEADER.size:], dtype="<f4")
    return {"kind": kind, "channels": ch, "points": pts, "flags": flags, "x0": x0, "dx": dx, "values": f32(vals)}


def preview_field(gw):
    return json.loads(gw._state_message())["preview"]


async def run_case(c):
    import gateway
    gw = gateway.Gateway(30.0)
    gw._preview_message(dict(c["settings"], type="preview"))
    ring = FakeRing(c)
    # What _check_output does once a page shows the preview and the output slot names the mapping.
    gw.outmon = OutputMonitor(ring)
    gw.outmon_key = ("stand-in-out", 1)
    gw.outmon.configure(gw.prev_cfg)
    out = {"open": preview_field(gw), "results": []}
    for st in c["steps"]:
        r = {}
        if "write" in st:
            ring.write(c, st["write"])
        elif "gap" in st:
            ring.gap(st["gap"])
        elif "message" in st:
            gw._preview_message(dict(st["message"]))
            r["preview"] = preview_field(gw)
        elif "check" in st:
            gw._check_output()  # no state: the monitor closes
            r["preview"] = preview_field(gw)
            r["readout"] = json.loads(gw._out_readout())
        elif "tick" in st:
            gw.cached.pop("out_scope", None)
            gw.cached.pop("out_spectrum", None)
            gw.outmon.poll()
            await gw._send_preview()
            r["scope"] = header_of(gw.cached["out_scope"]) if "out_scope" in gw.cached else None
            r["spectrum"] = header_of(gw.cached["out_spectrum"]) if "out_spectrum" in gw.cached else None
            r["readout"] = json.loads(gw._out_readout())
            r["preview"] = preview_field(gw)
        out["results"].append(r)
    return out


def main():
    import gateway
    cases = []
    for c in CASES:
        res = asyncio.run(run_case(c))
        cases.append({k: c[k] for k in c} | res)
    gw = gateway.Gateway(30.0)
    closed = {"preview": preview_field(gw), "readout": json.loads(gw._out_readout())}
    msgs = []
    for m in MESSAGES:
        gw._preview_message(dict(m, type="preview"))
        msgs.append({"message": dict(m, type="preview"), "preview": preview_field(gw)})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "preview_monitor.json").write_text(json.dumps(clean({"cases": cases})), encoding="utf-8")
    (OUT / "preview_messages.json").write_text(json.dumps(clean({"closed": closed, "messages": msgs})), encoding="utf-8")


if __name__ == "__main__":
    main()
