// The curve fit of a measured frequency response with poles and zeros (pz_fit.h; framework_plan.md, Section 111).
//
// The steps follow notes/framework/scripts_archive/pz_fit/pzfit_reference.py function by function, so that the check
// (checks/pzfit_check.cpp) can compare them: the eigenvalues (EISPACK's balanc, elmhes and hqr), the bases
// (pz_fit_candidates.arnoldi), the reweighted fit (pz_fit_candidates.fit_rfp), the refinement, the peak start, the
// tests, the climb, the reduction and the cancellation.
#include "pz_fit.h"

#include <algorithm>
#include <array>
#include <cfloat>
#include <cmath>
#include <cstddef>
#include <utility>

#include "lsq_trf.h"

namespace {

typedef std::complex<double> cplx;

constexpr double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const double kInf = std::numeric_limits<double>::infinity();
// The fit's constants. Each is a design choice of the Python reference (notes/framework/scripts_archive/pz_fit/
// pz_fit_candidates.py, the default arguments named beside each) or of the build (framework_plan.md, Section 111.15,
// "Choices the build made" and the paragraph "The gateway makes the fit"), kept here so that the gateway's fits follow
// the reference's to rounding (pzfit_check). Where a reason is recorded, it is given.
constexpr int kSkPasses = 30;       // the reweighting's passes at most (pz_fit_candidates.py: fit_rfp, iters=30)
constexpr double kSkMoved = 1e-9;   // ... until no pole moves by more than this part of its modulus (fit_rfp's tol)
// kConjTol: the eigenvalues of a real matrix come out as exact conjugate pairs or real numbers in exact arithmetic;
// rounding leaves a real root with an imaginary part of the order of eps times its modulus, which this threshold,
// a design choice far above eps (2.2e-16) and far below any physical damping, sets to zero.
constexpr double kConjTol = 1e-9;   // an imaginary part within this part of the modulus is zero (clean_conj's tol)
// kLeadTol: a leading coefficient c_n that small against |c| means the polynomial's degree is lower and one root has
// gone to infinity (basis_roots); dividing by it would put that root at about |c| / c_n times the scale. A design
// choice.
constexpr double kLeadTol = 1e-10;  // a leading coefficient below this part of the norm lowers the degree
                                    // (basis_roots' tol)
// kBound: a design choice of the build (Section 111.15); f_s is the geometric mean of the region's ends, so the
// roots may lie four decades beyond it on either side of the plane, both half-planes alike unless the poles are
// held stable (Section 118.6), and a fitted delay within 1e4 periods of f_s.
constexpr double kBound = 1e4;      // the refinement's bounds: roots within 1e4 f_s, the delay within 1e4 / f_s
// kMaxNfev: a design choice of the build (Section 111.15); the refinement from a converged reweighted fit stops after
// 3 evaluations on Section 111.3's responses, and the limit only ends a refinement that wanders, as the second start
// from one pair and real poles on a response of ten modes does (Section 111.15, Figure 356).
constexpr int kMaxNfev = 100;       // the refinement's evaluations at most, as LsqResult::nfev counts them
// kRelMin: a design choice of the build (Section 111.15, "so that no weight is infinite"): with the floor set to 0 and
// a point whose SNR is infinite, sigma = 0 and the weight 1 / sigma^2 would be infinite.
constexpr double kRelMin = 1e-15;   // a point's relative noise at least this, so that no weight is infinite
// kPeakQMin: a design choice of the build (Section 111.15). Any value above 0.5 keeps the start a complex pair:
// push_pair's imaginary part f0 sqrt(1 - 1 / (4 Q^2)) is real only for Q > 0.5 (Q = 0.5 is critical damping, a
// double real pole); at Q = 0.6 the pair lies at 33.6 deg from the negative real axis (arccos(1 / (2 Q))).
constexpr double kPeakQMin = 0.6;   // the peak start's Q at least this (pz_fit_candidates.peak_start)

double fsign(double a, double b) { return b >= 0.0 ? std::fabs(a) : -std::fabs(a); }  // Fortran's sign(a, b)

// ---- EISPACK: balanc, elmhes, hqr -----------------------------------------------------------------------------------
// Ports of EISPACK's routines as netlib holds them (balanc.f and elmhes.f dated August 1983, hqr.f September 1989;
// translations of the ALGOL procedures of the Handbook for Automatic Computation, Vol. II, pp. 315-326, 339-358 and
// 359-371), 0-based, row-major. The radix of balanc is 2 where EISPACK's is 16: both scale exactly in binary
// arithmetic, and 2 balances in finer steps (framework_plan.md, Section 111.15, [MP14]).
// The files: https://netlib.org/eispack/balanc.f, elmhes.f and hqr.f (EISPACK is in the public domain). Their headers
// name the ALGOL originals: balance, B. N. Parlett and C. Reinsch, Numer. Math. 13, 293-304 (1969)
// (https://doi.org/10.1007/BF02165404, "Balancing a matrix for calculation of eigenvalues and eigenvectors");
// elmhes, R. S. Martin and J. H. Wilkinson, Numer. Math. 12, 349-368 (1968) (https://doi.org/10.1007/BF02161358,
// "Similarity reduction of a general matrix to Hessenberg form"); hqr, R. S. Martin, G. Peters and J. H. Wilkinson,
// Numer. Math. 14, 219-231 (1970) (https://doi.org/10.1007/BF02163331, "The QR algorithm for real Hessenberg
// matrices"), each with its pages in the Handbook (balanc.f lines 8 to 10, elmhes.f lines 8 to 10, hqr.f lines 9 to
// 11). Why the three steps: the roots of the fit's polynomials are the eigenvalues of a Hessenberg matrix with its last
// column changed (basis_roots, Eq. 453), whose entries can span many orders of magnitude; balancing first makes each
// row and its column of comparable norm by exact power-of-the-radix scalings, a diagonal similarity D^-1 A D that
// leaves the eigenvalues unchanged and lowers the off-diagonal norm sum (by 5 % at least per accepted scaling, below),
// so that the QR iteration's rounding, which is of the order of eps times the matrix's norm, is smaller; the reduction
// to Hessenberg form (the matrix is Hessenberg already here, except where balancing's permutations moved its rows and
// columns) makes each QR step O(n^2); the shifted double QR iteration (Francis) finds complex conjugate pairs in real
// arithmetic.

// Permutations isolating eigenvalues, then scaling of rows and columns low..igh by powers of the radix until each
// row and its column have about equal norms; the eigenvalues outside low..igh lie on the diagonal.
void balanc(std::vector<double>* am, size_t n, size_t* low, size_t* igh) {
    std::vector<double>& a = *am;
    auto A = [&](size_t i, size_t j) -> double& { return a[i * n + j]; };
    const double radix = 2.0;
    const double b2 = radix * radix;
    size_t k = 0, l = n - 1;
    auto exchange = [&](size_t j, size_t m) {
        if (j == m) return;
        for (size_t i = 0; i <= l; ++i) std::swap(A(i, j), A(i, m));
        for (size_t i = k; i < n; ++i) std::swap(A(j, i), A(m, i));
    };
    // rows isolating an eigenvalue, pushed down
    for (bool again = true; again;) {
        again = false;
        for (size_t jj = 0; jj <= l; ++jj) {
            const size_t j = l - jj;
            bool zero = true;
            for (size_t i = 0; i <= l && zero; ++i)
                if (i != j && A(j, i) != 0.0) zero = false;
            if (!zero) continue;
            exchange(j, l);
            if (l == 0) {
                *low = k;
                *igh = l;
                return;
            }
            --l;
            again = true;
            break;
        }
    }
    // columns isolating an eigenvalue, pushed left
    for (bool again = true; again;) {
        again = false;
        for (size_t j = k; j <= l; ++j) {
            bool zero = true;
            for (size_t i = k; i <= l && zero; ++i)
                if (i != j && A(i, j) != 0.0) zero = false;
            if (!zero) continue;
            exchange(j, k);
            ++k;
            again = true;
            break;
        }
    }
    // the scaling; each accepted step lowers the norm sum by 5 % at least, the cap only guards against a value
    // that is not finite
    // balanc.f lines 121 to 161 (its loop "for norm reduction"), which has no cap: it repeats until no row is
    // rescaled. A scaling by f is accepted only when the new sum c f + r / f, written (c f^2 + r) / f in the code
    // where c already holds c f^2, is below 0.95 times the old c + r (balanc.f line 148, 0.95d0, EISPACK's threshold).
    // The matrix's off-diagonal absolute sum changes only in row i and column i, so every accepted step lowers it by
    // 5 % of c + r or more, which is what lets EISPACK's loop end; the cap of 1000 passes is a design choice of the
    // port, reached only if a value is not finite. The two while loops pick f, a power of the radix, so that c f^2,
    // the column's sum after scaling the column by f and the row by 1/f, lies within a factor radix of r:
    // r / radix <= c f^2 < r radix (lines 135 to 146), which is why c is multiplied by b2 = radix^2 per step.
    for (int pass = 0; pass < 1000; ++pass) {
        bool noconv = false;
        for (size_t i = k; i <= l; ++i) {
            double c = 0.0, r = 0.0;
            for (size_t j = k; j <= l; ++j) {
                if (j == i) continue;
                c += std::fabs(A(j, i));
                r += std::fabs(A(i, j));
            }
            if (c == 0.0 || r == 0.0) continue;
            double g = r / radix;
            double f = 1.0;
            const double s = c + r;
            while (c < g) {
                f *= radix;
                c *= b2;
            }
            g = r * radix;
            while (c >= g) {
                f /= radix;
                c /= b2;
            }
            if ((c + r) / f < 0.95 * s) {
                g = 1.0 / f;
                noconv = true;
                for (size_t j = k; j < n; ++j) A(i, j) *= g;
                for (size_t j = 0; j <= l; ++j) A(j, i) *= f;
            }
        }
        if (!noconv) break;
    }
    *low = k;
    *igh = l;
}

// Reduction of rows and columns low..igh to upper Hessenberg form by elementary similarity transformations with
// partial pivoting; the multipliers are left below the subdiagonal.
// elmhes.f, statement for statement: for each column m - 1 the entry of largest magnitude at or below the subdiagonal
// becomes the pivot (rows and columns i and m exchanged, which is a similarity), then each row below is reduced by
// y = a(ii, m-1) / x times row m, and column m receives + y times column ii, the inverse transformation applied from
// the right, so the eigenvalues are kept. The pivoting keeps every multiplier |y| <= 1, which bounds the growth of
// the entries.
void elmhes(std::vector<double>* am, size_t n, size_t low, size_t igh) {
    std::vector<double>& a = *am;
    auto A = [&](size_t i, size_t j) -> double& { return a[i * n + j]; };
    if (igh < low + 2) return;
    for (size_t m = low + 1; m + 1 <= igh; ++m) {
        const size_t mm1 = m - 1;
        double x = 0.0;
        size_t i = m;
        for (size_t j = m; j <= igh; ++j) {
            if (std::fabs(A(j, mm1)) > std::fabs(x)) {
                x = A(j, mm1);
                i = j;
            }
        }
        if (i != m) {
            for (size_t j = mm1; j < n; ++j) std::swap(A(i, j), A(m, j));
            for (size_t j = 0; j <= igh; ++j) std::swap(A(j, i), A(j, m));
        }
        if (x == 0.0) continue;
        for (size_t ii = m + 1; ii <= igh; ++ii) {
            double y = A(ii, mm1);
            if (y == 0.0) continue;
            y /= x;
            A(ii, mm1) = y;
            for (size_t j = m; j < n; ++j) A(ii, j) -= y * A(m, j);
            for (size_t j = 0; j <= igh; ++j) A(j, m) += y * A(j, ii);
        }
    }
}

// The eigenvalues of an upper Hessenberg matrix by the shifted double QR iteration (Francis); hqr's eigenvalues
// only, with its exceptional shifts after 10 and 20 iterations at one eigenvalue.
// hqr.f lines 59 to 235, with its labels' blocks marked below. The deflation tests (lines 83 to 92 and 114 to 140)
// compare a subdiagonal entry with its diagonal neighbours by adding it to their sum and asking whether the sum
// changed in floating point (tst2 == tst1), a test relative to the neighbours that needs no tolerance constant; the
// 1989 version of hqr.f has these tst1/tst2 forms. t accumulates the exceptional shifts subtracted from the diagonal
// (line 103), and is added back to every eigenvalue found (lines 206 and 214). itn = 30 n (line 77) bounds the total
// number of iterations; at 0 the routine reports failure (line 233, ierr = en), here false.
bool hqr(std::vector<double>* hm, ptrdiff_t n, ptrdiff_t low, ptrdiff_t igh, std::vector<double>* wr,
         std::vector<double>* wi) {
    std::vector<double>& hv = *hm;
    auto H = [&](ptrdiff_t i, ptrdiff_t j) -> double& { return hv[static_cast<size_t>(i * n + j)]; };
    double norm = 0.0;
    ptrdiff_t k = 0;
    for (ptrdiff_t i = 0; i < n; ++i) {
        for (ptrdiff_t j = k; j < n; ++j) norm += std::fabs(H(i, j));
        k = i;
        if (i < low || i > igh) {
            (*wr)[static_cast<size_t>(i)] = H(i, i);
            (*wi)[static_cast<size_t>(i)] = 0.0;
        }
    }
    ptrdiff_t en = igh;
    double t = 0.0;
    ptrdiff_t itn = 30 * n;
    while (en >= low) {
        ptrdiff_t its = 0;
        const ptrdiff_t na = en - 1;
        const ptrdiff_t enm2 = na - 1;
        for (;;) {
            // a single small subdiagonal element
            ptrdiff_t l = en;
            for (; l > low; --l) {
                double s = std::fabs(H(l - 1, l - 1)) + std::fabs(H(l, l));
                if (s == 0.0) s = norm;
                const double tst1 = s;
                const double tst2 = tst1 + std::fabs(H(l, l - 1));
                if (tst2 == tst1) break;
            }
            double x = H(en, en);
            if (l == en) {  // one root found
                (*wr)[static_cast<size_t>(en)] = x + t;
                (*wi)[static_cast<size_t>(en)] = 0.0;
                en = na;
                break;
            }
            double y = H(na, na);
            double w = H(en, na) * H(na, en);
            // Two roots found (hqr.f lines 210 to 232): the eigenvalues of the trailing 2 x 2 block [y, h(na,en);
            // h(en,na), x] are x + p +/- sqrt(p^2 + w) with p = (y - x) / 2 and w = h(en,na) h(na,en). For a real pair
            // the larger in modulus is formed as x + p + sign(p) sqrt(q), without cancellation, and the other from the
            // product of the roots, x - w / zz (zz = p + sign(p) sqrt(q)); for q < 0 the pair is x + p +/- j sqrt(-q).
            if (l == na) {  // two roots found
                const double p = (y - x) / 2.0;
                const double q = p * p + w;
                double zz = std::sqrt(std::fabs(q));
                x += t;
                if (q >= 0.0) {
                    zz = p + fsign(zz, p);
                    (*wr)[static_cast<size_t>(na)] = x + zz;
                    (*wr)[static_cast<size_t>(en)] = (*wr)[static_cast<size_t>(na)];
                    if (zz != 0.0) (*wr)[static_cast<size_t>(en)] = x - w / zz;
                    (*wi)[static_cast<size_t>(na)] = 0.0;
                    (*wi)[static_cast<size_t>(en)] = 0.0;
                } else {
                    (*wr)[static_cast<size_t>(na)] = x + p;
                    (*wr)[static_cast<size_t>(en)] = x + p;
                    (*wi)[static_cast<size_t>(na)] = zz;
                    (*wi)[static_cast<size_t>(en)] = -zz;
                }
                en = enm2;
                break;
            }
            if (itn == 0) return false;
            if (its == 10 || its == 20) {
                // Exceptional ad-hoc Francis double shift (R. S. Martin, G. Peters & J. H. Wilkinson, "The QR Algorithm
                // for Real Hessenberg Matrices", Numer. Math. 14(3), 219-231, 1970, doi:10.1007/BF02163331, as hqr.f's
                // header cites it), line for
                // line EISPACK's translation hqr.f (https://www.netlib.org/eispack/hqr.f, its == 10 or its == 20,
                // lines 101 to 111: x = 0.75d0 * s, y = x, w = -0.4375d0 * s * s).
                // LAPACK DLAHQR (https://github.com/Reference-LAPACK/lapack/blob/v3.12.1/SRC/dlahqr.f, lines 227 and
                // 229, and 371 to 386) keeps the
                // constants, DAT1 = 3/4 and DAT2 = -0.4375 = -7/16, but takes the shift every 10 iterations since the
                // last deflation, from the active block's bottom or top. Setting x = y = (3/4)*s and w = -(7/16)*s^2
                // defines the shift quadratic
                //   lambda^2 - (x + y)*lambda + (x*y - w) = lambda^2 - (3/2)*s*lambda + s^2 = 0,
                // placing complex-conjugate shifts at ((3 +/- j*sqrt(7)) / 4) * s (exact modulus s) to break cycles.
                // Exact binary rationals 3/4 and -7/16 fold at compile time with zero runtime overhead.
                constexpr double kShiftDat1 = 3.0 / 4.0;
                constexpr double kShiftDat2 = -7.0 / 16.0;
                t += x;
                for (ptrdiff_t i = low; i <= en; ++i) H(i, i) -= x;
                const double s = std::fabs(H(en, na)) + std::fabs(H(na, enm2));
                x = kShiftDat1 * s;
                y = x;
                w = kShiftDat2 * s * s;
            }
            ++its;
            --itn;
            // two consecutive small subdiagonal elements
            // (hqr.f lines 114 to 140) The first column of (H - k1 I)(H - k2 I), with k1 and k2 the eigenvalues of the
            // trailing 2 x 2 block (x + y their sum, x y - w their product), has only three nonzero entries, p, q
            // and r, here scaled by their sum of moduli. Starting the step at row m rather than at l is allowed when
            // the bulge it would create below h(m, m-1) is negligible: the tst1/tst2 test.
            ptrdiff_t m = enm2;
            double p = 0.0, q = 0.0, r = 0.0, zz = 0.0;
            for (; m >= l; --m) {
                zz = H(m, m);
                r = x - zz;
                double s = y - zz;
                p = (r * s - w) / H(m + 1, m) + H(m, m + 1);
                q = H(m + 1, m + 1) - zz - r - s;
                r = H(m + 2, m + 1);
                s = std::fabs(p) + std::fabs(q) + std::fabs(r);
                p /= s;
                q /= s;
                r /= s;
                if (m == l) break;
                const double tst1 =
                    std::fabs(p) * (std::fabs(H(m - 1, m - 1)) + std::fabs(zz) + std::fabs(H(m + 1, m + 1)));
                const double tst2 = tst1 + std::fabs(H(m, m - 1)) * (std::fabs(q) + std::fabs(r));
                if (tst2 == tst1) break;
            }
            const ptrdiff_t mp2 = m + 2;
            for (ptrdiff_t i = mp2; i <= en; ++i) {
                H(i, i - 2) = 0.0;
                if (i != mp2) H(i, i - 3) = 0.0;
            }
            // the double QR step on rows l to en and columns m to en
            // (hqr.f lines 142 to 203) A sequence of 3 x 3 Householder reflections chases the bulge down the matrix,
            // each written as I - (x, y, zz)^T (1, q', r') with x = (p + s) / s, y = q / s, zz = r / s,
            // q' = q / (p + s) and r' = r / (p + s), and s = sign(p) ||(p, q, r)|| chosen, as in householder_qr of
            // lsq_trf.cpp, so that p + s does not cancel; the last reflection (notlas false) is 2 x 2.
            for (ptrdiff_t kk = m; kk <= na; ++kk) {
                const bool notlas = kk != na;
                if (kk != m) {
                    p = H(kk, kk - 1);
                    q = H(kk + 1, kk - 1);
                    r = notlas ? H(kk + 2, kk - 1) : 0.0;
                    x = std::fabs(p) + std::fabs(q) + std::fabs(r);
                    if (x == 0.0) continue;
                    p /= x;
                    q /= x;
                    r /= x;
                }
                const double s = fsign(std::sqrt(p * p + q * q + r * r), p);
                if (kk != m)
                    H(kk, kk - 1) = -s * x;
                else if (l != m)
                    H(kk, kk - 1) = -H(kk, kk - 1);
                p += s;
                x = p / s;
                y = q / s;
                zz = r / s;
                q /= p;
                r /= p;
                const ptrdiff_t jmax = std::min(en, kk + 3);
                if (!notlas) {
                    for (ptrdiff_t j = kk; j <= en; ++j) {
                        const double pp = H(kk, j) + q * H(kk + 1, j);
                        H(kk, j) -= pp * x;
                        H(kk + 1, j) -= pp * y;
                    }
                    for (ptrdiff_t i = l; i <= jmax; ++i) {
                        const double pp = x * H(i, kk) + y * H(i, kk + 1);
                        H(i, kk) -= pp;
                        H(i, kk + 1) -= pp * q;
                    }
                } else {
                    for (ptrdiff_t j = kk; j <= en; ++j) {
                        const double pp = H(kk, j) + q * H(kk + 1, j) + r * H(kk + 2, j);
                        H(kk, j) -= pp * x;
                        H(kk + 1, j) -= pp * y;
                        H(kk + 2, j) -= pp * zz;
                    }
                    for (ptrdiff_t i = l; i <= jmax; ++i) {
                        const double pp = x * H(i, kk) + y * H(i, kk + 1) + zz * H(i, kk + 2);
                        H(i, kk) -= pp;
                        H(i, kk + 1) -= pp * q;
                        H(i, kk + 2) -= pp * r;
                    }
                }
            }
        }
    }
    return true;
}

// ---- roots ----------------------------------------------------------------------------------------------------------

// (re + j im) times (s - r) at s = j f, that is times (-Re r) + j (f - Im r).
inline void mul_factor(double f, const cplx& r, double* re, double* im) {
    const double a = -r.real(), b = f - r.imag();
    const double t = *re * a - *im * b;
    *im = *re * b + *im * a;
    *re = t;
}

// The model of Eq. 449: k times the zeros' factors (z1, then z2) over the poles' factors (p1, then p2), one complex
// division per point (Smith's), the delay last. The products stay within the range of doubles: 20 factors in each of
// the two products, of at most about 1e9 each (the refinement's bounds), make 1e180 at most.
// In detail: the numerator and the denominator are separate products of at most kPzMaxOrder = 20 factors each
// (fixed roots included), and each factor |j f - r| is at most f + |r|. With the refinement's bound |r| <= kBound f_s
// = 1e4 f_s and f_s, the geometric mean of the region's ends, at most about 1e5 Hz for audio data, a factor is at most
// about 1e9, so each product stays below about (1e9)^20 = 1e180, within the double range (largest about 1.8e308);
// k and the ratio of the two products are then formed once per point.
// The division (vr + j vi) = (nr + j ni) / (dr + j di) is R. L. Smith's, "Algorithm 116: Complex division", Commun.
// ACM 5(8), 435 (1962), https://doi.org/10.1145/368637.368661, as CPython's complex division cites it: CPython
// Objects/complexobject.c at the tag v3.13.9, _Py_c_quot, lines 68 to 124 (its comment at lines 87 to 93; PSF
// licence), whose two branches are these, operation for operation. Dividing numerator and denominator by the larger
// of |dr| and |di| first, r = di / dr and d = dr + di r (or the mirror branch), avoids forming dr^2 + di^2, which
// would overflow or underflow long before the quotient does.
void eval_pz(const std::vector<double>& f, double k, const std::vector<cplx>& z1, const std::vector<cplx>& z2,
             const std::vector<cplx>& p1, const std::vector<cplx>& p2, double delay, std::vector<cplx>* out) {
    out->resize(f.size());
    for (size_t i = 0; i < f.size(); ++i) {
        double nr = k, ni = 0.0, dr = 1.0, di = 0.0;
        for (const cplx& z : z1) mul_factor(f[i], z, &nr, &ni);
        for (const cplx& z : z2) mul_factor(f[i], z, &nr, &ni);
        for (const cplx& p : p1) mul_factor(f[i], p, &dr, &di);
        for (const cplx& p : p2) mul_factor(f[i], p, &dr, &di);
        double vr, vi;
        if (std::fabs(dr) >= std::fabs(di)) {
            const double r = di / dr, d = dr + di * r;
            vr = (nr + ni * r) / d;
            vi = (ni - nr * r) / d;
        } else {
            const double r = dr / di, d = dr * r + di;
            vr = (nr * r + ni) / d;
            vi = (ni * r - nr) / d;
        }
        if (delay != 0.0) {
            const double ph = -2.0 * kPi * f[i] * delay;
            const double c = std::cos(ph), s = std::sin(ph);
            (*out)[i] = cplx(vr * c - vi * s, vr * s + vi * c);
        } else {
            (*out)[i] = cplx(vr, vi);
        }
    }
}

void eval_pz(const std::vector<double>& f, double k, const std::vector<cplx>& zeros, const std::vector<cplx>& poles,
             double delay, std::vector<cplx>* out) {
    static const std::vector<cplx> none;
    eval_pz(f, k, none, zeros, none, poles, delay, out);
}

// The real gain of least weighted squares for the shape q: Re sum w conj(q) h over sum w |q|^2.
// Derivation: E(K) = sum w |h - K q|^2 = sum w (|h|^2 - 2 K Re(conj(q) h) + K^2 |q|^2) for real K, and dE/dK = 0 gives
// K = sum w Re(conj(q) h) / sum w |q|^2. K is kept real because the model's polynomials have real coefficients
// (a real impulse response, framework_plan.md, Section 118.6); a complex K would rotate the phase at every frequency.
double gain_of(const std::vector<cplx>& h, const std::vector<cplx>& q, const std::vector<double>& w) {
    double num = 0.0, den = 0.0;
    for (size_t i = 0; i < h.size(); ++i) {
        num += w[i] * (std::conj(q[i]) * h[i]).real();
        const double a = std::abs(q[i]);
        den += w[i] * a * a;
    }
    return num / den;
}

// Roots of a real polynomial (pz_fit_candidates.clean_conj): an imaginary part within kConjTol of the modulus set to
// zero, each other root paired with the nearest remaining one to its conjugate and both made exact conjugates.
// The pair's common value is the mean of a and the conjugate of its partner, m = (a + conj(b)) / 2, so the rounding
// errors of the two computed roots are averaged rather than one of them discarded; the threshold scales with
// max(1, |a|), absolute for roots of modulus below 1 and relative above (in units of f_s where pz_linear_fit calls it,
// in hertz where canon does).
std::vector<cplx> clean_conj(const std::vector<cplx>& r) {
    std::vector<cplx> out;
    std::vector<bool> used(r.size(), false);
    for (size_t i = 0; i < r.size(); ++i) {
        if (used[i]) continue;
        used[i] = true;
        const cplx a = r[i];
        if (std::fabs(a.imag()) <= kConjTol * std::max(1.0, std::abs(a))) {
            out.push_back(cplx(a.real(), 0.0));
            continue;
        }
        size_t jb = r.size();
        double db = kInf;
        for (size_t j = 0; j < r.size(); ++j) {
            if (used[j]) continue;
            const double d = std::abs(r[j] - std::conj(a));
            if (d < db) {
                db = d;
                jb = j;
            }
        }
        if (jb == r.size()) {
            out.push_back(cplx(a.real(), 0.0));
            continue;
        }
        used[jb] = true;
        const cplx m = 0.5 * (a + std::conj(r[jb]));
        out.push_back(cplx(m.real(), std::fabs(m.imag())));
        out.push_back(cplx(m.real(), -std::fabs(m.imag())));
    }
    return out;
}

// clean_conj, then the real roots and the pairs ordered by modulus (then real part), each pair as upper then lower,
// so that a fit's parameters come in one order whatever order the eigenvalues came in.
std::vector<cplx> canon(const std::vector<cplx>& r) {
    std::vector<cplx> units;
    for (const cplx& x : clean_conj(r))
        if (x.imag() >= 0.0) units.push_back(x);
    std::stable_sort(units.begin(), units.end(), [](const cplx& a, const cplx& b) {
        const double ma = std::abs(a), mb = std::abs(b);
        if (ma != mb) return ma < mb;
        return a.real() < b.real();
    });
    std::vector<cplx> out;
    for (const cplx& x : units) {
        out.push_back(x);
        if (x.imag() > 0.0) out.push_back(std::conj(x));
    }
    return out;
}

// The refinement's parameters (pz_fit_candidates.pack): a real root as its value, a pair as its real and imaginary
// parts (imaginary > 0), each divided by scale.
void pack(const std::vector<cplx>& roots, double scale, std::vector<double>* vals, std::vector<int>* kinds) {
    for (const cplx& r : canon(roots)) {
        if (r.imag() == 0.0) {
            vals->push_back(r.real() / scale);
            kinds->push_back(0);
        } else if (r.imag() > 0.0) {
            vals->push_back(r.real() / scale);
            vals->push_back(r.imag() / scale);
            kinds->push_back(1);
        }
    }
}

// The roots of the parameters vals[0..) of the kinds, each times scale, appended to *out; returns the parameters read.
size_t unpack(const double* vals, const std::vector<int>& kinds, double scale, std::vector<cplx>* out) {
    size_t i = 0;
    for (int kd : kinds) {
        if (kd == 0) {
            out->push_back(cplx(vals[i] * scale, 0.0));
            i += 1;
        } else {
            const double re = vals[i] * scale, im = vals[i + 1] * scale;
            out->push_back(cplx(re, im));
            out->push_back(cplx(re, -im));
            i += 2;
        }
    }
    return i;
}

// The roots without r and, for a complex r, without its conjugate (each once).
std::vector<cplx> drop_root(const std::vector<cplx>& roots, const cplx& r) {
    bool gone_r = false, gone_c = r.imag() == 0.0;
    std::vector<cplx> out;
    for (const cplx& x : roots) {
        if (!gone_r && x == r) {
            gone_r = true;
            continue;
        }
        if (!gone_c && x == std::conj(r)) {
            gone_c = true;
            continue;
        }
        out.push_back(x);
    }
    return out;
}

// The complex pair of natural frequency f0 (Hz) and quality factor q: s^2 + (f0 / q) s + f0^2 = 0.
// Its roots are s = -f0 / (2 q) +/- j f0 sqrt(1 - 1 / (4 q^2)), complex for q > 0.5 (kPeakQMin keeps q above that),
// with |s| = f0 and Q = |s| / (2 |Re s|), the plan's definition of Q for a pole (framework_plan.md, Section 111.2).
void push_pair(double f0, double q, std::vector<cplx>* out) {
    const double re = -f0 / (2.0 * q);
    const double im = f0 * std::sqrt(1.0 - 1.0 / (4.0 * q * q));
    out->push_back(cplx(re, im));
    out->push_back(cplx(re, -im));
}

// ---- the orthonormal bases and the reweighted fit ------------------------------------------------------------------

// Arnoldi on diag(x) from v0 (pz_fit_candidates.arnoldi): q[k] (columns of length m, stored one after another) holds
// p_k(x) v0 / |v0| with p_k of degree k, orthonormal over the points, and x q[0..n) = q[0..n] H with H (n + 1) x n
// (row-major; its real part, as the points mirrored to -f make it real). Gram-Schmidt run twice.
// This is the Arnoldi process of Brubeck, Nakatsukasa and Trefethen's polyfitA ("Vandermonde with Arnoldi", SIAM
// Review 63(2), 405-415 (2021), https://doi.org/10.1137/19M130100X; arXiv:1911.09988v1, p. 2 and Section 4, p. 3),
// with two differences: the start vector is v0 (the weights, or the weights times H) instead of ones, and the
// vectors are normalised to unit 2-norm instead of norm sqrt(m). Multiplying a column by x (diag(x) q[k]) raises the
// degree of the polynomial by one, and removing its projections on the earlier columns keeps the basis orthonormal,
// so q[k] = p_k(x) v0 / |v0| and x p_k(x) = sum_{l <= k+1} H[l][k] p_l(x) (Eq. 452's recurrence). The columns of a
// Vandermonde matrix in powers of x would differ by many orders of magnitude (Section 111.2, Figure 350); these are
// orthonormal, with condition number 1. Classical Gram-Schmidt loses orthogonality in floating point when v nearly
// lies in the span of the earlier columns; a second pass removes what the first left (the coefficients of both passes
// are added into H), a design choice of the Python reference. Why H is real: with the points x and their mirrors
// conj(x) = -x, and v0 at the mirror the conjugate of v0 at the point, every inner product sum conj(q_j) x q_k pairs
// each term with its conjugate, so it is real, and the polynomials have real coefficients (Richardson and Formenti
// 1982, Fig. 12, p. 7, for the same use of the negative frequencies). The imaginary parts dropped are rounding.
bool arnoldi(const std::vector<cplx>& x, const std::vector<cplx>& v0, size_t n, std::vector<cplx>* qm,
             std::vector<double>* hr) {
    const size_t m = x.size();
    std::vector<cplx>& q = *qm;
    q.assign(m * (n + 1), cplx(0.0, 0.0));
    std::vector<cplx> hc((n + 1) * n, cplx(0.0, 0.0));
    double nv = 0.0;
    for (const cplx& v : v0) nv += v.real() * v.real() + v.imag() * v.imag();
    nv = std::sqrt(nv);
    if (!(nv > 0.0) || !std::isfinite(nv)) return false;
    for (size_t i = 0; i < m; ++i) q[i] = v0[i] / nv;
    std::vector<cplx> v(m), c(n + 1);
    for (size_t k = 0; k < n; ++k) {
        for (size_t i = 0; i < m; ++i) v[i] = x[i] * q[k * m + i];
        for (int pass = 0; pass < 2; ++pass) {
            for (size_t j = 0; j <= k; ++j) {
                cplx sum(0.0, 0.0);
                for (size_t i = 0; i < m; ++i) sum += std::conj(q[j * m + i]) * v[i];
                c[j] = sum;
            }
            for (size_t i = 0; i < m; ++i) {
                cplx sum(0.0, 0.0);
                for (size_t j = 0; j <= k; ++j) sum += q[j * m + i] * c[j];
                v[i] -= sum;
            }
            for (size_t j = 0; j <= k; ++j) hc[j * n + k] += c[j];
        }
        double hn = 0.0;
        for (const cplx& e : v) hn += e.real() * e.real() + e.imag() * e.imag();
        hn = std::sqrt(hn);
        if (!(hn > 0.0) || !std::isfinite(hn)) return false;
        hc[(k + 1) * n + k] = hn;
        for (size_t i = 0; i < m; ++i) q[(k + 1) * m + i] = v[i] / hn;
    }
    hr->resize(hc.size());
    for (size_t i = 0; i < hc.size(); ++i) (*hr)[i] = hc[i].real();
    return true;
}

// The roots of sum_k c_k p_k(x) for the polynomials of an Arnoldi run (pz_fit_candidates.basis_roots): the
// eigenvalues of H[:n, :n] - outer(c[:n], H[n, :n]) / c[n], a confederate matrix (Eq. 453). A leading coefficient
// below kLeadTol of |c| lowers the degree (a root at infinity).
// Derivation (framework_plan.md, Section 111.2, Eq. 453): write P(x) = [p_0(x), ..., p_{n-1}(x)] as a row. The
// recurrence x p_k = sum_{l <= k+1} H[l][k] p_l reads x P(x) = P(x) H_n + H[n][n-1] p_n(x) e_{n-1}^T, with H_n the
// leading n x n block and e_{n-1} the last unit vector. At a root x* of sum_k c_k p_k,
// p_n(x*) = -P(x*) c_{0:n-1} / c_n,
// so x* P(x*) = P(x*) (H_n - c_{0:n-1} H[n][n-1] e_{n-1}^T / c_n): the row P(x*), which is not zero since p_0 is a
// nonzero constant, is a left eigenvector of that matrix with the eigenvalue x*. Row n of H has only the entry
// H[n][n-1], so outer(c[:n], H[n, :n]) / c[n] changes only the last column of the Hessenberg matrix, which stays
// Hessenberg for hqr. Finding the roots this way never converts the polynomial to powers of x, which would bring
// back the ill-conditioning of the monomial basis (Section 111.2).
bool basis_roots(const std::vector<double>& hr, size_t n, const std::vector<double>& c, std::vector<cplx>* roots) {
    roots->clear();
    double nc = 0.0;
    for (double v : c) nc += v * v;
    nc = std::sqrt(nc);
    size_t nn = n;
    while (nn > 0 && std::fabs(c[nn]) < kLeadTol * nc) --nn;
    if (nn == 0) return true;
    std::vector<double> mm(nn * nn);
    for (size_t i = 0; i < nn; ++i)
        for (size_t j = 0; j < nn; ++j) mm[i * nn + j] = hr[i * n + j] - c[i] * hr[nn * n + j] / c[nn];
    return pz_eigenvalues(mm, nn, roots);
}

// ---- the fit's data, models and tests -------------------------------------------------------------------------------

struct Data {
    std::vector<double> f;      // the region's points, ascending
    std::vector<cplx> h;
    std::vector<double> sigma;  // each point's noise; empty without one
    std::vector<double> w;      // the fit's weights
    double fs = 1.0;            // the geometric mean of the region's ends
    std::vector<cplx> fz, fp;   // the fixed roots, full lists
    std::vector<cplx> big_f;    // their response at the points
    bool fit_t = false;
    bool stable = false;        // the free poles held in the left half-plane (Section 118.5, O3)
    int test = PZ_TEST_CHI2;
    double k = 3.0, s0 = 2.0;
};

// Each root moved to the left half-plane: its real part's sign made negative, its imaginary part kept. This is the
// mirror image of a root on the right, as vector fitting moves an unstable pole: B. Gustavsen, A. Semlyen, "Rational
// approximation of frequency domain responses by vector fitting", IEEE Transactions on Power Delivery 14(3),
// 1052-1061 (1999), https://doi.org/10.1109/61.772353, Section 2, the end of Stage #1 (pole identification), the
// second paragraph after Eq. (8), p. 1053 ("inverting the sign of their real parts") (framework_plan.md, reference
// MP3).
// The mirror image p' = -conj(p) leaves the magnitude response of the factor unchanged on the imaginary axis:
// |j f - p|^2 = (Re p)^2 + (f - Im p)^2 = |j f - p'|^2 (framework_plan.md, Section 120.1, Eq. 476), so the reweighting
// of Eq. 451 sees the same |D| either way; only the phase changes, which the refinement then fits.
std::vector<cplx> flipped(const std::vector<cplx>& r) {
    std::vector<cplx> out;
    out.reserve(r.size());
    for (const cplx& x : r) out.emplace_back(-std::fabs(x.real()), x.imag());
    return out;
}

struct Fit {
    bool ok = false;
    std::vector<cplx> zeros, poles;  // the free roots
    double k = 0.0, t = 0.0;
    double score = kNaN;
    int n_par = 0;
    // the reweighted fit it started from, for a second start from the largest peak later (second_start)
    std::vector<cplx> lin_zeros;
    double lin_score = kNaN;
    int p = 0;
};

// The model's shape (gain 1): the fixed roots first, then the free ones.
void shape(const Data& d, const std::vector<cplx>& zeros, const std::vector<cplx>& poles, double t,
           std::vector<cplx>* q) {
    eval_pz(d.f, 1.0, d.fz, zeros, d.fp, poles, t, q);
}

// The chosen test's ratio, at most 1 for a good fit: (V0 / (S0 R))^2 with the fit's weights (Eq. 457, squared so that
// both tests are power ratios), or chi2/nu over 1 + k sqrt(2 / nu) (Eq. 456). NaN without noise.
// Eq. 457 is the test of US patent 4,654,809 (J. L. Adcock, Hewlett-Packard, 1987), col. 17, Eqs. (57) and (58):
// V0 = sqrt(sum W |H_fit - H|^2 / sum W |H|^2), the weighted error-to-signal ratio, and R = sqrt(sum W sigma^2 /
// sum W |H|^2), the noise-to-signal ratio; the fit is poor when V0 exceeds S0 R. Here W is the fit's own weight w.
// Eq. 456: with sigma the standard deviation of a point's complex noise (E|n|^2 = sigma^2), its real and imaginary
// parts each have variance sigma^2 / 2, so sum (Re e)^2 / (sigma^2 / 2) + (Im e)^2 / (sigma^2 / 2) = 2 sum |e|^2 /
// sigma^2 is a chi-square sum over the 2 m real values; fitting n_par real parameters leaves nu = 2 m - n_par degrees
// of freedom (Schoukens, Pintelon and Renneboog 1989, Eq. (30), p. 174: expected cost m - n_par / 2), hence
// chi2/nu = 2 sum |e|^2 / sigma^2 / nu, of mean 1 and standard deviation sqrt(2 / nu) for the right model (pz_fit.h,
// PzSettings::k).
double score_of(const Data& d, const std::vector<cplx>& zeros, const std::vector<cplx>& poles, double k, double t,
                int n_par) {
    if (d.sigma.empty()) return kNaN;
    std::vector<cplx> q;
    shape(d, zeros, poles, t, &q);
    const size_t m = d.f.size();
    if (d.test == PZ_TEST_HP) {
        double num = 0.0, den = 0.0, ns = 0.0;
        for (size_t i = 0; i < m; ++i) {
            const double e = std::abs(k * q[i] - d.h[i]);
            const double a = std::abs(d.h[i]);
            num += d.w[i] * e * e;
            den += d.w[i] * a * a;
            ns += d.w[i] * d.sigma[i] * d.sigma[i];
        }
        const double v0 = std::sqrt(num / den);
        const double r = std::sqrt(ns / den);
        const double x = v0 / (d.s0 * r);
        return x * x;
    }
    const double nu = static_cast<double>(2 * m) - n_par;
    double sum = 0.0;
    for (size_t i = 0; i < m; ++i) {
        const double e = std::abs(d.h[i] - k * q[i]);
        sum += e * e / (d.sigma[i] * d.sigma[i]);
    }
    const double chi = 2.0 * sum / nu;
    return chi / (1.0 + d.k * std::sqrt(2.0 / nu));
}

// The refinement's objective: sum w |H - K q|^2.
double objective(const Data& d, const Fit& fit) {
    std::vector<cplx> q;
    shape(d, fit.zeros, fit.poles, fit.t, &q);
    double sum = 0.0;
    for (size_t i = 0; i < d.f.size(); ++i) {
        const double e = std::abs(d.h[i] - fit.k * q[i]);
        sum += d.w[i] * e * e;
    }
    return sum;
}

// ---- the refinement -------------------------------------------------------------------------------------------------

struct RefineProblem {
    const Data* d = nullptr;
    std::vector<int> zk, pk;  // the kinds of the free zeros' and poles' parameters
    double t = 0.0;           // the delay when it is not fitted
    std::vector<double> sw;   // sqrt(w)
    std::vector<cplx> zz, pp, q, g;
};

void refine_roots(const RefineProblem& rp, const std::vector<double>& x, std::vector<cplx>* zz,
                  std::vector<cplx>* pp, double* t) {
    const Data& d = *rp.d;
    zz->clear();
    pp->clear();
    const size_t nz = unpack(x.data(), rp.zk, d.fs, zz);
    const size_t np = unpack(x.data() + nz, rp.pk, d.fs, pp);
    *t = d.fit_t ? x[nz + np] / d.fs : rp.t;
}

// Eq. 454 with the gain eliminated (its weighted least-squares value for each set of roots): the real and then the
// imaginary parts of sqrt(w) (H - K q).
// The model is linear in K and nonlinear in the roots and the delay, so K is not a parameter of the least squares:
// for any roots, the best real K is gain_of's closed form, and the residual is that of the best K. Minimising this
// reduced residual over the roots alone gives the same minimum as minimising over the roots and K together, with one
// parameter fewer and no scaling problem between K and the roots. With weights 1 / sigma^2, sum r^2 = sum |H - K q|^2 /
// sigma^2 is Eq. 454's maximum-likelihood cost (pz_fit.h, Schoukens, Pintelon and Renneboog 1989, Eq. (22)).
void refine_residual(const std::vector<double>& x, std::vector<double>* r, void* user) {
    RefineProblem& rp = *static_cast<RefineProblem*>(user);
    const Data& d = *rp.d;
    double t = 0.0;
    refine_roots(rp, x, &rp.zz, &rp.pp, &t);
    shape(d, rp.zz, rp.pp, t, &rp.q);
    const double k = gain_of(d.h, rp.q, d.w);
    const size_t m = d.f.size();
    r->resize(2 * m);
    for (size_t i = 0; i < m; ++i) {
        const cplx e = rp.sw[i] * (d.h[i] - k * rp.q[i]);
        (*r)[i] = e.real();
        (*r)[m + i] = e.imag();
    }
}

// The Jacobian of refine_residual. With g = d ln q / dx for each parameter (a zero's factor (s - r) gives
// -f_s / (s - r) for a real zero, minus f_s times the sum of 1 / (s - r) over a pair's two members for its real
// part and j f_s times their difference, 1 / (s - r*) - 1 / (s - r), for its imaginary part; a pole's the opposite;
// the delay -j 2 pi f / f_s), the gain's derivative is dK = (dN D - N dD) / D^2 with N = sum w Re(q* H),
// D = sum w |q|^2, dN = sum w Re((q g)* H) and dD = 2 sum w |q|^2 Re(g), and that of sqrt(w) (H - K q) is
// -sqrt(w) (dK + K g) q.
// framework_plan.md, Section 111.15, Eqs. 465 and 466, where this Jacobian is checked against SciPy's central
// differences (scripts_archive/pz_fit/pzfit_jacobian_check.py). The steps of the derivation: q is a product of
// factors (s - r)^e (e = +1 for a zero, -1 for a pole) and e^{-j 2 pi f T}, so dq/dx = q d(ln q)/dx = q g, and
// d ln(s - r)^e / dr = -e / (s - r). A parameter x is a root divided by f_s (pack), so dr/dx = f_s. For a pair
// r = (a + j b) f_s and conj(r), d/da gives -e f_s (1/(s - r) + 1/(s - conj(r))) and d/db, with dr/db = j f_s and
// d conj(r)/db = -j f_s, gives -e j f_s / (s - r) + e j f_s / (s - conj(r)) = e j f_s (1/(s - conj(r)) - 1/(s - r)).
// The delay is x / f_s, so d/dx of -j 2 pi f T is -j 2 pi f / f_s. dD uses d|q|^2 = 2 Re(conj(q) dq) = 2 |q|^2 Re(g).
// The derivative is exact, so the refinement needs no forward differences (Section 111.15: the climb of response E
// took 5.3 s rather than 8.4 s with them, and its path stays with the Python reference to about 1e-14).
void refine_jacobian(const std::vector<double>& x, std::vector<double>* J, void* user) {
    RefineProblem& rp = *static_cast<RefineProblem*>(user);
    const Data& d = *rp.d;
    double t = 0.0;
    refine_roots(rp, x, &rp.zz, &rp.pp, &t);
    shape(d, rp.zz, rp.pp, t, &rp.q);
    const size_t m = d.f.size(), n = x.size();
    double num = 0.0, den = 0.0;
    for (size_t i = 0; i < m; ++i) {
        num += d.w[i] * (std::conj(rp.q[i]) * d.h[i]).real();
        const double a = std::abs(rp.q[i]);
        den += d.w[i] * a * a;
    }
    const double k = num / den;
    J->assign(2 * m * n, 0.0);
    rp.g.resize(m);
    size_t col = 0;
    auto fill = [&]() {
        double dnum = 0.0, dden = 0.0;
        for (size_t i = 0; i < m; ++i) {
            const cplx qg = rp.q[i] * rp.g[i];
            dnum += d.w[i] * (std::conj(qg) * d.h[i]).real();
            const double a = std::abs(rp.q[i]);
            dden += 2.0 * d.w[i] * a * a * rp.g[i].real();
        }
        const double dk = (dnum * den - num * dden) / (den * den);
        for (size_t i = 0; i < m; ++i) {
            const cplx de = -rp.sw[i] * (dk * rp.q[i] + k * rp.q[i] * rp.g[i]);
            (*J)[i * n + col] = de.real();
            (*J)[(m + i) * n + col] = de.imag();
        }
        ++col;
    };
    for (int side = 0; side < 2; ++side) {
        const double e = side == 0 ? 1.0 : -1.0;  // the factor's exponent: a zero's +1, a pole's -1
        const std::vector<int>& kinds = side == 0 ? rp.zk : rp.pk;
        const std::vector<cplx>& roots = side == 0 ? rp.zz : rp.pp;
        size_t ri = 0;
        for (int kd : kinds) {
            if (kd == 0) {
                const cplx r = roots[ri++];
                for (size_t i = 0; i < m; ++i) rp.g[i] = -e * d.fs / (cplx(0.0, d.f[i]) - r);
                fill();
            } else {
                const cplx r = roots[ri], rc = roots[ri + 1];
                ri += 2;
                for (size_t i = 0; i < m; ++i) {
                    const cplx s(0.0, d.f[i]);
                    rp.g[i] = -e * d.fs * (1.0 / (s - r) + 1.0 / (s - rc));
                }
                fill();
                for (size_t i = 0; i < m; ++i) {
                    const cplx s(0.0, d.f[i]);
                    rp.g[i] = e * d.fs * cplx(0.0, 1.0) * (1.0 / (s - rc) - 1.0 / (s - r));
                }
                fill();
            }
        }
    }
    if (d.fit_t) {
        for (size_t i = 0; i < m; ++i) rp.g[i] = cplx(0.0, -2.0 * kPi * d.f[i] / d.fs);
        fill();
    }
}

// The maximum-likelihood refinement from the roots given (free ones) and the delay t0: the roots in units of f_s
// within +-kBound (the pairs' imaginary parts from 0), the delay times f_s within +-kBound when it is fitted. With
// stable poles (d.stable) the poles given start in the left half-plane (flipped) and their real parts stay at or
// below 0.
// Why the units of f_s: the parameters are then of order 1 for roots near the region, which suits lsq_trf's x_scale = 1
// (lsq_trf.h) and its relative tolerances. A pair is parametrised by its upper member's real and imaginary parts
// with the imaginary part bounded at 0 from below, so it stays a conjugate pair and the impulse response stays real; a
// pair whose imaginary part reaches 0 becomes a double real root. The tolerances 1e-8 passed to lsq_trf are
// least_squares' defaults for ftol, xtol and gtol (lsq_trf.h), the "SciPy's tolerances" of Section 111.15. The start
// is clamped into the box because lsq_trf, like least_squares, refuses a start outside it.
Fit refine(const Data& d, const std::vector<cplx>& zeros0, const std::vector<cplx>& poles0, double t0, int n_par) {
    RefineProblem rp;
    rp.d = &d;
    rp.t = t0;
    std::vector<double> x0;
    pack(zeros0, d.fs, &x0, &rp.zk);
    pack(d.stable ? flipped(poles0) : poles0, d.fs, &x0, &rp.pk);
    if (d.fit_t) x0.push_back(t0 * d.fs);
    std::vector<double> lb, ub;
    for (const std::vector<int>* kinds : {&rp.zk, &rp.pk}) {
        for (int kd : *kinds) {
            lb.push_back(-kBound);
            ub.push_back(d.stable && kinds == &rp.pk ? 0.0 : kBound);
            if (kd != 0) {
                lb.push_back(0.0);
                ub.push_back(kBound);
            }
        }
    }
    if (d.fit_t) {
        lb.push_back(-kBound);
        ub.push_back(kBound);
    }
    for (size_t i = 0; i < x0.size(); ++i) x0[i] = std::min(std::max(x0[i], lb[i]), ub[i]);
    rp.sw.resize(d.w.size());
    for (size_t i = 0; i < d.w.size(); ++i) rp.sw[i] = std::sqrt(d.w[i]);
    std::vector<double> x = x0;
    if (!x0.empty()) {
        LsqResult res;
        if (lsq_trf(refine_residual, &rp, x0, lb, ub, kMaxNfev, &res, 1e-8, 1e-8, 1e-8, refine_jacobian)) x = res.x;
    }
    Fit out;
    out.ok = true;
    out.n_par = n_par;
    refine_roots(rp, x, &out.zeros, &out.poles, &out.t);
    std::vector<cplx> q;
    shape(d, out.zeros, out.poles, out.t, &q);
    out.k = gain_of(d.h, q, d.w);
    out.score = score_of(d, out.zeros, out.poles, out.k, out.t, n_par);
    return out;
}

// A start from the response's largest peak (pz_fit_candidates.peak_start, as the 35670A takes its starting estimates
// from peaks, OG p. 16-8): a pair at the frequency of the largest |H| with Q from the points around it within 3 dB of
// it (their span at least half the spacing there), at least kPeakQMin; the other poles real and spread
// logarithmically over the region.
// OG is the Agilent 35670A Operator's Guide, part number 35670-90053 (October 2000), p. 16-8, "Max Order Operation":
// its fitter looks for peaks in the second derivative of the real and imaginary parts; this start takes only the
// largest peak of |H| (Section 111.15, "Choices the build made"). Q is the resonance's frequency over its half-power
// (-3 dB) bandwidth, Q = f0 / (f_hi - f_lo), with the half-power level |H_peak| / sqrt(2) (|H|^2 halved); that is
// exact for a second-order band-pass resonance, close for other second-order resonances of high Q, and a starting
// estimate in any case. The floor (f[ip + 1] - f[ip - 1]) / 2, the mean spacing of the points around the peak, keeps
// a peak resolved by a single point from giving an infinite Q.
std::vector<cplx> peak_start(const std::vector<double>& f, const std::vector<cplx>& h, int n_poles) {
    const size_t m = f.size();
    size_t ip = 0;
    for (size_t i = 1; i < m; ++i)
        if (std::abs(h[i]) > std::abs(h[ip])) ip = i;
    const double half = std::abs(h[ip]) / std::sqrt(2.0);
    size_t lo = ip, hi = ip;
    while (lo > 0 && std::abs(h[lo - 1]) >= half) --lo;
    while (hi + 1 < m && std::abs(h[hi + 1]) >= half) ++hi;
    const size_t a = ip > 0 ? ip - 1 : 0;
    const size_t b = std::min(m - 1, ip + 1);
    const double width = std::max(f[hi] - f[lo], (f[b] - f[a]) / 2.0);
    std::vector<cplx> poles;
    push_pair(f[ip], std::max(kPeakQMin, f[ip] / width), &poles);
    const int n_real = n_poles - 2;
    const double span = f.back() / f.front();
    for (int j = 0; j < n_real; ++j) {
        const double x = n_real == 1 ? f.front() : f.front() * std::pow(span, static_cast<double>(j) / (n_real - 1));
        poles.push_back(cplx(-x, 0.0));
    }
    return poles;
}

bool better(const Data& d, const Fit& b, const Fit& a) {
    if (!a.ok) return b.ok;
    if (!b.ok) return false;
    if (!d.sigma.empty()) return b.score < a.score;
    return objective(d, b) < objective(d, a);
}

// The second start (D2): when the reweighted fit a fit started from is not good (or cannot be judged), the refinement
// again from the response's largest peak, the better of the two kept. Fixed Order takes it for its fit, Max Order only
// for the fit that ends a climb without a good fit (way (b) of framework_plan.md, Section 111.15, the user's choice: a
// climb of many poles gains nothing from a start of one pair and real poles, and paid twice for it).
Fit second_start(const Data& d, const Fit& fit, double t0) {
    if (!fit.ok || fit.lin_score <= 1.0 || fit.p < 2) return fit;
    const size_t m = d.f.size();
    std::vector<cplx> hw(m);
    for (size_t i = 0; i < m; ++i) {
        const double ph = 2.0 * kPi * d.f[i] * t0;
        hw[i] = d.h[i] * cplx(std::cos(ph), std::sin(ph)) / d.big_f[i];
    }
    Fit alt = refine(d, fit.lin_zeros, peak_start(d.f, hw, fit.p), t0, fit.n_par);
    alt.lin_zeros = fit.lin_zeros;
    alt.lin_score = fit.lin_score;
    alt.p = fit.p;
    return better(d, alt, fit) ? alt : fit;
}

// One fit at the free orders p and z (D2): the reweighted orthonormal fit of the data with the delay t0 and the fixed
// roots divided out, then the refinement; with second, the second start too. The fit keeps the reweighted fit's zeros
// and judgement, so that its second start can come later.
// Dividing out: the model is K q_free F e^{-j 2 pi f t0}, with F the fixed roots' response (d.big_f), so the linear
// fit is made on hw = H e^{+j 2 pi f t0} / F, as the instruments divide an entered delay out before their fit
// (framework_plan.md, Section 111.1). The weights follow the division:
// w |H - K q F e^{...}|^2 = (w |F|^2) |hw - K q|^2,
// hence ww = w |F|^2, so the linear fit minimises the same weighted error. n_par counts the real parameters, the gain,
// one per free root (a pair counts two) and the delay when it is fitted, for nu = 2 m - n_par in Eq. 456.
Fit fit_once(const Data& d, int p, int z, double t0, bool second) {
    const size_t m = d.f.size();
    std::vector<cplx> hw(m);
    std::vector<double> ww(m);
    for (size_t i = 0; i < m; ++i) {
        const double ph = 2.0 * kPi * d.f[i] * t0;
        hw[i] = d.h[i] * cplx(std::cos(ph), std::sin(ph)) / d.big_f[i];
        const double a = std::abs(d.big_f[i]);
        ww[i] = d.w[i] * a * a;
    }
    const int n_par = 1 + p + z + (d.fit_t ? 1 : 0);
    PzLinear lin;
    std::string err;
    if (!pz_linear_fit(d.f, hw, ww, p, z, &lin, &err)) return Fit();
    if (d.stable) lin.poles = canon(flipped(lin.poles));  // its poles on the right moved to their mirror images
    std::vector<cplx> q;
    shape(d, lin.zeros, lin.poles, t0, &q);
    const double lin_score = score_of(d, lin.zeros, lin.poles, gain_of(d.h, q, d.w), t0, n_par);
    Fit best = refine(d, lin.zeros, lin.poles, t0, n_par);
    best.lin_zeros = lin.zeros;
    best.lin_score = lin_score;
    best.p = p;
    return second ? second_start(d, best, t0) : best;
}

// The cancellation (D6): each free pole (real, or a pair) with the nearest free zero of its kind; the pair goes
// when the fit without it, its gain fitted again, stays good, the one of least harm first, until none can go; then
// the fit is refined again. Returns the poles cancelled.
// The user's decision D6 (a) (framework_plan.md, Sections 111.4, 111.10 and 111.12), in place of the 35670A's rule,
// which cancels coincident poles and zeros with the coherence setting how close (Agilent 35670A Operator's Guide,
// p. 16-8). Removing a pole p with a zero z multiplies the response by (j f - p) / (j f - z), which differs from 1 by
// (z - p) / (j f - z), so a pair whose members nearly coincide changes the response little (Eq. 458), and the test
// of a good fit decides whether that change is within the noise. "Of its kind": a real pole with a real zero, a pair
// with a pair, so that the remaining roots stay real or conjugate.
int cancel_pairs(const Data& d, Fit* fit) {
    std::vector<cplx> zs = canon(fit->zeros), ps = canon(fit->poles);
    int n_cancel = 0;
    std::vector<cplx> q;
    for (;;) {
        bool found = false;
        double best_sc = kInf;
        std::vector<cplx> best_z, best_p;
        int best_n = 0;
        for (const cplx& p : ps) {
            if (p.imag() < 0.0) continue;
            const bool real_p = p.imag() == 0.0;
            bool have = false;
            cplx zb;
            double db = kInf;
            for (const cplx& z : zs) {
                if (z.imag() < 0.0 || (z.imag() == 0.0) != real_p) continue;
                const double dz = std::abs(z - p);
                if (!have || dz < db) {
                    have = true;
                    db = dz;
                    zb = z;
                }
            }
            if (!have) continue;
            const std::vector<cplx> zs2 = drop_root(zs, zb), ps2 = drop_root(ps, p);
            shape(d, zs2, ps2, fit->t, &q);
            const double k2 = gain_of(d.h, q, d.w);
            const int n2 = 1 + static_cast<int>(zs2.size() + ps2.size()) + (d.fit_t ? 1 : 0);
            const double sc = score_of(d, zs2, ps2, k2, fit->t, n2);
            if (sc <= 1.0 && (!found || sc < best_sc)) {
                found = true;
                best_sc = sc;
                best_z = zs2;
                best_p = ps2;
                best_n = real_p ? 1 : 2;
            }
        }
        if (!found) break;
        zs = best_z;
        ps = best_p;
        n_cancel += best_n;
    }
    if (n_cancel == 0) return 0;
    const int n_par = 1 + static_cast<int>(zs.size() + ps.size()) + (d.fit_t ? 1 : 0);
    *fit = refine(d, zs, ps, fit->t, n_par);
    return n_cancel;
}

// numpy.unwrap of the phases ph (discont pi, period 2 pi).
// numpy/lib/_function_base_impl.py at the tag v2.3.5, unwrap, lines 1730 to 1823 (BSD-3-Clause licence), statement
// for statement with discont = period / 2 = pi: each step dd is reduced to ddmod in [-pi, pi) by a floored modulo
// (std::fmod truncates, so a negative remainder is moved up by 2 pi to match numpy.mod), a step of exactly -pi with
// dd > 0 is taken as +pi (lines 1813 to 1818), and the correction ddmod - dd is applied only where |dd| >= pi
// (line 1820); the corrections are summed (cumsum, line 1822).
std::vector<double> unwrap(const std::vector<double>& ph) {
    std::vector<double> up(ph);
    double cum = 0.0;
    for (size_t i = 1; i < ph.size(); ++i) {
        const double dd = ph[i] - ph[i - 1];
        double ddmod = std::fmod(dd + kPi, 2.0 * kPi);
        if (ddmod < 0.0) ddmod += 2.0 * kPi;
        ddmod -= kPi;
        if (ddmod == -kPi && dd > 0.0) ddmod = kPi;
        double corr = ddmod - dd;
        if (std::fabs(dd) < kPi) corr = 0.0;
        cum += corr;
        up[i] = ph[i] + cum;
    }
    return up;
}

// Eq. 460 over a band of the region: minus the slope of the unwrapped phase up against 2 pi f over the points from lo
// to hi times the region's top (hi 1 taking the top in); false with fewer than 3 points there.
// Eq. 460 (framework_plan.md, Section 111.6): a pure delay T has the phase -2 pi f T, so T = -d(phase)/d(2 pi f); the
// slope is the ordinary least-squares line through the points, sxy / sxx with the means removed. The minimum of 3
// points is a design choice: 2 points would fit a line exactly with no averaging of the phase's noise.
bool slope_start(const std::vector<double>& f, const std::vector<double>& up, double lo, double hi, double* t) {
    const double top = f.back();
    auto in = [&](double fi) { return fi >= top * lo && (hi >= 1.0 || fi < top * hi); };
    double sx = 0.0, sy = 0.0;
    size_t n = 0;
    for (size_t i = 0; i < f.size(); ++i) {
        if (!in(f[i])) continue;
        sx += 2.0 * kPi * f[i];
        sy += up[i];
        ++n;
    }
    if (n < 3) return false;
    const double mx = sx / static_cast<double>(n), my = sy / static_cast<double>(n);
    double sxy = 0.0, sxx = 0.0;
    for (size_t i = 0; i < f.size(); ++i) {
        if (!in(f[i])) continue;
        const double dx = 2.0 * kPi * f[i] - mx;
        sxy += dx * (up[i] - my);
        sxx += dx * dx;
    }
    *t = sxx > 0.0 ? -sxy / sxx : 0.0;
    return true;
}

// A fitted delay's starts (the plan's Section 118.5, O2): Eq. 460 over the region's top octave, over the octave below
// it, and 0, each once; a whole fit is made from each and the best kept (rank in pz_fit).
// Why three (framework_plan.md, Section 120.2, Table 302): no one start served every test response; the top octave
// can hold a converter's filter edge whose phase biases the slope, the octave below it avoids that edge, and 0 serves
// responses with no delay. The bands are [0.5, 1] and [0.25, 0.5] times the region's top frequency.
std::vector<double> delay_starts(const std::vector<double>& f, const std::vector<cplx>& h) {
    std::vector<double> ph(h.size());
    for (size_t i = 0; i < h.size(); ++i) ph[i] = std::arg(h[i]);
    const std::vector<double> up = unwrap(ph);
    std::vector<double> out;
    auto add = [&](double v) {
        if (std::find(out.begin(), out.end(), v) == out.end()) out.push_back(v);
    };
    double t = 0.0;
    if (slope_start(f, up, 0.5, 1.0, &t)) add(t);
    if (slope_start(f, up, 0.25, 0.5, &t)) add(t);
    add(0.0);
    return out;
}

double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    const size_t n = v.size();
    return n % 2 ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]);
}

}  // namespace

