// The replacements of SciPy's filter design and of the NumPy helpers the gateway uses (filter_design.h). Each function
// follows the SciPy 1.18 or NumPy 2 code of the same name; the comments name the steps where the order of operations
// decides which pole goes into which section.
//
// The versions read for the line numbers below are SciPy v1.18.1 and NumPy v2.4.6 (both BSD-3-Clause licence); the
// file paths are given in full at first use and shortened afterwards (_filter_design.py stands for
// scipy/signal/_filter_design.py at v1.18.1). The design path these functions rebuild is plan Section 27.3
// (notes/framework/framework_plan.md, Eqs. 57 to 60) and Section 36.2, Table 72.
#include "filter_design.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

static const double kPi = 3.14159265358979323846;
// The machine epsilon of IEEE 754 binary64, 2^-52 = 2.220446049250313e-16 (the shortest decimal that reads back as
// 2^-52); NumPy's np.finfo(float).eps, which _cplxreal uses for its tolerance (_filter_design.py, line 1043).
static const double kEps = 2.220446049250313e-16;

// ---- complex arithmetic -------------------------------------------------------------------------------------------------

// The complex product written out, (ar br - ai bi) + i (ar bi + ai br), as NumPy's scalar loop forms it
// (numpy/_core/src/umath/loops_arithm_fp.dispatch.c.src, lines 513-520, v2.4.6), rather than std::complex's operator*,
// whose formula and handling of infinities the C++ standard leaves to the library, so that the order of the four
// products and two sums is fixed here. NumPy's vectorised path for arrays (simd_cmul_f64, same file, lines 277-284)
// uses a fused multiply-add-subtract where the processor has one, so an array product in NumPy can differ from this in
// the last bit.
static cplx cmul(cplx a, cplx b) {
    return cplx(a.real() * b.real() - a.imag() * b.imag(), a.real() * b.imag() + a.imag() * b.real());
}

// x / +0.0 as IEEE 754 defines it, without a division the compiler can see is one by zero (MSVC's C4723): an infinity
// of x's sign, and NaN for a zero or NaN x.
static double over_zero(double x) {
    if (x == 0.0 || std::isnan(x)) return std::numeric_limits<double>::quiet_NaN();
    return std::copysign(std::numeric_limits<double>::infinity(), x);
}

cplx cdiv(cplx a, cplx b) {
    // NumPy's complex division (Smith's method): no overflow for large divisors, and a real divisor b gives a * (1 / b).
    // Derivation, for |br| >= |bi|: multiply numerator and denominator by (1 - i rat)/br with rat = bi / br, so that
    // (ar + i ai)/(br + i bi) = ((ar + ai rat) + i (ai - ar rat)) / (br + bi rat); the denominator is real and of the
    // size of br, so |b|^2 = br^2 + bi^2, which can overflow or underflow, is never formed. The other branch swaps the
    // roles of br and bi. Line for line this is NumPy's CDOUBLE_divide (numpy/_core/src/umath/loops.c.src, lines
    // 2096-2126, v2.4.6), including its scl = 1 / den followed by two products (Baudin and Smith's Fig. 3, cited in
    // filter_design.h, divides by den instead) and its zero divisor, ar / 0 and ai / 0 componentwise. For a real b
    // (bi = 0) rat = 0 and scl = 1 / br, so the result is (ar (1/br), ai (1/br)), which can differ from ar / br in the
    // last bit; Python's own complex division (CPython v3.13.0, Objects/complexobject.c, _Py_c_quot, lines 105-108)
    // divides by den and so gives ar / br.
    const double ar = a.real(), ai = a.imag(), br = b.real(), bi = b.imag();
    const double abr = std::fabs(br), abi = std::fabs(bi);
    if (abr >= abi) {
        if (abr == 0.0 && abi == 0.0) return cplx(over_zero(ar), over_zero(ai));  // ar / abr, ai / abi with both +0
        const double rat = bi / br;
        const double scl = 1.0 / (br + bi * rat);
        return cplx((ar + ai * rat) * scl, (ai - ar * rat) * scl);
    }
    const double rat = br / bi;
    const double scl = 1.0 / (bi + br * rat);
    return cplx((ar * rat + ai) * scl, (ai * rat - ar) * scl);
}

static double cabs(cplx a) { return std::hypot(a.real(), a.imag()); }
static bool is_real(cplx a) { return a.imag() == 0.0; }

static cplx cprod(const std::vector<cplx>& v, cplx offset, bool negate) {
    // prod(offset - v) or prod(-v) (negate with offset 0), in order, as NumPy's multiply.reduce
    // (np.prod multiplies from the first element on; starting here from 1 + 0i changes nothing, since (1 + 0i) x is x
    // exactly for finite x). The empty product is 1, as np.prod of an empty array is.
    cplx out(1.0, 0.0);
    for (const cplx& x : v) out = cmul(out, negate ? -x : offset - x);
    return out;
}

// ---- analog prototypes ------------------------------------------------------------------------------------------------

Zpk buttap(int n) {
    // p = -exp(1j * pi * m / (2 N)) for m = -N+1, -N+3, ..., N-1; the middle one is exactly -1.
    // SciPy's buttap (_filter_design.py, lines 4682-4685). Derivation: the Butterworth magnitude
    // |H(i w)|^2 = 1 / (1 + w^(2N)) gives H(s) H(-s) = 1 / (1 + (-s^2)^N), whose poles satisfy (-s^2)^N = -1, that is
    // s = exp(i pi (2k + N - 1) / (2N)), k = 1 .. 2N; the N in the left half-plane are -exp(i pi m / (2N)) with m
    // odd or even as N - 1 is, from -(N-1) to N-1 in steps of 2 (plan Eq. 57 with k = (m + N + 1)/2). They lie on the
    // unit circle, so the cutoff is 1 rad/s, and H(0) = 1 / prod(-p) = 1, since each -p = exp(i pi m / (2N)) has
    // modulus 1 and the angles m cancel in pairs; hence k = 1. For odd N the middle m is 0 and the pole is
    // -exp(0) = -1 with an imaginary part of exactly 0,
    // which _cplxreal needs to count it as real. Here -exp(i th) is formed as (-cos th, -sin th), the value NumPy's
    // complex exponential of a purely imaginary argument gives (exp(0) = 1 exactly). The angle itself can differ from
    // SciPy's in the last bit: SciPy divides the complex array 1j * pi * m by the integer 2N, which NumPy treats as the
    // complex 2N + 0i and so multiplies by 1/(2N) (see cdiv above), where this line divides by 2N. Among orders 1 to 8
    // the two angles differ only for N = 6, m = +-5, by one unit in the last place (checked with NumPy 2.3.5).
    Zpk out;
    out.k = 1.0;
    for (int m = -n + 1; m < n; m += 2) {
        const double th = kPi * m / (2.0 * n);
        out.p.push_back(cplx(-std::cos(th), -std::sin(th)));
    }
    return out;
}

// c[0] + c[1] x + ... + c[n-1] x^(n-1) by Horner's rule, lowest coefficient first, in the order of
// numpy.polynomial.polynomial.polyval (numpy/polynomial/polynomial.py, lines 755-758, v2.4.6: c0 = c[-1], then
// c0 = c[-i] + c0 * x), which SciPy's _campos_zeros calls as npp_polyval (_filter_design.py, line 11). NumPy turns
// integer coefficients into floats first (polynomial.py, lines 747-749), as the double arrays here are.
static double npp_polyval_real(double x, const double* c, int n) {
    double c0 = c[n - 1];
    for (int i = 2; i <= n; ++i) c0 = c[n - i] + c0 * x;
    return c0;
}

// Approximate zeros of the ordinary Bessel polynomial y_n(x), the starting points (whose index order the polished poles
// keep) for the Aberth-Ehrlich and Newton refinement; for a fixed index k they converge to the k-th zero as O(1/n^2)
// (the arXiv abstract).
// Source: R. G. Campos & M. L. Calderon, "Approximate closed-form formulas for the zeros of the Bessel Polynomials",
// arXiv:1105.0957 (2011), https://arxiv.org/abs/1105.0957 ; open-source implementation ported verbatim from SciPy
// `scipy.signal._filter_design._campos_zeros` (https://github.com/scipy/scipy/blob/main/scipy/signal/_filter_design.py):
// the integer polynomials in order n define rational coefficients a1, a2 (quadratic in root index k for Re) and
// b0..b3 (cubic in k for Im) fitting the locus of the n roots of y_n(x).
// At tag v1.18.1 the function is _filter_design.py, lines 5130-5152 (BSD-3-Clause licence); every integer list below
// is that code's, coefficient for coefficient, lowest power first as npp_polyval takes them: s = n^5 - 3 n^4 + 2 n^2,
// r = n^3 + 2 n^2, a1 = -6 (n + 1) / r, a2 = 6 / r, b3 = (16 - 8 n) / s, b2 = (12 n^2 - 12 n - 24) / s,
// b1 = (-2 n^3 - 12 n^2 + 24 n + 8) / s, b0 = (-n^4 + 5 n^3 - 6 n) / s, and the k-th start is
// a1 k + a2 k^2 + i (b0 + b1 k + b2 k^2 + b3 k^3). SciPy cites the same arXiv paper for them (besselap's docstring,
// reference [2], lines 5322-5323).
static std::vector<cplx> campos_zeros(int n) {
    std::vector<cplx> out;
    if (n == 1) {
        out.push_back(cplx(-1.0, 0.0));
        return out;
    }
    const double x = n;
    const double cs[] = {0, 0, 2, 0, -3, 1}, c3[] = {16, -8}, c2[] = {-24, -12, 12}, c1[] = {8, 24, -12, -2},
                 c0[] = {0, -6, 0, 5, -1}, cr[] = {0, 0, 2, 1}, ca1[] = {-6, -6};
    const double s = npp_polyval_real(x, cs, 6);
    const double b3 = npp_polyval_real(x, c3, 2) / s, b2 = npp_polyval_real(x, c2, 3) / s;
    const double b1 = npp_polyval_real(x, c1, 4) / s, b0 = npp_polyval_real(x, c0, 5) / s;
    const double r = npp_polyval_real(x, cr, 4);
    const double a1 = npp_polyval_real(x, ca1, 2) / r, a2 = 6.0 / r;
    for (int k = 1; k <= n; ++k) {
        const double ca[] = {0.0, a1, a2}, cb[] = {b0, b1, b2, b3};
        out.push_back(cplx(npp_polyval_real(k, ca, 3), npp_polyval_real(k, cb, 4)));
    }
    return out;
}

