// The Files page's data (files_data.h): traces, their CSV text, snapshots and their history, the snapshots' part of the
// data folder, and the lock-in history; a port of frontend/scm_client/datafiles.py.
#include "files_data.h"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <limits>
#include <mutex>
#include <system_error>

#include "calibration_calc.h"
#include "csv_time.h"
#include "record_files.h"

#ifdef GATEWAY_HAS_HDF5
#include <hdf5.h>
#endif

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

namespace fs = std::filesystem;

// ---- cells ------------------------------------------------------------------------------------------------------------

Cell cell_null() { return Cell{CELL_NULL, 0.0, 0, {}}; }
Cell cell_real(double v) { return Cell{CELL_REAL, v, 0, {}}; }
Cell cell_int(int64_t v) { return Cell{CELL_INT, static_cast<double>(v), v, {}}; }
Cell cell_bool(bool v) { return Cell{CELL_BOOL, v ? 1.0 : 0.0, v ? 1 : 0, {}}; }
Cell cell_text(const std::string& v) { return Cell{CELL_TEXT, 0.0, 0, v}; }

Cell cell_of_json(yyjson_mut_val* v) {
    if (v == nullptr || yyjson_mut_is_null(v)) return cell_null();
    if (yyjson_mut_is_bool(v)) return cell_bool(yyjson_mut_get_bool(v));
    if (yyjson_mut_is_uint(v)) return cell_int(static_cast<int64_t>(yyjson_mut_get_uint(v)));
    if (yyjson_mut_is_sint(v)) return cell_int(yyjson_mut_get_sint(v));
    if (yyjson_mut_is_real(v)) return cell_real(yyjson_mut_get_real(v));
    if (yyjson_mut_is_str(v)) return cell_text(std::string(yyjson_mut_get_str(v), yyjson_mut_get_len(v)));
    return cell_text(py_repr(v));  // str() of a list or a dictionary is its repr
}

bool cell_is_number(const Cell& c) { return c.kind == CELL_INT || c.kind == CELL_REAL; }

// ---- traces -----------------------------------------------------------------------------------------------------------

Trace trace_new(TraceKind kind) {
    Trace t;
    t.kind = kind;
    t.x0 = 0.0;
    t.dx = 0.0;
    t.has_x = false;
    t.float32 = false;
    t.doc = std::shared_ptr<yyjson_mut_doc>(yyjson_mut_doc_new(nullptr), yyjson_mut_doc_free);
    t.info = yyjson_mut_obj(t.doc.get());
    return t;
}

size_t trace_points(const Trace& t) {
    if (t.kind == TRACE_TABLE) return t.rows.size();
    if (!t.values.empty()) return t.values[0].size();
    return t.has_x ? t.x.size() : 0;
}

double trace_x(const Trace& t, size_t i) {
    // numpy's x0 + arange(n) * dx: the product first, then the sum
    return t.has_x ? t.x[i] : t.x0 + static_cast<double>(i) * t.dx;
}

// The shortest digits of a number, as std::to_chars writes them (d.ddde+XX, a sign first if negative), laid out as
// Python's repr lays out a float: fixed from 1e-4 up to 1e16, else d.ddde+XX, always with a decimal point.
static std::string repr_layout(const char* buf, const char* end) {
    const char* p = buf;
    const bool neg = *p == '-';
    if (neg) ++p;
    const char* last = end;
    const char* e = std::find(p, last, 'e');
    char digits[24];
    size_t nd = 0;
    for (const char* q = p; q < e; ++q)
        if (*q != '.') digits[nd++] = *q;
    while (nd > 1 && digits[nd - 1] == '0') --nd;
    int exp10 = 0;
    const char* q = e + 1;
    const bool eneg = *q == '-';
    if (*q == '-' || *q == '+') ++q;
    for (; q < last; ++q) exp10 = exp10 * 10 + (*q - '0');
    if (eneg) exp10 = -exp10;
    std::string out;
    if (neg) out += '-';
    if (exp10 >= -4 && exp10 < 16) {
        if (exp10 >= 0) {
            const size_t ip = static_cast<size_t>(exp10) + 1;
            for (size_t i = 0; i < ip; ++i) out += i < nd ? digits[i] : '0';
            out += '.';
            if (nd > ip) out.append(digits + ip, nd - ip);
            else out += '0';
        } else {
            out += "0.";
            out.append(static_cast<size_t>(-exp10 - 1), '0');
            out.append(digits, nd);
        }
    } else {
        out += digits[0];
        if (nd > 1) {
            out += '.';
            out.append(digits + 1, nd - 1);
        }
        char ex[16];
        std::snprintf(ex, sizeof(ex), "e%c%02d", exp10 < 0 ? '-' : '+', exp10 < 0 ? -exp10 : exp10);
        out += ex;
    }
    return out;
}

