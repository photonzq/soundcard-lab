"""Numbers of plan Section 111: fitters of a measured frequency response compared on responses of known poles and zeros.

The model is the 35670A's and the SR785's: H(s) = K prod(s - z_i) / prod(s - p_k), with s = j f in hertz, so that
the roots read in hertz as the instruments' tables give them (Agilent 35670A Operator's Guide, 35670-90053, pp. 15-3
and 15-5; SRS SR785 Operating Manual, Revision 1.6, p. 2-75). The data are a measured H_m at f_m with the standard
deviation sigma_m of its complex noise (E|n_m|^2 = sigma_m^2), which the FRA page has from each point's SNR or from the
coherence; the weights are w_m = 1 / sigma_m^2.

The fitters (each in normalised x = s / f_s, f_s the geometric mean of the band's ends):
  levy    Levy's linear least squares, min sum w |N(x) - H D(x)|^2, monomial basis, D's constant term 1 (plan Eq. 108)
  sk      the same, reweighted by 1 / |D_prev|^2 until the poles stop moving (Sanathanan-Koerner, plan Eq. 109)
  rfp     one pass of Levy's problem in bases of polynomials orthonormal over the data (Forsythe's polynomials, as the
          rational fraction polynomial method uses them), D's coefficient vector of unit norm, the roots taken as the
          eigenvalues of the bases' Hessenberg matrices (no monomial coefficients are formed)
  rfp-sk  rfp reweighted as sk
  vf      relaxed vector fitting: poles relocated by the zeros of a weighting function sigma(x), then residues by
          linear least squares; zeros from the state-space form
  +nl     any of them refined by nonlinear weighted least squares on the gain and the roots (trust region), which is
          the maximum-likelihood fit for Gaussian noise of the given sigma_m

The cases:
  A  plan Section 34's response: a high-pass at 20 Hz times a resonance at 1 kHz with Q 5 behind 0.25 ms, 1 % noise,
     128 log-spaced points from 20 Hz to 20 kHz (scripts_archive/fig_measured_polezero.py)
  B  five lightly damped modes (a structure's mobility), 50 Hz to 10 kHz in 400 log-spaced points, noise 60 dB below
     the highest peak, the same at every point (a stepped sine's input noise)
  C  an eighth-order Butterworth low-pass at 1 kHz, 20 Hz to 20 kHz in 200 points, noise 100 dB below the passband
  D  a resonance with Q 50 at 1 kHz on the FRA page's default grid (100 Hz to 10 kHz, 20 points) with and without the
     automatic refinement of plan Section 108.10 (2 dB, finest 1/200, k = 3), SNR 60 dB at the peak

Prints plan Section 111's Tables 275 to 281 and the numbers of its Figure 350.
Run:  python pz_fit_candidates.py   (about 8 s)
"""
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy import linalg as sla
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "auto_refinement"))
import refine_check_references as rcr  # noqa: E402  (the refinement rule of plan Section 108.10, in Python)

RNG_SEED = 20261220  # any fixed seed; the date of the run


# ---- responses in s = j f (hertz) --------------------------------------------------------------------------------------
def pair(f0, q):
    """The complex pair of natural frequency f0 (Hz) and quality factor q: s^2 + (f0/q) s + f0^2 = 0."""
    re = -f0 / (2.0 * q)
    im = f0 * math.sqrt(1.0 - 1.0 / (4.0 * q * q))
    return [complex(re, im), complex(re, -im)]


def eval_pz(f, k, zeros, poles, delay=0.0):
    s = 1j * np.asarray(f, float)
    h = np.full(s.shape, complex(k))
    for z in zeros:
        h = h * (s - z)
    for p in poles:
        h = h / (s - p)
    return h * np.exp(-2j * math.pi * np.asarray(f, float) * delay)


def natural(p):
    """Natural frequency (Hz) and Q of a root (s in hertz); a real root has Q = 0.5 by convention, 0 for a root at 0."""
    w = abs(p)
    if w == 0.0:
        return 0.0, 0.0
    q = w / (-2.0 * p.real) if p.real != 0.0 else math.inf
    return w, q


# ---- weighting and normalisation ---------------------------------------------------------------------------------------
def band_scale(f):
    return math.sqrt(float(np.min(f)) * float(np.max(f)))


def chi2_nu(f, h, sig, model, n_par):
    """Weighted residual per degree of freedom: 2 sum |H - model|^2 / sigma^2 over (2M - n_par). One for a right model
    (each complex point has two real degrees of freedom, each of variance sigma^2 / 2)."""
    r = np.abs(h - model) ** 2 / sig ** 2
    return 2.0 * float(np.sum(r)) / max(1, 2 * len(f) - n_par)


def error_to_signal(h, model):
    """The 35670A's error-to-signal level, as a power ratio over the fit region (OG p. 16-9): sum |H - model|^2 over
    sum |H|^2."""
    return float(np.sum(np.abs(h - model) ** 2) / np.sum(np.abs(h) ** 2))


def noise_to_signal(h, sig):
    """The noise-to-signal level over the region, from each point's noise: sum sigma^2 over sum |H|^2."""
    return float(np.sum(sig ** 2) / np.sum(np.abs(h) ** 2))


def gain_ls(f, h, w, zeros, poles):
    """The real gain K of least weighted squared error for given roots (conjugate-symmetric roots give a real K)."""
    g = eval_pz(f, 1.0, zeros, poles)
    return float(np.real(np.sum(w * np.conj(g) * h)) / np.sum(w * np.abs(g) ** 2))


def clean_conj(r, tol=1e-9):
    """Roots of a real polynomial: imaginary parts below tol of the modulus set to zero, pairs made exact conjugates."""
    out = []
    used = [False] * len(r)
    r = list(r)
    for i, a in enumerate(r):
        if used[i]:
            continue
        used[i] = True
        if abs(a.imag) <= tol * max(1.0, abs(a)):
            out.append(complex(a.real, 0.0))
            continue
        j = min((j for j in range(len(r)) if not used[j]), key=lambda j: abs(r[j] - a.conjugate()), default=None)
        if j is None:
            out.append(complex(a.real, 0.0))
            continue
        used[j] = True
        m = 0.5 * (a + r[j].conjugate())
        out += [complex(m.real, abs(m.imag)), complex(m.real, -abs(m.imag))]
    return out


def log_abs_poly(x, roots):
    """log |prod(x - r)| at the points x, for reweighting without overflow."""
    out = np.zeros(len(x))
    for r in roots:
        out += np.log(np.abs(x - r) + 1e-300)
    return out