// The coefficients of the ordinary Bessel polynomial y_n(x) = sum_j (n + j)! / ((n - j)! j! 2^j) x^j (integers below
// 2^53 for n <= 8, so exact). SciPy finds the zeros on exp(1/x) K_{n+1/2}(1/x), which has the same zeros; the
// polynomial needs no special functions.
// (SciPy's _bessel_zeros, _filter_design.py, lines 5205-5214, states the equivalence and evaluates special.kve; its
// _bessel_poly, lines 5083-5127, builds the same integers in reverse order, OEIS A001498 by its docstring.) Why every
// step is exact: the largest intermediate product is (n + j)! / (n - j)! at j = n, that is (2n)!, which stays below
// 2^53 = 9.007e15 up to n = 9 (18! = 6.402e15; 20! = 2.43e18 for n = 10), every partial quotient
// (n + j)! / ((n - j)! m!) for m <= j is a whole number (a product of 2j consecutive integers is divisible by (2j)!,
// hence by m!), and the final division by 2^j only shifts the exponent. The callers hold c in an array of
// kBesselMaxOrder + 1 entries, and bessel_zeros, through which every call comes, refuses an order above
// kBesselMaxOrder, so nothing is written past the array's end. 16 is the array's size less one, a design choice well
// above the orders asked for (at most 8, the input filter's kFilterMaxOrder and the generator filters' kIfMaxOrder);
// from order 10 on the coefficients are no longer exact, as said above.
static const int kBesselMaxOrder = 16;

static void bessel_coeffs(int n, double* c) {
    for (int j = 0; j <= n; ++j) {
        double v = 1.0;
        for (int m = n - j + 1; m <= n + j; ++m) v *= m;  // (n + j)! / (n - j)!
        for (int m = 2; m <= j; ++m) v /= m;              // / j! (each quotient is a whole number)
        c[j] = v / std::ldexp(1.0, j);                    // / 2^j (exact: the result is a whole number)
    }
}

// y_n and its derivative at a complex x, in double precision (for the Aberth iterations).
// Horner's rule for the value and its derivative together: with p_j = c_n x^(n-j) + ... + c_j the partial value,
// p_{j-1} = p_j x + c_{j-1} and its derivative d_{j-1} = d_j x + p_j, which is the derivative of the first recurrence
// by the product rule (the standard scheme for Newton's method on a polynomial).
static void bessel_y(int n, cplx x, cplx* f, cplx* fp) {
    double c[kBesselMaxOrder + 1] = {};
    bessel_coeffs(n, c);
    cplx p(c[n], 0.0), d(0.0, 0.0);
    for (int j = n - 1; j >= 0; --j) {
        d = cmul(d, x) + p;
        p = cmul(p, x) + cplx(c[j], 0.0);
    }
    *f = p;
    *fp = d;
}

// Double-double arithmetic (a value held as an unevaluated non-overlapping sum hi + lo, ~106 bits of significand) for
// the Newton polish of Bessel polynomial zeros: y_n evaluated this way is accurate to about eps^2 of its terms, so that
// the zeros come out as accurate as SciPy's (correct to about 2e-16 relative); in plain double precision the
// polynomial's rounding would leave them about 1e-13 off.
// Algorithms and open-source implementation (the QD library of Y. Hida, X. S. Li & D. H. Bailey, whose GitHub page
// D. H. Bailey's software page links: https://github.com/BL-highprecision/QD):
// - dd_two_sum: Knuth's error-free TwoSum (D. E. Knuth, The Art of Computer Programming, Vol. 2, §4.2.2, Theorem B;
//   Algorithm 3.1 of T. Ogita, S. M. Rump & S. Oishi, "Accurate Sum and Dot Product", SIAM J. Sci. Comput. 26(6),
//   1955-1988, 2005, https://doi.org/10.1137/030601818), line for line QD's `two_sum` in include/qd/inline.h.
// - dd_mul: the error-free product with a fused multiply-add, std::fma(a.hi, b, -a.hi*b) being the exact rounding
//   error of a.hi * b (TwoProductFMA, Algorithm 3.5 of Ogita, Rump & Oishi 2005; QD's `two_prod` in inline.h when
//   QD_FMS is defined), then QD's dd_real * double of include/qd/dd_inline.h. T. J. Dekker, "A Floating-Point Technique
//   for Extending the Available Precision", Numer. Math. 18(3), 224-242, 1971, https://doi.org/10.1007/BF01397083,
//   obtains the same error without an FMA by splitting each factor (QD's `two_prod` otherwise).
// - dd_add: QD's dd_real::sloppy_add of dd_inline.h (two_sum of the high parts, the low parts added, then
//   quick_two_sum), except that QD adds the two low parts first and here the sum's error takes a.lo first.
struct DD {
    double hi, lo;
};

static DD dd_two_sum(double a, double b) {
    const double s = a + b, bb = s - a;
    return {s, (a - (s - bb)) + (b - bb)};
}

static DD dd_add(DD a, DD b) {
    DD s = dd_two_sum(a.hi, b.hi);
    const double e = s.lo + a.lo + b.lo;
    const double hi = s.hi + e;
    return {hi, e - (hi - s.hi)};
}

static DD dd_mul(DD a, double b) {
    const double p = a.hi * b;
    const double e = std::fma(a.hi, b, -p) + a.lo * b;
    const double hi = p + e;
    return {hi, e - (hi - p)};
}

static cplx bessel_y_dd(int n, cplx x) {
    double c[kBesselMaxOrder + 1] = {};
    bessel_coeffs(n, c);
    DD pr = {c[n], 0.0}, pi = {0.0, 0.0};
    const double xr = x.real(), xi = x.imag();
    for (int j = n - 1; j >= 0; --j) {
        const DD nr = dd_add(dd_add(dd_mul(pr, xr), dd_mul(pi, -xi)), DD{c[j], 0.0});
        const DD ni = dd_add(dd_mul(pr, xi), dd_mul(pi, xr));
        pr = nr;
        pi = ni;
    }
    return cplx(pr.hi + pr.lo, pi.hi + pi.lo);
}

