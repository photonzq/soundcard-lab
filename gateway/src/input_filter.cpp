// The input filter (framework_plan.md, Section 27; interfaces.md, Section 20): a port of
// frontend/scm_client/input_filter.py (the design and the response) and of the input filter's part of
// frontend/gateway.py (_filter_channels, _filter_fs, _filter_apply, _filter_load_channel, _filter_reload_all,
// _filter_reapply, _filter_message, _send_filter_view, _build_filter_view, _read_filter_slot, _filter_state,
// _filter_correction, _filter_ratio).
//
// The gateway designs every filter here and loads it into the engine as second-order sections in 64-bit float (codes
// 90 and 91); the engine runs them in the transposed direct form II and, for the Gaussian low-pass, makes the FIR's
// taps from its width (engine/src/input_filter.cpp, filter_gaussian_taps, which filter_gaussian_taps below copies).
// Types:
//
//   butterworth   SciPy's butter: the bilinear transform prewarped to the corner (-3 dB at the corner).
//   bessel        SciPy's bessel with norm="mag" (-3 dB at the corner), by the same transform: it imitates the analog
//                 Bessel's magnitude, but near f_s/4 its step overshoots far more than the analog filter's (Section
//                 27.3).
//   bessel_step   Low-pass only: the analog Bessel made step-invariant, so that its step response equals the analog
//                 Bessel's at every sample, with the analog corner chosen so that the sampled filter is -3 dB at the
//                 corner. It is built as a sum of first- and second-order terms straight from the analog poles p_i
//                 and residues r_i, H(z) = sum_i (r_i / p_i) expm1(p_i T) z^-1 / (1 - exp(p_i T) z^-1), which the
//                 engine runs as a parallel group of sections: no zeros are computed, since for a corner far below the
//                 sample rate they are lost to cancellation in 64-bit arithmetic. Its stopband is as gentle as the
//                 analog filter's.
//   gaussian      Low-pass only: a Gaussian linear-phase FIR, taps exp(-k^2 / (2 sigma^2)) for |k| <= ceil(4 sigma),
//                 sigma chosen for -3 dB at the corner; no overshoot, a constant delay of ceil(4 sigma) frames.
//
// The limits are the user's (Section 27.10): corners from 0.1 Hz to 0.45 f_s, orders 1 to 8, the low-pass above the
// high-pass, and at most 255 FIR taps.
//
// Sources of the designs: butter and bessel are SciPy's (scipy/signal/_filter_design.py at tag v1.18.1, iirfilter,
// lines 2664-2911, with buttap and besselap), rebuilt in filter_design.cpp with the derivations; the step-invariant
// Bessel is the zero-order-hold equivalent derived at genfilter_design.cpp, gfd_step_invariant_bessel (the transform
// scipy.signal.cont2discrete(method="zoh") computes in state space); the Gaussian's width follows from the continuous
// Gaussian's response exp(-2 pi^2 sigma^2 (f/fs)^2) (filter_gaussian_sigma below). Line numbers of SciPy and NumPy
// below refer to SciPy v1.18.1 and NumPy v2.4.6.
//
// The imported part (framework_plan.md, Section 64) holds coefficients designed elsewhere at the input's rate
// (coeff_import.h): its sections follow the sides' in the chain, and its taps, with the Gaussian's convolved in when
// both are on, go to the engine tap by tap (code 98) in place of the Gaussian's width.
#include "input_filter.h"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <set>

#include "fft.h"
#include "gw.h"
#include "modules.h"
#include "processing.h"
// The engine's header of the same name, for the filter slot's columns and the engine's limits (this folder's
// input_filter.h is the gateway's).
#include "../../engine/src/input_filter.h"

static_assert(kFilterMaxSectionsDesign == static_cast<int>(kFilterMaxSections), "the engine's section count");
static_assert(kFilterMaxTapsDesign == static_cast<int>(kFilterMaxTaps), "the engine's tap count");

static const double kPi = 3.14159265358979323846;

// ---- settings -----------------------------------------------------------------------------------------------------------

static const char* const kTypeKeys[] = {"butterworth", "bessel", "bessel_step", "gaussian"};
static const char* const kTypeNames[] = {"Butterworth", "Bessel (bilinear)", "Bessel (step-invariant)", "Gaussian FIR"};
static const char* const kHighpassTypes[] = {"butterworth", "bessel"};
static const char* const kLowpassTypes[] = {"butterworth", "bessel", "bessel_step", "gaussian"};

static const char* type_name(const std::string& t) {
    for (int i = 0; i < 4; ++i)
        if (t == kTypeKeys[i]) return kTypeNames[i];
    return "";
}

// The defaults are input_filter.py's, design choices: both sides off, a fourth-order Butterworth high-pass at 20 Hz
// and an eighth-order Butterworth low-pass at 20 kHz, the audio band of plan Section 27.3, Figure 52.
FilterCfg filter_default_cfg() {
    FilterCfg c;
    c.highpass = {false, "butterworth", 4, 20.0};
    c.lowpass = {false, "butterworth", 8, 20000.0};
    c.imported = {false, coeff_default(0.0), ""};
    return c;
}

bool filter_cfg_on(const FilterCfg& c) { return c.highpass.on || c.lowpass.on || c.imported.on; }

static bool same_double(double a, double b) {
    // as json.dumps(cfg, sort_keys=True) tells settings apart: equal values with equal signs, NaN like NaN
    if (std::isnan(a) || std::isnan(b)) return std::isnan(a) && std::isnan(b);
    return a == b && std::signbit(a) == std::signbit(b);
}

bool operator==(const FilterSide& a, const FilterSide& b) {
    return a.on == b.on && a.type == b.type && a.order == b.order && same_double(a.corner_hz, b.corner_hz);
}

bool operator==(const FilterCfg& a, const FilterCfg& b) {
    return a.highpass == b.highpass && a.lowpass == b.lowpass && a.imported.on == b.imported.on &&
           coeff_equal(a.imported.coeffs, b.imported.coeffs) && a.imported.error == b.imported.error;
}

// Python's truth value of a JSON value.
static bool vtruth(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return false;
    if (yyjson_is_bool(v)) return yyjson_get_bool(v);
    if (yyjson_is_num(v)) return yyjson_get_num(v) != 0.0;
    if (yyjson_is_str(v)) return yyjson_get_len(v) > 0;
    if (yyjson_is_arr(v)) return yyjson_arr_size(v) > 0;
    if (yyjson_is_obj(v)) return yyjson_obj_size(v) > 0;
    return false;
}

static const char* py_type_name(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "NoneType";
    if (yyjson_is_bool(v)) return "bool";
    if (yyjson_is_int(v)) return "int";
    if (yyjson_is_real(v)) return "float";
    if (yyjson_is_str(v)) return "str";
    if (yyjson_is_arr(v)) return "list";
    return "dict";
}

static std::string strip_ws(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && std::strchr(" \t\n\r\f\v", s[a]) != nullptr) ++a;
    while (b > a && std::strchr(" \t\n\r\f\v", s[b - 1]) != nullptr) --b;
    return s.substr(a, b - a);
}

static int64_t clamp_i64(double x) {
    // whole numbers beyond int64 are kept at its edge (an order that large is refused either way)
    // (9.2e18 is a design choice just below INT64_MAX = 9.223e18, so that the cast cannot overflow.)
    const int64_t edge = 9200000000000000000LL;
    if (x > 9.2e18) return edge;
    if (x < -9.2e18) return -edge;
    return static_cast<int64_t>(x);
}

// Python's int(text) in base 10: an optional sign, digits with single underscores between them, spaces around.
// (The underscore rule is PEP 515's, https://peps.python.org/pep-0515/, sections "Literal Grammar" and "Constructors".
// The digits are accumulated in a double, exact up to 2^53, which covers every value that the callers do not refuse.)
static bool py_int_text(const std::string& text, int64_t* out) {
    const std::string s = strip_ws(text);
    size_t i = 0;
    bool neg = false;
    if (i < s.size() && (s[i] == '+' || s[i] == '-')) neg = s[i++] == '-';
    if (i >= s.size()) return false;
    double acc = 0.0;
    bool prev_digit = false;
    for (; i < s.size(); ++i) {
        const char ch = s[i];
        if (ch >= '0' && ch <= '9') {
            acc = acc * 10.0 + (ch - '0');
            prev_digit = true;
        } else if (ch == '_' && prev_digit && i + 1 < s.size() && s[i + 1] >= '0' && s[i + 1] <= '9') {
            prev_digit = false;
        } else {
            return false;
        }
    }
    *out = clamp_i64(neg ? -acc : acc);
    return true;
}

// Python's int(v) of a JSON value; false with the exception's type and text.
static bool py_int(yyjson_val* v, int64_t* out, std::string* etype, std::string* etext) {
    if (v != nullptr && yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1 : 0;
        return true;
    }
    if (v != nullptr && yyjson_is_sint(v)) {
        *out = yyjson_get_sint(v);
        return true;
    }
    if (v != nullptr && yyjson_is_uint(v)) {
        *out = clamp_i64(static_cast<double>(yyjson_get_uint(v)));
        return true;
    }
    if (v != nullptr && yyjson_is_real(v)) {
        const double x = yyjson_get_real(v);
        if (std::isnan(x)) {
            *etype = "ValueError";
            *etext = "cannot convert float NaN to integer";
            return false;
        }
        if (std::isinf(x)) {
            *etype = "OverflowError";
            *etext = "cannot convert float infinity to integer";
            return false;
        }
        *out = clamp_i64(std::trunc(x));
        return true;
    }
    if (v != nullptr && yyjson_is_str(v)) {
        const std::string s(yyjson_get_str(v), yyjson_get_len(v));
        if (py_int_text(s, out)) return true;
        *etype = "ValueError";
        *etext = "invalid literal for int() with base 10: '" + s + "'";
        return false;
    }
    *etype = "TypeError";
    *etext = std::string("int() argument must be a string, a bytes-like object or a real number, not '") +
             py_type_name(v) + "'";
    return false;
}

// Python's float(v) of a JSON value.
static bool py_float(yyjson_val* v, double* out) {
    if (v != nullptr && yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1.0 : 0.0;
        return true;
    }
    if (v != nullptr && yyjson_is_num(v)) {
        *out = yyjson_get_num(v);
        return true;
    }
    if (v != nullptr && yyjson_is_str(v)) {
        const std::string s = strip_ws(std::string(yyjson_get_str(v), yyjson_get_len(v)));
        std::string t;
        for (size_t i = 0; i < s.size(); ++i) {  // single underscores between digits, as Python allows
            if (s[i] == '_' && i > 0 && i + 1 < s.size() && std::isdigit(static_cast<unsigned char>(s[i - 1])) &&
                std::isdigit(static_cast<unsigned char>(s[i + 1])))
                continue;
            t += s[i];
        }
        // strtod also reads hexadecimal floats ("0x1p3"), which Python's float() refuses, so any x is refused here.
        if (t.empty() || t.find_first_of("xX") != std::string::npos) return false;
        char* end = nullptr;
        const double x = std::strtod(t.c_str(), &end);
        if (end == t.c_str() || *end != 0) return false;
        *out = x;
        return true;
    }
    return false;
}