# ---- Levy and Sanathanan-Koerner in the monomial basis -----------------------------------------------------------------
def fit_levy_sk(f, h, sig, n_poles, n_zeros, iters=1, tol=1e-9):
    """Plan Eqs. 108 and 109: N(x) = sum b_k x^k (k <= n_zeros), D(x) = 1 + sum a_k x^k (1 <= k <= n_poles),
    x = j f / f_s. Returns roots in hertz, gain, the condition number of the last design matrix, iterations used."""
    fs = band_scale(f)
    x = 1j * f / fs
    w = 1.0 / sig ** 2
    lw_d = np.zeros(len(f))  # log |D_prev|, zero for Levy's pass
    poles_prev = None
    cond = math.nan
    used = 0
    zeros = poles = []
    for it in range(iters):
        used = it + 1
        sw = np.sqrt(w) * np.exp(-(lw_d - np.mean(lw_d)))
        cols = [x ** k for k in range(n_zeros + 1)] + [-h * x ** k for k in range(1, n_poles + 1)]
        A = np.stack(cols, axis=1) * sw[:, None]
        rhs = h * sw
        Ar = np.vstack([A.real, A.imag])
        rr = np.concatenate([rhs.real, rhs.imag])
        cond = float(np.linalg.cond(Ar))
        sol = np.linalg.lstsq(Ar, rr, rcond=None)[0]
        b = sol[: n_zeros + 1]
        a = np.concatenate([[1.0], sol[n_zeros + 1:]])
        zeros = clean_conj(np.roots(b[::-1])) if n_zeros > 0 and b[-1] != 0 else []
        poles = clean_conj(np.roots(a[::-1])) if n_poles > 0 else []
        lw_d = log_abs_poly(x, poles) + math.log(abs(a[-1]) + 1e-300)
        if poles_prev is not None and len(poles) == len(poles_prev):
            moved = max((min(abs(p - q) for q in poles_prev) / max(abs(p), 1e-300) for p in poles), default=0.0)
            if moved < tol:
                break
        poles_prev = poles
    zeros = [z * fs for z in zeros]
    poles = [p * fs for p in poles]
    k = gain_ls(f, h, w, zeros, poles)
    return dict(zeros=zeros, poles=poles, k=k, cond=cond, iters=used)


# ---- rational fraction polynomials in orthonormal bases ----------------------------------------------------------------
def arnoldi(xv, v0, n):
    """Arnoldi on diag(xv) from v0: columns Q[:, k] = p_k(xv) * v0 / |v0| with p_k a polynomial of degree k, orthonormal
    over the points; H is (n + 1) x n with xv * Q[:, :n] = Q @ H. Twice-orthogonalised (Gram-Schmidt run twice)."""
    m = len(xv)
    Q = np.zeros((m, n + 1), complex)
    H = np.zeros((n + 1, n), complex)
    Q[:, 0] = v0 / np.linalg.norm(v0)
    for k in range(n):
        v = xv * Q[:, k]
        for _ in range(2):
            c = Q[:, : k + 1].conj().T @ v
            v = v - Q[:, : k + 1] @ c
            H[: k + 1, k] += c
        H[k + 1, k] = np.linalg.norm(v)
        Q[:, k + 1] = v / H[k + 1, k]
    return Q, H


def basis_roots(H, c, tol=1e-10):
    """Roots of p(x) = sum_k c_k p_k(x) for the polynomials of an Arnoldi run (x p_k = sum_i H[i, k] p_i): the
    eigenvalues of H[:n, :n] - outer(c[:n], H[n, :]) / c[n] (a confederate matrix). A leading coefficient below tol of
    |c| lowers the degree, as a root at infinity."""
    c = np.array(c, complex)
    n = len(c) - 1
    while n > 0 and abs(c[n]) < tol * np.linalg.norm(c):
        n -= 1
    if n == 0:
        return []
    M = H[:n, :n] - np.outer(c[:n], H[n, :n]) / c[n]
    return list(np.linalg.eigvals(M))


def fit_rfp(f, h, sig, n_poles, n_zeros, iters=1, tol=1e-9):
    """Levy's problem with N and D in polynomials orthonormal over the data (the points mirrored to -f with conj(H), so
    the polynomials have real coefficients): min |Q_N c - Q_D d| over |d| = 1, c eliminated (c = Q_N^H Q_D d); d the
    right singular vector of the smallest singular value. iters > 1 reweights by 1 / |D_prev|^2 (rfp-sk)."""
    fs = band_scale(f)
    x = 1j * f / fs
    xm = np.concatenate([x, np.conj(x)])
    hm = np.concatenate([h, np.conj(h)])
    w = 1.0 / sig ** 2
    wm = np.concatenate([w, w])
    lw_d = np.zeros(len(xm))
    poles_prev = None
    used = 0
    zeros = poles = []
    gap = math.nan
    for it in range(iters):
        used = it + 1
        sw = np.sqrt(wm) * np.exp(-(lw_d - np.mean(lw_d)))
        QN, HN = arnoldi(xm, sw.astype(complex), n_zeros)
        QD, HD = arnoldi(xm, sw * hm, n_poles)
        C = QN.conj().T @ QD
        A = QD - QN @ C
        Ar = np.vstack([A.real, A.imag])
        _, sv, vt = np.linalg.svd(Ar, full_matrices=False)
        d = vt[-1]
        gap = float(sv[-2] / sv[-1]) if len(sv) > 1 and sv[-1] > 0 else math.inf
        c = np.real(C @ d)
        zeros = clean_conj(basis_roots(np.real(HN), c)) if n_zeros > 0 else []
        poles = clean_conj(basis_roots(np.real(HD), d)) if n_poles > 0 else []
        lw_d = log_abs_poly(xm, poles)
        if poles_prev is not None and len(poles) == len(poles_prev) and poles:
            moved = max(min(abs(p - q) for q in poles_prev) / max(abs(p), 1e-300) for p in poles)
            if moved < tol:
                break
        poles_prev = poles
    zeros = [z * fs for z in zeros]
    poles = [p * fs for p in poles]
    k = gain_ls(f, h, w, zeros, poles)
    return dict(zeros=zeros, poles=poles, k=k, cond=1.0, iters=used, gap=gap)


# ---- relaxed vector fitting --------------------------------------------------------------------------------------------
def vf_basis(x, poles):
    """Real-valued partial-fraction basis: a real pole a gives 1/(x - a); a pair a, conj(a) (a.imag > 0 first) gives
    1/(x - a) + 1/(x - a*) and j/(x - a) - j/(x - a*)."""
    cols = []
    kinds = []
    i = 0
    while i < len(poles):
        a = poles[i]
        if a.imag == 0.0:
            cols.append(1.0 / (x - a))
            kinds.append(0)
            i += 1
        else:
            cols.append(1.0 / (x - a) + 1.0 / (x - np.conj(a)))
            cols.append(1j / (x - a) - 1j / (x - np.conj(a)))
            kinds += [1, 2]
            i += 2
    return np.stack(cols, axis=1), kinds