static bool bessel_zeros(int n, std::vector<cplx>* out) {
    // an order the coefficient arrays of bessel_y and bessel_y_dd cannot hold, or none at all, is refused (the check
    // that keeps them within their kBesselMaxOrder + 1 entries; see bessel_coeffs)
    if (n < 1 || n > kBesselMaxOrder) return false;
    std::vector<cplx> x = campos_zeros(n);
    const size_t N = x.size();
    // Aberth-Ehrlich simultaneous root-finding iteration (O. Aberth, "Iteration Methods for Finding all Zeros of a
    // Polynomial Simultaneously", Math. Comp. 27(122), 339-344, 1973,
    // https://doi.org/10.1090/S0025-5718-1973-0329236-7; L. W. Ehrlich, "A Modified Newton Method for Polynomials",
    // Commun. ACM 10(2), 107-108, 1967,
    // https://doi.org/10.1145/363067.363115),
    // ported from SciPy `scipy.signal._filter_design._aberth`
    // (https://github.com/scipy/scipy/blob/main/scipy/signal/_filter_design.py): Newton steps alpha_k = -y/y' corrected
    // by the repulsion beta_k = sum_{j != k} 1 / (x_k - x_j) of the other estimates, x_k += alpha_k / (1 + alpha_k
    // beta_k), cubically convergent for simple zeros, until every Newton step |alpha_k| <= 1e-15 or 50 iterations.
    // Two differences from SciPy: SciPy iterates on exp(1/x) K_{n+1/2}(1/x), which has the same zeros, and raises an
    // error after 50 iterations; here y_n itself is used, and the double-double Newton polish below settles the last
    // steps that the polynomial's rounding keeps just above 1e-15.
    // At tag v1.18.1 SciPy's _aberth is _filter_design.py, lines 5155-5191, with its defaults tol = 1e-15 and
    // maxiter = 50 (line 5155), which the 1e-15 and the 50 below copy; like it, this loop computes every alpha_k and
    // beta_k from the estimates of the previous sweep and then moves all of them (a Jacobi-style sweep, line 5179),
    // and beta_k sums j > k first and then j < k, in SciPy's order (lines 5176-5177). Where SciPy raises for a
    // non-finite estimate (lines 5181-5182) this returns false. Derivation of the step: it is Newton's step on
    // g(x) = y(x) / prod_{j != k} (x - x_j), which has the zero sought but not the other estimates. The logarithmic
    // derivative is g'/g = y'/y - sum_{j != k} 1/(x - x_j) = 1/N_k - beta_k with N_k = y(x_k)/y'(x_k), so the step is
    // -1/(g'/g) = -N_k / (1 - N_k beta_k), which with alpha_k = -N_k is the alpha_k / (1 + alpha_k beta_k) added here.
    std::vector<cplx> alpha(N), beta(N);
    for (int it = 0; it < 50; ++it) {
        bool small = true;
        for (size_t k = 0; k < N; ++k) {
            cplx f, fp;
            bessel_y(n, x[k], &f, &fp);
            alpha[k] = -cdiv(f, fp);
            if (cabs(alpha[k]) > 1e-15) small = false;
        }
        for (size_t k = 0; k < N; ++k) {
            cplx b(0.0, 0.0);
            for (size_t j = k + 1; j < N; ++j) b += cdiv(cplx(1.0, 0.0), x[k] - x[j]);
            for (size_t j = 0; j < k; ++j) b += cdiv(cplx(1.0, 0.0), x[k] - x[j]);
            beta[k] = b;
        }
        for (size_t k = 0; k < N; ++k) x[k] += cdiv(alpha[k], cplx(1.0, 0.0) + cmul(alpha[k], beta[k]));
        for (size_t k = 0; k < N; ++k)
            if (!std::isfinite(x[k].real()) || !std::isfinite(x[k].imag())) return false;
        if (small) break;
    }
    // Newton's method on each zero (as SciPy polishes with scipy.optimize.newton), with y_n in double-double so
    // that the steps end at the zero's double value.
    // SciPy: _filter_design.py, lines 5219-5221, newton(f, x[i], fp, tol=1e-15), which stops when |p - p0| <= 1e-15
    // (scipy/optimize/_zeros_py.py, line 355, np.isclose with rtol = 0) or raises after its default 50 iterations
    // (line 122). Here only the value is taken in double-double; the derivative in double is enough, since an error
    // of relative size e in y' changes the step by the factor 1 + e and so only the speed of the last iterations, not
    // the zero they converge to. The stop |p - p0| <= 1e-17 |p0| asks for a step below a tenth of the double spacing
    // near p0 (about 1.1e-16 |p0| to 2.2e-16 |p0|), so in practice the loop runs until the step no longer changes the
    // value; 1e-17 and the cap of 30 iterations are a design choice (Newton converges quadratically from the Aberth
    // estimates, so a few iterations suffice and the cap is only a guard).
    for (size_t k = 0; k < N; ++k) {
        cplx p0 = x[k];
        for (int it = 0; it < 30; ++it) {
            cplx f0, fp;
            bessel_y(n, p0, &f0, &fp);
            const cplx f = bessel_y_dd(n, p0);
            if (f == cplx(0.0, 0.0) || fp == cplx(0.0, 0.0)) break;
            const cplx p = p0 - cdiv(f, fp);
            const bool done = cabs(p - p0) <= 1e-17 * cabs(p0);
            p0 = p;
            if (done) break;
        }
        x[k] = p0;
    }
    // Average the complex conjugates to make them exactly symmetrical (np.mean((x, x[::-1].conj()), 0)).
    // (_filter_design.py, line 5224.) The Campos-Calderon starts come in mirror order, the k-th and the (N+1-k)-th
    // being conjugates of each other, so x[N-1-k] is x[k]'s partner; the mean of a pair and its partner's conjugate
    // makes every pair exactly conjugate and the middle zero of an odd order exactly real (its imaginary part becomes
    // (y - y)/2 = 0), which _cplxreal and zpk2sos need. np.mean divides the sum by 2, which is exact, as /2.0 is here.
    // SciPy then checks that the zeros sum to -1 within 1e-15 (lines 5226-5228; -1 is -c_{n-1}/c_n of y_n), and
    // raises otherwise; that check is not repeated here.
    std::vector<cplx> y(N);
    for (size_t k = 0; k < N; ++k) {
        const cplx a = x[k], b = std::conj(x[N - 1 - k]);
        y[k] = cplx((a.real() + b.real()) / 2.0, (a.imag() + b.imag()) / 2.0);
    }
    *out = y;
    return true;
}

// The same zeros for genfilter_design.cpp's besselap (filter_design.h), so that both prototypes use the zeros polished
// in double-double rather than a second, less accurate polish.
bool bessel_polynomial_zeros(int n, std::vector<cplx>* out) { return bessel_zeros(n, out); }

bool besselap_mag(int n, Zpk* out) {
    out->z.clear();
    out->p.clear();
    out->k = 1.0;
    if (n < 0) return false;
    if (n == 0) return true;
    std::vector<cplx> x;
    if (!bessel_zeros(n, &x)) return false;
    std::vector<cplx> p(x.size());
    // SciPy's besselap with norm="mag" (_filter_design.py, lines 5349-5362). The poles are the roots of the reverse
    // Bessel polynomial theta_n(s) = s^n y_n(1/s): theta_n(s) = 0 exactly when y_n(1/s) = 0, so each pole is 1/x for a
    // zero x of y_n (line 5350).
    for (size_t i = 0; i < x.size(); ++i) p[i] = cdiv(cplx(1.0, 0.0), x[i]);  // the reverse Bessel polynomial's roots
    // a_last = (2N)! / N! / 2^N, the delay-normalised gain
    // (line 5352: _falling_factorial(2N, N) // 2**N.) theta_n is monic with constant term (2N)! / (N! 2^N), so
    // H(s) = a_last / prod(s - p) has H(0) = a_last / theta_n(0) = 1 and a group delay of 1 s at dc, SciPy's
    // norm="delay" (lines 5355-5357). The product (N+1) (N+2) ... (2N) = (2N)!/N! stays below 2^53 up to N = 12
    // (24!/12! = 1.3e15; 26!/13! = 6.5e16 exceeds it), so for the orders used every partial product is an exactly
    // represented integer, as in SciPy's integer arithmetic, and the division by 2^N is exact.
    double a_last = 1.0;
    for (int m = n + 1; m <= 2 * n; ++m) a_last *= m;
    a_last /= std::ldexp(1.0, n);
    // _norm_factor: the frequency where |k / prod(jw - p)| = 1 / sqrt(2), by the secant method of
    // scipy.optimize.newton (x0 = 1.5, tol 1.48e-8, at most 50 iterations).
    // (_norm_factor, _filter_design.py, lines 5233-5258; 1.5 is its start, line 5258, and tol = 1.48e-8 and maxiter =
    // 50 are newton's defaults, _zeros_py.py, line 122.) Dividing the poles by w and the gain by w^N then puts the
    // -3 dB point at 1 rad/s: the scaled H'(s) = H(w s) has |H'(i)| = |H(i w)| = 1/sqrt(2) (lines 5358-5362).
    const double target = 1.0 / std::sqrt(2.0);
    auto cutoff = [&](double w) {
        cplx d(1.0, 0.0);
        for (const cplx& pi : p) d = cmul(d, cplx(0.0, w) - pi);
        return cabs(cdiv(cplx(a_last, 0.0), d)) - target;
    };
    double p0 = 1.5;
    // newton's second point for the secant method when none is given: x0 (1 + eps) + eps with eps = 1e-4, the sign of
    // the added eps following the point's (_zeros_py.py, lines 367-369); then the point with the smaller |f| becomes
    // p1, the newer estimate (lines 374-375).
    double p1 = p0 * (1.0 + 1e-4);
    p1 += (p1 >= 0 ? 1e-4 : -1e-4);
    double q0 = cutoff(p0), q1 = cutoff(p1);
    if (std::fabs(q1) < std::fabs(q0)) {
        std::swap(p0, p1);
        std::swap(q0, q1);
    }
    double w = p1;
    bool converged = false;
    for (int it = 0; it < 50; ++it) {
        if (q1 == q0) {
            if (p1 != p0) return false;  // SciPy raises "Tolerance ... reached"
            w = (p1 + p0) / 2.0;
            converged = true;
            break;
        }
        // The secant step p = (p0 q1 - p1 q0) / (q1 - q0), written as SciPy writes it (lines 391-394) with the ratio
        // of the two function values taken so that its magnitude is at most 1, which keeps the quotient bounded;
        // the two forms are equal algebraically (divide numerator and denominator by q1, or by q0).
        double pnew;
        if (std::fabs(q1) > std::fabs(q0))
            pnew = (-q0 / q1 * p1 + p0) / (1.0 - q0 / q1);
        else
            pnew = (-q1 / q0 * p0 + p1) / (1.0 - q1 / q0);
        // SciPy's test np.isclose(p, p1, rtol=0.0, atol=tol) (line 395; rtol's default 0.0 is at line 123), that is
        // |p - p1| <= tol.
        if (std::fabs(pnew - p1) <= 1.48e-8) {
            w = pnew;
            converged = true;
            break;
        }
        p0 = p1;
        q0 = q1;
        p1 = pnew;
        q1 = cutoff(p1);
    }
    if (!converged) return false;
    for (cplx& pi : p) pi = cdiv(pi, cplx(w, 0.0));
    out->p = p;
    out->k = std::pow(w, -static_cast<double>(n)) * a_last;
    return true;
}

// ---- transforms ---------------------------------------------------------------------------------------------------------

// SciPy's lp2lp_zpk (_filter_design.py, lines 3076-3084): s -> s / wo scales every root by wo, and since each pole
// divides the gain at high frequency by wo and each zero multiplies it, k is multiplied by wo^(poles - zeros) to keep
// the gain where the prototype had it (H(0) for a low-pass).
Zpk lp2lp_zpk(const Zpk& in, double wo) {
    Zpk out;
    for (const cplx& z : in.z) out.z.push_back(cmul(cplx(wo, 0.0), z));
    for (const cplx& p : in.p) out.p.push_back(cmul(cplx(wo, 0.0), p));
    const int degree = static_cast<int>(in.p.size()) - static_cast<int>(in.z.size());
    out.k = in.k * std::pow(wo, static_cast<double>(degree));
    return out;
}

