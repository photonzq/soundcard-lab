// The replacements of SciPy's filter design and of the NumPy helpers the gateway uses (filter_design.h). Each function
// follows the SciPy 1.18 or NumPy 2 code of the same name; the comments name the steps where the order of operations
// decides which pole goes into which section.
#include "filter_design.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

static const double kPi = 3.14159265358979323846;
static const double kEps = 2.220446049250313e-16;

// ---- complex arithmetic -------------------------------------------------------------------------------------------------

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
    cplx out(1.0, 0.0);
    for (const cplx& x : v) out = cmul(out, negate ? -x : offset - x);
    return out;
}

// ---- analog prototypes ------------------------------------------------------------------------------------------------

Zpk buttap(int n) {
    // p = -exp(1j * pi * m / (2 N)) for m = -N+1, -N+3, ..., N-1; the middle one is exactly -1.
    Zpk out;
    out.k = 1.0;
    for (int m = -n + 1; m < n; m += 2) {
        const double th = kPi * m / (2.0 * n);
        out.p.push_back(cplx(-std::cos(th), -std::sin(th)));
    }
    return out;
}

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
static void bessel_coeffs(int n, double* c) {
    for (int j = 0; j <= n; ++j) {
        double v = 1.0;
        for (int m = n - j + 1; m <= n + j; ++m) v *= m;  // (n + j)! / (n - j)!
        for (int m = 2; m <= j; ++m) v /= m;              // / j! (each quotient is a whole number)
        c[j] = v / std::ldexp(1.0, j);                    // / 2^j (exact: the result is a whole number)
    }
}

// y_n and its derivative at a complex x, in double precision (for the Aberth iterations).
static void bessel_y(int n, cplx x, cplx* f, cplx* fp) {
    double c[17] = {};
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
//   1955-1988, 2005, doi:10.1137/030601818), line for line QD's `two_sum` in include/qd/inline.h.
// - dd_mul: the error-free product with a fused multiply-add, std::fma(a.hi, b, -a.hi*b) being the exact rounding
//   error of a.hi * b (TwoProductFMA, Algorithm 3.5 of Ogita, Rump & Oishi 2005; QD's `two_prod` in inline.h when
//   QD_FMS is defined), then QD's dd_real * double of include/qd/dd_inline.h. T. J. Dekker, "A Floating-Point Technique
//   for Extending the Available Precision", Numer. Math. 18(3), 224-242, 1971, doi:10.1007/BF01397083, obtains the same
//   error without an FMA by splitting each factor (QD's `two_prod` otherwise).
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
    double c[17] = {};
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
    std::vector<cplx> x = campos_zeros(n);
    const size_t N = x.size();
    // Aberth-Ehrlich simultaneous root-finding iteration (O. Aberth, "Iteration Methods for Finding all Zeros of a
    // Polynomial Simultaneously", Math. Comp. 27(122), 339-344, 1973, doi:10.1090/S0025-5718-1973-0329236-7; L. W.
    // Ehrlich, "A Modified Newton Method for Polynomials", Commun. ACM 10(2), 107-108, 1967,
    // doi:10.1145/363067.363115),
    // ported from SciPy `scipy.signal._filter_design._aberth`
    // (https://github.com/scipy/scipy/blob/main/scipy/signal/_filter_design.py): Newton steps alpha_k = -y/y' corrected
    // by the repulsion beta_k = sum_{j != k} 1 / (x_k - x_j) of the other estimates, x_k += alpha_k / (1 + alpha_k
    // beta_k), cubically convergent for simple zeros, until every Newton step |alpha_k| <= 1e-15 or 50 iterations.
    // Two differences from SciPy: SciPy iterates on exp(1/x) K_{n+1/2}(1/x), which has the same zeros, and raises an
    // error after 50 iterations; here y_n itself is used, and the double-double Newton polish below settles the last
    // steps that the polynomial's rounding keeps just above 1e-15.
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
    std::vector<cplx> y(N);
    for (size_t k = 0; k < N; ++k) {
        const cplx a = x[k], b = std::conj(x[N - 1 - k]);
        y[k] = cplx((a.real() + b.real()) / 2.0, (a.imag() + b.imag()) / 2.0);
    }
    *out = y;
    return true;
}

