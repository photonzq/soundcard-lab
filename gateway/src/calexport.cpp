// Physical units in the exported traces (calexport.h; interfaces.md, Section 22.6): a port of
// frontend/scm_client/calexport.py.
#include "calexport.h"

#include <algorithm>
#include <cmath>
#include <set>

#include "calibration.h"
#include "lockin.h"

namespace {

constexpr double kP0 = 20e-6;        // Pa, 0 dB SPL
constexpr double kSentinel = -300.0;  // the spectrum's stand-in for a value that is not positive (files.cpp)

// dBu - dBV = 2.2185 dB: -20 log10(sqrt 0.6)
double dbu_offset() { return -20 * std::log10(std::sqrt(0.6)); }

using Units = std::set<std::string>;

const CalExportEntry* entry(const CalExportSource& cal, const char* kind, int ch) {
    const auto& list = kind[0] == 'o' ? cal.outputs : cal.inputs;
    for (const auto& e : list)
        if (e.channel == ch) return &e;
    return nullptr;
}

// cal.k(kind, ch) as Python tests it (`if k:`): false for None and for 0.
bool k_of(const CalExportSource& cal, const char* kind, int ch, double* k) {
    const CalExportEntry* e = entry(cal, kind, ch);
    if (e == nullptr || std::isnan(e->k_v_per_fs) || e->k_v_per_fs == 0.0) return false;
    *k = e->k_v_per_fs;
    return true;
}

// cal.fs_spl(ch) is not None
bool fs_spl_of(const CalExportSource& cal, int ch, double* lfs) {
    const CalExportEntry* e = entry(cal, "input", ch);
    if (e == nullptr || std::isnan(e->fs_spl_db)) return false;
    *lfs = e->fs_spl_db;
    return true;
}

// _pa: sqrt(2) p0 10^(L_FS/20)
double pa_of(double lfs) { return std::sqrt(2.0) * kP0 * std::pow(10.0, lfs / 20); }

// _dbv: 20 log10(K / sqrt 2)
double dbv_of(double k) { return 20 * std::log10(k / std::sqrt(2.0)); }

void set_num_or_null(yyjson_mut_doc* d, yyjson_mut_val* o, const char* key, double v) {
    yyjson_mut_obj_put(o, yyjson_mut_strcpy(d, key), std::isnan(v) ? yyjson_mut_null(d) : yyjson_mut_real(d, v));
}

// info(cal): the calibration in force, as each trace's info carries it.
yyjson_mut_val* info_json(yyjson_mut_doc* d, const CalExportSource& cal) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_strncpy(d, o, "name", cal.name.data(), cal.name.size());
    set_num_or_null(d, o, "f_cal_hz", cal.f_cal_hz);
    yyjson_mut_obj_add_bool(d, o, "volume_ok", cal.volume_ok);
    yyjson_mut_obj_add_strncpy(d, o, "volume_message", cal.volume_message.data(), cal.volume_message.size());
    yyjson_mut_obj_add_bool(d, o, "compensation_on", cal.compensation_on);
    yyjson_mut_val* in = yyjson_mut_obj_add_obj(d, o, "inputs");
    for (const auto& e : cal.inputs) {
        yyjson_mut_val* c = yyjson_mut_obj(d);
        set_num_or_null(d, c, "k_v_per_fs", e.k_v_per_fs);
        set_num_or_null(d, c, "fs_spl_db", e.fs_spl_db);
        yyjson_mut_obj_put(in, yyjson_mut_strcpy(d, std::to_string(e.channel).c_str()), c);
    }
    yyjson_mut_val* out = yyjson_mut_obj_add_obj(d, o, "outputs");
    for (const auto& e : cal.outputs) {
        yyjson_mut_val* c = yyjson_mut_obj(d);
        set_num_or_null(d, c, "k_v_per_fs", e.k_v_per_fs);
        yyjson_mut_obj_put(out, yyjson_mut_strcpy(d, std::to_string(e.channel).c_str()), c);
    }
    return o;
}

