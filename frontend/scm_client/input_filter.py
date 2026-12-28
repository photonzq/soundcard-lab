"""The input filter's design and its response, for the gateway and the Filters page (framework plan, Section 27;
interfaces.md, Section 20).

The gateway designs every filter here with SciPy and loads it into the engine as second-order sections in 64-bit float
(codes 90 and 91); the engine runs them in the transposed direct form II and, for the Gaussian low-pass, makes the FIR's
taps from its width (engine/src/input_filter.cpp, filter_gaussian_taps, which gaussian_taps below copies). Types:

  butterworth   SciPy's butter: the bilinear transform prewarped to the corner (-3 dB at the corner).
  bessel        SciPy's bessel with norm="mag" (-3 dB at the corner), by the same transform: it imitates the analog
                Bessel's magnitude, but near f_s/4 its step overshoots far more than the analog filter's (Section 27.3).
  bessel_step   Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog
                Bessel's at every sample, with the analog corner chosen so that the sampled filter is -3 dB at the
                corner. It is built as a sum of first- and second-order terms straight from the analog poles p_i and
                residues r_i, H(z) = sum_i (r_i / p_i) expm1(p_i T) z^-1 / (1 - exp(p_i T) z^-1), which the engine
                runs as a parallel group of sections: no zeros are computed, since for a corner far below the sample
                rate they are lost to cancellation in 64-bit arithmetic. Its stopband is as gentle as the analog
                filter's.
  gaussian      Low-pass only: a Gaussian linear-phase FIR, taps exp(-k^2 / (2 sigma^2)) for |k| <= ceil(4 sigma),
                sigma chosen for -3 dB at the corner; no overshoot, a constant delay of ceil(4 sigma) frames.

The limits are the user's (Section 27.10): corners from 0.1 Hz to 0.45 f_s, orders 1 to 8, the low-pass above the
high-pass, and at most 255 FIR taps.
"""
import math

import numpy as np
from scipy import optimize, signal

TYPES = {"butterworth": "Butterworth", "bessel": "Bessel (bilinear)", "bessel_step": "Bessel (step-invariant)",
         "gaussian": "Gaussian FIR"}
SIDE_TYPES = {"highpass": ("butterworth", "bessel"),
              "lowpass": ("butterworth", "bessel", "bessel_step", "gaussian")}
MIN_CORNER_HZ = 0.1
MAX_CORNER_FS = 0.45
MAX_ORDER = 8
MAX_TAPS = 255
MAX_SECTIONS = 16
SETTLE_DB = 80.0  # the engine's second break (input_filter.h, kFilterSettleDb)
TIME_FRAMES_MAX = 1 << 20  # time responses are computed over at most this many frames

DEFAULT = {"highpass": {"on": False, "type": "butterworth", "order": 4, "corner_hz": 20.0},
           "lowpass": {"on": False, "type": "butterworth", "order": 8, "corner_hz": 20000.0}}
PRESETS = {
    "ac_1hz": {"label": "AC coupling, 1 Hz",
               "highpass": {"on": True, "type": "butterworth", "order": 1, "corner_hz": 1.0},
               "lowpass": {"on": False}},
    "ac_4hz": {"label": "AC coupling, 4.1 Hz",
               "highpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 4.1},
               "lowpass": {"on": False}},
    "audio": {"label": "Audio band, 20 Hz to 20 kHz",
              "highpass": {"on": True, "type": "butterworth", "order": 4, "corner_hz": 20.0},
              "lowpass": {"on": True, "type": "butterworth", "order": 8, "corner_hz": 20000.0}},
}


def normalize(cfg):
    """A complete settings dict (both sides) from a page's partial one; unknown values fall back to the default."""
    out = {}
    for side in ("highpass", "lowpass"):
        d = dict(DEFAULT[side])
        s = (cfg or {}).get(side) or {}
        if "on" in s:
            d["on"] = bool(s["on"])
        if s.get("type") in SIDE_TYPES[side]:
            d["type"] = s["type"]
        try:
            if "order" in s:
                d["order"] = int(s["order"])
            if "corner_hz" in s:
                d["corner_hz"] = float(s["corner_hz"])
        except (TypeError, ValueError):
            pass
        out[side] = d
    return out


def gaussian_taps(sigma):
    """The engine's taps (filter_gaussian_taps): k = -L..L, L = ceil(4 sigma), normalised to a sum of 1."""
    L = int(math.ceil(4.0 * sigma))
    k = np.arange(-L, L + 1, dtype=float)
    t = np.exp(-0.5 * (k / sigma) ** 2)
    return t / t.sum()


def _fir_gain(taps, f, fs):
    n = np.arange(taps.size)
    return abs(np.sum(taps * np.exp(-2j * np.pi * f / fs * n)))


