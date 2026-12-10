"""The general sweeper (notes/framework/interfaces.md, Section 26.3; framework_plan.md, Sections 33 and 35): the gateway
steps the test signal's level, its frequency, or both as a grid, waits the settling time the user set, takes a block
of the dwell's length from the raw or the filtered input, and measures it. The harmonics of each block come from the
engine's demodulator (code 97, results slot "harmonics"), coherently at the stimulus tone's frequency and against its
phase; THD+N, the noise and the SNR from the spectrum of the same block (measure.spectrum, with the 7-term
Blackman-Harris window and the main page's band); intermodulation, for two tones, from measure.intermod.

The first part holds what needs no input or output: the block's spectrum and measurement (moved here from the level
sweep that the frequency-response page had), the lists of levels, frequencies and steps, the twin tones, the parsing
of the harmonics slot, a point's record and the readings of an inner sweep. SweepService, the second part, runs a
sweep for the gateway: it sets the stimulus (tone 0, or a multitone on engine source 7), reads the frames, applies the
stop rules and puts the stimulus's settings back."""
import asyncio
import copy
import json
import math
import statistics
import struct
import time

import numpy as np

from . import layout as L
from . import measure
from .engine import StreamMapping
from .reader import copy_range

# ---- the block's spectrum ------------------------------------------------------------------------------------------

# The engine's 7-term Blackman-Harris window (engine/src/spectrum.cpp, Albrecht 2001), periodic like the engine's, and
# its main-lobe half width in bins (measure.LOBE_BY_CODE[4]).
BH7 = (0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837, 0.00077658482522,
       0.00001388721735)
LOBE = 7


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
    """The spectrum measurements of a block x of one input: measure.spectrum of its spectrum, or None when the band
    holds too few bins or the largest line in the band is not the tone (more than two main lobes away from freq_hz, as
    at a level below the noise or the hum)."""
    p, enbw = power_spectrum(x)
    m = measure.spectrum(p, fs, len(x), enbw, LOBE, f_lo, f_hi, harmonics)
    if m is None:
        return None
    if abs(m["f1_hz"] - freq_hz) > 2 * LOBE * fs / len(x):
        return None
    return m


# ---- the steps -----------------------------------------------------------------------------------------------------

MAX_STEPS = 2000
SETTLE_S = (0.01, 10.0)
DWELL_S = (0.02, 5.0)
LEVEL_RANGE_DBFS = (-140.0, 0.0)
MAX_HARMONICS = 10
WINDOWS = {"periods": 0, "hann": 1}
ORDERS = ("levels_inner", "freqs_inner")
# Twin tones (framework_plan.md, Table 66; interfaces.md, Section 26.3): the lower and the upper tone for the step's
# frequency f, and the ratio of the lower tone's amplitude to the upper's. In a sweep of frequency the upper tone of the
# modulation methods (SMPTE, DIN, AES17) is f and the lower stays at the method's frequency, so that the sidebands stay
# f +- f_low; the CCIF pair is f and f + 1 kHz. Each method's own pair is its default frequency (TWIN_DEFAULT_HZ).
TWIN = {"smpte": (lambda f: (60.0, f), 4.0), "din": (lambda f: (250.0, f), 4.0), "aes17": (lambda f: (41.0, f), 4.0),
        "ccif": (lambda f: (f, f + 1000.0), 1.0)}
TWIN_DEFAULT_HZ = {"smpte": 7000.0, "din": 8000.0, "aes17": 7993.0, "ccif": 19000.0}
STIMULI = ("tone",) + tuple(TWIN)
TWIN_SOURCE = 7  # engine source number 7 (the Generator page's eighth source slot) plays the twin tone
TWIN_PHASES = 2  # code 40 multitone sub-kind: zero phases, so that the two tones' peaks meet and the peak is a1 + a2
SNR_SMALL_SIGNAL_DB = 40.0  # steps whose SNR exceeds this give the small-signal gain (Section 26.3)
DR_LEVEL_DBFS = -60.0  # the dynamic range is read at a step within 1 dB of this level (plan, Eq. 104)


def level_list(start_dbfs, stop_dbfs, step_db):
    """The generator's levels from start to stop (dBFS, peak), rising by step_db; the last may fall short of the stop
    by less than a step; one level when start equals stop. Raises ValueError for levels that are not numbers, a start
    above the stop, a step that is not positive, a level above 0 dBFS or below -140 dBFS."""
    vals = (start_dbfs, stop_dbfs)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals):
        raise ValueError("the levels must be numbers")
    if start_dbfs > stop_dbfs:
        raise ValueError("the start level must not lie above the stop level")
    if stop_dbfs > LEVEL_RANGE_DBFS[1] or start_dbfs < LEVEL_RANGE_DBFS[0]:
        raise ValueError(f"the levels must lie from {LEVEL_RANGE_DBFS[0]:g} to {LEVEL_RANGE_DBFS[1]:g} dBFS")
    if start_dbfs == stop_dbfs:
        return [float(start_dbfs)]
    if not (isinstance(step_db, (int, float)) and math.isfinite(step_db) and step_db > 0):
        raise ValueError("the level step must be above 0 dB")
    n = int(math.floor((stop_dbfs - start_dbfs) / step_db + 1e-9)) + 1
    if n > MAX_STEPS:
        raise ValueError(f"at most {MAX_STEPS} levels")
    return [float(start_dbfs + k * step_db) for k in range(n)]


