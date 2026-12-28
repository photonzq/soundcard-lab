// The impedance analyser's formulas (impedance_calc.h): a port of frontend/scm_client/impedance.py. Each function keeps
// the order of the Python code's operations, so that the results agree with it to rounding.
#include "impedance_calc.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static const double kInf = std::numeric_limits<double>::infinity();
static const double kPi = 3.141592653589793;
static const double kRadToDeg = 180.0 / 3.141592653589793;  // numpy's degrees and Python's math.degrees

// ---- complex numbers with numpy's arithmetic ---------------------------------------------------------------------------

Cx operator+(Cx a, Cx b) { return Cx{a.re + b.re, a.im + b.im}; }
Cx operator-(Cx a, Cx b) { return Cx{a.re - b.re, a.im - b.im}; }
Cx operator-(Cx a) { return Cx{-a.re, -a.im}; }
Cx operator*(Cx a, Cx b) { return Cx{a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re}; }

Cx operator/(Cx a, Cx b) {
    // numpy's complex division (loops of the true_divide ufunc): Smith's method, and a division by 0 + 0j that gives
    // the parts' own divisions by zero (inf or NaN), as numpy does under errstate(divide="ignore")
    // (numpy/_core/src/umath/loops.c.src at tag v2.2.6, @TYPE@_divide, lines 2076-2106, line for line; numpy divides
    // the imaginary part by |b.im| where this code divides by |b.re|, both 0 in that branch.) Smith's method
    // (impedance_calc.h): (a.re + j a.im) / (b.re + j b.im) multiplied above and below by 1 - j r with
    // r = b.im / b.re when |b.re| >= |b.im|, which leaves the denominator b.re + b.im r = |b|^2 / b.re and never forms
    // |b|^2 itself, so that it neither overflows nor underflows where the naive formula would; the other branch swaps
    // the roles of the two parts.
    double br = std::fabs(b.re), bi = std::fabs(b.im);
    if (br >= bi) {
        if (br == 0.0 && bi == 0.0) return Cx{a.re / br, a.im / br};
        double rat = b.im / b.re;
        double scl = 1.0 / (b.re + b.im * rat);
        return Cx{(a.re + a.im * rat) * scl, (a.im - a.re * rat) * scl};
    }
    double rat = b.re / b.im;
    double scl = 1.0 / (b.im + b.re * rat);
    return Cx{(a.re * rat + a.im) * scl, (a.im * rat - a.re) * scl};
}

double cabs(Cx a) { return std::hypot(a.re, a.im); }
double carg(Cx a) { return std::atan2(a.im, a.re); }
bool cfinite(Cx a) { return std::isfinite(a.re) && std::isfinite(a.im); }

// numpy's npy_csqrt fallback (numpy/_core/src/npymath/npy_math_complex.c.src at tag v2.2.6, lines 345-420), without
// its rescaling of parts near DBL_MAX, which no impedance reaches: with t = sqrt((|re| + |z|) / 2), the root is
// (t, im / (2t)) for re >= 0 and (|im| / (2t), copysign(t, im)) for re < 0. Derivation: (x + j y)^2 = re + j im
// gives x^2 - y^2 = re and 2 x y = im, with x^2 + y^2 = |z|, so x^2 = (re + |z|) / 2 and y^2 = (|z| - re) / 2; the
// larger of the two is computed from the sum |re| + |z| (no cancellation) and the smaller from im / (2t).
Cx csqrt_np(Cx a) {
    if (a.re == 0.0 && a.im == 0.0) return Cx{0.0, a.im};
    if (std::isinf(a.im)) return Cx{kInf, a.im};
    if (std::isnan(a.re) || std::isnan(a.im)) return Cx{kNaN, kNaN};
    double t = std::sqrt((std::fabs(a.re) + std::hypot(a.re, a.im)) * 0.5);
    if (a.re >= 0.0) return Cx{t, a.im / (2.0 * t)};
    return Cx{std::fabs(a.im) / (2.0 * t), std::copysign(t, a.im)};
}

// ---- constants --------------------------------------------------------------------------------------------------------

const char* const kImpSteps[IMP_STEPS] = {"thru", "open", "short", "load"};
const char* const kImpInputTypes[IMP_INPUT_TYPES] = {"mic", "line", "instrument"};
// Focusrite, Scarlett 2i2 4th Gen User Guide, version 4.0, 13 June 2024, Specifications, p. 43: Input Impedance 3 kOhm
// (microphone inputs), 60 kOhm (line inputs), 1 MOhm (instrument inputs); see impedance_calc.h.
const double kImpInputOhm[IMP_INPUT_TYPES] = {3e3, 60e3, 1e6};

bool imp_is_input_type(const std::string& type) {
    if (type == "custom") return true;  // a resistance the user enters (impedance_plan.md, Section 8.3)
    for (int i = 0; i < IMP_INPUT_TYPES; ++i)
        if (type == kImpInputTypes[i]) return true;
    return false;
}

double imp_input_ohm(const std::string& type, double custom_ohm) {
    if (type == "custom" && custom_ohm > 0.0 && std::isfinite(custom_ohm)) return custom_ohm;
    for (int i = 0; i < IMP_INPUT_TYPES; ++i)
        if (type == kImpInputTypes[i]) return kImpInputOhm[i];
    return kImpInputOhm[1];
}

const char* const kImpFlagNames[IMP_FLAG_COUNT] = {"ratio", "no signal", "coherence", "suppression",
                                                   "strong compensation", "near a standard", "input loading",
                                                   "band edge", "outside the calibration", "negative resistance"};

// In the order of ImpLimits (impedance_calc.h): ratio 0.01 to 100, LIMP's R/100 to R*100 (LIMP User Manual v1.9.8,
// Section 4.7.1, p. 29), the owner's decision; coherence 0.9, the owner's decision, a design choice; suppression 10,
// compensation 0.5, near a standard 10, loading 0.1, band edge 20 Hz and 0.4 fs: starting settings, design choices,
// each described with what a smaller or larger value does in impedance_plan.md, Section 10, item 3.
const ImpLimits kImpLimits = {0.01, 100.0, 0.9, 10.0, 0.5, 10.0, 0.1, 20.0, 0.4};
const char* const kImpLimitNames[IMP_LIMIT_COUNT] = {"ratio_low", "ratio_high", "coherence", "suppression",
                                                     "compensation", "near_standard", "loading", "band_low_hz",
                                                     "band_high_fraction"};

double imp_limit_value(const ImpLimits& lim, int i) {
    switch (i) {
        case 0: return lim.ratio_low;
        case 1: return lim.ratio_high;
        case 2: return lim.coherence;
        case 3: return lim.suppression;
        case 4: return lim.compensation;
        case 5: return lim.near_standard;
        case 6: return lim.loading;
        case 7: return lim.band_low_hz;
        default: return lim.band_high_fraction;
    }
}

