// The correlation page part (modules.h): the engine's correlation averager (framework_plan.md, Section 145;
// notes/framework/interfaces.md, Section 41) and the list of active channels every page honours (Sections 145.10 to
// 145.13).
//
// The active channels. The store's "active_channels" is null until a page sends the table its browser keeps (the rule
// of the kept forms, Section 86.14), then {"inputs": {device: [channels]}, "outputs": {device: [channels]}}: one list
// for each device, by its name as a preset names it (the device's name, or on an ASIO driver the driver's), the channels
// counted from 1; a device the table does not name has every channel active. The state carries the table
// ("active_channels") and the lists of the devices open ("active"). The message "active_channels" replaces the table
// ({table}) or one device's list ({direction, device, channels}).
//
// The correlation. The store's "correlation_settings" is null until a page sends the settings its browser keeps, then
// the page's settings: the record length (nfft), the estimator, the overlap, the average as the spectrum's (average,
// length_by, count, seconds), reject_overload, remove_mean (each record's own mean taken out, off by default: Section
// 149.6), the offset of an output's pair (none, delta: the gateway's offset record as command 35 gave it, fra: the
// FRA's delay kept) and the entries ticked, each {a, b, invert, phat} with a and b
// "in<k>" or "out<k>" (from 1; a == b: an autocorrelation). The entries whose signals are all active and present go
// to the engine: their signals staged by code 24, the setting by code 23; none: code 25. They are sent again when the
// settings, the active lists, the streams or the engine change. Each pass, the engine's newest result in the slot
// "correlation" goes to the pages that show the view "correlation" as a binary message of kind 12, with each row's
// automatic peak (meas_correlation_peak_range): a pair's of largest magnitude within kCorrSearchFraction of the lags,
// an autocorrelation's largest value past its first zero crossing after lag 0 (Section 145.8), each refined by a
// parabola (Eq. 194).
//
// The mathematics is the engine's (engine/src/correlation.h and correlation.cpp, where each estimator is cited); this
// file chooses what runs and passes the result on. A pair's "phat" asks for the phase transform, the GCC-PHAT
// weighting G_ab / |G_ab| of C. H. Knapp and G. C. Carter, "The Generalized Correlation Method for Estimation of
// Time Delay", IEEE Transactions on Acoustics, Speech, and Signal Processing 24(4), 320-327, August 1976,
// https://doi.org/10.1109/TASSP.1976.1162830, as engine/src/correlation.cpp cites it at corr_rows. The peak's
// parabola, Eq. 194 of the plan (measure.cpp), is the three-point vertex p = (1/2)(alpha - gamma) /
// (alpha - 2 beta + gamma) of J. O. Smith III, "Spectral Audio Signal Processing", W3K Publishing, 2011,
// ISBN 978-0-9745607-3-1, section "Quadratic Interpolation of Spectral Peaks",
// https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html. The search limit
// kCorrSearchFraction = 0.7 is the user's choice (engine/src/correlation.h; framework_plan.md, Sections 91.1 and
// 145.17).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "command_ring.h"
#include "correlation.h"
#include "defaults.h"
#include "file_io.h"  // read_whole_file
#include "gw.h"
#include "measure.h"
#include "modules.h"
#include "preset.h"
#include "processing.h"  // hop_from_overlap, segments_for_seconds
#include "record_files.h"  // fs_path, make_dirs, path_join, write_text
#include "results_layout.h"