def gaussian_sigma(fc, fs):
    """The width (frames) for which the engine's Gaussian FIR is -3 dB at fc; None if none of at most 255 taps is.
    The width of the continuous Gaussian, fs sqrt(ln 2) / (2 pi fc), is only a start: near half the sample rate the
    few taps of a narrow Gaussian attenuate less, so the width is found on the taps themselves, from a bracket."""
    target = 10 ** (-3.0103 / 20)
    gain = lambda x: _fir_gain(gaussian_taps(x), fc, fs) - target
    s_max = (MAX_TAPS - 1) / 8.0
    grid = np.geomspace(0.05, s_max, 400)
    vals = [gain(x) for x in grid]
    for k in range(len(grid) - 1):
        if vals[k] > 0 >= vals[k + 1]:  # the first width at which the gain at fc falls below -3 dB
            s = optimize.brentq(gain, grid[k], grid[k + 1], xtol=1e-12)
            return s if 2 * math.ceil(4 * s) + 1 <= MAX_TAPS else None
    return None


def step_invariant_bessel(order, fa, fs):
    """The step-invariant Bessel low-pass of analog corner fa (Hz) as parallel sections, rows b0 b1 b2 1 a1 a2: the
    term of each real pole p is d z^-1 / (1 - q z^-1), of each complex pair (taking p with positive imaginary part)
    (2 Re d z^-1 - 2 Re(d conj q) z^-2) / (1 - 2 Re q z^-1 + |q|^2 z^-2), with q = exp(p T) and d = (r / p)
    expm1(p T), r the residue of the analog H at p. The terms sum to 1 at dc."""
    _, p, k = signal.bessel(order, 2 * math.pi * fa, btype="lowpass", analog=True, norm="mag", output="zpk")
    T = 1.0 / fs
    rows = []
    for i, pi in enumerate(p):
        if pi.imag < -1e-12 * abs(pi):
            continue  # the pair is made from its partner with positive imaginary part
        r = k / np.prod([pi - pj for j, pj in enumerate(p) if j != i])
        d = r / pi * np.expm1(pi * T)
        q = np.exp(pi * T)
        if abs(pi.imag) <= 1e-12 * abs(pi):
            rows.append([0.0, float(d.real), 0.0, 1.0, float(-q.real), 0.0])
        else:
            rows.append([0.0, float(2 * d.real), float(-2 * (d * np.conj(q)).real), 1.0, float(-2 * q.real),
                         float(abs(q) ** 2)])
    return np.array(rows, dtype=float)


def _par_response(par, f, fs):
    f = np.atleast_1d(np.asarray(f, dtype=float))
    h = np.zeros(f.shape, dtype=complex)
    for row in par:
        _, hk = signal.freqz(row[:3], row[3:], worN=f, fs=fs)
        h = h + hk
    return h


def _gain(sos, f, fs):
    _, h = signal.sosfreqz(sos, worN=[f], fs=fs)
    return abs(h[0])


def design_side(side, s, fs):
    """Chained sections (rows b0 b1 b2 1 a1 a2), a Gaussian width and None for one side, and for the step-invariant
    Bessel a fourth item, its parallel sections; or (None, 0.0, problem) if it cannot be made."""
    btype = "highpass" if side == "highpass" else "lowpass"
    name = "high-pass" if side == "highpass" else "low-pass"
    fc, order, kind = float(s["corner_hz"]), int(s["order"]), s["type"]
    if not (MIN_CORNER_HZ <= fc <= MAX_CORNER_FS * fs):
        return None, 0.0, (f"the {name} corner must lie between {MIN_CORNER_HZ:g} Hz and 0.45 times the sample rate "
                           f"({MAX_CORNER_FS * fs:.0f} Hz)")
    if kind == "gaussian":
        sigma = gaussian_sigma(fc, fs)
        if sigma is None:
            lowest = fs * math.sqrt(math.log(2.0)) / (2 * math.pi * ((MAX_TAPS - 1) / 8.0))
            return None, 0.0, f"the Gaussian FIR needs a corner of at least {math.ceil(lowest)} Hz at this rate (255 taps)"
        return np.zeros((0, 6)), sigma, None
    if not 1 <= order <= MAX_ORDER:
        return None, 0.0, f"the {name} order must be 1 to {MAX_ORDER}"
    if kind == "butterworth":
        sos = signal.butter(order, fc, btype=btype, fs=fs, output="sos")
    elif kind == "bessel":
        sos = signal.bessel(order, fc, btype=btype, norm="mag", fs=fs, output="sos")
    else:  # step-invariant Bessel low-pass: the analog corner for which the sampled filter is -3 dB at fc
        target = 10 ** (-3.0103 / 20)
        g = lambda fa: abs(_par_response(step_invariant_bessel(order, fa, fs), fc, fs)[0]) - target
        for lo, hi in ((0.5 * fc, 2.0 * fc), (0.2 * fc, 5.0 * fc)):
            try:
                fa = optimize.brentq(g, lo, hi, xtol=1e-10 * fc)
                return np.zeros((0, 6)), 0.0, None, step_invariant_bessel(order, fa, fs)
            except ValueError:
                continue
        return None, 0.0, f"no step-invariant Bessel {name} has -3 dB at {fc:g} Hz at this rate"
    return np.asarray(sos, dtype=float), 0.0, None