// In the order of ImpChecks: the thru within 2 dB (REW's limit for its open calibration, REW help "Impedance
// Measurement"); then starting settings, design choices (impedance_plan.md, Section 10, item 4): input 2's resistance
// found by the open within a factor 3 of the stated one, Z_L below 1 ohm (Section 5.7, "below an ohm"), R' within 5 %
// of the entered R in the series mode and within 30 % of R || R_in2 in the shunt mode.
const ImpChecks kImpChecks = {2.0, 3.0, 1.0, 0.05, 0.3};

// ---- Eqs. (1), (2), (6) and (30) ----------------------------------------------------------------------------------------

CVec imp_raw_z(const CVec& h, const CVec& r, bool series) {
    CVec out(h.size());
    for (size_t i = 0; i < h.size(); ++i) {
        Cx one_minus = cx(1.0) - h[i];
        out[i] = series ? (r[i] * h[i]) / one_minus : (r[i] * one_minus) / h[i];
    }
    return out;
}

// Eq. (30): R alone; R in parallel with C, 1 / (1/R + j w C) = R / (1 + j w R C), with C entered in pF (1e-12 F);
// or R in series with L, R + j w L, with L entered in nH (1e-9 H).
CVec imp_element_z(const ImpElement& spec, const RVec& f) {
    CVec out(f.size());
    double r = spec.ohm;
    for (size_t i = 0; i < f.size(); ++i) {
        double w = 2.0 * kPi * f[i];
        if (spec.extra == "c") {  // r / (1 + 1j w r C 1e-12), multiplied in the Python code's order
            Cx t = cx(0.0, 1.0) * cx(w);
            t = t * cx(r);
            t = t * cx(spec.c_pf);
            t = t * cx(1e-12);
            out[i] = cx(r) / (cx(1.0) + t);
        } else if (spec.extra == "l") {  // r + 1j w L 1e-9
            Cx t = cx(0.0, 1.0) * cx(w);
            t = t * cx(spec.l_nh);
            t = t * cx(1e-9);
            out[i] = cx(r) + t;
        } else {
            out[i] = cx(r);
        }
    }
    return out;
}

CVec imp_parallel(const CVec& a, const CVec& b) {
    CVec out(a.size());
    for (size_t i = 0; i < a.size(); ++i) out[i] = (a[i] * b[i]) / (a[i] + b[i]);
    return out;
}

CVec imp_coordinate(const CVec& h_m, const CVec& h_thru) {
    // If h_m = h_thru / (1 + x), inverting the normalized transfer gives x directly.
    // The thru then maps to zero, and the calibration equations can use the same coordinate for each standard.
    // In the series mode H = Z_eff / (R' + Z_eff), so x = 1/H - 1 = R' / Z_eff, an admittance times R'; with the
    // device's lead Z_L in series and input 2's admittance Y_sh across them, 1 / Z_eff = Y_sh + 1 / (Z + Z_L), which
    // is Eq. (7), w = R' (Y_sh + 1 / (Z + Z_L)). In the shunt mode H = R'_eff / (Z_eff + R'_eff), so
    // x = Z_eff / R', an impedance over R', which is Eq. (10), v = (Z_L + 1 / (Y_p + 1/Z)) / R'.
    CVec out(h_m.size());
    for (size_t i = 0; i < h_m.size(); ++i) out[i] = h_thru[i] / h_m[i] - cx(1.0);
    return out;
}

// ---- the parameters of each mode, with the stand-ins of Table 3 ----------------------------------------------------------

// Eq. (8), derived from Eq. (7), w = R' (Y_sh + 1 / (Z + Z_L)), at the three standards: the open (Z -> infinity)
// gives w_o = R' Y_sh; the short (Z = 0) w_s = R' (Y_sh + 1 / Z_L); the load (Z = Z_std) w_l = R' (Y_sh + 1 /
// (Z_std + Z_L)). Hence Y_sh = w_o / R' and Z_L = R' / (w_s - w_o); and from the load, Z_std + Z_L = R' / (w_l - w_o),
// so Z_std = R' (1 / (w_l - w_o) - 1 / (w_s - w_o)) = R' (w_s - w_l) / ((w_l - w_o)(w_s - w_o)), that is
// R' = Z_std (w_l - w_o)(w_s - w_o) / (w_s - w_l). A skipped step takes Table 3's stand-in and the remaining
// equations are solved the same way, branch by branch below.
ImpParams imp_series_parameters(const CVec* w_o, const CVec* w_s, const CVec* w_l, const CVec& z_std, const CVec& z_r,
                                Cx y_in2) {
    size_t n = z_r.size();
    ImpParams p;
    p.r_eff.assign(n, cx(0.0));
    p.y.assign(n, cx(0.0));
    p.z_l.assign(n, cx(0.0));
    for (size_t i = 0; i < n; ++i) {
        Cx rp, y_sh, z_l = cx(0.0);
        if (w_l == nullptr) {  // R' as entered
            rp = z_r[i];
            y_sh = w_o ? (*w_o)[i] / rp : y_in2;
            if (w_s) z_l = cx(1.0) / ((*w_s)[i] / rp - y_sh);
        } else if (w_o && w_s) {  // Eq. (8)
            Cx wo = (*w_o)[i], ws = (*w_s)[i], wl = (*w_l)[i];
            rp = ((z_std[i] * (wl - wo)) * (ws - wo)) / (ws - wl);
            y_sh = wo / rp;
            z_l = rp / (ws - wo);
        } else if (w_o) {  // short skipped: Z_L = 0
            Cx wo = (*w_o)[i], wl = (*w_l)[i];
            rp = z_std[i] * (wl - wo);
            y_sh = wo / rp;
        } else if (w_s) {  // open skipped: Y_sh = 1/R_in2; a = 1/R' from a quadratic
            // a (w_s - w_l) = Z_std (a w_s - Y)(a w_l - Y)
            // (from the short, 1 / Z_L = a w_s - Y, and the load, 1 / (Z_std + Z_L) = a w_l - Y, so
            // Z_std = 1 / (a w_l - Y) - 1 / (a w_s - Y) = a (w_s - w_l) / ((a w_l - Y)(a w_s - Y)). Expanded:
            // Z_std w_s w_l a^2 - (Z_std Y (w_s + w_l) + (w_s - w_l)) a + Z_std Y^2 = 0, the coefficients qa, qb, qc,
            // solved by the quadratic formula a = (-qb +- sqrt(qb^2 - 4 qa qc)) / (2 qa) with numpy's principal
            // complex root. Both roots satisfy the two equations; the one nearer 1 / R as entered is taken as the
            // physical 1 / R', since the fixture's resistor is known to within its tolerance.)
            Cx ws = (*w_s)[i], wl = (*w_l)[i], y = y_in2, zs = z_std[i];
            Cx qa = (zs * ws) * wl;
            Cx qb = -((zs * y) * (ws + wl) + (ws - wl));
            Cx qc = (zs * y) * y;
            Cx disc = csqrt_np(qb * qb - (cx(4.0) * qa) * qc);
            Cx a1 = (-qb + disc) / (cx(2.0) * qa);
            Cx a2 = (-qb - disc) / (cx(2.0) * qa);
            Cx target = cx(1.0) / z_r[i];
            Cx a = cabs(a1 - target) <= cabs(a2 - target) ? a1 : a2;
            rp = cx(1.0) / a;
            y_sh = y;
            z_l = cx(1.0) / (ws / rp - y_sh);
        } else {  // open and short skipped
            y_sh = y_in2;
            rp = (*w_l)[i] / (y_sh + cx(1.0) / z_std[i]);
        }
        p.r_eff[i] = rp;
        p.y[i] = y_sh;
        p.z_l[i] = z_l;
    }
    return p;
}

