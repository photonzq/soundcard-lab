// The generator filters' designs and responses: a port of frontend/scm_client/genfilter.py, with the parts of
// scm_client/input_filter.py and of SciPy it needs (see genfilter_design.h). Each function names the Python function
// it follows; where SciPy's or NumPy's order of operations decides the last bits of a value, the same order is kept,
// so that the sections sent to the engine agree with the Python gateway's to rounding.
//
// The counterparts named below were read at fixed versions, and line numbers refer to them: SciPy at tag v1.18.1 and
// NumPy at tag v2.4.6 (both BSD-3-Clause licence), LAPACK at Reference-LAPACK tag v3.12.1 (modified BSD licence),
// CPython at tag v3.13.0 (PSF licence). Several functions here repeat filter_design.cpp's ports (buttap, besselap,
// zpk2sos, brentq); that file carries the derivations, and the comments here name only what differs. Unlike
// filter_design.cpp, this file uses std::complex's own * and /, whose formulas the C++ library chooses, so its
// complex arithmetic agrees with NumPy's to rounding rather than operation for operation.
#include "genfilter_design.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>

#include "fft.h"

// pi rounded to double, Python's repr of math.pi and np.pi.
static const double kPi = 3.141592653589793;

const char* const kGfdSlotNames[kGfdSlotCount] = {"tone0",   "tone1",   "tone2",   "tone3",   "source0",
                                                  "source1", "source2", "source3", "source4", "source5",
                                                  "source6", "source7", "fra"};

int gfd_slot_index(const std::string& slot) {
    for (int i = 0; i < kGfdSlotCount; ++i)
        if (slot == kGfdSlotNames[i]) return i;
    return -1;
}

// ---- settings the contract leaves open, chosen in genfilter.py (interfaces.md, Section 25.4) -------------------------

// interfaces.md, Section 25.4, "As built, the gateway settles what the table leaves open", lists these values; they
// are design choices. 0.1 Hz and 0.45 fs are the input filter's corner limits, the user's decisions (plan
// Section 27.10, Table 52: the lowest high-pass corner 0.1 Hz, the highest low-pass corner 0.45 fs); Q from 0.1 to
// 100, the cookbook gains within +-30 dB, the graphic bands within +-18 dB (plan Section 31.5), a response's levels
// within +-60 dB and at most 256 points, and its taps odd from 15 to 4095 (4095 being the FIR limit of Section 25.1;
// an odd length, because a symmetric FIR of even length has a zero at fs/2, plan Section 64.1) are design choices.
// The plots start at 10 Hz (Section 25.4).
static const double kMinFreqHz = 0.1;   // input_filter.MIN_CORNER_HZ
static const double kMaxFreqFs = 0.45;  // input_filter.MAX_CORNER_FS
static const double kMinQ = 0.1, kMaxQ = 100.0;
static const double kMaxGainDb = 30.0;
static const double kGraphicMaxDb = 18.0;
static const double kResponseMaxDb = 60.0;
static const int kResponseMaxPoints = 256;
static const int kResponseTapsLo = 15, kResponseTapsHi = 4095;
static const double kPlotFMin = 10.0;
// The input filter's limits (input_filter.py, Section 27.10).
// (Orders 1 to 8: plan Table 52; at most 255 taps: the engine's FIR limit, kFilterMaxTaps, plan Section 27.3.)
static const int kIfMaxOrder = 8;
static const int kIfMaxTaps = 255;

static const char* const kKinds[] = {"highpass", "lowpass", "peaking",  "notch",       "lowshelf",
                                     "highshelf", "graphic", "response", "coefficients"};
static const char* const kKindNames[] = {"high-pass",  "low-pass",          "peaking",
                                         "notch",      "low shelf",         "high shelf",
                                         "graphic equaliser", "FIR from a response", "coefficients"};
static const int kKindCount = static_cast<int>(sizeof(kKinds) / sizeof(kKinds[0]));

static int kind_index(const std::string& k) {
    for (int i = 0; i < kKindCount; ++i)
        if (k == kKinds[i]) return i;
    return -1;
}

static const char* kind_name(const std::string& k) {
    int i = kind_index(k);
    return i >= 0 ? kKindNames[i] : "";
}

static const char* type_name(const std::string& t) {  // input_filter.TYPES
    if (t == "butterworth") return "Butterworth";
    if (t == "bessel") return "Bessel (bilinear)";
    if (t == "bessel_step") return "Bessel (step-invariant)";
    if (t == "gaussian") return "Gaussian FIR";
    return "";
}

static bool side_type_ok(const std::string& side, const std::string& t) {  // input_filter.SIDE_TYPES
    if (t == "butterworth" || t == "bessel") return true;
    return side == "lowpass" && (t == "bessel_step" || t == "gaussian");
}

// ---- Python's texts of numbers ----------------------------------------------------------------------------------------

std::string gfd_fmt_g(double v, int precision) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*g", precision, v);
    return buf;
}

static std::string fmt_f(double v, int decimals) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*f", decimals, v);
    return buf;
}

std::string gfd_hz(double f) { return f >= 1000 ? gfd_fmt_g(f / 1000, 4) + " kHz" : gfd_fmt_g(f, 4) + " Hz"; }

static std::string db_text(double g) {  // genfilter._db: f"{g:+.3g} dB"
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%+.3g dB", g);
    return buf;
}

// Python's repr of a float: the shortest text that reads back to the same value, in fixed notation for decimal
// exponents from -4 to 15 and with ".0" when it has no fraction.
// (CPython v3.13.0, Python/pystrtod.c, format_float_short: repr is mode 'r', the shortest round-trip digits, and
// switches to exponent notation when decpt <= -4 or decpt > 16, lines 1093-1100, where decpt is the decimal exponent
// plus one; the ".0" is add_dot_0_if_integer, line 1116.) The loop below finds the shortest digit count p for which
// the correctly rounded p-digit decimal reads back as v, which is the length of the shortest round-trip string, by
// asking printf for 1, 2, ... significant digits; 17 digits always suffice for a double.
static std::string py_float_repr(double v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
    char buf[64];
    int p = 1;
    for (; p <= 17; ++p) {
        std::snprintf(buf, sizeof(buf), "%.*e", p - 1, v);
        if (std::strtod(buf, nullptr) == v) break;
    }
    int exp10 = std::atoi(std::strchr(buf, 'e') + 1);
    if (exp10 >= -4 && exp10 < 16) {
        int dec = p - 1 - exp10;
        std::snprintf(buf, sizeof(buf), "%.*f", dec > 0 ? dec : 0, v);
        std::string s = buf;
        if (s.find('.') == std::string::npos) s += ".0";
        return s;
    }
    std::string s = buf;  // d.ddde+XX, as Python writes it
    return s;
}

static std::string py_repr(yyjson_val* v);

static std::string py_str_val(yyjson_val* v) {  // str() of a JSON value as Python holds it
    if (v != nullptr && yyjson_is_str(v)) return std::string(yyjson_get_str(v), yyjson_get_len(v));
    return py_repr(v);
}

static std::string py_repr(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "None";
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? "True" : "False";
    if (yyjson_is_int(v)) {
        if (yyjson_is_uint(v)) return std::to_string(yyjson_get_uint(v));
        return std::to_string(yyjson_get_sint(v));
    }
    if (yyjson_is_real(v)) return py_float_repr(yyjson_get_real(v));
    if (yyjson_is_str(v)) {
        std::string s(yyjson_get_str(v), yyjson_get_len(v));
        bool sq = s.find('\'') != std::string::npos, dq = s.find('"') != std::string::npos;
        char q = (sq && !dq) ? '"' : '\'';
        std::string out(1, q);
        for (char c : s) {
            if (c == '\\' || (c == q)) out += '\\';
            if (c == '\n') {
                out += "\\n";
                continue;
            }
            out += c;
        }
        out += q;
        return out;
    }
    if (yyjson_is_arr(v)) {
        std::string out = "[";
        size_t i, n;
        yyjson_val* e;
        yyjson_arr_foreach(v, i, n, e) {
            if (i) out += ", ";
            out += py_repr(e);
        }
        return out + "]";
    }
    if (yyjson_is_obj(v)) {
        std::string out = "{";
        size_t i, n;
        yyjson_val *k, *e;
        yyjson_obj_foreach(v, i, n, k, e) {
            if (i) out += ", ";
            out += py_repr(k) + ": " + py_repr(e);
        }
        return out + "}";
    }
    return "?";
}

// float(x) as Python converts a JSON value: numbers, booleans and numeric strings; false for anything else.
// (Python's float() accepts an underscore only singly between two digits, by the grammar digit (["_"] digit)* of
// PEP 515, https://peps.python.org/pep-0515/, sections "Literal Grammar" and "Constructors"; this drops every
// underscore and so accepts a few texts Python refuses, such as "1__0" or "_10". input_filter.cpp's py_float keeps
// Python's rule.)
static bool py_float(yyjson_val* v, double* out) {
    if (v == nullptr) return false;
    if (yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1.0 : 0.0;
        return true;
    }
    if (yyjson_is_num(v)) {
        *out = yyjson_get_num(v);
        return true;
    }
    if (yyjson_is_str(v)) {
        std::string s(yyjson_get_str(v), yyjson_get_len(v));
        std::string t;
        for (char c : s)
            if (c != '_') t += c;
        const char* p = t.c_str();
        while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') ++p;
        if (*p == 0) return false;
        char* end = nullptr;
        double x = std::strtod(p, &end);
        if (end == p) return false;
        while (*end == ' ' || *end == '\t' || *end == '\n' || *end == '\r') ++end;
        if (*end != 0) return false;
        *out = x;
        return true;
    }
    return false;
}

static bool py_truth(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return false;
    if (yyjson_is_bool(v)) return yyjson_get_bool(v);
    if (yyjson_is_num(v)) return yyjson_get_num(v) != 0.0;
    if (yyjson_is_str(v)) return yyjson_get_len(v) > 0;
    if (yyjson_is_arr(v)) return yyjson_arr_size(v) > 0;
    if (yyjson_is_obj(v)) return yyjson_obj_size(v) > 0;
    return false;
}

static int64_t to_int64(double v) {  // int() of a finite float, kept within 64 bits
    // 9.2e18 is a design choice just below INT64_MAX = 9.223e18, so that the cast below cannot overflow; any value that
    // large is refused later as an order or a tap count either way.
    double t = std::trunc(v);
    if (t >= 9.2e18) return INT64_C(9200000000000000000);
    if (t <= -9.2e18) return -INT64_C(9200000000000000000);
    return static_cast<int64_t>(t);
}

// ---- small numerical helpers ------------------------------------------------------------------------------------------

// numpy.linspace(start, stop, num): i * step + start, the last exactly stop.
// (numpy/_core/function_base.py, lines 150-176, v2.4.6; NumPy's branch for a step that underflows to 0, lines 155-161,
// is left out, since the callers' spans are never that small; filter_design.cpp's np_linspace has it.)
static std::vector<double> linspace(double start, double stop, int num) {
    std::vector<double> y(num > 0 ? num : 0);
    if (num == 1) {
        y[0] = start;
        return y;
    }
    double step = (stop - start) / (num - 1);
    for (int i = 0; i < num; ++i) y[i] = i * step + start;
    if (num > 1) y[num - 1] = stop;
    return y;
}

// numpy.logspace and numpy.geomspace as in filter_design.cpp (function_base.py, lines 300-302 and 436-446).
static std::vector<double> logspace(double start, double stop, int num) {
    std::vector<double> y = linspace(start, stop, num);
    for (double& v : y) v = std::pow(10.0, v);
    return y;
}

static std::vector<double> geomspace(double start, double stop, int num) {
    std::vector<double> y = logspace(std::log10(start), std::log10(stop), num);
    if (num > 0) y[0] = start;
    if (num > 1) y[num - 1] = stop;
    return y;
}

static double polyval_inc(double x, const double* c, int n) {  // numpy.polynomial.polynomial.polyval: c0 + c1 x + ...
    // (numpy/polynomial/polynomial.py, lines 755-758, v2.4.6: c0 = c[-1], then c0 = c[-i] + c0 * x, the same products
    // and sums as r * x + c[i] here, since addition is commutative in IEEE arithmetic.)
    double r = c[n - 1];
    for (int i = n - 2; i >= 0; --i) r = r * x + c[i];
    return r;
}

static double sixdig(double v) {  // genfilter._sig: float(f"{v:.6g}"), NaN for a value that is not finite
    if (!std::isfinite(v)) return NAN;
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.6g", v);
    return std::strtod(buf, nullptr);
}

// numpy's complex expm1: expm1(x) cos(y) - 2 sin^2(y / 2) + i exp(x) sin(y).
// (NumPy's nc_expm1, numpy/_core/src/umath/funcs.inc.src, lines 334-340, v2.4.6, operation for operation.) Derivation:
// exp(x + i y) - 1 = (e^x cos y - 1) + i e^x sin y, and e^x cos y - 1 = (e^x - 1) cos y + (cos y - 1) with
// cos y - 1 = -2 sin^2(y/2). Both terms are then formed without the cancellation of e^x cos y against 1, which for a
// pole far below the sample rate (|p T| ~ 1e-5 or less) would lose most digits of d = (r / p) expm1(p T).
static GfComplex cexpm1(GfComplex z) {
    double a = std::sin(z.imag() / 2);
    return GfComplex(std::expm1(z.real()) * std::cos(z.imag()) - 2 * a * a, std::exp(z.real()) * std::sin(z.imag()));
}

static bool is_real(GfComplex z) { return z.imag() == 0.0; }  // numpy.isreal

// ---- the roots of a quadratic as numpy.roots gives them -------------------------------------------------------------

// Fortran SIGN(a, b) as the LAPACK that NumPy ships evaluates it: a negative zero counts as positive.
// (It matters only for b = -0.0. In gfd_poly_roots, b is the quadratic's -c1/c0 and p in dlanv2 below is half of it,
// which is -0.0 for c1 = 0 and c0 > 0; the sign then picks which of two real roots +-r comes first.)
static double fsign(double a, double b) { return b >= 0 ? std::fabs(a) : -std::fabs(a); }

