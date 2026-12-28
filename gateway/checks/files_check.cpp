// The Files part (files.cpp, files_data.cpp, calexport.cpp) against the Python FilesService, datafiles and calexport
// (reference values from notes/framework/scripts_archive/gateway_port/reference_tools/files_reference.py in gateway/checks/data/files_*.json):
//
//   1. every trace's CSV download (/api/trace/{key}.csv) for the same inputs, built through the same stand-ins the
//      other parts' checks use (a results mapping and streams in shared memory, the parts' own functions), with the
//      default calibration and with a calibration loaded from a file in the data folder; the state's files record;
//   2. a sequence of the page's snapshot messages and POST /api/snapshot with a fixed clock and state message in a
//      temporary data folder: the messages, the history in the state, the files written, the listing, the zip and the
//      downloads of a snapshot; then the two reply lines, the Snapshots panel's files.message and the data folder's
//      files.folder_message (the deletions), their levels and their tags by the requesting page, one line left alone
//      by a reply on the other (the reference's deletion steps were edited by hand for this split, ui_audit.md FIL-10);
//      the downloads of the data folder's files with one byte range, If-Range and HEAD (server.cpp,
//      http_send_download), on a file whose name is not ASCII;
//   3. calexport on synthetic traces of every kind through stand-in calibrations, Python's float text and the CSV's
//      refusal of values that are not finite;
//   4. the lock-in history ring, the length limits through the lock-in part's page message, and the state's fields.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; the count failed at the
// end; the program exits 1 if any failed. Texts are compared whole; a difference prints the first position that differs.
#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "calexport.h"
#include "civetweb.h"
#include "csv_time.h"
#include "files.h"
#include "files_data.h"
#include "fra.h"
#include "gw.h"
#include "impedance_calc.h"
#include "lockin.h"
#include "meters.h"
#include "meters_log.h"
#include "modules.h"
#include "preview.h"
#include "record_files.h"

namespace fs = std::filesystem;

static int g_checks = 0, g_failed = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& reference,
                   const std::string& error, const std::string& tolerance) {
    ++g_checks;
    g_failed += !ok;
    std::printf("%s %s: value %s, reference %s, error %s, tolerance %s\n", ok ? "ok   " : "FAIL ", name.c_str(),
                value.c_str(), reference.c_str(), error.c_str(), tolerance.c_str());
}

static void check_int(const std::string& name, int64_t value, int64_t reference) {
    report(value == reference, name, std::to_string(value), std::to_string(reference),
           std::to_string(value - reference), "0");
}

static void check_num(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol || (std::isnan(value) && std::isnan(reference));
    report(ok, name, repr_float(value), repr_float(reference), repr_float(err), repr_float(tol));
}

static std::string clip(const std::string& s) {
    std::string out;
    for (char c : s.substr(0, 70)) out += c == '\n' ? '|' : c == '\r' ? '~' : c;
    return "\"" + out + "\"";
}

// Texts compared whole: the error is the first position that differs (-1 for equal texts), with the text from there.
static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    size_t k = 0;
    while (k < value.size() && k < reference.size() && value[k] == reference[k]) ++k;
    if (value == reference) {
        report(true, name, std::to_string(value.size()) + " characters",
               std::to_string(reference.size()) + " characters", "-1 (equal)", "0");
    } else {
        const size_t from = k > 20 ? k - 20 : 0;
        report(false, name, clip(value.substr(std::min(from, value.size()))),
               clip(reference.substr(std::min(from, reference.size()))), "first difference at " + std::to_string(k),
               "0");
    }
}

// ---- JSON of the reference -----------------------------------------------------------------------------------------

static yyjson_val* get(yyjson_val* v, const char* key) { return yyjson_obj_get(v, key); }
static double num(yyjson_val* v) { return yyjson_get_num(v); }
static std::string str(yyjson_val* v) {
    return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v), yyjson_get_len(v)) : "";
}

static yyjson_doc* load(const char* name) {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + name;
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), YYJSON_READ_ALLOW_INF_AND_NAN, nullptr, &err);
    if (d == nullptr) report(false, std::string("read ") + name, err.msg, "a JSON file", "1", "0");
    return d;
}

// json.dumps(v) of a reference value (Python's separators), for comparisons of whole records.
static std::string dumps(yyjson_val* v) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = py_json(v ? yyjson_val_mut_copy(d, v) : yyjson_mut_null(d), -1);
    yyjson_mut_doc_free(d);
    return s;
}

static std::string replace_all(std::string s, const std::string& from, const std::string& to) {
    if (from.empty()) return s;
    for (size_t p = s.find(from); p != std::string::npos; p = s.find(from, p + to.size())) s.replace(p, from.size(), to);
    return s;
}

// ---- the references in the platform's own form ---------------------------------------------------------------------
// The references were written on Windows, where the gateway writes its text files with CRLF line ends and its paths
// with backslashes, as the Python gateway did. Elsewhere it writes LF and slashes, so a reference is read there in
// that form, and the texts are still compared whole; on Windows each reference is used as it is.

static std::string native_eol(const std::string& ref) {
#ifdef _WIN32
    return ref;
#else
    return replace_all(ref, "\r\n", "\n");
#endif
}

// A JSON text's paths: the escaped backslash of a Windows path as the slash of the others.
static std::string native_json_paths(const std::string& ref) {
#ifdef _WIN32
    return ref;
#else
    return replace_all(ref, "\\\\", "/");
#endif
}

// The snapshots' listing with each file's size in the platform's line ends: less one byte per CRLF of the file's text
// in the reference's "files" where the gateway writes LF.
static std::string native_listing(yyjson_val* listing, yyjson_val* files) {
#ifdef _WIN32
    (void)files;
    return dumps(listing);
#else
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* l = yyjson_val_mut_copy(md, listing);
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(l);
    yyjson_mut_val* s;
    while ((s = yyjson_mut_arr_iter_next(&it)) != nullptr) {
        yyjson_val* texts = get(files, yyjson_mut_get_str(yyjson_mut_obj_get(s, "name")));
        yyjson_mut_arr_iter fi = yyjson_mut_arr_iter_with(yyjson_mut_obj_get(s, "files"));
        yyjson_mut_val* f;
        while ((f = yyjson_mut_arr_iter_next(&fi)) != nullptr) {
            yyjson_val* text = get(texts, yyjson_mut_get_str(yyjson_mut_obj_get(f, "file")));
            yyjson_mut_val* b = yyjson_mut_obj_get(f, "bytes");
            if (text == nullptr || b == nullptr || !yyjson_mut_is_uint(b)) continue;
            const std::string t = str(text);
            uint64_t crlf = 0;
            for (size_t k = 0; k + 1 < t.size(); ++k) crlf += t[k] == '\r' && t[k + 1] == '\n';
            yyjson_mut_set_uint(b, yyjson_mut_get_uint(b) - crlf);
        }
    }
    const std::string out = py_json(l, -1);
    yyjson_mut_doc_free(md);
    return out;
#endif
}

// A text compared equal outside its numbers, each number within a relative tolerance and of the same kind (integer or
// not), as impedance_check's check_layout: a last digit may differ where a value differs in its last bit, which the C
// libraries' pow, exp and log10 make happen between platforms.
static void check_text_numbers(const std::string& name, const std::string& v, const std::string& r, double tol) {
    size_t i = 0, j = 0;
    double worst = 0.0;
    std::string wv, wr;
    bool same = true;
    auto starts_number = [](const std::string& s, size_t k) {
        return k < s.size() && (std::isdigit(static_cast<unsigned char>(s[k])) ||
                                (s[k] == '-' && k + 1 < s.size() && std::isdigit(static_cast<unsigned char>(s[k + 1]))));
    };
    while (same && i < v.size() && j < r.size()) {
        if (starts_number(v, i) && starts_number(r, j)) {
            char *ev = nullptr, *er = nullptr;
            const double a = std::strtod(v.c_str() + i, &ev), b = std::strtod(r.c_str() + j, &er);
            const size_t ni = static_cast<size_t>(ev - v.c_str()), nj = static_cast<size_t>(er - r.c_str());
            const bool int_a = v.substr(i, ni - i).find_first_of(".eE") == std::string::npos;
            const bool int_b = r.substr(j, nj - j).find_first_of(".eE") == std::string::npos;
            const double e = int_a != int_b ? INFINITY : a == b ? 0.0 : std::fabs(a - b) / (std::fabs(b) + 1e-300);
            if (e > worst) {
                worst = e;
                wv = v.substr(i, ni - i);
                wr = r.substr(j, nj - j);
            }
            i = ni;
            j = nj;
        } else if (v[i] == r[j]) {
            ++i;
            ++j;
        } else {
            same = false;
            wv = clip(v.substr(i > 10 ? i - 10 : 0));
            wr = clip(r.substr(j > 10 ? j - 10 : 0));
        }
    }
    same = same && i == v.size() && j == r.size();
    char eb[32], tb[32];
    std::snprintf(eb, sizeof(eb), "%.3g", same ? worst : INFINITY);
    std::snprintf(tb, sizeof(tb), "%.3g", tol);
    report(same && worst <= tol, name + " (equal outside the numbers)", wv.empty() ? "equal" : wv,
           wr.empty() ? "equal" : wr, eb, tb);
}

// ---- HTTP ------------------------------------------------------------------------------------------------------------

struct Reply {
    int status = 0;
    std::string body, attachment;
    std::map<std::string, std::string> headers;  // by name as sent
};

// A reply header, "" when absent.
static std::string header(const Reply& r, const char* name) {
    const auto it = r.headers.find(name);
    return it == r.headers.end() ? std::string() : it->second;
}

// A request with headers, each line ending in CRLF, added to the request's own.
static Reply http(int port, const char* method, const std::string& path, const std::string& headers = "") {
    char err[160] = {};
    Reply out;
    mg_connection* c = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                                   "%s %s HTTP/1.0\r\nHost: localhost\r\n%s"
                                   "Content-Length: 0\r\nConnection: close\r\n\r\n",
                                   method, path.c_str(), headers.c_str());
    if (!c) {
        std::printf("HTTP request failed: %s\n", err);
        return out;
    }
    const mg_response_info* info = mg_get_response_info(c);
    if (info) {
        out.status = info->status_code;
        for (int i = 0; i < info->num_headers; ++i) {
            out.headers[info->http_headers[i].name] = info->http_headers[i].value;
            if (std::strcmp(info->http_headers[i].name, "Content-Disposition") == 0)
                out.attachment = info->http_headers[i].value;
        }
    }
    char data[8192];
    int n;
    while ((n = mg_read(c, data, sizeof(data))) > 0) out.body.append(data, static_cast<size_t>(n));
    mg_close_connection(c);
    return out;
}

// A CSV of a trace: its comment lines (# ...) and its rows of numbers (an empty cell as NaN), the header skipped.
struct CsvText {
    std::vector<std::string> comments;
    std::vector<std::vector<double>> rows;
};

static CsvText csv_parse(const std::string& text) {
    CsvText out;
    bool header = true;
    size_t at = 0;
    while (at < text.size()) {
        size_t end = text.find('\n', at);
        if (end == std::string::npos) end = text.size();
        std::string line = text.substr(at, end - at);
        at = end + 1;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        if (line[0] == '#') {
            out.comments.push_back(line);
            continue;
        }
        if (header) {  // the column names
            header = false;
            continue;
        }
        std::vector<double> row;
        size_t c = 0;
        while (c <= line.size()) {
            size_t e = line.find(',', c);
            if (e == std::string::npos) e = line.size();
            const std::string cell = line.substr(c, e - c);
            row.push_back(cell.empty() ? NAN : std::atof(cell.c_str()));
            c = e + 1;
        }
        out.rows.push_back(std::move(row));
    }
    return out;
}

// A number after "key": in a comment line (the info's JSON); NaN without one.
static double info_num(const CsvText& t, const std::string& key) {
    for (const std::string& l : t.comments) {
        const size_t at = l.find("\"" + key + "\": ");
        if (at != std::string::npos) return std::atof(l.c_str() + at + key.size() + 4);
    }
    return NAN;
}

// The spectrum's Save CSV in the density view (framework_plan.md, Section 60) against the power file.
static void check_spectrum_density(int port) {
    const Reply pw = http(port, "GET", "/api/trace/spectrum.csv");
    const Reply dn = http(port, "GET", "/api/trace/spectrum.csv?units=density");
    check_int("density view: spectrum.csv?units=density, HTTP status", dn.status, 200);
    if (pw.status != 200 || dn.status != 200) return;
    const CsvText a = csv_parse(pw.body), b = csv_parse(dn.body);
    const double enbw_bins = info_num(a, "enbw_bins"), dx = a.rows.size() > 1 ? a.rows[1][0] - a.rows[0][0] : NAN;
    const double enbw_hz = info_num(b, "enbw_hz");
    check_num("density view: the info's enbw_hz, ENBW in bins x the bin width (Hz)", enbw_hz, enbw_bins * dx,
              1e-9 * enbw_bins * dx);
    check_int("density view: the unit line (1 = dBFS/sqrt(Hz))",
              std::find(b.comments.begin(), b.comments.end(), "# unit: dBFS/sqrt(Hz)") != b.comments.end() ? 1 : 0, 1);
    check_int("density view: as many rows as the power file", static_cast<int64_t>(b.rows.size()),
              static_cast<int64_t>(a.rows.size()));
    double err = 0.0;
    int64_t kept = 0, values = 0;
    const double shift = -10.0 * std::log10(enbw_hz);
    for (size_t i = 0; i < a.rows.size() && i < b.rows.size(); ++i)
        for (size_t c = 1; c < a.rows[i].size() && c < b.rows[i].size(); ++c) {
            const double x = a.rows[i][c], y = b.rows[i][c];
            if (std::isnan(x)) continue;
            ++values;
            if (x <= -299.0) {
                kept += y == x ? 1 : 0;
                continue;
            }
            err = std::fmax(err, std::fabs(y - (x + shift)));
        }
    check_num("density view: every value the power file's less 10 log10(enbw_hz), largest error (dB)", err, 0.0, 1e-9);
    check_int("density view: values compared", values > 0 ? 1 : 0, 1);
    int64_t stand_ins = 0;
    for (const auto& r : a.rows)
        for (size_t c = 1; c < r.size(); ++c) stand_ins += r[c] <= -299.0 ? 1 : 0;
    check_int("density view: -300 kept where the power file has it", kept, stand_ins);
}