static void side_from(yyjson_val* s, const char* const* types, int ntypes, FilterSide* d) {
    if (s == nullptr || !yyjson_is_obj(s)) return;  // (cfg or {}).get(side) or {}
    yyjson_val* on = yyjson_obj_get(s, "on");
    if (on != nullptr) d->on = vtruth(on);
    yyjson_val* ty = yyjson_obj_get(s, "type");
    if (ty != nullptr && yyjson_is_str(ty))
        for (int i = 0; i < ntypes; ++i)
            if (std::strcmp(yyjson_get_str(ty), types[i]) == 0) d->type = types[i];
    // one try block, as in input_filter.py: a bad order leaves the corner as it was
    yyjson_val* order = yyjson_obj_get(s, "order");
    if (order != nullptr) {
        int64_t o;
        std::string et, ex;
        if (!py_int(order, &o, &et, &ex)) return;
        d->order = o;
    }
    yyjson_val* corner = yyjson_obj_get(s, "corner_hz");
    if (corner != nullptr) {
        double c;
        if (!py_float(corner, &c)) return;
        d->corner_hz = c;
    }
}

FilterCfg filter_normalize(yyjson_val* cfg) {
    FilterCfg c = filter_default_cfg();
    if (cfg != nullptr && yyjson_is_obj(cfg)) {
        side_from(yyjson_obj_get(cfg, "highpass"), kHighpassTypes, 2, &c.highpass);
        side_from(yyjson_obj_get(cfg, "lowpass"), kLowpassTypes, 4, &c.lowpass);
        yyjson_val* im = yyjson_obj_get(cfg, "imported");  // the imported part (plan Section 64)
        if (im != nullptr && yyjson_is_obj(im)) {
            c.imported.on = vtruth(yyjson_obj_get(im, "on"));
            CoeffSet s;
            std::string why;
            if (coeff_from_json(im, "the imported filter", &s, &why))
                c.imported.coeffs = s;
            else
                c.imported.error = why;
        }
    }
    return c;
}

// ---- formatting as Python's f-strings -----------------------------------------------------------------------------------

static std::string fmt(const char* f, double v) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), f, v);
    return buf;
}

std::string filter_hz_text(double f) { return f >= 1000 ? fmt("%g", f / 1000) + " kHz" : fmt("%g", f) + " Hz"; }

// ---- the design ---------------------------------------------------------------------------------------------------------

static cplx cmul2(cplx a, cplx b) {
    return cplx(a.real() * b.real() - a.imag() * b.imag(), a.real() * b.imag() + a.imag() * b.real());
}

// The engine's taps (engine/src/input_filter.cpp, filter_gaussian_taps; plan Section 27.3): exp(-k^2 / (2 sigma^2))
// for |k| <= L = ceil(4 sigma), normalised to a sum of 1 (gain 1 at dc). The cut at 4 sigma is the engine's design
// choice; the outermost tap is then at most exp(-8) = 3.4e-4 of the central one.
std::vector<double> filter_gaussian_taps(double sigma) {
    const int L = static_cast<int>(std::ceil(4.0 * sigma));
    std::vector<double> t(static_cast<size_t>(2 * L + 1));
    double sum = 0.0;
    for (int k = -L; k <= L; ++k) {
        const double q = static_cast<double>(k) / sigma;
        t[static_cast<size_t>(k + L)] = std::exp(-0.5 * (q * q));
        sum += t[static_cast<size_t>(k + L)];
    }
    for (double& v : t) v /= sum;
    return t;
}

// |sum_n h[n] exp(-i 2 pi f n / fs)| (input_filter.py, _fir_gain:
// abs(np.sum(taps * np.exp(-2j * np.pi * f / fs * n)))).
// The angle's factor is formed as (-2 pi f) times 1/fs: NumPy divides a complex value by a real one as by the complex
// fs + 0i, by Smith's formula with ratio 0, which multiplies by 1/fs (numpy/_core/src/umath/loops.c.src, lines
// 2113-2116; filter_design.cpp, cdiv). That holds when f or fs is a NumPy float; with plain Python floats the
// scalar part is CPython's complex division (Objects/complexobject.c, _Py_c_quot, lines 105-108, v3.13.0), which
// divides by fs, and the angle can then differ from this one in the last bit (genfilter_design.cpp's fir_gain
// divides). The sum is sequential here and pairwise in np.sum (filter_design.cpp, np_trapezoid).
static double fir_gain(const std::vector<double>& taps, double f, double fs) {
    const double c = (-2.0 * kPi * f) * (1.0 / fs);  // as NumPy evaluates -2j * pi * f / fs * n
    double re = 0.0, im = 0.0;
    for (size_t n = 0; n < taps.size(); ++n) {
        const double ph = c * static_cast<double>(n);
        re += taps[n] * std::cos(ph);
        im += taps[n] * std::sin(ph);
    }
    return std::hypot(re, im);
}

struct GaussCtx {
    double fc, fs, target;
};

static double gauss_gain(double x, void* ctx) {
    const GaussCtx* g = static_cast<const GaussCtx*>(ctx);
    return fir_gain(filter_gaussian_taps(x), g->fc, g->fs) - g->target;
}

bool filter_gaussian_sigma(double fc, double fs, double* sigma) {
    // The width of the continuous Gaussian, fs sqrt(ln 2) / (2 pi fc), is only a start: near half the sample rate the
    // few taps of a narrow Gaussian attenuate less, so the width is found on the taps themselves, from a bracket.
    // Half-power (-10*log10(2) ~= -3.0103 dB, |H| ~= 1/sqrt(2)) target; kept verbatim for parity with reference tables.
    // (Derivation of the start: the continuous Gaussian of width sigma frames has the response
    // exp(-2 pi^2 sigma^2 (f/fs)^2); equal to 1/sqrt(2) at fc, 2 pi^2 sigma^2 (fc/fs)^2 = ln(2)/2. 10 log10 2 =
    // 3.0102999566 dB, so 10^(-3.0103/20) differs from 1/sqrt(2) by 5e-9 of itself, plan Section 167.2.)
    GaussCtx g = {fc, fs, std::pow(10.0, -3.0103 / 20)};
    // The widest width that fits 255 taps: 2 ceil(4 sigma) + 1 <= 255 up to 4 sigma = 127, sigma = 254/8 = 31.75.
    const double s_max = (kFilterMaxTapsDesign - 1) / 8.0;
    // input_filter.py's grid of 400 widths, geometric (1.6 % apart) from 0.05 frames, a design choice: at 0.05 frames
    // the outer taps are exp(-200), a single tap of gain 1, so the first value is positive at any corner and the first
    // sign change brackets the smallest width on the grid at which the gain at fc has fallen to -3 dB.
    const std::vector<double> grid = np_geomspace(0.05, s_max, 400);
    std::vector<double> vals(grid.size());
    for (size_t k = 0; k < grid.size(); ++k) vals[k] = gauss_gain(grid[k], &g);
    for (size_t k = 0; k + 1 < grid.size(); ++k) {
        if (vals[k] > 0 && 0 >= vals[k + 1]) {  // the first width at which the gain at fc falls below -3 dB
            double s;
            // xtol = 1e-12 frames, input_filter.py's, a design choice; rtol and maxiter are SciPy's defaults.
            brentq(gauss_gain, &g, grid[k], grid[k + 1], 1e-12, kBrentqRtol, kBrentqMaxiter, &s);
            if (2 * std::ceil(4 * s) + 1 <= kFilterMaxTapsDesign) {
                *sigma = s;
                return true;
            }
            return false;
        }
    }
    return false;
}

// NumPy's complex expm1: expm1(x) cos(y) - 2 sin^2(y / 2) + i exp(x) sin(y).
// (nc_expm1, numpy/_core/src/umath/funcs.inc.src, lines 334-340; derivation at genfilter_design.cpp, cexpm1:
// e^x cos y - 1 = (e^x - 1) cos y - 2 sin^2(y/2), free of the cancellation against 1 for small |x + iy|.)
static cplx cexpm1(cplx z) {
    const double a = std::sin(z.imag() / 2);
    return cplx(std::expm1(z.real()) * std::cos(z.imag()) - 2 * a * a, std::exp(z.real()) * std::sin(z.imag()));
}

bool filter_step_invariant_bessel(int order, double fa, double fs, std::vector<Biquad>* rows) {
    // The term of each real pole p is d z^-1 / (1 - q z^-1), of each complex pair (taking p with positive imaginary
    // part) (2 Re d z^-1 - 2 Re(d conj q) z^-2) / (1 - 2 Re q z^-1 + |q|^2 z^-2), with q = exp(p T) and
    // d = (r / p) expm1(p T), r the residue of the analog H at p. The terms sum to 1 at dc.
    // (The derivation, the zero-order-hold equivalent H(z) = (1 - z^-1) Z{sampled step response} written in partial
    // fractions, and the combination of a conjugate pair are at genfilter_design.cpp, gfd_step_invariant_bessel; the
    // analog design is scipy.signal.bessel(order, 2 pi fa, analog=True, norm="mag", output="zpk"), as input_filter.py
    // calls it. The residue at a simple pole of k / prod (s - p_j) is k / prod_{j != i} (p_i - p_j). The realness
    // tolerance 1e-12 is input_filter.py's, a design choice: the poles come with exact conjugates and an exactly real
    // middle pole for an odd order, filter_design.cpp, bessel_zeros.)
    rows->clear();
    Zpk a;
    if (!bessel_analog_zpk(order, 2 * kPi * fa, BAND_LOWPASS, &a)) return false;
    const double T = 1.0 / fs;
    for (size_t i = 0; i < a.p.size(); ++i) {
        const cplx pi = a.p[i];
        const double api = std::hypot(pi.real(), pi.imag());
        if (pi.imag() < -1e-12 * api) continue;  // the pair is made from its partner with positive imaginary part
        cplx den(1.0, 0.0);
        for (size_t j = 0; j < a.p.size(); ++j)
            if (j != i) den = cmul2(den, pi - a.p[j]);
        const cplx r = cdiv(cplx(a.k, 0.0), den);
        // p T as NumPy forms pi * T (T promoted to T + 0i), r / p by NumPy's division (cdiv), and q = exp(p T) as
        // e^x (cos y, sin y), the form of NumPy's own npy_cexp for ordinary finite arguments
        // (numpy/_core/src/npymath/npy_math_complex.c.src, lines 210-221; NumPy uses the platform's cexp where the C
        // library has one, so the last bit can differ).
        const cplx pT = cmul2(pi, cplx(T, 0.0));
        const cplx d = cmul2(cdiv(r, pi), cexpm1(pT));
        const double eq = std::exp(pT.real());
        const cplx q(eq * std::cos(pT.imag()), eq * std::sin(pT.imag()));
        Biquad b;
        if (std::fabs(pi.imag()) <= 1e-12 * api) {
            b = {{0.0, d.real(), 0.0, 1.0, -q.real(), 0.0}};
        } else {
            const double aq = std::hypot(q.real(), q.imag());
            b = {{0.0, 2 * d.real(), -2 * cmul2(d, std::conj(q)).real(), 1.0, -2 * q.real(), aq * aq}};
        }
        rows->push_back(b);
    }
    return true;
}

