"""The filter on each generator source: its design from the page's blocks and its response, for the gateway
(framework_plan.md, Section 31; interfaces.md, Section 25).

A filter is an ordered list of blocks, each a dict with `kind`, `bypass` and the kind's fields. The gateway designs it
here at the output's sample rate and loads it into the engine as second-order sections in 64-bit float (rows b0 b1 b2
1 a1 a2, code 93), the last P of them a parallel group, and one linear-phase FIR (code 94); code 95 applies it. Kinds:

  highpass, lowpass   The input filter's designs (input_filter.design_side): Butterworth, Bessel by the bilinear
                      transform, the step-invariant Bessel (low-pass only; its terms form the parallel group, so one per
                      filter) and the Gaussian FIR (low-pass only).
  peaking, notch,     The second-order sections of R. Bristow-Johnson's Audio EQ Cookbook in their Q form,
  lowshelf, highshelf alpha = sin(w0) / (2 Q), w0 = 2 pi f0 / fs, A = 10^(gain/40): the analog prototypes mapped by the
                      bilinear transform prewarped to f0.
  graphic             Peaking sections at the base-10 centres of IEC 61260-1, f_m = 1000 Hz x 10^(3x / (10 b)), for
                      b = 1 (x = -5..4, 31.6 Hz to 15.8 kHz) or b = 3 (x = -17..13, 20 Hz to 20 kHz), each with
                      Q = sqrt(r) / (r - 1), r = 10^(3 / (10 b)) (plan, Eq. 93), so that neighbours cross where each is
                      at half its gain in dB. A band at 0 dB adds no section; a band whose centre lies at or above
                      0.45 fs is left out and named among the problems.
  response            A linear-phase FIR made as SciPy's firwin2 makes it with window "hann" and nfreqs = M/2 + 1, M the
                      smallest power of two not below 4L: the wanted level, linear in dB against log frequency and held
                      beyond the first and last points, sampled at k fs / M, shifted by (L - 1)/2, transformed back, cut
                      to L taps and weighted by the symmetric Hann window (plan, Eqs. 94 and 95).

The sections are the blocks' sections in their order, then the parallel group; the FIR is the convolution of the FIR
blocks' taps (the Gaussian low-pass and the responses), symmetric, so its delay is (L - 1) / (2 fs). The limits are
those of interfaces.md, Section 25.1: at most 48 sections, at most 8 of them parallel, at most 4095 taps (odd); a design
that exceeds one is refused with the block named. Noise, sweeps and the other kinds without a period take the filter
in a streaming FIR of at most 1023 taps (streaming_ok)."""
import math

import numpy as np

from . import input_filter as IF
from . import layout as L

CMD_LOAD, CMD_TAPS, CMD_APPLY, CMD_OFF = (L.CMD_GEN_FILTER_LOAD, L.CMD_GEN_FILTER_TAPS, L.CMD_GEN_FILTER_APPLY,
                                          L.CMD_GEN_FILTER_OFF)
# The filter slots (interfaces.md, Section 25.1): tones 0 to 3, source numbers 0 to 7, the FRA's excitation.
SLOTS = {**{f"tone{k}": k for k in range(4)}, **{f"source{k}": 4 + k for k in range(8)}, "fra": 12}
KINDS = ("highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic", "response")
NAMES = {"highpass": "high-pass", "lowpass": "low-pass", "peaking": "peaking", "notch": "notch",
         "lowshelf": "low shelf", "highshelf": "high shelf", "graphic": "graphic equaliser",
         "response": "FIR from a response"}
