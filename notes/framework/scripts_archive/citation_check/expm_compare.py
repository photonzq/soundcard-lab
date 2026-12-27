"""Section 167.6's comparison: gateway/src/pz_fit.cpp's mat_expm (ported operation for operation) against SciPy's
scipy.linalg.expm, both against a 50-digit reference, on the matrices that pz_time_response exponentiates.

pz_time_response takes this path only when two poles lie within 1e-6 of each other (relative). It scales the poles by
w_scale = max|p| (so the largest scaled pole has modulus 1), builds the (P+1) x (P+1) matrix A_aug = [[A, B], [0, 0]]
with A the companion matrix of the scaled denominator and B = e_P, and exponentiates h * A_aug with h = w_scale * dt;
it then marches the impulse state from B and the step state from e_{P+1} by that one matrix, one product per sample.
The FRA page asks for 1000 samples (frontend/web/fra.js, timeDataForEntry), so the march here runs 1000 steps.

For each pole set and step h the script prints:
  s       the squarings of mat_expm's rule and the 1-norm of h * A_aug;
  matrix  ||Phi - Phi_ref||_1 / ||Phi_ref||_1 for mat_expm and for SciPy (Phi_ref: mpmath.expm at 50 digits of the same
          double matrix; checked against 70 digits);
  step    max over the 1000 samples of |s - s_ref| over max|s_ref| (the step settles at 1 but a resonance rings far
          above it), with the march done in double by the code's loop order from each Phi, and from Phi_ref rounded to
          double (the march's own floor);
  impulse the same for the impulse response, over max|h_ref|.
The reference march uses Phi_ref at 50 digits. Runs in about half a minute. Optional argument: a CSV path for the
rows (read by fig_expm_compare.py).
"""
import math
import sys
import time

import mpmath as mp
import numpy as np
import scipy
import scipy.linalg

N_STEPS = 1000


# ---- the C++ code, operation for operation ------------------------------------------------------------------------
def mat_mul_sq(a, b, n):
    """pz_fit.cpp mat_mul_sq: c[i][j] += a[i][k] * b[k][j], loops i, k, j, zero a[i][k] skipped."""
    c = [0.0] * (n * n)
    for i in range(n):
        for k in range(n):
            aik = a[i * n + k]
            if aik == 0.0:
                continue
            for j in range(n):
                c[i * n + j] += aik * b[k * n + j]
    return c


def mat_expm(a, n):
    """pz_fit.cpp mat_expm: largest row sum halved to <= 1/4 (at most 40 times), Taylor terms k = 1..14 multiplied by
    the rounded 1/k, then s squarings. Returns (exp(A), s)."""
    a = list(a)
    norm1 = 0.0
    for i in range(n):
        row = 0.0
        for j in range(n):
            row += abs(a[i * n + j])
        if row > norm1:
            norm1 = row
    s = 0
    while norm1 > 0.25 and s < 40:
        norm1 *= 0.5
        s += 1
    if s > 0:
        inv = math.ldexp(1.0, -s)
        a = [v * inv for v in a]
    total = [0.0] * (n * n)
    term = [0.0] * (n * n)
    for i in range(n):
        total[i * n + i] = term[i * n + i] = 1.0
    for k in range(1, 15):
        term = mat_mul_sq(term, a, n)
        inv_k = 1.0 / k
        for i in range(n * n):
            term[i] *= inv_k
            total[i] += term[i]
    for _ in range(s):
        total = mat_mul_sq(total, total, n)
    return total, s


def real_monic_poly(roots):
    """pz_fit.cpp real_monic_poly: ascending coefficients of prod (x - r), real parts kept."""
    c = [complex(1.0, 0.0)]
    for r in roots:
        nxt = [complex(0.0, 0.0)] * (len(c) + 1)
        for i in range(len(c)):
            nxt[i] -= c[i] * r
            nxt[i + 1] += c[i]
        c = nxt
    return [v.real for v in c]


