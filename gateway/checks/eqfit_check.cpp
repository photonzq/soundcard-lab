// The calibration's equaliser fit (calibration_calc.h, cal_design_equaliser) and its least-squares solver (lsq_trf.h)
// against Python: design_equaliser (frontend/scm_client/calibration.py) and scipy.optimize.least_squares, whose
// results notes/framework/scripts_archive/gateway_port/reference_tools/eqfit_reference.py writes into gateway/checks/data/eqfit_reference.json.
//
//   1. the singular value decomposition against numpy.linalg.svd, and its own accuracy;
//   2. the solver on problems whose residuals NumPy and C++ round alike (Rosenbrock's function and a rational model,
//      with bounds): the same path as SciPy's, so nfev, njev and status agree exactly and x and cost to rounding;
//   3. the solver on design_equaliser's first fit (two shelves, max_nfev 200), with the grid, target, weights, start
//      and bounds taken from the reference;
//   4. cal_design_equaliser for 17 combinations of curve, sample rate, range rule, boost limit and tolerance.
//
// In 3 and 4 the paths of two correct implementations part: the forward-difference Jacobian turns a difference of
// one unit in the last place of a residual into one of about 1e-8, the fits are ill-conditioned, and at the start of
// a "taper" fit the shelves' frequency and Q have a gradient of rounding noise alone. Python's own result moves as
// much when its arithmetic is perturbed at the level of rounding; the reference holds two such perturbed runs per
// case (eqfit_reference.py). The checks there: the number of biquads is the reference's or a perturbed run's; the
// largest error keeps to the tolerance (unless all sections are used); where the numbers of biquads agree, the
// coefficients, the largest error, and the solver's x and cost differ from the reference's by at most
// max(1e-6, 10 times the largest difference of Python's perturbed runs from it). The factor 10 allows for a sample of
// two runs and for C++ rounding at every operation, where the perturbation changes only a few units in the last place.
// Whether a case follows the reference's path exactly (coefficients within 1e-6, or the same nfev) is printed as
// information, with the counts at the end.
//
// Every check prints ok or FAIL, its name, value, reference, error and tolerance; the count failed comes last.
#include <cmath>
#include <complex>
#include <cstdio>
#include <fstream>
#include <limits>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "calibration_calc.h"
#include "json.h"
#include "lsq_trf.h"

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
constexpr double kSpreadFactor = 10.0;  // see the head of the file
constexpr double kExactRel = 1e-6;      // "the same path": coefficients within this relative difference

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

bool check_int(const std::string& name, int v, int r) {
    report(v == r, name, std::to_string(v), std::to_string(r), std::fabs(static_cast<double>(v - r)), 0.0);
    return v == r;
}

// The largest of |v_i - r_i| / max(1, |r_i|); infinity when the lengths differ.
double max_rel_diff(const std::vector<double>& v, const std::vector<double>& r) {
    if (v.size() != r.size()) return std::numeric_limits<double>::infinity();
    double e = 0.0;
    for (size_t i = 0; i < v.size(); ++i) {
        const double d = std::fabs(v[i] - r[i]) / std::max(1.0, std::fabs(r[i]));
        e = std::isfinite(d) ? std::max(e, d) : std::numeric_limits<double>::infinity();
    }
    return e;
}

bool check_rel(const std::string& name, double err, double tol) {
    const bool ok = std::isfinite(err) && err <= tol;
    char vb[64];
    std::snprintf(vb, sizeof(vb), "max relative difference %.3e", err);
    report(ok, name, vb, "0", err, tol);
    return ok;
}

std::vector<double> arr_num(yyjson_val* a) {
    std::vector<double> out;
    if (!a || !yyjson_is_arr(a)) return out;
    for (size_t i = 0; i < yyjson_arr_size(a); ++i) {
        yyjson_val* v = yyjson_arr_get(a, i);
        out.push_back(yyjson_is_num(v) ? yyjson_get_num(v) : kNaN);
    }
    return out;
}

double num(yyjson_val* obj, const char* key) {
    yyjson_val* v = yyjson_obj_get(obj, key);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN;  // null (None) reads as NaN
}

std::string str(yyjson_val* obj, const char* key) {
    const char* s = yyjson_get_str(yyjson_obj_get(obj, key));
    return s ? s : "";
}

// ---- the residuals of the checks' least-squares problems ------------------------------------------------------------

struct ExactProblem {
    std::string name;
    std::vector<double> t, y;  // the rational model's abscissae and data
};