namespace {

constexpr uint32_t KIND_CORRELATION = 12;  // the binary message's kind (interfaces.md, Section 41.4)
// At most 30 results a second of capture, the spectrum's rate (main_page.cpp, kSpectrumPublishS; framework_plan.md,
// Section 104.1: the engine publishes when a result ends at least round(f_s / 30) frames after the last), a design
// choice; it is the args[3] of code 23 (interfaces.md, Section 41.2).
constexpr double kCorrPublishS = 1.0 / 30.0;  // the shortest time between two results, as the spectrum's

GwReply g_message;           // the engine's reply to the last setting or action (reply.h)
std::string g_level = "ok";  // "ok" or "error"
uint64_t g_n = 0;            // the number of the result read last
Result g_res;
bool g_have_info = false;
CorrResultInfo g_info = {};
uint32_t g_flags = 0;        // the last result's RESF_COMPLETE and RESF_HELD
double g_tag = 0.0;          // the number of the setting sent last
int64_t g_load = 0;          // code 24's load number
bool g_on = false;           // the engine runs the averager as sent
std::string g_sent;          // what was sent last (the setting and the entries), "" for none
std::string g_streams;       // the streams the entries were last worked out for
uint32_t g_running = 0;      // entries sent
uint32_t g_dropped = 0;      // entries ticked but left out: a signal inactive or not in the stream
std::vector<std::string> g_names;  // the entries sent, as the page names them ("in1", "in2" ...), two per entry

yyjson_mut_val* settings() { return jget(G->store.root, "correlation_settings"); }
yyjson_mut_val* table() { return jget(G->store.root, "active_channels"); }

// The table kept on the host (framework_plan.md, Sections 185.16 and 185.17, the user's choice K3): the whole table in
// the data folder as settings/active_channels.json, written at each change and read when the gateway starts, so that
// the selection survives a restart without a page and is the same in every browser; a browser's kept table is taken
// only while the host holds none (settings.js, keepActive). Only the gateway's own program keeps it (main.cpp,
// correlation_keep_table), so that no check reads or writes the data folder's file; a check names a file of its own.
bool g_keep_table = false;
std::string g_table_file_for_check;  // empty: the data folder's

std::string table_file() {
    if (!g_table_file_for_check.empty()) return g_table_file_for_check;
    return path_join(path_join(record_folder(), "settings"), "active_channels.json");
}

// The table as it stands, written over the kept file; a failure goes to the console, the table stays in force.
void table_save() {
    if (!g_keep_table) return;
    yyjson_mut_val* t = table();
    if (t == nullptr || !yyjson_mut_is_obj(t)) return;
    size_t len = 0;
    yyjson_write_err werr;
    char* text = yyjson_mut_val_write_opts(t, YYJSON_WRITE_PRETTY_TWO_SPACES, nullptr, &len, &werr);
    if (text == nullptr) {
        gw_log("the active channels were not kept: %s", werr.msg ? werr.msg : "not written as JSON");
        return;
    }
    const std::string out = std::string(text, len) + "\n";
    std::free(text);
    const std::string file = table_file();
    std::string err;
    const std::string dir = fs_text(fs_path(file).parent_path());
    if (!make_dirs(dir, &err) || !write_text(file, out, &err))
        gw_log("the active channels were not kept in %s: %s", file.c_str(), err.c_str());
}
bool has_slot() { return G->results != nullptr && results_slot(G->results, "correlation") != nullptr; }

void say(const std::string& text, const char* level) {
    g_message = text;
    g_level = level;
}

// ---- the streams and the active channels ------------------------------------------------------------------------------

struct Streams {
    std::string in_dev, out_dev;
    uint32_t in_ch = 0, out_ch = 0;
    double in_rate = 0.0, out_rate = 0.0;
};

// A device as a preset names it (preset.cpp, sec_audio): an ASIO driver by its name, any other by the device's.
// (An ASIO device's id is "asio:" followed by the driver's name; substr(5) drops the five characters of the prefix.)
std::string device_key(const StreamStatus* s) {
    const std::string id(s->device_id, strnlen(s->device_id, sizeof(s->device_id)));
    if (id.rfind("asio:", 0) == 0) return id.substr(5);
    return std::string(s->device_name, strnlen(s->device_name, sizeof(s->device_name)));
}

Streams streams_now() {
    Streams s;
    const int i = gw_input_slot(), o = gw_output_slot();
    if (const StreamStatus* st = i >= 0 ? gw_slot(i) : nullptr) {
        s.in_dev = device_key(st);
        s.in_ch = st->channels;
        s.in_rate = st->sample_rate;
    }
    if (const StreamStatus* st = o >= 0 ? gw_slot(o) : nullptr) {
        s.out_dev = device_key(st);
        s.out_ch = st->channels;
        s.out_rate = st->sample_rate;
    }
    return s;
}

// The table's list for a device: by its name, else by a name the device matches as a preset's would (the USB instance
// number ignored; preset_match_device); null when the table names none.
yyjson_mut_val* device_list(const char* dir, const std::string& dev) {
    yyjson_mut_val* t = table();
    if (t == nullptr || !yyjson_mut_is_obj(t)) return nullptr;
    yyjson_mut_val* lists = jget(t, dir);
    if (lists == nullptr || !yyjson_mut_is_obj(lists)) return nullptr;
    if (yyjson_mut_val* l = jget(lists, dev.c_str())) return yyjson_mut_is_arr(l) ? l : nullptr;
    yyjson_mut_obj_iter it;
    yyjson_mut_obj_iter_init(lists, &it);
    while (yyjson_mut_val* k = yyjson_mut_obj_iter_next(&it)) {
        std::string how;
        std::vector<std::string> others;
        if (preset_match_device(yyjson_mut_get_str(k), {dev}, &how, &others) == 0) {
            yyjson_mut_val* l = yyjson_mut_obj_iter_get_val(k);
            return yyjson_mut_is_arr(l) ? l : nullptr;
        }
    }
    return nullptr;
}

// The active channels of a device of `channels` channels, from 1: its list, or every channel.
std::vector<int> active_of(const char* dir, const std::string& dev, uint32_t channels) {
    std::vector<int> out;
    yyjson_mut_val* l = dev.empty() ? nullptr : device_list(dir, dev);
    if (l == nullptr) {
        for (uint32_t c = 1; c <= channels; ++c) out.push_back(static_cast<int>(c));
        return out;
    }
    size_t idx, max;
    yyjson_mut_val* v;
    yyjson_mut_arr_foreach(l, idx, max, v) {
        if (!yyjson_mut_is_int(v)) continue;
        const int64_t c = yyjson_mut_get_int(v);
        if (c >= 1 && c <= static_cast<int64_t>(channels)) out.push_back(static_cast<int>(c));
    }
    std::sort(out.begin(), out.end());
    out.erase(std::unique(out.begin(), out.end()), out.end());
    return out;
}

// A list of channels from a page: whole numbers from 1 to kCorrOutput, sorted, each once; false for anything else.
bool channels_of(yyjson_val* v, std::vector<int64_t>* out) {
    if (v == nullptr || !yyjson_is_arr(v)) return false;
    size_t idx, max;
    yyjson_val* x;
    yyjson_arr_foreach(v, idx, max, x) {
        if (!yyjson_is_num(x)) return false;
        const double d = yyjson_get_num(x);
        if (!(d >= 1.0 && d <= kCorrOutput) || d != std::floor(d)) return false;
        out->push_back(static_cast<int64_t>(d));
    }
    std::sort(out->begin(), out->end());
    out->erase(std::unique(out->begin(), out->end()), out->end());
    return true;
}

yyjson_mut_val* int_list(yyjson_mut_doc* d, const std::vector<int64_t>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (int64_t x : v) yyjson_mut_arr_add_int(d, a, x);
    return a;
}

// A table from a page or a preset: {"inputs": {device: [channels]}, "outputs": {...}}, every list valid; null when not.
yyjson_mut_val* table_of(yyjson_mut_doc* d, yyjson_val* t) {
    if (t == nullptr || !yyjson_is_obj(t)) return nullptr;
    yyjson_mut_val* out = yyjson_mut_obj(d);
    for (const char* dir : {"inputs", "outputs"}) {
        yyjson_mut_val* lists = yyjson_mut_obj(d);
        yyjson_val* src = yyjson_obj_get(t, dir);
        if (src != nullptr) {
            if (!yyjson_is_obj(src)) return nullptr;
            yyjson_obj_iter it;
            yyjson_obj_iter_init(src, &it);
            while (yyjson_val* k = yyjson_obj_iter_next(&it)) {
                std::vector<int64_t> ch;
                if (!channels_of(yyjson_obj_iter_get_val(k), &ch)) return nullptr;
                jset_val(d, lists, yyjson_get_str(k), int_list(d, ch));
            }
        }
        jset_val(d, out, dir, lists);
    }
    return out;
}

// ---- the entries ------------------------------------------------------------------------------------------------------

// A signal named by a page, "in<k>" or "out<k>" (k from 1), as the engine's id (correlation.h); -1 when it is none.
// (Input k is id k - 1, 0 .. 1023; output k is id kCorrOutput + k - 1, 1024 .. 2047; ids take 11 bits in
// corr_entry_bits. k is at most kCorrOutput = 1024, so more than four digits cannot be valid, which also keeps
// std::stoll from overflowing on a long string of digits.)
int64_t signal_id(const std::string& s) {
    const bool out = s.rfind("out", 0) == 0, in = s.rfind("in", 0) == 0;
    const std::string num = out ? s.substr(3) : in ? s.substr(2) : "";
    if (num.empty() || num.size() > 4 || num.find_first_not_of("0123456789") != std::string::npos) return -1;
    const int64_t k = std::stoll(num);
    if (k < 1 || k > kCorrOutput) return -1;
    return out ? kCorrOutput + k - 1 : k - 1;
}

// The ticked entries that can run: their signals active and present in the streams, each entry once.
std::vector<CorrEntry> runnable(yyjson_mut_val* c, const Streams& st, uint32_t* dropped, std::vector<std::string>* names) {
    std::vector<CorrEntry> out;
    *dropped = 0;
    names->clear();
    yyjson_mut_val* list = c ? jget(c, "entries") : nullptr;
    if (list == nullptr || !yyjson_mut_is_arr(list)) return out;
    const std::vector<int> ain = active_of("inputs", st.in_dev, st.in_ch);
    const std::vector<int> aout = active_of("outputs", st.out_dev, st.out_ch);
    // An output signal is paired frame by frame with the input's frames (n_in = n_out + Delta), so the output must run
    // at the input's rate; rates within 0.5 Hz count as the same, a design choice.
    auto usable = [&](int64_t id) {
        if (id < 0) return false;
        if (id >= kCorrOutput)
            return std::binary_search(aout.begin(), aout.end(), static_cast<int>(id - kCorrOutput + 1)) &&
                   std::fabs(st.out_rate - st.in_rate) < 0.5;
        return std::binary_search(ain.begin(), ain.end(), static_cast<int>(id + 1));
    };
    size_t idx, max;
    yyjson_mut_val* e;
    yyjson_mut_arr_foreach(list, idx, max, e) {
        if (!yyjson_mut_is_obj(e)) continue;
        const std::string sa = jstr(e, "a", ""), sb = jstr(e, "b", "");
        const int64_t a = signal_id(sa), b = signal_id(sb);
        if (a < 0 || b < 0) continue;  // not an entry at all: not counted
        if (!usable(a) || !usable(b)) {
            ++*dropped;
            continue;
        }
        CorrEntry ce = {static_cast<uint32_t>(a), static_cast<uint32_t>(b), a != b && jbool(e, "invert", false),
                        a != b && jbool(e, "phat", false)};
        bool seen = false;
        for (const CorrEntry& o : out)
            seen = seen || (o.a == ce.a && o.b == ce.b && o.invert == ce.invert && o.phat == ce.phat);
        if (seen || out.size() >= kCorrMaxEntries) continue;
        out.push_back(ce);
        names->push_back(sa);
        names->push_back(sb);
    }
    return out;
}

// Code 23's bits (command_ring.h): the estimator, the average, the clipped records, the offset, each record's mean.
// (interfaces.md, Section 41.2: bit 0 the estimator, 0 circular and 1 linear; bits 1 and 2 the average, 0 linear,
// 1 exponential, 3 the latest record, hence a << 1; bit 3, the value 8, leave out a clipped record; bits 4 and 5 the
// offset, 0 none, 1 command 35's, 2 the FRA's delay kept, hence o << 4; bit 6, the value 64, each record's own mean
// removed.)
int64_t setting_bits(yyjson_mut_val* c) {
    const std::string avg = jstr(c, "average", "none"), off = jstr(c, "offset", "none");
    const int64_t a = avg == "linear" ? 0 : avg == "exponential" ? 1 : 3;
    const int64_t o = off == "delta" ? 1 : off == "fra" ? 2 : 0;
    return (jstr(c, "estimator", "circular") == "linear" ? 1 : 0) | a << 1 |
           (jbool(c, "reject_overload", false) ? 8 : 0) | o << 4 | (jbool(c, "remove_mean", false) ? 64 : 0);
}

// The average's count in records: none for the latest record or the linear average until stopped; a duration in
// records of the hop (as the spectrum's, main_spectrum_count).
// The count travels as code 23's args[1] and the engine holds it as a 32-bit unsigned count (CorrSettings::
// average_count), so it is capped at 4294967295 = 2^32 - 1. The fallbacks 8192 points, an overlap of 0.5, 1 s and
// 100 records are the defaults of default_settings below (Section 145.15).
int64_t setting_count(yyjson_mut_val* c, double fs) {
    const std::string avg = jstr(c, "average", "none"), by = jstr(c, "length_by", "unbounded");
    if (avg == "none") return 0;
    const int64_t nfft = jint(c, "nfft", 8192);
    if (by == "seconds")
        return std::min<int64_t>(4294967295, segments_for_seconds(jnum(c, "seconds", 1.0), fs, nfft,
                                                                   hop_from_overlap(nfft, jnum(c, "overlap", 0.5))));
    if (by == "unbounded" && avg == "linear") return 0;
    return std::min<int64_t>(4294967295, std::max<int64_t>(1, jint(c, "count", 100)));
}

std::string streams_text(const Streams& s) {
    return s.in_dev + "|" + std::to_string(s.in_ch) + "|" + std::to_string(s.in_rate) + "|" + s.out_dev + "|" +
           std::to_string(s.out_ch) + "|" + std::to_string(s.out_rate);
}

// The entries that can run, to the engine, unless they are what it runs already.
void apply(bool force = false) {
    G->state_dirty = true;
    const Streams st = streams_now();
    g_streams = streams_text(st);
    yyjson_mut_val* c = settings();
    const bool have = c != nullptr && yyjson_mut_is_obj(c);
    std::vector<std::string> names;
    const std::vector<CorrEntry> e = have ? runnable(c, st, &g_dropped, &names) : std::vector<CorrEntry>{};
    if (!have) g_dropped = 0;
    if (e.empty()) {
        if (g_on && G->engine != nullptr) gw_cmd(CMD_CORR_OFF, 0);
        g_on = false;
        g_sent.clear();
        g_running = 0;
        g_names.clear();
        say(have && g_dropped > 0 ? "no entry ticked has its channels active" : "", "ok");
        return;
    }
    // The input's rate, or 48 kHz while none is known (a design choice, used only to turn a duration into records;
    // the entries are sent again when the streams change).
    const double fs = st.in_rate > 0.0 ? st.in_rate : 48000.0;
    const int64_t nfft = jint(c, "nfft", 8192), bits = setting_bits(c), count = setting_count(c, fs);
    const double overlap = jnum(c, "overlap", 0.5);
    std::string key = std::to_string(nfft) + "|" + std::to_string(bits) + "|" + std::to_string(count) + "|" +
                      std::to_string(overlap) + "|" + g_streams;
    for (const CorrEntry& x : e) key += "|" + std::to_string(corr_entry_bits(x));
    if (!force && g_on && key == g_sent) return;
    if (G->engine == nullptr || !has_slot()) {
        g_on = false;
        g_sent.clear();
        say("the correlation needs the engine; it starts when the engine is found", "ok");
        return;
    }
    ++g_load;
    // Code 24 stages up to eight entries a command, one per double of the command record's args[8]
    // (command_ring.h; interfaces.md, Section 41.2), under a new load number; the 2 s wait for each reply is a design
    // choice.
    for (size_t i = 0; i < e.size(); i += 8) {
        std::vector<double> args;
        for (size_t k = i; k < e.size() && k < i + 8; ++k) args.push_back(static_cast<double>(corr_entry_bits(e[k])));
        CmdResult r = gw_cmd_v(CMD_CORR_ENTRIES, 0, args,
                               {static_cast<int64_t>(i), g_load, static_cast<int64_t>(args.size())}, "", 2.0);
        if (!cmd_ok(&r)) {
            g_on = false;
            g_sent.clear();
            say(gw_said(r), "error");
            return;
        }
    }
    g_tag += 1.0;
    CmdResult r = gw_cmd(CMD_CORR_SET, 0, {overlap, static_cast<double>(count), g_tag, kCorrPublishS},
                         {nfft, static_cast<int64_t>(e.size()), g_load, bits});
    if (!cmd_ok(&r)) {
        g_on = false;
        g_sent.clear();
        say(gw_said(r), "error");
        return;
    }
    g_on = true;
    g_sent = key;
    g_running = static_cast<uint32_t>(e.size());
    g_names = names;
    say(g_dropped > 0 ? std::string(r.reply) + "; " + std::to_string(g_dropped) +
                            (g_dropped == 1 ? " entry waits for its channels" : " entries wait for their channels")
                      : std::string(r.reply),
        "ok");
}

// The settings a page may send, and their defaults (Section 145.15): the main page's, nothing ticked.
// (Section 145.15, the user's choice: "the main page's defaults with nothing ticked", 8192 points, the circular
// estimator, 50 % overlap and the latest record only, no offset. The count of 100 records and the 1 s used when a
// length is asked for are design choices.)
yyjson_mut_val* default_settings(yyjson_mut_doc* d) {
    yyjson_mut_val* c = yyjson_mut_obj(d);
    jset_int(d, c, "nfft", 8192);
    jset_str(d, c, "estimator", "circular");
    jset_num(d, c, "overlap", 0.5);
    jset_str(d, c, "average", "none");
    jset_str(d, c, "length_by", "unbounded");
    jset_int(d, c, "count", 100);
    jset_num(d, c, "seconds", 1.0);
    jset_bool(d, c, "reject_overload", false);
    jset_bool(d, c, "remove_mean", false);  // Section 149.6: the records as they are
    jset_str(d, c, "offset", "none");
    jset_val(d, c, "entries", yyjson_mut_arr(d));
    return c;
}

// The fields of a settings object checked and merged into the store's (made from the defaults when it holds none);
// the fields refused are named in *refused.
void merge_settings(yyjson_val* src, std::vector<std::string>* refused) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = settings();
    if (c == nullptr || !yyjson_mut_is_obj(c)) {
        c = default_settings(d);
        yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "correlation_settings"), c);
    }
    yyjson_mut_val* next = jcopy(d, c);
    jmerge_typed(d, next, src, refused);
    // the values each field takes (Sections 145.14 to 145.17)
    // (The record length a power of two from kCorrMinPoints = 1024 to kCorrMaxPoints = 524 288, the spectrum's
    // lengths, engine/src/correlation.h; n & (n - 1) is 0 exactly for a power of two. The overlap from 0 to
    // kWelchMaxOverlap = 0.96875 = 31/32, the spectrum's limit, engine/src/spectrum.h.)
    const int64_t nfft = jint(next, "nfft", 8192);
    if (nfft < kCorrMinPoints || nfft > kCorrMaxPoints || (nfft & (nfft - 1)) != 0) {
        refused->push_back("nfft");
        jset_int(d, next, "nfft", jint(c, "nfft", 8192));
    }
    const double ov = jnum(next, "overlap", 0.5);
    if (!(ov >= 0.0 && ov <= kWelchMaxOverlap)) {
        refused->push_back("overlap");
        jset_num(d, next, "overlap", jnum(c, "overlap", 0.5));
    }
    auto one_of = [&](const char* k, std::initializer_list<const char*> allowed) {
        const std::string v = jstr(next, k, "");
        for (const char* a : allowed)
            if (v == a) return;
        refused->push_back(k);
        jset_str(d, next, k, jstr(c, k, *allowed.begin()));
    };
    one_of("estimator", {"circular", "linear"});
    one_of("average", {"none", "linear", "exponential"});
    one_of("length_by", {"unbounded", "count", "seconds"});
    one_of("offset", {"none", "delta", "fra"});
    if (jint(next, "count", 100) < 1) {
        refused->push_back("count");
        jset_int(d, next, "count", jint(c, "count", 100));
    }
    if (!(jnum(next, "seconds", 1.0) > 0.0)) {
        refused->push_back("seconds");
        jset_num(d, next, "seconds", jnum(c, "seconds", 1.0));
    }
    // the entries: objects {a, b, invert, phat} with a and b signals, kept as given (the ticks stay while their
    // channels are inactive)
    yyjson_mut_val* list = jget(next, "entries");
    yyjson_mut_val* clean = yyjson_mut_arr(d);
    size_t idx, max;
    yyjson_mut_val* e;
    bool bad = false;
    if (list != nullptr && yyjson_mut_is_arr(list)) {
        yyjson_mut_arr_foreach(list, idx, max, e) {
            if (!yyjson_mut_is_obj(e) || signal_id(jstr(e, "a", "")) < 0 || signal_id(jstr(e, "b", "")) < 0 ||
                yyjson_mut_arr_size(clean) >= kCorrMaxEntries) {
                bad = true;
                continue;
            }
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "a", jstr(e, "a", ""));
            jset_str(d, o, "b", jstr(e, "b", ""));
            const bool pair = jstr(e, "a", "") != jstr(e, "b", "");
            jset_bool(d, o, "invert", pair && jbool(e, "invert", false));
            jset_bool(d, o, "phat", pair && jbool(e, "phat", false));
            yyjson_mut_arr_append(clean, o);
        }
    }
    if (bad) refused->push_back("entries");
    jset_val(d, next, "entries", clean);
    yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "correlation_settings"), next);
}

