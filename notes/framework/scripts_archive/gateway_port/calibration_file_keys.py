"""Calibration file parity with the Python gateway (plan Section 36.7, open item 2).

1. Keys of a calibration file that the compiled gateway does not know are kept and written back on saving, at the
   top level, in the compensation record, in each output and input entry and in each curve (Python keeps the whole
   dictionary it loaded).
2. A loopback curve carries no sensitivity_dbfs or sens_factor_db, as in Python; a CSV or microphone curve, or a
   loaded curve that had either key, carries both.
3. An equaliser restored from a file without "fs" keeps it unset (null in the state message, as Python's None), and
   the rate comparisons treat it as 0 (Python's `d.get("fs") or 0.0`).

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "gateway" / "src" / "calibration.cpp"
s = p.read_text(encoding="utf-8")

edits = [
    # ---- the structures
    ("""    bool has_date = false;
    std::string date;
};

struct CalCurveData {""",
     """    bool has_date = false;
    std::string date;
    std::string extra;  // keys of the file this gateway does not know, as a JSON object ("" for none)
};

struct CalCurveData {"""),
    ("""    double sensitivity_dbfs = kNaN;
    double sens_factor_db = kNaN;
    bool has_sos = false;""",
     """    double sensitivity_dbfs = kNaN;
    double sens_factor_db = kNaN;
    bool has_sens = true;  // the curve has the two sensitivity keys (Python's loopback curve has neither)
    bool has_sos = false;"""),
    ("""    double max_error_db = kNaN;
    double fs = kNaN;
};

struct CalInputEntry {""",
     """    double max_error_db = kNaN;
    double fs = kNaN;
    std::string extra;
};

struct CalInputEntry {"""),
    ("""    bool has_curve = false;
    CalCurveData curve;
};""",
     """    bool has_curve = false;
    CalCurveData curve;
    std::string extra;
};"""),
    ("""struct CalEqEntry {
    std::vector<Biquad> sos;
    double max_error_db = kNaN;
    double fs = 0.0;
};""",
     """struct CalEqEntry {
    std::vector<Biquad> sos;
    double max_error_db = kNaN;
    double fs = 0.0;  // NaN when the file's curve had no rate (Python's None)
};

// Python's `d.get("fs") or 0.0`
double fs_or0(double v) { return std::isfinite(v) ? v : 0.0; }"""),
    ("""    std::vector<CalOutputEntry> outputs;
    std::vector<CalInputEntry> inputs;
};""",
     """    std::vector<CalOutputEntry> outputs;
    std::vector<CalInputEntry> inputs;
    std::string extra;       // unknown top-level keys
    std::string comp_extra;  // unknown keys of the compensation record
};

// The members of a file's object whose keys are not in `known`, written as a JSON object; "" when there are none.
std::string unknown_keys(yyjson_val* obj, const char* const* known) {
    if (!obj || !yyjson_is_obj(obj)) return "";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    size_t n = 0;
    yyjson_obj_iter it = yyjson_obj_iter_with(obj);
    yyjson_val* k;
    while ((k = yyjson_obj_iter_next(&it))) {
        const char* key = yyjson_get_str(k);
        bool is_known = false;
        for (const char* const* q = known; *q; ++q) {
            if (std::strcmp(*q, key) == 0) {
                is_known = true;
                break;
            }
        }
        if (is_known) continue;
        yyjson_mut_obj_add(o, yyjson_mut_strcpy(d, key), yyjson_val_mut_copy(d, yyjson_obj_iter_get_val(k)));
        ++n;
    }
    std::string out;
    if (n > 0) {
        yyjson_mut_doc_set_root(d, o);
        size_t len = 0;
        char* text = yyjson_mut_write(d, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
        if (text) out.assign(text, len);
        std::free(text);
    }
    yyjson_mut_doc_free(d);
    return out;
}

// Appends the members kept by unknown_keys to an object being written, after its known keys.
void append_extra(yyjson_mut_doc* d, yyjson_mut_val* o, const std::string& extra) {
    if (extra.empty()) return;
    yyjson_doc* x = yyjson_read(extra.data(), extra.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (!x) return;
    yyjson_obj_iter it = yyjson_obj_iter_with(yyjson_doc_get_root(x));
    yyjson_val* k;
    while ((k = yyjson_obj_iter_next(&it))) {
        const char* key = yyjson_get_str(k);
        if (yyjson_mut_obj_get(o, key)) continue;
        yyjson_mut_obj_add(o, yyjson_mut_strcpy(d, key), yyjson_val_mut_copy(d, yyjson_obj_iter_get_val(k)));
    }
    yyjson_doc_free(x);
}

const char* const kTopKeys[] = {"format", "name", "note", "created", "f_cal_hz", "devices", "volume",
                                "instruments", "compensation", "outputs", "inputs", nullptr};
const char* const kCompKeys[] = {"on", "tolerance_db", nullptr};
const char* const kOutKeys[] = {"channel", "k_v_per_fs", "v_dmm", "a_fs", "date", nullptr};
const char* const kInKeys[] = {"channel", "k_v_per_fs", "v_dmm", "x_rms_fs", "fs_spl_db", "l_cal_db",
                               "s_v_per_pa", "date", "curve", nullptr};
const char* const kCurveKeys[] = {"source", "file", "points", "range_rule", "boost_limit_db", "sensitivity_dbfs",
                                  "sens_factor_db", "sos", "max_error_db", "fs", nullptr};"""),
    # ---- writing
    ("""    jset_num(d, comp, "tolerance_db", f.comp_tol_db);
    jset_val(d, o, "compensation", comp);""",
     """    jset_num(d, comp, "tolerance_db", f.comp_tol_db);
    append_extra(d, comp, f.comp_extra);
    jset_val(d, o, "compensation", comp);"""),
    ("""        if (e.has_date) jset_str(d, eo, "date", e.date);
        else jset_null(d, eo, "date");
        yyjson_mut_arr_append(outs, eo);""",
     """        if (e.has_date) jset_str(d, eo, "date", e.date);
        else jset_null(d, eo, "date");
        append_extra(d, eo, e.extra);
        yyjson_mut_arr_append(outs, eo);"""),
    ("""            jset_num_or_null(d, co, "boost_limit_db", e.curve.boost_limit_db);
            jset_num_or_null(d, co, "sensitivity_dbfs", e.curve.sensitivity_dbfs);
            jset_num_or_null(d, co, "sens_factor_db", e.curve.sens_factor_db);
            if (e.curve.has_sos) {""",
     """            jset_num_or_null(d, co, "boost_limit_db", e.curve.boost_limit_db);
            if (e.curve.has_sens) {
                jset_num_or_null(d, co, "sensitivity_dbfs", e.curve.sensitivity_dbfs);
                jset_num_or_null(d, co, "sens_factor_db", e.curve.sens_factor_db);
            }
            if (e.curve.has_sos) {"""),
    ("""                jset_num_or_null(d, co, "fs", e.curve.fs);
            }
            jset_val(d, ei, "curve", co);
        }
        yyjson_mut_arr_append(ins, ei);
    }
    jset_val(d, o, "inputs", ins);
""",
     """                jset_num_or_null(d, co, "fs", e.curve.fs);
            }
            append_extra(d, co, e.curve.extra);
            jset_val(d, ei, "curve", co);
        }
        append_extra(d, ei, e.extra);
        yyjson_mut_arr_append(ins, ei);
    }
    jset_val(d, o, "inputs", ins);
    append_extra(d, o, f.extra);