// Eq. (11), derived from Eq. (10), v = (Z_L + 1 / (Y_p + 1/Z)) / R', at the three standards: the short (Z = 0)
// gives v_s = Z_L / R'; the open (Z -> infinity) v_o = (Z_L + 1 / Y_p) / R'; the load v_l = (Z_L + 1 / (Y_p +
// 1 / Z_std)) / R'. Hence Z_L = R' v_s and Y_p = 1 / (R' (v_o - v_s)); and from the load,
// 1 / (R' (v_l - v_s)) = Y_p + 1 / Z_std = 1 / (R' (v_o - v_s)) + 1 / Z_std, so
// R' = Z_std (1 / (v_l - v_s) - 1 / (v_o - v_s)). The stand-ins of Table 3 (Y_p = 0, Z_L = 0, R' = R || R_in2, the
// last LIMP's practice of entering R || R_in in place of R, LIMP User Manual v1.9.8, Section 4.7.1, p. 29) reduce the
// branches below.
ImpParams imp_shunt_parameters(const CVec* v_o, const CVec* v_s, const CVec* v_l, const CVec& z_std, const CVec& z_r,
                               Cx y_in2) {
    size_t n = z_r.size();
    ImpParams p;
    p.r_eff.assign(n, cx(0.0));
    p.y.assign(n, cx(0.0));
    p.z_l.assign(n, cx(0.0));
    for (size_t i = 0; i < n; ++i) {
        Cx rp, y_p = cx(0.0), z_l = cx(0.0);
        if (v_l == nullptr) {  // R' = R || R_in2
            rp = cx(1.0) / (cx(1.0) / z_r[i] + y_in2);
            if (v_s) z_l = rp * (*v_s)[i];
            if (v_o) y_p = cx(1.0) / (rp * (*v_o)[i] - z_l);
        } else if (v_o && v_s) {  // Eq. (11)
            Cx vo = (*v_o)[i], vs = (*v_s)[i], vl = (*v_l)[i];
            Cx z_l_r = vs;  // Z_L / R'
            rp = z_std[i] * (cx(1.0) / (vl - vs) - cx(1.0) / (vo - vs));
            z_l = rp * z_l_r;
            y_p = cx(1.0) / (rp * (vo - vs));
        } else if (v_o) {  // short skipped: Z_L = 0
            Cx vo = (*v_o)[i], vl = (*v_l)[i];
            rp = z_std[i] * (cx(1.0) / vl - cx(1.0) / vo);
            y_p = cx(1.0) / (rp * vo);
        } else if (v_s) {  // open skipped: Y_p = 0
            Cx vs = (*v_s)[i], vl = (*v_l)[i];
            rp = z_std[i] / (vl - vs);
            z_l = rp * vs;
        } else {
            rp = z_std[i] / (*v_l)[i];
        }
        p.r_eff[i] = rp;
        p.y[i] = y_p;
        p.z_l[i] = z_l;
    }
    return p;
}

// Eqs. (28) and (29): Eq. (7) or Eq. (10) solved for Z with the device's coordinate x. Series:
// x / R' = Y_sh + 1 / (Z + Z_L), so Z = 1 / (x / R' - Y_sh) - Z_L. Shunt: R' x - Z_L = 1 / (Y_p + 1/Z), so
// Z = 1 / (1 / (R' x - Z_L) - Y_p). Each parameter appears once, so that a skipped step's stand-in (0) simply
// drops its term.
CVec imp_corrected(bool series, const CVec& h_m, const CVec& h_thru, const ImpParams& p) {
    CVec out(h_m.size());
    for (size_t i = 0; i < h_m.size(); ++i) {
        Cx x = h_thru[i] / h_m[i] - cx(1.0);
        if (series)
            out[i] = cx(1.0) / (x / p.r_eff[i] - p.y[i]) - p.z_l[i];
        else
            out[i] = cx(1.0) / (cx(1.0) / (p.r_eff[i] * x - p.z_l[i]) - p.y[i]);
    }
    return out;
}

CVec imp_osl(const CVec& m_o, const CVec& m_s, const CVec& m_l, const CVec& m_x, const CVec& z_std) {
    CVec out(m_x.size());
    for (size_t i = 0; i < m_x.size(); ++i)
        out[i] = ((z_std[i] * (m_s[i] - m_x[i])) * (m_l[i] - m_o[i])) / ((m_x[i] - m_o[i]) * (m_s[i] - m_l[i]));
    return out;
}

// ---- interpolation of a stored step onto the device's frequencies (Section 5.7) ------------------------------------------

static double sign_np(double v) {
    if (std::isnan(v)) return kNaN;
    return v > 0 ? 1.0 : v < 0 ? -1.0 : 0.0;
}

static bool differ_np(double a, double b) { return !(a == b); }  // numpy's != (NaN differs from everything)

// The end slope of the monotone cubic: SciPy's PchipInterpolator._edge_case (scipy/interpolate/_cubic.py at tag
// v1.14.1, lines 262-275, BSD-3-Clause), the one-sided three-point estimate ((2 h0 + h1) d0 - h0 d1) / (h0 + h1) (the
// derivative at the end of the parabola through the first three points), set to 0 when its sign differs from the
// first secant's d0, and limited to 3 d0 when the secants change sign and it exceeds 3 |d0| (SciPy's comments:
// "one-sided three-point estimate for the derivative", "try to preserve shape"; its docstring credits the end rule to
// C. Moler, Numerical Computing with MATLAB, 2004, and its code comment to that book's Chapter 3.6, pchiptx.m).
static double edge_slope(double h0, double h1, double d0, double d1) {
    double s = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1);
    if (differ_np(sign_np(s), sign_np(d0))) return 0.0;
    if (differ_np(sign_np(d0), sign_np(d1)) && std::fabs(s) > std::fabs(3 * d0)) return 3 * d0;
    return s;
}

