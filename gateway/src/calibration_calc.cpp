// Calibration calculations (calibration_calc.h): a port of frontend/scm_client/calibration.py.
#include "calibration_calc.h"
#include "json.h"
#include "lsq_trf.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <map>

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
const double kNaN = std::numeric_limits<double>::quiet_NaN();

std::string trim(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
    return s.substr(a, b - a);
}

std::string lower_ascii(const std::string& s) {
    std::string out = s;
    for (char& c : out) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return out;
}

bool parse_double_strict(const std::string& s, double* out) {
    const std::string t = trim(s);
    if (t.empty()) return false;
    char* end = nullptr;
    const double v = std::strtod(t.c_str(), &end);
    if (end == t.c_str() || *end != '\0' || !std::isfinite(v)) return false;
    *out = v;
    return true;
}

bool parse_int_strict(const std::string& s, int* out) {
    const std::string t = trim(s);
    if (t.empty()) return false;
    char* end = nullptr;
    const long long v = std::strtoll(t.c_str(), &end, 10);
    if (end == t.c_str() || *end != '\0') return false;
    *out = static_cast<int>(v);
    return true;
}

std::vector<std::string> split_lines(const std::string& text) {
    std::vector<std::string> lines;
    size_t i = 0;
    const size_t n = text.size();
    while (i < n) {
        size_t j = i;
        while (j < n && text[j] != '\n' && text[j] != '\r') ++j;
        lines.push_back(text.substr(i, j - i));
        if (j < n && text[j] == '\r') ++j;
        if (j < n && text[j] == '\n') ++j;
        i = j;
    }
    return lines;
}

// Matches Python's _NUM: r"^\s*[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?"
// (REW's rule for calibration files: "Only lines which begin with a number are loaded, others are ignored", and
// "Spaces before values are ignored"; REW help, calfiles.html, local copy notes/sources/rew/betahelp/calfiles.txt.)
bool starts_with_number(const std::string& line) {
    size_t i = 0;
    const size_t n = line.size();
    while (i < n && std::isspace(static_cast<unsigned char>(line[i]))) ++i;
    if (i < n && (line[i] == '+' || line[i] == '-')) ++i;
    if (i >= n) return false;
    if (std::isdigit(static_cast<unsigned char>(line[i]))) return true;
    if (line[i] == '.' && i + 1 < n && std::isdigit(static_cast<unsigned char>(line[i + 1]))) return true;
    return false;
}

// Scans case-insensitive "<keyword><ws>*[:=]?<ws>*([-+]?digits([.,]digits)?)<ws>*dB"
// (the two sensitivity lines REW's help describes, "Sens Factor =1.2345dB, SERNO: XXXXXXX" and
// "Sensitivity -12.34 dBFS", calfiles.html; a decimal comma is accepted as well)
bool scan_labeled_db(const std::string& line, const char* word1, const char* word2, double* out) {
    const std::string low = lower_ascii(line);
    const size_t n = low.size();
    const size_t len1 = std::strlen(word1);
    const size_t len2 = word2 ? std::strlen(word2) : 0;

    for (size_t pos = 0; pos + len1 <= n; ++pos) {
        if (low.compare(pos, len1, word1) != 0) continue;
        size_t i = pos + len1;
        if (word2) {
            while (i < n && std::isspace(static_cast<unsigned char>(low[i]))) ++i;
            if (i + len2 > n || low.compare(i, len2, word2) != 0) continue;
            i += len2;
        }
        while (i < n && std::isspace(static_cast<unsigned char>(low[i]))) ++i;
        if (i < n && (low[i] == ':' || low[i] == '=')) {
            ++i;
            while (i < n && std::isspace(static_cast<unsigned char>(low[i]))) ++i;
        }
        const size_t num_start = i;
        if (i < n && (low[i] == '+' || low[i] == '-')) ++i;
        size_t digits = 0;
        while (i < n && std::isdigit(static_cast<unsigned char>(low[i]))) {
            ++i;
            ++digits;
        }
        if (digits == 0) continue;
        if (i < n && (low[i] == '.' || low[i] == ',')) {
            const size_t sep = i++;
            size_t frac = 0;
            while (i < n && std::isdigit(static_cast<unsigned char>(low[i]))) {
                ++i;
                ++frac;
            }
            if (frac == 0) i = sep;
        }
        const size_t num_end = i;
        while (i < n && std::isspace(static_cast<unsigned char>(low[i]))) ++i;
        if (i + 2 <= n && low[i] == 'd' && low[i + 1] == 'b') {
            std::string num_s = line.substr(num_start, num_end - num_start);
            for (char& ch : num_s)
                if (ch == ',') ch = '.';
            return parse_double_strict(num_s, out);
        }
    }
    return false;
}

// The numbers of a curve's line: with a semicolon on the line, fields split at semicolons and a decimal comma read as
// a point (the plan's addition for spreadsheet exports, Table 54); otherwise split at commas, tabs and spaces, REW's
// separators. Reading stops at the first field that is not a number, so a trailing comment is ignored.
std::vector<double> parse_curve_fields(const std::string& line) {
    std::vector<std::string> parts;
    if (line.find(';') != std::string::npos) {
        size_t a = 0;
        while (a <= line.size()) {
            size_t b = line.find(';', a);
            if (b == std::string::npos) b = line.size();
            std::string p = trim(line.substr(a, b - a));
            for (char& ch : p)
                if (ch == ',') ch = '.';
            parts.push_back(std::move(p));
            if (b == line.size()) break;
            a = b + 1;
        }
    } else {
        const std::string s = trim(line);
        size_t i = 0;
        while (i < s.size()) {
            while (i < s.size() && (s[i] == ',' || s[i] == '\t' || s[i] == ' ')) ++i;
            const size_t a = i;
            while (i < s.size() && s[i] != ',' && s[i] != '\t' && s[i] != ' ') ++i;
            if (i > a) parts.push_back(s.substr(a, i - a));
        }
    }
    std::vector<double> out;
    for (const std::string& p : parts) {
        if (p.empty()) continue;
        double v = 0.0;
        if (!parse_double_strict(p, &v)) break;
        out.push_back(v);
    }
    return out;
}

// RFC-4180 CSV parser returning rows of strings.
// (RFC 4180, Section 2, https://www.rfc-editor.org/rfc/rfc4180: records separated by line breaks, rule 1, here CRLF,
// CR or LF; a field may be enclosed in double quotes, rule 5, and then may hold commas and line breaks, rule 6; a
// double quote inside such a field is written twice, rule 7. Blank lines give no row.)
std::vector<std::vector<std::string>> parse_csv(const std::string& text) {
    std::vector<std::vector<std::string>> rows;
    std::vector<std::string> row;
    std::string field;
    bool in_quotes = false;
    bool field_started = false;
    const size_t n = text.size();

    for (size_t i = 0; i < n; ++i) {
        const char c = text[i];
        if (in_quotes) {
            if (c == '"') {
                if (i + 1 < n && text[i + 1] == '"') {
                    field.push_back('"');
                    ++i;
                } else {
                    in_quotes = false;
                }
            } else {
                field.push_back(c);
            }
        } else {
            if (c == '"' && !field_started) {
                in_quotes = true;
                field_started = true;
            } else if (c == ',') {
                row.push_back(field);
                field.clear();
                field_started = false;
            } else if (c == '\r' || c == '\n') {
                if (c == '\r' && i + 1 < n && text[i + 1] == '\n') ++i;
                if (!row.empty() || !field.empty() || field_started) {
                    row.push_back(field);
                    rows.push_back(std::move(row));
                    row.clear();
                    field.clear();
                    field_started = false;
                }
            } else {
                field.push_back(c);
                field_started = true;
            }
        }
    }
    if (!row.empty() || !field.empty() || field_started) {
        row.push_back(field);
        rows.push_back(std::move(row));
    }
    return rows;
}

}  // namespace

std::string csv_escape(const std::string& s) {
    bool need = false;
    for (char c : s) {
        if (c == ',' || c == '"' || c == '\n' || c == '\r') {
            need = true;
            break;
        }
    }
    if (!need) return s;
    std::string out = "\"";
    for (char c : s) {
        if (c == '"') out += "\"\"";
        else out.push_back(c);
    }
    out.push_back('"');
    return out;
}

namespace {

std::string fmt_num_csv(double v) {
    if (!std::isfinite(v)) return "";
    return py_repr(v);  // Python's csv module writes str(float)
}

// ---- the residuals of design_equaliser's least-squares fits ---------------------------------------------------------

struct EqProblem {
    double fs = 48000.0;
    std::vector<int> kinds;
    std::vector<double> fixed;  // optional prefix parameters kept constant
    std::vector<std::complex<double>> e1, e2;
    std::vector<double> target, weight;
    bool has_boost_limit = false;
    double boost_limit_db = 0.0;
};

// The realised gain in dB of the sections given by full_p (rows of log10 f0, gain dB, log10 Q) on the grid, relative
// to its gain at f_cal: each section's H(e^{jw}) = (b0 + b1 z^-1 + b2 z^-2) / (1 + a1 z^-1 + a2 z^-2) with
// e1 = z^-1 = e^{-jw} and e2 = z^-2 precomputed, multiplied over the sections; the last grid entry is f_cal, whose
// gain is subtracted so that the fit works on the response normalised as Eq. (80) normalises the target. |H| is
// floored at 1e-12 (-240 dB) only to keep the logarithm finite; a design choice far below any real response.
void eq_eval_realised(const EqProblem& prob, const std::vector<double>& full_p, std::vector<double>* realised) {
    const size_t nsec = prob.kinds.size();
    const size_t nfa = prob.e1.size();  // grid_points + 1 (last is f_cal)
    std::vector<std::complex<double>> h(nfa, {1.0, 0.0});
    for (size_t s = 0; s < nsec; ++s) {
        const double f0 = std::pow(10.0, full_p[3 * s]);
        const double g = full_p[3 * s + 1];
        const double q = std::pow(10.0, full_p[3 * s + 2]);
        const Biquad bq = cal_biquad(prob.kinds[s], f0, g, q, prob.fs);
        const double b0 = bq.c[0], b1 = bq.c[1], b2 = bq.c[2], a1 = bq.c[4], a2 = bq.c[5];
        for (size_t i = 0; i < nfa; ++i) {
            const std::complex<double> num = b0 + b1 * prob.e1[i] + b2 * prob.e2[i];
            const std::complex<double> den = 1.0 + a1 * prob.e1[i] + a2 * prob.e2[i];
            h[i] *= num / den;
        }
    }
    const double m_cal = 20.0 * std::log10(std::max(std::abs(h[nfa - 1]), 1e-12));
    realised->resize(nfa - 1);
    for (size_t i = 0; i + 1 < nfa; ++i) {
        (*realised)[i] = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-12)) - m_cal;
    }
}

