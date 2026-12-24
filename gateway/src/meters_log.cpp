// The Meters page's trend log on disk (meters_log.h; framework_plan.md, Section 55).
#include "meters_log.h"

#include <algorithm>
#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <set>
#include <system_error>

#include "csv_time.h"
#include "instance.h"  // gw_instance_folder
#include "record_files.h"  // fs_path, fs_text: UTF-8 paths
#include "yyjson.h"

namespace fs = std::filesystem;

namespace {

constexpr size_t kPendRecords = (4u << 20) / sizeof(MlogRecord);  // written once this many are gathered, whatever span

// The readings of the Meters page (meters.js, READINGS): the source of each and its key in that source's message.
struct Reading {
    const char* name;
    const char* src;  // meters, level, harmonics, spectrum, waveform
    const char* key;
};
// "harmonics": the engine's harmonic fit in a meters message's channel (interfaces.md, Section 26.6), key "thd" (thd_db
// for a trace kept in dB, thd_pct in %), "hd_dbc.i" (harmonic i + 2 in dBc), level_dbfs or phase_deg.
const Reading kReadings[] = {{"rms", "meters", "rms"},           {"ac_rms", "meters", "ac_rms"},
                             {"mean", "meters", "mean"},         {"peak", "meters", "peak"},
                             {"pkpk", "meters", "pkpk"},         {"max", "meters", "max"},
                             {"min", "meters", "min"},           {"crest", "meters", "crest"},
                             {"level", "level", ""},             {"peak_hold", "meters", "peak_hold"},
                             {"peak_freq", "spectrum", "f1_hz"}, {"freq", "waveform", "freq_hz"},
                             {"thd", "spectrum", "thd_pct"},     {"thdn", "spectrum", "thdn_pct"},
                             {"snr", "spectrum", "snr_db"},      {"thd_fit", "harmonics", "thd"},
                             {"h2_fit", "harmonics", "hd_dbc.0"}, {"h3_fit", "harmonics", "hd_dbc.1"},
                             {"h4_fit", "harmonics", "hd_dbc.2"}, {"h5_fit", "harmonics", "hd_dbc.3"},
                             {"fund_fit", "harmonics", "level_dbfs"}, {"phase_fit", "harmonics", "phase_deg"},
                             // the Note (framework_plan.md, Section 93.9): fed by the readout, its frequency from
                             // its source (note_value)
                             {"note", "spectrum", "f1_hz"}};

const Reading* reading_of(const std::string& name) {
    for (const Reading& r : kReadings)
        if (name == r.name) return &r;
    return nullptr;
}

// meters.js, feeds: a meters message feeds the meters, the levels and the harmonic fit, a readout the spectrum's and
// the waveform's.
bool feeds(const Reading* r, const char* source) {
    const bool meters = std::strcmp(r->src, "meters") == 0 || std::strcmp(r->src, "level") == 0 ||
                        std::strcmp(r->src, "harmonics") == 0;
    return std::strcmp(source, "meters") == 0 ? meters : (std::strcmp(source, "readout") == 0 && !meters);
}

// A Note's value (framework_plan.md, Section 93.9; meters.js, chromatic): the frequency f on the chromatic scale
// against the trace's A4, n = 12 log2(f / ref) semitones (Eq. 346) and the nearest N = floor(n + 1/2): the MIDI number
// 69 + N (Eq. 347) for unit "note", the cents 100 (n - N) for "cents". NaN without a positive f and reference, and
// while the spectrum's fundamental level is below the gate or not given.
double note_value(const MlogTrace& tr, double f, double level) {
    if (!(level >= tr.gate) || !(f > 0.0) || !(tr.ref > 0.0)) return NAN;
    const double n = 12.0 * std::log2(f / tr.ref), N = std::floor(n + 0.5);
    return tr.unit == "cents" ? 100.0 * (n - N) : 69.0 + N;
}

// A frequency f (Hz) in the trace's unit (meters.js, inUnit): Hz; samples, the periodicity rate / f (Eq. 350); s, the
// period 1 / f; RPM, 60 f / k (Eq. 351), k being the count of events or of a two-stroke engine's cylinders, or half
// the cylinders of a four-stroke engine (Eq. 353). NaN where none follows.
double frequency_in(const MlogTrace& tr, double f, double rate) {
    if (tr.unit == "Hz") return f;
    if (!(f > 0.0)) return NAN;
    if (tr.unit == "samples") return rate > 0.0 ? rate / f : NAN;
    if (tr.unit == "s") return 1.0 / f;
    if (tr.unit == "RPM") {
        const double k = tr.kind == "four" ? tr.count / 2.0 : tr.count;
        return k > 0.0 ? 60.0 * f / k : NAN;
    }
    return f;
}

double segment_seconds(const MetersLog* h) { return std::min(3600.0, std::max(h->seconds / 10.0, 1.0)); }
double pend_seconds(const MetersLog* h) { return std::min(10.0, segment_seconds(h)); }
double cutoff_of(const MetersLog* h) { return h->last - h->seconds; }  // the records at or after it are kept

void drop_file(MetersLog* h, const std::string& path) {
    if (h->readers > 0) {
        h->doomed.push_back(path);
        return;
    }
    std::error_code ec;
    fs::remove(fs_path(path), ec);
}

void close_current(MetersLog* h) {
    if (h->cur != nullptr) {
        std::fclose(h->cur);
        h->cur = nullptr;
    }
}

void drop_all(MetersLog* h) {
    close_current(h);
    for (const auto& s : h->segs) drop_file(h, s.path);
    h->segs.clear();
    h->pend.clear();
    h->cals.clear();
    h->has_last = false;
    h->last = 0.0;
}

void remove_leftovers(MetersLog* h) {
    std::error_code ec;
    // every step with an error code, so that a folder that fails while it is read (a network share, a disk
    // taken out) ends the walk instead of throwing (framework_plan.md, Section 147.8)
    for (fs::directory_iterator it(fs_path(h->dir), ec), end; !ec && it != end; it.increment(ec)) {
        const fs::directory_entry& e = *it;
        const std::string name = fs_text(e.path().filename());
        if (name.rfind("seg-", 0) == 0 && name.size() > 8 && name.substr(name.size() - 4) == ".mlg") {
            std::error_code ec2;
            fs::remove(e.path(), ec2);
        }
    }
}

void trim(MetersLog* h) {
    if (!h->has_last) return;
    const double cut = cutoff_of(h);
    while (!h->segs.empty() && h->segs.front().last < cut) {
        if (h->segs.size() == 1) close_current(h);
        drop_file(h, h->segs.front().path);
        h->segs.erase(h->segs.begin());
    }
    // the calibrations: the newest at or before the cutoff stays, for the oldest values kept (Section 138)
    while (h->cals.size() > 1 && h->cals[1].t <= cut) h->cals.erase(h->cals.begin());
}

bool same_number(double a, double b) { return a == b || (std::isnan(a) && std::isnan(b)); }

bool same_calibration(const MlogCalibration& a, const MlogCalibration& b) {
    if (a.name != b.name || a.volume_warning != b.volume_warning || a.inputs.size() != b.inputs.size()) return false;
    for (size_t i = 0; i < a.inputs.size(); ++i)
        if (a.inputs[i].ch != b.inputs[i].ch || !same_number(a.inputs[i].k_v_per_fs, b.inputs[i].k_v_per_fs) ||
            !same_number(a.inputs[i].fs_spl_db, b.inputs[i].fs_spl_db))
            return false;
    return true;
}

bool open_segment(MetersLog* h, double first) {
    std::error_code ec;
    fs::create_directories(fs_path(h->dir), ec);
    MlogSegment s;
    s.path = fs_text(fs_path(h->dir) / ("seg-" + std::to_string(h->next_file++) + ".mlg"));
    s.first = s.last = first;
    errno = 0;
#ifdef _WIN32
    h->cur = _wfopen(fs_path(s.path).wstring().c_str(), L"wb");
#else
    h->cur = std::fopen(s.path.c_str(), "wb");
#endif
    if (h->cur == nullptr) {
        const std::string why = ec ? ec.message() : errno ? std::generic_category().message(errno) : "";
        h->error = "the log could not be written to " + h->dir + (why.empty() ? "" : ": " + why);
        h->error_t = first;
        return false;
    }
    h->segs.push_back(s);
    return true;
}

void flush_pending(MetersLog* h) {
    if (h->pend.empty()) return;
    if (!h->error.empty()) {
        h->pend.clear();
        return;
    }
    if (h->cur == nullptr || h->pend.front().t - h->segs.back().first >= segment_seconds(h)) {
        close_current(h);
        if (!open_segment(h, h->pend.front().t)) {
            h->pend.clear();
            return;
        }
    }
    if (std::fwrite(h->pend.data(), sizeof(MlogRecord), h->pend.size(), h->cur) != h->pend.size()) {
        h->error = "the log could not be written to " + h->dir + " (the disk may be full)";
        h->error_t = h->pend.front().t;
        close_current(h);
        h->pend.clear();
        return;
    }
    MlogSegment& s = h->segs.back();
    s.records += h->pend.size();
    s.bytes += h->pend.size() * sizeof(MlogRecord);
    s.last = h->pend.back().t;
    h->pend.clear();
}

// The trace's number in the table, added when new.
uint32_t trace_id(MetersLog* h, const MlogTrace& tr) {
    for (size_t i = 0; i < h->traces.size(); ++i)
        if (h->traces[i].key == tr.key) {
            h->traces[i].title = tr.title;  // the page's newest wording
            return static_cast<uint32_t>(i);
        }
    h->traces.push_back(tr);
    return static_cast<uint32_t>(h->traces.size() - 1);
}

yyjson_val* at_index(yyjson_val* arr, int i) {
    return arr != nullptr && yyjson_is_arr(arr) && i >= 0 ? yyjson_arr_get(arr, static_cast<size_t>(i)) : nullptr;
}

// ISO 8601 with milliseconds, as JavaScript's Date.toISOString of new Date(t * 1000).
std::string iso_utc(double t) {
    const double ms_total = std::trunc(t * 1000.0);  // the Date constructor drops the fraction of a millisecond
    const int64_t ms = static_cast<int64_t>(ms_total);
    int64_t sec = ms / 1000, frac = ms % 1000;
    if (frac < 0) {
        frac += 1000;
        sec -= 1;
    }
    const std::time_t tt = static_cast<std::time_t>(sec);
    std::tm tm{};
#ifdef _WIN32
    gmtime_s(&tm, &tt);
#else
    gmtime_r(&tt, &tm);
#endif
    char buf[96];  // room for every field at an int's widest, which gcc's -Wformat-truncation assumes
    std::snprintf(buf, sizeof(buf), "%04d-%02d-%02dT%02d:%02d:%02d.%03dZ", tm.tm_year + 1900, tm.tm_mon + 1, tm.tm_mday,
                  tm.tm_hour, tm.tm_min, tm.tm_sec, static_cast<int>(frac));
    return buf;
}

std::string csv_quoted(const std::string& s) {
    std::string out = "\"";
    for (char c : s) out += c == '"' ? std::string("\"\"") : std::string(1, c);
    return out + "\"";
}

// A CSV field as the page writes it (meters.js, csvField): quoted, its quotes doubled, when it holds a comma, a quote
// or a line break, as RPM's machine does; as it is otherwise.
std::string csv_field(const std::string& s) {
    return s.find_first_of(",\"\r\n") == std::string::npos ? s : csv_quoted(s);
}

}  // namespace