// The spectrum's Save CSV on the linear level axis (framework_plan.md, Section 96) against the dB file: every level L
// written as the rms amplitude 10^(L/20) / sqrt(2) FS, -300 as 0; the density view likewise in FS rms/sqrt(Hz); and the
// conversion of one value, the signed cross row (cross form 5) included.
static void check_spectrum_linear(int port) {
    const Reply pw = http(port, "GET", "/api/trace/spectrum.csv");
    const Reply ln = http(port, "GET", "/api/trace/spectrum.csv?axis=linear");
    const Reply dl = http(port, "GET", "/api/trace/spectrum.csv?units=density&axis=linear");
    const Reply dn = http(port, "GET", "/api/trace/spectrum.csv?units=density");
    check_int("linear axis: spectrum.csv?axis=linear, HTTP status", ln.status, 200);
    check_int("linear axis, density view: HTTP status", dl.status, 200);
    if (pw.status == 200 && ln.status == 200 && dl.status == 200 && dn.status == 200) {
        const CsvText a = csv_parse(pw.body), b = csv_parse(ln.body), c = csv_parse(dl.body), e = csv_parse(dn.body);
        const auto has = [](const CsvText& t, const char* line) {
            return std::find(t.comments.begin(), t.comments.end(), std::string(line)) != t.comments.end() ? 1 : 0;
        };
        check_int("linear axis: the unit line (1 = FS rms)", has(b, "# unit: FS rms"), 1);
        check_int("linear axis, density view: the unit line (1 = FS rms/sqrt(Hz))", has(c, "# unit: FS rms/sqrt(Hz)"), 1);
        check_int("linear axis: as many rows as the dB file", static_cast<int64_t>(b.rows.size()),
                  static_cast<int64_t>(a.rows.size()));
        // the largest relative error of the amplitudes against the dB files' levels, and the zeros for -300
        const auto compare = [](const CsvText& db, const CsvText& lin, int64_t* zeros, int64_t* stand_ins) {
            double err = 0.0;
            for (size_t i = 0; i < db.rows.size() && i < lin.rows.size(); ++i)
                for (size_t k = 1; k < db.rows[i].size() && k < lin.rows[i].size(); ++k) {
                    const double x = db.rows[i][k], y = lin.rows[i][k];
                    if (std::isnan(x)) continue;
                    if (x <= -299.0) {
                        ++*stand_ins;
                        *zeros += y == 0.0 ? 1 : 0;
                        continue;
                    }
                    const double want = std::pow(10.0, x / 20.0) / std::sqrt(2.0);
                    err = std::fmax(err, std::fabs(y - want) / want);
                }
            return err;
        };
        int64_t zeros = 0, stand_ins = 0;
        check_num("linear axis: every value 10^(L/20)/sqrt(2) of the dB file's level, largest relative error",
                  compare(a, b, &zeros, &stand_ins), 0.0, 1e-9);
        check_int("linear axis: 0 where the dB file has -300", zeros, stand_ins);
        zeros = stand_ins = 0;
        check_num("linear axis, density view: every value from the density file's level, largest relative error",
                  compare(e, c, &zeros, &stand_ins), 0.0, 1e-9);
    }
    const double pi = 3.14159265358979323846, x = 0.25 * 0.25 * std::cos(pi / 4.0);  // 2 Re G for core_checks' pair
    check_num("one value: 0 dBFS on the linear axis (FS rms, 1/sqrt(2))", spectrum_csv_value(0.0, 0.0, true, false),
              1.0 / std::sqrt(2.0), 1e-15);
    check_num("one value: -20 dBFS less a density shift of 10 dB, linear", spectrum_csv_value(-20.0, -10.0, true, false),
              std::pow(10.0, -1.5) / std::sqrt(2.0), 1e-15);
    check_num("one value: -300 on the linear axis", spectrum_csv_value(-300.0, 0.0, true, false), 0.0, 0.0);
    check_num("one value: -300 in dB, kept with a density shift", spectrum_csv_value(-300.0, -10.0, false, false), -300.0,
              0.0);
    check_num("signed row: 2 Re G = -0.0442 FS^2 on the linear axis, -sqrt(|x|/2)",
              spectrum_csv_value(-x, 0.0, true, true), -std::sqrt(x / 2.0), 1e-15);
    check_num("signed row: the same positive, in dB (10 log10 x)", spectrum_csv_value(x, 0.0, false, true),
              10.0 * std::log10(x), 1e-12);
    check_num("signed row: negative, in dB (-300)", spectrum_csv_value(-x, 0.0, false, true), -300.0, 0.0);
    check_num("signed row: a density shift of -10 dB scales x by 0.1 before the root",
              spectrum_csv_value(0.02, -10.0, true, true), std::sqrt(0.002 / 2.0), 1e-15);
}


// ---- the stand-ins ---------------------------------------------------------------------------------------------------

static double g_t0 = 0.0;
static double fixed_clock() { return g_t0; }

// A page message handled as the gateway handles one from a page.
static void handle(const char* kind, const std::string& text) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "parse of " + text, "not parsed", "parsed", "1", "0");
        return;
    }
    gw_lock();
    gw_handle(kind, &m);
    gw_unlock();
    msg_free(&m);
}

// The state message's field as json.dumps writes it, the data folder written as <DATA>.
static std::string state_field(const char* key, const std::string& data_escaped) {
    gw_lock();
    const std::string st = gw_state_message();
    gw_unlock();
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    const std::string out = d ? dumps(get(yyjson_doc_get_root(d), key)) : "";
    yyjson_doc_free(d);
    return replace_all(out, data_escaped, "<DATA>");
}

static void check_csvs(int port, yyjson_val* csv, const std::string& round) {
    size_t i, n;
    yyjson_val *k, *v;
    yyjson_obj_foreach(csv, i, n, k, v) {
        const std::string key = yyjson_get_str(k);
        const Reply r = http(port, "GET", "/api/trace/" + key + ".csv");
        if (yyjson_is_null(v)) {
            check_int(round + ": " + key + ".csv without a result: HTTP status", r.status, 404);
            check_text(round + ": " + key + ".csv without a result: text", r.body, "no " + key + " result yet");
            continue;
        }
        check_int(round + ": " + key + ".csv: HTTP status", r.status, 200);
        check_text_numbers(round + ": " + key + ".csv", r.body, str(v), 1e-12);
    }
}

// The lock-in history's fields of the state's lockin record.
static void check_lockin_state(const std::string& name, yyjson_val* ref) {
    gw_lock();
    const std::string st = gw_state_message();
    gw_unlock();
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    yyjson_val* lk = get(yyjson_doc_get_root(d), "lockin");
    check_num(name + ": history_s (s)", num(get(lk, "history_s")), num(get(ref, "history_s")), 0.0);
    check_int(name + ": history_frames", static_cast<int64_t>(num(get(lk, "history_frames"))),
              static_cast<int64_t>(num(get(ref, "history_frames"))));
    check_int(name + ": history_kept", static_cast<int64_t>(num(get(lk, "history_kept"))),
              static_cast<int64_t>(num(get(ref, "history_kept"))));
    check_int(name + ": history_capped (1 = yes)", yyjson_get_bool(get(lk, "history_capped")),
              yyjson_get_bool(get(ref, "history_capped")));
    yyjson_doc_free(d);
}

// A trace from the reference's description (files_reference.py, calexport_cases).
static Trace trace_of(yyjson_val* t) {
    const std::string kind = str(get(t, "kind"));
    Trace out = trace_new(kind == "time" ? TRACE_TIME : kind == "frequency" ? TRACE_FREQUENCY : TRACE_TABLE);
    out.title = str(get(t, "title"));
    out.unit = str(get(t, "unit"));
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(get(t, "columns"), i, n, v) out.columns.push_back(str(v));
    if (out.kind == TRACE_TABLE) {
        yyjson_val* row;
        yyjson_arr_foreach(get(t, "rows"), i, n, row) {
            std::vector<Cell> cells;
            size_t j, m;
            yyjson_val* c;
            yyjson_arr_foreach(row, j, m, c) {
                const std::string ty = str(get(c, "t"));
                yyjson_val* x = get(c, "v");
                if (ty == "r") cells.push_back(cell_real(num(x)));
                else if (ty == "i") cells.push_back(cell_int(yyjson_get_sint(x)));
                else if (ty == "b") cells.push_back(cell_bool(yyjson_get_bool(x)));
                else if (ty == "s") cells.push_back(cell_text(str(x)));
                else cells.push_back(cell_null());
            }
            out.rows.push_back(cells);
        }
    } else {
        out.x0 = num(get(t, "x0"));
        out.dx = num(get(t, "dx"));
        out.float32 = yyjson_get_bool(get(t, "float32"));
        if (yyjson_val* x = get(t, "x")) {
            out.has_x = true;
            yyjson_arr_foreach(x, i, n, v) out.x.push_back(num(v));
        }
        yyjson_val* row;
        yyjson_arr_foreach(get(t, "values"), i, n, row) {
            std::vector<double> r;
            size_t j, m;
            yyjson_val* c;
            yyjson_arr_foreach(row, j, m, c) r.push_back(out.float32 ? static_cast<float>(num(c)) : num(c));
            out.values.push_back(r);
        }
    }
    size_t j, m;
    yyjson_val *k, *x;
    yyjson_obj_foreach(get(t, "info"), j, m, k, x)
        yyjson_mut_obj_put(out.info, yyjson_mut_strcpy(out.doc.get(), yyjson_get_str(k)),
                           yyjson_val_mut_copy(out.doc.get(), x));
    return out;
}

static CalExportSource source_of(yyjson_val* s) {
    CalExportSource out;
    out.name = str(get(s, "name"));
    out.f_cal_hz = num(get(s, "f_cal_hz"));
    out.volume_ok = yyjson_get_bool(get(s, "volume_ok"));
    out.volume_message = str(get(s, "volume_message"));
    out.compensation_on = yyjson_get_bool(get(s, "compensation_on"));
    const double nan = std::nan("");
    size_t i, n;
    yyjson_val* e;
    yyjson_arr_foreach(get(s, "inputs"), i, n, e) {
        yyjson_val* k = get(e, "k_v_per_fs");
        yyjson_val* l = get(e, "fs_spl_db");
        out.inputs.push_back({static_cast<int>(num(get(e, "channel"))), yyjson_is_num(k) ? num(k) : nan,
                              yyjson_is_num(l) ? num(l) : nan});
    }
    yyjson_arr_foreach(get(s, "outputs"), i, n, e) {
        yyjson_val* k = get(e, "k_v_per_fs");
        out.outputs.push_back({static_cast<int>(num(get(e, "channel"))), yyjson_is_num(k) ? num(k) : nan, nan});
    }
    yyjson_arr_foreach(get(s, "demods"), i, n, e) {
        if (yyjson_is_arr(e)) out.demods.push_back({true, num(yyjson_arr_get(e, 0)), num(yyjson_arr_get(e, 1))});
        else out.demods.push_back({false, 0.0, 0.0});
    }
    return out;
}

// ---- 1. the traces -------------------------------------------------------------------------------------------------

struct Mappings {
    SharedMapping results{}, input{}, output{}, lockin{};
    StreamViews in{}, out{}, lk{};
    std::string prefix;
};