def design(cfg, fs):
    """{"sos": (n, 6) array, the high-pass's sections first; "sigma": Gaussian width in frames (0 for none);
    "problems": list of reasons the settings cannot be used; "summary": text; "cfg": the normalised settings}."""
    cfg = normalize(cfg)
    problems, parts, secs, sigma, par = [], [], [], 0.0, np.zeros((0, 6))
    hp, lp = cfg["highpass"], cfg["lowpass"]
    if hp["on"] and lp["on"] and not lp["corner_hz"] > hp["corner_hz"]:
        problems.append("the low-pass corner must lie above the high-pass corner")
    for side in ("highpass", "lowpass"):
        s = cfg[side]
        if not s["on"]:
            continue
        got = design_side(side, s, fs)
        sos, sg, why = got[:3]
        if why:
            problems.append(why)
            continue
        if len(got) > 3:
            par = got[3]
        if len(sos):
            secs.append(sos)
        sigma = sigma or sg
        order = "" if s["type"] == "gaussian" else f", order {s['order']}"
        parts.append(f"{'high' if side == 'highpass' else 'low'}-pass {_hz(s['corner_hz'])} "
                     f"({TYPES[s['type']]}{order})")
    sos = np.vstack(secs) if secs else np.zeros((0, 6))
    if len(sos) + len(par) > MAX_SECTIONS:
        problems.append("more sections than the engine holds")
    if (len(sos) or len(par)) and _max_pole(np.vstack([sos, par])) >= 1.0:
        problems.append("the design is not stable")
    return {"sos": sos, "par": par, "sigma": sigma, "problems": problems, "cfg": cfg,
            "summary": "; ".join(parts) if parts else "no filter"}


def _hz(f):
    return f"{f / 1000:g} kHz" if f >= 1000 else f"{f:g} Hz"


def _max_pole(sos):
    p = 0.0
    for s in sos:
        r = np.roots([1.0, s[4], s[5]]) if s[5] != 0 else np.array([-s[4]])
        p = max(p, float(np.max(np.abs(r))) if r.size else 0.0)
    return p


def settle_frames(sos, sigma, par=None):
    """The engine's filter_settle_frames: the slowest pole's decay by 80 dB, plus the FIR's length."""
    allsec = np.vstack([sos, par]) if par is not None and len(par) else sos
    p = _max_pole(allsec) if len(allsec) else 0.0
    frames = (SETTLE_DB / 20.0) * math.log(10.0) / -math.log(p) if 0.0 < p < 1.0 else 0.0
    if sigma > 0:
        frames += 2 * math.ceil(4 * sigma) + 1
    return int(math.ceil(frames))


def response(d, f, fs):
    """The complex response of a design at the frequencies f (Hz)."""
    f = np.asarray(f, dtype=float)
    h = np.ones(f.shape, dtype=complex)
    if len(d["sos"]):
        _, h = signal.sosfreqz(d["sos"], worN=f, fs=fs)
    if len(d.get("par", ())):
        h = h * _par_response(d["par"], f, fs)
    if d["sigma"] > 0:
        taps = gaussian_taps(d["sigma"])
        n = np.arange(taps.size)
        h = h * (np.exp(-2j * np.pi * np.outer(f / fs, n)) @ taps)
    return h


def _sig(x, digits=6):
    return [float(f"{v:.{digits}g}") if np.isfinite(v) else None for v in np.asarray(x, dtype=float)]


