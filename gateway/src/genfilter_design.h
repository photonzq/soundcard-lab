// The filter on each generator source: its design from the page's blocks and its response (a port of
// frontend/scm_client/genfilter.py; framework_plan.md, Section 31; interfaces.md, Section 25), with the parts of the
// input filter's design it uses (scm_client/input_filter.py: design_side, the Gaussian FIR, the step-invariant Bessel)
// and the replacements of SciPy they need (framework_plan.md, Table 72): the Butterworth and Bessel prototypes, the
// low-pass to high-pass and bilinear transforms, the pairing into second-order sections as scipy.signal.zpk2sos does
// it, Brent's method as scipy.optimize.brentq, the secant method of scipy.optimize.newton, and the roots of the
// sections' quadratics in the order numpy.roots gives them.
//
// A filter is an ordered list of blocks, each with `kind`, `bypass` and the kind's fields. The gateway designs it here
// at the output's sample rate and loads it into the engine as second-order sections in 64-bit float (rows b0 b1 b2
// 1 a1 a2, code 93), the last P of them a parallel group, and one linear-phase FIR (code 94); code 95 applies it. Kinds:
//
//   highpass, lowpass   The input filter's designs (input_filter.design_side): Butterworth, Bessel by the bilinear
//                       transform, the step-invariant Bessel (low-pass only; its terms form the parallel group, so one
//                       per filter) and the Gaussian FIR (low-pass only).
//   peaking, notch,     The second-order sections of R. Bristow-Johnson's Audio EQ Cookbook in their Q form,
//   lowshelf, highshelf alpha = sin(w0) / (2 Q), w0 = 2 pi f0 / fs, A = 10^(gain/40): the analog prototypes mapped by
//                       the bilinear transform prewarped to f0.
//                       (Source: "Audio EQ Cookbook", W3C Working Group Note of 8 June 2021, ed. R. Toy, adapted
//                       from R. Bristow-Johnson's Audio-EQ-Cookbook.txt, https://www.w3.org/TR/audio-eq-cookbook/
//                       (that version: NOTE-audio-eq-cookbook-20210608), Section 2: A, w0 and alpha (case Q), and the
//                       peakingEQ, notch, lowShelf and highShelf coefficients; genfilter_design.cpp, gfd_cookbook,
//                       has the mapping.)
//   graphic             Peaking sections at the base-10 centres of IEC 61260-1, f_m = 1000 Hz x 10^(3x / (10 b)), for
//                       b = 1 (x = -5..4, 31.6 Hz to 15.8 kHz) or b = 3 (x = -17..13, 20 Hz to 20 kHz), each with
//                       Q = sqrt(r) / (r - 1), r = 10^(3 / (10 b)) (plan, Eq. 93), so that neighbours cross where each
//                       is at half its gain in dB. A band at 0 dB adds no section; a band whose centre lies at or above
//                       0.45 fs is left out and named among the problems.
//                       (The base-10 centres f_m = f_r G^(x/b) with f_r = 1000 Hz and G = 10^(3/10) for odd b are
//                       Eqs. 1 and 2 of IEC 61260-1:2014 as python-acoustics numbers them, acoustics/standards/
//                       iec_61260_1_2014.py, OCTAVE_FREQUENCY_RATIO and exact_center_frequency, lines 46-74, tag
//                       v0.2.6, BSD-3-Clause licence; its band edges f_m G^(-+1/(2b)), Eqs. 4 and 5, lines 77-110,
//                       are the sqrt(r) of the Q above. The derivation of Q is in the plan, Section 31.5.)
//   response            A linear-phase FIR made as SciPy's firwin2 makes it with window "hann" and nfreqs = M/2 + 1, M
//                       the smallest power of two not below 4L: the wanted level, linear in dB against log frequency and
//                       held beyond the first and last points, sampled at k fs / M, shifted by (L - 1)/2, transformed
//                       back, cut to L taps and weighted by the symmetric Hann window (plan, Eqs. 94 and 95).
//                       (SciPy's firwin2, scipy/signal/_fir_filter_design.py, lines 747-772, tag v1.18.1: the mesh
//                       x = linspace(0, nyq, nfreqs), the shift exp(-i pi (L-1)/2 x / nyq), irfft, the first L values
//                       times the window. Unlike firwin2, which interpolates the gain linearly in frequency, the level
//                       is interpolated in dB against log frequency, so the steps are firwin2's but not its call;
//                       firwin2's own default nfreqs, 1 + 2^ceil(log2 L) (line 730), is finer here by a factor 2.)
//   coefficients        Coefficients designed by another tool at the output's rate (coeff_import.h; interfaces.md,
//                       Section 32): second-order sections, zeros, poles and gain paired into sections as
//                       scipy.signal.zpk2sos pairs them, or FIR taps of any length and shape.
//
// The sections are the blocks' sections in their order, then the parallel group; the FIR is the convolution of the
// FIR blocks' taps (the Gaussian low-pass, the responses and the imported taps). A symmetric or antisymmetric FIR has
// the constant delay (L - 1) / (2 fs); any other (linear_phase false) has none, and delay_ms is NaN (null in JSON). The
// limits are those of interfaces.md, Section 25.1: at most 48 sections, at most 8 of them parallel, at most 4095 taps
// (a response block's own taps odd, the rest any number); a design that exceeds one is refused with the block named. Noise, sweeps and the other kinds without a period take the
// filter in a streaming FIR of at most 1023 taps (streaming_ok).
#pragma once

