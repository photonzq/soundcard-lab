// The generator (a port of frontend/gateway.py): tone 1 with its lock to an FFT bin, tones 2 to 4, the eight source
// slots (the last two the inputs' rows, interfaces.md Section 25.5), the pass-through's settings and status
// (Section 23), the requests about the input's processing (Section 17.3), the output and the device list (Section
// 17.6), the streams' counters, and the FRA excitation's row (Section 8.5). The settings start from the Python
// gateway's default state (defaults.h) and are kept here as plain structures; the state message carries them as the
// Python gateway's dictionaries. The Generator page's rows and the filters on each source are in genfilter.cpp.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>

#include "arb_table.h"
#include "civetweb.h"
#include "command_ring.h"
#include "defaults.h"
#include "gen_commands.h"
#include "generator.h"
#include "preset.h"  // the interface picked last (framework_plan.md, Section 185.13)
#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "playback.h"
#include "server.h"
#include "stream_play.h"
#include "shm.h"

#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#endif

// Code 40: the kind of source (+ 256 x the sub-kind), the engine's SourceRequestKind (gen_commands.h).
static const char* const kSourceKindNames[] = {"white", "pink", "wave", "dc", "sweep", "periodic", "multitone", "mls",
                                               "pass", "control", "table", "stream"};
static const uint32_t kSourceKindCodes[] = {SRK_WHITE_NOISE,    SRK_PINK_NOISE, SRK_WAVE, SRK_DC,      SRK_SWEEP,
                                            SRK_PERIODIC_NOISE, SRK_MULTITONE,  SRK_MLS,  SRK_PASS,    SRK_CONTROL,
                                            SRK_TABLE,          SRK_STREAM};
static const int kSourceKindCount = 12;
// The pass-through's states (code 45, target 0; the engine's PassStateCode).
static const char* const kPassStates[] = {"off", "measuring", "playing", "refused", "no input", "rates differ"};
// The output's modes of code 64 and the input's of code 60.
static const int64_t kOutputShared = 0, kOutputExclusive = 2;
static const int64_t kInputSharedRaw = 0, kInputSharedDefault = 1, kInputExclusive = 2;
// Codes 60 and 64: both directions on the ASIO driver the text names ("asio:NAME"; framework_plan.md, Section 110.19)
static const int64_t kStreamAsio = 3;

static const double kDegToRad = 3.141592653589793 / 180.0;  // Python's math.radians

static GenTone g_tone;
static GenTone g_tones[3];
// RACE-5: the tones (bit 0: tone 1) and sources whose last command got no answer in time; the engine carries such a
// command out when it reaches it, so they stay in doubt until the next answered status (follow_engine), or until an
// answered command settles them
static uint32_t g_unsure_tones = 0, g_unsure_sources = 0;
static void note_answer(uint32_t* unsure, uint32_t bit, const CmdResult& r) {
    if (cmd_no_answer(&r) || cmd_lost(&r)) *unsure |= 1u << bit;  // a lost answer too (RACE-12)
    else if (r.status != -1) *unsure &= ~(1u << bit);
}
static GenSource g_sources[kGenSourceSlots];
// File playback (plan Section 48.2): the player of each group of rows that play together, by its leading row's slot,
// with the rows it was started with and their files and channels (a change of these restarts it where it is).
struct StreamRun {
    StreamPlayerPtr player;
    std::vector<int> rows;
    std::vector<std::string> sig;
};
static StreamRun g_runs[kGenSourceSlots];
// Files the page sent for playback, kept in the system's temporary folder until the gateway stops: "upload:<n>".
struct StreamUpload {
    std::string path, label;
};
static std::vector<std::pair<std::string, StreamUpload>> g_uploads;
static int g_upload_seq = 0;
static int64_t g_source_playing = 0;
static GenPass g_pass, g_pass_defaults;
static uint32_t g_fra_outputs = 1;  // the outputs the FRA's excitation plays on (bit c: output c + 1), shared by the pages
static bool g_sysfx_by_us = false;  // this gateway asked the engine to switch the enhancements off
// What other parts answer for the generator (generator.h).
struct GenHooks {
    bool (*sweep_uses_tone0)();
    bool (*sweep_uses_source)(int k);
    const char* (*fra_phase)();
    const char* (*delta_source)();
    void (*output_command)();
};
static GenHooks g_hooks = {nullptr, nullptr, nullptr, nullptr, nullptr};

// A tone or source command was sent (gen_set_output_command_hook).
static void output_command_sent() {
    if (g_hooks.output_command) g_hooks.output_command();
}

// ---- small helpers ------------------------------------------------------------------------------------------------------

static double py_mod(double x, double y) {  // Python's float %
    double m = std::fmod(x, y);
    if (m != 0) {
        if ((y < 0) != (m < 0)) m += y;
    } else {
        m = std::copysign(0.0, y);
    }
    return m;
}

static int64_t trunc64(double v) {  // int() of a finite float, kept within 64 bits
    double t = std::trunc(v);
    if (t >= 9.2e18) return INT64_C(9200000000000000000);
    if (t <= -9.2e18) return -INT64_C(9200000000000000000);
    return static_cast<int64_t>(t);
}

static std::string type_name(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "NoneType";
    if (yyjson_is_bool(v)) return "bool";
    if (yyjson_is_int(v)) return "int";
    if (yyjson_is_real(v)) return "float";
    if (yyjson_is_str(v)) return "str";
    if (yyjson_is_arr(v)) return "list";
    return "dict";
}