bool has_any(const CalExportSource& cal) {
    for (const auto& e : cal.inputs)
        if ((!std::isnan(e.k_v_per_fs) && e.k_v_per_fs != 0.0) || !std::isnan(e.fs_spl_db)) return true;
    for (const auto& e : cal.outputs)
        if (!std::isnan(e.k_v_per_fs) && e.k_v_per_fs != 0.0) return true;
    return false;
}

// The channel index of a column such as ch2 or out1, or -1 (_channel).
int channel_of(const std::string& name, const char* prefix) {
    const size_t n = std::char_traits<char>::length(prefix);
    if (name.size() <= n || name.compare(0, n, prefix) != 0) return -1;
    int v = 0;
    for (size_t i = n; i < name.size(); ++i) {
        if (name[i] < '0' || name[i] > '9') return -1;
        v = v * 10 + (name[i] - '0');
    }
    return v - 1;
}

void add_columns(Trace* t, std::vector<std::pair<std::string, std::vector<double>>>* added) {
    if (added->empty()) return;
    for (auto& [name, v] : *added) {
        t->columns.push_back(name);
        t->values.push_back(std::move(v));
    }
    t->float32 = false;  // np.vstack of float64 rows
}

// A time trace in FS: per channel V (and Pa for an input with L_FS).
Units linear(const CalExportSource& cal, Trace* t, const char* prefix, const char* kind) {
    std::vector<std::pair<std::string, std::vector<double>>> added;
    Units units;
    const bool input = kind[0] == 'i';
    for (size_t i = 0; i < t->columns.size() && i < t->values.size(); ++i) {
        const int ch = channel_of(t->columns[i], prefix);
        if (ch < 0) continue;
        const std::vector<double>& v = t->values[i];
        double k, lfs;
        if (k_of(cal, kind, ch, &k)) {
            std::vector<double> out(v.size());
            for (size_t j = 0; j < v.size(); ++j) out[j] = v[j] * k;
            added.emplace_back(t->columns[i] + "_V", std::move(out));
            units.insert("_V in V");
        }
        if (input && fs_spl_of(cal, ch, &lfs)) {
            const double p = pa_of(lfs);
            std::vector<double> out(v.size());
            for (size_t j = 0; j < v.size(); ++j) out[j] = v[j] * p;
            added.emplace_back(t->columns[i] + "_Pa", std::move(out));
            units.insert("_Pa in Pa");
        }
    }
    add_columns(t, &added);
    return units;
}

// A frequency trace in dBFS: per channel dBV and dBu (and dB SPL for an input with L_FS). A spectrum in its density
// view (dBFS/sqrt(Hz), framework_plan.md Section 60) takes the same offsets, each unit per sqrt(Hz).
Units levels(const CalExportSource& cal, Trace* t, const char* prefix, const char* kind) {
    std::vector<std::pair<std::string, std::vector<double>>> added;
    Units units;
    const bool input = kind[0] == 'i';
    const bool density = t->unit == "dBFS/sqrt(Hz)";
    const double dbu = dbu_offset();
    for (size_t i = 0; i < t->columns.size() && i < t->values.size(); ++i) {
        const int ch = channel_of(t->columns[i], prefix);
        if (ch < 0) continue;
        const std::vector<double>& v = t->values[i];
        // a value that is not positive stays the stand-in
        auto keep = [](double x) { return x <= kSentinel + 1; };
        double k, lfs;
        if (k_of(cal, kind, ch, &k)) {
            const double o = dbv_of(k);
            std::vector<double> a(v.size()), b(v.size());
            for (size_t j = 0; j < v.size(); ++j) {
                a[j] = keep(v[j]) ? kSentinel : v[j] + o;
                b[j] = keep(v[j]) ? kSentinel : v[j] + o + dbu;
            }
            added.emplace_back(t->columns[i] + "_dBV", std::move(a));
            added.emplace_back(t->columns[i] + "_dBu", std::move(b));
            units.insert(density ? "_dBV in dBV/sqrt(Hz), _dBu in dBu/sqrt(Hz)" : "_dBV in dBV, _dBu in dBu");
        }
        if (input && fs_spl_of(cal, ch, &lfs)) {
            std::vector<double> a(v.size());
            for (size_t j = 0; j < v.size(); ++j) a[j] = keep(v[j]) ? kSentinel : v[j] + lfs;
            added.emplace_back(t->columns[i] + "_dBSPL", std::move(a));
            units.insert(density ? "_dBSPL in dB SPL/sqrt(Hz)" : "_dBSPL in dB SPL");
        }
    }
    add_columns(t, &added);
    return units;
}

