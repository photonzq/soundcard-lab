"""The impedance analyser's formulas (notes/framework/impedance_plan.md): plain functions that the gateway and the checks
call without the engine.

The fixture is a reference resistor R in series with the device, driven from an output, with input 1 reading the voltage
U1 at the driven end and input 2 the voltage U2 across whichever part goes to ground. The measured ratio is
H_m = U2 / U1 (the stepped sine's H1 with input 1 as the reference, or the ratio of two lock-in demodulators).

- Eqs. (1) and (2): the raw impedance of the series mode (device to ground) and of the shunt mode (R to ground).
- Eq. (6): the thru, H = H_m / H_thru.
- Eqs. (7) to (12): the parameters each calibration step solves for, in the coordinate w = 1/H - 1 (series) or
  v = 1/H - 1 (shunt), and the device's impedance from them.
- Table 3: what stands in for a skipped step's parameter.
- Eqs. (28) and (29): the corrected impedance in the forms the page shows, each parameter appearing once.
- Eq. (30): the impedance of R and of the load standard, a resistance alone, with a parallel capacitance or with a
  series inductance.
- Eq. (27): the representations (series and parallel R, C, L, G, B, Q and D).
- Section 7: the flags of each point, Section 5.6 the swap check, Section 5.7 the checks of each step's parameter.
- The ZMA and CSV writers.

Arrays are numpy arrays over frequency; complex where the quantity is complex."""
import math

import numpy as np

MODES = ("series", "shunt")
STEPS = ("thru", "open", "short", "load")

# The stated input resistance of each input type of the interface the plan was written for (impedance_plan.md,
# Section 5.2): mic 3 kOhm, line 60 kOhm, instrument 1 MOhm. Used only where the open (series mode) or the load (shunt
# mode) is skipped (Table 3) and for the checks of Section 5.7.
INPUT_TYPES = {"mic": 3e3, "line": 60e3, "instrument": 1e6}

# The flags of Section 7, one bit each, as exported.
FLAG_RATIO = 1 << 0          # |Z|/R outside the window
FLAG_NO_SIGNAL = 1 << 1      # the engine returned no value at this step (insufficient signal)
FLAG_COHERENCE = 1 << 2      # gamma^2 below the limit
FLAG_SUPPRESSION = 1 << 3    # the secondary value is unreliable: Q or D large
FLAG_COMPENSATION = 1 << 4   # the corrected Z far from the raw Z_m
FLAG_NEAR_STANDARD = 1 << 5  # |Z| comparable to what the short or the open measured: the correction dominates
FLAG_LOADING = 1 << 6        # series mode: |Z| not small against input 2's impedance
FLAG_BAND_EDGE = 1 << 7      # near the low or the high end of the interface's band
FLAG_CALIBRATION = 1 << 8    # outside a used step's frequency range
FLAG_NEGATIVE = 1 << 9       # a negative resistance: Q and D not representable
FLAG_NAMES = {FLAG_RATIO: "ratio", FLAG_NO_SIGNAL: "no signal", FLAG_COHERENCE: "coherence",
              FLAG_SUPPRESSION: "suppression", FLAG_COMPENSATION: "strong compensation",
              FLAG_NEAR_STANDARD: "near a standard", FLAG_LOADING: "input loading", FLAG_BAND_EDGE: "band edge",
              FLAG_CALIBRATION: "outside the calibration", FLAG_NEGATIVE: "negative resistance"}

# Where each flag sits: software settings (impedance_plan.md, Section 10, item 3). The ratio window and the coherence
# limit are the owner's choice (LIMP's 0.01 to 100, and 0.9). The others are starting settings that the owner has not
# decided yet; each line says what a smaller or larger value does.
LIMITS = {
    "ratio_low": 0.01,           # decided: |Z|/R below it is flagged
    "ratio_high": 100.0,         # decided: |Z|/R above it is flagged
    "coherence": 0.9,            # decided: gamma^2 below it is flagged
    "suppression": 10.0,         # not decided: Q or D above it flags the secondary value (smaller flags more points)
    "compensation": 0.5,         # not decided: |Z - Z_m| / |Z| above it is flagged (smaller flags more points)
    "near_standard": 10.0,       # not decided: |Z| below this times the short's |Z_L|, or (shunt mode) above the open's
                                 # 1/|Y_p| divided by it, is flagged; in the series mode the loading flag covers the open
    "loading": 0.1,              # not decided: series mode, |Z| |Y_sh| above it is flagged
    "band_low_hz": 20.0,         # not decided: frequencies below it are flagged (the inputs' high-pass corner)
    "band_high_fraction": 0.4,   # not decided: frequencies above this fraction of the sample rate are flagged
}

