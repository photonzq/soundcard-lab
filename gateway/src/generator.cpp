// The generator (a port of frontend/gateway.py): tone 1 with its lock to an FFT bin, tones 2 to 4, the eight source
// slots (the last two the inputs' rows, interfaces.md Section 25.5), the pass-through's settings and status
// (Section 23), the requests about the input's processing (Section 17.3), the output and the device list (Section
// 17.6), the streams' counters, and the FRA excitation's row (Section 8.5). The settings start from the Python
// gateway's default state (defaults.h) and are kept here as plain structures; the state message carries them as the
// Python gateway's dictionaries. The Generator page's rows and the filters on each source are in genfilter.cpp.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "command_ring.h"
#include "defaults.h"
#include "gen_commands.h"
#include "generator.h"
#include "gw.h"
#include "modules.h"

#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#endif

// Code 40: the kind of source (+ 256 x the sub-kind), the engine's SourceRequestKind (gen_commands.h).
static const char* const kSourceKindNames[] = {"white", "pink", "wave", "dc", "sweep", "periodic", "multitone", "mls",
                                               "pass", "control"};
static const uint32_t kSourceKindCodes[] = {SRK_WHITE_NOISE,    SRK_PINK_NOISE, SRK_WAVE, SRK_DC,   SRK_SWEEP,
                                            SRK_PERIODIC_NOISE, SRK_MULTITONE,  SRK_MLS,  SRK_PASS, SRK_CONTROL};
static const int kSourceKindCount = 10;
// The pass-through's states (code 45, target 0; the engine's PassStateCode).
static const char* const kPassStates[] = {"off", "measuring", "playing", "refused", "no input", "rates differ"};
// The output's modes of code 64 and the input's of code 60.
static const int64_t kOutputShared = 0, kOutputExclusive = 2;
static const int64_t kInputSharedRaw = 0, kInputSharedDefault = 1, kInputExclusive = 2;

static const double kDegToRad = 3.141592653589793 / 180.0;  // Python's math.radians

static GenTone g_tone;
static GenTone g_tones[3];
static GenSource g_sources[kGenSourceSlots];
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