// The residuals: weight x (realised - target) in dB at every grid point, and, with a boost limit, a one-sided penalty
// 10 x max(realised - limit, 0) at every point, which is zero while the response stays under the limit and grows
// steeply past it, so that the least squares keeps the limit in the realised response
// (frontend/scm_client/calibration.py, design_equaliser's docstring: "a boost limit, when set, holds in the realised
// response through a one-sided penalty"). The factor 10 is a design choice. With fixed parameters (a new section
// fitted alone), the earlier sections' parameters come first.
void eq_eval_residual(const EqProblem& prob, const std::vector<double>& p, std::vector<double>* res) {
    std::vector<double> full;
    if (prob.fixed.empty()) {
        full = p;
    } else {
        full.reserve(prob.fixed.size() + p.size());
        full.insert(full.end(), prob.fixed.begin(), prob.fixed.end());
        full.insert(full.end(), p.begin(), p.end());
    }
    std::vector<double> rdb;
    eq_eval_realised(prob, full, &rdb);
    const size_t ng = rdb.size();
    res->resize(prob.has_boost_limit ? 2 * ng : ng);
    for (size_t i = 0; i < ng; ++i) (*res)[i] = prob.weight[i] * (rdb[i] - prob.target[i]);
    if (prob.has_boost_limit) {
        for (size_t i = 0; i < ng; ++i) (*res)[ng + i] = 10.0 * std::max(rdb[i] - prob.boost_limit_db, 0.0);
    }
}

// The residual callback for lsq_trf: user points at the EqProblem.
void eq_residual_cb(const std::vector<double>& x, std::vector<double>* r, void* user) {
    eq_eval_residual(*static_cast<const EqProblem*>(user), x, r);
}

// One least-squares fit of design_equaliser: scipy.optimize.least_squares(residual, x0, bounds=(lo, hi),
// max_nfev=max_nfev) with its defaults (method "trf", 2-point Jacobian), ported in lsq_trf.cpp. Returns the
// solution, or x0 if the fit could not start (Python would raise there).
std::vector<double> eq_fit(const EqProblem& prob, const std::vector<double>& x0, const std::vector<double>& lo,
                           const std::vector<double>& hi, int max_nfev) {
    LsqResult res;
    if (!lsq_trf(eq_residual_cb, const_cast<EqProblem*>(&prob), x0, lo, hi, max_nfev, &res)) return x0;
    return res.x;
}

// ---- Stage 2 all-pass phase equaliser fitting (framework_plan.md, Section 29.4) --------------------------------------
// Three all-pass parameterisations share the same palindromic biquad execution (Eq. 60; calibration_file_format.md Eq. 11):
//   AP_PARAM_S1  : 1st-order Schur/real pole a in (-1, 1): H(z) = (a + z^-1) / (1 + a*z^-1).
//   AP_PARAM_S2  : 2nd-order Schur lattice (k1, k2) in (-1, 1)^2: a1 = k1*(1 + k2), a2 = k2.
//                  This is the step-up (Levinson) recursion from reflection coefficients to the direct form: from
//                  A1(z) = 1 + k1 z^-1, A2(z) = A1(z) + k2 z^-2 A1(1/z) = 1 + k1 (1 + k2) z^-1 + k2 z^-2. The same
//                  step is the open-source spectrum library's levup (T. Cokelaer, spectrum, tag v0.8.1,
//                  src/spectrum/levinson.py, lines 278-305, anxt = [acur, 0] + knxt [conj(reversed acur), 1], which
//                  its docstring credits to P. Stoica, R. Moses, Introduction to Spectral Analysis, Prentice Hall,
//                  1997, Chapter 3), called by rc2poly (src/spectrum/linear_prediction.py, lines 102-131); BSD
//                  licence. Why the box (-1, 1)^2: z^2 + a1 z + a2 has both roots inside the unit circle exactly when
//                  |a2| < 1 and |a1| < 1 + a2 (the product of the roots is a2, and the polynomial must be positive at
//                  z = 1 and z = -1, 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0); with a2 = k2 and a1 = k1 (1 + k2) the
//                  second condition is |k1| (1 + k2) < 1 + k2, i.e. |k1| < 1. So every point of the open box is a
//                  stable section and every stable section is a point of it, which lets the fit use plain bounds.
//   AP_PARAM_CB2 : 2nd-order Audio EQ Cookbook "APF" Q-form in (log10 f0, log10 Q):
//                  R. Bristow-Johnson, "Cookbook formulae for audio equalizer biquad filter coefficients", ed. R. Toy,
//                  W3C Working Group Note, 8 June 2021, section "APF: All-Pass Filter"
//                  (https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/; framework_plan.md [D7]).
enum ApParamKind { AP_PARAM_S1 = 0, AP_PARAM_S2 = 1, AP_PARAM_CB2 = 2 };

Biquad ap_schur2_biquad(double k1, double k2) {
    const double a2 = k2;
    const double a1 = k1 * (1.0 + k2);
    return Biquad{{a2, a1, 1.0, 1.0, a1, a2}};
}

Biquad ap_param_to_biquad(int pkind, const double* p, double fs, int* out_bq_kind) {
    if (pkind == AP_PARAM_S1) {
        if (out_bq_kind) *out_bq_kind = CAL_BQ_ALLPASS1;
        return cal_biquad_allpass1(p[0]);
    }
    if (pkind == AP_PARAM_S2) {
        if (out_bq_kind) *out_bq_kind = CAL_BQ_ALLPASS;
        return ap_schur2_biquad(p[0], p[1]);
    }
    if (out_bq_kind) *out_bq_kind = CAL_BQ_ALLPASS;
    return cal_biquad_allpass(std::pow(10.0, p[0]), std::pow(10.0, p[1]), fs);
}

int ap_param_count(int pkind) { return pkind == AP_PARAM_S1 ? 1 : 2; }

// The bounds of one all-pass section's parameters. S1 and S2: (-0.9999, 0.9999), the open box of stable sections
// (above) closed a hair inside, so that no pole reaches the unit circle (the margin is a design choice). CB2: f0 from
// 5 Hz to 0.49 fs and Q from 0.05 to 20, in log10; design choices (0.49 fs keeps w0 below pi, where sin w0 and so
// alpha vanish).
void ap_section_bounds(int pkind, double fs, std::vector<double>* lo, std::vector<double>* hi) {
    if (pkind == AP_PARAM_S1) {
        lo->push_back(-0.9999);
        hi->push_back(0.9999);
    } else if (pkind == AP_PARAM_S2) {
        lo->push_back(-0.9999);
        lo->push_back(-0.9999);
        hi->push_back(0.9999);
        hi->push_back(0.9999);
    } else {
        lo->push_back(std::log10(5.0));
        lo->push_back(std::log10(0.05));
        hi->push_back(std::log10(0.49 * fs));
        hi->push_back(std::log10(20.0));
    }
}

// The phase fit's problem. eps_rad, the tolerance in radians that scales the residuals (1 degree until the caller
// sets it from phase_tol_deg); fs 48 kHz is only the default before the caller sets it.
struct ApProblem {
    double fs = 48000.0;
    double eps_rad = kPi / 180.0;
    bool free_delay = true;
    double fixed_delay = 0.0;
    std::vector<int> pkinds;
    std::vector<size_t> in_idx;
    std::vector<double> w_norm;
    std::vector<double> delta_rad;
    std::vector<double> weight;
    std::vector<std::complex<double>> e1, e2;
};

// The residuals of the phase fit. The all-pass cascade H_ap should bring the residual phase phi_res to the reference
// delayed by the common delay d (samples, phase -d w at w = 2 pi f / fs): phi_res + arg H_ap = phi_ref - d w, i.e.
// arg H_ap = delta - d w with delta = phi_ref - phi_res. So u = H_ap e^{j (d w - delta)} should be 1, and since
// |H_ap| = 1, u = e^{j e} with e the phase error. The residual pair (Re u - 1, Im u) has the norm
// |e^{j e} - 1| = 2 |sin(e / 2)|, about |e| for a small error, and, unlike the angle itself, no jump at e = +-pi, so
// the least squares sees a smooth function. Divided by eps_rad (and times the point's weight) it is 1 at the
// tolerance.
void ap_eval_residual(const ApProblem& prob, const std::vector<double>& x, std::vector<double>* res) {
    const double d_common = prob.free_delay ? x[0] : prob.fixed_delay;
    size_t off = prob.free_delay ? 1 : 0;
    const size_t m = prob.in_idx.size();
    std::vector<std::complex<double>> hp(m, {1.0, 0.0});
    for (size_t s = 0; s < prob.pkinds.size(); ++s) {
        const Biquad bq = ap_param_to_biquad(prob.pkinds[s], x.data() + off, prob.fs, nullptr);
        off += static_cast<size_t>(ap_param_count(prob.pkinds[s]));
        const double b0 = bq.c[0], b1 = bq.c[1], b2 = bq.c[2], a1 = bq.c[4], a2 = bq.c[5];
        for (size_t k = 0; k < m; ++k) {
            const std::complex<double> num = b0 + b1 * prob.e1[k] + b2 * prob.e2[k];
            const std::complex<double> den = 1.0 + a1 * prob.e1[k] + a2 * prob.e2[k];
            hp[k] *= num / den;
        }
    }
    res->resize(2 * m);
    for (size_t k = 0; k < m; ++k) {
        const double theta = d_common * prob.w_norm[k] - prob.delta_rad[k];
        const std::complex<double> rot(std::cos(theta), std::sin(theta));
        const std::complex<double> u = hp[k] * rot;
        const double s = prob.weight[k] / prob.eps_rad;
        (*res)[2 * k] = s * (u.real() - 1.0);
        (*res)[2 * k + 1] = s * u.imag();
    }
}

void ap_residual_cb(const std::vector<double>& x, std::vector<double>* r, void* user) {
    ap_eval_residual(*static_cast<const ApProblem*>(user), x, r);
}

std::vector<double> ap_fit(const ApProblem& prob, const std::vector<double>& x0, const std::vector<double>& lo,
                           const std::vector<double>& hi, int max_nfev) {
    LsqResult res;
    if (!lsq_trf(ap_residual_cb, const_cast<ApProblem*>(&prob), x0, lo, hi, max_nfev, &res)) return x0;
    return res.x;
}