static cplx par_response_at(const std::vector<Biquad>& par, double f, double fs) {
    cplx h(0.0, 0.0);
    for (const Biquad& row : par) h += freqz_at(row.c, 3, row.c + 3, 3, f, fs);
    return h;
}

struct StepCtx {
    int order;
    double fc, fs, target;
};

static double step_gain(double fa, void* ctx) {
    const StepCtx* s = static_cast<const StepCtx*>(ctx);
    std::vector<Biquad> rows;
    if (!filter_step_invariant_bessel(s->order, fa, s->fs, &rows)) return std::nan("");
    const cplx h = par_response_at(rows, s->fc, s->fs);
    return std::hypot(h.real(), h.imag()) - s->target;
}

// One side: chained sections, a Gaussian width, and for the step-invariant Bessel its parallel sections; or a problem.
struct SideDesign {
    bool ok;
    std::vector<Biquad> sos;
    double sigma;
    std::string why;
    bool has_par;
    std::vector<Biquad> par;
};

static SideDesign design_side(bool highpass, const FilterSide& s, double fs) {
    SideDesign out = {false, {}, 0.0, "", false, {}};
    const FilterBand band = highpass ? BAND_HIGHPASS : BAND_LOWPASS;
    const std::string name = highpass ? "high-pass" : "low-pass";
    const double fc = s.corner_hz;
    const int64_t order = s.order;
    if (!(kFilterMinCornerHz <= fc && fc <= kFilterMaxCornerFs * fs)) {
        out.why = "the " + name + " corner must lie between " + fmt("%g", kFilterMinCornerHz) +
                  " Hz and 0.45 times the sample rate (" + fmt("%.0f", kFilterMaxCornerFs * fs) + " Hz)";
        return out;
    }
    if (s.type == "gaussian") {
        double sigma;
        if (!filter_gaussian_sigma(fc, fs, &sigma)) {
            // The continuous Gaussian's corner at the widest width 31.75 frames: fs / 239.6, 200.3 Hz at 48 kHz.
            const double lowest = fs * std::sqrt(std::log(2.0)) / (2 * kPi * ((kFilterMaxTapsDesign - 1) / 8.0));
            out.why = "the Gaussian FIR needs a corner of at least " + fmt("%.0f", std::ceil(lowest)) +
                      " Hz at this rate (255 taps)";
            return out;
        }
        out.ok = true;
        out.sigma = sigma;
        return out;
    }
    if (!(1 <= order && order <= kFilterMaxOrder)) {
        out.why = "the " + name + " order must be 1 to " + std::to_string(kFilterMaxOrder);
        return out;
    }
    const int n = static_cast<int>(order);
    if (s.type == "butterworth") {
        out.ok = butter_sos(n, fc, fs, band, &out.sos);
    } else if (s.type == "bessel") {
        out.ok = bessel_sos(n, fc, fs, band, &out.sos);
    } else {  // step-invariant Bessel low-pass: the analog corner for which the sampled filter is -3 dB at fc
        // Half-power (-10*log10(2) ~= -3.0103 dB, |H| ~= 1/sqrt(2)); kept verbatim for parity with reference tables.
        StepCtx c = {n, fc, fs, std::pow(10.0, -3.0103 / 20)};
        // input_filter.py's brackets for the analog corner, within a factor 2 of fc and then a factor 5, and its
        // tolerance 1e-10 fc: design choices. A bracket without a sign change is skipped (brentq's BRENTQ_SIGN).
        const double brackets[2][2] = {{0.5 * fc, 2.0 * fc}, {0.2 * fc, 5.0 * fc}};
        for (const auto& br : brackets) {
            double fa;
            if (brentq(step_gain, &c, br[0], br[1], 1e-10 * fc, kBrentqRtol, kBrentqMaxiter, &fa) == BRENTQ_SIGN)
                continue;
            out.ok = filter_step_invariant_bessel(n, fa, fs, &out.par);
            out.has_par = true;
            if (!out.ok) out.why = "no step-invariant Bessel " + name + " could be made";
            return out;
        }
        out.why = "no step-invariant Bessel " + name + " has -3 dB at " + fmt("%g", fc) + " Hz at this rate";
        return out;
    }
    if (!out.ok) out.why = "the " + name + " cannot be designed";
    return out;
}

// input_filter.py's _max_pole: the largest |root| of z^2 + a1 z + a2 (np.roots of [1, a1, a2]), or |a1| for a
// first-order row; below 1 for a stable filter, the test filter_design applies and the engine repeats.
double filter_max_pole(const std::vector<Biquad>& sos) {
    double p = 0.0;
    for (const Biquad& s : sos) {
        double m = 0.0;
        if (s.c[5] != 0) {
            for (const cplx& r : poly_roots({1.0, s.c[4], s.c[5]})) m = std::max(m, std::hypot(r.real(), r.imag()));
        } else {
            m = std::fabs(-s.c[4]);
        }
        p = std::max(p, m);
    }
    return p;
}

static std::vector<Biquad> both(const std::vector<Biquad>& a, const std::vector<Biquad>& b) {
    std::vector<Biquad> out = a;
    out.insert(out.end(), b.begin(), b.end());
    return out;
}

FilterDesign filter_design(const FilterCfg& cfg, double fs) {
    static std::atomic<uint64_t> serial{0};  // previews are designed with the lock released
    FilterDesign d;
    d.cfg = cfg;
    d.sigma = 0.0;
    d.serial = ++serial;
    std::vector<std::string> parts;
    const FilterSide& hp = cfg.highpass;
    const FilterSide& lp = cfg.lowpass;
    if (hp.on && lp.on && !(lp.corner_hz > hp.corner_hz))
        d.problems.push_back("the low-pass corner must lie above the high-pass corner");
    for (int k = 0; k < 2; ++k) {
        const bool highpass = k == 0;
        const FilterSide& s = highpass ? hp : lp;
        if (!s.on) continue;
        SideDesign got = design_side(highpass, s, fs);
        if (!got.why.empty()) {
            d.problems.push_back(got.why);
            continue;
        }
        if (got.has_par) d.par = got.par;
        d.sos.insert(d.sos.end(), got.sos.begin(), got.sos.end());
        if (d.sigma == 0.0) d.sigma = got.sigma;
        const std::string order = s.type == "gaussian" ? "" : ", order " + std::to_string(s.order);
        parts.push_back(std::string(highpass ? "high" : "low") + "-pass " + filter_hz_text(s.corner_hz) + " (" +
                        type_name(s.type) + order + ")");
    }
    if (cfg.imported.on) {  // coeff_import.h: its sections after the sides', its taps kept apart
        std::vector<std::array<double, 6>> rows;
        std::string why;
        if (!cfg.imported.error.empty()) {
            d.problems.push_back(cfg.imported.error);
        } else if (!coeff_realize(cfg.imported.coeffs, fs, kFilterMaxSectionsDesign, kFilterMaxTapsDesign, &rows,
                                  &d.taps, &why)) {
            d.problems.push_back("the imported filter: " + why);
        } else {
            for (const auto& r : rows) {
                Biquad b;
                for (int k = 0; k < 6; ++k) b.c[k] = r[k];
                d.sos.push_back(b);
            }
            parts.push_back("imported " + coeff_summary(cfg.imported.coeffs));
        }
        if (!d.taps.empty() && d.sigma > 0) {
            const size_t n = filter_gaussian_taps(d.sigma).size() + d.taps.size() - 1;
            if (n > static_cast<size_t>(kFilterMaxTapsDesign))
                d.problems.push_back("the Gaussian low-pass and the imported taps together need " + std::to_string(n) +
                                     " taps, more than " + std::to_string(kFilterMaxTapsDesign));
        }
    }
    if (d.sos.size() + d.par.size() > static_cast<size_t>(kFilterMaxSectionsDesign))
        d.problems.push_back("more sections than the engine holds");
    if ((!d.sos.empty() || !d.par.empty()) && filter_max_pole(both(d.sos, d.par)) >= 1.0)
        d.problems.push_back("the design is not stable");
    if (parts.empty()) {
        d.summary = "no filter";
    } else {
        for (size_t i = 0; i < parts.size(); ++i) d.summary += (i ? "; " : "") + parts[i];
    }
    return d;
}

int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par,
                             int64_t fir_len) {
    const std::vector<Biquad> all = par.empty() ? sos : both(sos, par);
    const double p = all.empty() ? 0.0 : filter_max_pole(all);
    // Plan Eq. 66: the slowest mode decays as |p|^n, so a fall by 80 dB, a factor 10^(80/20) = 10^4 in amplitude,
    // takes n = (80/20) ln 10 / (-ln |p|) frames; the FIR adds its length (its response ends after that many frames).
    double frames = (0.0 < p && p < 1.0) ? (kFilterSettleDbDesign / 20.0) * std::log(10.0) / -std::log(p) : 0.0;
    if (fir_len >= 0)
        frames += static_cast<double>(fir_len);
    else if (sigma > 0)
        frames += 2 * std::ceil(4 * sigma) + 1;
    return static_cast<int64_t>(std::ceil(frames));
}

std::vector<double> filter_fir_taps(const FilterDesign& d) {
    if (d.sigma <= 0) return d.taps;
    const std::vector<double> g = filter_gaussian_taps(d.sigma);
    if (d.taps.empty()) return g;
    std::vector<double> out(g.size() + d.taps.size() - 1, 0.0);
    for (size_t i = 0; i < g.size(); ++i)
        for (size_t j = 0; j < d.taps.size(); ++j) out[i + j] += g[i] * d.taps[j];
    return out;
}

