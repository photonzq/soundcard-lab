"""Reference data for gateway/checks/expm_check.cpp (framework_plan.md, Section 167.7): SciPy's exponential of each
test matrix, the Pade degree m and the squarings s that SciPy chooses for it, and a 50-digit reference.

SciPy does not report m and s. They are recovered by a mirror of SciPy's C code (scipy/linalg/src/batched_linalg/
_matfuncs_expm.c on the main branch: matrix_exponential_d, pick_pade_structure_d, pade_UV_calc_d) that makes the same
BLAS and LAPACK calls through scipy.linalg.blas and scipy.linalg.lapack, on the same Fortran-ordered operands. The
installed release, 1.18.1 (scipy/linalg/src/_matfuncs_expm.c at v1.18.1), differs from main in two places: its last
product for m = 13 has beta = 1 and so adds A^6 to U, and its triangular superdiagonal is (e^b - e^a) / (b - a). The
mirror has both as a variant; the 1.18.1 variant is compared with scipy.linalg.expm for every case, and a bit-for-bit
agreement shows that the mirror makes SciPy's calls. The reference written for the check is the main variant: SciPy's
main code run through the installed SciPy's BLAS and LAPACK, the code that pz_fit.cpp ports.

The script also recomputes the constants that pz_fit.cpp copies from SciPy: u / |c_{2m+1}| = 2^-53 (2m)! (2m + 1)! /
(m!)^2 and the Pade coefficients b_j = (2m - j)! / (j! (m - j)!), against the literals.

Usage: python expm_reference.py <repository root>   (writes gateway/checks/data/expm_reference.json)
"""
import json
import math
import os
import sys
from fractions import Fraction

import mpmath as mp
import numpy as np
import scipy
import scipy.linalg
from scipy.linalg import blas, lapack

THETA = [1.495585217958292e-002, 2.539398330063230e-001, 9.504178996162932e-001, 2.097847961257068e+000, 4.25]
COEFF = [1.1191048088221578e-11, 1.1167770708198077e-06, 4.9826124310493469e-01, 6.5662862500000000e+05,
         1.2573361865339437e+19]
B = {3: [120.0, 60.0, 12.0],
     5: [30240.0, 15120.0, 3360.0, 420.0, 30.0],
     7: [17297280.0, 8648640.0, 1995840.0, 277200.0, 25200.0, 1512.0, 56.0],
     9: [17643225600.0, 8821612800.0, 2075673600.0, 302702400.0, 30270240.0, 2162160.0, 110880.0, 3960.0, 90.0],
     13: [64764752532480000.0, 32382376266240000.0, 7771770303897600.0, 1187353796428800.0, 129060195264000.0,
          10559470521600.0, 670442572800.0, 33522128640.0, 1323241920.0, 40840800.0, 960960.0, 16380.0, 182.0]}


def check_constants():
    print("constants: value, reference (the literal), relative error, tolerance")
    for i, m in enumerate((3, 5, 7, 9, 13)):
        exact = Fraction(math.factorial(2 * m) * math.factorial(2 * m + 1), math.factorial(m) ** 2) / 2 ** 53
        v = float(exact)
        v32 = float(np.float32(v))
        print(f"  u/|c_{2 * m + 1}| (m = {m:2d}): exact {v!r}, SciPy's literal {COEFF[i]!r} (relative difference "
              f"{abs(v - COEFF[i]) / v:.2e}); the literal is the float32 rounding of the exact value: "
              f"{'yes' if v32 == COEFF[i] else 'NO'}")
    for m, bs in B.items():
        worst = 0
        for j, lit in enumerate(bs):
            exact = math.factorial(2 * m - j) // (math.factorial(j) * math.factorial(m - j))
            worst = max(worst, abs(float(exact) - lit))
            if float(exact) != lit:
                print(f"  b_{j} (m = {m}) {float(exact)!r} differs from {lit!r}")
        print(f"  b_j (m = {m:2d}), j = 0..{m - 1}: largest difference from the literals {worst} (0 expected) "
              f"{'ok' if worst == 0 else 'FAIL'}")


# ---- the mirror of SciPy's C code ----------------------------------------------------------------------------------
def norm1(x):
    """dnorm1: each column summed from the first row down, the largest kept."""
    n = x.shape[0]
    best = 0.0
    for j in range(n):
        col = 0.0
        for i in range(n):
            col += abs(float(x[i, j]))
        if col > best:
            best = col
    return best


def largest(v):
    t = 0.0
    for x in v:
        if x > t:
            t = float(x)
    return t