def freq_list(start_hz, stop_hz=None, per_decade=None):
    """The frequencies: start_hz alone, or from start_hz to stop_hz evenly spaced on a logarithmic axis, both ends
    included, with at least per_decade points per decade. Raises ValueError for a frequency that is not positive, a
    stop not above the start or fewer than 1 point per decade."""
    if not (isinstance(start_hz, (int, float)) and math.isfinite(start_hz) and start_hz > 0):
        raise ValueError("the start frequency must be above 0 Hz")
    if stop_hz is None or stop_hz == start_hz:
        return [float(start_hz)]
    if not (isinstance(stop_hz, (int, float)) and math.isfinite(stop_hz) and stop_hz > start_hz):
        raise ValueError("the stop frequency must lie above the start frequency")
    if not (isinstance(per_decade, (int, float)) and math.isfinite(per_decade) and per_decade >= 1):
        raise ValueError("at least 1 point per decade")
    decades = math.log10(stop_hz / start_hz)
    n = max(2, int(math.ceil(per_decade * decades - 1e-9)) + 1)
    if n > MAX_STEPS:
        raise ValueError(f"at most {MAX_STEPS} frequencies")
    return [float(start_hz * (stop_hz / start_hz) ** (k / (n - 1))) for k in range(n)]


def effective_order(levels, freqs, order):
    """The order the runner uses: one frequency gives a plain sweep of level, one level a plain sweep of frequency
    (Section 26.3); otherwise the order asked for."""
    if len(freqs) == 1:
        return "levels_inner"
    if len(levels) == 1:
        return "freqs_inner"
    return order


def step_list(levels, freqs, order):
    """The steps as (outer, level_dbfs, freq_hz): the levels inside the frequencies (one inner sweep of level per
    frequency) or the frequencies inside the levels. Raises ValueError beyond MAX_STEPS."""
    if len(levels) * len(freqs) > MAX_STEPS:
        raise ValueError(f"{len(levels)} levels by {len(freqs)} frequencies make {len(levels) * len(freqs)} steps; "
                         f"at most {MAX_STEPS}")
    if order == "levels_inner":
        return [(j, lv, f) for j, f in enumerate(freqs) for lv in levels]
    return [(j, lv, f) for j, lv in enumerate(levels) for f in freqs]


def twin_period(fs):
    """The multitone's period in frames: the smallest power of two of at least one second, so that its bins, the
    frequencies the two tones are locked to, lie at most 1 Hz apart."""
    return 1 << int(math.ceil(math.log2(max(float(fs), 16.0))))


def bin_lock(f, fs, period):
    """The frequency of the multitone bin nearest f: the engine rounds f period / fs to the nearest whole number
    (gen_add_multitone, engine/src/generator.cpp)."""
    return math.floor(f * period / fs + 0.5) * fs / period


def twin_tones(stimulus, f, level_dbfs, fs):
    """The two tones of a twin-tone step as [(frequency, peak amplitude)], lower first, locked to the multitone's bins,
    the step's level being the peak of the two together: a_low + a_high = 10^(L/20)."""
    pair, ratio = TWIN[stimulus]
    period = twin_period(fs)
    lo, hi = (bin_lock(x, fs, period) for x in pair(f))
    a = 10.0 ** (level_dbfs / 20.0)
    return [(lo, a * ratio / (ratio + 1.0)), (hi, a / (ratio + 1.0))]


# ---- the harmonics slot (interfaces.md, Section 26.2) --------------------------------------------------------------

HARM_COLUMNS = 25
HARM_INFO_OFFSET = 152  # HarmonicsResultInfo in the buffer header: the request's number first (64-bit)
INPUT_FILTERED_BIT = 1048576
WINDOW_UNIT = 65536


def harmonics_iarg(mask, window_name, filtered):
    """iargs[2] of code 97: the channel mask, the window and the input (raw or filtered)."""
    return int(mask) + WINDOW_UNIT * WINDOWS[window_name] + (INPUT_FILTERED_BIT if filtered else 0)


def harmonics_rows(result, request):
    """The rows of a harmonics result as one dict per input channel, or None when the result is not that of request
    number `request` (another client asked since). Each dict: valid, freq_hz, frames, periods, thd, amps and phases
    (lists of 10, harmonics 1 to 10; 0 above K or above 0.49 fs)."""
    if result is None or len(result.raw) < HARM_INFO_OFFSET + 8:
        return None
    if struct.unpack_from("<Q", result.raw, HARM_INFO_OFFSET)[0] != int(request):
        return None
    out = []
    for r in np.asarray(result.values, dtype=np.float64):
        r = np.concatenate([r, np.zeros(max(0, HARM_COLUMNS - len(r)))])
        out.append({"valid": r[0] == 1.0, "freq_hz": float(r[1]), "frames": int(r[2]), "periods": int(r[3]),
                    "thd": float(r[4]), "amps": [float(v) for v in r[5:25:2]], "phases": [float(v) for v in r[6:25:2]]})
    return out


# ---- points and readings -------------------------------------------------------------------------------------------

def _db20(x):
    return 20.0 * math.log10(x) if x is not None and x > 0 else None


def _wrap_deg(d):
    return (d + 180.0) % 360.0 - 180.0


def blank_point(index, outer, level_dbfs, freq_hz, k):
    """A step's record before it is measured: every measured value null."""
    return {"index": index, "outer": outer, "level_dbfs": level_dbfs, "freq_hz": freq_hz, "tones_hz": None,
            "input_dbfs": None, "gain_db": None, "phase_deg": None, "thdn_db": None, "thdn_pct": None, "thd_db": None,
            "thd_pct": None, "snr_db": None, "noise_dbfs": None, "hd_dbc": [None] * (k - 1), "imd_pct": None,
            "d2_pct": None, "d3_pct": None, "ref_dbfs": None, "clipped": False, "stopped_by": None, "frames": None,
            "break": False}


