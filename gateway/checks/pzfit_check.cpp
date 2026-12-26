// The curve fit of poles and zeros (pz_fit.h) against Python: notes/framework/scripts_archive/pz_fit/pzfit_reference.py
// runs the same algorithm and writes gateway/checks/data/pzfit_reference.json (framework_plan.md, Section 111).
//
//   1. the eigenvalues of test matrices against numpy's (LAPACK's dgeev), each matched to the nearest;
//   2. the reweighted orthonormal fit of responses A, B, C and E at their own orders: poles, zeros and gain;
//   3. the whole fit for a series of settings: the climb's orders, the outcome and the cancellation exactly; each
//      step's score, chi2/nu and the error-to-signal level; the fitted response against Python's, in units of each
//      point's noise; the poles and zeros within a decade of the region;
//   4. the rules of the interface: Max Order refused without noise, the table's 20 roots with fixed ones, the compact
//      form of pairs;
//   5. the request and the reply of the FRA page's message (fra_fit.h): a request read, the reply's fields and its
//      fitted response, the refusals named by their fields, a fit stopped by its caller.
//
// The two implementations round differently at every operation. With the refinement's analytic Jacobian (the same
// formula on both sides) their paths agree to about 1e-14 in most fits, but where the objective is flat, in a fit with
// nearly cancelling pairs or one stopped at its evaluations, a difference in the last place grows; both stop at the
// same minimum of Eq. 454, where the fitted response is flat in the parameters. The tolerances are therefore on
// what the fit is for: the response within 1 % of each point's noise, chi2/nu within 1e-4 of itself, the roots that
// the data determine (those within a decade of the region) within 1e-4 of their modulus, the climb's decisions
// exactly. Roots outside that decade are printed as information. A fit at an order too low, or one with pairs that
// nearly cancel, has a long flat valley in which the refinement may stop at its 100 evaluations, and there the two
// paths stop at different places: each step's score is therefore checked against 5 % of the scatter of chi2/nu
// itself, sqrt(2 / nu), the test's own resolution.
//
// Every check prints ok or FAIL, its name, value, reference, error and tolerance; the count failed comes last.
// "pzfit_check --quick" leaves out the fits that took Python more than 5 s (the 20-pole climb), for debug builds.
// "pzfit_check --reply REQUEST OUT" answers a page's request file as the gateway does (below, reply_mode).
#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "fra_fit.h"
#include "json.h"
#include "pz_fit.h"

namespace {

typedef std::complex<double> cplx;

constexpr double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
const double kInf = std::numeric_limits<double>::infinity();

constexpr double kEigTol = 1e-10;      // eigenvalues: of the largest modulus
constexpr double kLinRootTol = 1e-6;   // the reweighted fit's roots within a decade of the region: of the modulus
constexpr double kLinGainTol = 1e-6;   // its gain: relative
constexpr double kModelTol = 0.01;     // the fitted response: of each point's noise
constexpr double kChiTol = 1e-4;       // chi2/nu, relative
constexpr double kScoreFrac = 0.05;    // each step's score, relative, as a part of sqrt(2 / nu) (see the head)
constexpr double kEsTol = 1e-3;        // the error-to-signal level, dB
constexpr double kRootTol = 1e-4;      // the fit's roots within a decade of the region: of the modulus
constexpr double kGainTol = 1e-4;      // the gain, relative
constexpr double kDelayTol = 1e-9;     // a fitted delay, seconds

int g_count = 0;
int g_failed = 0;

void report(bool ok, const std::string& name, const std::string& val, const std::string& ref, double err, double tol) {
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("%-4s %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok" : "FAIL", name.c_str(),
                val.c_str(), ref.c_str(), err, tol);
}

bool check_true(const std::string& name, bool v, const std::string& what) {
    report(v, name, v ? "true" : ("false (" + what + ")"), "true", v ? 0.0 : 1.0, 0.0);
    return v;
}

bool check_num(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r);
    const bool ok = std::isfinite(err) && err <= tol;
    char vb[64], rb[64];
    std::snprintf(vb, sizeof(vb), "%.12g", v);
    std::snprintf(rb, sizeof(rb), "%.12g", r);
    report(ok, name, vb, rb, err, tol);
    return ok;
}

bool check_rel(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r) / std::max(std::fabs(r), 1e-300);
    const bool ok = std::isfinite(err) && err <= tol;
    char vb[64], rb[64];
    std::snprintf(vb, sizeof(vb), "%.12g", v);
    std::snprintf(rb, sizeof(rb), "%.12g", r);
    report(ok, name, vb, rb, err, tol);
    return ok;
}

bool check_int(const std::string& name, int v, int r) {
    report(v == r, name, std::to_string(v), std::to_string(r), std::fabs(static_cast<double>(v - r)), 0.0);
    return v == r;
}

bool check_str(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, v, r, v == r ? 0.0 : 1.0, 0.0);
    return v == r;
}

void info(const std::string& text) { std::printf("info %s\n", text.c_str()); }

std::vector<double> arr_num(yyjson_val* a) {
    std::vector<double> out;
    if (!a || !yyjson_is_arr(a)) return out;
    for (size_t i = 0; i < yyjson_arr_size(a); ++i) {
        yyjson_val* v = yyjson_arr_get(a, i);
        out.push_back(yyjson_is_num(v) ? yyjson_get_num(v) : kNaN);
    }
    return out;
}

