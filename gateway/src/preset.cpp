// Presets (preset.h; framework_plan.md, Sections 86.8 to 86.16; interfaces.md, Section 36).
#include "preset.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

#include "civetweb.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "lockin.h"  // kLockinDemods, kLockinPlls, kLockinFast
#include "modules.h"
#include "record_files.h"
#include "reply.h"
#include "server.h"
#include "spectrum.h"  // the engine's rule for the spectrum's highest overlap (welch_overlap_ok)
#include "sti_levels.h"

namespace fs = std::filesystem;

namespace {

constexpr const char* kFormat = "soundcard-preset";
constexpr int kVersion = 1;

// ---- reading JSON values -------------------------------------------------------------------------------------------------

yyjson_val* at(yyjson_val* v, const char* ptr) { return v ? yyjson_ptr_get(v, ptr) : nullptr; }
yyjson_val* get(yyjson_val* v, const char* key) { return v && yyjson_is_obj(v) ? yyjson_obj_get(v, key) : nullptr; }
bool is_num(yyjson_val* v) { return v && yyjson_is_num(v) && std::isfinite(yyjson_get_num(v)); }
double num(yyjson_val* v, double def) { return is_num(v) ? yyjson_get_num(v) : def; }
int64_t inum(yyjson_val* v, int64_t def) { return is_num(v) ? static_cast<int64_t>(std::llround(yyjson_get_num(v))) : def; }
bool whole(yyjson_val* v) { return is_num(v) && yyjson_get_num(v) == std::floor(yyjson_get_num(v)); }
std::string str(yyjson_val* v, const char* def = "") {
    return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v), yyjson_get_len(v)) : std::string(def);
}
bool flag(yyjson_val* v, bool def) { return v && yyjson_is_bool(v) ? yyjson_get_bool(v) : def; }
std::string fmt(const char* f, double v) {
    char b[64];
    std::snprintf(b, sizeof(b), f, v);
    return b;
}
std::string hz(double v) { return v >= 1000.0 ? fmt("%.6g", v / 1000.0) + " kHz" : fmt("%.6g", v) + " Hz"; }

// The gateway's state, read as the pages read it.
struct State {
    yyjson_doc* doc = nullptr;
    yyjson_val* root = nullptr;
    State() {
        const std::string t = gw_state_message();
        doc = yyjson_read(t.data(), t.size(), 0);
        root = doc ? yyjson_doc_get_root(doc) : nullptr;
    }
    ~State() {
        if (doc) yyjson_doc_free(doc);
    }
    State(const State&) = delete;
    State& operator=(const State&) = delete;
    yyjson_val* operator()(const char* ptr) const { return at(root, ptr); }
};

// ---- the names the file uses ---------------------------------------------------------------------------------------------

struct Row {
    const char* slot;
    const char* name;
};
const Row kRows[] = {{"tone0", "Tone 1"},     {"tone1", "Tone 2"},     {"tone2", "Tone 3"},     {"tone3", "Tone 4"},
                     {"source0", "Source 1"}, {"source1", "Source 2"}, {"source2", "Source 3"}, {"source3", "Source 4"},
                     {"source4", "Source 5"}, {"source5", "Source 6"}, {"source6", "Input 1"},  {"source7", "Input 2"},
                     {"fra", "FRA stimulus"}};

std::string lower(std::string s) {
    for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return s;
}
std::string row_name(const std::string& slot) {
    for (const Row& r : kRows)
        if (slot == r.slot) return r.name;
    return "";
}
std::string row_slot(const std::string& name) {
    for (const Row& r : kRows)
        if (lower(name) == lower(r.name)) return r.slot;
    return "";
}

// A source's variant (the message's sub) by the name its kind gives it, as the Generator page's dialog names it.
struct Variant {
    const char* kind;
    const char* key;
    std::vector<const char*> names;
};
const Variant kVariants[] = {{"wave", "shape", {"square", "triangle", "sawtooth"}},
                             {"sweep", "sweep", {"exponential", "synchronized", "linear"}},
                             {"white", "distribution", {"uniform", "gaussian"}},
                             {"periodic", "colour", {"white", "pink", "speech"}},
                             {"multitone", "phases", {"schroeder", "random", "zero"}},
                             {"pass", "ring", {"filtered", "raw"}},
                             {"control", "quantity", {"x", "y", "r", "phase", "controller"}},
                             {"table", "play", {"cycle", "loop", "once"}}};
const Variant* variant_of(const std::string& kind) {
    for (const Variant& v : kVariants)
        if (kind == v.kind) return &v;
    return nullptr;
}

// The fields each kind of source uses besides those every source has (Table 200; interfaces.md, Section 12).
const std::map<std::string, std::vector<const char*>> kKindFields = {
    {"wave", {"freq", "duty", "pulse_width", "pulse_unit"}},  // a pulse by its width: Section 126.7
    {"dc", {"value"}},
    {"white", {"seed"}},
    {"pink", {"seed"}},
    {"periodic", {"period", "seed", "freq", "freq2"}},
    {"multitone", {"tones", "period", "signal"}},  // signal: the standard signal, framework_plan.md, Section 123
    {"mls", {"order"}},
    {"sweep", {"freq", "freq2", "length", "fade_ms", "repeat"}},
    {"pass", {"gain_db"}},
    {"control", {"scale", "offset"}},
    {"table", {"freq"}},
    {"stream", {"stream_channel", "stream_rate_mode", "stream_loop", "gain_db"}},
};
const char* const kCommonSourceFields[] = {"level_db", "ramp_ms", "phase_deg", "burst_period", "burst_on"};

const char* const kExcitations[] = {"log sweep",       "linear sweep", "periodic white", "periodic pink",
                                    "mls",             "periodic speech", "external"};  // codes 0 to 6

struct SectionInfo {
    const char* key;
    const char* label;
};
const SectionInfo kSections[] = {{"paths", "Paths"},
                                 {"audio_interface", "Audio interface"},
                                 {"input_controls", "Input controls"},
                                 {"input_filter", "Input filter"},
                                 {"generator", "Generator"},
                                 {"scope", "Scope"},
                                 {"spectrum", "Spectrum"},
                                 {"spectrogram", "Spectrogram"},
                                 {"measurements", "Measurements"},
                                 {"lockin", "Lock-in"},
                                 {"meters", "Meters"},
                                 {"fra", "FRA"},
                                 {"sweeps", "Sweeps"},
                                 {"impedance", "Impedance"},
                                 {"correlation", "Correlation"}};
std::string label_of(const std::string& key) {
    for (const SectionInfo& s : kSections)
        if (key == s.key) return s.label;
    return key;
}

// ---- building the file from the state --------------------------------------------------------------------------------

using D = yyjson_mut_doc*;
using V = yyjson_mut_val*;

V from1(D d, yyjson_val* v) { return is_num(v) ? yyjson_mut_sint(d, inum(v, 0) + 1) : yyjson_mut_null(d); }
V from1_or_null(D d, yyjson_val* v) {
    return is_num(v) && inum(v, -1) >= 0 ? yyjson_mut_sint(d, inum(v, 0) + 1) : yyjson_mut_null(d);
}
// A generator row's outputs (framework_plan.md, Section 119): an empty list for a row on no output (mask 0), "all"
// for the full mask, which is every output of any device; otherwise the list.
V row_outputs_list(D d, int64_t mask) {
    if ((mask & 0xFFFFFFFFll) == 0xFFFFFFFFll) return yyjson_mut_strcpy(d, "all");
    V a = yyjson_mut_arr(d);
    for (int b = 0; b < 63; ++b)
        if ((mask >> b) & 1) yyjson_mut_arr_append(a, yyjson_mut_sint(d, b + 1));
    return a;
}
V outputs_list(D d, int64_t mask) {
    if (mask == 0) return yyjson_mut_strcpy(d, "all");
    V a = yyjson_mut_arr(d);
    for (int b = 0; b < 63; ++b)
        if ((mask >> b) & 1) yyjson_mut_arr_append(a, yyjson_mut_sint(d, b + 1));
    return a;
}
void keys(D d, V out, yyjson_val* src, std::initializer_list<const char*> ks) {
    for (const char* k : ks) {
        yyjson_val* v = get(src, k);
        if (v != nullptr) jset_val(d, out, k, jcopy_imm(d, v));
    }
}
bool has_fields(V o) { return o != nullptr && yyjson_mut_obj_size(o) > 0; }

// A stream on an ASIO driver (framework_plan.md, Section 110.19): its identifier is "asio:" and the driver's name.
bool on_asio(yyjson_val* stream) { return str(get(stream, "device_id")).rfind("asio:", 0) == 0; }

// Each direction by its device's name, its mode and rate, and its buffer (Section 110.19): on an ASIO driver the
// driver's name, the mode "asio" and the buffer's size in frames; otherwise the buffer asked, in ms (0: the mode's
// default).
V sec_audio(D d, const State& st) {
    V s = yyjson_mut_obj(d);
    yyjson_val* in = st("/input");
    if (in && yyjson_is_obj(in)) {
        V o = yyjson_mut_obj(d);
        const bool asio = on_asio(in);
        jset_str(d, o, "name", asio ? str(get(in, "device_id")).substr(5) : str(get(in, "device")));
        jset_str(d, o, "mode", asio ? "asio" : str(at(in, "/processing/mode"), "default"));
        jset_int(d, o, "rate", inum(get(in, "rate"), 0));
        if (asio) jset_int(d, o, "buffer", inum(get(in, "buffer_frames"), 0));
        else jset_num(d, o, "buffer", num(get(in, "buffer_asked_ms"), 0.0));
        // the device's active channels as the gateway holds them (framework_plan.md, Section 145.13)
        if (yyjson_val* l = st("/active/inputs"); l && yyjson_is_arr(l)) jset_val(d, o, "active", jcopy_imm(d, l));
        jset_val(d, s, "input", o);
    }
    yyjson_val* out = st("/output");
    if (out && yyjson_is_obj(out)) {
        V o = yyjson_mut_obj(d);
        const bool asio = on_asio(out);
        jset_str(d, o, "name", asio ? str(get(out, "device_id")).substr(5) : str(get(out, "device")));
        jset_str(d, o, "mode", asio ? "asio" : str(get(out, "share_mode"), "shared"));
        jset_int(d, o, "rate", inum(get(out, "rate"), 0));
        if (asio) jset_int(d, o, "buffer", inum(get(out, "buffer_frames"), 0));
        else jset_num(d, o, "buffer", num(get(out, "buffer_asked_ms"), 0.0));
        if (yyjson_val* l = st("/active/outputs"); l && yyjson_is_arr(l)) jset_val(d, o, "active", jcopy_imm(d, l));
        jset_val(d, s, "output", o);
    }
    return has_fields(s) ? s : nullptr;
}

V sec_input_controls(D d, const State& st) {
    yyjson_val* ic = st("/input_controls");
    if (!ic || !yyjson_is_obj(ic)) return nullptr;
    V s = yyjson_mut_obj(d);
    V list = yyjson_mut_arr(d);
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(get(ic, "controls"), i, n, c) {
        if (!flag(get(c, "writable"), false) || flag(get(c, "set_by_engine"), false) || str(get(c, "kind")) == "digital" ||
            !is_num(get(c, "value_db")))
            continue;
        V o = yyjson_mut_obj(d);
        keys(d, o, c, {"name", "place"});
        jset_num(d, o, "db", num(get(c, "value_db"), 0));
        yyjson_mut_arr_append(list, o);
    }
    jset_val(d, s, "controls", list);
    yyjson_val* r;
    yyjson_arr_foreach(get(ic, "routes"), i, n, r) {
        if (flag(get(r, "active"), false)) jset_str(d, s, "route", str(get(r, "name")));
    }
    keys(d, s, ic, {"channel_map"});
    return s;
}

V sec_input_filter(D d, const State& st) {
    const int64_t nin = inum(st("/input/channels"), 0);
    yyjson_val* chans = st("/filter/channels");
    if (nin <= 0 || !chans) return nullptr;
    V s = yyjson_mut_obj(d);
    V cs = yyjson_mut_obj(d);
    for (int64_t c = 0; c < nin; ++c) {
        yyjson_val* cfg = at(get(chans, std::to_string(c).c_str()), "/cfg");
        V o = yyjson_mut_null(d);
        if (cfg && yyjson_is_obj(cfg)) {
            o = yyjson_mut_obj(d);
            keys(d, o, cfg, {"highpass", "lowpass", "imported"});
        }
        jset_val(d, cs, std::to_string(c + 1).c_str(), o);
    }
    jset_val(d, s, "channels", cs);
    return s;
}

V tone_record(D d, yyjson_val* t, bool first) {
    V o = yyjson_mut_obj(d);
    jset_val(d, o, "freq_hz", jcopy_imm(d, get(t, first ? "requested_freq_hz" : "freq_hz")));
    if (first) keys(d, o, t, {"lock_fft_bin"});
    keys(d, o, t, {"dbfs"});
    jset_val(d, o, "outputs", row_outputs_list(d, inum(get(t, "channels"), 3)));
    keys(d, o, t, {"phase_deg", "on"});
    return o;
}

V source_record(D d, yyjson_val* s, int slot) {
    V o = yyjson_mut_obj(d);
    const std::string kind = str(get(s, "kind"), "wave");
    jset_str(d, o, "kind", kind);
    if (const Variant* var = variant_of(kind)) {
        const int64_t sub = inum(get(s, "sub"), 0);
        if (sub >= 0 && static_cast<size_t>(sub) < var->names.size()) jset_str(d, o, var->key, var->names[sub]);
    }
    auto it = kKindFields.find(kind);
    if (it != kKindFields.end())
        for (const char* k : it->second)
            if (yyjson_val* v = get(s, k)) jset_val(d, o, k, jcopy_imm(d, v));
    if (kind == "pass") jset_val(d, o, "input", from1(d, get(s, "input")));
    if (kind == "control") jset_val(d, o, "demod", from1(d, get(s, "demod")));
    for (const char* k : kCommonSourceFields)
        if (yyjson_val* v = get(s, k)) jset_val(d, o, k, jcopy_imm(d, v));
    if (kind == "table") {
        V tb = yyjson_mut_obj(d);
        const std::string source = str(get(s, "table_source"));
        if (source == "preset") {
            jset_str(d, tb, "preset", str(get(s, "table_name")));
            jset_bool(d, tb, "normalize", flag(get(s, "table_normalize"), true));
            jset_str(d, tb, "rate_mode", str(get(s, "table_rate_mode"), "resample"));
        } else {
            // pasted, uploaded or read from the data folder: no samples and no path in a saved preset (Table 201)
            jset_str(d, tb, "left_out", source.empty() ? "no table" : source + ": " + str(get(s, "table_name")));
        }
        jset_val(d, o, "table", tb);
    }
    if (kind == "stream") jset_str(d, o, "file_left_out", str(get(s, "stream_label"), str(get(s, "stream_file")).c_str()));
    jset_val(d, o, "outputs", row_outputs_list(d, inum(get(s, "channels"), 3)));
    keys(d, o, s, {"on"});
    (void)slot;
    return o;
}