def vf_state(poles, kinds):
    """The real block-diagonal A and b of the basis: a pair a' + j a'' gives [[a', a''], [-a'', a']] and b = [2, 0]."""
    n = len(poles)
    A = np.zeros((n, n))
    b = np.zeros(n)
    i = 0
    while i < n:
        a = poles[i]
        if kinds[i] == 0:
            A[i, i] = a.real
            b[i] = 1.0
            i += 1
        else:
            A[i, i] = A[i + 1, i + 1] = a.real
            A[i, i + 1] = a.imag
            A[i + 1, i] = -a.imag
            b[i] = 2.0
            i += 2
    return A, b


def order_pairs(r):
    """Poles ordered as the basis needs: real ones alone, each pair as (upper, lower)."""
    r = clean_conj(r)
    out = []
    i = 0
    while i < len(r):
        if r[i].imag == 0.0:
            out.append(r[i])
            i += 1
        else:
            out += [complex(r[i].real, abs(r[i].imag)), complex(r[i].real, -abs(r[i].imag))]
            i += 2
    return out


def fit_vf(f, h, sig, n_poles, proper=False, iters=30, flip=True, tol=1e-9):
    """Relaxed vector fitting in x = j f / f_s. proper=True adds the constant term d (numerator degree n_poles), else
    the fit is strictly proper (n_poles - 1 zeros). Starting poles: pairs with imaginary parts log-spaced over the band
    and real parts 1/100 of them; a real pole at -1 if n_poles is odd."""
    fs = band_scale(f)
    x = 1j * f / fs
    w = 1.0 / sig ** 2
    sw = np.sqrt(w)
    npair = n_poles // 2
    beta = np.geomspace(np.min(f) / fs, np.max(f) / fs, npair) if npair else []
    poles = []
    for bb in beta:
        poles += [complex(-bb / 100.0, bb), complex(-bb / 100.0, -bb)]
    if n_poles % 2:
        poles.append(complex(-1.0, 0.0))
    poles = order_pairs(poles)
    m = len(f)
    used = 0
    for it in range(iters):
        used = it + 1
        P, kinds = vf_basis(x, poles)
        n = P.shape[1]
        ncols_h = n + (1 if proper else 0)
        cols_h = [P] + ([np.ones((m, 1))] if proper else [])
        Ah = np.concatenate(cols_h, axis=1)
        As = np.concatenate([P, np.ones((m, 1))], axis=1)
        A = np.concatenate([Ah, -h[:, None] * As], axis=1) * sw[:, None]
        Ar = np.vstack([A.real, A.imag])
        # relaxation: Re sum_m sigma(x_m) = M, scaled to the data's size
        scale = np.linalg.norm(sw * h) / m
        rel = np.concatenate([np.zeros(ncols_h), scale * np.real(np.sum(As, axis=0))])
        Ar = np.vstack([Ar, rel[None, :]])
        rr = np.zeros(Ar.shape[0])
        rr[-1] = m * scale
        colnorm = np.linalg.norm(Ar, axis=0)
        colnorm[colnorm == 0] = 1.0
        sol = np.linalg.lstsq(Ar / colnorm, rr, rcond=None)[0] / colnorm
        ct = sol[ncols_h: ncols_h + n]
        dt = sol[-1]
        if abs(dt) < 1e-8:
            dt = math.copysign(1e-8, dt if dt != 0 else 1.0)
        Am, bm = vf_state(poles, kinds)
        new = np.linalg.eigvals(Am - np.outer(bm, ct) / dt)
        if flip:
            new = np.where(new.real > 0, -new.real + 1j * new.imag, new)
        new = order_pairs(list(new))
        moved = max(min(abs(p - q) for q in poles) / max(abs(p), 1e-300) for p in new) if new else 0.0
        poles = new
        if moved < tol:
            break
    # residues for the final poles
    P, kinds = vf_basis(x, poles)
    cols = [P] + ([np.ones((m, 1))] if proper else [])
    A = np.concatenate(cols, axis=1) * sw[:, None]
    Ar = np.vstack([A.real, A.imag])
    rr = np.concatenate([(sw * h).real, (sw * h).imag])
    sol = np.linalg.lstsq(Ar, rr, rcond=None)[0]
    cres = sol[: P.shape[1]]
    Am, bm = vf_state(poles, kinds)
    if proper:
        d = sol[-1]
        zeros = list(np.linalg.eigvals(Am - np.outer(bm, cres) / d))
    else:
        n = len(poles)
        M = np.zeros((n + 1, n + 1))
        M[:n, :n] = Am
        M[:n, n] = bm
        M[n, :n] = cres
        B = np.zeros((n + 1, n + 1))
        B[:n, :n] = np.eye(n)
        ev = sla.eigvals(M, B)
        zeros = [z for z in ev if np.isfinite(z) and abs(z) < 1e12]
    zeros = [z * fs for z in clean_conj(zeros)]
    poles = [p * fs for p in poles]
    k = gain_ls(f, h, w, zeros, poles)
    return dict(zeros=zeros, poles=poles, k=k, cond=math.nan, iters=used)


# ---- nonlinear refinement ----------------------------------------------------------------------------------------------
def pack(roots):
    """Real roots as one parameter each, pairs as (real part, imaginary part > 0)."""
    vals, kinds = [], []
    for r in clean_conj(roots):
        if r.imag == 0.0:
            vals.append(r.real)
            kinds.append(0)
        elif r.imag > 0:
            vals += [r.real, r.imag]
            kinds.append(1)
    return vals, kinds


def unpack(vals, kinds):
    out, i = [], 0
    for kd in kinds:
        if kd == 0:
            out.append(complex(vals[i], 0.0))
            i += 1
        else:
            out += [complex(vals[i], vals[i + 1]), complex(vals[i], -vals[i + 1])]
            i += 2
    return out, i


def refine_nl(f, h, sig, fit, delay=None, max_nfev=400):
    """Maximum-likelihood refinement for Gaussian noise of known sigma: minimise sum |H - K prod/prod e^{-j2pi f T}|^2 /
    sigma^2 over K, the roots (and T if delay is a starting value). Trust-region reflective, scipy's least_squares."""
    zv, zk = pack(fit["zeros"])
    pv, pk = pack(fit["poles"])
    k0 = fit["k"]
    x0 = [k0] + zv + pv + ([delay] if delay is not None else [])
    w12 = 1.0 / sig

    def model(p):
        k = p[0]
        zz, nz = unpack(p[1:], zk)
        pp, npl = unpack(p[1 + nz:], pk)
        t = p[1 + nz + npl] if delay is not None else 0.0
        return eval_pz(f, k, zz, pp, t), zz, pp, t

    def res(p):
        m, _, _, _ = model(p)
        r = (h - m) * w12
        return np.concatenate([r.real, r.imag])

    sol = least_squares(res, np.array(x0, float), method="trf", x_scale="jac", max_nfev=max_nfev)
    m, zz, pp, t = model(sol.x)
    return dict(zeros=zz, poles=pp, k=float(sol.x[0]), delay=t, nfev=sol.nfev, model=m, n_par=len(x0))