// A list of [re, im] pairs.
std::vector<cplx> arr_cplx(yyjson_val* a) {
    std::vector<cplx> out;
    if (!a || !yyjson_is_arr(a)) return out;
    for (size_t i = 0; i < yyjson_arr_size(a); ++i) {
        yyjson_val* e = yyjson_arr_get(a, i);
        out.push_back(cplx(yyjson_get_num(yyjson_arr_get(e, 0)), yyjson_get_num(yyjson_arr_get(e, 1))));
    }
    return out;
}

double num(yyjson_val* obj, const char* key, double def = kNaN) {
    yyjson_val* v = yyjson_obj_get(obj, key);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : def;
}

std::string str(yyjson_val* obj, const char* key, const char* def = "") {
    const char* s = yyjson_get_str(yyjson_obj_get(obj, key));
    return s ? s : def;
}

bool flag(yyjson_val* obj, const char* key) {
    yyjson_val* v = yyjson_obj_get(obj, key);
    return v && yyjson_is_bool(v) && yyjson_get_bool(v);
}

std::string fmt(const char* f, double v) {
    char b[96];
    std::snprintf(b, sizeof(b), f, v);
    return b;
}

// For each reference root, the nearest unused one of mine: the largest |difference| / |reference| over the roots
// whose modulus lies within [lo, hi] (pass 0 and infinity for all); *outside gets the largest over the others.
double match_roots(const std::vector<cplx>& mine, const std::vector<cplx>& ref, double lo, double hi,
                   double* outside) {
    std::vector<bool> used(mine.size(), false);
    double worst = 0.0;
    *outside = 0.0;
    if (mine.size() != ref.size()) return kInf;
    for (const cplx& r : ref) {
        size_t jb = mine.size();
        double db = kInf;
        for (size_t j = 0; j < mine.size(); ++j) {
            if (used[j]) continue;
            const double d = std::abs(mine[j] - r);
            if (d < db) {
                db = d;
                jb = j;
            }
        }
        if (jb == mine.size()) return kInf;
        used[jb] = true;
        const double e = db / std::max(std::abs(r), 1e-300);
        const double a = std::abs(r);
        if (a >= lo && a <= hi)
            worst = std::max(worst, e);
        else
            *outside = std::max(*outside, e);
    }
    return worst;
}

struct Case {
    std::vector<double> f, snr;
    std::vector<cplx> h;
};

Case read_case(yyjson_val* c) {
    Case out;
    out.f = arr_num(yyjson_obj_get(c, "f"));
    const std::vector<double> re = arr_num(yyjson_obj_get(c, "re")), im = arr_num(yyjson_obj_get(c, "im"));
    for (size_t i = 0; i < re.size(); ++i) out.h.push_back(cplx(re[i], im[i]));
    out.snr = arr_num(yyjson_obj_get(c, "snr_db"));
    return out;
}

PzSettings read_settings(yyjson_val* s) {
    PzSettings ps;
    ps.max_order = str(s, "mode", "max") == "max";
    ps.poles = static_cast<int>(num(s, "poles", 20));
    ps.zeros = static_cast<int>(num(s, "zeros", 20));
    ps.test = str(s, "test", "chi2") == "hp" ? PZ_TEST_HP : PZ_TEST_CHI2;
    ps.k = num(s, "k", 3.0);
    ps.s0 = num(s, "s0", 2.0);
    const std::string w = str(s, "weights", "snr");
    ps.weights = w == "uniform" ? PZ_WEIGHTS_UNIFORM : w == "relative" ? PZ_WEIGHTS_RELATIVE : PZ_WEIGHTS_SNR;
    ps.floor = num(s, "floor", 3e-3);  // the defaults of PzSettings where the reference leaves a setting out
    const std::string dm = str(s, "delay_mode", "fitted");
    ps.delay_mode = dm == "entered" ? PZ_DELAY_ENTERED : dm == "fitted" ? PZ_DELAY_FITTED : PZ_DELAY_NONE;
    ps.delay = num(s, "delay", 0.0);
    ps.f_lo = num(s, "f_lo", 0.0);
    ps.f_hi = num(s, "f_hi", kInf);
    ps.cancel = flag(s, "cancel");
    ps.stable = yyjson_obj_get(s, "stable") == nullptr || flag(s, "stable");
    ps.fixed_poles = arr_cplx(yyjson_obj_get(s, "fixed_poles"));
    ps.fixed_zeros = arr_cplx(yyjson_obj_get(s, "fixed_zeros"));
    yyjson_val* start = yyjson_obj_get(s, "start");  // a Refine: the reference keeps its start with the settings
    if (start != nullptr && yyjson_is_obj(start)) {
        ps.refine_only = true;
        ps.start_poles = arr_cplx(yyjson_obj_get(start, "poles"));
        ps.start_zeros = arr_cplx(yyjson_obj_get(start, "zeros"));
        ps.start_delay = num(start, "delay", 0.0);
    }
    return ps;
}