// The FIR's response at x = f / fs, the sum of taps[k] exp(-2 pi i k x): the terms advance by one rotation through
// -2 pi x from tap to tap, and the angle is taken exactly at every 32nd tap so that the rotations' rounding stays
// within a few tens of units of the last place, instead of a cosine and a sine per tap and frequency, some 6 million
// at 255 taps for the Filters page's grids (performance_review.md, C24; framework_plan.md, Section 137). The exact
// angles are the ones the sum of every tap took.
// (The rotation: e^{-2 pi i x (k+1)} = e^{-2 pi i x k} e^{-2 pi i x}, so (c, s) <- (c cr - s sr, s cr + c sr) with
// (cr, sr) = (cos, sin) of the step -2 pi x, a complex product per tap. 32 is a design choice shared with the engine's
// gen_filter.cpp, fir_at: each product adds a relative error of a few units of 2^-53 = 1.1e-16, so 31 of them stay
// near 32 x 3 x 1.1e-16 = 1e-14, while one cosine and one sine per 32 taps cost little; plan Section 137.4 measured the
// response within 7.3e-15 of the taps' sum of magnitudes against the plain sum.)
static cplx fir_response_at(const std::vector<double>& taps, double x) {
    constexpr size_t kExactEvery = 32;
    const double step = -2.0 * kPi * x;
    const double cr = std::cos(step), sr = std::sin(step);
    double re = 0.0, im = 0.0;
    for (size_t k0 = 0; k0 < taps.size(); k0 += kExactEvery) {
        const double ph = -2.0 * kPi * (x * static_cast<double>(k0));
        double c = std::cos(ph), s = std::sin(ph);
        const size_t k1 = std::min(taps.size(), k0 + kExactEvery);
        for (size_t k = k0; k < k1; ++k) {
            re += c * taps[k];
            im += s * taps[k];
            const double cn = c * cr - s * sr;
            s = s * cr + c * sr;
            c = cn;
        }
    }
    return cplx(re, im);
}

// The first y.size() outputs of y convolved with the taps (no history before y[0]). Directly while the products are
// few, as always; beyond about a million, by overlap-add FFT convolution in blocks of a power of two at least four
// times the taps, which the Filters page's time responses of up to 2^20 frames need instead of up to 267 million
// products (performance_review.md, C24; framework_plan.md, Section 137). The two agree to within a few units of the
// last place of the largest output.
static std::vector<double> fir_convolve(const std::vector<double>& taps, const std::vector<double>& y) {
    const size_t n = y.size(), nt = taps.size();
    std::vector<double> c(n, 0.0);
    if (n == 0 || nt == 0) return c;
    // Design choices (plan Section 137.4): the direct sum up to 2^20 = 1 048 576 products, "about a million"; beyond,
    // an FFT length that is a power of two, at least 1024 and at least four times the taps. With nfft >= 4 nt each
    // block takes nfft - nt + 1 > 3/4 nfft new inputs, so less than a quarter of every transform's length is overlap.
    constexpr double kDirectProducts = 1048576.0;
    size_t nfft = 1024;
    while (nfft < 4 * nt) nfft <<= 1;
    FftRealD* plan = static_cast<double>(n) * static_cast<double>(nt) > kDirectProducts
                         ? fft_plan_d(static_cast<uint32_t>(nfft)) : nullptr;
    if (plan == nullptr) {
        for (size_t i = 0; i < n; ++i) {
            double s = 0.0;
            const size_t kmax = std::min(i, nt - 1);
            for (size_t k = 0; k <= kmax; ++k) s += y[i - k] * taps[k];
            c[i] = s;
        }
        return c;
    }
    // Overlap-add: the linear convolution of m inputs with nt taps has m + nt - 1 outputs, so with m <= nfft - nt + 1
    // the circular convolution of length nfft (the product of the two transforms) equals it with no wrap-round, and
    // the blocks' outputs, shifted to where each block starts, add up to the whole convolution. The transforms are
    // engine/src/fft.h's, the inverse scaled by 1/nfft as numpy.fft.irfft is.
    const size_t block = nfft - nt + 1;  // inputs a block takes, so that its nfft outputs do not wrap round
    std::vector<double> buf(nfft, 0.0), H(nfft + 2), X(nfft + 2), work(nfft), out(nfft);
    std::copy(taps.begin(), taps.end(), buf.begin());
    fft_reald_forward(plan, buf.data(), H.data(), work.data());
    for (size_t s = 0; s < n; s += block) {
        const size_t m = std::min(block, n - s);
        std::fill(buf.begin(), buf.end(), 0.0);
        std::copy(y.begin() + static_cast<std::ptrdiff_t>(s), y.begin() + static_cast<std::ptrdiff_t>(s + m),
                  buf.begin());
        fft_reald_forward(plan, buf.data(), X.data(), work.data());
        for (size_t k = 0; k < nfft / 2 + 1; ++k) {
            const double xr = X[2 * k], xi = X[2 * k + 1], hr = H[2 * k], hi = H[2 * k + 1];
            X[2 * k] = xr * hr - xi * hi;
            X[2 * k + 1] = xr * hi + xi * hr;
        }
        fft_reald_inverse(plan, X.data(), out.data());
        const size_t used = std::min(m + nt - 1, n - s);  // the block's outputs that land within the first n
        for (size_t i = 0; i < used; ++i) c[s + i] += out[i];
    }
    return c;
}

void filter_response(const FilterDesign& d, const double* f, size_t n, double fs, std::complex<double>* h) {
    for (size_t i = 0; i < n; ++i) h[i] = cplx(1.0, 0.0);
    if (!d.sos.empty()) sosfreqz(d.sos, f, n, fs, h);
    if (!d.par.empty())
        for (size_t i = 0; i < n; ++i) h[i] = cmul2(h[i], par_response_at(d.par, f[i], fs));
    if (d.sigma > 0 || !d.taps.empty()) {
        const std::vector<double> taps = filter_fir_taps(d);
        for (size_t i = 0; i < n; ++i) h[i] = cmul2(h[i], fir_response_at(taps, f[i] / fs));
    }
}

// The structure of plan Eq. 86 run in time: the chained sections (sosfilt), then the parallel group, each of its
// sections run on the chain's output (lfilter) and the outputs summed, then the FIR; all from rest, as the engine
// starts a filter on an impulse.
std::vector<double> filter_signal(const FilterDesign& d, const std::vector<double>& x) {
    std::vector<double> y = x;
    if (!d.sos.empty()) sosfilt(d.sos, x.data(), x.size(), y.data(), nullptr);
    if (!d.par.empty()) {
        std::vector<double> sum(y.size(), 0.0), t(y.size());
        for (const Biquad& row : d.par) {
            lfilter(row.c, 3, row.c + 3, 3, y.data(), y.size(), t.data(), nullptr);
            for (size_t i = 0; i < y.size(); ++i) sum[i] += t[i];
        }
        y = sum;
    }
    if (d.sigma > 0 || !d.taps.empty()) y = fir_convolve(filter_fir_taps(d), y);
    return y;
}

std::vector<FilterRow> filter_rows_of(const std::vector<Biquad>& sos) {
    std::vector<FilterRow> out;
    for (const Biquad& s : sos) out.push_back({{s.c[0], s.c[1], s.c[2], s.c[4], s.c[5]}});
    return out;
}

std::vector<FilterRow> filter_sos_rows(const FilterDesign& d) { return filter_rows_of(both(d.sos, d.par)); }

// ---- the analysis for the Filters page ------------------------------------------------------------------------------------

static std::vector<double> resp_abs2(const FilterDesign& d, const std::vector<double>& f, double fs) {
    std::vector<cplx> h(f.size());
    filter_response(d, f.data(), f.size(), fs, h.data());
    std::vector<double> out(f.size());
    for (size_t i = 0; i < f.size(); ++i) {
        const double a = std::hypot(h[i].real(), h[i].imag());
        out[i] = a * a;
    }
    return out;
}

static double resp_abs2_at(const FilterDesign& d, double f, double fs) {
    cplx h;
    filter_response(d, &f, 1, fs, &h);
    const double a = std::hypot(h.real(), h.imag());
    return a * a;
}

// The time responses' length: the settling time of Eq. 66 with a fifth more, at least 64 frames and at most
// kFilterTimeFramesMax (plan Section 27.7 asks for the settling time; the factor 1.2 and the 64 frames are design
// choices).
static int64_t time_length(int64_t settle) {
    return static_cast<int64_t>(
        std::min(std::max(static_cast<double>(settle) * 1.2, 64.0), static_cast<double>(kFilterTimeFramesMax)));
}

static void time_responses(const FilterDesign& d, double fs, int64_t settle, FilterAnalysis* out) {
    const int64_t n = time_length(settle);
    std::vector<double> x(static_cast<size_t>(n), 0.0);
    x[0] = 1.0;
    const std::vector<double> hi = filter_signal(d, x);
    std::vector<double> st(hi.size());
    double cum = 0.0;
    for (size_t i = 0; i < hi.size(); ++i) st[i] = cum += hi[i];
    // impulse: linear time until it stays below 1 % of its peak, at least 32 frames. A filter with a direct term (a
    // high-pass: a first sample more than ten times all that follows) is judged by its tail's peak instead, so that the
    // tail, the part that tells the filters apart, is shown (ui_audit.md, ACT-10).
    // (The 1 %, the factor ten, the 32 frames, the half more than the last sample above 1 % (1.5) and the cap of 4000
    // frames are design choices; ACT-10 records the cap's effect for a 20 Hz high-pass.)
    double peak = 0.0, tail = 0.0;
    for (size_t i = 1; i < hi.size(); ++i) tail = std::max(tail, std::fabs(hi[i]));
    for (double v : hi) peak = std::max(peak, std::fabs(v));
    if (!hi.empty() && std::fabs(hi[0]) > 10.0 * tail && tail > 0.0) peak = tail;
    int64_t last = -1;
    for (size_t i = 0; i < hi.size(); ++i)
        if (std::fabs(hi[i]) > 0.01 * peak) last = static_cast<int64_t>(i);
    const double want = last >= 0 ? std::max(32.0, 1.5 * static_cast<double>(last + 1)) : 32.0;
    const int64_t m = static_cast<int64_t>(std::min(std::min(want, static_cast<double>(n)), 4000.0));
    // step: logarithmic time from one frame to n frames
    // (500 log-spaced instants, a design choice, rounded to whole frames; equal ones merge in the set, so the early
    // part, where several instants round to the same frame, has one point per frame.)
    const std::vector<double> lg = np_logspace(0.0, std::log10(static_cast<double>(n)), 500);
    std::set<int64_t> idx;
    for (double v : lg) idx.insert(static_cast<int64_t>(std::nearbyint(v)) - 1);
    out->has_time = true;
    out->impulse_t_s.clear();
    out->impulse_per_s.clear();
    for (int64_t i = 0; i < m; ++i) {
        out->impulse_t_s.push_back(static_cast<double>(i) / fs);
        out->impulse_per_s.push_back(hi[static_cast<size_t>(i)] * fs);
    }
    out->step_t_s.clear();
    out->step.clear();
    for (int64_t i : idx) {
        out->step_t_s.push_back(static_cast<double>(i + 1) / fs);
        out->step.push_back(st[static_cast<size_t>(i)]);
    }
    out->time_frames = n;
}