bool ends_with(const std::string& s, const char* tail) {
    const size_t n = std::char_traits<char>::length(tail);
    return s.size() >= n && s.compare(s.size() - n, n, tail) == 0;
}

// The text of a table row's label (str(src[0])).
std::string label_of(const Cell& c) {
    switch (c.kind) {
    case CELL_TEXT: return c.text;
    case CELL_NULL: return "None";
    case CELL_BOOL: return c.integer ? "True" : "False";
    case CELL_INT: return std::to_string(c.integer);
    case CELL_REAL: return repr_float(c.num);
    }
    return "";
}

// A candidate row of _table_rows: its label and the conversion of a channel's value (op: 0 times a, 1 plus a).
struct Candidate {
    std::string label;
    int op;
    int what;  // 0 V, 1 Pa, 2 dBV, 3 dBu, 4 dB SPL (a density per sqrt(Hz) takes the same offsets)
};

// A table of quantities (the first column) by channel: rows in FS gain rows in V and Pa, rows in dBFS or dB re a
// full-scale sine gain rows in dBV, dBu and dB SPL, a density in dBFS/sqrt(Hz) gains them per sqrt(Hz).
Units table_rows(const CalExportSource& cal, Trace* t, const char* prefix, const char* kind) {
    const size_t ncols = t->columns.size();
    std::vector<int> chans(ncols);
    for (size_t c = 0; c < ncols; ++c) chans[c] = channel_of(t->columns[c], prefix);
    const bool input = kind[0] == 'i';
    const double dbu = dbu_offset();
    std::vector<std::vector<Cell>> added;
    for (const auto& src : t->rows) {
        if (src.empty()) continue;
        const std::string label = label_of(src[0]);
        std::vector<Candidate> cands;
        if (ends_with(label, " (FS)")) {
            const std::string base = label.substr(0, label.size() - 5);
            cands.push_back({base + " (V)", 0, 0});
            if (input) cands.push_back({base + " (Pa)", 0, 1});
        } else if (ends_with(label, " (dBFS)") || ends_with(label, " (dB re a full-scale sine)")) {
            const std::string base = label.substr(0, label.rfind(" ("));
            cands.push_back({base + " (dBV)", 1, 2});
            cands.push_back({base + " (dBu)", 1, 3});
            if (input) cands.push_back({base + " (dB SPL)", 1, 4});
        } else if (ends_with(label, " (dBFS/sqrt(Hz))")) {  // a density, a full-scale sine's power in 1 Hz as 0 dB
            const std::string base = label.substr(0, label.rfind(" ("));
            cands.push_back({base + " (dBV/sqrt(Hz))", 1, 2});
            cands.push_back({base + " (dBu/sqrt(Hz))", 1, 3});
            if (input) cands.push_back({base + " (dB SPL/sqrt(Hz))", 1, 4});
        } else {
            continue;
        }
        for (const auto& cand : cands) {
            std::vector<Cell> out;
            out.push_back(cell_text(cand.label));
            bool any = false;
            for (size_t c = 1; c < ncols; ++c) {
                out.push_back(cell_null());
                const int ch = chans[c];
                if (ch < 0 || c >= src.size() || !cell_is_number(src[c])) continue;
                const double x = src[c].num;
                double k = 0, lfs = 0;
                bool have = false;
                double v = 0;
                switch (cand.what) {
                case 0: have = k_of(cal, kind, ch, &k); v = x * k; break;
                case 1: have = fs_spl_of(cal, ch, &lfs); if (have) v = x * pa_of(lfs); break;
                case 2: have = k_of(cal, kind, ch, &k); if (have) v = x + dbv_of(k); break;
                case 3: have = k_of(cal, kind, ch, &k); if (have) v = x + dbv_of(k) + dbu; break;
                case 4: have = fs_spl_of(cal, ch, &lfs); v = x + lfs; break;
                }
                if (have) {
                    out.back() = cell_real(v);
                    any = true;
                }
            }
            if (any) added.push_back(std::move(out));
        }
    }
    const bool some = !added.empty();
    for (auto& r : added) t->rows.push_back(std::move(r));
    return some ? Units{"rows in V, Pa, dBV, dBu, dB SPL as named"} : Units{};
}