// ---- 1. the eigenvalues ---------------------------------------------------------------------------------------------
void check_eigenvalues(yyjson_val* list) {
    for (size_t i = 0; i < yyjson_arr_size(list); ++i) {
        yyjson_val* e = yyjson_arr_get(list, i);
        const std::string name = "eigenvalues, " + str(e, "name");
        const size_t n = static_cast<size_t>(num(e, "n"));
        const std::vector<double> a = arr_num(yyjson_obj_get(e, "a"));
        const std::vector<double> re = arr_num(yyjson_obj_get(e, "re")), im = arr_num(yyjson_obj_get(e, "im"));
        std::vector<cplx> ref, ev;
        double big = 1.0;
        for (size_t k = 0; k < re.size(); ++k) {
            ref.push_back(cplx(re[k], im[k]));
            big = std::max(big, std::abs(ref.back()));
        }
        if (!check_true(name + " converge", pz_eigenvalues(a, n, &ev), "hqr did not converge")) continue;
        check_int(name + ", count", static_cast<int>(ev.size()), static_cast<int>(ref.size()));
        double outside = 0.0;
        double worst = match_roots(ev, ref, 0.0, kInf, &outside);
        // match_roots measures relative to each value; here relative to the largest modulus
        std::vector<bool> used(ev.size(), false);
        worst = 0.0;
        for (const cplx& r : ref) {
            size_t jb = ev.size();
            double db = kInf;
            for (size_t j = 0; j < ev.size(); ++j)
                if (!used[j] && std::abs(ev[j] - r) < db) {
                    db = std::abs(ev[j] - r);
                    jb = j;
                }
            if (jb < ev.size()) used[jb] = true;
            worst = std::max(worst, db / big);
        }
        check_num(name + ", largest difference from numpy over the largest modulus", worst, 0.0, kEigTol);
    }
}

// ---- 2. the reweighted fit -----------------------------------------------------------------------------------------
void check_linear(yyjson_val* list, yyjson_val* cases) {
    for (size_t i = 0; i < yyjson_arr_size(list); ++i) {
        yyjson_val* e = yyjson_arr_get(list, i);
        const std::string cname = str(e, "case");
        const Case c = read_case(yyjson_obj_get(cases, cname.c_str()));
        const int np = static_cast<int>(num(e, "poles")), nz = static_cast<int>(num(e, "zeros"));
        const double delay = num(e, "delay");
        const std::string name = "reweighted fit, " + cname + " at " + std::to_string(np) + "/" + std::to_string(nz);
        const size_t m = c.f.size();
        std::vector<double> w(m);
        std::vector<cplx> hw(m);
        for (size_t k = 0; k < m; ++k) {
            const double sigma = std::abs(c.h[k]) * std::max(std::pow(10.0, -c.snr[k] / 20.0), 1e-15);
            w[k] = 1.0 / (sigma * sigma);
            const double ph = 2.0 * kPi * c.f[k] * delay;
            hw[k] = c.h[k] * cplx(std::cos(ph), std::sin(ph));
        }
        yyjson_val* ex = yyjson_obj_get(e, "expect");
        PzLinear lin;
        std::string err;
        const auto t0 = std::chrono::steady_clock::now();
        const bool ran = pz_linear_fit(c.f, hw, w, np, nz, &lin, &err);
        const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        if (!check_true(name + " runs", ran, err)) continue;
        const double lo = c.f.front() / 10.0, hi = c.f.back() * 10.0;
        double out_p = 0.0, out_z = 0.0;
        const double ep = match_roots(lin.poles, arr_cplx(yyjson_obj_get(ex, "poles")), lo, hi, &out_p);
        const double ez = match_roots(lin.zeros, arr_cplx(yyjson_obj_get(ex, "zeros")), lo, hi, &out_z);
        check_num(name + ", poles within a decade of the region, largest relative difference", ep, 0.0, kLinRootTol);
        check_num(name + ", zeros within a decade of the region, largest relative difference", ez, 0.0, kLinRootTol);
        check_rel(name + ", gain", lin.k, num(ex, "k"), kLinGainTol);
        info(name + ": " + std::to_string(lin.passes) + " passes (Python " +
             std::to_string(static_cast<int>(num(ex, "passes"))) + "), " + fmt("%.1f ms", ms) +
             fmt("; roots outside the decade differ by %.2e", std::max(out_p, out_z)));
    }
}

