"""Distortion against level (notes/framework/framework_plan.md, Section 28; notes/framework/interfaces.md, Section 21):
the gateway steps the test tone (tone 0) through a list of levels, waits for each to settle at the input, takes a
block of the raw input and measures it as the main page measures a spectrum (measure.spectrum), with the 7-term
Blackman-Harris window. This module holds the parts without input and output: the list of levels, the spectrum of a
block and the measurement of one point. The gateway's _level_sweep drives the tone and reads the frames."""
import math

import numpy as np

from . import measure

# The engine's 7-term Blackman-Harris window (engine/src/spectrum.cpp, Albrecht 2001), periodic like the engine's, and
# its main-lobe half width in bins (measure.LOBE_BY_CODE[4]).
BH7 = (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837, 0.00077658482522,
       0.00001388721735)
LOBE = 7
MAX_POINTS = 121


def levels(start_dbfs, stop_dbfs, step_db):
    """The generator's levels from start to stop (dBFS, peak), rising by step_db; the last may fall short of stop by
    less than a step. Raises ValueError for a step that is not positive, a start not below the stop, a level above
    0 dBFS or more than MAX_POINTS levels."""
    if not (math.isfinite(start_dbfs) and math.isfinite(stop_dbfs) and math.isfinite(step_db)):
        raise ValueError("levels and step must be numbers")
    if step_db <= 0:
        raise ValueError("the step must be above 0 dB")
    if start_dbfs >= stop_dbfs:
        raise ValueError("the start level must be below the stop level")
    if stop_dbfs > 0:
        raise ValueError("the stop level must be at most 0 dBFS")
    n = int(math.floor((stop_dbfs - start_dbfs) / step_db + 1e-9)) + 1
    if n > MAX_POINTS:
        raise ValueError(f"at most {MAX_POINTS} levels")
    return [start_dbfs + k * step_db for k in range(n)]


def window(n):
    i = np.arange(n)
    x = 2.0 * math.pi * i / n
    return sum(((-1) ** k) * a * np.cos(k * x) for k, a in enumerate(BH7))


def power_spectrum(x):
    """One-sided power spectrum of a block (FS^2 per bin, a sine of peak amplitude A centred on a bin reads A^2/2) and
    the window's equivalent noise bandwidth in bins, as measure.spectrum takes them."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    w = window(n)
    s = float(w.sum())
    spec = np.fft.rfft((x - x.mean()) * w)
    p = 2.0 * np.abs(spec) ** 2 / (s * s)
    p[0] *= 0.5
    if n % 2 == 0:
        p[-1] *= 0.5
    enbw = n * float(np.sum(w * w)) / (s * s)
    return p, enbw


def measure_point(x, fs, freq_hz, f_lo, f_hi, harmonics=9):
    """The measurements of one level's block x of the response input: measure.spectrum of its spectrum, or None when
    the band holds too few bins or the largest line in the band is not the tone (more than two main lobes away from
    freq_hz, as at a level below the noise or the hum)."""
    p, enbw = power_spectrum(x)
    m = measure.spectrum(p, fs, len(x), enbw, LOBE, f_lo, f_hi, harmonics)
    if m is None:
        return None
    if abs(m["f1_hz"] - freq_hz) > 2 * LOBE * fs / len(x):
        return None
    return m


def point_record(level_dbfs, m, clipped):
    """One point of the result: the generator's level, what the input measured (null where the tone was not found)
    and whether the input clipped."""
    rec = {"generator_dbfs": level_dbfs, "clipped": bool(clipped), "input_dbfs": None, "gain_db": None,
           "thdn_db": None, "thdn_pct": None, "thd_db": None, "thd_pct": None, "snr_db": None,
           "hd_dbc": [None, None, None, None]}
    if m is None:
        return rec
    rec.update(input_dbfs=m["level_dbfs"], thdn_db=m["thdn_db"], thdn_pct=m["thdn_pct"], thd_db=m["thd_db"],
               thd_pct=m["thd_pct"], snr_db=m["snr_db"])
    if m["level_dbfs"] is not None:
        rec["gain_db"] = m["level_dbfs"] - level_dbfs
    for h in m["harmonics"]:
        if 2 <= h["n"] <= 5:
            rec["hd_dbc"][h["n"] - 2] = h["dbc"]
    return rec
