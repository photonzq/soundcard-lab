"""The engine's lock-in (notes/framework/interfaces.md, Section 16): its snapshot in the results mapping, its lock-in
stream, and the commands that set it."""
import numpy as np

from .engine import StreamMapping
from .reader import StreamReader

RES_LOCKIN = 4
MAX_DEMODS, MAX_PLLS, COLUMNS = 8, 2, 16
CMD_LOCKIN_SET, CMD_LOCKIN_OFF, CMD_LOCKIN_AUTOPHASE, CMD_LOCKIN_RESET, CMD_PLL_SET, CMD_PLL_OFF = 50, 51, 52, 53, 54, 55
INPUTS = {"single": 0, "difference": 1}
REFS = {"generator": 0, "oscillator": 1, "pll": 2}


def demod_command(s):
    """The arguments of LOCKIN_SET from a demodulator's settings (a dict as the page sends it)."""
    i0 = INPUTS.get(s.get("input", "single"), 0) + 256 * int(s.get("a", 0)) + 65536 * int(s.get("b", 1))
    i1 = REFS.get(s.get("ref", "oscillator"), 1) + 256 * int(s.get("ref_index", 0))
    poles = int(s.get("poles", 4))
    i2 = int(s.get("harmonic", 1)) + 256 * poles + 65536 * int(s.get("periods", 1))
    ratio = int(s.get("ratio_to", -1))
    args = (float(s.get("freq_hz", 1000.0)), float(s.get("phase_deg", 0.0)) * np.pi / 180.0,
            float(s.get("tau", 0.1)), float(s.get("rate", 100.0)), float(s.get("window", 1.0)))
    return args, (i0, i1, i2, ratio)


def _row_demod(r):
    flags = int(r[0])
    return {"enabled": bool(flags & 1), "settled": bool(flags & 2), "overload": bool(flags & 4),
            "ref_missing": bool(flags & 8), "x": r[1], "y": r[2], "r": r[3], "phase": r[4], "mean_x": r[5],
            "mean_y": r[6], "std_x": r[7], "std_y": r[8], "ref_hz": r[9], "tau": r[10], "poles": int(r[11]),
            "enbw": r[12], "rate": r[13], "index": int(r[14]), "generation": int(r[15])}


def _row_pll(r):
    flags = int(r[0])
    return {"enabled": bool(flags & 1), "locked": bool(flags & 2), "freq_hz": r[1], "phase_err": r[2],
            "amplitude": r[3], "bandwidth": r[4], "channel": int(r[5]), "locked_s": r[7]}


class Lockin:
    def __init__(self):
        self.n = 0
        self.stream = self.reader = None
        self.name = ""
        self.snapshot = None

    def close(self):
        if self.stream is not None:
            self.stream.close()
        self.stream = self.reader = None
        self.name = ""
        self.n = 0

    def read_snapshot(self, results):
        """The latest snapshot as a dict, or None if there is no newer one."""
        if results is None or "lockin" not in results.slots:
            return None
        r = results.read("lockin", self.n)
        if r is None:
            return None
        self.n = r.number
        rows = np.asarray(r.values, dtype=np.float64).reshape(MAX_DEMODS + MAX_PLLS, COLUMNS)
        name = bytes(r.raw[160:224]).split(b"\0", 1)[0].decode("utf-8", errors="replace")
        snap = {"type": "lockin", "demods": [_row_demod(rows[j]) for j in range(MAX_DEMODS)],
                "plls": [_row_pll(rows[MAX_DEMODS + p]) for p in range(MAX_PLLS)], "stream": name,
                "rate": 1.0 / r.dx if r.dx > 0 else 0.0}
        if name and name != self.name:
            self.close_stream()
            try:
                self.stream = StreamMapping(name)
                self.reader = StreamReader(self.stream, self.stream.capacity)
                self.name = name
            except (FileNotFoundError, ValueError):
                self.stream = self.reader = None
        self.snapshot = snap
        return snap

    def close_stream(self):
        if self.stream is not None:
            self.stream.close()
        self.stream = self.reader = None
        self.name = ""

    def poll_stream(self):
        """New frames of the lock-in stream: (first lock-in index, rate, frames x 16 float32), or None."""
        if self.reader is None:
            return None
        res = self.reader.poll()
        if res.data is None or len(res.data) == 0:
            return None
        return res.first_index, self.stream.rate, res.data
