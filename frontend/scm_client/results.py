"""The engine's results mapping (notes/framework/interfaces.md, Section 10): the latest oscilloscope trace and spectrum
that the engine's live processor publishes, read without the engine ever waiting for the reader."""
import numpy as np

from . import atomics
from . import layout as L
from .shm import Mapping


def _text(b):
    return bytes(b).split(b"\0", 1)[0].decode("utf-8", errors="replace")


class Result:
    """One published result: its 256-byte header (fields of layout.RESULT_BUFFER) and its values, channels x points."""

    def __init__(self, header, values, raw=b""):
        self.h = header
        self.values = values
        self.raw = raw  # the 256 header bytes (a lock-in result keeps its stream's name at 160)

    def __getattr__(self, name):
        if name in ("h", "values", "raw"):
            raise AttributeError(name)
        return self.h[name].item()

    @property
    def flag_set(self):
        return int(self.h["flags"])

    def span(self):
        """The values of the span alone, channels x frames. A scope result flagged RESF_MARGIN (layout version 15; plan
        Section 155.11) also holds (points - trace_frames) / 2 frames before and after its span, for the page's
        band-limited curve near the span's ends; they are left out here. Any other result is returned whole."""
        if self.flag_set & L.RESF_MARGIN and self.points > self.trace_frames:
            m = (self.points - self.trace_frames) // 2
            return self.values[:, m:m + self.trace_frames]
        return self.values


class ResultsMapping:
    def __init__(self, name):
        self.name = name
        self.map = Mapping(name)
        hdr = self.map.view(L.RESULTS_HEADER, 0)[0]
        if bytes(hdr["magic"]) != L.MAGIC_RESULTS:
            self.map.close()
            raise ValueError(f"{name}: not a complete results mapping")
        if int(hdr["layout_version"]) != L.RESULTS_VERSION:
            self.map.close()
            raise ValueError(f"{name}: results layout {int(hdr['layout_version'])}, expected {L.RESULTS_VERSION}")
        self.slots = {}
        for i in range(int(hdr["slot_count"])):
            info = hdr["slots"][i]
            self.slots[_text(info["name"])] = {
                "index": i, "kind": int(info["kind"]), "offset": int(info["offset"]),
                "buffer_bytes": int(info["buffer_bytes"]), "max_channels": int(info["max_channels"]),
                "max_points": int(info["max_points"])}

    def published(self, slot):
        s = self.slots[slot]
        return atomics.load_u64(self.map.address(s["offset"] + L.SLOT_PUBLISHED))

    def read(self, slot, newer_than=0, tries=8):
        """The latest result of a slot, or None if there is none, it is not newer than result number `newer_than`, or
        the copy was overtaken `tries` times (the reading protocol of Section 10)."""
        s = self.slots[slot]
        pub = self.map.address(s["offset"] + L.SLOT_PUBLISHED)
        cap = s["max_channels"] * s["max_points"]
        for _ in range(tries):
            p = atomics.load_u64(pub)
            if p == 0 or p <= newer_than:
                return None
            off = s["offset"] + 64 + ((p - 1) % 2) * s["buffer_bytes"]
            seq = self.map.address(off + L.RESULT_SEQ)
            s1 = atomics.load_u64(seq)
            raw = bytes(self.map.copy(off, L.RESULT_BUFFER_HEADER_BYTES))
            hdr = np.frombuffer(raw, dtype=L.RESULT_BUFFER)[0].copy()
            ch, pts = int(hdr["channels"]), int(hdr["points"])
            # A lock-in result (kind 4), a filter result (kind 7), a harmonics result (kind 9) and the recording
            # trigger (kind 12) hold 64-bit values; max_points counts 32-bit units (Sections 16.3, 20.3, 26.2 and 15.6). A persistence picture (kind 8) and the
            # X-Y picture (kind 11) hold bytes, four per 32-bit unit (Sections 24 and 33.5): their values come as
            # channels x (4 points) bytes.
            kind = int(hdr["kind"])
            wide = kind in (4, 7, 9, 12)
            n = min(ch * pts, cap // 2 if wide else cap)
            if kind in (L.RES_PERSIST, L.RES_XY_PERSIST):
                vals = np.frombuffer(self.map.copy(off + L.RESULT_BUFFER_HEADER_BYTES, 4 * n), dtype=np.uint8)
            else:
                vals = np.frombuffer(self.map.copy(off + L.RESULT_BUFFER_HEADER_BYTES, (8 if wide else 4) * n),
                                     dtype="<f8" if wide else "<f4")
            atomics.fence()
            s2 = atomics.load_u64(seq)
            if s1 == s2 and s1 % 2 == 0 and s1 != 0 and n == ch * pts:
                return Result(hdr, vals.reshape(ch, -1), raw)
        return None

    def close(self):
        self.map.close()
