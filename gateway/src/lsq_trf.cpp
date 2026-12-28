// Bounded nonlinear least squares by the Trust Region Reflective (TRF) method (lsq_trf.h).
//
// Algorithm: M. A. Branch, T. F. Coleman & Y. Li, "A Subspace, Interior, and Conjugate Gradient Method for Large-Scale
// Bound-Constrained Minimization Problems", SIAM J. Sci. Comput. 21(1), 1-23 (1999),
// https://doi.org/10.1137/S1064827595289108, as SciPy's module docstring of trf.py (lines 1 to 99 at v1.18.1) cites
// it as [STIR]. That docstring explains the method in its own symbols: the Coleman-Li scaling vector v and
// D = diag(v^0.5), the "hat" variables x = D x_h, the trust region ||p_h|| <= Delta in those variables, and the choice
// among a trust-region step cut at the bound, its reflection off the bound and a scaled gradient step. The names below
// (v, dv, d, diag_h, g_h, J_h, p_h, theta) are trf.py's.
// Open-source reference: SciPy `scipy.optimize.least_squares(method='trf')`
// (https://github.com/scipy/scipy/tree/v1.18.1/scipy/optimize/_lsq): this file follows
// scipy/optimize/_lsq/least_squares.py,
// _lsq/trf.py (trf_bounds, select_step), _lsq/common.py (solve_lsq_trust_region, update_tr_radius, CL_scaling_vector,
// make_strictly_feasible, in_bounds, step_size_to_bound, intersect_trust_region, find_active_constraints,
// build_quadratic_1d, minimize_quadratic_1d, evaluate_quadratic, check_termination) and scipy/optimize/_numdiff.py
// (approx_derivative with method "2-point", _compute_absolute_step, _adjust_scheme_to_bounds), all at the tag v1.18.1,
// whose line numbers are given at each function below. SciPy
// is distributed under the BSD-3-Clause licence, copyright the SciPy developers. Only the path least_squares takes for
// method="trf" with bounds, loss="linear", x_scale=1.0, jac="2-point" with diff_step=None (or a callable jac, called
// where least_squares calls it) and tr_solver="exact" is ported; the singular value decomposition, which SciPy takes
// from LAPACK, is written here (Householder QR, then one-sided Jacobi rotations).
#include "lsq_trf.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>