std::string gen_py_repr(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "None";
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? "True" : "False";
    if (yyjson_is_int(v)) return yyjson_is_uint(v) ? std::to_string(yyjson_get_uint(v)) : std::to_string(yyjson_get_sint(v));
    if (yyjson_is_real(v)) {
        char buf[64];
        double x = yyjson_get_real(v);
        for (int p = 1; p <= 17; ++p) {
            std::snprintf(buf, sizeof(buf), "%.*g", p, x);
            if (std::strtod(buf, nullptr) == x) break;
        }
        std::string s = buf;
        if (s.find_first_of(".en") == std::string::npos) s += ".0";
        return s;
    }
    if (yyjson_is_str(v)) return "'" + std::string(yyjson_get_str(v), yyjson_get_len(v)) + "'";
    size_t len = 0;
    char* t = yyjson_val_write(v, 0, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    return s;
}

bool gen_py_int(yyjson_val* v, int64_t* out, std::string* err_type, std::string* err_text) {
    if (v != nullptr && yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1 : 0;
        return true;
    }
    if (v != nullptr && yyjson_is_int(v)) {
        *out = yyjson_is_uint(v) ? static_cast<int64_t>(yyjson_get_uint(v)) : yyjson_get_sint(v);
        return true;
    }
    if (v != nullptr && yyjson_is_real(v)) {
        double x = yyjson_get_real(v);
        if (std::isnan(x)) {
            *err_type = "ValueError";
            *err_text = "cannot convert float NaN to integer";
            return false;
        }
        if (std::isinf(x)) {
            *err_type = "OverflowError";
            *err_text = "cannot convert float infinity to integer";
            return false;
        }
        *out = trunc64(x);
        return true;
    }
    if (v != nullptr && yyjson_is_str(v)) {
        std::string s(yyjson_get_str(v), yyjson_get_len(v));
        size_t a = s.find_first_not_of(" \t\n\r"), b = s.find_last_not_of(" \t\n\r");
        std::string t = a == std::string::npos ? "" : s.substr(a, b - a + 1);
        size_t i = 0;
        if (i < t.size() && (t[i] == '+' || t[i] == '-')) ++i;
        bool ok = i < t.size();
        for (size_t j = i; j < t.size(); ++j) ok = ok && ((t[j] >= '0' && t[j] <= '9') || (t[j] == '_' && j > i));
        if (ok) {
            std::string digits;
            for (char c : t)
                if (c != '_') digits += c;
            *out = std::strtoll(digits.c_str(), nullptr, 10);
            return true;
        }
        *err_type = "ValueError";
        *err_text = "invalid literal for int() with base 10: " + gen_py_repr(v);
        return false;
    }
    *err_type = "TypeError";
    *err_text = "int() argument must be a string, a bytes-like object or a real number, not '" + type_name(v) + "'";
    return false;
}

void gen_not_understood(const char* kind, const char* error_type, const std::string& text) {
    G->request_message = clock_text() + ": a " + kind + " request was not understood (" + error_type + ": " + text + ")";
    G->state_dirty = true;
}

// int(m[key]), or the request reported as not understood (false).
static bool msg_int(const Msg* m, const char* key, const char* kind, int64_t* out) {
    std::string et, tx;
    if (gen_py_int(mget(m, key), out, &et, &tx)) return true;
    gen_not_understood(kind, et.c_str(), tx);
    return false;
}

static std::string kind_of(const Msg* m) { return mstr(m, "type", "page"); }

static bool unhashable(yyjson_val* v, std::string* why) {  // a dict lookup with a list or dict raises TypeError
    if (v != nullptr && (yyjson_is_arr(v) || yyjson_is_obj(v))) {
        *why = std::string("unhashable type: '") + (yyjson_is_arr(v) ? "list" : "dict") + "'";
        return true;
    }
    return false;
}

bool gen_engine_present() { return static_cast<bool>(G->engine); }

static const StreamStatus* output_status() {
    int o = gw_output_slot();
    return o >= 0 ? &G->state.streams[o] : nullptr;
}

static void outputs_off(bool clear_messages);  // below: the generator's state after the output is made again

static std::string reply_or_status(const CmdResult& r) {  // r["reply"] or f"status {r['status']}"
    if (r.reply[0] != 0) return r.reply;
    return "status " + std::to_string(r.status);
}

static int source_kind_index(const std::string& kind) {
    for (int i = 0; i < kSourceKindCount; ++i)
        if (kind == kSourceKindNames[i]) return i;
    return -1;
}

static bool rms_kind(const std::string& kind) { return kind == "white" || kind == "pink" || kind == "periodic"; }

// ---- the default state --------------------------------------------------------------------------------------------------

static double dnum(yyjson_val* o, const char* key, double def) {
    yyjson_val* v = o ? yyjson_obj_get(o, key) : nullptr;
    if (v == nullptr || !yyjson_is_num(v)) return v != nullptr && yyjson_is_null(v) ? NAN : def;
    return yyjson_get_num(v);
}

static int64_t dint(yyjson_val* o, const char* key, int64_t def) {
    yyjson_val* v = o ? yyjson_obj_get(o, key) : nullptr;
    if (v == nullptr || !yyjson_is_num(v)) return def;
    return yyjson_is_int(v) ? yyjson_get_sint(v) : trunc64(yyjson_get_real(v));
}

static bool dbool(yyjson_val* o, const char* key, bool def) {
    yyjson_val* v = o ? yyjson_obj_get(o, key) : nullptr;
    return v != nullptr && yyjson_is_bool(v) ? yyjson_get_bool(v) : def;
}

static std::string dstr(yyjson_val* o, const char* key, const char* def) {
    yyjson_val* v = o ? yyjson_obj_get(o, key) : nullptr;
    return v != nullptr && yyjson_is_str(v) ? std::string(yyjson_get_str(v), yyjson_get_len(v)) : def;
}

// A tone's or a source's outputs when its record names none: outputs 1 and 2 (a mask; 0 would be no output), as in
// state_defaults.inc (framework_plan.md, Section 68: the user's choice of channels 1 and 2 by default).
static const int64_t kDefaultOutputs = 3;

static void tone_from(yyjson_val* o, GenTone* t, double freq) {
    t->on = dbool(o, "on", false);
    t->freq_hz = dnum(o, "freq_hz", freq);
    t->requested_freq_hz = dnum(o, "requested_freq_hz", t->freq_hz);
    t->lock_fft_bin = dbool(o, "lock_fft_bin", false);
    t->fft_bin = dint(o, "fft_bin", -1);
    t->dbfs = dnum(o, "dbfs", -20.0);
    t->channels = dint(o, "channels", kDefaultOutputs);
    t->applied_dbfs = dnum(o, "applied_dbfs", NAN);
    t->message = dstr(o, "message", "");
    t->phase_deg = dnum(o, "phase_deg", 0.0);
}

static void source_from(yyjson_val* o, GenSource* s) {
    s->kind = dstr(o, "kind", "wave");
    s->sub = dint(o, "sub", 0);
    s->freq = dnum(o, "freq", 1000.0);
    s->freq2 = dnum(o, "freq2", 10000.0);
    s->level_db = dnum(o, "level_db", -20.0);
    s->value = dnum(o, "value", 0.0);
    s->duty = dnum(o, "duty", 0.5);
    s->phase_deg = dnum(o, "phase_deg", 0.0);
    s->seed = dint(o, "seed", 1);
    s->period = dint(o, "period", 65536);
    s->order = dint(o, "order", 16);
    s->length = dnum(o, "length", 1.0);
    s->fade_ms = dnum(o, "fade_ms", 10.0);
    s->repeat = dnum(o, "repeat", 0.0);
    s->ramp_ms = dnum(o, "ramp_ms", 10.0);
    s->tones.clear();
    yyjson_val* tl = o ? yyjson_obj_get(o, "tones") : nullptr;
    if (tl != nullptr && yyjson_is_arr(tl)) {
        size_t i, n;
        yyjson_val* e;
        yyjson_arr_foreach(tl, i, n, e) {
            s->tones.push_back({yyjson_get_num(yyjson_arr_get(e, 0)), yyjson_get_num(yyjson_arr_get(e, 1))});
        }
    } else {
        s->tones.push_back({1000.0, -20.0});
    }
    s->signal = dstr(o, "signal", "");
    s->pulse_width = dnum(o, "pulse_width", 0.0);
    s->pulse_unit = dstr(o, "pulse_unit", "samples") == "us" ? "us" : "samples";
    s->channels = dint(o, "channels", kDefaultOutputs);
    s->on = dbool(o, "on", false);
    s->gain_db = dnum(o, "gain_db", 0.0);
    s->input = dint(o, "input", 0);
    s->demod = dint(o, "demod", 0);
    s->scale = dnum(o, "scale", 1.0);
    s->offset = dnum(o, "offset", 0.0);
    s->burst_period = dnum(o, "burst_period", 0.0);
    s->burst_on = dnum(o, "burst_on", 0.0);
    s->applied_db = dnum(o, "applied_db", NAN);
    s->info = dnum(o, "info", NAN);
    s->message = dstr(o, "message", "");
    s->table_name = dstr(o, "table_name", "");
    s->table_format = dstr(o, "table_format", "");
    s->table_source = dstr(o, "table_source", "");
    s->table_rate_mode = dstr(o, "table_rate_mode", "resample");
    s->table_channel = dint(o, "table_channel", 0);
    s->table_normalize = dbool(o, "table_normalize", true);
    s->table_len = dint(o, "table_len", 0);
    s->table_source_rate = dnum(o, "table_source_rate", 0.0);
    s->table_play_rate = dnum(o, "table_play_rate", 0.0);
    s->table_peak = dnum(o, "table_peak", 0.0);
    s->table_raw_peak = dnum(o, "table_raw_peak", 0.0);
    s->table_rms = dnum(o, "table_rms", 0.0);
    s->table_crest = dnum(o, "table_crest", 0.0);
    s->table_resampled = dbool(o, "table_resampled", false);
    s->table_note = dstr(o, "table_note", "");
    s->stream_file = dstr(o, "stream_file", "");
    s->stream_label = dstr(o, "stream_label", "");
    s->stream_channel = dstr(o, "stream_channel", "1");
    s->stream_with = dint(o, "stream_with", -1);
    s->stream_rate_mode = dstr(o, "stream_rate_mode", "resample");
    s->stream_loop = dbool(o, "stream_loop", false);
    s->table_load_id = 0;
    s->table_engine_pid = 0;
    s->table_samples.clear();
    s->table_raw = ArbDecoded{};
}

static void pass_from(yyjson_val* o, GenPass* p) {
    p->margin_ms = dnum(o, "margin_ms", 2.0);
    p->latency_ms = dnum(o, "latency_ms", 0.0);
    p->gain_limit_db = dnum(o, "gain_limit_db", 0.0);
    p->message = dstr(o, "message", "");
    p->state = dstr(o, "state", "off");
    p->L = dnum(o, "L", NAN);
    p->D = dnum(o, "D", NAN);
    p->latency_now_ms = dnum(o, "latency_now_ms", NAN);
    p->missing = dint(o, "missing", 0);
    p->least = dnum(o, "least", NAN);
    p->headroom_ms = dnum(o, "headroom_ms", NAN);
    p->headroom_min_ms = dnum(o, "headroom_min_ms", NAN);
    p->drift = dnum(o, "drift", NAN);
    p->delta_measured = dbool(o, "delta_measured", false);
}

void gen_init() {
    g_unsure_tones = g_unsure_sources = 0;
    tone_from(state_default("tone"), &g_tone, 1000.0);
    yyjson_val* tl = state_default("tones");
    for (int k = 0; k < 3; ++k) {
        tone_from(tl ? yyjson_arr_get(tl, k) : nullptr, &g_tones[k], 1000.0 * (k + 2));
        g_tones[k].fft_bin = -1;
    }
    yyjson_val* sl = state_default("sources");
    for (int k = 0; k < kGenSourceSlots; ++k) source_from(sl ? yyjson_arr_get(sl, k) : nullptr, &g_sources[k]);
    if (sl == nullptr) {  // an input's row starts as its input, filtered, at 0 dB, on the output of its number
        for (int c = 0; c < kGenInputRows; ++c) {
            GenSource& s = g_sources[kGenInputSlot0 + c];
            s.kind = "pass", s.sub = 0, s.input = c, s.gain_db = 0.0, s.channels = int64_t(1) << c;
        }
    }
    pass_from(state_default("passthrough"), &g_pass);
    g_pass_defaults = g_pass;
    g_fra_outputs = static_cast<uint32_t>(dint(state_default("fra_out"), "outputs", 1));
    g_source_playing = 0;
    g_sysfx_by_us = false;
}

// ---- accessors ----------------------------------------------------------------------------------------------------------

GenTone* gen_tone_data(int k) { return k == 0 ? &g_tone : (k >= 1 && k <= 3 ? &g_tones[k - 1] : nullptr); }
GenSource* gen_source_data(int k) { return k >= 0 && k < kGenSourceSlots ? &g_sources[k] : nullptr; }
uint32_t gen_source_playing() { return static_cast<uint32_t>(g_source_playing); }
void gen_set_source_playing(uint32_t bits) { g_source_playing = bits; }
GenPass* gen_pass_data() { return &g_pass; }
uint32_t gen_fra_outputs_mask() { return g_fra_outputs; }
void gen_set_fra_outputs_mask(uint32_t mask) { g_fra_outputs = mask; }
int gen_fra_outputs() { return static_cast<int>(g_fra_outputs); }
bool gen_tone_on() { return g_tone.on; }

void gen_set_sweep_hooks(bool (*uses_tone0)(), bool (*uses_source)(int k)) {
    g_hooks.sweep_uses_tone0 = uses_tone0;
    g_hooks.sweep_uses_source = uses_source;
}

void gen_set_fra_phase_hook(const char* (*fra_phase)()) { g_hooks.fra_phase = fra_phase; }
void gen_set_delta_source_hook(const char* (*delta_source)()) { g_hooks.delta_source = delta_source; }
void gen_set_output_command_hook(void (*sent)()) { g_hooks.output_command = sent; }
void gen_output_command_notify() { output_command_sent(); }

static const char* fra_phase() { return g_hooks.fra_phase ? g_hooks.fra_phase() : "idle"; }

bool gen_sweep_holds(const std::string& slot) {
    if (slot == "tone0") return g_hooks.sweep_uses_tone0 != nullptr && g_hooks.sweep_uses_tone0();
    if (slot.size() == 7 && slot.compare(0, 6, "source") == 0 && slot[6] >= '0' && slot[6] <= '7')
        return g_hooks.sweep_uses_source != nullptr && g_hooks.sweep_uses_source(slot[6] - '0');
    return false;
}

bool gen_fra_playing() {
    const char* p = fra_phase();
    return std::strcmp(p, "aligning") == 0 || std::strcmp(p, "measuring") == 0;
}

// ---- pure functions: the commands' arguments ---------------------------------------------------------------------------

GenCommandArgs gen_source_command(const GenSource& s) {
    GenCommandArgs out;
    const std::string& kind = s.kind;
    double amp;
    if (kind == "dc")
        amp = s.value;
    else if (rms_kind(kind))
        amp = std::pow(10.0, s.level_db / 20.0) / std::sqrt(2.0);  // rms of a full-scale sine at 0 dBFS
    else
        amp = std::pow(10.0, s.level_db / 20.0);  // peak
    int ki = source_kind_index(kind);
    int64_t code = (ki >= 0 ? kSourceKindCodes[ki] : 0) + 256 * s.sub;
    int64_t i2 = 0, i3 = 0;
    if (kind == "white" || kind == "pink") {
        i2 = s.seed;
    } else if (kind == "periodic") {
        i2 = s.period, i3 = s.seed;
    } else if (kind == "multitone") {
        i2 = s.period, i3 = s.tones.size() < 4 ? static_cast<int64_t>(s.tones.size()) : 4;
    } else if (kind == "mls") {
        i2 = s.order;
    } else if (kind == "table") {
        i2 = s.table_load_id;
    }
    if (kind == "stream") {  // args[1] an overall gain of 1 (each row's gain is in the ring's header); iargs[2] the ring
        double ramp = s.ramp_ms / 1000.0;
        if (ramp <= 0.0) ramp = -1.0;
        out.args = {0.0, 1.0, 0.0, 0.0, 0.0, ramp, 0.0, 0.0};
        out.iargs = {code, s.channels, s.table_load_id, 0};
        return out;
    }
    double f1 = s.freq;
    double fade = (kind == "sweep" ? s.fade_ms : s.ramp_ms) / 1000.0;
    if (kind != "sweep" && fade <= 0.0) fade = -1.0;  // a ramp of 0 ms means none; the engine reads 0 as its own ramp
    if (kind == "pass") {  // args[1] the gain; iargs[2] the input channel (code 40, kind 11)
        out.args = {0.0, std::pow(10.0, s.gain_db / 20.0), 0.0, 0.0, 0.0, fade, 0.0, 0.0};
        out.iargs = {code, s.channels, s.input, 0};
        return out;
    }
    if (kind == "control") {  // args[0] the offset (FS), args[1] the scale (FS per unit); iargs[2] the demodulator
        out.args = {s.offset, s.scale, 0.0, 0.0, 0.0, fade, 0.0, 0.0};
        out.iargs = {code, s.channels, s.demod, 0};
        return out;
    }
    out.args = {f1, amp, s.duty, s.freq2, s.length, fade, s.repeat, s.phase_deg * kDegToRad};
    if (kind == "multitone") {
        // Up to four pairs "frequency amplitude" in the command's text, which holds 63 characters (CommandRecord,
        // engine/src/command_ring.h) and was cut there before: each frequency to six significant digits, as before,
        // and each amplitude with the most significant digits, 6 down to 4, at which all fit. Four tones whose
        // frequencies need more room than that are cut as before.
        const size_t room = sizeof(CommandRecord::text) - 1;
        char buf[80];
        for (int digits = 6; digits >= 4; --digits) {
            out.text.clear();
            for (size_t k = 0; k < s.tones.size() && k < 4; ++k) {
                std::snprintf(buf, sizeof(buf), "%.6g %.*g", s.tones[k].first, digits,
                              std::pow(10.0, s.tones[k].second / 20.0));
                if (k) out.text += " ";
                out.text += buf;
            }
            if (out.text.size() <= room) break;
        }
    }
    out.iargs = {code, s.channels, i2, i3};
    return out;
}

GenCommandArgs gen_tone_command(const GenTone& t) {
    GenCommandArgs out;
    out.args = {t.freq_hz, std::pow(10.0, t.dbfs / 20.0), t.phase_deg * kDegToRad};
    out.iargs = {t.channels};
    return out;
}

GenCommandArgs gen_pass_command(const GenPass& p) {
    GenCommandArgs out;
    out.args = {p.margin_ms / 1000.0, p.latency_ms / 1000.0, p.gain_limit_db};
    return out;
}

double gen_snap_to_fft_bin(double freq_hz, double fs, double nfft, int64_t* bin) {
    if (fs <= 0 || nfft < 4 || !std::isfinite(freq_hz)) {
        *bin = -1;
        return freq_hz;
    }
    double kr = std::nearbyint(freq_hz * nfft / fs);
    int64_t half = static_cast<int64_t>(nfft) / 2 - 1;
    int64_t k = kr > 9.0e18 ? half : (kr < 1 ? 1 : static_cast<int64_t>(kr));
    if (k > half) k = half;
    if (k < 1) k = 1;
    *bin = k;
    return static_cast<double>(k) * fs / nfft;
}

// ---- the FRA's view (gateway.py, _outputs_mask, _fra_shared, _fra_out, _fra_warning) ----------------------------------

uint32_t gen_every_output() {
    const StreamStatus* st = output_status();
    uint32_t n = st ? st->channels : 0;
    return static_cast<uint32_t>(n ? ((uint64_t(1) << (n < 32 ? n : 32)) - 1) : 0xFFFFFFFFull);
}

uint32_t gen_outputs_mask(int64_t channels) {
    return static_cast<uint32_t>(static_cast<uint64_t>(channels) & gen_every_output());  // 0: no output
}

std::vector<std::pair<int, std::vector<std::string>>> gen_fra_shared(uint32_t mask) {
    std::vector<std::pair<std::string, uint32_t>> playing;
    if (g_tone.on) playing.push_back({"tone 1", gen_outputs_mask(g_tone.channels)});
    for (int k = 0; k < 3; ++k)
        if (g_tones[k].on) playing.push_back({"tone " + std::to_string(k + 2), gen_outputs_mask(g_tones[k].channels)});
    for (int k = 0; k < kGenSourceSlots; ++k)
        if (g_sources[k].on || (g_source_playing >> k & 1))
            playing.push_back({"source " + std::to_string(k + 1), gen_outputs_mask(g_sources[k].channels)});
    std::vector<std::pair<int, std::vector<std::string>>> shared;  // in the order of first appearance, as Python's dict
    for (const auto& pm : playing) {
        for (int c = 0; c < 32; ++c) {
            if (!((pm.second & mask) >> c & 1u)) continue;
            bool found = false;
            for (auto& e : shared)
                if (e.first == c + 1) {
                    e.second.push_back(pm.first);
                    found = true;
                }
            if (!found) shared.push_back({c + 1, {pm.first}});
        }
    }
    return shared;
}

std::string gen_slot_label(const std::string& id) {
    const auto number = [&id](size_t from) {
        int n = 0;
        for (size_t i = from; i < id.size(); ++i) {
            if (id[i] < '0' || id[i] > '9') return -1;
            n = n * 10 + (id[i] - '0');
        }
        return id.size() > from ? n : -1;
    };
    if (id.rfind("tone ", 0) == 0) {
        const int n = number(5);
        if (n == 1) return "the tone generator";
        if (n > 1) return "Tone " + std::to_string(n);
    } else if (id.rfind("source ", 0) == 0) {
        const int n = number(7);
        const int c = n - 1 - kGenInputSlot0;  // an input's pass-through row is named by its input
        if (n > 0) return c >= 0 && c < kGenInputRows ? "input " + std::to_string(c + 1) : "Source " + std::to_string(n);
    }
    return id;
}

std::string gen_shared_sentence(std::vector<std::pair<int, std::vector<std::string>>> shared, const std::string& says) {
    if (shared.empty()) return "";
    std::sort(shared.begin(), shared.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    // outputs that carry the same signals share one clause, in the order of their first output
    std::vector<std::pair<std::vector<int>, std::vector<std::string>>> groups;
    std::vector<std::string> distinct;
    for (const auto& e : shared) {
        for (const std::string& n : e.second)
            if (std::find(distinct.begin(), distinct.end(), n) == distinct.end()) distinct.push_back(n);
        bool found = false;
        for (auto& g : groups)
            if (g.second == e.second) {
                g.first.push_back(e.first);
                found = true;
                break;
            }
        if (!found) groups.push_back({{e.first}, e.second});
    }
    const auto list = [](const std::vector<std::string>& xs) {
        std::string s;
        for (size_t i = 0; i < xs.size(); ++i) s += (i == 0 ? "" : i + 1 == xs.size() ? " and " : ", ") + xs[i];
        return s;
    };
    std::string text;
    for (size_t i = 0; i < groups.size(); ++i) {
        std::vector<std::string> outs, names;
        for (int o : groups[i].first) outs.push_back(std::to_string(o));
        for (const std::string& n : groups[i].second) names.push_back(gen_slot_label(n));
        const bool several = outs.size() > 1;
        text += std::string(i ? "; o" : "O") + "utput" + (several ? "s " : " ") + list(outs) +
                (several ? " also play " : " also plays ") + list(names);
    }
    return text + ": " + says + (distinct.size() > 1 ? " them." : " it.");
}

std::string gen_fra_warning(uint32_t mask) {
    return gen_shared_sentence(gen_fra_shared(mask), "the response contains");
}

// ---- the tone's frequency ------------------------------------------------------------------------------------------------

// The tone's frequency: the requested one, or the nearest FFT bin of the spectrum when it is locked to one. The input
// stream's rate decides the bins; without an input stream, the engine's input or output rate (the Python code meant
// these, but reads them through an attribute its state record lacks).
void gen_resolve_tone_freq() {
    GenTone& t = g_tone;
    double fs = 0.0;
    if (G->stream != nullptr) {
        fs = static_cast<double>(G->stream->rate);
    } else if (G->have_state) {
        int i = gw_input_slot(), o = gw_output_slot();
        if (i >= 0 && G->state.streams[i].sample_rate)
            fs = static_cast<double>(G->state.streams[i].sample_rate);
        else if (o >= 0 && G->state.streams[o].sample_rate)
            fs = static_cast<double>(G->state.streams[o].sample_rate);
    }
    if (t.lock_fft_bin && fs > 0) {
        t.freq_hz = gen_snap_to_fft_bin(t.requested_freq_hz, fs, main_spectrum_nfft(), &t.fft_bin);
    } else {
        t.freq_hz = t.requested_freq_hz;
        t.fft_bin = -1;
    }
}

// ---- tones (gateway.py, _tone and _extra_tone) ------------------------------------------------------------------------

// After a knob's step (framework_plan.md, Section 154): the tone's new phase counted from output frame 0, from code 77
// (kind 4: p(n0) - n0 * step, Eq. 542) once the render thread has applied the step, which shows as the reference's
// step being the new frequency's; it becomes the tone's phase_deg, so that the phase field, the row and a preset say
// what plays. A newer step of the same tone leaves an older task's answer unused; a tone that stopped ends the task.
static int g_phase_tasks = 0;
static uint64_t g_phase_gen[kMaxTones] = {};

static void phase_readback(uint32_t target, double freq_hz) {
    if (target >= kMaxTones) return;
    const uint64_t generation = ++g_phase_gen[target];
    ++g_phase_tasks;
    gw_spawn([target, freq_hz, generation]() {
        for (int round = 0; round < 40 && generation == g_phase_gen[target]; ++round) {
            const CmdResult r = gw_cmd(CMD_GEN_REFERENCE, 0, {}, {4, static_cast<int64_t>(target)}, "", 1.0);
            if (generation != g_phase_gen[target]) break;  // the lock was released while it waited
            if (!cmd_ok(&r)) {
                if (r.result_code == 3) break;  // the tone does not play
            } else {
                const int o = gw_output_slot();
                const double fs = o >= 0 && G->have_state ? static_cast<double>(G->state.streams[o].sample_rate) : 0.0;
                // the step as a double is exact to 1e-16 of the frequency: far below the knob's 1 mHz
                if (fs > 0.0 && std::fabs(r.results[3] / 18446744073709551616.0 * fs - freq_hz) < 1e-6) {
                    const uint64_t origin = (static_cast<uint64_t>(r.results[1]) << 32) |
                                            static_cast<uint64_t>(r.results[2]);
                    GenTone* t = gen_tone_data(static_cast<int>(target));
                    if (t != nullptr) t->phase_deg = static_cast<double>(origin) * (360.0 / 18446744073709551616.0);
                    G->state_dirty = true;
                    break;
                }
            }
            gw_sleep(0.005);  // the step waits for the render thread's next block
        }
        --g_phase_tasks;
    });
}

static void tone_send(GenTone& t, uint32_t target, bool on, const std::string& label, bool step = false) {
    CmdResult r;
    // a knob's step of a tone that plays: the phase runs on through the change (iargs[1] bit 0; Section 154)
    const bool marked = step && on && t.on;
    if (on) {
        GenCommandArgs a = gen_tone_command(t);
        if (marked) a.iargs.push_back(1);
        r = gw_cmd_v(CMD_TONE_SET, target, a.args, a.iargs, "", 2.0);
    } else if (t.on) {
        r = gw_cmd(CMD_TONE_OFF, target);
    } else {
        return;
    }
    output_command_sent();
    note_answer(&g_unsure_tones, target, r);
    if (cmd_ok(&r)) {
        if (marked) phase_readback(target, t.freq_hz);
        t.on = on;
        t.applied_dbfs = on && r.results[1] > 0 ? 20.0 * std::log10(r.results[1]) : NAN;
        t.message = r.reply;
        if (target == 0) {
            if (on) {
                std::string bin = t.lock_fft_bin && t.fft_bin >= 0 ? " (bin " + std::to_string(t.fft_bin) + ")" : "";
                gw_log("tone on: %.3f Hz%s, %.1f dBFS, mask=%lld", t.freq_hz, bin.c_str(), t.dbfs,
                       static_cast<long long>(t.channels));
            } else {
                gw_log("tone off");
            }
        } else {
            gw_log("%s %s: %.3f Hz, %.1f dBFS, mask=%lld", label.c_str(), on ? "on" : "off", t.freq_hz, t.dbfs,
                   static_cast<long long>(t.channels));
        }
    } else {
        t.message = gw_said(r);
        if (target == 0) gw_log("tone error: %s", t.message.c_str());
    }
}

void gen_tone_message(const Msg* m) {
    GenTone& t = g_tone;
    if (g_hooks.sweep_uses_tone0 && g_hooks.sweep_uses_tone0()) {  // the Sweeps page's sweep plays tone 0 until it ends
        t.message = "in use by the sweep on the Sweeps page; the change was not made";
        return;
    }
    std::string kind = kind_of(m);
    // A frequency or a level that is not a number (a page's empty field arrives as null, a program's "1.5k" as text)
    // refuses the whole message before anything is taken, so that the tone keeps the settings it had and a later
    // message without those fields, {on: false} among them, still acts on them (framework_plan.md, Section 174.4); a
    // channel mask that is not a whole number likewise takes nothing.
    const double freq = mhas(m, "freq_hz") ? mnum(m, "freq_hz", NAN) : t.requested_freq_hz;
    const double dbfs = mhas(m, "dbfs") ? mnum(m, "dbfs", NAN) : t.dbfs;
    if (!(std::isfinite(freq) && std::isfinite(dbfs))) {
        t.message = "frequency or level is not a number";
        return;
    }
    int64_t channels = t.channels;
    if (mhas(m, "channels") && !msg_int(m, "channels", kind.c_str(), &channels)) return;
    t.requested_freq_hz = freq;
    t.dbfs = dbfs;
    t.channels = channels;
    if (mhas(m, "lock_fft_bin")) t.lock_fft_bin = mbool(m, "lock_fft_bin", false);
    const bool step = mbool(m, "continuous", false);  // a knob's step: no phase taken from it (Section 154)
    if (mhas(m, "phase_deg") && !step)
        t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);  // absent: kept (Section 8.6)
    gen_resolve_tone_freq();
    bool on = mbool(m, "on", t.on);
    if (!G->engine) {
        t.message = "no engine";
        return;
    }
    tone_send(t, 0, on, "tone 1", step);
}

void gen_extra_tone_message(const Msg* m) {
    int64_t k = trunc64(mnum(m, "index", 1));
    if (k < 1 || k > 3) return;
    GenTone& t = g_tones[k - 1];
    std::string kind = kind_of(m);
    // as for tone 1: a frequency or a level that is not a number refuses the message before anything is taken
    const double freq = mhas(m, "freq_hz") ? mnum(m, "freq_hz", NAN) : t.freq_hz;
    const double dbfs = mhas(m, "dbfs") ? mnum(m, "dbfs", NAN) : t.dbfs;
    if (!(std::isfinite(freq) && std::isfinite(dbfs))) {
        t.message = "frequency or level is not a number";
        G->state_dirty = true;
        return;
    }
    int64_t channels = t.channels;
    if (mhas(m, "channels") && !msg_int(m, "channels", kind.c_str(), &channels)) return;
    t.freq_hz = freq;
    t.dbfs = dbfs;
    t.channels = channels;
    const bool step = mbool(m, "continuous", false);  // a knob's step: no phase taken from it (Section 154)
    if (mhas(m, "phase_deg") && !step) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);
    bool on = mbool(m, "on", t.on);
    G->state_dirty = true;
    if (!G->engine) {
        t.message = "no engine";
        return;
    }
    tone_send(t, static_cast<uint32_t>(k), on, "tone " + std::to_string(k + 1), step);
}