# ---- metrics -----------------------------------------------------------------------------------------------------------
def pole_errors(true_poles, fit_poles):
    """For each true pole in the upper half plane (and each real one), the nearest fitted pole: relative errors of the
    natural frequency and of Q (real poles: of the value)."""
    out = []
    fit_poles = list(fit_poles)
    for p in true_poles:
        if p.imag < 0:
            continue
        if not fit_poles:
            out.append((math.inf, math.inf))
            continue
        q = min(fit_poles, key=lambda c: abs(c - p) if c.imag >= 0 else math.inf)
        f0, q0 = natural(p)
        f1, q1 = natural(q)
        if p.imag == 0.0:
            out.append((abs(q - p) / max(abs(p), 1e-30), 0.0))
        else:
            out.append((abs(f1 - f0) / f0, abs(q1 - q0) / q0 if math.isfinite(q1) else math.inf))
    return out


def in_band(r, f):
    """A root whose modulus lies within a decade of the band's ends; outside, the data hardly determine it (plan
    Section 34.4)."""
    return float(np.min(f)) / 10.0 <= abs(r) <= 10.0 * float(np.max(f))


def summary(f, h, sig, fit, true_poles, n_par=None, model=None):
    if model is None:
        model = eval_pz(f, fit["k"], fit["zeros"], fit["poles"], fit.get("delay", 0.0))
    if n_par is None:
        n_par = 1 + len(fit["zeros"]) + len(fit["poles"])
    errs = pole_errors(true_poles, fit["poles"])
    worst_f = max((e[0] for e in errs), default=0.0)
    worst_q = max((e[1] for e in errs), default=0.0)
    rhp = sum(1 for p in fit["poles"] if p.real > 0 and in_band(p, f))
    rhz = sum(1 for z in fit["zeros"] if z.real > 0 and in_band(z, f))
    out = sum(1 for r in list(fit["poles"]) + list(fit["zeros"]) if not in_band(r, f))
    return dict(chi2=chi2_nu(f, h, sig, model, n_par), es=error_to_signal(h, model), worst_f=worst_f,
                worst_q=worst_q, rhp=rhp, rhz=rhz, out=out)


# ---- the 35670A's max order, with a noise test -------------------------------------------------------------------------
K_GOOD = 3.0  # the chi-square test's margin, in standard deviations of chi2/nu: a setting (plan Section 111)
S0_HP = 2.0  # US 4,654,809, col. 17, l. 47: "S0 has been empirically chosen to be 2"


def score(f, h, sig, fit, test):
    """What a good-fit test compares with 1, as a power ratio. "hp": (V0 / (S0 R))^2, the error-to-signal ratio V0
    over S0 times the noise-to-signal ratio R, both weighted by the fit's weights W (US 4,654,809, Eqs. 57 and 58,
    col. 17; here W = 1 / sigma^2). "chi2": chi2/nu over its limit 1 + K_GOOD sqrt(2 / nu)."""
    model = eval_pz(f, fit["k"], fit["zeros"], fit["poles"])
    if test == "hp":
        w = 1.0 / sig ** 2
        v0 = math.sqrt(float(np.sum(w * np.abs(model - h) ** 2) / np.sum(w * np.abs(h) ** 2)))
        r = math.sqrt(float(np.sum(w * sig ** 2) / np.sum(w * np.abs(h) ** 2)))
        return (v0 / (S0_HP * r)) ** 2
    n_par = 1 + len(fit["zeros"]) + len(fit["poles"])
    nu = max(1, 2 * len(f) - n_par)
    return chi2_nu(f, h, sig, model, n_par) / (1.0 + K_GOOD * math.sqrt(2.0 / nu))


def es_of(f, h, fit):
    return error_to_signal(h, eval_pz(f, fit["k"], fit["zeros"], fit["poles"]))


def drop_root(roots, r):
    """The roots without r (and without its conjugate if r is complex)."""
    out, skip = [], {r, r.conjugate()} if r.imag else {r}
    removed = set()
    for x in roots:
        if x in skip and x not in removed:
            removed.add(x)
            continue
        out.append(x)
    return out


def cancel_pairs(f, h, sig, fit, rule="good", k_c=1.0, test="chi2", good=1.0):
    """OG p. 16-9's cancellation of a pole with a zero (both real, or both pairs), each pole with its nearest zero of the
    same kind. rule="point": the pair goes when its effect on the response, |p - z| / |s_m - p|, stays below k_c times
    each point's relative noise sigma_m / |H_m|. rule="good": the pair goes when the fit without it, its gain fitted
    again, stays good by the test, the pair of least harm first, until none can go."""
    s = 1j * f
    rel = sig / np.maximum(np.abs(h), 1e-300)
    w = 1.0 / sig ** 2
    zs, ps = clean_conj(fit["zeros"]), clean_conj(fit["poles"])
    k = fit["k"]
    n_cancel = 0
    while True:
        best = None
        for p in [q for q in ps if q.imag >= 0]:
            cands = [z for z in zs if (z.imag == 0.0) == (p.imag == 0.0) and z.imag >= 0]
            if not cands:
                continue
            z = min(cands, key=lambda c: abs(c - p))
            zs2, ps2 = drop_root(zs, z), drop_root(ps, p)
            if rule == "point":
                sc = float(np.max(np.abs(p - z) / np.abs(s - p) / rel))
                ok = sc <= k_c
            else:
                k2 = gain_ls(f, h, w, zs2, ps2)
                sc = score(f, h, sig, dict(zeros=zs2, poles=ps2, k=k2), test)
                ok = sc <= good
            if ok and (best is None or sc < best[0]):
                best = (sc, zs2, ps2, 2 if p.imag else 1)
        if best is None:
            break
        _, zs, ps, n = best
        n_cancel += n
        k = gain_ls(f, h, w, zs, ps)
    return dict(zeros=zs, poles=ps, k=k), n_cancel