// Fritsch-Carlson slopes of the monotone piecewise cubic through (x, y), y real.
// The interior rule is SciPy's PchipInterpolator._find_derivatives (scipy/interpolate/_cubic.py at tag v1.14.1,
// lines 277-324, BSD-3-Clause), whose docstring cites F. N. Fritsch, J. Butland, SIAM J. Sci. Stat. Comput. 5(2),
// 300-304 (1984), https://doi.org/10.1137/0905021: with h_k = x_{k+1} - x_k and the secants d_k, the slope at an
// interior point is 0 where d_{k-1} and d_k differ in sign or either is 0, else the weighted harmonic mean
// (w1 + w2) / m_k = w1 / d_{k-1} + w2 / d_k with w1 = 2 h_k + h_{k-1}, w2 = h_k + 2 h_{k-1}. Two points give the
// straight line (both slopes the secant), as SciPy's "only have two points" branch does.
static RVec pchip_slopes(const RVec& x, const RVec& y) {
    size_t n = x.size();
    RVec h(n - 1), d(n - 1), m(n, 0.0);
    for (size_t k = 0; k + 1 < n; ++k) {
        h[k] = x[k + 1] - x[k];
        d[k] = (y[k + 1] - y[k]) / h[k];
    }
    if (n == 2) {
        m[0] = m[1] = d[0];
        return m;
    }
    for (size_t k = 1; k + 1 < n; ++k) {
        if (d[k - 1] * d[k] <= 0) {
            m[k] = 0.0;
        } else {
            double w1 = 2 * h[k] + h[k - 1], w2 = h[k] + 2 * h[k - 1];
            // The harmonic mean approaches the smaller secant slope, which limits overshoot.
            // Reversing direction at a knot instead gives the zero slope above.
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k]);
        }
    }
    m[0] = edge_slope(h[0], h[1], d[0], d[1]);
    m[n - 1] = edge_slope(h[n - 2], h[n - 3], d[n - 2], d[n - 3]);
    return m;
}

static double pchip_at(const RVec& x, const RVec& y, const RVec& m, double xi) {
    if (std::isnan(xi)) return kNaN;
    size_t n = x.size();
    // np.searchsorted(x, xi) (the first index with x >= xi) less 1, clipped to 0 .. n - 2
    size_t pos = static_cast<size_t>(std::lower_bound(x.begin(), x.end(), xi) - x.begin());
    long long k = static_cast<long long>(pos) - 1;
    if (k < 0) k = 0;
    if (k > static_cast<long long>(n) - 2) k = static_cast<long long>(n) - 2;
    size_t j = static_cast<size_t>(k);
    double h = x[j + 1] - x[j];
    double t = (xi - x[j]) / h;
    double t2 = t * t, t3 = std::pow(t, 3.0);
    // The cubic Hermite basis on t in [0, 1]: h00 = 2t^3 - 3t^2 + 1 and h01 = -2t^3 + 3t^2 carry the end values,
    // h10 = t^3 - 2t^2 + t and h11 = t^3 - t^2 the end slopes (times h, since d/dx = (1/h) d/dt). Each is the cubic
    // with value or slope 1 at one end and 0 in the other three conditions, e.g. h10(0) = 0, h10'(0) = 1,
    // h10(1) = 0, h10'(1) = 0; so the sum below matches y and m at both ends of the interval.
    double h00 = 2 * t3 - 3 * t2 + 1, h10 = t3 - 2 * t2 + t, h01 = -2 * t3 + 3 * t2, h11 = t3 - t2;
    return h00 * y[j] + h10 * h * m[j] + h01 * y[j + 1] + h11 * h * m[j + 1];
}

// np.interp for xi within [x[0], x[n-1]] or NaN (the callers clip first).
// numpy's arr_interp (numpy/_core/src/multiarray/compiled_base.c at tag v2.2.6, lines 668-704, BSD-3-Clause): the
// value at an abscissa returned exactly, the last abscissa returning the last value, and, when the line from the left
// point gives NaN (an infinite slope times zero, say), the same line from the right point, then the common value
// where both ends are equal ("If we get nan in one direction, try the other").
static double interp_np(const RVec& x, const RVec& y, double xi) {
    if (std::isnan(xi)) return xi;
    size_t n = x.size();
    if (xi < x[0]) return y[0];
    if (xi > x[n - 1]) return y[n - 1];
    // the j with x[j] <= xi < x[j+1], or n - 1 when xi is the last abscissa
    size_t j = static_cast<size_t>(std::upper_bound(x.begin(), x.end(), xi) - x.begin()) - 1;
    if (j >= n - 1) return y[n - 1];
    if (x[j] == xi) return y[j];
    double slope = (y[j + 1] - y[j]) / (x[j + 1] - x[j]);
    double r = slope * (xi - x[j]) + y[j];
    if (std::isnan(r)) {
        r = slope * (xi - x[j + 1]) + y[j + 1];
        if (std::isnan(r) && y[j] == y[j + 1]) r = y[j];
    }
    return r;
}

// a + 1j * b as numpy computes it for real arrays a and b
static Cx join_np(double a, double b) { return cx(a) + cx(0.0, 1.0) * cx(b); }

void imp_interpolate(const RVec& f_cal, const CVec& values, const RVec& f, bool pchip, CVec* out,
                     std::vector<char>* outside) {
    size_t nf = f.size();
    std::vector<size_t> good;
    for (size_t i = 0; i < f_cal.size() && i < values.size(); ++i)
        if (cfinite(values[i]) && f_cal[i] > 0) good.push_back(i);
    std::stable_sort(good.begin(), good.end(),
                     [&](size_t a, size_t b) { return std::log(f_cal[a]) < std::log(f_cal[b]); });
    RVec x, yr, yi;
    for (size_t i : good) {
        x.push_back(std::log(f_cal[i]));
        yr.push_back(values[i].re);
        yi.push_back(values[i].im);
    }
    RVec xi(nf);
    for (size_t i = 0; i < nf; ++i) xi[i] = f[i] > 0 ? std::log(f[i]) : kNaN;
    out->assign(nf, cx(kNaN, 0.0));
    outside->assign(nf, 1);
    if (x.empty()) return;
    size_t n = x.size();
    // a frequency counts as outside when it lies beyond the calibrated range by more than rounding
    // (1e-9 in ln f, a relative 1e-9 in frequency: a design choice, far above the rounding of a logarithm and far
    // below any frequency step)
    for (size_t i = 0; i < nf; ++i)
        (*outside)[i] = (xi[i] < x[0] - 1e-9) || (xi[i] > x[n - 1] + 1e-9) || !std::isfinite(xi[i]);
    if (n == 1) {
        out->assign(nf, Cx{yr[0], yi[0]});
        return;
    }
    bool cubic = pchip && n >= 3;
    RVec mr, mi;
    if (cubic) {
        mr = pchip_slopes(x, yr);
        mi = pchip_slopes(x, yi);
    }
    for (size_t i = 0; i < nf; ++i) {
        double xc = xi[i];
        if (!std::isnan(xc)) xc = std::min(std::max(xc, x[0]), x[n - 1]);
        if (cubic)
            (*out)[i] = join_np(pchip_at(x, yr, mr, xc), pchip_at(x, yi, mi, xc));
        else
            (*out)[i] = join_np(interp_np(x, yr, xc), interp_np(x, yi, xc));
    }
}