FilterAnalysis filter_analysis(const FilterDesign& d, double fs, bool time_responses_on) {
    FilterAnalysis a = {};
    const FilterSide& hp = d.cfg.highpass;
    const FilterSide& lp = d.cfg.lowpass;
    // The plot's axis (plan Section 27.7): from 1 Hz, or a tenth of the high-pass corner if that is lower, to just
    // below fs/2, at 600 log-spaced frequencies. 0.499 fs stops short of fs/2, where a low-pass made by the bilinear
    // transform has its zeros (z = -1) and the level would be -infinity; the exact 0.499 is a design choice.
    const double f_lo = hp.on ? std::min(1.0, 0.1 * hp.corner_hz) : 1.0;
    a.f = np_logspace(std::log10(f_lo), std::log10(0.499 * fs), 600);
    std::vector<cplx> h(a.f.size());
    filter_response(d, a.f.data(), a.f.size(), fs, h.data());
    // the passband reference: the geometric centre of the band, where the phase is referred to 0 (within +-180 deg)
    if (hp.on && lp.on)
        a.f_ref = std::sqrt(hp.corner_hz * lp.corner_hz);
    else if (hp.on)
        a.f_ref = 0.499 * fs;  // near half the sample rate, where a high-pass made by the bilinear transform has gain 1
    else if (lp.on)
        a.f_ref = lp.corner_hz / 1000.0;  // near dc, where the low-pass's gain is 1
    // (A thousandth of the corner, a design choice: there an order-n Butterworth low-pass is down by
    // 10 log10(1 + 10^(-6n)), at most 4.3e-6 dB for n = 1. The page refers the phase to 0 at f_ref, within +-180 deg,
    // plan Section 27.3, "What the page will plot".)
    else if (d.cfg.imported.on && !h.empty()) {  // an imported filter alone: where its gain on the grid is largest
        size_t best = 0;
        for (size_t i = 1; i < h.size(); ++i)
            if (std::abs(h[i]) > std::abs(h[best])) best = i;
        a.f_ref = a.f[best];
    } else
        a.f_ref = 1000.0;
    std::vector<double> ang(h.size());
    for (size_t i = 0; i < h.size(); ++i) ang[i] = std::atan2(h[i].imag(), h[i].real());
    std::vector<double> ph = np_unwrap(ang);
    size_t i_ref = 0;
    for (size_t i = 1; i < a.f.size(); ++i)
        if (std::fabs(a.f[i] - a.f_ref) < std::fabs(a.f[i_ref] - a.f_ref)) i_ref = i;
    const double shift = 2 * kPi * std::nearbyint(ph[i_ref] / (2 * kPi));
    for (double& v : ph) v -= shift;
    // The group delay -d(phase)/d(omega), by np.gradient of the unwrapped phase on a finer grid (3000 points, 0.02
    // decade below f_lo to 0.4995 fs, so that the plot's grid lies inside it and its ends use the second-order
    // interior formula), then interpolated onto the plot's grid; the grid's size and margins are design choices.
    const std::vector<double> fd = np_logspace(std::log10(f_lo) - 0.02, std::log10(0.4995 * fs), 3000);
    std::vector<cplx> hd(fd.size());
    filter_response(d, fd.data(), fd.size(), fs, hd.data());
    std::vector<double> angd(hd.size()), wd(fd.size());
    for (size_t i = 0; i < hd.size(); ++i) {
        angd[i] = std::atan2(hd[i].imag(), hd[i].real());
        wd[i] = 2 * kPi * fd[i];
    }
    std::vector<double> g = np_gradient(np_unwrap(angd), wd);
    for (double& v : g) v = -v;
    a.group_delay_s = np_interp(a.f, fd, g);
    a.mag_db.resize(h.size());
    a.phase_deg.resize(h.size());
    for (size_t i = 0; i < h.size(); ++i) {
        // (the floor 1e-30, -600 dB, only keeps log10 finite at an exact zero; a design choice)
        a.mag_db[i] = 20 * std::log10(std::max(std::hypot(h[i].real(), h[i].imag()), 1e-30));
        a.phase_deg[i] = ph[i] * (180.0 / kPi);
    }
    // noise bandwidth: the integral of |H|^2 over 0 to fs/2 relative to the passband gain
    // (B = int_0^{fs/2} |H(f)|^2 df / |H(f_ref)|^2, plan Section 27.3, Eq. 63 and the text after it: the width of the
    // rectangle at the passband gain that passes the same white-noise power. The trapezoid rule on 2^13 = 8192
    // equally spaced points from 0 to fs/2, 0 Hz included, as input_filter.py does; 8192 is a design choice. The
    // point at 0 Hz is kept: without it the integral starts at the second point, fs/16382 (2.9 Hz at 48 kHz), and
    // leaves out the strip below it. A high-pass's zero at dc makes that strip negligible, but a low-pass passes it at
    // the passband's gain, so dropping it lowered B by about (fs/16382) / B of itself, 1 % for B = 293 Hz at 48 kHz
    // and more for lower corners. The response at 0 Hz is finite for every design here (z = 1 is never a pole of a
    // stable section), so the point needs no special case.)
    const std::vector<double> fl = np_linspace(0.0, 0.5 * fs, 1 << 13);
    const double g_ref = resp_abs2_at(d, a.f_ref, fs);
    a.has_enbw = g_ref > 0;
    a.enbw_hz = a.has_enbw ? np_trapezoid(resp_abs2(d, fl, fs), fl) / g_ref : 0.0;
    const int64_t sf = filter_settle_frames(d.sos, d.sigma, d.par, static_cast<int64_t>(filter_fir_taps(d).size()));
    a.settle_s = static_cast<double>(sf) / fs;
    // the realised -3 dB points
    for (int k = 0; k < 2; ++k) {
        const FilterSide& s = k == 0 ? hp : lp;
        if (!s.on) continue;
        const double gc = resp_abs2_at(d, s.corner_hz, fs);
        const bool ok = gc > 0 && g_ref > 0;
        const double v = ok ? 10 * std::log10(gc / g_ref) : 0.0;
        if (k == 0) {
            a.hp_corner = true;
            a.hp_corner_ok = ok;
            a.hp_corner_db = v;
        } else {
            a.lp_corner = true;
            a.lp_corner_ok = ok;
            a.lp_corner_db = v;
        }
    }
    if (time_responses_on) {
        time_responses(d, fs, sf, &a);
        // The overshoot is the step's largest value above its final value 1, in %; the rise time the usual 10 to 90 %
        // rise, from the first sample at or above 0.1 to the first at or above 0.9 (plan Section 27.3).
        if (lp.on) {  // the low-pass side alone: its step's overshoot and rise time
            FilterCfg c = filter_default_cfg();
            c.lowpass = lp;
            const FilterDesign dl = filter_design(c, fs);
            if (dl.problems.empty()) {
                const int64_t n = time_length(filter_settle_frames(dl.sos, dl.sigma, dl.par));
                const std::vector<double> st = filter_signal(dl, std::vector<double>(static_cast<size_t>(n), 1.0));
                int64_t i10 = 0, i90 = 0;
                for (size_t i = 0; i < st.size(); ++i)
                    if (st[i] >= 0.1) {
                        i10 = static_cast<int64_t>(i);
                        break;
                    }
                for (size_t i = 0; i < st.size(); ++i)
                    if (st[i] >= 0.9) {
                        i90 = static_cast<int64_t>(i);
                        break;
                    }
                double mx = -HUGE_VAL;
                for (double v : st) mx = std::max(mx, v);
                a.has_lp_step = true;
                a.lp_overshoot_pct = std::max(mx - 1.0, 0.0) * 100.0;
                a.has_lp_rise = mx >= 0.9;
                a.lp_rise_s = a.has_lp_rise ? static_cast<double>(i90 - i10) / fs : 0.0;
            }
        }
    }
    return a;
}

double filter_sig6(double v) {
    char buf[40];
    std::snprintf(buf, sizeof(buf), "%.6g", v);
    return std::strtod(buf, nullptr);
}

static yyjson_mut_val* sig_array(yyjson_mut_doc* d, const std::vector<double>& x) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (double v : x)
        yyjson_mut_arr_append(a, std::isfinite(v) ? yyjson_mut_real(d, filter_sig6(v)) : yyjson_mut_null(d));
    return a;
}

bool filter_analysis_finite(const FilterAnalysis& a) {
    if (!std::isfinite(a.f_ref) || !std::isfinite(a.settle_s)) return false;
    if (a.has_enbw && !std::isfinite(a.enbw_hz)) return false;
    if (a.hp_corner && a.hp_corner_ok && !std::isfinite(a.hp_corner_db)) return false;
    if (a.lp_corner && a.lp_corner_ok && !std::isfinite(a.lp_corner_db)) return false;
    if (a.has_lp_step && !std::isfinite(a.lp_overshoot_pct)) return false;
    if (a.has_lp_rise && !std::isfinite(a.lp_rise_s)) return false;
    return true;
}

yyjson_mut_val* filter_analysis_json(yyjson_mut_doc* d, const FilterAnalysis& a) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_val(d, o, "f", sig_array(d, a.f));
    jset_val(d, o, "mag_db", sig_array(d, a.mag_db));
    jset_val(d, o, "phase_deg", sig_array(d, a.phase_deg));
    jset_val(d, o, "group_delay_s", sig_array(d, a.group_delay_s));
    jset_num(d, o, "f_ref", a.f_ref);
    if (a.has_enbw)
        jset_num(d, o, "enbw_hz", a.enbw_hz);
    else
        jset_null(d, o, "enbw_hz");
    jset_num(d, o, "settle_s", a.settle_s);
    yyjson_mut_val* g = yyjson_mut_obj(d);
    if (a.hp_corner) {
        if (a.hp_corner_ok)
            jset_num(d, g, "highpass", a.hp_corner_db);
        else
            jset_null(d, g, "highpass");
    }
    if (a.lp_corner) {
        if (a.lp_corner_ok)
            jset_num(d, g, "lowpass", a.lp_corner_db);
        else
            jset_null(d, g, "lowpass");
    }
    jset_val(d, o, "gain_at_corner_db", g);
    if (a.has_time) {
        jset_val(d, o, "impulse_t_s", sig_array(d, a.impulse_t_s));
        jset_val(d, o, "impulse_per_s", sig_array(d, a.impulse_per_s));
        jset_val(d, o, "step_t_s", sig_array(d, a.step_t_s));
        jset_val(d, o, "step", sig_array(d, a.step));
        jset_int(d, o, "time_frames", a.time_frames);
    }
    if (a.has_lp_step) {
        jset_num(d, o, "lowpass_overshoot_pct", a.lp_overshoot_pct);
        if (a.has_lp_rise)
            jset_num(d, o, "lowpass_rise_s", a.lp_rise_s);
        else
            jset_null(d, o, "lowpass_rise_s");
    }
    return o;
}

static yyjson_mut_val* side_json(yyjson_mut_doc* d, const FilterSide& s) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "on", s.on);
    jset_str(d, o, "type", s.type);
    jset_int(d, o, "order", s.order);
    jset_num(d, o, "corner_hz", s.corner_hz);
    return o;
}