def fill_harmonics(rec, amps, phase_rad, k, fs, f):
    """The fundamental and harmonics 2 to K of a tone step from the corrected amplitudes a_1 .. a_K (FS peak) and the
    fundamental's phase: the received level, the gain, the phase and THD = sqrt(sum a_k^2, k >= 2) / a_1 over the
    harmonics below 0.49 fs."""
    a1 = amps[0]
    rec["input_dbfs"] = _db20(a1)
    if rec["input_dbfs"] is not None:
        rec["gain_db"] = rec["input_dbfs"] - rec["level_dbfs"]
    rec["phase_deg"] = None if phase_rad is None or a1 <= 0 else _wrap_deg(math.degrees(phase_rad))
    p = 0.0
    counted = False
    for n in range(2, k + 1):
        if n * f >= 0.49 * fs or a1 <= 0:
            continue
        a = amps[n - 1]
        rec["hd_dbc"][n - 2] = _db20(a / a1) if a > 0 else None
        p += a * a
        counted = True
    if counted and a1 > 0:
        thd = math.sqrt(p) / a1
        rec["thd_pct"] = 100.0 * thd
        rec["thd_db"] = _db20(thd)


def fill_spectrum(rec, m):
    """THD+N, the SNR and the noise of a tone step from measure.spectrum (None: the tone was not found)."""
    if m is None:
        return
    rec.update(thdn_db=m["thdn_db"], thdn_pct=m["thdn_pct"], snr_db=m["snr_db"], noise_dbfs=m["noise_dbfs"])


def fill_intermod(rec, im):
    """IMD, d2 and d3 of a twin-tone step from measure.intermod (None: the second tone was not found)."""
    if im is None:
        return
    rec.update(imd_pct=im.get("imd_pct"), d2_pct=im.get("d2_pct"), d3_pct=im.get("d3_pct"))


def _at(x0, y0, x1, y1, x):
    """The value at x of the line through (x0, y0) and (x1, y1)."""
    return y0 if x1 == x0 else y0 + (x - x0) * (y1 - y0) / (x1 - x0)


def _clear(p):
    """Whether a step's gain stands clear of the noise: its SNR exceeds 40 dB, or, for two tones, whose SNR is not
    measured, it has a gain; and its input did not clip."""
    if p["gain_db"] is None or p["clipped"]:
        return False
    return p["snr_db"] > SNR_SMALL_SIGNAL_DB if p["snr_db"] is not None else p["tones_hz"] is not None


def small_signal_gain(points):
    """The median gain of the steps whose gain stands clear of the noise (_clear); None without such a step."""
    g = [p["gain_db"] for p in points if _clear(p)]
    return statistics.median(g) if g else None


def readings(points, kind, thdn_target_pct, outer, outer_value):
    """The readings of one inner sweep (Section 26.3) from its points in the order measured. kind is "level" for an
    inner sweep of level, "frequency" for one of frequency; the readings that need the level to vary are null in the
    second. Levels in dBFS at the generator; interpolation is linear in dB between the two steps that bracket a
    value."""
    pts = [p for p in points if p["outer"] == outer]
    out = {"outer": outer, "kind": kind, "freq_hz": outer_value if kind == "level" else None,
           "level_dbfs": outer_value if kind == "frequency" else None, "steps": len(pts),
           "small_signal_gain_db": None, "compression_dbfs": None, "compression_input_dbfs": None,
           "thdn_target_pct": thdn_target_pct, "thdn_target_dbfs": None, "least_thdn_db": None,
           "least_thdn_pct": None, "least_thdn_dbfs": None, "least_thdn_hz": None, "dynamic_range_db": None,
           "largest_unclipped_dbfs": None, "clipped_dbfs": None, "stopped_by": None}
    for p in pts:
        if p["stopped_by"]:
            out["stopped_by"] = p["stopped_by"]
    clipped = [p for p in pts if p["clipped"]]
    unclipped = [p for p in pts if not p["clipped"]]
    if clipped:
        out["clipped_dbfs"] = clipped[0]["level_dbfs"]
    if unclipped:
        out["largest_unclipped_dbfs"] = max(p["level_dbfs"] for p in unclipped)
    with_thdn = [p for p in unclipped if p["thdn_db"] is not None]
    if with_thdn:
        best = min(with_thdn, key=lambda p: p["thdn_db"])
        out.update(least_thdn_db=best["thdn_db"], least_thdn_pct=best["thdn_pct"], least_thdn_dbfs=best["level_dbfs"],
                   least_thdn_hz=best["freq_hz"])
    out["small_signal_gain_db"] = small_signal_gain(unclipped)
    if kind != "level":
        return out
    ordered = sorted(unclipped, key=lambda p: p["level_dbfs"])
    # the 1 dB compression point: going up from the lowest step clear of the noise, the first step whose gain lies 1 dB
    # or more below the small-signal gain, and the step before it; the levels at -1 dB between them. Steps below that
    # lowest one are left out, as their gain scatters with the noise; steps above it count whatever their SNR, since
    # a device driven hard may spread its distortion into the noise's bins.
    g0 = out["small_signal_gain_db"]
    clear = [q["level_dbfs"] for q in ordered if _clear(q)]
    if g0 is not None and clear:
        prev = None
        for p in (q for q in ordered if q["gain_db"] is not None and q["level_dbfs"] >= clear[0]):
            d = p["gain_db"] - g0
            if d <= -1.0:
                if prev is not None:
                    dp = prev["gain_db"] - g0
                    out["compression_dbfs"] = _at(dp, prev["level_dbfs"], d, p["level_dbfs"], -1.0)
                    out["compression_input_dbfs"] = _at(dp, prev["input_dbfs"], d, p["input_dbfs"], -1.0)
                break
            prev = p
    # the level at the THD+N target: going up from the least THD+N, the first step at or above the target
    if with_thdn and thdn_target_pct and thdn_target_pct > 0:
        target = 20.0 * math.log10(thdn_target_pct / 100.0)
        rising = [p for p in ordered if p["thdn_db"] is not None and p["level_dbfs"] >= out["least_thdn_dbfs"]]
        for a, b in zip(rising, rising[1:]):
            if a["thdn_db"] < target <= b["thdn_db"]:
                out["thdn_target_dbfs"] = _at(a["thdn_db"], a["level_dbfs"], b["thdn_db"], b["level_dbfs"], target)
                break
    # the dynamic range of plan Eq. (104): -L - THD+N(L) at the step nearest -60 dBFS, within 1 dB of it
    near = [p for p in with_thdn if abs(p["level_dbfs"] - DR_LEVEL_DBFS) <= 1.0 + 1e-9]
    if near:
        p = min(near, key=lambda q: abs(q["level_dbfs"] - DR_LEVEL_DBFS))
        out["dynamic_range_db"] = -p["level_dbfs"] - p["thdn_db"]
    return out