def pick(am):
    """pick_pade_structure_d on am = [A, ...] (Fortran arrays); returns m, s and the (scaled) powers."""
    a = am[0]
    n = a.shape[0]
    absa = np.asfortranarray(np.abs(a))
    w = np.ones(n)

    def spin(k):
        nonlocal w
        for _ in range(k):
            w = blas.dgemv(1.0, absa, w, trans=1)

    spin(1)
    norm_a = largest(w)
    a2 = blas.dgemm(1.0, a, a)
    a4 = blas.dgemm(1.0, a2, a2)
    a6 = blas.dgemm(1.0, a4, a2)
    am[1:4] = [a2, a4, a6]
    d4 = norm1(a4) ** 0.25
    d6 = norm1(a6) ** (1.0 / 6.0)
    eta0 = max(d4, d6)
    eta1 = eta0
    spin(6)
    if eta0 < THETA[0] and largest(w) / norm_a / COEFF[0] <= 1.0:
        return 3, 0
    spin(4)
    if eta1 < THETA[1] and largest(w) / norm_a / COEFF[1] <= 1.0:
        return 5, 0
    a8 = blas.dgemm(1.0, a4, a4)
    am[4] = a8
    d8 = norm1(a8) ** 0.125
    eta2 = max(d6, d8)
    spin(4)
    if eta2 < THETA[2] and largest(w) / norm_a / COEFF[2] <= 1.0:
        return 7, 0
    spin(4)
    if eta2 < THETA[3] and largest(w) / norm_a / COEFF[3] <= 1.0:
        return 9, 0
    a10 = blas.dgemm(1.0, a6, a4)
    d10 = norm1(a10) ** 0.1
    eta3 = max(d8, d10)
    eta4 = min(eta2, eta3)
    s_norm = 0 if norm_a <= THETA[4] else math.ceil(math.log2(norm_a / THETA[4]))
    s = 0 if eta4 <= THETA[4] else math.ceil(math.log2(eta4 / THETA[4]))
    if s != 0:
        absa = absa * 2.0 ** -s
        w = w * 2.0 ** (-19 * s)
        norm_a *= 2.0 ** -s
    spin(8)
    ratio = largest(w) / norm_a / COEFF[4]
    ell = math.ceil(math.log2(ratio) / 26.0) if ratio > 0 else -math.inf
    if ell > 0:
        s += ell
    if s != 0:
        am[0] = np.asfortranarray(am[0] * 2.0 ** -s)
        am[1] = np.asfortranarray(am[1] * 4.0 ** -s)
        am[2] = np.asfortranarray(am[2] * 16.0 ** -s)
        am[3] = np.asfortranarray(am[3] * 64.0 ** -s)
    del s_norm  # used only when a power overflows, which no case here does
    return 13, s


def pade(am, m, variant):
    """pade_UV_calc_d, then r_m = I + 2 (V - U)^-1 U by dgetrf and dgetrs("T") on U^T, as SciPy solves it. variant
    "1.18.1" keeps that release's beta = 1 in the last product for m = 13, which adds A^6 to U; main has beta = 0."""
    a, a2, a4, a6, a8 = am
    n = a.shape[0]
    eye = np.eye(n)
    b = B[m]
    if m == 3:
        u = blas.dgemm(1.0, a2, a, beta=b[1], c=np.asfortranarray(a.copy()))
        v = np.asfortranarray(b[2] * a2 + b[0] * eye)
    elif m == 5:
        t = np.asfortranarray(a4 + b[3] * a2 + b[1] * eye)
        u = blas.dgemm(1.0, t, a)
        v = np.asfortranarray(b[4] * a4 + b[2] * a2 + b[0] * eye)
    elif m == 7:
        t = np.asfortranarray(a6 + b[5] * a4 + b[3] * a2 + b[1] * eye)
        v = np.asfortranarray(b[6] * a6 + b[4] * a4 + b[2] * a2 + b[0] * eye)
        u = blas.dgemm(1.0, t, a)
    elif m == 9:
        t = np.asfortranarray(a8 + b[7] * a6 + b[5] * a4 + b[3] * a2 + b[1] * eye)
        v = np.asfortranarray(b[8] * a8 + b[6] * a6 + b[4] * a4 + b[2] * a2 + b[0] * eye)
        u = blas.dgemm(1.0, t, a)
    else:
        nmat = np.asfortranarray(b[7] * a6 + b[5] * a4 + b[3] * a2 + b[1] * eye)
        q = np.asfortranarray(b[12] * a6 + b[10] * a4 + b[8] * a2)
        r = np.asfortranarray(b[6] * a6 + b[4] * a4 + b[2] * a2 + b[0] * eye)
        work = np.asfortranarray(a6 + b[11] * a4 + b[9] * a2)
        v = blas.dgemm(1.0, q, a6, beta=1.0, c=r)
        inner = blas.dgemm(1.0, work, a6, beta=1.0, c=nmat)
        if variant == "1.18.1":
            u = blas.dgemm(1.0, inner, a, beta=1.0, c=np.asfortranarray(a6.copy()))
        else:
            u = blas.dgemm(1.0, inner, a)
    d = np.asfortranarray(v - u)
    lu, piv, info = lapack.dgetrf(d)
    assert info == 0
    x, info = lapack.dgetrs(lu, piv, np.asfortranarray(u.T), trans=1)
    assert info == 0
    x = 2.0 * x
    x[np.diag_indices(n)] += 1.0
    return np.asfortranarray(x.T)