// ---- the correction of a sweep with the steps measured --------------------------------------------------------------------

ImpResult imp_correct(bool series, const RVec& f, const CVec& h_m, const ImpStep* const steps[IMP_STEPS],
                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip,
                      double custom_ohm) {
    ImpResult res;
    size_t n = f.size();
    res.outside.assign(n, 0);
    CVec at[IMP_STEPS];
    bool have[IMP_STEPS];
    for (int s = 0; s < IMP_STEPS; ++s) {
        have[s] = steps[s] != nullptr;
        if (!have[s]) continue;
        std::vector<char> out;
        imp_interpolate(steps[s]->f, steps[s]->h, f, pchip, &at[s], &out);
        for (size_t i = 0; i < n; ++i) res.outside[i] = res.outside[i] || out[i];
    }
    res.h_thru = have[IMP_THRU] ? at[IMP_THRU] : CVec(n, cx(1.0));
    res.have_coord[IMP_THRU] = false;
    for (int s = IMP_OPEN; s < IMP_STEPS; ++s) {
        res.have_coord[s] = have[s];
        if (have[s]) res.coord[s] = imp_coordinate(at[s], res.h_thru);
    }
    CVec z_r = imp_element_z(r_spec, f);
    CVec z_std = imp_element_z(std_spec, f);
    Cx y_in2 = cx(1.0 / imp_input_ohm(input_type, custom_ohm));
    const CVec* co = res.have_coord[IMP_OPEN] ? &res.coord[IMP_OPEN] : nullptr;
    const CVec* cs = res.have_coord[IMP_SHORT] ? &res.coord[IMP_SHORT] : nullptr;
    const CVec* cl = res.have_coord[IMP_LOAD] ? &res.coord[IMP_LOAD] : nullptr;
    res.p = series ? imp_series_parameters(co, cs, cl, z_std, z_r, y_in2)
                   : imp_shunt_parameters(co, cs, cl, z_std, z_r, y_in2);
    res.z = imp_corrected(series, h_m, res.h_thru, res.p);
    res.z_raw = imp_raw_z(h_m, z_r, series);
    res.x = imp_coordinate(h_m, res.h_thru);
    return res;
}

// ---- Eq. (27): the representations ----------------------------------------------------------------------------------------

const char* const kImpRepNames[IMP_REP_COUNT] = {"abs", "phase_deg", "rs", "xs", "cs", "ls", "gp",
                                                 "bp",  "cp",        "lp", "rp", "q",  "d"};

// Eq. (27), Keysight's definitions (Impedance Measurement Handbook, 5950-3000, Table 1-2, p. 16; see
// impedance_calc.h): Cs = -1 / (w Xs), Ls = Xs / w, Cp = Bp / w, Lp = -1 / (w Bp), Rp = 1 / Gp, Q = |Xs| / Rs,
// D = 1 / Q.
ImpRep imp_representations(const RVec& f, const CVec& z_in) {
    size_t n = f.size();
    ImpRep r;
    for (int k = 0; k < IMP_REP_COUNT; ++k) r.v[k].assign(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        Cx z = z_in[i] * cx(1.0);  // z * np.ones(f.shape), a complex product as numpy makes it
        double w = 2.0 * kPi * f[i];
        Cx y = cx(1.0) / z;
        double rs = z.re, xs = z.im, gp = y.re, bp = y.im;
        double q = std::fabs(xs) / rs;
        r.v[REP_ABS][i] = cabs(z);
        r.v[REP_PHASE][i] = carg(z) * kRadToDeg;
        r.v[REP_RS][i] = rs;
        r.v[REP_XS][i] = xs;
        r.v[REP_CS][i] = -1 / (w * xs);
        r.v[REP_LS][i] = xs / w;
        r.v[REP_GP][i] = gp;
        r.v[REP_BP][i] = bp;
        r.v[REP_CP][i] = bp / w;
        r.v[REP_LP][i] = -1 / (w * bp);
        r.v[REP_RP][i] = 1 / gp;
        r.v[REP_Q][i] = q;
        r.v[REP_D][i] = 1 / q;
    }
    return r;
}

// ---- Section 7: the flags ---------------------------------------------------------------------------------------------------

std::vector<int64_t> imp_flags(bool series, const RVec& f, const ImpResult& result, double r_ohm, const RVec* coherence,
                               double sample_rate, const ImpLimits& lim) {
    size_t n = f.size();
    std::vector<int64_t> out(n, 0);
    double k = lim.near_standard;
    for (size_t i = 0; i < n; ++i) {
        Cx z = result.z[i];
        double absz = cabs(z);
        bool finite = cfinite(z);
        if (!finite) out[i] |= IMP_FLAG_NO_SIGNAL;
        double ratio = r_ohm != 0.0 ? absz / std::fabs(r_ohm) : kNaN;
        if (finite && (ratio < lim.ratio_low || ratio > lim.ratio_high)) out[i] |= IMP_FLAG_RATIO;
        if (coherence != nullptr) {
            double c = (*coherence)[i];
            if (std::isfinite(c) && c < lim.coherence) out[i] |= IMP_FLAG_COHERENCE;
        }
        // Suppression: Q = |X| / |R| above the limit, or D = 1/Q above it. When one part is many times the other, the
        // smaller part is a small difference of the measured values and inherits their error amplified, as the MFIA's
        // error amplification ratio warns (impedance_plan.md, Section 7).
        double q = std::fabs(z.im) / std::fabs(z.re);
        if (finite && (q > lim.suppression || 1 / q > lim.suppression)) out[i] |= IMP_FLAG_SUPPRESSION;
        // Strong compensation: |Z - Z_raw| / |Z|, the share of the result that the correction supplied.
        double comp = cabs(z - result.z_raw[i]) / absz;
        if (finite && comp > lim.compensation) out[i] |= IMP_FLAG_COMPENSATION;
        // near the short: the lead it measured is at least 1/k of the result; near the open (shunt mode): the stray
        // it measured carries at least 1/k of the current (a skipped step's stand-in, 0, flags nothing)
        bool near = absz < k * cabs(result.p.z_l[i]);
        if (!series) near = near || (absz * cabs(result.p.y[i]) > 1 / k);
        if (finite && near) out[i] |= IMP_FLAG_NEAR_STANDARD;
        // Input loading (series mode): input 2's admittance across the device changes the reading by about
        // -Z Y_sh (impedance_plan.md, Eq. 13), so |Z| |Y_sh| is the relative size of that correction.
        if (series && finite && absz * cabs(result.p.y[i]) > lim.loading) out[i] |= IMP_FLAG_LOADING;
        bool edge = f[i] < lim.band_low_hz;
        if (sample_rate != 0.0) edge = edge || f[i] > lim.band_high_fraction * sample_rate;
        if (edge) out[i] |= IMP_FLAG_BAND_EDGE;
        if (result.outside[i]) out[i] |= IMP_FLAG_CALIBRATION;
        if (finite && z.re < 0) out[i] |= IMP_FLAG_NEGATIVE;
    }
    return out;
}