static void handle_with(const char* json, void (*fn)(const Msg*)) {
    Msg m;
    if (!msg_parse(json, std::strlen(json), &m)) return;
    fn(&m);
    msg_free(&m);
}

void gen_extra_tone_set(int k, bool has_on, bool on) {
    char buf[64];
    if (has_on)
        std::snprintf(buf, sizeof(buf), "{\"index\": %d, \"on\": %s}", k, on ? "true" : "false");
    else
        std::snprintf(buf, sizeof(buf), "{\"index\": %d}", k);
    handle_with(buf, gen_extra_tone_message);
}

void gen_source_set_on(int k, bool on) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "{\"slot\": %d, \"on\": %s}", k, on ? "true" : "false");
    handle_with(buf, gen_source_message);
}

// The spectrum's FFT length changed (gateway.py, _spectrum_message): a tone locked to a bin moves with it, and plays
// at its new frequency if it is on.
void gen_tone_nfft_changed() {
    if (!g_tone.lock_fft_bin) return;
    gen_resolve_tone_freq();
    if (g_tone.on && G->engine) handle_with("{\"on\": true}", gen_tone_message);
}

// ---- arbitrary table upload to the engine (CMD_TABLE_LOAD = 46) ---------------------------------------------------------

static std::atomic<int64_t> g_table_load_seq{1};

// Upload g_sources[k].table_samples into the engine's staging slot k via a temporary named shared-memory mapping.
// Caller holds gw_lock().
static bool upload_table_to_engine(int k, std::string* err) {
    if (k < 0 || k >= kGenSourceSlots) {
        if (err) *err = "source slot out of range";
        return false;
    }
    GenSource& s = g_sources[k];
    if (s.table_samples.size() < 2) {
        if (err) *err = "no waveform loaded";
        return false;
    }
    if (!G->engine) {
        if (err) *err = "no engine";
        return false;
    }
    const std::vector<float> samples = s.table_samples;  // copy before releasing lock inside gw_cmd
    const uint32_t len = static_cast<uint32_t>(samples.size());
    const int64_t load_id = g_table_load_seq.fetch_add(1);
    const uint32_t engine_pid = G->engine->pid;
    char shm_name[64];
    std::snprintf(shm_name, sizeof(shm_name), "scm-arb-%u-%lld", own_process_id(), static_cast<long long>(load_id));
    const uint64_t bytes = sizeof(ArbTableShmHeader) + static_cast<uint64_t>(len) * sizeof(float);
    SharedMapping m = {};
    char serr[128] = {};
    if (!shm_create(&m, shm_name, bytes, serr, sizeof(serr))) {
        if (err) *err = std::string("could not create table mapping: ") + serr;
        return false;
    }
    ArbTableShmHeader* hdr = static_cast<ArbTableShmHeader*>(m.base);
    std::memcpy(hdr->magic, kMagicArbTable, sizeof(kMagicArbTable));
    hdr->version = kArbTableVersion;
    hdr->length = len;
    std::memcpy(static_cast<char*>(m.base) + sizeof(ArbTableShmHeader), samples.data(),
                static_cast<size_t>(len) * sizeof(float));
    CmdResult r = gw_cmd(CMD_TABLE_LOAD, static_cast<uint32_t>(k), {}, {static_cast<int64_t>(len), load_id}, shm_name,
                         5.0);
    shm_close(&m);
    if (!cmd_ok(&r)) {
        if (err) *err = gw_said(r);
        return false;
    }
    g_sources[k].table_load_id = load_id;
    g_sources[k].table_engine_pid = engine_pid;
    return true;
}

// ---- file playback (plan Section 48.2) --------------------------------------------------------------------------------

// The leading row of the group row k belongs to (k itself for a row that leads or plays alone).
static int stream_lead(int k) {
    const GenSource& s = g_sources[k];
    const int64_t w = s.stream_with;
    if (s.kind != "stream" || w < 0 || w >= kGenInputSlot0 || w == k) return k;
    const GenSource& l = g_sources[w];
    return l.kind == "stream" && l.stream_with < 0 ? static_cast<int>(w) : k;
}

// The rows of the group led by `lead`, in the ring's channel order: the leading row, then the rows that play with it.
static std::vector<int> stream_group(int lead) {
    std::vector<int> g = {lead};
    for (int k = 0; k < kGenInputSlot0; ++k)
        if (k != lead && g_sources[k].kind == "stream" && stream_lead(k) == lead) g.push_back(k);
    return g;
}

static std::vector<std::string> stream_sig(const std::vector<int>& rows) {
    std::vector<std::string> sig;
    for (int r : rows) sig.push_back(std::to_string(r) + "|" + g_sources[r].stream_file + "|" + g_sources[r].stream_channel);
    return sig;
}

// The file a row names, resolved: a file of the data folder, its name relative to it ("speech.wav", "sounds/speech.wav";
// rec_data_file), or an upload. Empty with a reason if not.
static std::string stream_resolve(const std::string& file, std::string* label, std::string* why) {
    if (file.rfind("upload:", 0) == 0) {
        for (const auto& u : g_uploads)
            if (u.first == file && path_is_file(u.second.path)) {
                *label = u.second.label;
                return u.second.path;
            }
        *why = "the uploaded file is no longer there; send it again";
        return "";
    }
    if (file.empty()) {
        *why = "no file chosen";
        return "";
    }
    const std::string path = rec_data_file(record_folder(), file);
    if (path.empty()) {
        *why = file + " is not a name inside the data folder";
        return "";
    }
    if (!path_is_file(path)) {
        *why = file + " is not in the data folder";
        return "";
    }
    *label = file;
    return path;
}

static double row_gain(const GenSource& s) { return std::isfinite(s.gain_db) ? std::pow(10.0, s.gain_db / 20.0) : 1.0; }
static uint32_t row_mask(const GenSource& s) { return s.on ? gen_outputs_mask(s.channels) : 0u; }

// Every row's routing and gain to the group's player (the engine fades a change over one block).
static void stream_route(int lead) {
    StreamRun& run = g_runs[lead];
    if (!run.player) return;
    for (size_t c = 0; c < run.rows.size(); ++c) {
        const GenSource& s = g_sources[run.rows[c]];
        sp_set_channel(run.player.get(), static_cast<uint32_t>(c), row_gain(s), run.rows[c] == lead ? gen_outputs_mask(s.channels) : row_mask(s));
    }
}

static void stream_forget(int lead, const char* state) {
    StreamRun& run = g_runs[lead];
    if (run.player) sp_mark_stopped(run.player.get(), state);
    run = StreamRun{};
}

// Start the group led by `lead` at `start_s` seconds of its files: the player makes and fills the ring, the engine
// opens it (code 47) and plays it in the leading row's slot (code 40, SRK_STREAM). A group that already plays is
// replaced (the engine fades the old source out while the new one starts), its muted rows staying muted; a group that
// starts afresh has every row switched on.
static bool stream_start(int lead, double start_s, std::string* why) {
    const std::vector<int> rows = stream_group(lead);
    if (rows.size() > kPlaybackMaxChannels) {
        *why = "at most " + std::to_string(kPlaybackMaxChannels) + " rows play together";
        return false;
    }
    const StreamStatus* so = output_status();
    if (so == nullptr || so->sample_rate == 0) {
        *why = "no output stream";
        return false;
    }
    GenSource& l = g_sources[lead];
    const bool fresh = g_runs[lead].player == nullptr;
    StreamRequest req;
    req.out_rate = static_cast<double>(so->sample_rate);
    req.rate_mode = arb_rate_mode_parse(l.stream_rate_mode);
    req.loop = l.stream_loop;
    req.start_s = start_s;
    uint32_t all = 0;
    for (int r : rows) {
        GenSource& s = g_sources[r];
        StreamChannelRequest c;
        std::string err;
        c.path = stream_resolve(s.stream_file, &c.label, &err);
        if (c.path.empty()) {
            *why = (r == lead ? "" : "Source " + std::to_string(r + 1) + ": ") + err;
            return false;
        }
        if (!stream_channel_parse(s.stream_channel, &c.file_channel)) {
            *why = "the channel must be 1, 2, ... or mix";
            return false;
        }
        s.stream_label = c.label;
        c.gain = row_gain(s);
        c.mask = r == lead || fresh || s.on ? gen_outputs_mask(s.channels) : 0u;
        all |= gen_outputs_mask(s.channels);
        req.channels.push_back(c);
    }
    std::string name;
    int64_t open_id = 0;
    StreamPlayerPtr player = sp_prepare(req, &name, &open_id, why);
    if (!player) return false;
    CmdResult ro = gw_cmd(CMD_STREAM_OPEN, static_cast<uint32_t>(lead), {}, {open_id}, name.c_str(), 5.0);
    if (!cmd_ok(&ro)) {
        *why = gw_said(ro);
        return false;
    }
    GenSource& lead_row = g_sources[lead];  // the lock was let go during the command: read the row again
    lead_row.table_load_id = open_id;
    GenCommandArgs a = gen_source_command(lead_row);
    a.iargs[1] = all;
    CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(lead), a.args, a.iargs, "", 2.0);
    output_command_sent();
    note_answer(&g_unsure_sources, static_cast<uint32_t>(lead), r);
    if (!cmd_ok(&r)) {
        *why = gw_said(r);
        return false;
    }
    sp_run(player.get());
    StreamRun& run = g_runs[lead];
    if (run.player) sp_mark_stopped(run.player.get(), "replaced");
    run.player = std::move(player);
    run.rows = rows;
    run.sig = stream_sig(rows);
    for (int k : rows) {
        GenSource& s = g_sources[k];
        if (k == lead || fresh) s.on = true;
        s.applied_db = s.gain_db;
        s.info = NAN;
        s.message = k == lead ? std::string(r.reply) : s.on ? "plays with Source " + std::to_string(lead + 1) : "muted";
    }
    g_source_playing |= int64_t(1) << lead;
    G->state_dirty = true;
    return true;
}