static bool make_mappings(yyjson_val* inputs, Mappings* mp) {
    char err[160] = {};
    const ResultSlotRequest slots[] = {{RES_SCOPE, 0, 2, 64, "scope"},
                                       {RES_SPECTRUM, 0, 3, 33, "spectrum"},  // 33: the correlation's row
                                       {RES_LOCKIN, 0, 13, 32, "lockin"},
                                       {RES_METERS, 0, 2, 48, "meters"}};
    const uint64_t rbytes = results_layout_bytes(slots, 4);
    const uint64_t sbytes = stream_layout(1024, 2, 16).total_bytes;
    const uint64_t lbytes = stream_layout(1024, 16, 64).total_bytes;
    const bool made = shm_create(&mp->results, (mp->prefix + "-results").c_str(), rbytes, err, sizeof(err)) &&
                      results_init(mp->results.base, rbytes, slots, 4, 1) &&
                      shm_create(&mp->input, (mp->prefix + "-input").c_str(), sbytes, err, sizeof(err)) &&
                      stream_init(mp->input.base, sbytes, 1, 48000, 2, 1024, 512, 16, &mp->in) &&
                      shm_create(&mp->output, (mp->prefix + "-output").c_str(), sbytes, err, sizeof(err)) &&
                      stream_init(mp->output.base, sbytes, 1, 48000, 2, 1024, 512, 16, &mp->out) &&
                      shm_create(&mp->lockin, (mp->prefix + "-lockin").c_str(), lbytes, err, sizeof(err)) &&
                      stream_init(mp->lockin.base, lbytes, 1, 100, 16, 1024, 32, 64, &mp->lk);
    if (!made) {
        report(false, "shared-memory stand-ins created", err, "created", "1", "0");
        return false;
    }
    // the input frames, from index 0
    std::vector<float> frames;
    size_t i, n;
    yyjson_val *row, *x;
    yyjson_arr_foreach(get(inputs, "frames"), i, n, row) {
        frames.push_back(static_cast<float>(num(yyjson_arr_get(row, 0))));
        frames.push_back(static_cast<float>(num(yyjson_arr_get(row, 1))));
    }
    ring_write(&mp->in.ring, frames.data(), frames.size() / 2);
    // the scope's trace (a min/max display of two points: the CSV reads the input ring)
    yyjson_val* sc = get(inputs, "scope");
    ResultBuffer* b = results_begin(mp->results.base, 0);
    b->kind = RES_SCOPE;
    b->channels = 2;
    b->points = 2;
    b->flags = RESF_MINMAX | (yyjson_get_bool(get(sc, "triggered")) ? RESF_TRIGGERED : 0u);
    b->first_index = static_cast<uint64_t>(num(get(sc, "first_index")));
    b->end_index = static_cast<uint64_t>(num(get(sc, "end_index")));
    b->x0 = num(get(sc, "x0"));
    b->dx = 1e-4;
    results_publish(mp->results.base, 0, b);
    // the spectrum
    yyjson_val* sp = get(inputs, "spectrum");
    b = results_begin(mp->results.base, 1);
    b->kind = RES_SPECTRUM;
    b->channels = static_cast<uint32_t>(yyjson_arr_size(get(sp, "values")));
    b->points = static_cast<uint32_t>(yyjson_arr_size(yyjson_arr_get(get(sp, "values"), 0)));
    b->flags = yyjson_get_bool(get(sp, "cross")) ? RESF_CROSS : 0u;
    b->x0 = num(get(sp, "x0"));
    b->dx = num(get(sp, "dx"));
    b->nfft = static_cast<uint32_t>(num(get(sp, "nfft")));
    b->window = static_cast<uint32_t>(num(get(sp, "window")));
    b->segments = static_cast<uint64_t>(num(get(sp, "segments")));
    b->enbw_bins = num(get(sp, "enbw_bins"));
    b->sample_rate = num(get(sp, "sample_rate"));
    float* v = results_values(b);
    yyjson_arr_foreach(get(sp, "values"), i, n, row) {
        size_t j, m;
        yyjson_arr_foreach(row, j, m, x) *v++ = static_cast<float>(num(x));
    }
    results_publish(mp->results.base, 1, b);
    // the lock-in's snapshot, naming the lock-in stream
    b = results_begin(mp->results.base, 2);
    b->kind = RES_LOCKIN;
    b->channels = 13;
    b->points = 16;
    b->dx = num(get(inputs, "lockin_dx"));
    unsigned char* hb = reinterpret_cast<unsigned char*>(b);
    const std::string lname = mp->prefix + "-lockin";
    std::memset(hb + 160, 0, 64);
    std::memcpy(hb + 160, lname.data(), std::min<size_t>(lname.size(), 63));
    double* dv = reinterpret_cast<double*>(results_values(b));
    yyjson_arr_foreach(get(inputs, "lockin_rows"), i, n, x) dv[i] = num(x);
    results_publish(mp->results.base, 2, b);
    ResultBuffer* b_lockin = b;
    // the meters
    yyjson_val* mh = get(inputs, "meter_h");
    b = results_begin(mp->results.base, 3);
    b->kind = RES_METERS;
    b->channels = 2;
    b->points = 48;
    b->first_index = static_cast<uint64_t>(num(get(mh, "first_index")));
    b->end_index = static_cast<uint64_t>(num(get(mh, "end_index")));
    b->sample_rate = num(get(mh, "sample_rate"));
    b->dx = num(get(mh, "dx"));
    v = results_values(b);
    yyjson_arr_foreach(get(inputs, "meter_rows"), i, n, row) {
        size_t j, m;
        yyjson_arr_foreach(row, j, m, x) *v++ = static_cast<float>(num(x));
    }
    results_publish(mp->results.base, 3, b);
    // the lock-in stream: each value says where it came from, (index x 16 + channel) / 1000; a demodulator that the
    // snapshot has off carries NaN, as the engine writes it (interfaces.md, Section 16.2)
    const double* rows = reinterpret_cast<const double*>(results_values(b_lockin));
    for (uint64_t f = 0; f < 1024; ++f)
        for (uint32_t k = 0; k < 16; ++k) {
            const bool on = (static_cast<int64_t>(rows[(k / 2) * 16]) & 1) != 0;
            mp->lk.ring.data[f * 16 + k] =
                on ? static_cast<float>((f * 16 + k) * 0.001) : std::numeric_limits<float>::quiet_NaN();
        }
    return true;
}

static void set_up_parts(yyjson_val* inputs, Mappings* mp) {
    gw_lock();
    G->stream = stream_open((mp->prefix + "-input").c_str());
    G->results = results_open((mp->prefix + "-results").c_str());
    const bool attached = G->stream != nullptr && G->results != nullptr;
    if (attached) main_send_traces();
    // the lock-in: the first pass opens the stream and starts its reader at the write count, the next reads the frames
    const uint64_t first = static_cast<uint64_t>(num(get(inputs, "lockin_first")));
    const uint64_t count = static_cast<uint64_t>(num(get(inputs, "lockin_frames")));
    mp->lk.ring.counts->write_count.store(first);
    lockin_tick(1000.0);
    mp->lk.ring.counts->write_count.store(first + count);
    lockin_tick(1000.05);
    // the Generator page's preview: its newest trace and spectrum as the monitor holds them
    const bool opened = preview_open((mp->prefix + "-output").c_str(), 1);
    size_t i, n;
    yyjson_val *row, *x;
    if (opened) {
        OutputMonitor* mon = preview_monitor();
        mon->scope.last_raw.clear();
        yyjson_arr_foreach(get(inputs, "out_raw"), i, n, row) {
            mon->scope.last_raw.push_back(static_cast<float>(num(yyjson_arr_get(row, 0))));
            mon->scope.last_raw.push_back(static_cast<float>(num(yyjson_arr_get(row, 1))));
        }
        mon->scope.has_last_raw = true;
        mon->scope.last.x0 = num(get(inputs, "out_x0"));
        mon->scope.has_last = true;
        // powers that give the reference's dBFS rows exactly: p = 0.5 10^(L/10) (spectrum_dbfs)
        yyjson_val* os = get(inputs, "out_spectrum");
        Spectrum& s = mon->spectrum;
        s.nfft = static_cast<uint32_t>(num(get(os, "nfft")));
        s.scale.assign(s.nfft / 2 + 1, 1.0);
        s.acc.clear();
        yyjson_arr_foreach(get(inputs, "out_db"), i, n, row) {
            size_t j, m;
            yyjson_arr_foreach(row, j, m, x) s.acc.push_back(0.5 * std::pow(10.0, num(x) / 10));
        }
        s.has_acc = true;
        s.has_accx = false;
        s.segments = static_cast<int64_t>(num(get(os, "segments")));
    }
    // the newest impulse response of a swept measurement
    yyjson_val* im = get(inputs, "impulse");
    FraImpulse imp{};
    imp.run = static_cast<uint64_t>(num(get(im, "run")));
    imp.level_dbfs = num(get(im, "level_dbfs"));
    imp.low_hz = num(get(im, "low_hz"));
    imp.high_hz = num(get(im, "high_hz"));
    imp.sweep_s = num(get(im, "sweep_s"));
    imp.tail_s = num(get(im, "tail_s"));
    imp.first_frame = static_cast<int64_t>(num(get(im, "first_frame")));
    imp.peak_frame = static_cast<int64_t>(num(get(im, "peak_frame")));
    imp.sample_rate = static_cast<int32_t>(num(get(im, "sample_rate")));
    imp.output = static_cast<uint32_t>(num(get(im, "output")));
    imp.response = static_cast<uint32_t>(num(get(im, "response")));
    imp.reference = static_cast<int32_t>(num(get(im, "reference")));
    imp.excitation = static_cast<uint32_t>(num(get(im, "excitation")));
    yyjson_arr_foreach(get(im, "samples"), i, n, x) imp.samples.push_back(static_cast<float>(num(x)));
    imp.end_frame = imp.first_frame + static_cast<int64_t>(imp.samples.size());
    fra_set_impulse_for_check(&imp);
    gw_unlock();
    check_int("stand-ins: input stream and results mapping attached (1 = yes)", attached, 1);
    check_int("stand-ins: output monitor opened (1 = yes)", opened, 1);
    check_int("stand-ins: frames the lock-in part gave the history (registered in wiring.cpp)",
              static_cast<int64_t>(files_lockin_history().n), static_cast<int64_t>(count));
}

// The correlation's trace (framework_plan.md, Section 91): the whole row against lag, and in its header the pair, the
// lags the peak is sought in (0.7 of the record's N/4 each side) and the delay readout, artifacts beyond them left out.
// Run last: it replaces the spectrum the other checks read.
static void check_correlation_trace(int port, Mappings* mp) {
    const double fs = 48000.0;
    const uint32_t nfft = 64, n = nfft / 2 + 1, centre = nfft / 4;  // 33 lags, -16 to +16 frames
    ResultBuffer* b = results_begin(mp->results.base, 1);
    b->kind = RES_SPECTRUM;
    b->channels = 3;
    b->points = n;
    b->flags = RESF_CROSS;
    b->cross_form = 3;
    b->cross_a = 0;
    b->cross_b = 1;
    b->x0 = 0.0;
    b->dx = fs / nfft;
    b->nfft = nfft;
    b->window = 1;
    b->segments = 4;
    b->enbw_bins = 1.5;
    b->sample_rate = fs;
    float* v = results_values(b);
    for (uint32_t i = 0; i < 2 * n; ++i) v[i] = 1e-6f;  // the two channels' rows
    float* row = v + 2 * n;
    for (uint32_t i = 0; i < n; ++i) {
        const double dk = static_cast<double>(i) - centre - 5.3;
        row[i] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));
    }
    row[0] = 0.9f;        // lag -16, beyond 0.7 x 16 = 11.2
    row[n - 1] = -0.95f;  // lag +16
    results_publish(mp->results.base, 1, b);
    gw_lock();
    main_send_traces();
    gw_unlock();
    const Reply r = http(port, "GET", "/api/trace/correlation.csv");
    // the spectrum's correlation forms are gone (framework_plan.md, Section 145.9): the trace "correlation" is the
    // correlation page's alone (correlation_check.cpp), and a spectrum holding form 3 gives none
    check_int("correlation.csv of a spectrum marked with the old form 3: HTTP status", r.status, 404);
    if (r.status != 200) return;
    const CsvText c = csv_parse(r.body);
    check_int("correlation.csv: the whole row kept, from lag -16 to +16 (rows)", static_cast<int64_t>(c.rows.size()),
              n);
    check_num("correlation.csv: the first row's lag (s)", c.rows.empty() ? NAN : c.rows[0][0], -16.0 / fs, 1e-12);
    check_num("correlation.csv: lag_limit_s, 0.7 x 16 frames (s)", info_num(c, "lag_limit_s"), 11.2 / fs, 1e-12);
    check_num("correlation.csv: the delay readout's lag_frames, the parabola's, not an edge's",
              info_num(c, "lag_frames"), 5.3, 1e-4);
    check_num("correlation.csv: delay_s", info_num(c, "delay_s"), 5.3 / fs, 1e-4 / fs);
    check_num("correlation.csv: peak", info_num(c, "peak"), 0.6, 1e-5);
    check_num("correlation.csv: the pair, a", info_num(c, "a"), 0.0, 0.0);
    check_num("correlation.csv: the pair, b", info_num(c, "b"), 1.0, 0.0);
}

static void close_parts(Mappings* mp) {
    gw_lock();
    preview_engine_lost();
    lockin_results_closed();
    fra_set_impulse_for_check(nullptr);
    stream_close(G->stream);
    results_close(G->results);
    G->stream = nullptr;
    G->results = nullptr;
    main_results_closed();
    gw_unlock();
    shm_close(&mp->lockin);
    shm_close(&mp->output);
    shm_close(&mp->input);
    shm_close(&mp->results);
}

// The trace CSVs while no page is open read the engine's newest results, and under Hold plots the pages' copies as
// the pages show them (framework_plan.md, Section 135.3). The pages' copy is the correlation result taken by the check
// above (segments 4); a plain spectrum of two channels at -40 dBFS (segments 7) is then published and not taken.
static void check_trace_csv_newest(int port, Mappings* mp) {
    const double fs = 48000.0;
    const uint32_t nfft = 64, n = nfft / 2 + 1;
    ResultBuffer* b = results_begin(mp->results.base, 1);
    b->kind = RES_SPECTRUM;
    b->channels = 2;
    b->points = n;
    b->flags = 0;
    b->cross_form = 0;
    b->x0 = 0.0;
    b->dx = fs / nfft;
    b->nfft = nfft;
    b->window = 1;
    b->segments = 7;
    b->enbw_bins = 1.5;
    b->sample_rate = fs;
    float* v = results_values(b);
    for (uint32_t i = 0; i < 2 * n; ++i) v[i] = -40.0f;
    results_publish(mp->results.base, 1, b);
    const Reply r = http(port, "GET", "/api/trace/spectrum.csv");
    check_int("no page open: spectrum.csv, HTTP status", r.status, 200);
    const CsvText c = csv_parse(r.body);
    check_num("  the engine's newest spectrum (segments 7; the pages' copy has 4)", info_num(c, "segments"), 7.0, 0.0);
    check_num("  its first value (dBFS)", c.rows.empty() || c.rows[0].size() < 2 ? NAN : c.rows[0][1], -40.0, 1e-6);
    check_int("  correlation.csv of that spectrum, which has no correlation row: HTTP status",
              http(port, "GET", "/api/trace/correlation.csv").status, 404);
    check_int("  measurements.csv: HTTP status", http(port, "GET", "/api/trace/measurements.csv").status, 200);
    gw_lock();
    G->running = false;  // Hold plots
    gw_unlock();
    const Reply h = http(port, "GET", "/api/trace/spectrum.csv");
    check_int("Hold plots: spectrum.csv, HTTP status", h.status, 200);
    check_num("  the pages' held copy (segments 4)", info_num(csv_parse(h.body), "segments"), 4.0, 0.0);
    check_int("  correlation.csv of the held copy: HTTP status (the correlation page's alone)",
              http(port, "GET", "/api/trace/correlation.csv").status, 404);
    gw_lock();
    G->running = true;
    gw_unlock();
}