MAX_SECTIONS = 48
MAX_PARALLEL = 8
MAX_TAPS = 4095
MAX_STREAMING_TAPS = 1023
TAPS_PER_COMMAND = 8
# Settings the contract leaves open, chosen here (interfaces.md, Section 25.4): the frequencies of the cookbook
# sections as the input filter's corners, Q from 0.1 to 100, their gains within +-30 dB, the response's levels within
# +-60 dB and at most 256 points.
MIN_FREQ_HZ = IF.MIN_CORNER_HZ
MAX_FREQ_FS = IF.MAX_CORNER_FS
MIN_Q, MAX_Q = 0.1, 100.0
MAX_GAIN_DB = 30.0
GRAPHIC_MAX_DB = 18.0
RESPONSE_MAX_DB = 60.0
RESPONSE_MAX_POINTS = 256
RESPONSE_TAPS = (15, 4095, 255)  # least, most, default
PLOT_F_MIN = 10.0
PLOT_POINTS = 600

DEFAULTS = {
    "highpass": {"type": "butterworth", "order": 2, "corner_hz": 20.0},
    "lowpass": {"type": "butterworth", "order": 4, "corner_hz": 10000.0},
    "peaking": {"freq_hz": 1000.0, "q": 1.0, "gain_db": 6.0},
    "notch": {"freq_hz": 1000.0, "q": 10.0},
    "lowshelf": {"freq_hz": 100.0, "q": 0.7071, "gain_db": 6.0},
    "highshelf": {"freq_hz": 10000.0, "q": 0.7071, "gain_db": -6.0},
    "graphic": {"bands_per_octave": 1, "gains_db": [0.0] * 10},
    "response": {"points": [[20.0, 0.0], [20000.0, 0.0]], "taps": 255},
}


class Refused(ValueError):
    """A block that cannot be designed, or a design beyond a limit; the text names the block."""


def graphic_centres(b):
    """The base-10 centres of IEC 61260-1 for b bands per octave (1 or 3), and the ratio r between neighbours."""
    xs = range(-5, 5) if b == 1 else range(-17, 14)
    return [1000.0 * 10.0 ** (3.0 * x / (10.0 * b)) for x in xs], 10.0 ** (3.0 / (10.0 * b))


def graphic_q(b):
    """Q of plan Eq. 93, sqrt(r) / (r - 1): neighbours cross where each is at half its gain in dB."""
    r = graphic_centres(b)[1]
    return math.sqrt(r) / (r - 1.0)


def cookbook(kind, f0, q, gain_db, fs):
    """One section of the Audio EQ Cookbook (Q form), as the row b0 b1 b2 1 a1 a2 (normalised to a0 = 1)."""
    w0 = 2.0 * math.pi * f0 / fs
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    A = 10.0 ** (gain_db / 40.0)
    if kind == "peaking":
        b = [1.0 + alpha * A, -2.0 * cw, 1.0 - alpha * A]
        a = [1.0 + alpha / A, -2.0 * cw, 1.0 - alpha / A]
    elif kind == "notch":
        b = [1.0, -2.0 * cw, 1.0]
        a = [1.0 + alpha, -2.0 * cw, 1.0 - alpha]
    elif kind == "lowshelf":
        s = 2.0 * math.sqrt(A) * alpha
        b = [A * ((A + 1) - (A - 1) * cw + s), 2.0 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - s)]
        a = [(A + 1) + (A - 1) * cw + s, -2.0 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - s]
    elif kind == "highshelf":
        s = 2.0 * math.sqrt(A) * alpha
        b = [A * ((A + 1) + (A - 1) * cw + s), -2.0 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - s)]
        a = [(A + 1) - (A - 1) * cw + s, 2.0 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - s]
    else:
        raise ValueError(kind)
    return [b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]]


