// Loudspeaker Thiele-Small parameter extraction (ts_params.h; notes/framework/framework_plan.md, Section 49).
//
// Core small-signal transducer equations: motional parallel RLC resonance Z_mot = R_es / (1 + j Q_ms (f/f_s - f_s/f)),
// added-mass / closed-box Tier-2 extraction of M_ms, C_ms, R_ms, V_as, Bl, and half-space (2*pi sr) reference
// efficiency eta_0 = 4 pi^2 f_s^3 V_as / (c_0^3 Q_es). High-frequency voice-coil eddy-current losses are modelled by
// the standard parallel R_2 || j*w*L_2 (LR-2) branch in series with R_e + j*w*L_e.
// Sources (ts_params.h gives the full references): I. Mateljan, LIMP User Manual, version 1.9.8, ARTALABS, December
// 2024 (plan reference [M4]), Chapter 5, printed pages 31-37: Table 5.1 (p. 32) for the definitions, eta_0 and the
// sensitivities; Fig. 5.1 (p. 32) for the circuits; Section 5.2.2 (pp. 34-35) for the three-point method;
// Sections 5.3.1 and 5.3.2 (pp. 36-37) for the added-mass and closed-box methods. LIMP credits the definitions to
// Thiele and Small, and the closed-box relation to R. H. Small, "Direct-Radiator Loudspeaker System Analysis",
// J. Audio Eng. Soc. 20 (June 1972) (its reference [6]; the paper of that title and author in IEEE Trans. Audio
// Electroacoust. 19(4), 269-281, 1971, is https://doi.org/10.1109/TAU.1971.1162200). Every formula is derived
// below where it is used.
#include "ts_params.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <string>

#include "lsq_trf.h"

static constexpr double kPi = 3.14159265358979323846;
static const double kNaN = std::numeric_limits<double>::quiet_NaN();

static bool pos_finite(double x) { return std::isfinite(x) && x > 0.0; }

Cx ts_model_z(double f_hz, double re_ohm, double fs_hz, double qms, double res_ohm, double le_h,
              double l2_h, double r2_ohm) {
    if (!(f_hz > 0.0) || !(fs_hz > 0.0)) return Cx{kNaN, kNaN};
    const double w = 2.0 * kPi * f_hz;
    // Voice coil resistance + pure inductance
    Cx z{re_ohm, w * le_h};
    // Optional LR-2 parallel eddy-current branch: (j*w*L2 * R2) / (R2 + j*w*L2)
    // With x2 = w L2: j x2 R2 / (R2 + j x2) = j x2 R2 (R2 - j x2) / (R2^2 + x2^2)
    //   = (R2 x2^2 + j R2^2 x2) / (R2^2 + x2^2), the real and imaginary parts added below.
    if (l2_h > 0.0 && r2_ohm > 0.0) {
        const double x2 = w * l2_h;
        const double den = r2_ohm * r2_ohm + x2 * x2;
        if (den > 0.0) {
            z.re += (r2_ohm * x2 * x2) / den;
            z.im += (r2_ohm * r2_ohm * x2) / den;
        }
    }
    // Motional parallel RLC resonance: R_es / (1 + j * Q_ms * (f/f_s - f_s/f))
    // (the circuit L_CES || R_ES || C_MES of LIMP's Fig. 5.1b, p. 32; its admittance (1/R_es)(1 + j d) with the
    // detuning d = Q_ms (f/f_s - f_s/f), see ts_model_z in ts_params.h). With d real:
    // R_es / (1 + j d) = R_es (1 - j d) / (1 + d^2), the real part R_es / (1 + d^2), the imaginary -R_es d / (1 + d^2).
    const double detune = qms * (f_hz / fs_hz - fs_hz / f_hz);
    const double denom = 1.0 + detune * detune;
    z.re += res_ohm / denom;
    z.im += (-res_ohm * detune) / denom;
    return z;
}

double ts_effective_sd_cm2(const TsConfig& cfg) {
    if (pos_finite(cfg.sd_cm2)) return cfg.sd_cm2;
    if (pos_finite(cfg.diameter_mm)) {
        // The piston area of the effective diameter: S_d = pi D^2 / 4 (D in cm, 1 mm = 0.1 cm). LIMP (manual
        // v1.9.8, pp. 31 and 37) and REW (help, "Thiele Small Parameters") take D as the cone plus a third to a half
        // of the surround's width; which part to include is the user's.
        const double d_cm = cfg.diameter_mm * 0.1;
        return 0.25 * kPi * d_cm * d_cm;
    }
    return kNaN;
}

namespace {

struct CleanData {
    RVec f;
    CVec z;
    RVec mag;
    RVec phase;  // radians
};

CleanData filter_sweep(const TsSweep& s) {
    struct Pt {
        double f;
        Cx z;
    };
    const size_t n = std::min(s.f.size(), s.z.size());
    std::vector<Pt> pts;
    pts.reserve(n);
    for (size_t i = 0; i < n; ++i) {
        if (!pos_finite(s.f[i]) || !cfinite(s.z[i])) continue;
        if (i < s.flags.size() && (s.flags[i] & IMP_FLAG_NO_SIGNAL)) continue;
        if (!(cabs(s.z[i]) > 0.0)) continue;
        pts.push_back(Pt{s.f[i], s.z[i]});
    }
    std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) { return a.f < b.f; });
    // A frequency within a relative 1e-12 of the previous one counts as a repeat and is dropped (the first kept), so
    // that the log-frequency steps below never divide by zero; a design choice, a few thousand times the double's
    // rounding.
    CleanData out;
    out.f.reserve(pts.size());
    out.z.reserve(pts.size());
    out.mag.reserve(pts.size());
    out.phase.reserve(pts.size());
    for (const Pt& p : pts) {
        if (!out.f.empty() && p.f <= out.f.back() * (1.0 + 1e-12)) continue;
        out.f.push_back(p.f);
        out.z.push_back(p.z);
        out.mag.push_back(cabs(p.z));
        out.phase.push_back(std::atan2(p.z.im, p.z.re));
    }
    return out;
}

// Log-frequency linear interpolation of complex Z at target frequency f0. Returns {NaN, NaN} if outside range.
// (The real and imaginary parts each linear in ln f between the two neighbouring points: t = (ln f0 - ln f_lo) /
// (ln f_hi - ln f_lo), Z = Z_lo + t (Z_hi - Z_lo).)
Cx interp_z_at(const CleanData& d, double f0) {
    if (d.f.size() < 2 || f0 < d.f.front() || f0 > d.f.back()) return Cx{kNaN, kNaN};
    auto it = std::lower_bound(d.f.begin(), d.f.end(), f0);
    if (it == d.f.begin()) return d.z.front();
    if (it == d.f.end()) return d.z.back();
    const size_t hi = static_cast<size_t>(it - d.f.begin());
    const size_t lo = hi - 1;
    const double l0 = std::log(d.f[lo]), l1 = std::log(d.f[hi]);
    const double t = (l1 > l0) ? (std::log(f0) - l0) / (l1 - l0) : 0.0;
    return Cx{d.z[lo].re + t * (d.z[hi].re - d.z[lo].re), d.z[lo].im + t * (d.z[hi].im - d.z[lo].im)};
}

