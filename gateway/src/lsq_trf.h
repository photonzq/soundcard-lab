// Bounded nonlinear least squares by the Trust Region Reflective method: a port of the path that
// scipy.optimize.least_squares takes for method="trf" with finite bounds, loss="linear", x_scale=1.0, jac="2-point"
// (diff_step=None) or a callable jac, and tr_solver="exact". The equaliser fit of the calibration
// (calibration_calc.cpp, cal_design_equaliser) uses it, so that its results follow Python's design_equaliser
// (frontend/scm_client/calibration.py) step by step, up to rounding; the curve fit of poles and zeros (pz_fit.cpp)
// uses it with its own Jacobian.
//
// The ported code is SciPy at the tag v1.18.1 (BSD-3-Clause licence, copyright the SciPy developers), in
// scipy/optimize/: _lsq/least_squares.py (least_squares, lines 267 to 1044), _lsq/trf.py (trf, lines 113 to 126,
// select_step, lines 129 to 203, and trf_bounds, lines 206 to 412), _lsq/common.py (the helpers named in
// lsq_trf.cpp, each with its lines there) and _numdiff.py (the forward difference). The algorithm behind trf.py is
// M. A. Branch, T. F. Coleman and Y. Li, "A Subspace, Interior, and Conjugate Gradient Method for Large-Scale
// Bound-Constrained Minimization Problems", SIAM J. Sci. Comput. 21(1), 1-23 (1999),
// https://doi.org/10.1137/S1064827595289108, as trf.py's module docstring (lines 1 to 99) cites it as [STIR]; the
// "exact" trust-region solver follows J. J. More, "The Levenberg-Marquardt algorithm: implementation and theory",
// Numerical Analysis (Dundee 1977), Lecture Notes in Mathematics 630, Springer, 105-116 (1978),
// https://doi.org/10.1007/BFb0067700, as common.py's docstring of solve_lsq_trust_region (lines 59 to 104) cites it.
// lsq_trf.cpp follows SciPy's code, line by line, and says where.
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
                              // -1 invalid input (no fit made). The codes 0 to 4 are those of SciPy's
                              // TERMINATION_MESSAGES (_lsq/least_squares.py at v1.18.1, lines 23 to 31); there -1
                              // belongs to MINPACK's leastsq and -2 to a callback, neither of which occurs here, so
                              // -1 is reused for the refusal of invalid input.
    double optimality = 0.0;  // the scaled gradient's infinity norm at the end (scipy's "optimality")
};

// Minimise 0.5 * sum(r(x)^2) subject to lb <= x <= ub, starting from x0 (which must lie within the bounds; it is
// moved strictly inside them first, as least_squares does). lb[i] < ub[i] for every i; the bounds may be infinite,
// but at least one must be finite (scipy runs a different routine, trf_no_bounds, without any). max_nfev counts as
// LsqResult::nfev does. Returns false, with status -1, for invalid input or residuals not finite at the start.
// jac, when given, supplies the Jacobian where least_squares calls a callable jac (at the start and after each step
// taken); without it the Jacobian is the forward difference of jac="2-point".
// The default tolerances ftol = xtol = gtol = 1e-8 are least_squares' own defaults (_lsq/least_squares.py at v1.18.1,
// line 269), kept so that a caller that passes none gets SciPy's behaviour; how each one stops the iteration is in
// check_termination and in the gtol test of lsq_trf.cpp.
bool lsq_trf(LsqResidualFn fun, void* user, const std::vector<double>& x0, const std::vector<double>& lb,
             const std::vector<double>& ub, int max_nfev, LsqResult* out, double ftol = 1e-8, double xtol = 1e-8,
             double gtol = 1e-8, LsqJacobianFn jac = nullptr);

// The thin singular value decomposition of a dense m x n matrix a (row-major, m >= n >= 1): a = u diag(s) v^T,
// with u m x n and v n x n (both row-major) and s descending. Householder QR followed by one-sided Jacobi rotations
// on the triangular factor (lsq_trf.cpp, householder_qr and jacobi_rotate, with their sources): the rotations stop
// when every pair of columns is orthogonal to within n * eps of the product of their norms. SciPy takes the same
// decomposition from LAPACK (scipy.linalg.svd, scipy/linalg/_decomp_svd.py at v1.18.1, lines 37 and 38: the driver
// gesdd by default); this one is written here so that the gateway needs no LAPACK, and it rounds differently.
// Returns false for invalid sizes.
bool lsq_svd(const std::vector<double>& a, size_t m, size_t n, std::vector<double>* u, std::vector<double>* s,
             std::vector<double>* v);