def all_readings(points, plan):
    """The readings of every inner sweep that has points, in the order of the outer values."""
    kind = "level" if plan["order"] == "levels_inner" and len(plan["levels"]) > 1 else \
        "frequency" if plan["order"] == "freqs_inner" and len(plan["freqs"]) > 1 else "level"
    outer_values = plan["freqs"] if plan["order"] == "levels_inner" else plan["levels"]
    outers = sorted({p["outer"] for p in points})
    return [readings(points, kind, plan["thdn_target_pct"], j, outer_values[j]) for j in outers]


def _limit(stops, key):
    v = (stops or {}).get(key)
    if v is None:
        return None
    v = float(v)
    if not math.isfinite(v):
        raise ValueError(f"stop rule {key} is not a number")
    return v


def stimulus_rms(stimulus, level_dbfs, freq_hz, fs):
    """The rms of a step's stimulus in FS: a tone's peak over sqrt 2; two tones' sqrt((a1^2 + a2^2) / 2)."""
    a = 10.0 ** (level_dbfs / 20.0)
    if stimulus == "tone":
        return a / math.sqrt(2.0)
    return math.sqrt(sum(x * x for _, x in twin_tones(stimulus, freq_hz, level_dbfs, fs)) / 2.0)


def output_limit_refusal(plan, steps, k_out, fs):
    """The output limits (Section 26.3) checked before the sweep starts: None, or the reason the sweep is refused,
    naming the first step that would exceed a limit. The limits act at the generator's outputs: V rms = K_out x the
    stimulus's rms in FS, the largest K_out among the outputs played on, and the power into the load R of plan
    Eq. (105), P = V_rms^2 / R. k_out: {output: K in V/FS} for the outputs that have it."""
    stops = plan["stops"]
    max_v, max_w, load = _limit(stops, "max_vrms"), _limit(stops, "max_w"), _limit(stops, "load_ohm")
    if max_v is None and max_w is None:
        return None
    outs = [c for c in range(32) if plan["outputs"] >> c & 1]
    lacking = [c + 1 for c in outs if not k_out.get(c)]
    if lacking:
        return (f"The output limit needs the calibration of output{'s' if len(lacking) > 1 else ''} "
                f"{', '.join(map(str, lacking))} (the Calibration page).")
    if max_w is not None and not (load and load > 0):
        return "The power limit needs the load's resistance."
    k = max(k_out[c] for c in outs)
    for i, (_, level, f) in enumerate(steps):
        v = k * stimulus_rms(plan["stimulus"], level, f, fs)
        where = f"Step {i + 1} ({level:g} dBFS at {f:g} Hz)"
        if max_v is not None and v > max_v:
            return f"{where} would put {v:.4g} V rms on the output, above the limit of {max_v:g} V rms."
        if max_w is not None and v * v / load > max_w:
            return f"{where} would put {v * v / load:.4g} W into {load:g} ohm, above the limit of {max_w:g} W."
    return None


# ---- the runner ----------------------------------------------------------------------------------------------------