def response_fir(points, taps, fs):
    """The FIR of a `response` block (plan, Eq. 94): firwin2's steps with window "hann" and nfreqs = M/2 + 1."""
    n = int(taps)
    M = 1 << max(0, math.ceil(math.log2(4 * n)))
    pf = np.array([p[0] for p in points], dtype=float)
    pd = np.array([p[1] for p in points], dtype=float)
    x = np.linspace(0.0, fs / 2.0, M // 2 + 1)  # the frequencies k fs / M, as firwin2's mesh
    # the wanted level in dB, linear against log frequency; np.interp holds the end values beyond the points (and at
    # 0 Hz, whose logarithm is below every point's)
    with np.errstate(divide="ignore"):
        lx = np.log(x)
    level = np.interp(lx, np.log(pf), pd)
    D = 10.0 ** (level / 20.0)
    shift = np.exp(-(n - 1) / 2.0 * 1j * np.pi * x / (fs / 2.0))
    g = np.fft.irfft(D * shift)  # length M
    j = np.arange(n)
    w = 0.5 - 0.5 * np.cos(2.0 * np.pi * j / (n - 1))  # the symmetric Hann window
    return g[:n] * w


FIELD_NAMES = {"order": "the order", "corner_hz": "the corner", "freq_hz": "the frequency", "q": "Q",
               "gain_db": "the gain", "bands_per_octave": "the bands per octave", "gain": "a band's gain",
               "f": "a point's frequency", "level": "a point's level", "taps": "the taps"}


def _num(block, key, name):
    try:
        v = float(block[key])
    except (TypeError, ValueError, KeyError):
        v = math.nan
    if not math.isfinite(v):
        raise Refused(f"{name}: {FIELD_NAMES.get(key, key)} is not a number")
    return v


def normalize(blocks):
    """The blocks as stored: each with its kind, bypass and the kind's fields (missing ones from DEFAULTS), numbers
    as numbers. An unknown kind or a field that is no number is refused, naming the block."""
    if not isinstance(blocks, list):
        raise Refused("the blocks are not a list")
    out = []
    for i, b in enumerate(blocks):
        if not isinstance(b, dict) or b.get("kind") not in KINDS:
            raise Refused(f"block {i + 1}: unknown kind {b.get('kind') if isinstance(b, dict) else b!r}")
        kind = b["kind"]
        name = f"block {i + 1} ({NAMES[kind]})"
        d = {"kind": kind, "bypass": bool(b.get("bypass", False))}
        src = {**DEFAULTS[kind], **{k: v for k, v in b.items() if k in DEFAULTS[kind]}}
        if kind in ("highpass", "lowpass"):
            d["type"] = str(src["type"])
            d["order"] = int(_num(src, "order", name))
            d["corner_hz"] = _num(src, "corner_hz", name)
        elif kind == "graphic":
            d["bands_per_octave"] = int(_num(src, "bands_per_octave", name))
            if not isinstance(src["gains_db"], list):
                raise Refused(f"{name}: the gains are not a list")
            d["gains_db"] = [_num({"gain": g}, "gain", name) for g in src["gains_db"]]
        elif kind == "response":
            pts = src["points"]
            if not isinstance(pts, list) or not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in pts):
                raise Refused(f"{name}: the points are not pairs of frequency and level")
            d["points"] = [[_num({"f": p[0]}, "f", name), _num({"level": p[1]}, "level", name)] for p in pts]
            d["taps"] = int(_num(src, "taps", name))
        else:
            d["freq_hz"] = _num(src, "freq_hz", name)
            d["q"] = _num(src, "q", name)
            if kind != "notch":
                d["gain_db"] = _num(src, "gain_db", name)
        out.append(d)
    return out


def _hz(f):
    return f"{f / 1000:.4g} kHz" if f >= 1000 else f"{f:.4g} Hz"


def _db(g):
    return f"{g:+.3g} dB"