// SciPy's lp2hp_zpk (lines 3158-3169): s -> wo / s. A root r becomes wo / r; a factor (s - r) becomes
// (wo - r s)/s = -r (s - wo/r)/s, so the gain picks up prod(-z)/prod(-p) and the factors 1/s of the surplus poles
// give that many zeros at s = 0 (the zeros the low-pass had at infinity). The gain at infinity of the high-pass then
// equals the prototype's gain at dc.
Zpk lp2hp_zpk(const Zpk& in, double wo) {
    Zpk out;
    for (const cplx& z : in.z) out.z.push_back(cdiv(cplx(wo, 0.0), z));
    for (const cplx& p : in.p) out.p.push_back(cdiv(cplx(wo, 0.0), p));
    const int degree = static_cast<int>(in.p.size()) - static_cast<int>(in.z.size());
    for (int i = 0; i < degree; ++i) out.z.push_back(cplx(0.0, 0.0));  // the zeros at infinity move to the origin
    out.k = in.k * cdiv(cprod(in.z, cplx(0.0, 0.0), true), cprod(in.p, cplx(0.0, 0.0), true)).real();
    return out;
}

// SciPy's lp2bp_zpk: the low-pass prototype to a band-pass of centre wo and width bw (rad/s); each pole and zero
// becomes the pair h +- sqrt(h^2 - wo^2), h = x bw/2, and the zeros at infinity go to the origin.
// (_filter_design.py, lines 3250-3270.) Derivation: s -> (s^2 + wo^2) / (bw s); a root x of the prototype becomes the
// two roots of s^2 - x bw s + wo^2 = 0, s = x bw/2 +- sqrt((x bw/2)^2 - wo^2). Each surplus pole of the prototype
// brings a factor bw s / (s^2 + wo^2), hence one zero at s = 0 (and one left at infinity) and the gain factor bw.
// Two details differ from SciPy without changing the result: SciPy lists all the "+" roots and then all the "-"
// roots (lines 3261-3264) where this lists each pair together, which zpk2sos's sorting in _cplxreal makes irrelevant
// unless two distinct roots tie exactly in real part and imaginary magnitude; and the complex square root is the C++
// library's, not NumPy's, which can differ in the last bit. x (bw / 2) equals SciPy's x bw / 2 exactly, since halving
// is exact.
Zpk lp2bp_zpk(const Zpk& in, double wo, double bw) {
    Zpk out;
    const int degree = static_cast<int>(in.p.size()) - static_cast<int>(in.z.size());
    const auto map = [&](const cplx& x, std::vector<cplx>* v) {
        const cplx h = x * (bw / 2.0);
        const cplx r = std::sqrt(h * h - cplx(wo * wo, 0.0));
        v->push_back(h + r);
        v->push_back(h - r);
    };
    for (const cplx& z : in.z) map(z, &out.z);
    for (const cplx& p : in.p) map(p, &out.p);
    for (int i = 0; i < degree; ++i) out.z.push_back(cplx(0.0, 0.0));
    out.k = in.k * std::pow(bw, degree);
    return out;
}

// SciPy's bilinear_zpk (_filter_design.py, lines 2996-3010). The bilinear transform s = 2 fs (z - 1)/(z + 1) maps the
// left half-plane into the unit disc and the frequency axis onto the unit circle; solving for z, a root r goes to
// z = (2 fs + r)/(2 fs - r). A factor (s - r) becomes ((2 fs - r) z - (2 fs + r)) / (z + 1), so the gain picks up
// prod(2 fs - z) / prod(2 fs - p), and each surplus pole leaves a factor (z + 1), a zero at z = -1, the Nyquist
// frequency (the image of s = infinity). The frequency axis is warped as w_analog = 2 fs tan(w_digital / 2), which
// iirfilter's prewarping (digital_zpk below) compensates at the corner.
Zpk bilinear_zpk(const Zpk& in, double fs) {
    Zpk out;
    const double fs2 = 2.0 * fs;
    const int degree = static_cast<int>(in.p.size()) - static_cast<int>(in.z.size());
    for (const cplx& z : in.z) out.z.push_back(cdiv(cplx(fs2, 0.0) + z, cplx(fs2, 0.0) - z));
    for (const cplx& p : in.p) out.p.push_back(cdiv(cplx(fs2, 0.0) + p, cplx(fs2, 0.0) - p));
    for (int i = 0; i < degree; ++i) out.z.push_back(cplx(-1.0, 0.0));  // the zeros at infinity go to Nyquist
    out.k = in.k * cdiv(cprod(in.z, cplx(fs2, 0.0), false), cprod(in.p, cplx(fs2, 0.0), false)).real();
    return out;
}

// _cplxreal: the complex conjugate pairs (one of each, the averaged one with positive imaginary part, ordered by
// real part and, within a run of equal real parts, by imaginary part) and the real values (ordered by value).
// (_filter_design.py, lines 1035-1086.) The steps follow SciPy's: the stable sort by real part and then |imag|
// (np.lexsort, line 1046); a value counts as real when |imag| <= tol |z| with tol = 100 eps = 2.2e-14 (lines
// 1041-1043, 1049); the halves above and below the axis must be equally many (lines 1061-1063); runs of nearly equal
// real parts, consecutive positive-half values whose real parts differ by at most tol |z|, are sorted by |imag|
// (lines 1065-1076), so that a pair's two halves line up even when rounding has moved their real parts apart; each
// positive half must lie within tol |zn| of its partner's conjugate (lines 1079-1081); and the pair is replaced by
// its mean (zp + conj(zn))/2 (line 1084), which removes the rounding asymmetry between the two halves.
static bool cplxreal(const std::vector<cplx>& zin, std::vector<cplx>* zc, std::vector<double>* zr) {
    zc->clear();
    zr->clear();
    if (zin.empty()) return true;
    const double tol = 100.0 * kEps;
    std::vector<cplx> z = zin;
    std::stable_sort(z.begin(), z.end(), [](const cplx& a, const cplx& b) {
        if (a.real() != b.real()) return a.real() < b.real();
        return std::fabs(a.imag()) < std::fabs(b.imag());
    });
    std::vector<cplx> zp, zn;
    for (const cplx& v : z) {
        if (std::fabs(v.imag()) <= tol * cabs(v))
            zr->push_back(v.real());
        else if (v.imag() > 0)
            zp.push_back(v);
        else if (v.imag() < 0)
            zn.push_back(v);
    }
    if (zp.empty() && zn.empty()) return true;
    if (zp.size() != zn.size()) return false;  // a complex value without its conjugate
    const size_t m = zp.size();
    // runs of (approximately) the same real part, each sorted by the imaginary parts' magnitude
    std::vector<int> same(m + 1, 0);  // same[j + 1]: zp[j] and zp[j + 1] share their real part
    for (size_t j = 0; j + 1 < m; ++j) same[j + 1] = (zp[j + 1].real() - zp[j].real()) <= tol * cabs(zp[j]) ? 1 : 0;
    size_t j = 0;
    while (j + 1 < m) {
        if (!same[j + 1]) {
            ++j;
            continue;
        }
        size_t start = j, stop = j + 1;
        while (stop + 1 < m && same[stop + 1]) ++stop;
        auto by_imag = [](const cplx& a, const cplx& b) { return std::fabs(a.imag()) < std::fabs(b.imag()); };
        std::stable_sort(zp.begin() + start, zp.begin() + stop + 1, by_imag);
        std::stable_sort(zn.begin() + start, zn.begin() + stop + 1, by_imag);
        j = stop + 1;
    }
    for (size_t i = 0; i < m; ++i) {
        if (cabs(zp[i] - std::conj(zn[i])) > tol * cabs(zn[i])) return false;
        const cplx s = zp[i] + std::conj(zn[i]);
        zc->push_back(cdiv(s, cplx(2.0, 0.0)));
    }
    return true;
}

static size_t idx_worst(const std::vector<cplx>& p) {
    // digital: the pole closest to the unit circle (the first of equals)
    // (zpk2sos's idx_worst, _filter_design.py, lines 1714-1717: np.argmin(|1 - |p||), which returns the first index
    // of the minimum, as the strict < below does.)
    size_t best = 0;
    double bv = 0.0;
    for (size_t i = 0; i < p.size(); ++i) {
        const double v = std::fabs(1.0 - cabs(p[i]));
        if (i == 0 || v < bv) {
            bv = v;
            best = i;
        }
    }
    return best;
}

enum Which { W_ANY, W_REAL, W_COMPLEX };

// _nearest_real_complex_idx (_filter_design.py, lines 1465-1475): the indices sorted by distance to `to`, then the
// first of them that is real (or complex, or either). np.argsort's default sort is not guaranteed stable, whereas
// std::stable_sort is; the two give the same index unless two distinct values lie at exactly the same distance, which
// the designs that call this function (Butterworth and Bessel low-, high- and band-passes) do not produce: their
// repeated zeros, such as the Butterworth's at z = -1, are equal values, so either index gives the same zero.
// "Real" is np.isreal's test, an imaginary part of exactly 0.
static size_t nearest_idx(const std::vector<cplx>& fro, cplx to, Which which) {
    std::vector<size_t> order(fro.size());
    for (size_t i = 0; i < order.size(); ++i) order[i] = i;
    std::stable_sort(order.begin(), order.end(),
                     [&](size_t a, size_t b) { return cabs(fro[a] - to) < cabs(fro[b] - to); });
    for (size_t i : order) {
        if (which == W_ANY) return i;
        const bool r = is_real(fro[i]);
        if ((which == W_REAL) == r) return i;
    }
    return order.empty() ? 0 : order[0];
}