// ---- the interface -------------------------------------------------------------------------------------------------

bool pz_eigenvalues(std::vector<double> a, size_t n, std::vector<cplx>* ev) {
    ev->clear();
    if (n == 0) return true;
    if (a.size() != n * n) return false;
    for (double v : a)
        if (!std::isfinite(v)) return false;
    size_t low = 0, igh = 0;
    balanc(&a, n, &low, &igh);
    elmhes(&a, n, low, igh);
    for (size_t i = 2; i < n; ++i)
        for (size_t j = 0; j + 1 < i; ++j) a[i * n + j] = 0.0;  // elmhes's multipliers, not needed here
    std::vector<double> wr(n, 0.0), wi(n, 0.0);
    if (!hqr(&a, static_cast<ptrdiff_t>(n), static_cast<ptrdiff_t>(low), static_cast<ptrdiff_t>(igh), &wr, &wi))
        return false;
    for (size_t i = 0; i < n; ++i) {
        if (!std::isfinite(wr[i]) || !std::isfinite(wi[i])) return false;
        ev->push_back(cplx(wr[i], wi[i]));
    }
    return true;
}

bool pz_linear_fit(const std::vector<double>& f, const std::vector<cplx>& h, const std::vector<double>& w,
                   int n_poles, int n_zeros, PzLinear* out, std::string* error) {
    const size_t m = f.size();
    const size_t m2 = 2 * m;
    const size_t np1 = static_cast<size_t>(n_poles) + 1, nz1 = static_cast<size_t>(n_zeros) + 1;
    // np1 > 2 * m2: the stacked real system below has 2 * m2 = 4 m rows and np1 columns, and lsq_svd needs at least as
    // many rows as columns.
    if (m == 0 || h.size() != m || w.size() != m || n_poles < 0 || n_zeros < 0 || np1 > 2 * m2) {
        *error = "invalid sizes";
        return false;
    }
    double fmin = f[0], fmax = f[0];
    for (double x : f) {
        fmin = std::min(fmin, x);
        fmax = std::max(fmax, x);
    }
    // The frequency scale f_s of Eq. 450, the geometric mean of the band's ends (framework_plan.md, Section 111.2), so
    // that x = j f / f_s runs from sqrt(fmin / fmax) to sqrt(fmax / fmin) in modulus, symmetric about 1 on a log scale.
    // The points are mirrored to x* = -x with conj(H) (arnoldi's comment: real polynomials).
    const double fs = std::sqrt(fmin * fmax);
    std::vector<cplx> xm(m2), hm(m2);
    std::vector<double> wm(m2);
    for (size_t i = 0; i < m; ++i) {
        xm[i] = cplx(0.0, f[i] / fs);
        xm[m + i] = std::conj(xm[i]);
        hm[i] = h[i];
        hm[m + i] = std::conj(h[i]);
        wm[i] = wm[m + i] = w[i];
    }
    std::vector<double> lw(m2, 0.0);  // log |D_prev| at the points, 0 for Levy's pass
    std::vector<cplx> zeros, poles, prev;
    bool have_prev = false;
    std::vector<cplx> qn, qd, v0n(m2), v0d(m2), cm(nz1 * np1);
    std::vector<double> hn, hd, ar(2 * m2 * np1), u, sv, vv, d(np1), c(nz1);
    int used = 0;
    for (int it = 0; it < kSkPasses; ++it) {
        used = it + 1;
        // Eq. 451's weights in square-root form: sqrt(w / |D_prev|^2) = sqrt(w) exp(-ln|D_prev|), with ln|D_prev| =
        // lw = sum ln|x - p| over the previous pass's poles (up to the leading coefficient, a constant). A constant
        // factor in all the weights changes nothing, because arnoldi normalises v0 and the solution d is normalised
        // to |d| = 1, so the mean of lw is subtracted first: it keeps exp() within the double range when the
        // product of |x - p| over twenty poles would overflow or underflow.
        double mean = 0.0;
        for (double x : lw) mean += x;
        mean /= static_cast<double>(m2);
        for (size_t i = 0; i < m2; ++i) {
            const double sw = std::sqrt(wm[i]) * std::exp(-(lw[i] - mean));
            v0n[i] = cplx(sw, 0.0);
            v0d[i] = sw * hm[i];
        }
        if (!arnoldi(xm, v0n, static_cast<size_t>(n_zeros), &qn, &hn) ||
            !arnoldi(xm, v0d, static_cast<size_t>(n_poles), &qd, &hd)) {
            *error = "the orthonormal basis broke down";
            return false;
        }
        // C = Q_N^H Q_D, then A = Q_D - Q_N C with its real and imaginary parts stacked
        // (framework_plan.md, Section 111.2, after Eq. 453) In these bases Eq. 450 is min |Q_N c - Q_D d| with the
        // columns of Q_N and of Q_D each orthonormal. For a given d the best c is the projection c = Q_N^H Q_D d, which
        // leaves the residual (I - Q_N Q_N^H) Q_D d = A d; with |d| = 1 (one normalisation of D, in place of Levy's
        // D(0) = 1) the minimum of |A d| is A's smallest singular value, reached at its right singular vector.
        // Stacking real over imaginary parts gives the real least-squares problem whose solution is real; the mirror
        // points make the polynomial coefficients real (arnoldi), so nothing is lost.
        for (size_t a = 0; a < nz1; ++a) {
            for (size_t b = 0; b < np1; ++b) {
                cplx sum(0.0, 0.0);
                for (size_t i = 0; i < m2; ++i) sum += std::conj(qn[a * m2 + i]) * qd[b * m2 + i];
                cm[a * np1 + b] = sum;
            }
        }
        for (size_t i = 0; i < m2; ++i) {
            for (size_t b = 0; b < np1; ++b) {
                cplx s = qd[b * m2 + i];
                cplx sub(0.0, 0.0);
                for (size_t a = 0; a < nz1; ++a) sub += qn[a * m2 + i] * cm[a * np1 + b];
                s -= sub;
                ar[i * np1 + b] = s.real();
                ar[(m2 + i) * np1 + b] = s.imag();
            }
        }
        if (!lsq_svd(ar, 2 * m2, np1, &u, &sv, &vv)) {
            *error = "the singular value decomposition failed";
            return false;
        }
        for (size_t b = 0; b < np1; ++b) d[b] = vv[b * np1 + (np1 - 1)];  // the smallest singular value's vector
        for (size_t a = 0; a < nz1; ++a) {
            cplx sum(0.0, 0.0);
            for (size_t b = 0; b < np1; ++b) sum += cm[a * np1 + b] * d[b];
            // c = Q_N^H Q_D d is real in exact arithmetic (C is real for the mirrored points, as H is in arnoldi);
            // the imaginary part dropped is rounding.
            c[a] = sum.real();
        }
        std::vector<cplx> rz, rp;
        if (n_zeros > 0 && !basis_roots(hn, static_cast<size_t>(n_zeros), c, &rz)) {
            *error = "the eigenvalues of the numerator did not converge";
            return false;
        }
        if (n_poles > 0 && !basis_roots(hd, static_cast<size_t>(n_poles), d, &rp)) {
            *error = "the eigenvalues of the denominator did not converge";
            return false;
        }
        zeros = clean_conj(rz);
        poles = clean_conj(rp);
        // The next pass's ln|D| at the points; the 1e-300 (pz_fit_candidates.log_abs_poly's guard, a design choice
        // just above the smallest normal double, 2.2e-308) keeps the logarithm finite should a pole land on a point.
        for (size_t i = 0; i < m2; ++i) {
            double s = 0.0;
            for (const cplx& p : poles) s += std::log(std::abs(xm[i] - p) + 1e-300);
            lw[i] = s;
        }
        if (poles.empty()) break;  // without poles every pass is the first
        // The stop: each pole's distance to the nearest pole of the previous pass, relative to its modulus (1e-300 the
        // same kind of guard against a pole at 0), below kSkMoved for every pole.
        if (have_prev && poles.size() == prev.size()) {
            double moved = 0.0;
            for (const cplx& p : poles) {
                double dmin = kInf;
                for (const cplx& qv : prev) dmin = std::min(dmin, std::abs(p - qv));
                moved = std::max(moved, dmin / std::max(std::abs(p), 1e-300));
            }
            if (moved < kSkMoved) break;
        }
        prev = poles;
        have_prev = true;
    }
    for (cplx& z : zeros) z *= fs;
    for (cplx& p : poles) p *= fs;
    out->zeros = canon(zeros);
    out->poles = canon(poles);
    std::vector<cplx> q;
    eval_pz(f, 1.0, out->zeros, out->poles, 0.0, &q);
    out->k = gain_of(h, q, w);
    out->passes = used;
    return true;
}