bool besselap_mag(int n, Zpk* out) {
    out->z.clear();
    out->p.clear();
    out->k = 1.0;
    if (n < 0) return false;
    if (n == 0) return true;
    std::vector<cplx> x;
    if (!bessel_zeros(n, &x)) return false;
    std::vector<cplx> p(x.size());
    for (size_t i = 0; i < x.size(); ++i) p[i] = cdiv(cplx(1.0, 0.0), x[i]);  // the reverse Bessel polynomial's roots
    // a_last = (2N)! / N! / 2^N, the delay-normalised gain
    double a_last = 1.0;
    for (int m = n + 1; m <= 2 * n; ++m) a_last *= m;
    a_last /= std::ldexp(1.0, n);
    // _norm_factor: the frequency where |k / prod(jw - p)| = 1 / sqrt(2), by the secant method of
    // scipy.optimize.newton (x0 = 1.5, tol 1.48e-8, at most 50 iterations).
    const double target = 1.0 / std::sqrt(2.0);
    auto cutoff = [&](double w) {
        cplx d(1.0, 0.0);
        for (const cplx& pi : p) d = cmul(d, cplx(0.0, w) - pi);
        return cabs(cdiv(cplx(a_last, 0.0), d)) - target;
    };
    double p0 = 1.5;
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
        double pnew;
        if (std::fabs(q1) > std::fabs(q0))
            pnew = (-q0 / q1 * p1 + p0) / (1.0 - q0 / q1);
        else
            pnew = (-q1 / q0 * p0 + p1) / (1.0 - q1 / q0);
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

Zpk lp2lp_zpk(const Zpk& in, double wo) {
    Zpk out;
    for (const cplx& z : in.z) out.z.push_back(cmul(cplx(wo, 0.0), z));
    for (const cplx& p : in.p) out.p.push_back(cmul(cplx(wo, 0.0), p));
    const int degree = static_cast<int>(in.p.size()) - static_cast<int>(in.z.size());
    out.k = in.k * std::pow(wo, static_cast<double>(degree));
    return out;
}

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
    std::vector<cplx> z = in.z, p = in.p;
    std::vector<Biquad> sos;
    if (z.empty() && p.empty()) {
        Biquad s = {{in.k, 0.0, 0.0, 1.0, 0.0, 0.0}};
        sos.push_back(s);
        return sos;
    }
    // pairing "nearest": as many zeros as poles, and an even count
    while (p.size() < z.size()) p.push_back(cplx(0.0, 0.0));
    while (z.size() < p.size()) z.push_back(cplx(0.0, 0.0));
    const size_t n_sections = (std::max(p.size(), z.size()) + 1) / 2;
    if (p.size() % 2 == 1) {
        p.push_back(cplx(0.0, 0.0));
        z.push_back(cplx(0.0, 0.0));
    }
    // one of each conjugate pair, then the real ones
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
    for (size_t si = n_sections; si-- > 0;) {
        size_t i1 = idx_worst(p);
        const cplx p1 = p[i1];
        p.erase(p.begin() + static_cast<std::ptrdiff_t>(i1));
        if (is_real(p1) && count_real(p) == 0) {
            // the last remaining real pole, with the nearest real zero and a pole and a zero at the origin
            const size_t iz = nearest_idx(z, p1, W_REAL);
            const cplx z1 = z[iz];
            z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz));
            sos[si] = single_zpksos({z1, cplx(0.0, 0.0)}, {p1, cplx(0.0, 0.0)});
        } else if (p.size() + 1 == z.size() && !is_real(p1) && count_real(p) == 1 && count_real(z) == 1) {
            // one real pole and one real zero are left: this pair must take a complex zero
            const size_t iz = nearest_idx(z, p1, W_COMPLEX);
            const cplx z1 = z[iz];
            z.erase(z.begin() + static_cast<std::ptrdiff_t>(iz));
            sos[si] = single_zpksos({z1, std::conj(z1)}, {p1, std::conj(p1)});
        } else {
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
    return sos;
}