std::string imp_flag_text(int64_t bits) {
    std::string out;
    for (int b = 0; b < IMP_FLAG_COUNT; ++b) {
        if (!(bits & (int64_t{1} << b))) continue;
        if (!out.empty()) out += ", ";
        out += kImpFlagNames[b];
    }
    return out;
}

// ---- numerical and text helpers ------------------------------------------------------------------------------------------

double imp_nanmedian(const RVec& v) {
    RVec a;
    for (double x : v)
        if (!std::isnan(x)) a.push_back(x);
    if (a.empty()) return kNaN;
    std::sort(a.begin(), a.end());
    size_t n = a.size();
    if (n % 2 == 1) return a[n / 2];
    return (a[n / 2 - 1] + a[n / 2]) / 2.0;
}

double imp_nanmin(const RVec& v) {
    double m = kNaN;
    for (double x : v)
        if (!std::isnan(x) && (std::isnan(m) || x < m)) m = x;
    return m;
}

double imp_nanmax(const RVec& v) {
    double m = kNaN;
    for (double x : v)
        if (!std::isnan(x) && (std::isnan(m) || x > m)) m = x;
    return m;
}

std::string pyfmt(const char* fmt, double v) {
    if (!std::isfinite(v)) {
        bool plus = std::strchr(fmt, '+') != nullptr;
        if (std::isnan(v)) return plus ? "+nan" : "nan";
        if (v < 0) return "-inf";
        return plus ? "+inf" : "inf";
    }
    char buf[64];
    std::snprintf(buf, sizeof(buf), fmt, v);
    return buf;
}

// CPython's repr (impedance_calc.h gives the source): the fewest significant digits, 1 to 17, that read back to v,
// then fixed notation for a scientific exponent from -4 to 15 and exponent notation outside it, with ".0" added to a
// whole number in fixed notation. 17 digits always read back: a double's 53-bit significand needs
// ceil(1 + 53 log10 2) = ceil(16.95) = 17 decimal digits to be recovered (the value of max_digits10 for double).
std::string py_float_repr(double v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v < 0 ? "-inf" : "inf";
    if (v == 0.0) return std::signbit(v) ? "-0.0" : "0.0";
    char buf[64];
    for (int p = 1; p <= 17; ++p) {  // the fewest significant digits that read back to v
        std::snprintf(buf, sizeof(buf), "%.*e", p - 1, v);
        if (std::strtod(buf, nullptr) == v) break;
    }
    // buf: [-]d.ddde[+-]xx
    std::string s = buf;
    bool neg = s[0] == '-';
    if (neg) s.erase(0, 1);
    size_t epos = s.find('e');
    int exp10 = std::atoi(s.c_str() + epos + 1);
    std::string digits;
    for (size_t i = 0; i < epos; ++i)
        if (s[i] != '.') digits += s[i];
    while (digits.size() > 1 && digits.back() == '0') digits.pop_back();
    std::string out;
    if (exp10 >= -4 && exp10 < 16) {
        if (exp10 >= 0) {
            std::string ip = digits.substr(0, std::min(digits.size(), static_cast<size_t>(exp10 + 1)));
            while (ip.size() < static_cast<size_t>(exp10 + 1)) ip += '0';
            std::string fp = digits.size() > static_cast<size_t>(exp10 + 1) ? digits.substr(exp10 + 1) : "0";
            out = ip + "." + fp;
        } else {
            out = "0." + std::string(static_cast<size_t>(-exp10 - 1), '0') + digits;
        }
    } else {
        out = digits.substr(0, 1);
        if (digits.size() > 1) out += "." + digits.substr(1);
        char e[16];
        std::snprintf(e, sizeof(e), "e%c%02d", exp10 < 0 ? '-' : '+', exp10 < 0 ? -exp10 : exp10);
        out += e;
    }
    return neg ? "-" + out : out;
}

// The SI prefixes mega, kilo, none and milli (scales 1e6, 1e3, 1, 1e-3) with four significant digits; below 1 mOhm
// the value stays in mOhm with three.
std::string imp_ohm_text(double v) {
    if (!std::isfinite(v)) return "infinity";
    static const double scales[4] = {1e6, 1e3, 1.0, 1e-3};
    static const char* const units[4] = {"M\xCE\xA9", "k\xCE\xA9", "\xCE\xA9", "m\xCE\xA9"};
    for (int i = 0; i < 4; ++i)
        if (std::fabs(v) >= scales[i]) return pyfmt("%.4g", v / scales[i]) + " " + units[i];
    return pyfmt("%.3g", v * 1e3) + " m\xCE\xA9";
}

// ---- Section 5.6: swapped inputs, and the wrong mode ------------------------------------------------------------------------