// ---- 2. snapshots --------------------------------------------------------------------------------------------------

static std::string names_of(yyjson_val* obj) {
    std::string out;
    size_t i, n;
    yyjson_val *k, *v;
    yyjson_obj_foreach(obj, i, n, k, v) out += std::string(out.empty() ? "" : ", ") + yyjson_get_str(k);
    return out;
}

// The names in a folder, sorted; with skip_h5 without the HDF5 file and the preset (plan Section 86.11), which the
// Python reference's snapshots did not write and which are checked on their own.
static std::string folder_names(const std::string& dir, bool skip_h5) {
    std::vector<std::string> names;
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(dir), ec), end; !ec && it != end; it.increment(ec)) {
        const std::string f = fs_text(it->path().filename());
        if (!skip_h5 || (f != "snapshot.h5" && f != "preset.json")) names.push_back(f);
    }
    std::sort(names.begin(), names.end());
    std::string out;
    for (const auto& s : names) out += (out.empty() ? "" : ", ") + s;
    return out;
}

static void check_snapshots(int port, yyjson_val* ref, const std::string& data, const std::string& data_escaped) {
    size_t i, n;
    yyjson_val* step;
    yyjson_arr_foreach(get(ref, "steps"), i, n, step) {
        yyjson_val* m = get(step, "message");
        const std::string label = "snapshot step " + std::to_string(i + 1) + " " + (yyjson_is_str(m) ? str(m) : dumps(m));
        if (yyjson_is_str(m) && str(m) == "POST") {
            const Reply r = http(port, "POST", "/api/snapshot");
            check_int(label + ": HTTP status", r.status, 200);
            check_text(label + ": answer", replace_all(r.body, data_escaped, "<DATA>"), str(get(step, "reply")));
        } else {
            std::string request = dumps(m);
            if (str(get(m, "action")) == "options")
                request = replace_all(request, ", \"hdf5\"]", "]");  // these references were saved as CSV only
            handle("files", request);
        }
        std::string value = state_field("files", data_escaped);
        if (files_hdf5_available())  // the reference has no HDF5: compare without the fields that name it
            value = replace_all(replace_all(value, "\"hdf5\": true", "\"hdf5\": false"), ", \"hdf5\"]", "]");
        check_text(label + ": the state's files record", value, native_json_paths(dumps(get(step, "state"))));
    }
    // the files written into snapshots/
    yyjson_val* files = get(ref, "files");
    const std::string snaps = path_join(data, "snapshots");
    check_text("snapshots: the folders in snapshots/", folder_names(snaps, false), names_of(files));
    yyjson_val *k, *v;
    yyjson_obj_foreach(files, i, n, k, v) {
        const std::string dir = path_join(snaps, yyjson_get_str(k));
        check_text(std::string("snapshot ") + yyjson_get_str(k) + ": its files", folder_names(dir, true), names_of(v));
        {  // the settings as a preset beside them (plan Section 86.11)
            std::string text;
            read_file(path_join(dir, "preset.json"), &text);
            yyjson_doc* pd = yyjson_read(text.data(), text.size(), 0);
            yyjson_val* fmt = pd ? yyjson_obj_get(yyjson_doc_get_root(pd), "format") : nullptr;
            check_text(std::string("snapshot ") + yyjson_get_str(k) + ": its preset.json, a preset",
                       fmt && yyjson_is_str(fmt) ? yyjson_get_str(fmt) : "none", "soundcard-preset");
            if (pd) yyjson_doc_free(pd);
        }
        size_t j, m;
        yyjson_val *fk, *fv;
        yyjson_obj_foreach(v, j, m, fk, fv) {
            std::string text;
            read_file(path_join(dir, yyjson_get_str(fk)), &text);
            check_text(std::string("snapshot ") + yyjson_get_str(k) + "/" + yyjson_get_str(fk), text,
                       native_eol(str(fv)));
        }
    }
    // the snapshots' part of the listing, without the times of the folders
    const Reply r = http(port, "GET", "/api/files");
    check_int("listing: HTTP status", r.status, 200);
    yyjson_doc* ld = yyjson_read(r.body.data(), r.body.size(), 0);
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* listed = yyjson_val_mut_copy(md, get(yyjson_doc_get_root(ld), "snapshots"));
    std::vector<yyjson_mut_val*> items;
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(listed);
    yyjson_mut_val* e;
    int presets_listed = 0;
    while ((e = yyjson_mut_arr_iter_next(&it)) != nullptr) {
        yyjson_mut_obj_remove_key(e, "mtime");
        // the preset each snapshot now writes (plan Section 86.11), whose size follows the program's version: counted
        // here and left out of the comparison with the Python reference
        yyjson_mut_val* fl = yyjson_mut_obj_get(e, "files");
        for (size_t q = 0; fl && q < yyjson_mut_arr_size(fl); ++q) {
            yyjson_mut_val* f = yyjson_mut_arr_get(fl, q);
            const char* fname = yyjson_mut_get_str(yyjson_mut_obj_get(f, "file"));
            if (fname && std::strcmp(fname, "preset.json") == 0) {
                yyjson_mut_arr_remove(fl, q);
                ++presets_listed;
                break;
            }
        }
        items.push_back(e);
    }
    check_int("listing: each snapshot lists its preset.json (snapshots)", presets_listed,
              static_cast<int>(yyjson_obj_size(files)));
    std::sort(items.begin(), items.end(), [](yyjson_mut_val* a, yyjson_mut_val* b) {
        return std::strcmp(yyjson_mut_get_str(yyjson_mut_obj_get(a, "name")),
                           yyjson_mut_get_str(yyjson_mut_obj_get(b, "name"))) < 0;
    });
    yyjson_mut_val* sorted = yyjson_mut_arr(md);
    for (yyjson_mut_val* s : items) yyjson_mut_arr_append(sorted, yyjson_mut_val_mut_copy(md, s));
    check_text("listing: the snapshots (name, time, files, traces)", py_json(sorted, -1),
               native_listing(get(ref, "listing"), get(ref, "files")));
    yyjson_mut_doc_free(md);
    yyjson_doc_free(ld);
    // a snapshot's zip and downloads
    yyjson_obj_foreach(files, i, n, k, v) {
        const std::string name = yyjson_get_str(k);
        const Reply z = http(port, "GET", "/api/zip/snapshot/" + name);
        check_int("zip of " + name + ": HTTP status", z.status, 200);
        check_text("zip of " + name + ": sent as", z.attachment, "attachment; filename=\"" + name + ".zip\"");
        int missing = 0;
        size_t j, m;
        yyjson_val *fk, *fv;
        yyjson_obj_foreach(v, j, m, fk, fv) {
            if (z.body.find(name + "/" + yyjson_get_str(fk)) == std::string::npos) ++missing;
            if (z.body.find(native_eol(str(fv))) == std::string::npos) ++missing;
        }
        check_int("zip of " + name + ": entries named NAME/FILE or stored whole that are missing", missing, 0);
        const Reply d = http(port, "GET", "/api/download/snapshots/" + name + "/scope.csv");
        check_int("download of " + name + "/scope.csv: HTTP status", d.status, 200);
        check_text("download of " + name + "/scope.csv: the file", d.body, native_eol(str(get(v, "scope.csv"))));
        check_text("download of " + name + "/scope.csv: sent as", d.attachment, "attachment; filename=\"scope.csv\"");
        break;  // one snapshot is enough
    }
    check_int("zip of a snapshot that is not there: HTTP status", http(port, "GET", "/api/zip/snapshot/nosuch").status,
              404);
    check_int("download of a file that is not there: HTTP status",
              http(port, "GET", "/api/download/snapshots/nosuch/scope.csv").status, 404);
    check_int("download of a name that leaves the folder: HTTP status",
              http(port, "GET", "/api/download/snapshots/%2E%2E/%2E%2E/x.csv").status, 404);
}

// ---- 2b. the two reply lines -----------------------------------------------------------------------------------------

// A page message handled as the core handles one from page connection `page`: its replies are tagged with that number
// (interfaces.md, Section 8.3).
static void handle_from(int page, const std::string& text) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "parse of " + text, "not parsed", "parsed", "1", "0");
        return;
    }
    m.page = page;
    gw_lock();
    gw_handle("files", &m);
    gw_unlock();
    msg_free(&m);
}

// A reply of the state's files record (its text, "(absent)" without the field) and the tag that replies gives its path
// ("(none)" without one).
struct LineNow {
    std::string text, level, tag;
};
static LineNow line_now(const char* key, const char* level_key) {
    gw_lock();
    const std::string st = gw_state_message();
    gw_unlock();
    LineNow out{"(absent)", "(absent)", "(none)"};
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    yyjson_val* root = d ? yyjson_doc_get_root(d) : nullptr;
    yyjson_val* f = root ? get(root, "files") : nullptr;
    if (f && get(f, key)) out.text = str(get(f, key));
    if (f && get(f, level_key)) out.level = str(get(f, level_key));
    yyjson_val* tag = root ? get(get(root, "replies"), (std::string("files.") + key).c_str()) : nullptr;
    if (tag && yyjson_is_int(tag)) out.tag = std::to_string(yyjson_get_sint(tag));
    yyjson_doc_free(d);
    return out;
}

static void check_line(const std::string& name, const char* key, const char* level_key, const std::string& text,
                       const std::string& level, const std::string& tag) {
    const LineNow now = line_now(key, level_key);
    check_text(name + ": files." + key, now.text, text);
    check_text(name + ": files." + level_key, now.level, level);
    check_text(name + ": replies[\"files." + key + "\"]", now.tag, tag);
}

// The data folder's deletions answer on a line of their own, files.folder_message with folder_level, apart from the
// Snapshots panel's files.message (ui_audit.md, FIL-10), each tagged with the page whose request it answers; a reply on
// one line leaves the other line, its text and its tag, as they were.
static void check_reply_lines(const std::string& data) {
    const LineNow snap = line_now("message", "level");  // the reference's last step: "Saved 0 snapshots.", untagged
    check_text("before: the Snapshots panel's reply", snap.text, "Saved 0 snapshots.");
    handle_from(4, R"({"type": "files", "action": "delete_snapshot", "name": "no-such-snapshot"})");
    check_line("a deletion of a missing snapshot from page 4", "folder_message", "folder_level",
               "No snapshot no-such-snapshot in the data folder.", "error", "4");
    check_line("  the Snapshots panel's line untouched", "message", "level", snap.text, snap.level, snap.tag);
    handle_from(7, R"({"type": "files", "action": "save", "id": 987654})");
    check_line("a Save of a snapshot no longer kept, from page 7", "message", "level",
               "That snapshot is no longer in the history.", "error", "7");
    check_line("  the folder's line untouched", "folder_message", "folder_level",
               "No snapshot no-such-snapshot in the data folder.", "error", "4");
    handle_from(9, R"({"type": "files", "action": "delete_recording", "name": "../no"})");
    check_line("a deletion of a recording named outside the folder, from page 9", "folder_message", "folder_level",
               "Choose a finished recording that is available to delete.", "error", "9");
    check_line("  the Snapshots panel's line untouched", "message", "level",
               "That snapshot is no longer in the history.", "error", "7");
    // a saved snapshot deleted: a plain confirmation at the level ok, tagged too
    std::string werr;
    const std::string dir = path_join(path_join(data, "snapshots"), "check-folder-line");
    make_dirs(dir, &werr);
    write_text(path_join(dir, "scope.csv"), "time_s,ch1\n", &werr);
    handle_from(5, R"({"type": "files", "action": "delete_snapshot", "name": "check-folder-line"})");
    check_line("a saved snapshot deleted from page 5", "folder_message", "folder_level",
               "Deleted snapshot check-folder-line.", "ok", "5");
    check_int("  its folder is gone (1 = yes)", path_is_dir(dir) ? 0 : 1, 1);
    check_line("  the Snapshots panel's line untouched", "message", "level",
               "That snapshot is no longer in the history.", "error", "7");
}

// ---- 3. calexport ----------------------------------------------------------------------------------------------------

static void check_calexport(yyjson_val* ref) {
    yyjson_val* sources = get(ref, "sources");
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(get(ref, "cases"), i, n, c) {
        Trace t = trace_of(get(c, "trace"));
        const std::string key = str(get(c, "key")), src = str(get(c, "source"));
        calexport_annotate(source_of(get(sources, src.c_str())), key, &t);
        std::string csv, error;
        const bool ok = trace_csv(t, &csv, &error);
        check_text_numbers("calexport " + std::to_string(i + 1) + " " + key + " with " + src, ok ? csv : error,
                           str(get(c, "csv")), 1e-12);
    }
    yyjson_val* p;
    yyjson_arr_foreach(get(ref, "repr"), i, n, p)
        check_text("repr of " + str(yyjson_arr_get(p, 1)), repr_float(num(yyjson_arr_get(p, 0))), str(yyjson_arr_get(p, 1)));
    yyjson_arr_foreach(get(ref, "errors"), i, n, p) {
        Trace t = trace_new(TRACE_TABLE);
        t.title = "t";
        size_t j, m;
        yyjson_val *k, *x;
        yyjson_obj_foreach(get(p, "info"), j, m, k, x)
            yyjson_mut_obj_put(t.info, yyjson_mut_strcpy(t.doc.get(), yyjson_get_str(k)),
                               yyjson_val_mut_copy(t.doc.get(), x));
        std::string csv, error;
        const bool ok = trace_csv(t, &csv, &error);
        check_text("CSV of a trace whose info holds " + dumps(get(p, "info")) + ": the refusal", ok ? "accepted" : error,
                   str(get(p, "error")));
    }
}