// ---- 3. the whole fit -----------------------------------------------------------------------------------------------
void check_fits(yyjson_val* list, yyjson_val* cases, bool quick) {
    for (size_t i = 0; i < yyjson_arr_size(list); ++i) {
        yyjson_val* e = yyjson_arr_get(list, i);
        const std::string name = "fit, " + str(e, "name");
        if (quick && num(e, "seconds") > 5.0) {
            info(name + ": left out (--quick)");
            continue;
        }
        const Case c = read_case(yyjson_obj_get(cases, str(e, "case").c_str()));
        const bool has_snr = flag(e, "snr");
        const PzSettings ps = read_settings(yyjson_obj_get(e, "settings"));
        yyjson_val* ex = yyjson_obj_get(e, "expect");
        const auto t0 = std::chrono::steady_clock::now();
        const PzResult r = pz_fit(c.f, c.h, has_snr ? c.snr : std::vector<double>(), ps);
        const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        if (!check_true(name + " fits", r.ok, r.error)) continue;
        check_str(name + ", outcome", r.why, str(ex, "why"));
        // the climb's orders, exactly
        yyjson_val* steps = yyjson_obj_get(ex, "steps");
        const std::vector<double> scores = arr_num(yyjson_obj_get(ex, "scores"));
        std::string seq_mine, seq_ref;
        for (const PzStep& st : r.steps)
            seq_mine += "(" + std::to_string(st.poles) + "," + std::to_string(st.zeros) + ")";
        for (size_t k = 0; k < yyjson_arr_size(steps); ++k) {
            yyjson_val* st = yyjson_arr_get(steps, k);
            seq_ref += "(" + std::to_string(static_cast<int>(yyjson_get_num(yyjson_arr_get(st, 0)))) + "," +
                       std::to_string(static_cast<int>(yyjson_get_num(yyjson_arr_get(st, 1)))) + ")";
        }
        check_str(name + ", the fits made", seq_mine, seq_ref);
        if (seq_mine == seq_ref && has_snr) {
            double worst = 0.0, worst_rel = 0.0;
            int verdicts = 0;
            for (size_t k = 0; k < r.steps.size(); ++k) {
                const int n_par = 1 + r.steps[k].poles + r.steps[k].zeros + (ps.delay_mode == PZ_DELAY_FITTED ? 1 : 0);
                const double nu = 2.0 * r.points - n_par;
                const double rel = std::fabs(r.steps[k].score - scores[k]) / std::max(scores[k], 1e-300);
                worst_rel = std::max(worst_rel, rel);
                worst = std::max(worst, rel / (kScoreFrac * std::sqrt(2.0 / nu)));
                if ((r.steps[k].score <= 1.0) != (scores[k] <= 1.0)) ++verdicts;
            }
            // a run marked loose (pzfit_reference.py) climbs through ill-conditioned fits, whose scores far above 1
            // may differ: the fits made, each step's verdict and the fit kept are judged, the scores reported
            yyjson_val* strict = yyjson_obj_get(e, "strict_steps");
            if (strict == nullptr || yyjson_get_bool(strict))
                check_num(name + ", each step's score, largest relative difference over 0.05 sqrt(2/nu)", worst, 0.0,
                          1.0);
            else
                check_int(name + ", each step's verdict, good or not, as Python's (the steps' scores not judged)",
                          verdicts, 0);
            info(name + fmt(": the steps' scores differ by %.2e relative at most", worst_rel));
        }
        check_int(name + ", free poles", r.free_poles, static_cast<int>(num(ex, "free_poles")));
        check_int(name + ", free zeros", r.free_zeros, static_cast<int>(num(ex, "free_zeros")));
        check_int(name + ", poles cancelled", r.cancelled, static_cast<int>(num(ex, "cancelled")));
        check_int(name + ", points", r.points, static_cast<int>(num(ex, "points")));
        if (has_snr || ps.floor > 0.0) check_rel(name + ", chi2/nu", r.chi2_nu, num(ex, "chi2_nu"), kChiTol);
        check_num(name + ", error-to-signal level, dB", r.es_db, num(ex, "es_db"), kEsTol);
        check_rel(name + ", gain", r.gain, num(ex, "gain"), kGainTol);
        if (ps.delay_mode == PZ_DELAY_FITTED) check_num(name + ", delay, s", r.delay, num(ex, "delay"), kDelayTol);
        // the fitted response against Python's over the region, in units of each point's noise (of |H| / 1e3 for the
        // fit without an SNR)
        const std::vector<cplx> p_ref = pz_expand(arr_cplx(yyjson_obj_get(ex, "poles")));
        const std::vector<cplx> z_ref = pz_expand(arr_cplx(yyjson_obj_get(ex, "zeros")));
        const std::vector<cplx> h_ref = pz_synth(c.f, num(ex, "gain"), num(ex, "delay"), z_ref, p_ref);
        const std::vector<cplx> h_mine = pz_synth(c.f, r.gain, r.delay, r.zeros, r.poles);
        double worst = 0.0;
        for (size_t k = 0; k < c.f.size(); ++k) {
            if (c.f[k] < r.f_lo || c.f[k] > r.f_hi) continue;
            const double sigma =
                has_snr ? std::abs(c.h[k]) * std::pow(10.0, -c.snr[k] / 20.0) : std::abs(c.h[k]) * 1e-3;
            worst = std::max(worst, std::abs(h_mine[k] - h_ref[k]) / sigma);
        }
        check_num(name + ", the fitted response against Python's, largest difference over the noise", worst, 0.0,
                  kModelTol);
        const double lo = r.f_lo / 10.0, hi = r.f_hi * 10.0;
        double out_p = 0.0, out_z = 0.0;
        const double ep = match_roots(pz_compact(r.poles), arr_cplx(yyjson_obj_get(ex, "poles")), lo, hi, &out_p);
        const double ez = match_roots(pz_compact(r.zeros), arr_cplx(yyjson_obj_get(ex, "zeros")), lo, hi, &out_z);
        check_num(name + ", poles within a decade of the region, largest relative difference", ep, 0.0, kRootTol);
        check_num(name + ", zeros within a decade of the region, largest relative difference", ez, 0.0, kRootTol);
        info(name + fmt(": %.0f ms", ms) + fmt(" (Python %.0f ms)", 1e3 * num(e, "seconds")) +
             fmt("; roots outside the decade differ by %.2e", std::max(out_p, out_z)) +
             fmt("; chi2/nu %.4f", r.chi2_nu));
    }
}