// Estimate L_e (in mH) at a reference frequency (e.g. 1 kHz or 10 kHz), well above resonance.
// L_e = Im Z(f) / (2 pi f): the "old industry standard" that LIMP's manual (v1.9.8, p. 33) describes, the voice
// coil's inductance specified as the inductive component of the impedance at 1 kHz. Above resonance the motional
// branch adds -R_es d / (1 + d^2), which is small and negative once the detuning d is large, so the estimate is taken
// only above 2 f_s (a design choice); the lossy inductance makes the value fall with frequency, which is why 1 kHz and
// 10 kHz are both reported.
double le_at_freq_mh(const CleanData& d, double f_ref, double fs_hz) {
    if (!(f_ref > 2.0 * fs_hz)) return kNaN;
    Cx z = interp_z_at(d, f_ref);
    if (!cfinite(z) || !(z.im > 0.0)) return kNaN;
    return (z.im / (2.0 * kPi * f_ref)) * 1e3;
}

// Locate the dominant interior mechanical resonance peak.
// Avoids mistaking a monotonic high-frequency inductive rise (|Z| rising up to 20 kHz) for f_s
// by requiring an interior local maximum where phase drops across the peak (or prominent dip to its right).
int find_resonance_peak(const CleanData& d) {
    const size_t n = d.f.size();
    if (n < 3) return -1;
    int best_phase = -1;
    double best_phase_mag = -1.0;
    int best_any = -1;
    double best_any_mag = -1.0;
    for (size_t i = 1; i + 1 < n; ++i) {
        if (d.mag[i] >= d.mag[i - 1] && d.mag[i] >= d.mag[i + 1] &&
            (d.mag[i] > d.mag[i - 1] || d.mag[i] > d.mag[i + 1])) {
            // Check phase drop across the peak (inductive below f_s, capacitive above f_s).
            if (d.phase[i - 1] > d.phase[i + 1]) {
                if (d.mag[i] > best_phase_mag) {
                    best_phase_mag = d.mag[i];
                    best_phase = static_cast<int>(i);
                }
            }
            if (d.mag[i] > best_any_mag) {
                best_any_mag = d.mag[i];
                best_any = static_cast<int>(i);
            }
        }
    }
    return best_phase >= 0 ? best_phase : best_any;
}

// Quadratic refinement of (f_s, Z_max) in log-frequency around interior peak index ipk.
// The parabola y = a u^2 + b u + y1 through (u0, y0), (0, y1), (u2, y2), with u = ln f - ln f_ipk, has from the two
// equations y0 - y1 = a u0^2 + b u0 and y2 - y1 = a u2^2 + b u2 (Cramer's rule, determinant u0 u2 (u0 - u2)):
//   a = (u2 (y0 - y1) - u0 (y2 - y1)) / (u0 u2 (u0 - u2)),  b = (u0^2 (y2 - y1) - u2^2 (y0 - y1)) / (u0 u2 (u0 - u2)),
// and its vertex at u = -b / (2a), y = y1 + a u^2 + b u. It is accepted only for a maximum (a < 0) that lies between
// the outer points and not below the sampled peak; otherwise the sampled peak is kept. The 1e-18 guards the
// determinant against coincident points (a design choice; for points 1 % apart in frequency, |u| = 0.01, the
// determinant is of order 1e-6). The log axis is used because the motional resonance is symmetric in ln f (below).
void refine_peak(const CleanData& d, int ipk, double* fs_out, double* zmax_out) {
    const double x0 = std::log(d.f[static_cast<size_t>(ipk - 1)]);
    const double x1 = std::log(d.f[static_cast<size_t>(ipk)]);
    const double x2 = std::log(d.f[static_cast<size_t>(ipk + 1)]);
    const double y0 = d.mag[static_cast<size_t>(ipk - 1)];
    const double y1 = d.mag[static_cast<size_t>(ipk)];
    const double y2 = d.mag[static_cast<size_t>(ipk + 1)];
    // Fit y = a*x^2 + b*x + c through (x0, y0), (x1, y1), (x2, y2) shifted by x1.
    const double u0 = x0 - x1;
    const double u2 = x2 - x1;
    const double denom = u0 * u2 * (u0 - u2);
    if (std::fabs(denom) > 1e-18) {
        const double a = (u2 * (y0 - y1) - u0 * (y2 - y1)) / denom;
        const double b = (u0 * u0 * (y2 - y1) - u2 * u2 * (y0 - y1)) / denom;
        if (a < 0.0) {
            const double u_pk = -b / (2.0 * a);
            if (u_pk >= u0 && u_pk <= u2) {
                const double y_pk = y1 + a * u_pk * u_pk + b * u_pk;
                if (std::isfinite(y_pk) && y_pk >= y1) {
                    *fs_out = std::exp(x1 + u_pk);
                    *zmax_out = y_pk;
                    return;
                }
            }
        }
    }
    *fs_out = d.f[static_cast<size_t>(ipk)];
    *zmax_out = y1;
}

// Estimate DC resistance R_e from a sweep when the user did not enter a DMM value.
// Uses the minimum positive real part Re(Z) in the low-to-mid band (below f_s or the trough above f_s).
// Why the minimum of Re Z: in the model every term adds a non-negative real part to R_e (the motional branch
// R_es / (1 + d^2) >= 0, the eddy branch R2 x2^2 / (R2^2 + x2^2) >= 0), so Re Z >= R_e everywhere and comes closest
// where the motional branch is far detuned and the eddy branch has not yet risen. The upper limit max(10 f_s, 1 kHz)
// keeps the search out of the high band where the eddy losses lift Re Z; both numbers are design choices. LIMP's
// manual (v1.9.8, p. 34) asks for R_E from a dc ohmmeter, which is why an entered value takes precedence.
double estimate_re(const CleanData& d, int ipk) {
    const double fs = d.f[static_cast<size_t>(ipk)];
    double min_re = std::numeric_limits<double>::infinity();
    // Look across the whole sweep up to max(10 * fs, 1000 Hz), excluding the immediate peak.
    const double hi_cap = std::max(10.0 * fs, 1000.0);
    for (size_t i = 0; i < d.f.size(); ++i) {
        if (d.f[i] <= hi_cap && d.z[i].re > 0.0) min_re = std::min(min_re, d.z[i].re);
    }
    if (!std::isfinite(min_re)) {
        for (size_t i = 0; i < d.f.size(); ++i)
            if (d.z[i].re > 0.0) min_re = std::min(min_re, d.z[i].re);
    }
    return std::isfinite(min_re) ? min_re : kNaN;
}