yyjson_mut_val* filter_cfg_json(yyjson_mut_doc* d, const FilterCfg& c) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_val(d, o, "highpass", side_json(d, c.highpass));
    jset_val(d, o, "lowpass", side_json(d, c.lowpass));
    if (c.imported.on) {  // only while it is on, so that the settings of the two sides read as before
        yyjson_mut_val* im = yyjson_mut_obj(d);
        jset_bool(d, im, "on", true);
        coeff_into_json(d, im, c.imported.coeffs);
        jset_val(d, o, "imported", im);
    }
    return o;
}

// ---- the gateway's state of the input filter ------------------------------------------------------------------------------

// Per input channel the settings applied and their design (at g_fs), the last reply, and the engine's filter slot as
// read last (gateway.py, filt_*).
struct SlotRow {
    bool set, settled, other_rate;
    int64_t start, settled_index;
    double settle_s;
    int64_t sections, parallel, taps;
};

static std::map<int, FilterCfg> g_applied;
static std::map<int, std::shared_ptr<const FilterDesign>> g_design;
static double g_fs = 0.0;
static GwReply g_message;  // the reply to the last apply or off, or a reload's (reply.h)
// Its level (ui_audit.md, FLT-5): "ok" for a load that worked on every channel ("applied: ...", "no filter"), "error"
// when a channel's filter could not be designed or loaded; the page colours the reply by it, not by its words.
static std::string g_level = "ok";
static std::map<int, std::shared_ptr<FilterRequest>> g_views;  // per page (-1: every page), the request waiting
static uint64_t g_plots_serial = 0;  // the applied design last analysed: its serial, rate, time responses, plots
static double g_plots_fs = 0.0;
static bool g_plots_time = false;
static std::shared_ptr<const FilterAnalysis> g_plots;
static int64_t g_load = 0;
static uint64_t g_seen = 0;
static std::map<int, SlotRow> g_slot;
static std::string g_name;
static bool g_fra_filtered = false;
static std::vector<std::string> g_problems;
static const FilterEqualiserHooks* g_eq = nullptr;

void filter_set_equaliser_hooks(const FilterEqualiserHooks* hooks) { g_eq = hooks; }

static bool eq_compensation_on() {
    return g_eq != nullptr && g_eq->compensation_on != nullptr && g_eq->compensation_on();
}

static std::vector<FilterRow> eq_rows(int c) {
    std::vector<FilterRow> rows;
    if (g_eq != nullptr && g_eq->eq_rows != nullptr) g_eq->eq_rows(c, &rows);
    return rows;
}

double filter_input_fs() { return G->stream != nullptr ? static_cast<double>(G->stream->rate) : 0.0; }

// _filter_channels: every channel of the input for none, else the channels given that exist, in order.
static std::vector<int> channels_of(const FilterRequest& r) {
    const int n = G->stream != nullptr ? static_cast<int>(G->stream->channels) : 0;
    std::vector<int> out;
    if (r.all_channels) {
        for (int c = 0; c < n; ++c) out.push_back(c);
        return out;
    }
    std::set<int> s;
    for (int64_t c : r.channels)
        if (0 <= c && c < n) s.insert(static_cast<int>(c));
    out.assign(s.begin(), s.end());
    return out;
}

bool filter_request_from(const Msg* m, FilterRequest* out, std::string* error) {
    out->all_channels = true;
    out->channels.clear();
    yyjson_val* ch = mget(m, "channels");
    if (vtruth(ch)) {
        out->all_channels = false;
        std::vector<yyjson_val*> items;
        std::vector<std::string> texts;  // a text iterates by its characters, an object by its keys
        if (yyjson_is_arr(ch)) {
            size_t i, mx;
            yyjson_val* v;
            yyjson_arr_foreach(ch, i, mx, v) items.push_back(v);
        } else if (yyjson_is_str(ch)) {
            const std::string s(yyjson_get_str(ch), yyjson_get_len(ch));
            for (size_t i = 0; i < s.size();) {
                const unsigned char b = static_cast<unsigned char>(s[i]);
                const size_t len = b >= 0xF0 ? 4 : b >= 0xE0 ? 3 : b >= 0xC0 ? 2 : 1;
                texts.push_back(s.substr(i, len));
                i += len;
            }
        } else if (yyjson_is_obj(ch)) {
            size_t i, mx;
            yyjson_val *k, *v;
            yyjson_obj_foreach(ch, i, mx, k, v) texts.push_back(std::string(yyjson_get_str(k), yyjson_get_len(k)));
        } else {
            *error = std::string("TypeError: '") + py_type_name(ch) + "' object is not iterable";
            return false;
        }
        for (yyjson_val* v : items) {
            int64_t c;
            std::string et, ex;
            if (!py_int(v, &c, &et, &ex)) {
                *error = et + ": " + ex;
                return false;
            }
            out->channels.push_back(c);
        }
        for (const std::string& t : texts) {
            int64_t c;
            if (!py_int_text(t, &c)) {
                *error = "ValueError: invalid literal for int() with base 10: '" + t + "'";
                return false;
            }
            out->channels.push_back(c);
        }
    }
    yyjson_val* hp = mget(m, "highpass");
    yyjson_val* lp = mget(m, "lowpass");
    out->has_highpass = hp != nullptr && !yyjson_is_null(hp);
    out->has_lowpass = lp != nullptr && !yyjson_is_null(lp);
    yyjson_val* im = mget(m, "imported");
    out->has_imported = im != nullptr && !yyjson_is_null(im);
    out->cfg = filter_normalize(m->root);
    yyjson_val* t = mget(m, "time");
    out->want_time = !(t != nullptr && yyjson_is_false(t));
    return true;
}

static void forget_channel(int c) {
    g_applied.erase(c);
    g_design.erase(c);
}

// Whether one channel's (or one group's) text of filter_apply is a problem: neither a load that worked ("applied: ...")
// nor "no filter".
static bool is_problem(const std::string& p) { return !p.empty() && p.compare(0, 7, "applied") != 0 && p != "no filter"; }

static std::string join(const std::vector<std::string>& v) {
    std::string s;
    for (size_t i = 0; i < v.size(); ++i) s += (i ? "; " : "") + v[i];
    return s;
}

static std::vector<double> row_args(const FilterRow& r) { return std::vector<double>(r.v, r.v + 5); }

// A design's FIR into the engine (plan Section 64): with imported taps, every tap of filter_fir_taps (the Gaussian
// convolved in) through code 98 under the load number, and apply's args become fs, 0 (no width), the taps' count;
// without, apply's args stay fs and the Gaussian's width. The refusal's text, or "".
static std::string send_taps(const FilterDesign& d, int64_t load, std::vector<double>* apply_args) {
    if (d.taps.empty()) return "";
    const std::vector<double> fir = filter_fir_taps(d);
    // Eight taps per command: code 98 carries args[0] to args[7] (interfaces.md, Section 20.1, code 98).
    for (size_t i = 0; i < fir.size(); i += 8) {
        std::vector<double> args(8, 0.0);
        for (size_t k = 0; k < 8 && i + k < fir.size(); ++k) args[k] = fir[i + k];
        const CmdResult r = gw_cmd_v(CMD_FILTER_TAPS, 0, args, {static_cast<int64_t>(i), load}, "", 2.0);
        if (!cmd_ok(&r)) return std::string("the taps were refused: ") + r.reply;
    }
    (*apply_args)[1] = 0.0;
    apply_args->push_back(static_cast<double>(fir.size()));
    return "";
}

// _filter_load_channel: one input channel's high-pass and low-pass (cfg, null for none) with its equaliser
// (interfaces.md, Section 22.2): the filter's serial sections, then the equaliser's, then the filter's parallel group,
// under the channel's own mask; a channel with neither is switched off.
static std::string load_channel(const FilterCfg* cfg, int c) {
    const double fs = filter_input_fs();
    const bool on = cfg != nullptr && filter_cfg_on(*cfg);
    std::shared_ptr<FilterDesign> d;
    if (on) d = std::make_shared<FilterDesign>(filter_design(*cfg, fs));
    if (d && !d->problems.empty()) return join(d->problems);
    const std::vector<FilterRow> eq = eq_rows(c);
    const std::vector<FilterRow> serial = d ? filter_rows_of(d->sos) : std::vector<FilterRow>();
    const std::vector<FilterRow> par = d && !d->par.empty() ? filter_rows_of(d->par) : std::vector<FilterRow>();
    std::vector<FilterRow> rows = serial;
    rows.insert(rows.end(), eq.begin(), eq.end());
    rows.insert(rows.end(), par.begin(), par.end());
    if (rows.size() > static_cast<size_t>(kFilterMaxSectionsDesign))
        return "input " + std::to_string(c + 1) + ": the filter and the equaliser need more than " +
               std::to_string(kFilterMaxSectionsDesign) + " sections";
    if (rows.empty() && !(d && (d->sigma > 0.0 || !d->taps.empty()))) {  // an FIR alone has no sections but is one
        const CmdResult r = gw_cmd(CMD_FILTER_OFF, 0, {}, {0, 0, int64_t(1) << c, 0});
        forget_channel(c);
        return cmd_ok(&r) ? "no filter" : std::string("switching off refused: ") + r.reply;
    }
    const int64_t load = ++g_load;
    for (size_t k = 0; k < rows.size(); ++k) {
        const CmdResult r = gw_cmd_v(CMD_FILTER_LOAD, 0, row_args(rows[k]), {static_cast<int64_t>(k), load}, "", 2.0);
        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    std::vector<double> apply_args = {fs, d ? d->sigma : 0.0};
    if (d) {
        const std::string e = send_taps(*d, load, &apply_args);
        if (!e.empty()) return e;
    }
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, apply_args,
                                 {static_cast<int64_t>(rows.size()), load, int64_t(1) << c,
                                  static_cast<int64_t>(par.size())}, "", 2.0);
    if (!cmd_ok(&r)) return std::string("refused: ") + r.reply;
    if (d) {
        g_applied[c] = d->cfg;
        g_design[c] = d;  // the high-pass and low-pass alone: the FRA's correction leaves the equaliser in
    } else {
        forget_channel(c);
    }
    g_fs = fs;
    std::vector<std::string> parts;
    if (d) parts.push_back(d->summary);
    if (!eq.empty()) parts.push_back("compensation, " + std::to_string(eq.size()) + " biquads");
    return "applied: " + join(parts);
}

