"""Calibration in physical units (notes/framework/framework_plan.md, Section 29; interfaces.md, Section 22): the
conversions of the plan's Eqs. (75) to (80), the readers and writers of the calibration's CSV files (curves in REW's
calibration format), and the IIR equaliser that compensates a curve: peaking and shelving biquads of the Audio EQ
Cookbook whose settings scipy.optimize.least_squares chooses. No input or output here; the gateway's
calibrationweb.py uses it.

Conventions: a factor K is volts per full-scale unit (a sample s stands for K s volts); a level in dBFS is relative to
a full-scale sine, so a sine of peak a reads 20 log10(a); the SPL offset L_FS is the sound pressure level of a
full-scale sine on the channel. A curve lists a device's response, gain in dB against frequency, which the equaliser
removes."""
import csv
import io
import math
import re
import time

import numpy as np
from scipy import optimize, signal

DBU_REF = math.sqrt(0.6)  # V, 0 dBu
P_REF = 20e-6  # Pa, 0 dB SPL
FORMAT = "scm-calibration-1"
MAX_SECTIONS = 16  # the engine's input filter holds 16 sections (interfaces.md, Section 20.1)


# ---- conversions (plan, Eqs. 75 to 79) ------------------------------------------------------------------------------
def dbv_offset(k):
    """L_dBV = L_dBFS + this, for a factor K in V/FS (Eq. 76)."""
    return 20.0 * math.log10(k / math.sqrt(2.0))


def dbu_offset(k):
    """L_dBu = L_dBFS + this (Eq. 76)."""
    return dbv_offset(k) - 20.0 * math.log10(DBU_REF)


def k_output(v_dmm, a_fs):
    """K_out = sqrt(2) V_DMM / a (Eq. 77): the DMM's rms reading of a sine of peak a FS."""
    return math.sqrt(2.0) * v_dmm / a_fs


def k_input(v_dmm, x_rms_fs):
    """K_in = V_DMM / x_rms (Eq. 77)."""
    return v_dmm / x_rms_fs


def fs_spl_from_calibrator(l_cal_db, level_dbfs):
    """L_FS = L_cal - L_dBFS,cal (Eq. 79): the calibrator's level less the level the channel reads in it."""
    return l_cal_db - level_dbfs


def fs_spl_from_sensitivity(k, s_v_per_pa):
    """L_FS = 20 log10((K / sqrt 2) / (S p0)) (Eq. 79)."""
    return 20.0 * math.log10((k / math.sqrt(2.0)) / (s_v_per_pa * P_REF))


# ---- curves: REW's calibration format and CSV (plan, Table 54) ----------------------------------------------------
_NUM = re.compile(r"^\s*[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?")
_SENS = re.compile(r"sensitivity\s*[:=]?\s*([-+]?\d+(?:[.,]\d+)?)\s*dB", re.I)
_SENS_FACTOR = re.compile(r"sens\s*factor\s*[:=]?\s*([-+]?\d+(?:[.,]\d+)?)\s*dB", re.I)


def _fields(line):
    """The numbers of one line: semicolons separate fields and allow decimal commas; otherwise commas, tabs and
    spaces separate them."""
    if ";" in line:
        parts = [p.strip().replace(",", ".") for p in line.split(";")]
    else:
        parts = re.split(r"[,\t ]+", line.strip())
    out = []
    for p in parts:
        if not p:
            continue
        try:
            out.append(float(p))
        except ValueError:
            break
    return out


def read_curve(text):
    """A curve from text in REW's calibration format: frequency in Hz, gain in dB and an optional phase in degrees on
    each line that begins with a number, other lines ignored, frequencies rising, at least two points. A line
    "Sensitivity x dBFS" or "Sens Factor = x dB" is kept as the microphone's sensitivity. Returns {"points": [[f, db]
    or [f, db, deg]], "sensitivity_dbfs": x or None, "sens_factor_db": x or None}; raises ValueError."""
    points, sens, factor = [], None, None
    for line in text.splitlines():
        if not _NUM.match(line):
            m = _SENS_FACTOR.search(line)
            if m:
                factor = float(m.group(1).replace(",", "."))
            else:
                m = _SENS.search(line)
                if m:
                    sens = float(m.group(1).replace(",", "."))
            continue
        v = _fields(line)
        if len(v) < 2:
            continue
        points.append(v[:3])
    if len(points) < 2:
        raise ValueError("a curve needs at least two lines of frequency and gain")
    f = [p[0] for p in points]
    if any(b <= a for a, b in zip(f, f[1:])):
        raise ValueError("the frequencies must rise from line to line")
    if f[0] <= 0:
        raise ValueError("the frequencies must be above 0 Hz")
    return {"points": points, "sensitivity_dbfs": sens, "sens_factor_db": factor}