std::string repr_float(double v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v < 0 ? "-inf" : "inf";
    if (v == 0.0) return std::signbit(v) ? "-0.0" : "0.0";
    // The shortest digits that read back to v (as Python's repr finds them), as d.ddde+XX.
    char buf[48];
    const auto r = std::to_chars(buf, buf + sizeof(buf), v, std::chars_format::scientific);
    return repr_layout(buf, r.ptr);
}

std::string repr_float32(float v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v < 0 ? "-inf" : "inf";
    if (v == 0.0f) return std::signbit(v) ? "-0.0" : "0.0";
    // The shortest digits that read back to the 32-bit v (numpy's repr of a float32), as d.ddde+XX.
    char buf[48];
    const auto r = std::to_chars(buf, buf + sizeof(buf), v, std::chars_format::scientific);
    return repr_layout(buf, r.ptr);
}

// _num: empty for None and for a value that is not finite, else repr(float(v)); a trace of 32-bit values (the lock-in
// history) in the shortest digits of its 32-bit value, about half as long (plan Section 54.7).
static void put_num(std::string* out, double v, bool f32 = false) {
    if (std::isfinite(v)) *out += f32 ? repr_float32(static_cast<float>(v)) : repr_float(v);
}

// The first value json.dumps(allow_nan=False) refuses, in the order it writes them: false if there is none.
static bool first_nonfinite(yyjson_mut_val* v, double* bad) {
    if (v == nullptr) return false;
    if (yyjson_mut_is_real(v)) {
        const double x = yyjson_mut_get_real(v);
        if (!std::isfinite(x)) {
            *bad = x;
            return true;
        }
        return false;
    }
    if (yyjson_mut_is_obj(v)) {
        yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(v);
        yyjson_mut_val* k;
        while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr)
            if (first_nonfinite(yyjson_mut_obj_iter_get_val(k), bad)) return true;
    } else if (yyjson_mut_is_arr(v)) {
        yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(v);
        yyjson_mut_val* e;
        while ((e = yyjson_mut_arr_iter_next(&it)) != nullptr)
            if (first_nonfinite(e, bad)) return true;
    }
    return false;
}

bool trace_csv(const Trace& t, std::string* out, std::string* error) {
    double bad = 0.0;
    if (first_nonfinite(t.info, &bad)) {
        *error = "Out of range float values are not JSON compliant: " + repr_float(bad);
        return false;
    }
    std::string& s = *out;
    s.clear();
    s += "# " + t.title + "\n";
    s += "# unit: " + t.unit + "\n";
    // the time the file is written, as the info's last two keys (interfaces.md, Section 37); a time series' builder
    // has put time_zero and time_zero_unix in the info itself where it knows them
    const double written = csv_time_now();
    const std::string when = "\"written\": \"" + csv_time_iso(written) + "\", \"written_unix\": " +
                             csv_time_unix(written);
    std::string info = py_json(t.info, -1);
    if (info.size() >= 2 && info.back() == '}') info = info.substr(0, info.size() - 1) + (info == "{}" ? "" : ", ") +
                                                       when + "}";
    s += "# info: " + info + "\n";
    if (t.kind == TRACE_TABLE) {
        // text fields quoted when they hold a comma (a meters quantity does), as datafiles.trace_csv does
        for (size_t c = 0; c < t.columns.size(); ++c) {
            if (c) s += ',';
            s += csv_escape(t.columns[c]);
        }
        s += '\n';
        for (const auto& row : t.rows) {
            for (size_t c = 0; c < row.size(); ++c) {
                if (c) s += ',';
                const Cell& v = row[c];
                if (v.kind == CELL_TEXT) s += csv_escape(v.text);
                else if (v.kind != CELL_NULL) put_num(&s, v.num);
            }
            s += '\n';
        }
        return true;
    }
    s += t.kind == TRACE_TIME ? "time_s" : "frequency_hz";
    for (const auto& c : t.columns) s += "," + csv_escape(c);
    s += '\n';
    const size_t n = trace_points(t);
    s.reserve(s.size() + n * (12 + 20 * t.values.size()));
    for (size_t i = 0; i < n; ++i) {
        s += repr_float(trace_x(t, i));
        for (size_t c = 0; c < t.values.size(); ++c) {
            s += ',';
            put_num(&s, t.values[c][i], t.float32 && !(c < t.exact.size() && t.exact[c]));
        }
        s += '\n';
    }
    return true;
}

// ---- snapshots ------------------------------------------------------------------------------------------------------

bool files_hdf5_available() { return rec_hdf5_available(); }

void history_init(SnapshotHistory* h) {
    h->items.clear();
    h->next_id = 1;
    h->autosave = true;
    h->formats = files_hdf5_available() ? std::vector<std::string>{"csv", "hdf5"} : std::vector<std::string>{"csv"};
}

// time.strftime(fmt, time.localtime(t)) or time.gmtime(t); t is floored to a second as Python does.
static std::string time_text(const char* fmt, double t, bool utc) {
    const std::time_t s = static_cast<std::time_t>(std::floor(t));
    std::tm tm{};
#ifdef _WIN32
    if (utc) gmtime_s(&tm, &s);
    else localtime_s(&tm, &s);
#else
    if (utc) gmtime_r(&s, &tm);
    else localtime_r(&s, &tm);
#endif
    char buf[64] = {};
    std::strftime(buf, sizeof(buf), fmt, &tm);
    return buf;
}