#include <array>
#include <complex>
#include <cstdint>
#include <string>
#include <vector>

#include "coeff_import.h"
#include "yyjson.h"

typedef std::array<double, 6> GfRow;  // b0 b1 b2 1 a1 a2
typedef std::complex<double> GfComplex;

// The filter slots (interfaces.md, Section 25.1): tones 0 to 3, source numbers 0 to 7, the FRA's excitation.
constexpr int kGfdSlotCount = 13;
extern const char* const kGfdSlotNames[kGfdSlotCount];  // "tone0" .. "tone3", "source0" .. "source7", "fra"
int gfd_slot_index(const std::string& slot);              // the engine's filter slot, -1 for no slot

// The limits of interfaces.md, Section 25.1 (48 sections, at most 8 of them parallel, 4095 taps; design choices of
// the contract), the streaming kinds' 1023 taps (Section 25.2; plan Section 31.4, Eq. 92: at most
// (5 x 48 + 1023) x 192 000 = 2.42e8 multiply-adds per second in the render thread, where 4095 taps would cost 3.4
// times as much), and the eight taps that one code 94 carries (interfaces.md, Section 25.3, args[0..7]).
constexpr int kGfdMaxSections = 48;
constexpr int kGfdMaxParallel = 8;
constexpr int kGfdMaxTaps = 4095;
constexpr int kGfdMaxStreamingTaps = 1023;
constexpr int kGfdTapsPerCommand = 8;

// One block as stored (genfilter.normalize): its kind, bypass and the kind's fields, numbers as numbers.
struct GfBlock {
    std::string kind;
    bool bypass;
    std::string type;  // highpass, lowpass
    int64_t order;
    double corner_hz;
    double freq_hz, q, gain_db;  // the cookbook kinds; a notch has no gain (has_gain false)
    bool has_gain;
    int64_t bands_per_octave;  // graphic
    std::vector<double> gains_db;
    std::vector<std::array<double, 2>> points;  // response: [f, dB]
    int64_t taps;
    CoeffSet coeffs;  // coefficients (plan Section 64)
};