// LAPACK's dlanv2 on the 2 x 2 matrix [[a, b], [c, d]]: its eigenvalues in the order LAPACK returns them, which is
// the order numpy.linalg.eigvals, and so numpy.roots, gives them for a companion matrix of size 2.
// The chain: numpy.roots builds the companion matrix [[-c1/c0, -c2/c0], [1, 0]] and calls eigvals
// (numpy/lib/_polynomial_impl.py, lines 249-254, v2.4.6); eigvals calls LAPACK's dgeev through _umath_linalg
// (numpy/linalg/_linalg.py, line 1248; numpy/linalg/umath_linalg.cpp, call_geev, lines 2150-2154); dgeev balances
// the matrix (DGEBAL with JOB = 'B', Reference-LAPACK v3.12.1, SRC/dgeev.f, line 366) and computes the eigenvalues
// with DHSEQR, which for a small matrix calls DLAHQR (SRC/dhseqr.f, lines 455-467), which hands a 2 x 2 block that
// has split off to DLANV2 (SRC/dlahqr.f, lines 358 and 587). This port follows SRC/dlanv2.f (lines 160-307) branch
// for branch: c = 0 (lines 165-167); b = 0, swapping the
// diagonal (169-179); equal diagonal with b and c of opposite signs, already standard (181-184); otherwise
// z = (p / scale) p + (bcmax / scale) bcmis, the discriminant scaled by scale = max(|p|, |b|, |c|) (188-193), real
// eigenvalues when z >= 4 eps (198-212), else a rotation that makes the diagonal equal and reads the complex pair or a
// nearly equal real pair from the off-diagonal (214-293); the pair is stored as rt1 = (a, +sqrt|b| sqrt|c|),
// rt2 = (d, -...) (299-307). Only the eigenvalues are kept, so the rotation's cs and sn after the last step are not
// formed. Three differences from LAPACK: the matrix is not balanced first (balancing scales b and c by powers of two,
// so the computed eigenvalues can differ from NumPy's in the last bits); the loop of lines 219-235, which rescales
// sigma and temp when either reaches SAFMX2 = 2^485 or falls to SAFMN2 = 2^-485 (lines 162-164 with SAFMIN = 2^-1022
// and EPS = 2^-52), is left out, harmless for the coefficients of a section; and lines 256-259 parenthesise two
// products against fused multiply-adds (LAPACK issue 1031), which this C++ leaves to the compiler's contraction
// setting.
static void dlanv2(double a, double b, double c, double d, GfComplex* rt1, GfComplex* rt2) {
    // DLAMCH('P') = eps * base, the spacing of doubles at 1, 2^-52 = 2.220446049250313e-16 (dlanv2.f, line 161;
    // INSTALL/dlamch.f, lines 100-106 and 123-124: EPSILON(0d0) * 0.5 * RADIX).
    const double eps = 2.220446049250313e-16;  // dlamch('P')
    // MULTPL = 4 (dlanv2.f, line 143): a z below 4 eps is too close to rounding to decide between real and complex,
    // and goes to the rotation branch, which handles both.
    const double multpl = 4.0;
    if (c == 0.0) {
    } else if (b == 0.0) {
        std::swap(a, d);
        b = -c;
        c = 0.0;
    } else if ((a - d) == 0.0 && fsign(1.0, b) != fsign(1.0, c)) {
    } else {
        double temp = a - d;
        double p = 0.5 * temp;
        double bcmax = std::max(std::fabs(b), std::fabs(c));
        double bcmis = std::min(std::fabs(b), std::fabs(c)) * fsign(1.0, b) * fsign(1.0, c);
        double scale = std::max(std::fabs(p), bcmax);
        double z = (p / scale) * p + (bcmax / scale) * bcmis;
        if (z >= multpl * eps) {  // real eigenvalues
            z = p + fsign(std::sqrt(scale) * std::sqrt(z), p);
            a = d + z;
            d = d - (bcmax / z) * bcmis;
            b = b - c;
            c = 0.0;
        } else {  // complex, or real and (almost) equal
            double sigma = b + c;
            double tau = std::hypot(sigma, temp);
            double cs = std::sqrt(0.5 * (1.0 + std::fabs(sigma) / tau));
            double sn = -(p / (tau * cs)) * fsign(1.0, sigma);
            double aa = a * cs + b * sn, bb = -a * sn + b * cs;
            double cc = c * cs + d * sn, dd = -c * sn + d * cs;
            a = aa * cs + cc * sn;
            b = bb * cs + dd * sn;
            c = -aa * sn + cc * cs;
            d = -bb * sn + dd * cs;
            temp = 0.5 * (a + d);
            a = temp;
            d = temp;
            if (c != 0.0) {
                if (b != 0.0) {
                    if (fsign(1.0, b) == fsign(1.0, c)) {  // real eigenvalues
                        double sab = std::sqrt(std::fabs(b)), sac = std::sqrt(std::fabs(c));
                        p = fsign(sab * sac, c);
                        a = temp + p;
                        d = temp - p;
                        b = b - c;
                        c = 0.0;
                    }
                } else {
                    b = -c;
                    c = 0.0;
                }
            }
        }
    }
    if (c == 0.0) {
        *rt1 = GfComplex(a, 0.0);
        *rt2 = GfComplex(d, 0.0);
    } else {
        double im = std::sqrt(std::fabs(b)) * std::sqrt(std::fabs(c));
        *rt1 = GfComplex(a, im);
        *rt2 = GfComplex(d, -im);
    }
}

std::vector<GfComplex> gfd_poly_roots(const double* c, int n) {
    std::vector<GfComplex> out;
    int first = 0, last = n - 1;
    while (first < n && c[first] == 0.0) ++first;
    if (first >= n) return out;
    while (last > first && c[last] == 0.0) --last;
    int trailing = n - 1 - last;
    int len = last - first + 1;
    if (len == 2) {
        out.push_back(GfComplex(-c[first + 1] / c[first], 0.0));
    } else if (len == 3) {
        // The companion matrix of numpy.roots (lines 252-253): first row -p[1:] / p[0], ones on the subdiagonal.
        GfComplex r1, r2;
        dlanv2(-c[first + 1] / c[first], -c[first + 2] / c[first], 1.0, 0.0, &r1, &r2);
        out.push_back(r1);
        out.push_back(r2);
    } else if (len > 3) {
        // not needed for sections: numpy.roots of higher degree is not ported
    }
    for (int i = 0; i < trailing; ++i) out.push_back(GfComplex(0.0, 0.0));
    return out;
}

// ---- Brent's method (scipy.optimize.brentq, its C code) and the secant method (scipy.optimize.newton) ----------------