// _single_zpksos: b = poly(z), a = poly(p), each placed at the end of its half of the row. The roots given here are
// always real or conjugate pairs, so the polynomials are real.
// (_filter_design.py, lines 1478-1484, via zpk2tf, lines 1283-1312, with k = 1, and poly, scipy/signal/_polyutils.py,
// lines 140-165.) poly multiplies out prod (x - r) by convolving with [1, -r] for each root in turn, as the loop
// below does; for a conjugate pair the imaginary parts of the result cancel exactly (-z - conj z has imaginary part
// -Im z + Im z = 0, and z conj z has Re z Im z - Im z Re z = 0), and SciPy keeps the real part when the roots are
// closed under conjugation (lines 159-163), as taking .real() here does. Placing b at the end of b0 b1 b2 makes the
// numerator of a single zero r the row 0, 1, -r, that is (z^-1 - r z^-2) = (z - r) / z^2, which over the two poles'
// (z - p1)(z - p2) / z^2 is (z - r) / ((z - p1)(z - p2)), the intended factors, exactly as in SciPy's row.
static Biquad single_zpksos(const std::vector<cplx>& z, const std::vector<cplx>& p) {
    auto poly = [](const std::vector<cplx>& r) {
        std::vector<cplx> a(1, cplx(1.0, 0.0));
        for (const cplx& x : r) {
            std::vector<cplx> b(a.size() + 1, cplx(0.0, 0.0));
            for (size_t i = 0; i < a.size(); ++i) {
                b[i] += a[i];
                b[i + 1] += cmul(a[i], -x);
            }
            a = b;
        }
        return a;
    };
    std::vector<cplx> b = poly(z), a = poly(p);
    Biquad s;
    for (double& v : s.c) v = 0.0;
    for (size_t i = 0; i < b.size(); ++i) s.c[3 - b.size() + i] = b[i].real();
    for (size_t i = 0; i < a.size(); ++i) s.c[6 - a.size() + i] = a[i].real();
    return s;
}

std::vector<Biquad> zpk2sos(const Zpk& in) {
    // SciPy's zpk2sos for analog = False and pairing = "nearest" (_filter_design.py, lines 1683-1798); the steps below
    // are its lines in order, each named where it starts.
    std::vector<cplx> z = in.z, p = in.p;
    std::vector<Biquad> sos;
    // A pure gain: one row k, 0, 0, 1, 0, 0 (lines 1683-1685).
    if (z.empty() && p.empty()) {
        Biquad s = {{in.k, 0.0, 0.0, 1.0, 0.0, 0.0}};
        sos.push_back(s);
        return sos;
    }
    // pairing "nearest": as many zeros as poles, and an even count
    // (lines 1689-1698.) Padding with roots at z = 0 adds the same power of z to numerator and denominator, so the
    // response is unchanged; an odd count gets one more pole and zero at the origin, so that every section is a
    // biquad. n_sections is counted before that last padding, (max + 1) / 2.
    while (p.size() < z.size()) p.push_back(cplx(0.0, 0.0));
    while (z.size() < p.size()) z.push_back(cplx(0.0, 0.0));
    const size_t n_sections = (std::max(p.size(), z.size()) + 1) / 2;
    if (p.size() % 2 == 1) {
        p.push_back(cplx(0.0, 0.0));
        z.push_back(cplx(0.0, 0.0));
    }
    // one of each conjugate pair, then the real ones
    // (lines 1706-1709: np.concatenate(_cplxreal(z)); SciPy raises where _cplxreal finds a value without its
    // conjugate, and this returns no sections.)
    std::vector<cplx> zc, pc;
    std::vector<double> zr, pr;
    if (!cplxreal(z, &zc, &zr) || !cplxreal(p, &pc, &pr)) return std::vector<Biquad>();
    z = zc;
    for (double v : zr) z.push_back(cplx(v, 0.0));
    p = pc;
    for (double v : pr) p.push_back(cplx(v, 0.0));
    auto count_real = [](const std::vector<cplx>& v) {
        size_t n = 0;
        for (const cplx& x : v) n += is_real(x) ? 1 : 0;
        return n;
    };
    sos.assign(n_sections, Biquad());
    // the "worst" poles (closest to the unit circle) go into the last sections
    // (lines 1725-1791.) Each pass takes the remaining pole closest to the unit circle and fills section si, from the
    // last section backwards; only one of each conjugate pair is in the list, its partner being implied.
    for (size_t si = n_sections; si-- > 0;) {
        size_t i1 = idx_worst(p);
        const cplx p1 = p[i1];
        p.erase(p.begin() + static_cast<std::ptrdiff_t>(i1));
        if (is_real(p1) && count_real(p) == 0) {
            // the last remaining real pole, with the nearest real zero and a pole and a zero at the origin
            // (special case (1), lines 1734-1740: a first-order section written as a biquad with the extra pole and
            // zero at z = 0, which cancel.)
            const size_t iz = nearest_idx(z, p1, W_REAL);
            const cplx z1 = z[iz];
            z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz));
            sos[si] = single_zpksos({z1, cplx(0.0, 0.0)}, {p1, cplx(0.0, 0.0)});
        } else if (p.size() + 1 == z.size() && !is_real(p1) && count_real(p) == 1 && count_real(z) == 1) {
            // one real pole and one real zero are left: this pair must take a complex zero
            // (special case (2), lines 1749-1761: taking the real zero now would leave the last real pole without a
            // real zero for its first-order section.)
            const size_t iz = nearest_idx(z, p1, W_COMPLEX);
            const cplx z1 = z[iz];
            z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz));
            sos[si] = single_zpksos({z1, std::conj(z1)}, {p1, std::conj(p1)});
        } else {
            // The general case (lines 1763-1791): the second pole is p1's conjugate, or for a real p1 the next real
            // pole closest to the unit circle; the zeros are the nearest one to p1 and its conjugate if it is complex,
            // or, if it is real, the next real zero nearest to p1.
            cplx p2;
            if (is_real(p1)) {
                std::vector<size_t> ri;
                std::vector<cplx> rp;
                for (size_t i = 0; i < p.size(); ++i)
                    if (is_real(p[i])) {
                        ri.push_back(i);
                        rp.push_back(p[i]);
                    }
                const size_t i2 = ri[idx_worst(rp)];
                p2 = p[i2];
                p.erase(p.begin() + static_cast<std::ptrdiff_t>(i2));
            } else {
                p2 = std::conj(p1);
            }
            if (!z.empty()) {
                const size_t iz = nearest_idx(z, p1, W_ANY);
                const cplx z1 = z[iz];
                z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz));
                if (!is_real(z1)) {
                    sos[si] = single_zpksos({z1, std::conj(z1)}, {p1, p2});
                } else if (!z.empty()) {
                    const size_t iz2 = nearest_idx(z, p1, W_REAL);
                    const cplx z2 = z[iz2];
                    z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz2));
                    sos[si] = single_zpksos({z1, z2}, {p1, p2});
                } else {
                    sos[si] = single_zpksos({z1}, {p1, p2});
                }
            } else {
                sos[si] = single_zpksos({}, {p1, p2});
            }
        }
    }
    for (int i = 0; i < 3; ++i) sos[0].c[i] *= in.k;  // the gain in the first section
    // (lines 1796-1797; the first section is the one with the poles farthest from the unit circle.)
    return sos;
}

// ---- digital designs (scipy.signal.iirfilter) ---------------------------------------------------------------------------

// iirfilter's digital low-pass and high-pass path (_filter_design.py): Wn = fc / (fs/2), the corner as a fraction of
// the Nyquist frequency (line 2813); 0 < Wn < 1 or SciPy raises (lines 2865-2870; the negated tests here also refuse
// NaN); the design then runs at the normalised rate fs' = 2, at which the Nyquist frequency is 1 (line 2871), with the
// corner prewarped to warped = 2 fs' tan(pi Wn / fs') (line 2872). Derivation of the prewarping: bilinear_zpk at fs'
// maps the analog frequency W to the digital angle w with W = 2 fs' tan(w / 2); the corner's angle is w = pi Wn
// radians per sample, so the prototype's corner must sit at 2 fs' tan(pi Wn / 2) for the digital filter to have its
// -3 dB point exactly at fc. This is plan Eq. 58: with warped = 4K, K = tan(pi fc / fs), the prototype's normalised
// variable is s / warped = (4 / 4K) (1 - z^-1)/(1 + z^-1) = (1/K) (1 - z^-1)/(1 + z^-1).
static bool digital_zpk(const Zpk& proto, double fc, double fs, FilterBand band, Zpk* out) {
    const double wn = fc / (fs / 2.0);
    if (!(wn > 0.0) || !(wn < 1.0)) return false;
    const double fs_d = 2.0;
    const double warped = 2.0 * fs_d * std::tan(kPi * wn / fs_d);  // prewarped to the corner
    const Zpk a = band == BAND_LOWPASS ? lp2lp_zpk(proto, warped) : lp2hp_zpk(proto, warped);
    *out = bilinear_zpk(a, fs_d);
    return true;
}

bool butter_zpk(int n, double fc, double fs, FilterBand band, Zpk* out) {
    if (n < 1) return false;
    return digital_zpk(buttap(n), fc, fs, band, out);
}

bool bessel_zpk(int n, double fc, double fs, FilterBand band, Zpk* out) {
    if (n < 1) return false;
    Zpk proto;
    if (!besselap_mag(n, &proto)) return false;
    return digital_zpk(proto, fc, fs, band, out);
}

bool butter_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out) {
    Zpk d;
    if (!butter_zpk(n, fc, fs, band, &d)) return false;
    *out = zpk2sos(d);
    return !out->empty();
}

bool bessel_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out) {
    Zpk d;
    if (!bessel_zpk(n, fc, fs, band, &d)) return false;
    *out = zpk2sos(d);
    return !out->empty();
}