def max_order(f, h, sig, p_max, z_max, fitter, test="chi2", good=1.0):
    """The climb of OG pp. 16-7 to 16-9: orders (1,1), (2,2), ... each bound held once reached, until the fit is good by
    the test (score at most `good`). Then the reduction of the zeros, one at a time with a fit at each order while the
    fit stays good (the denominator is not reduced, as in US 4,654,809, col. 18, l. 30); then the cancellation of
    pole-zero pairs whose removal keeps the fit good. Returns the sequence of (poles, zeros, score), the final fit, its
    orders and the poles cancelled."""
    seq = []
    best = None
    p = z = 1
    while True:
        fit = fitter(f, h, sig, p, z)
        sc = score(f, h, sig, fit, test)
        seq.append((p, z, sc))
        if best is None or sc < best[2]:
            best = (p, z, sc, fit)
        if sc <= good or (p >= p_max and z >= z_max):
            break
        p, z = min(p + 1, p_max), min(z + 1, z_max)
    p_good, z_good, sc_good, fit = best
    if sc_good > good:
        return seq, fit, (p_good, z_good), 0  # no good fit: the closest one (OG p. 16-7)
    z_try = z_good - 1  # one zero fewer at a time, each fitted again, while the fit stays good
    while z_try >= 0:
        cand = fitter(f, h, sig, p_good, z_try)
        sc2 = score(f, h, sig, cand, test)
        seq.append((p_good, z_try, sc2))
        if sc2 > good:
            break
        fit, z_good, sc_good = cand, z_try, sc2
        z_try -= 1
    fit, n_cancel = cancel_pairs(f, h, sig, fit, rule="good", test=test, good=good)
    return seq, fit, (len(fit["poles"]), len(fit["zeros"])), n_cancel


# ---- the cases ---------------------------------------------------------------------------------------------------------
def case_a(rng):
    """Plan Section 34.3's response (fig_measured_polezero.py: F_H = 20 Hz, F_0 = 1 kHz, Q_0 = 5, T = 0.25 ms,
    1 % noise, 128 points from 20 Hz to 20 kHz)."""
    f = np.geomspace(20.0, 20000.0, 128)
    zeros, poles = [0j], [complex(-20.0, 0.0)] + pair(1000.0, 5.0)
    k = 1000.0 ** 2
    t = 0.25e-3
    h0 = eval_pz(f, k, zeros, poles, t)
    sig = 0.01 * np.abs(h0)
    h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
    return dict(name="A", f=f, h=h, sig=sig, zeros=zeros, poles=poles, k=k, delay=t, n_p=3, n_z=1)


MODES_B = [(120.0, 25.0, 1.0), (310.0, 40.0, 0.5), (780.0, 30.0, 0.8), (1650.0, 50.0, 0.4), (3300.0, 35.0, 0.6)]
# (natural frequency Hz, Q, peak magnitude): chosen to spread five modes over the band; no source


def mobility_b(f):
    s = 1j * np.asarray(f, float)
    h = np.zeros(s.shape, complex)
    for f0, q, c in MODES_B:
        r = c * f0 / q  # a residue r gives r q / f0 = c at the peak, s = j f0
        h += r * s / (s * s + (f0 / q) * s + f0 * f0)
    return h


def case_b(rng):
    f = np.geomspace(50.0, 10000.0, 400)
    h0 = mobility_b(f)
    sig = np.full(f.size, 1e-3 * np.max(np.abs(h0)))  # 60 dB below the highest peak at every point
    h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
    poles = []
    for f0, q, _ in MODES_B:
        poles += pair(f0, q)
    # the zeros: the numerator of the sum of the modes
    num = np.zeros(1)
    for i, (f0, q, c) in enumerate(MODES_B):
        r = c * f0 / q
        term = np.array([r, 0.0])  # r s
        for j, (f1, q1, _) in enumerate(MODES_B):
            if j != i:
                term = np.polymul(term, [1.0, f1 / q1, f1 * f1])
        num = np.polyadd(num, term)
    zeros = list(np.roots(num))
    return dict(name="B", f=f, h=h, sig=sig, zeros=zeros, poles=poles, k=num[0], delay=0.0, n_p=10, n_z=9)


MODES_E = list(zip(np.geomspace(40.0, 12000.0, 10), [20, 35, 50, 30, 45, 25, 40, 55, 30, 35],
                   [1.0, 0.6, 0.8, 0.5, 0.7, 0.9, 0.4, 0.6, 0.8, 0.5]))
# ten modes, twenty poles: the 35670A's and the SR785's largest order (OG p. 16-2; SR785 manual p. 4-163); the
# frequencies log-spaced over the band, the Qs and peaks chosen to differ; no source


def case_e(rng):
    """Ten modes from 40 Hz to 12 kHz, 20 Hz to 20 kHz in 800 log-spaced points, noise 60 dB below the highest peak."""
    f = np.geomspace(20.0, 20000.0, 800)
    s = 1j * f
    h0 = np.zeros(f.size, complex)
    poles = []
    for f0, q, c in MODES_E:
        r = c * f0 / q
        h0 += r * s / (s * s + (f0 / q) * s + f0 * f0)
        poles += pair(f0, q)
    sig = np.full(f.size, 1e-3 * np.max(np.abs(h0)))
    h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
    return dict(name="E", f=f, h=h, sig=sig, zeros=[], poles=poles, k=1.0, delay=0.0, n_p=20, n_z=19)


def butter_poles(n, fc):
    return [fc * complex(-math.sin(math.pi * (2 * k + 1) / (2 * n)), math.cos(math.pi * (2 * k + 1) / (2 * n)))
            for k in range(n)]


def case_c(rng):
    f = np.geomspace(20.0, 20000.0, 200)
    poles = butter_poles(8, 1000.0)
    k = 1000.0 ** 8
    h0 = eval_pz(f, k, [], poles)
    sig = np.full(f.size, 1e-5)  # 100 dB below the passband's 0 dB
    h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
    return dict(name="C", f=f, h=h, sig=sig, zeros=[], poles=poles, k=k, delay=0.0, n_p=8, n_z=0)


def case_d(rng, refine):
    """A second-order low-pass at 1 kHz with Q 50 measured on the FRA page's default grid (100 Hz to 10 kHz, 20 points;
    gateway/src/state_defaults.inc), with or without the refinement of plan Section 108.10 at its defaults (T = 2 dB,
    finest 1/200, k = 3; engine/src/refine.h), SNR 60 dB at the peak and the same noise at every point."""
    poles = pair(1000.0, 50.0)
    k = 1000.0 ** 2
    peak = 50.0
    sig0 = peak * 1e-3

    def resp(x):
        return complex(eval_pz(np.array([x]), k, [], poles)[0])

    f = list(np.geomspace(100.0, 10000.0, 20))
    if refine:
        grid_step = math.log(f[1] / f[0])

        def point(u):
            hh = resp(math.exp(u))
            snr_db = 20.0 * math.log10(abs(hh) / sig0)
            return (u, 20.0 * math.log10(abs(hh)), math.degrees(math.atan2(hh.imag, hh.real)),
                    rcr.sigma_db(snr_db))

        pts = [point(math.log(x)) for x in f]
        added = 0
        while True:
            room = 200 - added  # the cap's default, 200 points
            new = rcr.positions(pts, grid_step, T=2.0, R=200.0, k=3.0, room=room)
            if not new:
                break
            added += len(new)
            pts = sorted(pts + [point(u) for u in new])
        f = [math.exp(p[0]) for p in pts]
    f = np.array(f)
    h0 = eval_pz(f, k, [], poles)
    sig = np.full(f.size, sig0)
    h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
    half = [x for x in f if abs(x - 1000.0) <= 1000.0 / 50.0 / 2.0]
    return dict(name="D" + ("+" if refine else ""), f=f, h=h, sig=sig, zeros=[], poles=poles, k=k, delay=0.0,
                n_p=2, n_z=0, n_half=len(half))