// SciPy's brentq.c (lines 36-130, v1.18.1) line for line; filter_design.cpp's brentq explains each step.
bool gfd_brentq(GfdFunc f, void* data, double xa, double xb, double xtol, double* root) {
    // SciPy's defaults _rtol = 4 * np.finfo(float).eps = 4 * 2^-52 and _iter = 100 (_zeros_py.py, lines 9-11).
    const double rtol = 4 * 2.220446049250313e-16;
    const int iter = 100;
    double xpre = xa, xcur = xb, xblk = 0., fblk = 0., spre = 0., scur = 0.;
    double fpre = f(xpre, data), fcur = f(xcur, data);
    if (fpre == 0) {
        *root = xpre;
        return true;
    }
    if (fcur == 0) {
        *root = xcur;
        return true;
    }
    if (std::signbit(fpre) == std::signbit(fcur)) return false;  // ValueError in SciPy
    for (int i = 0; i < iter; ++i) {
        if (fpre != 0 && fcur != 0 && (std::signbit(fpre) != std::signbit(fcur))) {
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
        double delta = (xtol + rtol * std::fabs(xcur)) / 2;
        double sbis = (xblk - xcur) / 2;
        if (fcur == 0 || std::fabs(sbis) < delta) {
            *root = xcur;
            return true;
        }
        if (std::fabs(spre) > delta && std::fabs(fcur) < std::fabs(fpre)) {
            double stry;
            if (xpre == xblk) {
                stry = -fcur * (xcur - xpre) / (fcur - fpre);  // interpolate
            } else {
                double dpre = (fpre - fcur) / (xpre - xcur);  // extrapolate
                double dblk = (fblk - fcur) / (xblk - xcur);
                stry = -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre));
            }
            if (2 * std::fabs(stry) < std::min(std::fabs(spre), 3 * std::fabs(sbis) - delta)) {
                spre = scur;  // good short step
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
        fcur = f(xcur, data);
    }
    *root = xcur;  // SciPy raises RuntimeError here; the designs never get here
    return true;
}

// scipy.optimize.newton without a derivative: the secant method from x0 and x0 (1 + 1e-4) + 1e-4, tol 1.48e-8.
// (scipy/optimize/_zeros_py.py, lines 360-401, v1.18.1, with newton's defaults tol = 1.48e-8 and maxiter = 50,
// line 122; filter_design.cpp's besselap_mag explains the two forms of the step. Where SciPy, with its default
// disp = True, raises, when two function values are equal at distinct points (lines 377-385) or after 50 iterations
// (lines 403-405), this returns the midpoint or the last estimate instead; the Bessel normalisation never gets there.)
static double secant(GfdFunc f, void* data, double x0) {
    const double tol = 1.48e-8;
    double p0 = x0, eps = 1e-4;
    double p1 = x0 * (1 + eps);
    p1 += (p1 >= 0 ? eps : -eps);
    double q0 = f(p0, data), q1 = f(p1, data);
    if (std::fabs(q1) < std::fabs(q0)) {
        std::swap(p0, p1);
        std::swap(q0, q1);
    }
    double p = p1;
    for (int itr = 0; itr < 50; ++itr) {
        if (q1 == q0) return (p1 + p0) / 2.0;
        if (std::fabs(q1) > std::fabs(q0))
            p = (-q0 / q1 * p1 + p0) / (1 - q0 / q1);
        else
            p = (-q1 / q0 * p0 + p1) / (1 - q1 / q0);
        if (std::fabs(p - p1) <= tol) return p;
        p0 = p1;
        q0 = q1;
        p1 = p;
        q1 = f(p1, data);
    }
    return p;
}

// ---- the analog prototypes ----------------------------------------------------------------------------------------------

// scipy.signal.buttap (_filter_design.py, lines 4682-4685): p = -exp(i pi m / (2N)), m = -N+1, -N+3, ..., N-1; the
// derivation is at filter_design.cpp's buttap. The angle pi m / (2N) is divided here where NumPy multiplies by
// 1/(2N), and the exponential is std::exp's, so a pole can differ from SciPy's in the last bit (for orders 1 to 8 the
// angle differs only at N = 6, m = +-5).
void gfd_buttap(int n, std::vector<GfComplex>* p) {  // scipy.signal.buttap
    p->clear();
    for (int m = -n + 1; m < n; m += 2) {
        GfComplex e = std::exp(GfComplex(0.0, kPi * m / (2 * n)));
        p->push_back(-e);
    }
}

// The zeros of the ordinary Bessel polynomial y_n(x) = sum_k (n + k)! / ((n - k)! k! 2^k) x^k (scipy's _bessel_zeros):
// the starting points of Campos and Calderon, Aberth's iteration and Newton's on the polynomial (SciPy iterates on the
// modified Bessel function of the second kind, whose zeros in 1/x are the same), then each made the mean of itself
// and its conjugate partner, as SciPy does.
// (SciPy: _campos_zeros, _aberth and _bessel_zeros, _filter_design.py, lines 5130-5230, v1.18.1; the starting points'
// formulas, the Aberth step and the mirror order of the conjugates are derived in filter_design.cpp, campos_zeros and
// bessel_zeros.) This routine differs from filter_design.cpp's and from SciPy's in three ways: the Aberth sweep moves
// each estimate at once, so that later estimates of the same sweep see it (Gauss-Seidel order), where SciPy moves all
// of them after the sweep; its test |alpha| <= 1e-15 max(1, |x|) is relative for |x| > 1 where SciPy's is absolute;
// and the Newton polish evaluates y_n in plain double, where filter_design.cpp uses double-double. The last limits the
// accuracy of the zeros to the rounding of y_n near them: a Python transcription of this routine, run against 40-digit
// roots of y_n (mpmath), left relative errors up to 2.2e-16 for n <= 3, 5.6e-16 for n = 4 and 5, 3.1e-15 for n = 6,
// 7.2e-15 for n = 7 and 2.5e-14 for n = 8, so for the higher orders the poles here can differ from SciPy's by more
// than the last bit. The limits 1e-15 (SciPy's tol) and 50 iterations (SciPy's maxiter, also newton's default) are
// SciPy's values (lines 5155 and 5221; _zeros_py.py, line 122).
static std::vector<GfComplex> bessel_zeros(int n) {
    std::vector<GfComplex> x(n);
    if (n == 1) {
        x[0] = GfComplex(-1.0, 0.0);
    } else {
        const double cs[] = {0, 0, 2, 0, -3, 1};
        const double c3[] = {16, -8};
        const double c2[] = {-24, -12, 12};
        const double c1[] = {8, 24, -12, -2};
        const double c0[] = {0, -6, 0, 5, -1};
        const double cr[] = {0, 0, 2, 1};
        const double ca1[] = {-6, -6};
        double nn = n;
        double s = polyval_inc(nn, cs, 6);
        double b3 = polyval_inc(nn, c3, 2) / s, b2 = polyval_inc(nn, c2, 3) / s, b1 = polyval_inc(nn, c1, 4) / s;
        double b0 = polyval_inc(nn, c0, 5) / s;
        double r = polyval_inc(nn, cr, 4);
        double a1 = polyval_inc(nn, ca1, 2) / r, a2 = 6 / r;
        for (int k = 1; k <= n; ++k) {
            double kk = k;
            double xr = (a2 * kk + a1) * kk;
            double yi = ((b3 * kk + b2) * kk + b1) * kk + b0;
            x[k - 1] = GfComplex(xr, yi);
        }
    }
    // the polynomial's coefficients, lowest first
    // (c_k = (n + k)! / ((n - k)! k! 2^k), computed exactly up to n = 9 as filter_design.cpp, bessel_coeffs, shows.)
    std::vector<double> c(n + 1);
    for (int k = 0; k <= n; ++k) {
        double v = 1.0;
        for (int j = n - k + 1; j <= n + k; ++j) v *= j;  // (n + k)! / (n - k)!
        for (int j = 2; j <= k; ++j) v /= j;
        v /= std::ldexp(1.0, k);
        c[k] = v;
    }
    auto eval = [&](GfComplex z, GfComplex* dp) {
        GfComplex pv(c[n], 0.0), dv(0.0, 0.0);
        for (int k = n - 1; k >= 0; --k) {
            dv = dv * z + pv;
            pv = pv * z + c[k];
        }
        *dp = dv;
        return pv;
    };
    if (n > 1) {
        for (int it = 0; it < 50; ++it) {  // Aberth-Ehrlich
            std::vector<GfComplex> alpha(n);
            bool small = true;
            for (int k = 0; k < n; ++k) {
                GfComplex dp;
                GfComplex pv = eval(x[k], &dp);
                alpha[k] = -pv / dp;
                if (std::abs(alpha[k]) > 1e-15 * std::max(1.0, std::abs(x[k]))) small = false;
            }
            for (int k = 0; k < n; ++k) {
                GfComplex beta(0.0, 0.0);
                for (int j = 0; j < n; ++j)
                    if (j != k) beta += 1.0 / (x[k] - x[j]);
                x[k] += alpha[k] / (1.0 + alpha[k] * beta);
            }
            if (small) break;
        }
    }
    for (int k = 0; k < n; ++k) {  // Newton's method on each zero
        for (int it = 0; it < 50; ++it) {
            GfComplex dp;
            GfComplex pv = eval(x[k], &dp);
            if (pv == GfComplex(0.0, 0.0) || dp == GfComplex(0.0, 0.0)) break;
            GfComplex step = pv / dp;
            x[k] -= step;
            if (std::abs(step) <= 1e-15) break;
        }
    }
    std::vector<GfComplex> out(n);
    for (int k = 0; k < n; ++k) {
        GfComplex partner = std::conj(x[n - 1 - k]);
        out[k] = GfComplex((x[k].real() + partner.real()) / 2, (x[k].imag() + partner.imag()) / 2);
    }
    return out;
}

struct NormData {
    const std::vector<GfComplex>* p;
    double k;
};

// (SciPy's _norm_factor, _filter_design.py, lines 5233-5258: cutoff(w) = |k / prod(i w - p)| - 1/sqrt(2), whose zero
// is the -3 dB frequency of the delay-normalised filter.)
static double norm_cutoff(double w, void* data) {  // scipy's _norm_factor: |H(j w)| - 1/sqrt(2)
    const NormData* nd = static_cast<const NormData*>(data);
    GfComplex prod(1.0, 0.0);
    for (const GfComplex& pi : *nd->p) prod *= GfComplex(0.0, w) - pi;
    return std::abs(nd->k / prod) - 1 / std::sqrt(2.0);
}

// (besselap with norm="mag", _filter_design.py, lines 5345-5362: poles 1/x for the zeros x of y_n, the gain
// a_last = (2n)!/(n! 2^n) of the delay-normalised filter, then poles divided by the -3 dB frequency found from the
// start 1.5 and the gain by its n-th power; filter_design.cpp's besselap_mag derives each step.)
void gfd_besselap_mag(int n, std::vector<GfComplex>* p, double* k) {  // scipy.signal.besselap(n, norm="mag")
    p->clear();
    if (n == 0) {
        *k = 1.0;
        return;
    }
    std::vector<GfComplex> z = bessel_zeros(n);
    for (const GfComplex& zi : z) p->push_back(1.0 / zi);
    double a_last = 1.0;  // (2n)! / n! / 2^n
    for (int j = n + 1; j <= 2 * n; ++j) a_last *= j;
    a_last /= std::ldexp(1.0, n);
    NormData nd{p, a_last};
    double nf = secant(norm_cutoff, &nd, 1.5);
    for (GfComplex& pi : *p) pi /= nf;
    *k = std::pow(nf, -n) * a_last;
}

// ---- zpk2sos (pairing "nearest", digital) -----------------------------------------------------------------------------

// scipy's _cplxreal: the complex values with positive imaginary part (each pair once, averaged), sorted by real part
// and then by the size of the imaginary part, and the real values, sorted.
// (_filter_design.py, lines 1035-1086; filter_design.cpp's cplxreal lists the steps. tol = 100 eps = 2.2e-14 is
// SciPy's, line 1043. Two checks of SciPy are not made here: an unequal count of halves above and below the axis
// returns no pairs, where SciPy raises (lines 1061-1063), and a positive half that does not match its partner's
// conjugate within tol (lines 1079-1081) is averaged anyway. The pair's mean is (zp + conj(zn)) / 2 written out, as
// line 1084.)
static void cplxreal(std::vector<GfComplex> z, std::vector<GfComplex>* zc, std::vector<double>* zr) {
    zc->clear();
    zr->clear();
    if (z.empty()) return;
    const double tol = 100 * 2.220446049250313e-16;
    std::stable_sort(z.begin(), z.end(), [](const GfComplex& a, const GfComplex& b) {
        if (a.real() != b.real()) return a.real() < b.real();
        return std::fabs(a.imag()) < std::fabs(b.imag());
    });
    std::vector<GfComplex> rest, zp, zn;
    for (const GfComplex& v : z) {
        if (std::fabs(v.imag()) <= tol * std::abs(v))
            zr->push_back(v.real());
        else
            rest.push_back(v);
    }
    if (rest.empty()) return;
    for (const GfComplex& v : rest) (v.imag() > 0 ? zp : zn).push_back(v);
    if (zp.size() != zn.size()) return;  // SciPy raises ValueError; the designs never get here
    // runs of (about) the same real part, each sorted by the size of its imaginary parts
    size_t i = 0;
    while (i < zp.size()) {
        size_t j = i;
        while (j + 1 < zp.size() && (zp[j + 1].real() - zp[j].real()) <= tol * std::abs(zp[j])) ++j;
        if (j > i) {
            auto by_imag = [](const GfComplex& a, const GfComplex& b) { return std::fabs(a.imag()) < std::fabs(b.imag()); };
            std::stable_sort(zp.begin() + i, zp.begin() + j + 1, by_imag);
            std::stable_sort(zn.begin() + i, zn.begin() + j + 1, by_imag);
        }
        i = j + 1;
    }
    for (size_t k = 0; k < zp.size(); ++k) {
        GfComplex c = zn[k];
        zc->push_back(GfComplex((zp[k].real() + c.real()) / 2, (zp[k].imag() - c.imag()) / 2));
    }
}

static std::vector<GfComplex> concat_cplxreal(const std::vector<GfComplex>& v) {
    std::vector<GfComplex> zc;
    std::vector<double> zr;
    cplxreal(v, &zc, &zr);
    for (double r : zr) zc.push_back(GfComplex(r, 0.0));
    return zc;
}

// scipy's _nearest_real_complex_idx: the index of the element of fro nearest to `to` (which: 0 any, 1 real, 2 complex).
// (_filter_design.py, lines 1465-1475. np.argsort is not guaranteed stable and std::stable_sort is, so the index can
// differ from SciPy's only when two distinct values lie at exactly the same distance, which an imported set of zeros
// could produce: zeros at +1 and -1 are equidistant from a pole on the imaginary axis.)
static size_t nearest_idx(const std::vector<GfComplex>& fro, GfComplex to, int which) {
    std::vector<size_t> order(fro.size());
    std::iota(order.begin(), order.end(), 0);
    std::stable_sort(order.begin(), order.end(),
                     [&](size_t a, size_t b) { return std::abs(fro[a] - to) < std::abs(fro[b] - to); });
    if (which == 0) return order[0];
    for (size_t i : order) {
        bool r = is_real(fro[i]);
        if ((which == 1 && r) || (which == 2 && !r)) return i;
    }
    return order[0];
}

// numpy.poly of up to two roots as a real polynomial (the roots are real or a conjugate pair).
// (SciPy's poly, scipy/signal/_polyutils.py, lines 140-165: convolution with [1, -r] for each root, the real part kept
// when the roots are closed under conjugation; filter_design.cpp's single_zpksos shows why the imaginary parts vanish.)
static std::vector<double> poly_real(const std::vector<GfComplex>& r) {
    std::vector<GfComplex> a{GfComplex(1.0, 0.0)};
    for (const GfComplex& z : r) {
        std::vector<GfComplex> b(a.size() + 1, GfComplex(0.0, 0.0));
        for (size_t i = 0; i < a.size(); ++i) {
            b[i] += a[i];
            b[i + 1] += a[i] * (-z);
        }
        a = b;
    }
    std::vector<double> out;
    for (const GfComplex& v : a) out.push_back(v.real());
    return out;
}

static GfRow single_zpksos(const std::vector<GfComplex>& z, const std::vector<GfComplex>& p) {  // gain 1
    // (_single_zpksos, _filter_design.py, lines 1478-1484: each polynomial at the end of its half of the row.)
    GfRow sos{0, 0, 0, 0, 0, 0};
    std::vector<double> b = poly_real(z), a = poly_real(p);
    for (size_t i = 0; i < b.size(); ++i) sos[3 - b.size() + i] = b[i];
    for (size_t i = 0; i < a.size(); ++i) sos[6 - a.size() + i] = a[i];
    return sos;
}

static size_t idx_worst(const std::vector<GfComplex>& p) {  // digital: the pole nearest the unit circle
    // (zpk2sos's idx_worst, lines 1714-1717: np.argmin(|1 - |p||), the first index of the minimum, as the strict < .)
    size_t best = 0;
    for (size_t i = 1; i < p.size(); ++i)
        if (std::fabs(1 - std::abs(p[i])) < std::fabs(1 - std::abs(p[best]))) best = i;
    return best;
}

static size_t count_real(const std::vector<GfComplex>& v) {
    size_t n = 0;
    for (const GfComplex& x : v) n += is_real(x) ? 1 : 0;
    return n;
}

// SciPy's zpk2sos with pairing "nearest" for a digital filter (_filter_design.py, lines 1683-1798), step for step as
// filter_design.cpp's zpk2sos, whose comments give the line of each step and the reasons for the pairing rules.
std::vector<GfRow> gfd_zpk2sos(const std::vector<GfComplex>& z_in, const std::vector<GfComplex>& p_in, double k) {
    if (z_in.empty() && p_in.empty()) return {GfRow{k, 0., 0., 1., 0., 0.}};
    std::vector<GfComplex> z = z_in, p = p_in;
    while (p.size() < z.size()) p.push_back(GfComplex(0.0, 0.0));
    while (z.size() < p.size()) z.push_back(GfComplex(0.0, 0.0));
    size_t n_sections = (std::max(p.size(), z.size()) + 1) / 2;
    if (p.size() % 2 == 1) {
        p.push_back(GfComplex(0.0, 0.0));
        z.push_back(GfComplex(0.0, 0.0));
    }
    z = concat_cplxreal(z);
    p = concat_cplxreal(p);
    std::vector<GfRow> sos(n_sections, GfRow{0, 0, 0, 0, 0, 0});
    for (size_t si = n_sections; si-- > 0;) {
        size_t p1_idx = idx_worst(p);
        GfComplex p1 = p[p1_idx];
        p.erase(p.begin() + p1_idx);
        if (is_real(p1) && count_real(p) == 0) {  // special case (1): the last remaining real pole
            size_t z1_idx = nearest_idx(z, p1, 1);
            GfComplex z1 = z[z1_idx];
            z.erase(z.begin() + z1_idx);
            sos[si] = single_zpksos({z1, GfComplex(0.0, 0.0)}, {p1, GfComplex(0.0, 0.0)});
        } else if (p.size() + 1 == z.size() && !is_real(p1) && count_real(p) == 1 && count_real(z) == 1) {
            // special case (2): one real pole and one real zero left, so the pair takes a complex zero
            size_t z1_idx = nearest_idx(z, p1, 2);
            GfComplex z1 = z[z1_idx];
            z.erase(z.begin() + z1_idx);
            sos[si] = single_zpksos({z1, std::conj(z1)}, {p1, std::conj(p1)});
        } else {
            GfComplex p2;
            if (is_real(p1)) {
                std::vector<size_t> ridx;
                std::vector<GfComplex> preal;
                for (size_t i = 0; i < p.size(); ++i)
                    if (is_real(p[i])) {
                        ridx.push_back(i);
                        preal.push_back(p[i]);
                    }
                size_t p2_idx = ridx[idx_worst(preal)];
                p2 = p[p2_idx];
                p.erase(p.begin() + p2_idx);
            } else {
                p2 = std::conj(p1);
            }
            if (!z.empty()) {
                size_t z1_idx = nearest_idx(z, p1, 0);
                GfComplex z1 = z[z1_idx];
                z.erase(z.begin() + z1_idx);
                if (!is_real(z1)) {
                    sos[si] = single_zpksos({z1, std::conj(z1)}, {p1, p2});
                } else if (!z.empty()) {
                    size_t z2_idx = nearest_idx(z, p1, 1);
                    GfComplex z2 = z[z2_idx];
                    z.erase(z.begin() + z2_idx);
                    sos[si] = single_zpksos({z1, z2}, {p1, p2});
                } else {
                    sos[si] = single_zpksos({z1}, {p1, p2});
                }
            } else {
                sos[si] = single_zpksos({}, {p1, p2});
            }
        }
    }
    for (int i = 0; i < 3; ++i) sos[0][i] *= k;
    return sos;
}

// scipy.signal.butter or bessel(norm="mag") of a digital low-pass or high-pass, output="sos" (iirfilter): the
// prototype, the transform to the corner prewarped as 2 fs' tan(pi Wn / fs') with fs' = 2 and Wn = fc / (fs / 2),
// the bilinear transform at fs' = 2, and the pairing into sections.
// (iirfilter, _filter_design.py: Wn = fc / (fs/2), line 2813; fs' = 2 and the prewarping, lines 2871-2872; lp2lp_zpk
// or lp2hp_zpk, lines 2882-2885 with the bodies at lines 3076-3084 and 3158-3169; bilinear_zpk, lines 2996-3010;
// zpk2sos, line 2911. filter_design.cpp's digital_zpk, lp2lp_zpk, lp2hp_zpk and bilinear_zpk derive each map.) The
// corner is not checked here; gfd_design_side keeps it within 0.1 Hz to 0.45 fs, inside SciPy's 0 < Wn < 1.
std::vector<GfRow> gfd_iir_sos(bool bessel, bool highpass, int order, double fc, double fs) {
    std::vector<GfComplex> z, p;
    double k = 1.0;
    if (bessel)
        gfd_besselap_mag(order, &p, &k);
    else
        gfd_buttap(order, &p);
    double wn = fc / (fs / 2);
    double fs2_ = 2.0;
    double warped = 2 * fs2_ * std::tan(kPi * wn / fs2_);
    size_t degree = p.size() - z.size();
    if (!highpass) {  // lp2lp_zpk
        for (GfComplex& v : p) v = warped * v;
        k = k * std::pow(warped, static_cast<double>(degree));
    } else {  // lp2hp_zpk
        GfComplex prod_z(1.0, 0.0), prod_p(1.0, 0.0);
        for (const GfComplex& v : z) prod_z *= -v;
        for (const GfComplex& v : p) prod_p *= -v;
        for (GfComplex& v : p) v = warped / v;
        for (size_t i = 0; i < degree; ++i) z.push_back(GfComplex(0.0, 0.0));
        k = k * (prod_z / prod_p).real();
    }
    // bilinear_zpk at fs' = 2
    double f2 = 2.0 * fs2_;
    degree = p.size() - z.size();
    GfComplex prod_z(1.0, 0.0), prod_p(1.0, 0.0);
    for (const GfComplex& v : z) prod_z *= (f2 - v);
    for (const GfComplex& v : p) prod_p *= (f2 - v);
    std::vector<GfComplex> zz, pz;
    for (const GfComplex& v : z) zz.push_back((f2 + v) / (f2 - v));
    for (const GfComplex& v : p) pz.push_back((f2 + v) / (f2 - v));
    for (size_t i = 0; i < degree; ++i) zz.push_back(GfComplex(-1.0, 0.0));
    double kz = k * (prod_z / prod_p).real();
    return gfd_zpk2sos(zz, pz, kz);
}

// ---- the input filter's side designs (input_filter.py) ------------------------------------------------------------------

// The engine's Gaussian taps (engine/src/input_filter.cpp, filter_gaussian_taps; plan Section 27.3):
// exp(-k^2 / (2 sigma^2)) for |k| <= L = ceil(4 sigma), normalised to a sum of 1 so that the gain at dc is 1. The cut
// at 4 sigma is the engine's design choice; the outermost tap is then at most exp(-8) = 3.4e-4 of the central one.
std::vector<double> gfd_gaussian_taps(double sigma) {
    int L = static_cast<int>(std::ceil(4.0 * sigma));
    std::vector<double> t(2 * L + 1);
    double sum = 0.0;
    for (int i = 0; i < 2 * L + 1; ++i) {
        double k = -L + i;
        double u = k / sigma;
        t[i] = std::exp(-0.5 * (u * u));
        sum += t[i];
    }
    for (double& v : t) v /= sum;
    return t;
}

static double fir_gain(const std::vector<double>& taps, double f, double fs) {  // input_filter._fir_gain
    // |sum_n h[n] exp(-i 2 pi f n / fs)|, the FIR's gain at f. Python forms the angle as (-2j pi f / fs) n; when f and
    // fs are Python floats that division is CPython's, a true division (filter_design.cpp, cdiv), as here, whereas
    // input_filter.cpp's fir_gain multiplies by 1/fs as NumPy's complex division would; the two differ at most in the
    // last bit of the angle. np.sum adds the terms pairwise (see filter_design.cpp, np_trapezoid) where this loop adds
    // them in order, which can change the last bits of the gain.
    double w = -2 * kPi * f / fs;
    GfComplex s(0.0, 0.0);
    for (size_t n = 0; n < taps.size(); ++n) {
        double th = w * static_cast<double>(n);
        s += taps[n] * GfComplex(std::cos(th), std::sin(th));
    }
    return std::abs(s);
}

struct GaussData {
    double fc, fs, target;
};

static double gauss_gain(double x, void* data) {
    const GaussData* g = static_cast<const GaussData*>(data);
    return fir_gain(gfd_gaussian_taps(x), g->fc, g->fs) - g->target;
}

// The width (frames) for which the engine's Gaussian FIR is -3 dB at fc; NaN if none of at most 255 taps is. The width
// of the continuous Gaussian, fs sqrt(ln 2) / (2 pi fc), is only a start: near half the sample rate the few taps of a
// narrow Gaussian attenuate less, so the width is found on the taps themselves, from a bracket.
double gfd_gaussian_sigma(double fc, double fs) {
    // Half-power (-10*log10(2) ~= -3.0103 dB, |H| ~= 1/sqrt(2)) target; 4-decimal -3.0103 kept verbatim for parity with
    // gen_check reference tables.
    // (10 log10 2 = 3.0102999566 dB, so 10^(-3.0103/20) differs from 1/sqrt(2) by 5e-9 of itself, plan Section 167.2;
    // input_filter.py's gaussian_sigma uses the same literal.) The continuous Gaussian's start value follows from its
    // transfer function exp(-2 pi^2 sigma^2 (f/fs)^2): setting it to 1/sqrt(2) at fc gives
    // 2 pi^2 sigma^2 (fc/fs)^2 = ln(2)/2, so sigma = fs sqrt(ln 2) / (2 pi fc).
    GaussData g{fc, fs, std::pow(10.0, -3.0103 / 20)};
    // The widest Gaussian that fits 255 taps: 2 ceil(4 sigma) + 1 <= 255 holds up to 4 sigma = 127, sigma = 254/8.
    double s_max = (kIfMaxTaps - 1) / 8.0;
    // The search grid, 400 widths spaced geometrically (1.6 % apart) from 0.05 frames to s_max, is input_filter.py's,
    // a design choice. At 0.05 frames the outer taps are exp(-200), so the FIR is a single tap of gain 1 and the first
    // grid value is positive at any corner; the first sign change brackets the smallest width on the grid at which the
    // gain at fc has fallen to -3 dB.
    std::vector<double> grid = geomspace(0.05, s_max, 400);
    std::vector<double> vals(grid.size());
    for (size_t i = 0; i < grid.size(); ++i) vals[i] = gauss_gain(grid[i], &g);
    for (size_t k = 0; k + 1 < grid.size(); ++k) {
        if (vals[k] > 0 && 0 >= vals[k + 1]) {  // the first width at which the gain at fc falls below -3 dB
            double s = 0;
            // xtol = 1e-12 frames, input_filter.py's value, a design choice.
            gfd_brentq(gauss_gain, &g, grid[k], grid[k + 1], 1e-12, &s);
            return 2 * std::ceil(4 * s) + 1 <= kIfMaxTaps ? s : NAN;
        }
    }
    return NAN;
}

// The step-invariant Bessel low-pass of analog corner fa (Hz) as parallel sections, rows b0 b1 b2 1 a1 a2: the term of
// each real pole p is d z^-1 / (1 - q z^-1), of each complex pair (taking p with positive imaginary part)
// (2 Re d z^-1 - 2 Re(d conj q) z^-2) / (1 - 2 Re q z^-1 + |q|^2 z^-2), with q = exp(p T) and d = (r / p) expm1(p T),
// r the residue of the analog H at p. The terms sum to 1 at dc.
// Derivation (plan Section 27.3). With H(s) = sum_i r_i / (s - p_i) (simple poles, no zeros), the step-invariant
// (zero-order-hold) equivalent is H(z) = (1 - z^-1) Z{samples of the analog step response}. The step response's
// transform is H(s)/s = sum_i (r_i/p_i) (1/(s - p_i) - 1/s), whose samples at t = nT have the z-transform
// sum_i (r_i/p_i) (1/(1 - q_i z^-1) - 1/(1 - z^-1)) with q_i = exp(p_i T). Multiplying by (1 - z^-1):
// (r_i/p_i) ((1 - z^-1)/(1 - q_i z^-1) - 1) = (r_i/p_i) (q_i - 1) z^-1 / (1 - q_i z^-1), so
// d_i = (r_i/p_i) expm1(p_i T), computed with expm1 because q_i - 1 cancels for |p_i T| << 1. A conjugate pair's two
// terms combine over the common denominator (1 - q z^-1)(1 - conj(q) z^-1) = 1 - 2 Re q z^-1 + |q|^2 z^-2 into the
// numerator
// (d + conj d) z^-1 - (d conj(q) + conj(d) q) z^-2 = 2 Re d z^-1 - 2 Re(d conj q) z^-2. At z = 1 each term is
// (r/p)(q - 1)/(1 - q) = -r/p, and -sum r_i/p_i = H(0) = 1 for this normalised low-pass. SciPy computes the same
// transform in state space as scipy.signal.cont2discrete(method="zoh") (scipy/signal/_lti_conversion.py, lines
// 528-546, v1.18.1), whose docstring cites G. F. Franklin, J. D. Powell and M. L. Workman, Digital Control of Dynamic
// Systems, 3rd ed., Addison-Wesley, 1998, pp. 204-206 (lines 447-449).
std::vector<GfRow> gfd_step_invariant_bessel(int order, double fa, double fs) {
    std::vector<GfComplex> p;
    double k;
    gfd_besselap_mag(order, &p, &k);
    double wo = 2 * kPi * fa;  // signal.bessel(order, 2 pi fa, analog=True): lp2lp_zpk
    for (GfComplex& v : p) v = wo * v;
    k = k * std::pow(wo, static_cast<double>(p.size()));
    double T = 1.0 / fs;
    std::vector<GfRow> rows;
    // The relative tolerance 1e-12 that tells a real pole from a complex one is input_filter.py's, a design choice; the
    // Bessel poles come from bessel_zeros with exact conjugates and an imaginary part of exactly 0 for the real pole
    // of an odd order, so any tolerance far above rounding and far below the poles' spread works.
    for (size_t i = 0; i < p.size(); ++i) {
        GfComplex pi = p[i];
        if (pi.imag() < -1e-12 * std::abs(pi)) continue;  // the pair is made from its partner with positive imaginary part
        // The residue of H(s) = k / prod_j (s - p_j) at the simple pole p_i: r_i = k / prod_{j != i} (p_i - p_j).
        GfComplex prod(1.0, 0.0);
        for (size_t j = 0; j < p.size(); ++j)
            if (j != i) prod *= (pi - p[j]);
        GfComplex r = k / prod;
        GfComplex d = r / pi * cexpm1(pi * T);
        GfComplex q = std::exp(pi * T);
        if (std::fabs(pi.imag()) <= 1e-12 * std::abs(pi)) {
            rows.push_back(GfRow{0.0, d.real(), 0.0, 1.0, -q.real(), 0.0});
        } else {
            double aq = std::abs(q);
            rows.push_back(GfRow{0.0, 2 * d.real(), -2 * (d * std::conj(q)).real(), 1.0, -2 * q.real(), aq * aq});
        }
    }
    return rows;
}

static GfComplex row_response(const GfRow& row, double f, double fs) {  // scipy.signal.freqz of one row at f
    // (freqz, _filter_design.py, lines 562-567: B(z)/A(z) at z^-1 = exp(-i 2 pi f / fs) by Horner's rule.)
    double w = 2 * kPi * f / fs;
    GfComplex zm1 = std::exp(GfComplex(0.0, -w));
    GfComplex num = (row[2] * zm1 + row[1]) * zm1 + row[0];
    GfComplex den = (row[5] * zm1 + row[4]) * zm1 + row[3];
    return num / den;
}

struct StepData {
    int order;
    double fc, fs, target;
};

static double step_gain(double fa, void* data) {
    const StepData* s = static_cast<const StepData*>(data);
    std::vector<GfRow> par = gfd_step_invariant_bessel(s->order, fa, s->fs);
    GfComplex h(0.0, 0.0);
    for (const GfRow& row : par) h += row_response(row, s->fc, s->fs);
    return std::abs(h) - s->target;
}

double gfd_max_pole(const std::vector<GfRow>& rows) {  // input_filter._max_pole
    // The largest |root| of z^2 + a1 z + a2 over the rows, or |a1| for a first-order row (a2 = 0: the pole -a1); a
    // section is stable when this is below 1, the test design_normalized and coeff_realize apply.
    double p = 0.0;
    for (const GfRow& s : rows) {
        if (s[5] != 0) {
            double c[3] = {1.0, s[4], s[5]};
            std::vector<GfComplex> r = gfd_poly_roots(c, 3);
            double m = 0.0;
            for (const GfComplex& v : r) m = std::max(m, std::abs(v));
            p = std::max(p, r.empty() ? 0.0 : m);
        } else {
            p = std::max(p, std::fabs(-s[4]));
        }
    }
    return p;
}

bool gfd_design_side(const char* side_c, const std::string& type, int64_t order, double fc, double fs,
                     std::vector<GfRow>* sos, double* sigma, std::vector<GfRow>* par, std::string* why) {
    std::string side = side_c;
    bool hp = side == "highpass";
    const char* name = hp ? "high-pass" : "low-pass";
    sos->clear();
    par->clear();
    *sigma = 0.0;
    if (!(kMinFreqHz <= fc && fc <= kMaxFreqFs * fs)) {
        *why = std::string("the ") + name + " corner must lie between " + gfd_fmt_g(kMinFreqHz) +
               " Hz and 0.45 times the sample rate (" + fmt_f(kMaxFreqFs * fs, 0) + " Hz)";
        return false;
    }
    if (type == "gaussian") {
        double s = gfd_gaussian_sigma(fc, fs);
        if (std::isnan(s)) {
            // The continuous Gaussian's corner fs sqrt(ln 2) / (2 pi sigma) at the widest sigma = 254/8 = 31.75:
            // fs / 239.6, 200.3 Hz at 48 kHz (plan Section 27.3).
            double lowest = fs * std::sqrt(std::log(2.0)) / (2 * kPi * ((kIfMaxTaps - 1) / 8.0));
            *why = "the Gaussian FIR needs a corner of at least " + std::to_string(static_cast<long long>(std::ceil(lowest))) +
                   " Hz at this rate (255 taps)";
            return false;
        }
        *sigma = s;
        return true;
    }
    if (!(1 <= order && order <= kIfMaxOrder)) {
        *why = std::string("the ") + name + " order must be 1 to " + std::to_string(kIfMaxOrder);
        return false;
    }
    if (type == "butterworth") {
        *sos = gfd_iir_sos(false, hp, static_cast<int>(order), fc, fs);
    } else if (type == "bessel") {
        *sos = gfd_iir_sos(true, hp, static_cast<int>(order), fc, fs);
    } else {  // the step-invariant Bessel low-pass: the analog corner for which the sampled filter is -3 dB at fc
        // Half-power (-10*log10(2) ~= -3.0103 dB, |H| ~= 1/sqrt(2)); kept verbatim for parity with gen_check tables.
        StepData sd{static_cast<int>(order), fc, fs, std::pow(10.0, -3.0103 / 20)};
        // The analog corner fa is searched first within a factor 2 of fc, then within a factor 5, to a tolerance of
        // 1e-10 fc: input_filter.py's brackets and tolerance, design choices. For a corner far below fs/2 the sampled
        // filter is close to the analog one and fa is close to fc; gfd_brentq refuses a bracket without a sign
        // change, and then the wider one is tried.
        const double brackets[2][2] = {{0.5 * fc, 2.0 * fc}, {0.2 * fc, 5.0 * fc}};
        for (const auto& br : brackets) {
            double fa;
            if (gfd_brentq(step_gain, &sd, br[0], br[1], 1e-10 * fc, &fa)) {
                *par = gfd_step_invariant_bessel(static_cast<int>(order), fa, fs);
                return true;
            }
        }
        *why = std::string("no step-invariant Bessel ") + name + " has -3 dB at " + gfd_fmt_g(fc) + " Hz at this rate";
        return false;
    }
    return true;
}

// ---- the blocks ---------------------------------------------------------------------------------------------------------

// The Audio EQ Cookbook's biquads (W3C Working Group Note "Audio EQ Cookbook", 8 June 2021,
// https://www.w3.org/TR/audio-eq-cookbook/, Section 2), symbol for symbol: w0 = 2 pi f0 / Fs, alpha = sin(w0) / (2 Q)
// ("case: Q"), A = 10^(dBgain/40), so that A^2 is the linear gain at f0 for the peaking section; b[0..2], a[0..2] are
// its b0, b1, b2, a0, a1, a2 for peakingEQ (H(s) = (s^2 + s A/Q + 1)/(s^2 + s/(A Q) + 1)), notch, lowShelf and
// highShelf, with s = 2 sqrt(A) alpha its "handy intermediate variable" for the shelves; the row is divided by a0, the
// Note's form normalised to a0 = 1. The analog prototypes are mapped by the bilinear transform prewarped to
// f0, so the section's centre or corner lies at f0 exactly; the Q of a peaking section is defined there between the
// frequencies where the gain in dB is half the peak's (the Note's definition of BW for peakingEQ), which is why the
// graphic equaliser's Q of plan Eq. 93 makes neighbouring bands cross at half their gain.
GfRow gfd_cookbook(const char* kind_c, double f0, double q, double gain_db, double fs) {
    std::string kind = kind_c;
    double w0 = 2.0 * kPi * f0 / fs;
    double cw = std::cos(w0), sw = std::sin(w0);
    double alpha = sw / (2.0 * q);
    double A = std::pow(10.0, gain_db / 40.0);
    double b[3], a[3];
    if (kind == "peaking") {
        b[0] = 1.0 + alpha * A, b[1] = -2.0 * cw, b[2] = 1.0 - alpha * A;
        a[0] = 1.0 + alpha / A, a[1] = -2.0 * cw, a[2] = 1.0 - alpha / A;
    } else if (kind == "notch") {
        b[0] = 1.0, b[1] = -2.0 * cw, b[2] = 1.0;
        a[0] = 1.0 + alpha, a[1] = -2.0 * cw, a[2] = 1.0 - alpha;
    } else if (kind == "lowshelf") {
        double s = 2.0 * std::sqrt(A) * alpha;
        b[0] = A * ((A + 1) - (A - 1) * cw + s), b[1] = 2.0 * A * ((A - 1) - (A + 1) * cw),
        b[2] = A * ((A + 1) - (A - 1) * cw - s);
        a[0] = (A + 1) + (A - 1) * cw + s, a[1] = -2.0 * ((A - 1) + (A + 1) * cw), a[2] = (A + 1) + (A - 1) * cw - s;
    } else {  // highshelf
        double s = 2.0 * std::sqrt(A) * alpha;
        b[0] = A * ((A + 1) + (A - 1) * cw + s), b[1] = -2.0 * A * ((A - 1) + (A + 1) * cw),
        b[2] = A * ((A + 1) + (A - 1) * cw - s);
        a[0] = (A + 1) - (A - 1) * cw + s, a[1] = 2.0 * ((A - 1) - (A + 1) * cw), a[2] = (A + 1) - (A - 1) * cw - s;
    }
    return GfRow{b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0, a[1] / a[0], a[2] / a[0]};
}

// The base-10 mid-band frequencies of IEC 61260-1:2014 for an odd b, f_m = 1000 Hz x 10^(3x/(10b)) = f_r G^(x/b)
// with G = 10^(3/10) (Eqs. 1 and 2 as python-acoustics v0.2.6 implements them, acoustics/standards/
// iec_61260_1_2014.py, lines 46-74, BSD-3-Clause licence; plan Section 31.5). The band indices are the plan's
// choice: x = -5 .. 4 for octaves, 31.6 Hz to 15.8 kHz (nominally 31.5 Hz to 16 kHz, 10 bands), and x = -17 .. 13 for
// thirds, 19.95 Hz to 19.95 kHz (nominally 20 Hz to 20 kHz, 31 bands); x1 is one past the last. ratio receives
// r = G^(1/b), the ratio of neighbouring centres.
std::vector<double> gfd_graphic_centres(int b, double* ratio) {
    std::vector<double> out;
    int x0 = b == 1 ? -5 : -17, x1 = b == 1 ? 5 : 14;
    for (int x = x0; x < x1; ++x) out.push_back(1000.0 * std::pow(10.0, 3.0 * x / (10.0 * b)));
    if (ratio) *ratio = std::pow(10.0, 3.0 / (10.0 * b));
    return out;
}

// Q = sqrt(r) / (r - 1) (plan Eq. 93, Section 31.5). Derivation: the cookbook's peaking section has its half-gain
// (in dB) points at normalised frequencies W_lo, W_hi with W_hi - W_lo = 1/Q and W_hi W_lo = 1 for any gain; for the
// band edges to sit at the geometric midpoints between neighbours, W_lo = r^(-1/2) and W_hi = r^(1/2) (IEC 61260-1's
// band edges f_m G^(-+1/(2b)), python-acoustics lines 77-110), so 1/Q = r^(1/2) - r^(-1/2) = (r - 1)/sqrt(r).
// Octaves: r = 10^0.3 = 1.9953, Q = 1.419; thirds: r = 10^0.1 = 1.2589, Q = 4.333.
double gfd_graphic_q(int b) {
    double r;
    gfd_graphic_centres(b, &r);
    return std::sqrt(r) / (r - 1.0);
}

// numpy.interp(x, xp, fp) with the end values held beyond the points.
// (numpy/_core/src/multiarray/compiled_base.c, arr_interp, lines 634-702, v2.4.6, as filter_design.cpp's np_interp
// describes; a single point gives its value everywhere, lines 634-644.)
static double interp(double x, const std::vector<double>& xp, const std::vector<double>& fp) {
    size_t n = xp.size();
    if (n == 1) return fp[0];
    if (x < xp[0]) return fp[0];
    if (x > xp[n - 1]) return fp[n - 1];
    if (x == xp[n - 1]) return fp[n - 1];
    size_t j = std::upper_bound(xp.begin(), xp.end(), x) - xp.begin() - 1;
    double slope = (fp[j + 1] - fp[j]) / (xp[j + 1] - xp[j]);
    double r = slope * (x - xp[j]) + fp[j];
    if (std::isnan(r)) {
        r = slope * (x - xp[j + 1]) + fp[j + 1];
        if (std::isnan(r) && fp[j] == fp[j + 1]) r = fp[j];
    }
    return r;
}

// genfilter.response_fir (plan Eq. 94, Section 31.6), firwin2's steps (scipy/signal/_fir_filter_design.py, lines
// 747-772, v1.18.1). M, the transform length, is the smallest power of two not below 4L, a design choice of plan
// Eq. 94; its effect is that the mesh of M/2 + 1 points samples the wanted response at a spacing fs/M <= fs/(4L), at
// most a sixteenth of the Hann window's main lobe, 4 fs / L wide (plan Section 31.6), which later smooths it.
std::vector<double> gfd_response_fir(const std::vector<std::array<double, 2>>& points, int taps, double fs) {
    int n = taps;
    int lg = static_cast<int>(std::ceil(std::log2(4.0 * n)));
    int M = 1 << std::max(0, lg);
    std::vector<double> pf, pd;
    for (const auto& p : points) {
        pf.push_back(std::log(p[0]));
        pd.push_back(p[1]);
    }
    std::vector<double> x = linspace(0.0, fs / 2.0, M / 2 + 1);  // the frequencies k fs / M, as firwin2's mesh
    // the wanted level in dB, linear against log frequency, held at the end values beyond the points (and at 0 Hz,
    // whose logarithm is below every point's), times the shift by (L - 1)/2
    // The shift: firwin2 multiplies the zero-phase samples D_k by exp(-i pi (L-1)/2 x / nyq) (line 755), a delay of
    // (L - 1)/2 samples, so that the first L outputs of the inverse transform are the kernel centred on (L - 1)/2
    // (plan Eq. 94, g[j - (L-1)/2]). The angle is ((c pi) x) / (fs/2) with c = -(L - 1)/2; genfilter.py writes it as
    // the complex -(L-1)/2 * 1j * pi * x / (fs/2), whose division NumPy performs as a product with 1/(fs/2) (see
    // filter_design.cpp, cdiv), so the angle can differ from this one in the last bit.
    std::vector<double> spec(2 * (M / 2 + 1));
    double c = -(n - 1) / 2.0;
    for (int i = 0; i <= M / 2; ++i) {
        double lx = x[i] > 0 ? std::log(x[i]) : -HUGE_VAL;
        double level = interp(lx, pf, pd);
        double D = std::pow(10.0, level / 20.0);
        double th = ((c * kPi) * x[i]) / (fs / 2.0);
        spec[2 * i] = D * std::cos(th);
        spec[2 * i + 1] = D * std::sin(th);
    }
    // The inverse real FFT of the half spectrum, x_n = (1/M) sum_k X_k exp(+2 pi i k n / M) with X_{M-k} = conj(X_k)
    // (engine/src/fft.h, fft_reald_inverse), the normalisation of numpy.fft.irfft's default norm="backward". If the
    // plan cannot be made, g stays zero and so do the taps.
    std::vector<double> g(M);
    FftRealD* plan = fft_reald_create(static_cast<uint32_t>(M));
    if (plan != nullptr) {
        fft_reald_inverse(plan, spec.data(), g.data());
        fft_reald_destroy(plan);
    }
    std::vector<double> out(n);
    for (int j = 0; j < n; ++j) {
        // The symmetric Hann window w_j = 1/2 - 1/2 cos(2 pi j / (L - 1)) (plan Eq. 94), as genfilter.py writes it.
        // SciPy's get_window("hann", L, fftbins=False) gives the same window up to rounding, computed as
        // 0.5 + 0.5 cos(t) on t = linspace(-pi, pi, L) (scipy/signal/windows/_windows.py, _general_cosine_impl, lines
        // 55-65, and general_hamming, line 1116, v1.18.1).
        double w = 0.5 - 0.5 * std::cos(2.0 * kPi * j / (n - 1));  // the symmetric Hann window
        out[j] = g[j] * w;
    }
    return out;
}

// ---- normalize --------------------------------------------------------------------------------------------------------

static const char* field_name(const char* key) {  // genfilter.FIELD_NAMES
    static const char* const map[][2] = {{"order", "the order"},       {"corner_hz", "the corner"},
                                         {"freq_hz", "the frequency"}, {"q", "Q"},
                                         {"gain_db", "the gain"},      {"bands_per_octave", "the bands per octave"},
                                         {"gain", "a band's gain"},    {"f", "a point's frequency"},
                                         {"level", "a point's level"}, {"taps", "the taps"}};
    for (const auto& e : map)
        if (std::strcmp(e[0], key) == 0) return e[1];
    return key;
}

// genfilter._num: a field as a finite number, or the refusal naming the block and the field.
static bool field_num(yyjson_val* v, const char* key, const std::string& name, double* out, std::string* why) {
    double x;
    if (!py_float(v, &x) || !std::isfinite(x)) {
        *why = name + ": " + field_name(key) + " is not a number";
        return false;
    }
    *out = x;
    return true;
}

bool gfd_normalize(yyjson_val* blocks, std::vector<GfBlock>* out, std::string* why) {
    out->clear();
    if (blocks == nullptr || !yyjson_is_arr(blocks)) {
        *why = "the blocks are not a list";
        return false;
    }
    size_t i, n;
    yyjson_val* b;
    yyjson_arr_foreach(blocks, i, n, b) {
        std::string idx = std::to_string(i + 1);
        yyjson_val* kv = yyjson_is_obj(b) ? yyjson_obj_get(b, "kind") : nullptr;
        std::string kind = (kv != nullptr && yyjson_is_str(kv)) ? std::string(yyjson_get_str(kv), yyjson_get_len(kv)) : "";
        if (!yyjson_is_obj(b) || kind_index(kind) < 0) {
            // f"... {b.get('kind') if isinstance(b, dict) else b!r}": the conversion applies to the whole expression
            *why = "block " + idx + ": unknown kind " + (yyjson_is_obj(b) ? py_repr(kv) : py_repr(b));
            return false;
        }
        std::string name = "block " + idx + " (" + kind_name(kind) + ")";
        GfBlock d{};
        d.kind = kind;
        d.bypass = py_truth(yyjson_obj_get(b, "bypass"));
        // the kind's fields, missing ones from genfilter.DEFAULTS
        // (The defaults are genfilter.py's, design choices: a high-pass of order 2 at 20 Hz and a low-pass of order 4
        // at 10 kHz, Butterworth; ten octave bands at 0 dB; a flat response from 20 Hz to 20 kHz with 255 taps; a
        // peaking section at 1 kHz, Q 1, +6 dB; a notch at 1 kHz, Q 10; shelves at 100 Hz (+6 dB) and 10 kHz (-6 dB)
        // with Q 0.7071. That Q is 1/sqrt(2) to four digits, the cookbook's steepest shelf that stays monotonic: its
        // relation 1/Q = sqrt((A + 1/A)(1/S - 1) + 2) gives 1/Q = sqrt(2) for the slope S = 1.)
        auto field = [&](const char* key) { return yyjson_obj_get(b, key); };
        double x;
        if (kind == "highpass" || kind == "lowpass") {
            yyjson_val* t = field("type");
            d.type = t ? py_str_val(t) : "butterworth";
            yyjson_val* o = field("order");
            if (o) {
                if (!field_num(o, "order", name, &x, why)) return false;
                d.order = to_int64(x);
            } else {
                d.order = kind == "highpass" ? 2 : 4;
            }
            yyjson_val* c = field("corner_hz");
            if (c) {
                if (!field_num(c, "corner_hz", name, &d.corner_hz, why)) return false;
            } else {
                d.corner_hz = kind == "highpass" ? 20.0 : 10000.0;
            }
        } else if (kind == "graphic") {
            yyjson_val* bp = field("bands_per_octave");
            if (bp) {
                if (!field_num(bp, "bands_per_octave", name, &x, why)) return false;
                d.bands_per_octave = to_int64(x);
            } else {
                d.bands_per_octave = 1;
            }
            yyjson_val* g = field("gains_db");
            if (g == nullptr) {
                d.gains_db.assign(10, 0.0);
            } else {
                if (!yyjson_is_arr(g)) {
                    *why = name + ": the gains are not a list";
                    return false;
                }
                size_t gi, gn;
                yyjson_val* gv;
                yyjson_arr_foreach(g, gi, gn, gv) {
                    if (!field_num(gv, "gain", name, &x, why)) return false;
                    d.gains_db.push_back(x);
                }
            }
        } else if (kind == "response") {
            yyjson_val* pts = field("points");
            if (pts == nullptr) {
                d.points = {{20.0, 0.0}, {20000.0, 0.0}};
            } else {
                bool ok = yyjson_is_arr(pts);
                if (ok) {
                    size_t pi, pn;
                    yyjson_val* pv;
                    yyjson_arr_foreach(pts, pi, pn, pv) {
                        if (!yyjson_is_arr(pv) || yyjson_arr_size(pv) != 2) ok = false;
                    }
                }
                if (!ok) {
                    *why = name + ": the points are not pairs of frequency and level";
                    return false;
                }
                size_t pi, pn;
                yyjson_val* pv;
                yyjson_arr_foreach(pts, pi, pn, pv) {
                    double f, l;
                    if (!field_num(yyjson_arr_get(pv, 0), "f", name, &f, why)) return false;
                    if (!field_num(yyjson_arr_get(pv, 1), "level", name, &l, why)) return false;
                    d.points.push_back({f, l});
                }
            }
            yyjson_val* t = field("taps");
            if (t) {
                if (!field_num(t, "taps", name, &x, why)) return false;
                d.taps = to_int64(x);
            } else {
                d.taps = 255;
            }
        } else if (kind == "coefficients") {  // coeff_import.h
            if (!coeff_from_json(b, name, &d.coeffs, why)) return false;
        } else {  // peaking, notch, lowshelf, highshelf
            double df = 1000.0, dq = 1.0, dg = 6.0;
            if (kind == "notch") dq = 10.0;
            if (kind == "lowshelf") df = 100.0, dq = 0.7071, dg = 6.0;
            if (kind == "highshelf") df = 10000.0, dq = 0.7071, dg = -6.0;
            yyjson_val* f = field("freq_hz");
            if (f) {
                if (!field_num(f, "freq_hz", name, &d.freq_hz, why)) return false;
            } else {
                d.freq_hz = df;
            }
            yyjson_val* q = field("q");
            if (q) {
                if (!field_num(q, "q", name, &d.q, why)) return false;
            } else {
                d.q = dq;
            }
            if (kind != "notch") {
                d.has_gain = true;
                yyjson_val* g = field("gain_db");
                if (g) {
                    if (!field_num(g, "gain_db", name, &d.gain_db, why)) return false;
                } else {
                    d.gain_db = dg;
                }
            }
        }
        out->push_back(d);
    }
    return true;
}

yyjson_mut_val* gfd_blocks_json(yyjson_mut_doc* doc, const std::vector<GfBlock>& blocks) {
    yyjson_mut_val* arr = yyjson_mut_arr(doc);
    for (const GfBlock& b : blocks) {
        yyjson_mut_val* o = yyjson_mut_obj(doc);
        yyjson_mut_obj_add_strncpy(doc, o, "kind", b.kind.data(), b.kind.size());
        yyjson_mut_obj_add_bool(doc, o, "bypass", b.bypass);
        if (b.kind == "highpass" || b.kind == "lowpass") {
            yyjson_mut_obj_add_strncpy(doc, o, "type", b.type.data(), b.type.size());
            yyjson_mut_obj_add_sint(doc, o, "order", b.order);
            yyjson_mut_obj_add_real(doc, o, "corner_hz", b.corner_hz);
        } else if (b.kind == "graphic") {
            yyjson_mut_obj_add_sint(doc, o, "bands_per_octave", b.bands_per_octave);
            yyjson_mut_val* g = yyjson_mut_arr(doc);
            for (double v : b.gains_db) yyjson_mut_arr_add_real(doc, g, v);
            yyjson_mut_obj_add_val(doc, o, "gains_db", g);
        } else if (b.kind == "response") {
            yyjson_mut_val* pts = yyjson_mut_arr(doc);
            for (const auto& p : b.points) {
                yyjson_mut_val* pair = yyjson_mut_arr(doc);
                yyjson_mut_arr_add_real(doc, pair, p[0]);
                yyjson_mut_arr_add_real(doc, pair, p[1]);
                yyjson_mut_arr_append(pts, pair);
            }
            yyjson_mut_obj_add_val(doc, o, "points", pts);
            yyjson_mut_obj_add_sint(doc, o, "taps", b.taps);
        } else if (b.kind == "coefficients") {
            coeff_into_json(doc, o, b.coeffs);
        } else {
            yyjson_mut_obj_add_real(doc, o, "freq_hz", b.freq_hz);
            yyjson_mut_obj_add_real(doc, o, "q", b.q);
            if (b.has_gain) yyjson_mut_obj_add_real(doc, o, "gain_db", b.gain_db);
        }
        yyjson_mut_arr_append(arr, o);
    }
    return arr;
}

bool gfd_blocks_equal(const std::vector<GfBlock>& a, const std::vector<GfBlock>& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) {
        const GfBlock &x = a[i], &y = b[i];
        if (x.kind != y.kind || x.bypass != y.bypass) return false;
        if (x.kind == "highpass" || x.kind == "lowpass") {
            if (x.type != y.type || x.order != y.order || x.corner_hz != y.corner_hz) return false;
        } else if (x.kind == "graphic") {
            if (x.bands_per_octave != y.bands_per_octave || x.gains_db != y.gains_db) return false;
        } else if (x.kind == "response") {
            if (x.points != y.points || x.taps != y.taps) return false;
        } else if (x.kind == "coefficients") {
            if (!coeff_equal(x.coeffs, y.coeffs)) return false;
        } else {
            if (x.freq_hz != y.freq_hz || x.q != y.q || x.has_gain != y.has_gain || (x.has_gain && x.gain_db != y.gain_db))
                return false;
        }
    }
    return true;
}