SnapshotItem* history_add(SnapshotHistory* h, std::shared_ptr<yyjson_mut_doc> settings_doc, yyjson_mut_val* settings,
                          std::vector<std::pair<std::string, Trace>> traces, double now) {
    const std::string base = time_text("snap-%Y%m%d-%H%M%S", now, false);
    auto taken = [h](const std::string& n) {
        for (const auto& s : h->items)
            if (s.snap.name == n) return true;
        return false;
    };
    std::string name = base;
    for (int k = 2; taken(name); ++k) name = base + "-" + std::to_string(k);
    SnapshotItem item;
    item.id = h->next_id++;
    item.saved = false;
    item.snap.name = name;
    item.snap.time_utc = time_text("%Y-%m-%dT%H:%M:%SZ", now, true);
    item.snap.settings_doc = std::move(settings_doc);
    item.snap.settings = settings;
    item.snap.traces = std::move(traces);
    if (h->items.size() >= kSnapshotHistory) h->items.pop_front();  // deque(maxlen=HISTORY)
    h->items.push_back(std::move(item));
    return &h->items.back();
}

SnapshotItem* history_find(SnapshotHistory* h, int64_t id) {
    for (auto& s : h->items)
        if (s.id == id) return &s;
    return nullptr;
}

bool history_discard(SnapshotHistory* h, int64_t id) {
    for (auto it = h->items.begin(); it != h->items.end(); ++it) {
        if (it->id == id) {
            h->items.erase(it);
            return true;
        }
    }
    return false;
}

bool history_save(SnapshotHistory* h, const std::string& folder, SnapshotItem* item, std::string* dir,
                  std::string* error) {
    if (item->saved) {
        *dir = item->saved_dir;
        return true;
    }
    const std::string name = item->snap.name;
    const std::string snaps = path_join(folder, "snapshots");
    for (int k = 2; path_exists(path_join(snaps, item->snap.name)); ++k) item->snap.name = name + "-" + std::to_string(k);
    if (!write_snapshot(folder, item->snap, h->formats, dir, error)) return false;
    item->saved = true;
    item->saved_dir = *dir;
    return true;
}

void history_state(yyjson_mut_doc* d, yyjson_mut_val* out, const SnapshotHistory& h) {
    yyjson_mut_val* items = yyjson_mut_arr(d);
    for (auto it = h.items.rbegin(); it != h.items.rend(); ++it) {
        const Snapshot& sn = it->snap;
        yyjson_mut_val* o = yyjson_mut_arr_add_obj(d, items);
        yyjson_mut_obj_add_int(d, o, "id", it->id);
        yyjson_mut_obj_add_strncpy(d, o, "name", sn.name.data(), sn.name.size());
        yyjson_mut_obj_add_strncpy(d, o, "time_utc", sn.time_utc.data(), sn.time_utc.size());
        if (it->saved) yyjson_mut_obj_add_strncpy(d, o, "saved", it->saved_dir.data(), it->saved_dir.size());
        else yyjson_mut_obj_add_null(d, o, "saved");
        std::vector<const std::pair<std::string, Trace>*> sorted;
        for (const auto& kt : sn.traces) sorted.push_back(&kt);
        std::sort(sorted.begin(), sorted.end(), [](const auto* a, const auto* b) { return a->first < b->first; });
        yyjson_mut_val* traces = yyjson_mut_obj_add_arr(d, o, "traces");
        for (const auto* kt : sorted) {
            yyjson_mut_val* e = yyjson_mut_arr_add_obj(d, traces);
            yyjson_mut_obj_add_strncpy(d, e, "key", kt->first.data(), kt->first.size());
            yyjson_mut_obj_add_strncpy(d, e, "title", kt->second.title.data(), kt->second.title.size());
            yyjson_mut_obj_add_uint(d, e, "points", trace_points(kt->second));
        }
    }
    yyjson_mut_obj_put(out, yyjson_mut_str(d, "items"), items);
    yyjson_mut_obj_put(out, yyjson_mut_str(d, "autosave"), yyjson_mut_bool(d, h.autosave));
    yyjson_mut_val* formats = yyjson_mut_arr(d);
    for (const auto& f : h.formats) yyjson_mut_arr_add_strncpy(d, formats, f.data(), f.size());
    yyjson_mut_obj_put(out, yyjson_mut_str(d, "formats"), formats);
    yyjson_mut_obj_put(out, yyjson_mut_str(d, "hdf5"), yyjson_mut_bool(d, files_hdf5_available()));
}