def build(poles_scaled):
    """A_aug of pz_time_response (row-major, dim = P + 1) and c_vec for an all-pole model with DC gain 1."""
    P = len(poles_scaled)
    den = real_monic_poly(poles_scaled)          # den[P] == 1
    dim = P + 1
    a_aug = [0.0] * (dim * dim)
    for i in range(P - 1):
        a_aug[i * dim + i + 1] = 1.0
    for j in range(P):
        a_aug[(P - 1) * dim + j] = -den[j]
    a_aug[(P - 1) * dim + P] = 1.0
    # H(s') = k_s / den(s'); DC gain 1 needs k_s = den(0) = den[0]; Z = 0 so d0 = 0 and c_vec = k_s * num_c = [k_s, 0...]
    c_vec = [0.0] * P
    c_vec[0] = den[0]
    return a_aug, c_vec, dim


def march(phi, dim, P, c_vec, steps):
    """pz_time_response's loop: impulse state from column P-1 of the first matrix (here u0 = 0, so B itself), step
    state from e_P; each sample h = sum c_j x_j, s = d0 + sum c_j z_j, then x <- Phi x, z <- Phi z."""
    x = [0.0] * dim
    z = [0.0] * dim
    x[P - 1] = 1.0
    z[P] = 1.0
    imp, stp = [], []
    for i in range(steps):
        hv, sv = 0.0, 0.0
        for j in range(P):
            hv += c_vec[j] * x[j]
            sv += c_vec[j] * z[j]
        imp.append(hv)
        stp.append(sv)
        if i + 1 < steps:
            nx, nz = [0.0] * dim, [0.0] * dim
            for r in range(dim):
                sx, sz = 0.0, 0.0
                for col in range(dim):
                    m = phi[r * dim + col]
                    sx += m * x[col]
                    sz += m * z[col]
                nx[r], nz[r] = sx, sz
            x, z = nx, nz
    return imp, stp


def march_mp(phi_mp, dim, P, c_vec, steps):
    x = mp.matrix(dim, 1)
    z = mp.matrix(dim, 1)
    x[P - 1] = 1
    z[P] = 1
    c = [mp.mpf(v) for v in c_vec]
    imp, stp = [], []
    for i in range(steps):
        imp.append(sum(c[j] * x[j] for j in range(P)))
        stp.append(sum(c[j] * z[j] for j in range(P)))
        if i + 1 < steps:
            x = phi_mp * x
            z = phi_mp * z
    return imp, stp


def norm1(m, dim):
    return max(sum(abs(m[r * dim + c]) for r in range(dim)) for c in range(dim))


# ---- the cases ------------------------------------------------------------------------------------------------------
def resonance(zeta, k):
    """k repeated pairs at modulus 1 with damping ratio zeta."""
    p = complex(-zeta, math.sqrt(1.0 - zeta * zeta))
    return [p, p.conjugate()] * k


CASES = [(f"(s+1)^{P}", [complex(-1.0, 0.0)] * P) for P in (2, 4, 6, 8, 10, 12)]
CASES += [(f"pair zeta=0.1, x{k}", resonance(0.1, k)) for k in (1, 2, 3, 4)]
CASES += [(f"pair zeta=0.01, x{k}", resonance(0.01, k)) for k in (2, 4)]
CASES += [("-1 x2, -0.01 x2", [complex(-1.0)] * 2 + [complex(-0.01)] * 2),
          ("-1 x3, -0.001", [complex(-1.0)] * 3 + [complex(-0.001)]),
          ("-0.01 x2, -1", [complex(-0.01)] * 2 + [complex(-1.0)]),
          ("-0.001 x3, -1", [complex(-0.001)] * 3 + [complex(-1.0)])]
STEPS = (0.01, 0.1, 1.0, 10.0, 100.0)