std::vector<cplx> pz_synth(const std::vector<double>& f, double gain, double delay, const std::vector<cplx>& zeros,
                           const std::vector<cplx>& poles) {
    std::vector<cplx> out;
    eval_pz(f, gain, zeros, poles, delay, &out);
    return out;
}

std::vector<cplx> pz_compact(const std::vector<cplx>& full) {
    std::vector<cplx> out;
    for (const cplx& r : canon(full))
        if (r.imag() >= 0.0) out.push_back(r);
    return out;
}

std::vector<cplx> pz_expand(const std::vector<cplx>& compact) {
    std::vector<cplx> out;
    for (const cplx& r : compact) {
        if (r.imag() == 0.0) {
            out.push_back(cplx(r.real(), 0.0));
        } else {
            const double im = std::fabs(r.imag());
            out.push_back(cplx(r.real(), im));
            out.push_back(cplx(r.real(), -im));
        }
    }
    return out;
}

PzResult pz_fit(const std::vector<double>& f_in, const std::vector<cplx>& h_in, const std::vector<double>& snr_db,
                const PzSettings& s, const std::function<bool(const PzStep&)>& on_step) {
    PzResult res;
    res.chi2_nu = res.score = res.es_db = res.ns_db = kNaN;
    if (f_in.size() != h_in.size() || (!snr_db.empty() && snr_db.size() != f_in.size())) {
        res.error = "the frequencies, the response and the SNR differ in length";
        return res;
    }
    if (s.poles < 0 || s.poles > kPzMaxOrder || s.zeros < 0 || s.zeros > kPzMaxOrder) {
        res.error = "the orders must lie from 0 to 20";
        return res;
    }
    if (!(s.k >= 0.0) || !std::isfinite(s.k) || !(s.s0 > 0.0) || !std::isfinite(s.s0) || !(s.floor >= 0.0) ||
        !std::isfinite(s.floor) || !std::isfinite(s.delay) || !(s.f_lo < s.f_hi) || std::isnan(s.f_lo)) {
        res.error = "invalid settings (k, S0, floor, delay or region)";
        return res;
    }
    // the region: points with f > 0 and a finite, non-zero response within the region's ends, ascending in f
    std::vector<size_t> idx;
    for (size_t i = 0; i < f_in.size(); ++i) {
        const double fi = f_in[i];
        const cplx hi = h_in[i];
        if (!(fi > 0.0) || !std::isfinite(fi) || !std::isfinite(hi.real()) || !std::isfinite(hi.imag())) continue;
        if (std::abs(hi) == 0.0 || fi < s.f_lo || fi > s.f_hi) continue;
        idx.push_back(i);
    }
    std::stable_sort(idx.begin(), idx.end(), [&](size_t a, size_t b) { return f_in[a] < f_in[b]; });
    const size_t m = idx.size();
    if (m < 2) {
        res.error = "fewer than 2 points in the region";
        return res;
    }
    Data d;
    d.test = s.test == PZ_TEST_HP ? PZ_TEST_HP : PZ_TEST_CHI2;
    d.k = s.k;
    d.s0 = s.s0;
    std::vector<double> rel(m, kNaN);
    for (size_t j = 0; j < m; ++j) {
        d.f.push_back(f_in[idx[j]]);
        d.h.push_back(h_in[idx[j]]);
        if (!snr_db.empty() && std::isfinite(snr_db[idx[j]])) rel[j] = std::pow(10.0, -snr_db[idx[j]] / 20.0);
    }
    // each point's noise (Eq. 459): sigma = |H| max(10^(-SNR/20), floor); a point without an SNR takes the median of
    // the others' relative noise; without any SNR, the floor alone (or no noise when it is 0)
    // The SNR is a power ratio in dB, |H|^2 / sigma^2 (the FRA's SNR, framework_plan.md, Section 45), so the relative
    // noise is sigma / |H| = 10^(-SNR/20). The median is a design choice; unlike a mean, it is not moved by a few
    // points of very low or very high SNR.
    std::vector<double> known;
    for (double r : rel)
        if (std::isfinite(r)) known.push_back(r);
    const double rmin = std::max(s.floor, kRelMin);
    if (!known.empty()) {
        const double med = median(known);
        for (size_t j = 0; j < m; ++j) {
            const double r = std::isfinite(rel[j]) ? rel[j] : med;
            d.sigma.push_back(std::abs(d.h[j]) * std::max(r, rmin));
        }
    } else if (s.floor > 0.0) {
        for (size_t j = 0; j < m; ++j) d.sigma.push_back(std::abs(d.h[j]) * rmin);
    }
    const bool noise = !d.sigma.empty();
    // The weights (framework_plan.md, Section 111.5, Table 279): 1 / sigma^2 makes the weighted squared error Eq. 454's
    // maximum-likelihood cost; uniform weights suit a noise that is the same at every point; relative weights
    // 1 / |H|^2 weight every point alike in decibels, which suits a noise proportional to |H|.
    for (size_t j = 0; j < m; ++j) {
        double wj = 1.0;
        if (s.weights == PZ_WEIGHTS_SNR && noise) {
            wj = 1.0 / (d.sigma[j] * d.sigma[j]);
        } else if (s.weights == PZ_WEIGHTS_RELATIVE) {
            const double a = std::abs(d.h[j]);
            wj = 1.0 / (a * a);
        }
        d.w.push_back(wj);
    }
    d.fs = std::sqrt(d.f.front() * d.f.back());
    // the fixed roots, each complex one with its conjugate
    for (const std::vector<cplx>* src : {&s.fixed_zeros, &s.fixed_poles}) {
        std::vector<cplx> full;
        for (const cplx& r : *src) {
            if (!std::isfinite(r.real()) || !std::isfinite(r.imag())) {
                res.error = "a fixed root is not finite";
                return res;
            }
            full.push_back(r);
            if (r.imag() != 0.0) full.push_back(std::conj(r));
        }
        (src == &s.fixed_zeros ? d.fz : d.fp) = canon(full);
    }
    // the table holds 20 poles and 20 zeros at most, the fixed ones included (D3): the free ones are bounded by the
    // rest
    const int nfz = static_cast<int>(d.fz.size()), nfp = static_cast<int>(d.fp.size());
    if (nfz > kPzMaxOrder || nfp > kPzMaxOrder) {
        res.error = "more than 20 fixed poles or zeros";
        return res;
    }
    const int p_max = std::min(s.poles, kPzMaxOrder - nfp), z_max = std::min(s.zeros, kPzMaxOrder - nfz);
    if (!s.refine_only && !s.max_order && (s.poles > p_max || s.zeros > z_max)) {
        res.error = "the fixed and the free poles, or zeros, number more than 20";
        return res;
    }
    eval_pz(d.f, 1.0, d.fz, d.fp, 0.0, &d.big_f);
    for (const cplx& v : d.big_f) {
        if (!std::isfinite(v.real()) || !std::isfinite(v.imag()) || std::abs(v) == 0.0) {
            res.error = "a fixed root lies on a point of the region";
            return res;
        }
    }
    d.fit_t = s.delay_mode == PZ_DELAY_FITTED;
    d.stable = s.stable;
    double t0 = 0.0;
    std::vector<double> starts;  // a fitted delay's starts (Section 118.5, O2), each a whole fit
    if (s.delay_mode == PZ_DELAY_ENTERED) {
        t0 = s.delay;
    } else if (d.fit_t) {
        std::vector<cplx> hr(m);
        for (size_t j = 0; j < m; ++j) hr[j] = d.h[j] / d.big_f[j];
        starts = delay_starts(d.f, hr);
        t0 = starts.front();
    }
    if (starts.empty()) starts.push_back(t0);
    if (!s.refine_only && (s.max_order || s.cancel) && !noise) {
        res.error = "the points have no noise (no SNR and the floor 0): Max Order and the cancellation need it";
        return res;
    }
    // A fit needs fewer real parameters than the 2 m real values of the data: at n_par = 2 m, nu = 0 and Eq. 456 cannot
    // be formed (the model could pass through every point), so such orders are refused or end the climb ("points").
    auto too_many = [&](int p, int z) { return 1 + p + z + (d.fit_t ? 1 : 0) >= static_cast<int>(2 * m); };
    // each fit made, recorded and reported; false when the caller has stopped the fit
    auto record = [&](int p, int z, const Fit& fit) {
        PzStep st;
        st.poles = p;
        st.zeros = z;
        st.score = fit.ok ? fit.score : kInf;
        res.steps.push_back(st);
        if (on_step && !on_step(st)) {
            res.error = "cancelled";
            return false;
        }
        return true;
    };
    auto score_or_inf = [](const Fit& fit) { return fit.ok && !std::isnan(fit.score) ? fit.score : kInf; };

    Fit kept;
    if (s.refine_only) {
        // the page's Refine (interfaces.md, Section 13.8): the refinement alone, from the roots given
        const std::vector<cplx> zs = pz_expand(s.start_zeros), ps = pz_expand(s.start_poles);
        for (const std::vector<cplx>* v : {&zs, &ps})
            for (const cplx& r : *v)
                if (!std::isfinite(r.real()) || !std::isfinite(r.imag())) {
                    res.error = "a root to refine is not finite";
                    return res;
                }
        const int p = static_cast<int>(ps.size()), z = static_cast<int>(zs.size());
        if (p + nfp > kPzMaxOrder || z + nfz > kPzMaxOrder) {
            res.error = "the table holds more than 20 poles or zeros";
            return res;
        }
        if (too_many(p, z)) {
            res.error = "too few points for the table's roots";
            return res;
        }
        const double ts = d.fit_t ? s.start_delay : t0;
        kept = refine(d, zs, ps, ts, 1 + p + z + (d.fit_t ? 1 : 0));
        if (!record(p, z, kept)) return res;
        res.why = "refined";
    } else {
        if (!s.max_order && too_many(s.poles, s.zeros)) {
            res.error = "too few points for the orders given";
            return res;
        }
        // One whole fit from the delay's start ts, Max Order's climb or Fixed Order: 0 with a fit (out, why and
        // cancelled set), 1 when the caller stopped it (res.error "cancelled"), 2 when it made none (error set).
        auto from_start = [&](double ts, Fit* out, std::string* why, int* cancelled, std::string* error) -> int {
            *cancelled = 0;
            // Max Order as the 35670A runs it (Agilent 35670A Operator's Guide, p. 16-8, "Max Order Operation"): start
            // at one pole and one zero, raise both orders by one until a fit is good or both bounds are reached (a
            // bound reached first is held while the other order climbs), keep the closest fit if none is good; after
            // a good fit, reduce. The reduction here lowers the zeros one at a time while the fit stays good (the
            // user's decision D5 (a), framework_plan.md, Section 111.12), where the 35670A lowers the orders and raises
            // them again (its Table 16-1).
            if (s.max_order) {
                int p = std::min(1, p_max), z = std::min(1, z_max);
                Fit best;
                int best_p = 0, best_z = 0;
                bool good = false;
                *why = "bounds";
                for (;;) {
                    if (too_many(p, z)) {
                        *why = "points";
                        break;
                    }
                    const Fit cur = fit_once(d, p, z, ts, false);
                    if (!record(p, z, cur)) return 1;
                    if (cur.ok && (!best.ok || score_or_inf(cur) < score_or_inf(best))) {
                        best = cur;
                        best_p = p;
                        best_z = z;
                    }
                    if (cur.ok && cur.score <= 1.0) {
                        good = true;
                        break;
                    }
                    if (p >= p_max && z >= z_max) break;
                    p = std::min(p + 1, p_max);
                    z = std::min(z + 1, z_max);
                }
                if (!best.ok) {
                    *error = *why == "points" && res.steps.empty() ? "too few points for one pole and one zero"
                                                                   : "no fit could be made";
                    return 2;
                }
                // the fit that ends a climb without a good fit takes the second start (way (b)); one it makes good
                // goes on as a good fit does
                if (!good) {
                    best = second_start(d, best, ts);
                    good = best.ok && best.score <= 1.0;
                }
                *out = best;
                if (good) {
                    int zt = best_z - 1;
                    while (zt >= 0) {
                        const Fit cand = fit_once(d, best_p, zt, ts, false);
                        if (!record(best_p, zt, cand)) return 1;
                        if (!cand.ok || !(cand.score <= 1.0)) break;
                        *out = cand;
                        --zt;
                    }
                    *cancelled = cancel_pairs(d, out);
                    *why = "good";
                }
                return 0;
            }
            *out = fit_once(d, s.poles, s.zeros, ts, true);
            if (!record(s.poles, s.zeros, *out)) return 1;
            if (!out->ok) {
                *error = "no fit could be made";
                return 2;
            }
            *why = "fixed";
            if (s.cancel) *cancelled = cancel_pairs(d, out);
            return 0;
        };
        // Of the whole fits from the delay's starts (Section 118.5, O2): a good fit before one that is not, the fewer
        // free roots first among the good ones, then the lower score; among the others the lower score; without
        // noise the lower weighted residual. The first start wins a tie.
        // (Section 120.2: Max Order's own rule applied across the starts.) std::array compares lexicographically, so
        // the first entry (0 good, 1 not) decides first, then the count of free roots, then the score; the strict <
        // keeps the earlier start on a tie.
        auto rank = [&](const Fit& ft) -> std::array<double, 3> {
            if (!noise) return {1.0, 0.0, objective(d, ft)};
            if (ft.score <= 1.0) return {0.0, static_cast<double>(ft.zeros.size() + ft.poles.size()), ft.score};
            return {1.0, 0.0, score_or_inf(ft)};
        };
        bool have = false;
        std::string error;
        for (double ts : starts) {
            Fit cand;
            std::string why;
            int cancelled = 0;
            const int st = from_start(ts, &cand, &why, &cancelled, &error);
            if (st == 1) return res;
            if (st == 2) continue;
            if (!have || rank(cand) < rank(kept)) {
                kept = cand;
                res.why = why;
                res.cancelled = cancelled;
                have = true;
            }
        }
        if (!have) {
            res.error = error;
            return res;
        }
    }

    // the table: fixed roots and free ones, each ordered by modulus
    std::vector<cplx> q;
    shape(d, kept.zeros, kept.poles, kept.t, &q);
    res.ok = true;
    res.gain = kept.k;
    res.delay = kept.t;
    res.free_poles = static_cast<int>(kept.poles.size());
    res.free_zeros = static_cast<int>(kept.zeros.size());
    for (int side = 0; side < 2; ++side) {
        const std::vector<cplx>& fixed = side == 0 ? d.fz : d.fp;
        const std::vector<cplx> free = canon(side == 0 ? kept.zeros : kept.poles);
        std::vector<std::pair<cplx, bool>> all;
        for (const cplx& r : fixed) all.push_back({r, true});
        for (const cplx& r : free) all.push_back({r, false});
        std::stable_sort(all.begin(), all.end(), [](const std::pair<cplx, bool>& a, const std::pair<cplx, bool>& b) {
            const double ma = std::abs(a.first), mb = std::abs(b.first);
            if (ma != mb) return ma < mb;
            return a.first.real() < b.first.real();
        });
        std::vector<cplx>& roots = side == 0 ? res.zeros : res.poles;
        std::vector<bool>& flags = side == 0 ? res.zero_fixed : res.pole_fixed;
        for (const auto& e : all) {
            roots.push_back(e.first);
            flags.push_back(e.second);
        }
    }
    // The reported levels (pz_fit.h, PzResult): the error-to-signal and noise-to-signal power ratios in dB, unweighted,
    // the two levels whose comparison defines the 35670A's good fit (Agilent 35670A Operator's Guide, p. 16-9, "How Max
    // Order Defines a Good Fit"), and chi2/nu of Eq. 455 with the fit's own n_par.
    double es = 0.0, sig = 0.0, ns = 0.0, chi = 0.0;
    for (size_t j = 0; j < m; ++j) {
        const double e = std::abs(d.h[j] - kept.k * q[j]);
        const double a = std::abs(d.h[j]);
        es += e * e;
        sig += a * a;
        if (noise) {
            ns += d.sigma[j] * d.sigma[j];
            chi += e * e / (d.sigma[j] * d.sigma[j]);
        }
    }
    res.es_db = 10.0 * std::log10(es / sig);
    res.has_noise = noise;
    if (noise) {
        res.ns_db = 10.0 * std::log10(ns / sig);
        res.chi2_nu = 2.0 * chi / (static_cast<double>(2 * m) - kept.n_par);
        res.score = kept.score;
    }
    res.points = static_cast<int>(m);
    res.f_lo = d.f.front();
    res.f_hi = d.f.back();
    return res;
}

