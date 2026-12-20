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
cplx cdiv(cplx a, cplx b);

// ---- analog prototypes and transforms (scipy.signal._filter_design) -------------------------------------------------

Zpk buttap(int n);                    // Butterworth, cutoff 1 rad/s
bool besselap_mag(int n, Zpk* out);   // Bessel with norm="mag": -3 dB at 1 rad/s; false if the root finding fails
Zpk lp2lp_zpk(const Zpk& in, double wo);
Zpk lp2hp_zpk(const Zpk& in, double wo);
Zpk lp2bp_zpk(const Zpk& in, double wo, double bw);  // band-pass of centre wo and width bw (rad/s)
Zpk bilinear_zpk(const Zpk& in, double fs);
// zpk2sos for a digital filter, pairing "nearest" (SciPy's default): the poles closest to the unit circle last.
std::vector<Biquad> zpk2sos(const Zpk& in);

// scipy.signal.butter(n, fc, btype, fs=fs, output="zpk") and the same with norm="mag" for bessel: false for an order
// below 1 or a corner outside 0 < fc < fs / 2.
bool butter_zpk(int n, double fc, double fs, FilterBand band, Zpk* out);
bool bessel_zpk(int n, double fc, double fs, FilterBand band, Zpk* out);
bool butter_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out);
bool bessel_sos(int n, double fc, double fs, FilterBand band, std::vector<Biquad>* out);
// scipy.signal.bessel(n, wn, btype, analog=True, norm="mag", output="zpk"): wn in rad/s.
bool bessel_analog_zpk(int n, double wn, FilterBand band, Zpk* out);

// ---- responses ------------------------------------------------------------------------------------------------------

// scipy.signal.freqz(b, a, worN=f, fs=fs) at one frequency f (Hz): b and a hold nb and na coefficients of z^-k.
cplx freqz_at(const double* b, int nb, const double* a, int na, double f, double fs);
// scipy.signal.sosfreqz(sos, worN=f, fs=fs): the sections' responses multiplied, at n frequencies (Hz).
void sosfreqz(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, cplx* h);

// ---- filters ----------------------------------------------------------------------------------------------------------

// scipy.signal.lfilter(b, a, x) in the transposed direct form II, b and a normalised by a[0]; zi (max(na, nb) - 1
// values) is the initial state and receives the final one, or null for a start from rest.
bool lfilter(const double* b, int nb, const double* a, int na, const double* x, size_t n, double* y, double* zi);
// scipy.signal.lfilter_zi(b, a): the state of the steady state of a unit step (max(na, nb) - 1 values).
bool lfilter_zi(const double* b, int nb, const double* a, int na, std::vector<double>* zi);
// scipy.signal.sosfilt(sos, x, zi): the sections in turn, each in the transposed direct form II; zi (2 values per
// section) is the initial state and receives the final one, or null for a start from rest. y may equal x.
void sosfilt(const std::vector<Biquad>& sos, const double* x, size_t n, double* y, double* zi);
// scipy.signal.sosfilt_zi(sos): 2 values per section; sosfilt(sos, x, zi * x[0]) starts in the steady state of x[0].
void sosfilt_zi(const std::vector<Biquad>& sos, std::vector<double>* zi);

// ---- roots ------------------------------------------------------------------------------------------------------------

typedef double (*ScalarFunction)(double x, void* ctx);
enum BrentqStatus { BRENTQ_OK = 0, BRENTQ_SIGN = 1, BRENTQ_NOT_CONVERGED = 2 };
// scipy.optimize.brentq(f, a, b, xtol, rtol, maxiter) (SciPy's brentq.c): BRENTQ_SIGN where SciPy raises "f(a) and
// f(b) must have different signs", BRENTQ_NOT_CONVERGED where it raises for too many iterations (*root then holds the
// last estimate). SciPy's defaults: xtol 2e-12, rtol 4 eps, maxiter 100.
int brentq(ScalarFunction f, void* ctx, double a, double b, double xtol, double rtol, int maxiter, double* root);
constexpr double kBrentqXtol = 2e-12;
constexpr double kBrentqRtol = 8.881784197001252e-16;  // 4 times the machine epsilon
constexpr int kBrentqMaxiter = 100;

// numpy.roots: the roots of c[0] x^(n-1) + ... + c[n-1] (leading zeros dropped, trailing zeros give roots at 0, which
// come last). Degree 1 and 2 in closed form, higher degrees by Aberth-Ehrlich iterations polished by Newton steps; the
// order of the roots may differ from NumPy's (which takes the eigenvalues of the companion matrix).
std::vector<cplx> poly_roots(const std::vector<double>& c);

// ---- arrays ---------------------------------------------------------------------------------------------------------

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