bool write_snapshot(const std::string& folder, const Snapshot& snap, const std::vector<std::string>& formats,
                    std::string* dir, std::string* error) {
    const std::string d = path_join(path_join(folder, "snapshots"), snap.name);
    // d.mkdir(parents=True, exist_ok=False)
    if (path_exists(d)) {
#ifdef _WIN32
        *error = py_oserror(ERROR_ALREADY_EXISTS, d);
#else
        *error = py_oserror(EEXIST, d);
#endif
        return false;
    }
    if (!make_dirs(d, error)) return false;
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* meta = yyjson_mut_obj(md);
    yyjson_mut_obj_add_strncpy(md, meta, "name", snap.name.data(), snap.name.size());
    yyjson_mut_obj_add_strncpy(md, meta, "time_utc", snap.time_utc.data(), snap.time_utc.size());
    std::vector<std::string> keys;
    for (const auto& kt : snap.traces) keys.push_back(kt.first);
    std::sort(keys.begin(), keys.end());
    yyjson_mut_val* tr = yyjson_mut_obj_add_arr(md, meta, "traces");
    for (const auto& k : keys) yyjson_mut_arr_add_strncpy(md, tr, k.data(), k.size());
    yyjson_mut_val* fm = yyjson_mut_obj_add_arr(md, meta, "formats");
    for (const auto& f : formats) yyjson_mut_arr_add_strncpy(md, fm, f.data(), f.size());
    yyjson_mut_obj_put(meta, yyjson_mut_str(md, "settings"),
                       snap.settings ? yyjson_mut_val_mut_copy(md, snap.settings) : yyjson_mut_null(md));
    const std::string text = py_json(meta, 1);
    yyjson_mut_doc_free(md);
    if (!write_text(path_join(d, "settings.json"), text, error)) return false;
    // the settings as a preset (plan Section 86.11), which the gear's Load lists with the data folder's presets
    if (!snap.preset.empty() && !write_text(path_join(d, "preset.json"), snap.preset, error)) return false;
    const auto has = [&formats](const char* f) { return std::find(formats.begin(), formats.end(), f) != formats.end(); };
    if (has("csv")) {
        for (const auto& kt : snap.traces) {
            std::string csv;
            if (!trace_csv(kt.second, &csv, error)) return false;
            if (!write_text(path_join(d, kt.first + ".csv"), csv, error)) return false;
        }
    }
    if (has("hdf5") && files_hdf5_available() && !write_hdf5(path_join(d, "snapshot.h5"), snap, error)) return false;
    *dir = d;
    return true;
}

// ---- HDF5 ----------------------------------------------------------------------------------------------------------

#ifdef GATEWAY_HAS_HDF5
// json.dumps(t["rows"], default=str): the cells with their Python types.
static std::string rows_json(const Trace& t) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* rows = yyjson_mut_arr(d);
    for (const auto& row : t.rows) {
        yyjson_mut_val* r = yyjson_mut_arr_add_arr(d, rows);
        for (const Cell& c : row) {
            switch (c.kind) {
            case CELL_NULL: yyjson_mut_arr_add_null(d, r); break;
            case CELL_BOOL: yyjson_mut_arr_add_bool(d, r, c.integer != 0); break;
            case CELL_INT: yyjson_mut_arr_add_sint(d, r, c.integer); break;
            case CELL_REAL: yyjson_mut_arr_add_real(d, r, c.num); break;
            case CELL_TEXT: yyjson_mut_arr_add_strncpy(d, r, c.text.data(), c.text.size()); break;
            }
        }
    }
    std::string s = py_json(rows, -1);
    yyjson_mut_doc_free(d);
    return s;
}

static std::string strings_json(const std::vector<std::string>& v) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const auto& s : v) yyjson_mut_arr_add_strncpy(d, a, s.data(), s.size());
    std::string out = py_json(a, -1);
    yyjson_mut_doc_free(d);
    return out;
}