// ---- the result to the pages -------------------------------------------------------------------------------------------

// CorrResultInfo lies at byte 152 of the result's 256-byte buffer header (engine/src/results_layout.h, the comment on
// the correlation slot and the static_assert after CorrResultInfo; interfaces.md, Section 41.5); copied out rather
// than cast, so that its alignment does not matter.
CorrResultInfo info_of(const Result& r) {
    CorrResultInfo info;
    std::memcpy(&info, reinterpret_cast<const unsigned char*>(&r.h) + 152, sizeof(info));
    return info;
}

// Kind 12: the rows with their entries and automatic peaks (interfaces.md, Section 41.4).
std::string rows_frame(const Result& r, const CorrResultInfo& info) {
    const uint32_t rows = info.rows, lags = info.lags;
    std::string s;
    bin_append_u32(&s, KIND_CORRELATION);
    bin_append_u32(&s, rows);
    bin_append_u32(&s, lags);
    bin_append_u32(&s, r.h.flags & (RESF_COMPLETE | RESF_HELD | RESF_FILTERED));
    bin_append_f64(&s, r.h.x0);
    bin_append_f64(&s, r.h.dx);
    bin_append_f64(&s, r.h.sample_rate);
    bin_append_f64(&s, r.h.equivalent_segments);
    bin_append_f64(&s, info.offset_frames);
    bin_append_f64(&s, info.tag);
    bin_append_f64(&s, static_cast<double>(r.h.first_index));
    bin_append_f64(&s, static_cast<double>(r.h.end_index));
    bin_append_u32(&s, info.center);
    bin_append_u32(&s, r.h.nfft);
    bin_append_u32(&s, r.h.hop);
    bin_append_u32(&s, info.estimator);
    bin_append_u32(&s, static_cast<uint32_t>(std::min<uint64_t>(r.h.segments, UINT32_MAX)));
    bin_append_u32(&s, r.h.average);
    bin_append_u32(&s, r.h.average_count);
    bin_append_u32(&s, info.state);
    bin_append_u32(&s, info.offset_source);
    bin_append_u32(&s, static_cast<uint32_t>(info.generation));
    bin_append_u32(&s, static_cast<uint32_t>(std::min<uint64_t>(info.rejected, UINT32_MAX)));
    bin_append_u32(&s, info.max_entries);
    // The fields above fill bytes 0 to 127 in the order of interfaces.md, Section 41.4. The slot's values are the rows
    // (rows x lags float32) and then one uint32 descriptor per row, 4 bytes each.
    const size_t need = (static_cast<size_t>(rows) * lags + rows) * 4;
    if (rows == 0 || r.values.size() < need) return s;
    const float* v = r.f32();
    const uint32_t* desc = reinterpret_cast<const uint32_t*>(v + static_cast<size_t>(rows) * lags);
    for (uint32_t i = 0; i < rows; ++i) {
        const CorrEntry e = corr_entry_of(desc[i]);
        const MeasCorrelation p = correlation_row_peak(v + static_cast<size_t>(i) * lags, lags, info.center,
                                                       r.h.sample_rate, r.h.nfft, info.estimator, e.a == e.b);
        bin_append_u32(&s, desc[i]);
        bin_append_u32(&s, p.valid ? 1u : 0u);
        bin_append_f64(&s, p.lag_frames);
        bin_append_f64(&s, p.peak);
    }
    s.append(reinterpret_cast<const char*>(v), static_cast<size_t>(rows) * lags * 4);
    return s;
}