// ---- 4. the rules of the interface ----------------------------------------------------------------------------------
void check_rules(yyjson_val* cases) {
    const Case a = read_case(yyjson_obj_get(cases, "A"));
    PzSettings s;
    s.floor = 0.0;
    PzResult r = pz_fit(a.f, a.h, std::vector<double>(), s);
    check_true("rules, Max Order without an SNR and with the floor 0 is refused", !r.ok && !r.error.empty(),
               "a fit was made");
    s.floor = 0.01;
    s.poles = 4;
    s.zeros = 2;
    s.delay_mode = PZ_DELAY_ENTERED;
    s.delay = 0.25e-3;
    r = pz_fit(a.f, a.h, std::vector<double>(), s);
    check_true("rules, Max Order without an SNR runs on the floor's noise", r.ok, r.error);
    s = PzSettings();
    s.max_order = false;
    s.poles = 19;
    s.zeros = 1;
    s.fixed_poles = {cplx(-100.0, 300.0)};  // a pair: two poles
    r = pz_fit(a.f, a.h, a.snr, s);
    check_true("rules, Fixed Order with 19 free and 2 fixed poles is refused (20 at most)", !r.ok, "a fit was made");
    s.poles = 3;
    s.delay_mode = PZ_DELAY_ENTERED;
    s.delay = 0.25e-3;
    r = pz_fit(a.f, a.h, a.snr, s);
    if (check_true("rules, Fixed Order 3/1 with a fixed pair fits", r.ok, r.error)) {
        int fixed = 0;
        for (size_t k = 0; k < r.poles.size(); ++k) {
            if (!r.pole_fixed[k]) continue;
            ++fixed;
            const double e = std::min(std::abs(r.poles[k] - cplx(-100.0, 300.0)),
                                      std::abs(r.poles[k] - cplx(-100.0, -300.0)));
            check_num("rules, the fixed pole kept as entered, Hz", e, 0.0, 1e-12);
        }
        check_int("rules, the table's poles: 3 free and the fixed pair", static_cast<int>(r.poles.size()), 5);
        check_int("rules, the fixed poles flagged", fixed, 2);
    }
    // stable poles (the plan's Section 118.5, O3): A's response with 0.25 ms of advance left (its delay entered as
    // 0.5 ms), fitted with the poles free and held stable
    {
        PzSettings sv;
        sv.delay_mode = PZ_DELAY_ENTERED;
        sv.delay = 0.5e-3;
        sv.stable = false;
        const PzResult free_fit = pz_fit(a.f, a.h, a.snr, sv);
        sv.stable = true;
        const PzResult held = pz_fit(a.f, a.h, a.snr, sv);
        auto right = [](const PzResult& res) {
            int n = 0;
            for (size_t k = 0; k < res.poles.size(); ++k)
                if (!res.pole_fixed[k] && res.poles[k].real() > 0.0) ++n;
            return n;
        };
        if (check_true("rules, the advanced response fits with the poles free and held stable", free_fit.ok && held.ok,
                       free_fit.ok ? held.error : free_fit.error)) {
            info(fmt("rules, the poles free: %.0f of the table's poles in the right half-plane", right(free_fit)));
            check_int("rules, the poles held stable: none in the right half-plane", right(held), 0);
        }
    }
    const std::vector<cplx> full = {cplx(-1.0, 2.0), cplx(-3.0, 0.0), cplx(-1.0, -2.0), cplx(-0.5, 0.0)};
    const std::vector<cplx> comp = pz_compact(full);
    const std::vector<cplx> back = pz_expand(comp);
    check_int("rules, compact form: two real roots and one pair", static_cast<int>(comp.size()), 3);
    double outside = 0.0;
    check_num("rules, compact and expanded again", match_roots(back, full, 0.0, kInf, &outside), 0.0, 0.0);
}

// ---- 5. the request and the reply (fra_fit.h; interfaces.md, Section 13.8) ------------------------------------------
yyjson_mut_val* mut_list(yyjson_mut_doc* d, const std::vector<double>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (double x : v) yyjson_mut_arr_append(a, yyjson_mut_real(d, x));
    return a;
}

// A request as the page sends it, with the settings' JSON given as text.
std::string request_text(const Case& c, const std::string& settings, bool with_snr) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra");
    jset_str(d, o, "action", "fit");
    jset_num(d, o, "id", 7);
    std::vector<double> re, im;
    for (const cplx& v : c.h) {
        re.push_back(v.real());
        im.push_back(v.imag());
    }
    jset_val(d, o, "f", mut_list(d, c.f));
    jset_val(d, o, "re", mut_list(d, re));
    jset_val(d, o, "im", mut_list(d, im));
    if (with_snr) jset_val(d, o, "snr_db", mut_list(d, c.snr));
    std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    text.pop_back();  // the closing brace: the settings go in as given
    return text + ",\"settings\":" + settings + "}";
}