static void stream_stop(int lead, const char* said) {
    if (g_runs[lead].player || g_sources[lead].on) {
        CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(lead));
        output_command_sent();
        g_sources[lead].message = gw_said(r);
    }
    const std::vector<int> rows = g_runs[lead].player ? g_runs[lead].rows : stream_group(lead);
    stream_forget(lead, said);
    for (int k : rows) {
        g_sources[k].on = false;
        g_sources[k].applied_db = NAN;
        if (k != lead) g_sources[k].message = "";
    }
    g_source_playing &= ~(int64_t(1) << lead);
    G->state_dirty = true;
}

// A file of two or more channels started on its first channel with `stream_pair`: its second channel gets a row of its
// own that plays with it, unless one plays that file with it already; the leading row takes the lowest of its outputs
// and the new row the next one (the user's wiring, on the diagram, can change both).
static void stream_pair(int lead) {
    GenSource& l = g_sources[lead];
    if (l.stream_channel != "1") return;
    std::string label, why;
    const std::string path = stream_resolve(l.stream_file, &label, &why);
    StreamFileInfo info;
    if (path.empty() || !stream_probe(path, &info) || info.channels < 2) return;
    for (int k = 0; k < kGenInputSlot0; ++k)
        if (k != lead && g_sources[k].kind == "stream" && stream_lead(k) == lead && g_sources[k].stream_file == l.stream_file)
            return;
    genfilter_show_source_row(lead);  // the leading row is shown first, so that the free slot is another
    const int j = genfilter_free_source_slot();
    if (j < 0 || j >= kGenInputSlot0 || j == lead) {
        l.message = "no free row for the file's second channel; it plays its first";
        return;
    }
    const uint32_t mask = gen_outputs_mask(l.channels), every = gen_every_output();
    const uint32_t low = mask & (~mask + 1u);
    const uint32_t next = (low << 1) & every ? low << 1 : low;
    GenSource& s = g_sources[j];
    s.kind = "stream";
    s.stream_file = l.stream_file;
    s.stream_label = label;
    s.stream_channel = "2";
    s.stream_with = lead;
    s.gain_db = l.gain_db;
    s.ramp_ms = l.ramp_ms;
    s.channels = next;
    s.on = true;
    s.message = "";
    l.channels = low;
    genfilter_show_source_row(j);
}

// A file playback row's page message, after its settings were read: on, off, or a change while its group plays
// (routing and gain live; another file, channel or group restarts the group where it is).
static void stream_row_message(int k, bool on_true, bool on_false, bool pair) {
    GenSource& s = g_sources[k];
    const int lead = stream_lead(k);
    StreamRun& run = g_runs[lead];
    const bool playing = run.player != nullptr && g_sources[lead].on;
    if (on_false) {
        if (k == lead) {
            stream_stop(lead, "stopped");
        } else {
            s.on = false;
            s.message = "muted";
            stream_route(lead);
        }
        G->state_dirty = true;
        return;
    }
    if (on_true && !playing) {
        if (pair && k == lead) stream_pair(lead);
        std::string why;
        if (!stream_start(lead, 0.0, &why)) g_sources[lead].message = "refused: " + why;
        return;
    }
    if (!playing) return;  // the settings are kept for its start
    if (on_true) s.on = true;
    if (stream_sig(stream_group(lead)) != run.sig) {  // other files, channels or rows: again from where it is
        const double at = sp_status(run.player.get()).position_s;
        std::string why;
        if (!stream_start(lead, at, &why)) s.message = "refused: " + why;
        return;
    }
    stream_route(lead);
    s.message = k == lead ? "settings applied" : (s.on ? "plays with Source " + std::to_string(lead + 1) : "muted");
    G->state_dirty = true;
}

// Page message {type: "stream", slot, action: "pause" | "play" | "seek" | "loop", position_s, loop}: the transport
// of the group the row belongs to (interfaces.md, Section 12.1); the answer is the leading row's message.
static void stream_message(const Msg* m) {
    int64_t slot = 0;
    if (!msg_int(m, "slot", "stream", &slot)) return;
    if (slot < 0 || slot >= kGenInputSlot0 || g_sources[slot].kind != "stream") return;
    const int lead = stream_lead(static_cast<int>(slot));
    GenSource& l = g_sources[lead];
    StreamRun& run = g_runs[lead];
    const std::string action = mstr(m, "action", "");
    std::string why;
    if (action == "loop") {
        l.stream_loop = mbool(m, "loop", false);
        if (run.player) sp_set_loop(run.player.get(), l.stream_loop);
        l.message = l.stream_loop ? "loops" : "plays once";
    } else if (action == "play" && !run.player) {
        if (!stream_start(lead, mnum(m, "position_s", 0.0), &why)) l.message = "refused: " + why;
    } else if (!run.player) {
        l.message = "not playing";
    } else if (action == "pause" || action == "play") {
        sp_pause(run.player.get(), action == "pause");
        l.message = action == "pause" ? "paused" : "playing";
    } else if (action == "seek") {
        l.message = sp_seek(run.player.get(), mnum(m, "position_s", 0.0), &why) ? "seeking" : "refused: " + why;
    } else {
        gen_not_understood("stream", "ValueError", "no stream action " + action);
        return;
    }
    G->state_dirty = true;
}

// ---- sources (gateway.py, _source) ---------------------------------------------------------------------------------------

void gen_source_message(const Msg* m) {
    std::string kind = kind_of(m);
    int64_t slot = 0;
    if (mhas(m, "slot") && !msg_int(m, "slot", kind.c_str(), &slot)) return;
    int k = static_cast<int>(slot < 0 ? 0 : (slot > kGenSourceSlots - 1 ? kGenSourceSlots - 1 : slot));
    GenSource& s = g_sources[k];
    if (g_hooks.sweep_uses_source && g_hooks.sweep_uses_source(k)) {  // the twin tone of a sweep (Section 26.3)
        s.message = "in use by the sweep on the Sweeps page; the change was not made";
        return;
    }
    yyjson_val* kv = mget(m, "kind");
    std::string why;
    if (unhashable(kv, &why)) {
        gen_not_understood(kind.c_str(), "TypeError", why);
        return;
    }
    if (kv != nullptr && yyjson_is_str(kv) && source_kind_index(yyjson_get_str(kv)) >= 0) s.kind = yyjson_get_str(kv);
    struct IntKey {
        const char* key;
        int64_t* v;
    } ints[] = {{"sub", &s.sub},           {"seed", &s.seed},   {"period", &s.period}, {"order", &s.order},
                {"channels", &s.channels}, {"input", &s.input}, {"demod", &s.demod}};
    for (const IntKey& ik : ints)
        if (mhas(m, ik.key)) *ik.v = trunc64(mnum(m, ik.key, static_cast<double>(*ik.v)));
    if (k >= kGenInputSlot0) {  // an input's row is always the pass-through of its own input
        s.kind = "pass";
        s.input = k - kGenInputSlot0;
    }
    struct NumKey {
        const char* key;
        double* v;
    } nums[] = {{"freq", &s.freq},         {"freq2", &s.freq2},       {"level_db", &s.level_db},
                {"value", &s.value},       {"duty", &s.duty},         {"phase_deg", &s.phase_deg},
                {"length", &s.length},     {"fade_ms", &s.fade_ms},   {"repeat", &s.repeat},
                {"ramp_ms", &s.ramp_ms},   {"gain_db", &s.gain_db},   {"scale", &s.scale},
                {"offset", &s.offset}};
    for (const NumKey& nk : nums)
        if (mhas(m, nk.key)) *nk.v = mnum(m, nk.key, *nk.v);
    // The bursts change only with "Set the bursts" (a message with `burst`), and are stored only when valid.
    bool burst = mhas(m, "burst");
    double period = burst ? mnum(m, "burst_period", s.burst_period) : s.burst_period;
    double on_s = burst ? mnum(m, "burst_on", s.burst_on) : s.burst_on;
    struct TextKey {
        const char* key;
        std::string* v;
    } texts[] = {{"stream_file", &s.stream_file}, {"stream_channel", &s.stream_channel},
                 {"stream_rate_mode", &s.stream_rate_mode}};
    for (const TextKey& tk : texts)
        if (mhas(m, tk.key)) *tk.v = mstr(m, tk.key, tk.v->c_str());
    if (mhas(m, "stream_with")) s.stream_with = trunc64(mnum(m, "stream_with", -1.0));
    if (mhas(m, "stream_loop")) s.stream_loop = mbool(m, "stream_loop", s.stream_loop);
    yyjson_val* tl = mget(m, "tones");
    if (tl != nullptr && yyjson_is_arr(tl)) {
        s.tones.clear();
        size_t i, n;
        yyjson_val* e;
        yyjson_arr_foreach(tl, i, n, e) {
            if (i >= 4) break;
            if (yyjson_is_arr(e) && yyjson_arr_size(e) == 2)
                s.tones.push_back({vnum(yyjson_arr_get(e, 0), 1000.0), vnum(yyjson_arr_get(e, 1), -20.0)});
        }
    }
    // The multitone's standard signal (framework_plan.md, Section 123): the name the pages' Signal list shows, kept
    // with the tones it came with; tones sent without it make the source a custom one.
    if (mhas(m, "signal"))
        s.signal = mstr(m, "signal", "");
    else if (tl != nullptr && yyjson_is_arr(tl))
        s.signal.clear();
    // A pulse set by its width (framework_plan.md, Section 126.7): `pulse_width` in samples of the output or in
    // microseconds (`pulse_unit` "samples" or "us"), 0 for none. While it is set, the square's duty follows it at every
    // change, d = w f / fs or w 1e-6 f, so that the width stays put when the frequency changes; a width not shorter
    // than the period is refused, and nothing is sent.
    if (mhas(m, "pulse_width")) {
        const double w = mnum(m, "pulse_width", s.pulse_width);
        s.pulse_width = std::isfinite(w) && w > 0.0 ? w : 0.0;
    }
    if (mhas(m, "pulse_unit")) s.pulse_unit = mstr(m, "pulse_unit", s.pulse_unit.c_str()) == "us" ? "us" : "samples";
    if (s.kind == "wave" && s.sub == 0 && s.pulse_width > 0.0) {
        const StreamStatus* so = output_status();
        const double fs = so != nullptr && so->sample_rate > 0 ? static_cast<double>(so->sample_rate) : 0.0;
        const double seconds = s.pulse_unit == "us" ? s.pulse_width * 1e-6 : (fs > 0.0 ? s.pulse_width / fs : NAN);
        const double d = seconds * s.freq;
        if (std::isfinite(d) && !(d < 1.0)) {
            s.message = "pulse width refused: not shorter than the period";
            G->state_dirty = true;
            return;
        }
        if (std::isfinite(d) && d > 0.0) s.duty = d;  // no output stream yet: the duty follows at the next change
    }
    if (!G->engine) {
        s.message = "no engine";
        return;
    }
    if (s.kind == "stream" && !burst) {
        yyjson_val* sv = mget(m, "on");
        stream_row_message(k, sv != nullptr && yyjson_is_bool(sv) && yyjson_get_bool(sv),
                           sv != nullptr && yyjson_is_bool(sv) && !yyjson_get_bool(sv), mbool(m, "stream_pair", false));
        return;
    }
    if (s.kind != "stream" && g_runs[k].player) stream_forget(k, "replaced");  // the row became another kind
    if (burst && s.kind == "stream") {
        s.message = "bursts do not apply to file playback";
        return;
    }
    if (burst) {
        if (period < 0 || (period > 0 && !(0 < on_s && on_s <= period))) {
            s.message = "bursts refused: the on time must be above 0 and at most the period; the previous stay";
            return;
        }
        if (!s.on) {  // nothing plays in that slot: the bursts start with the source (sent after its set)
            s.burst_period = period;
            s.burst_on = on_s;
            s.message = period > 0 ? "bursts kept; they start with the source" : "bursts off";
            return;
        }
        CmdResult r = gw_cmd(CMD_SOURCE_BURST, static_cast<uint32_t>(k), {period, on_s});
        output_command_sent();
        if (cmd_ok(&r)) {
            s.burst_period = period;
            s.burst_on = on_s;
            s.message = period > 0 ? std::string(r.reply) : "bursts off";
        } else {
            s.message = std::string("bursts refused: ") + r.reply + "; the previous stay";
        }
        return;
    }
    yyjson_val* onv = mget(m, "on");
    if (onv != nullptr && yyjson_is_bool(onv) && !yyjson_get_bool(onv)) {
        CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
        output_command_sent();
        note_answer(&g_unsure_sources, static_cast<uint32_t>(k), r);
        if (cmd_ok(&r)) {
            s.on = false;
            s.applied_db = NAN;
        }
        s.message = gw_said(r);
        return;
    }
    bool on_true = onv != nullptr && yyjson_is_bool(onv) && yyjson_get_bool(onv);
    bool on_none = onv == nullptr || yyjson_is_null(onv);
    if (on_true || (s.on && on_none)) {
        if (s.kind == "table") {
            if (s.table_samples.size() < 2) {
                s.message = "refused: no waveform loaded";
                return;
            }
            const StreamStatus* so = output_status();
            const double out_fs = so && so->sample_rate > 0 ? static_cast<double>(so->sample_rate) : 0.0;
            // Re-prepare if output sample rate changed since loading (e.g. device reopened at another rate).
            if (out_fs > 0.0 && s.table_raw.samples.size() >= 2 && s.table_raw.sample_rate > 0.0 &&
                std::fabs(out_fs - s.table_play_rate) > 0.5) {
                ArbPrepared prep;
                const bool is_dim_preset = s.table_source == "preset" &&
                                           (s.table_name == "dim30" || s.table_name == "dim100");
                const bool is_jtest_preset = s.table_source == "preset" &&
                                             (s.table_name == "jtest16" || s.table_name == "jtest24");
                if (is_jtest_preset) {  // 192 samples at the new rate, unchanged (plan Section 48.3)
                    ArbDecoded fresh;
                    if (!arb_preset(s.table_name, &fresh, out_fs) ||
                        !arb_prepare(fresh, out_fs, ARB_RATE_NATIVE, false, kMaxArbTable, &prep)) {
                        s.message = "refused: " + (fresh.error.empty() ? prep.error : fresh.error);
                        return;
                    }
                    s.table_raw = std::move(fresh);
                    s.sub = 1;
                    prep.note = s.table_name == "jtest16" ? "J-test, 16 bit: fs/4 at -3.01 dBFS + fs/192 at 1 LSB; bit-exact in exclusive mode at 16 bit" : "J-test, 24 bit: fs/4 at -3.01 dBFS + fs/192 at 1 LSB; bit-exact in exclusive mode at 24 bit";
                } else if (is_dim_preset) {
                    ArbDecoded fresh;
                    if (!arb_preset(s.table_name, &fresh, out_fs) ||
                        !arb_prepare(fresh, out_fs, ARB_RATE_NATIVE, s.table_normalize, kMaxArbTable, &prep)) {
                        s.message = "refused: " + (fresh.error.empty() ? prep.error : fresh.error);
                        return;
                    }
                    s.table_raw = std::move(fresh);
                    if (s.table_raw.sample_rate > 0.0) {
                        s.sub = 1;
                    } else {
                        s.sub = 0;
                        s.freq = 150.0;
                    }
                    prep.note = s.table_name == "dim30" ? "3.15 kHz square (30 kHz pole) + 15 kHz sine, 4:1"
                                                        : "3.15 kHz square (100 kHz pole) + 15 kHz sine, 4:1";
                } else if (!arb_prepare(s.table_raw, out_fs, arb_rate_mode_parse(s.table_rate_mode),
                                        s.table_normalize, kMaxArbTable, &prep)) {
                    s.message = "refused: " + prep.error;
                    return;
                }
                s.table_samples = std::move(prep.samples);
                s.table_len = static_cast<int64_t>(s.table_samples.size());
                s.table_play_rate = prep.play_rate;
                s.table_peak = prep.peak;
                s.table_raw_peak = prep.raw_peak;
                s.table_rms = prep.rms;
                s.table_crest = prep.crest;
                s.table_resampled = prep.resampled;
                s.table_note = prep.note;
                s.table_load_id = 0;
            }
            if (s.table_load_id == 0 || s.table_engine_pid != G->engine->pid) {
                std::string uerr;
                if (!upload_table_to_engine(k, &uerr)) {
                    s.message = uerr;
                    return;
                }
            }
        }
        GenCommandArgs a = gen_source_command(s);
        CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(k), a.args, a.iargs, a.text.c_str(), 2.0);
        note_answer(&g_unsure_sources, static_cast<uint32_t>(k), r);
        if (cmd_ok(&r)) {
            s.on = true;
            double amp = r.results[1];
            if (s.kind == "dc" || s.kind == "control")
                s.applied_db = NAN;
            else if (rms_kind(s.kind))
                s.applied_db = amp > 0 ? 20.0 * std::log10(amp * std::sqrt(2.0)) : NAN;
            else
                s.applied_db = amp > 0 ? 20.0 * std::log10(amp) : NAN;
            s.info = r.results[2];
            g_source_playing |= int64_t(1) << k;
        }
        s.message = gw_said(r);
        if (cmd_ok(&r) && s.burst_period > 0) {
            // a source set makes a new source in the engine, without bursts: send them again (the generator applies
            // the two commands in order, so the bursts take hold from the new source's start)
            CmdResult rb = gw_cmd(CMD_SOURCE_BURST, static_cast<uint32_t>(k), {s.burst_period, s.burst_on});
            if (!cmd_ok(&rb)) {
                s.burst_period = 0.0;
                s.burst_on = 0.0;
                s.message += std::string("; bursts refused (") + rb.reply + "), so it plays continuously";
            }
        }
        output_command_sent();  // after the bursts too, so that the reference is asked for once the source plays
    }
}