const char* state_name(uint32_t st) {
    switch (st) {
    case CORR_RUNNING: return "running";
    case CORR_NO_OFFSET: return "no_offset";
    case CORR_NO_OUTPUT: return "no_output";
    case CORR_OUTPUT_BEHIND: return "output_behind";
    default: return "off";
    }
}

}  // namespace

// A row's automatic peak (Section 145.8): a pair's of largest magnitude within the search limit; an autocorrelation's
// largest value past its first zero crossing after lag 0, none when it does not cross zero within the limit.
MeasCorrelation correlation_row_peak(const float* r, uint32_t lags, uint32_t center, double fs, uint32_t nfft,
                                     uint32_t estimator, bool autoc) {
    // The limit: kCorrSearchFraction (0.7) of the lags the row reaches, 0.7 nfft/4 circular or 0.7 (nfft - 1) linear.
    const double lim = corr_search_lag(nfft, static_cast<CorrEstimator>(estimator));
    if (r == nullptr || center >= lags) return MeasCorrelation{false, std::nan(""), std::nan(""), std::nan("")};
    if (!autoc) return meas_correlation_peak_range(r, lags, center, fs, -lim, lim, false);
    // An autocorrelation is largest at lag 0, where it reads 1, so its peak is sought past its lag-0 lobe: from the
    // first lag where it is no longer positive (Section 145.8, "The autocorrelation's automatic peak lies past its
    // lag-0 lobe"), the strongest echo or period after it.
    uint32_t i = center;
    while (i + 1 < lags && r[i] > 0.0f && static_cast<double>(i - center) < lim) ++i;
    if (!(r[i] <= 0.0f)) return MeasCorrelation{false, std::nan(""), std::nan(""), std::nan("")};
    return meas_correlation_peak_range(r, lags, center, fs, static_cast<double>(i - center), lim, true);
}