// _filter_apply: design cfg (null: off) for the channels at the input's rate and load it; the text for the page.
// Where an equaliser makes each channel's load its own, parts (when given) gets each channel's text apart, so that a
// reload can tell a channel's problem from another channel's "no filter" or "applied" in the joined text.
static std::string filter_apply(const FilterCfg* cfg, const std::vector<int>& chans,
                                std::vector<std::string>* parts = nullptr) {
    const double fs = filter_input_fs();
    if (!G->engine || fs <= 0.0 || chans.empty()) return "no engine or no input";
    int64_t mask = 0;
    for (int c : chans) mask += int64_t(1) << c;
    bool any_eq = false;
    for (int c : chans) any_eq = any_eq || !eq_rows(c).empty();
    if (any_eq) {  // an equaliser makes each channel's load its own
        std::vector<std::string> msgs;
        for (int c : chans) {
            const std::string s = load_channel(cfg, c);
            if (std::find(msgs.begin(), msgs.end(), s) == msgs.end()) msgs.push_back(s);
        }
        if (parts != nullptr) *parts = msgs;
        return join(msgs);
    }
    if (cfg == nullptr || !filter_cfg_on(*cfg)) {
        const CmdResult r = gw_cmd(CMD_FILTER_OFF, 0, {}, {0, 0, mask, 0});
        if (!cmd_ok(&r)) return std::string("switching off refused: ") + r.reply;
        for (int c : chans) forget_channel(c);
        return "no filter";
    }
    std::shared_ptr<const FilterDesign> d = std::make_shared<FilterDesign>(filter_design(*cfg, fs));
    if (!d->problems.empty()) return join(d->problems);
    const std::vector<FilterRow> rows = filter_sos_rows(*d);
    const int64_t load = ++g_load;
    for (size_t k = 0; k < rows.size(); ++k) {
        const CmdResult r = gw_cmd_v(CMD_FILTER_LOAD, 0, row_args(rows[k]), {static_cast<int64_t>(k), load}, "", 2.0);
        if (!cmd_ok(&r)) return std::string("a section was refused: ") + r.reply;
    }
    std::vector<double> apply_args = {fs, d->sigma};
    const std::string e = send_taps(*d, load, &apply_args);
    if (!e.empty()) return e;
    const CmdResult r = gw_cmd_v(CMD_FILTER_APPLY, 0, apply_args,
                                 {static_cast<int64_t>(rows.size()), load, mask, static_cast<int64_t>(d->par.size())},
                                 "", 2.0);
    if (!cmd_ok(&r)) return std::string("refused: ") + r.reply;
    for (int c : chans) {
        g_applied[c] = d->cfg;
        g_design[c] = d;
    }
    g_fs = fs;
    const double settle = r.results[2];
    return "applied: " + d->summary + (settle > 0 ? "; settles in " + fmt("%.3g", settle) + " s" : "");
}

std::string filter_reload_all(bool keep_message) {
    // Every input channel's filter and equaliser loaded again: after a change of the compensation, or a new rate or
    // engine (interfaces.md, Section 22.2). The calibration's reload keeps the Filters page's reply (keep_message;
    // ui_audit CAL-15): the request was not the Filters page's, and the calibration's own reply says what went wrong.
    if (!G->engine || G->stream == nullptr) return "";
    if (g_eq != nullptr && g_eq->refresh_for_rate != nullptr) g_eq->refresh_for_rate();
    if (!G->engine || G->stream == nullptr) return "";
    // the channels grouped by their settings, in the order of their first channel (null: no filter)
    std::vector<std::pair<std::shared_ptr<FilterCfg>, std::vector<int>>> groups;
    for (int c = 0; c < static_cast<int>(G->stream->channels); ++c) {
        auto it = g_applied.find(c);
        std::shared_ptr<FilterCfg> cfg = it != g_applied.end() ? std::make_shared<FilterCfg>(it->second) : nullptr;
        bool found = false;
        for (auto& g : groups)
            if ((!g.first && !cfg) || (g.first && cfg && *g.first == *cfg)) {
                g.second.push_back(c);
                found = true;
                break;
            }
        if (!found) groups.push_back({cfg, {c}});
    }
    std::vector<std::string> said, problems;
    for (auto& g : groups) {
        std::vector<std::string> parts;  // each channel's text where they load one at a time, else the group's
        const std::string s = filter_apply(g.first.get(), g.second, &parts);
        if (!s.empty() && s != "no filter") said.push_back(s);
        if (parts.empty()) parts.push_back(s);
        // a problem is a channel's text that is neither a load that worked ("applied") nor "no filter": judged per
        // channel, since a group's joined text such as "no filter; applied: compensation, 6 biquads" is neither
        for (const std::string& p : parts)
            if (is_problem(p)) problems.push_back(p);
    }
    // what went wrong in this reload alone, for the Calibration page's reply (a load that worked says "applied")
    g_problems = problems;
    G->state_dirty = true;
    if (keep_message) return join(said);
    if (!said.empty()) {
        g_message = join(said);
        g_level = problems.empty() ? "ok" : "error";
    }
    return g_message;
}

const std::vector<std::string>& filter_problems() { return g_problems; }
void filter_clear_problems() { g_problems.clear(); }

bool filter_applied_cfg(int ch, FilterCfg* out) {
    auto it = g_applied.find(ch);
    if (it == g_applied.end()) return false;
    *out = it->second;
    return true;
}

// ---- the filter_view message ------------------------------------------------------------------------------------------------

std::string filter_view_text(const FilterRequest& req) {
    // {type: "filter_view", fs, channel, applied: {cfg, summary, plots}, preview: {cfg, summary, problems, plots}}:
    // the applied filter of the first channel asked for, and the settings the page is editing.
    const double fs = filter_input_fs();
    if (fs <= 0.0) return "";
    const std::vector<int> chans = channels_of(req);
    const int ch = chans.empty() ? 0 : chans[0];
    const bool want_time = req.want_time;
    std::shared_ptr<const FilterDesign> d;
    auto it = g_design.find(ch);
    // (Sample rates are whole numbers of hertz, so a difference below 0.5 Hz means the same rate; a design choice.)
    if (it != g_design.end() && std::fabs(g_fs - fs) < 0.5) d = it->second;
    std::shared_ptr<const FilterAnalysis> plots;
    // the applied design changes only on an apply: analyse it once
    const bool cached = d && g_plots && g_plots_serial == d->serial && g_plots_fs == fs && g_plots_time == want_time;
    if (cached) plots = g_plots;
    const bool preview = req.has_highpass || req.has_lowpass || req.has_imported;
    // The plots are computed with the lock released, as the Python gateway computes them in a worker thread
    // (asyncio.to_thread); only copies of the state are used meanwhile.
    gw_unlock();
    if (d && !cached) plots = std::make_shared<FilterAnalysis>(filter_analysis(*d, fs, want_time));
    FilterDesign p;
    std::shared_ptr<FilterAnalysis> pplots;
    if (preview) {
        p = filter_design(req.cfg, fs);
        if (p.problems.empty() && filter_cfg_on(p.cfg))
            pplots = std::make_shared<FilterAnalysis>(filter_analysis(p, fs, want_time));
    }
    gw_lock();
    if (d && !cached) {
        g_plots = plots;
        g_plots_serial = d->serial;
        g_plots_fs = fs;
        g_plots_time = want_time;
    }
    // json.dumps(out, allow_nan=False): a value that is not finite makes the error reply instead
    const char* bad = nullptr;
    if ((d && !filter_analysis_finite(*plots)) || (pplots && !filter_analysis_finite(*pplots))) bad = "nan";
    const FilterCfg* cfgs[2] = {d ? &d->cfg : nullptr, preview ? &p.cfg : nullptr};
    for (const FilterCfg* c : cfgs)
        if (c != nullptr && bad == nullptr)
            for (double v : {c->highpass.corner_hz, c->lowpass.corner_hz})
                if (!std::isfinite(v) && bad == nullptr) bad = std::isnan(v) ? "nan" : v > 0 ? "inf" : "-inf";
    yyjson_mut_doc* doc = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* out = yyjson_mut_obj(doc);
    jset_str(doc, out, "type", "filter_view");
    jset_num(doc, out, "fs", fs);
    jset_int(doc, out, "channel", ch);
    jset_null(doc, out, "applied");
    jset_null(doc, out, "preview");
    if (bad != nullptr) {  // a design that cannot be sent: its settings and the reason
        yyjson_mut_val* pv = yyjson_mut_obj(doc);
        jset_val(doc, pv, "cfg", filter_cfg_json(doc, req.cfg));
        jset_str(doc, pv, "summary", "");
        yyjson_mut_val* pr = yyjson_mut_arr(doc);
        const std::string why = std::string("Out of range float values are not JSON compliant: ") + bad;
        yyjson_mut_arr_append(pr, yyjson_mut_strncpy(doc, why.data(), why.size()));
        jset_val(doc, pv, "problems", pr);
        jset_null(doc, pv, "plots");
        jset_val(doc, out, "preview", pv);
    } else {
        if (d) {
            yyjson_mut_val* ap = yyjson_mut_obj(doc);
            jset_val(doc, ap, "cfg", filter_cfg_json(doc, d->cfg));
            jset_str(doc, ap, "summary", d->summary);
            jset_val(doc, ap, "plots", filter_analysis_json(doc, *plots));
            jset_val(doc, out, "applied", ap);
        }
        if (preview) {
            yyjson_mut_val* pv = yyjson_mut_obj(doc);
            jset_val(doc, pv, "cfg", filter_cfg_json(doc, p.cfg));
            jset_str(doc, pv, "summary", p.summary);
            yyjson_mut_val* pr = yyjson_mut_arr(doc);
            for (const std::string& s : p.problems)
                yyjson_mut_arr_append(pr, yyjson_mut_strncpy(doc, s.data(), s.size()));
            jset_val(doc, pv, "problems", pr);
            if (pplots)
                jset_val(doc, pv, "plots", filter_analysis_json(doc, *pplots));
            else
                jset_null(doc, pv, "plots");
            jset_val(doc, out, "preview", pv);
        }
    }
    std::string text = json_text(doc, out);
    yyjson_mut_doc_free(doc);
    return text;
}

// _send_filter_view: the requests of one page coalesced: while its plots are computed, a newer request replaces the
// waiting one, and only the newest is computed next, so that plots arrive in order and keep up with a drag. key: the
// page (0, a request no page sent: none), or -1 for every page that shows the "filter" view.
static void send_filter_view(const FilterRequest& req, int key) {
    auto it = g_views.find(key);
    if (it != g_views.end()) {
        it->second = std::make_shared<FilterRequest>(req);
        return;
    }
    g_views[key] = nullptr;
    FilterRequest cur = req;
    while (true) {
        const std::string text = filter_view_text(cur);
        if (!text.empty()) {
            if (key >= 0)
                send_page(key, text, false);
            else
                send_view(V_FILTER, text, false);
        }
        auto w = g_views.find(key);
        if (w == g_views.end() || !w->second) break;
        cur = *w->second;
        w->second.reset();
    }
    g_views.erase(key);
}

// ---- the part's functions (modules.h) ---------------------------------------------------------------------------------------

void filter_init() {}