std::string mlog_js_number(double x) {
    if (std::isnan(x)) return "NaN";
    if (std::isinf(x)) return x > 0 ? "Infinity" : "-Infinity";
    if (x == 0.0) return "0";
    char buf[64];
    const auto res = std::to_chars(buf, buf + sizeof(buf), std::fabs(x), std::chars_format::scientific);
    const std::string sci(buf, res.ptr);  // d.ddde+XX, the shortest digits that read back
    const size_t e = sci.find('e');
    std::string digits;
    for (size_t i = 0; i < e; ++i)
        if (sci[i] != '.') digits += sci[i];
    const int n = std::stoi(sci.substr(e + 1)) + 1;  // x = 0.digits x 10^n
    const int k = static_cast<int>(digits.size());
    std::string out = x < 0 ? "-" : "";
    if (k <= n && n <= 21) {
        out += digits + std::string(static_cast<size_t>(n - k), '0');
    } else if (0 < n && n <= 21) {
        out += digits.substr(0, static_cast<size_t>(n)) + "." + digits.substr(static_cast<size_t>(n));
    } else if (-6 < n && n <= 0) {
        out += "0." + std::string(static_cast<size_t>(-n), '0') + digits;
    } else {
        const int ex = n - 1;
        out += digits.substr(0, 1);
        if (k > 1) out += "." + digits.substr(1);
        out += std::string("e") + (ex < 0 ? "-" : "+") + std::to_string(std::abs(ex));
    }
    return out;
}

