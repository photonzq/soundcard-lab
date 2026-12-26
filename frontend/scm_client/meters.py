"""The engine's meters (notes/framework/interfaces.md, Section 19): the result of slot "meters" (kind 6) decoded into
one dict per input channel, and the command codes that set them. From results layout version 3 a row holds 48
columns, the harmonic readings of Section 26.6 in columns 26 to 35; a row of 32 columns has none."""
import math

RES_METERS = 6
CMD_METERS_SET, CMD_METERS_RESET = 80, 81
CMD_METERS_PEAKS = 100  # iargs[0]: 0 the samples, 1 a parabola through them, 2 four points a frame and a parabola
COLUMNS = 32
NO_LEVEL = -999.0  # a level of no signal at all

# The columns of a channel's row (engine/src/meters.h, MeterColumn).
_SCALARS = {"rms": 1, "mean": 2, "ac_rms": 3, "peak": 4, "max": 5, "min": 6, "pkpk": 7, "crest": 8,
            "peak_hold": 21, "max_hold": 22, "min_hold": 23, "leq_seconds": 24, "interval_s": 25}
_LEVELS = {"zf": 9, "zs": 10, "af": 11, "as": 12, "cf": 13, "cs": 14, "zeq": 15, "aeq": 16, "ceq": 17,
           "zfmax": 18, "afmax": 19, "cfmax": 20}
# The harmonic readings (Section 26.6): flags (bit 0 a reading of this interval, bit 1 the readings are on), the
# tone's frequency, the fundamental's level (dB re a full-scale sine) and phase (degrees), THD (dB), harmonics 2 to 5
# (dBc) and the periods used (0 for Hann).
HARM_FLAGS, HARM_FREQ, HARM_LEVEL, HARM_PHASE, HARM_THD, HARM_H2, HARM_PERIODS = 26, 27, 28, 29, 30, 31, 35
# How the row's peaks were read (results layout version 15; framework_plan.md, Section 155.11).
PEAK_METHOD = 36
PEAK_METHODS = {0: "samples", 1: "parabola", 2: "oversample"}


def _level(v):
    v = float(v)
    return None if v <= NO_LEVEL + 1 or not math.isfinite(v) else v


def _harmonics(r):
    """A row's harmonic readings, or None for a row without them (results layout version 2). Without a reading of
    this interval (the tone off or changing, or the readings off) every value is None."""
    if len(r) <= HARM_PERIODS:
        return None
    flags = int(r[HARM_FLAGS])
    reading = bool(flags & 1)
    out = {"reading": reading, "on": bool(flags & 2), "freq_hz": None, "level_dbfs": None, "phase_deg": None,
           "thd_db": None, "thd_pct": None, "hd_dbc": [None] * 4, "periods": None}
    if not reading:
        return out
    thd = _level(r[HARM_THD])
    out.update(freq_hz=float(r[HARM_FREQ]), level_dbfs=_level(r[HARM_LEVEL]), phase_deg=float(r[HARM_PHASE]),
               thd_db=thd, thd_pct=None if thd is None else 100.0 * 10.0 ** (thd / 20.0),
               hd_dbc=[_level(r[HARM_H2 + k]) for k in range(4)], periods=int(r[HARM_PERIODS]))
    return out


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
        ch["over"] = bool(flags & 8)  # a true peak above full scale while no sample reached it
        ch["harmonics"] = _harmonics(r)
        rows.append(ch)
    first = result.values[0] if len(result.values) else []
    method = int(first[PEAK_METHOD]) if len(first) > PEAK_METHOD else 0
    return {"type": "meters", "first_index": int(hdr["first_index"]), "end_index": int(hdr["end_index"]),
            "sample_rate": float(hdr["sample_rate"]), "interval_s": float(hdr["dx"]), "channels": rows,
            "peaks": PEAK_METHODS.get(method, "samples")}