// The fit's phase errors in degrees, arg u at every point: the largest magnitude, and the rms weighted by the squared
// weights, sqrt(sum w^2 e^2 / sum w^2), the same weighting the least squares applies to the residuals.
void ap_measure_errors(const ApProblem& prob, const std::vector<double>& x, std::vector<double>* err_deg,
                       double* max_deg, double* rms_deg, double* out_delay) {
    const double d_common = prob.free_delay ? x[0] : prob.fixed_delay;
    if (out_delay) *out_delay = d_common;
    size_t off = prob.free_delay ? 1 : 0;
    const size_t m = prob.in_idx.size();
    std::vector<std::complex<double>> hp(m, {1.0, 0.0});
    for (size_t s = 0; s < prob.pkinds.size(); ++s) {
        const Biquad bq = ap_param_to_biquad(prob.pkinds[s], x.data() + off, prob.fs, nullptr);
        off += static_cast<size_t>(ap_param_count(prob.pkinds[s]));
        const double b0 = bq.c[0], b1 = bq.c[1], b2 = bq.c[2], a1 = bq.c[4], a2 = bq.c[5];
        for (size_t k = 0; k < m; ++k) {
            const std::complex<double> num = b0 + b1 * prob.e1[k] + b2 * prob.e2[k];
            const std::complex<double> den = 1.0 + a1 * prob.e1[k] + a2 * prob.e2[k];
            hp[k] *= num / den;
        }
    }
    err_deg->resize(m);
    double wmax = 0.0;
    double sq_sum = 0.0;
    double w_sum = 0.0;
    for (size_t k = 0; k < m; ++k) {
        const double theta = d_common * prob.w_norm[k] - prob.delta_rad[k];
        const std::complex<double> rot(std::cos(theta), std::sin(theta));
        const std::complex<double> u = hp[k] * rot;
        const double ed = std::atan2(u.imag(), u.real()) * (180.0 / kPi);
        (*err_deg)[k] = ed;
        wmax = std::max(wmax, std::fabs(ed));
        const double wk = prob.weight[k] * prob.weight[k];
        sq_sum += wk * ed * ed;
        w_sum += wk;
    }
    *max_deg = wmax;
    *rms_deg = w_sum > 0.0 ? std::sqrt(sq_sum / w_sum) : 0.0;
}

struct ApPairProblem {
    double fs = 48000.0;
    double eps_rad = kPi / 180.0;
    std::vector<int> pka, pkb;
    std::vector<double> delta_rad;  // phi_res_b - phi_res_a (so H_a / H_b should match exp(j * delta_rad))
    std::vector<double> weight;
    std::vector<std::complex<double>> e1, e2;
};

// The paired fit's residuals: two cascades H_a and H_b, one per channel, should make the two compensated phases equal,
// phi_res_a + arg H_a = phi_res_b + arg H_b, i.e. arg H_a - arg H_b = delta = phi_res_b - phi_res_a. As |H_b| = 1,
// conj(H_b) = 1 / H_b, so u = H_a conj(H_b) e^{-j delta} = e^{j e} with e the difference's error; residuals as in
// ap_eval_residual. No common delay enters: a delay shared by both channels cancels in their difference.
void ap_pair_eval(const ApPairProblem& prob, const std::vector<double>& x, std::vector<double>* res,
                  double* out_max_deg = nullptr, double* out_rms_deg = nullptr) {
    const size_t m = prob.delta_rad.size();
    std::vector<std::complex<double>> ha(m, {1.0, 0.0}), hb(m, {1.0, 0.0});
    size_t off = 0;
    auto eval_side = [&](const std::vector<int>& pks, std::vector<std::complex<double>>* h) {
        for (int pk : pks) {
            const Biquad bq = ap_param_to_biquad(pk, x.data() + off, prob.fs, nullptr);
            off += static_cast<size_t>(ap_param_count(pk));
            const double b0 = bq.c[0], b1 = bq.c[1], b2 = bq.c[2], a1 = bq.c[4], a2 = bq.c[5];
            for (size_t k = 0; k < m; ++k) {
                const std::complex<double> num = b0 + b1 * prob.e1[k] + b2 * prob.e2[k];
                const std::complex<double> den = 1.0 + a1 * prob.e1[k] + a2 * prob.e2[k];
                (*h)[k] *= num / den;
            }
        }
    };
    eval_side(prob.pka, &ha);
    eval_side(prob.pkb, &hb);
    if (res) res->resize(2 * m);
    double wmax = 0.0, sq_sum = 0.0, w_sum = 0.0;
    for (size_t k = 0; k < m; ++k) {
        const std::complex<double> rot(std::cos(-prob.delta_rad[k]), std::sin(-prob.delta_rad[k]));
        const std::complex<double> u = ha[k] * std::conj(hb[k]) * rot;
        if (res) {
            const double s = prob.weight[k] / prob.eps_rad;
            (*res)[2 * k] = s * (u.real() - 1.0);
            (*res)[2 * k + 1] = s * u.imag();
        }
        if (out_max_deg || out_rms_deg) {
            const double ed = std::atan2(u.imag(), u.real()) * (180.0 / kPi);
            wmax = std::max(wmax, std::fabs(ed));
            const double wk = prob.weight[k] * prob.weight[k];
            sq_sum += wk * ed * ed;
            w_sum += wk;
        }
    }
    if (out_max_deg) *out_max_deg = wmax;
    if (out_rms_deg) *out_rms_deg = w_sum > 0.0 ? std::sqrt(sq_sum / w_sum) : 0.0;
}

void ap_pair_cb(const std::vector<double>& x, std::vector<double>* r, void* user) {
    ap_pair_eval(*static_cast<const ApPairProblem*>(user), x, r);
}

}  // namespace

// ---- conversions ----------------------------------------------------------------------------------------------------

// Eqs. (76) to (79), derived in calibration_calc.h: a full-scale sine reads K / sqrt(2) V rms.
double cal_dbv_offset(double k) { return 20.0 * std::log10(k / std::sqrt(2.0)); }
double cal_dbu_offset(double k) { return cal_dbv_offset(k) - 20.0 * std::log10(kCalDbuRef); }
double cal_k_output(double v_dmm, double a_fs) { return std::sqrt(2.0) * v_dmm / a_fs; }
double cal_k_input(double v_dmm, double x_rms_fs) { return v_dmm / x_rms_fs; }
double cal_fs_spl_from_calibrator(double l_cal_db, double level_dbfs) { return l_cal_db - level_dbfs; }
double cal_fs_spl_from_sensitivity(double k, double s_v_per_pa) {
    return 20.0 * std::log10((k / std::sqrt(2.0)) / (s_v_per_pa * kCalPRef));
}

// ---- curves and CSV -------------------------------------------------------------------------------------------------

bool cal_read_curve(const std::string& text, CalCurveRead* out, std::string* err) {
    out->points.clear();
    out->has_sensitivity_dbfs = false;
    out->sensitivity_dbfs = kNaN;
    out->has_sens_factor_db = false;
    out->sens_factor_db = kNaN;

    for (const std::string& line : split_lines(text)) {
        if (!starts_with_number(line)) {
            double v = 0.0;
            if (scan_labeled_db(line, "sens", "factor", &v)) {
                out->has_sens_factor_db = true;
                out->sens_factor_db = v;
            } else if (scan_labeled_db(line, "sensitivity", nullptr, &v)) {
                out->has_sensitivity_dbfs = true;
                out->sensitivity_dbfs = v;
            }
            continue;
        }
        const std::vector<double> vals = parse_curve_fields(line);
        if (vals.size() < 2) continue;
        CalCurvePoint pt = {vals[0], vals[1], vals.size() >= 3 ? vals[2] : 0.0, vals.size() >= 3};
        out->points.push_back(pt);
    }

    if (out->points.size() < 2) {
        *err = "a curve needs at least two lines of frequency and gain";
        return false;
    }
    for (size_t i = 1; i < out->points.size(); ++i) {
        if (out->points[i].freq_hz <= out->points[i - 1].freq_hz) {
            *err = "the frequencies must rise from line to line";
            return false;
        }
    }
    if (out->points[0].freq_hz <= 0.0) {
        *err = "the frequencies must be above 0 Hz";
        return false;
    }
    return true;
}

std::string cal_write_curve(const std::vector<CalCurvePoint>& points, const std::string& title) {
    const bool with_phase = !points.empty() && points[0].has_phase;
    std::string out = "* " + title + "\n";
    out += "* frequency_hz gain_db";
    if (with_phase) out += " phase_deg";
    out += "\n";
    char buf[128];
    for (const CalCurvePoint& p : points) {
        if (p.has_phase) std::snprintf(buf, sizeof(buf), "%.6g %.6g %.6g\n", p.freq_hz, p.gain_db, p.phase_deg);
        else std::snprintf(buf, sizeof(buf), "%.6g %.6g\n", p.freq_hz, p.gain_db);
        out += buf;
    }
    return out;
}

// The rows of a table less its comment lines, those whose first cell begins with '#': the time lines that the program
// writes before a table's header (interfaces.md, Section 37), or a note of the user's.
static std::vector<std::vector<std::string>> without_comment_rows(std::vector<std::vector<std::string>> table) {
    table.erase(std::remove_if(table.begin(), table.end(),
                               [](const std::vector<std::string>& r) { return !r.empty() && trim(r[0]).rfind('#', 0) == 0; }),
                table.end());
    return table;
}

bool cal_read_factors(const std::string& text, std::vector<CalFactorRow>* out, std::string* err) {
    out->clear();
    const auto table = without_comment_rows(parse_csv(text));
    if (table.empty()) {
        *err = "no rows of factors";
        return false;
    }
    std::map<std::string, size_t> col;
    for (size_t i = 0; i < table[0].size(); ++i) col[lower_ascii(trim(table[0][i]))] = i;
    auto cell = [&](const std::vector<std::string>& r, const char* name) -> std::string {
        auto it = col.find(name);
        if (it == col.end() || it->second >= r.size()) return "";
        return trim(r[it->second]);
    };

    for (size_t ri = 1; ri < table.size(); ++ri) {
        const auto& r = table[ri];
        const std::string kind_raw = cell(r, "kind");
        const std::string ch_raw = cell(r, "channel");
        if (kind_raw.empty() && ch_raw.empty()) continue;
        const std::string kind = kind_raw.empty() ? "input" : lower_ascii(kind_raw);
        if (kind != "input" && kind != "output") {
            *err = "kind must be input or output, not '" + kind + "'";
            return false;
        }
        double k = 0.0;
        const std::string k_s = cell(r, "k_v_per_fs");
        const std::string fs_s = cell(r, "fs_sine_vrms");
        if (!k_s.empty()) {
            if (!parse_double_strict(k_s, &k)) {
                *err = "invalid k_v_per_fs";
                return false;
            }
        } else if (!fs_s.empty()) {
            double vrms = 0.0;
            if (!parse_double_strict(fs_s, &vrms)) {
                *err = "invalid fs_sine_vrms";
                return false;
            }
            // REW's quantity, the rms voltage of a full-scale sine, K / sqrt(2) (plan Table 54), so K = sqrt(2) V_rms.
            k = std::sqrt(2.0) * vrms;
        } else {
            *err = "each row needs k_v_per_fs or fs_sine_vrms";
            return false;
        }
        if (!(k > 0.0)) {
            *err = "a factor must be above 0";
            return false;
        }
        int ch = 0;
        if (!parse_int_strict(ch_raw, &ch)) {
            *err = "invalid channel";
            return false;
        }
        double f_cal = kNaN;
        const std::string fc_s = cell(r, "f_cal_hz");
        if (!fc_s.empty() && !parse_double_strict(fc_s, &f_cal)) {
            *err = "invalid f_cal_hz";
            return false;
        }
        CalFactorRow row = {kind, ch, k, f_cal, cell(r, "reference"), cell(r, "date"), cell(r, "note")};
        out->push_back(std::move(row));
    }
    if (out->empty()) {
        *err = "no rows of factors";
        return false;
    }
    return true;
}

