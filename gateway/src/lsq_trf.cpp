// Bounded nonlinear least squares by the Trust Region Reflective (TRF) method (lsq_trf.h).
//
// Algorithm: M. A. Branch, T. F. Coleman & Y. Li, "A Subspace, Interior, and Conjugate Gradient Method for Large-Scale
// Bound-Constrained Minimization Problems", SIAM J. Sci. Comput. 21(1), 1-23 (1999), doi:10.1137/S1064827595289108.
// Open-source reference: SciPy `scipy.optimize.least_squares(method='trf')`
// (https://github.com/scipy/scipy/tree/main/scipy/optimize/_lsq): this file follows scipy/optimize/_lsq/least_squares.py,
// _lsq/trf.py (trf_bounds, select_step), _lsq/common.py (solve_lsq_trust_region, update_tr_radius, CL_scaling_vector,
// make_strictly_feasible, in_bounds, step_size_to_bound, intersect_trust_region, find_active_constraints,
// build_quadratic_1d, minimize_quadratic_1d, evaluate_quadratic, check_termination) and scipy/optimize/_numdiff.py
// (approx_derivative with method "2-point", _compute_absolute_step, _adjust_scheme_to_bounds), as of SciPy 1.18. SciPy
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

// g = J^T f (common.py, compute_grad).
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

// One-sided Jacobi SVD rotations (M. R. Hestenes, "Inversion of Matrices by Biorthogonalization and Related Results",
// J. SIAM 6(1), 51-90, 1958, doi:10.1137/0106005) on the n x n column-major matrix w until every column pair satisfies
// |w_p^T w_q| <= n * eps * ||w_p|| * ||w_q||; rotations accumulate in v (set to I). Afterwards the column norms are
// the singular values and the normalised columns are the left singular vectors U_R. Pairs are taken cyclically by rows,
// with no pivoting, for at most 100 sweeps; svd_core sorts the columns afterwards.
// Open-source implementations of one-sided Jacobi, neither of which this follows step by step:
// - GNU Scientific Library (GSL) `gsl_linalg_SV_decomp_jacobi`, https://github.com/ampl/gsl/blob/master/linalg/svd.c,
//   is J. C. Nash's variant (Compact Numerical Methods for Computers, 1979, Ch. 3, as svd.c says): half-angle cosine
//   and sine from p = 2 w_p.w_q and q = |w_p|^2 - |w_q|^2, a 90-degree rotation that swaps columns out of norm order
//   during the sweeps, tolerance 10 M eps, at most max(5 N, 12) sweeps, and columns under the tolerance set to zero.
// - Reference-LAPACK `DGESVJ` / `DGSVJ0`, https://github.com/Reference-LAPACK/lapack/blob/master/SRC/dgesvj.f and
//   https://github.com/Reference-LAPACK/lapack/blob/master/SRC/dgsvj0.f, use the same tangent formula as below
//   (T = 1 / (THETA + sign * sqrt(1 + THETA^2)), and T = 1 / (2 THETA) beyond 1 / sqrt(eps)), with de Rijk's pivoting,
//   Drmac's scaled rotations and the tolerance sqrt(M) eps when singular vectors are wanted.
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

// in_bounds: whether lb <= x <= ub everywhere.
bool in_bounds(const std::vector<double>& x, const std::vector<double>& lb, const std::vector<double>& ub) {
    for (size_t i = 0; i < x.size(); ++i)
        if (!(x[i] >= lb[i] && x[i] <= ub[i])) return false;
    return true;
}

// step_size_to_bound: the smallest t >= 0 with x + t s on a bound, and which variables reach it (-1 lower, 1 upper).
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

// find_active_constraints: -1 where the lower bound is active, 1 where the upper is, within rtol * max(1, |bound|).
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

// make_strictly_feasible: moves x off its active bounds into the interior (rstep = 0: by one ulp, np.nextafter).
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

// CL_scaling_vector: the Coleman-Li scaling v (distance to the bound the gradient points at, else 1) and dv/dx.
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

// intersect_trust_region: the roots t of ||x + s t|| = Delta, in the order (negative, positive). SciPy raises when s
// is zero or x lies outside the region; the callers here never pass either, so no check is made.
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

// build_quadratic_1d: f(t) = 0.5 (s0 + s t)^T (J^T J + diag) (s0 + s t) + g^T (s0 + s t) = a t^2 + b t + c.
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

// minimize_quadratic_1d: the minimum of a t^2 + b t + c over [lb, ub], among the ends and an interior extremum;
// ties and NaN as numpy.argmin (the first minimum; a NaN wins).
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

// evaluate_quadratic: 0.5 s^T (J^T J + diag) s + g^T s.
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

    // least_squares: the start moved strictly inside the bounds, its residuals and the first Jacobian.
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
            alpha *= Delta / Delta_new;
            Delta = Delta_new;
        }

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