void correlation_init() {
    store_default("active_channels", "active_channels");          // null until a page sends its table
    store_default("correlation_settings", "correlation_settings");  // null until a page sends its settings
}

// {"type": "active_channels", "table": {...}} or {"type": "active_channels", "direction": "input" | "output",
// "device": name, "channels": [...]}; {"type": "correlation", "action": "settings" | "clear" | "stop" | "continue",
// "settings": {...}} (interfaces.md, Section 41.3).
bool correlation_handle(const char* kind, const Msg* m) {
    yyjson_mut_doc* d = G->store.doc;
    if (std::strcmp(kind, "active_channels") == 0) {
        if (yyjson_val* t = mget(m, "table")) {
            yyjson_mut_val* next = table_of(d, t);
            if (next == nullptr) {
                say("active channels: a table of lists of channels from 1 for each device", "error");
                return true;
            }
            yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "active_channels"), next);
            table_save();
        } else {
            const std::string dir = mstr(m, "direction", ""), dev = mstr(m, "device", "");
            std::vector<int64_t> ch;
            if ((dir != "input" && dir != "output") || dev.empty() || !channels_of(mget(m, "channels"), &ch)) {
                say("active channels: direction input or output, a device and its channels from 1", "error");
                return true;
            }
            yyjson_mut_val* tb = table();
            if (tb == nullptr || !yyjson_mut_is_obj(tb)) {
                tb = yyjson_mut_obj(d);
                jset_val(d, tb, "inputs", yyjson_mut_obj(d));
                jset_val(d, tb, "outputs", yyjson_mut_obj(d));
                yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "active_channels"), tb);
            }
            const char* key = dir == "input" ? "inputs" : "outputs";
            yyjson_mut_val* lists = jget(tb, key);
            if (lists == nullptr || !yyjson_mut_is_obj(lists)) {
                lists = yyjson_mut_obj(d);
                jset_val(d, tb, key, lists);
            }
            jset_val(d, lists, dev.c_str(), int_list(d, ch));
            table_save();
        }
        apply();
        return true;
    }
    if (std::strcmp(kind, "correlation") != 0) return false;
    const std::string action = mstr(m, "action", "");
    if (action == "settings") {
        yyjson_val* st = mget(m, "settings");
        if (st == nullptr || !yyjson_is_obj(st)) {
            say("correlation: settings must be an object", "error");
            return true;
        }
        std::vector<std::string> refused;
        merge_settings(st, &refused);
        apply();
        if (!refused.empty()) {
            std::string t = "correlation: refused ";
            for (size_t i = 0; i < refused.size(); ++i) t += (i ? ", " : "") + refused[i];
            say(t, "error");
        }
        return true;
    }
    if (action == "clear" || action == "stop" || action == "continue") {
        if (!g_on || G->engine == nullptr) {
            say("the correlation is off: no entry runs", "error");
            return true;
        }
        const int64_t a = action == "clear" ? 0 : action == "stop" ? 1 : 2;
        CmdResult r = gw_cmd(CMD_CORR_AVERAGE, 0, {}, {a});
        say(cmd_ok(&r) ? std::string(r.reply) : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        return true;
    }
    say("correlation: action must be settings, clear, stop or continue", "error");
    return true;
}