// impedance_plan.md, Section 5.6: in the series mode (R first, device to ground) the short gives U2 = 0, |H_s| near 0,
// and the open U2 = U1, |H_o| near 1 (by Eq. 1's divider H = Z / (R + Z)); in the shunt mode the reverse. Inputs
// swapped measure 1/H, which reverses the order, as REW's impedance help describes for a series rig (the impedance
// about R too high and the phase near 180 degrees). The medians over frequency are compared so that a few bad points
// do not decide.
std::string imp_swap_check(bool series, const CVec& h_open, const CVec& h_short) {
    RVec ao, as;
    for (const Cx& h : h_open) ao.push_back(cabs(h));
    for (const Cx& h : h_short) as.push_back(cabs(h));
    double ho = imp_nanmedian(ao), hs = imp_nanmedian(as);
    if (!(std::isfinite(ho) && std::isfinite(hs))) return "the open or the short has no values";
    if (series && hs >= ho)
        return "the short reads |H| = " + pyfmt("%.3g", hs) + " and the open " + pyfmt("%.3g", ho) +
               ": in the series mode the short must read the smaller. U1 and U2 are swapped, or the fixture "
               "is wired for the shunt mode.";
    if (!series && hs <= ho)
        return "the short reads |H| = " + pyfmt("%.3g", hs) + " and the open " + pyfmt("%.3g", ho) +
               ": in the shunt mode the open must read the smaller. U1 and U2 are swapped, or the fixture "
               "is wired for the series mode.";
    return "";
}

// ---- Section 5.7: the checks of each step's parameter -----------------------------------------------------------------------

// An input type by its name in the page's list, not its key (ui_audit.md, IMP-25).
static std::string input_type_name(const std::string& key) {
    if (key == "mic") return "Mic";
    if (key == "line") return "Line";
    if (key == "instrument") return "Instrument";
    if (key == "custom") return "Custom";
    return key;
}

void imp_step_checks(bool series, const ImpResult& result, const ImpElement& r_spec, const std::string& input_type,
                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS], double custom_ohm) {
    for (int s = 0; s < IMP_STEPS; ++s) out[s].clear();
    double r_ohm = r_spec.ohm;
    double r_in2 = imp_input_ohm(input_type, custom_ohm);
    size_t n = result.z.size();
    if (measured[IMP_THRU]) {
        RVec g(n);
        for (size_t i = 0; i < n; ++i) g[i] = 20 * std::log10(cabs(result.h_thru[i]));
        double g_db = imp_nanmedian(g);
        if (std::fabs(g_db) > kImpChecks.thru_db)
            out[IMP_THRU] = "the channels' gain ratio is " + pyfmt("%+.2f", g_db) + " dB, beyond the " +
                            pyfmt("%g", kImpChecks.thru_db) +
                            " dB expected: check the input gains and that both probes are on one node";
    }
    if (measured[IMP_OPEN] && series && (measured[IMP_THRU] || measured[IMP_LOAD])) {
        RVec yr(n);
        for (size_t i = 0; i < n; ++i) yr[i] = result.p.y[i].re;
        double g = imp_nanmedian(yr);
        double r_found = g > 0 ? 1 / g : kInf;
        double k = kImpChecks.y_sh_factor;
        if (!(r_in2 / k <= r_found && r_found <= r_in2 * k))
            out[IMP_OPEN] = "the open finds the resistance of U2's input at " + imp_ohm_text(r_found) +
                            ", not within a factor " + pyfmt("%g", k) + " of the " + imp_ohm_text(r_in2) +
                            (input_type == "custom" ? std::string(" entered for Custom")
                                                     : " stated for the type " + input_type_name(input_type)) +
                            ": check the input type and the wiring";
    }
    if (measured[IMP_SHORT]) {
        RVec a(n);
        for (size_t i = 0; i < n; ++i) a[i] = cabs(result.p.z_l[i]);
        double zl = imp_nanmedian(a);
        if (zl > kImpChecks.z_l_ohm)
            out[IMP_SHORT] = "the short finds " + imp_ohm_text(zl) + " in series with the device, above " +
                             imp_ohm_text(kImpChecks.z_l_ohm) + ": check the leads and the short";
    }
    if (measured[IMP_LOAD] && r_ohm > 0) {
        RVec a(n);
        for (size_t i = 0; i < n; ++i) a[i] = cabs(result.p.r_eff[i]);
        double rp = imp_nanmedian(a);
        if (series) {
            double dev = rp / r_ohm - 1;
            if (std::fabs(dev) > kImpChecks.r_series)
                out[IMP_LOAD] = "the load finds R' = " + imp_ohm_text(rp) + ", " + pyfmt("%+.1f", 100 * dev) +
                                " % from the entered R: check R, the standard's value and the wiring";
        } else {
            // shunt mode: input 2 loads R, so the load step should find R' = R || R_in2 = R R_in2 / (R + R_in2)
            double ref = r_ohm * r_in2 / (r_ohm + r_in2);
            double dev = rp / ref - 1;
            if (std::fabs(dev) > kImpChecks.r_shunt)
                out[IMP_LOAD] = "the load finds R' = " + imp_ohm_text(rp) + ", " + pyfmt("%+.1f", 100 * dev) +
                                " % from R || R_in2 = " + imp_ohm_text(ref) +
                                ": check R, the standard's value, the input type and the wiring";
        }
    }
}

// ---- files: ZMA and CSV -----------------------------------------------------------------------------------------------------

// One line per frequency, "frequency |Z| phase" (impedance_calc.h), with CRLF line ends; the frequency and the phase
// to six significant digits and |Z| to nine, the precision the Python port printed (a design choice).
std::string imp_zma_text(const RVec& f, const CVec& z) {
    std::string out;
    bool first = true;
    for (size_t i = 0; i < f.size() && i < z.size(); ++i) {
        if (!(cfinite(z[i]) && std::isfinite(f[i]))) continue;
        if (!first) out += "\r\n";
        first = false;
        out += pyfmt("%.6g", f[i]) + " " + pyfmt("%.9g", cabs(z[i])) + " " + pyfmt("%.6g", carg(z[i]) * kRadToDeg);
    }
    return out + "\r\n";
}

// One field of a ZMA line as a number: the whole field must read, else it is not one.
static bool zma_number(const std::string& s, double* v) {
    if (s.empty()) return false;
    char* end = nullptr;
    *v = std::strtod(s.c_str(), &end);
    return end != s.c_str() && *end == '\0';
}