# ---- runs --------------------------------------------------------------------------------------------------------------
FITTERS = {
    "levy": lambda f, h, s, p, z: fit_levy_sk(f, h, s, p, z, iters=1),
    "sk": lambda f, h, s, p, z: fit_levy_sk(f, h, s, p, z, iters=30),
    "rfp": lambda f, h, s, p, z: fit_rfp(f, h, s, p, z, iters=1),
    "rfp-sk": lambda f, h, s, p, z: fit_rfp(f, h, s, p, z, iters=30),
}


def vf_fitter(f, h, s, p, z):
    """Vector fitting's numerator degree is tied to its poles: P zeros with the constant term, else P - 1."""
    return fit_vf(f, h, s, p, proper=(z >= p))


def fmt_e(x):
    if not math.isfinite(x):
        return "inf"
    return f"{x:.2e}"


def table_methods(cases):
    print("\nTable 275. Each fitter at each case's own orders: weighted residual per degree of freedom (1 at the noise),")
    print("worst relative error of a mode's natural frequency and of its Q, right-half-plane poles and zeros, the")
    print("monomial design matrix's condition number, the iterations, and the time. '+nl' is the nonlinear refinement")
    print("started from that fitter's result.\n")
    print(f"{'case':5s} {'fitter':10s} {'P/Z':6s} {'chi2/nu':>10s} {'df/f':>9s} {'dQ/Q':>9s} {'RHP p/z':>8s} "
          f"{'cond':>9s} {'it':>4s} {'ms':>7s}")
    print("(RHP: in-band roots on the right; roots more than a decade outside the band are not counted)")
    rows = []
    for c in cases:
        f, h, sig = c["f"], c["h"], c["sig"]
        if c["delay"]:
            h = h * np.exp(2j * math.pi * f * c["delay"])  # the known delay entered, as the instruments ask
        for name in ["levy", "sk", "rfp", "rfp-sk", "vf"]:
            t0 = time.perf_counter()
            fit = vf_fitter(f, h, sig, c["n_p"], c["n_z"]) if name == "vf" else FITTERS[name](f, h, sig, c["n_p"],
                                                                                              c["n_z"])
            ms = 1e3 * (time.perf_counter() - t0)
            if fit is None:
                continue
            sm = summary(f, h, sig, fit, c["poles"])
            pz = f"{len(fit['poles'])}/{len(fit['zeros'])}"
            print(f"{c['name']:5s} {name:10s} {pz:6s} {sm['chi2']:10.3g} {fmt_e(sm['worst_f']):>9s} "
                  f"{fmt_e(sm['worst_q']):>9s} {sm['rhp']:>3d}/{sm['rhz']:<4d} {fit['cond']:9.2g} {fit['iters']:4d} "
                  f"{ms:7.1f}")
            rows.append((c["name"], name, sm, fit["cond"], fit["iters"], ms, pz))
            if name in ("rfp", "rfp-sk", "vf"):
                if name == "rfp" and c["n_p"] > 10:
                    print(f"{c['name']:5s} {'rfp+nl':10s} {pz:6s} not run: from the single pass the refinement takes "
                          f"hundreds of evaluations at order 10 (case B) and stops unconverged at order 8 (case C)")
                    continue
                t0 = time.perf_counter()
                nl = refine_nl(f, h, sig, fit)
                ms = 1e3 * (time.perf_counter() - t0)
                sm = summary(f, h, sig, nl, c["poles"], n_par=nl["n_par"], model=nl["model"])
                print(f"{c['name']:5s} {name + '+nl':10s} {pz:6s} {sm['chi2']:10.3g} "
                      f"{fmt_e(sm['worst_f']):>9s} {fmt_e(sm['worst_q']):>9s} {sm['rhp']:>3d}/{sm['rhz']:<4d} "
                      f"{'':>9s} {nl['nfev']:4d} {ms:7.1f}")
                rows.append((c["name"], name + "+nl", sm, math.nan, nl["nfev"], ms, pz))
    return rows


def table_conditioning(case):
    print("\nFigure 350. The condition number of Levy's monomial design matrix (frequency normalised to the band's")
    print("geometric mean) against the order, on case B's grid; the orthonormal bases' is 1 by construction.\n")
    f, h, sig = case["f"], case["h"], case["sig"]
    out = []
    for n in [2, 4, 6, 8, 10, 12, 16, 20]:
        fit = fit_levy_sk(f, h, sig, n, n, iters=1)
        print(f"  order {n:2d}/{n:<2d}  cond = {fit['cond']:.2e}")
        out.append((n, fit["cond"]))
    return out


def table_delay(case):
    print("\nTable 281. Case A (plan Section 34's response, 0.25 ms of delay) fitted at its own orders (3 poles,")
    print("1 zero) and at 3/3: the delay ignored, the known delay entered (as the 35670A and the SR785 ask), and the")
    print("delay fitted by the nonlinear refinement from the phase slope over the band's top octave.\n")
    f, h, sig = case["f"], case["h"], case["sig"]
    hd = h * np.exp(2j * math.pi * f * case["delay"])
    out = []
    for label, data, pz in [("ignored, 1/3", h, (3, 1)), ("ignored, 3/3", h, (3, 3)), ("entered, 1/3", hd, (3, 1)),
                            ("entered, 3/3", hd, (3, 3))]:
        fit = fit_rfp(f, data, sig, pz[0], pz[1], iters=30)
        nl = refine_nl(f, data, sig, fit)
        sm = summary(f, data, sig, nl, case["poles"], n_par=nl["n_par"], model=nl["model"])
        res = natural(min((p for p in nl["poles"] if p.imag > 0), key=lambda p: abs(abs(p) - 1000.0),
                          default=complex(0, 0)))
        print(f"  {label:14s} chi2/nu {sm['chi2']:9.3g}  RHP zeros {sm['rhz']}  resonance {res[0]:8.2f} Hz Q {res[1]:6.3f}")
        out.append((label, sm, res))
    # the delay fitted: a start from the phase's slope over the band's top octave, then the refinement with T free
    top = f >= np.max(f) / 2.0
    phi = np.unwrap(np.angle(h))
    t0 = -np.polyfit(2.0 * math.pi * f[top], phi[top], 1)[0]
    fit = fit_rfp(f, h * np.exp(2j * math.pi * f * t0), sig, 3, 1, iters=30)
    nl = refine_nl(f, h, sig, fit, delay=t0)
    sm = summary(f, h, sig, nl, case["poles"], n_par=nl["n_par"], model=nl["model"])
    res = natural(min((p for p in nl["poles"] if p.imag > 0), key=lambda p: abs(abs(p) - 1000.0),
                      default=complex(0, 0)))
    print(f"  {'fitted, 1/3':14s} chi2/nu {sm['chi2']:9.3g}  RHP zeros {sm['rhz']}  resonance {res[0]:8.2f} Hz Q "
          f"{res[1]:6.3f}  delay start {t0 * 1e3:.4f} ms, fitted {nl['delay'] * 1e3:.4f} ms")
    out.append(("fitted, 1/3", sm, res, nl["delay"], t0))
    return out


