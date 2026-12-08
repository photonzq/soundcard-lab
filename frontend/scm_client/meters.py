"""The engine's meters (notes/framework/interfaces.md, Section 19): the result of slot "meters" (kind 6) decoded into
one dict per input channel, and the command codes that set them."""
import math

RES_METERS = 6
CMD_METERS_SET, CMD_METERS_RESET = 80, 81
COLUMNS = 32
NO_LEVEL = -999.0  # a level of no signal at all

# The columns of a channel's row (engine/src/meters.h, MeterColumn).
_SCALARS = {"rms": 1, "mean": 2, "ac_rms": 3, "peak": 4, "max": 5, "min": 6, "pkpk": 7, "crest": 8,
            "peak_hold": 21, "max_hold": 22, "min_hold": 23, "leq_seconds": 24, "interval_s": 25}
_LEVELS = {"zf": 9, "zs": 10, "af": 11, "as": 12, "cf": 13, "cs": 14, "zeq": 15, "aeq": 16, "ceq": 17,
           "zfmax": 18, "afmax": 19, "cfmax": 20}


def _level(v):
    v = float(v)
    return None if v <= NO_LEVEL + 1 or not math.isfinite(v) else v


def decode(result):
    """The message {type: "meters", ...} for the pages from a Result of the meters slot."""
    hdr = result.h
    rows = []
    for r in result.values:
        flags = int(r[0])
        ch = {k: float(r[i]) for k, i in _SCALARS.items()}
        ch["levels"] = {k: _level(r[i]) for k, i in _LEVELS.items()}
        ch["valid"] = bool(flags & 1)
        ch["break"] = bool(flags & 2)
        ch["clipped"] = bool(flags & 4)
        rows.append(ch)
    return {"type": "meters", "first_index": int(hdr["first_index"]), "end_index": int(hdr["end_index"]),
            "sample_rate": float(hdr["sample_rate"]), "interval_s": float(hdr["dx"]), "channels": rows}