def _block(b, i, fs, problems):
    """One active block's sections (rows), its parallel rows, its FIR taps (or None) and its summary."""
    kind = b["kind"]
    name = f"block {i + 1} ({NAMES[kind]})"
    nyq = MAX_FREQ_FS * fs
    if kind in ("highpass", "lowpass"):
        if b["type"] not in IF.SIDE_TYPES[kind]:
            raise Refused(f"{name}: the type {b['type']} is not offered for a {NAMES[kind]}")
        got = IF.design_side(kind, {"corner_hz": b["corner_hz"], "order": b["order"], "type": b["type"]}, fs)
        sos, sigma, why = got[:3]
        if why:
            raise Refused(f"{name}: {why}")
        par = got[3] if len(got) > 3 else np.zeros((0, 6))
        taps = IF.gaussian_taps(sigma) if sigma > 0 else None
        order = "" if b["type"] == "gaussian" else f", order {b['order']}"
        return np.asarray(sos, float), par, taps, f"{NAMES[kind]} {_hz(b['corner_hz'])} ({IF.TYPES[b['type']]}{order})"
    if kind in ("peaking", "notch", "lowshelf", "highshelf"):
        f0, q = b["freq_hz"], b["q"]
        if not MIN_FREQ_HZ <= f0 <= nyq:
            raise Refused(f"{name}: the frequency must lie between {MIN_FREQ_HZ:g} Hz and 0.45 times the sample rate "
                          f"({nyq:.0f} Hz)")
        if not MIN_Q <= q <= MAX_Q:
            raise Refused(f"{name}: Q must lie between {MIN_Q:g} and {MAX_Q:g}")
        g = b.get("gain_db", 0.0)
        if abs(g) > MAX_GAIN_DB:
            raise Refused(f"{name}: the gain must lie within +-{MAX_GAIN_DB:g} dB")
        row = cookbook(kind, f0, q, g, fs)
        text = f"{NAMES[kind]} {_hz(f0)}" + ("" if kind == "notch" else f", {_db(g)}") + f", Q {q:.3g}"
        return np.array([row]), np.zeros((0, 6)), None, text
    if kind == "graphic":
        bpo = b["bands_per_octave"]
        if bpo not in (1, 3):
            raise Refused(f"{name}: 1 or 3 bands per octave")
        centres, _ = graphic_centres(bpo)
        if len(b["gains_db"]) != len(centres):
            raise Refused(f"{name}: {len(centres)} gains are needed for {bpo} band{'s' if bpo > 1 else ''} per octave, "
                          f"{len(b['gains_db'])} were given")
        q = graphic_q(bpo)
        rows, out = [], []
        for fm, g in zip(centres, b["gains_db"]):
            if abs(g) > GRAPHIC_MAX_DB:
                raise Refused(f"{name}: the band at {_hz(fm)} is set to {g:g} dB; gains lie within "
                              f"+-{GRAPHIC_MAX_DB:g} dB")
            if g == 0.0:
                continue  # a band at 0 dB adds no section
            if fm >= nyq:
                out.append(_hz(fm))
                continue
            rows.append(cookbook("peaking", fm, q, g, fs))
        if out:
            problems.append(f"{name}: the band{'s' if len(out) > 1 else ''} at {', '.join(out)} "
                            f"{'lie' if len(out) > 1 else 'lies'} at or above 0.45 times the sample rate and "
                            f"{'are' if len(out) > 1 else 'is'} left out")
        bands = "octave" if bpo == 1 else "third-octave"
        set_ = sum(1 for g in b["gains_db"] if g != 0.0)
        return (np.array(rows) if rows else np.zeros((0, 6))), np.zeros((0, 6)), None, \
            f"graphic equaliser, {bands} bands ({set_} set)"
    # response
    lo, hi, _ = RESPONSE_TAPS
    n = b["taps"]
    if not (lo <= n <= hi and n % 2 == 1):
        raise Refused(f"{name}: the taps must be an odd number from {lo} to {hi}")
    pts = b["points"]
    if not 1 <= len(pts) <= RESPONSE_MAX_POINTS:
        raise Refused(f"{name}: 1 to {RESPONSE_MAX_POINTS} points are needed")
    fr = [p[0] for p in pts]
    if fr[0] <= 0 or any(b2 <= a2 for a2, b2 in zip(fr, fr[1:])):
        raise Refused(f"{name}: the frequencies must be above 0 Hz and rise from point to point")
    if any(abs(p[1]) > RESPONSE_MAX_DB for p in pts):
        raise Refused(f"{name}: the levels must lie within +-{RESPONSE_MAX_DB:g} dB")
    taps = response_fir(pts, n, fs)
    return np.zeros((0, 6)), np.zeros((0, 6)), taps, f"FIR from {len(pts)} point{'s' if len(pts) > 1 else ''}, {n} taps"