namespace {

const double kEps = std::numeric_limits<double>::epsilon();
const double kInf = std::numeric_limits<double>::infinity();
// SciPy's termination_status = None (trf.py at v1.18.1, line 254), no stopping rule met yet. The value -100 is a design
// choice: any integer outside SciPy's codes -2 to 4 serves, and lsq_trf turns it into 0 at the end, as trf_bounds
// turns None into 0 (line 406).
const int kNoStatus = -100;  // SciPy's termination_status None

double dot(const double* a, const double* b, size_t n) {
    double s = 0.0;
    for (size_t i = 0; i < n; ++i) s += a[i] * b[i];
    return s;
}

double norm2(const std::vector<double>& a) { return std::sqrt(dot(a.data(), a.data(), a.size())); }

// y = J s for a row-major m x n matrix J.
void matvec(const std::vector<double>& J, size_t m, size_t n, const std::vector<double>& s, std::vector<double>* y) {
    y->assign(m, 0.0);
    const double* pj = J.data();
    const double* ps = s.data();
    double* py = y->data();
    for (size_t i = 0; i < m; ++i) py[i] = dot(pj + i * n, ps, n);
}

// g = J^T f (common.py, compute_grad, lines 590 to 595 at v1.18.1): the gradient of the cost 0.5 * sum f_i^2, since
// d/dx_j of 0.5 * sum_i f_i(x)^2 is sum_i f_i * df_i/dx_j = (J^T f)_j.
void compute_grad(const std::vector<double>& J, size_t m, size_t n, const std::vector<double>& f,
                  std::vector<double>* g) {
    g->assign(n, 0.0);
    const double* pj = J.data();
    double* pg = g->data();
    for (size_t i = 0; i < m; ++i) {
        const double fi = f[i];
        const double* row = pj + i * n;
        for (size_t j = 0; j < n; ++j) pg[j] += row[j] * fi;
    }
}

// ---- singular value decomposition ------------------------------------------------------------------------------------

// Householder QR of the M x n column-major matrix a (M >= n) in place: R in the upper triangle, each reflector's
// vector below the diagonal, its leading element in vhead[k] and its factor 2 / (v^T v) in beta[k] (0: no reflection).
//
// Column k (rows k..M-1), x, is mapped onto alpha e_1 by the reflector H = I - beta v v^T with v = x - alpha e_1 and
// beta = 2 / (v^T v). H is orthogonal and symmetric, and H x = alpha e_1 holds whenever |alpha| = ||x||, because then
// v^T x = ||x||^2 - alpha x_0 = (v^T v) / 2. The sign of alpha is chosen opposite to x_0, alpha = -sign(x_0) ||x||,
// so that v_0 = x_0 - alpha = x_0 + sign(x_0) ||x|| adds two numbers of one sign and loses no digits; with the other
// sign v_0 would be the difference of two nearly equal numbers whenever x is close to a multiple of e_1. LAPACK makes
// the same choice, BETA = -SIGN(DLAPY2(ALPHA, XNORM), ALPHA) in Reference-LAPACK SRC/dlarfg.f at the tag v3.12.1
// (lines 157 and 176; BSD-3-Clause licence), where SIGN(a, b) with b = 0 gives +|a| as alpha = -nrm does here for
// x_0 = 0. LAPACK scales v so that its first element is 1 and stores tau = (beta - alpha) / beta instead (line 178);
// here v keeps its natural scale and beta = 2 / (v^T v) is stored, which is the same reflector. LAPACK also skips the
// reflection when the part of x below its first element is zero (TAU = ZERO, line 152); here the reflection is still
// applied then, and only flips the sign of that column's diagonal entry, which changes no singular value.
void householder_qr(double* a, size_t M, size_t n, std::vector<double>* vhead, std::vector<double>* beta) {
    vhead->assign(n, 0.0);
    beta->assign(n, 0.0);
    for (size_t k = 0; k < n; ++k) {
        double* col = a + k * M;
        const double nrm = std::sqrt(dot(col + k, col + k, M - k));
        if (nrm == 0.0) continue;
        const double alpha = col[k] >= 0.0 ? -nrm : nrm;  // the sign that avoids cancellation in v0
        const double v0 = col[k] - alpha;
        const double vtv = v0 * v0 + dot(col + k + 1, col + k + 1, M - k - 1);
        if (vtv == 0.0) continue;
        const double bk = 2.0 / vtv;
        for (size_t j = k + 1; j < n; ++j) {
            double* cj = a + j * M;
            const double w = bk * (v0 * cj[k] + dot(col + k + 1, cj + k + 1, M - k - 1));
            cj[k] -= w * v0;
            for (size_t i = k + 1; i < M; ++i) cj[i] -= w * col[i];
        }
        col[k] = alpha;
        (*vhead)[k] = v0;
        (*beta)[k] = bk;
    }
}

// x <- H_k x for the reflector k stored by householder_qr (H_k is its own inverse and transpose).
void apply_reflector(const double* a, size_t M, size_t k, double v0, double bk, double* x) {
    if (bk == 0.0) return;
    const double* col = a + k * M;
    const double w = bk * (v0 * x[k] + dot(col + k + 1, x + k + 1, M - k - 1));
    x[k] -= w * v0;
    for (size_t i = k + 1; i < M; ++i) x[i] -= w * col[i];
}

// One-sided Jacobi SVD rotations on the n x n column-major matrix w until every column pair satisfies
// |w_p^T w_q| <= n * eps * ||w_p|| * ||w_q||; rotations accumulate in v (set to I). Afterwards the column norms are
// the singular values and the normalised columns are the left singular vectors U_R. Pairs are taken cyclically by rows,
// with no pivoting, for at most 100 sweeps; svd_core sorts the columns afterwards.
//
// This is, statement for statement, Algorithm 4.1 ("One-sided Jacobi for the singular value problem") of J. Demmel and
// K. Veselic, "Jacobi's method is more accurate than QR", LAPACK Working Note 15, October 1989, Section 4, pp. 32-33
// (https://www.netlib.org/lapack/lawnspdf/lawn15.pdf; published as SIAM J. Matrix Anal. Appl. 13(4), 1204-1245
// (1992), https://doi.org/10.1137/0613074). Their symbols map to ours as G -> w, a -> alpha, b -> beta, c -> gamma,
// zeta -> zeta, t -> t, cs -> c, sn -> s, V -> v. Each step is a two-sided Jacobi rotation of the Gram matrix
// W^T W, done without forming it: the rotation of the columns p and q by the angle theta sends the 2 x 2 block
// [alpha gamma; gamma beta] of W^T W to a diagonal one exactly when tan(2 theta) = 2 gamma / (beta - alpha), so that
// after the rotation w_p^T w_q = 0, and the columns of the final w are mutually orthogonal: w = U_R diag(s), with
// R_in v = w, hence R_in = U_R diag(s) v^T. Their stopping rule is the relative one, |c| / sqrt(a b) <= tol (p. 33),
// which Section 4 (p. 32) explains is what gives the singular values their high relative accuracy, as opposed to a
// test of c against the largest entry. The tolerance tol = n * eps used here is a design choice (Demmel and Veselic
// leave tol to the user); so is the cap of 100 sweeps, which only stops a loop that would not converge, since cyclic
// Jacobi converges quadratically in its last sweeps and usually needs 6 to 10 sweeps (H. Rutishauser, "The Jacobi
// Method for Real Symmetric Matrices", Numer. Math. 9(1), 1-10 (1966), https://doi.org/10.1007/BF02165223, the
// paragraphs "Background" and "Applicability", p. 2, for the two-sided method that this one mirrors).
// Open-source implementations of one-sided Jacobi, neither of which this follows step by step:
// - GNU Scientific Library (GSL) `gsl_linalg_SV_decomp_jacobi`, linalg/svd.c at the tag release-2-8, lines 740 to 943
//   (https://git.savannah.gnu.org/cgit/gsl.git/plain/linalg/svd.c?h=release-2-8; GPL-3 licence, cited here, not
//   copied), is J. C. Nash's variant (Compact Numerical Methods for Computers, 1979, Ch. 3, as svd.c's comment at
//   lines 744 and 745 says) and names Demmel and Veselic's Algorithm 4.1 beside it (lines 746 to 748): half-angle
//   cosine and sine from p = 2 w_p.w_q and q = |w_p|^2 - |w_q|^2 (lines 837, 842, 869 and 870), a 90-degree
//   rotation that swaps columns out of norm order during the sweeps (lines 862 to 866), tolerance 10 M eps (line 795),
//   at most max(5 N, 12) sweeps (lines 793 and 798), and columns under the tolerance set to zero (lines 916 to 923).
// - Reference-LAPACK `DGESVJ` / `DGSVJ0` at the tag v3.12.1 (BSD-3-Clause licence),
//   https://github.com/Reference-LAPACK/lapack/blob/v3.12.1/SRC/dgesvj.f and
//   https://github.com/Reference-LAPACK/lapack/blob/v3.12.1/SRC/dgsvj0.f, use the same tangent formula as below
//   (dgesvj.f lines 947 to 973: T = 1 / (THETA + sign * sqrt(1 + THETA^2)), and T = 1 / (2 THETA) beyond
//   BIGTHETA = 1 / sqrt(eps), line 496), with de Rijk's column pivoting, Anda and Park's fast scaled rotations,
//   Drmac's modified transformation when the angle underflows (all three named in dgesvj.f's description, lines 276
//   to 279) and the tolerance sqrt(M) eps when singular vectors are wanted (CTOL = sqrt(M), lines 478 and 479).
void jacobi_rotate(double* w, double* v, size_t n) {
    for (size_t i = 0; i < n * n; ++i) v[i] = 0.0;
    for (size_t i = 0; i < n; ++i) v[i * n + i] = 1.0;
    const double tol = kEps * static_cast<double>(n);
    for (int sweep = 0; sweep < 100; ++sweep) {
        bool rotated = false;
        for (size_t p = 0; p + 1 < n; ++p) {
            for (size_t q = p + 1; q < n; ++q) {
                double* wp = w + p * n;
                double* wq = w + q * n;
                const double alpha = dot(wp, wp, n);
                const double beta = dot(wq, wq, n);
                const double gamma = dot(wp, wq, n);
                if (gamma == 0.0 || std::fabs(gamma) <= tol * std::sqrt(alpha) * std::sqrt(beta)) continue;
                rotated = true;
                // Choose the smaller rotation angle |theta| <= pi/4 satisfying tan(2*theta) = 2*gamma / (beta - alpha)
                // (i.e. cot(2*theta) = zeta = (beta - alpha) / (2*gamma)), so t = tan(theta) = sign(zeta) / (|zeta| +
                // sqrt(1 + zeta^2)). Beyond |zeta| = 1e150, a margin below the 1.3e154 at which zeta^2 overflows an
                // IEEE-754 double (largest ~1.8e308), use the asymptotic t ~= 1 / (2*zeta) (H. Rutishauser, "The Jacobi
                // Method for Real Symmetric Matrices", Numer. Math. 9(1), 1-10, 1966, doi:10.1007/BF02165223).
                // The derivation: t = tan(theta) solves t^2 + 2 zeta t - 1 = 0 (from tan(2 theta) = 2 t / (1 - t^2)
                // = 1 / zeta), whose root of smaller modulus is t = -zeta + sign(zeta) sqrt(1 + zeta^2); written as
                // sign(zeta) / (|zeta| + sqrt(1 + zeta^2)) it has no cancellation. For large |zeta| that is
                // 1 / (2 |zeta|) (1 - 1 / (4 zeta^2) + ...), so 0.5 / |zeta| is exact to rounding once 1 / (4 zeta^2)
                // is below eps, long before 1e150. Rutishauser's ALGOL procedure jacobi takes the same two branches
                // (p. 4 of the paper: theta := 0.5 h / a[p,q]; t := 1 / (abs(theta) + sqrt(1 + theta^2)); and t :=
                // a[p,q] / h, which is 1 / (2 theta), when 100 |a[p,q]| is lost against |h|), with his h = d_q - d_p
                // and a[p,q] standing for our beta - alpha and gamma; Demmel and Veselic's Algorithm 4.1 has the first
                // branch only. The threshold 1e150 itself is a design choice. The rotation is then c = 1 / sqrt(1 +
                // t^2), s = c t (Algorithm 4.1's cs and sn).
                const double zeta = (beta - alpha) / (2.0 * gamma);
                const double az = std::fabs(zeta);
                double t = az > 1e150 ? 0.5 / az : 1.0 / (az + std::sqrt(1.0 + zeta * zeta));
                if (zeta < 0.0) t = -t;
                const double c = 1.0 / std::sqrt(1.0 + t * t);
                const double s = c * t;
                for (size_t i = 0; i < n; ++i) {
                    const double a1 = wp[i], a2 = wq[i];
                    wp[i] = c * a1 - s * a2;
                    wq[i] = s * a1 + c * a2;
                }
                double* vp = v + p * n;
                double* vq = v + q * n;
                for (size_t i = 0; i < n; ++i) {
                    const double a1 = vp[i], a2 = vq[i];
                    vp[i] = c * a1 - s * a2;
                    vq[i] = s * a1 + c * a2;
                }
            }
        }
        if (!rotated) break;
    }
}

// The thin SVD of the M x n column-major matrix acol (destroyed; M >= n >= 1): s descending, v (n x n row-major,
// right singular vectors as columns, as SciPy's V = VT.T), and either u (M x n row-major) or ub = u^T b.
//
// The steps: A = Q [R; 0] by Householder reflections; R v = U_R diag(s) by the one-sided rotations, so that
// A = (Q [U_R; 0]) diag(s) v^T and u = Q [U_R; 0]. Rotating the n x n factor R instead of the tall A makes each
// rotation cost O(n) instead of O(M), which matters because trf_bounds decomposes an (m + n) x n matrix with m up to
// thousands of residuals (pz_fit.cpp's refinement has 2 per point). trf_bounds needs only U^T f, not U itself
// (trf.py line 305, uf = U.T.dot(f_augmented)), so the reflectors are applied to b and the product is formed directly.
// The columns are sorted by descending norm afterwards because solve_lsq_trust_region reads s[0] as the largest and
// s[n - 1] as the smallest singular value (its rank test), as LAPACK returns them; std::stable_sort keeps equal values
// in their order, so that the result does not depend on the sort's implementation.
void svd_core(std::vector<double>* acol, size_t M, size_t n, const double* b, std::vector<double>* s,
              std::vector<double>* v, std::vector<double>* u, std::vector<double>* ub) {
    double* a = acol->data();
    std::vector<double> vhead, beta;
    householder_qr(a, M, n, &vhead, &beta);

    std::vector<double> w(n * n, 0.0), vr(n * n);  // R, column-major
    for (size_t j = 0; j < n; ++j)
        for (size_t i = 0; i <= j; ++i) w[j * n + i] = a[j * M + i];
    jacobi_rotate(w.data(), vr.data(), n);

    std::vector<double> sv(n);
    for (size_t j = 0; j < n; ++j) sv[j] = std::sqrt(dot(&w[j * n], &w[j * n], n));
    std::vector<size_t> order(n);
    std::iota(order.begin(), order.end(), size_t{0});
    std::stable_sort(order.begin(), order.end(), [&](size_t i1, size_t i2) { return sv[i1] > sv[i2]; });

    s->resize(n);
    v->assign(n * n, 0.0);
    for (size_t k = 0; k < n; ++k) {
        const size_t j = order[k];
        (*s)[k] = sv[j];
        for (size_t i = 0; i < n; ++i) (*v)[i * n + k] = vr[j * n + i];
    }

    // A zero singular value leaves its column of U_R undefined; its entry of u^T b is left at 0, which changes nothing
    // downstream, because solve_lsq_trust_region uses uf only through s * uf (suf) and through uf / s on the full-rank
    // path, which a zero singular value never takes.
    if (ub && b) {  // u^T b = U_R^T (Q^T b)[0:n], U_R's columns being w's columns over their norms
        std::vector<double> qb(b, b + M);
        for (size_t k = 0; k < n; ++k) apply_reflector(a, M, k, vhead[k], beta[k], qb.data());
        ub->assign(n, 0.0);
        for (size_t k = 0; k < n; ++k) {
            const size_t j = order[k];
            if (sv[j] > 0.0) (*ub)[k] = dot(&w[j * n], qb.data(), n) / sv[j];
        }
    }
    if (u) {  // u = Q [U_R; 0], the reflectors applied in reverse order to each column
        u->assign(M * n, 0.0);
        std::vector<double> x(M);
        for (size_t k = 0; k < n; ++k) {
            const size_t j = order[k];
            std::fill(x.begin(), x.end(), 0.0);
            if (sv[j] > 0.0)
                for (size_t i = 0; i < n; ++i) x[i] = w[j * n + i] / sv[j];
            for (size_t r = n; r-- > 0;) apply_reflector(a, M, r, vhead[r], beta[r], x.data());
            for (size_t i = 0; i < M; ++i) (*u)[i * n + k] = x[i];
        }
    }
}

// ---- helpers of common.py ---------------------------------------------------------------------------------------------

// The helpers below are common.py's (scipy/optimize/_lsq/common.py at the tag v1.18.1), each with its lines there.
//
// in_bounds (common.py lines 367 to 369): whether lb <= x <= ub everywhere.
bool in_bounds(const std::vector<double>& x, const std::vector<double>& lb, const std::vector<double>& ub) {
    for (size_t i = 0; i < x.size(); ++i)
        if (!(x[i] >= lb[i] && x[i] <= ub[i])) return false;
    return true;
}

// step_size_to_bound (common.py lines 372 to 398): the smallest t >= 0 with x + t s on a bound, and which variables
// reach it (-1 lower, 1 upper). For s_i != 0 the two candidate steps (lb_i - x_i) / s_i and (ub_i - x_i) / s_i have
// opposite signs when x is inside the box, and the larger is the one in the direction of s; a variable with s_i = 0
// never reaches a bound (step +inf).
double step_size_to_bound(const std::vector<double>& x, const std::vector<double>& s, const std::vector<double>& lb,
                          const std::vector<double>& ub, std::vector<int>* hits) {
    const size_t n = x.size();
    std::vector<double> steps(n, kInf);
    for (size_t i = 0; i < n; ++i)
        if (s[i] != 0.0) steps[i] = std::max((lb[i] - x[i]) / s[i], (ub[i] - x[i]) / s[i]);
    double min_step = kInf;
    for (size_t i = 0; i < n; ++i) min_step = std::min(min_step, steps[i]);
    if (hits) {
        hits->assign(n, 0);
        for (size_t i = 0; i < n; ++i)
            if (steps[i] == min_step) (*hits)[i] = s[i] > 0.0 ? 1 : (s[i] < 0.0 ? -1 : 0);
    }
    return min_step;
}

// find_active_constraints (common.py lines 401 to 437): -1 where the lower bound is active, 1 where the upper is,
// within rtol * max(1, |bound|). The max(1, |bound|) makes the threshold relative for large bounds and absolute for
// bounds near 0; a variable counts as at the bound it is nearer to.
std::vector<int> find_active_constraints(const std::vector<double>& x, const std::vector<double>& lb,
                                         const std::vector<double>& ub, double rtol) {
    const size_t n = x.size();
    std::vector<int> active(n, 0);
    if (rtol == 0.0) {
        for (size_t i = 0; i < n; ++i) {
            if (x[i] <= lb[i]) active[i] = -1;
            if (x[i] >= ub[i]) active[i] = 1;
        }
        return active;
    }
    for (size_t i = 0; i < n; ++i) {
        const double lower_dist = x[i] - lb[i];
        const double upper_dist = ub[i] - x[i];
        const double lower_threshold = rtol * std::max(1.0, std::fabs(lb[i]));
        const double upper_threshold = rtol * std::max(1.0, std::fabs(ub[i]));
        if (std::isfinite(lb[i]) && lower_dist <= std::min(upper_dist, lower_threshold)) active[i] = -1;
        if (std::isfinite(ub[i]) && upper_dist <= std::min(lower_dist, upper_threshold)) active[i] = 1;
    }
    return active;
}

// make_strictly_feasible (common.py lines 440 to 464): moves x off its active bounds into the interior (rstep = 0: by
// one ulp, np.nextafter). The interior is needed because the Coleman-Li scaling v (cl_scaling_vector) is the distance
// to a bound and would be 0 on it, making the scaled step D p_h = v^0.5 p_h vanish there (trf.py's docstring: the
// iterates must stay strictly feasible). lsq_trf calls it with rstep = 1e-10, least_squares' default (line 908 of
// least_squares.py calls it with that default, common.py line 440), and after each step with rstep = 0 (trf.py
// line 339).
std::vector<double> make_strictly_feasible(const std::vector<double>& x, const std::vector<double>& lb,
                                           const std::vector<double>& ub, double rstep) {
    std::vector<double> x_new = x;
    const std::vector<int> active = find_active_constraints(x, lb, ub, rstep);
    for (size_t i = 0; i < x.size(); ++i) {
        if (rstep == 0.0) {
            if (active[i] == -1) x_new[i] = std::nextafter(lb[i], ub[i]);
            if (active[i] == 1) x_new[i] = std::nextafter(ub[i], lb[i]);
        } else {
            if (active[i] == -1) x_new[i] = lb[i] + rstep * std::max(1.0, std::fabs(lb[i]));
            if (active[i] == 1) x_new[i] = ub[i] - rstep * std::max(1.0, std::fabs(ub[i]));
        }
        if (x_new[i] < lb[i] || x_new[i] > ub[i]) x_new[i] = 0.5 * (lb[i] + ub[i]);  // tight bounds
    }
    return x_new;
}

// CL_scaling_vector (common.py lines 467 to 508): the Coleman-Li scaling v (distance to the bound the gradient points
// at, else 1) and dv/dx. Its docstring cites Branch, Coleman and Li (1999), Eq. (2.2), and notes that SciPy's v is
// never negative where the paper's may be, the two being equivalent down the line. The bound "the gradient points at"
// is the one the anti-gradient -g moves towards: g_i < 0 means the cost falls as x_i grows, towards ub_i. The
// first-order condition of the bounded problem is v_i g_i = 0 for every i (trf.py's docstring, D^2 g = 0), which is
// why lsq_trf's gtol test uses the infinity norm of g * v.
void cl_scaling_vector(const std::vector<double>& x, const std::vector<double>& g, const std::vector<double>& lb,
                       const std::vector<double>& ub, std::vector<double>* v, std::vector<double>* dv) {
    const size_t n = x.size();
    v->assign(n, 1.0);
    dv->assign(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        if (g[i] < 0.0 && std::isfinite(ub[i])) {
            (*v)[i] = ub[i] - x[i];
            (*dv)[i] = -1.0;
        }
        if (g[i] > 0.0 && std::isfinite(lb[i])) {
            (*v)[i] = x[i] - lb[i];
            (*dv)[i] = 1.0;
        }
    }
}

// intersect_trust_region (common.py lines 18 to 54): the roots t of ||x + s t|| = Delta, in the order (negative,
// positive). SciPy raises when s is zero or x lies outside the region; the callers here never pass either, so no check
// is made. The equation is a t^2 + 2 b t + c = 0 with a = s.s, b = x.s, c = x.x - Delta^2, so the roots are
// (-b -/+ d) / a with d = sqrt(b^2 - a c), the square root of a quarter of the discriminant (b^2 - a c >= 0 since
// c <= 0 inside the region). One root is formed as q / a with q = -(b + sign(b) d), which adds two numbers of one
// sign, and the other from Vieta's product t1 t2 = c / a as c / q, so neither root loses digits to the subtraction
// of nearly equal numbers. SciPy's comment at lines 46 and 47 credits this form to "Numerical Recipes".
void intersect_trust_region(const std::vector<double>& x, const std::vector<double>& s, double Delta, double* t_neg,
                            double* t_pos) {
    const size_t n = x.size();
    const double a = dot(s.data(), s.data(), n);
    const double b = dot(x.data(), s.data(), n);
    const double c = dot(x.data(), x.data(), n) - Delta * Delta;
    const double d = std::sqrt(b * b - a * c);  // one fourth of the discriminant's root
    const double q = -(b + std::copysign(d, b));  // avoids loss of significance ("Numerical Recipes")
    const double t1 = q / a;
    const double t2 = c / q;
    if (t1 < t2) {
        *t_neg = t1;
        *t_pos = t2;
    } else {
        *t_neg = t2;
        *t_pos = t1;
    }
}

// build_quadratic_1d (common.py lines 251 to 299): f(t) = 0.5 (s0 + s t)^T (J^T J + diag) (s0 + s t) + g^T (s0 + s t)
// = a t^2 + b t + c. Expanding: a = 0.5 (|J s|^2 + s^T diag s), b = g^T s + (J s0)^T (J s) + s0^T diag s, and
// c = 0.5 (|J s0|^2 + s0^T diag s0) + g^T s0; J^T J is never formed, only the products J s and J s0.
void build_quadratic_1d(const std::vector<double>& J, size_t m, size_t n, const std::vector<double>& g,
                        const std::vector<double>& s, const std::vector<double>& diag, const std::vector<double>* s0,
                        double* a, double* b, double* c) {
    std::vector<double> v;
    matvec(J, m, n, s, &v);
    double aa = dot(v.data(), v.data(), m);
    double sds = 0.0;
    for (size_t i = 0; i < n; ++i) sds += s[i] * diag[i] * s[i];
    aa += sds;
    aa *= 0.5;
    double bb = dot(g.data(), s.data(), n);
    double cc = 0.0;
    if (s0) {
        std::vector<double> u;
        matvec(J, m, n, *s0, &u);
        bb += dot(u.data(), v.data(), m);
        cc = 0.5 * dot(u.data(), u.data(), m) + dot(g.data(), s0->data(), n);
        double s0ds = 0.0, s0ds0 = 0.0;
        for (size_t i = 0; i < n; ++i) {
            s0ds += (*s0)[i] * diag[i] * s[i];
            s0ds0 += (*s0)[i] * diag[i] * (*s0)[i];
        }
        bb += s0ds;
        cc += 0.5 * s0ds0;
    }
    *a = aa;
    *b = bb;
    *c = cc;
}

// minimize_quadratic_1d (common.py lines 302 to 322): the minimum of a t^2 + b t + c over [lb, ub], among the ends and
// an interior extremum t = -b / (2 a), where the derivative 2 a t + b vanishes (a minimum when a > 0, a maximum when
// a < 0, in which case an end wins the comparison anyway); ties and NaN as numpy.argmin (the first minimum, as
// numpy.argmin's documentation, Notes, states for numpy 2.3; a NaN wins, which the loop below reproduces: once
// ybest is NaN no later value replaces it).
void minimize_quadratic_1d(double a, double b, double lb, double ub, double c, double* t_min, double* y_min) {
    double t[3] = {lb, ub, 0.0};
    int nt = 2;
    if (a != 0.0) {
        const double extremum = -0.5 * b / a;
        if (lb < extremum && extremum < ub) t[nt++] = extremum;
    }
    int best = 0;
    double ybest = t[0] * (a * t[0] + b) + c;
    for (int i = 1; i < nt && !std::isnan(ybest); ++i) {
        const double y = t[i] * (a * t[i] + b) + c;
        if (std::isnan(y) || y < ybest) {
            best = i;
            ybest = y;
        }
    }
    *t_min = t[best];
    *y_min = ybest;
}

// evaluate_quadratic (common.py lines 325 to 361): 0.5 s^T (J^T J + diag) s + g^T s, the Gauss-Newton model of the
// change of the cost 0.5 |f|^2 for the step s, 0.5 |f + J s|^2 - 0.5 |f|^2 = g^T s + 0.5 |J s|^2 with g = J^T f, plus
// the Coleman-Li term 0.5 s^T diag s (trf.py's docstring: B_h = J_h^T J_h + C with C = diag(g) Jv, here diag_h).
// Its negative is the predicted reduction that update_tr_radius compares with the actual one.
double evaluate_quadratic(const std::vector<double>& J, size_t m, size_t n, const std::vector<double>& g,
                          const std::vector<double>& s, const std::vector<double>& diag) {
    std::vector<double> js;
    matvec(J, m, n, s, &js);
    double q = dot(js.data(), js.data(), m);
    double sds = 0.0;
    for (size_t i = 0; i < n; ++i) sds += s[i] * diag[i] * s[i];
    q += sds;
    const double l = dot(s.data(), g.data(), n);
    return 0.5 * q + l;
}

// solve_lsq_trust_region: the trust-region step for J p ~ -f, ||p|| <= Delta (More's method with one SVD of J,
// J = U diag(s) V^T, uf = U^T f): the Gauss-Newton step when J has full rank and the step fits, otherwise the
// Levenberg-Marquardt parameter alpha found by a safeguarded Newton iteration on ||p(alpha)|| - Delta.
//
// common.py lines 57 to 168 at v1.18.1, whose docstring (lines 59 to 104) cites J. J. More, "The Levenberg-Marquardt
// algorithm: implementation and theory", Lecture Notes in Mathematics 630 (1978), https://doi.org/10.1007/BFb0067700,
// and says it relies on a single SVD instead of More's series of Cholesky factorisations. The derivation, in the SVD:
// the regularised step p(alpha) = -(J^T J + alpha I)^-1 J^T f becomes p(alpha) = -V (s uf / (s^2 + alpha)) with the
// division elementwise, so ||p(alpha)|| = ||suf / (s^2 + alpha)|| with suf = s * uf, which falls monotonically from the
// Gauss-Newton length at alpha = 0 to 0 as alpha grows. phi(alpha) = ||p(alpha)|| - Delta is solved for its root.
// Its derivative is phi'(alpha) = -sum(suf_i^2 / (s_i^2 + alpha)^3) / ||p(alpha)||. SciPy's bracket (lines 132 to 137):
// alpha_upper = ||suf|| / Delta, since at that alpha ||p|| <= ||suf|| / alpha = Delta (each s_i^2 + alpha >= alpha);
// and, when J has full rank (0 otherwise), alpha_lower = -phi(0) / phi'(0), the Newton step from 0, which cannot pass
// the root because ||p(alpha)|| is convex and decreasing (the norm of a vector whose entries suf_i / (s_i^2 + alpha)
// are each convex and decreasing in magnitude), so its tangent at 0 lies below it and meets 0 before it does. The
// update alpha <- alpha - (phi + Delta) / Delta * phi / phi' (line 156) is Newton's step on 1/||p|| - 1/Delta rather
// than on phi: with psi = 1/||p|| - 1/Delta, psi' = -phi' / ||p||^2 and -psi / psi' = -(||p|| / Delta) phi / phi',
// and ||p|| = phi + Delta. That form converges faster because 1/||p(alpha)|| is close to linear in alpha: with one
// singular value it is (s^2 + alpha) / |suf| exactly. When alpha leaves the bracket it is reset to
// max(0.001 alpha_upper, sqrt(alpha_lower alpha_upper)), the geometric mean of the bracket kept off zero; the factor
// 0.001, the stopping tolerance rtol = 0.01 (stop when |phi| < 0.01 Delta, ||p|| within 1 % of the radius) and
// max_iter = 10 are SciPy's (lines 58, 141, 147 and 158), design choices there that this port keeps.
void solve_lsq_trust_region(size_t n, size_t m, const std::vector<double>& uf, const std::vector<double>& s,
                            const std::vector<double>& V, double Delta, double initial_alpha, std::vector<double>* p,
                            double* alpha_out) {
    const double rtol = 0.01;
    const int max_iter = 10;
    std::vector<double> suf(n), tmp(n);
    for (size_t i = 0; i < n; ++i) suf[i] = s[i] * uf[i];

    // phi_and_derivative: phi = ||suf / (s^2 + alpha)|| - Delta and its derivative in alpha.
    auto phi_and_derivative = [&](double alpha, double* phi, double* phi_prime) {
        double sq = 0.0, sum3 = 0.0;
        for (size_t i = 0; i < n; ++i) {
            const double denom = s[i] * s[i] + alpha;
            const double r = suf[i] / denom;
            sq += r * r;
            sum3 += suf[i] * suf[i] / (denom * denom * denom);
        }
        const double p_norm = std::sqrt(sq);
        *phi = p_norm - Delta;
        *phi_prime = -sum3 / p_norm;
    };
    auto v_dot = [&](const std::vector<double>& y, double sign) {  // p = sign * V y
        p->assign(n, 0.0);
        for (size_t i = 0; i < n; ++i) (*p)[i] = sign * dot(&V[i * n], y.data(), n);
    };

    // The rank test of common.py lines 120 to 124: J counts as of full rank when its smallest singular value exceeds
    // eps * m * s_max, SciPy's threshold (a design choice there). Only then is the Gauss-Newton step -V (uf / s) tried.
    // m here is the number of residuals that lsq_trf passes, as trf_bounds passes its m (trf.py line 329), while the
    // matrix decomposed is the (m + n) x n augmented one.
    bool full_rank = false;
    if (m >= n) {
        const double threshold = kEps * static_cast<double>(m) * s[0];
        full_rank = s[n - 1] > threshold;
    }
    if (full_rank) {
        for (size_t i = 0; i < n; ++i) tmp[i] = uf[i] / s[i];
        v_dot(tmp, -1.0);
        if (norm2(*p) <= Delta) {
            *alpha_out = 0.0;
            return;
        }
    }

    double alpha_upper = norm2(suf) / Delta;
    double alpha_lower = 0.0;
    if (full_rank) {
        double phi = 0.0, phi_prime = 0.0;
        phi_and_derivative(0.0, &phi, &phi_prime);
        alpha_lower = -phi / phi_prime;
    }
    double alpha = initial_alpha;
    if (!full_rank && initial_alpha == 0.0)
        alpha = std::max(0.001 * alpha_upper, std::pow(alpha_lower * alpha_upper, 0.5));

    for (int it = 0; it < max_iter; ++it) {
        if (alpha < alpha_lower || alpha > alpha_upper)
            alpha = std::max(0.001 * alpha_upper, std::pow(alpha_lower * alpha_upper, 0.5));
        double phi = 0.0, phi_prime = 0.0;
        phi_and_derivative(alpha, &phi, &phi_prime);
        if (phi < 0.0) alpha_upper = alpha;
        const double ratio = phi / phi_prime;
        alpha_lower = std::max(alpha_lower, alpha - ratio);
        alpha -= (phi + Delta) * ratio / Delta;
        if (std::fabs(phi) < rtol * Delta) break;
    }

    for (size_t i = 0; i < n; ++i) tmp[i] = suf[i] / (s[i] * s[i] + alpha);
    v_dot(tmp, -1.0);
    // Make the norm of p equal to Delta, so that p does not lie outside the trust region by rounding.
    const double scale = Delta / norm2(*p);
    for (double& e : *p) e *= scale;
    *alpha_out = alpha;
}

// update_tr_radius: shrinks the radius to a quarter of the step for a poor ratio of actual to predicted reduction,
// doubles it for a good ratio when the step reached the region's boundary.
// common.py lines 222 to 245 at v1.18.1. The ratio rho = actual / predicted reduction measures how well the quadratic
// model (evaluate_quadratic) predicted the cost: rho < 0.25 shrinks the radius to 0.25 times the step just taken,
// rho > 0.75 with the step on the boundary (bound_hit, which trf_bounds sets as ||step_h|| > 0.95 Delta, trf.py line
// 357) doubles it, and anything between keeps it. The thresholds 0.25 and 0.75 and the factors 0.25 and 2 are SciPy's
// values, design choices there; a predicted reduction of 0 with an actual one of 0 counts as a perfect prediction
// (rho = 1), any other non-positive prediction as a failed one (rho = 0).
double update_tr_radius(double Delta, double actual_reduction, double predicted_reduction, double step_norm,
                        bool bound_hit, double* ratio_out) {
    double ratio = 0.0;
    if (predicted_reduction > 0.0) ratio = actual_reduction / predicted_reduction;
    else if (predicted_reduction == actual_reduction && actual_reduction == 0.0) ratio = 1.0;
    if (ratio < 0.25) Delta = 0.25 * step_norm;
    else if (ratio > 0.75 && bound_hit) Delta *= 2.0;
    *ratio_out = ratio;
    return Delta;
}

// check_termination: 2 for ftol, 3 for xtol, 4 for both, kNoStatus for neither.
// common.py lines 705 to 717 at v1.18.1. ftol: the cost fell by less than ftol times itself in a step that the model
// predicted well (rho > 0.25, so that a step cut short by a poor model does not end the fit); xtol: the step is shorter
// than xtol (xtol + ||x||), a relative test that becomes absolute (xtol^2) near x = 0. These are least_squares'
// documented tests for method "trf" (its docstring for ftol and xtol, least_squares.py lines 343 to 363; gtol, the
// scaled gradient's infinity norm, at lines 364 to 370).
int check_termination(double dF, double F, double dx_norm, double x_norm, double ratio, double ftol, double xtol) {
    const bool ftol_satisfied = dF < ftol * F && ratio > 0.25;
    const bool xtol_satisfied = dx_norm < xtol * (xtol + x_norm);
    if (ftol_satisfied && xtol_satisfied) return 4;
    if (ftol_satisfied) return 2;
    if (xtol_satisfied) return 3;
    return kNoStatus;
}

// ---- trf.py, select_step ---------------------------------------------------------------------------------------------

// The step of the Trust Region Reflective algorithm: the trust-region step p if it stays within the bounds;
// otherwise the best, by the quadratic model, of p cut back short of the bound, its reflection off the bound, and
// the scaled anti-gradient cut back to the region and the bounds. p and p_h are changed. Returns the predicted
// reduction of the cost.
// trf.py lines 129 to 203 at v1.18.1, statement for statement. theta (< 1, from trf_bounds) is the fraction of the
// way to a bound that a step may go, which keeps the iterate strictly inside the box (make_strictly_feasible's
// reason). The reflection: at the point x_on_bound where p first meets a bound, the components that hit it change
// sign (r_h), as a ray reflects off a wall, and the step continues along r_h up to the first of the trust region's
// boundary (to_tr) and the box (to_bound). SciPy's comment at lines 152 to 155 says of the lower and upper limits on
// that continuation, r_stride_l = (1 - theta) p_stride / r_stride and r_stride_u = theta to_bound or to_tr, that no
// single correct choice exists and that these seemed to work best on test problems. The three candidates (p cut at
// theta of the way to the bound, the reflected step, and the anti-gradient -g_h cut likewise) are compared by the
// quadratic model, and the lowest predicted cost wins.
double select_step(const std::vector<double>& x, const std::vector<double>& J_h, size_t m, size_t n,
                   const std::vector<double>& diag_h, const std::vector<double>& g_h, std::vector<double>* p,
                   std::vector<double>* p_h, const std::vector<double>& d, double Delta,
                   const std::vector<double>& lb, const std::vector<double>& ub, double theta,
                   std::vector<double>* step, std::vector<double>* step_h) {
    std::vector<double> xp(n);
    for (size_t i = 0; i < n; ++i) xp[i] = x[i] + (*p)[i];
    if (in_bounds(xp, lb, ub)) {
        const double p_value = evaluate_quadratic(J_h, m, n, g_h, *p_h, diag_h);
        *step = *p;
        *step_h = *p_h;
        return -p_value;
    }

    std::vector<int> hits;
    const double p_stride = step_size_to_bound(x, *p, lb, ub, &hits);

    // The reflected direction.
    std::vector<double> r_h = *p_h, r(n);
    for (size_t i = 0; i < n; ++i)
        if (hits[i] != 0) r_h[i] = -r_h[i];
    for (size_t i = 0; i < n; ++i) r[i] = d[i] * r_h[i];

    // Restrict the trust-region step so that it reaches the bound.
    for (size_t i = 0; i < n; ++i) {
        (*p)[i] *= p_stride;
        (*p_h)[i] *= p_stride;
    }
    std::vector<double> x_on_bound(n);
    for (size_t i = 0; i < n; ++i) x_on_bound[i] = x[i] + (*p)[i];

    // The reflected direction crosses either the feasible region's or the trust region's boundary first.
    double t_neg = 0.0, to_tr = 0.0;
    intersect_trust_region(*p_h, r_h, Delta, &t_neg, &to_tr);
    double to_bound = step_size_to_bound(x_on_bound, r, lb, ub, nullptr);

    // Bounds on the step along the reflected direction, with the strict feasibility requirement.
    double r_stride = to_tr < to_bound ? to_tr : to_bound;  // Python's min(to_bound, to_tr)
    double r_stride_l = 0.0, r_stride_u = -1.0;
    if (r_stride > 0.0) {
        r_stride_l = (1.0 - theta) * p_stride / r_stride;
        r_stride_u = r_stride == to_bound ? theta * to_bound : to_tr;
    }

    double r_value = kInf;
    if (r_stride_l <= r_stride_u) {  // the reflection is available
        double a = 0.0, b = 0.0, c = 0.0;
        build_quadratic_1d(J_h, m, n, g_h, r_h, diag_h, p_h, &a, &b, &c);
        minimize_quadratic_1d(a, b, r_stride_l, r_stride_u, c, &r_stride, &r_value);
        for (size_t i = 0; i < n; ++i) {
            r_h[i] = r_h[i] * r_stride + (*p_h)[i];
            r[i] = r_h[i] * d[i];
        }
    }

    // Make p_h strictly interior.
    for (size_t i = 0; i < n; ++i) {
        (*p)[i] *= theta;
        (*p_h)[i] *= theta;
    }
    const double p_value = evaluate_quadratic(J_h, m, n, g_h, *p_h, diag_h);

    std::vector<double> ag_h(n), ag(n);
    for (size_t i = 0; i < n; ++i) {
        ag_h[i] = -g_h[i];
        ag[i] = d[i] * ag_h[i];
    }
    to_tr = Delta / norm2(ag_h);
    to_bound = step_size_to_bound(x, ag, lb, ub, nullptr);
    double ag_stride = to_bound < to_tr ? theta * to_bound : to_tr;
    double a = 0.0, b = 0.0, c_unused = 0.0;
    build_quadratic_1d(J_h, m, n, g_h, ag_h, diag_h, nullptr, &a, &b, &c_unused);
    double ag_value = 0.0;
    minimize_quadratic_1d(a, b, 0.0, ag_stride, 0.0, &ag_stride, &ag_value);
    for (size_t i = 0; i < n; ++i) {
        ag_h[i] *= ag_stride;
        ag[i] *= ag_stride;
    }

    if (p_value < r_value && p_value < ag_value) {
        *step = *p;
        *step_h = *p_h;
        return -p_value;
    }
    if (r_value < p_value && r_value < ag_value) {
        *step = r;
        *step_h = r_h;
        return -r_value;
    }
    *step = ag;
    *step_h = ag_h;
    return -ag_value;
}

// ---- _numdiff.py, approx_derivative with method "2-point" -----------------------------------------------------------

// The forward-difference Jacobian (m x n row-major) at x0 with f0 = r(x0): the relative step sqrt(eps) times
// max(1, |x0|), signed as x0 (_compute_absolute_step), turned round or shortened where it would leave the bounds
// (_adjust_scheme_to_bounds, '1-sided'), and divided by the step as represented, (x0 + h) - x0 (_dense_difference).
// scipy/optimize/_numdiff.py at v1.18.1: _eps_for_method returns EPS**0.5 for "2-point" (line 139);
// _compute_absolute_step forms rstep * sign_x0 * max(1, |x0|) with sign_x0 = +1 at x0 = 0 (lines 177 to 182);
// _adjust_scheme_to_bounds, '1-sided' branch (lines 62 to 71), and the 2-point difference of _dense_difference
// (lines 709 to 711). The step sqrt(eps) balances the two errors of a forward difference: truncation,
// about |f''| h / 2, and rounding, about eps |f| / h; their sum is least at h ~ sqrt(eps |f| / |f''|), which is of
// order sqrt(eps) relative to the variable's scale (the max(1, |x0|), relative for large x0, absolute near 0).
// Dividing by (x0 + h) - x0 rather than h uses the step that the floating-point sum actually made.
void jacobian_2point(LsqResidualFn fun, void* user, const std::vector<double>& x0, const std::vector<double>& f0,
                     const std::vector<double>& lb, const std::vector<double>& ub, std::vector<double>* J) {
    const size_t n = x0.size();
    const size_t m = f0.size();
    const double rstep = std::pow(kEps, 0.5);  // _eps_for_method for "2-point"
    J->assign(m * n, 0.0);
    std::vector<double> x1 = x0, f1;
    for (size_t i = 0; i < n; ++i) {
        const double sign_x0 = x0[i] >= 0.0 ? 1.0 : -1.0;
        double h = rstep * sign_x0 * std::max(1.0, std::fabs(x0[i]));
        const double lower_dist = x0[i] - lb[i];
        const double upper_dist = ub[i] - x0[i];
        const double xh = x0[i] + h;
        const bool violated = xh < lb[i] || xh > ub[i];
        const bool fitting = std::fabs(h) <= std::max(lower_dist, upper_dist);
        if (violated && fitting) h = -h;
        else if (!fitting) h = upper_dist >= lower_dist ? upper_dist : -lower_dist;

        x1[i] = x0[i] + h;
        fun(x1, &f1, user);
        x1[i] = x0[i];
        const double dx = (x0[i] + h) - x0[i];
        for (size_t k = 0; k < m; ++k) (*J)[k * n + i] = (f1[k] - f0[k]) / dx;
    }
}

bool all_finite(const std::vector<double>& v) {
    for (double e : v)
        if (!std::isfinite(e)) return false;
    return true;
}

}  // namespace