def write_curve(points, title):
    lines = [f"* {title}", "* frequency_hz gain_db" + (" phase_deg" if points and len(points[0]) > 2 else "")]
    for p in points:
        lines.append(" ".join(f"{v:.6g}" for v in p))
    return "\n".join(lines) + "\n"


FACTOR_COLUMNS = ("kind", "channel", "k_v_per_fs", "f_cal_hz", "reference", "date", "note")
SPL_COLUMNS = ("channel", "fs_spl_db", "l_cal_db", "f_cal_hz", "reference", "date", "note")


def _without_comments(text):
    """The text less its lines that begin with '#': the time lines written before a table's header (interfaces.md,
    Section 37) or a note."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def read_factors(text):
    """Rows of factors from CSV with a header (plan, Table 54): kind, channel and k_v_per_fs, or fs_sine_vrms, the rms
    voltage of a full-scale sine (K = sqrt 2 times it). Returns [{"kind", "channel", "k_v_per_fs", ...}]."""
    rows = []
    for r in csv.DictReader(io.StringIO(_without_comments(text))):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        if not r.get("kind") and not r.get("channel"):
            continue
        kind = r.get("kind", "input").lower()
        if kind not in ("input", "output"):
            raise ValueError(f"kind must be input or output, not {kind!r}")
        if r.get("k_v_per_fs"):
            k = float(r["k_v_per_fs"])
        elif r.get("fs_sine_vrms"):
            k = math.sqrt(2.0) * float(r["fs_sine_vrms"])
        else:
            raise ValueError("each row needs k_v_per_fs or fs_sine_vrms")
        if not k > 0:
            raise ValueError("a factor must be above 0")
        rows.append({"kind": kind, "channel": int(r["channel"]), "k_v_per_fs": k,
                     "f_cal_hz": float(r["f_cal_hz"]) if r.get("f_cal_hz") else None,
                     "reference": r.get("reference", ""), "date": r.get("date", ""), "note": r.get("note", "")})
    if not rows:
        raise ValueError("no rows of factors")
    return rows


def read_spl(text):
    rows = []
    for r in csv.DictReader(io.StringIO(_without_comments(text))):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        if not r.get("channel"):
            continue
        rows.append({"channel": int(r["channel"]), "fs_spl_db": float(r["fs_spl_db"]),
                     "l_cal_db": float(r["l_cal_db"]) if r.get("l_cal_db") else None,
                     "f_cal_hz": float(r["f_cal_hz"]) if r.get("f_cal_hz") else None,
                     "reference": r.get("reference", ""), "date": r.get("date", ""), "note": r.get("note", "")})
    if not rows:
        raise ValueError("no rows of sound-pressure offsets")
    return rows


def write_rows(columns, rows):
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=list(columns), extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in columns})
    return s.getvalue()


# ---- the target of the equaliser (plan, Eq. 80) --------------------------------------------------------------------
def curve_db_at(points, f):
    """The curve's gain in dB at f, linear in log f between its points and held at its end values outside them."""
    fp = np.log10([p[0] for p in points])
    gp = np.array([p[1] for p in points], dtype=float)
    return np.interp(np.log10(np.asarray(f, dtype=float)), fp, gp)


def target_db(points, f, f_cal, range_rule="taper", boost_limit_db=None, taper_octaves=1.0 / 3.0):
    """The equaliser's target -20 log10 |C_n(f)| (Eq. 80): the curve normalised to 0 dB at f_cal and inverted; beyond
    the curve's range either tapered to 0 dB over a third of an octave (raised cosine) or held at the edge value;
    the boost limited to boost_limit_db when that is set."""
    f = np.asarray(f, dtype=float)
    t = -(curve_db_at(points, f) - float(curve_db_at(points, [f_cal])[0]))
    lo, hi = points[0][0], points[-1][0]
    if range_rule == "taper":
        u = np.log2(f)
        below = np.clip((np.log2(lo) - u) / taper_octaves, 0.0, 1.0)
        above = np.clip((u - np.log2(hi)) / taper_octaves, 0.0, 1.0)
        w = 0.5 * (1 + np.cos(np.pi * np.maximum(below, above)))  # 1 inside, falling to 0 a third of an octave out
        t = t * w
    if boost_limit_db is not None:
        t = np.minimum(t, float(boost_limit_db))
    return t