// ---- digital designs (scipy.signal.iirfilter) ---------------------------------------------------------------------------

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

bool bessel_analog_zpk(int n, double wn, FilterBand band, Zpk* out) {
    if (n < 1 || !(wn > 0.0)) return false;
    Zpk proto;
    if (!besselap_mag(n, &proto)) return false;
    *out = band == BAND_LOWPASS ? lp2lp_zpk(proto, wn) : lp2hp_zpk(proto, wn);
    return true;
}

// ---- responses ------------------------------------------------------------------------------------------------------------

cplx freqz_at(const double* b, int nb, const double* a, int na, double f, double fs) {
    const double w = 2.0 * kPi * f / fs;
    const cplx zm1(std::cos(w), -std::sin(w));  // exp(-1j w)
    // NumPy's polyval in z^-1 (Horner), numerator over denominator
    cplx num(b[nb - 1], 0.0), den(a[na - 1], 0.0);
    for (int i = 2; i <= nb; ++i) num = cplx(b[nb - i], 0.0) + cmul(num, zm1);
    for (int i = 2; i <= na; ++i) den = cplx(a[na - i], 0.0) + cmul(den, zm1);
    return cdiv(num, den);
}

void sosfreqz(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, cplx* h) {
    for (size_t i = 0; i < n; ++i) {
        cplx v(1.0, 0.0);
        for (const Biquad& s : sos) v = cmul(v, freqz_at(s.c, 3, s.c + 3, 3, f[i], fs));
        h[i] = v;
    }
}

// ---- filters --------------------------------------------------------------------------------------------------------------

// b and a normalised by a[0] (leading zeros of a dropped) and padded to one length.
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
            if (xpre == xblk) {
                stry = -fcur * (xcur - xpre) / (fcur - fpre);  // interpolate
            } else {
                const double dpre = (fpre - fcur) / (xpre - xcur);  // extrapolate
                const double dblk = (fblk - fcur) / (xblk - xcur);
                stry = -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre));
            }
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
        std::vector<double> a(c.size());
        for (size_t i = 0; i < c.size(); ++i) a[i] = c[i] / c[0];
        double r = 0.0;
        for (size_t k = 1; k <= deg; ++k) r = std::max(r, std::pow(std::fabs(a[k]), 1.0 / k));
        if (!(r > 0.0)) r = 1.0;
        std::vector<cplx> z(deg);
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

std::vector<double> np_logspace(double start, double stop, int num) {
    std::vector<double> y = np_linspace(start, stop, num);
    for (double& v : y) v = std::pow(10.0, v);
    return y;
}

std::vector<double> np_geomspace(double start, double stop, int num) {
    std::vector<double> y = np_logspace(std::log10(start), std::log10(stop), num);
    if (num > 0) y[0] = start;
    if (num > 1) y[num - 1] = stop;
    return y;
}

double np_mod(double a, double b) {
    double m = std::fmod(a, b);
    if (m != 0.0) {
        if ((b < 0) != (m < 0)) m += b;
    } else {
        m = std::copysign(0.0, b);
    }
    return m;
}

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

double np_trapezoid(const std::vector<double>& y, const std::vector<double>& x) {
    double s = 0.0;
    for (size_t i = 1; i < y.size() && i < x.size(); ++i) s += (x[i] - x[i - 1]) * (y[i] + y[i - 1]) / 2.0;
    return s;
}
