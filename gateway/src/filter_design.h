// Filter design and numerical helpers that replace the parts of SciPy and NumPy the gateway uses
// (notes/framework/framework_plan.md, Section 36.2): the analog Butterworth and Bessel prototypes, the bilinear
// transform and the zeros, poles and gain to second-order sections (scipy.signal.butter, bessel, zpk2sos), the
// responses (freqz, sosfreqz), the filters (sosfilt, sosfilt_zi, lfilter, lfilter_zi), Brent's root finder
// (scipy.optimize.brentq), polynomial roots (numpy.roots), and the array helpers the Filters page's plots use
// (numpy.linspace, logspace, geomspace, unwrap, gradient, interp, trapezoid).
//
// Each function follows the SciPy or NumPy function it names, step by step, so that the designs agree with the Python
// gateway's to rounding: the same pole order, the same pairing of poles and zeros into sections, the same section
// order. Plain functions on std::vector; no exceptions: a function that SciPy would make raise returns false.
//
// The counterparts named in the comments here and in filter_design.cpp were read at fixed versions, and line numbers
// refer to those files: SciPy at tag v1.18.1 (https://github.com/scipy/scipy/tree/v1.18.1, BSD-3-Clause licence),
// mainly scipy/signal/_filter_design.py, scipy/signal/_signaltools.py, scipy/signal/_lfilter.cc,
// scipy/signal/_polyutils.py, scipy/optimize/_zeros_py.py and scipy/optimize/Zeros/brentq.c; NumPy at tag v2.4.6
// (https://github.com/numpy/numpy/tree/v2.4.6, BSD-3-Clause licence), mainly numpy/_core/function_base.py,
// numpy/lib/_function_base_impl.py, numpy/polynomial/polynomial.py and the C loops of numpy/_core/src/umath. One
// function, lfilter_zi, follows the formula of SciPy 1.17 and earlier (quoted from tag v1.14.1), which SciPy 1.18
// replaced by an equivalent one; filter_design.cpp says where. "Agree to rounding" means the same operations in the
// same order wherever that order is visible in the counterpart's code; where NumPy runs a vectorised loop (a fused
// multiply-add in its SIMD complex product, its pairwise summation) the last bits can still differ, and the comments
// at the functions concerned say so.
#pragma once

#include <complex>
#include <cstddef>
#include <vector>

typedef std::complex<double> cplx;

// Zeros, poles and gain of a transfer function (SciPy's output="zpk").
struct Zpk {
    std::vector<cplx> z, p;
    double k;
};

// One second-order section as SciPy's output="sos" row: b0, b1, b2, a0, a1, a2 (a0 = 1 for a digital design).
struct Biquad {
    double c[6];
};

enum FilterBand { BAND_LOWPASS = 0, BAND_HIGHPASS = 1 };

// ---- complex arithmetic as NumPy does it ----------------------------------------------------------------------------

// a / b by Smith's method, as NumPy divides complex numbers (also when b is real: then a times 1 / b).
// The method divides numerator and denominator by the larger of |Re b| and |Im b|, so that |b|^2 is never formed and
// cannot overflow or underflow (M. Baudin and R. L. Smith, "A Robust Complex Division in Scilab", arXiv:1210.4539v2,
// 2012, https://arxiv.org/abs/1210.4539, Section 2.4 and Fig. 3 on p. 6). NumPy's loop (numpy/_core/src/umath/
// loops.c.src, CDOUBLE_divide, lines 2096-2126, v2.4.6) differs from that figure in one step that matters for the last
// bit: it forms scl = 1 / den once and multiplies by it instead of dividing by den twice. NumPy's scalars use the same
// loop (scalarmath.c.src, lines 440-449). A real divisor b is the complex b + 0i there, so the ratio is 0 and the
// result is a times 1 / b, which can differ from a / b in the last bit; filter_design.cpp, cdiv, gives the details.
cplx cdiv(cplx a, cplx b);

// ---- analog prototypes and transforms (scipy.signal._filter_design) -------------------------------------------------