def mirror(a_rowmajor, variant="main"):
    """matrix_exponential_d. variant "main" is SciPy's main branch (the code ported to pz_fit.cpp); "1.18.1" is that
    release: beta = 1 in pade() and the superdiagonal of the triangular case as (e^{d_{i+1}} - e^{d_i}) / diff."""
    a = np.array(a_rowmajor, dtype=float)
    n = a.shape[0]
    lb = max([i - j for i in range(n) for j in range(n) if i > j and a[i, j] != 0.0], default=0)
    ub = max([j - i for i in range(n) for j in range(n) if j > i and a[i, j] != 0.0], default=0)
    if lb == 0 and ub == 0:
        return np.diag(np.exp(np.diag(a))), 0, 0
    triangular, lower = (lb == 0 or ub == 0), ub == 0
    diag = np.diag(a).copy()
    sd = np.array([a[i + 1, i] if lower else a[i, i + 1] for i in range(n - 1)])
    am = [np.asfortranarray(a.copy()), None, None, None, None]
    m, s = pick(am)
    x = pade(am, m, variant)
    for it in range(s - 1, -1, -1):
        x = blas.dgemm(1.0, x, x)
        if triangular:
            scale = 2.0 ** -it
            for i in range(n - 1):
                d_i, d_ip1 = diag[i] * scale, diag[i + 1] * scale
                diff = d_ip1 - d_i
                if diff == 0.0:
                    es = math.exp(d_i)
                elif variant == "1.18.1":
                    es = (math.exp(d_ip1) - math.exp(d_i)) / diff
                else:
                    es = math.exp(max(d_i, d_ip1)) * -math.expm1(-abs(diff)) / abs(diff)
                x[i, i] = math.exp(d_i)
                if lower:
                    x[i + 1, i] = es * sd[i] * scale
                else:
                    x[i, i + 1] = es * sd[i] * scale
            x[n - 1, n - 1] = math.exp(diag[n - 1] * scale)
    return np.array(x), m, s


# ---- the cases -------------------------------------------------------------------------------------------------------
def a_aug(poles, h):
    """pz_time_response's A_aug for scaled poles (largest modulus 1), times the step h."""
    c = [complex(1.0, 0.0)]
    for r in poles:
        nxt = [complex(0.0, 0.0)] * (len(c) + 1)
        for i in range(len(c)):
            nxt[i] -= c[i] * r
            nxt[i + 1] += c[i]
        c = nxt
    den = [v.real for v in c]
    P = len(poles)
    dim = P + 1
    a = np.zeros((dim, dim))
    for i in range(P - 1):
        a[i, i + 1] = 1.0
    for j in range(P):
        a[P - 1, j] = -den[j]
    a[P - 1, P] = 1.0
    return a * h


def pair(zeta, k):
    p = complex(-zeta, math.sqrt(1.0 - zeta * zeta))
    return [p, p.conjugate()] * k