namespace {

struct H5Id {
    hid_t id;
    herr_t (*close)(hid_t);
    ~H5Id() {
        if (id >= 0) close(id);
    }
    bool ok() const { return id >= 0; }
};

// A string attribute as h5py writes a str: a scalar of variable-length UTF-8 text.
bool h5_text_attribute(hid_t object, const char* key, const std::string& text) {
    const H5Id type{H5Tcopy(H5T_C_S1), H5Tclose};
    if (!type.ok() || H5Tset_cset(type.id, H5T_CSET_UTF8) < 0 || H5Tset_size(type.id, H5T_VARIABLE) < 0) return false;
    const H5Id space{H5Screate(H5S_SCALAR), H5Sclose};
    if (!space.ok()) return false;
    const H5Id attr{H5Acreate2(object, key, type.id, space.id, H5P_DEFAULT, H5P_DEFAULT), H5Aclose};
    const char* value = text.c_str();
    return attr.ok() && H5Awrite(attr.id, type.id, &value) >= 0;
}

// A scalar dataset of variable-length UTF-8 text (h5py's create_dataset(name, data=str)).
bool h5_text_dataset(hid_t group, const char* name, const std::string& text) {
    const H5Id type{H5Tcopy(H5T_C_S1), H5Tclose};
    if (!type.ok() || H5Tset_cset(type.id, H5T_CSET_UTF8) < 0 || H5Tset_size(type.id, H5T_VARIABLE) < 0) return false;
    const H5Id space{H5Screate(H5S_SCALAR), H5Sclose};
    if (!space.ok()) return false;
    const H5Id data{H5Dcreate2(group, name, type.id, space.id, H5P_DEFAULT, H5P_DEFAULT, H5P_DEFAULT), H5Dclose};
    const char* value = text.c_str();
    return data.ok() && H5Dwrite(data.id, type.id, H5S_ALL, H5S_ALL, H5P_DEFAULT, &value) >= 0;
}

// A gzip-compressed (level 4), chunked dataset of rank 1 or 2.
bool h5_numeric_dataset(hid_t group, const char* name, int rank, const hsize_t* shape, hid_t file_type,
                        hid_t mem_type, const void* data) {
    const H5Id space{H5Screate_simple(rank, shape, nullptr), H5Sclose};
    const H5Id props{H5Pcreate(H5P_DATASET_CREATE), H5Pclose};
    if (!space.ok() || !props.ok()) return false;
    hsize_t total = 1;
    for (int i = 0; i < rank; ++i) total *= shape[i];
    if (total > 0) {  // chunks cannot be larger than a fixed dimension: an empty dataset is stored as it is
        hsize_t chunk[2];
        for (int i = 0; i < rank; ++i) chunk[i] = std::min<hsize_t>(shape[i], 65536);
        if (H5Pset_chunk(props.id, rank, chunk) < 0 || H5Pset_deflate(props.id, 4) < 0) return false;
    }
    const H5Id ds{H5Dcreate2(group, name, file_type, space.id, H5P_DEFAULT, props.id, H5P_DEFAULT), H5Dclose};
    if (!ds.ok()) return false;
    return total == 0 || H5Dwrite(ds.id, mem_type, H5S_ALL, H5S_ALL, H5P_DEFAULT, data) >= 0;
}

bool h5_trace(hid_t file, const std::string& key, const Trace& t) {
    const H5Id g{H5Gcreate2(file, key.c_str(), H5P_DEFAULT, H5P_DEFAULT, H5P_DEFAULT), H5Gclose};
    if (!g.ok() || !h5_text_attribute(g.id, "title", t.title) || !h5_text_attribute(g.id, "unit", t.unit) ||
        !h5_text_attribute(g.id, "info_json", py_json(t.info, -1)) ||
        !h5_text_attribute(g.id, "columns", strings_json(t.columns)))
        return false;
    if (t.kind == TRACE_TABLE) return h5_text_dataset(g.id, "rows", rows_json(t));
    const size_t n = trace_points(t);
    const hsize_t shape[2] = {t.values.size(), n};
    bool ok;
    if (t.float32 && std::find(t.exact.begin(), t.exact.end(), true) == t.exact.end()) {
        std::vector<float> v;
        v.reserve(t.values.size() * n);
        for (const auto& row : t.values)
            for (double x : row) v.push_back(static_cast<float>(x));
        ok = h5_numeric_dataset(g.id, "values", 2, shape, H5T_IEEE_F32LE, H5T_NATIVE_FLOAT, v.data());
    } else {
        std::vector<double> v;
        v.reserve(t.values.size() * n);
        for (const auto& row : t.values) v.insert(v.end(), row.begin(), row.end());
        ok = h5_numeric_dataset(g.id, "values", 2, shape, H5T_IEEE_F64LE, H5T_NATIVE_DOUBLE, v.data());
    }
    std::vector<double> x(n);
    for (size_t i = 0; i < n; ++i) x[i] = trace_x(t, i);
    const hsize_t xs[1] = {n};
    return ok && h5_numeric_dataset(g.id, "x", 1, xs, H5T_IEEE_F64LE, H5T_NATIVE_DOUBLE, x.data()) &&
           h5_text_attribute(g.id, "x_unit", t.kind == TRACE_TIME ? "s" : "Hz");
}

}  // namespace
#endif

bool write_hdf5(const std::string& path, const Snapshot& snap, std::string* error) {
#ifdef GATEWAY_HAS_HDF5
    const std::lock_guard<std::mutex> lock(rec_hdf5_lock());  // HDF5 builds can be non-thread-safe
    const hid_t file = H5Fcreate(path.c_str(), H5F_ACC_TRUNC, H5P_DEFAULT, H5P_DEFAULT);
    if (file < 0) {
        *error = "Unable to create file (name = '" + path + "')";
        return false;
    }
    bool ok = h5_text_attribute(file, "name", snap.name) && h5_text_attribute(file, "time_utc", snap.time_utc) &&
              h5_text_attribute(file, "settings_json", snap.settings ? py_json(snap.settings, -1) : "null");
    for (const auto& kt : snap.traces) ok = ok && h5_trace(file, kt.first, kt.second);
    const bool closed = H5Fclose(file) >= 0;
    if (!ok || !closed) {
        *error = "the HDF5 snapshot could not be written: " + path;
        return false;
    }
    return true;
#else
    (void)path;
    (void)snap;
    *error = "HDF5 support is unavailable in this build.";
    return false;
#endif
}