// Each line names its SciPy counterpart in scipy/signal/_filter_design.py (v1.18.1): buttap lines 4652-4686,
// besselap lines 5261-5376, lp2lp_zpk 3013-3086, lp2hp_zpk 3089-3171, lp2bp_zpk 3174-3272, bilinear_zpk 2926-3010,
// zpk2sos 1487-1798.
Zpk buttap(int n);                    // Butterworth, cutoff 1 rad/s
// besselap_mag supports orders 0 to 16 only and returns false for any other: its polynomial helpers in
// filter_design.cpp hold the coefficients in a fixed array of 17 values (kBesselMaxOrder + 1), and bessel_zeros refuses
// a larger order before they are filled. The coefficients are exact in double precision up to order 9
// (filter_design.cpp, bessel_coeffs); every caller asks for order 8 at most.
bool besselap_mag(int n, Zpk* out);   // Bessel with norm="mag": -3 dB at 1 rad/s; false if the root finding fails
// The n zeros of the ordinary Bessel polynomial y_n, in the order besselap_mag takes them (its poles are their
// reciprocals), polished in double-double and with every conjugate pair exact; false for an order outside 1 to 16 or
// if the root finding fails. genfilter_design.cpp's besselap uses it too.
bool bessel_polynomial_zeros(int n, std::vector<cplx>* out);
Zpk lp2lp_zpk(const Zpk& in, double wo);
Zpk lp2hp_zpk(const Zpk& in, double wo);
Zpk lp2bp_zpk(const Zpk& in, double wo, double bw);  // band-pass of centre wo and width bw (rad/s)
Zpk bilinear_zpk(const Zpk& in, double fs);
// zpk2sos for a digital filter, pairing "nearest" (SciPy's default): the poles closest to the unit circle last.
// SciPy's docstring (lines 1519-1581) gives the rules: poles are taken from the one closest to the unit circle,
// each paired with its nearest zero, so that each section's peak gain stays small; the sections are filled from the
// last one backwards, so the poles nearest the unit circle, those with the highest Q, end up in the last sections.
std::vector<Biquad> zpk2sos(const Zpk& in);

// scipy.signal.butter(n, fc, btype, fs=fs, output="zpk") and the same with norm="mag" for bessel: false for an order
// below 1 or a corner outside 0 < fc < fs / 2. Both go through SciPy's iirfilter (lines 2664-2911): the corner is
// prewarped for the bilinear transform at the normalised rate 2 (lines 2863-2872), the prototype moved to it
// (lines 2876-2885) and mapped by bilinear_zpk (lines 2901-2903).
bool butter_zpk(int n, double fc, double fs, FilterBand band, Zpk* out);
bool bessel_zpk(int n, double fc, double fs, FilterBand band, Zpk* out);
bool butter_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out);
bool bessel_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out);
// scipy.signal.bessel(n, wn, btype, analog=True, norm="mag", output="zpk"): wn in rad/s.
bool bessel_analog_zpk(int n, double wn, FilterBand band, Zpk* out);

// ---- responses ------------------------------------------------------------------------------------------------------

// scipy.signal.freqz(b, a, worN=f, fs=fs) at one frequency f (Hz): b and a hold nb and na coefficients of z^-k.
// (SciPy's freqz, lines 558-567: w = 2 pi f / fs, then B(z) / A(z) at z^-1 = exp(-i w) by Horner's rule.)
cplx freqz_at(const double* b, int nb, const double* a, int na, double f, double fs);
// scipy.signal.sosfreqz(sos, worN=f, fs=fs): the sections' responses multiplied, at n frequencies (Hz).
// (sosfreqz is an alias of freqz_sos since SciPy 1.15, lines 970-981; freqz_sos multiplies the rows' freqz, 962-967.)
void sosfreqz(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, cplx* h);

// ---- filters ----------------------------------------------------------------------------------------------------------

// scipy.signal.lfilter(b, a, x) in the transposed direct form II, b and a normalised by a[0]; zi (max(na, nb) - 1
// values) is the initial state and receives the final one, or null for a start from rest.
// (SciPy's C kernel: scipy/signal/_lfilter.cc, filt, lines 529-580, v1.18.1. Unlike SciPy, which refuses a[0] = 0
// in the same file, lines 197-210, leading zeros of a are dropped first, as SciPy's lfilter_zi did up to 1.17.)
bool lfilter(const double* b, int nb, const double* a, int na, const double* x, size_t n, double* y, double* zi);
// scipy.signal.lfilter_zi(b, a): the state of the steady state of a unit step (max(na, nb) - 1 values).
bool lfilter_zi(const double* b, int nb, const double* a, int na, std::vector<double>* zi);
// scipy.signal.sosfilt(sos, x, zi): the sections in turn, each in the transposed direct form II; zi (2 values per
// section) is the initial state and receives the final one, or null for a start from rest. y may equal x.
// (SciPy's kernel: scipy/signal/_sosfilt.pyx, _sosfilt_float, lines 37-42, v1.18.1; a0 = 1 is assumed, as there.)
void sosfilt(const std::vector<Biquad>& sos, const double* x, size_t n, double* y, double* zi);
// scipy.signal.sosfilt_zi(sos): 2 values per section; sosfilt(sos, x, zi * x[0]) starts in the steady state of x[0].
// (SciPy's sosfilt_zi: scipy/signal/_signaltools.py, lines 4527-4539, v1.18.1.)
void sosfilt_zi(const std::vector<Biquad>& sos, std::vector<double>* zi);