V sec_generator(D d, const State& st) {
    V s = yyjson_mut_obj(d);
    V rows = yyjson_mut_arr(d);
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(st("/generator/added"), i, n, v) {
        const std::string nm = row_name(str(v));
        if (!nm.empty()) yyjson_mut_arr_append(rows, yyjson_mut_strncpy(d, nm.data(), nm.size()));
    }
    jset_val(d, s, "rows", rows);
    V sig = yyjson_mut_obj(d);
    if (yyjson_val* t = st("/tone")) jset_val(d, sig, "Tone 1", tone_record(d, t, true));
    yyjson_arr_foreach(st("/tones"), i, n, v) {
        jset_val(d, sig, ("Tone " + std::to_string(i + 2)).c_str(), tone_record(d, v, false));
    }
    yyjson_arr_foreach(st("/sources"), i, n, v) {
        const std::string nm = row_name("source" + std::to_string(i));
        if (!nm.empty()) jset_val(d, sig, nm.c_str(), source_record(d, v, static_cast<int>(i)));
    }
    jset_val(d, s, "signals", sig);
    V filters = yyjson_mut_obj(d);
    yyjson_val* fs_ = st("/generator/filters");
    if (fs_ && yyjson_is_obj(fs_)) {
        size_t idx, mx;
        yyjson_val *k, *f;
        yyjson_obj_foreach(fs_, idx, mx, k, f) {
            const std::string nm = row_name(str(k));
            yyjson_val* blocks = get(f, "blocks");
            if (!nm.empty() && blocks) jset_val(d, filters, nm.c_str(), jcopy_imm(d, blocks));
        }
    }
    jset_val(d, s, "filters", filters);
    // each row's modulation (genmod.h; interfaces.md, Section 42), the modulating row named as the row
    V mods = yyjson_mut_obj(d);
    yyjson_val* ms_ = st("/generator/modulation");
    if (ms_ && yyjson_is_obj(ms_)) {
        size_t idx, mx;
        yyjson_val *k, *m;
        yyjson_obj_foreach(ms_, idx, mx, k, m) {
            const std::string nm = row_name(str(k));
            if (nm.empty()) continue;
            V o = yyjson_mut_obj(d);
            for (const char* part : {"am", "angle"}) {
                yyjson_val* pv = get(m, part);
                if (!pv) continue;
                V po = jcopy_imm(d, pv);
                const std::string row = str(get(pv, "row"));
                if (!row.empty()) {
                    const std::string rn = row_name(row);
                    jset_str(d, po, "row", rn.empty() ? row : rn);
                }
                jset_val(d, o, part, po);
            }
            jset_val(d, mods, nm.c_str(), o);
        }
    }
    jset_val(d, s, "modulation", mods);
    if (yyjson_val* p = st("/passthrough")) {
        V o = yyjson_mut_obj(d);
        keys(d, o, p, {"margin_ms", "latency_ms", "gain_limit_db"});
        jset_val(d, s, "passthrough", o);
    }
    // the FRA's outputs; an empty list when none is ticked, the FRA's external mode (framework_plan.md, Section 176.8),
    // which outputs_list would write as "all", its meaning for a tone's mask 0
    const int64_t fra_out = inum(st("/fra_out/outputs"), 1);
    jset_val(d, s, "fra_outputs", fra_out == 0 ? yyjson_mut_arr(d) : outputs_list(d, fra_out));
    return s;
}

V sec_scope(D d, const State& st) {
    yyjson_val* sc = st("/scope");
    if (!sc) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, sc, {"span", "mode"});
    jset_val(d, s, "trigger", jcopy_imm(d, get(sc, "type")));
    jset_val(d, s, "channel", from1(d, get(sc, "channel")));
    keys(d, s, sc, {"level", "slope", "position", "holdoff", "hysteresis", "low", "high", "window_when",
                    "pulse_condition", "pulse_negative", "width_min", "width_max"});
    jset_val(d, s, "gen_tone", from1(d, get(sc, "gen_tone")));
    keys(d, s, sc, {"gen_phase_deg"});
    if (yyjson_val* a = st("/scope_average")) {
        V o = yyjson_mut_obj(d);
        keys(d, o, a, {"mode", "length_by", "count"});
        jset_val(d, s, "average", o);
    }
    return s;
}

V sec_spectrum(D d, const State& st) {
    yyjson_val* sp = st("/spectrum");
    if (!sp) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, sp, {"nfft", "window", "overlap", "average", "length_by", "count", "seconds", "cross"});
    yyjson_val* pair = get(sp, "pair");
    if (pair && yyjson_is_arr(pair) && yyjson_arr_size(pair) == 2) {
        V p = yyjson_mut_arr(d);
        yyjson_mut_arr_append(p, from1(d, yyjson_arr_get(pair, 0)));
        yyjson_mut_arr_append(p, from1(d, yyjson_arr_get(pair, 1)));
        jset_val(d, s, "pair", p);
    }
    keys(d, s, sp, {"invert", "triggered", "reject_overload", "vector"});  // invert: plan Section 85.6
    yyjson_val* view = st("/spectrum_view");
    if (view && yyjson_is_obj(view)) keys(d, s, view, {"units", "octave_bands", "band_power"});
    return s;
}

V sec_spectrogram(D d, const State& st) {
    yyjson_val* sg = st("/spectrogram");
    if (!sg) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, sg, {"nfft", "window", "overlap", "max_rows", "combine"});
    jset_val(d, s, "channel", from1(d, get(sg, "channel")));
    return s;
}

V sec_measurements(D d, const State& st) {
    yyjson_val* m = st("/measure");
    if (!m) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, m, {"f_lo", "f_hi", "harmonics"});
    return s;
}

V sec_lockin(D d, const State& st) {
    yyjson_val* lk = st("/lockin");
    if (!lk) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, lk, {"rate", "means", "stats_window"});
    size_t i, n;
    yyjson_val* r;
    V demods = yyjson_mut_arr(d);
    yyjson_arr_foreach(get(lk, "demods"), i, n, r) {
        V o = yyjson_mut_obj(d);
        keys(d, o, r, {"on", "input"});
        jset_val(d, o, "a", from1(d, get(r, "a")));
        jset_val(d, o, "b", from1(d, get(r, "b")));
        keys(d, o, r, {"ref"});
        jset_val(d, o, "ref_index", from1(d, get(r, "ref_index")));
        keys(d, o, r, {"freq_hz", "harmonic", "phase_deg", "poles", "tau", "periods"});
        jset_val(d, o, "ratio_to", from1_or_null(d, get(r, "ratio_to")));
        yyjson_mut_arr_append(demods, o);
    }
    jset_val(d, s, "demods", demods);
    V plls = yyjson_mut_arr(d);
    yyjson_arr_foreach(get(lk, "plls"), i, n, r) {
        V o = yyjson_mut_obj(d);
        keys(d, o, r, {"on"});
        jset_val(d, o, "channel", from1(d, get(r, "channel")));
        keys(d, o, r, {"f_start", "bandwidth", "lock_limit", "min_amplitude"});
        yyjson_mut_arr_append(plls, o);
    }
    jset_val(d, s, "plls", plls);
    V fast = yyjson_mut_arr(d);
    yyjson_arr_foreach(get(lk, "fast"), i, n, r) {
        V o = yyjson_mut_obj(d);
        keys(d, o, r, {"on"});
        jset_val(d, o, "input", from1(d, get(r, "input")));
        keys(d, o, r, {"ref"});
        jset_val(d, o, "tone", from1(d, get(r, "tone")));
        keys(d, o, r, {"freq_hz", "harmonic", "phase_deg", "poles", "tau"});
        yyjson_mut_arr_append(fast, o);
    }
    jset_val(d, s, "fast", fast);
    if (yyjson_val* c = get(lk, "ctl")) {
        V o = yyjson_mut_obj(d);
        keys(d, o, c, {"on"});
        jset_val(d, o, "demod", from1(d, get(c, "demod")));
        keys(d, o, c, {"quantity", "actuator"});
        jset_val(d, o, "tone", from1(d, get(c, "tone")));
        keys(d, o, c, {"setpoint", "kp", "ki", "out_min", "out_max", "slew"});
        jset_val(d, s, "ctl", o);
    }
    return s;
}

V meter_spec(D d, yyjson_val* p, bool panel) {
    V o = yyjson_mut_obj(d);
    keys(d, o, p, {"reading"});
    jset_val(d, o, "channel", from1(d, get(p, "ch")));
    keys(d, o, p, {"unit"});
    if (panel) keys(d, o, p, {"digits", "history"});
    keys(d, o, p, {"weighting", "time"});
    return o;
}

V sec_meters(D d, const State& st) {
    V s = yyjson_mut_obj(d);
    if (yyjson_val* iv = get(st.root, "meters_interval")) jset_val(d, s, "interval_s", jcopy_imm(d, iv));
    // how the peaks are read (plan Section 155.11): samples, parabola or oversample
    if (yyjson_val* pk = get(st.root, "meters_peaks")) jset_val(d, s, "peaks", jcopy_imm(d, pk));
    yyjson_val* layout = st("/meters_layout");
    yyjson_val* h = layout && yyjson_is_obj(layout) && get(layout, "harmonics") ? get(layout, "harmonics")
                                                                                 : st("/meters_harmonics");
    if (h) {
        V o = yyjson_mut_obj(d);
        keys(d, o, h, {"on"});
        jset_val(d, o, "tone", from1(d, get(h, "tone")));
        keys(d, o, h, {"window"});
        jset_val(d, s, "harmonics", o);
    }
    if (layout && yyjson_is_obj(layout)) {
        size_t i, n;
        yyjson_val* p;
        V panels = yyjson_mut_arr(d);
        yyjson_arr_foreach(get(layout, "panels"), i, n, p) { yyjson_mut_arr_append(panels, meter_spec(d, p, true)); }
        jset_val(d, s, "panels", panels);
        V trend = yyjson_mut_arr(d);
        yyjson_arr_foreach(at(layout, "/trend/traces"), i, n, p) { yyjson_mut_arr_append(trend, meter_spec(d, p, false)); }
        jset_val(d, s, "trend", trend);
    }
    if (yyjson_val* hg = st("/histogram")) {
        V o = yyjson_mut_obj(d);
        keys(d, o, hg, {"bins", "lo", "hi", "window_s"});
        jset_val(d, s, "histogram", o);
    }
    return has_fields(s) ? s : nullptr;
}

// The STI's levels settings (plan Section 106.10): the sources, the curve's level, the typed levels and the measuring
// time. The measured levels are measurements and the recording's name is a file, which a saved preset leaves out
// (Table 201).
V sec_fra_sti(D d, const State& st) {
    yyjson_val* t = st("/sti");
    if (!t || !yyjson_is_obj(t)) return nullptr;
    V o = yyjson_mut_obj(d);
    keys(d, o, t, {"measure_s"});
    if (yyjson_val* sp = get(t, "speech"); sp && yyjson_is_obj(sp)) {
        V p = yyjson_mut_obj(d);
        keys(d, p, sp, {"source", "dba", "typed_db"});
        jset_val(d, o, "speech", p);
    }
    if (yyjson_val* np = get(t, "noise"); np && yyjson_is_obj(np)) {
        V p = yyjson_mut_obj(d);
        keys(d, p, np, {"source", "typed_db", "file_channel"});
        jset_val(d, o, "noise", p);
    }
    return has_fields(o) ? o : nullptr;
}

V sec_fra(D d, const State& st) {
    yyjson_val* f = st("/fra_settings");
    if (!f || !yyjson_is_obj(f)) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, f, {"method"});
    const int64_t ex = inum(get(f, "excitation"), 0);
    if (ex >= 0 && ex < 7) jset_str(d, s, "excitation", kExcitations[ex]);
    // an empty list when no output is ticked, the FRA's external mode (sec_generator's fra_outputs says why)
    const int64_t fra_out = inum(st("/fra_out/outputs"), 1);
    jset_val(d, s, "outputs", fra_out == 0 ? yyjson_mut_arr(d) : outputs_list(d, fra_out));
    jset_val(d, s, "response", from1(d, get(f, "response")));
    jset_val(d, s, "reference", str(get(f, "mode")) == "pair" ? from1(d, get(f, "reference")) : yyjson_mut_null(d));
    keys(d, s, f, {"normalize", "low_hz", "high_hz", "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s",
                   "order", "repeats", "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct",
                   "align_s", "filtered", "gate", "refine", "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});
    if (V t = sec_fra_sti(d, st)) jset_val(d, s, "sti", t);
    return s;
}

V sec_sweeps(D d, const State& st) {
    yyjson_val* w = st("/sweep_settings");
    if (!w || !yyjson_is_obj(w)) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, w, {"stimulus"});
    if (is_num(get(w, "outputs"))) jset_val(d, s, "outputs", outputs_list(d, inum(get(w, "outputs"), 1)));
    if (get(w, "response")) jset_val(d, s, "response", from1(d, get(w, "response")));
    if (get(w, "reference")) jset_val(d, s, "reference", from1_or_null(d, get(w, "reference")));
    keys(d, s, w, {"input", "levels", "freqs", "order", "settle_ms", "dwell_ms", "window", "harmonics", "thdn_target_pct",
                   "stops", "refine", "auto_level"});
    return s;
}

// The correlation page's settings as the gateway holds them (framework_plan.md, Section 145; interfaces.md, Section
// 41.3), its entries' signals named "in<k>" and "out<k>" from 1.
V sec_correlation(D d, const State& st) {
    yyjson_val* w = st("/correlation_settings");
    if (!w || !yyjson_is_obj(w)) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, w, {"nfft", "estimator", "overlap", "average", "length_by", "count", "seconds", "reject_overload",
                   "remove_mean", "offset", "entries"});
    return s;
}

V sec_impedance(D d, const State& st) {
    yyjson_val* c = st("/impedance/cfg");
    if (!c || !yyjson_is_obj(c)) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, c, {"mode"});
    jset_val(d, s, "u1", from1(d, get(c, "u1")));
    jset_val(d, s, "u2", from1(d, get(c, "u2")));
    keys(d, s, c, {"input_type", "input_ohm"});  // input_ohm: U2's resistance for Custom, once entered
    jset_val(d, s, "outputs", outputs_list(d, inum(get(c, "outputs"), 1)));
    keys(d, s, c, {"dbfs", "r", "low_hz", "high_hz", "points", "settle_ms", "dwell_ms", "std", "skip", "interp", "spot_hz",
                   "spot_tau", "auto_level"});
    jset_val(d, s, "ts", impedance_ts_settings(d));
    return s;
}

std::string utc_now(const char* f) {
    const std::time_t t = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    gmtime_s(&tm, &t);
#else
    gmtime_r(&t, &tm);
#endif
    char b[40];
    std::strftime(b, sizeof(b), f, &tm);
    return b;
}

// ---- loading ----------------------------------------------------------------------------------------------------------

// The streams in force, which every check reads.
struct Streams {
    int in_ch = 0, out_ch = 0;
    double in_rate = 0, out_rate = 0;
    bool in_running = false, out_running = false;
};

Streams streams_now() {
    State st;
    Streams s;
    s.in_ch = static_cast<int>(inum(st("/input/channels"), 0));
    s.out_ch = static_cast<int>(inum(st("/output/channels"), 0));
    s.in_rate = num(st("/input/rate"), 0);
    s.out_rate = num(st("/output/rate"), 0);
    s.in_running = str(st("/input/state")) == "running";
    s.out_running = str(st("/output/state")) == "running";
    return s;
}

void say(const std::string& text, const std::string& level);  // the reply line (below)

class Loader {
public:
    explicit Loader(const PresetLoad& how) : how_(how) {}
    std::vector<PresetLine> lines;

    void run(yyjson_val* sec) {
        sections_ = sec;
        if (yyjson_val* p = section("paths")) paths_ = p;
        if (paths_) unknown("paths", paths_, {"data_folder", "calibration", "impedance_set", "tables", "playback"});
        if (paths_) load_data_folder();
        if (yyjson_val* a = section("audio_interface")) {
            load_audio(a);
            load_active(a);  // after the streams, so that every later item is checked against the list (Section 145.13)
        }
        s_ = streams_now();
        if (yyjson_val* c = section("input_controls")) load_input_controls(c);
        if (paths_) load_calibration();
        if (yyjson_val* f = section("input_filter")) load_input_filter(f);
        if (yyjson_val* x = section("scope")) load_scope(x);
        if (yyjson_val* x = section("spectrum")) load_spectrum(x);
        if (yyjson_val* x = section("spectrogram")) load_spectrogram(x);
        if (yyjson_val* x = section("measurements")) load_measurements(x);
        if (yyjson_val* g = section("generator"); g || (paths_ && (get(paths_, "tables") || get(paths_, "playback"))))
            load_generator(g);
        if (yyjson_val* x = section("lockin")) load_lockin(x);
        if (yyjson_val* x = section("meters")) load_meters(x);
        if (yyjson_val* x = section("fra")) load_fra(x);
        if (yyjson_val* x = section("sweeps")) load_sweeps(x);
        if (yyjson_val* x = section("impedance"); x || (paths_ && get(paths_, "impedance_set"))) load_impedance(x);
        if (yyjson_val* x = section("correlation")) load_correlation(x);
        note_inactive();  // the items naming an input the active list leaves out (framework_plan.md, Section 145.13)
        size_t idx, mx;
        yyjson_val *k, *v;
        yyjson_obj_foreach(sections_, idx, mx, k, v) {
            const std::string key = str(k);
            bool known = false;
            for (const SectionInfo& s : kSections) known = known || key == s.key;
            if (!known) add(key, "skipped", "Section " + key + " skipped: this program has no such section.");
        }
        (void)v;
    }

private:
    PresetLoad how_;
    yyjson_val* sections_ = nullptr;
    yyjson_val* paths_ = nullptr;
    Streams s_;