// iirfilter's analog path (_filter_design.py, line 2874: warped = Wn, no prewarping, no bilinear transform).
bool bessel_analog_zpk(int n, double wn, FilterBand band, Zpk* out) {
    if (n < 1 || !(wn > 0.0)) return false;
    Zpk proto;
    if (!besselap_mag(n, &proto)) return false;
    *out = band == BAND_LOWPASS ? lp2lp_zpk(proto, wn) : lp2hp_zpk(proto, wn);
    return true;
}

// ---- responses ------------------------------------------------------------------------------------------------------------

cplx freqz_at(const double* b, int nb, const double* a, int na, double f, double fs) {
    // SciPy's freqz for frequencies given in Hz (_filter_design.py, line 562: w = 2 pi w / fs, evaluated left to
    // right as here; lines 565-567: zm1 = exp(-1j w) and npp_polyval(zm1, b) / npp_polyval(zm1, a)).
    const double w = 2.0 * kPi * f / fs;
    const cplx zm1(std::cos(w), -std::sin(w));  // exp(-1j w)
    // NumPy's polyval in z^-1 (Horner), numerator over denominator
    // (SciPy's own npp_polyval, scipy/signal/_polyutils.py, lines 228-241: c0 = c[-1], then c0 = c[-i] + c0 * x, the
    // coefficients being those of z^0, z^-1, z^-2, ...; the quotient is NumPy's complex division, cdiv.)
    cplx num(b[nb - 1], 0.0), den(a[na - 1], 0.0);
    for (int i = 2; i <= nb; ++i) num = cplx(b[nb - i], 0.0) + cmul(num, zm1);
    for (int i = 2; i <= na; ++i) den = cplx(a[na - i], 0.0) + cmul(den, zm1);
    return cdiv(num, den);
}

// freqz_sos (_filter_design.py, lines 962-967): h = 1, then h *= freqz(row) for each row in order.
void sosfreqz(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, cplx* h) {
    for (size_t i = 0; i < n; ++i) {
        cplx v(1.0, 0.0);
        for (const Biquad& s : sos) v = cmul(v, freqz_at(s.c, 3, s.c + 3, 3, f[i], fs));
        h[i] = v;
    }
}

// ---- filters --------------------------------------------------------------------------------------------------------------

// b and a normalised by a[0] (leading zeros of a dropped) and padded to one length.
// This is the preparation of SciPy's lfilter_zi up to version 1.17 (scipy/signal/_signaltools.py at tag v1.14.1,
// lines 3735-3751: strip leading zeros of a, divide both by a[0] if it is not 1, pad the shorter with zeros).
// SciPy's lfilter itself divides by a[0] in its C kernel (scipy/signal/_lfilter.cc, filt, lines 546-550, v1.18.1;
// dividing by 1 changes nothing, so skipping it for a[0] = 1 is the same) and pads a and b to one length
// (RawFilter, lines 408-442), but refuses a[0] = 0 (lines 197-210) where this drops the leading zeros.
static bool normalise_ba(const double* b, int nb, const double* a, int na, std::vector<double>* bn,
                         std::vector<double>* an) {
    int a0 = 0;
    while (a0 < na - 1 && a[a0] == 0.0) ++a0;
    if (na - a0 < 1 || a[a0] == 0.0) return false;
    an->assign(a + a0, a + na);
    bn->assign(b, b + nb);
    const double d = (*an)[0];
    if (d != 1.0) {
        for (double& v : *bn) v /= d;
        for (double& v : *an) v /= d;
    }
    const size_t n = std::max(an->size(), bn->size());
    an->resize(n, 0.0);
    bn->resize(n, 0.0);
    return true;
}

// The transposed direct form II of SciPy's filt (scipy/signal/_lfilter.cc, lines 552-578, v1.18.1), with z the delay
// line of max(na, nb) - 1 states: y = z[0] + b0 x; z[k] = z[k+1] + b_{k+1} x - a_{k+1} y for the middle states;
// z[last] = b_last x - a_last y; a single coefficient gives y = b0 x. Each line keeps SciPy's order of the two products
// and the sums (x b before y a), so the outputs agree with SciPy's bit for bit unless one of the two builds fuses a
// product and a sum into one multiply-add.
bool lfilter(const double* b, int nb, const double* a, int na, const double* x, size_t n, double* y, double* zi) {
    std::vector<double> bn, an;
    if (nb < 1 || !normalise_ba(b, nb, a, na, &bn, &an)) return false;
    const size_t len = bn.size();
    std::vector<double> z(len > 1 ? len - 1 : 0, 0.0);
    if (zi != nullptr)
        for (size_t k = 0; k < z.size(); ++k) z[k] = zi[k];
    for (size_t i = 0; i < n; ++i) {
        const double xn = x[i];
        if (len > 1) {
            const double yn = z[0] + bn[0] * xn;
            for (size_t k = 0; k + 2 < len; ++k) z[k] = z[k + 1] + xn * bn[k + 1] - yn * an[k + 1];
            z[len - 2] = xn * bn[len - 1] - yn * an[len - 1];
            y[i] = yn;
        } else {
            y[i] = xn * bn[0];
        }
    }
    if (zi != nullptr)
        for (size_t k = 0; k < z.size(); ++k) zi[k] = z[k];
    return true;
}

bool lfilter_zi(const double* b, int nb, const double* a, int na, std::vector<double>* zi) {
    std::vector<double> bn, an;
    if (nb < 1 || !normalise_ba(b, nb, a, na, &bn, &an)) return false;
    const size_t n = bn.size();
    zi->assign(n > 1 ? n - 1 : 0, 0.0);
    if (n < 2) return true;
    // zi = A zi + B with A the transposed companion matrix: (I - A) has the column 1 + a1, a2, ... and -1 above the
    // diagonal, so zi[0] = sum(B) / sum(a) and zi[k] = (1 + a1 + ... + ak) zi[0] - sum_{j <= k} (b_j - a_j b_0)
    // (the explicit solution SciPy's lfilter_zi gives in its comments; SciPy solves the system by LU).
    // That describes SciPy up to version 1.17: at tag v1.14.1, scipy/signal/_signaltools.py, lines 3753-3756, solves
    // (I - companion(a).T) zi = B with B = b[1:] - a[1:] b[0] by np.linalg.solve, and lines 3758-3768 give the explicit
    // formulas in a comment, which are the loop below operation for operation. SciPy 1.18 replaced both by another
    // closed form (v1.18.1, lines 4443-4462): y_inf = sum(b) / sum(a), the step's final value, and
    // zi[k] = sum_{j > k} (b_j - y_inf a_j), a reversed cumulative sum (its docstring's recurrence
    // z_k = z_{k+1} + b_k - y_inf a_k, lines 4377-4388). The three are the same solution: from the formulas here,
    // zi[0] = (sum b - b0 - b0 (sum a - 1)) / sum a = y_inf - b0, which is SciPy 1.18's zi[0] as well; they differ only
    // in rounding, so this function agrees with SciPy 1.18.1 to rounding rather than bit for bit. Where SciPy 1.18
    // raises for sum(a) = 0, a pole at z = 1 (lines 4449-4451), this divides by zero.
    double bsum = 0.0, isum = 0.0;
    for (size_t k = 1; k < n; ++k) bsum += bn[k] - an[k] * bn[0];
    isum = 1.0 + an[1];
    for (size_t k = 2; k < n; ++k) isum += an[k];
    (*zi)[0] = bsum / isum;
    double asum = 1.0, csum = 0.0;
    for (size_t k = 1; k + 1 < n; ++k) {
        asum += an[k];
        csum += bn[k] - an[k] * bn[0];
        (*zi)[k] = asum * (*zi)[0] - csum;
    }
    return true;
}

// SciPy's _sosfilt_float (scipy/signal/_sosfilt.pyx, lines 33-44, v1.18.1): for each sample the sections in turn, each
// x_new = b0 x + z0, z0 = b1 x - a1 x_new + z1, z1 = b2 x - a2 x_new, with the same order of products and sums (plan
// Eq. 60); c[3] = a0 is taken as 1, as SciPy's sosfilt requires of its rows.
void sosfilt(const std::vector<Biquad>& sos, const double* x, size_t n, double* y, double* zi) {
    const size_t ns = sos.size();
    std::vector<double> z(2 * ns, 0.0);
    if (zi != nullptr)
        for (size_t k = 0; k < 2 * ns; ++k) z[k] = zi[k];
    for (size_t i = 0; i < n; ++i) {
        double xc = x[i];
        for (size_t s = 0; s < ns; ++s) {
            const double* c = sos[s].c;
            const double xn = c[0] * xc + z[2 * s];
            z[2 * s] = c[1] * xc - c[4] * xn + z[2 * s + 1];
            z[2 * s + 1] = c[2] * xc - c[5] * xn;
            xc = xn;
        }
        y[i] = xc;
    }
    if (zi != nullptr)
        for (size_t k = 0; k < 2 * ns; ++k) zi[k] = z[k];
}

// SciPy's sosfilt_zi (scipy/signal/_signaltools.py, lines 4527-4539, v1.18.1): each section's lfilter_zi scaled by
// the dc gain of the sections before it, since a unit step reaches section s with the height prod_{j < s} H_j(1).
void sosfilt_zi(const std::vector<Biquad>& sos, std::vector<double>* zi) {
    zi->assign(2 * sos.size(), 0.0);
    double scale = 1.0;
    for (size_t s = 0; s < sos.size(); ++s) {
        std::vector<double> z;
        lfilter_zi(sos[s].c, 3, sos[s].c + 3, 3, &z);
        (*zi)[2 * s] = scale * (z.size() > 0 ? z[0] : 0.0);
        (*zi)[2 * s + 1] = scale * (z.size() > 1 ? z[1] : 0.0);
        // b.sum() / a.sum() is the section's gain at dc, the steady state of its step response
        scale *= (sos[s].c[0] + sos[s].c[1] + sos[s].c[2]) / (sos[s].c[3] + sos[s].c[4] + sos[s].c[5]);
    }
}