// ---- one block (genfilter._block) and the design ------------------------------------------------------------------------

struct BlockOut {
    std::vector<GfRow> sos, par;
    std::vector<double> taps;
    bool has_taps;
    std::string text;
};

static bool design_block(const GfBlock& b, size_t i, double fs, std::vector<std::string>* problems, BlockOut* out,
                         std::string* why) {
    const std::string& kind = b.kind;
    std::string name = "block " + std::to_string(i + 1) + " (" + kind_name(kind) + ")";
    double nyq = kMaxFreqFs * fs;
    out->sos.clear();
    out->par.clear();
    out->taps.clear();
    out->has_taps = false;
    if (kind == "highpass" || kind == "lowpass") {
        if (!side_type_ok(kind, b.type)) {
            *why = name + ": the type " + b.type + " is not offered for a " + kind_name(kind);
            return false;
        }
        double sigma = 0;
        std::string w;
        if (!gfd_design_side(kind.c_str(), b.type, b.order, b.corner_hz, fs, &out->sos, &sigma, &out->par, &w)) {
            *why = name + ": " + w;
            return false;
        }
        if (sigma > 0) {
            out->taps = gfd_gaussian_taps(sigma);
            out->has_taps = true;
        }
        std::string order = b.type == "gaussian" ? "" : ", order " + std::to_string(b.order);
        out->text = std::string(kind_name(kind)) + " " + gfd_hz(b.corner_hz) + " (" + type_name(b.type) + order + ")";
        return true;
    }
    if (kind == "peaking" || kind == "notch" || kind == "lowshelf" || kind == "highshelf") {
        double f0 = b.freq_hz, q = b.q;
        if (!(kMinFreqHz <= f0 && f0 <= nyq)) {
            *why = name + ": the frequency must lie between " + gfd_fmt_g(kMinFreqHz) +
                   " Hz and 0.45 times the sample rate (" + fmt_f(nyq, 0) + " Hz)";
            return false;
        }
        if (!(kMinQ <= q && q <= kMaxQ)) {
            *why = name + ": Q must lie between " + gfd_fmt_g(kMinQ) + " and " + gfd_fmt_g(kMaxQ);
            return false;
        }
        double g = b.has_gain ? b.gain_db : 0.0;
        if (std::fabs(g) > kMaxGainDb) {
            *why = name + ": the gain must lie within +-" + gfd_fmt_g(kMaxGainDb) + " dB";
            return false;
        }
        out->sos.push_back(gfd_cookbook(kind.c_str(), f0, q, g, fs));
        out->text = std::string(kind_name(kind)) + " " + gfd_hz(f0) + (kind == "notch" ? "" : ", " + db_text(g)) +
                    ", Q " + gfd_fmt_g(q, 3);
        return true;
    }
    if (kind == "graphic") {
        int64_t bpo = b.bands_per_octave;
        if (bpo != 1 && bpo != 3) {
            *why = name + ": 1 or 3 bands per octave";
            return false;
        }
        std::vector<double> centres = gfd_graphic_centres(static_cast<int>(bpo), nullptr);
        if (b.gains_db.size() != centres.size()) {
            *why = name + ": " + std::to_string(centres.size()) + " gains are needed for " + std::to_string(bpo) +
                   " band" + (bpo > 1 ? "s" : "") + " per octave, " + std::to_string(b.gains_db.size()) + " were given";
            return false;
        }
        double q = gfd_graphic_q(static_cast<int>(bpo));
        std::vector<std::string> left;
        for (size_t k = 0; k < centres.size(); ++k) {
            double fm = centres[k], g = b.gains_db[k];
            if (std::fabs(g) > kGraphicMaxDb) {
                *why = name + ": the band at " + gfd_hz(fm) + " is set to " + gfd_fmt_g(g) + " dB; gains lie within +-" +
                       gfd_fmt_g(kGraphicMaxDb) + " dB";
                return false;
            }
            if (g == 0.0) continue;  // a band at 0 dB adds no section
            if (fm >= nyq) {
                left.push_back(gfd_hz(fm));
                continue;
            }
            out->sos.push_back(gfd_cookbook("peaking", fm, q, g, fs));
        }
        if (!left.empty()) {
            bool many = left.size() > 1;
            std::string list;
            for (size_t k = 0; k < left.size(); ++k) list += (k ? ", " : "") + left[k];
            problems->push_back(name + ": the band" + (many ? "s" : "") + " at " + list + " " + (many ? "lie" : "lies") +
                                " at or above 0.45 times the sample rate and " + (many ? "are" : "is") + " left out");
        }
        int set = 0;
        for (double g : b.gains_db) set += g != 0.0 ? 1 : 0;
        out->text = std::string("graphic equaliser, ") + (bpo == 1 ? "octave" : "third-octave") + " bands (" +
                    std::to_string(set) + " set)";
        return true;
    }
    if (kind == "coefficients") {  // coeff_import.h: sections or taps at the rate they were designed for
        std::vector<GfRow> rows;
        std::string w;
        if (!coeff_realize(b.coeffs, fs, kGfdMaxSections, kGfdMaxTaps, &rows, &out->taps, &w)) {
            *why = name + ": " + w;
            return false;
        }
        out->sos = rows;
        out->has_taps = !out->taps.empty();
        out->text = "coefficients, " + coeff_summary(b.coeffs);
        return true;
    }
    // response
    int64_t n = b.taps;
    if (!(kResponseTapsLo <= n && n <= kResponseTapsHi && n % 2 == 1)) {
        *why = name + ": the taps must be an odd number from " + std::to_string(kResponseTapsLo) + " to " +
               std::to_string(kResponseTapsHi);
        return false;
    }
    const auto& pts = b.points;
    if (!(1 <= pts.size() && pts.size() <= static_cast<size_t>(kResponseMaxPoints))) {
        *why = name + ": 1 to " + std::to_string(kResponseMaxPoints) + " points are needed";
        return false;
    }
    bool rising = pts[0][0] > 0;
    for (size_t k = 1; k < pts.size(); ++k)
        if (!(pts[k][0] > pts[k - 1][0])) rising = false;
    if (!rising) {
        *why = name + ": the frequencies must be above 0 Hz and rise from point to point";
        return false;
    }
    for (const auto& p : pts)
        if (std::fabs(p[1]) > kResponseMaxDb) {
            *why = name + ": the levels must lie within +-" + gfd_fmt_g(kResponseMaxDb) + " dB";
            return false;
        }
    out->taps = gfd_response_fir(pts, static_cast<int>(n), fs);
    out->has_taps = true;
    out->text = "FIR from " + std::to_string(pts.size()) + " point" + (pts.size() > 1 ? "s" : "") + ", " +
                std::to_string(n) + " taps";
    return true;
}