// ---- the data folder ----------------------------------------------------------------------------------------------

// NAME_RE: ^[A-Za-z0-9._-]{1,80}$
static bool valid_part(const std::string& p) {
    if (p.empty() || p.size() > 80) return false;
    for (unsigned char c : p)
        if (!(std::isalnum(c) && c < 0x80) && c != '.' && c != '_' && c != '-') return false;
    return true;
}

// The parts of a path for a comparison as pathlib makes it: case-insensitive on Windows.
static std::vector<std::string> compare_parts(const fs::path& p) {
    std::vector<std::string> out;
    for (const auto& part : p) {
        std::string s = fs_text(part);
#ifdef _WIN32
        for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        if (s == "\\" || s == "/") s = "\\";
#endif
        out.push_back(s);
    }
    return out;
}

std::string files_inside(const std::string& folder, const std::string& rel) {
    if (rel.empty() || rel.find('\\') != std::string::npos || rel.find(':') != std::string::npos) return "";
    std::vector<std::string> parts;
    size_t start = 0;
    while (true) {
        const size_t slash = rel.find('/', start);
        parts.push_back(rel.substr(start, slash == std::string::npos ? std::string::npos : slash - start));
        if (slash == std::string::npos) break;
        start = slash + 1;
    }
    for (const auto& p : parts)
        if (!valid_part(p) || p == "." || p == "..") return "";
    std::error_code ec;
    const fs::path base = fs::weakly_canonical(fs::absolute(fs_path(folder), ec), ec);
    if (ec) return "";
    fs::path p = base;
    for (const auto& part : parts) p /= fs_path(part);
    p = fs::weakly_canonical(p, ec);
    if (ec) return "";
    const auto b = compare_parts(base), q = compare_parts(p);
    if (q.size() <= b.size() || !std::equal(b.begin(), b.end(), q.begin())) return "";
    return fs_text(p);
}

void snapshot_listing(yyjson_mut_doc* d, yyjson_mut_val* arr, const std::string& folder) {
    struct Snap {
        std::string name;
        double mtime;
        yyjson_mut_val* obj;
    };
    std::vector<Snap> snaps;
    std::error_code ec;
    const fs::path dir = fs_path(path_join(folder, "snapshots"));
    if (!fs::is_directory(dir, ec)) return;
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code e2;
        const std::string name = fs_text(it->path().filename());
        if (!it->is_directory(e2) || !valid_part(name)) continue;
        std::vector<std::pair<std::string, uint64_t>> files;
        for (fs::directory_iterator f(it->path(), e2), fend; !e2 && f != fend; f.increment(e2)) {
            std::error_code e3;
            if (!f->is_regular_file(e3)) continue;
            const uint64_t bytes = f->file_size(e3);
            if (!e3) files.emplace_back(fs_text(f->path().filename()), bytes);
        }
        std::sort(files.begin(), files.end());
        const auto modified = it->last_write_time(e2);
        const double mtime = e2 ? 0.0 :
            std::chrono::duration<double>(std::chrono::clock_cast<std::chrono::system_clock>(modified).time_since_epoch())
                .count();
        const RecordJson meta = rec_read_json(fs_text(it->path() / "settings.json"));
        yyjson_val* m = yyjson_doc_get_root(meta.get());
        if (!yyjson_is_obj(m)) m = nullptr;
        yyjson_mut_val* o = yyjson_mut_obj(d);
        yyjson_mut_obj_add_strncpy(d, o, "name", name.data(), name.size());
        yyjson_val* tu = m ? yyjson_obj_get(m, "time_utc") : nullptr;
        yyjson_mut_obj_put(o, yyjson_mut_str(d, "time_utc"), tu ? yyjson_val_mut_copy(d, tu) : yyjson_mut_str(d, ""));
        yyjson_mut_val* fl = yyjson_mut_obj_add_arr(d, o, "files");
        for (const auto& f : files) {
            yyjson_mut_val* e = yyjson_mut_arr_add_obj(d, fl);
            yyjson_mut_obj_add_strncpy(d, e, "file", f.first.data(), f.first.size());
            yyjson_mut_obj_add_uint(d, e, "bytes", f.second);
        }
        yyjson_val* tr = m ? yyjson_obj_get(m, "traces") : nullptr;
        yyjson_mut_obj_put(o, yyjson_mut_str(d, "traces"), tr ? yyjson_val_mut_copy(d, tr) : yyjson_mut_arr(d));
        yyjson_mut_obj_add_real(d, o, "mtime", mtime);
        snaps.push_back({name, mtime, o});
    }
    std::stable_sort(snaps.begin(), snaps.end(), [](const Snap& a, const Snap& b) { return a.mtime > b.mtime; });
    for (const auto& s : snaps) yyjson_mut_arr_append(arr, s.obj);
}