// ---- the input's processing, the output, the devices, the counters ------------------------------------------------------

static bool device_text(const Msg* m, std::string* device) {  // str(m.get("device") or ""), at most 63 bytes
    yyjson_val* v = mget(m, "device");
    yyjson_val* truthy = nullptr;
    if (v != nullptr && !yyjson_is_null(v)) {
        bool t = yyjson_is_bool(v)  ? yyjson_get_bool(v)
                 : yyjson_is_num(v) ? yyjson_get_num(v) != 0
                 : yyjson_is_str(v) ? yyjson_get_len(v) > 0
                 : yyjson_is_arr(v) ? yyjson_arr_size(v) > 0
                                    : yyjson_obj_size(v) > 0;
        if (t) truthy = v;
    }
    if (truthy == nullptr)
        *device = "";
    else if (yyjson_is_str(truthy))
        *device = std::string(yyjson_get_str(truthy), yyjson_get_len(truthy));
    else
        *device = gen_py_repr(truthy);
    return device->size() <= 63;
}

// The page's requests about Windows' processing of the input (interfaces.md Section 17.3).
static void input_message(const Msg* m) {
    yyjson_val* av = mget(m, "action");
    bool is_str = av != nullptr && yyjson_is_str(av);
    std::string action = is_str ? yyjson_get_str(av) : "";
    if (action == "open_settings") {  // Windows' sound settings, on the engine's computer
#ifdef _WIN32
        HINSTANCE h = ShellExecuteA(nullptr, "open", "ms-settings:sound", nullptr, nullptr, SW_SHOWNORMAL);
        intptr_t code = reinterpret_cast<intptr_t>(h);
        if (code > 32)
            G->input_message = "Windows' sound settings opened on the engine's computer";
        else
            G->input_message = "could not open the sound settings: error " + std::to_string(static_cast<long long>(code));
#else
        G->input_message = "could not open the sound settings: not on Windows";
#endif
        return;
    }
    if (!G->engine) {
        G->input_message = "no engine";
        return;
    }
    CmdResult r;
    if (action == "raw" || action == "default" || action == "exclusive" || action == "asio") {
        const int64_t mode = action == "raw"       ? kInputSharedRaw
                             : action == "default" ? kInputSharedDefault
                             : action == "asio"    ? kStreamAsio
                                                   : kInputExclusive;
        std::string device;  // an endpoint identifier from the device list; empty: the same one
        if (!device_text(m, &device)) {
            G->input_message = "endpoint identifier too long for the command";
            return;
        }
        // the exclusive-mode rate the page asks (Hz; absent or 0: the one asked so far), args[0] of code 60
        const double rate = mhas(m, "rate") ? mnum(m, "rate", 0.0) : 0.0;
        // the buffer the page asks, args[1] (ms, frames on ASIO; absent or 0: the one asked so far; negative: the
        // default; framework_plan.md, Section 110.19)
        const double buffer = mhas(m, "buffer") ? mnum(m, "buffer", 0.0) : 0.0;
        // the reopening takes up to some seconds: the pages say so until the engine answers (usability review 5.3)
        G->input_message = "reopening the input";
        G->state_dirty = true;
        // without a rate or a buffer the command has no args, as before (the engine reads them as 0)
        r = rate != 0 || buffer != 0 ? gw_cmd(CMD_INPUT_REOPEN, 0, {rate, buffer}, {mode}, device.c_str(), 10.0)
                                     : gw_cmd(CMD_INPUT_REOPEN, 0, {}, {mode}, device.c_str(), 10.0);
        // a pick of the Settings dialog, kept for the next start (framework_plan.md, Section 185.13); a preset's
        // reopening, or the kept pick's own at start, is no pick
        if (cmd_ok(&r) && !preset_loading() && !preset_pick_busy()) preset_pick_save();
    } else if (action == "sysfx_off") {
        yyjson_val* c = mget(m, "consent");
        if (!(c != nullptr && yyjson_is_true(c))) {  // the page asks the user first; without the answer, nothing happens
            G->input_message = "switching the enhancements off needs your consent";
            return;
        }
        r = gw_cmd(CMD_SYSFX_DISABLE, 0, {}, {1}, "", 10.0);
    } else if (action == "sysfx_restore") {
        r = gw_cmd(CMD_SYSFX_RESTORE, 0, {}, {}, "", 10.0);
    } else {
        return;
    }
    bool ok = r.status == CS_DONE && r.result_code == 0;
    if (action == "sysfx_off")
        g_sysfx_by_us = ok;
    else if (action == "sysfx_restore" && ok)
        g_sysfx_by_us = false;
    G->input_message = reply_or_status(r);
    // a new rate on a card the output also uses reopened the output too (code 60, interfaces.md, Section 17.6), and so
    // does a move onto an ASIO driver or off it, done or not (framework_plan.md, Section 110.19): the engine made the
    // generator again, so every tone and source has stopped, as after an output reopen
    if (std::strcmp(r.reply, "input and output reopened") == 0 ||
        std::strcmp(r.reply, "rate change failed, stopped") == 0 ||
        std::strcmp(r.reply, "ASIO failed; see the console") == 0 ||
        std::strcmp(r.reply, "reopen failed; ASIO as before") == 0) outputs_off(true);
}

static void outputs_off(bool clear_messages) {
    g_tone.on = false;
    g_tone.applied_dbfs = NAN;
    if (clear_messages) g_tone.message = "";
    for (GenTone& t : g_tones) {
        t.on = false;
        t.applied_dbfs = NAN;
        if (clear_messages) t.message = "";
    }
    for (GenSource& s : g_sources) {
        s.on = false;
        s.applied_db = NAN;
        if (clear_messages) s.message = "";
    }
    for (int k = 0; k < kGenSourceSlots; ++k) stream_forget(k, "stopped");  // the engine plays nothing any more
    g_source_playing = 0;
}

// The page's request to reopen the output, on another endpoint or in another mode (Section 17.6). The engine makes the
// generator again, so every tone and source stops.
static void output_message(const Msg* m) {
    if (!G->engine) {
        G->output_message = "no engine";
        return;
    }
    const int64_t mode = mstr_is(m, "mode", "exclusive") ? kOutputExclusive
                         : mstr_is(m, "mode", "asio")    ? kStreamAsio
                                                         : kOutputShared;
    std::string device;
    if (!device_text(m, &device)) {
        G->output_message = "endpoint identifier too long for the command";
        return;
    }
    // the exclusive-mode rate the page asks (Hz; absent or 0: the one asked so far), args[0] of code 64
    const double rate = mhas(m, "rate") ? mnum(m, "rate", 0.0) : 0.0;
    // the buffer, args[1], as for the input
    const double buffer = mhas(m, "buffer") ? mnum(m, "buffer", 0.0) : 0.0;
    CmdResult r = rate != 0 || buffer != 0
                      ? gw_cmd(CMD_OUTPUT_REOPEN, 0, {rate, buffer}, {mode}, device.c_str(), 10.0)
                      : gw_cmd(CMD_OUTPUT_REOPEN, 0, {}, {mode}, device.c_str(), 10.0);
    if (cmd_ok(&r) && !preset_loading() && !preset_pick_busy()) preset_pick_save();  // as for the input
    outputs_off(true);
    G->output_message = reply_or_status(r);
}

// Page message {type: "latency", low_latency: true or false}: shared streams in AAudio's low-latency performance mode
// on Android, or in its ordinary mode (code 101, the Settings dialog's checkbox). The engine keeps it for the streams
// it opens next; the page then reopens the shared streams that are open, as for any choice of the dialog.
static void latency_message(const Msg* m) {
    if (!G->engine) return;
    yyjson_val* v = mget(m, "low_latency");
    if (v == nullptr || !yyjson_is_bool(v)) return;
    const CmdResult r = gw_cmd(CMD_STREAM_LATENCY, 0, {}, {yyjson_is_true(v) ? 1 : 0}, "", 5.0);
    if (!cmd_ok(&r)) gw_log("low latency not set: %s", reply_or_status(r).c_str());
    G->state_dirty = true;
}

// List the endpoints again (code 63), for example after a device was plugged in.
static void devices_message(const Msg* m) {
    if (!G->engine || !mstr_is(m, "action", "refresh")) return;
    gw_cmd(CMD_DEVICES_REFRESH, 0, {}, {}, "", 10.0);
}

// Page message {type: "counters", action: "reset", streams: "input", "output" or "both"}: the streams' health counters
// (packets, gaps, discontinuities, time-stamp errors, repeats, corrections, underruns, clipped samples) back to zero,
// each zeroed by its stream's own thread at the next packet (command 66). The reply is kept in the state as
// counters_message.
static void counters_message(const Msg* m) {
    if (!mstr_is(m, "action", "reset")) return;
    std::string why;
    if (unhashable(mget(m, "streams"), &why)) {
        gen_not_understood(kind_of(m).c_str(), "TypeError", why);
        return;
    }
    int64_t which = mstr_is(m, "streams", "input") ? 1 : mstr_is(m, "streams", "output") ? 2 : 3;
    CmdResult r = gw_cmd(CMD_COUNTERS_RESET, 0, {}, {which});
    // The frames of the input that the gateway's own reader missed (the main page's readout, missed_frames) start
    // again with the input's counters, so that the main page's warning of them goes with Reset counters
    // (ui_audit.md, MAIN-3).
    if (cmd_ok(&r) && (which & 1) != 0) G->reader.missed_total = 0;
    // the input's runs of exact zeros, counted here from the engine's events, start again with its counters
    // (framework_plan.md, Section 77)
    if (cmd_ok(&r) && (which & 1) != 0) zero_runs_clear(&G->zero_runs);
    const char* name = which == 1 ? "input" : which == 2 ? "output" : "input and output";
    G->counters_message = cmd_ok(&r) ? std::string(name) + " counters reset at " + clock_text()
                                     : std::string(name) + " counters: " + r.reply;
    G->state_dirty = true;
}

// ---- the pass-through (gateway.py, _pass_send, _pass_message, _poll_pass, _pass_state) ---------------------------------

static CmdResult pass_send() {
    GenCommandArgs a = gen_pass_command(g_pass);
    return gw_cmd_v(CMD_PASS_SET, 0, a.args, a.iargs, "", 2.0);
}

// The pass-through's settings from the page (code 44): margin, latency (0: the least) and gain limit. The engine
// measures the offset again; the gain limit holds for the pass-through sources started after it.
static void pass_message(const Msg* m) {
    GenPass& p = g_pass;
    double old[3] = {p.margin_ms, p.latency_ms, p.gain_limit_db};
    if (mhas(m, "margin_ms")) p.margin_ms = mnum(m, "margin_ms", p.margin_ms);
    if (mhas(m, "latency_ms")) p.latency_ms = mnum(m, "latency_ms", p.latency_ms);
    if (mhas(m, "gain_limit_db")) p.gain_limit_db = mnum(m, "gain_limit_db", p.gain_limit_db);
    if (!G->engine) {
        p.message = "no engine";
        return;
    }
    CmdResult r = pass_send();
    if (!cmd_ok(&r)) {
        p.margin_ms = old[0];
        p.latency_ms = old[1];
        p.gain_limit_db = old[2];
    }
    p.message = gw_said(r);
    G->state_dirty = true;
}

// The tones and sources in doubt (note_answer, above) are set as the engine has them: the engine answers a status
// (code 43) only after carrying out every earlier command, so the next answered status says what came of a command
// that got no answer in time (race_audit.md, RACE-5).
static const char* const kLateOn = "on: the engine started it, but its answer did not reach the page";
static const char* const kLateOff = "off: the engine switched it off, but its answer did not reach the page";