// A design (genfilter.design): ok, the problems (a refusal's reason first), the summary, the blocks as stored, the
// serial rows and their blocks, the parallel rows and their block (-1 for none), the FIR's taps and what they make.
struct GfDesign {
    bool ok;
    std::vector<std::string> problems;
    std::string summary;
    std::vector<GfBlock> blocks;
    double fs;
    std::vector<GfRow> sos, par;
    std::vector<double> taps;
    int sections, parallel, length;
    bool linear_phase;  // no FIR, or a symmetric or antisymmetric one
    double delay_ms;    // the FIR's constant delay; NaN when it is not linear phase
    bool streaming_ok;
    std::vector<int> sos_block;
    int par_block;
};

// The blocks of a page's message (any JSON value) as stored; false with the reason (naming the block) if they are not
// a list, a kind is unknown or a field is no number.
bool gfd_normalize(yyjson_val* blocks, std::vector<GfBlock>* out, std::string* why);
// The design of a page's blocks (normalized first), or of blocks as stored.
void gfd_design_json(yyjson_val* blocks, double fs, GfDesign* out);
void gfd_design(const std::vector<GfBlock>& blocks, double fs, GfDesign* out);
// The blocks as stored, as JSON (the state's generator.filters[slot].blocks).
yyjson_mut_val* gfd_blocks_json(yyjson_mut_doc* d, const std::vector<GfBlock>& blocks);
bool gfd_blocks_equal(const std::vector<GfBlock>& a, const std::vector<GfBlock>& b);

// Whether a design filters at all: it has a section or a tap.
bool gfd_active(const GfDesign& d);
// The sections as the engine takes them (code 93): b0, b1, b2, a1, a2, the serial ones first, the parallel group last.
std::vector<std::array<double, 5>> gfd_rows(const GfDesign& d);
// The FIR's taps in groups of eight for code 94: the index of the first and eight values, zeros past the end.
struct GfTapGroup {
    int first;
    std::array<double, 8> taps;
};
std::vector<GfTapGroup> gfd_tap_groups(const GfDesign& d);

// The complex response H(f) of a design at the frequencies f in Hz.
std::vector<GfComplex> gfd_response(const GfDesign& d, const std::vector<double>& f);

// The plots of a view (genfilter.plots): f, mag_db, phase_deg, gd_ms on a log grid from 10 Hz to 0.45 fs, each value
// rounded to six significant digits, NaN for a value that is not finite (null in JSON).
// (The grid of 600 points and its span are the contract's, interfaces.md, Section 25.4; design choices.)
struct GfPlots {
    std::vector<double> f, mag_db, phase_deg, gd_ms;
};
void gfd_plots(const GfDesign& d, GfPlots* out, int points = 600);

// The poles and zeros for the editor's map (genfilter.roots; framework_plan.md, Section 32.6).
struct GfRootGroup {
    double f;
    double q;  // NaN for none
    bool real;
    int n;
};
struct GfBlockRoots {
    int block;
    std::string kind;
    std::vector<GfRootGroup> poles, zeros;
};
struct GfRoots {
    std::vector<std::array<double, 3>> poles, zeros;  // re, im, block
    int fir_zeros;
    bool parallel_zeros;
    std::vector<GfBlockRoots> blocks;
};
void gfd_roots(const GfDesign& d, GfRoots* out);
yyjson_mut_val* gfd_roots_json(yyjson_mut_doc* d, const GfRoots& r);
yyjson_mut_val* gfd_plots_into(yyjson_mut_doc* d, yyjson_mut_val* obj, const GfPlots& p);

// ---- the building blocks, also for checks and other parts ---------------------------------------------------------------

// One section of the Audio EQ Cookbook (Q form) for kind peaking, notch, lowshelf or highshelf, normalised to a0 = 1.
GfRow gfd_cookbook(const char* kind, double f0, double q, double gain_db, double fs);
// The base-10 centres of IEC 61260-1 for b bands per octave (1 or 3), and Q of plan Eq. 93.
std::vector<double> gfd_graphic_centres(int b, double* ratio);
double gfd_graphic_q(int b);
// The FIR of a `response` block (plan, Eq. 94).
std::vector<double> gfd_response_fir(const std::vector<std::array<double, 2>>& points, int taps, double fs);