// 20 log10(K_response / K_other), false where either is missing.
bool ratio_db(const CalExportSource& cal, int response, int other, const char* other_kind, double* o) {
    double kr, ko;
    if (!k_of(cal, "input", response, &kr) || !k_of(cal, other_kind, other, &ko)) return false;
    *o = 20 * std::log10(kr / ko);
    return true;
}

// int(info.get(key, def)) of the trace's info: a number (or a boolean) as an integer.
int64_t info_int(yyjson_mut_val* info, const char* key, int64_t def) {
    yyjson_mut_val* v = yyjson_mut_obj_get(info, key);
    if (v == nullptr) return def;
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v) ? 1 : 0;
    if (yyjson_mut_is_int(v)) return yyjson_mut_get_sint(v);
    if (yyjson_mut_is_real(v)) return static_cast<int64_t>(yyjson_mut_get_real(v));
    return def;
}

// bool(info.get(key)) of a JSON value
bool info_truthy(yyjson_mut_val* info, const char* key) {
    yyjson_mut_val* v = yyjson_mut_obj_get(info, key);
    if (v == nullptr || yyjson_mut_is_null(v)) return false;
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v);
    if (yyjson_mut_is_num(v)) return yyjson_mut_get_num(v) != 0.0;
    if (yyjson_mut_is_str(v)) return yyjson_mut_get_len(v) > 0;
    if (yyjson_mut_is_arr(v)) return yyjson_mut_arr_size(v) > 0;
    if (yyjson_mut_is_obj(v)) return yyjson_mut_obj_size(v) > 0;
    return false;
}

int column_index(const std::vector<std::string>& cols, const char* name) {
    for (size_t i = 0; i < cols.size(); ++i)
        if (cols[i] == name) return static_cast<int>(i);
    return -1;
}

// A cell plus an offset: None stays None (g + off of a number otherwise).
Cell plus(const Cell& c, double off) {
    if (c.kind == CELL_NULL) return cell_null();
    return cell_real(c.num + off);
}

Units fra(const CalExportSource& cal, Trace* t) {
    yyjson_mut_val* i = t->info;
    const int64_t response = info_int(i, "response", -1), ref = info_int(i, "reference", -1),
                  out = info_int(i, "output", 0);
    if (response < 0 || info_truthy(i, "normalized")) return {};  // a gain relative to 1 kHz has no unit to change
    struct Target {
        const char* src;
        const char* name;
        double off;
    };
    std::vector<Target> added;
    double o = 0, pa = 0;
    bool has_o, has_pa = false;
    if (ref >= 0) {
        has_o = ratio_db(cal, static_cast<int>(response), static_cast<int>(ref), "input", &o);
        if (has_o) {
            if (column_index(t->columns, "h1_db") >= 0) added.push_back({"h1_db", "h1_v_db", o});
            if (column_index(t->columns, "h2_db") >= 0) added.push_back({"h2_db", "h2_v_db", o});
        }
    } else {
        has_o = ratio_db(cal, static_cast<int>(response), static_cast<int>(out), "output", &o);
        if (has_o && column_index(t->columns, "gain_db") >= 0) added.push_back({"gain_db", "gain_v_db", o});
        double lfs, ko;
        if (fs_spl_of(cal, static_cast<int>(response), &lfs) && k_of(cal, "output", static_cast<int>(out), &ko)) {
            pa = 20 * std::log10(pa_of(lfs) / ko);
            has_pa = true;
        }
    }
    if (has_pa && column_index(t->columns, "gain_db") >= 0) added.push_back({"gain_db", "gain_pa_per_v_db", pa});
    if (added.empty()) return {};
    std::vector<int> src(added.size());
    for (size_t k = 0; k < added.size(); ++k) src[k] = column_index(t->columns, added[k].src);
    for (auto& r : t->rows) {
        const size_t n = r.size();
        for (size_t k = 0; k < added.size(); ++k)
            r.push_back(static_cast<size_t>(src[k]) < n ? plus(r[static_cast<size_t>(src[k])], added[k].off) : cell_null());
    }
    for (const auto& a : added) t->columns.push_back(a.name);
    return has_pa ? Units{"_v_db in dB re 1 V/V", "_pa_per_v_db in dB re 1 Pa/V"} : Units{"_v_db in dB re 1 V/V"};
}