std::string cal_write_factors(const std::vector<CalFactorRow>& rows) {
    std::string out = "kind,channel,k_v_per_fs,f_cal_hz,reference,date,note\n";
    for (const CalFactorRow& r : rows) {
        out += csv_escape(r.kind) + "," + std::to_string(r.channel) + "," + fmt_num_csv(r.k_v_per_fs) + "," +
               fmt_num_csv(r.f_cal_hz) + "," + csv_escape(r.reference) + "," + csv_escape(r.date) + "," +
               csv_escape(r.note) + "\n";
    }
    return out;
}

bool cal_read_spl(const std::string& text, std::vector<CalSplRow>* out, std::string* err) {
    out->clear();
    const auto table = without_comment_rows(parse_csv(text));
    if (table.empty()) {
        *err = "no rows of sound-pressure offsets";
        return false;
    }
    std::map<std::string, size_t> col;
    for (size_t i = 0; i < table[0].size(); ++i) col[lower_ascii(trim(table[0][i]))] = i;
    auto cell = [&](const std::vector<std::string>& r, const char* name) -> std::string {
        auto it = col.find(name);
        if (it == col.end() || it->second >= r.size()) return "";
        return trim(r[it->second]);
    };

    for (size_t ri = 1; ri < table.size(); ++ri) {
        const auto& r = table[ri];
        const std::string ch_raw = cell(r, "channel");
        if (ch_raw.empty()) continue;
        int ch = 0;
        if (!parse_int_strict(ch_raw, &ch)) {
            *err = "invalid channel";
            return false;
        }
        double fs_spl = 0.0;
        if (!parse_double_strict(cell(r, "fs_spl_db"), &fs_spl)) {
            *err = "invalid fs_spl_db";
            return false;
        }
        double l_cal = kNaN, f_cal = kNaN;
        const std::string lc_s = cell(r, "l_cal_db");
        if (!lc_s.empty() && !parse_double_strict(lc_s, &l_cal)) {
            *err = "invalid l_cal_db";
            return false;
        }
        const std::string fc_s = cell(r, "f_cal_hz");
        if (!fc_s.empty() && !parse_double_strict(fc_s, &f_cal)) {
            *err = "invalid f_cal_hz";
            return false;
        }
        CalSplRow row = {ch, fs_spl, l_cal, f_cal, cell(r, "reference"), cell(r, "date"), cell(r, "note")};
        out->push_back(std::move(row));
    }
    if (out->empty()) {
        *err = "no rows of sound-pressure offsets";
        return false;
    }
    return true;
}

std::string cal_write_spl(const std::vector<CalSplRow>& rows) {
    std::string out = "channel,fs_spl_db,l_cal_db,f_cal_hz,reference,date,note\n";
    for (const CalSplRow& r : rows) {
        out += std::to_string(r.channel) + "," + fmt_num_csv(r.fs_spl_db) + "," + fmt_num_csv(r.l_cal_db) + "," +
               fmt_num_csv(r.f_cal_hz) + "," + csv_escape(r.reference) + "," + csv_escape(r.date) + "," +
               csv_escape(r.note) + "\n";
    }
    return out;
}

// ---- equaliser target & Audio EQ Cookbook biquads -------------------------------------------------------------------

// The curve's gain at f: linear in log10 f between its points and held at its end values outside them (np_interp, the
// port of np.interp; frontend/scm_client/calibration.py, curve_db_at). Gain keeps the logarithmic frequency axis
// (plan Section 29.4: "Gain retains its logarithmic frequency grid"), while the phase is interpolated in Hz below.
std::vector<double> cal_curve_db_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f) {
    std::vector<double> fp(points.size()), gp(points.size()), lf(f.size());
    for (size_t i = 0; i < points.size(); ++i) {
        fp[i] = std::log10(points[i].freq_hz);
        gp[i] = points[i].gain_db;
    }
    for (size_t i = 0; i < f.size(); ++i) lf[i] = std::log10(f[i]);
    return np_interp(lf, fp, gp);
}

double cal_wrap_deg(double deg) {
    double w = std::fmod(deg + 180.0, 360.0);
    if (w <= 0.0) w += 360.0;  // (0, 360], so that +180 stays +180 and -180 becomes +180
    return w - 180.0;
}

std::vector<double> cal_curve_deg_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f) {
    std::vector<double> out = cal_curve_unwrapped_rad_at(points, f);
    for (double& v : out) v = cal_wrap_deg(v * (180.0 / kPi));
    return out;
}

std::vector<double> cal_target_db(const std::vector<CalCurvePoint>& points, const std::vector<double>& f, double f_cal,
                                  const std::string& range_rule, double boost_limit_db, double taper_octaves) {
    std::vector<double> at_f = cal_curve_db_at(points, f);
    const double at_cal = cal_curve_db_at(points, {f_cal})[0];
    std::vector<double> t(f.size());
    for (size_t i = 0; i < f.size(); ++i) t[i] = -(at_f[i] - at_cal);

    // Beyond the curve's range the taper w = 0.5 (1 + cos(pi u)) with u the distance outside the range in octaves over
    // taper_octaves, clipped to [0, 1]: w = 1 at the edge, falling smoothly (zero slope at both ends) to 0 at
    // taper_octaves outside (frontend/scm_client/calibration.py, target_db: "tapered to 0 dB over a third of an octave
    // (raised cosine)"); the third of an octave is a design choice.
    if (range_rule == "taper" && !points.empty()) {
        const double l_lo = std::log2(points.front().freq_hz);
        const double l_hi = std::log2(points.back().freq_hz);
        for (size_t i = 0; i < f.size(); ++i) {
            const double u = std::log2(f[i]);
            const double below = std::max(0.0, std::min(1.0, (l_lo - u) / taper_octaves));
            const double above = std::max(0.0, std::min(1.0, (u - l_hi) / taper_octaves));
            const double w = 0.5 * (1.0 + std::cos(kPi * std::max(below, above)));
            t[i] *= w;
        }
    }
    if (std::isfinite(boost_limit_db)) {
        for (double& v : t) v = std::min(v, boost_limit_db);
    }
    return t;
}

const char* cal_biquad_kind_name(int kind) {
    if (kind == CAL_BQ_LOW_SHELF) return "low_shelf";
    if (kind == CAL_BQ_HIGH_SHELF) return "high_shelf";
    if (kind == CAL_BQ_ALLPASS) return "allpass";
    if (kind == CAL_BQ_ALLPASS1) return "allpass1";
    return "peak";
}

// Audio EQ Cookbook (R. Bristow-Johnson, W3C Working Group Note, 8 June 2021, section "APF: All-Pass Filter",
// https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/; framework_plan.md [D7], Section 29.4):
//   H(s) = (s^2 - s/Q + 1)/(s^2 + s/Q + 1), w0 = 2*pi*f0/fs, alpha = sin(w0)/(2*Q),
//   b0 = a2 = 1 - alpha, b1 = a1 = -2*cos(w0), b2 = a0 = 1 + alpha (normalised to a0 = 1 per Eq. 11).
Biquad cal_biquad_allpass(double f0, double q, double fs) {
    const double w0 = 2.0 * kPi * f0 / fs;
    const double c = std::cos(w0);
    const double s = std::sin(w0);
    // Q floored at 1e-6 only so that a Q of 0 cannot divide by zero (a guard; the fit's bounds keep Q >= 0.05).
    const double alpha = s / (2.0 * std::max(q, 1e-6));
    const double b0 = 1.0 - alpha;
    const double b1 = -2.0 * c;
    const double b2 = 1.0 + alpha;
    const double d0 = 1.0 + alpha;
    return Biquad{{b0 / d0, b1 / d0, b2 / d0, 1.0, b1 / d0, b0 / d0}};
}

// r is clamped to [0, 0.999999] so that the poles stay strictly inside the unit circle (the margin is a design
// choice; the header derives the section).
Biquad cal_biquad_allpass_pole(double f0, double r, double fs) {
    const double rr = std::max(0.0, std::min(r, 0.999999));
    const double w0 = 2.0 * kPi * f0 / fs;
    const double a1 = -2.0 * rr * std::cos(w0);
    const double a2 = rr * rr;
    return Biquad{{a2, a1, 1.0, 1.0, a1, a2}};
}

// a clamped to (-1, 1) by 1e-6 so that the pole at z = -a stays inside the unit circle (a design choice of margin).
// Stored as a biquad with b2 = a2 = 0: (a + z^-1 + 0 z^-2) / (1 + a z^-1 + 0 z^-2).
Biquad cal_biquad_allpass1(double a) {
    const double ac = std::max(-0.999999, std::min(a, 0.999999));
    return Biquad{{ac, 1.0, 0.0, 1.0, ac, 0.0}};
}

std::vector<double> cal_curve_unwrapped_rad_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f) {
    if (points.empty()) return {};
    for (const auto& p : points)
        if (!p.has_phase || !std::isfinite(p.phase_deg)) return {};
    // Delay is linear in Hz. Interpolation in log Hz bends even a pure delay and makes the
    // phase fitter spend all-pass sections trying to correct the interpolation error.
    // The phase is unwrapped first by the shortest step between neighbours, step - 360 round(step / 360), np.unwrap's
    // rule with its default discontinuity of pi (but for a step of exactly 180 degrees); it is right only while the
    // true step between two
    // points stays below 180 degrees (plan Section 29.4, "Space points closely enough to keep the true phase step
    // below 180 degrees").
    std::vector<double> fp(points.size()), pp(points.size());
    for (size_t i = 0; i < points.size(); ++i) {
        fp[i] = points[i].freq_hz;
        if (i == 0) {
            pp[i] = points[i].phase_deg;
        } else {
            double step = points[i].phase_deg - points[i - 1].phase_deg;
            step -= 360.0 * std::round(step / 360.0);
            pp[i] = pp[i - 1] + step;
        }
    }
    std::vector<double> out = np_interp(f, fp, pp);
    for (double& v : out) v *= (kPi / 180.0);
    return out;
}