def main():
    print(f"SciPy {scipy.__version__}, NumPy {np.__version__}, mpmath {mp.__version__}, Python {sys.version.split()[0]}; "
          f"{N_STEPS} samples per march")
    print(f"{'poles (scaled)':22s} {'h':>6s} {'s':>3s} {'||hA||1':>9s} | {'matrix: mat_expm':>16s} {'SciPy':>9s} | "
          f"{'step: mat_expm':>14s} {'SciPy':>9s} {'floor':>9s} | {'impulse: mat_expm':>17s} {'SciPy':>9s} {'floor':>9s}")
    t0 = time.time()
    worst = {"mm": 0.0, "ms": 0.0, "sm": 0.0, "ss": 0.0, "sf": 0.0}
    rows = ["case,h,s,norm1_hA,matrix_mat_expm,matrix_scipy,step_mat_expm,step_scipy,step_floor,"
            "impulse_mat_expm,impulse_scipy,impulse_floor"]
    for name, poles in CASES:
        a_aug, c_vec, dim = build(poles)
        P = dim - 1
        for h in STEPS:
            a_dt = [v * h for v in a_aug]
            phi_t, s = mat_expm(a_dt, dim)
            phi_s = list(np.asarray(scipy.linalg.expm(np.array(a_dt).reshape(dim, dim))).ravel())
            mp.mp.dps = 50
            ref = mp.expm(mp.matrix([[mp.mpf(a_dt[r * dim + c]) for c in range(dim)] for r in range(dim)]))
            mp.mp.dps = 70
            ref70 = mp.expm(mp.matrix([[mp.mpf(a_dt[r * dim + c]) for c in range(dim)] for r in range(dim)]))
            ref_l = [ref[r, c] for r in range(dim) for c in range(dim)]
            chk = max(abs(ref70[r, c] - ref[r, c]) for r in range(dim) for c in range(dim))
            mp.mp.dps = 50
            rn = norm1(ref_l, dim)
            e_t = float(norm1([mp.mpf(phi_t[i]) - ref_l[i] for i in range(dim * dim)], dim) / rn)
            e_s = float(norm1([mp.mpf(phi_s[i]) - ref_l[i] for i in range(dim * dim)], dim) / rn)
            phi_r = [float(v) for v in ref_l]
            imp_ref, stp_ref = march_mp(ref, dim, P, c_vec, N_STEPS)
            imax = max(abs(v) for v in imp_ref)
            smax = max(abs(v) for v in stp_ref)
            res = {}
            for key, phi in (("t", phi_t), ("s", phi_s), ("r", phi_r)):
                imp, stp = march(phi, dim, P, c_vec, N_STEPS)
                res[key] = (float(max(abs(mp.mpf(stp[i]) - stp_ref[i]) for i in range(N_STEPS)) / smax),
                            float(max(abs(mp.mpf(imp[i]) - imp_ref[i]) for i in range(N_STEPS)) / imax))
            worst["mm"] = max(worst["mm"], e_t)
            worst["ms"] = max(worst["ms"], e_s)
            worst["sm"] = max(worst["sm"], res["t"][0])
            worst["ss"] = max(worst["ss"], res["s"][0])
            worst["sf"] = max(worst["sf"], res["r"][0])
            flag = "" if chk < 1e-30 * max(1.0, float(rn)) else f"  (50 vs 70 digits differ by {float(chk):.1e})"
            print(f"{name:22s} {h:6g} {s:3d} {float(norm1(a_dt, dim)):9.3g} | {e_t:16.2e} {e_s:9.2e} | "
                  f"{res['t'][0]:14.2e} {res['s'][0]:9.2e} {res['r'][0]:9.2e} | {res['t'][1]:17.2e} {res['s'][1]:9.2e} "
                  f"{res['r'][1]:9.2e}{flag}")
            rows.append(f"\"{name}\",{h},{s},{float(norm1(a_dt, dim))},{e_t},{e_s},{res['t'][0]},{res['s'][0]},"
                        f"{res['r'][0]},{res['t'][1]},{res['s'][1]},{res['r'][1]}")
            sys.stdout.flush()
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            f.write("\n".join(rows) + "\n")
    print(f"worst matrix error: mat_expm {worst['mm']:.2e}, SciPy {worst['ms']:.2e}; worst step error: mat_expm "
          f"{worst['sm']:.2e}, SciPy {worst['ss']:.2e}, floor {worst['sf']:.2e}; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