# ---- biquads of the Audio EQ Cookbook --------------------------------------------------------------------------------
def biquad(kind, f0, gain_db, q, fs):
    """One section [b0, b1, b2, 1, a1, a2] of the Audio EQ Cookbook: kind "peak", "low_shelf" or "high_shelf"."""
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / fs
    c, s = math.cos(w0), math.sin(w0)
    alpha = s / (2.0 * q)
    if kind == "peak":
        b = [1 + alpha * a, -2 * c, 1 - alpha * a]
        d = [1 + alpha / a, -2 * c, 1 - alpha / a]
    elif kind == "low_shelf":
        r = 2.0 * math.sqrt(a) * alpha
        b = [a * ((a + 1) - (a - 1) * c + r), 2 * a * ((a - 1) - (a + 1) * c), a * ((a + 1) - (a - 1) * c - r)]
        d = [(a + 1) + (a - 1) * c + r, -2 * ((a - 1) + (a + 1) * c), (a + 1) + (a - 1) * c - r]
    elif kind == "high_shelf":
        r = 2.0 * math.sqrt(a) * alpha
        b = [a * ((a + 1) + (a - 1) * c + r), -2 * a * ((a - 1) + (a + 1) * c), a * ((a + 1) + (a - 1) * c - r)]
        d = [(a + 1) - (a - 1) * c + r, 2 * ((a - 1) - (a + 1) * c), (a + 1) - (a - 1) * c - r]
    else:
        raise ValueError(kind)
    return np.array([b[0] / d[0], b[1] / d[0], b[2] / d[0], 1.0, d[1] / d[0], d[2] / d[0]])


def response(sos, f, fs):
    """The complex response of sections [b0, b1, b2, 1, a1, a2] at the frequencies f."""
    f = np.atleast_1d(np.asarray(f, dtype=float))
    if len(sos) == 0:
        return np.ones(f.shape, dtype=complex)
    _, h = signal.sosfreqz(np.asarray(sos, dtype=float), worN=f, fs=fs)
    return h


def _coefficients(params, kinds, fs):
    """b0, b1, b2, a1, a2 of every section as arrays, from rows (log10 f0, gain dB, log10 Q)."""
    p = params.reshape(-1, 3)
    f0, g, q = 10.0 ** p[:, 0], p[:, 1], 10.0 ** p[:, 2]
    a = 10.0 ** (g / 40.0)
    w0 = 2.0 * np.pi * f0 / fs
    c, s = np.cos(w0), np.sin(w0)
    alpha = s / (2.0 * q)
    r = 2.0 * np.sqrt(a) * alpha
    kinds = np.asarray(kinds)
    pk, ls, hs = kinds == "peak", kinds == "low_shelf", kinds == "high_shelf"
    b0 = np.where(pk, 1 + alpha * a, np.where(ls, a * ((a + 1) - (a - 1) * c + r), a * ((a + 1) + (a - 1) * c + r)))
    b1 = np.where(pk, -2 * c, np.where(ls, 2 * a * ((a - 1) - (a + 1) * c), -2 * a * ((a - 1) + (a + 1) * c)))
    b2 = np.where(pk, 1 - alpha * a, np.where(ls, a * ((a + 1) - (a - 1) * c - r), a * ((a + 1) + (a - 1) * c - r)))
    d0 = np.where(pk, 1 + alpha / a, np.where(ls, (a + 1) + (a - 1) * c + r, (a + 1) - (a - 1) * c + r))
    d1 = np.where(pk, -2 * c, np.where(ls, -2 * ((a - 1) + (a + 1) * c), 2 * ((a - 1) - (a + 1) * c)))
    d2 = np.where(pk, 1 - alpha / a, np.where(ls, (a + 1) + (a - 1) * c - r, (a + 1) - (a - 1) * c - r))
    assert not np.any(~(pk | ls | hs))
    return b0 / d0, b1 / d0, b2 / d0, d1 / d0, d2 / d0


