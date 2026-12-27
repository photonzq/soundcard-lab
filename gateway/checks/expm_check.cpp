// pz_expm (pz_fit.h), the port of SciPy's matrix exponential, against SciPy (framework_plan.md, Section 167.7):
// notes/framework/scripts_archive/pz_fit/expm_reference.py writes gateway/checks/data/expm_reference.json, which holds
// for each test matrix the exponential from SciPy's main code run through SciPy's own BLAS and LAPACK, the Pade degree m
// and the squarings s that code chooses, and a 50-digit reference.
//
// For each case: m and s exactly; the relative 1-norm difference from SciPy's exponential within ten times SciPy's own
// error against the 50-digit reference, and never less than 1e-14, since the two round in another order and an
// ill-conditioned exponential spreads that difference; the port's own error against the reference within the same
// bound. Every check prints ok or FAIL, its name, value, reference, error and tolerance; the count failed comes last.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "json.h"
#include "pz_fit.h"

namespace {

int g_count = 0;
int g_failed = 0;

void report(bool ok, const std::string& name, const std::string& val, const std::string& ref, double err, double tol) {
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("%-4s %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok" : "FAIL", name.c_str(),
                val.c_str(), ref.c_str(), err, tol);
}

bool check_int(const std::string& name, int v, int r) {
    report(v == r, name, std::to_string(v), std::to_string(r), std::fabs(static_cast<double>(v - r)), 0.0);
    return v == r;
}

bool check_le(const std::string& name, double v, double tol) {
    const bool ok = std::isfinite(v) && v <= tol;
    char vb[64];
    std::snprintf(vb, sizeof(vb), "%.3g", v);
    report(ok, name, vb, "0", v, tol);
    return ok;
}

std::vector<double> numbers(yyjson_val* arr) {
    std::vector<double> out;
    size_t idx = 0, max = 0;
    yyjson_val* item = nullptr;
    yyjson_arr_foreach(arr, idx, max, item) out.push_back(yyjson_get_num(item));
    return out;
}

// the 1-norm (the largest column sum) of a - b over the 1-norm of b, n x n row-major
double rel_norm1(const std::vector<double>& a, const std::vector<double>& b, size_t n) {
    double num = 0.0, den = 0.0;
    for (size_t j = 0; j < n; ++j) {
        double cn = 0.0, cd = 0.0;
        for (size_t i = 0; i < n; ++i) {
            cn += std::fabs(a[i * n + j] - b[i * n + j]);
            cd += std::fabs(b[i * n + j]);
        }
        num = std::max(num, cn);
        den = std::max(den, cd);
    }
    return den > 0.0 ? num / den : num;
}

}  // namespace

int main() {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/expm_reference.json";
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
    yyjson_val* cases = yyjson_obj_get(yyjson_doc_get_root(doc), "cases");
    size_t idx = 0, max = 0;
    yyjson_val* c = nullptr;
    yyjson_arr_foreach(cases, idx, max, c) {
        const std::string name = yyjson_get_str(yyjson_obj_get(c, "name"));
        const size_t n = static_cast<size_t>(yyjson_get_num(yyjson_obj_get(c, "n")));
        const std::vector<double> a = numbers(yyjson_obj_get(c, "a"));
        const std::vector<double> scipy = numbers(yyjson_obj_get(c, "expm"));
        const std::vector<double> ref = numbers(yyjson_obj_get(c, "ref"));
        const int m_ref = static_cast<int>(yyjson_get_num(yyjson_obj_get(c, "m")));
        const int s_ref = static_cast<int>(yyjson_get_num(yyjson_obj_get(c, "s")));
        const double scipy_error = yyjson_get_num(yyjson_obj_get(c, "scipy_error"));
        std::vector<double> e;
        int m = -1, s = -1;
        if (!pz_expm(a, n, &e, &m, &s)) {
            report(false, name + ": pz_expm", "false", "true", 1.0, 0.0);
            continue;
        }
        const double tol = std::max(1e-14, 10.0 * scipy_error);
        check_int(name + ": Pade degree m", m, m_ref);
        check_int(name + ": squarings s", s, s_ref);
        check_le(name + ": difference from SciPy, relative 1-norm", rel_norm1(e, scipy, n), tol);
        char sb[32];
        std::snprintf(sb, sizeof(sb), "%.2g", scipy_error);
        check_le(name + ": error against 50 digits, relative 1-norm (SciPy's " + sb + ")", rel_norm1(e, ref, n), tol);
    }
    yyjson_doc_free(doc);
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed == 0 ? 0 : 1;
}