bool parse_request(const std::string& text, FraFitRequest* rq, std::string* error) {
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
    if (doc == nullptr) {
        *error = "not JSON";
        return false;
    }
    const bool ok = fra_fit_parse(yyjson_doc_get_root(doc), rq, error);
    yyjson_doc_free(doc);
    return ok;
}

void check_messages(yyjson_val* cases) {
    const Case a = read_case(yyjson_obj_get(cases, "A"));
    const std::string settings = R"({"mode":"fixed","poles":3,"zeros":1,"test":"chi2","k":3,"s0":2,"weights":"snr",)"
                                 R"("floor":0,"delay_mode":"entered","delay":0.00025,"f_lo":null,"f_hi":null,)"
                                 R"("cancel":false,"fixed_poles":[],"fixed_zeros":[]})";
    FraFitRequest rq;
    std::string error;
    const std::string text = request_text(a, settings, true);
    if (!check_true("message, a request as the page sends it is read", parse_request(text, &rq, &error), error)) return;
    info(fmt("message, the request for response A's 128 points: %.0f bytes", static_cast<double>(text.size())));
    check_int("message, its points", static_cast<int>(rq.f.size()), static_cast<int>(a.f.size()));
    check_true("message, its settings: Fixed Order 3/1, the delay entered, the region whole",
               !rq.settings.max_order && rq.settings.poles == 3 && rq.settings.zeros == 1 &&
                   rq.settings.delay_mode == PZ_DELAY_ENTERED && rq.settings.delay == 0.00025 &&
                   rq.settings.f_lo == 0.0 && std::isinf(rq.settings.f_hi),
               "read otherwise");
    check_true("message, a request without \"stable\" holds the poles stable (the default)", rq.settings.stable,
               "read as off");
    {
        FraFitRequest off;
        std::string e2;
        const std::string t_off = request_text(a, R"({"mode":"fixed","poles":3,"zeros":1,"stable":false})", true);
        check_true("message, \"stable\": false is read as off", parse_request(t_off, &off, &e2) && !off.settings.stable,
                   e2.empty() ? "read as on" : e2);
        const std::string t_bad = request_text(a, R"({"mode":"fixed","poles":3,"zeros":1,"stable":1})", true);
        check_true("message, \"stable\" other than true or false is refused", !parse_request(t_bad, &off, &e2),
                   "read");
        check_true("message, the defaults: the floor 0.003, the delay fitted, the poles stable",
                   PzSettings().floor == 3e-3 && PzSettings().delay_mode == PZ_DELAY_FITTED && PzSettings().stable,
                   "other defaults");
    }
    const PzResult r = pz_fit(rq.f, rq.h, rq.snr_db, rq.settings);
    const std::string reply = fra_fit_reply_json(rq, r);
    yyjson_doc* doc = yyjson_read(reply.data(), reply.size(), 0);
    if (check_true("message, the reply is JSON", doc != nullptr, "not JSON")) {
        yyjson_val* o = yyjson_doc_get_root(doc);
        check_str("message, the reply's type", str(o, "type"), "fra_fit");
        check_num("message, the reply's id", num(o, "id"), 7.0, 0.0);
        check_true("message, the reply says ok", flag(o, "ok"), str(o, "error"));
        check_str("message, the reply's outcome", str(o, "why"), "fixed");
        check_int("message, the poles as the table gives them: the real pole and the pair",
                  static_cast<int>(yyjson_arr_size(yyjson_obj_get(o, "poles"))), 2);
        check_int("message, a fixed flag for each", static_cast<int>(yyjson_arr_size(yyjson_obj_get(o, "pole_fixed"))),
                  2);
        check_int("message, the zeros", static_cast<int>(yyjson_arr_size(yyjson_obj_get(o, "zeros"))), 1);
        check_int("message, the steps", static_cast<int>(yyjson_arr_size(yyjson_obj_get(o, "steps"))), 1);
        yyjson_val* synth = yyjson_obj_get(o, "synth");
        const std::vector<double> sre = arr_num(yyjson_obj_get(synth, "re"));
        const std::vector<double> sim = arr_num(yyjson_obj_get(synth, "im"));
        check_int("message, the fitted response at each of the request's frequencies", static_cast<int>(sre.size()),
                  static_cast<int>(a.f.size()));
        const std::vector<cplx> h = pz_synth(a.f, r.gain, r.delay, r.zeros, r.poles);
        double worst = 0.0;
        for (size_t k = 0; k < h.size() && k < sre.size(); ++k)
            worst = std::max(worst, std::abs(cplx(sre[k], sim[k]) - h[k]) / std::abs(h[k]));
        check_num("message, the fitted response as written, largest relative difference", worst, 0.0, 1e-15);
        yyjson_val* st = yyjson_obj_get(o, "settings");
        check_str("message, the settings echoed (mode)", str(st, "mode"), "fixed");
        check_true("message, the settings echoed (the region's ends null)",
                   yyjson_is_null(yyjson_obj_get(st, "f_lo")) && yyjson_is_null(yyjson_obj_get(st, "f_hi")),
                   "not null");
        yyjson_doc_free(doc);
    }
    // refusals, each named by its field
    const struct {
        const char* what;
        std::string text;
        const char* error;
    } bad[] = {
        {"no frequencies", R"({"re":[1,2],"im":[0,0]})", "f: a list of numbers"},
        {"lists of two lengths", R"({"f":[1,2,3],"re":[1,2],"im":[0,0,0]})", "f, re and im: lists of one length"},
        {"an SNR list of another length", R"({"f":[1,2],"re":[1,2],"im":[0,0],"snr_db":[40]})",
         "snr_db: a list as long as f, or null"},
        {"21 poles", R"({"f":[1,2],"re":[1,2],"im":[0,0],"settings":{"poles":21}})",
         "settings.poles: a whole number from 0 to 20"},
        {"an unknown test", R"({"f":[1,2],"re":[1,2],"im":[0,0],"settings":{"test":"x"}})",
         "settings.test: one of chi2, hp"},
        {"a fixed root not a pair", R"({"f":[1,2],"re":[1,2],"im":[0,0],"settings":{"fixed_poles":[[1]]}})",
         "settings.fixed_poles: each root a pair [real, imaginary] of finite numbers in Hz"},
        {"the region's ends crossed", R"({"f":[1,2],"re":[1,2],"im":[0,0],"settings":{"f_lo":100,"f_hi":10}})",
         "settings: f_lo below f_hi"},
        {"a start that is no object", R"({"f":[1,2],"re":[1,2],"im":[0,0],"start":[1]})",
         "start: an object {poles, zeros, delay}"},
        {"a start's root not a pair", R"({"f":[1,2],"re":[1,2],"im":[0,0],"start":{"poles":[[-1,2,3]]}})",
         "start.poles: each root a pair [real, imaginary] of finite numbers in Hz"},
    };
    for (const auto& b : bad) {
        FraFitRequest q;
        std::string e;
        const bool ok = parse_request(b.text, &q, &e);
        check_str(std::string("message, refused: ") + b.what, ok ? "taken" : e, b.error);
    }
    // a Refine: the table's free roots read as the start, the fit then refines them alone
    {
        FraFitRequest q;
        std::string e;
        const std::string refine = text.substr(0, text.size() - 1) +
                                   R"(,"start":{"poles":[[-20,0],[-100,995]],"zeros":[[0.1,0]],"delay":0.00025}})";
        if (check_true("message, a request with a start is read", parse_request(refine, &q, &e), e)) {
            check_true("message, the start read: refine only, two poles listed, one zero, its delay",
                       q.settings.refine_only && q.settings.start_poles.size() == 2 &&
                           q.settings.start_zeros.size() == 1 && q.settings.start_delay == 0.00025,
                       "read otherwise");
            const PzResult rr = pz_fit(q.f, q.h, q.snr_db, q.settings);
            check_str("message, a Refine's outcome", rr.ok ? rr.why : rr.error, "refined");
            check_int("message, a Refine makes one fit, at the start's orders (3 poles)",
                      rr.ok ? rr.steps.size() == 1 ? rr.steps[0].poles : -1 : -1, 3);
        }
    }
    // a fit stopped by its caller
    PzSettings s;
    s.delay_mode = PZ_DELAY_ENTERED;
    s.delay = 0.25e-3;
    int calls = 0;
    const PzResult stopped = pz_fit(a.f, a.h, a.snr, s, [&](const PzStep&) { return ++calls < 2; });
    check_true("message, a fit stopped after its second step ends without a result, \"cancelled\"",
               !stopped.ok && stopped.error == "cancelled" && calls == 2, stopped.error);
}

}  // namespace