// The Audio EQ Cookbook's peakingEQ, lowShelf and highShelf (W3C Working Group Note, 8 June 2021, Section 2; the
// reference is in calibration_calc.h): A = 10^(dBgain/40), w0 = 2 pi f0 / fs, alpha = sin(w0) / (2 Q), and for the
// shelves the note's "handy intermediate variable" 2 sqrt(A) alpha (r below). Each set of coefficients is the note's,
// term for term; the last line divides by a0 (here d0) as its normalised form does. The other kind (high shelf) is
// the else branch.
Biquad cal_biquad(int kind, double f0, double gain_db, double q, double fs) {
    const double a = std::pow(10.0, gain_db / 40.0);
    const double w0 = 2.0 * kPi * f0 / fs;
    const double c = std::cos(w0);
    const double s = std::sin(w0);
    const double alpha = s / (2.0 * q);
    double b0 = 1.0, b1 = 0.0, b2 = 0.0, d0 = 1.0, d1 = 0.0, d2 = 0.0;
    if (kind == CAL_BQ_PEAK) {
        b0 = 1.0 + alpha * a;
        b1 = -2.0 * c;
        b2 = 1.0 - alpha * a;
        d0 = 1.0 + alpha / a;
        d1 = -2.0 * c;
        d2 = 1.0 - alpha / a;
    } else if (kind == CAL_BQ_LOW_SHELF) {
        const double r = 2.0 * std::sqrt(a) * alpha;
        b0 = a * ((a + 1.0) - (a - 1.0) * c + r);
        b1 = 2.0 * a * ((a - 1.0) - (a + 1.0) * c);
        b2 = a * ((a + 1.0) - (a - 1.0) * c - r);
        d0 = (a + 1.0) + (a - 1.0) * c + r;
        d1 = -2.0 * ((a - 1.0) + (a + 1.0) * c);
        d2 = (a + 1.0) + (a - 1.0) * c - r;
    } else {
        const double r = 2.0 * std::sqrt(a) * alpha;
        b0 = a * ((a + 1.0) + (a - 1.0) * c + r);
        b1 = -2.0 * a * ((a - 1.0) + (a + 1.0) * c);
        b2 = a * ((a + 1.0) + (a - 1.0) * c - r);
        d0 = (a + 1.0) - (a - 1.0) * c + r;
        d1 = 2.0 * ((a - 1.0) - (a + 1.0) * c);
        d2 = (a + 1.0) - (a - 1.0) * c - r;
    }
    return Biquad{{b0 / d0, b1 / d0, b2 / d0, 1.0, d1 / d0, d2 / d0}};
}

void cal_response(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, std::complex<double>* out) {
    if (sos.empty()) {
        for (size_t i = 0; i < n; ++i) out[i] = {1.0, 0.0};
        return;
    }
    sosfreqz(sos, f, n, fs, out);
}

// The largest pole radius over the sections: the roots of z^2 + a1 z + a2, the denominator 1 + a1 z^-1 + a2 z^-2
// multiplied by z^2.
double cal_max_pole_radius(const std::vector<Biquad>& sos) {
    double r = 0.0;
    for (const Biquad& s : sos) {
        const auto roots = poly_roots({1.0, s.c[4], s.c[5]});
        for (const auto& z : roots) r = std::max(r, std::abs(z));
    }
    return r;
}

namespace {

// Initializes Schur k1, k2 pairs for an order-(2*n_ap) Thiran all-pass approximating delay D.
// The Thiran all-pass of order N with maximally flat group delay D at dc has the denominator coefficients
//   a_k = (-1)^k C(N, k) prod_{n=0}^{N} (D - N + n) / (D - N + k + n),  k = 0 .. N,
// as J. O. Smith III gives them (Physical Audio Signal Processing, W3K Publishing, 2010, ISBN 978-0-9745607-2-4,
// online edition, "Thiran Allpass Interpolators",
// https://ccrma.stanford.edu/~jos/pasp/Thiran_Allpass_Interpolators.html, with his Matlab function on the page
// "Thiran Allpass Interpolation in Matlab", which the loops below follow), his reference [501]: J.-P. Thiran,
// "Recursive digital filters with maximally flat group delay", IEEE Trans. Circuit Theory 18(6), 659-664 (1971),
// https://doi.org/10.1109/TCT.1971.1083363. Smith notes that stability is guaranteed for a sufficiently large D,
// with the rule of thumb D about equal to the order; the floor D >= N - 0.35 keeps the seed in that region and is a
// design choice. The roots of A(z) are then split into conjugate pairs (and pairs of
// real roots), each pair's quadratic 1 + a1 z^-1 + a2 z^-2 turned back into the lattice's (k1, k2) by inverting the
// step-up recursion: k2 = a2, k1 = a1 / (1 + k2). These are only the seeds of the fit.
bool thiran_schur_pairs(int n_ap, double D, std::vector<double>* out_pairs) {
    const int order = 2 * n_ap;
    if (order <= 0) return false;
    const double d_eff = std::max(D, static_cast<double>(order) - 0.35);
    std::vector<double> den(order + 1, 1.0);
    for (int k = 1; k <= order; ++k) {
        double binom = 1.0;
        for (int j = 1; j <= k; ++j) binom = binom * (order - k + j) / static_cast<double>(j);
        double prod = 1.0;
        for (int n = 0; n <= order; ++n) {
            const double num = d_eff - order + n;
            const double d = d_eff - order + k + n;
            // a factor D - N + k + n at (or within rounding of) zero would divide by zero: no seed (a guard)
            if (std::fabs(d) < 1e-12) return false;
            prod *= num / d;
        }
        den[k] = ((k & 1) ? -1.0 : 1.0) * binom * prod;
    }
    const auto roots = poly_roots(den);
    std::vector<std::complex<double>> pos;
    std::vector<double> reals;
    // A root at radius 0.995 or more is pulled in to 0.99, so that the seed starts well inside the lattice's box;
    // roots with |Im| <= 1e-7 count as real, the others are kept by their upper-half-plane member (the conjugate is
    // implied). The three numbers are design choices.
    for (const auto& r : roots) {
        std::complex<double> z = r;
        const double mag = std::abs(z);
        if (mag >= 0.995) z *= (0.99 / mag);
        if (z.imag() > 1e-7) pos.push_back(z);
        else if (std::fabs(z.imag()) <= 1e-7) reals.push_back(z.real());
    }
    out_pairs->clear();
    // A conjugate pair z, z* gives (1 - z q)(1 - z* q) = 1 - 2 Re(z) q + |z|^2 q^2 with q = z^-1; two real roots r1, r2
    // give 1 - (r1 + r2) q + r1 r2 q^2. (k1, k2) are clamped to +-0.999 (a design choice) inside the fit's bounds.
    for (const auto& z : pos) {
        const double a1 = -2.0 * z.real();
        const double a2 = std::norm(z);
        const double k2 = std::max(-0.999, std::min(0.999, a2));
        const double k1 = std::max(-0.999, std::min(0.999, a1 / (1.0 + k2)));
        out_pairs->push_back(k1);
        out_pairs->push_back(k2);
    }
    for (size_t i = 0; i + 1 < reals.size(); i += 2) {
        const double a1 = -(reals[i] + reals[i + 1]);
        const double a2 = reals[i] * reals[i + 1];
        const double k2 = std::max(-0.999, std::min(0.999, a2));
        const double k1 = std::max(-0.999, std::min(0.999, a1 / (1.0 + k2)));
        out_pairs->push_back(k1);
        out_pairs->push_back(k2);
    }
    return static_cast<int>(out_pairs->size()) == 2 * n_ap;
}

void ap_make_bounds(const std::vector<int>& pkinds, bool free_delay, double d_max, double fs,
                    std::vector<double>* lo, std::vector<double>* hi) {
    lo->clear();
    hi->clear();
    if (free_delay) {
        lo->push_back(0.0);
        hi->push_back(d_max);
    }
    for (int pk : pkinds) ap_section_bounds(pk, fs, lo, hi);
}

// A candidate design; 1e9 degrees stands for "no fit yet", larger than any error a fit can report.
struct ApCandidate {
    std::vector<int> pkinds;
    std::vector<double> x;
    double max_deg = 1e9;
    double rms_deg = 1e9;
    double delay = 0.0;
    std::vector<double> err_deg;
    bool valid = false;
};

}  // namespace