namespace {

// ---- the matrix exponential (pz_expm) -------------------------------------------------------------------------------
// The matrices below are n x n and row-major. pz_expm is A. H. Al-Mohy & N. J. Higham's scaling and squaring algorithm,
// "A New Scaling and Squaring Algorithm for the Matrix Exponential", SIAM J. Matrix Anal. Appl. 31(3), 970-989, 2009,
// doi:10.1137/09074721X (MIMS EPrint 2009.9), in the form SciPy's scipy.linalg.expm implements it: Algorithm 6.1
// (p. 988; Algorithm 5.1 of p. 984 without the accuracy test (5.6) and the fall back to Algorithm 3.1), with the exact
// 1-norms of A^4 to A^10 in place of the norm estimates (SciPy's path for n < 400), and Code Fragment 2.1 (p. 975) for
// a triangular matrix. Each step follows SciPy's C code operation for operation (scipy/linalg/src/batched_linalg/
// _matfuncs_expm.c: pick_pade_structure_d, pade_UV_calc_d and matrix_exponential_d, at the commit below; BSD-3-Clause,
// copyright the SciPy developers), except where its BLAS and LAPACK calls are written out here as loops, which round in
// another order; framework_plan.md, Section 167.7, checks the result against SciPy's (gateway/checks/expm_check.cpp).
// Precisely, the code followed is SciPy's main branch at commit fb0a4b1e3d5b649b827c90ada3d4aae25da66ec5 (3 December
// 2026, the last change to that file before the port), https://github.com/scipy/scipy/blob/
// fb0a4b1e3d5b649b827c90ada3d4aae25da66ec5/scipy/linalg/src/batched_linalg/_matfuncs_expm.c: pick_pade_structure_d
// at lines 447 to 678, pade_UV_calc_d at lines 1391 to 1607 and matrix_exponential_d at lines 2442 to 2604. The
// release SciPy 1.18.1 holds the code in scipy/linalg/src/_matfuncs_expm.c and differs in the m = 13 Pade numerator
// and in the triangular superdiagonal (framework_plan.md, Section 167.7).
// Scaling and squaring is Method 3 of C. Moler & C. Van Loan, "Nineteen Dubious Ways to Compute the Exponential of a
// Matrix, Twenty-Five Years Later", SIAM Review 45(1), 3-49, 2003, doi:10.1137/S00361445024180, Section 3. pz_expm
// replaces a Taylor series of degree 14 scaled to ||A||_inf <= 1/4, which took more squarings and erred up to 725 times
// more on pz_time_response's matrices (framework_plan.md, Section 167.6).

// C = A * B, the i, k, j loop order.
std::vector<double> mat_mul_sq(const std::vector<double>& a, const std::vector<double>& b, size_t n) {
    std::vector<double> c(n * n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        for (size_t k = 0; k < n; ++k) {
            const double aik = a[i * n + k];
            if (aik == 0.0) continue;
            for (size_t j = 0; j < n; ++j) c[i * n + j] += aik * b[k * n + j];
        }
    }
    return c;
}

// theta_m for m = 3, 5, 7, 9 and 13: Al-Mohy & Higham, Table 3.1 (p. 978), with Algorithm 5.1's theta_13 = 4.25 (not
// Algorithm 3.1's 5.37), as SciPy's theta[].
constexpr double kExpmTheta[5] = {1.495585217958292e-002, 2.539398330063230e-001, 9.504178996162932e-001,
                                  2.097847961257068e+000, 4.250000000000000e+000};
// u / |c_{2m+1}| for m = 3, 5, 7, 9 and 13, with u = 2^-53 and |c_{2m+1}| = (m!)^2 / ((2m)! (2m + 1)!) the leading
// coefficient of h_{2m+1} (Eq. (3.1)): ell(m) of Eq. (5.8) is 0 exactly when |c_{2m+1}| || |A|^{2m+1} ||_1 /
// (u ||A||_1) <= 1. SciPy's coeff[] digit for digit; scripts_archive/pz_fit/expm_reference.py recomputes them.
constexpr double kExpmEllCoeff[5] = {1.1191048088221578e-11, 1.1167770708198077e-06, 4.9826124310493469e-01,
                                     6.5662862500000000e+05, 1.2573361865339437e+19};

// The 1-norm, the largest column sum, each column summed from the first row down (SciPy's dnorm1).
double expm_norm1(const std::vector<double>& a, size_t n) {
    double norm = 0.0;
    for (size_t j = 0; j < n; ++j) {
        double col = 0.0;
        for (size_t i = 0; i < n; ++i) col += std::fabs(a[i * n + j]);
        if (col > norm) norm = col;
    }
    return norm;
}

// y = |A|^T x, one step of the power iteration whose iterate (|A|^T)^k e has || |A|^k ||_1 as its largest entry
// (Eq. (5.5); SciPy's dgemv("T") on |A|).
void expm_spin(const std::vector<double>& absa, size_t n, const std::vector<double>& x, std::vector<double>* y) {
    for (size_t j = 0; j < n; ++j) {
        double acc = 0.0;
        for (size_t i = 0; i < n; ++i) acc += absa[i * n + j] * x[i];
        (*y)[j] = acc;
    }
}

// The Pade degree m and the squarings s, as pick_pade_structure_d chooses them. pw[0] holds A on entry; on return
// pw[1], pw[2] and pw[3] hold A^2, A^4 and A^6, pw[4] A^8 when m is 7 or 9, and for m = 13 the four are scaled to
// 2^-s A, 2^-2s A^2, 2^-4s A^4 and 2^-6s A^6 (Algorithm 5.1, lines 1 to 31). The tests are SciPy's: eta < theta_m,
// strictly, and ell(m) = 0 for m = 3, 5, 7, 9; for m = 13 the smallest s with 2^-s eta_5 <= theta_13 plus ell(13) of
// the scaled matrix; if a power overflows, s from the 1-norm instead and the powers formed again from the scaled A.
// The numbers of the spins: ell(m) needs || |A|^(2m+1) ||_1, which Al-Mohy and Higham's Eq. (5.5), p. 981,
// ||B||_1 = || |B|^T e ||_inf, gives from the vector (|A|^T)^(2m+1) e without forming the power; 2m + 1 = 7, 11, 15,
// 19 and 27 for m = 3, 5, 7, 9 and 13, reached from the first spin by 6, 4, 4, 4 and 8 more products. When A is
// scaled by 2^-s for m = 13, the vector already spun 19 times is scaled by 2^-19s, as if it had been spun with the
// scaled |A| (SciPy's comment "work_arr has spun 19 times already", line 626). The 26 in ell(13) is 2m of Eq. (5.8),
// p. 981: ell_m = max(ceil(log2(|c_{2m+1}| || |2^-s A|^(2m+1) ||_1 / (u ||2^-s A||_1)) / (2m)), 0), because the ratio
// || |B|^(2m+1) ||_1 / ||B||_1 falls by 2^(2m) each time B is halved, that is for each further squaring (2^(-(2m+1))
// in the numerator over 2^(-1) in the denominator). When the 1-norm itself overflows, SciPy takes
// s_norm = DBL_MAX_EXP + ceil(log2 n) (line 615): each entry of |A| is below 2^DBL_MAX_EXP, so a column sum is below
// n 2^DBL_MAX_EXP, and that many halvings bring it below 1, under theta_13.
void expm_pick(std::array<std::vector<double>, 5>* pw_, size_t n, int* m, int* s) {
    std::array<std::vector<double>, 5>& pw = *pw_;
    const size_t nn = n * n;
    *m = 0;
    *s = 0;
    std::vector<double> absa(nn), v(n, 1.0), w(n);
    for (size_t i = 0; i < nn; ++i) absa[i] = std::fabs(pw[0][i]);
    const auto spin = [&](int times) {
        for (int k = 0; k < times; ++k) {
            expm_spin(absa, n, v, &w);
            v.swap(w);
        }
    };
    const auto largest = [&]() {
        double t = 0.0;
        for (double x : v)
            if (x > t) t = x;
        return t;
    };
    spin(1);
    double norm_a = largest();  // ||A||_1
    pw[1] = mat_mul_sq(pw[0], pw[0], n);
    pw[2] = mat_mul_sq(pw[1], pw[1], n);
    pw[3] = mat_mul_sq(pw[2], pw[1], n);
    const double d4 = std::pow(expm_norm1(pw[2], n), 0.25);
    const double d6 = std::pow(expm_norm1(pw[3], n), 1.0 / 6.0);
    const double eta0 = std::fmax(d4, d6), eta1 = eta0;
    spin(6);  // (|A|^T)^7 e
    if (eta0 < kExpmTheta[0] && largest() / norm_a / kExpmEllCoeff[0] <= 1.0) {
        *m = 3;
        return;
    }
    spin(4);  // (|A|^T)^11 e
    if (eta1 < kExpmTheta[1] && largest() / norm_a / kExpmEllCoeff[1] <= 1.0) {
        *m = 5;
        return;
    }
    pw[4] = mat_mul_sq(pw[2], pw[2], n);
    const double d8 = std::pow(expm_norm1(pw[4], n), 0.125);
    const double eta2 = std::fmax(d6, d8);
    spin(4);  // (|A|^T)^15 e
    if (eta2 < kExpmTheta[2] && largest() / norm_a / kExpmEllCoeff[2] <= 1.0) {
        *m = 7;
        return;
    }
    spin(4);  // (|A|^T)^19 e
    if (eta2 < kExpmTheta[3] && largest() / norm_a / kExpmEllCoeff[3] <= 1.0) {
        *m = 9;
        return;
    }
    const double d10 = std::pow(expm_norm1(mat_mul_sq(pw[3], pw[2], n), n), 0.1);
    const double eta3 = std::fmax(d8, d10);
    const double eta4 = std::fmin(eta2, eta3);
    // norm_a bounds every eta, so s_norm squarings always suffice
    int s_norm = 0;
    if (norm_a <= kExpmTheta[4]) {
        s_norm = 0;
    } else if (norm_a <= DBL_MAX) {
        s_norm = static_cast<int>(std::ceil(std::log2(norm_a / kExpmTheta[4])));
    } else {  // the column sums overflowed, or A has an infinite entry; only the former needs scaling
        bool finite = true;
        for (double x : absa)
            if (!(x <= DBL_MAX)) finite = false;
        if (finite) s_norm = DBL_MAX_EXP + static_cast<int>(std::ceil(std::log2(static_cast<double>(n))));
    }
    bool fallback = !(eta4 <= DBL_MAX);  // a power overflowed, or A is not finite
    *s = (fallback || eta4 <= kExpmTheta[4]) ? 0 : static_cast<int>(std::ceil(std::log2(eta4 / kExpmTheta[4])));
    if (*s != 0) {
        const double two_pow_s = std::ldexp(1.0, -*s);
        for (double& x : absa) x *= two_pow_s;
        const double two_pow_19s = std::ldexp(1.0, -19 * *s);  // v has been spun 19 times
        for (double& x : v) x *= two_pow_19s;
        norm_a *= two_pow_s;
    }
    spin(8);  // (|2^-s A|^T)^27 e
    const double ell = std::ceil(std::log2(largest() / norm_a / kExpmEllCoeff[4]) / 26.0);
    if (fallback || !(ell <= DBL_MAX)) {  // eta4 or ell is infinite or NaN: scale by the 1-norm instead
        fallback = true;
        *s = s_norm > 0 ? s_norm : 0;
    } else if (ell > 0) {
        *s += static_cast<int>(ell);
    }
    *m = 13;
    if (*s != 0) {
        const double s0 = std::ldexp(1.0, -*s), s1 = std::ldexp(1.0, -2 * *s), s2 = std::ldexp(1.0, -4 * *s),
                     s3 = std::ldexp(1.0, -6 * *s);
        for (size_t i = 0; i < nn; ++i) {
            pw[0][i] *= s0;
            pw[1][i] *= s1;
            pw[2][i] *= s2;
            pw[3][i] *= s3;
        }
    }
    if (fallback) {  // the stored powers may have overflowed; form them again from the scaled A
        pw[1] = mat_mul_sq(pw[0], pw[0], n);
        pw[2] = mat_mul_sq(pw[1], pw[1], n);
        pw[3] = mat_mul_sq(pw[2], pw[1], n);
    }
}

// Solves M X = B, B overwritten by X, by Gaussian elimination with partial pivoting: the row of the largest magnitude
// in the column, the first of equals, as LAPACK's dgetrf picks it. False if a pivot is zero or not a number.
bool expm_solve(std::vector<double> mat, std::vector<double>* b, size_t n) {
    std::vector<double>& x = *b;
    for (size_t k = 0; k < n; ++k) {
        size_t p = k;
        double big = std::fabs(mat[k * n + k]);
        for (size_t i = k + 1; i < n; ++i) {
            const double v = std::fabs(mat[i * n + k]);
            if (v > big) {
                big = v;
                p = i;
            }
        }
        if (!(big > 0.0)) return false;
        if (p != k) {
            for (size_t j = 0; j < n; ++j) {
                std::swap(mat[k * n + j], mat[p * n + j]);
                std::swap(x[k * n + j], x[p * n + j]);
            }
        }
        const double piv = mat[k * n + k];
        for (size_t i = k + 1; i < n; ++i) {
            const double l = mat[i * n + k] / piv;
            if (l == 0.0) continue;
            for (size_t j = k + 1; j < n; ++j) mat[i * n + j] -= l * mat[k * n + j];
            for (size_t j = 0; j < n; ++j) x[i * n + j] -= l * x[k * n + j];
        }
    }
    for (size_t k = n; k-- > 0;) {
        const double piv = mat[k * n + k];
        for (size_t j = 0; j < n; ++j) {
            double acc = x[k * n + j];
            for (size_t i = k + 1; i < n; ++i) acc -= mat[k * n + i] * x[i * n + j];
            x[k * n + j] = acc / piv;
        }
    }
    return true;
}

// r_m(A) of degree m from U = u_m(A) and V = v_m(A) of Eqs. (3.4) and (3.5), formed in pade_UV_calc_d's order of
// operations (b_j = (2m - j)! / (j! (m - j)!), b_m = 1, SciPy's b[] digit for digit), then Eq. (3.6) written as
// r_m = (V - U)^-1 (V + U) = I + 2 (V - U)^-1 U. False if V - U is singular.
bool expm_pade(const std::array<std::vector<double>, 5>& pw, size_t n, int m, std::vector<double>* r) {
    const size_t nn = n * n;
    const std::vector<double>& a = pw[0];
    const std::vector<double>& a2 = pw[1];
    const std::vector<double>& a4 = pw[2];
    const std::vector<double>& a6 = pw[3];
    const std::vector<double>& a8 = pw[4];
    std::vector<double> u(nn), v(nn);
    if (m == 3) {
        const double b[3] = {120.0, 60.0, 12.0};
        const std::vector<double> a3 = mat_mul_sq(a2, a, n);
        for (size_t i = 0; i < nn; ++i) {
            u[i] = a3[i] + b[1] * a[i];  // U = A^2 A + b1 A
            v[i] = b[2] * a2[i];         // V = b2 A^2 + b0 I
        }
        for (size_t i = 0; i < n; ++i) v[i * n + i] += b[0];
    } else if (m == 5) {
        const double b[5] = {30240.0, 15120.0, 3360.0, 420.0, 30.0};
        std::vector<double> t(nn);
        for (size_t i = 0; i < nn; ++i) {
            t[i] = a4[i] + b[3] * a2[i];
            v[i] = b[4] * a4[i] + b[2] * a2[i];
        }
        for (size_t i = 0; i < n; ++i) {
            t[i * n + i] += b[1];
            v[i * n + i] += b[0];
        }
        u = mat_mul_sq(t, a, n);  // U = (A^4 + b3 A^2 + b1 I) A
    } else if (m == 7) {
        const double b[7] = {17297280.0, 8648640.0, 1995840.0, 277200.0, 25200.0, 1512.0, 56.0};
        std::vector<double> t(nn);
        for (size_t i = 0; i < nn; ++i) {
            t[i] = a6[i] + b[5] * a4[i] + b[3] * a2[i];
            v[i] = b[6] * a6[i] + b[4] * a4[i] + b[2] * a2[i];
        }
        for (size_t i = 0; i < n; ++i) {
            t[i * n + i] += b[1];
            v[i * n + i] += b[0];
        }
        u = mat_mul_sq(t, a, n);
    } else if (m == 9) {
        const double b[9] = {17643225600.0, 8821612800.0, 2075673600.0, 302702400.0, 30270240.0,
                             2162160.0,     110880.0,     3960.0,       90.0};
        std::vector<double> t(nn);
        for (size_t i = 0; i < nn; ++i) {
            t[i] = a8[i] + b[7] * a6[i] + b[5] * a4[i] + b[3] * a2[i];
            v[i] = b[8] * a8[i] + b[6] * a6[i] + b[4] * a4[i] + b[2] * a2[i];
        }
        for (size_t i = 0; i < n; ++i) {
            t[i * n + i] += b[1];
            v[i * n + i] += b[0];
        }
        u = mat_mul_sq(t, a, n);
    } else if (m == 13) {
        const double b[13] = {64764752532480000.0, 32382376266240000.0, 7771770303897600.0, 1187353796428800.0,
                              129060195264000.0,   10559470521600.0,    670442572800.0,     33522128640.0,
                              1323241920.0,        40840800.0,          960960.0,           16380.0,
                              182.0};
        // U = A [A6 (b13 A6 + b11 A4 + b9 A2) + b7 A6 + b5 A4 + b3 A2 + b1 I],
        // V = A6 (b12 A6 + b10 A4 + b8 A2) + b6 A6 + b4 A4 + b2 A2 + b0 I (Eq. (3.5))
        std::vector<double> nmat(nn), q(nn), work(nn);
        for (size_t i = 0; i < nn; ++i) {
            nmat[i] = b[7] * a6[i] + b[5] * a4[i] + b[3] * a2[i];
            q[i] = b[12] * a6[i] + b[10] * a4[i] + b[8] * a2[i];
            v[i] = b[6] * a6[i] + b[4] * a4[i] + b[2] * a2[i];
            work[i] = a6[i] + b[11] * a4[i] + b[9] * a2[i];
        }
        for (size_t i = 0; i < n; ++i) {
            nmat[i * n + i] += b[1];
            v[i * n + i] += b[0];
        }
        const std::vector<double> qa6 = mat_mul_sq(q, a6, n);
        for (size_t i = 0; i < nn; ++i) v[i] = qa6[i] + v[i];
        std::vector<double> inner = mat_mul_sq(work, a6, n);
        for (size_t i = 0; i < nn; ++i) inner[i] = inner[i] + nmat[i];
        u = mat_mul_sq(inner, a, n);
    } else {
        return false;
    }
    std::vector<double> d(nn);
    for (size_t i = 0; i < nn; ++i) d[i] = v[i] - u[i];
    if (!expm_solve(d, &u, n)) return false;  // u becomes (V - U)^-1 U
    for (size_t i = 0; i < nn; ++i) u[i] *= 2.0;
    for (size_t i = 0; i < n; ++i) u[i * n + i] += 1.0;
    *r = std::move(u);
    return true;
}

// Build ascending real monic polynomial coefficients from a conjugate-closed list of complex roots.
// prod (s - r) is built by multiplying in one factor at a time: (c_0 + c_1 s + ...) (s - r) has the coefficients
// c_{i-1} - r c_i. The arithmetic is complex, and the imaginary parts, which cancel exactly for a conjugate-closed list
// in exact arithmetic, are dropped at the end as rounding.
std::vector<double> real_monic_poly(const std::vector<cplx>& roots) {
    std::vector<cplx> c = {cplx(1.0, 0.0)};
    for (const cplx& r : roots) {
        std::vector<cplx> next(c.size() + 1, cplx(0.0, 0.0));
        for (size_t i = 0; i < c.size(); ++i) {
            next[i] -= c[i] * r;
            next[i + 1] += c[i];
        }
        c = std::move(next);
    }
    std::vector<double> out(c.size(), 0.0);
    for (size_t i = 0; i < c.size(); ++i) out[i] = c[i].real();
    return out;
}

// The step response's rise time and overshoot as K. J. Astrom and R. M. Murray define them (Feedback Systems, 2nd ed.,
// v3.1.5, 2020, Section 6.3, p. 6-21, Figure 6.9): the rise time from the first crossing of 10 % of the final value to
// the first crossing of 90 % after it, each crossing placed by linear interpolation between the two samples around
// it, and the overshoot as the peak's excess over the final value in percent of it. The sign of the final value is
// folded out (sgn), so a negative step is measured as a positive one. Samples before the delay are skipped, with a
// tolerance of 1e-15 s, a design choice that lets a sample at the delay itself, computed as t_start + i dt, count.
// A final value below 1e-12 in magnitude gives no metrics (a percentage of nothing); a design choice.
void pz_step_metrics(const std::vector<double>& t_s, const std::vector<double>& step, double delay_s,
                     double steady_state, double* out_rise_ms, double* out_overshoot_pct) {
    *out_rise_ms = kNaN;
    *out_overshoot_pct = kNaN;
    if (!std::isfinite(steady_state) || std::fabs(steady_state) <= 1e-12 || step.size() < 2) return;
    const double sgn = steady_state > 0.0 ? 1.0 : -1.0;
    const double target = std::fabs(steady_state);
    double peak = 0.0;
    double t10 = kNaN, t90 = kNaN;
    for (size_t i = 0; i < step.size(); ++i) {
        if (t_s[i] < delay_s - 1e-15) continue;
        const double v = sgn * step[i];
        if (v > peak) peak = v;
        if (i > 0) {
            const double v0 = sgn * step[i - 1];
            const double t0 = t_s[i - 1], t1 = t_s[i];
            if (!std::isfinite(t10) && v0 < 0.1 * target && v >= 0.1 * target && v > v0)
                t10 = t0 + (t1 - t0) * (0.1 * target - v0) / (v - v0);
            if (std::isfinite(t10) && !std::isfinite(t90) && v0 < 0.9 * target && v >= 0.9 * target && v > v0)
                t90 = t0 + (t1 - t0) * (0.9 * target - v0) / (v - v0);
        }
    }
    if (std::isfinite(t10) && std::isfinite(t90) && t90 >= t10) *out_rise_ms = (t90 - t10) * 1000.0;
    if (peak > 0.0) *out_overshoot_pct = std::max(0.0, (peak / target - 1.0) * 100.0);
}

}  // namespace