// "pzfit_check --reply REQUEST OUT": the gateway's answer to a page's request without the gateway, for the page's
// rendered check (scripts_archive/pz_fit/pzfit_dialog_render.py): the request read (fra_fit_parse), fitted (pz_fit) and
// the reply written (fra_fit_reply_json), as fra_fit.cpp's task does.
int reply_mode(const char* in_path, const char* out_path) {
    std::ifstream ifs(in_path, std::ios::binary);
    std::ostringstream ss;
    ss << ifs.rdbuf();
    const std::string text = ss.str();
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
    if (doc == nullptr) {
        std::fprintf(stderr, "Invalid JSON in %s\n", in_path);
        return 1;
    }
    FraFitRequest rq;
    std::string error;
    const std::string reply = fra_fit_parse(yyjson_doc_get_root(doc), &rq, &error)
                                  ? fra_fit_reply_json(rq, pz_fit(rq.f, rq.h, rq.snr_db, rq.settings))
                                  : fra_fit_error_json(rq, error);
    yyjson_doc_free(doc);
    std::ofstream ofs(out_path, std::ios::binary);
    ofs << reply;
    return ofs ? 0 : 1;
}

int main(int argc, char** argv) {
    if (argc == 4 && std::string(argv[1]) == "--reply") return reply_mode(argv[2], argv[3]);
    const bool quick = argc > 1 && std::string(argv[1]) == "--quick";
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/pzfit_reference.json";
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) {
        std::fprintf(stderr, "Cannot open %s\n", path.c_str());
        return 1;
    }
    std::ostringstream ss;
    ss << ifs.rdbuf();
    const std::string text = ss.str();
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
    if (!doc) {
        std::fprintf(stderr, "Invalid JSON in %s\n", path.c_str());
        return 1;
    }
    yyjson_val* root = yyjson_doc_get_root(doc);
    yyjson_val* cases = yyjson_obj_get(root, "cases");
    check_eigenvalues(yyjson_obj_get(root, "eig"));
    check_linear(yyjson_obj_get(root, "linear"), cases);
    check_fits(yyjson_obj_get(root, "fits"), cases, quick);
    check_rules(cases);
    check_messages(cases);

    // 6. Continuous-time impulse and step responses (pz_time_response).
    {
        // 1st-order RC low-pass: fc = 1000 Hz, p = -1000 Hz, K = 1000 => H(0) = 1.
        const double fc = 1000.0, wc = 2.0 * kPi * fc;
        const PzTimeResult rc = pz_time_response(fc, 0.0, {}, {cplx(-fc, 0.0)}, -0.001, 0.005, 601);
        check_true("time RC: ok", rc.ok, rc.error);
        check_num("time RC: steady_state", rc.steady_state, 1.0, 1e-12);
        check_num("time RC: h(0+) = wc", rc.impulse[100], wc, 1e-6);
        check_num("time RC: h(1 ms)", rc.impulse[200], wc * std::exp(-wc * 0.001), 1e-6);
        check_num("time RC: s(1 ms)", rc.step[200], 1.0 - std::exp(-wc * 0.001), 1e-10);
        check_num("time RC: rise_ms = ln(9)/wc", rc.step_rise_ms, std::log(9.0) / wc * 1000.0, 1e-3);
        check_num("time RC: overshoot 0%", rc.step_overshoot_pct, 0.0, 1e-9);
        check_num("time RC: causal s(-0.5 ms) = 0", rc.step[50], 0.0, 0.0);

        // 2nd-order underdamped RLC: f0 = 1000 Hz, zeta = 0.25 => overshoot exp(-pi*zeta/sqrt(1-zeta^2)).
        const double zeta = 0.25, f0 = 1000.0;
        const double re_p = -zeta * f0, im_p = f0 * std::sqrt(1.0 - zeta * zeta);
        const PzTimeResult rlc =
            pz_time_response(f0 * f0, 0.0, {}, {cplx(re_p, im_p), cplx(re_p, -im_p)}, 0.0, 0.01, 2001);
        check_true("time RLC: ok", rlc.ok, rlc.error);
        const double expected_os = std::exp(-kPi * zeta / std::sqrt(1.0 - zeta * zeta)) * 100.0;
        check_num("time RLC: overshoot %", rlc.step_overshoot_pct, expected_os, 0.05);

        // 2nd-order repeated real pole: p = -1000, -1000 Hz => h(t) = wc^2 * t * exp(-wc*t), s(t) = 1 - (1+wc*t)exp(-wc*t).
        const PzTimeResult rep =
            pz_time_response(fc * fc, 0.0, {}, {cplx(-fc, 0.0), cplx(-fc, 0.0)}, 0.0, 0.005, 501);
        check_true("time repeated poles: ok", rep.ok, rep.error);
        const double t1 = 0.0005;  // index 50
        check_num("time repeated poles: h(0.5 ms)", rep.impulse[50], wc * wc * t1 * std::exp(-wc * t1), 1e-4);
        check_num("time repeated poles: s(0.5 ms)", rep.step[50], 1.0 - (1.0 + wc * t1) * std::exp(-wc * t1), 1e-8);

        // Biproper high-pass: z = 0, p = -1000 Hz, K = 1 => s(t) = exp(-wc*t), has_delta = true.
        const PzTimeResult hp = pz_time_response(1.0, 0.0, {cplx(0.0, 0.0)}, {cplx(-fc, 0.0)}, 0.0, 0.005, 501);
        check_true("time biproper HP: ok", hp.ok, hp.error);
        check_true("time biproper HP: has_delta", hp.has_delta, "expected delta");
        check_num("time biproper HP: s(0+)", hp.step[0], 1.0, 1e-12);
        check_num("time biproper HP: s(1 ms)", hp.step[100], std::exp(-wc * 0.001), 1e-10);

        // Pure delay: 2 ms shift on RC low-pass.
        const PzTimeResult del = pz_time_response(fc, 0.002, {}, {cplx(-fc, 0.0)}, 0.0, 0.005, 501);
        check_true("time delayed RC: ok", del.ok, del.error);
        check_num("time delayed RC: s(1 ms) = 0", del.step[100], 0.0, 0.0);
        check_num("time delayed RC: s(3 ms) = 1 - exp(-wc*1ms)", del.step[300], 1.0 - std::exp(-wc * 0.001), 1e-10);

        // Refusals: improper (Z > P) and unstable (Re(p) > 0).
        const PzTimeResult imp = pz_time_response(1.0, 0.0, {cplx(-100.0, 0.0)}, {}, 0.0, 0.01, 101);
        check_true("time improper refused", !imp.ok, "should fail");
        const PzTimeResult unst = pz_time_response(1.0, 0.0, {}, {cplx(10.0, 0.0)}, 0.0, 0.01, 101);
        check_true("time unstable refused", !unst.ok, "should fail");
    }

    yyjson_doc_free(doc);
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed == 0 ? 0 : 1;
}