// The gated response (a table with gain_db) or the impulse response (a time trace): scaled by the same ratio as the
// stepped-sine result, when its info names the channels.
Units fra_gain_columns(const CalExportSource& cal, Trace* t, const char* gain_col, bool value_scale) {
    yyjson_mut_val* i = t->info;
    if (yyjson_mut_obj_get(i, "response") == nullptr) return {};
    const int64_t response = info_int(i, "response", -1), ref = info_int(i, "reference", -1),
                  out = info_int(i, "output", 0);
    double o;
    const bool has_o = ref >= 0 ? ratio_db(cal, static_cast<int>(response), static_cast<int>(ref), "input", &o)
                                : ratio_db(cal, static_cast<int>(response), static_cast<int>(out), "output", &o);
    if (!has_o || response < 0) return {};
    if (value_scale) {
        if (t->values.empty() || t->columns.empty()) return {};
        const double f = std::pow(10.0, o / 20);
        std::vector<std::pair<std::string, std::vector<double>>> added(1);
        added[0].first = t->columns[0] + "_v_per_v";
        for (double x : t->values[0]) added[0].second.push_back(x * f);
        add_columns(t, &added);
        return {"_v_per_v in V/V"};
    }
    const int j = column_index(t->columns, gain_col);
    if (j < 0) return {};
    for (auto& r : t->rows) r.push_back(static_cast<size_t>(j) < r.size() ? plus(r[static_cast<size_t>(j)], o) : cell_null());
    t->columns.push_back("gain_v_db");
    return {"gain_v_db in dB re 1 V/V"};
}

Units lockin(const CalExportSource& cal, Trace* t) {
    const int jc = column_index(t->columns, "cal");
    if (jc >= 0) {  // null factors would otherwise appear as a column of empty values
        t->columns.erase(t->columns.begin() + jc);
        for (auto& r : t->rows)
            if (static_cast<size_t>(jc) < r.size()) r.erase(r.begin() + jc);
    }
    bool any = false;
    for (const auto& f : cal.demods) any = any || f.has;
    if (!any) return {};
    const int ix = column_index(t->columns, "x"), iy = column_index(t->columns, "y"),
              ip = column_index(t->columns, "phase");
    for (size_t n = 0; n < t->rows.size(); ++n) {
        auto& r = t->rows[n];
        const CalExportFactor* c = n < cal.demods.size() && cal.demods[n].has ? &cal.demods[n] : nullptr;
        Cell extra[4] = {cell_null(), cell_null(), cell_null(), cell_null()};
        if (c != nullptr && ix >= 0 && iy >= 0 && r[static_cast<size_t>(ix)].kind != CELL_NULL &&
            r[static_cast<size_t>(iy)].kind != CELL_NULL) {
            const double x = r[static_cast<size_t>(ix)].num, y = r[static_cast<size_t>(iy)].num;
            // complex(x, y) * h, as Python multiplies complex numbers
            const double zr = x * c->re - y * c->im, zi = x * c->im + y * c->re;
            extra[0] = cell_real(zr);
            extra[1] = cell_real(zi);
            extra[2] = cell_real(std::hypot(zr, zi));
            if (ip >= 0 && r[static_cast<size_t>(ip)].kind != CELL_NULL)
                extra[3] = cell_real(r[static_cast<size_t>(ip)].num + std::atan2(c->im, c->re));
        }
        for (const Cell& e : extra) r.push_back(e);
    }
    for (const char* name : {"x_v", "y_v", "r_v", "phase_v_rad"}) t->columns.push_back(name);
    return {"x_v, y_v, r_v in V rms; phase_v_rad with the factor's phase"};
}

