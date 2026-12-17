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

}  // namespace

// ---- conversions ----------------------------------------------------------------------------------------------------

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
    if (points.empty()) return {};
    for (const auto& p : points)
        if (!p.has_phase || !std::isfinite(p.phase_deg)) return {};
    std::vector<double> fp(points.size()), pp(points.size()), lf(f.size());
    for (size_t i = 0; i < points.size(); ++i) {
        fp[i] = std::log10(points[i].freq_hz);
        if (i == 0) {
            pp[i] = points[i].phase_deg;
        } else {  // the step to the next point taken as the shortest way round, so a wrapped phase is unwrapped
            double step = points[i].phase_deg - points[i - 1].phase_deg;
            step -= 360.0 * std::round(step / 360.0);
            pp[i] = pp[i - 1] + step;
        }
    }
    for (size_t i = 0; i < f.size(); ++i) lf[i] = std::log10(f[i]);
    std::vector<double> out = np_interp(lf, fp, pp);
    for (double& v : out) v = cal_wrap_deg(v);
    return out;
}

std::vector<double> cal_target_db(const std::vector<CalCurvePoint>& points, const std::vector<double>& f, double f_cal,
                                  const std::string& range_rule, double boost_limit_db, double taper_octaves) {
    std::vector<double> at_f = cal_curve_db_at(points, f);
    const double at_cal = cal_curve_db_at(points, {f_cal})[0];
    std::vector<double> t(f.size());
    for (size_t i = 0; i < f.size(); ++i) t[i] = -(at_f[i] - at_cal);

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
    return "peak";
}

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

double cal_max_pole_radius(const std::vector<Biquad>& sos) {
    double r = 0.0;
    for (const Biquad& s : sos) {
        const auto roots = poly_roots({1.0, s.c[4], s.c[5]});
        for (const auto& z : roots) r = std::max(r, std::abs(z));
    }
    return r;
}

bool cal_design_equaliser(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                          const std::string& range_rule, double boost_limit_db, double tolerance_db, int max_sections,
                          int grid_points, CalEqualiserDesign* out, std::string* err) {
    if (max_sections < 2) {
        if (err) *err = "no sections left for the equaliser";
        return false;
    }
    if (points.size() < 2 || !(fs > 0.0)) {
        if (err) *err = "invalid curve or sample rate";
        return false;
    }

    const std::vector<double> f = np_geomspace(10.0, 0.45 * fs, grid_points);
    const std::vector<double> t = cal_target_db(points, f, f_cal, range_rule, boost_limit_db);
    const double p_lo = points.front().freq_hz;
    const double p_hi = points.back().freq_hz;

    std::vector<bool> inside(f.size());
    std::vector<double> weight(f.size());
    bool any_inside = false;
    for (size_t i = 0; i < f.size(); ++i) {
        inside[i] = (f[i] >= p_lo && f[i] <= p_hi);
        if (inside[i]) any_inside = true;
        weight[i] = inside[i] ? 1.0 : 0.3;
    }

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

    const double lo_f = std::log10(10.0);
    const double hi_f = std::log10(0.49 * fs);
    const double lo_q = std::log10(0.2);
    const double hi_q = std::log10(20.0);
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
    while (worst > tolerance_db && static_cast<int>(prob.kinds.size()) < max_sections) {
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
    out->sos.resize(nsec);
    for (size_t s = 0; s < nsec; ++s) {
        out->sos[s] = cal_biquad(prob.kinds[s], std::pow(10.0, p[3 * s]), p[3 * s + 1], std::pow(10.0, p[3 * s + 2]), fs);
    }
    std::complex<double> h_cal(1.0, 0.0);
    cal_response(out->sos, &f_cal, 1, fs, &h_cal);
    const double g_cal = std::abs(h_cal);
    if (g_cal > 0.0) {
        out->sos[0].c[0] /= g_cal;
        out->sos[0].c[1] /= g_cal;
        out->sos[0].c[2] /= g_cal;
    }

    std::vector<std::complex<double>> hf(f.size());
    cal_response(out->sos, f.data(), f.size(), fs, hf.data());
    out->f = f;
    out->target_db = t;
    out->realised_db.resize(f.size());
    out->kinds = prob.kinds;
    double max_err = 0.0;
    for (size_t i = 0; i < f.size(); ++i) {
        out->realised_db[i] = 20.0 * std::log10(std::max(std::abs(hf[i]), 1e-300));
        if (!any_inside || inside[i]) max_err = std::max(max_err, std::fabs(out->realised_db[i] - t[i]));
    }
    out->max_error_db = max_err;
    return true;
}