def table_weights(cases):
    print("\nTable 279. The weights: each case fitted by rfp-sk at its own orders with weights from each point's")
    print("noise (1 / sigma^2), uniform (every point alike), and relative (1 / |H|^2); the residual is judged")
    print("with the true noise.\n")
    out = []
    for c in cases:
        f, h, sig = c["f"], c["h"], c["sig"]
        if c["delay"]:
            h = h * np.exp(2j * math.pi * f * c["delay"])
        for label, used in [("noise", sig), ("uniform", np.full(f.size, float(np.median(sig)))),
                            ("relative", np.abs(h))]:
            fit = fit_rfp(f, h, used, c["n_p"], c["n_z"], iters=30)
            k = gain_ls(f, h, 1.0 / sig ** 2, fit["zeros"], fit["poles"])
            fit = dict(fit, k=k)
            sm = summary(f, h, sig, fit, c["poles"])
            print(f"  {c['name']} {label:9s} chi2/nu {sm['chi2']:10.3g}  worst df/f {fmt_e(sm['worst_f'])}  "
                  f"dQ/Q {fmt_e(sm['worst_q'])}")
            out.append((c["name"], label, sm))
    return out


def table_max_order(cases, test="chi2", good=1.0):
    rule = (f"V0 at most S0 R, S0 = {S0_HP:g} (US 4,654,809, Eqs. 57 and 58)" if test == "hp" else
            f"chi2/nu at most 1 + {K_GOOD:g} sqrt(2/nu)")
    print(f"\nTable 277. The 35670A's max order (OG pp. 16-7 to 16-9) with the noise from each point: the climb")
    print(f"from (1,1) with bounds 20/20, a fit good when {rule}, then one zero fewer at a time while")
    print("good and the cancellation of pairs whose removal keeps the fit good; the fitter is rfp-sk. Each step:")
    print("poles, zeros and the test's score in dB (at most 0 dB is good).\n")
    out = []
    for c in cases:
        f, h, sig = c["f"], c["h"], c["sig"]
        if c["delay"]:
            h = h * np.exp(2j * math.pi * f * c["delay"])
        t0 = time.perf_counter()
        seq, fit, (pp, zz), n_cancel = max_order(f, h, sig, 20, 20, FITTERS["rfp-sk"], test=test, good=good)
        ms = 1e3 * (time.perf_counter() - t0)
        steps = " ".join(f"({a},{b} {10 * math.log10(e):.1f})" for a, b, e in seq)
        print(f"  {c['name']}: N/S {10 * math.log10(noise_to_signal(h, sig)):.1f} dB; {steps}")
        sm = summary(f, h, sig, fit, c["poles"])
        print(f"      final {pp} poles / {zz} zeros after {n_cancel} pole(s) cancelled; {len(seq)} fits, {ms:.0f} ms; "
              f"chi2/nu {sm['chi2']:.3g}, worst df/f {fmt_e(sm['worst_f'])}, dQ/Q {fmt_e(sm['worst_q'])}")
        out.append((c["name"], seq, fit, (pp, zz), n_cancel))
    return out


def table_fixed_order(case, orders=(6, 6)):
    print(f"\nTable 278. Fixed order (OG p. 16-5): case {case['name']} with its delay entered, fitted by rfp-sk at "
          f"{orders[0]}/{orders[1]}, then the pole-zero pairs whose effect stays below each point's noise cancelled "
          f"(OG p. 16-9).\n")
    f, h, sig = case["f"], case["h"], case["sig"]
    if case["delay"]:
        h = h * np.exp(2j * math.pi * f * case["delay"])
    fit = fit_rfp(f, h, sig, orders[0], orders[1], iters=30)
    sm0 = summary(f, h, sig, fit, case["poles"])
    for r in sorted(fit["poles"], key=abs):
        if r.imag >= 0:
            fn, q = natural(r)
            print(f"  pole {r.real:12.3f} {'+-j' if r.imag else '   '}{abs(r.imag):11.3f}   ({fn:10.2f} Hz, Q {q:.3f})")
    for r in sorted(fit["zeros"], key=abs):
        if r.imag >= 0:
            fn, q = natural(r)
            print(f"  zero {r.real:12.3f} {'+-j' if r.imag else '   '}{abs(r.imag):11.3f}   ({fn:10.2f} Hz, Q {q:.3f})")
    print(f"  before: {len(fit['poles'])}/{len(fit['zeros'])}, chi2/nu {sm0['chi2']:.3g}, E/S "
          f"{10 * math.log10(es_of(f, h, fit)):.1f} dB, N/S {10 * math.log10(noise_to_signal(h, sig)):.1f} dB")
    results = []
    for label, kw in [("point, k_c = 1", dict(rule="point", k_c=1.0)), ("point, k_c = 3", dict(rule="point", k_c=3.0)),
                      ("good by V0 <= S0 R", dict(rule="good", test="hp")),
                      ("good by chi2", dict(rule="good", test="chi2"))]:
        out, n = cancel_pairs(f, h, sig, fit, **kw)
        sm1 = summary(f, h, sig, out, case["poles"])
        print(f"  {label:15s}: {n} pole(s) cancelled with as many zeros -> {len(out['poles'])}/{len(out['zeros'])}, "
              f"chi2/nu {sm1['chi2']:.3g}, E/S {10 * math.log10(es_of(f, h, out)):.1f} dB, worst df/f "
              f"{fmt_e(sm1['worst_f'])}, dQ/Q {fmt_e(sm1['worst_q'])}")
        results.append((label, out, n, sm1))
    return fit, results