bool lsq_svd(const std::vector<double>& a, size_t m, size_t n, std::vector<double>* u, std::vector<double>* s,
             std::vector<double>* v) {
    if (n == 0 || m < n || a.size() != m * n) return false;
    std::vector<double> acol(m * n);
    for (size_t i = 0; i < m; ++i)
        for (size_t j = 0; j < n; ++j) acol[j * m + i] = a[i * n + j];
    svd_core(&acol, m, n, nullptr, s, v, u, nullptr);
    return true;
}

bool lsq_trf(LsqResidualFn fun, void* user, const std::vector<double>& x0_in, const std::vector<double>& lb,
             const std::vector<double>& ub, int max_nfev, LsqResult* out, double ftol, double xtol, double gtol,
             LsqJacobianFn jac) {
    *out = LsqResult();
    const size_t n = x0_in.size();
    if (n == 0 || lb.size() != n || ub.size() != n || max_nfev <= 0) return false;
    bool any_finite = false;
    for (size_t i = 0; i < n; ++i) {
        if (!(lb[i] < ub[i])) return false;
        if (std::isfinite(lb[i]) || std::isfinite(ub[i])) any_finite = true;
    }
    if (!any_finite || !in_bounds(x0_in, lb, ub)) return false;

    // At least one finite bound is required because SciPy's trf dispatches a problem with none to another routine,
    // trf_no_bounds (trf.py lines 119 to 122), which is not ported.
    // least_squares: the start moved strictly inside the bounds, its residuals and the first Jacobian.
    // least_squares.py at v1.18.1: make_strictly_feasible(x0, lb, ub) with its default rstep = 1e-10 (line 908), f0
    // and J0 (lines 938 and 939), and the refusal of residuals that are not finite at the start (lines 945 and 946).
    std::vector<double> x = make_strictly_feasible(x0_in, lb, ub, 1e-10);
    std::vector<double> f;
    fun(x, &f, user);
    const size_t m = f.size();
    if (m == 0 || !all_finite(f)) return false;
    std::vector<double> J;
    auto jacobian = [&]() {
        if (jac)
            jac(x, &J, user);
        else
            jacobian_2point(fun, user, x, f, lb, ub, &J);
        return J.size() == m * n;
    };
    if (!jacobian()) return false;

    // trf_bounds with x_scale = 1 (scale = scale_inv = 1) and no loss function.
    // trf.py lines 206 to 412 at v1.18.1. The start: nfev = njev = 1 (lines 213 and 216), the cost 0.5 |f|^2 (line 224)
    // and its gradient (line 226). The first trust-region radius is the length of the start in the "hat" variables,
    // Delta = ||x0 / v^0.5|| (lines 234 to 238; x = D x_h with D = diag(v^0.5)), or 1 when that is 0; it sets the scale
    // of the first step from the size of the parameters themselves.
    int nfev = 1;
    int njev = 1;
    double cost = 0.5 * dot(f.data(), f.data(), m);
    std::vector<double> g;
    compute_grad(J, m, n, f, &g);

    std::vector<double> v, dv;
    cl_scaling_vector(x, g, lb, ub, &v, &dv);
    double Delta = 0.0;
    {
        std::vector<double> xs(n);
        for (size_t i = 0; i < n; ++i) xs[i] = x[i] / std::sqrt(v[i]);
        Delta = norm2(xs);
    }
    if (Delta == 0.0) Delta = 1.0;

    double g_norm = 0.0;
    double alpha = 0.0;  // the Levenberg-Marquardt parameter
    int status = kNoStatus;
    const size_t M = m + n;
    std::vector<double> d(n), diag_h(n), g_h(n), J_h(m * n), acol(M * n), f_aug(M, 0.0), s, V, uf;
    std::vector<double> p_h, p(n), step, step_h, x_new, f_new, x_try(n);

    // The outer loop of trf_bounds (lines 262 to 401): the gtol test on the scaled gradient's infinity norm
    // (lines 263 to 266), the stop at max_nfev (line 273), the hat variables and the augmented SVD (lines 285 to 305).
    while (true) {
        cl_scaling_vector(x, g, lb, ub, &v, &dv);
        g_norm = 0.0;
        for (size_t i = 0; i < n; ++i) g_norm = std::max(g_norm, std::fabs(g[i] * v[i]));
        if (g_norm < gtol) status = 1;
        if (status != kNoStatus || nfev == max_nfev) break;

        // The variables in "hat" space: d = v^0.5 (times x_scale = 1), diag_h = g dv, g_h = d g.
        for (size_t i = 0; i < n; ++i) {
            d[i] = std::sqrt(v[i]);
            diag_h[i] = g[i] * dv[i];
            g_h[i] = d[i] * g[i];
        }
        // The augmented matrix [J diag(d); diag(diag_h^0.5)] and its SVD (tr_solver "exact").
        // Why augmented: the model to minimise in hat space is 0.5 |J_h p_h + f|^2 + 0.5 p_h^T diag_h p_h (trf.py's
        // docstring, B_h = J_h^T J_h + C), which is the plain least-squares model 0.5 |A p_h + [f; 0]|^2 of the
        // stacked matrix A = [J_h; diag(diag_h^0.5)]; diag_h = g dv >= 0 by construction of v (dv = -1 where g < 0
        // and +1 where g > 0), so its square root is real. One SVD of A then serves every trial radius of the inner
        // loop.
        std::fill(acol.begin(), acol.end(), 0.0);
        for (size_t i = 0; i < m; ++i) {
            for (size_t j = 0; j < n; ++j) {
                const double e = J[i * n + j] * d[j];
                J_h[i * n + j] = e;
                acol[j * M + i] = e;
            }
        }
        for (size_t j = 0; j < n; ++j) acol[j * M + m + j] = std::sqrt(diag_h[j]);
        for (size_t i = 0; i < m; ++i) f_aug[i] = f[i];
        svd_core(&acol, M, n, f_aug.data(), &s, &V, nullptr, &uf);

        // theta controls the step back from the bounds.
        // trf.py line 324, with SciPy's comment at line 323. A step towards a bound goes theta of the way there
        // (select_step). As the scaled gradient g_norm goes to 0 near a solution, theta goes to 1 and the iterates may
        // approach a bound as closely as the solution needs; far from it, theta is at least 0.995, so a step stops
        // 0.5 % short of the bound at most. The floor 0.995 is SciPy's value, a design choice there.
        const double theta = std::max(0.995, 1.0 - g_norm);

        double actual_reduction = -1.0;
        double cost_new = cost;
        double step_norm = 0.0;
        while (actual_reduction <= 0.0 && nfev < max_nfev) {
            solve_lsq_trust_region(n, m, uf, s, V, Delta, alpha, &p_h, &alpha);
            for (size_t i = 0; i < n; ++i) p[i] = d[i] * p_h[i];  // the step in the original space
            const double predicted_reduction =
                select_step(x, J_h, m, n, diag_h, g_h, &p, &p_h, d, Delta, lb, ub, theta, &step, &step_h);

            for (size_t i = 0; i < n; ++i) x_try[i] = x[i] + step[i];
            x_new = make_strictly_feasible(x_try, lb, ub, 0.0);
            fun(x_new, &f_new, user);
            ++nfev;

            const double step_h_norm = norm2(step_h);
            // Residuals that are not finite at the trial point: the step is refused and the radius shrinks to a
            // quarter of it, as update_tr_radius does for a poor step (trf.py lines 345 to 347); each such trial still
            // counts in nfev, so a residual that is never finite ends the fit at max_nfev.
            if (f_new.size() != m || !all_finite(f_new)) {
                Delta = 0.25 * step_h_norm;
                continue;
            }

            // The usual estimate of the step's quality.
            cost_new = 0.5 * dot(f_new.data(), f_new.data(), m);
            actual_reduction = cost - cost_new;
            double ratio = 0.0;
            const double Delta_new = update_tr_radius(Delta, actual_reduction, predicted_reduction, step_h_norm,
                                                      step_h_norm > 0.95 * Delta, &ratio);
            step_norm = norm2(step);
            status = check_termination(actual_reduction, cost, step_norm, norm2(x), ratio, ftol, xtol);
            if (status != kNoStatus) break;
            // trf.py lines 365 and 366. The Levenberg-Marquardt parameter that fitted the old radius is rescaled for
            // the new one before it starts the next solve: the parameter that makes ||p(alpha)|| = Delta grows about
            // as 1 / Delta (solve_lsq_trust_region's bracket, alpha_upper = ||suf|| / Delta), so alpha * Delta /
            // Delta_new is a starting value close to the new root.
            alpha *= Delta / Delta_new;
            Delta = Delta_new;
        }

        // A step that lowered the cost is taken, and the Jacobian is evaluated there (trf.py lines 368 to 383); jac
        // is called at this point and at the start only, as least_squares calls a callable jac.
        if (actual_reduction > 0.0) {
            x = x_new;
            f = f_new;
            cost = cost_new;
            if (!jacobian()) return false;
            ++njev;
            compute_grad(J, m, n, f, &g);
        }
    }
    if (status == kNoStatus) status = 0;

    out->x = x;
    out->cost = cost;
    out->nfev = nfev;
    out->njev = njev;
    out->status = status;
    out->optimality = g_norm;
    return true;
}