def design(blocks, fs):
    """{"ok", "problems", "summary", "blocks" (as stored), "fs", "sos" (serial rows), "par" (parallel rows), "taps",
    "sections", "parallel", "length", "delay_ms", "streaming_ok", "sos_block" (the block of each serial row),
    "par_block" (the parallel group's block, -1 for none)}. A refused design has ok False and the reason first among
    the problems; the other problems (graphic bands left out) do not stop it."""
    out = {"ok": False, "problems": [], "summary": "", "blocks": [], "fs": float(fs), "sos": np.zeros((0, 6)),
           "par": np.zeros((0, 6)), "taps": np.zeros(0), "sections": 0, "parallel": 0, "length": 0, "delay_ms": 0.0,
           "streaming_ok": True, "sos_block": [], "par_block": -1}
    try:
        blocks = normalize(blocks)
        out["blocks"] = blocks
        if not fs > 0:
            raise Refused("no sample rate")
        serial, par, fir, parts, notes = [], np.zeros((0, 6)), None, [], []
        owners, par_block = [], -1  # the block of each serial section, and of the parallel group
        for i, b in enumerate(blocks):
            if b["bypass"]:
                continue
            name = f"block {i + 1} ({NAMES[b['kind']]})"
            sos, p, taps, text = _block(b, i, fs, notes)
            parts.append(text)
            if len(p):
                if len(par):
                    raise Refused(f"{name}: a filter holds one step-invariant Bessel low-pass (one parallel group)")
                if len(p) > MAX_PARALLEL:
                    raise Refused(f"{name}: more than {MAX_PARALLEL} parallel sections")
                par = np.asarray(p, float)
                par_block = i
            if len(sos):
                serial.append(np.asarray(sos, float))
                owners.extend([i] * len(sos))
            if sum(len(s) for s in serial) + len(par) > MAX_SECTIONS:
                raise Refused(f"{name}: the filter would need more than {MAX_SECTIONS} sections")
            if taps is not None:
                fir = np.asarray(taps, float) if fir is None else np.convolve(fir, taps)
                if len(fir) > MAX_TAPS:
                    raise Refused(f"{name}: the FIR blocks together would need {len(fir)} taps, more than {MAX_TAPS}")
        sos = np.vstack(serial) if serial else np.zeros((0, 6))
        allrows = np.vstack([sos, par])
        if not np.all(np.isfinite(allrows)) or (fir is not None and not np.all(np.isfinite(fir))):
            raise Refused("the design is not finite")
        if len(allrows) and IF._max_pole(allrows) >= 1.0:
            raise Refused("the design is not stable")
        n = 0 if fir is None else len(fir)
        out.update(ok=True, sos=sos, par=par, taps=np.zeros(0) if fir is None else fir, sections=len(sos) + len(par),
                   parallel=len(par), length=n, delay_ms=1000.0 * (n - 1) / (2.0 * fs) if n else 0.0,
                   streaming_ok=n <= MAX_STREAMING_TAPS, sos_block=owners, par_block=par_block)
        out["problems"] = notes
        if parts:
            out["summary"] = "; ".join(parts)
        else:
            out["summary"] = "all blocks bypassed" if blocks else "no filter"
    except Refused as e:
        out["problems"] = [str(e)] + out["problems"]
        out["summary"] = "refused"
    return out


def active(d):
    """Whether a design filters at all: it has a section or a tap."""
    return d["ok"] and (d["sections"] > 0 or d["length"] > 0)