// Find f_1 < f_s and f_2 > f_s where |Z(f)| crosses R_0 = sqrt(R_e * Z_max).
// LIMP's manual (v1.9.8, Section 5.2.2, pp. 34-35) lets the crossing level Z_1 = r_1 R_E be any value between R_E and
// Z_max; the classic choice r_1 = sqrt(r_0), Z_1 = sqrt(R_E Z_max), makes its Q_MS formula reduce to
// f_s sqrt(r_0) / (f_2 - f_1) (ts_analyze_sweep). Between two samples the crossing is interpolated linearly in
// ln |Z| against ln f, a design choice that follows the curve's near-straight flanks on log-log axes.
void find_crossings(const CleanData& d, int ipk, double r0_ohm, double* f1_out, double* f2_out) {
    *f1_out = kNaN;
    *f2_out = kNaN;
    // Walk left from ipk
    for (int i = ipk - 1; i >= 0; --i) {
        const double y_lo = d.mag[static_cast<size_t>(i)];
        const double y_hi = d.mag[static_cast<size_t>(i + 1)];
        if (y_lo <= r0_ohm && y_hi >= r0_ohm && y_hi > y_lo) {
            const double t = (std::log(r0_ohm) - std::log(y_lo)) / (std::log(y_hi) - std::log(y_lo));
            const double lf = std::log(d.f[static_cast<size_t>(i)]) +
                              t * (std::log(d.f[static_cast<size_t>(i + 1)]) - std::log(d.f[static_cast<size_t>(i)]));
            *f1_out = std::exp(lf);
            break;
        }
    }
    // Walk right from ipk, stopping before the inductive rise (first local minimum after peak)
    for (size_t i = static_cast<size_t>(ipk) + 1; i < d.f.size(); ++i) {
        const double y_prev = d.mag[i - 1];
        const double y_cur = d.mag[i];
        if (y_cur <= r0_ohm && y_prev >= r0_ohm && y_prev > y_cur) {
            const double t = (std::log(y_prev) - std::log(r0_ohm)) / (std::log(y_prev) - std::log(y_cur));
            const double lf = std::log(d.f[i - 1]) + t * (std::log(d.f[i]) - std::log(d.f[i - 1]));
            *f2_out = std::exp(lf);
            break;
        }
        if (y_cur > y_prev) break;  // passed the post-resonance trough into inductive rise
    }
}

struct FitCtx {
    const CleanData* d;
    double fs_scale;
    double fixed_re;  // > 0 when R_e is held fixed
    bool fit_lr2;
};

// Parameter packing:
//   x[0] = ln(f_s / fs_scale)
//   x[1] = ln(Q_ms)
//   x[2] = ln(R_es)
//   x[3] = L_e (mH)
//   if fit_lr2: x[4] = L_2 (mH), x[5] = ln(R_2)
//   if fixed_re <= 0: x[last] = ln(R_e)
void unpack_params(const std::vector<double>& x, const FitCtx& ctx, double* re, double* fs, double* qms,
                   double* res, double* le_h, double* l2_h, double* r2) {
    *fs = ctx.fs_scale * std::exp(x[0]);
    *qms = std::exp(x[1]);
    *res = std::exp(x[2]);
    *le_h = x[3] * 1e-3;
    size_t idx = 4;
    if (ctx.fit_lr2) {
        *l2_h = x[idx++] * 1e-3;
        *r2 = std::exp(x[idx++]);
    } else {
        *l2_h = 0.0;
        *r2 = 0.0;
    }
    *re = (ctx.fixed_re > 0.0) ? ctx.fixed_re : std::exp(x[idx]);
}

// The fit's residuals: the real and imaginary parts of (Z_model - Z_measured) / |Z_measured| at every point, so that
// the least squares minimises the sum of squared relative complex errors and the peak (tens of ohms) does not
// outweigh the flanks (a few ohms). This differs from LIMP's nonlinear fit (manual v1.9.8, Section 5.2.3, p. 35),
// which minimises the squared differences of magnitudes, sum (|Z_M| - |Z_LE| - |Z_LF|)^2; fitting the complex
// value uses the phase too. The parameters are fitted in logarithms where they must stay positive (f_s, Q_ms, R_es,
// R_2, R_e), which keeps them positive and makes the steps relative.
void model_residuals(const std::vector<double>& x, std::vector<double>* r, void* user) {
    const auto* ctx = static_cast<const FitCtx*>(user);
    const CleanData& d = *ctx->d;
    double re, fs, qms, res, le_h, l2_h, r2;
    unpack_params(x, *ctx, &re, &fs, &qms, &res, &le_h, &l2_h, &r2);
    const size_t n = d.f.size();
    r->resize(2 * n);
    for (size_t i = 0; i < n; ++i) {
        const Cx zm = ts_model_z(d.f[i], re, fs, qms, res, le_h, l2_h, r2);
        const double inv_mag = 1.0 / d.mag[i];
        (*r)[2 * i] = (zm.re - d.z[i].re) * inv_mag;
        (*r)[2 * i + 1] = (zm.im - d.z[i].im) * inv_mag;
    }
}

double compute_rms_pct(const CleanData& d, double re, double fs, double qms, double res, double le_h,
                       double l2_h, double r2) {
    double sum_sq = 0.0;
    for (size_t i = 0; i < d.f.size(); ++i) {
        const Cx zm = ts_model_z(d.f[i], re, fs, qms, res, le_h, l2_h, r2);
        const Cx diff = zm - d.z[i];
        const double rel = cabs(diff) / d.mag[i];
        sum_sq += rel * rel;
    }
    return 100.0 * std::sqrt(sum_sq / static_cast<double>(d.f.size()));
}

// Dense log-spaced evaluation grid spanning the measured sweep for smooth plot overlays.
// At least 160 points (a design choice), or as many as the sweep has.
void build_overlay_curve(const CleanData& d, double re, double fs, double qms, double res, double le_h,
                         double l2_h, double r2, RVec* fit_f, CVec* fit_z) {
    const double f_lo = d.f.front();
    const double f_hi = d.f.back();
    const size_t m = std::max<size_t>(160, d.f.size());
    fit_f->resize(m);
    fit_z->resize(m);
    const double l0 = std::log(f_lo);
    const double l1 = std::log(f_hi);
    for (size_t i = 0; i < m; ++i) {
        const double t = (m > 1) ? static_cast<double>(i) / static_cast<double>(m - 1) : 0.0;
        const double f = std::exp(l0 + t * (l1 - l0));
        (*fit_f)[i] = f;
        (*fit_z)[i] = ts_model_z(f, re, fs, qms, res, le_h, l2_h, r2);
    }
}

std::string fmt_num(double v, const char* fmt = "%.6g") {
    if (!std::isfinite(v)) return "";
    char buf[64];
    std::snprintf(buf, sizeof(buf), fmt, v);
    return buf;
}

}  // namespace