static void tone_from(yyjson_val* o, GenTone* t, double freq) {
    t->on = dbool(o, "on", false);
    t->freq_hz = dnum(o, "freq_hz", freq);
    t->requested_freq_hz = dnum(o, "requested_freq_hz", t->freq_hz);
    t->lock_fft_bin = dbool(o, "lock_fft_bin", false);
    t->fft_bin = dint(o, "fft_bin", -1);
    t->dbfs = dnum(o, "dbfs", -20.0);
    t->channels = dint(o, "channels", 0);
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
    s->channels = dint(o, "channels", 0);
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

static const char* fra_phase() { return g_hooks.fra_phase ? g_hooks.fra_phase() : "idle"; }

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
        char buf[80];
        for (size_t k = 0; k < s.tones.size() && k < 4; ++k) {
            std::snprintf(buf, sizeof(buf), "%.6g %.6g", s.tones[k].first, std::pow(10.0, s.tones[k].second / 20.0));
            if (k) out.text += " ";
            out.text += buf;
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

uint32_t gen_outputs_mask(int64_t channels) {
    const StreamStatus* st = output_status();
    uint32_t n = st ? st->channels : 0;
    uint64_t every = n ? ((uint64_t(1) << (n < 32 ? n : 32)) - 1) : 0xFFFFFFFFull;
    return static_cast<uint32_t>(channels ? (static_cast<uint64_t>(channels) & every) : every);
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

static void tone_send(GenTone& t, uint32_t target, bool on, const std::string& label) {
    CmdResult r;
    if (on) {
        GenCommandArgs a = gen_tone_command(t);
        r = gw_cmd_v(CMD_TONE_SET, target, a.args, a.iargs, "", 2.0);
    } else if (t.on) {
        r = gw_cmd(CMD_TONE_OFF, target);
    } else {
        return;
    }
    output_command_sent();
    if (cmd_ok(&r)) {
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
    if (mhas(m, "freq_hz")) t.requested_freq_hz = mnum(m, "freq_hz", NAN);  // an empty field arrives as null
    if (mhas(m, "lock_fft_bin")) t.lock_fft_bin = mbool(m, "lock_fft_bin", false);
    if (mhas(m, "dbfs")) t.dbfs = mnum(m, "dbfs", NAN);
    if (mhas(m, "channels") && !msg_int(m, "channels", kind.c_str(), &t.channels)) return;
    if (mhas(m, "phase_deg")) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);  // absent: kept (Section 8.6)
    gen_resolve_tone_freq();
    bool on = mbool(m, "on", t.on);
    if (!G->engine) {
        t.message = "no engine";
        return;
    }
    if (!(std::isfinite(t.freq_hz) && std::isfinite(t.dbfs))) {
        t.message = "frequency or level is not a number";
        return;
    }
    tone_send(t, 0, on, "tone 1");
}

void gen_extra_tone_message(const Msg* m) {
    int64_t k = trunc64(mnum(m, "index", 1));
    if (k < 1 || k > 3) return;
    GenTone& t = g_tones[k - 1];
    std::string kind = kind_of(m);
    if (mhas(m, "freq_hz")) t.freq_hz = mnum(m, "freq_hz", NAN);
    if (mhas(m, "dbfs")) t.dbfs = mnum(m, "dbfs", NAN);
    if (mhas(m, "channels") && !msg_int(m, "channels", kind.c_str(), &t.channels)) return;
    if (mhas(m, "phase_deg")) t.phase_deg = py_mod(mnum(m, "phase_deg", 0.0), 360.0);
    bool on = mbool(m, "on", t.on);
    G->state_dirty = true;
    if (!G->engine) {
        t.message = "no engine";
        return;
    }
    if (!(std::isfinite(t.freq_hz) && std::isfinite(t.dbfs))) {
        t.message = "frequency or level is not a number";
        return;
    }
    tone_send(t, static_cast<uint32_t>(k), on, "tone " + std::to_string(k + 1));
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
    if (!G->engine) {
        s.message = "no engine";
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
        GenCommandArgs a = gen_source_command(s);
        CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(k), a.args, a.iargs, a.text.c_str(), 2.0);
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
    if (action == "raw" || action == "default" || action == "exclusive") {
        int64_t mode = action == "raw" ? kInputSharedRaw : action == "default" ? kInputSharedDefault : kInputExclusive;
        std::string device;  // an endpoint identifier from the device list; empty: the same one
        if (!device_text(m, &device)) {
            G->input_message = "endpoint identifier too long for the command";
            return;
        }
        // the reopening takes up to some seconds: the pages say so until the engine answers (usability review 5.3)
        G->input_message = "reopening the input";
        G->state_dirty = true;
        r = gw_cmd(CMD_INPUT_REOPEN, 0, {}, {mode}, device.c_str(), 10.0);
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
    g_source_playing = 0;
}

// The page's request to reopen the output, on another endpoint or in another mode (Section 17.6). The engine makes the
// generator again, so every tone and source stops.
static void output_message(const Msg* m) {
    if (!G->engine) {
        G->output_message = "no engine";
        return;
    }
    int64_t mode = mstr_is(m, "mode", "exclusive") ? kOutputExclusive : kOutputShared;
    std::string device;
    if (!device_text(m, &device)) {
        G->output_message = "endpoint identifier too long for the command";
        return;
    }
    CmdResult r = gw_cmd(CMD_OUTPUT_REOPEN, 0, {}, {mode}, device.c_str(), 10.0);
    outputs_off(true);
    G->output_message = reply_or_status(r);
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
    if (playing != g_source_playing) {
        g_source_playing = playing;
        for (int k = 0; k < kGenSourceSlots; ++k) {
            GenSource& s = g_sources[k];
            if (s.on && !(playing >> k & 1)) {
                s.on = false;  // a sweep played once has ended
                s.message = "ended";
            }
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
        uint32_t mask = static_cast<uint32_t>(r);
        if (mask) {
            g_fra_outputs = mask;
            G->state_dirty = true;
        }
    } else if (std::strcmp(kind, "input") == 0) {
        input_message(m);
    } else if (std::strcmp(kind, "output") == 0) {
        output_message(m);
    } else if (std::strcmp(kind, "devices") == 0) {
        devices_message(m);
    } else if (std::strcmp(kind, "source") == 0) {
        gen_source_message(m);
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

int gen_tasks() { return g_tasks; }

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
void gen_engine_lost() { outputs_off(true); }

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
    if (g_tone.on) gw_cmd(CMD_TONE_OFF, 0);
    for (int k = 0; k < 3; ++k)
        if (g_tones[k].on) gw_cmd(CMD_TONE_OFF, static_cast<uint32_t>(k + 1));
    for (int k = 0; k < kGenSourceSlots; ++k)
        if (g_sources[k].on) gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(k));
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