static void design_reset(GfDesign* out, double fs) {
    out->ok = false;
    out->problems.clear();
    out->summary.clear();
    out->blocks.clear();
    out->fs = fs;
    out->sos.clear();
    out->par.clear();
    out->taps.clear();
    out->sections = out->parallel = out->length = 0;
    out->linear_phase = true;
    out->delay_ms = 0.0;
    out->streaming_ok = true;
    out->sos_block.clear();
    out->par_block = -1;
}

static std::vector<double> convolve(const std::vector<double>& a, const std::vector<double>& b) {
    std::vector<double> out(a.size() + b.size() - 1, 0.0);
    for (size_t i = 0; i < a.size(); ++i)
        for (size_t j = 0; j < b.size(); ++j) out[i + j] += a[i] * b[j];
    return out;
}

// The design proper, after normalize: a refusal leaves ok false with the reason as the only problem.
static void design_normalized(const std::vector<GfBlock>& blocks, double fs, GfDesign* out) {
    out->blocks = blocks;
    std::string why;
    auto refuse = [&](const std::string& reason) {
        out->problems.assign(1, reason);
        out->summary = "refused";
    };
    if (!(fs > 0)) return refuse("no sample rate");
    std::vector<GfRow> serial, par;
    std::vector<double> fir;
    bool have_fir = false;
    std::vector<std::string> parts, notes;
    std::vector<int> owners;
    int par_block = -1;
    for (size_t i = 0; i < blocks.size(); ++i) {
        const GfBlock& b = blocks[i];
        if (b.bypass) continue;
        std::string name = "block " + std::to_string(i + 1) + " (" + kind_name(b.kind) + ")";
        BlockOut bo;
        if (!design_block(b, i, fs, &notes, &bo, &why)) return refuse(why);
        parts.push_back(bo.text);
        if (!bo.par.empty()) {
            if (!par.empty()) return refuse(name + ": a filter holds one step-invariant Bessel low-pass (one parallel group)");
            if (bo.par.size() > static_cast<size_t>(kGfdMaxParallel))
                return refuse(name + ": more than " + std::to_string(kGfdMaxParallel) + " parallel sections");
            par = bo.par;
            par_block = static_cast<int>(i);
        }
        for (const GfRow& r : bo.sos) {
            serial.push_back(r);
            owners.push_back(static_cast<int>(i));
        }
        if (serial.size() + par.size() > static_cast<size_t>(kGfdMaxSections))
            return refuse(name + ": the filter would need more than " + std::to_string(kGfdMaxSections) + " sections");
        if (bo.has_taps) {
            fir = have_fir ? convolve(fir, bo.taps) : bo.taps;
            have_fir = true;
            if (fir.size() > static_cast<size_t>(kGfdMaxTaps))
                return refuse(name + ": the FIR blocks together would need " + std::to_string(fir.size()) +
                              " taps, more than " + std::to_string(kGfdMaxTaps));
        }
    }
    std::vector<GfRow> all = serial;
    all.insert(all.end(), par.begin(), par.end());
    bool finite = true;
    for (const GfRow& r : all)
        for (double v : r) finite = finite && std::isfinite(v);
    for (double v : fir) finite = finite && std::isfinite(v);
    if (!finite) return refuse("the design is not finite");
    if (!all.empty() && gfd_max_pole(all) >= 1.0) return refuse("the design is not stable");
    // A symmetric or antisymmetric FIR of n taps delays every frequency by (n - 1)/2 samples, (n - 1)/(2 fs) seconds
    // (plan Eq. 95; Section 64.1, Eqs. 251 and 252); any other FIR has no constant delay (NaN). The streaming kinds
    // take at most kGfdMaxStreamingTaps taps (interfaces.md, Section 25.2).
    int n = have_fir ? static_cast<int>(fir.size()) : 0;
    out->ok = true;
    out->sos = serial;
    out->par = par;
    out->taps = have_fir ? fir : std::vector<double>();
    out->sections = static_cast<int>(serial.size() + par.size());
    out->parallel = static_cast<int>(par.size());
    out->length = n;
    out->linear_phase = coeff_fir_symmetry(out->taps) != 0;
    out->delay_ms = n ? (out->linear_phase ? 1000.0 * (n - 1) / (2.0 * fs) : NAN) : 0.0;
    out->streaming_ok = n <= kGfdMaxStreamingTaps;
    out->sos_block = owners;
    out->par_block = par_block;
    out->problems = notes;
    if (!parts.empty()) {
        std::string s;
        for (size_t k = 0; k < parts.size(); ++k) s += (k ? "; " : "") + parts[k];
        out->summary = s;
    } else {
        out->summary = blocks.empty() ? "no filter" : "all blocks bypassed";
    }
}