def rows(d):
    """The sections as the engine takes them (code 93): b0, b1, b2, a1, a2, the serial ones first, the parallel group
    last (code 95 says how many of the last are parallel)."""
    return [tuple(float(v) for v in (s[0], s[1], s[2], s[4], s[5])) for s in list(d["sos"]) + list(d["par"])]


def _section_roots(row):
    """The zeros and poles in the z-plane of one section (b0 b1 b2 1 a1 a2): the roots of b0 z^2 + b1 z + b2 and of
    z^2 + a1 z + a2, both one degree lower for a first-order section (b2 = a2 = 0), so that no root at z = 0 appears
    that would cancel. A numerator of lower degree (b0 = 0, the step-invariant terms) has its other zeros at infinity."""
    b = [float(row[0]), float(row[1]), float(row[2])]
    a = [1.0, float(row[4]), float(row[5])]
    if b[2] == 0.0 and a[2] == 0.0:
        b, a = b[:2], a[:2]
    nz = np.trim_zeros(np.asarray(b), "f")
    return (np.roots(nz) if len(nz) > 1 else np.zeros(0, complex)), np.roots(a)


ORIGIN = 1e-12  # |z| at or below which a root counts as z = 0


def _natural(r, fs):
    """For the z-plane root r, s = sigma + j omega = fs ln r (framework_plan.md, Eq. 99): the natural frequency
    f_n = |s| / 2 pi (Hz); Q = |s| / (-2 sigma) for a complex root left of the frequency axis, None otherwise; and
    whether s is real (a plain decay, z real and positive), for which f_n = |sigma| / 2 pi is its corner."""
    s = fs * np.log(complex(r))
    fn = abs(s) / (2.0 * np.pi)
    real = abs(s.imag) <= 1e-9 * max(abs(s), 1e-12)
    q = abs(s) / (-2.0 * s.real) if not real and s.real < -1e-12 * max(abs(s), 1.0) else None
    return float(fn), (None if q is None else float(q)), bool(real)


def _group(items, fs):
    """The roots with Im >= 0 (each conjugate pair once) as {"f": f_n (Hz), "q": Q or None, "real": s real, "n":
    count}, equal ones counted together."""
    out = []
    for r in items:
        if r.imag < -1e-12 * max(abs(r), 1e-300) or abs(r) <= ORIGIN:  # z = 0 has no image in the s-plane
            continue
        fn, q, real = _natural(r, fs)
        for e in out:
            if abs(e["f"] - fn) <= 1e-9 * max(fn, 1e-9) + 1e-12 and e["real"] == real and \
                    (e["q"] is None) == (q is None) and (q is None or abs(e["q"] - q) <= 1e-9 * q):
                e["n"] += 1
                break
        else:
            out.append({"f": fn, "q": q, "real": real, "n": 1})
    return out