def table_grid(rng):
    print("\nTable 280. A resonance with Q 50 at 1 kHz on the FRA page's default grid, with and without the")
    print("automatic refinement (plan Section 108.10), fitted by rfp-sk then refined (2 poles, 0 zeros).\n")
    out = []
    for refine in (False, True):
        c = case_d(rng, refine)
        fit = fit_rfp(c["f"], c["h"], c["sig"], 2, 0, iters=30)
        nl = refine_nl(c["f"], c["h"], c["sig"], fit)
        sm = summary(c["f"], c["h"], c["sig"], nl, c["poles"], n_par=nl["n_par"], model=nl["model"])
        f1, q1 = natural([p for p in nl["poles"] if p.imag > 0][0]) if any(p.imag > 0 for p in nl["poles"]) \
            else (math.nan, math.nan)
        print(f"  {'refined' if refine else 'grid only':10s} points {len(c['f']):4d}, within the half-power band "
              f"{c['n_half']:3d}; f0 {f1:9.3f} Hz, Q {q1:7.3f}; chi2/nu {sm['chi2']:.3g}")
        out.append((refine, c, nl, sm))
    return out


def peak_start(f, h, n_poles):
    """A start for the refinement from the response's largest peak, as the 35670A takes its starting estimates from
    peaks (OG p. 16-8): the natural frequency at the largest |H|, Q from the points within 3 dB of it (at least the
    spacing of the points there), the other poles real and spread over the band."""
    i = int(np.argmax(np.abs(h)))
    f0 = float(f[i])
    above = f[np.abs(h) >= np.abs(h[i]) / math.sqrt(2.0)]
    lo = max(1, i) - 1
    width = max(float(above.max() - above.min()), float(f[min(len(f) - 1, i + 1)] - f[lo]) / 2.0)
    poles = pair(f0, max(0.6, f0 / width))
    for x in np.geomspace(float(f.min()), float(f.max()), max(0, n_poles - 2)):
        poles.append(complex(-x, 0.0))
    return poles


def table_bias(n_seeds=50):
    """At a low SNR the linearised fit is biased by the noise in H, which its denominator's columns carry (HP Journal,
    January 1987, pp. 35 to 36; US 4,654,809, Eq. 46); the maximum-likelihood refinement is not. n_seeds noise draws on
    response A with 10 % noise and on response D's refined grid with the noise 20 dB below the peak. Where the
    reweighting ends with no good fit, the refinement is started from the largest peak as well, and the better of the
    two refinements kept."""
    print(f"\nTable 276. The mean error of the resonance's frequency and Q over {n_seeds} noise draws (with its")
    print("standard error), the reweighted orthonormal fit, its nonlinear refinement, and the refinement with a start")
    print("from the largest peak where the reweighting ends with no good fit (chi2/nu over 1 + 3 sqrt(2/nu)).\n")
    rng = np.random.default_rng(RNG_SEED + 1)
    out = []
    fa = np.geomspace(20.0, 20000.0, 128)
    za, pa = [0j], [complex(-20.0, 0.0)] + pair(1000.0, 5.0)
    ha = eval_pz(fa, 1000.0 ** 2, za, pa)
    sa = 0.1 * np.abs(ha)  # 10 % of |H| at each point: 20 dB
    cd = case_d(np.random.default_rng(RNG_SEED), True)  # the refined grid of Table 280's second row
    fd, pd_ = cd["f"], cd["poles"]
    hd = eval_pz(fd, 1000.0 ** 2, [], pd_)
    sd = np.full(fd.size, 0.1 * 50.0)  # 20 dB below the peak of 50
    for name, f, h0, sig, nz, npl, q0 in [("A, 10 % noise", fa, ha, sa, 1, 3, 5.0),
                                          ("D refined, 20 dB at the peak", fd, hd, sd, 0, 2, 50.0)]:
        lin, ml, best, n_bad = [], [], [], 0
        for _ in range(n_seeds):
            h = h0 + sig * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)) / math.sqrt(2.0)
            fit = fit_rfp(f, h, sig, npl, nz, iters=30)
            nl = refine_nl(f, h, sig, fit)
            chosen = nl
            if score(f, h, sig, fit, "chi2") > 1.0:
                n_bad += 1
                alt = refine_nl(f, h, sig, dict(zeros=list(fit["zeros"]), poles=peak_start(f, h, npl), k=fit["k"]))
                if chi2_nu(f, h, sig, alt["model"], alt["n_par"]) < chi2_nu(f, h, sig, nl["model"], nl["n_par"]):
                    chosen = alt
            for store, ft in ((lin, fit), (ml, nl), (best, chosen)):
                ups = [p for p in ft["poles"] if p.imag > 0]
                if not ups:
                    store.append((math.nan, math.nan))
                    continue
                f1, q1 = natural(min(ups, key=lambda p: abs(abs(p) - 1000.0)))
                store.append((f1 / 1000.0 - 1.0, q1 / q0 - 1.0))
        print(f"  {name}: the reweighting ends with no good fit in {n_bad} of {n_seeds} draws")
        for label, store in (("reweighted", lin), ("+ refinement", ml), ("+ peak start", best)):
            a = np.array(store)
            ok = a[np.isfinite(a[:, 0])]
            m, s = ok.mean(axis=0), ok.std(axis=0, ddof=1) / math.sqrt(len(ok))
            print(f"    {label:13s} df/f {m[0]:+.2e} +- {s[0]:.1e}   dQ/Q {m[1]:+.2e} +- {s[1]:.1e}"
                  f"   (spread of dQ/Q {ok[:, 1].std(ddof=1):.1e}; {len(ok)} of {len(a)} with a resonance)")
            out.append((name, label, m, s, len(ok), n_bad))
    return out


def test_rates(cases):
    """How often the test of Eq. 456 fails a right model: the chi-square tail beyond nu (1 + k sqrt(2 / nu)) at each
    response's own nu = 2M - (1 + P + Z) (scipy.stats.chi2)."""
    from scipy.stats import chi2
    print("\nThe test of Eq. 456 on a right model: one failure in N fits, at each response's own nu.\n")
    for c in cases:
        nu = 2 * len(c["f"]) - (1 + c["n_p"] + c["n_z"])
        rates = []
        for k in (2.0, 3.0, 5.0):
            p_fail = chi2.sf(nu * (1.0 + k * math.sqrt(2.0 / nu)), nu)
            rates.append(f"k = {k:g}: 1 in {1.0 / p_fail:,.0f}")
        print(f"  {c['name']} (nu = {nu}): " + "; ".join(rates))


def main():
    rng = np.random.default_rng(RNG_SEED)
    t0 = time.perf_counter()
    ca, cb, cc, ce = case_a(rng), case_b(rng), case_c(rng), case_e(rng)
    print(f"Cases: A {len(ca['f'])} points, B {len(cb['f'])}, C {len(cc['f'])}, E {len(ce['f'])}")
    table_methods([ca, cb, cc, ce])
    table_conditioning(cb)
    table_delay(ca)
    test_rates([ca, cb, cc, ce])
    table_max_order([ca, cb, cc, ce], test="chi2")
    table_max_order([ca, cb, cc], test="hp")
    table_fixed_order(ca)
    table_grid(rng)
    table_weights([ca, cc])
    table_bias()
    print(f"\nTotal {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
