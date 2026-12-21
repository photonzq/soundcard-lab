"""The curve fit as built (framework_plan.md, Section 111.14) in Python: the reference that the gateway's C++ fit
(gateway/src/pz_fit.cpp) is checked against by gateway/checks/pzfit_check.cpp. Writes
gateway/checks/data/pzfit_reference.json with the plan's responses A to E (pz_fit_candidates.py, the same seed), test
matrices with numpy's eigenvalues, the reweighted fit of each response at its own orders, and the whole fit for a
series of settings with what it must return (the climb, the orders, the poles and zeros, the gain, the delay, the
residual).

The fit, step by step as pz_fit.cpp takes it (each function here has its namesake there):
  1. the region: the points with f > 0, a finite and non-zero response, and f within the region's ends, ascending;
  2. each point's noise from its SNR (Eq. 459): sigma = |H| max(10^(-SNR/20), floor, 1e-15), the floor 3e-3 by
     default (Section 118.5, O1); a point without an SNR
     takes the median of the others' relative noise; with no SNR at all the floor alone, or no noise when it is 0
     (then Max Order and the cancellation are refused);
  3. the fit's weights: 1/sigma^2 ("snr"), 1 ("uniform") or 1/|H|^2 ("relative");
  4. fixed poles and zeros (each complex one standing for its pair) divided out of the data, the weights multiplied by
     |F|^2; the table holds 20 poles and 20 zeros at most, the fixed ones included;
  5. the delay: none, entered, or fitted (the default), its starts minus the slope of the unwrapped phase of H/F
     against 2 pi f over the region's top octave (Eq. 460), over the octave below it, and 0, each once; steps 8 and 9
     run from each start and the fit kept is a good one before one that is not, among the good ones the fewer free
     roots, then the lower score, among the others the lower score (the plan's Section 118.5, O2);
  6. each fit at free orders P and Z: Levy's problem in polynomials orthonormal over the data (the points mirrored to
     -f), reweighted by 1/|D_prev|^2 until no pole moves by 1e-9 of its modulus, 30 passes at most (Eqs. 450 to 453;
     pz_fit_candidates.fit_rfp, with the confederate matrix real); then the maximum-likelihood refinement (Eq. 454) of
     the free roots and of a fitted delay, the gain eliminated (its weighted least-squares value for each set of
     roots), the roots in units of f_s (the geometric mean of the region's ends) within +-1e4 (the pairs' imaginary
     parts from 0); with stable poles (the default, Section 118.5, O3) the reweighted fit's poles on the right moved
     to their mirror images first and every free pole's real part bounded at 0 (a start's poles flipped too);
     by scipy.optimize.least_squares on the path that the gateway's lsq_trf ports (method trf,
     jac 2-point, x_scale 1, ftol = xtol = gtol = 1e-8, at most 100 evaluations); when the reweighted fit is not good
     (or cannot be judged), a second refinement from the largest peak of H/F (a pair at its frequency, Q from the
     points within 3 dB around it, at least 0.6, the other poles real and spread over the region), the better kept:
     in Fixed Order, and for the fit that ends a Max Order climb without a good fit (way (b) of the plan's Section
     111.15, the user's choice; SECOND_START = "every" gives way (a), every fit of the climb, for Figure 356);
  7. the test: chi2/nu over 1 + k sqrt(2/nu) (Eq. 456) or (V0 / (S0 R))^2 with the fit's weights (Eq. 457);
  8. Max Order: orders (1, 1), then one more of each until a fit is good, each bound held once reached, the climb
     stopped where a fit would have as many parameters as the data have real values; no good fit: the closest kept; a
     good fit: one zero fewer at a time, each fitted again, while it stays good; then the pole-zero pairs whose removal
     keeps the fit good cancelled (the pair of least harm first, the gain fitted again) and the fit refined again;
  9. Fixed Order: the fit at the orders given, the pairs cancelled on request;
 10. Refine (settings "start": the free roots to start from and a fitted delay's start): the refinement alone at the
     start's orders, with no reweighted fit, no climb and no second start.

Run:  python pzfit_reference.py      (writes the JSON)
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pz_fit_candidates as pc  # noqa: E402  (the plan's responses and the routines of Section 111's comparison)

REPO = HERE.parents[3]
OUT = REPO / "gateway" / "checks" / "data" / "pzfit_reference.json"

SK_PASSES = 30      # the reweighting's passes at most (pz_fit_candidates.FITTERS["rfp-sk"])
SK_MOVED = 1e-9     # ... until no pole moves by more than this part of its modulus (fit_rfp's tol)
LEAD_TOL = 1e-10    # a leading coefficient below this part of the norm lowers the degree (basis_roots' tol)
BOUND = 1e4         # the refinement's bounds, in units of f_s (roots) and 1/f_s (the delay)
MAX_NFEV = 100      # the refinement's evaluations at most
REL_MIN = 1e-15     # a point's relative noise at least this
PEAK_Q_MIN = 0.6    # the peak start's Q at least this (pz_fit_candidates.peak_start)
MAX_ORDER = 20      # poles and zeros at most in a table (D3)
SECOND_START = "end"  # "end": way (b), the gateway's; "every": way (a), the second start at every fit of the climb


# ---- roots -----------------------------------------------------------------------------------------------------------
def canon(r):
    """clean_conj, then the real roots and the pairs ordered by modulus (then real part), each pair upper then lower."""
    units = [x for x in pc.clean_conj(r) if x.imag >= 0.0]
    units.sort(key=lambda x: (abs(x), x.real))
    out = []
    for x in units:
        out.append(x)
        if x.imag > 0.0:
            out.append(x.conjugate())
    return out


def pack(roots, scale):
    vals, kinds = [], []
    for r in canon(roots):
        if r.imag == 0.0:
            vals.append(r.real / scale)
            kinds.append(0)
        elif r.imag > 0.0:
            vals += [r.real / scale, r.imag / scale]
            kinds.append(1)
    return vals, kinds


def unpack(vals, kinds, scale):
    out, i = [], 0
    for kd in kinds:
        if kd == 0:
            out.append(complex(vals[i] * scale, 0.0))
            i += 1
        else:
            re, im = vals[i] * scale, vals[i + 1] * scale
            out += [complex(re, im), complex(re, -im)]
            i += 2
    return out, i


def expand_compact(lst):
    """[real, imaginary] pairs, a complex one standing for its pair, as the full list (the gateway's pz_expand)."""
    out = []
    for re, im in lst:
        if im == 0.0:
            out.append(complex(re, 0.0))
        else:
            out += [complex(re, abs(im)), complex(re, -abs(im))]
    return out


def gain_of(h, q, w):
    return float(np.sum(w * np.real(np.conj(q) * h)) / np.sum(w * np.abs(q) ** 2))


# ---- the reweighted orthonormal fit ----------------------------------------------------------------------------------
class FitError(Exception):
    pass


def basis_roots(H, c):
    """pz_fit_candidates.basis_roots with the confederate matrix kept real (as the gateway's real QR takes it)."""
    c = np.asarray(c, float)
    n = len(c) - 1
    nc = float(np.linalg.norm(c))
    while n > 0 and abs(c[n]) < LEAD_TOL * nc:
        n -= 1
    if n == 0:
        return []
    M = H[:n, :n] - np.outer(c[:n], H[n, :n]) / c[n]
    return list(np.linalg.eigvals(M))


def linear_fit(f, h, w, n_poles, n_zeros):
    """pz_fit_candidates.fit_rfp with 30 passes, the weights w given, the roots in hertz grouped by canon()."""
    fs = math.sqrt(float(np.min(f)) * float(np.max(f)))
    x = 1j * f / fs
    xm = np.concatenate([x, np.conj(x)])
    hm = np.concatenate([h, np.conj(h)])
    wm = np.concatenate([w, w])
    lw = np.zeros(len(xm))
    prev = None
    zeros = poles = []
    used = 0
    for it in range(SK_PASSES):
        used = it + 1
        sw = np.sqrt(wm) * np.exp(-(lw - np.mean(lw)))
        with np.errstate(divide="ignore", invalid="ignore"):
            QN, HN = pc.arnoldi(xm, sw.astype(complex), n_zeros)
            QD, HD = pc.arnoldi(xm, sw * hm, n_poles)
        if not (np.all(np.isfinite(QN)) and np.all(np.isfinite(QD))):
            raise FitError("the orthonormal basis broke down")
        C = QN.conj().T @ QD
        A = QD - QN @ C
        Ar = np.vstack([A.real, A.imag])
        _, _, vt = np.linalg.svd(Ar, full_matrices=False)
        d = vt[-1]
        c = np.real(C @ d)
        zeros = pc.clean_conj(basis_roots(np.real(HN), c)) if n_zeros > 0 else []
        poles = pc.clean_conj(basis_roots(np.real(HD), d)) if n_poles > 0 else []
        lw = pc.log_abs_poly(xm, poles)
        if not poles:
            break
        if prev is not None and len(poles) == len(prev):
            moved = max(min(abs(p - q) for q in prev) / max(abs(p), 1e-300) for p in poles)
            if moved < SK_MOVED:
                break
        prev = poles
    zeros = canon([z * fs for z in zeros])
    poles = canon([p * fs for p in poles])
    k = gain_of(h, pc.eval_pz(f, 1.0, zeros, poles), w)
    return dict(zeros=zeros, poles=poles, k=k, passes=used)


# ---- the data, the model and the tests -------------------------------------------------------------------------------
def flipped(roots):
    """Each root moved to the left half-plane: its real part's sign made negative, its imaginary part kept. This is the
    mirror image of a root on the right, as vector fitting moves an unstable pole: B. Gustavsen, A. Semlyen, "Rational
    approximation of frequency domain responses by vector fitting", IEEE Transactions on Power Delivery 14(3),
    1052-1061 (1999), https://doi.org/10.1109/61.772353, Section 2, the end of Stage #1 (pole identification), the
    paragraph after Eq. (8), p. 1053 (framework_plan.md, reference MP3)."""
    return [complex(-abs(r.real), r.imag) for r in roots]


class Data:
    pass


class Fit:
    def __init__(self, zeros, poles, k, t, score, n_par):
        self.zeros, self.poles, self.k, self.t, self.score, self.n_par = zeros, poles, k, t, score, n_par
        self.lin_zeros, self.lin_score, self.p = [], math.nan, 0  # the reweighted fit it started from


def shape(D, zeros, poles, t):
    return pc.eval_pz(D.f, 1.0, list(D.fz) + list(zeros), list(D.fp) + list(poles), t)


def score_of(D, zeros, poles, k, t, n_par):
    if D.sigma is None:
        return math.nan
    q = shape(D, zeros, poles, t)
    if D.test == "hp":
        e = np.abs(k * q - D.h)
        a = np.abs(D.h)
        num, den = float(np.sum(D.w * e * e)), float(np.sum(D.w * a * a))
        ns = float(np.sum(D.w * D.sigma * D.sigma))
        x = math.sqrt(num / den) / (D.s0 * math.sqrt(ns / den))
        return x * x
    nu = 2 * len(D.f) - n_par
    e = np.abs(D.h - k * q)
    chi = 2.0 * float(np.sum(e * e / (D.sigma * D.sigma))) / nu
    return chi / (1.0 + D.k * math.sqrt(2.0 / nu))


def objective(D, fit):
    e = np.abs(D.h - fit.k * shape(D, fit.zeros, fit.poles, fit.t))
    return float(np.sum(D.w * e * e))


# ---- the refinement, the peak start, one fit -------------------------------------------------------------------------
def refine(D, zeros0, poles0, t0, n_par):
    zv, zk = pack(zeros0, D.fs)
    pv, pk = pack(flipped(poles0) if D.stable else poles0, D.fs)
    x0 = zv + pv + ([t0 * D.fs] if D.fit_t else [])
    lb, ub = [], []
    for kinds in (zk, pk):
        for kd in kinds:
            lb.append(-BOUND)
            ub.append(0.0 if D.stable and kinds is pk else BOUND)
            if kd:
                lb.append(0.0)
                ub.append(BOUND)
    if D.fit_t:
        lb.append(-BOUND)
        ub.append(BOUND)
    sw = np.sqrt(D.w)

    def roots(x):
        zz, nz = unpack(x, zk, D.fs)
        pp, npl = unpack(x[nz:], pk, D.fs)
        t = x[nz + npl] / D.fs if D.fit_t else t0
        return zz, pp, t

    def res(x):
        zz, pp, t = roots(x)
        q = shape(D, zz, pp, t)
        k = gain_of(D.h, q, D.w)
        r = sw * (D.h - k * q)
        return np.concatenate([r.real, r.imag])

    def jac(x):
        """g = d ln q / dx per parameter; dK = (dN D - N dD) / D^2; d(sqrt(w)(H - K q)) = -sqrt(w) (dK + K g) q."""
        zz, pp, t = roots(x)
        q = shape(D, zz, pp, t)
        num = float(np.sum(D.w * np.real(np.conj(q) * D.h)))
        den = float(np.sum(D.w * np.abs(q) ** 2))
        k = num / den
        s = 1j * D.f
        cols = []
        for e, kinds, rts in ((1.0, zk, zz), (-1.0, pk, pp)):
            i = 0
            for kd in kinds:
                if kd == 0:
                    cols.append(-e * D.fs / (s - rts[i]))
                    i += 1
                else:
                    a1, a2 = 1.0 / (s - rts[i]), 1.0 / (s - rts[i + 1])
                    cols.append(-e * D.fs * (a1 + a2))
                    cols.append(e * D.fs * 1j * (a2 - a1))
                    i += 2
        if D.fit_t:
            cols.append(-2j * math.pi * D.f / D.fs)
        m = D.f.size
        J = np.empty((2 * m, len(cols)))
        for j, g in enumerate(cols):
            dnum = float(np.sum(D.w * np.real(np.conj(q * g) * D.h)))
            dden = float(np.sum(2.0 * D.w * np.abs(q) ** 2 * np.real(g)))
            dk = (dnum * den - num * dden) / (den * den)
            de = -sw * (dk * q + k * q * g)
            J[:m, j] = de.real
            J[m:, j] = de.imag
        return J

    x = np.clip(np.array(x0, float), lb, ub) if x0 else np.zeros(0)
    if x.size:
        try:
            x = least_squares(res, x, bounds=(lb, ub), method="trf", jac=jac, x_scale=1.0, ftol=1e-8,
                              xtol=1e-8, gtol=1e-8, max_nfev=MAX_NFEV, loss="linear", tr_solver="exact").x
        except ValueError:  # residuals not finite at the start: the start kept, as lsq_trf refuses it
            pass
    zz, pp, t = roots(list(x))
    k = gain_of(D.h, shape(D, zz, pp, t), D.w)
    return Fit(zz, pp, k, t, score_of(D, zz, pp, k, t, n_par), n_par)


def peak_start(f, h, n_poles):
    a = np.abs(h)
    ip = int(np.argmax(a))
    half = a[ip] / math.sqrt(2.0)
    lo = hi = ip
    while lo > 0 and a[lo - 1] >= half:
        lo -= 1
    while hi + 1 < len(f) and a[hi + 1] >= half:
        hi += 1
    ia, ib = max(ip - 1, 0), min(len(f) - 1, ip + 1)
    width = max(float(f[hi] - f[lo]), float(f[ib] - f[ia]) / 2.0)
    poles = pc.pair(float(f[ip]), max(PEAK_Q_MIN, float(f[ip]) / width))
    n_real = n_poles - 2
    for j in range(n_real):
        x = f[0] if n_real == 1 else f[0] * (f[-1] / f[0]) ** (j / (n_real - 1))
        poles.append(complex(-float(x), 0.0))
    return poles


def better(D, b, a):
    if a is None:
        return b is not None
    if b is None:
        return False
    if D.sigma is not None:
        return b.score < a.score
    return objective(D, b) < objective(D, a)


def second_start(D, ft, t0):
    """The refinement again from the largest peak when the reweighted fit ft started from is not good (or cannot be
    judged), the better of the two kept."""
    if ft is None or ft.lin_score <= 1.0 or ft.p < 2:
        return ft
    hw = D.h * np.exp(2j * math.pi * D.f * t0) / D.big_f
    alt = refine(D, ft.lin_zeros, peak_start(D.f, hw, ft.p), t0, ft.n_par)
    alt.lin_zeros, alt.lin_score, alt.p = ft.lin_zeros, ft.lin_score, ft.p
    return alt if better(D, alt, ft) else ft


def fit_once(D, p, z, t0, second):
    hw = D.h * np.exp(2j * math.pi * D.f * t0) / D.big_f
    ww = D.w * np.abs(D.big_f) ** 2
    n_par = 1 + p + z + (1 if D.fit_t else 0)
    try:
        lin = linear_fit(D.f, hw, ww, p, z)
    except (FitError, np.linalg.LinAlgError):
        return None
    if D.stable:
        lin["poles"] = canon(flipped(lin["poles"]))  # its poles on the right moved to their mirror images
    q = shape(D, lin["zeros"], lin["poles"], t0)
    lin_score = score_of(D, lin["zeros"], lin["poles"], gain_of(D.h, q, D.w), t0, n_par)
    best = refine(D, lin["zeros"], lin["poles"], t0, n_par)
    best.lin_zeros, best.lin_score, best.p = lin["zeros"], lin_score, p
    return second_start(D, best, t0) if second else best


def cancel_pairs(D, fit):
    zs, ps = canon(fit.zeros), canon(fit.poles)
    n_cancel = 0
    while True:
        best = None
        for p in ps:
            if p.imag < 0.0:
                continue
            real_p = p.imag == 0.0
            zb, db = None, math.inf
            for z in zs:
                if z.imag < 0.0 or (z.imag == 0.0) != real_p:
                    continue
                dz = abs(z - p)
                if zb is None or dz < db:
                    zb, db = z, dz
            if zb is None:
                continue
            zs2, ps2 = pc.drop_root(zs, zb), pc.drop_root(ps, p)
            k2 = gain_of(D.h, shape(D, zs2, ps2, fit.t), D.w)
            n2 = 1 + len(zs2) + len(ps2) + (1 if D.fit_t else 0)
            sc = score_of(D, zs2, ps2, k2, fit.t, n2)
            if sc <= 1.0 and (best is None or sc < best[0]):
                best = (sc, zs2, ps2, 1 if real_p else 2)
        if best is None:
            break
        _, zs, ps, n = best
        n_cancel += n
    if n_cancel == 0:
        return fit, 0
    n_par = 1 + len(zs) + len(ps) + (1 if D.fit_t else 0)
    return refine(D, zs, ps, fit.t, n_par), n_cancel


def slope_start(f, up, lo, hi):
    """Eq. 460 over a band of the region: minus the slope of the unwrapped phase up against 2 pi f over the points
    from lo to hi times the region's top (hi 1 taking the top in); None with fewer than 3 points there."""
    band = (f >= f[-1] * lo) & ((f < f[-1] * hi) if hi < 1.0 else np.ones(f.size, bool))
    if np.count_nonzero(band) < 3:
        return None
    x, y = 2.0 * math.pi * f[band], up[band]
    dx = x - np.mean(x)
    sxx = float(np.sum(dx * dx))
    return -float(np.sum(dx * (y - np.mean(y)))) / sxx if sxx > 0 else 0.0


def delay_starts(f, h):
    """A fitted delay's starts (the plan's Section 118.5, O2): Eq. 460 over the region's top octave, over the octave
    below it, and 0, each once; a whole fit is made from each and the best kept (fit's rank)."""
    up = np.unwrap(np.angle(h))
    out = []
    for t in (slope_start(f, up, 0.5, 1.0), slope_start(f, up, 0.25, 0.5), 0.0):
        if t is not None and all(t != u for u in out):
            out.append(t)
    return out


# ---- the fit ---------------------------------------------------------------------------------------------------------
def fit(f_in, h_in, snr_in, s):
    f_in = np.asarray(f_in, float)
    h_in = np.asarray(h_in, complex)
    snr_in = np.full(f_in.size, np.nan) if snr_in is None else np.asarray(snr_in, float)
    keep = (f_in > 0) & np.isfinite(f_in) & np.isfinite(h_in.real) & np.isfinite(h_in.imag) & (np.abs(h_in) > 0)
    keep &= (f_in >= s.get("f_lo", 0.0)) & (f_in <= s.get("f_hi", math.inf))
    idx = np.nonzero(keep)[0]
    idx = idx[np.argsort(f_in[idx], kind="stable")]
    if idx.size < 2:
        return {"ok": False, "error": "fewer than 2 points in the region"}
    D = Data()
    D.f, D.h, snr = f_in[idx], h_in[idx], snr_in[idx]
    D.test, D.k, D.s0 = s.get("test", "chi2"), float(s.get("k", 3.0)), float(s.get("s0", 2.0))
    rel = np.where(np.isfinite(snr), 10.0 ** (-snr / 20.0), np.nan)
    floor = float(s.get("floor", 3e-3))
    rmin = max(floor, REL_MIN)
    known = rel[np.isfinite(rel)]
    if known.size:
        rel = np.where(np.isfinite(rel), rel, np.median(known))
        D.sigma = np.abs(D.h) * np.maximum(rel, rmin)
    elif floor > 0:
        D.sigma = np.abs(D.h) * rmin
    else:
        D.sigma = None
    kind = s.get("weights", "snr")
    if kind == "snr" and D.sigma is not None:
        D.w = 1.0 / (D.sigma * D.sigma)
    elif kind == "relative":
        D.w = 1.0 / np.abs(D.h) ** 2
    else:
        D.w = np.ones(D.f.size)
    D.fs = math.sqrt(float(D.f[0]) * float(D.f[-1]))
    fixed = {}
    for key in ("fixed_zeros", "fixed_poles"):
        full = []
        for re, im in s.get(key, []):
            full.append(complex(re, im))
            if im != 0.0:
                full.append(complex(re, -im))
        fixed[key] = canon(full)
    D.fz, D.fp = fixed["fixed_zeros"], fixed["fixed_poles"]
    p_max = min(int(s.get("poles", 20)), MAX_ORDER - len(D.fp))
    z_max = min(int(s.get("zeros", 20)), MAX_ORDER - len(D.fz))
    D.big_f = pc.eval_pz(D.f, 1.0, D.fz, D.fp)
    D.fit_t = s.get("delay_mode", "fitted") == "fitted"
    D.stable = bool(s.get("stable", True))
    t0 = 0.0
    starts = []
    if s.get("delay_mode", "fitted") == "entered":
        t0 = float(s.get("delay", 0.0))
    elif D.fit_t:
        starts = delay_starts(D.f, D.h / D.big_f)
        t0 = starts[0]
    if not starts:
        starts = [t0]
    max_order = s.get("mode", "max") == "max"
    start = s.get("start")
    if start is None and (max_order or s.get("cancel")) and D.sigma is None:
        return {"ok": False, "error": "no noise"}
    m = D.f.size
    steps = []

    def too_many(p, z):
        return 1 + p + z + (1 if D.fit_t else 0) >= 2 * m

    def record(p, z, ft):
        steps.append([p, z, ft.score if ft is not None else math.inf])

    def score_or_inf(ft):
        return ft.score if ft is not None and not math.isnan(ft.score) else math.inf

    n_cancel = 0
    every = SECOND_START == "every"
    if start is not None:
        zs, ps = expand_compact(start.get("zeros", [])), expand_compact(start.get("poles", []))
        p, z = len(ps), len(zs)
        if p + len(D.fp) > MAX_ORDER or z + len(D.fz) > MAX_ORDER or too_many(p, z):
            return {"ok": False, "error": "the table's roots"}
        ts = float(start.get("delay", 0.0)) if D.fit_t else t0
        kept = refine(D, zs, ps, ts, 1 + p + z + (1 if D.fit_t else 0))
        record(p, z, kept)
        why = "refined"
    else:
        pf, zf = int(s.get("poles", 20)), int(s.get("zeros", 20))  # Fixed Order's orders
        if not max_order and (pf > p_max or zf > z_max or too_many(pf, zf)):
            return {"ok": False, "error": "the orders given"}

        def from_start(t0):
            """One whole fit from the delay's start t0: Max Order's climb or Fixed Order; (kept, why, n_cancel), or
            (None, error, 0)."""
            n_cancel = 0
            if max_order:
                p, z = min(1, p_max), min(1, z_max)
                best, best_p, best_z, good, why = None, 0, 0, False, "bounds"
                while True:
                    if too_many(p, z):
                        why = "points"
                        break
                    cur = fit_once(D, p, z, t0, every)
                    record(p, z, cur)
                    if cur is not None and (best is None or score_or_inf(cur) < score_or_inf(best)):
                        best, best_p, best_z = cur, p, z
                    if cur is not None and cur.score <= 1.0:
                        good = True
                        break
                    if p >= p_max and z >= z_max:
                        break
                    p, z = min(p + 1, p_max), min(z + 1, z_max)
                if best is None:
                    return None, "no fit could be made", 0
                if not good and not every:  # the fit ending a climb without a good fit takes the second start (b)
                    best = second_start(D, best, t0)
                    good = best.score <= 1.0
                kept = best
                if good:
                    zt = best_z - 1
                    while zt >= 0:
                        cand = fit_once(D, best_p, zt, t0, every)
                        record(best_p, zt, cand)
                        if cand is None or not (cand.score <= 1.0):
                            break
                        kept = cand
                        zt -= 1
                    kept, n_cancel = cancel_pairs(D, kept)
                    why = "good"
                return kept, why, n_cancel
            kept = fit_once(D, pf, zf, t0, True)
            record(pf, zf, kept)
            if kept is None:
                return None, "no fit could be made", 0
            if s.get("cancel"):
                kept, n_cancel = cancel_pairs(D, kept)
            return kept, "fixed", n_cancel

        def rank(ft):
            """Of the whole fits from the delay's starts (Section 118.5, O2): a good fit before one that is not, the
            fewer free roots first among the good ones, then the lower score; among the others the lower score;
            without noise the lower weighted residual. The first start wins a tie."""
            if D.sigma is None:
                return (1, 0, objective(D, ft))
            if ft.score <= 1.0:
                return (0, len(ft.zeros) + len(ft.poles), ft.score)
            return (1, 0, score_or_inf(ft))

        kept = None
        for ts in starts:
            cand, why_c, n_c = from_start(ts)
            if cand is None:
                error = why_c
                continue
            if kept is None or rank(cand) < rank(kept):
                kept, why, n_cancel = cand, why_c, n_c
        if kept is None:
            return {"ok": False, "error": error}
    q = shape(D, kept.zeros, kept.poles, kept.t)
    e = np.abs(D.h - kept.k * q)
    a = np.abs(D.h)
    out = {"ok": True, "why": why, "steps": [[a_, b_] for a_, b_, _ in steps],
           "scores": [c_ for _, _, c_ in steps], "cancelled": n_cancel, "gain": kept.k, "delay": kept.t,
           "free_poles": len(kept.poles), "free_zeros": len(kept.zeros), "points": int(m),
           "f_lo": float(D.f[0]), "f_hi": float(D.f[-1]),
           "es_db": 10.0 * math.log10(float(np.sum(e * e)) / float(np.sum(a * a)))}
    for side, fixed_r, free_r in (("zeros", D.fz, kept.zeros), ("poles", D.fp, kept.poles)):
        allr = [(r, True) for r in fixed_r] + [(r, False) for r in canon(free_r)]
        allr.sort(key=lambda e_: (abs(e_[0]), e_[0].real))
        compact = [(r, fx) for r, fx in allr if r.imag >= 0.0]
        out[side] = [[r.real, r.imag] for r, _ in compact]
        out[side[:-1] + "_fixed"] = [fx for _, fx in compact]
    if D.sigma is not None:
        out["chi2_nu"] = 2.0 * float(np.sum(e * e / (D.sigma * D.sigma))) / (2 * m - kept.n_par)
        out["score"] = kept.score
        out["ns_db"] = 10.0 * math.log10(float(np.sum(D.sigma * D.sigma)) / float(np.sum(a * a)))
    else:
        out["chi2_nu"] = out["score"] = out["ns_db"] = None
    return out


# ---- the reference data ----------------------------------------------------------------------------------------------
def snr_of(h, sig):
    return 20.0 * np.log10(np.abs(h) / sig)


def finite_or_null(v):
    """JSON has no NaN or infinity: such numbers are written as null (the check reads null as NaN)."""
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {k: finite_or_null(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [finite_or_null(x) for x in v]
    return v


def eig_matrices():
    """Test matrices for the eigenvalues, with numpy's (LAPACK dgeev) as the reference."""
    rng = np.random.default_rng(pc.RNG_SEED + 2)
    mats = []
    mats.append(("random 12 x 12", rng.standard_normal((12, 12))))
    a = rng.standard_normal((10, 10))
    dsc = 10.0 ** np.linspace(-6.0, 6.0, 10)
    mats.append(("random 10 x 10 scaled by 1e-6 to 1e6 (needs balancing)", (a * dsc[:, None]) / dsc[None, :]))
    b = np.triu(rng.standard_normal((6, 6)))
    b[2:5, 2:5] = rng.standard_normal((3, 3))
    mats.append(("block triangular 6 x 6 (eigenvalues isolated by balancing)", b))
    roots = [complex(-1, 2), complex(-1, -2), -3.0, complex(0.5, 0.5), complex(0.5, -0.5), 4.0]
    coef = np.real(np.poly(roots))
    comp = np.zeros((6, 6))
    comp[0, :] = -coef[1:] / coef[0]
    comp[1:, :-1] = np.eye(5)
    mats.append(("companion of roots -1 +- 2j, -3, 0.5 +- 0.5j, 4", comp))
    mats.append(("2 x 2 complex pair -1 +- 1j", np.array([[0.0, 1.0], [-2.0, -2.0]])))
    mats.append(("2 x 2 real", np.array([[1.0, 2.0], [3.0, 4.0]])))
    mats.append(("1 x 1", np.array([[3.5]])))
    mats.append(("Jordan block 3 x 3", np.array([[2.0, 1.0, 0.0], [0.0, 2.0, 1.0], [0.0, 0.0, 2.0]])))
    mats.append(("zero 3 x 3", np.zeros((3, 3))))
    mats.append(("random 20 x 20 upper Hessenberg", np.triu(rng.standard_normal((20, 20)), -1)))
    out = []
    for name, m in mats:
        ev = np.linalg.eigvals(m)
        out.append({"name": name, "n": int(m.shape[0]), "a": [float(v) for v in m.ravel()],
                    "re": [float(v) for v in np.real(ev)], "im": [float(v) for v in np.imag(ev)]})
    return out


def case_data(c):
    snr = snr_of(c["h"], c["sig"])
    return {"f": [float(v) for v in c["f"]], "re": [float(v) for v in np.real(c["h"])],
            "im": [float(v) for v in np.imag(c["h"])], "snr_db": [float(v) for v in snr]}


def linear_entry(name, cd, poles, zeros, delay):
    """The reweighted fit at given orders on a case's data with the delay entered, the weights from the SNR."""
    f = np.array(cd["f"])
    h = np.array(cd["re"]) + 1j * np.array(cd["im"])
    snr = np.array(cd["snr_db"])
    sigma = np.abs(h) * np.maximum(10.0 ** (-snr / 20.0), REL_MIN)
    w = 1.0 / (sigma * sigma)
    hw = h * np.exp(2j * math.pi * f * delay)
    lin = linear_fit(f, hw, w, poles, zeros)
    return {"case": name, "poles": poles, "zeros": zeros, "delay": delay,
            "expect": {"zeros": [[z.real, z.imag] for z in lin["zeros"]],
                       "poles": [[p.real, p.imag] for p in lin["poles"]], "k": lin["k"], "passes": lin["passes"]}}


def main():
    t_start = time.perf_counter()
    rng = np.random.default_rng(pc.RNG_SEED)
    ca, cb, cc, ce = pc.case_a(rng), pc.case_b(rng), pc.case_c(rng), pc.case_e(rng)
    cd = pc.case_d(np.random.default_rng(pc.RNG_SEED), False)
    cases = {"A": case_data(ca), "B": case_data(cb), "C": case_data(cc), "D": case_data(cd), "E": case_data(ce)}
    t_a = ca["delay"]
    linear = [linear_entry("A", cases["A"], 3, 1, t_a), linear_entry("B", cases["B"], 10, 9, 0.0),
              linear_entry("C", cases["C"], 8, 0, 0.0), linear_entry("E", cases["E"], 20, 19, 0.0)]
    # the runs of Section 111.15, with the poles free as they were then; the defaults of Section 118.5 below
    base = {"mode": "max", "poles": 20, "zeros": 20, "test": "chi2", "k": 3.0, "s0": 2.0, "weights": "snr",
            "floor": 0.0, "delay_mode": "none", "delay": 0.0, "stable": False}
    ent = dict(base, delay_mode="entered", delay=t_a)
    runs = [
        ("A, delay entered", "A", ent),
        ("A, delay fitted", "A", dict(base, delay_mode="fitted")),
        ("A, test of Eq. 457", "A", dict(ent, test="hp")),
        ("A, Fixed Order 6/6 with the cancellation", "A", dict(ent, mode="fixed", poles=6, zeros=6, cancel=True)),
        ("A, region 100 Hz to 10 kHz", "A", dict(ent, f_lo=100.0, f_hi=10000.0)),
        ("A, a fixed pole at -20 Hz", "A", dict(ent, fixed_poles=[[-20.0, 0.0]])),
        ("A, uniform weights, Fixed Order 3/1", "A", dict(ent, mode="fixed", poles=3, zeros=1, weights="uniform")),
        ("A, floor 2 %", "A", dict(ent, floor=0.02)),
        ("A, no SNR, Fixed Order 3/1", "A-nosnr", dict(ent, mode="fixed", poles=3, zeros=1)),
        ("B", "B", base),
        ("C", "C", base),
        ("A, relative weights, Fixed Order 3/1", "A", dict(ent, mode="fixed", poles=3, zeros=1, weights="relative")),
        ("D, Fixed Order 2/0", "D", dict(base, mode="fixed", poles=2, zeros=0)),
        ("E", "E", base),
        # the defaults of the plan's Section 118.5: the floor 3e-3, the delay fitted from three starts, stable poles
        ("A, the defaults", "A", {}),
        ("A, Fixed Order 3/1, the defaults otherwise", "A", {"mode": "fixed", "poles": 3, "zeros": 1}),
        ("A, an advance of 0.25 ms left (the delay entered as 0.5 ms), the poles free", "A",
         {"delay_mode": "entered", "delay": 2 * t_a, "stable": False}),
        ("A, the same advance with stable poles, Fixed Order 3/1", "A",
         {"mode": "fixed", "poles": 3, "zeros": 1, "delay_mode": "entered", "delay": 2 * t_a}),
        ("C, the defaults", "C", {}),
        ("C, the floor 0, the delay fitted from three starts, stable poles", "C", {"floor": 0.0}),
    ]
    fits = []
    # Runs whose climbs pass through ill-conditioned fits (a start far from the delay, or a response that leads its
    # delay with the poles free): their steps' scores far above 1 may differ between the two implementations, which
    # land in different flat valleys of Eq. 454, so pzfit_check compares the fits made, their verdicts and the fit
    # kept, and reports the steps' scores without judging them.
    loose = {"A, the defaults", "A, an advance of 0.25 ms left (the delay entered as 0.5 ms), the poles free",
             "C, the defaults", "C, the floor 0, the delay fitted from three starts, stable poles"}

    def run(name, case, settings):
        cdat = cases["A"] if case == "A-nosnr" else cases[case]
        snr = None if case == "A-nosnr" else cdat["snr_db"]
        h = np.array(cdat["re"]) + 1j * np.array(cdat["im"])
        t0 = time.perf_counter()
        out = fit(cdat["f"], h, snr, settings)
        dt = time.perf_counter() - t0
        last = out["steps"][-1] if out.get("ok") else out.get("error")
        print(f"  {name}: {out.get('why')}, last step {last}, poles {out.get('free_poles')}, zeros "
              f"{out.get('free_zeros')}, cancelled {out.get('cancelled')}, chi2/nu {out.get('chi2_nu')}, "
              f"{len(out.get('steps', []))} fits, {dt:.1f} s")
        fits.append({"name": name, "case": "A" if case == "A-nosnr" else case, "snr": snr is not None,
                     "settings": settings, "expect": out, "seconds": dt, "strict_steps": name not in loose})

    for name, case, settings in runs:
        run(name, case, settings)
    # Refine (the page's, interfaces.md Section 13.8) from tables made of the fits above: a root knocked off, or the
    # delay started elsewhere
    by_name = {f["name"]: f["expect"] for f in fits}
    a_fit, a66, e_fit = by_name["A, delay entered"], by_name["A, Fixed Order 6/6 with the cancellation"], by_name["E"]
    a66_zero = min(a66["zeros"], key=lambda r: math.hypot(*r))  # the zero near 0 Hz: the two others are extra
    e_poles = sorted(e_fit["poles"], key=lambda r: math.hypot(*r))
    run("A, Refine from the 6/6 fit with its two extra zeros removed", "A",
        dict(ent, mode="fixed", start={"poles": a66["poles"], "zeros": [a66_zero], "delay": t_a}))
    run("A, Refine with the delay fitted from 0.245 ms", "A",
        dict(base, delay_mode="fitted", start={"poles": a_fit["poles"], "zeros": a_fit["zeros"], "delay": 0.245e-3}))
    run("E, Refine from its fit with its highest pair removed", "E",
        dict(base, mode="fixed", start={"poles": e_poles[:-1], "zeros": e_fit["zeros"], "delay": 0.0}))
    # Refine with stable poles from A's own fit with its real pole put in the right half-plane: the flip brings it
    # back and the refinement ends at A's fit (a refinement from the advanced fit's 28 roots, ill-conditioned, ended
    # in different places on Windows and Linux)
    a_right = [[abs(re), im] if im == 0.0 else [re, im] for re, im in a_fit["poles"]]
    run("A, Refine with stable poles from A's fit with its real pole put in the right half-plane", "A",
        dict(ent, mode="fixed", stable=True, start={"poles": a_right, "zeros": a_fit["zeros"], "delay": t_a}))
    data = {"source": "notes/framework/scripts_archive/pz_fit/pzfit_reference.py", "seed": pc.RNG_SEED,
            "numpy": np.__version__, "constants": {"sk_passes": SK_PASSES, "sk_moved": SK_MOVED, "bound": BOUND,
                                                   "max_nfev": MAX_NFEV, "rel_min": REL_MIN},
            "eig": eig_matrices(), "cases": cases, "linear": linear, "fits": fits}
    OUT.write_text(json.dumps(finite_or_null(data), separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(f"written {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} kB) in {time.perf_counter() - t_start:.1f} s")


if __name__ == "__main__":
    main()
