// Bounded nonlinear least squares by the Trust Region Reflective method: a port of the path that
// scipy.optimize.least_squares takes for method="trf" with finite bounds, loss="linear", x_scale=1.0, jac="2-point"
// (diff_step=None) or a callable jac, and tr_solver="exact". The equaliser fit of the calibration
// (calibration_calc.cpp, cal_design_equaliser) uses it, so that its results follow Python's design_equaliser
// (frontend/scm_client/calibration.py) step by step, up to rounding; the curve fit of poles and zeros (pz_fit.cpp)
// uses it with its own Jacobian.
#pragma once

#include <cstddef>
#include <vector>

// The residuals r(x): writes the m residuals at x into *r (resizing it). m must not change between calls.
typedef void (*LsqResidualFn)(const std::vector<double>& x, std::vector<double>* r, void* user);

// The Jacobian of the residuals at x: writes the m x n matrix dr_i/dx_j into *J (row-major, resizing it), as
// least_squares takes a callable jac.
typedef void (*LsqJacobianFn)(const std::vector<double>& x, std::vector<double>* J, void* user);

struct LsqResult {
    std::vector<double> x;    // the solution
    double cost = 0.0;        // 0.5 * sum(r(x)^2)
    int nfev = 0;             // residual evaluations as scipy counts them for trf: the start and one per trial step;
                              // the Jacobian's finite-difference evaluations are not counted
    int njev = 0;             // Jacobian evaluations
    int status = -1;          // scipy's status: 0 max_nfev reached, 1 gtol, 2 ftol, 3 xtol, 4 ftol and xtol;
                              // -1 invalid input (no fit made)
    double optimality = 0.0;  // the scaled gradient's infinity norm at the end (scipy's "optimality")
};

// Minimise 0.5 * sum(r(x)^2) subject to lb <= x <= ub, starting from x0 (which must lie within the bounds; it is
// moved strictly inside them first, as least_squares does). lb[i] < ub[i] for every i; the bounds may be infinite,
// but at least one must be finite (scipy runs a different routine, trf_no_bounds, without any). max_nfev counts as
// LsqResult::nfev does. Returns false, with status -1, for invalid input or residuals not finite at the start.
// jac, when given, supplies the Jacobian where least_squares calls a callable jac (at the start and after each step
// taken); without it the Jacobian is the forward difference of jac="2-point".
bool lsq_trf(LsqResidualFn fun, void* user, const std::vector<double>& x0, const std::vector<double>& lb,
             const std::vector<double>& ub, int max_nfev, LsqResult* out, double ftol = 1e-8, double xtol = 1e-8,
             double gtol = 1e-8, LsqJacobianFn jac = nullptr);

// The thin singular value decomposition of a dense m x n matrix a (row-major, m >= n >= 1): a = u diag(s) v^T,
// with u m x n and v n x n (both row-major) and s descending. Householder QR followed by one-sided Jacobi rotations
// on the triangular factor, accurate to near machine precision. Returns false for invalid sizes.
bool lsq_svd(const std::vector<double>& a, size_t m, size_t n, std::vector<double>* u, std::vector<double>* s,
             std::vector<double>* v);