// ---- roots ------------------------------------------------------------------------------------------------------------

typedef double (*ScalarFunction)(double x, void* ctx);
enum BrentqStatus { BRENTQ_OK = 0, BRENTQ_SIGN = 1, BRENTQ_NOT_CONVERGED = 2 };
// scipy.optimize.brentq(f, a, b, xtol, rtol, maxiter) (SciPy's brentq.c): BRENTQ_SIGN where SciPy raises "f(a) and
// f(b) must have different signs", BRENTQ_NOT_CONVERGED where it raises for too many iterations (*root then holds the
// last estimate). SciPy's defaults: xtol 2e-12, rtol 4 eps, maxiter 100.
// (scipy/optimize/Zeros/brentq.c, brentq, lines 36-130, v1.18.1; the defaults are _xtol, _rtol and _iter of
// scipy/optimize/_zeros_py.py, lines 9-11, used by brentq's signature, lines 724-726.)
int brentq(ScalarFunction f, void* ctx, double a, double b, double xtol, double rtol, int maxiter, double* root);
// SciPy's _xtol (_zeros_py.py, line 10).
constexpr double kBrentqXtol = 2e-12;
// SciPy's _rtol = 4 * np.finfo(float).eps (_zeros_py.py, line 11): eps = 2^-52 for IEEE 754 binary64, so
// 4 eps = 2^-50 = 8.881784197001252e-16 exactly (the literal is the shortest decimal that reads back as 2^-50).
constexpr double kBrentqRtol = 8.881784197001252e-16;  // 4 times the machine epsilon
// SciPy's _iter (_zeros_py.py, line 9).
constexpr int kBrentqMaxiter = 100;

// numpy.roots: the roots of c[0] x^(n-1) + ... + c[n-1] (leading zeros dropped, trailing zeros give roots at 0, which
// come last). Degree 1 and 2 in closed form, higher degrees by Aberth-Ehrlich iterations polished by Newton steps; the
// order of the roots may differ from NumPy's (which takes the eigenvalues of the companion matrix).
// (numpy/lib/_polynomial_impl.py, roots, lines 227-260, v2.4.6: the same stripping of zeros, then eigvals of the
// companion matrix. The values agree with NumPy's to rounding, not bit for bit. A caller that depends on the order,
// as calibration_calc.cpp does when it pairs the real roots two by two in the order given, gets this routine's order,
// which for degree 3 and above is that of the starting points on the circle, not NumPy's.)
std::vector<cplx> poly_roots(const std::vector<double>& c);

// ---- arrays ---------------------------------------------------------------------------------------------------------

// NumPy v2.4.6 counterparts: linspace, logspace and geomspace in numpy/_core/function_base.py (lines 123-188,
// 291-303 and 411-453); unwrap, gradient and trapezoid in numpy/lib/_function_base_impl.py (lines 1825-1852,
// 1003-1395 and 5017-5042); interp in numpy/_core/src/multiarray/compiled_base.c (arr_interp, lines 553-719);
// np.mod's float rule in numpy/_core/src/npymath/npy_math_internal.h.src (npy_divmod, lines 576-615).
std::vector<double> np_linspace(double start, double stop, int num);  // endpoint included
std::vector<double> np_logspace(double start, double stop, int num);  // 10 ** linspace
std::vector<double> np_geomspace(double start, double stop, int num);
std::vector<double> np_unwrap(const std::vector<double>& p);          // period 2 pi
// numpy.gradient(f, x): second order inside, first order at the ends.
std::vector<double> np_gradient(const std::vector<double>& f, const std::vector<double>& x);
// numpy.interp(x, xp, fp): xp increasing; the end values outside.
std::vector<double> np_interp(const std::vector<double>& x, const std::vector<double>& xp,
                              const std::vector<double>& fp);
double np_trapezoid(const std::vector<double>& y, const std::vector<double>& x);
double np_mod(double a, double b);  // Python's and NumPy's modulo: the sign of b