// ---- roots ----------------------------------------------------------------------------------------------------------------

// SciPy's brentq.c line for line (scipy/optimize/Zeros/brentq.c, lines 36-130, v1.18.1; its comment, lines 8-34,
// states the loop's invariants). SciPy's docstring cites R. P. Brent, Algorithms for Minimization Without Derivatives,
// Prentice-Hall, 1973, Ch. 3-4, and Press et al., Numerical Recipes in FORTRAN, 2nd ed., 1992, Section 9.3
// (_zeros_py.py, lines 822-833). The state: xcur is the best estimate, xblk the point that brackets the root with it
// (f has the opposite sign there), xpre the previous estimate; spre and scur are the steps before last and last. Each
// pass: re-establish the bracket after a sign change (lines 66-71); swap so that |f(xcur)| <= |f(xblk)| (72-80); stop
// when the half bracket sbis is below delta = (xtol + rtol |xcur|)/2 (82-87); otherwise try an interpolation step and
// take it only if it is short enough (89-110), else bisect; never step by less than delta (117-123).
int brentq(ScalarFunction f, void* ctx, double xa, double xb, double xtol, double rtol, int maxiter, double* root) {
    double xpre = xa, xcur = xb;
    double xblk = 0.0, fblk = 0.0, spre = 0.0, scur = 0.0;
    double fpre = f(xpre, ctx), fcur = f(xcur, ctx);
    *root = 0.0;
    if (fpre == 0) {
        *root = xpre;
        return BRENTQ_OK;
    }
    if (fcur == 0) {
        *root = xcur;
        return BRENTQ_OK;
    }
    if (std::signbit(fpre) == std::signbit(fcur)) return BRENTQ_SIGN;
    for (int i = 0; i < maxiter; ++i) {
        if (fpre != 0 && fcur != 0 && std::signbit(fpre) != std::signbit(fcur)) {
            xblk = xpre;
            fblk = fpre;
            spre = scur = xcur - xpre;
        }
        if (std::fabs(fblk) < std::fabs(fcur)) {
            xpre = xcur;
            xcur = xblk;
            xblk = xpre;
            fpre = fcur;
            fcur = fblk;
            fblk = fpre;
        }
        const double delta = (xtol + rtol * std::fabs(xcur)) / 2;
        const double sbis = (xblk - xcur) / 2;
        if (fcur == 0 || std::fabs(sbis) < delta) {
            *root = xcur;
            return BRENTQ_OK;
        }
        if (std::fabs(spre) > delta && std::fabs(fcur) < std::fabs(fpre)) {
            double stry;
            // With two distinct points (xpre == xblk) the step is the secant's, to the zero of the line through
            // (xpre, fpre) and (xcur, fcur). With three it is inverse quadratic interpolation: the zero of the
            // quadratic x(f) through (xcur, fcur), (xpre, fpre) and (xblk, fblk), written with the secant slopes dpre
            // and dblk from xcur; expanding Lagrange's form of x(0) - xcur gives exactly
            // -fcur (fblk dblk - fpre dpre) / (dblk dpre (fblk - fpre)) (checked symbolically).
            if (xpre == xblk) {
                stry = -fcur * (xcur - xpre) / (fcur - fpre);  // interpolate
            } else {
                const double dpre = (fpre - fcur) / (xpre - xcur);  // extrapolate
                const double dblk = (fblk - fcur) / (xblk - xcur);
                stry = -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre));
            }
            // Brent's safeguard: the step is accepted only if it is less than half the step before last (so the
            // steps shrink at least geometrically) and keeps xcur + stry within three quarters of the bracket, less
            // delta (|stry| < (3 |sbis| - delta) / 2 with |sbis| the half bracket); otherwise bisect.
            if (2 * std::fabs(stry) < std::min(std::fabs(spre), 3 * std::fabs(sbis) - delta)) {
                spre = scur;  // a good short step
                scur = stry;
            } else {
                spre = sbis;  // bisect
                scur = sbis;
            }
        } else {
            spre = sbis;
            scur = sbis;
        }
        xpre = xcur;
        fpre = fcur;
        if (std::fabs(scur) > delta)
            xcur += scur;
        else
            xcur += (sbis > 0 ? delta : -delta);
        fcur = f(xcur, ctx);
    }
    *root = xcur;
    return BRENTQ_NOT_CONVERGED;
}

std::vector<cplx> poly_roots(const std::vector<double>& cin) {
    std::vector<cplx> out;
    size_t first = 0, last = cin.size();
    while (first < cin.size() && cin[first] == 0.0) ++first;
    if (first == cin.size()) return out;
    while (last > first && cin[last - 1] == 0.0) --last;
    const size_t trailing = cin.size() - last;
    std::vector<double> c(cin.begin() + static_cast<std::ptrdiff_t>(first),
                          cin.begin() + static_cast<std::ptrdiff_t>(last));
    const size_t deg = c.size() - 1;
    if (deg == 1) {
        out.push_back(cplx(-c[1] / c[0], 0.0));
    } else if (deg == 2) {
        // x^2 + b x + q after division by c[0]. For real roots the textbook formula (-b +- sqrt(disc))/2 loses the
        // smaller root to cancellation when b^2 >> |q|; instead the root of larger modulus is taken with the sign
        // that adds, t = -(b + sign(b) sqrt(disc))/2, and the other from the product of the roots, q / t. This is the
        // rearrangement of D. Goldberg, "What Every Computer Scientist Should Know About Floating-Point Arithmetic",
        // ACM Computing Surveys 23(1), 5-48, 1991, https://doi.org/10.1145/103162.103163, section "Cancellation",
        // Eqs. (4) and (5) (as reprinted in Oracle's Numerical Computation Guide, Appendix D,
        // https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html). Complex roots, disc < 0, need no such care:
        // -b/2 +- i sqrt(-disc)/2. A t of 0 happens only for b = q = 0, a double root at 0.
        const double b = c[1] / c[0], q = c[2] / c[0];
        const double disc = b * b - 4.0 * q;
        if (disc >= 0.0) {
            const double t = -0.5 * (b + (b >= 0.0 ? 1.0 : -1.0) * std::sqrt(disc));
            out.push_back(cplx(t, 0.0));
            out.push_back(cplx(t != 0.0 ? q / t : 0.0, 0.0));
        } else {
            const double re = -b / 2.0, im = std::sqrt(-disc) / 2.0;
            out.push_back(cplx(re, im));
            out.push_back(cplx(re, -im));
        }
    } else if (deg > 2) {
        // Aberth-Ehrlich: all roots at once from points on a circle of the roots' size, Gauss-Seidel updates
        // (the step is the one derived at bessel_zeros above, Newton's step on y / prod_{j != k}(x - x_j);
        // "Gauss-Seidel" because each estimate moves at once and the next ones use it, unlike SciPy's _aberth). This
        // routine is the gateway's own; NumPy takes the eigenvalues of the companion matrix instead.
        // The radius r = max_k |a_k|^(1/k) of the monic polynomial x^n + a_1 x^(n-1) + ... + a_n measures the roots'
        // size: the largest root modulus M lies between r / n and 2r. Upper bound: for |x| >= 2r,
        // |a_1 x^(n-1) + ... + a_n| <= sum_k r^k |x|^(n-k) = |x|^n sum_k (r/|x|)^k <= |x|^n sum_k 2^-k < |x|^n, so x^n
        // cannot cancel the rest and x is no root. Lower bound: a_k is (up to sign) the k-th elementary symmetric
        // function of the roots, so |a_k| <= C(n, k) M^k <= n^k M^k, that is M >= |a_k|^(1/k) / n for every k.
        std::vector<double> a(c.size());
        for (size_t i = 0; i < c.size(); ++i) a[i] = c[i] / c[0];
        double r = 0.0;
        for (size_t k = 1; k <= deg; ++k) r = std::max(r, std::pow(std::fabs(a[k]), 1.0 / k));
        if (!(r > 0.0)) r = 1.0;
        std::vector<cplx> z(deg);
        // Equally spaced starting angles turned by 0.4 rad, a design choice. Its effect: since 0.4 / pi is irrational,
        // no starting point lies on the real axis and no two are complex conjugates, so the start has none of the
        // mirror symmetry of a real polynomial's roots.
        for (size_t k = 0; k < deg; ++k) {
            const double th = 2.0 * kPi * k / deg + 0.4;
            z[k] = cplx(r * std::cos(th), r * std::sin(th));
        }
        auto eval = [&](cplx x, cplx* f, cplx* fp) {
            cplx p(a[0], 0.0), d(0.0, 0.0);
            for (size_t i = 1; i < a.size(); ++i) {
                d = cmul(d, x) + p;
                p = cmul(p, x) + cplx(a[i], 0.0);
            }
            *f = p;
            *fp = d;
        };
        // The sweep stops when the largest relative step falls below 4 eps (8.9e-16), and after 500 sweeps at most;
        // both limits are a design choice (Aberth's iteration converges cubically near simple roots, so the cap is a
        // guard for clustered or multiple roots, where convergence is only linear). The floor 1e-300 in the relative
        // step only keeps a root at 0 from dividing by zero.
        for (int it = 0; it < 500; ++it) {
            double worst = 0.0;
            for (size_t k = 0; k < deg; ++k) {
                cplx f, fp;
                eval(z[k], &f, &fp);
                if (f == cplx(0.0, 0.0)) continue;
                const cplx ratio = cdiv(f, fp);
                cplx s(0.0, 0.0);
                for (size_t j = 0; j < deg; ++j)
                    if (j != k) s += cdiv(cplx(1.0, 0.0), z[k] - z[j]);
                const cplx w = cdiv(ratio, cplx(1.0, 0.0) - cmul(ratio, s));
                z[k] -= w;
                worst = std::max(worst, cabs(w) / std::max(cabs(z[k]), 1e-300));
            }
            if (worst < 4.0 * kEps) break;
        }
        // Two Newton steps per root as a final polish, a design choice: for a simple root, a Newton step from an
        // estimate this close roughly squares its relative error, down to the rounding of the polynomial's value.
        for (size_t k = 0; k < deg; ++k)  // two Newton steps each
            for (int it = 0; it < 2; ++it) {
                cplx f, fp;
                eval(z[k], &f, &fp);
                if (fp == cplx(0.0, 0.0)) break;
                z[k] -= cdiv(f, fp);
            }
        out = z;
    }
    for (size_t i = 0; i < trailing; ++i) out.push_back(cplx(0.0, 0.0));
    return out;
}

