// The automatic refinement's settings as the FRA and Sweeps pages send them (framework_plan.md, Sections 108.9 and
// 108.10; interfaces.md, Sections 13.7 and 26.3): an object
//
//   {"on": bool, "threshold_db": T, "finest": R, "k": k, "cap": n, "phase": bool, "phase_deg": P, "trend": bool,
//    "quantity": "auto" | "gain" | "phase" | "thdn"}
//
// every field optional, a missing one taking the decided default of refine.h (T 2 dB, R 200, k 3, a cap of 200, the
// phase test off with P 30 degrees, the trend test off). R is the finest spacing as a fraction of the grid's, 1/R; the
// cap is the points added at most (on the Sweeps page in each inner sweep), 0 for none; the quantity is the Sweeps
// page's choice of what the rule compares, "auto" being the gain on a sweep of frequency and the THD+N on a sweep of
// level (the FRA compares its H1 magnitude and ignores it).
#pragma once

#include <cmath>
#include <cstdint>
#include <string>

#include "refine.h"
#include "yyjson.h"

constexpr double kRefineFinestMax = 1e6;  // a guard on R; the cap and the memory guards bound the points

// The settings of a page's "refine" value: null or absent leaves the refinement off with the defaults. False, with the
// reason in *err, for a value that is not an object, a field of the wrong kind or out of its range.
inline bool refine_settings_from_json(yyjson_val* v, RefineSettings* s, std::string* quantity, std::string* err) {
    *s = RefineSettings{};
    if (quantity != nullptr) *quantity = "auto";
    if (v == nullptr || yyjson_is_null(v)) return true;
    if (!yyjson_is_obj(v)) {
        *err = "refine must be an object";
        return false;
    }
    const auto num = [&](const char* key, double* out) {
        yyjson_val* x = yyjson_obj_get(v, key);
        if (x == nullptr || yyjson_is_null(x)) return true;
        if (!yyjson_is_num(x) || !std::isfinite(yyjson_get_num(x))) {
            *err = std::string("the refinement's ") + key + " is not a number";
            return false;
        }
        *out = yyjson_get_num(x);
        return true;
    };
    const auto flag = [&](const char* key, bool* out) {
        yyjson_val* x = yyjson_obj_get(v, key);
        if (x == nullptr || yyjson_is_null(x)) return true;
        if (!yyjson_is_bool(x)) {
            *err = std::string("the refinement's ") + key + " must be true or false";
            return false;
        }
        *out = yyjson_get_bool(x);
        return true;
    };
    double cap = static_cast<double>(s->cap);
    if (!flag("on", &s->on) || !num("threshold_db", &s->threshold_db) || !num("finest", &s->finest) ||
        !num("k", &s->k) || !num("cap", &cap) || !flag("phase", &s->phase) || !num("phase_deg", &s->phase_deg) ||
        !flag("trend", &s->trend))
        return false;
    if (!(s->threshold_db > 0.0)) {
        *err = "the refinement's threshold must be above 0 dB";
        return false;
    }
    if (!(s->finest >= 1.0 && s->finest <= kRefineFinestMax)) {
        *err = "the refinement's finest spacing must be 1/1 to 1/1000000 of the grid's";
        return false;
    }
    if (!(s->k >= 0.0)) {
        *err = "the refinement's noise margin must be 0 or more standard deviations";
        return false;
    }
    if (!(cap >= 0.0 && cap <= 1e9 && cap == std::floor(cap))) {
        *err = "the refinement's cap must be a whole number of points, 0 for none";
        return false;
    }
    s->cap = static_cast<int64_t>(cap);
    if (!(s->phase_deg > 0.0 && s->phase_deg <= 180.0)) {
        *err = "the refinement's phase step must be above 0 and at most 180 degrees";
        return false;
    }
    if (yyjson_val* q = yyjson_obj_get(v, "quantity"); q != nullptr && !yyjson_is_null(q)) {
        const char* t = yyjson_is_str(q) ? yyjson_get_str(q) : nullptr;
        const std::string name = t != nullptr ? t : "";
        if (name != "auto" && name != "gain" && name != "phase" && name != "thdn") {
            *err = "unknown refinement quantity" + (t != nullptr ? " '" + name + "'" : std::string());
            return false;
        }
        if (quantity != nullptr) *quantity = name;
    }
    return true;
}