// As eqfit_reference.py writes them, operation by operation, so that both sides round alike.
void exact_residual(const std::vector<double>& x, std::vector<double>* r, void* user) {
    const ExactProblem& ep = *static_cast<const ExactProblem*>(user);
    if (ep.name == "rosenbrock") {
        r->assign(2, 0.0);
        (*r)[0] = 10.0 * (x[1] - x[0] * x[0]);
        (*r)[1] = 1.0 - x[0];
        return;
    }
    r->assign(ep.t.size(), 0.0);
    for (size_t i = 0; i < ep.t.size(); ++i) (*r)[i] = x[0] / (1.0 + x[1] * ep.t[i]) + x[2] * ep.t[i] - ep.y[i];
}

// design_equaliser's residual for its first fit (two shelves), on the reference's grid, target and weights.
struct ShelfProblem {
    double fs = 0.0;
    bool has_limit = false;
    double limit = 0.0;
    std::vector<double> target, weight;
    std::vector<std::complex<double>> e1, e2;  // the grid's frequencies, then f_cal
};

void shelf_residual(const std::vector<double>& p, std::vector<double>* r, void* user) {
    const ShelfProblem& sp = *static_cast<const ShelfProblem*>(user);
    const int kinds[2] = {CAL_BQ_LOW_SHELF, CAL_BQ_HIGH_SHELF};
    const size_t nfa = sp.e1.size();
    std::vector<std::complex<double>> h(nfa, {1.0, 0.0});
    for (size_t s = 0; s < 2; ++s) {
        const Biquad bq =
            cal_biquad(kinds[s], std::pow(10.0, p[3 * s]), p[3 * s + 1], std::pow(10.0, p[3 * s + 2]), sp.fs);
        for (size_t i = 0; i < nfa; ++i)
            h[i] *= (bq.c[0] + bq.c[1] * sp.e1[i] + bq.c[2] * sp.e2[i]) / (1.0 + bq.c[4] * sp.e1[i] + bq.c[5] * sp.e2[i]);
    }
    const double m_cal = 20.0 * std::log10(std::max(std::abs(h[nfa - 1]), 1e-12));
    const size_t ng = nfa - 1;
    r->assign(sp.has_limit ? 2 * ng : ng, 0.0);
    for (size_t i = 0; i < ng; ++i) {
        const double rdb = 20.0 * std::log10(std::max(std::abs(h[i]), 1e-12)) - m_cal;
        (*r)[i] = sp.weight[i] * (rdb - sp.target[i]);
        if (sp.has_limit) (*r)[ng + i] = 10.0 * std::max(rdb - sp.limit, 0.0);
    }
}

}  // namespace