// ---- 4. the lock-in history ---------------------------------------------------------------------------------------

static void check_history(yyjson_val* ref) {
    StreamHistory h;
    stream_history_init(&h, 0.1, 2, 1000);
    size_t i, n;
    yyjson_val* s;
    yyjson_arr_foreach(get(ref, "steps"), i, n, s) {
        yyjson_val* op = get(s, "op");
        const std::string label = "history step " + std::to_string(i + 1) + " " + dumps(op);
        if (str(yyjson_arr_get(op, 0)) == "add") {
            const int64_t a = static_cast<int64_t>(num(yyjson_arr_get(op, 1)));
            const uint64_t frames = static_cast<uint64_t>(num(yyjson_arr_get(op, 3)));
            std::vector<float> data;
            for (uint64_t k = 0; k < frames; ++k) {
                data.push_back(static_cast<float>(a + static_cast<int64_t>(k)));
                data.push_back(static_cast<float>(-(a + static_cast<int64_t>(k))));  // -arange: an integer negated
            }
            stream_history_add(&h, a, num(yyjson_arr_get(op, 2)), data.data(), frames, 2);
        } else {
            stream_history_set_seconds(&h, num(yyjson_arr_get(op, 1)));
        }
        check_int(label + ": frames of room", static_cast<int64_t>(h.capacity),
                  static_cast<int64_t>(num(get(s, "capacity"))));
        check_int(label + ": frames kept", static_cast<int64_t>(h.n), static_cast<int64_t>(num(get(s, "n"))));
        check_num(label + ": rate (Hz)", h.rate, yyjson_is_null(get(s, "rate")) ? 0.0 : num(get(s, "rate")), 0.0);
        std::vector<int64_t> idx;
        std::vector<float> v;
        stream_history_frames(&h, &idx, &v);
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* ai = yyjson_mut_arr(d);
        for (int64_t x : idx) yyjson_mut_arr_add_sint(d, ai, x);
        yyjson_mut_val* av = yyjson_mut_arr(d);
        for (float x : v) yyjson_mut_arr_add_real(d, av, x);
        check_text(label + ": indices, the oldest first", py_json(ai, -1), dumps(get(s, "index")));
        check_text(label + ": values", py_json(av, -1), dumps(get(s, "values")));
        yyjson_mut_doc_free(d);
    }
    // the service's length limits through the lock-in part's page message (gateway.py: history_s)
    yyjson_arr_foreach(get(ref, "service"), i, n, s) {
        yyjson_val* hs = get(s, "history_s");
        handle("lockin", "{\"type\": \"lockin\", \"history_s\": " + dumps(hs) + "}");
        check_lockin_state("lock-in page message history_s " + dumps(hs), get(s, "state"));
    }
    std::vector<float> data(50 * 16, 0.0f);
    for (int k = 0; k < 50; ++k) {
        data[static_cast<size_t>(k) * 16] = static_cast<float>(0.001 * k);
        data[static_cast<size_t>(k) * 16 + 1] = static_cast<float>(-0.001 * k);
    }
    gw_lock();
    files_lockin_history_add(1000, 1, 100.0, 0.0, data.data(), 50, 16);
    gw_unlock();
    check_lockin_state("50 more frames of the lock-in stream", get(ref, "after_add"));
}

// ---- 5. the lock-in history by capture index (stream_history_add_spaced; interfaces.md, Section 16.2) -----------------

static void check_spaced_history() {
    StreamHistory h;
    stream_history_init(&h, 0.1, 2, 1000);
    std::vector<float> data(2 * 40);
    for (size_t k = 0; k < data.size(); ++k) data[k] = static_cast<float>(k);
    std::vector<int64_t> idx;
    std::vector<float> v;
    stream_history_add_spaced(&h, 0, 480, 100.0, 48000.0, data.data(), 6, 2);
    check_int("by capture index, 6 frames at 100 Sa/s: frames of room (0.1 s)", static_cast<int64_t>(h.capacity), 10);
    check_int("by capture index: frames kept", static_cast<int64_t>(h.n), 6);
    stream_history_frames(&h, &idx, &v);
    check_int("by capture index: the newest frame's capture index", idx.back(), 5 * 480);
    check_num("by capture index: its time (s)", stream_history_time(&h, idx.back()), 0.05, 1e-12);
    // the output rate rises to 200 Sa/s: the frames stay, the ring grows to 0.1 s at the new rate
    stream_history_add_spaced(&h, 6 * 480, 240, 200.0, 48000.0, data.data(), 8, 2);
    check_int("a higher rate: frames of room for 0.1 s at 200 Sa/s", static_cast<int64_t>(h.capacity), 20);
    check_int("a higher rate: the 6 frames before kept with the 8 new", static_cast<int64_t>(h.n), 14);
    stream_history_frames(&h, &idx, &v);
    check_int("a higher rate: the oldest frame still at capture index 0", idx.front(), 0);
    check_int("a higher rate: the newest at capture index 2880 + 7 x 240", idx.back(), 6 * 480 + 7 * 240);
    check_num("a higher rate: the values of the newest frame", v.back(), 15.0, 0.0);
    // the rate falls again: the ring keeps its room
    stream_history_add_spaced(&h, 6 * 480 + 8 * 240, 480, 100.0, 48000.0, data.data(), 3, 2);
    check_int("a lower rate: the room kept (frames)", static_cast<int64_t>(h.capacity), 20);
    check_int("a lower rate: frames kept", static_cast<int64_t>(h.n), 17);
    // an index below the end: the capture started again
    stream_history_add_spaced(&h, 100, 480, 100.0, 48000.0, data.data(), 2, 2);
    check_int("an index below the end (the capture started again): only the new frames", static_cast<int64_t>(h.n), 2);
    check_int("an index below the end: room for 0.1 s at 100 Sa/s again (frames)", static_cast<int64_t>(h.capacity), 10);
    // by the lock-in frame's index (index rate 0): another rate starts again
    stream_history_add_spaced(&h, 0, 1, 100.0, 0.0, data.data(), 5, 2);
    check_int("by the lock-in index after capture time: a fresh start (frames)", static_cast<int64_t>(h.n), 5);
    check_num("by the lock-in index: the time of frame 4 (s)", stream_history_time(&h, 4), 0.04, 1e-12);
    stream_history_add_spaced(&h, 5, 1, 200.0, 0.0, data.data(), 3, 2);
    check_int("by the lock-in index: another rate starts again (frames)", static_cast<int64_t>(h.n), 3);

    // Save CSV after the rate fell from 100 to 10 Sa/s: the ring, sized for 10 s at 100 Sa/s, holds 14.5 s; the
    // download gives the frames within 10 s of the newest, and a column pair for demodulator 1 (on throughout) and 2
    // (on only at 10 Sa/s, off in the snapshot), none for those with NaN throughout
    gw_lock();
    files_lockin_history_seconds(10.0);
    std::vector<float> a(16 * 2000, NAN), b(16 * 50, NAN);
    for (size_t i = 0; i < 2000; ++i) a[i * 16] = 0.5f, a[i * 16 + 1] = -0.5f;
    for (size_t i = 0; i < 50; ++i) b[i * 16] = 0.5f, b[i * 16 + 1] = -0.5f, b[i * 16 + 2] = 0.25f, b[i * 16 + 3] = 0.125f;
    files_lockin_history_add(0, 480, 100.0, 48000.0, a.data(), 2000, 16);
    files_lockin_history_add(2000 * 480, 4800, 10.0, 48000.0, b.data(), 50, 16);
    std::vector<std::pair<std::string, Trace>> got = files_traces({"lockin_stream"});
    gw_unlock();
    check_int("Save CSV after the rate fell: a trace", static_cast<int64_t>(got.size()), 1);
    if (got.size() != 1) return;
    const Trace& t = got[0].second;
    check_int("Save CSV after the rate fell: the frames within 10 s of the newest (510 + 50)",
              static_cast<int64_t>(t.x.size()), 560);
    check_num("Save CSV after the rate fell: the first at 14.9 s", t.x.front(), 14.9, 1e-9);
    check_num("Save CSV after the rate fell: the newest at 24.9 s", t.x.back(), 24.9, 1e-9);
    std::string cols;
    for (const std::string& c : t.columns) cols += (cols.empty() ? "" : ",") + c;
    check_text("Save CSV after the rate fell: the columns, demodulators 1 and 2", cols, "X1,Y1,X2,Y2");
    std::string csv, error;
    trace_csv(t, &csv, &error);
    check_int("Save CSV: demodulator 2, off now, from 20 s to 24.9 s in the info (1 = yes)",
              csv.find("\"2\": {\"on\": false, \"first_s\": 20.0, \"last_s\": 24.9}") != std::string::npos ? 1 : 0, 1);
    check_int("Save CSV: the time basis, capture time (1 = yes)",
              csv.find("\"time_basis\": \"the output's capture index divided by the capture rate\"") != std::string::npos
                  ? 1 : 0, 1);
    check_int("Save CSV: an empty cell where demodulator 2 was off (1 = yes)",
              csv.find("\n14.9,0.5,-0.5,,") != std::string::npos ? 1 : 0, 1);
}

// ---- 6. the history behind Save CSV kept on disk (lockin_disk.h; plan Section 54) ------------------------------------

static std::vector<std::string> csv_rows(const std::string& body) {
    std::vector<std::string> rows;
    size_t at = 0;
    while (at < body.size()) {
        size_t end = body.find('\n', at);
        if (end == std::string::npos) end = body.size();
        std::string line = body.substr(at, end - at);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (!line.empty() && line[0] != '#') rows.push_back(line);
        at = end + 1;
    }
    return rows;
}

static int segment_files(const fs::path& dir) {
    std::error_code ec;
    int n = 0;
    for (const auto& e : fs::directory_iterator(dir, ec)) n += e.path().extension() == ".lkh";
    return n;
}

// With the disk on, the download streams the rows from the files in the data folder: by the lock-in frame's index,
// and by capture index across a fall of the output rate, where it must give the rows the memory trace gives for the
// same frames (check_spaced_history); Clear CSV removes the files.
static void check_disk_csv(int port, const std::string& data) {
    const fs::path dir = fs_path(path_join(data, "lockin_history"));
    // by the lock-in frame's index: 200 frames at 100 Sa/s, demodulator 2 only (the others NaN, off)
    std::vector<float> frames(200 * 16, NAN);
    for (int k = 0; k < 200; ++k) {
        frames[static_cast<size_t>(k) * 16 + 2] = static_cast<float>(0.25 * k);
        frames[static_cast<size_t>(k) * 16 + 3] = static_cast<float>(-0.5 * k);
    }
    gw_lock();
    files_lockin_history_clear();
    files_lockin_disk_enable(true);
    // the length at the start, before any page sent one: 10 h (36 000 s), as the Lock-in page shows it
    yyjson_mut_doc* d0 = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* l0 = yyjson_mut_obj(d0);
    files_lockin_history_state(d0, l0);
    const double start_s = yyjson_mut_get_real(yyjson_mut_obj_get(l0, "history_s"));
    const bool start_rec = yyjson_mut_get_bool(yyjson_mut_obj_get(l0, "history_recording"));
    yyjson_mut_doc_free(d0);
    files_lockin_history_add(4000, 1, 100.0, 0.0, frames.data(), 200, 16);  // not saving: not written
    yyjson_mut_doc* d1 = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* l1 = yyjson_mut_obj(d1);
    files_lockin_history_state(d1, l1);
    const uint64_t unsaved = yyjson_mut_get_uint(yyjson_mut_obj_get(l1, "history_kept"));
    yyjson_mut_doc_free(d1);
    files_lockin_history_clear();
    files_lockin_history_record(true);  // the page's Start saving (plan Section 56)
    files_lockin_history_seconds(36000.0);
    files_lockin_history_add(5000, 1, 100.0, 0.0, frames.data(), 200, 16);
    gw_unlock();
    check_num("the history on disk at the start, before any page set it (s): 10 h", start_s, 36000.0, 0.0);
    check_int("saving is off at the start (1 = on)", start_rec ? 1 : 0, 0);
    check_int("  frames written while not saving", static_cast<int64_t>(unsaved), 0);
    Reply r = http(port, "GET", "/api/trace/lockin_stream.csv");
    check_int("the history from disk: HTTP status", r.status, 200);
    check_int("the history from disk: file name",
              r.attachment.starts_with("attachment; filename=\"lockin_stream-") && r.attachment.ends_with(".csv\""), 1);
    check_int("the history from disk: kept in files (1 = yes)",
              r.body.find("\"kept_in\": \"files in the data folder\"") != std::string::npos ? 1 : 0, 1);
    std::vector<std::string> rows = csv_rows(r.body);
    check_int("the history from disk: header and 200 rows", static_cast<int64_t>(rows.size()), 201);
    if (rows.size() == 201) {
        check_text("the history from disk: columns, demodulator 2 only", rows[0], "time_s,X2,Y2");
        check_text("the history from disk: first row", rows[1], "50.0,0.0,-0.0");
        check_text("the history from disk: last row", rows[200], "51.99,49.75,-99.5");
    } else {
        std::printf("  the download began: %s\n", r.body.substr(0, 400).c_str());
    }
    check_int("the history from disk: one segment file", segment_files(dir), 1);

    // by capture index, 10 s kept, the output rate falling from 100 to 10 Sa/s (the frames of check_spaced_history)
    gw_lock();
    files_lockin_history_clear();
    files_lockin_history_seconds(10.0);
    std::vector<float> a(16 * 2000, NAN), b(16 * 50, NAN);
    for (size_t i = 0; i < 2000; ++i) a[i * 16] = 0.5f, a[i * 16 + 1] = -0.5f;
    for (size_t i = 0; i < 50; ++i) b[i * 16] = 0.5f, b[i * 16 + 1] = -0.5f, b[i * 16 + 2] = 0.25f, b[i * 16 + 3] = 0.125f;
    files_lockin_history_add(0, 480, 100.0, 48000.0, a.data(), 2000, 16);
    files_lockin_history_add(2000 * 480, 4800, 10.0, 48000.0, b.data(), 50, 16);
    std::vector<std::pair<std::string, Trace>> got = files_traces({"lockin_stream"});
    yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* lk = yyjson_mut_obj(sd);
    files_lockin_history_state(sd, lk);
    const int64_t kept = static_cast<int64_t>(yyjson_mut_get_uint(yyjson_mut_obj_get(lk, "history_kept")));
    const int64_t bytes = static_cast<int64_t>(yyjson_mut_get_uint(yyjson_mut_obj_get(lk, "history_bytes")));
    yyjson_mut_doc_free(sd);
    gw_unlock();
    check_int("after the rate fell: the frames the state reports kept (510 + 50)", kept, 560);
    // a batch is never split: the 2000 frames at 100 Sa/s are one block of 20 s in one segment, the 50 at 10 Sa/s
    // another in a segment of their own (it begins 20 s after the first); both reach into the last 10 s
    check_int("after the rate fell: segment files, one per batch", segment_files(dir), 2);
    // the bytes: each block's 48-byte header, demodulator 1 alone in the first (8 bytes a frame), 1 and 2 in the second
    check_int("after the rate fell: bytes on disk, 48 + 2000 x 8 + 48 + 50 x 16", bytes, 48 + 2000 * 8 + 48 + 50 * 16);
    r = http(port, "GET", "/api/trace/lockin_stream.csv");
    std::string mem, error;
    if (got.size() == 1) trace_csv(got[0].second, &mem, &error);
    const std::vector<std::string> disk_rows = csv_rows(r.body), mem_rows = csv_rows(mem);
    check_int("after the rate fell: rows from disk (header and 560)", static_cast<int64_t>(disk_rows.size()), 561);
    check_int("after the rate fell: the rows from disk are the memory trace's (1 = yes)",
              !disk_rows.empty() && disk_rows == mem_rows ? 1 : 0, 1);
    check_int("after the rate fell: demodulator 2 from 20 s to 24.9 s in the info (1 = yes)",
              r.body.find("\"2\": {\"on\": false, \"first_s\": 20.0, \"last_s\": 24.9}") != std::string::npos ? 1 : 0, 1);
    check_int("after the rate fell: the time basis, capture time (1 = yes)",
              r.body.find("\"time_basis\": \"the output's capture index divided by the capture rate\"") !=
                      std::string::npos ? 1 : 0, 1);

    // Clear CSV: the files go, and with the memory ring empty too there is nothing to download
    gw_lock();
    files_lockin_history_clear();
    gw_unlock();
    check_int("Clear CSV removes the segment files", segment_files(dir), 0);
    check_int("Clear CSV: the download has nothing left", http(port, "GET", "/api/trace/lockin_stream.csv").status, 404);
    gw_lock();
    files_lockin_disk_enable(false);
    gw_unlock();
}