bool delete_snapshot(const std::string& folder, const std::string& name, std::string* error) {
    const std::string d = files_inside(folder, "snapshots/" + name);
    if (d.empty() || !path_is_dir(d)) {
        *error = "No snapshot " + name + " in the data folder.";
        return false;
    }
    std::error_code ec;
    fs::remove_all(fs_path(d), ec);
    if (ec) {
        *error = py_oserror(ec.value(), d);
        return false;
    }
    return true;
}

// ---- the user's files of the data folder (framework_plan.md, Section 86.18) ------------------------------------------

void data_files_listing(yyjson_mut_doc* d, yyjson_mut_val* arr, const std::string& folder) {
    struct File {
        std::string rel;
        uint64_t bytes;
        double mtime;
    };
    std::vector<File> files;
    std::error_code ec;
    for (fs::directory_iterator top(fs_path(folder), ec), tend; !ec && top != tend; top.increment(ec)) {
        std::error_code e2;
        if (top->is_symlink(e2) || !top->is_directory(e2)) continue;
        const std::string tname = fs_text(top->path().filename());
        if (tname[0] == '.' || rec_data_reserved(tname) || !rec_data_folder_part(tname)) continue;
        fs::recursive_directory_iterator it(top->path(), fs::directory_options::skip_permission_denied, e2), rend;
        for (; !e2 && it != rend && files.size() < 5000; it.increment(e2)) {
            std::error_code e3;
            const std::string name = fs_text(it->path().filename());
            if (it->is_symlink(e3)) {
                it.disable_recursion_pending();
                continue;
            }
            if (it->is_directory(e3)) {
                if (it.depth() >= 6 || name[0] == '.' || !rec_data_folder_part(name)) it.disable_recursion_pending();
                continue;
            }
            if (!it->is_regular_file(e3) || name[0] == '.' || name.ends_with(".part")) continue;
            std::string rel = tname;
            for (const auto& part : fs::relative(it->path(), top->path(), e3)) rel += "/" + fs_text(part);
            const uint64_t bytes = it->file_size(e3);
            const auto modified = it->last_write_time(e3);
            if (e3) continue;
            const double mtime = std::chrono::duration<double>(
                std::chrono::clock_cast<std::chrono::system_clock>(modified).time_since_epoch()).count();
            files.push_back({rel, bytes, mtime});
        }
    }
    std::sort(files.begin(), files.end(), [](const File& a, const File& b) { return a.rel < b.rel; });
    for (const File& f : files) {
        yyjson_mut_val* o = yyjson_mut_arr_add_obj(d, arr);
        yyjson_mut_obj_add_strncpy(d, o, "file", f.rel.data(), f.rel.size());
        yyjson_mut_obj_add_uint(d, o, "bytes", f.bytes);
        yyjson_mut_obj_add_real(d, o, "mtime", f.mtime);
    }
}

std::string data_file_of_user(const std::string& folder, const std::string& rel, std::string* error) {
    const size_t sep = rel.find_first_of("/\\");
    const std::string top = sep == std::string::npos ? "" : rel.substr(0, sep);
    if (top.empty() || rec_data_reserved(top)) {
        *error = "No file " + rel + " among the data folder's own files: they lie in its subfolders, not in " +
                 (top.empty() ? std::string("the folder itself") : top) + ".";
        return "";
    }
    const std::string p = rec_data_file(folder, rel);
    if (p.empty() || !path_is_file(p)) {
        *error = "No file " + rel + " in the data folder.";
        return "";
    }
    return p;
}

bool delete_data_file(const std::string& folder, const std::string& rel, std::string* error) {
    const std::string p = data_file_of_user(folder, rel, error);
    if (p.empty()) return false;
    std::error_code ec;
    fs::remove(fs_path(p), ec);
    if (ec) {
        *error = py_oserror(ec.value(), p);
        return false;
    }
    return true;
}

// ---- the newest frames of a stream ----------------------------------------------------------------------------------

void stream_history_init(StreamHistory* h, double seconds, uint32_t channels, uint64_t max_frames) {
    h->seconds = seconds;
    h->channels = channels;
    h->max_frames = max_frames;
    h->capacity = 0;
    h->values.clear();
    h->index.clear();
    h->n = 0;
    h->head = 0;
    h->rate = 0.0;
    h->has_end = false;
    h->end = 0;
    h->index_rate = 0.0;
}

static void history_clear(StreamHistory* h) {
    h->n = 0;
    h->head = 0;
    h->rate = 0.0;
    h->has_end = false;
}

uint64_t stream_history_frames_for(const StreamHistory* h, double rate) {
    // int(min(max_frames, max(1, round(seconds * rate)))): round() halves to even, as nearbyint does
    const double r = std::max(1.0, std::nearbyint(h->seconds * rate));
    return r >= static_cast<double>(h->max_frames) ? h->max_frames : static_cast<uint64_t>(r);
}