# The checks of Section 5.7 on each step's parameter: what is expected, as starting settings (not decided). A step
# outside is kept and used, with the reason shown; whether it should be refused instead is the owner's choice.
CHECKS = {
    "thru_db": 2.0,              # |20 log10 |H_thru|| within this (REW's 2 dB)
    "y_sh_factor": 3.0,          # series: 1/Re(Y_sh) within this factor of input 2's stated resistance
    "z_l_ohm": 1.0,              # |Z_L| below this
    "r_series": 0.05,            # series: |R'/R - 1| below this
    "r_shunt": 0.3,              # shunt: |R'/(R || R_in2) - 1| below this
}


# ---- Eqs. (1), (2), (6) and (30) ------------------------------------------------------------------------------------

def raw_z(h, r, mode):
    """Eq. (1) (series: Z = R H/(1 - H)) or Eq. (2) (shunt: Z = R (1 - H)/H); h complex, r an impedance."""
    h = np.asarray(h, dtype=complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        return r * h / (1 - h) if mode == "series" else r * (1 - h) / h


def element_z(spec, f):
    """Eq. (30): the impedance of a resistance alone, with a capacitance in parallel or with an inductance in series.
    spec: {"ohm": R, "extra": "none" | "c" | "l", "c_pf": C in pF, "l_nh": L in nH}; f in Hz (array)."""
    f = np.asarray(f, dtype=float)
    r = float(spec.get("ohm", 0.0))
    extra = spec.get("extra", "none")
    w = 2 * np.pi * f
    if extra == "c":
        return r / (1 + 1j * w * r * float(spec.get("c_pf", 0.0)) * 1e-12)
    if extra == "l":
        return r + 1j * w * float(spec.get("l_nh", 0.0)) * 1e-9
    return np.full(f.shape, r, dtype=complex)


def parallel(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return a * b / (a + b)


def coordinate(h_m, h_thru):
    """w (series) or v (shunt) = 1/H - 1 with H = H_m / H_thru (Eqs. 6, 7 and 10)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.asarray(h_thru, dtype=complex) / np.asarray(h_m, dtype=complex) - 1


# ---- the parameters of each mode, with the stand-ins of Table 3 ------------------------------------------------------

def series_parameters(w, z_std, z_r, y_in2):
    """The series mode's parameters R', Y_sh and Z_L (Eq. 8) from the coordinates of the steps measured.

    w: {"open": w_o, "short": w_s, "load": w_l}, each an array or None when the step was skipped; z_std the load
    standard's impedance (Eq. 30); z_r the reference resistor as entered (Eq. 30), used for R' when the load is skipped;
    y_in2 = 1/R_in2 of input 2's type, the stand-in for Y_sh when the open is skipped. Model (Eq. 7):
    w = R' (Y_sh + 1/(Z + Z_L)). With the load and the short measured and the open skipped, R' solves a quadratic, and
    the root nearer the entered R is taken."""
    w_o, w_s, w_l = w.get("open"), w.get("short"), w.get("load")
    shape = np.shape(next(v for v in (w_o, w_s, w_l, z_r) if v is not None))
    y_in2 = np.broadcast_to(np.asarray(y_in2, dtype=complex), shape)
    with np.errstate(divide="ignore", invalid="ignore"):
        if w_l is None:                                    # R' as entered
            rp = np.broadcast_to(np.asarray(z_r, dtype=complex), shape)
            y_sh = w_o / rp if w_o is not None else y_in2
            z_l = 1 / (w_s / rp - y_sh) if w_s is not None else np.zeros(shape, complex)
        elif w_o is not None and w_s is not None:          # Eq. (8)
            rp = z_std * (w_l - w_o) * (w_s - w_o) / (w_s - w_l)
            y_sh = w_o / rp
            z_l = rp / (w_s - w_o)
        elif w_o is not None:                              # short skipped: Z_L = 0
            z_l = np.zeros(shape, complex)
            rp = z_std * (w_l - w_o)
            y_sh = w_o / rp
        elif w_s is not None:                              # open skipped: Y_sh = 1/R_in2; a = 1/R' from a quadratic
            y = y_in2
            # a (w_s - w_l) = Z_std (a w_s - Y)(a w_l - Y)
            qa = z_std * w_s * w_l
            qb = -(z_std * y * (w_s + w_l) + (w_s - w_l))
            qc = z_std * y * y
            disc = np.sqrt(qb * qb - 4 * qa * qc)
            a1 = (-qb + disc) / (2 * qa)
            a2 = (-qb - disc) / (2 * qa)
            target = 1 / np.broadcast_to(np.asarray(z_r if z_r is not None else 1.0, dtype=complex), shape)
            a = np.where(np.abs(a1 - target) <= np.abs(a2 - target), a1, a2)
            rp = 1 / a
            y_sh = y
            z_l = 1 / (w_s / rp - y_sh)
        else:                                              # open and short skipped
            z_l = np.zeros(shape, complex)
            y_sh = y_in2
            rp = w_l / (y_sh + 1 / z_std)
    return {"r_eff": np.asarray(rp, complex), "y": np.asarray(y_sh, complex), "z_l": np.asarray(z_l, complex)}


def shunt_parameters(v, z_std, z_r, y_in2):
    """The shunt mode's parameters R', Y_p and Z_L (Eq. 11) from the coordinates of the steps measured; model (Eq. 10)
    v = (Z_L + 1/(Y_p + 1/Z))/R'. Stand-ins (Table 3): Y_p = 0, Z_L = 0, R' = R || R_in2 with R as entered."""
    v_o, v_s, v_l = v.get("open"), v.get("short"), v.get("load")
    shape = np.shape(next(x for x in (v_o, v_s, v_l, z_r) if x is not None))
    zero = np.zeros(shape, complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        if v_l is None:                                    # R' = R || R_in2
            y = np.broadcast_to(np.asarray(y_in2, dtype=complex), shape)
            rp = 1 / (1 / np.broadcast_to(np.asarray(z_r, dtype=complex), shape) + y)
            z_l = rp * v_s if v_s is not None else zero
            y_p = 1 / (rp * v_o - z_l) if v_o is not None else zero
        elif v_o is not None and v_s is not None:          # Eq. (11)
            z_l_r = v_s                                    # Z_L / R'
            rp = z_std * (1 / (v_l - v_s) - 1 / (v_o - v_s))
            z_l = rp * z_l_r
            y_p = 1 / (rp * (v_o - v_s))
        elif v_o is not None:                              # short skipped: Z_L = 0
            z_l = zero
            rp = z_std * (1 / v_l - 1 / v_o)
            y_p = 1 / (rp * v_o)
        elif v_s is not None:                              # open skipped: Y_p = 0
            y_p = zero
            rp = z_std / (v_l - v_s)
            z_l = rp * v_s
        else:
            y_p = zero
            z_l = zero
            rp = z_std / v_l
    return {"r_eff": np.asarray(rp, complex), "y": np.asarray(y_p, complex), "z_l": np.asarray(z_l, complex)}


def corrected(mode, h_m, h_thru, p):
    """Eq. (28) (series) or Eq. (29) (shunt): the device's impedance from the measured ratio and the parameters."""
    h_m = np.asarray(h_m, dtype=complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.asarray(h_thru, dtype=complex) / h_m - 1
        if mode == "series":
            return 1 / (x / p["r_eff"] - p["y"]) - p["z_l"]
        return 1 / (1 / (p["r_eff"] * x - p["z_l"]) - p["y"])


def osl(m_o, m_s, m_l, m_x, z_std):
    """Eq. (5): the open/short/load correction in any bilinear coordinate m of Z (for the checks)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return z_std * (m_s - m_x) * (m_l - m_o) / ((m_x - m_o) * (m_s - m_l))


# ---- interpolation of a stored step onto the device's frequencies (Section 5.7) --------------------------------------

def _pchip_slopes(x, y):
    """Fritsch-Carlson slopes of the monotone piecewise cubic through (x, y), y real."""
    h = np.diff(x)
    d = np.diff(y) / h
    n = len(x)
    m = np.zeros(n)
    if n == 2:
        m[:] = d[0]
        return m
    for k in range(1, n - 1):
        if d[k - 1] * d[k] <= 0:
            m[k] = 0.0
        else:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    m[0] = _edge_slope(h[0], h[1], d[0], d[1])
    m[-1] = _edge_slope(h[-1], h[-2], d[-1], d[-2])
    return m


def _edge_slope(h0, h1, d0, d1):
    s = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
    if np.sign(s) != np.sign(d0):
        return 0.0
    if np.sign(d0) != np.sign(d1) and abs(s) > abs(3 * d0):
        return 3 * d0
    return s


def _pchip(x, y, xi):
    m = _pchip_slopes(x, y)
    k = np.clip(np.searchsorted(x, xi) - 1, 0, len(x) - 2)
    h = x[k + 1] - x[k]
    t = (xi - x[k]) / h
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * y[k] + h10 * h * m[k] + h01 * y[k + 1] + h11 * h * m[k + 1]


def interpolate(f_cal, values, f, method="linear"):
    """A step's complex readings `values` on its frequencies `f_cal`, at the frequencies `f`: in log f, the real and
    the imaginary part separately, linearly or by PCHIP (monotone cubic). Outside the calibrated range the edge value
    is held, and `outside` marks those frequencies. Points without a value (NaN) are left out."""
    f_cal = np.asarray(f_cal, dtype=float)
    values = np.asarray(values, dtype=complex)
    f = np.asarray(f, dtype=float)
    good = np.isfinite(values) & (f_cal > 0)
    x, y = np.log(f_cal[good]), values[good]
    order = np.argsort(x)
    x, y = x[order], y[order]
    xi = np.log(np.where(f > 0, f, np.nan))
    if len(x) == 0:
        return np.full(f.shape, np.nan + 0j), np.ones(f.shape, bool)
    # a frequency counts as outside when it lies beyond the calibrated range by more than rounding
    outside = (xi < x[0] - 1e-9) | (xi > x[-1] + 1e-9) | ~np.isfinite(xi)
    if len(x) == 1:
        return np.full(f.shape, y[0]), outside
    xc = np.clip(xi, x[0], x[-1])
    if method == "pchip" and len(x) >= 3:
        out = _pchip(x, y.real, xc) + 1j * _pchip(x, y.imag, xc)
    else:
        out = np.interp(xc, x, y.real) + 1j * np.interp(xc, x, y.imag)
    return out, outside


# ---- the correction of a sweep with the steps measured ---------------------------------------------------------------

def correct(mode, f, h_m, steps, r_spec, std_spec, input_type, method="linear"):
    """The corrected impedance of a measurement, with its parameters.

    f, h_m: the device's frequencies and measured ratios. steps: {"thru"|"open"|"short"|"load": {"f": [...], "h": [...]}
    or None when skipped}. r_spec, std_spec: R and the load standard as entered (Eq. 30). input_type: input 2's type
    (INPUT_TYPES), for the stand-ins. Returns a dict with z, z_raw (Eq. 1 or 2 with R as entered and no correction),
    h_thru, the parameters r_eff, y, z_l, the coordinates of the open and the short at f (for the flags), and outside
    (a frequency outside a used step's range)."""
    f = np.asarray(f, dtype=float)
    h_m = np.asarray(h_m, dtype=complex)
    outside = np.zeros(f.shape, bool)
    at = {}
    for name in STEPS:
        s = steps.get(name)
        if s is None:
            at[name] = None
            continue
        v, out = interpolate(s["f"], s["h"], f, method)
        at[name] = v
        outside |= out
    h_thru = at["thru"] if at["thru"] is not None else np.ones(f.shape, complex)
    coords = {k: (coordinate(at[k], h_thru) if at[k] is not None else None) for k in ("open", "short", "load")}
    z_r = element_z(r_spec, f)
    z_std = element_z(std_spec, f)
    y_in2 = 1.0 / INPUT_TYPES.get(input_type, INPUT_TYPES["line"])
    if mode == "series":
        p = series_parameters(coords, z_std, z_r, y_in2)
    else:
        p = shunt_parameters(coords, z_std, z_r, y_in2)
    z = corrected(mode, h_m, h_thru, p)
    return {"z": z, "z_raw": raw_z(h_m, z_r, mode), "h_thru": h_thru, "coords": coords,
            "x": coordinate(h_m, h_thru), "outside": outside, **p}


# ---- Eq. (27): the representations -----------------------------------------------------------------------------------

def representations(f, z):
    """Every quantity of Eq. (27) at the frequencies f for the impedances z: |Z| (ohm), phase (deg), Rs, Xs (ohm), Cs (F),
    Ls (H), Gp, Bp (S), Cp (F), Lp (H), Rp (ohm), Q = |Xs|/Rs and D = Rs/|Xs|, which take the sign of Rs (negative
    for a negative resistance, which the flags mark)."""
    f = np.asarray(f, dtype=float)
    z = np.asarray(z, dtype=complex) * np.ones(f.shape)
    w = 2 * np.pi * f
    with np.errstate(divide="ignore", invalid="ignore"):
        y = 1 / z
        rs, xs = z.real, z.imag
        gp, bp = y.real, y.imag
        q = np.abs(xs) / rs
        return {"abs": np.abs(z), "phase_deg": np.degrees(np.angle(z)), "rs": rs, "xs": xs,
                "cs": -1 / (w * xs), "ls": xs / w, "gp": gp, "bp": bp, "cp": bp / w, "lp": -1 / (w * bp),
                "rp": 1 / gp, "q": q, "d": 1 / q}


# ---- Section 7: the flags --------------------------------------------------------------------------------------------

def flags(mode, f, result, r_ohm, coherence=None, sample_rate=None, limits=None, steps_used=()):
    """The flag bits of each point (Section 7) for the dict `correct` returns. r_ohm: R as entered (the ratio flag);
    coherence: gamma^2 per point or None; steps_used: the steps measured (kept for the callers). A skipped step's
    stand-in adds no flag of its own, but it enters the flags that use its parameter: in series mode the input
    loading uses Y_sh, which is 1/R_in2 (the input type) when the open was skipped, since the input's loading is then
    exactly what the flag warns of; near a standard uses Z_L and Y_p, whose stand-ins of 0 flag nothing."""
    lim = dict(LIMITS, **(limits or {}))
    f = np.asarray(f, dtype=float)
    z = result["z"]
    out = np.zeros(f.shape, dtype=np.int64)
    with np.errstate(divide="ignore", invalid="ignore"):
        absz = np.abs(z)
        finite = np.isfinite(z)
        out[~finite] |= FLAG_NO_SIGNAL
        ratio = absz / abs(r_ohm) if r_ohm else np.full(f.shape, np.nan)
        out[finite & ((ratio < lim["ratio_low"]) | (ratio > lim["ratio_high"]))] |= FLAG_RATIO
        if coherence is not None:
            c = np.asarray(coherence, dtype=float)
            out[np.isfinite(c) & (c < lim["coherence"])] |= FLAG_COHERENCE
        q = np.abs(z.imag) / np.abs(z.real)
        out[finite & ((q > lim["suppression"]) | (1 / q > lim["suppression"]))] |= FLAG_SUPPRESSION
        comp = np.abs(z - result["z_raw"]) / absz
        out[finite & (comp > lim["compensation"])] |= FLAG_COMPENSATION
        # near the short: the lead it measured is at least 1/k of the result; near the open (shunt mode): the stray
        # it measured carries at least 1/k of the current (a skipped step's stand-in, 0, flags nothing)
        k = lim["near_standard"]
        near = absz < k * np.abs(result["z_l"])
        if mode == "shunt":
            near |= absz * np.abs(result["y"]) > 1 / k
        out[finite & near] |= FLAG_NEAR_STANDARD
        if mode == "series":
            out[finite & (absz * np.abs(result["y"]) > lim["loading"])] |= FLAG_LOADING
        edge = f < lim["band_low_hz"]
        if sample_rate:
            edge |= f > lim["band_high_fraction"] * sample_rate
        out[edge] |= FLAG_BAND_EDGE
        out[result["outside"]] |= FLAG_CALIBRATION
        out[finite & (z.real < 0)] |= FLAG_NEGATIVE
    return out


def flag_text(bits):
    return ", ".join(name for bit, name in FLAG_NAMES.items() if int(bits) & bit)


# ---- Section 5.6: swapped inputs, and the wrong mode -----------------------------------------------------------------

def swap_check(mode, h_open, h_short):
    """None when the open and the short read the right way round, else the reason. In the series mode the short gives
    |H_s| near 0 and the open |H_o| near 1; in the shunt mode the reverse. The medians over frequency are compared."""
    ho = np.nanmedian(np.abs(np.asarray(h_open, dtype=complex)))
    hs = np.nanmedian(np.abs(np.asarray(h_short, dtype=complex)))
    if not (np.isfinite(ho) and np.isfinite(hs)):
        return "the open or the short has no values"
    if mode == "series" and hs >= ho:
        return (f"the short reads |H| = {hs:.3g} and the open {ho:.3g}: in the series mode the short must read the "
                "smaller. Input 1 and input 2 are swapped, or the fixture is wired for the shunt mode.")
    if mode == "shunt" and hs <= ho:
        return (f"the short reads |H| = {hs:.3g} and the open {ho:.3g}: in the shunt mode the open must read the "
                "smaller. Input 1 and input 2 are swapped, or the fixture is wired for the series mode.")
    return None


# ---- Section 5.7: the checks of each step's parameter ----------------------------------------------------------------

def step_checks(mode, result, r_spec, input_type, measured):
    """Text for each measured step whose parameter lies outside its expected size (CHECKS); {} when all pass. The
    median over frequency is checked. measured: the steps measured."""
    out = {}
    r_ohm = float(r_spec.get("ohm", 0.0))
    r_in2 = INPUT_TYPES.get(input_type, INPUT_TYPES["line"])
    with np.errstate(divide="ignore", invalid="ignore"):
        if "thru" in measured:
            g_db = float(np.nanmedian(20 * np.log10(np.abs(result["h_thru"]))))
            if abs(g_db) > CHECKS["thru_db"]:
                out["thru"] = (f"the channels' gain ratio is {g_db:+.2f} dB, beyond the {CHECKS['thru_db']:g} dB "
                               "expected: check the input gains and that both probes are on one node")
        if "open" in measured and mode == "series" and (("thru" in measured) or ("load" in measured)):
            g = float(np.nanmedian(result["y"].real))
            r_found = 1 / g if g > 0 else math.inf
            k = CHECKS["y_sh_factor"]
            if not (r_in2 / k <= r_found <= r_in2 * k):
                out["open"] = (f"the open finds input 2's resistance at {_ohm(r_found)}, not within a factor {k:g} of "
                               f"the {_ohm(r_in2)} stated for the {input_type} input: check the input type and the "
                               "wiring")
        if "short" in measured:
            zl = float(np.nanmedian(np.abs(result["z_l"])))
            if zl > CHECKS["z_l_ohm"]:
                out["short"] = (f"the short finds {_ohm(zl)} in series with the device, above "
                                f"{_ohm(CHECKS['z_l_ohm'])}: check the leads and the short")
        if "load" in measured and r_ohm > 0:
            rp = float(np.nanmedian(np.abs(result["r_eff"])))
            if mode == "series":
                dev = rp / r_ohm - 1
                if abs(dev) > CHECKS["r_series"]:
                    out["load"] = (f"the load finds R' = {_ohm(rp)}, {100 * dev:+.1f} % from the entered R: check R, "
                                   "the standard's value and the wiring")
            else:
                ref = r_ohm * r_in2 / (r_ohm + r_in2)
                dev = rp / ref - 1
                if abs(dev) > CHECKS["r_shunt"]:
                    out["load"] = (f"the load finds R' = {_ohm(rp)}, {100 * dev:+.1f} % from R || R_in2 = {_ohm(ref)}: "
                                   "check R, the standard's value, the input type and the wiring")
    return out


def _ohm(v):
    if not math.isfinite(v):
        return "infinity"
    for scale, unit in ((1e6, "MΩ"), (1e3, "kΩ"), (1.0, "Ω"), (1e-3, "mΩ")):
        if abs(v) >= scale:
            return f"{v / scale:.4g} {unit}"
    return f"{v * 1e3:.3g} mΩ"


# ---- files: ZMA and CSV ----------------------------------------------------------------------------------------------

def zma_text(f, z):
    """The ZMA format that loudspeaker programs read: one line per frequency, "frequency |Z| phase", in Hz, ohm and
    degrees, separated by spaces; points without a value are left out."""
    lines = []
    for fi, zi in zip(np.asarray(f, float), np.asarray(z, complex)):
        if np.isfinite(zi) and np.isfinite(fi):
            lines.append(f"{fi:.6g} {abs(zi):.9g} {math.degrees(cmath_phase(zi)):.6g}")
    return "\r\n".join(lines) + "\r\n"


def cmath_phase(z):
    return math.atan2(z.imag, z.real)


CSV_COLUMNS = ["frequency_hz", "re_ohm", "im_ohm", "abs_ohm", "phase_deg", "rs_ohm", "xs_ohm", "cs_f", "ls_h", "gp_s",
               "bp_s", "cp_f", "lp_h", "rp_ohm", "q", "d", "coherence", "flags", "flag_names", "h_m_re", "h_m_im"]


def csv_text(f, z, h_m, coherence, flag_bits, header_lines=()):
    """The corrected sweep as CSV, every representation of Eq. (27) and the flags, with comment lines (#) first."""
    rep = representations(f, z)
    coh = np.full(np.shape(f), np.nan) if coherence is None else np.asarray(coherence, dtype=float)
    out = ["# " + line for line in header_lines]
    out.append(",".join(CSV_COLUMNS))
    for i, fi in enumerate(np.asarray(f, float)):
        zi = complex(z[i])
        vals = [fi, zi.real, zi.imag, rep["abs"][i], rep["phase_deg"][i], rep["rs"][i], rep["xs"][i], rep["cs"][i],
                rep["ls"][i], rep["gp"][i], rep["bp"][i], rep["cp"][i], rep["lp"][i], rep["rp"][i], rep["q"][i],
                rep["d"][i], coh[i]]
        cells = [("" if not np.isfinite(v) else f"{v:.9g}") for v in vals]
        bits = int(flag_bits[i])
        hm = complex(h_m[i])
        cells += [str(bits), '"' + flag_text(bits) + '"',
                  "" if not np.isfinite(hm) else f"{hm.real:.9g}", "" if not np.isfinite(hm) else f"{hm.imag:.9g}"]
        out.append(",".join(cells))
    return "\r\n".join(out) + "\r\n"


# ---- the stepped sine's rows ----------------------------------------------------------------------------------------

def from_fra_rows(rows):
    """The frequencies, H_m (H1, complex) and gamma^2 from the stepped sine's rows (frequency, H1 gain in dB, H1 phase
    in degrees, H2 gain, H2 phase, coherence, ...); a missing value becomes NaN."""
    def arr(k):
        return np.array([np.nan if v is None else float(v) for v in rows[k]], dtype=float)
    f = arr(0)
    gain = 10 ** (arr(1) / 20)
    h = gain * np.exp(1j * np.radians(arr(2)))
    coh = arr(5) if len(rows) > 5 else np.full(f.shape, np.nan)
    return f, h, coh