// ---- 6b. the Impedance page's Save spot CSV from the history on disk (plan Section 57) --------------------------------

// The route /impedance/spot.csv reads demodulator 7's ratio U2/U1 (channels 12 and 13 of the lock-in stream) from the
// history on disk and writes Z and Eq. (27)'s quantities, corrected as the Impedance page's settings say (here its
// defaults: series, R 100 ohm, line input, no calibration steps, the spot frequency 1000 Hz).
static void check_spot_csv(int port) {
    gw_lock();
    files_lockin_history_clear();
    files_lockin_disk_enable(true);
    files_lockin_history_record(true);
    files_lockin_history_seconds(36000.0);
    std::vector<float> other(20 * 16, NAN);  // demodulator 2 only: no spot readings
    for (int k = 0; k < 20; ++k) other[static_cast<size_t>(k) * 16 + 2] = 0.1f, other[static_cast<size_t>(k) * 16 + 3] = 0.2f;
    files_lockin_history_add(1000, 1, 100.0, 0.0, other.data(), 20, 16);
    gw_unlock();
    check_int("spot CSV with no frames of demodulator 7: HEAD status", http(port, "HEAD", "/impedance/spot.csv").status, 404);
    check_int("spot CSV with no frames of demodulator 7: GET status", http(port, "GET", "/impedance/spot.csv").status, 404);

    // 50 frames at 100 Sa/s from index 2000: demodulator 7 a ratio of 0.5 + 0.1 j, without a value at frames 20 to 29;
    // demodulator 2 beside it
    std::vector<float> frames(50 * 16, NAN);
    for (int k = 0; k < 50; ++k) {
        frames[static_cast<size_t>(k) * 16 + 2] = 0.3f;
        frames[static_cast<size_t>(k) * 16 + 3] = 0.4f;
        if (k >= 20 && k < 30) continue;
        frames[static_cast<size_t>(k) * 16 + 12] = 0.5f;
        frames[static_cast<size_t>(k) * 16 + 13] = 0.1f;
    }
    gw_lock();
    files_lockin_history_clear();
    files_lockin_history_record(true);
    files_lockin_history_add(2000, 1, 100.0, 0.0, frames.data(), 50, 16);
    gw_unlock();
    check_int("spot CSV from disk: HEAD status", http(port, "HEAD", "/impedance/spot.csv").status, 200);
    const Reply r = http(port, "GET", "/impedance/spot.csv");
    check_int("spot CSV from disk: GET status", r.status, 200);
    check_int("spot CSV from disk: file name",
              r.attachment.starts_with("attachment; filename=\"impedance-spot-") && r.attachment.ends_with(".csv\"") ? 1 : 0, 1);
    check_int("spot CSV from disk: says where it comes from (1 = yes)",
              r.body.find("from the lock-in history on disk") != std::string::npos ? 1 : 0, 1);
    const std::vector<std::string> rows = csv_rows(r.body);
    check_int("spot CSV from disk: header and 40 rows (10 frames without a value left out)",
              static_cast<int64_t>(rows.size()), 41);
    if (rows.size() == 41) {
        check_text("spot CSV from disk: columns", rows[0],
                   "time_s,frequency_hz,z_re,z_im,abs,phase_deg,rs,xs,cs,ls,gp,bp,cp,lp,rp,q,d");
        // the reference: imp_correct and imp_representations for the same ratio with the defaults
        const ImpStep* none[IMP_STEPS] = {};
        const ImpElement r100{100.0, "none", 0.0, 0.0};
        const ImpResult ref = imp_correct(true, RVec{1000.0}, CVec{cx(0.5f, 0.1f)}, none, r100, r100, "line", false);
        const ImpRep rep = imp_representations(RVec{1000.0}, ref.z);
        const auto field = [](const std::string& row, int k) {
            size_t at = 0;
            for (int i = 0; i < k; ++i) at = row.find(',', at) + 1;
            return std::atof(row.substr(at, row.find(',', at) - at).c_str());
        };
        check_num("spot CSV from disk: first row's time (s), index 2000 at 100 Sa/s", field(rows[1], 0), 20.0, 1e-9);
        check_num("spot CSV from disk: the row after the gap, index 2030 (s)", field(rows[21], 0), 20.3, 1e-9);
        check_num("spot CSV from disk: the spot frequency set now (Hz)", field(rows[1], 1), 1000.0, 0.0);
        check_num("spot CSV from disk: Re Z (ohm) as imp_correct gives it", field(rows[1], 2), ref.z[0].re,
                  1e-9 * std::fabs(ref.z[0].re));
        check_num("spot CSV from disk: Im Z (ohm)", field(rows[1], 3), ref.z[0].im, 1e-9 * std::fabs(ref.z[0].im));
        check_num("spot CSV from disk: |Z| (ohm), Eq. (27)", field(rows[40], 4), rep.v[0][0], 1e-9 * rep.v[0][0]);
    } else {
        std::printf("  the download began: %s\n", r.body.substr(0, 400).c_str());
    }
    gw_lock();
    files_lockin_history_clear();
    files_lockin_history_record(false);
    files_lockin_disk_enable(false);
    gw_unlock();
}

// ---- 7. the Meters trend's log on disk (meters_log.h; plan Section 55) -----------------------------------------------

static void meters_from(int page, const std::string& text) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "parse of " + text, "not parsed", "parsed", "1", "0");
        return;
    }
    m.page = page;
    gw_lock();
    gw_handle("meters", &m);
    gw_unlock();
    msg_free(&m);
}

// ---- the user's files of the data folder (framework_plan.md, Section 86.18) -------------------------------------------

static Reply http_post(int port, const std::string& path, const std::string& body) {
    char err[160] = {};
    Reply out;
    mg_connection* c = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                                   "POST %s HTTP/1.0\r\nHost: localhost\r\nContent-Length: %zu\r\nConnection: close\r\n\r\n%s",
                                   path.c_str(), body.size(), body.c_str());
    if (!c) {
        std::printf("HTTP request failed: %s\n", err);
        return out;
    }
    if (const mg_response_info* info = mg_get_response_info(c)) out.status = info->status_code;
    char data[8192];
    int n;
    while ((n = mg_read(c, data, sizeof(data))) > 0) out.body.append(data, static_cast<size_t>(n));
    mg_close_connection(c);
    return out;
}

// A text percent-encoded as a page's encodeURIComponent encodes it.
static std::string url_encode(const std::string& s) {
    std::string out;
    for (unsigned char c : s) {
        if (std::isalnum(c) && c < 0x80) out += static_cast<char>(c);
        else if (c == '-' || c == '_' || c == '.' || c == '~') out += static_cast<char>(c);
        else {
            char b[4];
            std::snprintf(b, sizeof(b), "%%%02X", c);
            out += b;
        }
    }
    return out;
}

// A field of an answer's JSON as text, "(absent)" without it.
static std::string answer_field(const std::string& body, const char* key) {
    yyjson_doc* d = yyjson_read(body.data(), body.size(), 0);
    yyjson_val* v = d ? get(yyjson_doc_get_root(d), key) : nullptr;
    const std::string out = v ? (yyjson_is_str(v) ? str(v) : dumps(v)) : "(absent)";
    if (d) yyjson_doc_free(d);
    return out;
}