Units lockin_stream(const CalExportSource& cal, Trace* t) {
    std::vector<std::pair<std::string, std::vector<double>>> added;
    const std::vector<std::string> cols = t->columns;
    for (size_t i = 0; i < cols.size() && i < t->values.size(); ++i) {
        const std::string& name = cols[i];
        if (name.empty() || name[0] != 'X') continue;
        const int j = std::atoi(name.c_str() + 1) - 1;
        const std::string yname = "Y" + std::to_string(j + 1);
        const int yi = column_index(cols, yname.c_str());
        if (yi < 0 || j < 0 || static_cast<size_t>(j) >= cal.demods.size() || !cal.demods[static_cast<size_t>(j)].has)
            continue;
        const CalExportFactor& h = cal.demods[static_cast<size_t>(j)];
        const std::vector<double>& x = t->values[i];
        const std::vector<double>& y = t->values[static_cast<size_t>(yi)];
        std::vector<double> re(x.size()), im(x.size());
        for (size_t k = 0; k < x.size(); ++k) {
            re[k] = x[k] * h.re - y[k] * h.im;
            im[k] = x[k] * h.im + y[k] * h.re;
        }
        added.emplace_back(name + "_V", std::move(re));
        added.emplace_back(yname + "_V", std::move(im));
    }
    const bool some = !added.empty();
    add_columns(t, &added);
    return some ? Units{"_V in V rms"} : Units{};
}

}  // namespace

CalExportSource calexport_source() {
    CalExportSource s;
    s.name = cal_name();
    s.f_cal_hz = cal_f_cal_hz();
    s.volume_ok = cal_volume_status(&s.volume_message);
    s.compensation_on = cal_compensation_on();
    std::vector<int> chans;
    const double nan = std::nan("");
    cal_channels("input", &chans);
    for (int ch : chans) {
        CalExportEntry e = {ch, nan, nan};
        cal_k("input", ch, &e.k_v_per_fs);
        cal_fs_spl(ch, &e.fs_spl_db);
        s.inputs.push_back(e);
    }
    cal_channels("output", &chans);
    for (int ch : chans) {
        CalExportEntry e = {ch, nan, nan};
        cal_k("output", ch, &e.k_v_per_fs);
        s.outputs.push_back(e);
    }
    if (const LockinSnapshot* snap = lockin_snapshot()) {
        for (const LockinDemodRow& r : snap->demods)
            s.demods.push_back({snap->has_cal && r.has_cal, r.cal_re, r.cal_im});
    }
    return s;
}

void calexport_annotate(const CalExportSource& cal, const std::string& key, Trace* t) {
    yyjson_mut_doc* d = t->doc.get();
    yyjson_mut_obj_put(t->info, yyjson_mut_str(d, "calibration"), info_json(d, cal));
    Units units;
    if (key == "lockin") {  // the factor column goes in any case
        units = lockin(cal, t);
    } else if (!has_any(cal)) {
        return;
    } else if (key == "scope") {
        units = linear(cal, t, "ch", "input");
    } else if (key == "out_scope") {
        units = linear(cal, t, "out", "output");
    } else if (key == "spectrum") {
        units = levels(cal, t, "ch", "input");
    } else if (key == "out_spectrum") {
        units = levels(cal, t, "out", "output");
    } else if (key == "measurements" || key == "meters") {
        units = table_rows(cal, t, "ch", "input");
    } else if (key == "fra") {
        units = fra(cal, t);
    } else if (key == "fra_gated") {
        units = fra_gain_columns(cal, t, "gain_db", false);
    } else if (key == "fra_impulse") {
        units = fra_gain_columns(cal, t, nullptr, true);
    } else if (key == "lockin_stream") {
        units = lockin_stream(cal, t);
    }
    if (units.empty()) return;
    std::string joined;
    for (const auto& u : units) joined += (joined.empty() ? "" : "; ") + u;  // sorted, as a std::set keeps them
    t->unit = t->unit + (t->unit.empty() ? "" : "; ") + joined;
    t->title += "; physical units from the calibration " + (cal.name.empty() ? std::string("(unsaved)") : cal.name);
}