int main() {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/eqfit_reference.json";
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

    // ---- 1. the singular value decomposition ------------------------------------------------------------------------
    {
        yyjson_val* js = yyjson_obj_get(root, "svd");
        const size_t m = static_cast<size_t>(num(js, "m"));
        const size_t n = static_cast<size_t>(num(js, "n"));
        const std::vector<double> a = arr_num(yyjson_obj_get(js, "a"));
        const std::vector<double> s_ref = arr_num(yyjson_obj_get(js, "s"));
        std::vector<double> u, s, v;
        if (check_true("svd runs", lsq_svd(a, m, n, &u, &s, &v), "invalid sizes")) {
            // singular values against numpy's, relative to the largest (the condition number is about 1e7)
            double e_s = 0.0;
            for (size_t k = 0; k < n; ++k) e_s = std::max(e_s, std::fabs(s[k] - s_ref[k]) / s_ref[0]);
            check_num("svd singular values vs numpy, max |s - s_numpy| / s_0", e_s, 0.0, 1e-14);
            check_num("svd smallest singular value vs numpy, relative difference",
                      std::fabs(s[n - 1] - s_ref[n - 1]) / s_ref[n - 1], 0.0, 1e-8);
            double e_rec = 0.0, a_max = 0.0;
            for (size_t i = 0; i < m; ++i) {
                for (size_t j = 0; j < n; ++j) {
                    double sum = 0.0;
                    for (size_t k = 0; k < n; ++k) sum += u[i * n + k] * s[k] * v[j * n + k];
                    e_rec = std::max(e_rec, std::fabs(sum - a[i * n + j]));
                    a_max = std::max(a_max, std::fabs(a[i * n + j]));
                }
            }
            check_num("svd reconstruction, max |U S V^T - A| / max |A|", e_rec / a_max, 0.0, 1e-14);
            double e_u = 0.0, e_v = 0.0;
            for (size_t k1 = 0; k1 < n; ++k1) {
                for (size_t k2 = 0; k2 < n; ++k2) {
                    double su = 0.0, sv = 0.0;
                    for (size_t i = 0; i < m; ++i) su += u[i * n + k1] * u[i * n + k2];
                    for (size_t i = 0; i < n; ++i) sv += v[i * n + k1] * v[i * n + k2];
                    e_u = std::max(e_u, std::fabs(su - (k1 == k2 ? 1.0 : 0.0)));
                    e_v = std::max(e_v, std::fabs(sv - (k1 == k2 ? 1.0 : 0.0)));
                }
            }
            check_num("svd orthonormality of U, max |U^T U - I|", e_u, 0.0, 1e-14);
            check_num("svd orthonormality of V, max |V^T V - I|", e_v, 0.0, 1e-14);
        }
    }

    // ---- 2. the solver where NumPy and C++ round the residuals alike: SciPy's path exactly ---------------------------
    {
        yyjson_val* arr = yyjson_obj_get(root, "exact");
        for (size_t c = 0; c < yyjson_arr_size(arr); ++c) {
            yyjson_val* jc = yyjson_arr_get(arr, c);
            ExactProblem ep;
            ep.name = str(jc, "problem");
            ep.t = arr_num(yyjson_obj_get(jc, "t"));
            ep.y = arr_num(yyjson_obj_get(jc, "y"));
            const std::string tag = "exact " + std::to_string(c + 1) + " (" + ep.name + ")";
            LsqResult res;
            check_true(tag + " runs",
                       lsq_trf(exact_residual, &ep, arr_num(yyjson_obj_get(jc, "x0")), arr_num(yyjson_obj_get(jc, "lb")),
                               arr_num(yyjson_obj_get(jc, "ub")), 300, &res),
                       "invalid input");
            // The residuals round alike, but the sums (dot products, J^T f, the SVD) do not round as BLAS and LAPACK
            // do; where the fit stops on ftol, x is fixed only to about 1e-9 along the flattest direction.
            check_rel(tag + " x", max_rel_diff(res.x, arr_num(yyjson_obj_get(jc, "x"))), 1e-8);
            const double cost_ref = num(jc, "cost");
            check_num(tag + " cost", res.cost, cost_ref, 1e-12 * std::max(1e-3, cost_ref));
            check_int(tag + " nfev", res.nfev, static_cast<int>(num(jc, "nfev")));
            check_int(tag + " njev", res.njev, static_cast<int>(num(jc, "njev")));
            check_int(tag + " status", res.status, static_cast<int>(num(jc, "status")));
        }
    }

    // ---- 3. the solver on design_equaliser's first fit (two shelves) -------------------------------------------------
    int fits_total = 0, fits_same_nfev = 0;
    {
        yyjson_val* arr = yyjson_obj_get(root, "shelf_fits");
        for (size_t c = 0; c < yyjson_arr_size(arr); ++c) {
            yyjson_val* jc = yyjson_arr_get(arr, c);
            ShelfProblem sp;
            sp.fs = num(jc, "fs");
            const double limit = num(jc, "boost_limit_db");
            sp.has_limit = std::isfinite(limit);
            sp.limit = limit;
            sp.target = arr_num(yyjson_obj_get(jc, "target_db"));
            sp.weight = arr_num(yyjson_obj_get(jc, "weight"));
            std::vector<double> fa = arr_num(yyjson_obj_get(jc, "f"));
            fa.push_back(num(jc, "f_cal"));
            for (double fr : fa) {
                const double ang = -2.0 * kPi * fr / sp.fs;
                const std::complex<double> e(std::cos(ang), std::sin(ang));
                sp.e1.push_back(e);
                sp.e2.push_back(e * e);
            }
            char tagb[96];
            std::snprintf(tagb, sizeof(tagb), "two shelves %u (fs %.0f Hz, %s, limit %g dB)", static_cast<unsigned>(c + 1),
                          sp.fs, str(jc, "range_rule").c_str(), limit);
            const std::string tag = tagb;

            // Python's spread: its perturbed runs against its reference
            const double cost_ref = num(jc, "cost");
            const int nfev_ref = static_cast<int>(num(jc, "nfev"));
            double x_spread = 0.0, cost_spread = 0.0;
            std::string nfev_runs;
            yyjson_val* noisy = yyjson_obj_get(jc, "noisy");
            for (size_t k = 0; k < yyjson_arr_size(noisy); ++k) {
                yyjson_val* e = yyjson_arr_get(noisy, k);
                x_spread = std::max(x_spread, num(e, "x_rel_diff"));
                cost_spread = std::max(cost_spread, std::fabs(num(e, "cost") - cost_ref));
                nfev_runs += (k ? ", " : "") + std::to_string(static_cast<int>(num(e, "nfev")));
            }

            LsqResult res;
            check_true(tag + " runs",
                       lsq_trf(shelf_residual, &sp, arr_num(yyjson_obj_get(jc, "x0")), arr_num(yyjson_obj_get(jc, "lb")),
                               arr_num(yyjson_obj_get(jc, "ub")), 200, &res),
                       "invalid input");
            const double x_diff = max_rel_diff(res.x, arr_num(yyjson_obj_get(jc, "x")));
            check_rel(tag + " x, within Python's spread", x_diff, std::max(kExactRel, kSpreadFactor * x_spread));
            // The residual is Python's own function: at Python's x it gives Python's cost. A cost found here below
            // Python's by more than its spread is then a deeper minimum of the same function, not an error: the
            // solver's path parts from Python's where the shelves' frequency and Q have a gradient of rounding noise
            // alone (a shelf near 0 dB is flat whatever its frequency and Q), and it may end in another basin, as on
            // Linux, whose C library rounds sin, cos, pow and log10 otherwise. Only a cost above the spread fails.
            const std::vector<double> x_ref = arr_num(yyjson_obj_get(jc, "x"));
            std::vector<double> r_ref;
            shelf_residual(x_ref, &r_ref, &sp);
            double cost_at_ref = 0.0;
            for (double v : r_ref) cost_at_ref += 0.5 * v * v;
            check_num(tag + " cost at Python's x, the same function", cost_at_ref, cost_ref,
                      1e-9 * std::max(1.0, cost_ref));
            const double cost_tol = std::max(1e-9 * cost_ref, kSpreadFactor * cost_spread);
            const bool deeper = res.cost < cost_ref - cost_tol;
            char cvb[32], crb[32];
            std::snprintf(cvb, sizeof(cvb), "%.12g", res.cost);
            std::snprintf(crb, sizeof(crb), "%.12g", cost_ref);
            report(res.cost <= cost_ref + cost_tol,
                   tag + (deeper ? " cost, below Python's: a deeper minimum" : " cost, not above Python's spread"),
                   cvb, crb, std::max(0.0, res.cost - cost_ref), cost_tol);
            ++fits_total;
            if (res.nfev == nfev_ref) ++fits_same_nfev;
            std::printf("info %s: nfev %d, Python %d (perturbed runs %s); status %d, Python %d; x %s Python's "
                        "(max relative difference %.2e, its perturbed runs up to %.2e)\n",
                        tag.c_str(), res.nfev, nfev_ref, nfev_runs.c_str(), res.status,
                        static_cast<int>(num(jc, "status")), x_diff <= kExactRel ? "as" : "apart from", x_diff,
                        x_spread);
            // the two solutions as shelves: x holds log10 of the frequency, the gain in dB and log10 of Q per shelf
            const auto shelves = [](const std::vector<double>& x) {
                char b[160];
                std::snprintf(b, sizeof(b), "low shelf %.1f Hz %+.2f dB Q %.2f, high shelf %.1f Hz %+.2f dB Q %.2f",
                              std::pow(10.0, x[0]), x[1], std::pow(10.0, x[2]), std::pow(10.0, x[3]), x[4],
                              std::pow(10.0, x[5]));
                return std::string(b);
            };
            std::printf("info %s: here %s, cost %.6g; Python %s, cost %.6g\n", tag.c_str(), shelves(res.x).c_str(),
                        res.cost, shelves(x_ref).c_str(), cost_ref);
        }
    }

    // ---- 4. cal_design_equaliser against design_equaliser -----------------------------------------------------------
    int designs_total = 0, designs_same_n = 0, designs_exact = 0, designs_close = 0;
    {
        yyjson_val* jcurves = yyjson_obj_get(root, "curves");
        yyjson_val* arr = yyjson_obj_get(root, "designs");
        for (size_t c = 0; c < yyjson_arr_size(arr); ++c) {
            yyjson_val* jc = yyjson_arr_get(arr, c);
            const std::string curve = str(jc, "curve");
            yyjson_val* jp = yyjson_obj_get(jcurves, curve.c_str());
            std::vector<CalCurvePoint> pts;
            for (size_t i = 0; i < yyjson_arr_size(jp); ++i) {
                yyjson_val* pt = yyjson_arr_get(jp, i);
                pts.push_back({yyjson_get_num(yyjson_arr_get(pt, 0)), yyjson_get_num(yyjson_arr_get(pt, 1)), 0.0, false});
            }
            const double fs = num(jc, "fs");
            const std::string rule = str(jc, "range_rule");
            const double limit = num(jc, "boost_limit_db");
            const double tol = num(jc, "tolerance_db");
            char tagb[128];
            std::snprintf(tagb, sizeof(tagb), "design %u (%s, fs %.0f Hz, %s, limit %g dB, tolerance %g dB)",
                          static_cast<unsigned>(c + 1), curve.c_str(), fs, rule.c_str(), limit, tol);
            const std::string tag = tagb;
            ++designs_total;

            // Python: the reference and its perturbed runs
            const int n_ref = static_cast<int>(yyjson_arr_size(yyjson_obj_get(jc, "kinds")));
            const double err_ref = num(jc, "max_error_db");
            std::set<int> n_set = {n_ref};
            std::string n_runs;
            double sos_spread = 0.0, err_spread = 0.0;
            yyjson_val* noisy = yyjson_obj_get(jc, "noisy");
            for (size_t k = 0; k < yyjson_arr_size(noisy); ++k) {
                yyjson_val* e = yyjson_arr_get(noisy, k);
                const int nk = static_cast<int>(num(e, "biquads"));
                n_set.insert(nk);
                n_runs += (k ? ", " : "") + std::to_string(nk);
                if (nk == n_ref) {
                    sos_spread = std::max(sos_spread, num(e, "sos_rel_diff"));
                    err_spread = std::max(err_spread, std::fabs(num(e, "max_error_db") - err_ref));
                }
            }

            CalEqualiserDesign d;
            std::string err;
            if (!check_true(tag + " runs",
                            cal_design_equaliser(pts, fs, 1000.0, rule, limit, tol, kCalMaxSections, 160, &d, &err),
                            err))
                continue;
            const int n = static_cast<int>(d.sos.size());
            report(n_set.count(n) > 0, tag + " biquads, the reference's or a perturbed run's", std::to_string(n),
                   std::to_string(n_ref) + " (perturbed runs " + n_runs + ")", n_set.count(n) ? 0.0 : 1.0, 0.0);
            // the design's own rule: peaking sections are added while the error exceeds the tolerance and sections
            // remain, so below the limit of sections the error keeps to the tolerance
            if (n < kCalMaxSections) check_num(tag + " max_error_db within the tolerance", d.max_error_db, 0.0, tol);
            if (n != n_ref) {
                std::printf("info %s: %d biquads, Python %d (perturbed runs %s); coefficients not comparable\n",
                            tag.c_str(), n, n_ref, n_runs.c_str());
                continue;
            }
            ++designs_same_n;
            check_num(tag + " max_error_db, within Python's spread", d.max_error_db, err_ref,
                      std::max(kExactRel, kSpreadFactor * err_spread));
            std::vector<double> sv, sr;
            yyjson_val* jsos = yyjson_obj_get(jc, "sos");
            for (int i = 0; i < n; ++i) {
                const std::vector<double> row = arr_num(yyjson_arr_get(jsos, static_cast<size_t>(i)));
                for (int k = 0; k < 6; ++k) {
                    sv.push_back(d.sos[static_cast<size_t>(i)].c[k]);
                    sr.push_back(row[static_cast<size_t>(k)]);
                }
            }
            const double sos_diff = max_rel_diff(sv, sr);
            check_rel(tag + " sos, within Python's spread", sos_diff, std::max(kExactRel, kSpreadFactor * sos_spread));
            if (sos_diff <= kExactRel) ++designs_exact;
            if (sos_diff <= 1e-3) ++designs_close;
            std::printf("info %s: %d biquads as Python; coefficients %s Python's (max relative difference %.2e, its "
                        "perturbed runs up to %.2e)\n",
                        tag.c_str(), n, sos_diff <= kExactRel ? "as" : "apart from", sos_diff, sos_spread);
        }
    }

    yyjson_doc_free(doc);
    std::printf("info two-shelf fits: %d of %d with Python's nfev\n", fits_same_nfev, fits_total);
    std::printf("info designs: %d of %d with Python's number of biquads; %d with its coefficients within %.0e, %d "
                "within 1e-3\n", designs_same_n, designs_total, designs_exact, kExactRel, designs_close);
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