"""),
    # ---- reading
    ("""    f.instruments = opt_str(root, "instruments");
""",
     """    f.instruments = opt_str(root, "instruments");
    f.extra = unknown_keys(root, kTopKeys);
"""),
    ("""        f.comp_tol_db = std::isfinite(tol) ? tol : 0.1;
    }""",
     """        f.comp_tol_db = std::isfinite(tol) ? tol : 0.1;
        f.comp_extra = unknown_keys(comp, kCompKeys);
    }"""),
    ("""        e.a_fs = opt_num(eo, "a_fs");
        yyjson_val* dv = yyjson_obj_get(eo, "date");
        if (dv && yyjson_is_str(dv)) {
            e.has_date = true;
            e.date = yyjson_get_str(dv);
        }
        f.outputs.push_back(std::move(e));""",
     """        e.a_fs = opt_num(eo, "a_fs");
        yyjson_val* dv = yyjson_obj_get(eo, "date");
        if (dv && yyjson_is_str(dv)) {
            e.has_date = true;
            e.date = yyjson_get_str(dv);
        }
        e.extra = unknown_keys(eo, kOutKeys);
        f.outputs.push_back(std::move(e));"""),
    ("""            e.curve.sens_factor_db = opt_num(co, "sens_factor_db");
""",
     """            e.curve.sens_factor_db = opt_num(co, "sens_factor_db");
            e.curve.has_sens = yyjson_obj_get(co, "sensitivity_dbfs") || yyjson_obj_get(co, "sens_factor_db");
            e.curve.extra = unknown_keys(co, kCurveKeys);
"""),
    ("""                e.curve.fs = opt_num(co, "fs");
            }
        }
        f.inputs.push_back(std::move(e));""",
     """                e.curve.fs = opt_num(co, "fs");
            }
        }
        e.extra = unknown_keys(ei, kInKeys);
        f.inputs.push_back(std::move(e));"""),
    # ---- the restored equaliser's rate
    ("""            eq.fs = std::isfinite(e.curve.fs) ? e.curve.fs : 0.0;""",
     """            eq.fs = e.curve.fs;  // NaN stays unset, as Python's None"""),
    ("""        const double eq_fs = (it != g_eq.end()) ? it->second.fs : 0.0;""",
     """        const double eq_fs = (it != g_eq.end()) ? fs_or0(it->second.fs) : 0.0;"""),
    ("""            if (it != g_eq.end() && std::fabs(it->second.fs - fs_now) <= 0.5 && !it->second.sos.empty()) {""",
     """            if (it != g_eq.end() && std::fabs(fs_or0(it->second.fs) - fs_now) <= 0.5 && !it->second.sos.empty()) {"""),
    ("""    if (it == g_eq.end() || std::fabs(it->second.fs - fs_now) > 0.5) return;""",
     """    if (it == g_eq.end() || std::fabs(fs_or0(it->second.fs) - fs_now) > 0.5) return;"""),
    # ---- the loopback curve has no sensitivity keys
    ("""    e.curve.source = "loopback";""",
     """    e.curve.source = "loopback";
    e.curve.has_sens = false;"""),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("calibration.cpp: %d edits" % len(edits))