static void follow_engine(int64_t playing, uint32_t tones) {
    for (uint32_t t = 0; t < 4; ++t) {
        if (!(g_unsure_tones >> t & 1u)) continue;
        g_unsure_tones &= ~(1u << t);
        if (t == 0 && g_hooks.sweep_uses_tone0 && g_hooks.sweep_uses_tone0()) continue;  // the sweep's tone now
        GenTone& tn = t == 0 ? g_tone : g_tones[t - 1];
        const bool on = (tones >> t & 1u) != 0;
        if (tn.on == on) continue;
        tn.on = on;
        if (!on) tn.applied_dbfs = NAN;
        tn.message = on ? kLateOn : kLateOff;
        gw_log("tone %u %s: the engine carried out a command whose answer did not reach the page", t + 1,
               on ? "on" : "off");
        G->state_dirty = true;
    }
    for (int k = 0; k < kGenSourceSlots; ++k) {
        if (!(g_unsure_sources >> k & 1u)) continue;
        g_unsure_sources &= ~(1u << k);
        GenSource& s = g_sources[k];
        const bool on = (playing >> k & 1) != 0;
        if (s.on == on) continue;
        if (on && s.kind == "stream" && !g_runs[k].player) {  // a file started late, with nothing feeding it
            gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
            g_sources[k].message = "stopped: the engine started the file, but its answer did not reach the page, and "
                                   "nothing feeds it";
        } else {
            s.on = on;
            if (!on) s.applied_db = NAN;
            s.message = on ? kLateOn : kLateOff;
        }
        gw_log("source %d %s: the engine carried out a command whose answer did not reach the page", k + 1,
               on ? "on" : "off");
        G->state_dirty = true;
    }
}

// Which sources play (code 43): a source switched on that no longer plays has ended (a sweep played once); the status
// also carries the slots with a filter (Section 25.3).
static void poll_sources() {
    CmdResult r = gw_cmd(CMD_SOURCE_STATUS);
    if (!cmd_ok(&r)) return;
    int64_t playing = trunc64(r.results[0]);
    uint32_t bits = static_cast<uint32_t>(trunc64(r.results[2]));
    if (!genfilter_has_bits() || bits != genfilter_bits()) {
        genfilter_set_bits(true, bits);
        G->state_dirty = true;
    }
    follow_engine(playing, static_cast<uint32_t>(trunc64(r.results[3])));  // after a command without an answer
    if (playing != g_source_playing) {
        g_source_playing = playing;
        for (int k = 0; k < kGenSourceSlots; ++k) {
            GenSource& s = g_sources[k];
            // a file playback row that plays with another plays in that row's engine source, not in its own slot
            const bool member = s.kind == "stream" && stream_lead(k) != k && g_runs[stream_lead(k)].player != nullptr;
            if (s.on && !(playing >> k & 1) && !member) {
                s.on = false;  // a sweep played once has ended
                s.message = "ended";
            }
        }
        G->state_dirty = true;
    }
    // file playback: a group whose source ended (the end of its files) is over; one that plays moves on in the rows
    for (int k = 0; k < kGenSourceSlots; ++k) {
        if (!g_runs[k].player) continue;
        if (!(playing >> k & 1) && !g_sources[k].on) {
            for (int row : g_runs[k].rows)
                if (row != k) {
                    g_sources[row].on = false;
                    g_sources[row].message = "ended";
                }
            stream_forget(k, "ended");
        }
        G->state_dirty = true;
    }
}

// The pass-through's status (code 45, targets 0 and 1) while a pass-through source plays.
static void poll_pass() {
    GenPass& p = g_pass;
    bool any = false;
    for (const GenSource& s : g_sources) any = any || (s.on && s.kind == "pass");
    if (!any) {
        if (p.state != "off") {
            p.state = "off";
            p.L = p.D = p.latency_now_ms = p.headroom_ms = p.headroom_min_ms = p.drift = p.least = NAN;
            G->state_dirty = true;
        }
        return;
    }
    CmdResult r0 = gw_cmd(CMD_PASS_STATUS, 0);
    CmdResult r1 = gw_cmd(CMD_PASS_STATUS, 1);
    if (!(cmd_ok(&r0) && cmd_ok(&r1))) return;
    const StreamStatus* so = output_status();
    double fs = so != nullptr && static_cast<double>(so->sample_rate) > 0 ? static_cast<double>(so->sample_rate) : 48000.0;
    int64_t code = trunc64(r0.results[0]);
    std::string st = code >= 0 && code < 6 ? kPassStates[code] : "?";
    double ms = 1000.0 / fs;
    bool playing = st == "playing";
    p.state = st;
    p.missing = trunc64(r0.results[3]);
    p.L = (playing || st == "refused") ? static_cast<double>(trunc64(r0.results[1])) : NAN;
    p.D = playing ? r0.results[2] : NAN;
    p.latency_now_ms = playing ? r0.results[2] * ms : NAN;
    p.least = st != "off" ? static_cast<double>(trunc64(r1.results[0])) : NAN;
    p.headroom_ms = playing ? r1.results[1] * ms : NAN;
    p.headroom_min_ms = playing ? r1.results[2] * ms : NAN;
    p.drift = playing ? static_cast<double>(trunc64(r1.results[3])) : NAN;
    const char* ds = g_hooks.delta_source ? g_hooks.delta_source() : "none";
    p.delta_measured = std::strcmp(ds, "none") != 0;
    G->state_dirty = true;
}

// ---- the parts the core calls ---------------------------------------------------------------------------------------------

bool gen_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "tone") == 0) {
        int64_t idx = trunc64(mnum(m, "index", 0));
        if (idx >= 1 && idx <= 3)
            gen_extra_tone_message(m);
        else
            gen_tone_message(m);
    } else if (std::strcmp(kind, "fra_outputs") == 0) {  // from the generator page's wiring or the FRA page's boxes
        double v = std::trunc(mnum(m, "mask", 0));
        double r = std::fmod(v, 4294967296.0);
        if (r < 0) r += 4294967296.0;
        // 0, no output ticked, is the FRA's external mode (framework_plan.md, Sections 176.8 to 176.10; interfaces.md,
        // Section 13.14): the Stepped sine then runs free and plays nothing. A message without a mask changes nothing.
        if (mhas(m, "mask")) {
            g_fra_outputs = static_cast<uint32_t>(r);
            G->state_dirty = true;
        }
    } else if (std::strcmp(kind, "input") == 0) {
        input_message(m);
    } else if (std::strcmp(kind, "output") == 0) {
        output_message(m);
    } else if (std::strcmp(kind, "latency") == 0) {
        latency_message(m);
    } else if (std::strcmp(kind, "devices") == 0) {
        devices_message(m);
    } else if (std::strcmp(kind, "source") == 0) {
        gen_source_message(m);
    } else if (std::strcmp(kind, "stream") == 0) {
        stream_message(m);
    } else if (std::strcmp(kind, "passthrough") == 0) {
        pass_message(m);
    } else if (std::strcmp(kind, "counters") == 0) {
        counters_message(m);
    } else {
        return false;
    }
    return true;
}

static void set_opt(yyjson_mut_doc* d, yyjson_mut_val* o, const char* key, double v) { jset_num_or_null(d, o, key, v); }

static void set_opt_int(yyjson_mut_doc* d, yyjson_mut_val* o, const char* key, double v) {
    if (std::isfinite(v))
        jset_int(d, o, key, static_cast<int64_t>(v));
    else
        jset_null(d, o, key);
}

// path: the tone's place in the state message, for the tag of its reply (reply.h).
static yyjson_mut_val* tone_json(yyjson_mut_doc* d, const GenTone& t, bool first, const std::string& path) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "on", t.on);
    set_opt(d, o, "freq_hz", t.freq_hz);
    if (first) {
        set_opt(d, o, "requested_freq_hz", t.requested_freq_hz);
        jset_bool(d, o, "lock_fft_bin", t.lock_fft_bin);
        if (t.fft_bin >= 0)
            jset_int(d, o, "fft_bin", t.fft_bin);
        else
            jset_null(d, o, "fft_bin");
    }
    set_opt(d, o, "dbfs", t.dbfs);
    jset_int(d, o, "channels", t.channels);
    set_opt(d, o, "applied_dbfs", t.applied_dbfs);
    jset_reply(d, o, "message", t.message, path + ".message");
    set_opt(d, o, "phase_deg", t.phase_deg);
    return o;
}

static yyjson_mut_val* source_json(yyjson_mut_doc* d, const GenSource& s, bool playing, const std::string& path) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "kind", s.kind);
    jset_int(d, o, "sub", s.sub);
    set_opt(d, o, "freq", s.freq);
    set_opt(d, o, "freq2", s.freq2);
    set_opt(d, o, "level_db", s.level_db);
    set_opt(d, o, "value", s.value);
    set_opt(d, o, "duty", s.duty);
    set_opt(d, o, "phase_deg", s.phase_deg);
    jset_int(d, o, "seed", s.seed);
    jset_int(d, o, "period", s.period);
    jset_int(d, o, "order", s.order);
    set_opt(d, o, "length", s.length);
    set_opt(d, o, "fade_ms", s.fade_ms);
    set_opt(d, o, "repeat", s.repeat);
    set_opt(d, o, "ramp_ms", s.ramp_ms);
    yyjson_mut_val* tl = yyjson_mut_arr(d);
    for (const auto& t : s.tones) {
        yyjson_mut_val* pair = yyjson_mut_arr(d);
        yyjson_mut_arr_append(pair, std::isfinite(t.first) ? yyjson_mut_real(d, t.first) : yyjson_mut_null(d));
        yyjson_mut_arr_append(pair, std::isfinite(t.second) ? yyjson_mut_real(d, t.second) : yyjson_mut_null(d));
        yyjson_mut_arr_append(tl, pair);
    }
    jset_val(d, o, "tones", tl);
    if (s.kind == "multitone" && !s.signal.empty()) jset_str(d, o, "signal", s.signal);  // none for a custom one
    if (s.pulse_width > 0.0) {  // a pulse set by its width; none while the duty is set directly
        set_opt(d, o, "pulse_width", s.pulse_width);
        jset_str(d, o, "pulse_unit", s.pulse_unit);
    }
    jset_int(d, o, "channels", s.channels);
    jset_bool(d, o, "on", s.on);
    set_opt(d, o, "gain_db", s.gain_db);
    jset_int(d, o, "input", s.input);
    jset_int(d, o, "demod", s.demod);
    set_opt(d, o, "scale", s.scale);
    set_opt(d, o, "offset", s.offset);
    set_opt(d, o, "burst_period", s.burst_period);
    set_opt(d, o, "burst_on", s.burst_on);
    set_opt(d, o, "applied_db", s.applied_db);
    set_opt(d, o, "info", s.info);
    jset_reply(d, o, "message", s.message, path + ".message");
    jset_bool(d, o, "playing", playing);
    if (s.kind == "table" || s.table_len > 0) {
        jset_str(d, o, "table_name", s.table_name);
        jset_str(d, o, "table_format", s.table_format);
        jset_str(d, o, "table_source", s.table_source);
        jset_str(d, o, "table_rate_mode", s.table_rate_mode);
        jset_int(d, o, "table_channel", s.table_channel);
        jset_bool(d, o, "table_normalize", s.table_normalize);
        jset_int(d, o, "table_len", s.table_len);
        set_opt(d, o, "table_source_rate", s.table_source_rate);
        set_opt(d, o, "table_play_rate", s.table_play_rate);
        set_opt(d, o, "table_peak", s.table_peak);
        set_opt(d, o, "table_raw_peak", s.table_raw_peak);
        set_opt(d, o, "table_rms", s.table_rms);
        set_opt(d, o, "table_crest", s.table_crest);
        jset_bool(d, o, "table_resampled", s.table_resampled);
        jset_str(d, o, "table_note", s.table_note);
    }
    if (s.kind == "stream") {
        const int k = static_cast<int>(&s - g_sources);
        jset_str(d, o, "stream_file", s.stream_file);
        jset_str(d, o, "stream_label", s.stream_label);
        jset_str(d, o, "stream_channel", s.stream_channel);
        jset_int(d, o, "stream_with", s.stream_with);
        jset_str(d, o, "stream_rate_mode", s.stream_rate_mode);
        jset_bool(d, o, "stream_loop", s.stream_loop);
        const int lead = k >= 0 && k < kGenSourceSlots ? stream_lead(k) : k;
        jset_int(d, o, "stream_lead", lead);
        const StreamRun* run = lead >= 0 && lead < kGenSourceSlots && g_runs[lead].player ? &g_runs[lead] : nullptr;
        if (run != nullptr) {
            const StreamStatusView v = sp_status(run->player.get());
            jset_str(d, o, "stream_state", v.state);
            jset_num(d, o, "stream_position_s", v.position_s);
            jset_num(d, o, "stream_duration_s", v.duration_s);
            jset_num(d, o, "stream_fill_s", v.fill_s);
            jset_int(d, o, "stream_underruns", static_cast<int64_t>(v.underruns));
            jset_int(d, o, "stream_starved_frames", static_cast<int64_t>(v.starved_frames));
            jset_bool(d, o, "stream_paused", v.paused);
            jset_str(d, o, "stream_error", v.error);
            const auto at = std::find(run->rows.begin(), run->rows.end(), k);
            const size_t c = static_cast<size_t>(at - run->rows.begin());
            if (at != run->rows.end() && c < v.file_of.size() && v.file_of[c] >= 0 &&
                static_cast<size_t>(v.file_of[c]) < v.files.size()) {
                const StreamFileView& f = v.files[static_cast<size_t>(v.file_of[c])];
                jset_str(d, o, "stream_format", f.format);
                jset_num(d, o, "stream_file_rate", f.rate);
                jset_int(d, o, "stream_file_channels", f.channels);
                jset_num(d, o, "stream_file_s", f.duration_s);
                jset_str(d, o, "stream_note", f.note);
            }
        } else {
            jset_str(d, o, "stream_state", "stopped");
        }
    }
    return o;
}

// The pass-through's settings and status, with the warning of an acoustic loop: an input that is a microphone and an
// output that is a loudspeaker, by their names (interfaces.md, Section 23.4).
static yyjson_mut_val* pass_json(yyjson_mut_doc* d) {
    const GenPass& p = g_pass;
    yyjson_mut_val* o = yyjson_mut_obj(d);
    set_opt(d, o, "margin_ms", p.margin_ms);
    set_opt(d, o, "latency_ms", p.latency_ms);
    set_opt(d, o, "gain_limit_db", p.gain_limit_db);
    jset_reply(d, o, "message", p.message, "passthrough.message");
    jset_str(d, o, "state", p.state);
    set_opt_int(d, o, "L", p.L);
    set_opt(d, o, "D", p.D);
    set_opt(d, o, "latency_now_ms", p.latency_now_ms);
    jset_int(d, o, "missing", p.missing);
    set_opt_int(d, o, "least", p.least);
    set_opt(d, o, "headroom_ms", p.headroom_ms);
    set_opt(d, o, "headroom_min_ms", p.headroom_min_ms);
    set_opt_int(d, o, "drift", p.drift);
    jset_bool(d, o, "delta_measured", p.delta_measured);
    bool acoustic = false;
    if (G->have_state) {
        int i = gw_input_slot(), oo = gw_output_slot();
        if (i >= 0 && oo >= 0) {
            auto lower = [](std::string s) {
                for (char& c : s)
                    if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
                return s;
            };
            const StreamStatus &si = G->state.streams[i], &so = G->state.streams[oo];
            acoustic = lower(field_text(si.device_name, sizeof(si.device_name))).find("microphone") != std::string::npos &&
                       lower(field_text(so.device_name, sizeof(so.device_name))).find("speaker") != std::string::npos;
        }
    }
    jset_bool(d, o, "acoustic", acoustic);
    return o;
}

// The FRA's excitation as a row of the generator page: its outputs, whether it plays, and the outputs it shares with
// other signals (interfaces.md, Section 8.5).
static yyjson_mut_val* fra_out_json(yyjson_mut_doc* d) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "outputs", g_fra_outputs);
    jset_bool(d, o, "playing", gen_fra_playing());
    yyjson_mut_val* sh = yyjson_mut_obj(d);
    for (const auto& e : gen_fra_shared(g_fra_outputs)) {
        yyjson_mut_val* names = yyjson_mut_arr(d);
        for (const std::string& n : e.second) yyjson_mut_arr_append(names, yyjson_mut_strncpy(d, n.data(), n.size()));
        jset_val(d, sh, std::to_string(e.first).c_str(), names);
    }
    jset_val(d, o, "shared", sh);
    return o;
}