// The input filter's side designs (input_filter.design_side): chained sections, the Gaussian width (0 for none) and the
// step-invariant Bessel's parallel sections; false with the problem if the side cannot be made. side is "highpass" or
// "lowpass", type one of butterworth, bessel, bessel_step, gaussian.
bool gfd_design_side(const char* side, const std::string& type, int64_t order, double corner_hz, double fs,
                     std::vector<GfRow>* sos, double* sigma, std::vector<GfRow>* par, std::string* why);
std::vector<double> gfd_gaussian_taps(double sigma);  // input_filter.gaussian_taps
double gfd_gaussian_sigma(double fc, double fs);     // input_filter.gaussian_sigma; NaN for none
double gfd_max_pole(const std::vector<GfRow>& rows);  // input_filter._max_pole

// SciPy's analog prototypes and designs, in zeros, poles and gain.
// (scipy/signal/_filter_design.py at tag v1.18.1: buttap lines 4652-4686, besselap lines 5261-5376; the same
// algorithms as filter_design.cpp's buttap and besselap_mag, which give the derivations, written a second time here
// in NumPy's order of operations; the Bessel polynomial's zeros themselves are filter_design.cpp's,
// bessel_polynomial_zeros, as genfilter_design.cpp says above gfd_besselap_mag.)
void gfd_buttap(int n, std::vector<GfComplex>* p);
void gfd_besselap_mag(int n, std::vector<GfComplex>* p, double* k);
// scipy.signal.butter / bessel(norm="mag") of a digital low-pass or high-pass at fc (Hz), output="sos".
std::vector<GfRow> gfd_iir_sos(bool bessel, bool highpass, int order, double fc, double fs);
// scipy.signal.zpk2sos with pairing "nearest" (digital).
std::vector<GfRow> gfd_zpk2sos(const std::vector<GfComplex>& z, const std::vector<GfComplex>& p, double k);
// The step-invariant Bessel low-pass of analog corner fa as parallel rows (input_filter.step_invariant_bessel).
std::vector<GfRow> gfd_step_invariant_bessel(int order, double fa, double fs);

// scipy.optimize.brentq (xtol, rtol 4 eps, 100 iterations); false where f(a) and f(b) have the same sign.
// (scipy/optimize/Zeros/brentq.c, lines 36-130, and the defaults of scipy/optimize/_zeros_py.py, lines 9-11, tag
// v1.18.1; the same port as filter_design.cpp's brentq, whose comments explain the steps. Where SciPy raises for too
// many iterations this returns true with the last estimate.)
typedef double (*GfdFunc)(double x, void* data);
bool gfd_brentq(GfdFunc f, void* data, double a, double b, double xtol, double* root);
// The roots of c0 x^2 + c1 x + c2 (or c0 x + c1 for n = 2 coefficients) in numpy.roots' order (leading and trailing
// zeros stripped as numpy.roots strips them, the zeros at 0 last).
// (numpy/lib/_polynomial_impl.py, roots, lines 227-260, tag v2.4.6; for degree 2 the eigenvalues of the 2 x 2
// companion matrix as LAPACK's dlanv2 orders them, genfilter_design.cpp, dlanv2. Degree 3 and above return nothing
// but the trailing zeros: no caller needs them.)
std::vector<GfComplex> gfd_poly_roots(const double* c, int n);

// Python's float formats: f"{v:.{p}g}" and the genfilter's frequency and gain texts.
// (C's %.*g and Python's "g" format follow the same rule, exponent notation when the decimal exponent X is below -4 or
// at least the precision P; CPython v3.13.0, Python/pystrtod.c, format_float_short, lines 1086-1089, with
// decpt = X + 1. Both write the exponent with a sign and at least two digits, CPython by "%+.02d", line 1204.)
std::string gfd_fmt_g(double v, int precision = 6);
std::string gfd_hz(double f);  // genfilter._hz