bool cal_design_allpass_phase(const std::vector<double>& f, const std::vector<double>& phi_res_rad,
                            const std::vector<double>& phi_ref_rad, const std::vector<double>& weight,
                            double fs, double phase_tol_deg, int max_ap_sections,
                            double fixed_common_delay_samples, std::vector<Biquad>* out_ap,
                            std::vector<int>* out_kinds, double* out_delay_samples,
                            double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err) {
    out_ap->clear();
    out_kinds->clear();
    if (f.size() < 2 || phi_res_rad.size() != f.size() || phi_ref_rad.size() != f.size() ||
        weight.size() != f.size() || !(fs > 0.0)) {
        if (err) *err = "invalid phase design input";
        return false;
    }

    ApProblem prob;
    prob.fs = fs;
    // The residuals' scale: the tolerance, at least 0.05 degree (a design choice) so that a tolerance of 0 does not
    // divide by zero.
    prob.eps_rad = std::max(phase_tol_deg, 0.05) * (kPi / 180.0);
    prob.free_delay = !std::isfinite(fixed_common_delay_samples);
    prob.fixed_delay = prob.free_delay ? 0.0 : std::max(0.0, fixed_common_delay_samples);

    for (size_t i = 0; i < f.size(); ++i) {
        if (weight[i] > 0.0) prob.in_idx.push_back(i);
    }
    if (prob.in_idx.empty()) {
        for (size_t i = 0; i < f.size(); ++i) prob.in_idx.push_back(i);
    }
    const size_t m = prob.in_idx.size();
    prob.w_norm.resize(m);
    prob.delta_rad.resize(m);
    prob.weight.resize(m);
    prob.e1.resize(m);
    prob.e2.resize(m);
    for (size_t k = 0; k < m; ++k) {
        const size_t i = prob.in_idx[k];
        const double wn = 2.0 * kPi * f[i] / fs;
        prob.w_norm[k] = wn;
        prob.delta_rad[k] = phi_ref_rad[i] - phi_res_rad[i];
        prob.weight[k] = weight[i] > 0.0 ? weight[i] : 1.0;
        prob.e1[k] = {std::cos(-wn), std::sin(-wn)};
        prob.e2[k] = prob.e1[k] * prob.e1[k];
    }

    // Linear regression of unwrapped delta vs w_norm to remove integer 2*pi wrap offset and estimate bulk delay.
    // Weighted least squares of the line delta = phi0 + slope w with weights W = weight^2: the normal equations
    //   [sum W, sum W w; sum W w, sum W w^2] [phi0; slope] = [sum W delta; sum W w delta]
    // give slope = (sum W sum W w delta - sum W w sum W delta) / det and phi0 = (sum W delta - slope sum W w) / sum W,
    // det = sum W sum W w^2 - (sum W w)^2 (det <= 1e-18 means all w alike: no slope, a guard). The slope is the bulk
    // delay in samples (a phase of d w at w = 2 pi f / fs); the intercept phi0 rounded to a multiple of 2 pi is the
    // wrap offset that the unwrapped curves may carry, and is taken out of delta.
    double sw = 0.0, sw2 = 0.0, sd = 0.0, swd = 0.0, wt = 0.0;
    for (size_t k = 0; k < m; ++k) {
        const double wk = prob.weight[k] * prob.weight[k];
        sw += wk * prob.w_norm[k];
        sw2 += wk * prob.w_norm[k] * prob.w_norm[k];
        sd += wk * prob.delta_rad[k];
        swd += wk * prob.w_norm[k] * prob.delta_rad[k];
        wt += wk;
    }
    const double det = wt * sw2 - sw * sw;
    const double slope = (det > 1e-18) ? (wt * swd - sw * sd) / det : 0.0;
    const double phi0 = (wt > 0.0) ? (sd - slope * sw) / wt : 0.0;
    const double wrap_shift = 2.0 * kPi * std::round(phi0 / (2.0 * kPi));
    for (double& d : prob.delta_rad) d -= wrap_shift;

    // Peak local group delay across smoothed segments (ignoring very low-f tiny dw noise) for non-linear curves.
    // The local delay d delta / d w (samples) from differences over two grid steps, taken only where those span at
    // least 0.02 rad (0.02 fs / (2 pi), 153 Hz at 48 kHz), where a small dw would turn phase noise into large delays;
    // 0.02 is a design choice. The common delay's upper bound d_max = max(32, peak + 16) samples leaves room above
    // the steepest local delay; 32 and 16 are design choices.
    double gd_peak = std::max(0.0, slope);
    for (size_t k = 2; k < m; ++k) {
        const double dw = prob.w_norm[k] - prob.w_norm[k - 2];
        if (dw >= 0.02) gd_peak = std::max(gd_peak, (prob.delta_rad[k] - prob.delta_rad[k - 2]) / dw);
    }
    const double d_max = std::max(32.0, std::max(gd_peak, 0.0) + 16.0);
    auto run_cand = [&](const std::vector<int>& pkinds, const std::vector<double>& x0, int max_nfev) -> ApCandidate {
        ApCandidate c;
        c.pkinds = pkinds;
        ApProblem p = prob;
        p.pkinds = pkinds;
        std::vector<double> lo, hi;
        ap_make_bounds(pkinds, prob.free_delay, d_max, fs, &lo, &hi);
        std::vector<double> x0c = x0;
        for (size_t j = 0; j < x0c.size(); ++j) x0c[j] = std::max(lo[j], std::min(hi[j], x0c[j]));
        c.x = ap_fit(p, x0c, lo, hi, max_nfev);
        ap_measure_errors(p, c.x, &c.err_deg, &c.max_deg, &c.rms_deg, &c.delay);
        c.valid = true;
        return c;
    };

    // Candidate 0: zero all-pass sections (pure common delay when free_delay).
    // The evaluation budgets of the fits below (60, 100, 120, 160 and 200 evaluations of lsq_trf), the seeds and the
    // order in which candidates are tried are design choices of this search, which tries the cheapest designs first and
    // keeps the best; plan Section 29.4 describes the stage, and Section 29.4's check (a 0.2-sample skew at 48 kHz
    // brought from 30 degrees to about 0.075 degree with a 1-degree tolerance) is its test.
    ApCandidate best;
    {
        std::vector<double> x0;
        if (prob.free_delay) x0.push_back(std::max(0.0, slope));
        best = run_cand({}, x0, 60);
    }

    if (best.max_deg <= phase_tol_deg || max_ap_sections <= 0) {
        *out_delay_samples = best.delay;
        *out_max_phase_deg = best.max_deg;
        *out_rms_phase_deg = best.rms_deg;
        return true;
    }

    const double f_mid = std::sqrt(f[prob.in_idx.front()] * f[prob.in_idx.back()]);
    auto worst_freq = [&](const ApCandidate& c) -> double {
        size_t wk = 0;
        double bv = -1.0;
        for (size_t k = 0; k < c.err_deg.size(); ++k) {
            const double v = std::fabs(c.err_deg[k]) * prob.weight[k];
            if (v > bv) {
                bv = v;
                wk = k;
            }
        }
        return f[prob.in_idx[wk]];
    };

    // Track 1-section candidates: 1x AP1, 1x Schur AP2, 1x Cookbook AP2.
    // The first-order seed: a section whose dc delay is d_need samples has a = (1 - d) / (1 + d) (J. O. Smith III,
    // Physical Audio Signal Processing, online edition, "First-Order Allpass Interpolation", eta = (1 - Delta) /
    // (1 + Delta), from its Eq. (4.3)). d_need is half a sample with a free delay, else what the fixed delay asks
    // beyond the bulk slope, at least 0.05 sample; a is held within +-0.95. The other seeds (delays of slope + 0.1
    // with a = 0, slope + 1 with a = -0.5) spread the start; all these numbers are design choices.
    ApCandidate c_1sec;
    {
        const double d_need = std::max(0.05, (prob.free_delay ? 0.5 : (prob.fixed_delay - slope)));
        const double a0 = std::max(-0.95, std::min(0.95, (1.0 - d_need) / (1.0 + d_need)));
        std::vector<double> x0_s1 = prob.free_delay ? std::vector<double>{std::max(0.0, slope + 0.5), a0}
                                                    : std::vector<double>{a0};
        ApCandidate s1_a = run_cand({AP_PARAM_S1}, x0_s1, 100);
        if (prob.free_delay) {
            for (const auto& seed : std::vector<std::vector<double>>{
                     {std::max(0.0, slope + 0.1), 0.0},
                     {std::max(0.0, slope + 1.0), -0.5},
                 }) {
                ApCandidate s1_b = run_cand({AP_PARAM_S1}, seed, 100);
                if (s1_b.max_deg < s1_a.max_deg) s1_a = std::move(s1_b);
            }
        }
        c_1sec = std::move(s1_a);
    }

    if (c_1sec.max_deg < best.max_deg) best = c_1sec;
    if (best.max_deg <= phase_tol_deg || max_ap_sections == 1) {
        if (max_ap_sections == 1 && best.max_deg > phase_tol_deg) {
            // Also try 1x S2 and 1x CB2 when restricted to 1 biquad.
            // (D2 = 1.65 samples is the second-order Thiran seed at the floor N - 0.35 with N = 2; with a fixed delay,
            // the delay asked beyond the slope, at least 0.4 sample. The Cookbook section starts at the worst
            // frequency with Q = 0.707, about 1/sqrt(2). Design choices.)
            std::vector<double> pairs;
            const double D2 = prob.free_delay ? 1.65 : std::max(0.4, prob.fixed_delay - slope);
            thiran_schur_pairs(1, D2, &pairs);
            std::vector<double> x0_s2;
            if (prob.free_delay) x0_s2.push_back(std::max(0.0, slope + D2));
            x0_s2.insert(x0_s2.end(), pairs.begin(), pairs.end());
            ApCandidate s2 = run_cand({AP_PARAM_S2}, x0_s2, 120);
            if (s2.max_deg < best.max_deg) best = std::move(s2);

            const double fw = worst_freq(c_1sec.valid ? c_1sec : best);
            std::vector<double> x0_cb;
            if (prob.free_delay) x0_cb.push_back(std::max(0.0, slope));
            x0_cb.push_back(std::log10(fw));
            x0_cb.push_back(std::log10(0.707));
            ApCandidate cb = run_cand({AP_PARAM_CB2}, x0_cb, 120);
            if (cb.max_deg < best.max_deg) best = std::move(cb);
        } else if (best.max_deg <= phase_tol_deg) {
            // Done cleanly with 1x AP1!
        }
    }

    if (best.max_deg > phase_tol_deg) {
        // Test 1x S2 and 1x CB2 vs current best before multi-section loop.
        std::vector<double> pairs;
        const double D2 = prob.free_delay ? 1.65 : std::max(0.4, prob.fixed_delay - slope);
        thiran_schur_pairs(1, D2, &pairs);
        std::vector<double> x0_s2;
        if (prob.free_delay) x0_s2.push_back(std::max(0.0, slope + D2));
        x0_s2.insert(x0_s2.end(), pairs.begin(), pairs.end());
        ApCandidate s2 = run_cand({AP_PARAM_S2}, x0_s2, 120);
        if (prob.fixed_delay >= 0.0 && !prob.free_delay) {
            const double d_need = std::max(0.05, prob.fixed_delay - slope);
            const double a0 = std::max(-0.95, std::min(0.95, (1.0 - d_need) / (1.0 + d_need)));
            for (const auto& seed : std::vector<std::vector<double>>{{a0, 0.0}, {0.0, 0.0}}) {
                ApCandidate s2_alt = run_cand({AP_PARAM_S2}, seed, 120);
                if (s2_alt.max_deg < s2.max_deg) s2 = std::move(s2_alt);
            }
        }
        if (s2.max_deg < best.max_deg) best = std::move(s2);

        const double fw = worst_freq(best);
        for (double fq : {fw, f_mid}) {
            for (double d0_cb : (prob.free_delay ? std::vector<double>{std::max(0.0, slope), gd_peak}
                                                 : std::vector<double>{0.0})) {
                std::vector<double> x0_cb;
                if (prob.free_delay) x0_cb.push_back(d0_cb);
                x0_cb.push_back(std::log10(fq));
                x0_cb.push_back(std::log10(0.707));
                ApCandidate cb = run_cand({AP_PARAM_CB2}, x0_cb, 120);
                if (cb.max_deg < best.max_deg) best = std::move(cb);
            }
        }
    }

    // Track A: Thiran-seeded multi-section Schur AP2 ladder for broadband fractional delay.
    // Up to 6 second-order sections (a Thiran filter of order 12), each ladder seeded with the Thiran delay 2 ns - 0.35
    // (the floor of thiran_schur_pairs) or, with a fixed delay, the delay asked beyond the slope, skipped when that is
    // more than half a sample below the order. 6, 0.35 and 0.5 are design choices.
    if (best.max_deg > phase_tol_deg && max_ap_sections >= 2) {
        const int max_schur = std::min(max_ap_sections, 6);
        for (int ns = 2; ns <= max_schur; ++ns) {
            const double D_seed = prob.free_delay ? (2.0 * ns - 0.35)
                                                  : std::max(0.4, prob.fixed_delay - slope);
            if (!prob.free_delay && D_seed < static_cast<double>(2 * ns) - 0.5) continue;
            std::vector<double> pairs;
            if (!thiran_schur_pairs(ns, D_seed, &pairs)) continue;
            std::vector<int> pks(ns, AP_PARAM_S2);
            std::vector<double> x0;
            if (prob.free_delay) x0.push_back(std::max(0.0, slope + D_seed));
            x0.insert(x0.end(), pairs.begin(), pairs.end());
            ApCandidate sc = run_cand(pks, x0, 160);
            if (sc.max_deg < best.max_deg ||
                (sc.max_deg <= phase_tol_deg && best.max_deg > phase_tol_deg)) {
                best = std::move(sc);
            }
            if (best.max_deg <= phase_tol_deg) break;
        }
    }

    // Track B: Greedy refinement adding AP_PARAM_CB2 (and AP_PARAM_S2 near Nyquist) until tolerance or stall.
    // Each step adds a Cookbook section at the worst frequency with Q = 1 (log10 1 = 0) and, where that frequency lies
    // above 0.1 fs, also tries a Schur section started at (0, 0); a step that improves the largest error by less than
    // 0.5 % counts as a stall, and two stalls end the search. 1, 0.1 fs, 0.995 and 2 are design choices.
    if (best.max_deg > phase_tol_deg) {
        ApCandidate cur = best;
        int stall = 0;
        while (cur.max_deg > phase_tol_deg && static_cast<int>(cur.pkinds.size()) < max_ap_sections) {
            const double fw = worst_freq(cur);
            ApCandidate next_best;
            {
                std::vector<int> pks = cur.pkinds;
                pks.push_back(AP_PARAM_CB2);
                std::vector<double> x0 = cur.x;
                x0.push_back(std::log10(fw));
                x0.push_back(std::log10(1.0));
                next_best = run_cand(pks, x0, 100);
            }
            if (fw > 0.1 * fs) {
                std::vector<int> pks = cur.pkinds;
                pks.push_back(AP_PARAM_S2);
                std::vector<double> x0 = cur.x;
                x0.push_back(0.0);
                x0.push_back(0.0);
                ApCandidate alt = run_cand(pks, x0, 100);
                if (alt.max_deg < next_best.max_deg) next_best = std::move(alt);
            }
            if (next_best.max_deg < cur.max_deg * 0.995) {
                cur = std::move(next_best);
                stall = 0;
            } else {
                if (++stall >= 2) break;
                cur = std::move(next_best);
            }
            if (cur.max_deg < best.max_deg) best = cur;
        }
    }

    // Materialize winning all-pass biquads.
    size_t off = prob.free_delay ? 1 : 0;
    for (int pk : best.pkinds) {
        int bq_kind = CAL_BQ_ALLPASS;
        Biquad bq = ap_param_to_biquad(pk, best.x.data() + off, fs, &bq_kind);
        off += static_cast<size_t>(ap_param_count(pk));
        out_ap->push_back(bq);
        out_kinds->push_back(bq_kind);
    }
    *out_delay_samples = best.delay;
    *out_max_phase_deg = best.max_deg;
    *out_rms_phase_deg = best.rms_deg;
    return true;
}