def roots(d):
    """The poles and zeros of a design for the editor's map (framework_plan.md, Section 32.6): {"poles", "zeros"} as
    [re, im, block] of z, each serial section's from its own numerator and denominator, the parallel group's poles
    from its sections' denominators (the zeros of their sum are not computed, Section 27.3, so "parallel_zeros" is
    true when they are left out); the FIR's L - 1 zeros are counted ("fir_zeros") but not listed; and "blocks", per
    block that has roots, {block, kind, poles, zeros}, each a list of {f, q, real, n} (_group) for the roots with
    Im >= 0 (framework_plan.md, Eq. 99)."""
    fs = d["fs"]
    poles, zeros, per = [], [], {}

    def take(blk, zr, pr):
        e = per.setdefault(blk, {"z": [], "p": []})
        for r in zr:
            zeros.append([float(r.real), float(r.imag), int(blk)])
            e["z"].append(r)
        for r in pr:
            poles.append([float(r.real), float(r.imag), int(blk)])
            e["p"].append(r)

    for row, blk in zip(d["sos"], d.get("sos_block", [])):
        zr, pr = _section_roots(row)
        take(blk, zr, pr)
    for row in d["par"]:
        take(d.get("par_block", -1), [], _section_roots(row)[1])
    # SciPy pairs an odd-order filter's roots so that one section has two zeros and one pole and another one zero and
    # two poles; each then carries a root at z = 0 that the other cancels. A block's roots at the origin cancel in pairs.
    for blk, e in per.items():
        k = min(sum(abs(r) <= ORIGIN for r in e["z"]), sum(abs(r) <= ORIGIN for r in e["p"]))
        for key, flat in (("z", zeros), ("p", poles)):
            left = k
            kept = []
            for r in e[key]:
                if left and abs(r) <= ORIGIN:
                    left -= 1
                else:
                    kept.append(r)
            e[key] = kept
            left = k
            for i in range(len(flat) - 1, -1, -1):
                if left and flat[i][2] == blk and abs(complex(flat[i][0], flat[i][1])) <= ORIGIN:
                    del flat[i]
                    left -= 1
    blocks = []
    for blk in sorted(per):
        kind = d["blocks"][blk]["kind"] if 0 <= blk < len(d["blocks"]) else ""
        blocks.append({"block": int(blk), "kind": kind, "poles": _group(per[blk]["p"], fs),
                       "zeros": _group(per[blk]["z"], fs)})
    return {"poles": poles, "zeros": zeros, "fir_zeros": max(0, int(d["length"]) - 1),
            "parallel_zeros": bool(len(d["par"])), "blocks": blocks}


def tap_groups(d):
    """The FIR's taps in groups of eight for code 94: (index of the first, eight values, zeros past the end)."""
    t = np.asarray(d["taps"], float)
    out = []
    for i in range(0, len(t), TAPS_PER_COMMAND):
        chunk = list(t[i:i + TAPS_PER_COMMAND]) + [0.0] * max(0, i + TAPS_PER_COMMAND - len(t))
        out.append((i, tuple(float(v) for v in chunk)))
    return out


def _section_terms(row, z1):
    """B, A and their derivatives with respect to omega at e^{i omega} = 1 / z1 (z1 = e^{-i omega})."""
    b0, b1, b2, _, a1, a2 = row
    z2 = z1 * z1
    B = b0 + b1 * z1 + b2 * z2
    A = 1.0 + a1 * z1 + a2 * z2
    dB = -1j * (b1 * z1 + 2.0 * b2 * z2)
    dA = -1j * (a1 * z1 + 2.0 * a2 * z2)
    return B, A, dB, dA


def response(d, f):
    """The complex response H(f) of a design (sections, parallel group, FIR) at the frequencies f in Hz."""
    f = np.asarray(f, dtype=float)
    z1 = np.exp(-2j * np.pi * f / d["fs"])
    h = np.ones(f.shape, dtype=complex)
    for row in d["sos"]:
        B, A, _, _ = _section_terms(row, z1)
        h = h * B / A
    if len(d["par"]):
        hp = np.zeros(f.shape, dtype=complex)
        for row in d["par"]:
            B, A, _, _ = _section_terms(row, z1)
            hp = hp + B / A
        h = h * hp
    if d["length"]:
        n = np.arange(d["length"])
        h = h * (np.exp(-2j * np.pi * np.outer(f / d["fs"], n)) @ d["taps"])
    return h


def _sig(x, digits=6):
    return [float(f"{v:.{digits}g}") if np.isfinite(v) else None for v in np.asarray(x, dtype=float)]


def _root_freqs(d):
    """The frequencies of the sections' complex zeros and poles (and of the parallel group's poles), from their angles
    in the z-plane, within the plots' span, 10 Hz to 0.45 fs. A notch's null, or a narrow peak or cut, lies between the
    log grid's points, 1.29 % apart at 600 points, and would show only partly; at its own frequency it shows in full
    (interfaces.md, Section 25.4). A real root lies at 0 or fs/2, outside the span."""
    fs = d["fs"]
    lo, hi = PLOT_F_MIN, MAX_FREQ_FS * fs
    polys = [(row[0], row[1], row[2]) for row in d["sos"]] + \
        [(1.0, row[4], row[5]) for row in list(d["sos"]) + list(d["par"])]
    out = []
    for c0, c1, c2 in polys:  # c0 z^2 + c1 z + c2 = 0, from c0 + c1 z^-1 + c2 z^-2
        disc = c1 * c1 - 4.0 * c0 * c2
        if c0 == 0.0 or disc >= 0.0:
            continue
        f = math.atan2(math.sqrt(-disc) / (2.0 * abs(c0)), -c1 / (2.0 * c0)) * fs / (2.0 * math.pi)
        if lo < f < hi:
            out.append(f)
    return out