// The matrix exponential of the real n x n matrix a (row-major): pz_fit.h, and the head of the helpers above.
bool pz_expm(const std::vector<double>& a, size_t n, std::vector<double>* out, int* m_out, int* s_out) {
    const size_t nn = n * n;
    if (n == 0 || a.size() != nn || !out) return false;
    int m = 0, s = 0;
    // the bandwidths (SciPy's bandwidth_d): the farthest nonzero diagonal below and above the main one
    size_t lband = 0, uband = 0;
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            if (a[i * n + j] == 0.0) continue;
            if (i > j) lband = std::max(lband, i - j);
            if (j > i) uband = std::max(uband, j - i);
        }
    }
    std::vector<double> x(nn, 0.0);
    if (lband == 0 && uband == 0) {  // diagonal: the exponential of each entry, no Pade approximant
        for (size_t i = 0; i < n; ++i) x[i * n + i] = std::exp(a[i * n + i]);
    } else {
        const bool triangular = lband == 0 || uband == 0, lower = uband == 0;
        std::vector<double> diag(n), sd(n - 1);
        if (triangular) {
            for (size_t i = 0; i < n; ++i) diag[i] = a[i * n + i];
            for (size_t i = 0; i + 1 < n; ++i) sd[i] = lower ? a[(i + 1) * n + i] : a[i * n + i + 1];
        }
        std::array<std::vector<double>, 5> pw;
        pw[0] = a;
        expm_pick(&pw, n, &m, &s);
        if (!expm_pade(pw, n, m, &x)) return false;
        for (int iter = s - 1; iter >= 0; --iter) {
            x = mat_mul_sq(x, x, n);
            if (!triangular) continue;
            // Code Fragment 2.1, lines 4 to 6: after each squaring the diagonal and the first super- or subdiagonal of
            // exp(2^-iter T), the latter by [(e^{d_{i+1}} - e^{d_i}) / (d_{i+1} - d_i)] t_{i,i+1} without cancellation.
            // As in SciPy, line 2 (the same replacement before the first squaring) is left out.
            const double scale = std::ldexp(1.0, -iter);
            for (size_t i = 0; i + 1 < n; ++i) {
                const double d_i = diag[i] * scale, d_ip1 = diag[i + 1] * scale, diff = d_ip1 - d_i;
                const double exp_sinch = (diff == 0.0)
                                             ? std::exp(d_i)
                                             : std::exp(std::fmax(d_i, d_ip1)) * -std::expm1(-std::fabs(diff)) /
                                                   std::fabs(diff);
                x[i * n + i] = std::exp(d_i);
                (lower ? x[(i + 1) * n + i] : x[i * n + i + 1]) = exp_sinch * sd[i] * scale;
            }
            x[(n - 1) * n + (n - 1)] = std::exp(diag[n - 1] * scale);
        }
    }
    *out = std::move(x);
    if (m_out) *m_out = m;
    if (s_out) *s_out = s;
    return true;
}