TsSweepFit ts_analyze_sweep(const TsSweep& sweep, double fixed_re_ohm, bool use_model_fit) {
    TsSweepFit out;
    out.re_ohm = kNaN;
    out.fs_hz = kNaN;
    out.zmax_ohm = kNaN;
    out.r0 = kNaN;
    out.f1_hz = kNaN;
    out.f2_hz = kNaN;
    out.qms = kNaN;
    out.qes = kNaN;
    out.qts = kNaN;
    out.res_ohm = kNaN;
    out.le_mh = kNaN;
    out.le_1k_mh = kNaN;
    out.le_10k_mh = kNaN;
    out.r2_ohm = kNaN;
    out.l2_mh = kNaN;
    out.rms_error_pct = kNaN;

    const CleanData d = filter_sweep(sweep);
    // Five points: the fewest that hold an interior peak with a neighbour on each side and the crossings beyond them;
    // a design choice.
    if (d.f.size() < 5) {
        out.error = "At least 5 valid impedance points are needed.";
        return out;
    }

    const int ipk = find_resonance_peak(d);
    if (ipk < 0) {
        out.error = "No resonance peak found inside the sweep range.";
        return out;
    }

    double fs_init = 0.0, zmax_init = 0.0;
    refine_peak(d, ipk, &fs_init, &zmax_init);

    const bool re_fixed = pos_finite(fixed_re_ohm);
    double re_init = re_fixed ? fixed_re_ohm : estimate_re(d, ipk);
    if (!pos_finite(re_init)) {
        out.error = "Could not determine DC resistance R_e from the sweep.";
        return out;
    }
    // A peak of at most 1.15 R_e is refused (a design choice): Q_es = Q_ms / (r_0 - 1) below grows as 1 / (r_0 - 1),
    // so a small error in Z_max or R_e near r_0 = 1 becomes a large error in Q_es (at r_0 = 1.15, 1 % on Z_max moves
    // r_0 - 1 by about 8 %).
    if (zmax_init <= re_init * 1.15) {
        out.error = "Impedance peak is too small relative to R_e (Z_max / R_e <= 1.15).";
        return out;
    }

    // r_0 = Z_max / R_e and the crossing level R_0 = sqrt(R_e Z_max) = R_e sqrt(r_0) (LIMP manual v1.9.8, Section
    // 5.2.2, p. 35, steps 2 and 3, with r_1 = sqrt(r_0)).
    const double r0_init = zmax_init / re_init;
    const double r0_ohm = std::sqrt(re_init * zmax_init);
    double f1 = kNaN, f2 = kNaN;
    find_crossings(d, ipk, r0_ohm, &f1, &f2);

    // A missing crossing is mirrored about f_s in log frequency: f_1 f_2 = f_s^2. Why: the motional impedance depends
    // on f only through d = Q_ms (f/f_s - f_s/f), and f -> f_s^2 / f turns d into -d, which leaves |Z_mot|
    // unchanged; so the two frequencies of equal |Z| lie symmetrically about f_s on a log axis (LIMP manual v1.9.8,
    // p. 34: |Z(f1)| = |Z(f2)| "if f1 f2 = fS^2"; and p. 35, which itself sets f2 = fS^2 / f1 when only one is
    // measured). The voice coil's inductance breaks the symmetry slightly, hence the warning.
    bool mirrored_crossing = false;
    double f1_eff = f1, f2_eff = f2;
    if (!pos_finite(f1_eff) && pos_finite(f2_eff) && f2_eff > fs_init) {
        f1_eff = (fs_init * fs_init) / f2_eff;
        mirrored_crossing = true;
        out.warnings.push_back("Sweep does not reach below f1; extend start frequency lower.");
    } else if (pos_finite(f1_eff) && !pos_finite(f2_eff) && f1_eff < fs_init) {
        f2_eff = (fs_init * fs_init) / f1_eff;
        mirrored_crossing = true;
        out.warnings.push_back("Sweep does not reach above f2; extend stop frequency higher.");
    }

    double qms_init = kNaN, qes_init = kNaN, qts_init = kNaN;
    // The three-point Q factors (LIMP manual v1.9.8, Section 5.2.2, pp. 34-35):
    //   Q_ms = f_s / (f_2 - f_1) sqrt((r_0^2 - r_1^2) / (r_1^2 - 1)), which with r_1 = sqrt(r_0) becomes
    //   f_s / (f_2 - f_1) sqrt((r_0^2 - r_0) / (r_0 - 1)) = f_s sqrt(r_0) / (f_2 - f_1);
    //   Q_es = Q_ms / (r_0 - 1) (step 5): from Z_max = R_E + R_ES (p. 34) R_ES = R_E (r_0 - 1), and Q_es / Q_ms =
    //   R_E / R_ES (Table 5.1 through Fig. 5.1b's elements: Q_ms = w_s C_MES R_ES, Q_es = w_s C_MES R_E);
    //   Q_ts = Q_ms Q_es / (Q_ms + Q_es) (step 6; Table 5.1).
    if (pos_finite(f1_eff) && pos_finite(f2_eff) && f2_eff > f1_eff) {
        qms_init = (fs_init * std::sqrt(r0_init)) / (f2_eff - f1_eff);
        qes_init = qms_init / (r0_init - 1.0);
        qts_init = (qms_init * qes_init) / (qms_init + qes_init);
    } else {
        // Fallback rough initial Q estimate for nonlinear model fit when sweep is very narrow
        // (Q_ms = 3 is a design choice, a start for the fit only; r_0 - 1 is held at 0.2 or more so that the start
        // for Q_es stays finite; also a design choice)
        qms_init = 3.0;
        qes_init = qms_init / std::max(0.2, r0_init - 1.0);
        qts_init = (qms_init * qes_init) / (qms_init + qes_init);
        if (!use_model_fit) {
            out.error = "Could not locate f1 and f2 crossings at sqrt(R_e * Z_max); widen the sweep range.";
            return out;
        }
        out.warnings.push_back("Could not bracket both f1 and f2; using complex model fit.");
    }

    const double le_1k = le_at_freq_mh(d, 1000.0, fs_init);
    const double le_10k = le_at_freq_mh(d, 10000.0, fs_init);
    // Initial voice-coil inductance guess (mH) from highest available point above 3*f_s
    // (3 f_s, and the clamp of the start to 0 .. 50 mH below, are design choices; the clamp only keeps a wild start
    // out of the fit)
    double le_init_mh = 0.0;
    if (pos_finite(le_10k)) le_init_mh = le_10k;
    else if (pos_finite(le_1k)) le_init_mh = le_1k;
    else if (d.f.back() > 3.0 * fs_init && d.z.back().im > 0.0)
        le_init_mh = (d.z.back().im / (2.0 * kPi * d.f.back())) * 1e3;
    le_init_mh = std::clamp(le_init_mh, 0.0, 50.0);

    // Check coarse frequency step near peak
    // (the two neighbours of the peak more than a factor 1.8 apart, about 0.85 octave: a design choice. For a Q_ms of
    // a few, the resonance's half-power width f_s / Q_ms is a fraction of f_s, so such a grid holds few points on it.)
    const double step_ratio =
        d.f[static_cast<size_t>(ipk + 1)] / d.f[static_cast<size_t>(ipk - 1)];
    if (step_ratio > 1.8) {
        out.warnings.push_back("Coarse frequency spacing near f_s; more points around resonance improve accuracy.");
    }

    if (use_model_fit) {
        // The start and the bounds of the fit. R_es starts at Z_max - R_e (Z_max = R_E + R_ES, LIMP manual p. 34),
        // at least 0.05 R_e. f_s may move within a factor 4 of its first estimate, and at most an octave below the
        // sweep's lowest point or 1.5 times past its highest; R_e within 0.15 to 2.5 times its estimate (at least
        // 0.05 ohm, up to R_e + 10 ohm). All these factors, and those of Q_ms (0.1 to 120, start clamped to
        // 0.15 .. 80), R_es (0.01 to 1000 R_e, start 0.05 to 500 R_e) and L_e (0 to 500 mH) below, are design
        // choices: wide bounds that keep the logarithms finite and the fit away from absurd values, not limits of
        // real drivers.
        const double res_init = std::max(0.05 * re_init, zmax_init - re_init);
        const double lo_log_fs = std::log(std::max(d.f.front() * 0.5, fs_init * 0.25) / fs_init);
        const double hi_log_fs = std::log(std::min(d.f.back() * 1.5, fs_init * 4.0) / fs_init);
        const double lo_log_re = std::log(std::max(0.05, re_init * 0.15));
        const double hi_log_re = std::log(std::max(re_init * 2.5, re_init + 10.0));

        // Stage 1: Pure L_e model (4 or 5 parameters)
        FitCtx ctx1{&d, fs_init, re_fixed ? fixed_re_ohm : 0.0, false};
        std::vector<double> x0 = {
            0.0,
            std::log(std::clamp(qms_init, 0.15, 80.0)),
            std::log(std::clamp(res_init, 0.05 * re_init, 500.0 * re_init)),
            le_init_mh,
        };
        std::vector<double> lb = {lo_log_fs, std::log(0.1), std::log(0.01 * re_init), 0.0};
        std::vector<double> ub = {hi_log_fs, std::log(120.0), std::log(1000.0 * re_init), 500.0};
        if (!re_fixed) {
            x0.push_back(std::log(re_init));
            lb.push_back(lo_log_re);
            ub.push_back(hi_log_re);
        }

        // At most 150 evaluations, and ftol = xtol = gtol = 1e-10, a hundred times tighter than SciPy's least_squares
        // defaults of 1e-8 (lsq_trf.h); both design choices.
        LsqResult sol1;
        bool ok1 = lsq_trf(model_residuals, &ctx1, x0, lb, ub, 150, &sol1, 1e-10, 1e-10, 1e-10);
        if (ok1 && sol1.status >= 0) {
            double re1, fs1, qms1, res1, le1_h, l2_1, r2_1;
            unpack_params(sol1.x, ctx1, &re1, &fs1, &qms1, &res1, &le1_h, &l2_1, &r2_1);

            // Best solution starts as Stage 1
            double best_cost = sol1.cost;
            double b_re = re1, b_fs = fs1, b_qms = qms1, b_res = res1, b_le = le1_h;
            double b_l2 = 0.0, b_r2 = 0.0;
            bool used_lr2 = false;

            // Stage 2: Optional LR-2 lossy inductance branch when sweep has high-frequency coverage
            // (coverage past 5 f_s with at least 10 points, plan Section 49; a design choice). The start splits the
            // fitted L_e1: L_2 half of it (clamped to 0.02 .. 50 mH) and L_e = L_e1 - L_2 / 2, so that (unclamped) the
            // inductance below the branch's turn, L_e + L_2 = 1.25 L_e1, and above it, where the branch becomes R_2
            // and only L_e is left, 0.75 L_e1, bracket stage 1's single value; R_2 starts where the branch
            // turns, w L_2 = R_2, at f_mid, the geometric middle of the band from max(4 f_s, 500 Hz) to the sweep's
            // top (clamped to 0.5 .. 5000 ohm). These seeds and clamps are design choices.
            if (d.f.back() >= 5.0 * fs1 && d.f.size() >= 10) {
                FitCtx ctx2{&d, fs_init, re_fixed ? fixed_re_ohm : 0.0, true};
                const double l2_seed_mh = std::clamp(0.5 * (le1_h * 1e3), 0.02, 50.0);
                const double le_seed_mh = std::max(0.0, (le1_h * 1e3) - 0.5 * l2_seed_mh);
                const double f_mid = std::sqrt(std::max(fs1 * 4.0, 500.0) * d.f.back());
                const double r2_seed = std::clamp(2.0 * kPi * f_mid * (l2_seed_mh * 1e-3), 0.5, 5000.0);
                std::vector<double> x2 = {sol1.x[0], sol1.x[1], sol1.x[2], le_seed_mh, l2_seed_mh, std::log(r2_seed)};
                std::vector<double> lb2 = {lb[0], lb[1], lb[2], 0.0, 0.0, std::log(0.05)};
                std::vector<double> ub2 = {ub[0], ub[1], ub[2], 500.0, 500.0, std::log(1e5)};
                if (!re_fixed) {
                    x2.push_back(sol1.x.back());
                    lb2.push_back(lb.back());
                    ub2.push_back(ub.back());
                }
                // The LR-2 fit replaces stage 1 only if it lowers the cost by more than 0.5 % (a design choice: two
                // more parameters always lower the cost a little, so a mere improvement does not show the branch is
                // there). Bounds: L_2 0 to 500 mH, R_2 0.05 ohm to 100 kohm, 200 evaluations; design choices.
                LsqResult sol2;
                if (lsq_trf(model_residuals, &ctx2, x2, lb2, ub2, 200, &sol2, 1e-10, 1e-10, 1e-10) &&
                    sol2.status >= 0 && sol2.cost < best_cost * 0.995) {
                    double re2, fs2, qms2, res2, le2_h, l2_2, r2_2;
                    unpack_params(sol2.x, ctx2, &re2, &fs2, &qms2, &res2, &le2_h, &l2_2, &r2_2);
                    // Accept LR-2 only if the eddy-current branch contributes non-trivially (L2 > 1 uH)
                    // (L_2 > 1 uH is the plan's rule, Section 49; R_2 > 0.05 ohm, the lower bound, keeps a branch
                    // pinned at its bound out; both design choices)
                    if (l2_2 > 1e-6 && r2_2 > 0.05) {
                        best_cost = sol2.cost;
                        b_re = re2;
                        b_fs = fs2;
                        b_qms = qms2;
                        b_res = res2;
                        b_le = le2_h;
                        b_l2 = l2_2;
                        b_r2 = r2_2;
                        used_lr2 = true;
                    }
                }
            }

            if (pos_finite(b_re) && pos_finite(b_fs) && pos_finite(b_qms) && pos_finite(b_res)) {
                out.ok = true;
                out.fit_used = "model";
                out.re_source = re_fixed ? "entered" : "fitted";
                out.used_lr2 = used_lr2;
                out.re_ohm = b_re;
                out.fs_hz = b_fs;
                out.res_ohm = b_res;
                out.zmax_ohm = cabs(ts_model_z(b_fs, b_re, b_fs, b_qms, b_res, b_le, b_l2, b_r2));
                // r_0 = (R_e + R_es) / R_e (Z_max = R_E + R_ES at f_s, LIMP manual p. 34) and Q_es = Q_ms R_e / R_es
                // (Q_ms = w_s C_MES R_ES, Q_es = w_s C_MES R_E, from Table 5.1 through Fig. 5.1b's elements)
                out.r0 = (b_re + b_res) / b_re;
                out.f1_hz = f1;
                out.f2_hz = f2;
                out.qms = b_qms;
                out.qes = b_qms * b_re / b_res;
                out.qts = (out.qms * out.qes) / (out.qms + out.qes);
                out.le_mh = b_le * 1e3;
                out.le_1k_mh = le_1k;
                out.le_10k_mh = le_10k;
                if (used_lr2) {
                    out.l2_mh = b_l2 * 1e3;
                    out.r2_ohm = b_r2;
                }
                out.rms_error_pct = compute_rms_pct(d, b_re, b_fs, b_qms, b_res, b_le, b_l2, b_r2);
                build_overlay_curve(d, b_re, b_fs, b_qms, b_res, b_le, b_l2, b_r2, &out.fit_f, &out.fit_z);
                // A residual above 5 % rms of |Z| is reported (a design choice).
                if (out.rms_error_pct > 5.0) {
                    out.warnings.push_back("High model fit residual (" + fmt_num(out.rms_error_pct, "%.2f") +
                                           "%); check sweep range, calibration, or cabinet resonances.");
                }
                return out;
            }
        }
        out.warnings.push_back("Complex model fit did not converge; fell back to 3-point extraction.");
    }

    // Classic 3-point algebraic extraction (either selected directly or fallback)
    if (!pos_finite(qms_init) || !pos_finite(qes_init) || !pos_finite(qts_init)) {
        out.error = "Could not extract Q parameters from the sweep.";
        return out;
    }
    if (mirrored_crossing) {
        // warning already added above
    }
    // R_es = Z_max - R_e = R_e (r_0 - 1) (LIMP manual p. 34, Z_max = R_E + R_ES); L_e for the overlay from 1 kHz,
    // the convention of p. 33.
    const double res_3pt = re_init * (r0_init - 1.0);
    const double le_3pt_h = (pos_finite(le_1k) ? le_1k : le_init_mh) * 1e-3;

    out.ok = true;
    out.fit_used = "three_point";
    out.re_source = re_fixed ? "entered" : "estimated";
    out.used_lr2 = false;
    out.re_ohm = re_init;
    out.fs_hz = fs_init;
    out.zmax_ohm = zmax_init;
    out.r0 = r0_init;
    out.f1_hz = f1;
    out.f2_hz = f2;
    out.qms = qms_init;
    out.qes = qes_init;
    out.qts = qts_init;
    out.res_ohm = res_3pt;
    out.le_mh = pos_finite(le_1k) ? le_1k : (le_init_mh > 0.0 ? le_init_mh : kNaN);
    out.le_1k_mh = le_1k;
    out.le_10k_mh = le_10k;
    out.rms_error_pct = compute_rms_pct(d, re_init, fs_init, qms_init, res_3pt, le_3pt_h, 0.0, 0.0);
    build_overlay_curve(d, re_init, fs_init, qms_init, res_3pt, le_3pt_h, 0.0, 0.0, &out.fit_f, &out.fit_z);
    return out;
}