void gfd_design_json(yyjson_val* blocks, double fs, GfDesign* out) {
    design_reset(out, fs);
    std::vector<GfBlock> nb;
    std::string why;
    if (!gfd_normalize(blocks, &nb, &why)) {
        out->problems.assign(1, why);
        out->summary = "refused";
        return;
    }
    design_normalized(nb, fs, out);
}

void gfd_design(const std::vector<GfBlock>& blocks, double fs, GfDesign* out) {
    design_reset(out, fs);
    design_normalized(blocks, fs, out);
}

bool gfd_active(const GfDesign& d) { return d.ok && (d.sections > 0 || d.length > 0); }

std::vector<std::array<double, 5>> gfd_rows(const GfDesign& d) {
    std::vector<std::array<double, 5>> out;
    for (const GfRow& s : d.sos) out.push_back({s[0], s[1], s[2], s[4], s[5]});
    for (const GfRow& s : d.par) out.push_back({s[0], s[1], s[2], s[4], s[5]});
    return out;
}

std::vector<GfTapGroup> gfd_tap_groups(const GfDesign& d) {
    std::vector<GfTapGroup> out;
    for (size_t i = 0; i < d.taps.size(); i += kGfdTapsPerCommand) {
        GfTapGroup g;
        g.first = static_cast<int>(i);
        for (int k = 0; k < kGfdTapsPerCommand; ++k) g.taps[k] = i + k < d.taps.size() ? d.taps[i + k] : 0.0;
        out.push_back(g);
    }
    return out;
}