    bool wanted(const char* key) const {
        if (how_.sections.empty()) return true;
        return std::find(how_.sections.begin(), how_.sections.end(), key) != how_.sections.end();
    }
    // A section to load, ticked and an object, or null; the reply line names it as the step under way, which the load
    // window shows while the load waits (on the audio interface reopening, on a table being read)
    yyjson_val* section(const char* key) const {
        yyjson_val* v = get(sections_, key);
        if (!v || !yyjson_is_obj(v) || !wanted(key)) return nullptr;
        say("Loading " + how_.name + ": " + label_of(key) + "…", "ok");
        return v;
    }

    void add(const std::string& sec, const char* kind, const std::string& text) {
        lines.push_back({label_of(sec), kind, text});
        gw_log("preset \"%s\": %s: %s", how_.name.c_str(), kind, text.c_str());
    }
    void skip(const char* sec, const std::string& text) { add(sec, "skipped", label_of(sec) + ": " + text); }
    void note(const char* sec, const std::string& text) { add(sec, "note", label_of(sec) + ": " + text); }
    void done(const char* sec, int n) {
        if (n > 0) add(sec, "set", label_of(sec) + ": loaded (" + std::to_string(n) + (n == 1 ? " part)" : " parts)"));
    }
    // The fields of an object of the file that this program does not know, each named in the report as skipped, so
    // that a misspelt field of a file written by hand is not lost without a word (Section 86.9; preset_file_format.md).
    // where names the object within its section ("demodulator 3", "Tone 1"); empty for the section itself.
    void unknown(const char* sec, yyjson_val* obj, const std::vector<std::string>& known, const std::string& where = "") {
        if (!obj || !yyjson_is_obj(obj)) return;
        size_t i, n;
        yyjson_val *k, *v;
        yyjson_obj_foreach(obj, i, n, k, v) {
            const std::string key = str(k);
            if (std::find(known.begin(), known.end(), key) == known.end())
                skip(sec, "the field \"" + key + "\"" + (where.empty() ? "" : " of " + where) +
                              " is not one this program knows; it was not loaded");
        }
        (void)v;
    }
    void unknown_each(const char* sec, yyjson_val* list, const std::vector<std::string>& known, const char* what,
                      size_t limit = SIZE_MAX) {
        size_t i, n;
        yyjson_val* r;
        yyjson_arr_foreach(list, i, n, r) {
            if (i >= limit) break;
            unknown(sec, r, known, std::string(what) + " " + std::to_string(i + 1));
        }
    }
    // How many items of a list the program has room for (n), with one line for the items past them (framework_plan.md,
    // Section 147.5, fix C): each item costs a reading of the state, so that a list of 10^5 items held the gateway's
    // lock for minutes.
    size_t items_kept(const char* sec, yyjson_val* list, size_t n, const char* what) {
        const size_t have = list && yyjson_is_arr(list) ? yyjson_arr_size(list) : 0;
        if (have > n)
            skip(sec, std::string(what) + " " + std::to_string(n + 1) + " to " + std::to_string(have) +
                          " skipped: there are " + std::to_string(n));
        return n;
    }
    // One line for the entries of an object that name a row, a control or an input named before in it: the first of
    // each is loaded, the others not (fix C).
    void twice_note(const char* sec, size_t twice, const char* what) {
        if (twice)
            skip(sec, std::to_string(twice) + (twice == 1 ? " more entry names " : " more entries name ") + what +
                          " named before; the first of each was loaded");
    }

    // A page message, handled by the core as the asking page's request.
    void send(D d, V o) {
        const std::string text = json_text(d, o);
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = how_.page;
        const std::string kind = mstr(&m, "type", "");
        gw_handle(kind.c_str(), &m);
        msg_free(&m);
    }
    struct Out {
        D d;
        V o;
        explicit Out(const char* type) {
            d = yyjson_mut_doc_new(nullptr);
            o = yyjson_mut_obj(d);
            jset_str(d, o, "type", type);
        }
        ~Out() { yyjson_mut_doc_free(d); }
        Out(const Out&) = delete;
        Out& operator=(const Out&) = delete;
    };

    // A number from 1 in the file, as the gateway's from 0; false (and why) outside 1 to n.
    bool index_of(yyjson_val* v, int n, const char* what, int* out, std::string* why) {
        if (!whole(v) || inum(v, 0) < 1 || inum(v, 0) > n) {
            *why = std::string(what) + " " + (is_num(v) ? fmt("%g", num(v, 0)) : "missing") + " is not among the " +
                   std::to_string(n) + " there are";
            return false;
        }
        *out = static_cast<int>(inum(v, 0) - 1);
        return true;
    }
    // A list of outputs from 1 (or "all") as a mask; false (and why) for an output the device lacks. For a generator
    // row (`row`), "all" is the full mask and an empty list no output (framework_plan.md, Section 119); elsewhere
    // "all" is 0 and an empty list is refused.
    bool outputs_mask(yyjson_val* v, int64_t* mask, std::string* why, bool row = false) {
        if (v && yyjson_is_str(v) && str(v) == "all") {
            *mask = row ? 0xFFFFFFFFll : 0;
            return true;
        }
        if (row && v && yyjson_is_arr(v) && yyjson_arr_size(v) == 0) {
            *mask = 0;
            return true;
        }
        if (!v || !yyjson_is_arr(v) || yyjson_arr_size(v) == 0) {
            *why = "no outputs given";
            return false;
        }
        int64_t m = 0;
        size_t i, n;
        yyjson_val* o;
        yyjson_arr_foreach(v, i, n, o) {
            if (!whole(o) || inum(o, 0) < 1 || inum(o, 0) > s_.out_ch) {
                *why = "output " + (is_num(o) ? fmt("%g", num(o, 0)) : std::string("?")) + " is not among the " +
                       std::to_string(s_.out_ch) + " the output has";
                return false;
            }
            m |= int64_t{1} << (inum(o, 0) - 1);
        }
        *mask = m;
        return true;
    }
    bool below_nyquist(double f, double rate, const std::string& what, std::string* why, double share = 0.5) {
        if (!(rate > 0) || f < share * rate) return true;
        *why = what + " " + hz(f) + " is not below " + (share == 0.5 ? "half the rate" : fmt("%.2f", share) + " of the rate") +
               " (" + hz(share * rate) + ")";
        return false;
    }

    // ---- paths ----
    void load_data_folder() {
        yyjson_val* dir = get(paths_, "data_folder");
        if (!dir) return;
        Out m("record");
        jset_str(m.d, m.o, "dir", str(dir));
        send(m.d, m.o);
        State st;
        if (str(st("/record/level")) == "error") skip("paths", "the data folder was not set: " + str(st("/record/message")));
        else add("paths", "set", "Paths: the data folder set to " + str(dir));
    }
    void load_calibration() {
        yyjson_val* c = get(paths_, "calibration");
        if (!c) return;
        Out m("calibration");
        jset_str(m.d, m.o, "action", "file");
        if (yyjson_is_str(c) && yyjson_get_len(c) == 0) {
            // an empty name: no calibration, as the Calibration page's No calibration (plan Section 29.10)
            jset_str(m.d, m.o, "op", "clear");
            send(m.d, m.o);
            State st;
            if (str(st("/calibration/message")).rfind("no calibration in force", 0) != 0)
                skip("paths", "the calibration was not cleared: " + str(st("/calibration/message")));
            else add("paths", "set", "Paths: no calibration");
            return;
        }
        jset_str(m.d, m.o, "op", "load");
        jset_str(m.d, m.o, "name", str(c));
        send(m.d, m.o);
        State st;
        if (str(st("/calibration/name")) != str(c))
            skip("paths", "the calibration " + str(c) + " was not loaded: " + str(st("/calibration/message")));
        else add("paths", "set", "Paths: the calibration " + str(c) + " loaded");
    }

    // ---- the audio interface ----
    // Each direction's device by its name, in its mode, at its rate and buffer (notes/framework/preset_file_format.md).
    // The mode "asio" names an ASIO driver, which serves both directions (framework_plan.md, Section 110.19): it is
    // looked for among the drivers only, and the other modes among the system's endpoints only; once the input is on
    // the driver, the output is found already open on it. A buffer the preset holds is asked again: frames on a driver,
    // which must offer that size; otherwise ms, 0 for the mode's default. A preset without one keeps the buffer in use.
    void load_audio(yyjson_val* a) {
        unknown("audio_interface", a, {"input", "output"});
        for (const char* dir : {"input", "output"}) {
            yyjson_val* want = get(a, dir);
            if (!want || !yyjson_is_obj(want)) continue;
            unknown("audio_interface", want, {"name", "mode", "rate", "buffer", "active"}, std::string("the ") + dir);
            const State st;  // read again for each direction: the input's reopening may have reopened the output too
            const bool in = std::strcmp(dir, "input") == 0;
            const std::string mode = str(get(want, "mode"), in ? "default" : "shared");
            const bool asio = mode == "asio";
            std::vector<std::string> names, ids;
            std::vector<yyjson_val*> recs;
            size_t i, n;
            yyjson_val* r;
            yyjson_arr_foreach(st(in ? "/devices/inputs" : "/devices/outputs"), i, n, r) {
                if ((str(get(r, "backend"), "system") == "asio") != asio) continue;
                names.push_back(str(get(r, "name")));
                ids.push_back(str(get(r, "id")));
                recs.push_back(r);
            }
            std::string how;
            std::vector<std::string> others;
            const int k = preset_match_device(str(get(want, "name")), names, &how, &others);
            if (k < 0) {
                skip("audio_interface", std::string("the ") + dir + (asio ? " ASIO driver \"" : " device \"") +
                                            str(get(want, "name")) +
                                            "\" is not present; the other sections were checked against the " + dir +
                                            " in use");
                continue;
            }
            if (!others.empty()) {
                std::string list;
                for (const std::string& o : others) list += (list.empty() ? "\"" : ", \"") + o + "\"";
                note("audio_interface", std::string("the ") + dir + " name \"" + str(get(want, "name")) + "\" also matches " +
                                             list + "; the first, \"" + names[k] + "\", was taken");
            }
            const int64_t rate = inum(get(want, "rate"), 0);
            const bool exclusive = mode == "exclusive";
            if ((exclusive || asio) && rate > 0) {
                bool offered = false;
                yyjson_val* rv;
                yyjson_arr_foreach(get(recs[k], "rates"), i, n, rv) { offered = offered || inum(rv, 0) == rate; }
                if (!offered) {
                    skip("audio_interface", std::string("the ") + dir + " device \"" + names[k] + "\" does not offer " +
                                                std::to_string(rate) + (asio ? " Hz" : " Hz in exclusive mode"));
                    continue;
                }
            }
            yyjson_val* bv = get(want, "buffer");
            const bool has_buffer = is_num(bv);
            const double buffer = num(bv, 0.0);
            if (asio && has_buffer && buffer > 0) {
                bool offered = false;
                yyjson_val* sv;
                yyjson_arr_foreach(get(recs[k], "sizes"), i, n, sv) { offered = offered || num(sv, 0.0) == buffer; }
                if (!offered) {
                    skip("audio_interface", std::string("the ASIO driver \"") + names[k] + "\" does not offer a " +
                                                "buffer of " + std::to_string(std::llround(buffer)) + " frames");
                    continue;
                }
            }
            yyjson_val* cur = st(in ? "/input" : "/output");
            const std::string cur_mode = cur && on_asio(cur) ? "asio"
                                         : in               ? str(at(cur, "/processing/mode"))
                                                            : str(get(cur, "share_mode"));
            const bool same_buffer = !has_buffer || (asio ? buffer <= 0 || inum(get(cur, "buffer_frames"), 0) == buffer
                                                          : num(get(cur, "buffer_asked_ms"), 0.0) == buffer);
            const bool same = cur && str(get(cur, "device_id")) == ids[k] && cur_mode == mode &&
                              (!(exclusive || asio) || rate == 0 || inum(get(cur, "rate"), 0) == rate) &&
                              same_buffer && str(get(cur, "state")) == "running";
            if (same) {
                add("audio_interface", "set", std::string("Audio interface: the ") + dir + " \"" + names[k] +
                                                  "\" already open as the preset has it");
                continue;
            }
            Out m(dir);
            if (in) jset_str(m.d, m.o, "action", mode);
            else jset_str(m.d, m.o, "mode", mode);
            jset_str(m.d, m.o, "device", ids[k]);
            if ((exclusive || asio) && rate > 0) jset_int(m.d, m.o, "rate", rate);
            // the buffer: its value, or for 0 the default, which -1 asks for (0 would keep the one in use)
            if (has_buffer) jset_num(m.d, m.o, "buffer", buffer > 0 ? buffer : -1.0);
            send(m.d, m.o);
            // the engine reopens the stream: wait until it runs on that device, at most 15 s
            bool running = false;
            for (int t = 0; t < 75 && !running; ++t) {
                State now;
                yyjson_val* s = now(in ? "/input" : "/output");
                running = s && str(get(s, "device_id")) == ids[k] && str(get(s, "state")) == "running";
                if (!running) gw_sleep(0.2);
            }
            // what opened, against the preset: a rate or a mode the engine fell back to is named, since a stream
            // that runs on the device is not yet the stream the preset asked for (android_aaudio_review.md, finding 4)
            std::string differs;
            if (running) {
                State now;
                yyjson_val* s = now(in ? "/input" : "/output");
                const std::string got_mode = s && on_asio(s) ? "asio"
                                             : in            ? str(at(s, "/processing/mode"))
                                                             : str(get(s, "share_mode"));
                const int64_t got_rate = inum(get(s, "rate"), 0);
                if ((exclusive || asio) && rate > 0 && got_rate != rate)
                    differs += ", at " + std::to_string(got_rate) + " Hz, not the preset's " + std::to_string(rate);
                if (!got_mode.empty() && got_mode != mode) differs += ", in mode " + got_mode + ", not " + mode;
            }
            if (running) add("audio_interface", "set", std::string("Audio interface: the ") + dir + " \"" + names[k] +
                                                           "\" opened" + (how.empty() ? "" : " (" + how + ")") +
                                                           differs);
            else skip("audio_interface", std::string("the ") + dir + " \"" + names[k] + "\" did not open: " +
                                             (in ? G->input_message.text : G->output_message.text));
        }
    }

    // ---- the input ----
    void load_input_controls(yyjson_val* c) {
        unknown("input_controls", c, {"controls", "route", "channel_map"});
        unknown_each("input_controls", get(c, "controls"), {"name", "place", "db"}, "control");
        State st;
        yyjson_val* ic = st("/input_controls");
        if (!ic || !yyjson_is_obj(ic)) {
            skip("input_controls", "the input in use reports no controls");
            return;
        }
        int set = 0;
        std::set<int64_t> controls_set;  // each control set once: a second entry for it would cost another command
        size_t twice = 0;
        size_t i, n;
        yyjson_val* want;
        yyjson_arr_foreach(get(c, "controls"), i, n, want) {
            const std::string name = str(get(want, "name")), place = str(get(want, "place"));
            int64_t index = -1;
            size_t j, m;
            yyjson_val* have;
            yyjson_arr_foreach(get(ic, "controls"), j, m, have) {
                if (index < 0 && str(get(have, "name")) == name && (place.empty() || str(get(have, "place")) == place) &&
                    flag(get(have, "writable"), false))
                    index = inum(get(have, "index"), -1);
            }
            if (index < 0 || !is_num(get(want, "db"))) {
                skip("input_controls", "the control \"" + name + "\" is not among the input's writable ones");
                continue;
            }
            if (!controls_set.insert(index).second) {
                ++twice;
                continue;
            }
            Out o("input_controls");
            jset_str(o.d, o.o, "action", "set");
            jset_int(o.d, o.o, "index", index);
            jset_num(o.d, o.o, "db", num(get(want, "db"), 0));
            send(o.d, o.o);
            State after;
            const std::string msg = str(after("/input_controls/message"));
            if (msg.find("not set") != std::string::npos) skip("input_controls", msg);
            else ++set;
        }
        twice_note("input_controls", twice, "a control");
        if (yyjson_val* r = get(c, "route")) {
            Out o("input_controls");
            jset_str(o.d, o.o, "action", "route");
            jset_str(o.d, o.o, "name", str(r));
            send(o.d, o.o);
            ++set;
        }
        if (yyjson_val* map = get(c, "channel_map")) {
            Out o("input_controls");
            jset_str(o.d, o.o, "action", "channels");
            jset_str(o.d, o.o, "map", str(map));
            send(o.d, o.o);
            ++set;
        }
        done("input_controls", set);
    }