// The calibration files and the fixture calibration sets on the Files page (framework_plan.md, Section 97): the upload
// places each by its format when its page could read it, and GET /api/calibrations lists both.
static void check_calibration_files(int port, const std::string& data) {
    std::printf("the calibration files and the fixture calibration sets (plan Section 97)\n");
    const std::string cal_dir = path_join(data, "calibration"), set_dir = path_join(data, "impedance_sets");
    const std::string cal_json = R"({"format": "scm-calibration-1", "name": "bench A", "note": "E2x2 line", )"
                                 R"("created": "2026-12-10 09:00:00", "instruments": "DMM", "outputs": [], "inputs": []})";
    const std::string up_cal = "/api/data/upload?dir=sounds&name=" + url_encode("bench A.json");
    Reply r = http_post(port, up_cal, cal_json);
    check_text("a calibration file: into calibration, whatever the folder (HTTP status, file)",
               std::to_string(r.status) + " " + answer_field(r.body, "file"), "200 calibration/bench A.json");
    std::string text;
    read_file(path_join(cal_dir, "bench A.json"), &text);
    check_text("  written as sent", text, cal_json);
    r = http_post(port, up_cal, cal_json);
    check_text("  the same name again: 409, it exists", std::to_string(r.status) + " " + answer_field(r.body, "exists"),
               "409 true");
    r = http_post(port, up_cal + "&replace=1", cal_json);
    check_int("  with replace=1: replaced (HTTP status)", r.status, 200);
    r = http_post(port, "/api/data/upload?dir=sounds&name=bad.json",
                  R"({"format": "scm-calibration-1", "outputs": 5, "inputs": []})");
    const std::string bad_ref = "400 Not uploaded: bad.json is a calibration file, but it does not read as a "
                                "calibration file: ";
    check_text("a calibration file that does not read: refused (HTTP status, the message's beginning)",
               (std::to_string(r.status) + " " + answer_field(r.body, "message")).substr(0, bad_ref.size()), bad_ref);
    check_int("  nothing left of it (files)",
              path_exists(path_join(cal_dir, "bad.json")) + path_exists(path_join(cal_dir, "bad.json.part")), 0);
    const std::string long_name(61, 'a');
    r = http_post(port, "/api/data/upload?name=" + long_name + ".json", cal_json);
    check_text("a calibration file under a name of 61 characters: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: " + long_name + ".json is a calibration file, but a calibration's name is letters, "
               "digits, spaces, dots, dashes and underscores, up to 60 characters, not beginning or ending with a space "
               "or a dot.");
    const std::string set_json = R"({"format": "soundcard-impedance-calibration", "version": 1, "name": "fix 1", )"
                                 R"("comment": "10 ohm", "saved_at": 1766000000, "cfg": {}, "steps": {"thru": )"
                                 R"({"f": [100, 1000], "re": [1, 1], "im": [0, 0]}, "open": null, "short": null, )"
                                 R"("load": null}})";
    r = http_post(port, "/api/data/upload?dir=sounds&name=" + url_encode("fix 1.json"), set_json);
    check_text("a fixture calibration set: into impedance_sets, whatever the folder (HTTP status, file)",
               std::to_string(r.status) + " " + answer_field(r.body, "file"), "200 impedance_sets/fix 1.json");
    r = http_post(port, "/api/data/upload?name=fix2.json",
                  R"({"format": "soundcard-impedance-calibration", "version": 2, "steps": {}})");
    check_text("a set of a later version: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: fix2.json is a fixture calibration set, but it is a fixture calibration set of a later "
               "version of the program.");
    check_int("  nothing left of it (files)", path_exists(path_join(set_dir, "fix2.json")), 0);
    r = http_post(port, "/api/data/upload?name=x2.json", R"({"format": "something else"})");
    check_text("a JSON file of another format: refused (HTTP status, message)",
               std::to_string(r.status) + " " + answer_field(r.body, "message"),
               "400 Not uploaded: x2.json is not a preset, a calibration file or a fixture calibration set (its format "
               "is none of soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
               "takes WAV, RF64, CSV, text and PNG files besides.");
    // the list: the calibration in force named by current.txt, a file of another format left out
    std::string err;
    write_text(path_join(cal_dir, "current.txt"), "bench A\n", &err);
    write_text(path_join(cal_dir, "other.json"), R"({"format": "something else"})", &err);
    const Reply list = http(port, "GET", "/api/calibrations");
    check_int("GET /api/calibrations: HTTP status", list.status, 200);
    yyjson_doc* ld = yyjson_read(list.body.data(), list.body.size(), 0);
    yyjson_val* root = ld ? yyjson_doc_get_root(ld) : nullptr;
    yyjson_val* cals = root ? get(root, "calibrations") : nullptr;
    yyjson_val* sets = root ? get(root, "fixture_sets") : nullptr;
    // the check's data folder holds an earlier part's bench.json besides
    std::string cal_names;
    yyjson_val* c0 = nullptr;
    if (cals) {
        size_t i, n;
        yyjson_val* it;
        yyjson_arr_foreach(cals, i, n, it) {
            cal_names += (cal_names.empty() ? "" : ", ") + str(get(it, "name"));
            if (str(get(it, "name")) == "bench A") c0 = it;
        }
    }
    check_text("  calibrations: by name without regard to case, the file of another format left out", cal_names,
               "bench, bench A");
    check_text("  its file, name, note, created and instruments",
               c0 ? str(get(c0, "file")) + " | " + str(get(c0, "name")) + " | " + str(get(c0, "note")) + " | " +
                        str(get(c0, "created")) + " | " + str(get(c0, "instruments"))
                  : "(none)",
               "bench A.json | bench A | E2x2 line | 2026-12-10 09:00:00 | DMM");
    check_int("  its size, the file's", c0 ? static_cast<int>(num(get(c0, "bytes"))) : -1,
              static_cast<int>(cal_json.size()));
    check_int("  in force, as current.txt names it (1 = yes)", c0 && yyjson_get_bool(get(c0, "in_force")) ? 1 : 0, 1);
    check_int("  a modification time (1 = after 2020)", c0 && num(get(c0, "mtime")) > 1.58e9 ? 1 : 0, 1);
    check_int("fixture_sets: one", sets ? yyjson_arr_size(sets) : -1, 1);
    yyjson_val* s0 = sets ? yyjson_arr_get(sets, 0) : nullptr;
    std::string steps;
    if (s0) {
        size_t i, n;
        yyjson_val* it;
        yyjson_arr_foreach(get(s0, "steps"), i, n, it) { steps += (steps.empty() ? "" : " ") + str(it); }
    }
    check_text("  its file, name, comment, saved_at and steps",
               s0 ? str(get(s0, "file")) + " | " + str(get(s0, "name")) + " | " + str(get(s0, "comment")) + " | " +
                        std::to_string(static_cast<long long>(num(get(s0, "saved_at")))) + " | " + steps
                  : "(none)",
               "fix 1.json | fix 1 | 10 ohm | 1766000000 | thru");
    check_int("  its size, the file's", s0 ? static_cast<int>(num(get(s0, "bytes"))) : -1,
              static_cast<int>(set_json.size()));
    if (ld) yyjson_doc_free(ld);
    write_text(path_join(cal_dir, "current.txt"), "old\n", &err);
    const Reply again = http(port, "GET", "/api/calibrations");
    check_int("  another file in force: bench A no longer is (1 = not)",
              again.body.find("\"in_force\":false") != std::string::npos ? 1 : 0, 1);
    const Reply got = http(port, "GET", "/calibration/file/" + url_encode("bench A") + ".json");
    check_text("the calibration downloads through its page's route (HTTP status, content)",
               std::to_string(got.status) + " " + got.body, "200 " + cal_json);
}

static void check_data_files(int port, const std::string& data) {
    std::printf("the user's files of the data folder (plan Section 86.18)\n");
    std::string err;
    make_dirs(path_join(path_join(data, "sounds"), "takes"), &err);
    write_text(path_join(path_join(path_join(data, "sounds"), "takes"), "a b.csv"), "0\n0.5\n", &err);
    // the names rec_data_file takes (preset_file_format.md, Section 5.3)
    auto resolves = [&](const std::string& rel) { return rec_data_file(data, rel).empty() ? 0 : 1; };
    check_int("a file in a subfolder, its name relative to the data folder (1 = found)",
              path_is_file(rec_data_file(data, "sounds/takes/a b.csv")), 1);
    check_int("  the same with backslashes (1 = found)", path_is_file(rec_data_file(data, "sounds\\takes\\a b.csv")), 1);
    check_int("  a bare name, the data folder's own file, as before (1 = taken)", resolves("tone.wav"), 1);
    check_int("  a folder of the program's, read (1 = taken)", resolves("snapshots/snap-1/scope.csv"), 1);
    check_int("  .. refused (0 = refused)", resolves("../outside.csv"), 0);
    check_int("  .. inside the path refused", resolves("sounds/../../outside.csv"), 0);
    check_int("  a drive refused", resolves("C:/Windows/win.ini"), 0);
    check_int("  a full path refused", resolves("/etc/passwd"), 0);
    check_int("  a folder ending with a space refused", resolves("sounds /a b.csv"), 0);
    check_int("  a folder with another character refused", resolves("sounds(1)/a.csv"), 0);
    // the upload
    const std::string up = "/api/data/upload?dir=sounds&name=" + url_encode("tone 1.csv");
    Reply r = http_post(port, up, "0\n1\n0\n-1\n");
    check_int("upload of a CSV file into sounds: HTTP status", r.status, 200);
    check_text("  its answer's file", answer_field(r.body, "file"), "sounds/tone 1.csv");
    check_text("  its answer's message", answer_field(r.body, "message"), "Uploaded sounds/tone 1.csv (0.0 MB).");
    std::string text;
    read_file(path_join(path_join(data, "sounds"), "tone 1.csv"), &text);
    check_text("  the file written as sent", text, "0\n1\n0\n-1\n");
    r = http_post(port, up, "1\n");
    check_int("the same name again: HTTP status (409, nothing written)", r.status, 409);
    check_text("  its answer says it exists", answer_field(r.body, "exists"), "true");
    read_file(path_join(path_join(data, "sounds"), "tone 1.csv"), &text);
    check_text("  the file as it was", text, "0\n1\n0\n-1\n");
    r = http_post(port, up + "&replace=1", "1\n");
    read_file(path_join(path_join(data, "sounds"), "tone 1.csv"), &text);
    check_text("with replace=1: replaced (HTTP status, content)", std::to_string(r.status) + " " + text, "200 1\n");
    check_int("into a folder of the program's: HTTP status", http_post(port, "/api/data/upload?dir=snapshots&name=a.csv", "1").status,
              400);
    check_int("into a folder outside the data folder: HTTP status",
              http_post(port, "/api/data/upload?dir=" + url_encode("../x") + "&name=a.csv", "1").status, 400);
    check_int("a file of another kind: HTTP status", http_post(port, "/api/data/upload?dir=sounds&name=run.exe", "MZ").status,
              400);
    // a picture of a plot (framework_plan.md, Section 170): a PNG kept in pictures/, byte for byte; the gateway does
    // not read a PNG's content, and http_post sends its body as text, so the bytes after the signature hold no zero
    const std::string png = "\x89PNG\r\n\x1a\n" "a picture of a plot";
    r = http_post(port, "/api/data/upload?dir=pictures&name=index-scope-20261227-143012.png", png);
    check_text("a PNG into pictures (HTTP status, file)", std::to_string(r.status) + " " + answer_field(r.body, "file"),
               "200 pictures/index-scope-20261227-143012.png");
    read_file(path_join(path_join(data, "pictures"), "index-scope-20261227-143012.png"), &text);
    check_int("  the file written as sent (1 = same)", text == png ? 1 : 0, 1);
    r = http_post(port, "/api/data/upload?dir=sounds&name=" + url_encode("M\xC3\xBCller (take).csv"), "1\n");
    check_text("a name with other characters: kept with underscores", answer_field(r.body, "file"),
               "sounds/M__ller _take_.csv");
    r = http_post(port, "/api/data/upload?name=y.csv", "1\n");
    check_text("no folder given: into files", answer_field(r.body, "file"), "files/y.csv");
    r = http_post(port, "/api/data/upload?dir=sounds&name=bench.json",
                  R"({"format":"soundcard-preset","version":1,"sections":{}})");
    check_text("a preset: into presets, whatever the folder (HTTP status, file)",
               std::to_string(r.status) + " " + answer_field(r.body, "file"), "200 presets/bench.json");
    r = http_post(port, "/api/data/upload?dir=sounds&name=x.json", R"({"a":1})");
    check_int("a JSON file that is not a preset: HTTP status", r.status, 400);
    check_int("  nothing left of it in presets (files)",
              path_exists(path_join(path_join(data, "presets"), "x.json")) +
                  path_exists(path_join(path_join(data, "presets"), "x.json.part")),
              0);
    // the list, a download, Delete
    const Reply list = http(port, "GET", "/api/data/files");
    std::string names;
    yyjson_doc* ld = yyjson_read(list.body.data(), list.body.size(), 0);
    yyjson_val* items = ld ? get(yyjson_doc_get_root(ld), "items") : nullptr;
    size_t i, n;
    yyjson_val* it;
    yyjson_arr_foreach(items, i, n, it) { names += (names.empty() ? "" : ", ") + str(get(it, "file")); }
    if (ld) yyjson_doc_free(ld);
    check_text("the list of the user's files: by name, the program's folders left out", names,
               "files/y.csv, pictures/index-scope-20261227-143012.png, sounds/M__ller _take_.csv, "
               "sounds/takes/a b.csv, sounds/tone 1.csv");
    const Reply got = http(port, "GET", "/api/data/file/sounds/" + url_encode("tone 1.csv"));
    check_text("a download of one (HTTP status, content)", std::to_string(got.status) + " " + got.body, "200 1\n");
    check_int("a download from a folder of the program's: HTTP status",
              http(port, "GET", "/api/data/file/presets/bench.json").status, 404);
    // A download as the gateway sends it (server.cpp, http_send_download; framework_plan.md, Section 168): one byte
    // range (RFC 9110, Section 14), If-Range and HEAD, on a file whose name is not ASCII (a u with diaeresis and a
    // sharp s, in UTF-8), which Windows opens by its wide name. The status, the body and Content-Range, each after a
    // space.
    {
        const std::string rname = "Gr\xC3\xBC\xC3\x9F" "e range.bin";
        const std::string rpath = path_join(path_join(data, "sounds"), rname);
        std::string werr;
        check_int("a file for the ranges written (1 = yes)", write_text(rpath, "0123456789abcdef", &werr) ? 1 : 0, 1);
        const std::string url = "/api/data/file/sounds/" + url_encode(rname);
        const Reply whole = http(port, "GET", url);
        check_text("a download: status, body, Accept-Ranges, Content-Length",
                   std::to_string(whole.status) + " " + whole.body + " " + header(whole, "Accept-Ranges") + " " +
                       header(whole, "Content-Length"),
                   "200 0123456789abcdef bytes 16");
        const std::string etag = header(whole, "ETag"), modified = header(whole, "Last-Modified");
        check_int("  it carries an entity tag, Last-Modified and Date (1 = all)",
                  !etag.empty() && !modified.empty() && !header(whole, "Date").empty() ? 1 : 0, 1);
        const auto ranged = [&](const std::string& headers) {
            const Reply r = http(port, "GET", url, headers);
            return std::to_string(r.status) + " " + r.body + " " + header(r, "Content-Range");
        };
        const char* const cases[][2] = {
            {"bytes=2-5", "206 2345 bytes 2-5/16"},
            {"bytes=10-", "206 abcdef bytes 10-15/16"},
            {"bytes=-3", "206 def bytes 13-15/16"},
            {"bytes=12-100", "206 cdef bytes 12-15/16"},
            {"BYTES=0-0", "206 0 bytes 0-0/16"},
            {"bytes=16-", "416  bytes */16"},
            {"bytes=-0", "416  bytes */16"},
            {"bytes=5-2", "200 0123456789abcdef "},
            {"bytes=0-1,4-5", "200 0123456789abcdef "},
            {"items=0-1", "200 0123456789abcdef "},
        };
        for (const auto& c : cases)
            check_text(std::string("  Range: ") + c[0], ranged(std::string("Range: ") + c[0] + "\r\n"), c[1]);
        check_text("  Range with If-Range of its entity tag", ranged("Range: bytes=2-5\r\nIf-Range: " + etag + "\r\n"),
                   "206 2345 bytes 2-5/16");
        check_text("  Range with If-Range of another tag", ranged("Range: bytes=2-5\r\nIf-Range: \"0-0\"\r\n"),
                   "200 0123456789abcdef ");
        check_text("  Range with If-Range of a date", ranged("Range: bytes=2-5\r\nIf-Range: " + modified + "\r\n"),
                   "200 0123456789abcdef ");
        const Reply head = http(port, "HEAD", url), head_ranged = http(port, "HEAD", url, "Range: bytes=2-5\r\n");
        check_text("  HEAD, without and with a Range: status, body, Content-Length, Content-Range",
                   std::to_string(head.status) + " " + head.body + " " + header(head, "Content-Length") + " | " +
                       std::to_string(head_ranged.status) + " " + header(head_ranged, "Content-Length") + " " +
                       header(head_ranged, "Content-Range"),
                   "200  16 | 200 16 ");
        path_unlink(rpath);
    }
    handle_from(6, R"({"type": "files", "action": "delete_file", "name": "sounds/tone 1.csv"})");
    check_line("Delete of one", "folder_message", "folder_level", "Deleted sounds/tone 1.csv.", "ok", "6");
    check_int("  the file is gone (1 = gone)", path_exists(path_join(path_join(data, "sounds"), "tone 1.csv")) ? 0 : 1, 1);
    handle_from(6, R"({"type": "files", "action": "delete_file", "name": "presets/bench.json"})");
    check_line("Delete in a folder of the program's: refused", "folder_message", "folder_level",
               "No file presets/bench.json among the data folder's own files: they lie in its subfolders, not in presets.",
               "error", "6");
    check_calibration_files(port, data);
    // the run's files removed
    std::error_code ec;
    std::filesystem::remove_all(fs_path(path_join(data, "sounds")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "files")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "presets")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "calibration")), ec);
    std::filesystem::remove_all(fs_path(path_join(data, "impedance_sets")), ec);
}