// ---- responses -----------------------------------------------------------------------------------------------------------

// B, A and their derivatives with respect to omega at e^{i omega} = 1 / z1 (genfilter._section_terms).
// With z1 = e^{-i omega}, dz1/domega = -i z1 and d(z1^2)/domega = -2i z1^2, so dB/domega = -i (b1 z1 + 2 b2 z1^2) and
// likewise for A. The group delay of the section is then -d arg(B/A)/domega = -Im(dB/B - dA/A) samples, since
// d ln H / domega = H'/H and arg H = Im ln H.
static void section_terms(const GfRow& row, GfComplex z1, GfComplex* B, GfComplex* A, GfComplex* dB, GfComplex* dA) {
    GfComplex z2 = z1 * z1;
    *B = row[0] + row[1] * z1 + row[2] * z2;
    *A = 1.0 + row[4] * z1 + row[5] * z2;
    const GfComplex mi(0.0, -1.0);
    *dB = mi * (row[1] * z1 + 2.0 * row[2] * z2);
    *dA = mi * (row[4] * z1 + 2.0 * row[5] * z2);
}

// H(f) = (product of the serial sections) x (sum of the parallel sections) x (FIR), plan Eq. 86, each evaluated at
// z^-1 = exp(-i 2 pi f / fs).
std::vector<GfComplex> gfd_response(const GfDesign& d, const std::vector<double>& f) {
    std::vector<GfComplex> h(f.size(), GfComplex(1.0, 0.0));
    for (size_t i = 0; i < f.size(); ++i) {
        GfComplex z1 = std::exp(GfComplex(0.0, -2 * kPi * f[i] / d.fs));
        GfComplex B, A, dB, dA;
        for (const GfRow& row : d.sos) {
            section_terms(row, z1, &B, &A, &dB, &dA);
            h[i] = h[i] * B / A;
        }
        if (!d.par.empty()) {
            GfComplex hp(0.0, 0.0);
            for (const GfRow& row : d.par) {
                section_terms(row, z1, &B, &A, &dB, &dA);
                hp = hp + B / A;
            }
            h[i] = h[i] * hp;
        }
        if (d.length) {
            GfComplex s(0.0, 0.0);
            for (int n = 0; n < d.length; ++n) {
                double th = -2 * kPi * ((f[i] / d.fs) * n);
                s += GfComplex(std::cos(th), std::sin(th)) * d.taps[n];
            }
            h[i] = h[i] * s;
        }
    }
    return h;
}

// numpy.unwrap with the default discontinuity pi.
// (numpy/lib/_function_base_impl.py, lines 1825-1852, v2.4.6, as filter_design.cpp's np_unwrap describes. The reduction
// mod(dd + pi, 2 pi) is written with fmod and one correction: fmod takes the sign of the dividend, so a negative
// remainder gets 2 pi added, NumPy's npy_divmod rule; a zero remainder, of either sign, then gives ddmod = -pi as
// NumPy's +0 does.)
static void unwrap(std::vector<double>* p) {
    double corr = 0.0;
    std::vector<double> in = *p;
    for (size_t i = 1; i < in.size(); ++i) {
        double dd = in[i] - in[i - 1];
        double m = std::fmod(dd + kPi, 2 * kPi);
        if (m != 0 && (m < 0)) m += 2 * kPi;
        double ddmod = m - kPi;
        if (ddmod == -kPi && dd > 0) ddmod = kPi;
        double ph = ddmod - dd;
        if (std::fabs(dd) < kPi) ph = 0;
        corr += ph;
        (*p)[i] = in[i] + corr;
    }
}

// The frequencies of the sections' complex zeros and poles (and of the parallel group's poles), from their angles in
// the z-plane, within the plots' span, 10 Hz to 0.45 fs (genfilter._root_freqs). A notch's null, or a narrow peak or
// cut, lies between the log grid's points, 1.29 % apart at 600 points, and would show only partly; at its own frequency
// it shows in full (interfaces.md, Section 25.4). A real root lies at 0 or fs/2, outside the span.
static std::vector<double> root_freqs(const GfDesign& d) {
    double fs = d.fs, lo = kPlotFMin, hi = kMaxFreqFs * fs;
    std::vector<std::array<double, 3>> polys;
    for (const GfRow& r : d.sos) polys.push_back({r[0], r[1], r[2]});
    for (const GfRow& r : d.sos) polys.push_back({1.0, r[4], r[5]});
    for (const GfRow& r : d.par) polys.push_back({1.0, r[4], r[5]});
    std::vector<double> out;
    // A complex pair of c0 z^2 + c1 z + c2 is z = (-c1 +- i sqrt(-disc)) / (2 c0); the root with positive imaginary
    // part has the angle atan2(sqrt(-disc) / (2 |c0|), -c1 / (2 c0)), and an angle theta on the unit circle's scale is
    // the frequency theta fs / (2 pi). The "1.29 % apart" above is the grid's ratio at 48 kHz:
    // (0.45 x 48000 / 10)^(1/599) = 1.0129.
    for (const auto& c : polys) {  // c0 z^2 + c1 z + c2 = 0, from c0 + c1 z^-1 + c2 z^-2
        double disc = c[1] * c[1] - 4.0 * c[0] * c[2];
        if (c[0] == 0.0 || disc >= 0.0) continue;
        double f = std::atan2(std::sqrt(-disc) / (2.0 * std::fabs(c[0])), -c[1] / (2.0 * c[0])) * fs / (2.0 * kPi);
        if (f > lo && f < hi) out.push_back(f);
    }
    return out;
}

// The plots' frequencies (genfilter.plot_grid): the log grid from 10 Hz to 0.45 fs with the roots' frequencies added,
// in rising order, a point closer than 1e-9 of its frequency to the one below it left out.
// (The relative gap 1e-9 below which a point is dropped is genfilter.py's, a design choice: it only removes a root
// frequency that coincides with a grid point or another root to rounding.)
static std::vector<double> plot_grid(const GfDesign& d, int points) {
    std::vector<double> f = logspace(std::log10(kPlotFMin), std::log10(kMaxFreqFs * d.fs), points);
    std::vector<double> extra = root_freqs(d);
    f.insert(f.end(), extra.begin(), extra.end());
    std::sort(f.begin(), f.end());
    std::vector<double> g;
    for (size_t i = 0; i < f.size(); ++i)
        if (i == 0 || f[i] - f[i - 1] > 1e-9 * f[i]) g.push_back(f[i]);
    return g;
}

// {f, mag_db, phase_deg, gd_ms} on the log grid from 10 Hz to 0.45 fs with the roots' frequencies (plot_grid). A
// symmetric or antisymmetric FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would otherwise
// turn by 360 degrees every 1/delay hertz and hide the rest; it stays in the group delay, which is the sections' (from
// their derivatives) plus that delay. Any other FIR keeps its own delay in the phase (where that turns by more than
// half a turn between neighbouring points, the unwrapped phase cannot follow it), and its group delay is
// Re(sum n h[n] e^{-i w n} / sum h[n] e^{-i w n}) (plan, Section 64); a point where its sum is within 1e-9 of the
// taps' sum of magnitudes counts as a null as a section's zero does. At a point on a section's zero (its numerator within 1e-9 of its coefficients' sum of magnitudes, a
// notch's null) the level is the floor, -300 dB, and the phase and the group delay are not defined (NaN, null in the
// JSON); the phase is unwrapped over the other points.
// (The formulas: a section's group delay -Im(dB/B - dA/A), section_terms; the parallel group's -Im(H_p'/H_p) with
// H_p' = sum (dB A - B dA) / A^2, the derivative of sum B/A; a symmetric FIR's real amplitude
// sum h[n] cos(w (n - c)) and delay c (plan Section 64.1, Eq. 251); any other FIR's delay
// c + Re(sum (n - c) h[n] e^{-i w (n - c)} / S) (Eq. 253 taken about the centre). The null tolerance 1e-9 is
// genfilter.py's, a design choice (plan Section 64.1); the floor 1e-15 in magnitude is -300 dB, interfaces.md,
// Section 25.4.)
void gfd_plots(const GfDesign& d, GfPlots* out, int points) {
    double fs = d.fs;
    std::vector<double> f = plot_grid(d, points);
    size_t np = f.size();
    std::vector<GfComplex> h(np, GfComplex(1.0, 0.0));
    std::vector<double> gd(np, 0.0);  // samples
    std::vector<char> null(np, 0);
    double c = d.length ? (d.length - 1) / 2.0 : 0.0;
    const int sym = d.length ? coeff_fir_symmetry(d.taps) : 1;
    double tap_sum = 0.0;
    for (double v : d.taps) tap_sum += std::fabs(v);
    for (size_t i = 0; i < np; ++i) {
        GfComplex z1 = std::exp(GfComplex(0.0, -2 * kPi * f[i] / fs));
        GfComplex B, A, dB, dA;
        for (const GfRow& row : d.sos) {
            section_terms(row, z1, &B, &A, &dB, &dA);
            bool on = std::abs(B) <= 1e-9 * (std::fabs(row[0]) + std::fabs(row[1]) + std::fabs(row[2]));
            if (on) null[i] = 1;
            h[i] = h[i] * B / A;
            gd[i] = gd[i] - ((on ? GfComplex(0.0, 0.0) : dB / B) - dA / A).imag();
        }
        if (!d.par.empty()) {
            GfComplex hp(0.0, 0.0), dhp(0.0, 0.0);
            for (const GfRow& row : d.par) {
                section_terms(row, z1, &B, &A, &dB, &dA);
                hp = hp + B / A;
                dhp = dhp + (dB * A - B * dA) / (A * A);
            }
            h[i] = h[i] * hp;
            gd[i] = gd[i] - (dhp / hp).imag();
        }
        if (d.length && sym == 1) {
            // the symmetric FIR is its real amplitude times the pure delay c = (L - 1)/2 samples
            double amp = 0.0;
            double ff = f[i] / fs;
            for (int n = 0; n < d.length; ++n) amp += std::cos(2.0 * kPi * (ff * (n - c))) * d.taps[n];
            h[i] = h[i] * amp;
            gd[i] = gd[i] + c;
        } else if (d.length) {
            // S = sum h[n] e^{-i w (n - c)} and H = S e^{-i w c}: an antisymmetric FIR's S is -i times a real
            // amplitude, so its delay is c as well; any other's delay is c + Re(sum (n - c) h[n] e^{-i w (n - c)} / S)
            double ff = f[i] / fs;
            GfComplex s(0.0, 0.0), ds(0.0, 0.0);
            for (int n = 0; n < d.length; ++n) {
                double th = -2.0 * kPi * (ff * (n - c));
                GfComplex e(std::cos(th) * d.taps[n], std::sin(th) * d.taps[n]);
                s += e;
                ds += e * (n - c);
            }
            if (sym == -1) {
                h[i] = h[i] * s;
                gd[i] = gd[i] + c;
            } else {
                h[i] = h[i] * s * std::exp(GfComplex(0.0, -2.0 * kPi * ff * c));
                if (std::abs(s) <= 1e-9 * tap_sum)
                    null[i] = 1;
                else
                    gd[i] = gd[i] + c + (ds / s).real();
            }
        }
    }
    std::vector<double> mag(np), ph(np, NAN), kept;  // kept: the phases off the nulls, unwrapped together
    size_t i_ref = 0;
    double best = -1.0;
    for (size_t i = 0; i < np; ++i) {
        double a = std::abs(h[i]);
        mag[i] = 20.0 * std::log10(std::max(a, 1e-15));
        if (std::isnan(a)) mag[i] = NAN;
        if (null[i]) {
            mag[i] = 20.0 * std::log10(1e-15);
            gd[i] = NAN;
            continue;
        }
        kept.push_back(std::arg(h[i]));
        if (a > best) {
            best = a;
            i_ref = i;
        }
    }
    unwrap(&kept);
    for (size_t i = 0, k = 0; i < np; ++i)
        if (!null[i]) ph[i] = kept[k++];
    // the branch that puts the passband (the largest gain on the grid) within +-180 degrees
    // (std::nearbyint rounds halves to even in the default rounding mode, as Python's round() and np.round do.)
    double turns = std::nearbyint(ph[i_ref] / (2.0 * kPi));
    for (double& v : ph) v = v - 2.0 * kPi * turns;
    out->f.resize(np);
    out->mag_db.resize(np);
    out->phase_deg.resize(np);
    out->gd_ms.resize(np);
    for (size_t i = 0; i < np; ++i) {
        out->f[i] = sixdig(f[i]);
        out->mag_db[i] = sixdig(mag[i]);
        out->phase_deg[i] = sixdig(ph[i] * (180.0 / kPi));
        out->gd_ms[i] = sixdig(gd[i] / fs * 1000.0);
    }
}

