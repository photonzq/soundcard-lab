// The automatic level's settings as the FRA, Impedance and Sweeps pages send them (framework_plan.md, Section 143.7;
// interfaces.md, Section 13.11): an object
//
//   {"on": bool, "hold": "response" | "reference" | "difference", "target_dbfs": L, "band_db": B,
//    "ceiling_dbfs": C, "other_ceiling_dbfs": O, "start_dbfs": S, "tries": n}
//
// every field optional, a missing one taking the user's default of auto_level.h (off, the response input held, a
// target of -1 dBFS, a band of ±2 dB, ceilings of -0.5 dBFS on the drive and on the other input, a start of -15.5 dBFS,
// at most 4 measurements of a point). "difference" holds the reference input less the response input, on the
// Impedance page U1 - U2, the voltage across the reference resistor, which is the current times R. The tries are a
// whole number from 0 (no count) to 100.
#pragma once

#include <cmath>
#include <cstdint>
#include <string>

#include "auto_level.h"
#include "yyjson.h"

inline const char* auto_level_hold_name(uint32_t hold) {
    return hold == AL_HOLD_REFERENCE ? "reference" : hold == AL_HOLD_DIFFERENCE ? "difference" : "response";
}

// The settings of a page's "auto_level" value, each field given replacing the one in *s, which the caller fills first:
// the defaults for a run's start (FRA), the page's kept settings for a settings message (Impedance, whose hold
// defaults to the difference). Null or absent leaves *s as it is. False, with the reason in *err, for a value that is
// not an object, a field of the wrong kind, or, while it is on, settings out of their ranges (settings that are off
// refuse nothing; the engine checks them again when it takes them); *s is then left partly changed, for the caller to
// drop.
inline bool auto_level_from_json(yyjson_val* v, AutoLevelSettings* s, std::string* err) {
    if (v == nullptr || yyjson_is_null(v)) return true;
    if (!yyjson_is_obj(v)) {
        *err = "auto_level must be an object";
        return false;
    }
    const auto num = [&](const char* key, double* out) {
        yyjson_val* x = yyjson_obj_get(v, key);
        if (x == nullptr || yyjson_is_null(x)) return true;
        if (!yyjson_is_num(x) || !std::isfinite(yyjson_get_num(x))) {
            *err = std::string("the automatic level's ") + key + " is not a number";
            return false;
        }
        *out = yyjson_get_num(x);
        return true;
    };
    yyjson_val* on = yyjson_obj_get(v, "on");
    if (on != nullptr && !yyjson_is_null(on)) {
        if (!yyjson_is_bool(on)) {
            *err = "the automatic level's on must be true or false";
            return false;
        }
        s->on = yyjson_get_bool(on);
    }
    yyjson_val* hold = yyjson_obj_get(v, "hold");
    if (hold != nullptr && !yyjson_is_null(hold)) {
        const char* h = yyjson_is_str(hold) ? yyjson_get_str(hold) : "";
        const std::string name = h ? h : "";
        if (name == "response") s->hold = AL_HOLD_RESPONSE;
        else if (name == "reference") s->hold = AL_HOLD_REFERENCE;
        else if (name == "difference") s->hold = AL_HOLD_DIFFERENCE;
        else {
            *err = "the automatic level's hold must be response, reference or difference";
            return false;
        }
    }
    double tries = static_cast<double>(s->tries);
    if (!num("target_dbfs", &s->target_dbfs) || !num("band_db", &s->band_db) || !num("ceiling_dbfs", &s->ceiling_dbfs) ||
        !num("other_ceiling_dbfs", &s->other_ceiling_dbfs) || !num("start_dbfs", &s->start_dbfs) ||
        !num("tries", &tries))
        return false;
    if (!(tries >= 0.0 && tries <= 100.0 && std::floor(tries) == tries)) {
        *err = "the automatic level's tries must be a whole number from 0 to 100";
        return false;
    }
    s->tries = static_cast<uint32_t>(tries);
    if (s->on && !auto_level_valid(*s)) {
        *err = "the automatic level's levels must lie from -200 to 0 dBFS, the band above 0 and at most 40 dB, the "
               "start at or under the drive's ceiling";
        return false;
    }
    return true;
}

// The object of a setting, as the pages, the kept forms and the presets hold it.
inline yyjson_mut_val* auto_level_json(yyjson_mut_doc* d, const AutoLevelSettings& s) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_bool(d, o, "on", s.on);
    yyjson_mut_obj_add_str(d, o, "hold", auto_level_hold_name(s.hold));
    yyjson_mut_obj_add_real(d, o, "target_dbfs", s.target_dbfs);
    yyjson_mut_obj_add_real(d, o, "band_db", s.band_db);
    yyjson_mut_obj_add_real(d, o, "ceiling_dbfs", s.ceiling_dbfs);
    yyjson_mut_obj_add_real(d, o, "other_ceiling_dbfs", s.other_ceiling_dbfs);
    yyjson_mut_obj_add_real(d, o, "start_dbfs", s.start_dbfs);
    yyjson_mut_obj_add_int(d, o, "tries", static_cast<int64_t>(s.tries));
    return o;
}