void gen_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_val(d, m, "tone", tone_json(d, g_tone, true, "tone"));
    yyjson_mut_val* tl = yyjson_mut_arr(d);
    for (int k = 0; k < 3; ++k)
        yyjson_mut_arr_append(tl, tone_json(d, g_tones[k], false, "tones." + std::to_string(k)));
    jset_val(d, m, "tones", tl);
    yyjson_mut_val* sl = yyjson_mut_arr(d);
    for (int k = 0; k < kGenSourceSlots; ++k)
        yyjson_mut_arr_append(sl, source_json(d, g_sources[k], (g_source_playing >> k & 1) != 0,
                                              "sources." + std::to_string(k)));
    jset_val(d, m, "sources", sl);
    jset_val(d, m, "passthrough", pass_json(d));
    jset_val(d, m, "fra_out", fra_out_json(d));
}

// Once a second while the engine has an output stream: which sources play, then the pass-through's status (a task, as
// the Python gateway spawns them, so that the main loop does not wait for the engine).
static int g_tasks = 0;

int gen_tasks() { return g_tasks + g_phase_tasks; }

void gen_poll() {
    ++g_tasks;
    gw_spawn([]() {
        poll_sources();
        poll_pass();
        --g_tasks;
    });
}

// The generator filters are checked by genfilter_check (the core calls it every quarter second); this forwards to it,
// which does nothing more when the output has not changed.
void gen_check() { genfilter_check(); }

// The generator's part of _disconnect: nothing plays any more (the filters are kept, genfilter_engine_lost).
void gen_engine_lost() {
    outputs_off(true);
    g_unsure_tones = g_unsure_sources = 0;  // nothing plays
    for (GenSource& s : g_sources) {
        s.table_load_id = 0;
        s.table_engine_pid = 0;
    }
}

// The output's device was lost or its stream failed (plan Section 61.5): the engine dropped every tone and source, so
// none plays any more, and those that played say why; the filters stay, as after an engine lost.
void gen_output_lost() {
    const char* const why = "stopped: the output device was lost";
    if (g_tone.on) g_tone.message = why;
    for (GenTone& t : g_tones)
        if (t.on) t.message = why;
    for (GenSource& s : g_sources)
        if (s.on) s.message = why;
    outputs_off(false);
    g_unsure_tones = g_unsure_sources = 0;  // nothing plays
    G->state_dirty = true;
}

// The pass-through's settings, which a page changed from the engine's defaults, sent to an engine just found.
void gen_engine_setup() {
    if (g_pass.margin_ms != g_pass_defaults.margin_ms || g_pass.latency_ms != g_pass_defaults.latency_ms ||
        g_pass.gain_limit_db != g_pass_defaults.gain_limit_db)
        pass_send();
}

// POST /stop: the engine has latched Stop; every tone and source is off (the replies stay).
void gen_stop_output() { outputs_off(false); }

// The gateway stops: Windows' setting put back if this gateway changed it, then the tones and sources off.
void gen_shutdown() {
    if (G->engine && g_sysfx_by_us)
        gw_cmd(CMD_SYSFX_RESTORE, 0, {}, {}, "", 5.0);  // else the engine restores it when this client's heartbeat stops
    if (!G->engine) return;
    // with those in doubt (RACE-5): a start that got no answer may have been carried out
    if (g_tone.on || (g_unsure_tones & 1u)) gw_cmd(CMD_TONE_OFF, 0);
    for (int k = 0; k < 3; ++k)
        if (g_tones[k].on || (g_unsure_tones >> (k + 1) & 1u)) gw_cmd(CMD_TONE_OFF, static_cast<uint32_t>(k + 1));
    for (int k = 0; k < kGenSourceSlots; ++k)
        if (g_sources[k].on || (g_unsure_sources >> k & 1u)) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
    for (int k = 0; k < kGenSourceSlots; ++k) stream_forget(k, "stopped");
    for (const auto& u : g_uploads) path_unlink(u.second.path);  // the files the pages sent for playback
    g_uploads.clear();
}

bool gen_slot_plays(const char* slot) {
    std::string s = slot;
    if (s == "tone0") return g_tone.on;
    if (s == "fra") return gen_fra_playing();
    if (s.empty()) return false;
    int k = s.back() - '0';
    if (s.rfind("tone", 0) == 0) return k >= 1 && k <= 3 && g_tones[k - 1].on;
    if (k < 0 || k >= kGenSourceSlots) return false;
    return g_sources[k].on || (g_source_playing >> k & 1);
}

// ---- HTTP routes for arbitrary waveform loading and data-folder listing -------------------------------------------------

namespace {

std::vector<double> table_preview_points(const std::vector<float>& samples, size_t max_pts = 256) {
    std::vector<double> out;
    if (samples.empty()) return out;
    if (samples.size() <= max_pts) {
        out.reserve(samples.size());
        for (float v : samples) out.push_back(static_cast<double>(v));
        return out;
    }
    // Min/max envelope pairs so narrow pulses stay visible in the miniature plot.
    const size_t buckets = max_pts / 2;
    out.reserve(buckets * 2);
    for (size_t b = 0; b < buckets; ++b) {
        const size_t i0 = b * samples.size() / buckets;
        const size_t i1 = std::max(i0 + 1, (b + 1) * samples.size() / buckets);
        float lo = samples[i0], hi = samples[i0];
        for (size_t i = i0 + 1; i < i1 && i < samples.size(); ++i) {
            if (samples[i] < lo) lo = samples[i];
            if (samples[i] > hi) hi = samples[i];
        }
        out.push_back(static_cast<double>(lo));
        out.push_back(static_cast<double>(hi));
    }
    return out;
}

std::string lower_ext(const std::string& name) {
    const size_t dot = name.rfind('.');
    if (dot == std::string::npos) return "";
    std::string e = name.substr(dot);
    for (char& c : e)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return e;
}

bool looks_like_wav(const std::string& bytes, const std::string& name) {
    if (bytes.size() >= 12 &&
        (std::memcmp(bytes.data(), "RIFF", 4) == 0 || std::memcmp(bytes.data(), "RF64", 4) == 0) &&
        std::memcmp(bytes.data() + 8, "WAVE", 4) == 0)
        return true;
    const std::string e = lower_ext(name);
    return e == ".wav" || e == ".rf64";
}

void send_json_reply(mg_connection* conn, int status, yyjson_mut_doc* d, yyjson_mut_val* root) {
    http_send(conn, status, "application/json; charset=utf-8", json_text(d, root), "Cache-Control: no-store\r\n");
    yyjson_mut_doc_free(d);
}

void send_json_error(mg_connection* conn, int status, const std::string& err) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", false);
    jset_str(d, o, "error", err);
    send_json_reply(conn, status, d, o);
}

int r_gen_files(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "GET") != 0) {
        http_not_found(conn);
        return 404;
    }
    gw_lock();
    const std::string folder = record_folder();
    gw_unlock();

    namespace fs = std::filesystem;
    struct Entry {
        std::string name, label, kind;
        uint64_t size = 0;
        double rate = 0.0;
        uint64_t channels = 0;
        fs::file_time_type mtime{};
        uint64_t frames = 0;
    };
    std::vector<Entry> list;
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(folder), ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code e2;
        if (it->is_symlink(e2) || !it->is_regular_file(e2) || e2) continue;
        const std::string fname = fs_text(it->path().filename());
        if (fname.ends_with(".tmp")) continue;
        const std::string ext = lower_ext(fname);
        const uint64_t fsz = it->file_size(e2);
        if (e2) continue;
        const auto mtime = it->last_write_time(e2);
        if (e2) continue;

        if (ext == ".wav" || ext == ".rf64") {  // the layout from the headers (file playback shows the channels)
            StreamFileInfo info;
            const bool ok = stream_probe(fs_text(it->path()), &info);
            list.push_back(Entry{fname, fname, "wav", fsz, ok ? info.sample_rate : 0.0, ok ? info.channels : 0, mtime});
            if (ok) list.back().frames = info.frames;
        } else if (ext == ".csv" || ext == ".txt") {
            list.push_back(Entry{fname, fname, "csv", fsz, 0.0, 0, mtime});
        } else if (ext == ".json") {
            // Check if this JSON is a recording stream sidecar whose .f32 sample file exists.
            const auto doc = rec_read_json(fs_text(it->path()));
            yyjson_val* root = doc ? yyjson_doc_get_root(doc.get()) : nullptr;
            if (!root || !yyjson_is_obj(root)) continue;
            const double rate = yyjson_get_num(yyjson_obj_get(root, "rate"));
            const uint64_t ch = yyjson_get_uint(yyjson_obj_get(root, "channels"));
            yyjson_val* files = yyjson_obj_get(root, "files");
            const char* sname = files ? yyjson_get_str(yyjson_obj_get(files, "samples")) : nullptr;
            if (!(rate > 0.0) || ch == 0 || !sname || sname[0] == 0) continue;
            const std::string spath = rec_local_file(folder, sname);
            if (spath.empty() || !path_is_file(spath)) continue;
            std::error_code e3;
            const uint64_t raw_sz = fs::file_size(fs_path(spath), e3);
            if (e3) continue;
            char lbuf[256];
            std::snprintf(lbuf, sizeof(lbuf), "%s (recording, %.0f Hz, %llu ch)", path_stem(fname).c_str(), rate,
                          static_cast<unsigned long long>(ch));
            list.push_back(Entry{fname, lbuf, "recording", raw_sz, rate, ch, mtime});
            list.back().frames = raw_sz / (4 * ch);
        }
    }
    // The files of the user's subfolders (framework_plan.md, Section 86.18), by their name relative to the data folder
    // ("sounds/speech.wav"): WAV, RF64 and CSV files, up to 8 folders deep; the program's own folders
    // (rec_data_reserved), hidden folders, folders whose names rec_data_file would refuse, and links are left out.
    std::error_code tec;
    for (fs::directory_iterator top(fs_path(folder), tec), tend; !tec && top != tend; top.increment(tec)) {
        std::error_code e2;
        if (top->is_symlink(e2) || !top->is_directory(e2)) continue;
        const std::string tname = fs_text(top->path().filename());
        if (tname[0] == '.' || rec_data_reserved(tname) || !rec_data_folder_part(tname)) continue;
        fs::recursive_directory_iterator it(top->path(), fs::directory_options::skip_permission_denied, e2), rend;
        for (; !e2 && it != rend && list.size() < 5000; it.increment(e2)) {
            std::error_code e3;
            const std::string fname = fs_text(it->path().filename());
            if (it->is_symlink(e3)) {
                it.disable_recursion_pending();
                continue;
            }
            if (it->is_directory(e3)) {
                if (it.depth() >= 6 || fname[0] == '.' || !rec_data_folder_part(fname)) it.disable_recursion_pending();
                continue;
            }
            if (!it->is_regular_file(e3) || fname.ends_with(".tmp") || fname.ends_with(".part")) continue;
            const std::string ext = lower_ext(fname);
            if (ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt") continue;
            std::string rel = tname;
            for (const auto& part : fs::relative(it->path(), top->path(), e3)) rel += "/" + fs_text(part);
            const uint64_t fsz = it->file_size(e3);
            const auto mtime = it->last_write_time(e3);
            if (e3) continue;
            if (ext == ".wav" || ext == ".rf64") {
                StreamFileInfo info;
                const bool ok = stream_probe(fs_text(it->path()), &info);
                list.push_back(Entry{rel, rel, "wav", fsz, ok ? info.sample_rate : 0.0, ok ? info.channels : 0, mtime});
                if (ok) list.back().frames = info.frames;
            } else {
                list.push_back(Entry{rel, rel, "csv", fsz, 0.0, 0, mtime});
            }
        }
    }
    std::sort(list.begin(), list.end(), [](const Entry& a, const Entry& b) {
        if (a.mtime != b.mtime) return a.mtime > b.mtime;
        return a.name < b.name;
    });

    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* root = yyjson_mut_obj(d);
    jset_bool(d, root, "ok", true);
    jset_str(d, root, "folder", folder);
    yyjson_mut_val* arr = yyjson_mut_arr(d);
    for (const Entry& e : list) {
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "name", e.name);
        jset_str(d, o, "label", e.label);
        jset_str(d, o, "kind", e.kind);
        jset_int(d, o, "size", static_cast<int64_t>(e.size));
        if (e.rate > 0.0)
            jset_num(d, o, "rate", e.rate);
        else
            jset_null(d, o, "rate");
        if (e.channels > 0)
            jset_int(d, o, "channels", static_cast<int64_t>(e.channels));
        else
            jset_null(d, o, "channels");
        if (e.frames > 0 && e.rate > 0.0)
            jset_num(d, o, "duration_s", static_cast<double>(e.frames) / e.rate);
        else
            jset_null(d, o, "duration_s");
        yyjson_mut_arr_append(arr, o);
    }
    jset_val(d, root, "files", arr);
    send_json_reply(conn, 200, d, root);
    return 200;
}

// POST /api/generator/stream_upload?name=<file name>: a WAV/RF64 file the page sends for file playback, written as it
// arrives to the system's temporary folder (never held whole in memory); the answer names it "upload:<n>" with its
// layout. The files are removed when the gateway stops.
int r_gen_stream_upload(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "POST") != 0) {
        http_not_found(conn);
        return 404;
    }
    std::string label = http_query(conn, "name");
    if (label.empty()) label = "upload.wav";
    const std::string ext = lower_ext(label);
    if (ext != ".wav" && ext != ".rf64") {
        send_json_error(conn, 400, "file playback takes WAV or RF64 files");
        return 400;
    }
    gw_lock();
    const int n = ++g_upload_seq;
    gw_unlock();
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path tmp = fs::temp_directory_path(ec) /
                         ("scm-upload-" + std::to_string(own_process_id()) + "-" + std::to_string(n) + ext);
    const std::string path = fs_text(tmp);
#ifdef _WIN32
    std::FILE* f = _wfopen(tmp.c_str(), L"wb");
#else
    std::FILE* f = std::fopen(path.c_str(), "wb");
#endif
    if (ec || f == nullptr) {
        send_json_error(conn, 500, "could not write a temporary file");
        return 500;
    }
    std::vector<char> buf(1 << 16);
    bool ok = true;
    for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;)
        if (std::fwrite(buf.data(), 1, static_cast<size_t>(got), f) != static_cast<size_t>(got)) {
            ok = false;
            break;
        }
    ok = std::fclose(f) == 0 && ok;
    StreamFileInfo info;
    if (!ok || !stream_probe(path, &info)) {
        path_unlink(path);
        send_json_error(conn, 400, ok ? info.error : "could not write the temporary file");
        return 400;
    }
    const std::string id = "upload:" + std::to_string(n);
    gw_lock();
    g_uploads.push_back({id, StreamUpload{path, label}});
    gw_unlock();
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", true);
    jset_str(d, o, "file", id);
    jset_str(d, o, "label", label);
    jset_str(d, o, "format", info.format);
    jset_int(d, o, "channels", info.channels);
    jset_num(d, o, "rate", info.sample_rate);
    jset_num(d, o, "duration_s", static_cast<double>(info.frames) / info.sample_rate);
    send_json_reply(conn, 200, d, o);
    return 200;
}