def plot_grid(d, points=PLOT_POINTS):
    """The plots' frequencies: a log grid from 10 Hz to 0.45 fs with the frequencies of the roots added (_root_freqs),
    in rising order, a point closer than 1e-9 of its frequency to the one below it left out."""
    fs = d["fs"]
    f = np.sort(np.concatenate([np.logspace(math.log10(PLOT_F_MIN), math.log10(MAX_FREQ_FS * fs), points),
                                np.asarray(_root_freqs(d), dtype=float)]))
    return f[np.concatenate([[True], np.diff(f) > 1e-9 * f[1:]])]


def plots(d, points=PLOT_POINTS):
    """{f, mag_db, phase_deg, gd_ms} on the log grid from 10 Hz to 0.45 fs with the roots' frequencies (plot_grid). The
    FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would otherwise turn by 360 degrees every
    1/delay hertz and hide the rest; it stays in the group delay, which is the sections' (from their derivatives) plus
    that delay. At a point on a section's zero (its numerator within 1e-9 of its coefficients' sum of magnitudes, a
    notch's null) the level is the floor, -300 dB, and the phase and the group delay are not defined (None); the phase
    is unwrapped over the other points."""
    fs = d["fs"]
    f = plot_grid(d, points)
    z1 = np.exp(-2j * np.pi * f / fs)
    h = np.ones(f.shape, dtype=complex)
    gd = np.zeros(f.shape)  # samples
    null = np.zeros(f.shape, dtype=bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        for row in d["sos"]:
            B, A, dB, dA = _section_terms(row, z1)
            on = np.abs(B) <= 1e-9 * (abs(row[0]) + abs(row[1]) + abs(row[2]))
            null |= on
            h = h * B / A
            gd = gd - np.imag(np.where(on, 0.0, dB / B) - dA / A)
        if len(d["par"]):
            hp = np.zeros(f.shape, dtype=complex)
            dhp = np.zeros(f.shape, dtype=complex)
            for row in d["par"]:
                B, A, dB, dA = _section_terms(row, z1)
                hp = hp + B / A
                dhp = dhp + (dB * A - B * dA) / (A * A)
            h = h * hp
            gd = gd - np.imag(dhp / hp)
        if d["length"]:
            # the symmetric FIR is its real amplitude times the pure delay c = (L - 1)/2 samples
            c = (d["length"] - 1) / 2.0
            amp = np.cos(2.0 * np.pi * np.outer(f / fs, np.arange(d["length"]) - c)) @ d["taps"]
            h = h * amp
            gd = gd + c
        mag = 20.0 * np.log10(np.maximum(np.abs(h), 1e-15))
    mag[null] = 20.0 * math.log10(1e-15)
    gd[null] = np.nan
    ph = np.full(f.shape, np.nan)
    keep = ~null
    ph[keep] = np.unwrap(np.angle(h[keep]))
    # the branch that puts the passband (the largest gain on the grid) within +-180 degrees
    i_ref = int(np.argmax(np.where(keep, np.abs(h), -1.0)))
    ph = ph - 2.0 * np.pi * np.round(ph[i_ref] / (2.0 * np.pi))
    return {"f": _sig(f), "mag_db": _sig(mag), "phase_deg": _sig(np.degrees(ph)), "gd_ms": _sig(gd / fs * 1000.0)}