def analysis(d, fs, time_responses=True):
    """What the Filters page plots and reads out for one design (interfaces.md, Section 20.5)."""
    cfg = d["cfg"]
    hp, lp = cfg["highpass"], cfg["lowpass"]
    f_lo = min(1.0, 0.1 * hp["corner_hz"]) if hp["on"] else 1.0
    f = np.logspace(math.log10(f_lo), math.log10(0.499 * fs), 600)
    h = response(d, f, fs)
    # the passband reference: the geometric centre of the band, where the phase is referred to 0 (within +-180 deg)
    if hp["on"] and lp["on"]:
        f_ref = math.sqrt(hp["corner_hz"] * lp["corner_hz"])
    elif hp["on"]:
        f_ref = 0.499 * fs  # near half the sample rate, where a high-pass made by the bilinear transform has gain 1
    elif lp["on"]:
        f_ref = lp["corner_hz"] / 1000.0  # near dc, where the low-pass's gain is 1
    else:
        f_ref = 1000.0
    ph = np.unwrap(np.angle(h))
    i_ref = int(np.argmin(np.abs(f - f_ref)))
    ph -= 2 * np.pi * np.round(ph[i_ref] / (2 * np.pi))
    fd = np.logspace(math.log10(f_lo) - 0.02, math.log10(0.4995 * fs), 3000)
    phd = np.unwrap(np.angle(response(d, fd, fs)))
    gd = np.interp(f, fd, -np.gradient(phd, 2 * np.pi * fd))
    mag = 20 * np.log10(np.maximum(np.abs(h), 1e-30))
    out = {"f": _sig(f), "mag_db": _sig(mag), "phase_deg": _sig(np.degrees(ph)), "group_delay_s": _sig(gd),
           "f_ref": f_ref}
    # noise bandwidth: the integral of |H|^2 over 0 to fs/2 relative to the passband gain, 0 Hz included (without it
    # a low-pass loses the strip from 0 to fs/16382 at its passband gain; the gateway's input_filter.cpp says more)
    fl = np.linspace(0.0, 0.5 * fs, 1 << 13)
    g_ref = abs(response(d, [f_ref], fs)[0]) ** 2
    out["enbw_hz"] = float(np.trapezoid(np.abs(response(d, fl, fs)) ** 2, fl) / g_ref) if g_ref > 0 else None
    sf = settle_frames(d["sos"], d["sigma"], d.get("par"))
    out["settle_s"] = sf / fs
    # the realised -3 dB points
    out["gain_at_corner_db"] = {}
    for side, s in (("highpass", hp), ("lowpass", lp)):
        if s["on"]:
            g = abs(response(d, [s["corner_hz"]], fs)[0]) ** 2
            out["gain_at_corner_db"][side] = float(10 * np.log10(g / g_ref)) if g > 0 and g_ref > 0 else None
    if time_responses:
        out.update(_time_responses(d, fs, sf))
        if lp["on"]:  # the low-pass side alone: its step's overshoot and rise time
            dl = design({"lowpass": lp}, fs)
            if not dl["problems"]:
                n = int(min(max(settle_frames(dl["sos"], dl["sigma"], dl.get("par")) * 1.2, 64), TIME_FRAMES_MAX))
                x = np.ones(n)
                st = filter_signal(dl, x)
                i10, i90 = int(np.argmax(st >= 0.1)), int(np.argmax(st >= 0.9))
                out["lowpass_overshoot_pct"] = float(max(np.max(st) - 1.0, 0.0) * 100.0)
                out["lowpass_rise_s"] = float((i90 - i10) / fs) if np.max(st) >= 0.9 else None
    return out


def _time_responses(d, fs, settle):
    n = int(min(max(settle * 1.2, 64), TIME_FRAMES_MAX))
    x = np.zeros(n)
    x[0] = 1.0
    hi = filter_signal(d, x)
    st = np.cumsum(hi)
    # impulse: linear time until it stays below 1 % of its peak, at least 32 frames
    peak = np.max(np.abs(hi))
    above = np.nonzero(np.abs(hi) > 0.01 * peak)[0]
    m = int(min(max(32, 1.5 * (above[-1] + 1) if above.size else 32), n, 4000))
    # step: logarithmic time from one frame to n frames
    idx = np.unique(np.round(np.logspace(0, math.log10(n), 500)).astype(int) - 1)
    return {"impulse_t_s": _sig(np.arange(m) / fs), "impulse_per_s": _sig(hi[:m] * fs),
            "step_t_s": _sig((idx + 1) / fs), "step": _sig(st[idx]), "time_frames": n}


def filter_signal(d, x):
    """Run a design on a signal as the engine does (from rest): the chain, the parallel group summed, the FIR."""
    y = signal.sosfilt(d["sos"], x) if len(d["sos"]) else np.asarray(x, dtype=float).copy()
    if len(d.get("par", ())):
        y = sum(signal.lfilter(row[:3], row[3:], y) for row in d["par"])
    if d["sigma"] > 0:
        y = np.convolve(y, gaussian_taps(d["sigma"]))[:len(x)]
    return y


def sos_rows(d):
    """The sections as the engine takes them (code 90), the chained ones first and the parallel group last: b0, b1,
    b2, a1, a2 (a0 = 1). The engine is told how many of the last ones are parallel (code 91, iargs[3])."""
    rows = list(d["sos"]) + list(d.get("par", ()))
    return [(float(s[0]), float(s[1]), float(s[2]), float(s[4]), float(s[5])) for s in rows]