bool cal_design_matched_allpass_pair(const std::vector<double>& f, const std::vector<double>& phi_res_a_rad,
                                     const std::vector<double>& phi_res_b_rad, const std::vector<double>& weight,
                                     double fs, double phase_tol_deg, int max_ap_a, int max_ap_b,
                                     std::vector<Biquad>* out_ap_a, std::vector<int>* out_kinds_a,
                                     std::vector<Biquad>* out_ap_b, std::vector<int>* out_kinds_b,
                                     double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err) {
    out_ap_a->clear();
    out_kinds_a->clear();
    out_ap_b->clear();
    out_kinds_b->clear();
    if (f.size() < 2 || phi_res_a_rad.size() != f.size() || phi_res_b_rad.size() != f.size() ||
        weight.size() != f.size() || !(fs > 0.0)) {
        if (err) *err = "invalid paired phase input";
        return false;
    }

    ApPairProblem prob;
    prob.fs = fs;
    // as in cal_design_allpass_phase: the tolerance, at least 0.05 degree (a design choice)
    prob.eps_rad = std::max(phase_tol_deg, 0.05) * (kPi / 180.0);
    for (size_t i = 0; i < f.size(); ++i) {
        if (!(weight[i] > 0.0)) continue;
        const double wn = 2.0 * kPi * f[i] / fs;
        prob.delta_rad.push_back(phi_res_b_rad[i] - phi_res_a_rad[i]);
        prob.weight.push_back(weight[i]);
        prob.e1.push_back({std::cos(-wn), std::sin(-wn)});
        prob.e2.push_back(prob.e1.back() * prob.e1.back());
    }
    if (prob.delta_rad.empty()) {
        *out_max_phase_deg = 0.0;
        *out_rms_phase_deg = 0.0;
        return true;
    }

    // Try compact Schur topologies first, then Cookbook AP2 pair for low/midband dispersive mismatches.
    struct Topo {
        std::vector<int> a, b;
        bool is_cb2 = false;
    };
    const std::vector<Topo> topos = {
        {{AP_PARAM_S1}, {AP_PARAM_S1}, false},
        {{AP_PARAM_S2}, {AP_PARAM_S2}, false},
        {{AP_PARAM_S1, AP_PARAM_S2}, {AP_PARAM_S1, AP_PARAM_S2}, false},
        {{AP_PARAM_S2, AP_PARAM_S2}, {AP_PARAM_S2, AP_PARAM_S2}, false},
        {{AP_PARAM_CB2}, {AP_PARAM_CB2}, true},
    };

    // The Cookbook pair's seed frequency: where the two channels' phases differ most, held within 10 Hz to 0.45 fs
    // (1 kHz if no point is weighted); the Schur topologies start at (0, 0), a section with its poles at the origin,
    // a pure delay. These seeds, the list of topologies and the budget of 200 evaluations are design choices.
    double f_seed = 1000.0;
    {
        double best_d = -1.0;
        size_t j = 0;
        for (size_t i = 0; i < f.size(); ++i) {
            if (!(weight[i] > 0.0)) continue;
            const double d = std::fabs(cal_wrap_deg(prob.delta_rad[j] * (180.0 / kPi)));
            if (d > best_d) {
                best_d = d;
                f_seed = f[i];
            }
            ++j;
        }
        f_seed = std::max(10.0, std::min(0.45 * fs, f_seed));
    }

    double best_max = 1e9, best_rms = 1e9;
    std::vector<double> best_x;
    Topo best_t;
    for (const auto& t : topos) {
        if (static_cast<int>(t.a.size()) > max_ap_a || static_cast<int>(t.b.size()) > max_ap_b) continue;
        ApPairProblem p = prob;
        p.pka = t.a;
        p.pkb = t.b;
        std::vector<double> lo, hi;
        for (int pk : t.a) ap_section_bounds(pk, fs, &lo, &hi);
        for (int pk : t.b) ap_section_bounds(pk, fs, &lo, &hi);
        std::vector<double> x0(lo.size(), 0.0);
        if (t.is_cb2 && x0.size() == 4) {
            x0[0] = std::log10(f_seed);
            x0[1] = std::log10(0.707);
            x0[2] = std::log10(f_seed);
            x0[3] = std::log10(0.707);
        }
        LsqResult lres;
        std::vector<double> xf = lsq_trf(ap_pair_cb, &p, x0, lo, hi, 200, &lres) ? lres.x : x0;
        double md = 0.0, rd = 0.0;
        ap_pair_eval(p, xf, nullptr, &md, &rd);
        if (md < best_max) {
            best_max = md;
            best_rms = rd;
            best_x = std::move(xf);
            best_t = t;
        }
        if (best_max <= phase_tol_deg) break;
    }

    size_t off = 0;
    for (int pk : best_t.a) {
        int bq_kind = CAL_BQ_ALLPASS;
        out_ap_a->push_back(ap_param_to_biquad(pk, best_x.data() + off, fs, &bq_kind));
        out_kinds_a->push_back(bq_kind);
        off += static_cast<size_t>(ap_param_count(pk));
    }
    for (int pk : best_t.b) {
        int bq_kind = CAL_BQ_ALLPASS;
        out_ap_b->push_back(ap_param_to_biquad(pk, best_x.data() + off, fs, &bq_kind));
        out_kinds_b->push_back(bq_kind);
        off += static_cast<size_t>(ap_param_count(pk));
    }
    *out_max_phase_deg = best_max;
    *out_rms_phase_deg = best_rms;
    return true;
}

bool cal_design_equaliser(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                          const std::string& range_rule, double boost_limit_db, double tolerance_db, int max_sections,
                          int grid_points, CalEqualiserDesign* out, std::string* err) {
    return cal_design_equaliser_ex(points, fs, f_cal, range_rule, boost_limit_db, tolerance_db, max_sections,
                                   grid_points, CalPhaseDesignOptions{}, out, err);
}