// A results mapping just found (an engine found, or the input reopened): the entries as set, again.
void correlation_engine_setup() {
    g_n = 0;
    g_on = false;
    g_sent.clear();
    apply(true);
}

void correlation_results_closed() {
    g_n = 0;
    g_on = false;
    g_sent.clear();
}

// Each pass: the entries again when the streams changed, and the engine's newest result to the pages.
void correlation_tick() {
    if (streams_text(streams_now()) != g_streams) apply();
    if (!has_slot()) return;
    if (!results_read_slot(G->results, "correlation", g_n, &g_res)) return;
    g_n = g_res.number;
    if (g_res.h.kind != RES_CORRELATION) return;
    const CorrResultInfo info = info_of(g_res);
    const uint32_t flags = g_res.h.flags & (RESF_COMPLETE | RESF_HELD);
    if (!g_have_info || info.state != g_info.state || info.generation != g_info.generation || flags != g_flags ||
        info.rows != g_info.rows)
        G->state_dirty = true;
    g_info = info;
    g_flags = flags;
    g_have_info = true;
    gw_send_frame(V_CORRELATION, rows_frame(g_res, info), static_cast<int64_t>(g_res.h.first_index),
                  static_cast<int64_t>(g_res.h.end_index));
}

void correlation_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "correlation_settings", jcopy(d, settings()));
    jset_val(d, m, "active_channels", jcopy(d, table()));
    const Streams st = streams_now();
    yyjson_mut_val* a = yyjson_mut_obj(d);
    std::vector<int64_t> ain, aout;
    for (int c : active_of("inputs", st.in_dev, st.in_ch)) ain.push_back(c);
    for (int c : active_of("outputs", st.out_dev, st.out_ch)) aout.push_back(c);
    jset_str(d, a, "input_device", st.in_dev);
    jset_val(d, a, "inputs", int_list(d, ain));
    jset_str(d, a, "output_device", st.out_dev);
    jset_val(d, a, "outputs", int_list(d, aout));
    jset_val(d, m, "active", a);
    yyjson_mut_val* s = yyjson_mut_obj(d);
    jset_str(d, s, "state", g_on && g_have_info ? state_name(g_info.state) : "off");
    jset_reply(d, s, "message", g_message, "correlation.message");
    jset_str(d, s, "level", g_level);
    jset_int(d, s, "entries_running", g_running);
    jset_int(d, s, "entries_dropped", g_dropped);
    jset_int(d, s, "generation", g_have_info ? static_cast<int64_t>(g_info.generation) : 0);
    jset_bool(d, s, "held", g_on && (g_flags & RESF_HELD) != 0);
    jset_bool(d, s, "complete", g_on && (g_flags & RESF_COMPLETE) != 0);
    jset_int(d, s, "max_entries", g_have_info ? g_info.max_entries : 0);
    jset_val(d, m, "correlation", s);
}