bool imp_zma_parse(const std::string& text, RVec* f, CVec* z, std::string* why) {
    struct Point {
        double f, mag, deg;
    };
    std::vector<Point> pts;
    size_t line_no = 0, pos = text.compare(0, 3, "\xEF\xBB\xBF") == 0 ? 3 : 0;  // a UTF-8 byte-order mark left out
    while (pos <= text.size()) {
        size_t end = text.find('\n', pos);
        if (end == std::string::npos) end = text.size();
        const std::string line = text.substr(pos, end - pos);
        pos = end + 1;
        ++line_no;
        // a decimal comma ("100,5 8,25 10,0" or "100,5;8,25;10,0"), which the comma as a separator would read as other
        // numbers: a comma between two digits on a line whose fields are also separated by spaces, tabs or semicolons
        // is refused, not misread
        const size_t first = line.find_first_not_of(" \t");
        if (first != std::string::npos && (std::isdigit(static_cast<unsigned char>(line[first])) ||
                                           line[first] == '+' || line[first] == '-' || line[first] == '.')) {
            const size_t last = line.find_last_not_of(" \t\r");
            const bool spaced = line.find_first_of(" \t;", first) < last;
            bool decimal_comma = false;
            for (size_t i = 1; i + 1 < line.size(); ++i)
                if (line[i] == ',' && std::isdigit(static_cast<unsigned char>(line[i - 1])) &&
                    std::isdigit(static_cast<unsigned char>(line[i + 1])))
                    decimal_comma = true;
            if (spaced && decimal_comma) {
                *why = "line " + std::to_string(line_no) + " writes a decimal comma: the reader takes a decimal point";
                return false;
            }
        }
        std::vector<std::string> fields;
        std::string cur;
        for (char ch : line) {
            if (ch == ' ' || ch == '\t' || ch == ',' || ch == ';' || ch == '\r') {
                if (!cur.empty()) fields.push_back(cur);
                cur.clear();
            } else {
                cur += ch;
            }
        }
        if (!cur.empty()) fields.push_back(cur);
        double v[3];
        if (fields.empty() || !zma_number(fields[0], &v[0])) continue;  // empty, or a comment or a header
        const std::string at = "line " + std::to_string(line_no);
        if (fields.size() < 3 || !zma_number(fields[1], &v[1]) || !zma_number(fields[2], &v[2])) {
            *why = at + " starts with a number but does not hold three: frequency, |Z| and phase";
            return false;
        }
        if (!std::isfinite(v[0]) || !std::isfinite(v[1]) || !std::isfinite(v[2])) {
            *why = at + " holds a value that is not a finite number";
            return false;
        }
        if (v[0] <= 0.0) {
            *why = at + " has a frequency that is not above 0 Hz";
            return false;
        }
        if (v[1] < 0.0) {
            *why = at + " has a negative |Z|";
            return false;
        }
        if (pts.size() >= kImpZmaMaxPoints) {
            *why = "the file holds more than " + std::to_string(kImpZmaMaxPoints) + " points";
            return false;
        }
        pts.push_back({v[0], v[1], v[2]});
    }
    std::stable_sort(pts.begin(), pts.end(), [](const Point& a, const Point& b) { return a.f < b.f; });
    std::vector<Point> kept;
    for (const Point& p : pts)
        if (kept.empty() || p.f > kept.back().f) kept.push_back(p);  // a frequency repeated: its first line
    if (kept.size() < 2) {
        *why = "the file holds fewer than two points of frequency, |Z| and phase";
        return false;
    }
    f->clear();
    z->clear();
    for (const Point& p : kept) {
        const double a = p.deg / kRadToDeg;
        f->push_back(p.f);
        z->push_back(cx(p.mag * std::cos(a), p.mag * std::sin(a)));
    }
    return true;
}

std::vector<int64_t> imp_import_flags(const CVec& z) {
    std::vector<int64_t> out(z.size(), 0);
    for (size_t i = 0; i < z.size(); ++i) {
        if (!cfinite(z[i])) out[i] |= IMP_FLAG_NO_SIGNAL;
        else if (z[i].re < 0.0) out[i] |= IMP_FLAG_NEGATIVE;
    }
    return out;
}

static const char* const kCsvColumns =
    "frequency_hz,re_ohm,im_ohm,abs_ohm,phase_deg,rs_ohm,xs_ohm,cs_f,ls_h,gp_s,bp_s,cp_f,lp_h,rp_ohm,q,d,coherence,flags,"
    "flag_names,h_m_re,h_m_im";

static std::string cell(double v) { return std::isfinite(v) ? pyfmt("%.9g", v) : std::string(); }

std::string imp_csv_text(const RVec& f, const CVec& z, const CVec& h_m, const RVec* coherence,
                         const std::vector<int64_t>& flag_bits, const std::vector<std::string>& header_lines) {
    ImpRep rep = imp_representations(f, z);
    std::string out;
    for (const std::string& line : header_lines) out += "# " + line + "\r\n";
    out += kCsvColumns;
    for (size_t i = 0; i < f.size(); ++i) {
        out += "\r\n";
        double coh = coherence != nullptr ? (*coherence)[i] : kNaN;
        double vals[17] = {f[i], z[i].re, z[i].im, rep.v[REP_ABS][i], rep.v[REP_PHASE][i], rep.v[REP_RS][i],
                           rep.v[REP_XS][i], rep.v[REP_CS][i], rep.v[REP_LS][i], rep.v[REP_GP][i], rep.v[REP_BP][i],
                           rep.v[REP_CP][i], rep.v[REP_LP][i], rep.v[REP_RP][i], rep.v[REP_Q][i], rep.v[REP_D][i], coh};
        for (int k = 0; k < 17; ++k) {
            if (k) out += ",";
            out += cell(vals[k]);
        }
        int64_t bits = flag_bits[i];
        Cx hm = h_m[i];
        bool hf = cfinite(hm);
        out += "," + std::to_string(bits) + ",\"" + imp_flag_text(bits) + "\"," + (hf ? pyfmt("%.9g", hm.re) : "") +
               "," + (hf ? pyfmt("%.9g", hm.im) : "");
    }
    return out + "\r\n";
}

// ---- the stepped sine's rows ------------------------------------------------------------------------------------------------

// H = 10^(gain_dB / 20) exp(j phase_deg pi / 180), the stepped sine's H1 rebuilt from its gain in dB and phase in
// degrees; rows[5] is the coherence gamma^2 (the row order in impedance_calc.h).
void imp_from_fra_rows(const std::vector<RVec>& rows, RVec* f, CVec* h, RVec* coherence) {
    *f = rows.size() > 0 ? rows[0] : RVec();
    size_t n = f->size();
    h->assign(n, cx(kNaN, kNaN));
    for (size_t i = 0; i < n; ++i) {
        double db = rows.size() > 1 && i < rows[1].size() ? rows[1][i] : kNaN;
        double deg = rows.size() > 2 && i < rows[2].size() ? rows[2][i] : kNaN;
        double gain = std::pow(10.0, db / 20);
        Cx arg = cx(0.0, 1.0) * cx(deg * (kPi / 180.0));  // 1j * np.radians(phase)
        Cx e = std::isfinite(arg.re) && std::isfinite(arg.im)
                   ? Cx{std::exp(arg.re) * std::cos(arg.im), std::exp(arg.re) * std::sin(arg.im)}
                   : cx(kNaN, kNaN);
        (*h)[i] = cx(gain) * e;
    }
    if (rows.size() > 5) {
        *coherence = rows[5];
        coherence->resize(n, kNaN);
    } else {
        coherence->assign(n, kNaN);
    }
}