int r_gen_table_preview(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "GET") != 0) {
        http_not_found(conn);
        return 404;
    }
    const std::string sq = http_query(conn, "slot");
    const int slot = sq.empty() ? -1 : std::atoi(sq.c_str());
    if (slot < 0 || slot >= kGenInputSlot0) {
        send_json_error(conn, 400, "source slot out of range");
        return 400;
    }
    gw_lock();
    const std::string name = g_sources[slot].table_name;
    const int64_t len = g_sources[slot].table_len;
    const std::vector<double> pts = table_preview_points(g_sources[slot].table_samples);
    gw_unlock();

    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", true);
    jset_int(d, o, "slot", slot);
    jset_str(d, o, "name", name);
    jset_int(d, o, "len", len);
    yyjson_mut_val* arr = yyjson_mut_arr(d);
    for (double v : pts) yyjson_mut_arr_append(arr, yyjson_mut_real(d, v));
    jset_val(d, o, "samples", arr);
    send_json_reply(conn, 200, d, o);
    return 200;
}

// The table route's work (framework_plan.md, Section 86.14): the slot checked, the samples made from a built-in
// preset, pasted text, a file of the data folder or an uploaded body, prepared for the output's rate, and put into the
// source's slot and the engine. Returns the HTTP status: 200 with the reply's text in *reply, else the error in
// *error. Called without the gateway's lock, which it takes itself.
struct TableReq {
    int slot = -1;
    std::string mode, name, file, text, preset;
    int channel = 0;
    std::string rate_mode = "resample";
    bool normalize = true;
    std::string body;
};

int table_load(const TableReq& rq, std::string* error, std::string* reply) {
    int slot = rq.slot;
    const std::string& mode = rq.mode;
    std::string name = rq.name;
    const std::string& file_param = rq.file;
    const std::string& text_param = rq.text;
    const std::string& preset_param = rq.preset;
    int channel = rq.channel;
    const std::string& rate_mode_str = rq.rate_mode;
    bool normalize = rq.normalize;
    const std::string& body = rq.body;
    if (slot < 0 || slot >= kGenInputSlot0) {
        *error = "source slot out of range";
        return 400;
    }
    bool rm_ok = false;
    const ArbRateMode rate_mode = arb_rate_mode_parse(rate_mode_str, &rm_ok);
    if (!rm_ok) {
        *error = "rate_mode must be resample, native, or refuse";
        return 400;
    }

    gw_lock();
    const StreamStatus* so = output_status();
    const double device_fs = so && so->sample_rate > 0 ? static_cast<double>(so->sample_rate) : 48000.0;
    const std::string folder = record_folder();
    ArbDecoded existing_raw;
    std::string existing_name, existing_source;
    int existing_channel = 0;
    if (mode == "reprepare") {
        existing_raw = g_sources[slot].table_raw;
        existing_name = g_sources[slot].table_name;
        existing_source = g_sources[slot].table_source;
        existing_channel = static_cast<int>(g_sources[slot].table_channel);
    }
    gw_unlock();

    ArbDecoded dec;
    std::string source_tag = mode;
    if (mode == "reprepare") {
        if (existing_raw.samples.size() < 2) {
            *error = "no waveform loaded in this slot";
            return 400;
        }
        dec = std::move(existing_raw);
        name = existing_name;
        source_tag = existing_source;
        channel = existing_channel;
    } else if (mode == "preset") {
        if (!arb_preset(preset_param, &dec, device_fs)) {
            *error = dec.error;
            return 400;
        }
        if (name.empty()) name = preset_param;
    } else if (mode == "text") {
        if (!arb_decode_csv(text_param, &dec)) {
            *error = dec.error;
            return 400;
        }
        if (name.empty()) name = "pasted samples";
    } else if (mode == "folder") {
        const std::string full = rec_data_file(folder, file_param);  // a subfolder's file too (plan Section 86.18)
        if (full.empty() || !path_is_file(full)) {
            *error = "file not found in data folder";
            return 404;
        }
        const std::string ext = lower_ext(file_param);
        if (ext == ".json") {
            if (!arb_decode_recording(full, channel, &dec)) {
                *error = dec.error;
                return 400;
            }
            name = path_stem(file_param);
        } else {
            std::string raw_bytes;  // a WAV file only as far as its data, and refused unread when too long (fix D)
            if (!arb_read_table_file(full, &raw_bytes, error)) return 400;
            if (looks_like_wav(raw_bytes, file_param)) {
                if (!arb_decode_wav(reinterpret_cast<const uint8_t*>(raw_bytes.data()), raw_bytes.size(), channel, &dec)) {
                    *error = dec.error;
                    return 400;
                }
            } else {
                if (!arb_decode_csv(raw_bytes, &dec)) {
                    *error = dec.error;
                    return 400;
                }
            }
            name = file_param;
        }
    } else {  // raw upload
        if (body.empty()) {
            *error = "uploaded file is empty";
            return 400;
        }
        if (looks_like_wav(body, name)) {
            if (!arb_decode_wav(reinterpret_cast<const uint8_t*>(body.data()), body.size(), channel, &dec)) {
                *error = dec.error;
                return 400;
            }
        } else {
            if (!arb_decode_csv(body, &dec)) {
                *error = dec.error;
                return 400;
            }
        }
        if (name.empty()) name = "uploaded waveform";
    }

    // the J-tests (plan Section 48.3) play their samples unchanged: no normalisation, which would scale the LSB
    const bool is_jtest = mode == "preset" && (preset_param == "jtest16" || preset_param == "jtest24");
    if (is_jtest) normalize = false;
    ArbPrepared prep;
    if (!arb_prepare(dec, device_fs, rate_mode, normalize, kMaxArbTable, &prep)) {
        *error = prep.error;
        return 400;
    }

    const std::vector<double> preview = table_preview_points(prep.samples);

    gw_lock();
    GenSource& s = g_sources[slot];
    if (g_hooks.sweep_uses_source && g_hooks.sweep_uses_source(slot)) {
        gw_unlock();
        *error = "in use by the sweep on the Sweeps page";
        return 409;
    }
    s.kind = "table";
    // A long WAV or recording uploaded while the row is in cycle mode starts as a native loop, which it nearly always
    // is; cycle mode stays available for a table of any length (plan Section 57).
    constexpr size_t kCycleDefaultMax = 4096;
    if (s.sub == 0 && prep.samples.size() > kCycleDefaultMax) s.sub = 1;
    const bool is_dim = mode == "preset" && (preset_param == "dim30" || preset_param == "dim100");
    bool have_preset_freq = false;
    double preset_freq = 0.0;
    if (is_dim) {
        s.phase_deg = 0.0;
        if (dec.sample_rate > 0.0) {
            // Exact native-rate 150 Hz cycle table: play sample-for-sample in a loop (O(1) per frame, zero CPU load).
            s.sub = 1;
            s.freq = 150.0;
        } else {
            s.sub = 0;
            s.freq = 150.0;
            have_preset_freq = true;
            preset_freq = 150.0;
        }
    }
    if (is_jtest) {  // native loop at gain 1: every sample as the preset made it
        s.sub = 1;
        s.level_db = 0.0;
        s.phase_deg = 0.0;
    }
    s.table_name = name;
    s.table_format = dec.format;
    s.table_source = source_tag;
    s.table_rate_mode = arb_rate_mode_name(rate_mode);
    s.table_channel = channel;
    s.table_normalize = prep.normalized;
    s.table_len = static_cast<int64_t>(prep.samples.size());
    s.table_source_rate = prep.source_rate;
    s.table_play_rate = prep.play_rate;
    s.table_peak = prep.peak;
    s.table_raw_peak = prep.raw_peak;
    s.table_rms = prep.rms;
    s.table_crest = prep.crest;
    s.table_resampled = prep.resampled;
    s.table_note = prep.note;
    if (is_jtest) s.table_note = preset_param == "jtest16" ? "J-test, 16 bit: fs/4 at -3.01 dBFS + fs/192 at 1 LSB; bit-exact in exclusive mode at 16 bit" : "J-test, 24 bit: fs/4 at -3.01 dBFS + fs/192 at 1 LSB; bit-exact in exclusive mode at 24 bit";
    if (is_dim && s.table_note.empty())
        s.table_note = preset_param == "dim30" ? "3.15 kHz square (30 kHz pole) + 15 kHz sine, 4:1"
                                               : "3.15 kHz square (100 kHz pole) + 15 kHz sine, 4:1";
    s.table_samples = std::move(prep.samples);
    s.table_raw = std::move(dec);
    s.table_load_id = 0;
    s.table_engine_pid = 0;

    std::string engine_warn;
    if (G->engine) {
        if (!upload_table_to_engine(slot, &engine_warn)) {
            s.message = engine_warn;
        } else if (s.on) {
            GenCommandArgs a = gen_source_command(s);
            CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(slot), a.args, a.iargs, a.text.c_str(), 2.0);
            note_answer(&g_unsure_sources, static_cast<uint32_t>(slot), r);
            if (cmd_ok(&r)) {
                double amp = r.results[1];
                s.applied_db = amp > 0 ? 20.0 * std::log10(amp) : NAN;
                s.info = r.results[2];
                g_source_playing |= int64_t(1) << slot;
            }
            s.message = gw_said(r);
            output_command_sent();
        }
    }
    if (engine_warn.empty() && is_dim && device_fs > 0.0) {
        if (preset_param == "dim30" && device_fs < 88200.0)
            engine_warn = "Output is under 96 kHz; DIM 30 needs 96 kHz+ for full 30 kHz square bandwidth.";
        else if (preset_param == "dim100" && device_fs < 176400.0)
            engine_warn = "Output is under 192 kHz; DIM 100 needs 192 kHz+ for full 100 kHz square bandwidth.";
    }
    G->state_dirty = true;
    const int64_t cur_sub = s.sub;
    const double dur_s = s.table_play_rate > 0.0 ? static_cast<double>(s.table_len) / s.table_play_rate : 0.0;
    const int64_t out_len = s.table_len;
    const std::string out_fmt = s.table_format;
    const double out_sr = s.table_source_rate, out_pr = s.table_play_rate;
    const double out_pk = s.table_peak, out_rpk = s.table_raw_peak, out_rms = s.table_rms, out_cr = s.table_crest;
    const bool out_norm = s.table_normalize, out_resamp = s.table_resampled;
    const std::string out_note = s.table_note;
    gw_unlock();

    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", true);
    jset_int(d, o, "slot", slot);
    jset_str(d, o, "name", name);
    jset_str(d, o, "format", out_fmt);
    jset_str(d, o, "source", source_tag);
    jset_str(d, o, "rate_mode", arb_rate_mode_name(rate_mode));
    jset_int(d, o, "channel", channel);
    jset_bool(d, o, "normalize", out_norm);
    jset_int(d, o, "len", out_len);
    jset_num(d, o, "source_rate", out_sr);
    jset_num(d, o, "play_rate", out_pr);
    jset_num(d, o, "duration_s", dur_s);
    jset_num(d, o, "peak", out_pk);
    jset_num(d, o, "raw_peak", out_rpk);
    jset_num(d, o, "rms", out_rms);
    jset_num(d, o, "crest", out_cr);
    jset_bool(d, o, "resampled", out_resamp);
    jset_str(d, o, "note", out_note);
    jset_int(d, o, "sub", cur_sub);
    if (have_preset_freq) jset_num(d, o, "freq", preset_freq);
    if (is_jtest) jset_num(d, o, "level_db", 0.0);  // the page sets its level field to 0 dB (gain 1)
    if (!engine_warn.empty()) jset_str(d, o, "warning", engine_warn);
    yyjson_mut_val* arr = yyjson_mut_arr(d);
    for (double v : preview) yyjson_mut_arr_append(arr, yyjson_mut_real(d, v));
    jset_val(d, o, "preview", arr);
    *reply = json_text(d, o);
    yyjson_mut_doc_free(d);
    return 200;
}

int r_gen_table(mg_connection* conn, void*) {
    const mg_request_info* ri = mg_get_request_info(conn);
    if (std::strcmp(ri->request_method, "POST") != 0) {
        http_not_found(conn);
        return 404;
    }
    const char* ctype = mg_get_header(conn, "Content-Type");
    const bool is_json = ctype != nullptr && std::strstr(ctype, "application/json") != nullptr;
    const std::string body = http_body(conn);

    int slot = -1;
    std::string mode = "upload";
    std::string name, file_param, text_param, preset_param;
    int channel = 0;
    std::string rate_mode_str = "resample";
    bool normalize = true;

    if (is_json) {
        Msg m;
        if (!msg_parse(body.data(), body.size(), &m)) {
            send_json_error(conn, 400, "invalid JSON body");
            return 400;
        }
        slot = static_cast<int>(trunc64(mnum(&m, "slot", -1)));
        mode = mstr(&m, "mode", "text");
        name = mstr(&m, "name", "");
        file_param = mstr(&m, "file", "");
        text_param = mstr(&m, "text", "");
        preset_param = mstr(&m, "preset", "");
        channel = static_cast<int>(trunc64(mnum(&m, "channel", 0)));
        rate_mode_str = mstr(&m, "rate_mode", "resample");
        normalize = mbool(&m, "normalize", true);
        msg_free(&m);
    } else {
        const std::string sq = http_query(conn, "slot");
        slot = sq.empty() ? -1 : std::atoi(sq.c_str());
        name = http_query(conn, "name");
        const std::string cq = http_query(conn, "channel");
        channel = cq.empty() ? 0 : std::atoi(cq.c_str());
        const std::string rq = http_query(conn, "rate_mode");
        if (!rq.empty()) rate_mode_str = rq;
        const std::string nq = http_query(conn, "normalize");
        if (!nq.empty()) normalize = (nq != "0" && nq != "false");
    }

    TableReq rq;
    rq.slot = slot;
    rq.mode = mode;
    rq.name = name;
    rq.file = file_param;
    rq.text = text_param;
    rq.preset = preset_param;
    rq.channel = channel;
    rq.rate_mode = rate_mode_str;
    rq.normalize = normalize;
    rq.body = body;
    std::string error, reply;
    const int status = table_load(rq, &error, &reply);
    if (status != 200) {
        send_json_error(conn, status, error);
        return status;
    }
    http_send(conn, 200, "application/json", reply);
    return 200;
}

}  // namespace

std::string gen_table_load(int slot, const std::string& mode, const std::string& what, int channel,
                           const std::string& rate_mode, bool normalize, std::string* warning) {
    TableReq rq;
    rq.slot = slot;
    rq.mode = mode;
    if (mode == "preset") rq.preset = what;
    else rq.file = what;
    rq.channel = channel;
    rq.rate_mode = rate_mode.empty() ? "resample" : rate_mode;
    rq.normalize = normalize;
    std::string error, reply;
    if (table_load(rq, &error, &reply) != 200) return error.empty() ? "refused" : error;
    if (warning != nullptr) {
        warning->clear();
        yyjson_doc* rd = yyjson_read(reply.data(), reply.size(), 0);
        yyjson_val* w = rd ? yyjson_obj_get(yyjson_doc_get_root(rd), "warning") : nullptr;
        if (w != nullptr && yyjson_is_str(w)) *warning = yyjson_get_str(w);
        if (rd) yyjson_doc_free(rd);
    }
    return "";
}

void gen_route_init() {
    server_route("/api/generator/files$", r_gen_files);
    server_route("/api/generator/table$", r_gen_table);
    server_route("/api/generator/table/preview$", r_gen_table_preview);
    server_route("/api/generator/stream_upload$", r_gen_stream_upload);
}