double mlog_value(const MlogTrace& tr, const char* source, const std::string& message, bool* fed) {
    *fed = false;
    const Reading* r = reading_of(tr.reading);
    if (r == nullptr || !feeds(r, source)) return NAN;
    *fed = true;
    yyjson_doc* doc = yyjson_read(message.data(), message.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (doc == nullptr) return NAN;
    yyjson_val* root = yyjson_doc_get_root(doc);
    yyjson_val* v = nullptr;
    double level = NAN, rate = NAN;  // a Note's gate level; the readout's sample rate, for a periodicity
    if (std::strcmp(r->src, "meters") == 0 || std::strcmp(r->src, "level") == 0) {
        yyjson_val* c = at_index(yyjson_obj_get(root, "channels"), tr.ch);
        if (c != nullptr)
            v = std::strcmp(r->src, "level") == 0
                    ? yyjson_obj_get(yyjson_obj_get(c, "levels"), (tr.weighting + tr.time).c_str())
                    : yyjson_obj_get(c, r->key);
    } else if (std::strcmp(r->src, "harmonics") == 0) {
        // the harmonic fit's reading of the interval (meters.js, valueFs); none while the tone is off or changing
        yyjson_val* c = at_index(yyjson_obj_get(root, "channels"), tr.ch);
        yyjson_val* h = c != nullptr ? yyjson_obj_get(c, "harmonics") : nullptr;
        if (h != nullptr && yyjson_is_obj(h) && yyjson_is_true(yyjson_obj_get(h, "reading"))) {
            if (std::strcmp(r->key, "thd") == 0)
                v = yyjson_obj_get(h, tr.unit == "dB" ? "thd_db" : "thd_pct");
            else if (std::strncmp(r->key, "hd_dbc.", 7) == 0)
                v = at_index(yyjson_obj_get(h, "hd_dbc"), std::atoi(r->key + 7));
            else
                v = yyjson_obj_get(h, r->key);
        }
    } else {
        yyjson_val* m = yyjson_obj_get(root, "measurements");
        if (tr.reading == "note") {
            // a Note (meters.js, noteReading): its source's frequency, and the spectrum's fundamental level on its
            // channel for its gate
            yyjson_val* s = at_index(m != nullptr ? yyjson_obj_get(m, "spectrum") : nullptr, tr.ch);
            yyjson_val* lv = s != nullptr ? yyjson_obj_get(s, "level_dbfs") : nullptr;
            level = lv != nullptr && yyjson_is_num(lv) ? yyjson_get_num(lv) : NAN;
            const bool crossings = tr.source == "crossings";
            yyjson_val* c = crossings ? at_index(m != nullptr ? yyjson_obj_get(m, "waveform") : nullptr, tr.ch) : s;
            if (c != nullptr) v = yyjson_obj_get(c, crossings ? "freq_hz" : "f1_hz");
        } else {
            yyjson_val* c = at_index(m != nullptr ? yyjson_obj_get(m, r->src) : nullptr, tr.ch);
            if (c != nullptr) v = yyjson_obj_get(c, r->key);
        }
        yyjson_val* rv = yyjson_obj_get(root, "rate");
        rate = rv != nullptr && yyjson_is_num(rv) ? yyjson_get_num(rv) : NAN;
    }
    double x = v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : NAN;
    yyjson_doc_free(doc);
    if (!std::isfinite(x)) return NAN;
    if (tr.reading == "note") return note_value(tr, x, level);
    if (tr.reading == "peak_freq" || tr.reading == "freq") return frequency_in(tr, x, rate);
    if (tr.unit == "dBFS" && std::strcmp(r->src, "meters") == 0) {
        // rms values: 20 log10(x sqrt 2), a full-scale sine at 0 dBFS (AES17); peaks: 20 log10(x)
        const double k = (std::strcmp(r->key, "peak") == 0 || std::strcmp(r->key, "peak_hold") == 0) ? 1.0 : std::sqrt(2.0);
        return x > 0 ? 20.0 * std::log10(x * k) : NAN;
    }
    if (tr.unit == "dB" && std::strcmp(r->key, "crest") == 0) return x > 0 ? 20.0 * std::log10(x) : NAN;
    return x;
}

void mlog_set_page_traces(MetersLog* h, int page, const std::vector<MlogTrace>& traces) {
    if (page == kMlogHeldPage) return;
    h->page_keys.erase(kMlogHeldPage);  // a page's own list takes over from the traces held for a closed one
    std::vector<std::string> keys;
    for (const MlogTrace& tr : traces) {
        if (reading_of(tr.reading) == nullptr || tr.key.empty()) continue;
        trace_id(h, tr);
        keys.push_back(tr.key);
    }
    if (keys.empty())
        h->page_keys.erase(page);
    else
        h->page_keys[page] = keys;
}

void mlog_page_closed(MetersLog* h, int page) {
    const auto it = h->page_keys.find(page);
    if (it == h->page_keys.end()) return;
    // the last page with trend traces, while saving: its traces stay, held, and are logged on (Section 56.4)
    if (h->recording && h->page_keys.size() == 1) h->page_keys[kMlogHeldPage] = it->second;
    h->page_keys.erase(page);
}

bool mlog_wants(const MetersLog* h, const char* source) {
    if (!h->enabled || !h->recording) return false;
    for (const auto& [page, keys] : h->page_keys)
        for (const std::string& key : keys)
            for (const MlogTrace& tr : h->traces) {
                if (tr.key != key) continue;
                const Reading* r = reading_of(tr.reading);
                if (r != nullptr && feeds(r, source)) return true;
                break;
            }
    return false;
}

bool mlog_wants_harmonics(const MetersLog* h) {
    if (!h->enabled || !h->recording) return false;
    for (const auto& [page, keys] : h->page_keys)
        for (const std::string& key : keys)
            for (const MlogTrace& tr : h->traces) {
                if (tr.key != key) continue;
                const Reading* r = reading_of(tr.reading);
                if (r != nullptr && std::strcmp(r->src, "harmonics") == 0) return true;
                break;
            }
    return false;
}

size_t mlog_traces_now(const MetersLog* h) {
    std::set<std::string> keys;
    for (const auto& [page, ks] : h->page_keys) keys.insert(ks.begin(), ks.end());
    return keys.size();
}

void mlog_set_seconds(MetersLog* h, double seconds) {
    h->seconds = seconds;
    trim(h);
}

void mlog_sample(MetersLog* h, const std::string& folder, const char* source, const std::string& message, double t) {
    if (!h->enabled || !h->recording || folder.empty() || h->page_keys.empty()) return;
    // instance k from 2 on keeps its own subfolder, meters_log/k (instance.h; framework_plan.md, Section 148)
    const std::string dir = gw_instance_folder(fs_text(fs_path(folder) / "meters_log"));
    if (dir != h->dir) {  // a new data folder (or the first values): start there, without an earlier run's files
        drop_all(h);
        h->dir = dir;
        h->error.clear();
        remove_leftovers(h);
    }
    if (!h->error.empty()) return;  // writing failed: nothing more until Clear or another folder
    const size_t before = h->pend.size();
    std::set<std::string> done;
    for (const auto& [page, keys] : h->page_keys)
        for (const std::string& key : keys) {
            if (!done.insert(key).second) continue;  // a trace two pages show is logged once
            for (size_t i = 0; i < h->traces.size(); ++i) {
                if (h->traces[i].key != key) continue;
                bool fed = false;
                const double v = mlog_value(h->traces[i], source, message, &fed);
                if (fed) h->pend.push_back({t, v, static_cast<uint32_t>(i), 0});
                break;
            }
        }
    if (h->pend.size() == before) return;  // the message feeds none of the traces
    // the calibration of these values, recorded at the first value logged under it (framework_plan.md, Section 138)
    if (h->cals.empty() || !same_calibration(h->cals.back(), h->cal_now)) {
        h->cals.push_back(h->cal_now);
        h->cals.back().t = t;
    }
    h->last = h->has_last ? std::max(h->last, t) : t;  // a clock set back does not shorten the log
    h->has_last = true;
    if (h->pend.back().t - h->pend.front().t >= pend_seconds(h) || h->pend.size() >= kPendRecords) flush_pending(h);
    trim(h);
}

void mlog_set_recording(MetersLog* h, bool on) {
    if (h->recording && !on) {
        flush_pending(h);
        if (h->cur != nullptr) std::fflush(h->cur);
    }
    h->recording = on;
    if (!on) h->page_keys.erase(kMlogHeldPage);  // nothing more to keep logging for a closed page
}

void mlog_set_calibration(MetersLog* h, const MlogCalibration& c) { h->cal_now = c; }

void mlog_clear(MetersLog* h) {
    drop_all(h);
    h->error.clear();
}

uint64_t mlog_records(const MetersLog* h) {
    if (!h->has_last) return 0;
    const double cut = cutoff_of(h);
    uint64_t n = 0;
    for (const auto& s : h->segs) {
        if (s.first >= cut) {
            n += s.records;
            continue;
        }
        // the oldest segment, partly older than the length: its records are spread evenly enough to count by time
        if (s.last >= cut && s.last > s.first)
            n += static_cast<uint64_t>(std::llround(static_cast<double>(s.records) * (s.last - cut) / (s.last - s.first)));
    }
    for (const MlogRecord& r : h->pend) n += r.t >= cut;
    return n;
}

uint64_t mlog_bytes(const MetersLog* h) {
    uint64_t n = 0;
    for (const auto& s : h->segs) n += s.bytes;
    return n;
}

bool mlog_view(MetersLog* h, MlogView* v) {
    if (!h->has_last || !h->error.empty()) return false;
    flush_pending(h);
    if (h->segs.empty() || !h->error.empty()) return false;
    if (h->cur != nullptr) std::fflush(h->cur);
    v->paths.clear();
    v->bytes.clear();
    for (const auto& s : h->segs) {
        v->paths.push_back(s.path);
        v->bytes.push_back(s.bytes);
    }
    v->cutoff = cutoff_of(h);
    v->traces = h->traces;
    v->cals = h->cals;
    ++h->readers;
    return true;
}

void mlog_release(MetersLog* h) {
    if (h->readers > 0) --h->readers;
    if (h->readers > 0) return;
    for (const auto& p : h->doomed) {
        std::error_code ec;
        fs::remove(fs_path(p), ec);
    }
    h->doomed.clear();
}

// One value in a system of physical units with the calibration of its time, by the page's rules (frontend/web/units.js,
// factor and offset; meters.js, converter and shownUnit): a level in dBFS plus the channel's offset, 20 log10(K/sqrt 2)
// in dBV, 2.2185 dB more in dBu, L_FS in dB SPL; a value in FS times its factor, K in V or sqrt(2) p0 10^(L_FS / 20)
// in Pa; a peak kept in dBFS and shown as a value, 10^(v / 20) times the factor. A channel the calibration cannot
// convert keeps its value and full-scale unit, and any other unit passes as it is (framework_plan.md, Section 138).
static void convert_value(const MlogTrace& tr, double v, const std::string& sys, const MlogCalibration* c, double* out,
                          std::string* unit) {
    const double nan = std::nan("");
    const double p0 = 20e-6;                                   // Pa, 0 dB SPL (units.js, P0)
    const double dbu = -20.0 * std::log10(std::sqrt(0.6));     // dBu - dBV (units.js, DBU)
    double factor = nan, offset = nan;
    const MlogCalInput* in = nullptr;
    if (c != nullptr)
        for (const MlogCalInput& e : c->inputs)
            if (e.ch == tr.ch) in = &e;
    if (in != nullptr && sys == "spl" && std::isfinite(in->fs_spl_db)) {
        factor = std::sqrt(2.0) * p0 * std::pow(10.0, in->fs_spl_db / 20.0);
        offset = in->fs_spl_db;
    } else if (in != nullptr && sys != "spl" && std::isfinite(in->k_v_per_fs) && in->k_v_per_fs != 0.0) {
        factor = in->k_v_per_fs;  // a factor of 0 (a damaged file) converts nothing, as units.js says
        offset = 20.0 * std::log10(in->k_v_per_fs / std::sqrt(2.0)) + (sys == "dbu" ? dbu : 0.0);
    }
    const char* level = sys == "dbv" ? "dBV" : sys == "dbu" ? "dBu" : "dB SPL";
    const char* linear = sys == "spl" ? "Pa" : "V";
    const bool in_dbfs = tr.unit == "dBFS";
    if (in_dbfs && (tr.reading == "peak" || tr.reading == "peak_hold") && std::isfinite(factor)) {
        *out = std::pow(10.0, v / 20.0) * factor;
        *unit = linear;
    } else if (in_dbfs) {
        *out = std::isfinite(offset) ? v + offset : v;
        *unit = std::isfinite(offset) ? level : "dBFS";
    } else if (tr.unit == "FS") {
        *out = std::isfinite(factor) ? v * factor : v;
        *unit = std::isfinite(factor) ? linear : "FS";
    } else {
        *out = v;
        *unit = tr.csv_unit.empty() ? tr.unit : tr.csv_unit;
    }
}

// A calibration as the page describes one under physical units (units.js, describe): the system, the calibration's
// name, and the input volume's warning when it disagreed.
static std::string calibration_text(const std::string& sys, const MlogCalibration* c) {
    std::string s = sys == "dbv" ? "Volts (dBV, V)" : sys == "dbu" ? "Volts (dBu, V)" : "Pascals (dB SPL, Pa)";
    s += ", calibration " + (c != nullptr && !c->name.empty() ? c->name : std::string("(unsaved)"));
    if (c != nullptr && !c->volume_warning.empty()) {
        std::string w = c->volume_warning;
        if (w.rfind("The ", 0) == 0) w[0] = 't';  // after a semicolon
        s += "; " + w;
    }
    return s;
}

bool mlog_write_csv(const MlogView& v, const std::string& system, double written,
                    const std::function<bool(const std::string&)>& sink) {
    const bool physical = system == "dbv" || system == "dbu" || system == "spl";
    // each record's calibration: the newest of the view's that began at or before its time, else the oldest
    std::vector<std::string> cal_texts;
    for (const MlogCalibration& c : v.cals) cal_texts.push_back("," + csv_quoted(calibration_text(system, &c)));
    const std::string no_cal = "," + csv_quoted(calibration_text(system, nullptr));
    const auto cal_of = [&v](double t) -> size_t {
        size_t k = 0;
        while (k + 1 < v.cals.size() && v.cals[k + 1].t <= t) ++k;
        return k;
    };
    // the column header follows the time lines, which need the first value's time: both go in front of the rows when
    // the first value is found (before anything is sent), or alone at the end of a view without one
    const std::string columns = std::string("time_utc,seconds,trace,value,unit") +
                                (physical ? ",value_fs,unit_fs,calibration" : "") + "\r\n";
    std::string out;
    bool have_first = false;
    double first = 0.0;
    std::vector<MlogRecord> buf(4096);
    for (size_t k = 0; k < v.paths.size(); ++k) {
#ifdef _WIN32
        std::FILE* f = _wfopen(fs_path(v.paths[k]).wstring().c_str(), L"rb");
#else
        std::FILE* f = std::fopen(v.paths[k].c_str(), "rb");
#endif
        if (f == nullptr) return false;
        uint64_t left = v.bytes[k] / sizeof(MlogRecord);  // what the view saw; later records are the next CSV's
        while (left > 0) {
            const size_t want = static_cast<size_t>(std::min<uint64_t>(left, buf.size()));
            if (std::fread(buf.data(), sizeof(MlogRecord), want, f) != want) {
                std::fclose(f);
                return false;
            }
            left -= want;
            for (size_t i = 0; i < want; ++i) {
                const MlogRecord& r = buf[i];
                if (r.t < v.cutoff || r.id >= v.traces.size()) continue;
                if (!have_first) {
                    first = r.t;
                    have_first = true;
                    out = csv_time_header(written, first, "# ", "\r\n") + columns + out;
                }
                const MlogTrace& tr = v.traces[r.id];
                const bool has = std::isfinite(r.v);
                // the unit as the page's CSV names it: a Note's and RPM's self-describing (Section 93.9), any
                // other's the unit kept
                const std::string named = csv_field(tr.csv_unit.empty() ? tr.unit : tr.csv_unit);
                std::string value = has ? mlog_js_number(r.v) : "", unit = named, cal;
                if (physical) {
                    const size_t ci = cal_of(r.t);
                    const MlogCalibration* c = v.cals.empty() ? nullptr : &v.cals[ci];
                    double x = r.v;
                    std::string u;
                    convert_value(tr, r.v, system, c, &x, &u);
                    unit = csv_field(u);
                    if (has) value = mlog_js_number(x);
                    cal = c != nullptr ? cal_texts[ci] : no_cal;
                }
                char secs[48];
                std::snprintf(secs, sizeof(secs), "%.3f", r.t - first);
                out += iso_utc(r.t) + "," + secs + "," + csv_quoted(tr.title) + "," + value + "," + unit;
                if (physical) out += "," + (has ? mlog_js_number(r.v) : std::string()) + "," + named + cal;
                out += "\r\n";
                if (out.size() >= (1u << 20)) {
                    if (!sink(out)) {
                        std::fclose(f);
                        return false;
                    }
                    out.clear();
                }
            }
        }
        std::fclose(f);
    }
    if (!have_first) out = csv_time_header(written, std::nan(""), "# ", "\r\n") + columns;
    return out.empty() || sink(out);
}