def cases():
    out = []
    for P in (2, 4, 8, 12):
        for h in (0.01, 0.1, 1.0, 10.0, 100.0):
            out.append((f"A_aug of (s+1)^{P}, h = {h:g}", a_aug([complex(-1.0)] * P, h)))
    for h in (0.1, 1.0, 10.0):
        out.append((f"A_aug of four pairs, zeta = 0.01, h = {h:g}", a_aug(pair(0.01, 4), h)))
    out.append(("A_aug of -0.001 three times and -1, h = 10", a_aug([complex(-0.001)] * 3 + [complex(-1.0)], 10.0)))
    rng = np.random.default_rng(167)
    for n, target in ((2, 1e-3), (3, 0.05), (5, 0.5), (5, 1.5), (8, 3.0), (12, 50.0)):
        x = rng.standard_normal((n, n))
        out.append((f"random {n} x {n}, ||A||_1 = {target:g}", x * (target / norm1(x))))
    x = rng.standard_normal((4, 4))
    x = x * (1e3 / norm1(x))
    x = x - (max(np.linalg.eigvals(x).real) + 1.0) * np.eye(4)  # eigenvalues at -1 and below: exp(A) finite
    out.append(("random 4 x 4 of ||A||_1 near 1e3, shifted to eigenvalues <= -1", x))
    for b in (1e3, 1e8):
        out.append((f"upper triangular [[1, b], [0, -1]], b = {b:g} (Al-Mohy & Higham, Eq. (1.2))",
                    np.array([[1.0, b], [0.0, -1.0]])))
    out.append(("upper triangular [[0.9, 500], [0, -0.5]] (Al-Mohy & Higham, Eq. (1.9))",
                np.array([[0.9, 500.0], [0.0, -0.5]])))
    low = np.tril(rng.standard_normal((5, 5)))
    out.append(("lower triangular 5 x 5, ||A||_1 = 20", low * (20.0 / norm1(low))))
    out.append(("strictly upper triangular, 6 above the diagonal (Moler & Van Loan, Section 3, Method 4)",
                np.array([[0, 6, 0, 0], [0, 0, 6, 0], [0, 0, 0, 6], [0, 0, 0, 0]], dtype=float)))
    out.append(("[[-49, 24], [-64, 31]] (Moler & Van Loan, Section 3, Method 1)",
                np.array([[-49.0, 24.0], [-64.0, 31.0]])))
    out.append(("diagonal (-1, 0.5, 2)", np.diag([-1.0, 0.5, 2.0])))
    out.append(("1 x 1 [[0.7]]", np.array([[0.7]])))
    return out


def ref_expm(a, dps):
    mp.mp.dps = dps
    n = a.shape[0]
    e = mp.expm(mp.matrix([[mp.mpf(float(a[i, j])) for j in range(n)] for i in range(n)]))
    return [[e[i, j] for j in range(n)] for i in range(n)]


def relerr(x, ref):
    n = len(ref)
    num = max(sum(abs(mp.mpf(float(x[i, j])) - ref[i][j]) for i in range(n)) for j in range(n))
    den = max(sum(abs(ref[i][j]) for i in range(n)) for j in range(n))
    return float(num / den)


def main():
    root = sys.argv[1]
    print(f"SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__}")
    check_constants()
    rows = []
    print("Each case: m and s of SciPy's main code (the mirror); the 1.18.1 mirror against the installed "
          "scipy.linalg.expm; main against 1.18.1; the relative 1-norm error of main and of 1.18.1 against 50 digits.")
    print(f"{'case':66s} {'m':>2s} {'s':>2s} {'1.18.1 mirror':>13s} {'main-1.18.1':>11s} {'err main':>9s} "
          f"{'err 1.18.1':>10s}")
    all_bitwise = True
    for name, a in cases():
        e_installed = scipy.linalg.expm(a)
        e_1181, m1, s1 = mirror(a, "1.18.1")
        e_main, m, s = mirror(a, "main")
        scale = max(np.max(np.abs(e_installed)), 1e-300)
        same = float(np.max(np.abs(e_1181 - e_installed)) / scale)
        all_bitwise = all_bitwise and same == 0.0 and (m1, s1) == (m, s)
        gap = float(np.max(np.abs(e_main - e_installed)) / scale)
        ref50 = ref_expm(a, 50)
        ref70 = ref_expm(a, 70)
        n = a.shape[0]
        agree = max(abs(ref70[i][j] - ref50[i][j]) for i in range(n) for j in range(n))
        mp.mp.dps = 50
        err_main = relerr(e_main, ref50)
        err_1181 = relerr(e_installed, ref50)
        big = max(abs(v) for r in ref50 for v in r)
        flag = "" if agree <= mp.mpf(10) ** -40 * max(1, big) else " (50 and 70 digits differ)"
        bitwise = "bit-equal" if same == 0.0 else f"{same:.1e}"
        print(f"{name[:66]:66s} {m:2d} {s:2d} {bitwise:>13s} {gap:11.1e} {err_main:9.1e} {err_1181:10.1e}{flag}")
        rows.append({"name": name, "n": n, "a": [float(v) for v in a.ravel()],
                     "expm": [float(v) for v in e_main.ravel()],
                     "ref": [float(ref50[i][j]) for i in range(n) for j in range(n)],
                     "m": m, "s": s, "scipy_error": err_main})
    print(f"the 1.18.1 mirror reproduces the installed SciPy bit for bit in every case: {all_bitwise}")
    out = os.path.join(root, "gateway", "checks", "data", "expm_reference.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"source": "notes/framework/scripts_archive/pz_fit/expm_reference.py",
                   "note": "expm: SciPy's main code run through SciPy " + scipy.__version__ + "'s BLAS and LAPACK; "
                           "ref: 50 digits; scipy_error: expm against ref, relative, 1-norm",
                   "cases": rows}, f, indent=0)
        f.write("\n")
    print(f"wrote {out}: {len(rows)} cases")


if __name__ == "__main__":
    main()