// ---- arrays ---------------------------------------------------------------------------------------------------------------

// numpy.linspace with endpoint=True (numpy/_core/function_base.py, lines 123-188, v2.4.6): y = i * step + start with
// step = (stop - start) / (num - 1) (lines 150-173); when the step underflows to 0, NumPy computes (i / div) * delta
// instead (lines 155-161, its gh-5437 for denormal numbers); num = 1 gives 0 * delta + start = start (lines 166-171);
// and the last point is set to stop exactly (lines 175-176).
std::vector<double> np_linspace(double start, double stop, int num) {
    std::vector<double> y;
    if (num <= 0) return y;
    y.resize(static_cast<size_t>(num));
    const int div = num - 1;
    const double delta = stop - start;
    const double step = div > 0 ? delta / div : delta;
    for (int i = 0; i < num; ++i) {
        if (div > 0 && step == 0)
            y[i] = (static_cast<double>(i) / div) * delta + start;
        else
            y[i] = static_cast<double>(i) * step + start;
    }
    if (num > 1) y[num - 1] = stop;
    return y;
}

// numpy.logspace with base 10 (function_base.py, lines 300-302): power(10, linspace(start, stop, num)); NumPy's power
// and std::pow are each the platform's, so the last bit can differ between the two.
std::vector<double> np_logspace(double start, double stop, int num) {
    std::vector<double> y = np_linspace(start, stop, num);
    for (double& v : y) v = std::pow(10.0, v);
    return y;
}

// numpy.geomspace for positive start and stop (function_base.py, lines 436-446): logspace of the two log10 values,
// then the end points set to start and stop exactly, since 10^log10(x) need not round back to x (NumPy's comment,
// lines 441-442). NumPy's rotation of negative or complex end points (lines 429-434, 448) is not needed here.
std::vector<double> np_geomspace(double start, double stop, int num) {
    std::vector<double> y = np_logspace(std::log10(start), std::log10(stop), num);
    if (num > 0) y[0] = start;
    if (num > 1) y[num - 1] = stop;
    return y;
}

// The float modulo of NumPy and Python, whose result takes the sign of b: NumPy's npy_divmod
// (numpy/_core/src/npymath/npy_math_internal.h.src, lines 580-600, v2.4.6): fmod, which takes the sign of a; if it is
// nonzero and its sign differs from b's, add b; a zero result gets b's sign. (NumPy's b = 0 case returns fmod's NaN,
// as fmod does here.)
double np_mod(double a, double b) {
    double m = std::fmod(a, b);
    if (m != 0.0) {
        if ((b < 0) != (m < 0)) m += b;
    } else {
        m = std::copysign(0.0, b);
    }
    return m;
}

// numpy.unwrap with the default period 2 pi and discont = period / 2 (numpy/lib/_function_base_impl.py, lines
// 1825-1852, v2.4.6): each difference dd is reduced into [-pi, pi) by ddmod = mod(dd + pi, 2 pi) - pi (line 1841), a
// difference of exactly +pi kept at +pi rather than -pi (lines 1842-1847), the correction ddmod - dd dropped where
// |dd| < pi (lines 1848-1849), and the corrections summed in order (cumsum, line 1851, a sequential sum as here).
std::vector<double> np_unwrap(const std::vector<double>& p) {
    std::vector<double> up = p;
    const double period = 2.0 * kPi, high = period / 2, low = -high;
    double cum = 0.0;
    for (size_t i = 1; i < p.size(); ++i) {
        const double dd = p[i] - p[i - 1];
        double ddmod = np_mod(dd - low, period) + low;
        if (ddmod == low && dd > 0) ddmod = high;
        double corr = ddmod - dd;
        if (std::fabs(dd) < high) corr = 0.0;
        cum += corr;
        up[i] = p[i] + cum;
    }
    return up;
}

// numpy.gradient(f, x) with edge_order=1 (numpy/lib/_function_base_impl.py, v2.4.6). A uniform x is detected as NumPy
// detects it, all differences equal to the first (lines 1254-1258), and then the interior is the central difference
// (f[i+1] - f[i-1]) / (2 dx) (line 1313). Otherwise (lines 1315-1329) each interior point takes the derivative at x_i
// of the parabola through the three points: with h1 = x_i - x_{i-1}, h2 = x_{i+1} - x_i, Lagrange's interpolant
// differentiated at x_i gives f'(x_i) = -h2 / (h1 (h1 + h2)) f_{i-1} + (h2 - h1) / (h1 h2) f_i + h1 / (h2 (h1 + h2))
// f_{i+1}, exact for quadratics, the a, b, c below, summed in NumPy's order (a f_{i-1} + b f_i) + c f_{i+1}. The ends
// take one-sided first differences (lines 1332-1345).
std::vector<double> np_gradient(const std::vector<double>& f, const std::vector<double>& x) {
    const size_t n = f.size();
    std::vector<double> out(n, 0.0);
    if (n < 2) return out;
    std::vector<double> dx(n - 1);
    for (size_t i = 0; i + 1 < n; ++i) dx[i] = x[i + 1] - x[i];
    bool uniform = true;
    for (size_t i = 1; i < dx.size(); ++i) uniform = uniform && dx[i] == dx[0];
    for (size_t i = 1; i + 1 < n; ++i) {
        if (uniform) {
            out[i] = (f[i + 1] - f[i - 1]) / (2.0 * dx[0]);
        } else {
            const double dx1 = dx[i - 1], dx2 = dx[i];
            const double a = -(dx2) / (dx1 * (dx1 + dx2));
            const double b = (dx2 - dx1) / (dx1 * dx2);
            const double c = dx1 / (dx2 * (dx1 + dx2));
            out[i] = a * f[i - 1] + b * f[i] + c * f[i + 1];
        }
    }
    out[0] = (f[1] - f[0]) / dx[0];
    out[n - 1] = (f[n - 1] - f[n - 2]) / dx[n - 2];
    return out;
}

// numpy.interp with the default left = fp[0], right = fp[-1] (numpy/_core/src/multiarray/compiled_base.c, arr_interp,
// lines 634-702, v2.4.6): below xp[0] the first value, at or above xp[-1] the last; j the last index with
// xp[j] <= x (NumPy's binary_search_with_guess, lines 471-500, gives the same j for an increasing xp); x equal to
// xp[j] returns fp[j] exactly (lines 684-687); otherwise slope (x - xp[j]) + fp[j], and if that is NaN (an infinite
// slope or value) the same from the right end, then fp[j] if both values are equal (lines 688-700). One difference:
// NumPy returns NaN for a NaN x (lines 669-672), where the first test below returns fp[0]; the callers pass no NaN.
std::vector<double> np_interp(const std::vector<double>& x, const std::vector<double>& xp,
                              const std::vector<double>& fp) {
    std::vector<double> out(x.size(), 0.0);
    const size_t m = xp.size();
    if (m == 0) return out;
    for (size_t i = 0; i < x.size(); ++i) {
        const double v = x[i];
        if (!(v >= xp[0])) {
            out[i] = fp[0];
            continue;
        }
        if (v >= xp[m - 1]) {
            out[i] = fp[m - 1];
            continue;
        }
        const size_t j = static_cast<size_t>(std::upper_bound(xp.begin(), xp.end(), v) - xp.begin()) - 1;
        if (v == xp[j]) {
            out[i] = fp[j];
            continue;
        }
        const double slope = (fp[j + 1] - fp[j]) / (xp[j + 1] - xp[j]);
        double r = slope * (v - xp[j]) + fp[j];
        if (std::isnan(r)) {
            r = slope * (v - xp[j + 1]) + fp[j + 1];
            if (std::isnan(r) && fp[j] == fp[j + 1]) r = fp[j];
        }
        out[i] = r;
    }
    return out;
}

// numpy.trapezoid(y, x) (numpy/lib/_function_base_impl.py, lines 5017-5042, v2.4.6): the terms
// (x[i] - x[i-1]) (y[i] + y[i-1]) / 2.0 as NumPy forms them (line 5036), summed in order. NumPy's .sum() adds them by
// pairwise summation with eight partial sums per block of up to 128 (numpy/_core/src/umath/loops_utils.h.src,
// pairwise_sum, lines 81-145), so for more than 7 terms the total can differ from this sequential sum in the last
// bits; the error of a sequential sum of n terms is bounded by about n eps times the sum of their magnitudes, which
// for the Filters page's 8191 terms is below 2e-12 of it, far below what the page shows.
double np_trapezoid(const std::vector<double>& y, const std::vector<double>& x) {
    double s = 0.0;
    for (size_t i = 1; i < y.size() && i < x.size(); ++i) s += (x[i] - x[i - 1]) * (y[i] + y[i - 1]) / 2.0;
    return s;
}