bool filter_handle(const char* kind, const Msg* m) {
    // Page message {type: "filter", action: "preview" | "apply" | "off", highpass, lowpass, channels, time: bool}
    // (interfaces.md, Section 20.5). A preview is designed here and answered to that page alone; apply and off go to
    // the engine and every page that shows the "filter" view gets the new plots.
    if (std::strcmp(kind, "filter") != 0) return false;
    const std::string action = mstr(m, "action", "");
    FilterRequest req;
    std::string error;
    if (!filter_request_from(m, &req, &error)) {
        // a malformed request is not dropped in silence: the shared header shows this on every page (gateway.py's
        // WebSocket handler)
        G->request_message = clock_text() + ": a filter request was not understood (" + error + ")";
        G->state_dirty = true;
        return true;
    }
    if (action == "apply" || action == "off") {
        std::vector<std::string> parts;  // each channel's text where an equaliser loads them one at a time
        g_message = filter_apply(action == "apply" ? &req.cfg : nullptr, channels_of(req), &parts);
        if (parts.empty()) parts.push_back(g_message.text);
        g_level = std::any_of(parts.begin(), parts.end(), is_problem) ? "error" : "ok";
        G->state_dirty = true;
        send_filter_view(req, -1);
    } else if (action == "preview") {  // a task of its own, so that the page's next request can replace a waiting one
        // the preview answers the page that asked alone (interfaces.md, Section 8.3); a request no page sent has no one
        // to answer
        const int key = m->page > 0 ? m->page : 0;
        gw_spawn([req, key]() { send_filter_view(req, key); });
    }
    return true;
}

void filter_slot_take(const Result& r) {
    g_seen = r.number;
    g_name = field_text(reinterpret_cast<const char*>(r.raw_header) + 160, 64);
    std::map<int, SlotRow> slot;
    const uint32_t channels = r.h.channels;
    const size_t total = r.values.size() / sizeof(double);
    const size_t pts = channels > 0 ? total / channels : 0;
    const double* v = r.f64();
    for (uint32_t c = 0; c < channels && pts > FC_PARALLEL; ++c) {
        const double* row = v + c * pts;
        const int64_t flags = static_cast<int64_t>(row[FC_FLAGS]);
        SlotRow s;
        s.set = (flags & 1) != 0;
        s.settled = (flags & 2) != 0;
        s.other_rate = (flags & 4) != 0;
        s.start = static_cast<int64_t>(row[FC_START]);
        s.settled_index = static_cast<int64_t>(row[FC_SETTLED]);
        s.settle_s = row[FC_SETTLE_S];
        s.sections = static_cast<int64_t>(row[FC_SECTIONS]);
        s.parallel = static_cast<int64_t>(row[FC_PARALLEL]);
        s.taps = static_cast<int64_t>(row[FC_TAPS]);
        slot[static_cast<int>(c)] = s;
    }
    g_slot = slot;
    G->state_dirty = true;
}

void filter_tick(double t) {
    // _read_filter_slot: the engine's filter slot (Section 20.3): per channel whether a filter is set, has settled or
    // was set for another rate, where it started and settled; and the filtered stream's name.
    (void)t;
    if (G->results == nullptr || results_slot(G->results, "filter") == nullptr) return;
    Result r;
    if (!results_read_slot(G->results, "filter", g_seen, &r)) return;
    filter_slot_take(r);
}

void filter_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    // The state message's field "filter" (Section 20.5): small, for every page; the plots go in filter_view.
    yyjson_mut_val* f = yyjson_mut_obj(d);
    jset_bool(d, f, "active", !g_applied.empty());
    yyjson_mut_val* per = yyjson_mut_obj(d);
    std::set<std::string> summaries;
    for (const auto& kv : g_applied) {
        auto it = g_design.find(kv.first);
        const std::string summary = it != g_design.end() ? it->second->summary : "";
        yyjson_mut_val* c = yyjson_mut_obj(d);
        jset_str(d, c, "summary", summary);
        jset_val(d, c, "cfg", filter_cfg_json(d, kv.second));
        jset_val(d, per, std::to_string(kv.first).c_str(), c);
        summaries.insert(summary);
    }
    jset_val(d, f, "channels", per);
    jset_str(d, f, "summary", summaries.empty() ? "no filter" : summaries.size() == 1 ? *summaries.begin()
                                                                                     : "different on each channel");
    jset_num(d, f, "fs", g_fs);
    jset_reply(d, f, "message", g_message, "filter.message");
    jset_str(d, f, "level", g_level);
    yyjson_mut_val* eng = yyjson_mut_obj(d);
    for (const auto& kv : g_slot) {
        const SlotRow& s = kv.second;
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "set", s.set);
        jset_bool(d, o, "settled", s.settled);
        jset_bool(d, o, "other_rate", s.other_rate);
        jset_int(d, o, "start", s.start);
        jset_int(d, o, "settled_index", s.settled_index);
        jset_num(d, o, "settle_s", s.settle_s);
        jset_int(d, o, "sections", s.sections);
        jset_int(d, o, "parallel", s.parallel);
        jset_int(d, o, "taps", s.taps);
        jset_val(d, eng, std::to_string(kv.first).c_str(), o);
    }
    jset_val(d, f, "engine", eng);
    jset_str(d, f, "mapping", g_name);
    jset_bool(d, f, "fra_filtered", g_fra_filtered);
    yyjson_mut_val* types = yyjson_mut_obj(d);
    for (int i = 0; i < 4; ++i) jset_str(d, types, kTypeKeys[i], kTypeNames[i]);
    jset_val(d, f, "types", types);
    yyjson_mut_val* side_types = yyjson_mut_obj(d);
    yyjson_mut_val* sh = yyjson_mut_arr(d);
    for (const char* t : kHighpassTypes) yyjson_mut_arr_append(sh, yyjson_mut_str(d, t));
    yyjson_mut_val* sl = yyjson_mut_arr(d);
    for (const char* t : kLowpassTypes) yyjson_mut_arr_append(sl, yyjson_mut_str(d, t));
    jset_val(d, side_types, "highpass", sh);
    jset_val(d, side_types, "lowpass", sl);
    jset_val(d, f, "side_types", side_types);
    // the presets (input_filter.py, PRESETS): their labels, and their settings as given (a side may be only "on"). The
    // labels are short names (ui_audit.md, FLT-13); what each sets and why it is there are in the Filters page's
    // bubble on its Preset list, and no commercial instrument is named.
    // (The three are plan Section 27.7's presets, the user's choice in Table 52: ac coupling of first order at 1 Hz,
    // of second order at 4.1 Hz, and the audio band of a fourth-order 20 Hz high-pass with an eighth-order 20 kHz
    // low-pass.)
    struct Preset {
        const char* key;
        const char* label;
        FilterSide hp;
        bool lp_only_off;
        FilterSide lp;
    };
    static const Preset kPresets[] = {
        {"ac_1hz", "AC coupling, 1 Hz", {true, "butterworth", 1, 1.0}, true, {false, "", 0, 0.0}},
        {"ac_4hz", "AC coupling, 4.1 Hz", {true, "butterworth", 2, 4.1}, true, {false, "", 0, 0.0}},
        {"audio", "Audio band, 20 Hz to 20 kHz", {true, "butterworth", 4, 20.0}, false,
         {true, "butterworth", 8, 20000.0}},
    };
    yyjson_mut_val* presets = yyjson_mut_obj(d);
    yyjson_mut_val* preset_settings = yyjson_mut_obj(d);
    for (const Preset& p : kPresets) {
        jset_str(d, presets, p.key, p.label);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_val(d, o, "highpass", side_json(d, p.hp));
        if (p.lp_only_off) {
            yyjson_mut_val* lo = yyjson_mut_obj(d);
            jset_bool(d, lo, "on", false);
            jset_val(d, o, "lowpass", lo);
        } else {
            jset_val(d, o, "lowpass", side_json(d, p.lp));
        }
        jset_val(d, preset_settings, p.key, o);
    }
    jset_val(d, f, "presets", presets);
    jset_val(d, f, "preset_settings", preset_settings);
    yyjson_mut_val* lim = yyjson_mut_obj(d);
    jset_num(d, lim, "min_corner_hz", kFilterMinCornerHz);
    jset_num(d, lim, "max_corner_fs", kFilterMaxCornerFs);
    jset_int(d, lim, "max_order", kFilterMaxOrder);
    jset_val(d, f, "limits", lim);
    yyjson_mut_val* comp = yyjson_mut_obj(d);  // the equalisers loaded (Section 22.2)
    if (g_eq != nullptr && g_eq->compensation_state != nullptr) g_eq->compensation_state(d, comp);
    jset_val(d, f, "compensation", comp);
    jset_val(d, m, "filter", f);
}

void filter_stream_attached(double rate) {
    // designed for another rate: the engine has switched it off; or an equaliser must be designed for this rate
    // (the 0.5 Hz tolerance tells whole-hertz rates apart, as in filter_view_text; a design choice)
    if ((!g_applied.empty() && std::fabs(rate - g_fs) > 0.5) || calibration_needs_reload())
        gw_spawn([]() { filter_reload_all(); });
}

void filter_engine_setup() {
    // the input filter a page applied (Section 20), the equalisers (Section 22)
    if (!g_applied.empty() || eq_compensation_on()) filter_reload_all();
}

bool filter_has_name() { return !g_name.empty(); }

// The results mapping closed: a new engine's mapping counts its results from 0, so its filter slot is read from its
// first result rather than once its count passes the old engine's.
void filter_results_closed() { g_seen = 0; }

// ---- for the FRA ------------------------------------------------------------------------------------------------------------

FilterRatio filter_ratio(int response, int ref) {
    FilterRatio r;
    auto a = g_design.find(response);
    if (a != g_design.end()) r.response = a->second;
    if (ref >= 0) {
        auto b = g_design.find(ref);
        if (b != g_design.end()) r.reference = b->second;
    }
    r.fs = g_fs;
    return r;
}

void filter_ratio_eval(const FilterRatio& r, const double* f, size_t n, std::complex<double>* out) {
    std::vector<cplx> hr(n, cplx(1.0, 0.0)), hq(n, cplx(1.0, 0.0));
    if (r.response && r.fs > 0) filter_response(*r.response, f, n, r.fs, hr.data());
    if (r.reference && r.fs > 0) filter_response(*r.reference, f, n, r.fs, hq.data());
    for (size_t i = 0; i < n; ++i) out[i] = cdiv(hr[i], hq[i]);
}

void filter_correction(int ch, const double* f, size_t n, std::complex<double>* out) {
    auto it = g_design.find(ch);
    if (it == g_design.end() || g_fs <= 0.0) {
        for (size_t i = 0; i < n; ++i) out[i] = cplx(1.0, 0.0);
        return;
    }
    filter_response(*it->second, f, n, g_fs, out);
}

double filter_applied_fs() { return g_fs; }
bool filter_active() { return !g_applied.empty(); }
void filter_set_fra_filtered(bool on) { g_fra_filtered = on; }
bool filter_fra_filtered() { return g_fra_filtered; }