    void load_input_filter(yyjson_val* f) {
        unknown("input_filter", f, {"channels"});
        yyjson_val* chans = get(f, "channels");
        if (!chans || !yyjson_is_obj(chans)) return;
        std::map<std::string, std::vector<int>> groups;  // a setting's text -> the inputs (from 0) that take it
        std::map<std::string, yyjson_val*> cfgs;
        std::vector<int> off;
        std::set<int> named;  // each input's filter loaded once (fix C): a second entry would design and apply it again
        size_t twice = 0;
        size_t idx, mx;
        yyjson_val *k, *cfg;
        yyjson_obj_foreach(chans, idx, mx, k, cfg) {
            int c = -1;
            std::string why;
            yyjson_doc* kd = yyjson_read(yyjson_get_str(k), yyjson_get_len(k), 0);
            const bool ok = kd && index_of(yyjson_doc_get_root(kd), s_.in_ch, "input", &c, &why);
            if (kd) yyjson_doc_free(kd);
            if (!ok) {
                skip("input_filter", "input " + str(k) + " skipped: " + why);
                continue;
            }
            if (!named.insert(c).second) {
                ++twice;
                continue;
            }
            if (!cfg || yyjson_is_null(cfg)) {
                off.push_back(c);
                continue;
            }
            unknown("input_filter", cfg, {"highpass", "lowpass", "imported"}, "input " + str(k));
            if (!check_filter(cfg, c)) continue;
            size_t len = 0;
            char* t = yyjson_val_write(cfg, 0, &len);
            const std::string text = t ? std::string(t, len) : "";
            std::free(t);
            groups[text].push_back(c);
            cfgs[text] = cfg;
        }
        twice_note("input_filter", twice, "an input");
        int set = 0;
        for (const auto& g : groups) {
            Out o("filter");
            jset_str(o.d, o.o, "action", "apply");
            V ch = yyjson_mut_arr(o.d);
            for (int c : g.second) yyjson_mut_arr_append(ch, yyjson_mut_sint(o.d, c));
            jset_val(o.d, o.o, "channels", ch);
            keys(o.d, o.o, cfgs[g.first], {"highpass", "lowpass", "imported"});
            send(o.d, o.o);
            State st;
            if (str(st("/filter/level")) == "error") skip("input_filter", str(st("/filter/message")));
            else ++set;
        }
        if (!off.empty()) {
            Out o("filter");
            jset_str(o.d, o.o, "action", "off");
            V ch = yyjson_mut_arr(o.d);
            for (int c : off) yyjson_mut_arr_append(ch, yyjson_mut_sint(o.d, c));
            jset_val(o.d, o.o, "channels", ch);
            V hp = yyjson_mut_obj(o.d);
            jset_bool(o.d, hp, "on", false);
            jset_val(o.d, o.o, "highpass", hp);
            V lp = yyjson_mut_obj(o.d);
            jset_bool(o.d, lp, "on", false);
            jset_val(o.d, o.o, "lowpass", lp);
            send(o.d, o.o);
            ++set;
        }
        done("input_filter", set);
    }
    bool check_filter(yyjson_val* cfg, int c) {
        std::string why;
        for (const char* side : {"highpass", "lowpass"}) {
            yyjson_val* sd = get(cfg, side);
            if (!flag(get(sd, "on"), false)) continue;
            const double f = num(get(sd, "corner_hz"), NAN);
            if (!(f >= 0.1) || !below_nyquist(f, s_.in_rate, std::string("the ") + side + "'s corner", &why, 0.45)) {
                if (why.empty()) why = std::string("the ") + side + "'s corner is not a frequency of 0.1 Hz or more";
                skip("input_filter", "input " + std::to_string(c + 1) + " skipped: " + why);
                return false;
            }
        }
        yyjson_val* im = get(cfg, "imported");
        if (flag(get(im, "on"), false) && num(get(im, "fs_hz"), 0) != s_.in_rate) {
            skip("input_filter", "input " + std::to_string(c + 1) + " skipped: its imported coefficients are for " +
                                     hz(num(get(im, "fs_hz"), 0)) + ", the input runs at " + hz(s_.in_rate));
            return false;
        }
        return true;
    }

    // ---- the main page ----
    void load_scope(yyjson_val* x) {
        unknown("scope", x, {"span", "mode", "trigger", "channel", "level", "slope", "position", "holdoff", "hysteresis",
                             "low", "high", "window_when", "pulse_condition", "pulse_negative", "width_min", "width_max",
                             "gen_tone", "gen_phase_deg", "average"});
        unknown("scope", get(x, "average"), {"mode", "length_by", "count"}, "average");
        int set = 0;
        std::string why;
        Out o("scope");
        keys(o.d, o.o, x, {"span", "mode", "level", "slope", "position", "holdoff", "hysteresis", "low", "high",
                           "window_when", "pulse_condition", "pulse_negative", "width_min", "width_max", "gen_phase_deg"});
        if (yyjson_val* t = get(x, "trigger")) jset_val(o.d, o.o, "trigger", jcopy_imm(o.d, t));
        int c = 0;
        if (get(x, "channel")) {
            if (!index_of(get(x, "channel"), s_.in_ch, "the trigger's input", &c, &why)) {
                skip("scope", "the scope's settings skipped: " + why);
                return;
            }
            jset_int(o.d, o.o, "channel", c);
        }
        if (get(x, "gen_tone")) {
            int t = 0;
            if (!index_of(get(x, "gen_tone"), 4, "the trigger's tone", &t, &why)) skip("scope", why);
            else jset_int(o.d, o.o, "gen_tone", t);
        }
        send(o.d, o.o);
        ++set;
        if (yyjson_val* a = get(x, "average")) {
            Out av("scope_average");
            keys(av.d, av.o, a, {"mode", "length_by", "count"});
            send(av.d, av.o);
            ++set;
        }
        done("scope", set);
    }
    void load_spectrum(yyjson_val* x) {
        unknown("spectrum", x, {"nfft", "window", "overlap", "average", "length_by", "count", "seconds", "cross", "pair",
                                "invert", "triggered", "reject_overload", "vector", "units", "octave_bands",
                                "band_power"});
        unknown("spectrum", get(x, "octave_bands"), {"on", "bands"}, "octave_bands");
        unknown("spectrum", get(x, "band_power"), {"on", "lo_hz", "hi_hz"}, "band_power");
        int set = 0;
        Out o("spectrum");
        keys(o.d, o.o, x, {"nfft", "window", "average", "length_by", "count", "seconds", "cross", "invert",
                           "triggered", "reject_overload", "vector"});
        // an overlap above 31/32 would refuse the whole spectrum message: it is left out with a note, the section's
        // other settings loaded (framework_plan.md, Section 132)
        if (yyjson_val* ov = get(x, "overlap")) {
            if (yyjson_is_num(ov) && welch_overlap_ok(yyjson_get_num(ov))) {
                keys(o.d, o.o, x, {"overlap"});
            } else {
                char given[48];
                if (yyjson_is_num(ov))
                    std::snprintf(given, sizeof(given), "%.6g", yyjson_get_num(ov));
                else
                    std::snprintf(given, sizeof(given), "not a number");
                note("spectrum", std::string("the overlap left as it is: ") + given +
                                     " is outside 0 to 0.96875 (96.875 %), the most the spectrum takes");
            }
        }
        yyjson_val* pair = get(x, "pair");
        if (pair && yyjson_is_arr(pair) && yyjson_arr_size(pair) == 2) {
            int a = 0, b = 0;
            std::string why;
            if (index_of(yyjson_arr_get(pair, 0), s_.in_ch, "the cross-spectrum's input", &a, &why) &&
                index_of(yyjson_arr_get(pair, 1), s_.in_ch, "the cross-spectrum's input", &b, &why)) {
                V p = yyjson_mut_arr(o.d);
                yyjson_mut_arr_append(p, yyjson_mut_sint(o.d, a));
                yyjson_mut_arr_append(p, yyjson_mut_sint(o.d, b));
                jset_val(o.d, o.o, "pair", p);
            } else {
                note("spectrum", "the cross-spectrum's pair left as it is: " + why);
            }
        }
        send(o.d, o.o);
        ++set;
        if (get(x, "units") || get(x, "octave_bands") || get(x, "band_power")) {
            Out v("spectrum_view");
            keys(v.d, v.o, x, {"units", "octave_bands", "band_power"});
            send(v.d, v.o);
            ++set;
        }
        done("spectrum", set);
    }
    void load_spectrogram(yyjson_val* x) {
        unknown("spectrogram", x, {"nfft", "window", "overlap", "channel", "max_rows", "combine"});
        Out o("spectrogram");
        keys(o.d, o.o, x, {"nfft", "window", "overlap", "max_rows", "combine"});
        if (get(x, "channel")) {
            int c = 0;
            std::string why;
            if (!index_of(get(x, "channel"), s_.in_ch, "the spectrogram's input", &c, &why)) {
                skip("spectrogram", why);
                return;
            }
            jset_int(o.d, o.o, "channel", c);
        }
        send(o.d, o.o);
        done("spectrogram", 1);
    }
    void load_measurements(yyjson_val* x) {
        unknown("measurements", x, {"f_lo", "f_hi", "harmonics"});
        Out o("measure");
        keys(o.d, o.o, x, {"f_lo", "f_hi", "harmonics"});
        send(o.d, o.o);
        done("measurements", 1);
    }

    // ---- the Generator ----
    struct Signal {
        std::string slot, name;
        yyjson_val* rec;
        bool tone;
        int index;  // the tone's number from 0, or the source's slot
        bool on;
        bool ok;
    };
    std::string tone_or_source_message(const Signal& g, bool on, D d, V o) {
        if (g.tone) {
            if (g.index > 0) jset_int(d, o, "index", g.index);
            keys(d, o, g.rec, {"freq_hz", "dbfs", "phase_deg"});
            if (g.index == 0) keys(d, o, g.rec, {"lock_fft_bin"});
        } else {
            jset_int(d, o, "slot", g.index);
            const std::string kind = str(get(g.rec, "kind"));
            jset_str(d, o, "kind", kind);
            if (const Variant* var = variant_of(kind)) {
                const std::string nm = lower(str(get(g.rec, var->key)));
                for (size_t k = 0; k < var->names.size(); ++k)
                    if (nm == var->names[k]) jset_int(d, o, "sub", static_cast<int64_t>(k));
            }
            auto it = kKindFields.find(kind);
            if (it != kKindFields.end())
                for (const char* k : it->second)
                    if (yyjson_val* v = get(g.rec, k)) jset_val(d, o, k, jcopy_imm(d, v));
            if (kind == "pass" && get(g.rec, "input")) jset_int(d, o, "input", inum(get(g.rec, "input"), 1) - 1);
            if (kind == "control" && get(g.rec, "demod")) jset_int(d, o, "demod", inum(get(g.rec, "demod"), 1) - 1);
            // the bursts go in a message of their own (burst_message): in this one, `burst` would take the bursts'
            // branch, which ends the message before the source is switched on or off (framework_plan.md, Section
            // 147.4, fix F)
            for (const char* k : kCommonSourceFields)
                if (std::strncmp(k, "burst_", 6) != 0)
                    if (yyjson_val* v = get(g.rec, k)) jset_val(d, o, k, jcopy_imm(d, v));
            jset_bool(d, o, "stream_pair", false);
        }
        int64_t mask = 0;
        std::string why;
        if (outputs_mask(get(g.rec, "outputs"), &mask, &why, true)) jset_int(d, o, "channels", mask);
        jset_bool(d, o, "on", on);
        return why;
    }
    // A source's bursts as a message of their own, sent after the source's (fix F): numbers set them, a period of 0
    // (as a saved preset writes a source without bursts) or null turns them off, and a file that leaves both fields
    // out leaves them as they are (Section 86.9). A source that is off keeps them, and they start with it.
    void burst_message(const Signal& g) {
        yyjson_val* p = get(g.rec, "burst_period");
        yyjson_val* on = get(g.rec, "burst_on");
        if (g.tone || (!p && !on) || str(get(g.rec, "kind")) == "stream") return;
        Out o("source");
        jset_int(o.d, o.o, "slot", g.index);
        jset_bool(o.d, o.o, "burst", true);
        const bool set = is_num(p) || is_num(on);
        jset_num(o.d, o.o, "burst_period", set ? num(p, 0.0) : 0.0);
        jset_num(o.d, o.o, "burst_on", set ? num(on, 0.0) : 0.0);
        send(o.d, o.o);
    }
    bool check_signal(const Signal& g, std::string* why) {
        int64_t mask = 0;
        if (get(g.rec, "outputs") && !outputs_mask(get(g.rec, "outputs"), &mask, why, true)) return false;
        if (g.tone) {
            if (get(g.rec, "freq_hz") && !below_nyquist(num(get(g.rec, "freq_hz"), 0), s_.out_rate, "its frequency", why))
                return false;
            return true;
        }
        const std::string kind = str(get(g.rec, "kind"));
        if (kKindFields.find(kind) == kKindFields.end()) {
            *why = "no kind \"" + kind + "\"";
            return false;
        }
        if (g.index > 5 && kind != "pass") {
            *why = "an input's row passes its input through only";
            return false;
        }
        const bool cycle = kind == "table" && lower(str(get(g.rec, "play"), "cycle")) == "cycle";
        if ((kind == "wave" || kind == "sweep" || cycle) && get(g.rec, "freq") &&
            !below_nyquist(num(get(g.rec, "freq"), 0), s_.out_rate, "its frequency", why))
            return false;
        if (kind == "sweep" && get(g.rec, "freq2") &&
            !below_nyquist(num(get(g.rec, "freq2"), 0), s_.out_rate, "its end frequency", why))
            return false;
        if (kind == "multitone") {
            size_t i, n;
            yyjson_val* t;
            yyjson_arr_foreach(get(g.rec, "tones"), i, n, t) {
                if (!below_nyquist(num(yyjson_arr_get(t, 0), 0), s_.out_rate, "a tone of its", why)) return false;
            }
        }
        return true;
    }

    // The fields a tone's or a source's member may hold: Table 200's, a source's by its kind.
    std::vector<std::string> signal_fields(const Signal& s) {
        if (s.tone) {
            std::vector<std::string> f = {"freq_hz", "dbfs", "outputs", "phase_deg", "on"};
            if (s.index == 0) f.push_back("lock_fft_bin");
            return f;
        }
        const std::string kind = str(get(s.rec, "kind"));
        std::vector<std::string> f = {"kind", "on", "outputs", "table", "file_left_out"};
        for (const char* k : kCommonSourceFields) f.push_back(k);
        auto it = kKindFields.find(kind);
        if (it != kKindFields.end())
            for (const char* k : it->second) f.push_back(k);
        if (const Variant* var = variant_of(kind)) f.push_back(var->key);
        if (kind == "pass") f.push_back("input");
        if (kind == "control") f.push_back("demod");
        return f;
    }