bool cal_design_equaliser_ex(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                             const std::string& range_rule, double boost_limit_db, double tolerance_db,
                             int max_sections, int grid_points, const CalPhaseDesignOptions& opts,
                             CalEqualiserDesign* out, std::string* err) {
    if (points.size() < 2 || !(fs > 0.0)) {
        if (err) *err = "invalid curve or sample rate";
        return false;
    }
    const std::string mode = opts.mode.empty() ? std::string("gain") : opts.mode;
    const bool do_mag = (mode != "phase");
    const bool do_phase = (mode == "gain_phase" || mode == "phase");

    // The fit's grid: grid_points frequencies (160 by default, cal_design_equaliser's callers and the Python port)
    // spaced logarithmically from 10 Hz to 0.45 fs (frontend/scm_client/calibration.py, design_equaliser: "on a
    // log-frequency grid from 10 Hz to 0.45 fs"); the two ends are design choices.
    const std::vector<double> f = np_geomspace(10.0, 0.45 * fs, grid_points);
    const std::vector<double> t = cal_target_db(points, f, f_cal, range_rule, boost_limit_db);
    const double p_lo = points.front().freq_hz;
    const double p_hi = points.back().freq_hz;
    std::vector<bool> inside(f.size());
    bool any_inside = false;
    for (size_t i = 0; i < f.size(); ++i) {
        inside[i] = (f[i] >= p_lo && f[i] <= p_hi);
        if (inside[i]) any_inside = true;
    }

    *out = CalEqualiserDesign{};
    out->f = f;
    out->target_db = t;

    std::vector<Biquad> sos_mag;
    std::vector<int> kinds_mag;
    if (do_mag) {
        // Two sections are held back for the all-pass stage, except for a reference that matches itself.
        // (Plan Section 130.3 describes the self-matching reference. Two sections, and holding them back only when at
        // least six are available, so that the gain fit keeps four or more, are design choices.)
        const bool hold_back = do_phase && !opts.ref_is_self && max_sections >= 6;
        const int mag_cap = hold_back ? max_sections - 2 : max_sections;
        CalEqualiserDesign stage1;
        if (mag_cap < 2) {
            if (err) *err = "no sections left for the equaliser";
            return false;
        }
        // Run existing magnitude fit using the existing solver logic.
        // Weight 1 inside the curve's range and 0.3 outside it, where "the target is a rule, not data"
        // (frontend/scm_client/calibration.py, design_equaliser; plan Section 29.8: outside the range the target "is
        // fitted with a lower weight and not counted"); 0.3 is a design choice.
        std::vector<double> weight(f.size());
        for (size_t i = 0; i < f.size(); ++i) weight[i] = inside[i] ? 1.0 : 0.3;

        EqProblem prob;
        prob.fs = fs;
        prob.target = t;
        prob.weight = weight;
        prob.has_boost_limit = std::isfinite(boost_limit_db);
        prob.boost_limit_db = boost_limit_db;
        prob.e1.resize(f.size() + 1);
        prob.e2.resize(f.size() + 1);
        for (size_t i = 0; i < f.size(); ++i) {
            const double ang = -2.0 * kPi * f[i] / fs;
            prob.e1[i] = {std::cos(ang), std::sin(ang)};
            prob.e2[i] = prob.e1[i] * prob.e1[i];
        }
        {
            const double ang = -2.0 * kPi * f_cal / fs;
            prob.e1[f.size()] = {std::cos(ang), std::sin(ang)};
            prob.e2[f.size()] = prob.e1[f.size()] * prob.e1[f.size()];
        }

        // Each section's parameters (log10 f0, gain in dB, log10 Q) bounded to f0 from 10 Hz to 0.49 fs, gain within
        // +-30 dB and Q from 0.2 to 20 (frontend/scm_client/calibration.py, design_equaliser, bounds); design choices.
        // f0 is fitted in log10 so that a step means the same ratio at 20 Hz as at 20 kHz, Q likewise.
        const double lo_f = std::log10(10.0), hi_f = std::log10(0.49 * fs);
        const double lo_q = std::log10(0.2), hi_q = std::log10(20.0);
        auto make_bounds = [&](size_t nsec, std::vector<double>* lo, std::vector<double>* hi) {
            lo->resize(3 * nsec);
            hi->resize(3 * nsec);
            for (size_t s = 0; s < nsec; ++s) {
                (*lo)[3 * s] = lo_f;
                (*lo)[3 * s + 1] = -30.0;
                (*lo)[3 * s + 2] = lo_q;
                (*hi)[3 * s] = hi_f;
                (*hi)[3 * s + 1] = 30.0;
                (*hi)[3 * s + 2] = hi_q;
            }
        };
        auto worst_error = [&](const std::vector<double>& p, std::vector<double>* err_vec) -> double {
            std::vector<double> rdb;
            eq_eval_realised(prob, p, &rdb);
            err_vec->resize(rdb.size());
            double wmax = 0.0;
            for (size_t i = 0; i < rdb.size(); ++i) {
                (*err_vec)[i] = rdb[i] - t[i];
                if (!any_inside || inside[i]) wmax = std::max(wmax, std::fabs((*err_vec)[i]));
            }
            return wmax;
        };

        // The start: a low shelf at the curve's lowest point (at least 20 Hz) and a high shelf at its highest (at most
        // 0.4 fs), each with the target's end value (held within +-29 dB, inside the +-30 dB bounds) and Q = 0.707,
        // about 1/sqrt(2); fitted with at most 200 evaluations. Then peaking sections are added one at a time at the
        // grid point of largest weighted error, started with the gain that cancels that error and Q = 2, fitted alone
        // (60 evaluations) and then with all sections together (40), while the largest error inside the range exceeds
        // the tolerance and sections remain (the Python docstring: "Each new section is fitted alone first, then all
        // sections together with a short budget"). These numbers are design choices of the Python port.
        prob.kinds = {CAL_BQ_LOW_SHELF, CAL_BQ_HIGH_SHELF};
        std::vector<double> p = {
            std::log10(std::max(p_lo, 20.0)), std::max(-29.0, std::min(29.0, t.front())), std::log10(0.707),
            std::log10(std::min(p_hi, 0.4 * fs)), std::max(-29.0, std::min(29.0, t.back())), std::log10(0.707),
        };
        std::vector<double> lo, hi;
        make_bounds(2, &lo, &hi);
        p = eq_fit(prob, p, lo, hi, 200);
        std::vector<double> evec;
        double worst = worst_error(p, &evec);
        while (worst > tolerance_db && static_cast<int>(prob.kinds.size()) < mag_cap) {
            size_t best_k = 0;
            double best_we = -1.0;
            for (size_t i = 0; i < evec.size(); ++i) {
                const double we = std::fabs(evec[i]) * weight[i];
                if (we > best_we) {
                    best_we = we;
                    best_k = i;
                }
            }
            std::vector<double> lo1, hi1;
            make_bounds(1, &lo1, &hi1);
            std::vector<double> p_new = {
                std::max(lo1[0], std::min(hi1[0], std::log10(f[best_k]))),
                std::max(lo1[1], std::min(hi1[1], -evec[best_k])),
                std::max(lo1[2], std::min(hi1[2], std::log10(2.0))),
            };
            prob.kinds.push_back(CAL_BQ_PEAK);
            prob.fixed = p;
            p_new = eq_fit(prob, p_new, lo1, hi1, 60);
            prob.fixed.clear();
            p.insert(p.end(), p_new.begin(), p_new.end());
            make_bounds(prob.kinds.size(), &lo, &hi);
            p = eq_fit(prob, p, lo, hi, 40);
            worst = worst_error(p, &evec);
        }

        const size_t nsec = prob.kinds.size();
        sos_mag.resize(nsec);
        for (size_t s = 0; s < nsec; ++s) {
            sos_mag[s] = cal_biquad(prob.kinds[s], std::pow(10.0, p[3 * s]), p[3 * s + 1], std::pow(10.0, p[3 * s + 2]),
                                    fs);
        }
        // Scale the first section's numerator so that the cascade is exactly 0 dB at f_cal, "so the factors and
        // offsets measured there hold" (frontend/scm_client/calibration.py, design_equaliser; plan Eq. 80).
        std::complex<double> h_cal(1.0, 0.0);
        cal_response(sos_mag, &f_cal, 1, fs, &h_cal);
        const double g_cal = std::abs(h_cal);
        if (g_cal > 0.0 && !sos_mag.empty()) {
            sos_mag[0].c[0] /= g_cal;
            sos_mag[0].c[1] /= g_cal;
            sos_mag[0].c[2] /= g_cal;
        }
        kinds_mag = std::move(prob.kinds);
    }

    std::vector<Biquad> sos_ap;
    std::vector<int> kinds_ap;
    if (do_phase) {
        const std::vector<double> phi_c = cal_curve_unwrapped_rad_at(points, f);
        if (phi_c.empty()) {
            if (!do_mag) {
                if (err) *err = "the calibration curve has no phase";
                return false;
            }
        } else if (opts.ref_is_self) {
            // The target is the curve's own phase with the gain sections' phase, phi_c + arg H_mag, so the residual
            // is zero by construction: no all-pass section and no added delay. The equaliser's phase target is then
            // (phi_c + arg H_mag) - phi_c = arg H_mag, which the gain sections already give.
            std::vector<std::complex<double>> hm(f.size(), {1.0, 0.0});
            if (!sos_mag.empty()) cal_response(sos_mag, f.data(), f.size(), fs, hm.data());
            out->added_delay_samples = 0.0;
            out->max_phase_deg = 0.0;
            out->rms_phase_deg = 0.0;
            out->target_deg.resize(f.size());
            for (size_t i = 0; i < f.size(); ++i) out->target_deg[i] = cal_wrap_deg(std::arg(hm[i]) * (180.0 / kPi));
        } else {
            const int ap_budget = std::max(0, max_sections - static_cast<int>(sos_mag.size()));
            // Fit Stage 2 on a dense in-band grid reaching [max(10, p_lo), min(0.45*fs, p_hi)] cleanly.
            const double fp_lo = std::max(10.0, p_lo);
            const double fp_hi = std::min(0.45 * fs, p_hi);
            if (!(fp_hi > fp_lo)) {
                if (err) *err = "the phase curve is outside the fitting range";
                return false;
            }
            // at least 120 points (a design choice), logarithmically spaced
            const std::vector<double> fp = np_geomspace(fp_lo, fp_hi, std::max(grid_points, 120));
            const std::vector<double> phi_cp = cal_curve_unwrapped_rad_at(points, fp);
            std::vector<std::complex<double>> hm(fp.size(), {1.0, 0.0});
            if (!sos_mag.empty()) cal_response(sos_mag, fp.data(), fp.size(), fs, hm.data());
            std::vector<double> hm_arg(fp.size());
            for (size_t i = 0; i < fp.size(); ++i) hm_arg[i] = std::arg(hm[i]);
            hm_arg = np_unwrap(hm_arg);
            std::vector<double> phi_res(fp.size());
            for (size_t i = 0; i < fp.size(); ++i) phi_res[i] = phi_cp[i] + hm_arg[i];

            std::vector<double> phi_ref(fp.size(), 0.0);
            if (opts.phase_ref == "match" && opts.ref_points && !opts.ref_points->empty()) {
                std::vector<double> ref_c = cal_curve_unwrapped_rad_at(*opts.ref_points, fp);
                if (!ref_c.empty()) {
                    std::vector<std::complex<double>> href(fp.size(), {1.0, 0.0});
                    if (opts.ref_sos_mag && !opts.ref_sos_mag->empty()) {
                        cal_response(*opts.ref_sos_mag, fp.data(), fp.size(), fs, href.data());
                    }
                    std::vector<double> href_arg(fp.size());
                    for (size_t i = 0; i < fp.size(); ++i) href_arg[i] = std::arg(href[i]);
                    href_arg = np_unwrap(href_arg);
                    for (size_t i = 0; i < fp.size(); ++i) phi_ref[i] = ref_c[i] + href_arg[i];
                }
            }

            std::vector<double> pweight(fp.size(), 1.0);
            double d_delay = 0.0, max_p = 0.0, rms_p = 0.0;
            if (!cal_design_allpass_phase(fp, phi_res, phi_ref, pweight, fs, opts.phase_tol_deg, ap_budget,
                                          opts.fixed_common_delay_samples, &sos_ap, &kinds_ap, &d_delay, &max_p,
                                          &rms_p, err)) {
                return false;
            }
            out->added_delay_samples = d_delay;
            out->max_phase_deg = max_p;
            out->rms_phase_deg = rms_p;
            out->target_deg.resize(f.size());
            std::vector<double> phi_ref_f(f.size(), 0.0);
            if (opts.phase_ref == "match" && opts.ref_points && !opts.ref_points->empty()) {
                std::vector<double> rc_f = cal_curve_unwrapped_rad_at(*opts.ref_points, f);
                if (!rc_f.empty()) {
                    // The reference's compensated phase, as phi_ref on the fit grid: its curve with its gain sections.
                    phi_ref_f = std::move(rc_f);
                    if (opts.ref_sos_mag && !opts.ref_sos_mag->empty()) {
                        std::vector<std::complex<double>> hr(f.size(), {1.0, 0.0});
                        cal_response(*opts.ref_sos_mag, f.data(), f.size(), fs, hr.data());
                        for (size_t i = 0; i < f.size(); ++i) phi_ref_f[i] += std::arg(hr[i]);
                    }
                }
            }
            for (size_t i = 0; i < f.size(); ++i) {
                const double wn = 2.0 * kPi * f[i] / fs;
                out->target_deg[i] = cal_wrap_deg((phi_ref_f[i] - d_delay * wn - phi_c[i]) * (180.0 / kPi));
            }
        }
    }

    out->mag_sections = static_cast<int>(sos_mag.size());
    out->ap_sections = static_cast<int>(sos_ap.size());
    out->sos = std::move(sos_mag);
    out->sos.insert(out->sos.end(), sos_ap.begin(), sos_ap.end());
    out->kinds = std::move(kinds_mag);
    out->kinds.insert(out->kinds.end(), kinds_ap.begin(), kinds_ap.end());

    std::vector<std::complex<double>> hf(f.size(), {1.0, 0.0});
    if (!out->sos.empty()) cal_response(out->sos, f.data(), f.size(), fs, hf.data());
    out->realised_db.resize(f.size());
    out->realised_deg.resize(f.size());
    double max_err = 0.0;
    for (size_t i = 0; i < f.size(); ++i) {
        // |H| floored at 1e-300 only to keep the logarithm finite (a guard)
        out->realised_db[i] = 20.0 * std::log10(std::max(std::abs(hf[i]), 1e-300));
        out->realised_deg[i] = cal_wrap_deg(std::arg(hf[i]) * (180.0 / kPi));
        if (!any_inside || inside[i]) max_err = std::max(max_err, std::fabs(out->realised_db[i] - t[i]));
    }
    out->max_error_db = max_err;
    return true;
}