TsResult ts_compute(const TsConfig& cfg, const TsSweep* free_sweep, const TsSweep* loaded_sweep) {
    TsResult res;
    res.sd_cm2 = ts_effective_sd_cm2(cfg);
    res.ebp_hz = kNaN;
    res.compliance_shift_pct = kNaN;
    res.mms_g = kNaN;
    res.cms_mm_per_n = kNaN;
    res.rms_kg_per_s = kNaN;
    res.vas_l = kNaN;
    res.bl_tm = kNaN;
    res.eta0_pct = kNaN;
    res.spl_1w_db = kNaN;
    res.spl_283v_db = kNaN;

    const std::string method = (cfg.method == "mass" || cfg.method == "box") ? cfg.method : "free";
    res.method_used = method;

    if (free_sweep == nullptr || free_sweep->f.empty()) {
        res.error = "Capture a free-air impedance sweep first.";
        return res;
    }

    const bool use_model = (cfg.fit_mode != "three_point");
    res.free_fit = ts_analyze_sweep(*free_sweep, cfg.re_ohm, use_model);
    if (!res.free_fit.ok) {
        res.error = "Free-air sweep: " + res.free_fit.error;
        return res;
    }

    res.ok = true;
    res.tier = 1;
    // EBP = f_s / Q_es, as plan Section 49 defines it.
    res.ebp_hz = res.free_fit.fs_hz / res.free_fit.qes;
    for (const std::string& w : res.free_fit.warnings) res.warnings.push_back("Free-air: " + w);
    if (res.free_fit.re_source != "entered") {
        res.warnings.push_back("R_e was " + res.free_fit.re_source +
                               " from the sweep; enter a DC multimeter R_e for best accuracy.");
    }

    const double rho0 = pos_finite(cfg.air_density) ? cfg.air_density : kTsAirDensity;
    const double c0 = pos_finite(cfg.sound_speed) ? cfg.sound_speed : kTsSoundSpeed;
    const double sd_m2 = pos_finite(res.sd_cm2) ? res.sd_cm2 * 1e-4 : kNaN;

    if (method == "free") return res;

    // Two-sweep Tier 2 methods ("mass" or "box")
    if (loaded_sweep == nullptr || loaded_sweep->f.empty()) {
        res.warnings.push_back(method == "mass"
                                   ? "Capture a loaded (added-mass) sweep to compute M_ms, C_ms, V_as, Bl, and sensitivity."
                                   : "Capture a closed-box sweep to compute V_as, M_ms, C_ms, Bl, and sensitivity.");
        return res;
    }

    // Lock the loaded sweep's R_e to the free-air R_e so both sweeps share the exact same voice-coil resistance.
    res.has_loaded = true;
    res.loaded_fit = ts_analyze_sweep(*loaded_sweep, res.free_fit.re_ohm, use_model);
    if (!res.loaded_fit.ok) {
        res.warnings.push_back("Loaded sweep could not be analyzed: " + res.loaded_fit.error);
        return res;
    }
    for (const std::string& w : res.loaded_fit.warnings) res.warnings.push_back("Loaded: " + w);

    const double fs = res.free_fit.fs_hz;
    const double qms = res.free_fit.qms;
    const double qes = res.free_fit.qes;
    const double re = res.free_fit.re_ohm;
    const double fsp = res.loaded_fit.fs_hz;
    const double qesp = res.loaded_fit.qes;
    const double ws = 2.0 * kPi * fs;

    auto compute_spl_from_eta = [&](double eta0) {
        if (!pos_finite(eta0)) return;
        res.eta0_pct = 100.0 * eta0;
        // Half-space (2*pi sr) reference SPL at 1 m for 1 W electrical input
        // LIMP manual v1.9.8, Table 5.1, p. 32: L_p(1 W / 1 m) = 10 log(rho_0 c eta_0 / (2 pi)) - 20 log(p_ref),
        // which it writes as 112.1 + 10 log(eta_0). Derivation: 1 W in gives the acoustic power P_A = eta_0 x 1 W,
        // spread over a half sphere of radius r = 1 m, area 2 pi r^2, as the intensity I = p^2 / (rho_0 c); so
        // p^2 = rho_0 c eta_0 / (2 pi) Pa^2 and L_p = 10 log10(p^2 / p_ref^2). With this file's air the constant is
        // 10 log10(1.204 x 343.2 / (2 pi (20e-6)^2)) = 112.16 dB.
        const double p_sq = (rho0 * c0 * eta0) / (2.0 * kPi);
        res.spl_1w_db = 10.0 * std::log10(p_sq / (kTsRefPressure * kTsRefPressure));
        // 2.83 V rms across R_e delivers 2.83^2 / R_e = 8.0089 / R_e W, so the sensitivity at 2.83 V is the 1 W one
        // plus 10 log10(8.0089 / R_e), LIMP's + 20 log(2.83 / sqrt(R_E)) (Table 5.1; kTsSensitivityVolts in
        // ts_params.h). The code used to take 8, that is sqrt(8) = 2.828 V, which read 10 log10(8.0089 / 8) =
        // 0.0048 dB below LIMP's figure.
        res.spl_283v_db = res.spl_1w_db + 10.0 * std::log10(kTsSensitivityVolts * kTsSensitivityVolts / re);
    };

    if (method == "mass") {
        if (!pos_finite(cfg.added_mass_g)) {
            res.warnings.push_back("Enter the added mass (g) to compute M_ms, C_ms, V_as, and Bl.");
            return res;
        }
        // The added mass must lower the resonance: a shift of less than 1 % is refused, one of less than 8 % warned
        // of; both design choices. Since (f_s / f_s')^2 - 1 = M_add / M_ms, an 8 % drop means M_add of 18 % of M_ms
        // and the 20 to 50 % drop the warning suggests means M_add of 56 % to 300 % of M_ms; REW's help ("Thiele
        // Small Parameters") recommends an added mass of about half the expected M_ms, a drop of 18 %.
        if (fsp >= fs * 0.99) {
            res.warnings.push_back("Added-mass resonance f_s' (" + fmt_num(fsp, "%.2f") +
                                   " Hz) must be below free-air f_s (" + fmt_num(fs, "%.2f") + " Hz).");
            return res;
        }
        if (fsp > fs * 0.92) {
            res.warnings.push_back("Small frequency shift (< 8%); heavier added mass (20-50% drop) gives lower noise.");
        }

        // The added-mass method in its "constant compliance" form (LIMP manual v1.9.8, Section 5.3.1, p. 36, which
        // names it as AES2-2012's): with the suspension's compliance the same in both sweeps,
        // w_s^2 = 1 / (M_ms C_ms) and w_s'^2 = 1 / ((M_ms + M_add) C_ms), so (f_s / f_s')^2 = (M_ms + M_add) / M_ms and
        //   M_ms = M_add / ((f_s / f_s')^2 - 1).
        // LIMP's default is the "constant force factor Bl" form, M_ms = M_add / (f_s Q_es' / (f_s' Q_es) - 1), which
        // it finds better in most cases (p. 37), since the compliance changes with the cone's excursion and creeps at
        // low frequencies; the two agree exactly when f_s' Q_es' / (f_s Q_es) = 1, which is what the compliance-shift
        // diagnostic below reports. Then, from Table 5.1 (p. 32; the same three lines on p. 36):
        //   C_ms = 1 / (w_s^2 M_ms), from w_s = 1 / sqrt(M_ms C_ms);
        //   R_ms = w_s M_ms / Q_ms, from Q_ms = w_s M_ms / R_ms;
        //   Bl = sqrt(w_s M_ms R_e / Q_es), from Q_es = w_s M_ms R_e / Bl^2.
        const double m_add_kg = cfg.added_mass_g * 1e-3;
        const double ratio = fs / fsp;
        const double mms_kg = m_add_kg / (ratio * ratio - 1.0);
        const double cms = 1.0 / (ws * ws * mms_kg);
        const double rms = (ws * mms_kg) / qms;
        const double bl = std::sqrt((ws * mms_kg * re) / qes);

        res.mms_g = mms_kg * 1e3;
        res.cms_mm_per_n = cms * 1e3;
        res.rms_kg_per_s = rms;
        res.bl_tm = bl;
        res.tier = 2;

        // Compliance-shift diagnostic: under linear suspension, (f_s' * Q_es') / (f_s * Q_es) == 1
        // Derivation (Table 5.1's Q_es = w M R_e / Bl^2, with Bl and R_e the same in both sweeps):
        // f Q_es = 2 pi f^2 M R_e / Bl^2 = R_e / (2 pi Bl^2 C) since (2 pi f)^2 M C = 1, for either mass; so
        // f_s' Q_es' / (f_s Q_es) = C_ms / C_ms', and its departure from 1 is the change of compliance between the
        // sweeps (a stiffer or softer suspension, or a changed mounting). The 15 % limit of the warning is the plan's
        // design choice (Section 49).
        const double c_ratio = (fsp * qesp) / (fs * qes);
        res.compliance_shift_pct = 100.0 * (c_ratio - 1.0);
        if (std::fabs(res.compliance_shift_pct) > 15.0) {
            res.warnings.push_back("Suspension compliance shifted by " + fmt_num(res.compliance_shift_pct, "%+.1f") +
                                   "% between sweeps; keep drive level modest and mounting consistent.");
        }

        if (pos_finite(sd_m2)) {
            // V_as = rho_0 c^2 S_d^2 C_ms (Table 5.1): the volume of air whose acoustic compliance V / (rho_0 c^2),
            // seen through the piston area (C = C_A / S_d^2 in mechanical terms), equals C_ms.
            // eta_0 = 4 pi^2 f_s^3 V_as / (c^3 Q_es) (Table 5.1, the second form of its "power available
            // efficiency"; the first is rho_0 S^2 Bl^2 / (2 pi c R_E M_MS^2)).
            const double vas_m3 = rho0 * c0 * c0 * sd_m2 * sd_m2 * cms;
            res.vas_l = vas_m3 * 1e3;
            const double eta0 = (4.0 * kPi * kPi * fs * fs * fs * vas_m3) / (c0 * c0 * c0 * qes);
            compute_spl_from_eta(eta0);
        } else {
            res.warnings.push_back("Enter cone diameter D_d or piston area S_d to compute V_as and sensitivity.");
        }
    } else if (method == "box") {
        if (!pos_finite(cfg.box_volume_l)) {
            res.warnings.push_back("Enter the test box volume V_b (L) to compute V_as, M_ms, C_ms, and Bl.");
            return res;
        }
        // The box must raise the resonance: a rise of less than 1 % is refused, one of less than 10 % warned of; both
        // design choices. With the mass unchanged, (f_c / f_s)^2 = 1 + V_as / V_b, so a 10 % rise means
        // V_as / V_b = 0.21 and the suggested 1.3 to 2 times f_s means V_as / V_b from 0.69 to 3; REW's help ("Thiele
        // Small Parameters") suggests a box of a little less than the expected V_as, V_as / V_b a little above 1.
        if (fsp <= fs * 1.01) {
            res.warnings.push_back("Closed-box resonance f_c (" + fmt_num(fsp, "%.2f") +
                                   " Hz) must be above free-air f_s (" + fmt_num(fs, "%.2f") + " Hz).");
            return res;
        }
        if (fsp < fs * 1.10) {
            res.warnings.push_back("Small frequency shift (< 10%); a smaller test box (f_c ~ 1.3-2 x f_s) gives lower noise.");
        }

        // The closed-box method (LIMP manual v1.9.8, Section 5.3.2, p. 37, after Small, its reference [6]):
        //   V_as = V_b (f_c Q_ec / (f_s Q_es) - 1).
        // Derivation: the box's air is a second spring acting on the cone with the suspension, of compliance
        // C_mb = V_b / (rho_0 c^2 S_d^2); the stiffnesses add, so 1 / C_mc = 1 / C_ms + 1 / C_mb =
        // 1 / C_ms + rho_0 c^2 S_d^2 / V_b = (1 + V_as / V_b) / C_ms (V_as = rho_0 c^2 S_d^2 C_ms); and by the
        // relation of the compliance-shift diagnostic above, f Q_e = R_e / (2 pi Bl^2 C) for either sweep, so
        // f_c Q_ec / (f_s Q_es) = C_ms / C_mc = 1 + V_as / V_b, whatever the box does to the moving mass (its air
        // load). The fallback (f_c / f_s)^2 - 1 assumes the mass unchanged instead, from w^2 = 1 / (M C); it is used
        // when the first form gives no positive alpha (at most 0.01, a design choice), as when Q_ec is poorly found.
        const double vb_m3 = cfg.box_volume_l * 1e-3;
        double alpha = (fsp * qesp) / (fs * qes) - 1.0;
        if (!(alpha > 0.01)) {
            alpha = (fsp / fs) * (fsp / fs) - 1.0;
            res.warnings.push_back("Q_ec product did not exceed Q_es * f_s; fell back to (f_c / f_s)^2 - 1.");
        }
        const double vas_m3 = vb_m3 * alpha;
        res.vas_l = vas_m3 * 1e3;
        const double eta0 = (4.0 * kPi * kPi * fs * fs * fs * vas_m3) / (c0 * c0 * c0 * qes);
        compute_spl_from_eta(eta0);
        res.tier = 2;

        if (pos_finite(sd_m2)) {
            // LIMP manual v1.9.8, Section 5.3.2, p. 37: C_ms = V_as / (rho_0 c^2 S^2), M_ms = 1 / (C_ms w_s^2), and Bl,
            // R_ms as in the added-mass method.
            const double cms = vas_m3 / (rho0 * c0 * c0 * sd_m2 * sd_m2);
            const double mms_kg = 1.0 / (ws * ws * cms);
            const double rms = (ws * mms_kg) / qms;
            const double bl = std::sqrt((ws * mms_kg * re) / qes);
            res.cms_mm_per_n = cms * 1e3;
            res.mms_g = mms_kg * 1e3;
            res.rms_kg_per_s = rms;
            res.bl_tm = bl;
        } else {
            res.warnings.push_back("Enter cone diameter D_d or piston area S_d to compute M_ms, C_ms, R_ms, and Bl.");
        }
    }

    return res;
}