// The newest result, for the Files page's and the REST front end's trace (files.cpp): false when none is running.
bool correlation_latest(const Result** r) {
    if (!g_on || !g_have_info || g_info.rows == 0 || g_res.h.kind != RES_CORRELATION) return false;
    *r = &g_res;
    return true;
}

// For a preset (preset.cpp): the settings object as stored (null when none), and the active list of an open device.
yyjson_mut_val* correlation_settings_value() { return settings(); }
std::vector<int64_t> correlation_active(bool input) {
    const Streams st = streams_now();
    std::vector<int64_t> out;
    for (int c : input ? active_of("inputs", st.in_dev, st.in_ch) : active_of("outputs", st.out_dev, st.out_ch))
        out.push_back(c);
    return out;
}
// A preset's settings, merged as a page's (fields refused named in *refused).
void correlation_load_settings(yyjson_val* src, std::vector<std::string>* refused) {
    merge_settings(src, refused);
    apply();
}
// A preset's active list for the device open in a direction: set as a page's (false for a list not valid).
bool correlation_load_active(bool input, yyjson_val* channels) {
    std::vector<int64_t> ch;
    if (!channels_of(channels, &ch)) return false;
    const Streams st = streams_now();
    const std::string dev = input ? st.in_dev : st.out_dev;
    if (dev.empty()) return false;
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* t = table();
    if (t == nullptr || !yyjson_mut_is_obj(t)) {
        t = yyjson_mut_obj(d);
        jset_val(d, t, "inputs", yyjson_mut_obj(d));
        jset_val(d, t, "outputs", yyjson_mut_obj(d));
        yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "active_channels"), t);
    }
    yyjson_mut_val* lists = jget(t, input ? "inputs" : "outputs");
    if (lists == nullptr || !yyjson_mut_is_obj(lists)) {
        lists = yyjson_mut_obj(d);
        jset_val(d, t, input ? "inputs" : "outputs", lists);
    }
    jset_val(d, lists, dev.c_str(), int_list(d, ch));
    table_save();
    apply();
    return true;
}

void correlation_keep_table(bool on) {
    g_keep_table = on;
    if (!on) return;
    const std::string file = table_file();
    std::string text;
    if (!read_whole_file(fs_path(file), &text)) return;  // none kept yet: a page's browser gives its table once
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM);
    yyjson_mut_val* next = doc != nullptr ? table_of(G->store.doc, yyjson_doc_get_root(doc)) : nullptr;
    if (doc != nullptr) yyjson_doc_free(doc);
    if (next == nullptr) {
        gw_log("%s is not a table of active channels; none taken, and the next change replaces it", file.c_str());
        return;
    }
    yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(G->store.doc, "active_channels"), next);
    gw_log("the active channels kept in %s taken", file.c_str());
}

void correlation_set_table_file_for_check(const std::string& file) { g_table_file_for_check = file; }
// The names the page gives the entries running (two per entry, "in1", "out2" ...), for the trace's columns.
const std::vector<std::string>& correlation_entry_names() { return g_names; }