class SweepService:
    """The gateway's sweeper: the `sweep` messages of the Sweeps page, the run, and what the state message says of it.
    The gateway creates it as SweepService(gateway), calls handle() for each page message of type "sweep",
    page_opened() when a page starts to show the `sweep` view, stop() at Stop output or when the engine goes, and asks
    uses_tone0() and uses_source() before it changes a tone or a source the sweep plays."""

    def __init__(self, gw):
        self.gw = gw
        self.task = None
        self.cancel_reason = None  # why the sweep is to stop: "cancel" (the page), "stop" (Stop output), "engine"
        self.run = 0
        self.slot = None  # "tone0" or "source7" while a sweep plays there
        self.phase = "idle"
        self.done = self.total = 0
        self.status = None  # the newest sweep_status message (JSON), for a page that opens later
        self.result = None  # the newest sweep_result message (JSON) of a sweep that ended
        self.live = None  # the running sweep's result so far (a dict), for a page that opens during it

    # ---- what the gateway asks ----
    def running(self):
        return self.task is not None

    def uses_tone0(self):
        return self.task is not None and self.slot == "tone0"

    def uses_source(self, k):
        return self.task is not None and self.slot == f"source{k}"

    def stop(self, reason):
        if self.task is not None and self.cancel_reason is None:
            self.cancel_reason = reason

    def state(self):
        return {"running": self.task is not None, "run": self.run, "phase": self.phase, "done": self.done,
                "total": self.total, "slot": self.slot}

    async def page_opened(self, ws):
        gw = self.gw
        if self.task is not None and self.live is not None:
            await gw._broadcast(json.dumps(self._result_message(self.live), allow_nan=False), sockets=[ws])
        elif self.result is not None:
            await gw._broadcast(self.result, sockets=[ws])
        if self.status is not None:
            await gw._broadcast(self.status, sockets=[ws])

    async def handle(self, m):
        gw = self.gw
        ws = m.get("_socket")
        action = m.get("action")
        run = total = None
        warning = ""
        if action == "cancel":
            if self.task is not None and self.cancel_reason is None:
                self.cancel_reason = "cancel"
                ok, message = True, "Cancelling the sweep."
            else:
                ok, message = False, "No sweep is running."
        elif action == "start":
            try:
                ok, message, run, total, warning = self._start(m)
            except (TypeError, ValueError, KeyError) as e:
                ok, message = False, f"Invalid sweep settings: {e}."
        else:
            return
        await gw._broadcast(json.dumps({"type": "sweep_reply", "action": action, "ok": ok, "message": message,
                                        "run": run, "total": total, "warning": warning}),
                            sockets=[ws] if ws is not None else None)

    # ---- the settings ----
    def _plan(self, m):
        """The settings of a start message checked, as the runner uses them; raises ValueError with the reason."""
        gw = self.gw
        stream = gw.stream
        fs = float(stream.rate)
        lv = m.get("levels") or {}
        fq = m.get("freqs") or {}
        num = lambda d, k: None if d.get(k) is None else float(d[k])  # noqa: E731
        levels = level_list(num(lv, "start_dbfs"), num(lv, "stop_dbfs"), num(lv, "step_db"))
        freqs = freq_list(num(fq, "start_hz"), num(fq, "stop_hz"), num(fq, "per_decade"))
        stimulus = m.get("stimulus", "tone")
        if stimulus not in STIMULI:
            raise ValueError(f"unknown stimulus {stimulus!r}")
        order = m.get("order", "levels_inner")
        if order not in ORDERS:
            raise ValueError(f"unknown order {order!r}")
        order = effective_order(levels, freqs, order)
        steps = step_list(levels, freqs, order)
        outputs = int(m.get("outputs") or 0) & 0xFFFFFFFF
        if not outputs:
            raise ValueError("no output chosen")
        response = int(m.get("response", 0))
        reference = m.get("reference")
        reference = None if reference is None or int(reference) < 0 else int(reference)
        for name, ch in (("response", response), ("reference", reference)):
            if ch is not None and not 0 <= ch < stream.channels:
                raise ValueError(f"the {name} input {ch + 1} does not exist")
        if reference == response:
            raise ValueError("the reference input must differ from the response input")
        inp = m.get("input", "raw")
        if inp not in ("raw", "filtered"):
            raise ValueError(f"unknown input {inp!r}")
        settle = float(m.get("settle_ms", 300.0)) / 1000.0
        dwell = float(m.get("dwell_ms", 500.0)) / 1000.0
        if not (SETTLE_S[0] <= settle <= SETTLE_S[1]):
            raise ValueError("the settling time must be 10 ms to 10 s")
        if not (DWELL_S[0] <= dwell <= DWELL_S[1]):
            raise ValueError("the dwell must be 20 ms to 5 s")
        win = m.get("window", "periods")
        if win not in WINDOWS:
            raise ValueError(f"unknown window {win!r}")
        k = int(m.get("harmonics") or MAX_HARMONICS)
        if not 2 <= k <= MAX_HARMONICS:
            raise ValueError("the harmonics counted must be 2 to 10")
        stops = dict(m.get("stops") or {})
        for key in ("thdn_db", "compression_db", "max_vrms", "max_w", "load_ohm"):
            _limit(stops, key)
        if stops.get("compression_db") is not None and not float(stops["compression_db"]) > 0:
            raise ValueError("the compression limit must be above 0 dB")
        target = m.get("thdn_target_pct", 1.0)
        target = None if target is None else float(target)
        if target is not None and not target > 0:
            raise ValueError("the THD+N target must be above 0 %")
        mc = gw.meas_cfg
        f_lo, f_hi = float(mc["f_lo"]), min(float(mc["f_hi"]), fs / 2)
        # A tone must lie in the main page's band, where THD+N is measured; two tones, whose intermodulation is read
        # up to 0.49 fs (_measure), from the band's lower edge to there.
        top = f_hi if stimulus == "tone" else 0.49 * fs
        for f in freqs:
            tones = [f] if stimulus == "tone" else [t for t, _ in twin_tones(stimulus, f, 0.0, fs)]
            if not all(f_lo < t < top for t in tones):
                what = "The frequency" if stimulus == "tone" else f"The {stimulus.upper()} pair at {f:g} Hz"
                raise ValueError(f"{what} must lie from {f_lo:g} to {top:g} Hz")
            if dwell * min(tones) < 4.0:
                raise ValueError(f"the dwell must hold at least 4 periods of {min(tones):g} Hz")
        return {"levels": levels, "freqs": freqs, "order": order, "stimulus": stimulus, "outputs": outputs,
                "response": response, "reference": reference, "input": inp, "settle_s": settle, "dwell_s": dwell,
                "window": win, "harmonics": k, "stops": stops, "thdn_target_pct": target, "f_lo": f_lo, "f_hi": f_hi,
                "steps": steps, "sample_rate": fs, "spectrum_harmonics": int(mc["harmonics"]),
                "requested": {key: m.get(key) for key in (
                    "levels", "freqs", "order", "stimulus", "outputs", "response", "reference", "input", "settle_ms",
                    "dwell_ms", "window", "harmonics", "stops", "thdn_target_pct")}}

    def _start(self, m):
        gw = self.gw
        if gw.engine is None or gw.stream is None:
            return False, "No engine or no input stream.", None, None, ""
        if self.task is not None:
            return False, "A sweep is already running.", None, None, ""
        if gw.fra_phase in ("aligning", "measuring", "analyzing"):
            return False, "An FRA measurement is running.", None, None, ""
        if gw.results is None or "harmonics" not in gw.results.slots:
            return False, "This engine has no harmonic demodulator (code 97): update the engine.", None, None, ""
        plan = self._plan(m)
        fs = plan["sample_rate"]
        o, so = gw._output_slot() if gw.state is not None else (None, None)
        if so is not None and int(so["sample_rate"]) != int(fs):
            return False, (f"The output runs at {int(so['sample_rate'])} Hz and the input at {int(fs)} Hz: the "
                           f"sweep needs one rate."), None, None, ""
        if plan["input"] == "filtered" and "-flt-" not in getattr(gw.stream, "name", ""):
            return False, "This engine has no filtered input stream.", None, None, ""
        k_out = {c: gw.calibration.k("output", c) for c in range(32) if plan["outputs"] >> c & 1}
        refusal = output_limit_refusal(plan, plan["steps"], {c: v for c, v in k_out.items() if v}, fs)
        if refusal:
            return False, refusal, None, None, ""
        self.run += 1
        self.cancel_reason = None
        plan["run"] = self.run
        slot = "tone0" if plan["stimulus"] == "tone" else f"source{TWIN_SOURCE}"
        shared = gw._fra_shared(plan["outputs"])
        own = "tone 1" if slot == "tone0" else f"source {TWIN_SOURCE + 1}"
        shared = {c: [n for n in names if n != own] for c, names in shared.items()}
        shared = {c: names for c, names in shared.items() if names}
        warning = ("Other sources play on the stimulus outputs (" +
                   "; ".join(f"output {c}: {', '.join(n)}" for c, n in sorted(shared.items())) +
                   "). The measurement contains them.") if shared else ""
        self.slot = slot
        self.phase, self.done, self.total = "measuring", 0, len(plan["steps"])
        task = asyncio.ensure_future(self._run(plan))
        gw.tasks.add(task)
        task.add_done_callback(gw.tasks.discard)
        self.task = task
        gw.state_dirty = True
        n = len(plan["steps"])
        return True, f"Sweep of {n} step{'s' if n != 1 else ''} started.", self.run, n, warning

    # ---- the messages ----
    def _result_message(self, live):
        plan = live["plan"]
        settings = dict(plan["requested"])
        settings.update(order=plan["order"], levels_dbfs=plan["levels"], freqs_hz=plan["freqs"],
                        band_hz=[plan["f_lo"], plan["f_hi"]], settle_ms=1000 * plan["settle_s"],
                        dwell_ms=1000 * plan["dwell_s"], window=plan["window"], harmonics=plan["harmonics"],
                        input=plan["input"], stimulus=plan["stimulus"], outputs=plan["outputs"],
                        response=plan["response"], reference=plan["reference"], stops=plan["stops"],
                        thdn_target_pct=plan["thdn_target_pct"])
        return {"type": "sweep_result", "run": plan["run"], "settings": settings, "sample_rate": plan["sample_rate"],
                "phase": live["phase"], "message": live["message"], "total": len(plan["steps"]),
                "points": live["points"], "readings": all_readings(live["points"], plan)}

    async def _say(self, phase, message, point=None):
        self.phase = phase
        msg = {"type": "sweep_status", "run": self.run, "phase": phase, "done": self.done, "total": self.total,
               "message": message}
        if point is not None:
            msg["point"] = point
        text = json.dumps(msg, allow_nan=False)
        self.status = json.dumps({k: v for k, v in msg.items() if k != "point"}, allow_nan=False)
        await self.gw._broadcast(text, "sweep")

    # ---- the stimulus ----
    def _saved(self):
        gw = self.gw
        if self.slot == "tone0":
            return {k: gw.tone.get(k) for k in ("on", "freq_hz", "dbfs", "channels", "phase_deg")}
        s = gw.sources[TWIN_SOURCE]
        return {"source": copy.deepcopy(s), "playing": bool(gw.source_playing >> TWIN_SOURCE & 1)}

    async def _restore(self, saved):
        """Tone 0, or engine source 7, as it was before the sweep: played again with its own settings, or switched
        off."""
        gw = self.gw
        if self.slot == "tone0":
            if saved["on"]:
                return await gw._cmd(L.CMD_TONE_SET, target=0,
                                     args=(saved["freq_hz"], 10.0 ** (saved["dbfs"] / 20.0),
                                           math.radians(saved.get("phase_deg") or 0.0)), iargs=(saved["channels"],))
            return await gw._cmd(L.CMD_TONE_OFF, target=0)
        s = saved["source"]
        gw.sources[TWIN_SOURCE] = s
        if s["on"]:
            args, iargs, text = gw._source_command(s)
            r = await gw._cmd(L.CMD_SOURCE_SET, target=TWIN_SOURCE, args=args, iargs=iargs, text=text)
            if gw._ok(r) and s.get("burst_period", 0) > 0:
                await gw._cmd(L.CMD_SOURCE_BURST, target=TWIN_SOURCE, args=(s["burst_period"], s["burst_on"]))
            return r
        r = await gw._cmd(L.CMD_SOURCE_OFF, target=TWIN_SOURCE)
        if gw._ok(r):
            gw.source_playing &= ~(1 << TWIN_SOURCE)
        return r

    async def _set_stimulus(self, plan, level, f):
        """Code 20 for tone 0 at the step's frequency and peak level (phase 0 at output frame 0), or code 40 for the
        twin tone as a multitone of zero phases on engine source 7, locked to its bins."""
        gw = self.gw
        if plan["stimulus"] == "tone":
            return await gw._cmd(L.CMD_TONE_SET, target=0, args=(f, 10.0 ** (level / 20.0), 0.0),
                                 iargs=(plan["outputs"],))
        tones = twin_tones(plan["stimulus"], f, level, plan["sample_rate"])
        text = " ".join(f"{t:.10g} {a:.8g}" for t, a in tones)
        code = L.SOURCE_KINDS["multitone"] + 256 * TWIN_PHASES
        return await gw._cmd(L.CMD_SOURCE_SET, target=TWIN_SOURCE, args=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                             iargs=(code, plan["outputs"], twin_period(plan["sample_rate"]), len(tones)), text=text)

    # ---- one step's measurement ----
    def _rings(self, filtered):
        """The rings the sweep reads: (raw, filtered or None, a ring opened for this sweep and to be closed). The
        gateway follows the filtered stream when the engine has one, so the raw ring is opened here."""
        s = self.gw.stream
        name = getattr(s, "name", "")
        if "-flt-" in name:
            raw = StreamMapping(name.replace("-flt-", "-str-", 1))
            return raw, s, raw
        return s, None, None

    def _correction(self, plan, ch, f):
        """The complex factor that turns a level read on the ring into the device's (Sections 20.4 and 22.2): on the raw
        input the input's equaliser H_eq, so that the levels are those of the compensated input; on the filtered input
        1 / H of the high-pass and low-pass, so that the filter does not count as the device's."""
        gw = self.gw
        f = np.atleast_1d(np.asarray(f, dtype=float))
        if plan["input"] == "filtered":
            h = gw._filter_correction(ch, f)
            return 1.0 / np.where(np.abs(h) > 1e-12, h, 1.0)
        return gw.calibration.eq_response(ch, f)

    async def _demodulate(self, plan, f, first, n, k, ref_tone, window=None):
        """Code 97 on the step's block at f with K = k, in the window asked for or the sweep's, and the harmonics
        slot's rows for that request: (rows, None), or (None, the reason)."""
        gw = self.gw
        mask = 1 << plan["response"] | (1 << plan["reference"] if plan["reference"] is not None else 0)
        iargs = (first, n, harmonics_iarg(mask, window or plan["window"], plan["input"] == "filtered"), ref_tone)
        for _ in range(3):  # another client may ask between the command and the read: ask again
            r = await gw._cmd(L.CMD_HARMONICS_MEASURE, target=0, args=(f, float(k)), iargs=iargs)
            if not gw._ok(r):
                return None, gw._said(r)
            res = gw.results.read("harmonics", 0) if gw.results is not None and "harmonics" in gw.results.slots \
                else None
            rows = harmonics_rows(res, r["results"][0])
            if rows is not None:
                # the engine marks a result whose frames hold a gap, a new session or a filter change (RESF_BREAK)
                for row in rows:
                    row["break"] = bool(res.flag_set & L.RESF_BREAK)
                return rows, None
        return None, "the harmonics slot held another request's result"

    def _corrected(self, plan, ch, row, f):
        """A channel's harmonic amplitudes and the fundamental's phase, corrected as _correction says."""
        ks = np.arange(1, MAX_HARMONICS + 1)
        h = self._correction(plan, ch, np.minimum(ks * f, 0.4999 * plan["sample_rate"]))
        amps = [a * abs(complex(c)) for a, c in zip(row["amps"], h)]
        phase = row["phases"][0] + float(np.angle(h[0]))
        return amps, phase

    async def _measure(self, plan, rec, rings, first, end):
        """Fills a step's record from its block [first, end) of the input: the harmonics (code 97), the spectrum's
        THD+N and noise or the intermodulation, clipping on the raw samples. Returns None, or why it failed."""
        gw = self.gw
        fs = plan["sample_rate"]
        ch, ref = plan["response"], plan["reference"]
        raw, flt, _ = rings
        filtered = plan["input"] == "filtered"
        n = end - first
        f = rec["freq_hz"]
        k = plan["harmonics"]
        if plan["stimulus"] == "tone":
            rows, why = await self._demodulate(plan, f, first, n, k, 0)
            if rows is None:
                return f"the harmonics at {rec['level_dbfs']:g} dBFS, {f:g} Hz: {why}"
            amps, phase = self._corrected(plan, ch, rows[ch], f)
            fill_harmonics(rec, amps, phase, k, fs, f)
            rec["frames"] = rows[ch]["frames"]
            rec["break"] = rows[ch]["break"]
            if ref is not None:
                ra, _ = self._corrected(plan, ref, rows[ref], f)
                rec["ref_dbfs"] = _db20(ra[0])
        else:
            tones = twin_tones(plan["stimulus"], f, rec["level_dbfs"], fs)
            rec["tones_hz"] = [t for t, _ in tones]
            got, got_ref = [], []
            # Each tone is read alone (K = 1, no reference tone) with the Hann window whatever the sweep's: over whole
            # periods of one tone the other leaks into its reading by about a_other / (pi df T), 0.005 dB for the CCIF
            # pair in 0.5 s, where Hann's sidelobes, falling 18 dB per octave, leave nothing measurable.
            for t, _ in tones:
                rows, why = await self._demodulate(plan, t, first, n, 1, -1, "hann")
                if rows is None:
                    return f"the tone at {t:g} Hz at {rec['level_dbfs']:g} dBFS: {why}"
                got.append(self._corrected(plan, ch, rows[ch], t)[0][0])
                if ref is not None:
                    got_ref.append(self._corrected(plan, ref, rows[ref], t)[0][0])
                rec["frames"] = rows[ch]["frames"]
                rec["break"] = rec["break"] or rows[ch]["break"]
            # the received peak of the two tones together, as the step's level is the generator's peak of the two
            rec["input_dbfs"] = _db20(sum(got))
            if rec["input_dbfs"] is not None:
                rec["gain_db"] = rec["input_dbfs"] - rec["level_dbfs"]
            if ref is not None:
                rec["ref_dbfs"] = _db20(sum(got_ref))
        # The block: on the raw input through the input's equaliser, from a pre-roll taken out of the settling time
        # (Section 22.2); on the filtered input as the engine filtered it. Clipping is judged on the raw samples.
        settle_n = int(round(plan["settle_s"] * fs))
        pre = min(settle_n, int(0.2 * fs)) if not filtered and gw.calibration.eq_sos(ch) is not None else 0
        x = copy_range(flt if filtered else raw, first - pre, end)
        xr = x if not filtered else copy_range(raw, first, end)
        if x is None or xr is None:
            return f"the input frames at {rec['level_dbfs']:g} dBFS, {f:g} Hz were not available (late or overwritten)"
        rec["clipped"] = bool(np.max(np.abs(xr[(pre if not filtered else 0):, ch])) >= 0.999)
        y = gw.calibration.compensate(ch, x[:, ch], pre) if not filtered else np.asarray(x[:, ch], dtype=np.float64)
        if plan["stimulus"] == "tone":
            m = await asyncio.to_thread(measure_point, y, fs, f, plan["f_lo"], plan["f_hi"],
                                        plan["spectrum_harmonics"])
            fill_spectrum(rec, m)
        else:
            # intermodulation over the whole band the products can reach, so that the CCIF product at 2 f2 - f1
            # (21 kHz for 19 and 20 kHz) counts even beyond the main page's upper edge
            p, enbw = await asyncio.to_thread(power_spectrum, y)
            fill_intermod(rec, measure.intermod(p, fs, len(y), enbw, LOBE, plan["f_lo"], 0.49 * fs))
        return None

    def _stop_rule(self, plan, rec, earlier, level_kind):
        """The stop rule this step meets, or None: clipping, the THD+N limit, the compression limit (in an inner sweep
        of level, against the median gain of the earlier steps whose SNR exceeds 40 dB, at least three of them)."""
        if rec["clipped"]:
            return "clip"
        stops = plan["stops"]
        lim = _limit(stops, "thdn_db")
        if lim is not None and rec["thdn_db"] is not None and rec["thdn_db"] > lim:
            return "thdn"
        lim = _limit(stops, "compression_db")
        if lim is not None and level_kind and rec["gain_db"] is not None:
            base = [p for p in earlier if _clear(p)]
            if len(base) >= 3 and rec["gain_db"] - statistics.median(p["gain_db"] for p in base) < -lim:
                return "compression"
        return None

    async def _run(self, plan):
        """Each step in turn: the stimulus set, the settling time waited from the moment the command returned, the
        dwell's block measured. A stop rule ends the current inner sweep; Cancel, Stop output or the engine's going
        end the sweep. The stimulus's own settings come back at the end, except after Stop output."""
        gw = self.gw
        fs = plan["sample_rate"]
        steps = plan["steps"]
        settle_n, dwell_n = int(round(plan["settle_s"] * fs)), int(round(plan["dwell_s"] * fs))
        level_kind = plan["order"] == "levels_inner" and len(plan["levels"]) > 1
        saved = self._saved()
        live = {"plan": plan, "points": [], "phase": "measuring", "message": ""}
        self.live = live
        points = live["points"]
        rings = (None, None, None)
        phase, message = "failed", ""
        stopped = {}  # outer -> the rule that ended that inner sweep
        if self.slot == "tone0":
            gw.tone["message"] = "in use by the sweep on the Sweeps page"
        else:
            gw.sources[TWIN_SOURCE]["message"] = "in use by the sweep on the Sweeps page"
        gw.state_dirty = True
        try:
            rings = self._rings(plan["input"] == "filtered")
            stream = rings[1] if plan["input"] == "filtered" else rings[0]
            await self._say("measuring", "Sweep started.")
            for i, (outer, level, f) in enumerate(steps):
                if self.cancel_reason is not None:
                    break
                self.done = i
                if outer in stopped:
                    continue
                r = await self._set_stimulus(plan, level, f)
                if not gw._ok(r):
                    message = f"The stimulus was refused at {level:g} dBFS, {f:g} Hz: {gw._said(r)}."
                    break
                if gw.stream is None or (gw.stream is not stream and gw.stream is not rings[1]):
                    message = "The input stream changed during the sweep."
                    break
                first = stream.write_count() + settle_n
                end = first + dwell_n
                deadline = time.monotonic() + 3.0 * (settle_n + dwell_n) / fs + 2.0
                while stream.write_count() < end and self.cancel_reason is None and time.monotonic() < deadline:
                    await asyncio.sleep(0.02)
                if self.cancel_reason is not None:
                    break
                rec = blank_point(i, outer, level, f, plan["harmonics"])
                why = await self._measure(plan, rec, rings, first, end)
                if why is not None:
                    message = f"The sweep failed: {why}."
                    break
                rule = self._stop_rule(plan, rec, [p for p in points if p["outer"] == outer], level_kind)
                if rule is not None:
                    rec["stopped_by"] = rule
                    stopped[outer] = rule
                points.append(rec)
                self.done = i + 1
                await self._say("measuring", f"Measured {len(points)} steps.", rec)
            else:
                self.done = len(steps)
                phase = "complete"
                ended = [p for p in points if p["stopped_by"]]
                if not ended:
                    message = "Sweep complete."
                elif len({p["outer"] for p in points}) == 1:
                    p = ended[0]
                    message = (f"Sweep complete: stopped by {_rule_words(p['stopped_by'])} at {p['level_dbfs']:g} "
                               f"dBFS, {p['freq_hz']:g} Hz.")
                else:
                    message = f"Sweep complete: {len(ended)} of the inner sweeps ended by a stop rule."
            if self.cancel_reason == "cancel":
                phase, message = "cancelled", "Sweep cancelled."
            elif self.cancel_reason == "stop":
                phase, message = "cancelled", "Stopped by Stop output."
            elif self.cancel_reason == "engine":
                phase, message = "failed", "The engine went away."
        except Exception as e:  # noqa: BLE001 - the page is told, and the stimulus is put back below
            phase, message = "failed", f"The sweep failed: {e}"
        finally:
            try:
                if self.cancel_reason not in ("stop", "engine") and gw.engine is not None:
                    r = await self._restore(saved)
                    if not gw._ok(r):
                        message += f" The stimulus's settings could not be put back: {gw._said(r)}."
                elif self.slot != "tone0":
                    gw.sources[TWIN_SOURCE] = saved["source"]  # the settings stay, as Stop output left the output
                    gw.sources[TWIN_SOURCE].update(on=False, applied_db=None)
            finally:
                own = rings[2]
                if own is not None:
                    try:
                        own.close()
                    except Exception:  # noqa: BLE001 - a mapping that went with the engine
                        pass
                if self.slot == "tone0":
                    gw.tone["message"] = ""
                else:
                    gw.sources[TWIN_SOURCE]["message"] = ""
                live.update(phase=phase, message=message)
                self.result = json.dumps(self._result_message(live), allow_nan=False)
                self.task = None
                self.slot = None
                self.live = None
                gw.state_dirty = True
                await gw._broadcast(self.result, "sweep")
                await self._say(phase, message)


def _rule_words(rule):
    return {"clip": "the input clipping", "thdn": "the THD+N limit", "compression": "the compression limit"}.get(
        rule, rule)