// The page's messages, a meters interval sampled as meters_tick samples it, the state's record, the CSV over HTTP in
// full scale and converted, a closed page, and Clear CSV.
static void check_meters_log(int port) {
    gw_lock();
    meters_log_enable(true);
    const bool mrec0 = meters_log()->recording;
    gw_unlock();
    check_int("the meters log: saving off at the start (1 = on)", mrec0 ? 1 : 0, 0);
    meters_from(4, R"({"type": "meters", "log_record": true})");
    gw_lock();
    const bool mrec1 = meters_log()->recording;
    gw_unlock();
    check_int("  log_record true starts it (1 = on)", mrec1 ? 1 : 0, 1);
    meters_from(4, R"({"type": "meters", "log_traces": [{"key": "rms|0|dBFS", "reading": "rms", "ch": 0, "unit": "dBFS",)"
                   R"( "weighting": "a", "time": "f", "title": "Channel 1: RMS"}]})");
    const std::string mm = R"({"type": "meters", "channels": [{"rms": 0.5, "levels": {}}]})";
    // the calibration in force for these values (framework_plan.md, Section 138): "bench", input 1 at 1 V/FS
    MlogCalibration bench;
    bench.name = "bench";
    bench.inputs = {{0, 1.0, std::nan("")}};
    gw_lock();
    mlog_set_calibration(meters_log(), bench);
    for (int i = 0; i < 5; ++i) mlog_sample(meters_log(), record_folder(), "meters", mm, 1765584000.0 + 0.1 * i);
    const std::string st = gw_state_message();
    gw_unlock();
    yyjson_doc* sd = yyjson_read(st.data(), st.size(), 0);
    yyjson_val* lg = sd ? yyjson_obj_get(yyjson_doc_get_root(sd), "meters_log") : nullptr;
    check_num("the meters log in the state: 10 h at the start (s)", lg ? num(get(lg, "seconds")) : NAN, 36000.0, 0.0);
    check_num("  values kept", lg ? num(get(lg, "kept")) : NAN, 5.0, 0.0);
    check_num("  traces logged now", lg ? num(get(lg, "traces")) : NAN, 1.0, 0.0);
    if (sd) yyjson_doc_free(sd);
    Reply r = http(port, "GET", "/api/trace/meters_log.csv");
    check_int("the meters log over HTTP: status", r.status, 200);
    check_int("  file name (1 = meters-trend-....csv)",
              r.attachment.starts_with("attachment; filename=\"meters-trend-") && r.attachment.ends_with(".csv\""), 1);
    const std::string row0 = "2025-12-13T00:00:00.000Z,0.000,\"Channel 1: RMS\",-3.0102999566398116,dBFS\r\n";
    // the time lines first (interfaces.md, Section 37): written at the check's t0, time zero the first value's time,
    // local times at -05:00 (references: Python's datetime)
    const std::string times = "# written: 2025-12-10T15:53:20.750-05:00\r\n# written_unix: 1765400000.750\r\n"
                              "# time_zero: 2025-12-12T19:00:00.000-05:00\r\n# time_zero_unix: 1765584000.000\r\n";
    const std::string head = times + "time_utc,seconds,trace,value,unit\r\n" + row0;
    check_text("  time lines, header and first row, as the page's Save CSV wrote them",
               r.body.substr(0, std::min(r.body.size(), head.size())), head);
    // converted: the page under dBV names its system, and the gateway converts each value with the calibration of
    // its time, "bench" at 1 V/FS (framework_plan.md, Section 138)
    r = http(port, "GET", "/api/trace/meters_log.csv?system=dbv");
    const std::string conv_head = times + "time_utc,seconds,trace,value,unit,value_fs,unit_fs,calibration\r\n" +
                                  "2025-12-13T00:00:00.000Z,0.000,\"Channel 1: RMS\"," +
                                  mlog_js_number(-3.0102999566398116 + 20.0 * std::log10(1.0 / std::sqrt(2.0))) +
                                  ",dBV,-3.0102999566398116,dBFS,\"Volts (dBV, V), calibration bench\"\r\n";
    check_text("  converted for dBV with the calibration of its time, with the full-scale columns",
               r.body.substr(0, std::min(r.body.size(), conv_head.size())), conv_head);
    gw_page_closed(4);
    gw_lock();
    const size_t now_traces = mlog_traces_now(meters_log());
    gw_unlock();
    check_int("the last page closed while saving: its traces stay, held (plan Section 56.4)",
              static_cast<int64_t>(now_traces), 1);
    meters_from(5, R"({"type": "meters", "log_traces": []})");
    gw_lock();
    const size_t after_list = mlog_traces_now(meters_log());
    gw_unlock();
    check_int("  a page's own list (none) takes over from them", static_cast<int64_t>(after_list), 0);
    meters_from(4, R"({"type": "meters", "log_clear": true})");
    check_int("Clear CSV: nothing left to download", http(port, "GET", "/api/trace/meters_log.csv").status, 404);
    meters_from(4, R"({"type": "meters", "log_s": 7200})");
    gw_lock();
    const double secs = meters_log()->seconds;
    meters_log_enable(false);
    gw_unlock();
    check_num("the length set by log_s (s)", secs, 7200.0, 0.0);
}

int main() {
    gw_init(30);
    // The meter bank as a page's code 80 left it (no engine here to switch): its interval counts as current, as the
    // reference data were made (meters_bank_running; interfaces.md, Section 19.3).
    meters_set_bank_follow(false);
    const uint64_t nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    const int port = 31000 + static_cast<int>(nonce % 24000);
    char err[160] = {};
    if (!server_start("127.0.0.1", port, GATEWAY_DEFAULT_WEB, err, sizeof(err))) {
        std::printf("FAIL server: %s\n1 failed\n", err);
        return 1;
    }
    yyjson_doc* traces_doc = load("files_traces.json");
    yyjson_doc* snaps_doc = load("files_snapshots.json");
    yyjson_doc* cal_doc = load("files_calexport.json");
    yyjson_doc* hist_doc = load("files_lockin_history.json");
    if (!traces_doc || !snaps_doc || !cal_doc || !hist_doc) {
        std::printf("%d checks, %d failed\n", g_checks, g_failed);
        return 1;
    }
    yyjson_val* tr = yyjson_doc_get_root(traces_doc);
    yyjson_val* sn = yyjson_doc_get_root(snaps_doc);
    yyjson_val* inputs = get(tr, "inputs");

    // A data folder of its own (the recorder's folder, as the Files page sets it), without a calibration.
    std::error_code ec;
    const fs::path tmp = fs::temp_directory_path() / ("scm-files-check-" + std::to_string(nonce));
    fs::create_directories(tmp, ec);
    const std::string data = py_path(fs_text(tmp));
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* rec = yyjson_mut_obj(md);
    yyjson_mut_obj_add_str(md, rec, "type", "record");
    yyjson_mut_obj_add_strncpy(md, rec, "dir", data.data(), data.size());
    std::string data_escaped = py_json(yyjson_mut_strncpy(md, data.data(), data.size()), -1);
    data_escaped = data_escaped.substr(1, data_escaped.size() - 2);
    handle("record", py_json(rec, -1));
    yyjson_mut_doc_free(md);
    gw_lock();
    const std::string folder = record_folder();
    calibration_init();  // the calibration of the data folder: none
    gw_unlock();
    check_text("the data folder is the recorder's folder", folder, data);

    // The texts the other parts would give, as the reference gives them to the Python service.
    const std::string readout = str(get(inputs, "readout")), fra_result = str(get(inputs, "fra_result")),
                      fra_gated = str(get(inputs, "fra_gated"));
    // The state as the gateway now sends it, with the replies' origins (interfaces.md, Section 8.3), which a snapshot
    // leaves out: the snapshots below must still match the reference, which has none.
    std::string state = str(get(sn, "state_text"));
    const size_t close = state.rfind('}');
    check_int("the reference's state text is an object", close != std::string::npos ? 1 : 0, 1);
    if (close != std::string::npos) state.insert(close, ",\"replies\":{\"tone.message\":3}");
    files_set_check_texts({&readout, &fra_result, &fra_gated, &state});
    g_t0 = num(get(sn, "t0"));
    files_set_clock_for_check(fixed_clock);
    // every CSV written at t0, its local times at -05:00 on any computer (interfaces.md, Section 37; the reference's
    // texts carry these times: notes/framework/scripts_archive/csv_time/update_reference_data.py)
    csv_time_set_for_check(fixed_clock, -300);

    check_int("the Files page is served: HTTP status", http(port, "GET", "/files").status, 200);
    const Reply unknown = http(port, "GET", "/api/trace/secret.csv");
    check_int("an unknown trace: HTTP status", unknown.status, 404);
    check_text("an unknown trace: text", unknown.body, "no trace secret");
    check_int("GET of the snapshot route: HTTP status", http(port, "GET", "/api/snapshot").status, 405);

    Mappings mp;
    mp.prefix = "scm-files-check-" + std::to_string(nonce);
    if (make_mappings(inputs, &mp)) {
        set_up_parts(inputs, &mp);
        check_csvs(port, get(tr, "csv"), "default calibration");
        check_spectrum_density(port);
        check_spectrum_linear(port);
        const Reply a = http(port, "GET", "/api/trace/scope.csv");
        check_int("scope.csv: sent as a dated download (1 = yes)",
                  a.attachment.starts_with("attachment; filename=\"scope-") && a.attachment.ends_with(".csv\""), 1);
        std::string expected_files = dumps(get(tr, "files_state"));
        if (files_hdf5_available()) {
            expected_files = replace_all(expected_files, "\"hdf5\": false", "\"hdf5\": true");
            expected_files = replace_all(expected_files, "\"formats\": [\"csv\"]", "\"formats\": [\"csv\", \"hdf5\"]");
        }
        check_text("the state's files record (history, options, message, traces available)",
                   state_field("files", data_escaped), expected_files);
        check_lockin_state("the state's lock-in history", get(tr, "lockin_state"));

        // a calibration in the data folder, loaded as at start, then none again
        std::string werr;
        const std::string cal_dir = path_join(data, "calibration");
        make_dirs(cal_dir, &werr);
        write_text(path_join(cal_dir, "bench.json"), str(get(inputs, "calibration_file")), &werr);
        write_text(path_join(cal_dir, "current.txt"), "bench", &werr);
        gw_lock();
        calibration_init();
        gw_unlock();
        check_csvs(port, get(tr, "csv_calibrated"), "calibration loaded");
        path_unlink(path_join(cal_dir, "current.txt"));
        gw_lock();
        calibration_init();
        gw_unlock();

        if (files_hdf5_available()) handle("files", "{\"type\": \"files\", \"action\": \"options\", \"formats\": [\"csv\"]}");
        check_snapshots(port, sn, data, data_escaped);
        check_reply_lines(data);
        if (files_hdf5_available()) {
            const auto& items = files_history().items;
            const auto path = path_join(data, "snapshot-check.h5");
            std::string bytes, error;
            const bool wrote = !items.empty() && write_hdf5(path, items.front().snap, &error);
            check_int("a snapshot exports as HDF5", wrote, 1);
            check_int("the exported snapshot has an HDF5 signature",
                      wrote && read_file(path, &bytes) && bytes.starts_with("\x89HDF\r\n\x1a\n"), 1);
        }
        check_history(yyjson_doc_get_root(hist_doc));
        check_spaced_history();
        // the scope's frames overwritten in the input ring: the trace is refused rather than mixed
        const std::vector<float> zeros(2 * 1024, 0.0f);
        ring_write(&mp.in.ring, zeros.data(), 1024);
        ring_write(&mp.in.ring, zeros.data(), 1024);
        check_int("an overwritten scope trace: HTTP status", http(port, "GET", "/api/trace/scope.csv").status, 404);
        check_correlation_trace(port, &mp);
        check_trace_csv_newest(port, &mp);
        close_parts(&mp);
    }
    check_calexport(yyjson_doc_get_root(cal_doc));
    check_disk_csv(port, data);
    check_spot_csv(port);
    check_meters_log(port);
    check_data_files(port, data);

    files_set_check_texts({nullptr, nullptr, nullptr, nullptr});
    files_set_clock_for_check(nullptr);
    csv_time_set_for_check(nullptr, kCsvTimeLocalOffset);
    server_stop();
    fs::remove_all(tmp, ec);
    yyjson_doc_free(traces_doc);
    yyjson_doc_free(snaps_doc);
    yyjson_doc_free(cal_doc);
    yyjson_doc_free(hist_doc);
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed != 0;
}