def design_equaliser(points, fs, f_cal=1000.0, range_rule="taper", boost_limit_db=None, tolerance_db=0.1,
                     max_sections=MAX_SECTIONS, grid_points=160):
    """The IIR equaliser for a curve at the sample rate fs (interfaces.md, Section 22.2): a low shelf and a high shelf,
    then peaking sections added one at a time at the largest error while it exceeds tolerance_db and sections remain,
    every setting chosen by least squares on a log-frequency grid from 10 Hz to 0.45 fs, the response normalised to
    0 dB at f_cal throughout; a boost limit, when set, holds in the realised response through a one-sided penalty.
    Each new section is fitted alone first, then all sections together with a short budget. Returns {"sos": (n, 6)
    array, "max_error_db" (within the curve's range), "f", "target_db", "realised_db", "kinds"}."""
    if max_sections < 2:
        raise ValueError("no sections left for the equaliser")
    f = np.geomspace(10.0, 0.45 * fs, grid_points)
    t = target_db(points, f, f_cal, range_rule, boost_limit_db)
    inside = (f >= points[0][0]) & (f <= points[-1][0])
    weight = np.where(inside, 1.0, 0.3)  # outside the curve's range the target is a rule, not data
    fa = np.append(f, f_cal)  # the last frequency normalises the response
    e1 = np.exp(-2j * np.pi * fa / fs)
    e2 = e1 * e1
    lo_f, hi_f = math.log10(10.0), math.log10(0.49 * fs)

    def realised_db(p, kinds):
        b0, b1, b2, a1, a2 = (x[:, None] for x in _coefficients(p, kinds, fs))
        h = np.prod((b0 + b1 * e1 + b2 * e2) / (1.0 + a1 * e1 + a2 * e2), axis=0)
        m = 20.0 * np.log10(np.maximum(np.abs(h), 1e-12))
        return m[:-1] - m[-1]

    def residual(p, kinds, fixed=None):
        q = p if fixed is None else np.concatenate([fixed, p])
        r = realised_db(q, kinds)
        out = weight * (r - t)
        if boost_limit_db is None:
            return out
        return np.concatenate([out, 10.0 * np.maximum(r - float(boost_limit_db), 0.0)])

    def bounds(n):
        return (np.tile([lo_f, -30.0, math.log10(0.2)], n), np.tile([hi_f, 30.0, math.log10(20.0)], n))

    def worst_error(p, kinds):
        err = realised_db(p, kinds) - t
        return err, float(np.max(np.abs(err[inside]))) if inside.any() else float(np.max(np.abs(err)))

    kinds = ["low_shelf", "high_shelf"]
    p = np.array([math.log10(max(points[0][0], 20.0)), float(np.clip(t[0], -29, 29)), math.log10(0.707),
                  math.log10(min(points[-1][0], 0.4 * fs)), float(np.clip(t[-1], -29, 29)), math.log10(0.707)])
    p = optimize.least_squares(residual, p, bounds=bounds(2), args=(kinds,), max_nfev=200).x
    err, worst = worst_error(p, kinds)
    while worst > tolerance_db and len(kinds) < max_sections:
        k = int(np.argmax(np.abs(err) * weight))
        new = np.clip([math.log10(f[k]), float(-err[k]), math.log10(2.0)], *bounds(1))
        kinds = kinds + ["peak"]
        new = optimize.least_squares(residual, new, bounds=bounds(1), args=(kinds, p), max_nfev=60).x
        p = optimize.least_squares(residual, np.concatenate([p, new]), bounds=bounds(len(kinds)), args=(kinds,),
                                   max_nfev=40).x
        err, worst = worst_error(p, kinds)
    b0, b1, b2, a1, a2 = _coefficients(p, kinds, fs)
    sos = np.column_stack([b0, b1, b2, np.ones_like(b0), a1, a2])
    g = abs(response(sos, [f_cal], fs)[0])
    sos[0, :3] /= g  # exactly 0 dB at f_cal, so the factors and offsets measured there hold
    realised = 20.0 * np.log10(np.abs(response(sos, f, fs)))
    err = realised - t
    worst = float(np.max(np.abs(err[inside]))) if inside.any() else float(np.max(np.abs(err)))
    return {"sos": sos, "max_error_db": worst, "f": f, "target_db": t, "realised_db": realised, "kinds": kinds}


def max_pole_radius(sos):
    r = 0.0
    for s in np.asarray(sos, dtype=float):
        r = max(r, float(np.max(np.abs(np.roots([1.0, s[4], s[5]])))))
    return r


# ---- the calibration file (interfaces.md, Section 22.3) -----------------------------------------------------------
def new_file(name="", f_cal_hz=1000.0):
    return {"format": FORMAT, "name": name, "note": "", "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "f_cal_hz": float(f_cal_hz), "devices": {}, "volume": {}, "instruments": "",
            "compensation": {"on": False, "tolerance_db": 0.1}, "outputs": [], "inputs": []}


def channel_entry(entries, channel, defaults):
    for e in entries:
        if e["channel"] == channel:
            return e
    e = {"channel": channel, **defaults}
    entries.append(e)
    entries.sort(key=lambda x: x["channel"])
    return e


OUTPUT_DEFAULTS = {"k_v_per_fs": None, "v_dmm": None, "a_fs": None, "date": None}
INPUT_DEFAULTS = {"k_v_per_fs": None, "v_dmm": None, "x_rms_fs": None, "fs_spl_db": None, "l_cal_db": None,
                  "s_v_per_pa": None, "date": None, "curve": None}


def check_file(d):
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise ValueError("not a calibration file of this program")
    for key in ("outputs", "inputs"):
        if not isinstance(d.get(key), list):
            raise ValueError(f"{key} must be a list")
    return d