PzTimeResult pz_time_response(double gain, double delay, const std::vector<std::complex<double>>& zeros,
                              const std::vector<std::complex<double>>& poles, double t_start_s, double t_end_s,
                              int n_points) {
    PzTimeResult out;
    // The limit of 16384 samples is a design choice (the FRA page asks for 1000, framework_plan.md, Section 167.6). A
    // pole counts as on the right when its real part exceeds 1e-9 Hz, a design choice that lets a pole the refinement
    // left at its bound of 0 (pz_fit's stable poles), or within rounding of it, pass as stable.
    if (!std::isfinite(gain) || !std::isfinite(delay) || !std::isfinite(t_start_s) || !std::isfinite(t_end_s) ||
        !(t_end_s > t_start_s) || n_points < 2 || n_points > 16384) {
        out.error = "Invalid time range or model parameters.";
        return out;
    }
    const size_t Z = zeros.size(), P = poles.size();
    if (Z > P) {
        out.error = "The model has more zeros than poles: its step and impulse responses are not proper.";
        return out;
    }
    for (const auto& p : poles) {
        if (!std::isfinite(p.real()) || !std::isfinite(p.imag())) {
            out.error = "The model contains a non-finite pole.";
            return out;
        }
        if (p.real() > 1e-9) {
            out.error = "The model has a right-half-plane pole and is unstable.";
            return out;
        }
    }
    for (const auto& z : zeros) {
        if (!std::isfinite(z.real()) || !std::isfinite(z.imag())) {
            out.error = "The model contains a non-finite zero.";
            return out;
        }
    }

    const size_t n = static_cast<size_t>(n_points);
    out.t_s.resize(n);
    out.impulse.assign(n, 0.0);
    out.step.assign(n, 0.0);
    const double dt = (t_end_s - t_start_s) / static_cast<double>(n - 1);
    for (size_t i = 0; i < n; ++i) out.t_s[i] = t_start_s + dt * static_cast<double>(i);
    out.delay_s = delay;

    if (P == 0) {
        out.ok = true;
        out.has_delta = true;
        out.delta_weight = gain;
        out.note = "Pure gain: impulse is K * delta(t - delay).";
        out.steady_state = gain;
        for (size_t i = 0; i < n; ++i) out.step[i] = out.t_s[i] >= delay ? gain : 0.0;
        return out;
    }

    // Convert roots from Hz (Eq. 449) to rad/s: H(s) = K_rad * prod(s - z_rad) / prod(s - p_rad) * exp(-s * delay).
    // With s = j 2 pi f and r_rad = 2 pi r, each factor j f - r = (s - r_rad) / (2 pi), so Eq. 449 becomes
    // K (2 pi)^(P - Z) prod(s - z_rad) / prod(s - p_rad) e^{-s T}: K_rad = K (2 pi)^(P - Z), and e^{-j 2 pi f T} =
    // e^{-s T}. A pole of modulus below 1e-12 rad/s is treated as a pole at 0 (an integrator), a design choice: the
    // final value H(0) does not exist then, and the step's term for it grows linearly (below).
    const double two_pi = 2.0 * kPi;
    std::vector<cplx> ps(P), zs(Z);
    double max_mod = 0.0;
    bool has_zero_pole = false;
    for (size_t k = 0; k < P; ++k) {
        ps[k] = poles[k] * two_pi;
        max_mod = std::max(max_mod, std::abs(ps[k]));
        if (std::abs(ps[k]) < 1e-12) has_zero_pole = true;
    }
    for (size_t i = 0; i < Z; ++i) zs[i] = zeros[i] * two_pi;
    const double k_rad = gain * std::pow(two_pi, static_cast<double>(P - Z));
    const double d0 = (Z == P) ? gain : 0.0;
    if (Z == P) {
        out.has_delta = true;
        out.delta_weight = gain;
        out.note = "Biproper model (Z = P): impulse excludes feedthrough K * delta(t - delay).";
    }

    // The step's final value, the DC gain H(0) = K_rad prod(-z_rad) / prod(-p_rad) (the final value theorem: s times
    // the step's transform H(s) / s tends to H(0) as s -> 0 for a stable model).
    if (!has_zero_pole) {
        cplx num(k_rad, 0.0), den(1.0, 0.0);
        for (const auto& z : zs) num *= -z;
        for (const auto& p : ps) den *= -p;
        out.steady_state = (num / den).real();
    }

    // Check whether all poles are well separated for direct partial-fraction expansion.
    // The residues below divide by prod (p_k - p_l), which goes to 0 as two poles merge while the residues of opposite
    // signs grow and cancel in the sum, losing digits; poles within 1e-6 of each other, relative to their modulus (or
    // absolute below 1 rad/s), take the state-space path instead. The threshold 1e-6 is a design choice.
    bool distinct = true;
    for (size_t i = 0; i < P && distinct; ++i) {
        for (size_t j = i + 1; j < P; ++j) {
            if (std::abs(ps[i] - ps[j]) <= 1e-6 * std::max({std::abs(ps[i]), std::abs(ps[j]), 1.0})) {
                distinct = false;
                break;
            }
        }
    }

    // Distinct poles: the partial fractions H(s) = d0 + sum_k r_k / (s - p_k) with the residues
    // r_k = K_rad prod_i (p_k - z_i) / prod_{l != k} (p_k - p_l) (framework_plan.md, Section 111.7, Eq. 461, in rad/s;
    // d0 = K when Z = P, else 0). The inverse Laplace transform of r / (s - p) is r e^{p u} for u = t - T >= 0, so the
    // impulse response is sum_k r_k e^{p_k u} (its feedthrough d0 delta(u) is reported apart), and the step response
    // is its integral from 0 to u plus d0: d0 + sum_k (r_k / p_k) (e^{p_k u} - 1), or r_k u for a pole at 0. The
    // conjugate terms are each other's conjugates, so the sum is real; its imaginary part is rounding.
    if (distinct) {
        std::vector<cplx> res(P);
        for (size_t k = 0; k < P; ++k) {
            cplx num(k_rad, 0.0), den(1.0, 0.0);
            for (const auto& z : zs) num *= (ps[k] - z);
            for (size_t l = 0; l < P; ++l)
                if (l != k) den *= (ps[k] - ps[l]);
            res[k] = num / den;
        }
        for (size_t i = 0; i < n; ++i) {
            if (out.t_s[i] < delay) continue;
            const double u = out.t_s[i] - delay;
            cplx h_val(0.0, 0.0);
            cplx s_val(d0, 0.0);
            for (size_t k = 0; k < P; ++k) {
                const cplx e = std::exp(ps[k] * u);
                h_val += res[k] * e;
                if (std::abs(ps[k]) < 1e-12) s_val += res[k] * u;
                else s_val += (res[k] / ps[k]) * (e - 1.0);
            }
            out.impulse[i] = h_val.real();
            out.step[i] = s_val.real();
        }
    } else {
        // Repeated or nearly-repeated poles (where direct partial-fraction residues blow up): exact continuous-time
        // propagation via a frequency-normalised controllable-canonical state-space model and an augmented
        // matrix exponential. The augmented exponential exp([[A, B], [0, 0]] dt) = [[e^{A dt}, int_0^dt e^{A v} B dv],
        // [0, I]] is the identity SciPy's zero-order-hold discretisation uses: scipy.signal.cont2discrete, method
        // "zoh", scipy/signal/_lti_conversion.py at the tag v1.18.1, lines 528 to 546 (em = [[a, b], [0, 0]],
        // ms = expm(dt * em), ad and bd its upper blocks; BSD-3-Clause licence). Derivation: with
        // M = [[A, B], [0, 0]], the state y = [x; w] of y' = M y keeps w constant and has x' = A x + B w, so
        // x(u) = e^{A u} x(0) + int_0^u e^{A v} dv B w; reading off the columns of exp(M u) gives the identity.
        // The steps:
        //   1. Scale frequency by w_scale = max|p_k| so the companion denominator den_c(s') stays O(1) without overflow.
        //   2. Realise H(s') - d0 = C (s' I - A)^{-1} B with A the P x P companion matrix of den_c and B = e_P:
        //      impulse response h(t) = w_scale * C * exp(A * w_scale * t) * B.
        //   3. Augment to the (P+1) x (P+1) block matrix A_aug = [[A, B], [0, 0]], whose exponential satisfies
        //        exp(A_aug * u) * [0..0, 1]^T = [int_0^u exp(A * v) B dv; 1]
        //      and exp(A_aug * u) * [B; 0] = [exp(A * u) B; 0]. Marching a single transition matrix Phi(dt) thus
        //      advances both the exact impulse state x_imp and exact step-integral state z_step simultaneously. The
        //      same marching by one exp(hA) is how EigTool draws ||exp(tA)|| (Moler & Van Loan 2003, Section 12): its
        //      errors are the approximant's truncation and the rounding of the repeated products.
        // Details of steps 1 and 2. With s = w_scale s', H(s) = k_rad prod(s - z) / prod(s - p) = k_s prod(s' - z') /
        // prod(s' - p') with z' = z / w_scale, p' = p / w_scale and k_s = k_rad w_scale^(Z - P); a transfer function
        // G(s / w) has the impulse response w g(w t), hence the factor w_scale on the impulse and the time u w_scale
        // in the exponentials. The scaled poles have modulus at most 1, so the coefficients of den_c are at most
        // binomial coefficients, C(P, P/2) <= 184756 for P = 20. w_scale = 1 when every pole is at 0 (max_mod below
        // 1e-12, the same design-choice threshold as has_zero_pole). The realisation: A has ones on its superdiagonal
        // and the last row -den_c[0..P-1], B = e_P. Solving (s' I - A) x = B row by row gives x_{i+1} = s' x_i and
        // x_0 D(s') = 1, so x = [1, s', ..., s'^(P-1)]^T / D(s') and C x = sum_j c_j s'^j / D(s'). With
        // c_j = k_s num_c[j] - d0 den_c[j] that is (k_s N(s') - d0 D(s')) / D(s') = H(s') - d0, a strictly proper
        // remainder, since the s'^P terms cancel when Z = P (d0 = k_s = K then) and are absent when Z < P (d0 = 0).
        const double w_scale = max_mod > 1e-12 ? max_mod : 1.0;
        std::vector<cplx> ps_s(P), zs_s(Z);
        for (size_t k = 0; k < P; ++k) ps_s[k] = ps[k] / w_scale;
        for (size_t i = 0; i < Z; ++i) zs_s[i] = zs[i] / w_scale;
        const double k_s = k_rad * std::pow(w_scale, static_cast<double>(Z) - static_cast<double>(P));
        const std::vector<double> den_c = real_monic_poly(ps_s);  // degree P, den_c[P] == 1
        const std::vector<double> num_c = real_monic_poly(zs_s);  // degree Z
        std::vector<double> c_vec(P, 0.0);
        for (size_t j = 0; j < P; ++j) {
            const double nj = j < num_c.size() ? k_s * num_c[j] : 0.0;
            c_vec[j] = nj - d0 * den_c[j];
        }
        const size_t dim = P + 1;
        std::vector<double> a_aug(dim * dim, 0.0);
        for (size_t i = 0; i + 1 < P; ++i) a_aug[i * dim + (i + 1)] = 1.0;
        for (size_t j = 0; j < P; ++j) a_aug[(P - 1) * dim + j] = -den_c[j];
        a_aug[(P - 1) * dim + P] = 1.0;  // B column for step input

        std::vector<double> a_dt = a_aug;
        for (double& v : a_dt) v *= (w_scale * dt);
        std::vector<double> phi_dt;
        if (!pz_expm(a_dt, dim, &phi_dt, nullptr, nullptr)) {
            out.error = "The matrix exponential of the model's state-space form failed: its Pade denominator "
                        "is singular.";
            return out;
        }

        // Find first sample at or after delay.
        size_t i0 = 0;
        while (i0 < n && out.t_s[i0] < delay) ++i0;
        if (i0 < n) {
            const double u0 = (out.t_s[i0] - delay) * w_scale;
            std::vector<double> a_u0 = a_aug;
            for (double& v : a_u0) v *= u0;
            std::vector<double> phi0(dim * dim, 0.0);
            for (size_t k = 0; k < dim; ++k) phi0[k * dim + k] = 1.0;
            if (u0 > 0.0 && !pz_expm(a_u0, dim, &phi0, nullptr, nullptr)) {
                out.error = "The matrix exponential of the model's state-space form failed: its Pade "
                            "denominator is singular.";
                return out;
            }
            // State for impulse: starts at x_imp(0) = B (last element of x = 1, augmented slot = 0).
            // State for step: starts at z_step(0) = [0..0, 1].
            std::vector<double> x_imp(dim, 0.0), z_step(dim, 0.0);
            for (size_t r = 0; r < dim; ++r) {
                x_imp[r] = phi0[r * dim + (P - 1)];
                z_step[r] = phi0[r * dim + P];
            }
            for (size_t i = i0; i < n; ++i) {
                double hv = 0.0, sv = d0;
                for (size_t j = 0; j < P; ++j) {
                    hv += c_vec[j] * x_imp[j];
                    sv += c_vec[j] * z_step[j];
                }
                out.impulse[i] = w_scale * hv;
                out.step[i] = sv;
                if (i + 1 < n) {
                    std::vector<double> nx(dim, 0.0), nz(dim, 0.0);
                    for (size_t r = 0; r < dim; ++r) {
                        double sx = 0.0, sz = 0.0;
                        for (size_t col = 0; col < dim; ++col) {
                            const double m = phi_dt[r * dim + col];
                            sx += m * x_imp[col];
                            sz += m * z_step[col];
                        }
                        nx[r] = sx;
                        nz[r] = sz;
                    }
                    x_imp = std::move(nx);
                    z_step = std::move(nz);
                }
            }
        }
    }

    pz_step_metrics(out.t_s, out.step, delay, out.steady_state, &out.step_rise_ms, &out.step_overshoot_pct);
    out.ok = true;
    return out;
}