std::string ts_csv_text(const TsConfig& cfg, const TsResult& res, const std::string& header_note) {
    std::string ss;  // the CSV's text, built as a string (file_io.h: no C++ streams)
    const char* nl = "\r\n";
    ss += std::string("# Thiele-Small loudspeaker parameters") + nl;
    if (!header_note.empty()) ss += "# " + header_note + nl;
    ss += "# method: " + res.method_used +
          "; fit: " + (res.free_fit.fit_used.empty() ? cfg.fit_mode : res.free_fit.fit_used) +
          "; R_e source: " + res.free_fit.re_source +
          "; rho_0: " + fmt_num(pos_finite(cfg.air_density) ? cfg.air_density : kTsAirDensity) + " kg/m^3" +
          "; c_0: " + fmt_num(pos_finite(cfg.sound_speed) ? cfg.sound_speed : kTsSoundSpeed) + " m/s" + nl;
    for (const std::string& w : res.warnings) ss += "# warning: " + w + nl;
    ss += std::string("parameter,value,unit,notes") + nl;

    auto row = [&](const char* name, double val, const char* unit, const std::string& note = "") {
        if (!std::isfinite(val)) return;
        ss += std::string(name) + "," + fmt_num(val, "%.6g") + "," + unit + "," + note + nl;
    };

    const TsSweepFit& f = res.free_fit;
    row("Re", f.re_ohm, "ohm", f.re_source);
    row("fs", f.fs_hz, "Hz", "free-air resonance");
    row("Zmax", f.zmax_ohm, "ohm", "peak impedance at fs");
    row("Qms", f.qms, "", "mechanical Q");
    row("Qes", f.qes, "", "electrical Q");
    row("Qts", f.qts, "", "total Q");
    row("EBP", res.ebp_hz, "Hz", "fs / Qes");
    row("Le", f.le_mh, "mH", f.fit_used == "model" ? "fitted voice-coil inductance" : "voice-coil inductance");
    row("Le_1kHz", f.le_1k_mh, "mH", "Im(Z) / (2*pi*f) at 1 kHz");
    row("Le_10kHz", f.le_10k_mh, "mH", "Im(Z) / (2*pi*f) at 10 kHz");
    if (f.used_lr2) {
        row("L2", f.l2_mh, "mH", "LR-2 eddy-current inductance");
        row("R2", f.r2_ohm, "ohm", "LR-2 eddy-current resistance");
    }
    row("f1", f.f1_hz, "Hz", "lower sqrt(Re*Zmax) crossing");
    row("f2", f.f2_hz, "Hz", "upper sqrt(Re*Zmax) crossing");
    row("fit_rms_error", f.rms_error_pct, "%", "complex relative RMS residual");

    if (res.has_loaded && res.loaded_fit.ok) {
        const TsSweepFit& l = res.loaded_fit;
        row("fs_loaded", l.fs_hz, "Hz", res.method_used == "box" ? "closed-box resonance fc" : "added-mass resonance");
        row("Zmax_loaded", l.zmax_ohm, "ohm", "");
        row("Qms_loaded", l.qms, "", "");
        row("Qes_loaded", l.qes, "", "");
        row("Qts_loaded", l.qts, "", "");
        row("compliance_shift", res.compliance_shift_pct, "%", "100*(fs'*Qes'/(fs*Qes) - 1)");
    }

    row("Sd", res.sd_cm2, "cm^2", "effective piston area");
    if (res.method_used == "mass" && pos_finite(cfg.added_mass_g)) row("M_add", cfg.added_mass_g, "g", "added test mass");
    if (res.method_used == "box" && pos_finite(cfg.box_volume_l)) row("Vb", cfg.box_volume_l, "L", "test enclosure volume");
    row("Mms", res.mms_g, "g", "moving mass");
    row("Cms", res.cms_mm_per_n, "mm/N", "suspension compliance");
    row("Rms", res.rms_kg_per_s, "kg/s", "mechanical resistance");
    row("Vas", res.vas_l, "L", "equivalent compliance volume");
    row("Bl", res.bl_tm, "T*m", "motor force factor");
    row("eta0", res.eta0_pct, "%", "reference efficiency");
    row("SPL_1W_1m", res.spl_1w_db, "dB", "half-space sensitivity at 1 W / 1 m");
    row("SPL_2.83V_1m", res.spl_283v_db, "dB", "half-space sensitivity at 2.83 Vrms / 1 m");
    return ss;
}