static yyjson_mut_val* num_list(yyjson_mut_doc* doc, const std::vector<double>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(doc);
    for (double x : v) yyjson_mut_arr_append(a, std::isfinite(x) ? yyjson_mut_real(doc, x) : yyjson_mut_null(doc));
    return a;
}

yyjson_mut_val* gfd_plots_into(yyjson_mut_doc* doc, yyjson_mut_val* obj, const GfPlots& p) {
    yyjson_mut_obj_add_val(doc, obj, "f", num_list(doc, p.f));
    yyjson_mut_obj_add_val(doc, obj, "mag_db", num_list(doc, p.mag_db));
    yyjson_mut_obj_add_val(doc, obj, "phase_deg", num_list(doc, p.phase_deg));
    yyjson_mut_obj_add_val(doc, obj, "gd_ms", num_list(doc, p.gd_ms));
    return obj;
}

// ---- the poles and zeros for the editor's map ---------------------------------------------------------------------------

// The zeros and poles in the z-plane of one section (b0 b1 b2 1 a1 a2): the roots of b0 z^2 + b1 z + b2 and of
// z^2 + a1 z + a2, both one degree lower for a first-order section (b2 = a2 = 0), so that no root at z = 0 appears that
// would cancel. A numerator of lower degree (b0 = 0, the step-invariant terms) has its other zeros at infinity.
static void section_roots(const GfRow& row, std::vector<GfComplex>* zr, std::vector<GfComplex>* pr) {
    double b[3] = {row[0], row[1], row[2]};
    double a[3] = {1.0, row[4], row[5]};
    int nb = 3, na = 3;
    if (b[2] == 0.0 && a[2] == 0.0) nb = na = 2;
    int lead = 0;
    while (lead < nb && b[lead] == 0.0) ++lead;  // numpy.trim_zeros(b, "f")
    zr->clear();
    if (nb - lead > 1) *zr = gfd_poly_roots(b + lead, nb - lead);
    *pr = gfd_poly_roots(a, na);
}

// For the z-plane root r, s = sigma + j omega = fs ln r (framework_plan.md, Eq. 99): the natural frequency
// f_n = |s| / 2 pi (Hz); Q = |s| / (-2 sigma) for a complex root left of the frequency axis, NaN otherwise; and whether
// s is real (a plain decay, z real and positive), for which f_n = |sigma| / 2 pi is its corner.
// (Derivation of Q: a pole pair s = -w_n / (2Q) +- i w_n sqrt(1 - 1/(4Q^2)) of s^2 + (w_n / Q) s + w_n^2 has |s| = w_n
// and Re s = -w_n / (2Q), so Q = |s| / (-2 Re s). The map z = exp(s / fs) of plan Eq. 99 is inverted by the principal
// logarithm, which returns the s with |Im s| <= pi fs, the one whose frequency lies within the band 0 to fs/2.
// The tolerances 1e-9 (realness), 1e-12 (the floors) are genfilter.py's, design choices.)
static void natural(GfComplex r, double fs, double* fn, double* q, bool* real) {
    // fs ln r as NumPy forms it, a complex product: at r = 0 it is (-inf, nan), so that f_n is infinite and s not real
    GfComplex lr = std::log(r);
    GfComplex s(fs * lr.real() - 0.0 * lr.imag(), fs * lr.imag() + 0.0 * lr.real());
    double as = std::hypot(s.real(), s.imag());
    *fn = as / (2.0 * kPi);
    *real = std::fabs(s.imag()) <= 1e-9 * std::max(as, 1e-12);
    *q = (!*real && s.real() < -1e-12 * std::max(as, 1.0)) ? as / (-2.0 * s.real()) : NAN;
}

// (1e-12 is genfilter.ORIGIN, a design choice. zpk2sos pads with roots at exactly 0, and the roots of a section's
// quadratic whose last coefficient is 0 come out as exact zeros, so they fall within it.)
static const double kOrigin = 1e-12;  // |z| at or below which a root counts as z = 0 (genfilter.ORIGIN)

// The roots with Im >= 0 (each conjugate pair once) as {f, q, real, n}, equal ones counted together; a root at z = 0
// has no image in the s-plane and is left out.
// (Two roots count as equal when their f agree within 1e-9 relative plus 1e-12 absolute and their Q within 1e-9
// relative: genfilter.py's tolerances, design choices; repeated roots that rounding has separated fall within them.)
static std::vector<GfRootGroup> group(const std::vector<GfComplex>& items, double fs) {
    std::vector<GfRootGroup> out;
    for (const GfComplex& r : items) {
        if (r.imag() < -1e-12 * std::max(std::abs(r), 1e-300) || std::abs(r) <= kOrigin) continue;
        double fn, q;
        bool real;
        natural(r, fs, &fn, &q, &real);
        bool found = false;
        for (GfRootGroup& e : out) {
            if (std::fabs(e.f - fn) <= 1e-9 * std::max(fn, 1e-9) + 1e-12 && e.real == real &&
                std::isnan(e.q) == std::isnan(q) && (std::isnan(q) || std::fabs(e.q - q) <= 1e-9 * q)) {
                e.n += 1;
                found = true;
                break;
            }
        }
        if (!found) out.push_back(GfRootGroup{fn, q, real, 1});
    }
    return out;
}

void gfd_roots(const GfDesign& d, GfRoots* out) {
    out->poles.clear();
    out->zeros.clear();
    out->blocks.clear();
    std::vector<int> order;  // the blocks in the order of first appearance, then sorted
    std::vector<std::vector<GfComplex>> pz, pp;
    auto slot_of = [&](int blk) {
        for (size_t i = 0; i < order.size(); ++i)
            if (order[i] == blk) return i;
        order.push_back(blk);
        pz.emplace_back();
        pp.emplace_back();
        return order.size() - 1;
    };
    auto take = [&](int blk, const std::vector<GfComplex>& zr, const std::vector<GfComplex>& pr) {
        size_t e = slot_of(blk);
        for (const GfComplex& r : zr) {
            out->zeros.push_back({r.real(), r.imag(), static_cast<double>(blk)});
            pz[e].push_back(r);
        }
        for (const GfComplex& r : pr) {
            out->poles.push_back({r.real(), r.imag(), static_cast<double>(blk)});
            pp[e].push_back(r);
        }
    };
    for (size_t i = 0; i < d.sos.size() && i < d.sos_block.size(); ++i) {
        std::vector<GfComplex> zr, pr;
        section_roots(d.sos[i], &zr, &pr);
        take(d.sos_block[i], zr, pr);
    }
    for (const GfRow& row : d.par) {
        std::vector<GfComplex> zr, pr;
        section_roots(row, &zr, &pr);
        take(d.par_block, {}, pr);
    }
    // SciPy pairs an odd-order filter's roots so that one section has two zeros and one pole and another one zero and
    // two poles; each then carries a root at z = 0 that the other cancels. A block's roots at the origin cancel in
    // pairs, in its own lists and in the z-plane lists (the last ones of the block first, as genfilter.roots does).
    for (size_t e = 0; e < order.size(); ++e) {
        auto at_origin = [](const GfComplex& r) { return std::abs(r) <= kOrigin; };
        const std::ptrdiff_t nz = std::count_if(pz[e].begin(), pz[e].end(), at_origin);
        const std::ptrdiff_t np = std::count_if(pp[e].begin(), pp[e].end(), at_origin);
        const std::ptrdiff_t k = std::min(nz, np);
        if (k == 0) continue;
        for (std::vector<GfComplex>* list : {&pz[e], &pp[e]}) {
            std::ptrdiff_t left = k;
            std::vector<GfComplex> kept;
            for (const GfComplex& r : *list) {
                if (left > 0 && at_origin(r)) --left;
                else kept.push_back(r);
            }
            *list = kept;
        }
        for (std::vector<std::array<double, 3>>* flat : {&out->zeros, &out->poles}) {
            std::ptrdiff_t left = k;
            for (size_t i = flat->size(); i-- > 0 && left > 0;) {
                const auto& v = (*flat)[i];
                if (static_cast<int>(v[2]) == order[e] && std::hypot(v[0], v[1]) <= kOrigin) {
                    flat->erase(flat->begin() + static_cast<std::ptrdiff_t>(i));
                    --left;
                }
            }
        }
    }
    std::vector<size_t> idx(order.size());
    std::iota(idx.begin(), idx.end(), 0);
    std::sort(idx.begin(), idx.end(), [&](size_t a, size_t b) { return order[a] < order[b]; });
    for (size_t k : idx) {
        int blk = order[k];
        GfBlockRoots br;
        br.block = blk;
        br.kind = (0 <= blk && blk < static_cast<int>(d.blocks.size())) ? d.blocks[blk].kind : "";
        br.poles = group(pp[k], d.fs);
        br.zeros = group(pz[k], d.fs);
        out->blocks.push_back(br);
    }
    // An FIR of L taps has L - 1 zeros (its polynomial in z^-1 has degree L - 1); they are counted, not listed
    // (interfaces.md, Section 25.4). The parallel group's zeros are not computed (plan Section 27.3).
    out->fir_zeros = std::max(0, d.length - 1);
    out->parallel_zeros = !d.par.empty();
}

static yyjson_mut_val* root_list(yyjson_mut_doc* doc, const std::vector<std::array<double, 3>>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(doc);
    for (const auto& r : v) {
        yyjson_mut_val* e = yyjson_mut_arr(doc);
        yyjson_mut_arr_add_real(doc, e, r[0]);
        yyjson_mut_arr_add_real(doc, e, r[1]);
        yyjson_mut_arr_add_sint(doc, e, static_cast<int64_t>(r[2]));
        yyjson_mut_arr_append(a, e);
    }
    return a;
}

static yyjson_mut_val* group_list(yyjson_mut_doc* doc, const std::vector<GfRootGroup>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(doc);
    for (const GfRootGroup& g : v) {
        yyjson_mut_val* e = yyjson_mut_obj(doc);
        yyjson_mut_obj_add_val(doc, e, "f", std::isfinite(g.f) ? yyjson_mut_real(doc, g.f) : yyjson_mut_null(doc));
        yyjson_mut_obj_add_val(doc, e, "q", std::isfinite(g.q) ? yyjson_mut_real(doc, g.q) : yyjson_mut_null(doc));
        yyjson_mut_obj_add_bool(doc, e, "real", g.real);
        yyjson_mut_obj_add_sint(doc, e, "n", g.n);
        yyjson_mut_arr_append(a, e);
    }
    return a;
}

yyjson_mut_val* gfd_roots_json(yyjson_mut_doc* doc, const GfRoots& r) {
    yyjson_mut_val* o = yyjson_mut_obj(doc);
    yyjson_mut_obj_add_val(doc, o, "poles", root_list(doc, r.poles));
    yyjson_mut_obj_add_val(doc, o, "zeros", root_list(doc, r.zeros));
    yyjson_mut_obj_add_sint(doc, o, "fir_zeros", r.fir_zeros);
    yyjson_mut_obj_add_bool(doc, o, "parallel_zeros", r.parallel_zeros);
    yyjson_mut_val* blocks = yyjson_mut_arr(doc);
    for (const GfBlockRoots& b : r.blocks) {
        yyjson_mut_val* e = yyjson_mut_obj(doc);
        yyjson_mut_obj_add_sint(doc, e, "block", b.block);
        yyjson_mut_obj_add_strncpy(doc, e, "kind", b.kind.data(), b.kind.size());
        yyjson_mut_obj_add_val(doc, e, "poles", group_list(doc, b.poles));
        yyjson_mut_obj_add_val(doc, e, "zeros", group_list(doc, b.zeros));
        yyjson_mut_arr_append(blocks, e);
    }
    yyjson_mut_obj_add_val(doc, o, "blocks", blocks);
    return o;
}