    void load_generator(yyjson_val* g) {
        unknown("generator", g, {"rows", "signals", "filters", "modulation", "passthrough", "fra_outputs"});
        unknown("generator", get(g, "passthrough"), {"margin_ms", "latency_ms", "gain_limit_db"}, "passthrough");
        int set = 0;
        // the rows first, so that the slots named are the rows (Table 203)
        if (yyjson_val* rows = get(g, "rows")) {
            Out o("generator_rows");
            jset_str(o.d, o.o, "action", "set");
            V list = yyjson_mut_arr(o.d);
            size_t i, n;
            yyjson_val* r;
            yyjson_arr_foreach(rows, i, n, r) {
                const std::string slot = row_slot(str(r));
                if (slot.empty()) {
                    skip("generator", "no row \"" + str(r) + "\"");
                    continue;
                }
                yyjson_mut_arr_append(list, yyjson_mut_strncpy(o.d, slot.data(), slot.size()));
            }
            jset_val(o.d, o.o, "rows", list);
            send(o.d, o.o);
            ++set;
        }
        // every tone and source the preset names, loaded off; started last, if asked
        std::vector<Signal> sig;
        yyjson_val* sigs = get(g, "signals");
        if (sigs && yyjson_is_obj(sigs)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
            yyjson_val *k, *rec;
            yyjson_obj_foreach(sigs, idx, mx, k, rec) {
                const std::string slot = row_slot(str(k));
                if (slot.empty() || slot == "fra" || !yyjson_is_obj(rec)) {
                    skip("generator", "no tone or source \"" + str(k) + "\"");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
                Signal s{slot, row_name(slot), rec, slot.rfind("tone", 0) == 0, slot.back() - '0',
                         flag(get(rec, "on"), false), true};
                std::string why;
                if (!check_signal(s, &why)) {
                    skip("generator", s.name + " skipped: " + why);
                    continue;
                }
                unknown("generator", rec, signal_fields(s), s.name);
                unknown("generator", get(rec, "table"), {"preset", "normalize", "rate_mode", "left_out"},
                        s.name + "'s table");
                Out o(s.tone ? "tone" : "source");
                tone_or_source_message(s, false, o.d, o.o);
                send(o.d, o.o);
                State st;
                const std::string msg = str(st((s.tone ? (s.index == 0 ? std::string("/tone/message")
                                                                       : "/tones/" + std::to_string(s.index - 1) + "/message")
                                                       : "/sources/" + std::to_string(s.index) + "/message")
                                                  .c_str()));
                if (msg.find("refused") != std::string::npos) {
                    skip("generator", s.name + " skipped: " + msg);
                    continue;
                }
                if (!s.tone && (get(rec, "burst_period") || get(rec, "burst_on"))) {
                    burst_message(s);  // kept while the source is off; they start with it (fix F)
                    State sb;
                    const std::string bmsg = str(sb(("/sources/" + std::to_string(s.index) + "/message").c_str()));
                    if (bmsg.find("bursts refused") != std::string::npos) skip("generator", s.name + ": " + bmsg);
                }
                yyjson_val* tb = get(rec, "table");
                if (!s.tone && str(get(rec, "kind")) == "table" && tb) {
                    if (get(tb, "preset")) {
                        std::string warn;
                        gw_unlock();
                        const std::string err = gen_table_load(s.index, "preset", str(get(tb, "preset")), 0,
                                                               str(get(tb, "rate_mode"), "resample"),
                                                               flag(get(tb, "normalize"), true), &warn);
                        gw_lock();
                        if (!err.empty()) skip("generator", s.name + "'s table " + str(get(tb, "preset")) + " not loaded: " + err);
                        if (!warn.empty()) note("generator", s.name + ": " + warn);
                    } else if (!(paths_ && get(get(paths_, "tables"), s.name.c_str()))) {
                        note("generator", s.name + "'s table (" + str(get(tb, "left_out"), "pasted or uploaded") +
                                              ") is not in the preset; to load it with a preset, save it as a file in the "
                                              "data folder and name it in the preset's paths section");
                    }
                }
                if (!s.tone && str(get(rec, "kind")) == "stream" && !(paths_ && get(get(paths_, "playback"), s.name.c_str())))
                    note("generator", s.name + " plays a file, which a preset names only in a paths section written by hand");
                sig.push_back(s);
                ++set;
            }
            twice_note("generator", twice, "a tone or source");
        }
        if (paths_) load_generator_paths(&set);
        if (yyjson_val* filters = get(g, "filters"); filters && yyjson_is_obj(filters)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
            yyjson_val *k, *blocks;
            yyjson_obj_foreach(filters, idx, mx, k, blocks) {
                const std::string slot = row_slot(str(k));
                if (slot.empty()) {
                    skip("generator", "no row \"" + str(k) + "\" for a filter");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
                Out o("genfilter");
                jset_str(o.d, o.o, "slot", slot);
                const bool any = blocks && yyjson_is_arr(blocks) && yyjson_arr_size(blocks) > 0;
                jset_str(o.d, o.o, "action", any ? "apply" : "off");
                if (any) jset_val(o.d, o.o, "blocks", jcopy_imm(o.d, blocks));
                send(o.d, o.o);
                State st;
                const std::string msg = str(at(st.root, ("/generator/filter_messages/" + slot).c_str()));
                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s filter: " + msg);
                else ++set;
            }
            twice_note("generator", twice, "a row's filter");
        }
        if (yyjson_val* mods = get(g, "modulation"); mods && yyjson_is_obj(mods)) {  // after the rows and signals
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
            yyjson_val *k, *mv;
            yyjson_obj_foreach(mods, idx, mx, k, mv) {
                const std::string slot = row_slot(str(k));
                if (slot.empty()) {
                    skip("generator", "no row \"" + str(k) + "\" for a modulation");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
                unknown("generator", mv, {"am", "angle"}, str(k) + "'s modulation");
                Out o("genmod");
                jset_str(o.d, o.o, "slot", slot);
                for (const char* part : {"am", "angle"}) {
                    yyjson_val* pv = get(mv, part);
                    if (!pv) continue;
                    V po = jcopy_imm(o.d, pv);
                    const std::string row = str(get(pv, "row"));
                    if (!row.empty()) {  // the modulating row, named as the row in the file
                        const std::string rs = row_slot(row);
                        jset_str(o.d, po, "row", rs.empty() ? row : rs);
                    }
                    jset_val(o.d, o.o, part, po);
                }
                send(o.d, o.o);
                State st;
                const std::string msg = str(at(st.root, ("/generator/modulation_messages/" + slot).c_str()));
                if (msg.find("refused") != std::string::npos) skip("generator", str(k) + "'s modulation: " + msg);
                else ++set;
            }
            twice_note("generator", twice, "a row's modulation");
        }
        if (yyjson_val* p = get(g, "passthrough")) {
            Out o("passthrough");
            keys(o.d, o.o, p, {"margin_ms", "latency_ms", "gain_limit_db"});
            send(o.d, o.o);
            ++set;
        }
        if (yyjson_val* fo = get(g, "fra_outputs")) load_fra_outputs(fo, "generator", &set);
        for (const Signal& s : sig) {
            if (!s.on) continue;
            if (!how_.start_outputs) {
                note("generator", s.name + " left off (Start the outputs as saved was not ticked)");
                continue;
            }
            Out o(s.tone ? "tone" : "source");
            tone_or_source_message(s, true, o.d, o.o);
            send(o.d, o.o);
        }
        done("generator", set);
    }
    void load_generator_paths(int* set) {
        if (yyjson_val* tables = get(paths_, "tables"); tables && yyjson_is_obj(tables)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
            yyjson_val *k, *t;
            yyjson_obj_foreach(tables, idx, mx, k, t) {
                const std::string slot = row_slot(str(k));
                if (slot.rfind("source", 0) != 0 || slot.back() > '5') {
                    skip("paths", "no source \"" + str(k) + "\" for a table");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
                unknown("paths", t, {"file", "channel", "rate_mode", "normalize"}, str(k) + "'s table");
                std::string warn;
                gw_unlock();
                const std::string err = gen_table_load(slot.back() - '0', "folder", str(get(t, "file")),
                                                       static_cast<int>(inum(get(t, "channel"), 1) - 1),
                                                       str(get(t, "rate_mode"), "resample"),
                                                       flag(get(t, "normalize"), true), &warn);
                gw_lock();
                if (!err.empty()) skip("paths", str(k) + "'s table " + str(get(t, "file")) + " not loaded: " + err);
                else ++*set;
                if (!warn.empty()) note("paths", str(k) + ": " + warn);
            }
            twice_note("paths", twice, "a source's table");
        }
        if (yyjson_val* play = get(paths_, "playback"); play && yyjson_is_obj(play)) {
            std::set<std::string> named;
            size_t twice = 0;
            size_t idx, mx;
            yyjson_val *k, *p;
            yyjson_obj_foreach(play, idx, mx, k, p) {
                const std::string slot = row_slot(str(k));
                if (slot.rfind("source", 0) != 0 || slot.back() > '5') {
                    skip("paths", "no source \"" + str(k) + "\" for a file played from disk");
                    continue;
                }
                if (!named.insert(slot).second) {
                    ++twice;
                    continue;
                }
                unknown("paths", p, {"file", "channel", "loop", "rate_mode", "stream_rate_mode"}, str(k) + "'s file");
                Out o("source");
                jset_int(o.d, o.o, "slot", slot.back() - '0');
                jset_str(o.d, o.o, "kind", "stream");
                jset_str(o.d, o.o, "stream_file", str(get(p, "file")));
                // the file's channel from 1, or "mix": the source message takes it as text ("2"), so a number is
                // written as one (preset_file_format.md)
                if (yyjson_val* ch = get(p, "channel")) {
                    if (whole(ch)) jset_str(o.d, o.o, "stream_channel", std::to_string(inum(ch, 1)));
                    else jset_str(o.d, o.o, "stream_channel", str(ch));
                }
                keys(o.d, o.o, p, {"stream_rate_mode"});
                if (get(p, "loop")) jset_bool(o.d, o.o, "stream_loop", flag(get(p, "loop"), false));
                if (get(p, "rate_mode")) jset_val(o.d, o.o, "stream_rate_mode", jcopy_imm(o.d, get(p, "rate_mode")));
                jset_bool(o.d, o.o, "stream_pair", false);
                send(o.d, o.o);
                ++*set;
            }
            twice_note("paths", twice, "a source's played file");
        }
    }
    void load_fra_outputs(yyjson_val* fo, const char* sec, int* set) {
        int64_t mask = 0;
        std::string why;
        // an empty list: no output ticked, the FRA's external mode (framework_plan.md, Section 176.8)
        const bool none = fo != nullptr && yyjson_is_arr(fo) && yyjson_arr_size(fo) == 0;
        if (!none && (!outputs_mask(fo, &mask, &why) || mask == 0)) {
            if (why.empty()) why = "the FRA's stimulus needs its outputs named";
            skip(sec, "the FRA's outputs skipped: " + why);
            return;
        }
        Out o("fra_outputs");
        jset_int(o.d, o.o, "mask", mask);
        send(o.d, o.o);
        ++*set;
    }

    // ---- the lock-in ----
    bool refused_lockin(const char* panel, std::string* msg) {
        State st;
        *msg = str(at(st.root, (std::string("/lockin/messages/") + panel).c_str()));
        return msg->find("refused") != std::string::npos;
    }
    void load_lockin(yyjson_val* x) {
        unknown("lockin", x, {"rate", "means", "stats_window", "demods", "plls", "fast", "ctl"});
        unknown_each("lockin", get(x, "demods"),
                     {"on", "input", "a", "b", "ref", "ref_index", "freq_hz", "harmonic", "phase_deg", "poles", "tau",
                      "periods", "ratio_to"},
                     "demodulator", kLockinDemods);
        unknown_each("lockin", get(x, "plls"), {"on", "channel", "f_start", "bandwidth", "lock_limit", "min_amplitude"},
                     "PLL", kLockinPlls);
        unknown_each("lockin", get(x, "fast"),
                     {"on", "input", "ref", "tone", "freq_hz", "harmonic", "phase_deg", "poles", "tau"},
                     "fast demodulator", kLockinFast);
        unknown("lockin", get(x, "ctl"),
                {"on", "demod", "quantity", "actuator", "tone", "setpoint", "kp", "ki", "out_min", "out_max", "slew"},
                "the controller");
        int set = 0;
        std::string msg, why;
        std::map<int, std::vector<int>> quiet;  // a tone that does not play -> the demodulators (from 1) on it
        // the items the lock-in has, one line for any past them (fix C)
        const size_t n_plls = items_kept("lockin", get(x, "plls"), kLockinPlls, "PLLs");
        const size_t n_demods = items_kept("lockin", get(x, "demods"), kLockinDemods, "demodulators");
        const size_t n_fast = items_kept("lockin", get(x, "fast"), kLockinFast, "fast demodulators");
        {
            Out o("lockin");
            keys(o.d, o.o, x, {"rate", "means"});
            jset_str(o.d, o.o, "action", "stats");
            if (get(x, "stats_window")) jset_val(o.d, o.o, "window", jcopy_imm(o.d, get(x, "stats_window")));
            send(o.d, o.o);
            ++set;
        }
        size_t i, n;
        yyjson_val* r;
        yyjson_arr_foreach(get(x, "plls"), i, n, r) {
            if (i >= n_plls) break;
            if (!r || yyjson_is_null(r)) continue;
            const std::string what = "PLL " + std::to_string(i + 1);
            // as it is: a field the file leaves out keeps its value, `on` among them (Section 86.9); an item off gets
            // its settings with its off action, which the gateway keeps for its next Set (Section 86.17)
            const State now;
            const bool on = flag(get(r, "on"), flag(now(("/lockin/plls/" + std::to_string(i) + "/on").c_str()), false));
            Out o("lockin");
            jset_int(o.d, o.o, "index", static_cast<int64_t>(i));
            V st = yyjson_mut_obj(o.d);
            int c = 0;
            if (get(r, "channel") && !index_of(get(r, "channel"), s_.in_ch, "its input", &c, &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (get(r, "f_start") && !below_nyquist(num(get(r, "f_start"), 0), s_.in_rate, "its start frequency", &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (get(r, "channel")) jset_int(o.d, st, "channel", c);
            keys(o.d, st, r, {"f_start", "bandwidth", "lock_limit", "min_amplitude"});
            jset_str(o.d, o.o, "action", on ? "pll_set" : "pll_off");
            jset_val(o.d, o.o, "settings", st);
            send(o.d, o.o);
            if (on && refused_lockin("pll", &msg)) skip("lockin", msg);
            else ++set;
        }
        yyjson_arr_foreach(get(x, "demods"), i, n, r) {
            if (i >= n_demods) break;
            if (!r || yyjson_is_null(r)) continue;
            const std::string what = "demodulator " + std::to_string(i + 1);
            // the demodulator as it is: a field the file leaves out keeps its value, `on` among them (Section 86.9)
            const State now;
            yyjson_val* cur = now(("/lockin/demods/" + std::to_string(i)).c_str());
            const bool on = flag(get(r, "on"), flag(get(cur, "on"), false));
            Out o("lockin");
            jset_int(o.d, o.o, "index", static_cast<int64_t>(i));
            V st = yyjson_mut_obj(o.d);
            keys(o.d, st, r, {"input", "ref", "freq_hz", "harmonic", "phase_deg", "poles", "tau", "periods"});
            int a = 0, b = 1;
            if (get(r, "a") && !index_of(get(r, "a"), s_.in_ch, "its input A", &a, &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (str(get(r, "input")) == "difference" && get(r, "b") && !index_of(get(r, "b"), s_.in_ch, "its input B", &b, &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (get(r, "a")) jset_int(o.d, st, "a", a);
            if (get(r, "b")) jset_int(o.d, st, "b", is_num(get(r, "b")) ? inum(get(r, "b"), 2) - 1 : 1);
            const std::string ref = str(get(r, "ref"), str(get(cur, "ref"), "oscillator").c_str());
            int ri = static_cast<int>(inum(get(cur, "ref_index"), 0));  // the gateway's numbering, from 0
            if (get(r, "ref_index")) {
                const int limit = ref == "pll" ? 2 : 4;
                if (ref != "oscillator" &&
                    !index_of(get(r, "ref_index"), limit, ref == "pll" ? "its PLL" : "its tone", &ri, &why)) {
                    skip("lockin", what + " skipped: " + why);
                    continue;
                }
                jset_int(o.d, st, "ref_index", ref == "oscillator" ? 0 : ri);
            }
            // the frequency it demodulates at, below half the input's rate (Table 202): the oscillator's, or the
            // Generator tone's as the Generator section left it, times the harmonic; a PLL's follows its input
            const double harmonic = num(get(r, "harmonic"), num(get(cur, "harmonic"), 1));
            double base = -1;
            std::string base_name;
            if (ref == "oscillator") {
                base = num(get(r, "freq_hz"), num(get(cur, "freq_hz"), 0));
                base_name = hz(base);
            } else if (ref == "generator" && ri >= 0 && ri < 4) {
                yyjson_val* tone = ri == 0 ? now("/tone") : now(("/tones/" + std::to_string(ri - 1)).c_str());
                base = num(get(tone, "freq_hz"), -1);  // the frequency it plays
                base_name = "Tone " + std::to_string(ri + 1) + "'s " + hz(base);
            }
            if (base >= 0 && !below_nyquist(base * harmonic, s_.in_rate, "harmonic " + fmt("%g", harmonic) + " of " +
                                                                             base_name + ",",
                                             &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            yyjson_val* rt = get(r, "ratio_to");
            if (rt && !yyjson_is_null(rt)) {
                int t = 0;
                if (!index_of(rt, 8, "its ratio's demodulator", &t, &why)) {
                    skip("lockin", what + " skipped: " + why);
                    continue;
                }
                jset_int(o.d, st, "ratio_to", t);
            } else if (rt) {
                jset_int(o.d, st, "ratio_to", -1);
            }
            // a demodulator off gets its settings with its off action, which the gateway keeps for its next Set
            jset_str(o.d, o.o, "action", on ? "set" : "off");
            jset_val(o.d, o.o, "settings", st);
            send(o.d, o.o);
            if (!on) {
                ++set;
                continue;
            }
            if (refused_lockin("demod", &msg)) skip("lockin", msg);
            else ++set;
            if (ref == "generator") {  // its tone (ri, as above, the file's or the demodulator's own)
                const State after;
                const char* path = ri == 0 ? "/tone/on" : nullptr;
                const bool plays = path ? flag(after(path), false)
                                        : flag(at(after.root, ("/tones/" + std::to_string(ri - 1) + "/on").c_str()), false);
                if (!plays) quiet[ri].push_back(static_cast<int>(i) + 1);
            }
        }
        // one note per tone a demodulator takes as its reference and that does not play (Table 195)
        for (const auto& q : quiet) {
            std::string list;
            for (size_t k = 0; k < q.second.size(); ++k)
                list += (k == 0 ? "" : k + 1 == q.second.size() ? " and " : ", ") + std::to_string(q.second[k]);
            note("lockin", std::string(q.second.size() == 1 ? "demodulator " : "demodulators ") + list +
                               (q.second.size() == 1 ? " uses" : " use") + " Tone " + std::to_string(q.first + 1) +
                               ", which does not play");
        }
        yyjson_arr_foreach(get(x, "fast"), i, n, r) {
            if (i >= n_fast) break;
            if (!r || yyjson_is_null(r)) continue;
            const std::string what = "fast demodulator " + std::to_string(i + 1);
            const State now;
            const bool on = flag(get(r, "on"), flag(now(("/lockin/fast/" + std::to_string(i) + "/on").c_str()), false));
            Out o("lockin");
            jset_int(o.d, o.o, "index", static_cast<int64_t>(i));
            V st = yyjson_mut_obj(o.d);
            int c = 0, t = 0;
            if (get(r, "input") && !index_of(get(r, "input"), s_.in_ch, "its input", &c, &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (get(r, "tone") && !index_of(get(r, "tone"), 4, "its tone", &t, &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (str(get(r, "ref")) == "oscillator" &&
                !below_nyquist(num(get(r, "freq_hz"), 0) * num(get(r, "harmonic"), 1), s_.in_rate, "its frequency", &why)) {
                skip("lockin", what + " skipped: " + why);
                continue;
            }
            if (get(r, "input")) jset_int(o.d, st, "input", c);
            if (get(r, "tone")) jset_int(o.d, st, "tone", t);
            keys(o.d, st, r, {"ref", "freq_hz", "harmonic", "phase_deg", "poles", "tau"});
            jset_str(o.d, o.o, "action", on ? "fast_set" : "fast_off");
            jset_val(o.d, o.o, "settings", st);
            send(o.d, o.o);
            if (on && refused_lockin("fast", &msg)) skip("lockin", msg);
            else ++set;
        }
        if (yyjson_val* c = get(x, "ctl"); c && yyjson_is_obj(c)) {
            const State now;
            const bool on = flag(get(c, "on"), flag(now("/lockin/ctl/on"), false));
            Out o("lockin");
            V st = yyjson_mut_obj(o.d);
            int dm = 0, t = 0;
            if ((get(c, "demod") && !index_of(get(c, "demod"), 2, "its fast demodulator", &dm, &why)) ||
                (get(c, "tone") && !index_of(get(c, "tone"), 4, "its tone", &t, &why))) {
                skip("lockin", "the controller skipped: " + why);
            } else {
                if (get(c, "demod")) jset_int(o.d, st, "demod", dm);
                if (get(c, "tone")) jset_int(o.d, st, "tone", t);
                keys(o.d, st, c, {"quantity", "actuator", "setpoint", "kp", "ki", "out_min", "out_max", "slew"});
                jset_str(o.d, o.o, "action", on ? "ctl_set" : "ctl_off");
                jset_val(o.d, o.o, "settings", st);
                send(o.d, o.o);
                if (on && refused_lockin("ctl", &msg)) skip("lockin", msg);
                else ++set;
            }
        }
        done("lockin", set);
    }

    // ---- the meters ----
    V meter_back(D d, yyjson_val* p, bool panel, bool* ok, std::string* why) {
        V o = yyjson_mut_obj(d);
        keys(d, o, p, {"reading", "unit", "weighting", "time"});
        if (panel) keys(d, o, p, {"digits", "history"});
        int c = 0;
        *ok = !get(p, "channel") || index_of(get(p, "channel"), s_.in_ch, "its input", &c, why);
        jset_int(d, o, "ch", c);
        return o;
    }
    void load_meters(yyjson_val* x) {
        unknown("meters", x, {"interval_s", "peaks", "harmonics", "panels", "trend", "histogram"});
        unknown("meters", get(x, "harmonics"), {"on", "tone", "window"}, "harmonics");
        unknown_each("meters", get(x, "panels"), {"reading", "channel", "unit", "digits", "history", "weighting", "time"},
                     "panel");
        unknown_each("meters", get(x, "trend"), {"reading", "channel", "unit", "weighting", "time"}, "trend trace");
        unknown("meters", get(x, "histogram"), {"bins", "lo", "hi", "window_s"}, "histogram");
        int set = 0;
        std::string why;
        if (yyjson_val* iv = get(x, "interval_s")) {
            Out o("meters");
            jset_val(o.d, o.o, "interval_s", jcopy_imm(o.d, iv));
            send(o.d, o.o);
            ++set;
        }
        if (yyjson_val* pk = get(x, "peaks")) {  // samples, parabola or oversample (plan Section 155.11)
            const std::string v = yyjson_is_str(pk) ? yyjson_get_str(pk) : "";
            if (v == "samples" || v == "parabola" || v == "oversample") {
                Out o("meters");
                jset_str(o.d, o.o, "peaks", v);
                send(o.d, o.o);
                ++set;
            } else {
                skip("meters", "peaks skipped: not samples, parabola or oversample");
            }
        }
        yyjson_val* h = get(x, "harmonics");
        int tone = 0;
        if (h && get(h, "tone") && !index_of(get(h, "tone"), 4, "the fit's tone", &tone, &why)) {
            skip("meters", "the harmonic fit skipped: " + why);
            h = nullptr;
        }
        if (get(x, "panels") || get(x, "trend") || h) {
            State st;
            Out o("meters");
            V layout = yyjson_mut_obj(o.d);
            size_t i, n;
            yyjson_val* p;
            if (get(x, "panels")) {
                V panels = yyjson_mut_arr(o.d);
                yyjson_arr_foreach(get(x, "panels"), i, n, p) {
                    bool ok = true;
                    V b = meter_back(o.d, p, true, &ok, &why);
                    if (ok) yyjson_mut_arr_append(panels, b);
                    else skip("meters", "a panel of " + str(get(p, "reading")) + " skipped: " + why);
                }
                jset_val(o.d, layout, "panels", panels);
            }
            if (get(x, "trend")) {
                V trend = yyjson_mut_obj(o.d);
                // the trend's span is the view's (Table 201): the span shown now stays
                jset_num(o.d, trend, "span", num(st("/meters_layout/trend/span"), 60));
                V traces = yyjson_mut_arr(o.d);
                yyjson_arr_foreach(get(x, "trend"), i, n, p) {
                    bool ok = true;
                    V b = meter_back(o.d, p, false, &ok, &why);
                    if (ok) yyjson_mut_arr_append(traces, b);
                    else skip("meters", "a trend trace of " + str(get(p, "reading")) + " skipped: " + why);
                }
                jset_val(o.d, trend, "traces", traces);
                jset_val(o.d, layout, "trend", trend);
            }
            if (h) {
                V hb = yyjson_mut_obj(o.d);
                keys(o.d, hb, h, {"on", "window"});
                jset_int(o.d, hb, "tone", tone);
                jset_val(o.d, layout, "harmonics", hb);
            }
            jset_val(o.d, o.o, "layout", layout);
            send(o.d, o.o);
            ++set;
            if (h) {  // the fit itself, as a page with that box ticked asks for it
                Out f("meters");
                V hv = yyjson_mut_obj(f.d);
                keys(f.d, hv, h, {"on", "window"});
                jset_int(f.d, hv, "tone", tone);
                jset_val(f.d, f.o, "harmonics", hv);
                send(f.d, f.o);
            }
        }
        if (yyjson_val* hg = get(x, "histogram")) {
            State st;
            Out o("histogram");
            keys(o.d, o.o, hg, {"bins", "lo", "hi", "window_s"});
            jset_bool(o.d, o.o, "hold", false);
            jset_num(o.d, o.o, "seq", num(st("/histogram/seq"), 0) + 1);
            send(o.d, o.o);
            State after;
            if (!str(after("/histogram/message")).empty() &&
                str(after("/histogram/message")).find("refused") != std::string::npos)
                skip("meters", "the histogram: " + str(after("/histogram/message")));
            else ++set;
        }
        done("meters", set);
    }

    // ---- the FRA, the sweeps, the impedance ----
    void load_fra(yyjson_val* x) {
        unknown("fra", x, {"method", "excitation", "outputs", "response", "reference", "normalize", "low_hz", "high_hz",
                           "points", "level_dbfs", "level", "settle_ms", "dwell_ms", "sweep_s", "order", "repeats",
                           "trigger_level", "timeout_s", "tail_s", "excite_below_oct", "excite_above_oct", "align_s",
                           "filtered", "gate", "sti", "refine", "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});
        unknown("fra", get(x, "gate"), {"start_ms", "end_ms", "taper_ms", "at_peak"}, "gate");
        unknown("fra", get(x, "auto_level"),
                {"on", "hold", "target_dbfs", "band_db", "ceiling_dbfs", "other_ceiling_dbfs", "start_dbfs", "tries"},
                "auto_level");
        unknown("fra", get(x, "refine"), {"on", "threshold_db", "finest", "k", "cap", "phase", "phase_deg", "trend"},
                "refine");
        unknown("fra", get(x, "fit"),
                {"mode", "poles", "zeros", "test", "k", "s0", "weights", "floor", "delay_mode", "delay", "stable"},
                "fit");
        int set = 0;
        if (yyjson_val* t = get(x, "sti")) load_fra_sti(t, &set);
        std::string why;
        Out o("fra");
        jset_str(o.d, o.o, "action", "settings");
        V st = yyjson_mut_obj(o.d);
        keys(o.d, st, x, {"method", "normalize", "low_hz", "high_hz", "points", "level_dbfs", "level", "settle_ms",
                          "dwell_ms", "sweep_s", "order", "repeats", "trigger_level", "timeout_s", "tail_s",
                          "excite_below_oct", "excite_above_oct", "align_s", "filtered", "gate", "refine",
                          "auto_level", "fit", "delay_ms", "hits", "tau_w_s"});
        if (yyjson_val* ex = get(x, "excitation")) {
            int64_t code = -1;
            for (int k = 0; k < 7; ++k)
                if (lower(str(ex)) == kExcitations[k]) code = k;
            if (code < 0) note("fra", "no excitation \"" + str(ex) + "\"; the one set stays");
            else jset_int(o.d, st, "excitation", code);
        }
        int c = 0;
        if (get(x, "response")) {
            if (!index_of(get(x, "response"), s_.in_ch, "the response input", &c, &why)) {
                skip("fra", "the FRA's settings skipped: " + why);
                done("fra", set);
                return;
            }
            jset_int(o.d, st, "response", c);
        }
        if (yyjson_val* rf = get(x, "reference")) {
            if (yyjson_is_null(rf)) {
                jset_str(o.d, st, "mode", "single");
            } else if (!index_of(rf, s_.in_ch, "the reference input", &c, &why)) {
                skip("fra", "the FRA's settings skipped: " + why);
                done("fra", set);
                return;
            } else {
                jset_str(o.d, st, "mode", "pair");
                jset_int(o.d, st, "reference", c);
            }
        }
        if (get(x, "high_hz") && !below_nyquist(num(get(x, "high_hz"), 0), s_.out_rate, "the highest frequency", &why))
            note("fra", why + "; a run will be refused until the rate allows it");
        jset_val(o.d, o.o, "settings", st);
        send(o.d, o.o);
        ++set;
        if (yyjson_val* fo = get(x, "outputs")) load_fra_outputs(fo, "fra", &set);
        done("fra", set);
    }
    // The STI's levels settings within the FRA's section (plan Section 106.10), as one "sti" settings message. A value
    // the gateway refuses is reported and the rest are set; a recording's name is a file, picked in the Levels dialog.
    void load_fra_sti(yyjson_val* t, int* set) {
        if (!yyjson_is_obj(t)) {
            skip("fra", "the STI's levels skipped: the field \"sti\" is not an object");
            return;
        }
        unknown("fra", t, {"measure_s", "speech", "noise"}, "sti");
        unknown("fra", get(t, "speech"), {"source", "dba", "typed_db"}, "sti.speech");
        unknown("fra", get(t, "noise"), {"source", "typed_db", "file_channel", "file"}, "sti.noise");
        if (get(get(t, "noise"), "file"))
            note("fra",
                 "the STI's noise recording is a file, which a preset does not set; pick it in the Levels dialog");
        Out o("sti");
        jset_str(o.d, o.o, "action", "settings");
        keys(o.d, o.o, t, {"measure_s"});
        if (yyjson_val* sp = get(t, "speech"); sp && yyjson_is_obj(sp)) {
            V p = yyjson_mut_obj(o.d);
            keys(o.d, p, sp, {"source", "dba", "typed_db"});
            jset_val(o.d, o.o, "speech", p);
        }
        if (yyjson_val* np = get(t, "noise"); np && yyjson_is_obj(np)) {
            V p = yyjson_mut_obj(o.d);
            keys(o.d, p, np, {"source", "typed_db", "file_channel"});
            jset_val(o.d, o.o, "noise", p);
        }
        send(o.d, o.o);
        if (!sti_levels_message().empty())
            skip("fra", "the STI's levels: " + sti_levels_message() + "; the others were set");
        ++*set;
    }
    void load_sweeps(yyjson_val* x) {
        unknown("sweeps", x, {"stimulus", "outputs", "response", "reference", "input", "levels", "freqs", "order",
                              "settle_ms", "dwell_ms", "window", "harmonics", "thdn_target_pct", "stops", "refine",
                              "auto_level"});
        unknown("sweeps", get(x, "auto_level"),
                {"on", "hold", "target_dbfs", "band_db", "ceiling_dbfs", "other_ceiling_dbfs", "start_dbfs", "tries"},
                "auto_level");
        unknown("sweeps", get(x, "refine"),
                {"on", "threshold_db", "finest", "k", "cap", "phase", "phase_deg", "trend", "quantity"}, "refine");
        unknown("sweeps", get(x, "levels"), {"start_dbfs", "stop_dbfs", "step_db"}, "levels");
        unknown("sweeps", get(x, "freqs"), {"mode", "start_hz", "stop_hz", "per_decade"}, "freqs");
        unknown("sweeps", get(x, "stops"), {"load_ohm", "thdn_db", "compression_db", "max_vrms", "max_w"}, "stops");
        std::string why;
        Out o("sweep");
        jset_str(o.d, o.o, "action", "settings");
        V st = yyjson_mut_obj(o.d);
        keys(o.d, st, x, {"stimulus", "input", "levels", "freqs", "order", "settle_ms", "dwell_ms", "window", "harmonics",
                          "thdn_target_pct", "stops", "refine", "auto_level"});
        int c = 0;
        if (get(x, "response")) {
            if (!index_of(get(x, "response"), s_.in_ch, "the response input", &c, &why)) {
                skip("sweeps", "the sweeps' settings skipped: " + why);
                return;
            }
            jset_int(o.d, st, "response", c);
        }
        if (yyjson_val* rf = get(x, "reference")) {
            if (yyjson_is_null(rf)) {
                jset_null(o.d, st, "reference");
            } else if (!index_of(rf, s_.in_ch, "the reference input", &c, &why)) {
                skip("sweeps", "the sweeps' settings skipped: " + why);
                return;
            } else {
                jset_int(o.d, st, "reference", c);
            }
        }
        if (get(x, "outputs")) {
            int64_t mask = 0;
            if (!outputs_mask(get(x, "outputs"), &mask, &why) || mask == 0) {
                skip("sweeps", "the sweeps' settings skipped: " + (why.empty() ? std::string("name the outputs") : why));
                return;
            }
            jset_int(o.d, st, "outputs", mask);
        }
        const bool two = str(get(x, "stimulus"), "tone") != "tone";
        for (const char* k : {"start_hz", "stop_hz"}) {
            yyjson_val* f = at(get(x, "freqs"), (std::string("/") + k).c_str());
            if (f && !below_nyquist(num(f, 0), s_.out_rate, "a frequency of the sweep", &why, two ? 0.49 : 0.5))
                note("sweeps", why + "; a run will be refused until the rate allows it");
        }
        jset_val(o.d, o.o, "settings", st);
        send(o.d, o.o);
        done("sweeps", 1);
    }
    // Every item of the sections loaded that names an input the active list leaves out (framework_plan.md, Section
    // 145.13): set as the preset has it, marked "(not active)" where its page chooses it, and named in the report.
    void note_inactive() {
        const State st;
        yyjson_val* act = st("/active/inputs");
        if (!act || !yyjson_is_arr(act)) return;
        std::set<int64_t> on;
        size_t i, n;
        yyjson_val* v;
        yyjson_arr_foreach(act, i, n, v) { on.insert(inum(v, 0)); }
        auto check = [&](const char* sec, std::vector<std::pair<std::string, yyjson_val*>> items) {
            if (!section(sec)) return;
            std::string said;
            for (const auto& [what, x] : items) {
                if (!x || !is_num(x)) continue;
                const int64_t c = inum(x, -1) + 1;
                if (c >= 1 && !on.count(c)) said += (said.empty() ? "" : ", ") + what + " input " + std::to_string(c);
            }
            if (!said.empty())
                note(sec, said + ": not active; set as the preset has it, and marked (not active) where it is chosen");
        };
        check("scope", {{"the trigger's", st("/scope/channel")}});
        check("spectrogram", {{"the spectrogram's", st("/spectrogram/channel")}});
        if (str(st("/spectrum/cross"), "off") != "off")
            check("spectrum", {{"the cross pair's first", st("/spectrum/pair/0")},
                               {"the cross pair's second", st("/spectrum/pair/1")}});
        std::vector<std::pair<std::string, yyjson_val*>> lk;
        int k = 0;
        yyjson_arr_foreach(st("/lockin/demods"), i, n, v) {
            ++k;
            if (!yyjson_is_true(get(v, "on"))) continue;
            lk.push_back({"demodulator " + std::to_string(k) + "'s", get(v, "a")});
            if (str(get(v, "input")) == "difference")
                lk.push_back({"demodulator " + std::to_string(k) + "'s B", get(v, "b")});
        }
        k = 0;
        yyjson_arr_foreach(st("/lockin/plls"), i, n, v) {
            ++k;
            if (yyjson_is_true(get(v, "on"))) lk.push_back({"PLL " + std::to_string(k) + "'s", get(v, "channel")});
        }
        k = 0;
        yyjson_arr_foreach(st("/lockin/fast"), i, n, v) {
            ++k;
            if (yyjson_is_true(get(v, "on")))
                lk.push_back({"fast demodulator " + std::to_string(k) + "'s", get(v, "input")});
        }
        check("lockin", lk);
        std::vector<std::pair<std::string, yyjson_val*>> mt;
        k = 0;
        yyjson_arr_foreach(st("/meters_layout/panels"), i, n, v) {
            mt.push_back({"meter " + std::to_string(++k) + "'s", get(v, "ch")});
        }
        k = 0;
        yyjson_arr_foreach(st("/meters_layout/trend/traces"), i, n, v) {
            mt.push_back({"trace " + std::to_string(++k) + "'s", get(v, "ch")});
        }
        check("meters", mt);
        check("fra", {{"the response", st("/fra_settings/response")},
                      {"the reference", st("/fra_settings/reference")}});
        check("sweeps", {{"the response", st("/sweep_settings/response")},
                         {"the reference", st("/sweep_settings/reference")}});
        check("impedance", {{"U1's", st("/impedance/cfg/u1")}, {"U2's", st("/impedance/cfg/u2")}});
    }
    // Each direction's active channels (framework_plan.md, Section 145.13): set for the device open, when it is the
    // device the preset names.
    void load_active(yyjson_val* a) {
        for (const char* dir : {"input", "output"}) {
            yyjson_val* want = get(a, dir);
            yyjson_val* list = want && yyjson_is_obj(want) ? get(want, "active") : nullptr;
            if (!list) continue;
            const bool in = std::strcmp(dir, "input") == 0;
            const State st;
            yyjson_val* cur = st(in ? "/input" : "/output");
            const std::string open =
                cur ? (on_asio(cur) ? str(get(cur, "device_id")).substr(5) : str(get(cur, "device"))) : "";
            std::string how;
            std::vector<std::string> others;
            if (open.empty() || preset_match_device(str(get(want, "name")), {open}, &how, &others) != 0) {
                skip("audio_interface", std::string("the ") + dir + "'s active channels: its device is not open");
                continue;
            }
            if (!correlation_load_active(in, list)) {
                skip("audio_interface", std::string("the ") + dir + "'s active channels: a list of channels from 1");
                continue;
            }
            std::string chs;
            size_t i, n;
            yyjson_val* v;
            yyjson_arr_foreach(list, i, n, v) { chs += (chs.empty() ? "" : ", ") + std::to_string(inum(v, 0)); }
            add("audio_interface", "set", std::string("Audio interface: the ") + dir + "'s active channels " +
                                              (chs.empty() ? std::string("none") : chs));
        }
    }
    // The correlation page's settings (framework_plan.md, Section 145): merged as a page's, a field refused named.
    void load_correlation(yyjson_val* x) {
        unknown("correlation", x, {"nfft", "estimator", "overlap", "average", "length_by", "count", "seconds",
                                   "reject_overload", "remove_mean", "offset", "entries"});
        std::vector<std::string> refused;
        correlation_load_settings(x, &refused);
        for (const std::string& r : refused) note("correlation", "the field " + r + " was refused and kept as it was");
        done("correlation", 1);
    }
    void load_impedance(yyjson_val* x) {
        int set = 0;
        std::string why;
        if (paths_ && get(paths_, "impedance_set")) {  // before the settings, which a set's own would override
            Out o("impedance");
            jset_str(o.d, o.o, "action", "set_load");
            jset_str(o.d, o.o, "name", str(get(paths_, "impedance_set")));
            jset_bool(o.d, o.o, "keep_thru", false);
            send(o.d, o.o);
            add("paths", "set", "Paths: the impedance set " + str(get(paths_, "impedance_set")) + " asked for");
        }
        if (!x) return;
        unknown("impedance", x, {"mode", "u1", "u2", "input_type", "input_ohm", "outputs", "dbfs", "r", "low_hz",
                                 "high_hz", "points",
                                 "settle_ms", "dwell_ms", "std", "skip", "interp", "spot_hz", "spot_tau", "ts",
                                 "auto_level"});
        unknown("impedance", get(x, "auto_level"),
                {"on", "hold", "target_dbfs", "band_db", "ceiling_dbfs", "other_ceiling_dbfs", "start_dbfs", "tries"},
                "auto_level");
        unknown("impedance", get(x, "ts"),
                {"method", "fit_mode", "re_ohm", "diameter_mm", "sd_cm2", "added_mass_g", "box_volume_l"}, "ts");
        Out o("impedance");
        jset_str(o.d, o.o, "action", "settings");
        keys(o.d, o.o, x, {"mode", "input_type", "input_ohm", "dbfs", "r", "low_hz", "high_hz", "points", "settle_ms",
                           "dwell_ms", "std",
                           "skip", "interp", "spot_hz", "spot_tau", "auto_level"});
        for (const char* k : {"u1", "u2"}) {
            int c = 0;
            if (!get(x, k)) continue;
            if (!index_of(get(x, k), s_.in_ch, k, &c, &why)) {
                skip("impedance", "the impedance's settings skipped: " + why);
                return;
            }
            jset_int(o.d, o.o, k, c);
        }
        if (get(x, "outputs")) {
            int64_t mask = 0;
            if (!outputs_mask(get(x, "outputs"), &mask, &why) || mask == 0) {
                skip("impedance", "the impedance's settings skipped: " + (why.empty() ? std::string("name the outputs") : why));
                return;
            }
            jset_int(o.d, o.o, "outputs", mask);
        }
        for (const char* k : {"high_hz", "spot_hz"})
            if (get(x, k) && !below_nyquist(num(get(x, k), 0), s_.out_rate, k, &why))
                note("impedance", why + "; a measurement will be refused until the rate allows it");
        send(o.d, o.o);
        ++set;
        if (yyjson_val* ts = get(x, "ts"); ts && yyjson_is_obj(ts)) {
            Out t("impedance_ts");
            jset_str(t.d, t.o, "action", "settings");
            keys(t.d, t.o, ts, {"method", "fit_mode", "re_ohm", "diameter_mm", "sd_cm2", "added_mass_g", "box_volume_l"});
            send(t.d, t.o);
            ++set;
        }
        done("impedance", set);
    }
};

// ---- the part's state, its page message and its routes -------------------------------------------------------------

GwReply g_reply;
std::string g_level = "ok";
bool g_loading = false;
int g_loading_page = 0;  // the page whose request the load in progress is (framework_plan.md, Section 50.9)

std::string presets_dir() { return path_join(record_folder(), "presets"); }

// The largest preset file the gateway reads, the user's choice (framework_plan.md, Section 147.5, fix D): a larger one
// is left out of the list and refused, so that no file of gigabytes in the folder is read whole.
constexpr uint64_t kMaxPresetBytes = uint64_t{16} << 20;

// A preset file's text; false, with *too_big set, for a file larger than kMaxPresetBytes, which is not read.
bool read_preset_file(const std::string& path, std::string* text, bool* too_big) {
    *too_big = false;
    std::error_code ec;
    const uint64_t n = fs::file_size(fs_path(path), ec);
    if (ec) return false;
    if (n > kMaxPresetBytes) {
        *too_big = true;
        return false;
    }
    if (!read_file(path, text)) return false;
    *too_big = text->size() > kMaxPresetBytes;  // a file that grew after it was measured
    return !*too_big;
}

// A file of the presets' list by its path in the data folder: "presets/NAME.json" or "snapshots/NAME/preset.json";
// "" for any other.
std::string local_path(const std::string& rel) {
    auto ok_name = [](const std::string& n, bool spaces) {
        if (n.empty() || n.size() > 120 || n == "." || n == "..") return false;
        for (char c : n)
            if (!(std::isalnum(static_cast<unsigned char>(c)) || c == '.' || c == '-' || c == '_' || (spaces && c == ' ')))
                return false;
        return true;
    };
    if (rel.rfind("presets/", 0) == 0 && rel.size() > 13 && rel.compare(rel.size() - 5, 5, ".json") == 0) {
        const std::string n = rel.substr(8, rel.size() - 13);
        return ok_name(n, true) ? path_join(presets_dir(), n + ".json") : "";
    }
    if (rel.rfind("snapshots/", 0) == 0 && rel.size() > 22 && rel.compare(rel.size() - 12, 12, "/preset.json") == 0) {
        const std::string n = rel.substr(10, rel.size() - 22);
        return ok_name(n, false) ? path_join(path_join(path_join(record_folder(), "snapshots"), n), "preset.json") : "";
    }
    return "";
}

void say(const std::string& text, const std::string& level) {
    g_reply = text;
    g_level = level;
    G->state_dirty = true;
}

std::string list_json() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_val* items = yyjson_mut_arr(d);
    struct Item {
        std::string rel, name, note, saved, program, source;
        size_t bytes = 0;
        std::vector<std::string> sections;
    };
    std::vector<Item> found;
    auto read_one = [&](const fs::path& p, const std::string& rel, const std::string& source) {
        std::string text;
        bool too_big = false;
        if (!read_preset_file(fs_text(p), &text, &too_big)) return;  // left out, as a file that is not JSON (fix D)
        yyjson_doc* fd = preset_parse(text);
        yyjson_val* r = fd ? yyjson_doc_get_root(fd) : nullptr;
        if (r && str(get(r, "format")) == kFormat) {
            Item it{rel, str(get(r, "name")), str(get(r, "note")), str(get(r, "saved_utc")), str(get(r, "program")), source,
                    text.size(), {}};
            size_t idx, mx;
            yyjson_val *k, *v;
            yyjson_obj_foreach(get(r, "sections"), idx, mx, k, v) { it.sections.push_back(str(k)); }
            (void)v;
            found.push_back(it);
        }
        if (fd) yyjson_doc_free(fd);
    };
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(presets_dir()), ec), end; !ec && it != end; it.increment(ec)) {
        const fs::path p = it->path();
        if (p.extension() == ".json" && it->is_regular_file(ec)) read_one(p, "presets/" + fs_text(p.filename()), "preset");
    }
    for (fs::directory_iterator it(fs_path(path_join(record_folder(), "snapshots")), ec), end; !ec && it != end;
         it.increment(ec)) {
        const fs::path p = it->path() / "preset.json";
        if (it->is_directory(ec) && fs::is_regular_file(p, ec))
            read_one(p, "snapshots/" + fs_text(it->path().filename()) + "/preset.json", "snapshot");
    }
    std::sort(found.begin(), found.end(), [](const Item& a, const Item& b) { return a.saved > b.saved; });
    for (const Item& it : found) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "file", it.rel);
        jset_str(d, e, "name", it.name);
        jset_str(d, e, "note", it.note);
        jset_str(d, e, "saved_utc", it.saved);
        jset_str(d, e, "program", it.program);
        jset_str(d, e, "source", it.source);
        jset_int(d, e, "bytes", static_cast<int64_t>(it.bytes));
        yyjson_mut_val* s = yyjson_mut_arr(d);
        for (const std::string& k : it.sections) yyjson_mut_arr_append(s, yyjson_mut_strncpy(d, k.data(), k.size()));
        jset_val(d, e, "sections", s);
        yyjson_mut_arr_append(items, e);
    }
    jset_val(d, o, "items", items);
    jset_str(d, o, "folder", presets_dir());
    const std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    return text;
}

int r_presets(mg_connection* conn, void*) {
    gw_lock();
    const std::string text = list_json();
    gw_unlock();
    http_send(conn, 200, "application/json", text, "Cache-Control: no-store\r\n");
    return 200;
}

int r_current(mg_connection* conn, void*) {
    gw_lock();
    const std::string name = "preset-" + utc_now("%Y%m%d-%H%M%S");
    const std::string text = preset_text(name, "");
    gw_unlock();
    const std::string hdr = "Content-Disposition: attachment; filename=\"" + name + ".json\"\r\nCache-Control: no-store\r\n";
    http_send(conn, 200, "application/json", text, hdr.c_str());
    return 200;
}

int r_file(mg_connection* conn, void*) {
    const mg_request_info* ri = mg_get_request_info(conn);
    const std::string uri = ri && ri->local_uri ? ri->local_uri : "";
    const std::string prefix = "/api/preset/file/";
    std::string rel = uri.size() > prefix.size() ? uri.substr(prefix.size()) : "";
    gw_lock();
    const std::string path = local_path(rel);
    gw_unlock();
    std::string text;
    bool too_big = false;
    if (path.empty() || !read_preset_file(path, &text, &too_big)) {
        http_send(conn, 404, "text/plain; charset=utf-8",
                  too_big ? rel + " is larger than 16 MiB, the most a preset may be"
                          : "no preset " + rel + " in the data folder");
        return 404;
    }
    const std::string base = rel.substr(rel.find_last_of('/') + 1);
    const std::string hdr = "Content-Disposition: attachment; filename=\"" + base + "\"\r\nCache-Control: no-store\r\n";
    http_send(conn, 200, "application/json", text, hdr.c_str());
    return 200;
}

void send_report(int page, const std::string& name, const std::vector<PresetLine>& lines) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "preset_report");
    jset_str(d, o, "name", name);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    int skipped = 0, notes = 0;
    for (const PresetLine& l : lines) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "section", l.section);
        jset_str(d, e, "kind", l.kind);
        jset_str(d, e, "text", l.text);
        yyjson_mut_arr_append(a, e);
        skipped += l.kind == "skipped";
        notes += l.kind == "note";
    }
    jset_val(d, o, "lines", a);
    jset_int(d, o, "skipped", skipped);
    jset_int(d, o, "notes", notes);
    const std::string text = json_text(d, o);
    yyjson_mut_doc_free(d);
    send_page(page, text, false);
}

void start_load(yyjson_doc* doc, const PresetLoad& how) {
    yyjson_val* root = yyjson_doc_get_root(doc);
    if (str(get(root, "format")) != kFormat) {
        say("Not loaded: the file is not a preset (its format is not " + std::string(kFormat) + ").", "error");
        yyjson_doc_free(doc);
        return;
    }
    if (g_loading) {
        say("A preset is loading; wait until it ends.", "error");
        yyjson_doc_free(doc);
        return;
    }
    g_loading = true;
    g_loading_page = how.page;
    say("Loading " + how.name + "…", "ok");
    std::shared_ptr<yyjson_doc> keep(doc, yyjson_doc_free);
    gw_spawn([keep, how]() {
        // fix E (framework_plan.md, Section 147.5): a load that throws ends as a load that was refused, so that
        // g_loading is cleared and the next load is taken; what it set before the error stays set
        auto stopped = [&how](const std::string& what) {
            if (!gw_lock_held()) gw_lock();
            g_loading = false;
            say("Not loaded: " + how.name + " stopped on an error (" + what + "); what it set before stays.",
                "error");
            gw_log("preset \"%s\": stopped on an error: %s", how.name.c_str(), what.c_str());
        };
        try {
            yyjson_val* r = yyjson_doc_get_root(keep.get());
            std::vector<PresetLine> lines;
            if (inum(get(r, "version"), 1) > kVersion)
                lines.push_back({"Preset", "note",
                                 "Preset: made by a newer program (version " +
                                     std::to_string(inum(get(r, "version"), 1)) +
                                     "); what this one does not know is named below"});
            std::vector<PresetLine> more = preset_load(r, how);
            lines.insert(lines.end(), more.begin(), more.end());
            int skipped = 0;
            for (const PresetLine& l : lines) skipped += l.kind == "skipped";
            g_loading = false;
            say("Loaded " + how.name + (skipped ? ": " + std::to_string(skipped) + (skipped == 1 ? " item" : " items") +
                                                      " skipped, see the report"
                                                : "."),
                skipped ? "warning" : "ok");
            send_report(how.page, how.name, lines);
        } catch (const std::exception& e) {
            stopped(e.what());
        } catch (...) {
            stopped("an error that is not a standard exception");
        }
    });
}

}  // namespace

// ---- the public functions ------------------------------------------------------------------------------------------------

int preset_match_device(const std::string& want, const std::vector<std::string>& names, std::string* how,
                        std::vector<std::string>* others) {
    if (how) how->clear();
    if (others) others->clear();
    for (size_t i = 0; i < names.size(); ++i)
        if (names[i] == want) return static_cast<int>(i);
    // Windows' instance number: "(3- E2x2)" read as "(E2x2)"
    auto strip = [](const std::string& s) {
        std::string out;
        for (size_t i = 0; i < s.size(); ++i) {
            if (s[i] == '(') {
                size_t j = i + 1;
                while (j < s.size() && std::isdigit(static_cast<unsigned char>(s[j]))) ++j;
                if (j > i + 1 && j + 1 < s.size() && s[j] == '-' && s[j + 1] == ' ') {
                    out += '(';
                    i = j + 1;
                    continue;
                }
            }
            out += s[i];
        }
        return out;
    };
    const std::string w = strip(want);
    for (size_t i = 0; i < names.size(); ++i)
        if (strip(names[i]) == w) {
            if (how) *how = "found without Windows' instance number";
            return static_cast<int>(i);
        }
    if (want.find_first_of("?*") == std::string::npos) return -1;
    // a pattern: ? one character, * any run, none included, without regard to case. Matched in one pass that goes back
    // only to the last * (framework_plan.md, Section 147.5, fix C), so that its time grows with the name's length times
    // the pattern's, never with the ways a pattern of many * could split the name, which took hours under the lock.
    auto same = [](char a, char b) {
        return std::tolower(static_cast<unsigned char>(a)) == std::tolower(static_cast<unsigned char>(b));
    };
    auto match = [&](const char* p, const char* s) -> bool {
        const char* star = nullptr;  // the last * passed, and where the name stood after it
        const char* resume = s;
        while (*s) {
            if (*p == '*') {
                star = p++;
                resume = s;
            } else if (*p && (*p == '?' || same(*p, *s))) {
                ++p;
                ++s;
            } else if (star) {  // the last * takes one more character
                p = star + 1;
                s = ++resume;
            } else {
                return false;
            }
        }
        while (*p == '*') ++p;
        return !*p;
    };
    int first = -1;
    for (size_t i = 0; i < names.size(); ++i)
        if (match(want.c_str(), names[i].c_str())) {
            if (first < 0) first = static_cast<int>(i);
            else if (others) others->push_back(names[i]);
        }
    if (first >= 0 && how) *how = "found by the pattern";
    return first;
}

// A file written by hand may begin with a UTF-8 byte-order mark, as some Windows editors write it.
yyjson_doc* preset_parse(const std::string& text) { return yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_BOM); }

std::string preset_file_name(const std::string& name) {
    std::string out;
    for (char c : name)
        if (std::isalnum(static_cast<unsigned char>(c)) || c == ' ' || c == '.' || c == '-' || c == '_') out += c;
    while (!out.empty() && (out.back() == ' ' || out.back() == '.')) out.pop_back();
    while (!out.empty() && (out.front() == ' ' || out.front() == '.')) out.erase(out.begin());
    if (out.size() > 80) out.resize(80);
    if (out.size() > 5 && out.compare(out.size() - 5, 5, ".json") == 0) out.resize(out.size() - 5);
    return out;
}

std::string preset_text(const std::string& name, const std::string& note) {
    State st;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "format", kFormat);
    jset_int(d, o, "version", kVersion);
    jset_str(d, o, "program", SCM_PROGRAM_VERSION);
    jset_str(d, o, "saved_utc", utc_now("%Y-%m-%dT%H:%M:%SZ"));
    jset_str(d, o, "name", name);
    jset_str(d, o, "note", note);
    yyjson_mut_val* s = yyjson_mut_obj(d);
    struct B {
        const char* key;
        V (*fn)(D, const State&);
    };
    const B builders[] = {{"audio_interface", sec_audio}, {"input_controls", sec_input_controls},
                          {"input_filter", sec_input_filter}, {"generator", sec_generator},
                          {"scope", sec_scope}, {"spectrum", sec_spectrum}, {"spectrogram", sec_spectrogram},
                          {"measurements", sec_measurements}, {"lockin", sec_lockin}, {"meters", sec_meters},
                          {"fra", sec_fra}, {"sweeps", sec_sweeps}, {"impedance", sec_impedance},
                          {"correlation", sec_correlation}};
    for (const B& b : builders)
        if (V v = b.fn(d, st)) jset_val(d, s, b.key, v);
    jset_val(d, o, "sections", s);
    size_t len = 0;
    yyjson_write_err err;
    char* text = yyjson_mut_val_write_opts(o, YYJSON_WRITE_PRETTY_TWO_SPACES | YYJSON_WRITE_INF_AND_NAN_AS_NULL, nullptr,
                                           &len, &err);
    std::string out = text ? std::string(text, len) + "\n" : "{}\n";
    std::free(text);
    yyjson_mut_doc_free(d);
    return out;
}

std::vector<PresetLine> preset_load(yyjson_val* preset, const PresetLoad& how) {
    Loader l(how);
    yyjson_val* sec = get(preset, "sections");
    if (!sec || !yyjson_is_obj(sec)) {
        l.lines.push_back({"Preset", "skipped", "Preset: the file holds no sections"});
        return l.lines;
    }
    l.run(sec);
    return l.lines;
}

void preset_init() {
    g_reply.clear();
    g_level = "ok";
    g_loading = false;
    server_route("/api/presets$", r_presets);
    server_route("/api/preset/current.json$", r_current);
    server_route("/api/preset/file/", r_file);
}

bool preset_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "preset") != 0) return false;
    const std::string action = mstr(m, "action", "");
    if (action == "save") {
        std::string name = mstr(m, "name", "");
        if (name.empty()) name = "preset-" + utc_now("%Y%m%d-%H%M%S");
        const std::string file = preset_file_name(name);
        if (file.empty()) {
            say("Not saved: the name holds no letter or digit a file name can take.", "error");
            return true;
        }
        std::string err;
        if (!make_dirs(presets_dir(), &err)) {
            say("Not saved: " + err, "error");
            return true;
        }
        const std::string path = path_join(presets_dir(), file + ".json");
        if (path_exists(path) && !mbool(m, "replace", false)) {
            say("A preset named " + file + " exists; save again to replace it, or choose another name.", "warning");
            return true;
        }
        if (!write_text(path, preset_text(name, mstr(m, "note", "")), &err)) {
            say("Not saved: " + err, "error");
            return true;
        }
        say("Saved presets/" + file + ".json.", "ok");
        gw_log("preset saved: %s", path.c_str());
        return true;
    }
    if (action == "delete") {
        const std::string rel = mstr(m, "file", "");
        const std::string path = rel.rfind("presets/", 0) == 0 ? local_path(rel) : "";
        std::error_code ec;
        if (path.empty() || !fs::remove(fs_path(path), ec)) {
            say("Not deleted: no preset " + rel + " in the data folder's presets.", "error");
            return true;
        }
        say("Deleted " + rel + ".", "ok");
        return true;
    }
    if (action == "load") {
        PresetLoad how;
        how.page = m->page;
        how.start_outputs = mbool(m, "start_outputs", true);
        yyjson_val* secs = mget(m, "sections");
        size_t i, n;
        yyjson_val* v;
        yyjson_arr_foreach(secs, i, n, v) { how.sections.push_back(str(v)); }
        if (secs && yyjson_is_arr(secs) && how.sections.empty()) {
            say("Not loaded: no section ticked.", "warning");
            return true;
        }
        yyjson_val* pv = mget(m, "preset");
        yyjson_doc* doc = nullptr;
        if (pv && yyjson_is_obj(pv)) {
            size_t len = 0;
            char* t = yyjson_val_write(pv, 0, &len);
            doc = t ? yyjson_read(t, len, 0) : nullptr;
            std::free(t);
            how.name = str(get(pv, "name"), "the preset");
        } else {
            const std::string rel = mstr(m, "file", "");
            const std::string path = local_path(rel);
            std::string text;
            bool too_big = false;
            if (path.empty() || !read_preset_file(path, &text, &too_big)) {
                say(too_big ? "Not loaded: " + rel + " is larger than 16 MiB, the most a preset may be."
                            : "Not loaded: no preset " + rel + " in the data folder.",
                    "error");
                return true;
            }
            doc = preset_parse(text);
            how.name = rel;
        }
        if (doc == nullptr) {
            say("Not loaded: the file is not JSON.", "error");
            return true;
        }
        start_load(doc, how);
        return true;
    }
    return true;
}

void preset_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_reply(d, o, "message", g_reply, "presets.message");
    jset_str(d, o, "level", g_level);
    jset_bool(d, o, "loading", g_loading);
    jset_val(d, m, "presets", o);
}

bool preset_run_going(int page) { return g_loading && page > 0 && g_loading_page == page; }

bool preset_loading() { return g_loading; }

// ---- the interface picked last (framework_plan.md, Section 185.13) --------------------------------------------------

namespace {
bool g_pick_enabled = false;  // the gateway's own program keeps the pick (preset_pick_enable)
bool g_pick_busy = false;   // the kept interface is being reopened
std::string g_pick_status;  // what the last start did with it (for the Settings dialog's line)
uint64_t g_pick_saves = 0;  // saves asked so far: a task writes only the latest one

std::string pick_path() { return path_join(path_join(record_folder(), "settings"), "last_interface.json"); }

// The preset's text holding the audio interface alone, as the state has it now, without its active channels: the
// pick is the interface, and the channels stay the pages' and the presets' (Section 185.13). "" when the state has
// neither direction.
std::string pick_text() {
    State st;
    D d = yyjson_mut_doc_new(nullptr);
    V a = sec_audio(d, st);
    std::string out;
    if (a != nullptr) {
        for (const char* dir : {"input", "output"})
            if (V v = yyjson_mut_obj_get(a, dir)) yyjson_mut_obj_remove_key(v, "active");
        V o = yyjson_mut_obj(d);
        jset_str(d, o, "format", kFormat);
        jset_int(d, o, "version", kVersion);
        jset_str(d, o, "program", SCM_PROGRAM_VERSION);
        jset_str(d, o, "saved_utc", utc_now("%Y-%m-%dT%H:%M:%SZ"));
        jset_str(d, o, "name", "The interface picked last");
        jset_str(d, o, "note", "Written by the gateway after each pick in the Settings dialog and reopened at the next "
                               "start (framework_plan.md, Section 185.13).");
        V s = yyjson_mut_obj(d);
        jset_val(d, s, "audio_interface", a);
        jset_val(d, o, "sections", s);
        size_t len = 0;
        yyjson_write_err err;
        char* text = yyjson_mut_val_write_opts(o, YYJSON_WRITE_PRETTY_TWO_SPACES | YYJSON_WRITE_INF_AND_NAN_AS_NULL,
                                               nullptr, &len, &err);
        if (text) out = std::string(text, len) + "\n";
        std::free(text);
    }
    yyjson_mut_doc_free(d);
    return out;
}
}  // namespace

void preset_pick_enable(bool on) { g_pick_enabled = on; }

void preset_pick_save() {
    if (!g_pick_enabled) return;
#ifdef __ANDROID__
    // Android keeps its routing as before (Section 185.9, C6). A return rather than the code left out, so that the
    // counter and pick_text stay used there too and the build has no warning about them.
    return;
#endif
    const uint64_t mine = ++g_pick_saves;
    gw_spawn([mine]() {
        // the engine reopens: wait until the directions it has run again, at most 10 s
        for (int t = 0; t < 50; ++t) {
            State now;
            yyjson_val* i = now("/input");
            yyjson_val* o = now("/output");
            const bool in_ok = !i || !yyjson_is_obj(i) || str(get(i, "state")) == "running";
            const bool out_ok = !o || !yyjson_is_obj(o) || str(get(o, "state")) == "running";
            if (in_ok && out_ok) break;
            gw_sleep(0.2);
        }
        if (mine != g_pick_saves) return;  // a later pick writes its own
        const std::string text = pick_text();
        std::string err;
        if (text.empty()) return;
        if (!make_dirs(path_join(record_folder(), "settings"), &err) || !write_text(pick_path(), text, &err))
            gw_log("the interface picked last was not kept: %s", err.c_str());
    });
}

void preset_pick_reopen() {
    if (!g_pick_enabled) return;
    std::string text;
    bool too_big = false;
    if (!read_preset_file(pick_path(), &text, &too_big)) {
        g_pick_status = "";
        return;  // no pick kept: the rating's choice stays
    }
    yyjson_doc* doc = preset_parse(text);
    if (doc == nullptr) {
        g_pick_status = "the file of the interface picked last, settings/last_interface.json, is not JSON";
        gw_log("%s", g_pick_status.c_str());
        return;
    }
    std::shared_ptr<yyjson_doc> keep(doc, yyjson_doc_free);
    g_pick_busy = true;
    g_pick_status = "reopening the interface picked last";
    gw_spawn([keep]() {
        PresetLoad how;
        how.sections = {"audio_interface"};
        how.start_outputs = false;
        how.page = 0;
        how.name = "the interface picked last";
        std::vector<PresetLine> lines;
        std::string failed;
        try {
            lines = preset_load(yyjson_doc_get_root(keep.get()), how);
        } catch (const std::exception& e) {
            failed = e.what();
        }
        if (!gw_lock_held()) gw_lock();
        g_pick_busy = false;
        std::string said;
        for (const PresetLine& l : lines) {
            if (l.kind == "note") continue;
            std::string t = l.text;
            const size_t cut = t.find("; the other sections were checked");
            if (cut != std::string::npos) t.erase(cut);
            said += (said.empty() ? "" : "; ") + t;
        }
        if (!failed.empty()) said += (said.empty() ? "" : "; ") + ("stopped on an error: " + failed);
        g_pick_status = said.empty() ? "the interface picked last: nothing to reopen" : said;
        gw_log("at start, the interface picked last: %s", g_pick_status.c_str());
        G->state_dirty = true;
    });
}

bool preset_pick_busy() { return g_pick_busy; }

std::string preset_pick_status() { return g_pick_status; }