void stream_history_frames(const StreamHistory* h, std::vector<int64_t>* index, std::vector<float>* values) {
    index->resize(h->n);
    values->resize(h->n * h->channels);
    for (uint64_t i = 0; i < h->n; ++i) {
        const uint64_t k = (h->head + h->capacity - h->n + i) % h->capacity;
        (*index)[i] = h->index[k];
        std::memcpy(values->data() + i * h->channels, h->values.data() + k * h->channels, h->channels * sizeof(float));
    }
}

static void history_resize(StreamHistory* h, uint64_t capacity) {
    std::vector<int64_t> idx;
    std::vector<float> v;
    stream_history_frames(h, &idx, &v);
    const uint64_t keep = std::min<uint64_t>(idx.size(), capacity);
    h->values.assign(capacity * h->channels, 0.0f);
    h->index.assign(capacity, 0);
    const uint64_t skip = idx.size() - keep;
    for (uint64_t i = 0; i < keep; ++i) {
        h->index[i] = idx[skip + i];
        std::memcpy(h->values.data() + i * h->channels, v.data() + (skip + i) * h->channels, h->channels * sizeof(float));
    }
    h->capacity = capacity;
    h->n = keep;
    h->head = capacity ? keep % capacity : 0;
}

void stream_history_set_seconds(StreamHistory* h, double seconds) {
    h->seconds = seconds;
    if (h->rate != 0.0) history_resize(h, stream_history_frames_for(h, h->rate));
}

void stream_history_add(StreamHistory* h, int64_t first, double rate, const float* data, uint64_t frames,
                        uint32_t data_channels) {
    if (h->rate != rate || (h->has_end && first < h->end) || h->index_rate != 0.0) {
        history_clear(h);
        h->index_rate = 0.0;
        h->rate = rate;
        history_resize(h, stream_history_frames_for(h, rate));
    }
    h->has_end = true;
    h->end = first + static_cast<int64_t>(frames);  // the index after the newest frame, kept or not
    uint64_t skip = 0, m = frames;
    if (m > h->capacity) {  // only the newest frames of a batch longer than the ring
        skip = m - h->capacity;
        first += static_cast<int64_t>(skip);
        m = h->capacity;
    }
    const uint32_t copy = std::min(data_channels, h->channels);
    for (uint64_t i = 0; i < m; ++i) {
        const uint64_t pos = (h->head + i) % h->capacity;
        float* dst = h->values.data() + pos * h->channels;
        const float* src = data + (skip + i) * data_channels;
        for (uint32_t c = 0; c < h->channels; ++c) dst[c] = c < copy ? src[c] : 0.0f;
        h->index[pos] = first + static_cast<int64_t>(i);
    }
    h->head = (h->head + m) % h->capacity;
    h->n = std::min(h->capacity, h->n + m);
}

void stream_history_add_spaced(StreamHistory* h, int64_t first, int64_t step, double rate, double index_rate,
                               const float* data, uint64_t frames, uint32_t data_channels) {
    if (frames == 0 || step < 1 || !(rate > 0.0) || !(index_rate >= 0.0)) return;
    const bool fresh = h->index_rate != index_rate || (h->has_end && first < h->end) ||
                       (index_rate == 0.0 && h->rate != rate);  // by frame index, another rate is another time base
    if (fresh) {
        history_clear(h);
        h->index_rate = index_rate;
    }
    if (fresh || h->rate != rate) {
        // the ring holds the length at the highest rate since the history started: frames at a lower rate before
        // stay, and a download leaves out those older than the length (trace_lockin_stream)
        const uint64_t need = stream_history_frames_for(h, rate);
        if (fresh || need > h->capacity) history_resize(h, need);
        h->rate = rate;
    }
    h->has_end = true;
    h->end = first + static_cast<int64_t>(frames - 1) * step + 1;  // the index after the newest frame
    uint64_t skip = 0, m = frames;
    if (m > h->capacity) {  // only the newest frames of a batch longer than the ring
        skip = m - h->capacity;
        m = h->capacity;
    }
    // a channel the frames do not carry has no value: NaN, an empty cell, not a reading of zero (frames of an engine
    // from before the PLLs' columns; framework_plan.md, Section 92)
    const uint32_t copy = std::min(data_channels, h->channels);
    const float none = std::numeric_limits<float>::quiet_NaN();
    for (uint64_t i = 0; i < m; ++i) {
        const uint64_t pos = (h->head + i) % h->capacity;
        float* dst = h->values.data() + pos * h->channels;
        const float* src = data + (skip + i) * data_channels;
        for (uint32_t c = 0; c < h->channels; ++c) dst[c] = c < copy ? src[c] : none;
        h->index[pos] = first + static_cast<int64_t>(skip + i) * step;
    }
    h->head = (h->head + m) % h->capacity;
    h->n = std::min(h->capacity, h->n + m);
}

double stream_history_time(const StreamHistory* h, int64_t index) {
    const double per_s = h->index_rate > 0.0 ? h->index_rate : h->rate;
    return per_s > 0.0 ? static_cast<double>(index) / per_s : 0.0;
}
