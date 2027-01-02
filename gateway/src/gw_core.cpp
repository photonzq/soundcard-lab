// The gateway's core: a port of frontend/gateway.py's engine connection (_connect, _disconnect, _check_stream,
// _read_devices, _read_events), main loop (pump), page dispatch (handle), state message (_state_message), routes
// (make_app) and main. The parts it calls are declared in modules.h.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <string>
#include <cstring>
#include <ctime>
#include <memory>
#include <mutex>
#include <thread>

#include "civetweb.h"
#include "device_rank.h"
#include "gw.h"
#include "modules.h"
#include "preset.h"
#include "remote.h"
#include "sti_levels.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

#ifndef GATEWAY_DEFAULT_WEB
#define GATEWAY_DEFAULT_WEB "web"
#endif

static Gateway g_gateway;
Gateway* G = &g_gateway;

// Stop needs a lifetime-safe handle to the command mapping while another handler holds G->mu: a weak pointer behind a
// lock of its own, held only to copy it. (C++20's std::atomic<std::weak_ptr> would do, but LLVM's libc++, which
// Android's NDK ships, has none.)
static std::mutex g_stop_engine_mu;
static std::weak_ptr<EngineLink> g_stop_engine;

// The latest frame of each view, one copy that the pages' queues share (interfaces.md, Section 8.11); null while none.
static SendData g_cached[V_COUNT];
static double g_cached_at[V_COUNT];  // when each was cached, in seconds of mono_seconds
static int64_t g_cached_span[V_COUNT][2];  // each one's engine input span (first, end), -1 for none (Section 50.9)

// ---- small helpers ----------------------------------------------------------------------------------------------------

std::string clock_text() {
    std::time_t t = std::time(nullptr);
    std::tm tmv;
#ifdef _WIN32
    localtime_s(&tmv, &t);
#else
    localtime_r(&t, &tmv);
#endif
    char buf[16];
    std::strftime(buf, sizeof(buf), "%H:%M:%S", &tmv);
    return buf;
}

void gw_log(const char* fmt, ...) {
    char msg[1024];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(msg, sizeof(msg), fmt, ap);
    va_end(ap);
    std::printf("[%s] [gateway] %s\n", clock_text().c_str(), msg);
    std::fflush(stdout);
}

void gw_set_status(const std::string& text, const std::string& level, const std::string& detail) {
    G->status_detail = detail;  // a new count alone goes with the next state message, at most a second later
    if (text == G->status && level == G->level) return;
    G->status = text;
    G->level = level;
    G->state_dirty = true;
    gw_log("status (%s): %s", level.c_str(), text.c_str());
}

std::string gw_input_breaks_text(uint64_t gap_events, uint64_t discontinuities, uint64_t repeated_packets,
                                 uint64_t time_mismatches, uint64_t refused_packets) {
    std::string out;
    const auto count = [&out](uint64_t n, const char* one, const char* many) {
        if (n == 0) return;
        if (!out.empty()) out += ", ";
        out += std::to_string(n) + " " + (n == 1 ? one : many);
    };
    count(gap_events, "gap event", "gap events");
    count(discontinuities, "discontinuity", "discontinuities");
    count(repeated_packets, "repeated packet", "repeated packets");
    count(time_mismatches, "time mismatch", "time mismatches");
    count(refused_packets, "refused packet", "refused packets");
    if (discontinuities != 0 || time_mismatches != 0)
        out += "; discontinuities and time mismatches beyond one per stream session";
    return out;
}

std::string gw_zero_runs_text(uint64_t count, int64_t last_channel, int64_t last_frames, double rate_hz) {
    if (count == 0) return "";
    std::string out = std::to_string(count) + (count == 1 ? " run" : " runs") +
                      " of more than 10 exact zeros on the input since its counts were cleared";
    if (last_channel > 0) {
        out += "; the last: input " + std::to_string(last_channel) + ", " + std::to_string(last_frames) +
               (last_frames == 1 ? " frame" : " frames");
        if (rate_hz > 0.0) {
            char ms[32];
            std::snprintf(ms, sizeof ms, " (%.3g ms)", 1000.0 * static_cast<double>(last_frames) / rate_hz);
            out += ms;
        }
    }
    out += ". A suspicion only: an interface or a driver that replaces samples with silence gives such runs; the "
           "samples are left as they are. The \xC3\x97 beside the counts in the header, or beside Zero runs in the main "
           "page's Input panel, clears the count.";
    return out;
}

// Whether this thread holds the lock through gw_lock (fix E): a boundary that catches an exception releases the lock
// only if it is held, since the exception may have left a part that had released it, as gw_cmd does while it waits.
static thread_local bool t_locked = false;
void gw_lock() {
    G->mu.lock();
    t_locked = true;
}
void gw_unlock() {
    t_locked = false;
    G->mu.unlock();
}
bool gw_lock_held() { return t_locked; }

void gw_caught(const char* where, const char* what) {
    static std::mutex mu;
    static std::string last;
    static double t_last = -1e9;
    const std::string text = std::string(where) + ": " + what;
    {
        std::lock_guard<std::mutex> lock(mu);
        const double now = mono_seconds();
        if (text == last && now - t_last < 10.0) return;
        last = text;
        t_last = now;
    }
    gw_log("%s stopped on an error and was abandoned; the gateway goes on: %s", where, what);
}

void gw_set_engine(std::shared_ptr<EngineLink> engine) {
    {
        std::lock_guard<std::mutex> lock(g_stop_engine_mu);
        g_stop_engine = engine;
    }
    G->engine = std::move(engine);
    G->engine_quiet_since = 0.0;
}

void gw_spawn(std::function<void()> fn) {
    const int origin = gw_origin();  // a task a page's request starts answers that page (reply.h)
    std::thread([fn, origin]() {
        const GwOrigin o(origin);
        gw_lock();
        try {  // an exception on this thread would otherwise end the gateway (fix E)
            fn();
        } catch (const std::exception& e) {
            gw_caught("a task", e.what());
        } catch (...) {
            gw_caught("a task", "an error that is not a standard exception");
        }
        if (gw_lock_held()) gw_unlock();
    }).detach();
}

void gw_sleep(double seconds) {
    gw_unlock();
    if (seconds > 0) std::this_thread::sleep_for(std::chrono::duration<double>(seconds));
    gw_lock();
}

static CommandHook g_command_hook = nullptr;

void gw_set_command_hook(CommandHook hook) { g_command_hook = hook; }

CmdResult gw_cmd_v(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                   const char* text, double timeout_s) {
    CmdResult r;
    std::memset(&r, 0, sizeof(r));
    if (g_command_hook != nullptr) {
        CommandHook hook = g_command_hook;
        gw_unlock();
        hook(code, target, args, iargs, text ? text : "", &r);
        gw_lock();
        return r;
    }
    std::shared_ptr<EngineLink> e = G->engine;
    if (!e) {
        r.status = -1;
        r.result_code = -1;
        std::snprintf(r.reply, sizeof(r.reply), "no engine");
        return r;
    }
    gw_unlock();
    engine_command(e.get(), code, target, args.data(), static_cast<int>(args.size()), iargs.data(),
                   static_cast<int>(iargs.size()), text, timeout_s, &r);
    gw_lock();
    if (r.status == -1 && r.reply[0] != 0 && std::strncmp(r.reply, "command failed", 14) != 0) {
        // cut to the reply's room, as before; a copy, since the text is put in front of the reply itself
        const std::string failed = std::string("command failed: ") + r.reply;
        const size_t n = failed.size() < sizeof(r.reply) ? failed.size() : sizeof(r.reply) - 1;
        std::memcpy(r.reply, failed.data(), n);
        r.reply[n] = 0;
    }
    return r;
}

CmdResult gw_cmd(uint32_t code, uint32_t target, std::initializer_list<double> args, std::initializer_list<int64_t> iargs,
                 const char* text, double timeout_s) {
    return gw_cmd_v(code, target, std::vector<double>(args), std::vector<int64_t>(iargs), text, timeout_s);
}

std::string gw_said(const CmdResult& r) {
    if (cmd_ok(&r)) return r.reply;
    if (r.reply[0] != 0) return std::string("refused: ") + r.reply;
    return "refused: status " + std::to_string(r.status);
}

int gw_input_slot() {
    if (!G->have_state) return -1;
    for (uint32_t i = 0; i < G->state.stream_count && i < kMaxStreams; ++i) {
        const StreamStatus& s = G->state.streams[i];
        if (s.in_use && s.direction == DIR_CAPTURE) return static_cast<int>(i);
    }
    return -1;
}

// The output's stream lost or failed (plan Sections 61 and 61.5): its slot stays open in that state, with its
// results, until the output is reopened.
bool gw_output_gone() {
    const int slot = gw_output_slot();
    if (slot < 0) return false;
    const uint32_t st = G->state.streams[slot].stream_state;
    return st == ST_DEVICE_LOST || st == ST_ERROR;
}

int gw_output_slot() {
    if (!G->have_state) return -1;
    for (uint32_t i = 0; i < G->state.stream_count && i < kMaxStreams; ++i) {
        const StreamStatus& s = G->state.streams[i];
        if (s.in_use && s.direction == DIR_RENDER) return static_cast<int>(i);
    }
    return -1;
}

const StreamStatus* gw_slot(int i) { return i >= 0 ? &G->state.streams[i] : nullptr; }

void gw_input_info(yyjson_mut_doc* d, yyjson_mut_val* out) {
    if (!G->have_state) return;
    int i = gw_input_slot();
    if (i >= 0) {
        jset_int(d, out, "rate", G->state.streams[i].sample_rate);
        jset_str(d, out, "device", field_text(G->state.streams[i].device_name, sizeof(G->state.streams[i].device_name)));
    }
    int o = gw_output_slot();
    if (o >= 0) jset_str(d, out, "output_device", field_text(G->state.streams[o].device_name, sizeof(G->state.streams[o].device_name)));
}

std::string bin_header(uint32_t kind, uint32_t channels, uint32_t points, uint32_t flags, double x0, double dx) {
    std::string s;
    bin_append_u32(&s, kind);
    bin_append_u32(&s, channels);
    bin_append_u32(&s, points);
    bin_append_u32(&s, flags);
    bin_append_f64(&s, x0);
    bin_append_f64(&s, dx);
    return s;
}

void bin_append_u32(std::string* s, uint32_t v) { s->append(reinterpret_cast<const char*>(&v), 4); }
void bin_append_f64(std::string* s, double v) { s->append(reinterpret_cast<const char*>(&v), 8); }
void bin_append_f32s(std::string* s, const float* v, size_t n) { s->append(reinterpret_cast<const char*>(v), 4 * n); }
void bin_append_centi_db(std::string* s, const float* v, size_t n) {
    const size_t at = s->size();
    s->resize(at + 2 * n);
    char* out = &(*s)[at];
    for (size_t i = 0; i < n; ++i) {
        const double c = 100.0 * static_cast<double>(v[i]);
        // the comparisons are false for NaN, which goes to the lowest code with the levels below the range
        const int16_t q = !(c > -32768.5) ? INT16_MIN : c >= 32767.0 ? INT16_MAX : static_cast<int16_t>(std::lround(c));
        std::memcpy(out + 2 * i, &q, 2);
    }
}

void gw_send_frame(int view, const std::string& data, int64_t first_index, int64_t end_index) {
    g_cached[view] = std::make_shared<const std::string>(data);
    g_cached_at[view] = mono_seconds();
    g_cached_span[view][0] = first_index;
    g_cached_span[view][1] = end_index;
    if (view_wanted(view)) send_view_frame(view, g_cached[view], first_index, end_index);
}

const std::string* gw_cached(int view) { return g_cached[view].get(); }

void gw_forget_cached(int view) { g_cached[view].reset(); }

bool persist_aged(const std::string& msg, double held_s, std::string* out) {
    // the scope's persistence (kind 7) and the X-Y picture (kind 9; interfaces.md, Sections 8, 24.5 and 33.5)
    const uint32_t kKindPersist = 7, kKindXyPersist = 9, kFlagFadeRows = 1u << 17;
    if (msg.size() < 88 || !(held_s > 0.0)) return false;
    uint32_t kind, flags;
    double fade, rate;
    std::memcpy(&kind, msg.data(), 4);
    std::memcpy(&flags, msg.data() + 12, 4);
    if ((kind != kKindPersist && kind != kKindXyPersist) || !(flags & kFlagFadeRows)) return false;
    std::memcpy(&fade, msg.data() + 64, 8);
    std::memcpy(&rate, msg.data() + 72, 8);
    if (!(rate > 0.0) || !std::isfinite(rate) || !std::isfinite(fade)) return false;  // no fade with time
    *out = msg;
    const double aged = fade * std::exp(-rate * held_s);
    std::memcpy(&(*out)[64], &aged, 8);
    return true;
}

// ---- the accent colour ------------------------------------------------------------------------------------------------

// The user's Windows accent colour, its dark shades 1 and 2 (the light theme's accent fill and text) and its light
// shades 2 and 3 (the dark theme's; framework_plan.md, Section 165), read with UISettings.GetColorValue through Windows
// PowerShell (scm_client/accent.py); if that fails or elsewhere, #0F6CBD, Fluent 2 brandWeb 80, for the dark shades
// and #479EF5, brandWeb 100, which Fluent's dark theme takes for its brand text, for the light ones.
static void read_accent() {
    G->accent = G->accent_dark1 = G->accent_dark2 = "#0F6CBD";
    G->accent_light2 = G->accent_light3 = "#479EF5";
    G->accent_source = "fallback";
#ifdef _WIN32
    const char* cmd =
        "powershell.exe -NoProfile -NonInteractive -Command \"[void][Windows.UI.ViewManagement.UISettings,"
        "Windows.UI.ViewManagement,ContentType=WindowsRuntime];$u=New-Object Windows.UI.ViewManagement.UISettings;"
        "foreach($t in 'Accent','AccentDark1','AccentDark2','AccentLight2','AccentLight3'){$c=$u.GetColorValue("
        "[Windows.UI.ViewManagement."
        "UIColorType]::$t);'{0}=#{1:X2}{2:X2}{3:X2}' -f $t,$c.R,$c.G,$c.B}\"";
    FILE* p = _popen(cmd, "r");
    if (p == nullptr) return;
    char line[128];
    int got = 0;
    std::string a, d1, d2, l2, l3;
    while (std::fgets(line, sizeof(line), p) != nullptr) {
        std::string s(line);
        while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' ')) s.pop_back();
        size_t eq = s.find('=');
        if (eq == std::string::npos) continue;
        std::string k = s.substr(0, eq), v = s.substr(eq + 1);
        if (v.size() != 7 || v[0] != '#') continue;
        if (k == "Accent") a = v, ++got;
        if (k == "AccentDark1") d1 = v, ++got;
        if (k == "AccentDark2") d2 = v, ++got;
        if (k == "AccentLight2") l2 = v, ++got;
        if (k == "AccentLight3") l3 = v, ++got;
    }
    _pclose(p);
    if (got == 5) {
        G->accent = a;
        G->accent_dark1 = d1;
        G->accent_dark2 = d2;
        G->accent_light2 = l2;
        G->accent_light3 = l3;
        G->accent_source = "UISettings";
    }
#endif
}

// ---- the engine connection --------------------------------------------------------------------------------------------

static void close_stream() {
    if (G->level_stream) stream_close(G->level_stream);
    G->level_stream = nullptr;
    if (G->stream != nullptr) {
        if (G->reader_on) reader_free(&G->reader);
        G->reader_on = false;
        histogram_stream_closed();  // its reader reads this stream's mapping
        sti_levels_stream_closed();  // a measurement of the STI's levels reads it too
        stream_close(G->stream);
        main_stream_closed();
    }
    G->stream = nullptr;
    G->stream_key.clear();
    G->stream_key_gen = 0;
}

static void close_results() {
    lockin_results_closed();
    zoom_results_closed();
    correlation_results_closed();
    if (G->results != nullptr) results_close(G->results);
    G->results = nullptr;
    G->results_name.clear();
    main_results_closed();
    fra_results_closed();
    filter_results_closed();
    sweep_stop("engine");
}

static void close_devices() {
    if (G->devices != nullptr) devices_close(G->devices);
    G->devices = nullptr;
    G->devices_name.clear();
}

// Whether this gateway has found an engine since it started.
static bool g_engine_seen = false;

static void connect_engine() {
    char err[160];
    EngineLink* e = engine_connect("gateway", err, sizeof(err));
    if (e == nullptr) {
        // Before any engine has been found, a missing directory is the start itself: the launcher starts the gateway
        // once its engine holds the instance's lock, before the engine has opened its devices and published its
        // directory, or no engine was started. Said as a warning in the user's words, not as an error
        // (framework_plan.md, Section 161.6); once an engine has been found, a missing directory means it has gone.
        if (!g_engine_seen && std::string(err) == "no engine directory")
            gw_set_status("engine seems not started", "warning", err);
        else
            gw_set_status(std::string("no engine running (") + err + ")", "error");
        return;
    }
    g_engine_seen = true;
    gw_set_engine(std::shared_ptr<EngineLink>(e, engine_close));
    uint64_t n = engine_event_count(e);
    G->event_next = n > 30 ? n - 30 : 0;
    gw_set_status("engine found", "ok");
}

// level: "error" when the engine was lost, "ok" for the gateway's own stop, which is no fault.
static void disconnect_engine(const std::string& why, const char* level = "error") {
    close_stream();
    close_results();
    close_devices();
    preview_engine_lost();
    gw_set_engine(nullptr);
    G->have_state = false;
    gen_engine_lost();
    genfilter_engine_lost();
    incontrols_engine_lost();
    gw_set_status(why, level);
}

static void read_devices() {
    std::string name = G->have_state ? field_text(G->state.devices_mapping, sizeof(G->state.devices_mapping)) : "";
    if (name != G->devices_name) {
        close_devices();
        if (!name.empty()) {
            G->devices = devices_open(name.c_str());
            if (G->devices != nullptr) {
                G->devices_name = name;  // else tried again at the next check
                // an engine that chose its devices by the rating of interfaces at its start: the interface the user
                // picked last is reopened where it is present (framework_plan.md, Section 185.13), once per engine,
                // whose list's name holds its process and start time
                uint64_t refreshes = 0;
                std::vector<DeviceRecord> recs;
                DeviceStart start;
                if (devices_read(G->devices, &refreshes, &recs, &start) && start.choice == 1) preset_pick_reopen();
            }
        }
    }
}

static void engine_setup() {
    main_engine_setup();
    meters_engine_setup();
    zoom_engine_setup();
    correlation_engine_setup();
    filter_engine_setup();
    gen_engine_setup();
}

static void check_stream() {
    StateFields st;
    if (!engine_state(G->engine.get(), &st)) return;
    G->state = st;
    G->have_state = true;
    read_devices();
    incontrols_check();
    int slot = gw_input_slot();
    if (slot < 0) {
        close_stream();
        close_results();
        // an engine without an input (none at its start, or none chosen yet) opens one on code 60 (plan Section 62)
        gw_set_status("no input device open", "warning",
                      "The engine runs without an input. Plug the device in, open Settings (the gear at the top right "
                      "of any page), press Refresh the device list and choose it in the Input list.");
        return;
    }
    const StreamStatus& s = G->state.streams[slot];
    std::string key = field_text(s.stream_mapping, sizeof(s.stream_mapping));
    if (key != G->stream_key || s.generation != G->stream_key_gen) {
        close_stream();
        // The filtered stream (interfaces.md, Section 20.2), when the engine has one: the spectrogram and the
        // waveform measurements then read what the scope and the spectrum show.
        std::string flt = key;
        size_t at = flt.find("-str-");
        if (at != std::string::npos) flt.replace(at, 5, "-flt-");
        G->stream = at != std::string::npos ? stream_open(flt.c_str()) : nullptr;
        if (G->stream == nullptr) G->stream = stream_open(key.c_str());
        if (G->stream == nullptr) return;  // being opened: tried again at the next check
        G->stream_key = key;
        G->stream_key_gen = s.generation;
        G->reader_on = reader_init(&G->reader, &G->stream->v, G->stream->rate);
        main_stream_attached();
        histogram_stream_attached();
        lockin_stream_attached();
        G->state_dirty = true;
        gw_log("input stream attached: %s (%u Hz, %u ch)%s",
               field_text(s.device_name, sizeof(s.device_name)).c_str(), G->stream->rate, G->stream->channels,
               G->stream->name.find("-flt-") != std::string::npos ? ", filtered stream" : "");
        filter_stream_attached(static_cast<double>(G->stream->rate));
    }
    if (!G->level_stream) G->level_stream = stream_open(key.c_str());
    std::string rname = field_text(G->state.results_mapping, sizeof(G->state.results_mapping));
    if (rname != G->results_name) {
        close_results();
        if (!rname.empty()) {
            G->results = results_open(rname.c_str());
            if (G->results != nullptr) {
                G->results_name = rname;
                gw_spawn(engine_setup);
                gw_log("results mapping attached: %s", rname.c_str());
            }
        }
        G->state_dirty = true;
    }
    static const char* const kStates[] = {"closed", "open", "running", "device lost", "error"};
    const char* state = s.stream_state < 5 ? kStates[s.stream_state] : "?";
    // The first packet of every session carries the driver's discontinuity flag in shared mode, and a stream's
    // first time stamps may not yet agree with its positions, so only discontinuities and time mismatches beyond one
    // per session count as breaks (interfaces.md, Section 8.4).
    int64_t per_session = s.session > 1 ? static_cast<int64_t>(s.session) : 1;
    int64_t extra_disc = static_cast<int64_t>(s.discontinuities) - per_session;
    if (extra_disc < 0) extra_disc = 0;
    int64_t extra_tm = static_cast<int64_t>(s.time_mismatches) - per_session;
    if (extra_tm < 0) extra_tm = 0;
    uint64_t warn = s.gap_events + static_cast<uint64_t>(extra_disc) + s.repeated_packets +
                    static_cast<uint64_t>(extra_tm) + s.refused_packets;
    const ZeroRunTally& zr = G->zero_runs;
    const uint64_t zr_count = zr.slot == slot && zr.generation == s.generation ? zr.count : 0;
    // The pages show the status only at "warning" or "error" (interfaces.md, Section 8.3), every page alike, so the
    // text names no part of one page; the counts go to status_detail, which the pages put in the status's tooltip.
    // An input that has given only exact zeros for 2 s, on every channel: a device or a system that withholds the
    // signal (Windows' microphone access off for desktop programs, a muted capture switch), which the stream's counters
    // do not show (ui_audit.md, REN-3).
    const double now_s = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    const bool silent = G->input_silent_since >= 0.0 && now_s - G->input_silent_since >= 2.0;
#ifdef _WIN32
    static const char* const kSilentWhy = "Every sample of every input channel is exactly zero. Windows gives zeros when "
        "microphone access is off for desktop programs (Settings, Privacy and security, Microphone), and a muted or "
        "disabled input does the same.";
#else
    static const char* const kSilentWhy = "Every sample of every input channel is exactly zero. A muted capture switch "
        "(alsamixer, F4 for the capture controls) or a disconnected input gives zeros.";
#endif
    // A lost device (plan Section 61): the engine keeps running, the stream's slot open in "device lost" or "error"
    // with every result as it was, so the status names the device and what to do, before the input's other conditions.
    const int oslot = gw_output_slot();
    const StreamStatus* os = oslot >= 0 ? &G->state.streams[oslot] : nullptr;
    const bool in_gone = s.stream_state == ST_DEVICE_LOST || s.stream_state == ST_ERROR;
    const bool out_gone = os != nullptr && (os->stream_state == ST_DEVICE_LOST || os->stream_state == ST_ERROR);
    if (in_gone || out_gone) {
        const std::string in_name = field_text(s.device_name, sizeof(s.device_name));
        const std::string out_name = os != nullptr ? field_text(os->device_name, sizeof(os->device_name)) : "";
        std::string text;
        if (in_gone && out_gone)
            text = "the input and output devices were disconnected (" + in_name + "; " + out_name + ")";
        else if (in_gone)
            text = std::string(s.stream_state == ST_DEVICE_LOST ? "the input device was disconnected (" : "the input stream failed (") +
                   in_name + ")";
        else
            text = std::string(os->stream_state == ST_DEVICE_LOST ? "the output device was disconnected (" : "the output stream failed (") +
                   out_name + ")";
        // the button that brings it back: one for both while both are lost (plan Section 61.5)
        const std::string press = in_gone && out_gone ? "Reopen input and output"
                                  : in_gone           ? "Reopen input"
                                                      : "Reopen output";
        gw_set_status(text, "error",
                      "The engine keeps running with the results it had, so every result, log and snapshot can still be "
                      "saved. Reconnect the device, then press " + press + " in Settings (the gear at the top right "
                      "of any page), or choose another device there.");
        return;
    }
    if (std::strcmp(state, "running") != 0)
        gw_set_status(std::string("input stream ") + state, "warning");
    else if (silent)
        gw_set_status("input silent: every sample zero", "warning", kSilentWhy);
    else if (warn)
        gw_set_status("running, with breaks in the input", "warning",
                      gw_input_breaks_text(s.gap_events, static_cast<uint64_t>(extra_disc), s.repeated_packets,
                                           static_cast<uint64_t>(extra_tm), s.refused_packets));
    else if (zr_count != 0)
        // runs of exact zeros on the input (engine event 25), a suspicion worded as one, after the breaks
        // (framework_plan.md, Section 77; the user's choice)
        gw_set_status("running, runs of exact zeros in the input", "warning",
                      gw_zero_runs_text(zr_count, zr.last_channel, zr.last_frames, static_cast<double>(s.sample_rate)));
    else
        gw_set_status("running", "ok");
}

void zero_runs_take(ZeroRunTally* t, const EventData& e, int slot, uint32_t generation) {
    if (e.code != EV_ZERO_RUN || slot < 0 || static_cast<int>(e.stream) != slot) return;
    if (t->slot != slot || t->generation != generation) {
        *t = ZeroRunTally{};
        t->slot = slot;
        t->generation = generation;
    }
    if (e.arg1 == 0) {
        ++t->count;
    } else {
        t->last_channel = static_cast<int64_t>(e.arg0) + 1;
        t->last_frames = static_cast<int64_t>(e.arg1);
    }
}

void zero_runs_clear(ZeroRunTally* t) {
    t->count = 0;
    t->last_channel = 0;
    t->last_frames = 0;
}

static void read_events() {
    std::vector<EventData> evs;
    G->event_next = engine_events(G->engine.get(), G->event_next, &evs, nullptr);
    if (evs.empty()) return;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    const int in_slot = gw_input_slot();
    const StreamStatus* in_status = in_slot >= 0 ? gw_slot(in_slot) : nullptr;
    for (const EventData& e : evs) {
        if (in_status != nullptr) zero_runs_take(&G->zero_runs, e, in_slot, in_status->generation);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_int(d, o, "number", static_cast<int64_t>(e.number));
        jset_int(d, o, "code", e.code);
        const char* name = e.code >= 1 && e.code <= EV_ZERO_RUN ? event_name(e.code) : "?";
        jset_str(d, o, "name", name);
        jset_int(d, o, "stream", e.stream);
        jset_int(d, o, "index", static_cast<int64_t>(e.index));
        jset_int(d, o, "session", e.session);
        jset_int(d, o, "arg0", static_cast<int64_t>(e.arg0));
        jset_int(d, o, "arg1", static_cast<int64_t>(e.arg1));
        G->events.push_back(json_text(d, o));
        while (G->events.size() > 30) G->events.pop_front();
    }
    yyjson_mut_doc_free(d);
    G->state_dirty = true;
}

// ---- the state message ------------------------------------------------------------------------------------------------

static const char* const kEffectNames[] = {
    "echo cancellation", "noise suppression", "gain control", "beamforming", "constant tone removal", "equalizer",
    "loudness equalizer", "bass boost", "virtual surround", "virtual headphones", "speaker fill", "room correction",
    "bass management", "environmental effects", "speaker protection", "speaker compensation",
    "dynamic range compression", "far-field beamforming", "deep noise suppression"};

static yyjson_mut_val* effect_names(yyjson_mut_doc* d, uint32_t bits) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (int k = 0; k < 19; ++k)
        if (bits & (1u << k)) yyjson_mut_arr_append(a, yyjson_mut_str(d, kEffectNames[k]));
    if (bits & (1u << 31)) yyjson_mut_arr_append(a, yyjson_mut_str(d, "another effect"));
    return a;
}

// Read the newest quarter second independently of triggering, hold and the display filter.
static void input_levels(yyjson_mut_doc* d, yyjson_mut_val* input, StreamMap* stream) {
    if (!stream || !stream->rate || !stream->channels) return;
    const uint64_t end = stream->v.ring.counts->write_count.load(std::memory_order_acquire);
    const uint64_t frames = stream->rate / 4;
    std::vector<float> samples;
    if (end < frames || !stream_copy_range(stream, end - frames, end, &samples)) return;
    auto* levels = yyjson_mut_arr(d);
    bool any_signal = false;
    for (uint32_t c = 0; c < stream->channels; ++c) {
        double peak = 0, squares = 0;
        for (size_t i = c; i < samples.size(); i += stream->channels) {
            const double x = samples[i];
            if (!std::isfinite(x)) return;
            if (std::abs(x) > peak) peak = std::abs(x);
            squares += x * x;
        }
        auto* row = yyjson_mut_obj(d);
        jset_num(d, row, "peak", peak);
        jset_num(d, row, "rms", std::sqrt(squares / frames));
        yyjson_mut_arr_append(levels, row);
        if (peak > 0.0) any_signal = true;
    }
    jset_val(d, input, "levels", levels);
    // the silent input's clock (ui_audit.md, REN-3): started by a quarter second of zeros on every channel, cleared by
    // any other sample
    const double now_s = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    if (any_signal) G->input_silent_since = -1.0;
    else if (G->input_silent_since < 0.0) G->input_silent_since = now_s;
}

static yyjson_mut_val* stream_info(yyjson_mut_doc* d, int slot, const StreamStatus& s) {
    static const char* const kStates[] = {"closed", "open", "running", "device lost", "error"};
    static const char* const kFormats[] = {"unknown", "int16", "int24", "int24-in-32", "int32", "float32"};
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "slot", slot);
    jset_str(d, o, "direction", s.direction == DIR_CAPTURE ? "input" : "output");
    jset_str(d, o, "device", field_text(s.device_name, sizeof(s.device_name)));
    jset_str(d, o, "device_id", field_text(s.device_id, sizeof(s.device_id)));
    jset_str(d, o, "state", s.stream_state < 5 ? kStates[s.stream_state] : "?");
    jset_str(d, o, "share_mode", s.share_mode == 0 ? "exclusive" : "shared");
    jset_str(d, o, "wait_mode", s.wait_mode == 0 ? "event" : "timer");
    jset_int(d, o, "rate", s.sample_rate);
    jset_int(d, o, "channels", s.channels);
    jset_str(d, o, "format", s.device_format < 6 ? kFormats[s.device_format] : "?");
    jset_int(d, o, "buffer_frames", s.buffer_frames);
    // the buffer asked (ms; 0: the mode's default; framework_plan.md, Section 110.19), and whether the stream runs on
    // an ASIO driver, whose buffer_frames is the size asked
    jset_num(d, o, "buffer_asked_ms", s.buffer_asked_us * 1e-3);
    jset_bool(d, o, "asio", std::strncmp(s.device_id, "asio:", 5) == 0);
    // Android: shared streams asked in AAudio's low-latency performance mode (code 101; false on the other systems)
    jset_bool(d, o, "low_latency", s.low_latency_asked != 0);
    jset_num(d, o, "measured_rate_hz", s.measured_rate_hz);
    jset_int(d, o, "session", s.session);
    yyjson_mut_val* c = yyjson_mut_obj(d);
    jset_int(d, c, "packets", static_cast<int64_t>(s.packets));
    jset_int(d, c, "gap_events", static_cast<int64_t>(s.gap_events));
    jset_int(d, c, "gap_frames", static_cast<int64_t>(s.gap_frames));
    jset_int(d, c, "refused_packets", static_cast<int64_t>(s.refused_packets));
    jset_int(d, c, "discontinuities", static_cast<int64_t>(s.discontinuities));
    jset_int(d, c, "timestamp_errors", static_cast<int64_t>(s.timestamp_errors));
    jset_int(d, c, "silent_packets", static_cast<int64_t>(s.silent_packets));
    jset_int(d, c, "repeated_packets", static_cast<int64_t>(s.repeated_packets));
    jset_int(d, c, "position_corrections", static_cast<int64_t>(s.position_corrections));
    jset_int(d, c, "clipped_samples", static_cast<int64_t>(s.clipped_samples));
    jset_int(d, c, "time_mismatches", static_cast<int64_t>(s.time_mismatches));
    // the input's runs of exact zeros (engine event 25), a suspicion only (framework_plan.md, Section 77)
    const ZeroRunTally& zr = G->zero_runs;
    const bool zr_here = s.direction == DIR_CAPTURE && zr.slot == slot && zr.generation == s.generation;
    if (s.direction == DIR_CAPTURE) jset_int(d, c, "zero_runs", zr_here ? static_cast<int64_t>(zr.count) : 0);
    jset_val(d, o, "counters", c);
    if (s.direction == DIR_CAPTURE) {
        if (zr_here && zr.last_channel > 0) {
            yyjson_mut_val* z = yyjson_mut_obj(d);
            jset_int(d, z, "channel", zr.last_channel);
            jset_int(d, z, "frames", zr.last_frames);
            jset_val(d, o, "zero_run_last", z);
        } else {
            jset_val(d, o, "zero_run_last", yyjson_mut_null(d));
        }
    }
    yyjson_mut_val* p = yyjson_mut_obj(d);
    jset_bool(d, p, "raw_supported", s.raw_supported != 0);
    jset_bool(d, p, "raw_active", s.raw_active != 0);
    jset_bool(d, p, "effects_known", s.effects_known != 0);
    jset_val(d, p, "effects_on", effect_names(d, s.effects_on));
    jset_val(d, p, "effects_fixed", effect_names(d, s.effects_fixed));
    jset_val(d, p, "switched_off", effect_names(d, s.effects_switched_off));
    jset_str(d, p, "sysfx", s.sysfx_value == -1 ? "not set" : s.sysfx_value == 0 ? "on" : s.sysfx_value == 1 ? "off" : "?");
    jset_bool(d, p, "sysfx_changed", s.sysfx_changed != 0);
    jset_str(d, p, "mode", s.share_mode == 0 ? "exclusive" : (s.processing_mode == 0 ? "raw" : "default"));
    jset_val(d, o, "processing", p);
    yyjson_mut_val* v = yyjson_mut_obj(d);
    jset_bool(d, v, "known", s.volume_known != 0);
    jset_bool(d, v, "mute", s.volume_mute != 0);
    if (s.volume_known) {
        jset_num(d, v, "db", s.volume_db);
        jset_num(d, v, "scalar", s.volume_scalar);
    } else {
        jset_null(d, v, "db");
        jset_null(d, v, "scalar");
    }
    jset_bool(d, v, "hardware", s.volume_hardware != 0);
    jset_int(d, v, "changes", s.volume_changes);
    jset_val(d, o, "volume", v);
    return o;
}

// An ASIO driver's buffer sizes in frames as the pages offer them (interfaces.md, Section 17.6;
// frontend/scm_client/engine.py, asio_sizes, gives the same): every power of two from the smallest to the largest for a
// granularity of -1; the one size for 0; for steps, the smallest, the largest, the preferred and the powers of two
// between that the steps reach. Empty when the sizes are not known (a driver not described, or not ASIO).
static std::vector<int64_t> asio_sizes(int64_t lo, int64_t hi, int64_t preferred, int64_t granularity) {
    std::vector<int64_t> out;
    if (lo <= 0 || hi < lo) return out;
    if (granularity == 0) {
        out.push_back(preferred >= lo && preferred <= hi ? preferred : lo);
        return out;
    }
    out.push_back(lo);
    out.push_back(hi);
    if (preferred >= lo && preferred <= hi) out.push_back(preferred);
    for (int64_t p = 1; p <= hi; p *= 2)
        if (p >= lo && (granularity < 0 || (p - lo) % granularity == 0)) out.push_back(p);
    std::sort(out.begin(), out.end());
    out.erase(std::unique(out.begin(), out.end()), out.end());
    return out;
}

static void device_view(yyjson_mut_doc* d, yyjson_mut_val* m) {
    static const char* const kFormats[] = {"unknown", "int16", "int24", "int24-in-32", "int32", "float32"};
    yyjson_mut_val* v = yyjson_mut_obj(d);
    yyjson_mut_val* ins = yyjson_mut_arr(d);
    yyjson_mut_val* outs = yyjson_mut_arr(d);
    uint64_t refreshes = 0;
    std::vector<DeviceRecord> recs;
    DeviceStart start;
    if (G->devices != nullptr && devices_read(G->devices, &refreshes, &recs, &start)) {
        // each record's place in its direction's list by the rating of interfaces (device_rank.h; framework_plan.md,
        // Section 185.10), which the Settings dialog's lists follow; on Android the list's own order, as before (C6)
        const uint32_t nrec = static_cast<uint32_t>(recs.size());
        const std::vector<RankedInterface> ranked = rank_interfaces(recs.data(), nrec);
#ifdef __ANDROID__
        std::vector<int> order(nrec);
        for (uint32_t i = 0, in = 0, out = 0; i < nrec; ++i)
            order[i] = static_cast<int>(recs[i].direction == 0 ? in++ : out++);
#else
        const std::vector<int> order = rank_order(recs.data(), nrec, ranked);
#endif
        for (uint32_t i = 0; i < nrec; ++i) {
            const DeviceRecord& r = recs[i];
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "direction", r.direction == 0 ? "input" : "output");
            jset_str(d, o, "id", field_text(r.id, sizeof(r.id)));
            jset_str(d, o, "name", field_text(r.name, sizeof(r.name)));
            jset_bool(d, o, "default", r.is_default != 0);
            jset_int(d, o, "rate", r.mix_rate);
            jset_int(d, o, "channels", r.mix_channels);
            jset_str(d, o, "format", r.mix_format < 6 ? kFormats[r.mix_format] : "?");
            jset_bool(d, o, "exclusive", r.exclusive_formats > 0);
            // the rates the endpoint accepts in exclusive mode (Hz), from the record's bits (device_list.h)
            yyjson_mut_val* rates = yyjson_mut_arr(d);
            for (uint32_t b = 0; b < 8; ++b)
                if (r.exclusive_rates & (1u << b)) yyjson_mut_arr_append(rates, yyjson_mut_uint(d, kDeviceRates[b]));
            jset_val(d, o, "rates", rates);
            jset_bool(d, o, "in_use", r.in_use != 0);
            // version 2 (framework_plan.md, Section 110.19): the system's interface or an ASIO driver, which serves
            // both directions under one identifier; a driver's buffer sizes (frames) and its preferred one
            jset_str(d, o, "backend", r.backend == DEVICE_BACKEND_ASIO ? "asio" : "system");
            yyjson_mut_val* sizes = yyjson_mut_arr(d);
            for (int64_t n : asio_sizes(r.asio_min_size, r.asio_max_size, r.asio_preferred_size, r.asio_granularity))
                yyjson_mut_arr_append(sizes, yyjson_mut_sint(d, n));
            jset_val(d, o, "sizes", sizes);
            jset_int(d, o, "preferred_size", r.asio_preferred_size);
            // what the rating reads (framework_plan.md, Section 185): the formats and the most channels accepted in
            // exclusive mode among those tried, the interface the endpoint belongs to, and its place in the list
            yyjson_mut_val* formats = yyjson_mut_arr(d);
            for (uint32_t f = 1; f < 6; ++f)
                if (r.format_bits & (1u << f)) yyjson_mut_arr_append(formats, yyjson_mut_str(d, kFormats[f]));
            jset_val(d, o, "formats", formats);
            jset_int(d, o, "max_channels", r.max_channels);
            jset_int(d, o, "interface", r.interface_id);
            jset_int(d, o, "order", order[i]);
            yyjson_mut_arr_append(r.direction == 0 ? ins : outs, o);
        }
    }
    jset_val(d, v, "inputs", ins);
    jset_val(d, v, "outputs", outs);
    jset_int(d, v, "refreshes", static_cast<int64_t>(refreshes));
    // how the engine chose its devices at start (framework_plan.md, Sections 185.11 and 185.13): by the rating, the
    // interface it opened and the rate it asked, and what the gateway did with the interface picked last
    yyjson_mut_val* sv = yyjson_mut_obj(d);
    jset_bool(d, sv, "rated", start.choice == 1);
    jset_int(d, sv, "interface", start.interface_id);
    jset_int(d, sv, "rate", start.rate);
    jset_str(d, sv, "kept", preset_pick_status());
    jset_val(d, v, "start", sv);
    jset_val(d, m, "devices", v);
}

static std::string state_message() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "state");
    // The platform the gateway was built for, so that the pages word the devices' modes for it (interfaces.md,
    // Sections 27.5 and 27.6): "windows", "linux" or "android" (framework_plan.md, Section 159.26).
#ifdef _WIN32
    jset_str(d, m, "platform", "windows");
#elif defined(__ANDROID__)
    jset_str(d, m, "platform", "android");
#else
    jset_str(d, m, "platform", "linux");
#endif
    // the program's build (framework_plan.md, Section 38.12; interfaces.md, Section 8.3): its build number, 0 when
    // not known, its commit, "" when not known, whether its sources held changes, and its version text
    yyjson_mut_val* program = yyjson_mut_obj(d);
    jset_int(d, program, "build", SCM_PROGRAM_BUILD);
    jset_str(d, program, "commit", SCM_PROGRAM_COMMIT);
    jset_bool(d, program, "dirty", SCM_PROGRAM_DIRTY != 0);
    jset_str(d, program, "version", SCM_PROGRAM_VERSION);
    jset_val(d, m, "program", program);
    jset_str(d, m, "status", G->status);
    jset_str(d, m, "level", G->level);
    jset_str(d, m, "status_detail", G->status_detail);
    jset_bool(d, m, "running", G->running);
    jset_null(d, m, "engine");
    jset_null(d, m, "input");
    jset_null(d, m, "output");
    jset_bool(d, m, "engine_live", G->results != nullptr);
    jset_str(d, m, "accent_source", G->accent_source);
    jset_reply(d, m, "counters_message", G->counters_message, "counters_message");
    jset_reply(d, m, "request_message", G->request_message, "request_message");
    jset_reply(d, m, "input_message", G->input_message, "input_message");
    jset_reply(d, m, "output_message", G->output_message, "output_message");
    yyjson_mut_val* evs = yyjson_mut_arr(d);
    size_t first = G->events.size() > 12 ? G->events.size() - 12 : 0;
    for (size_t i = first; i < G->events.size(); ++i) {
        yyjson_doc* ed = yyjson_read(G->events[i].data(), G->events[i].size(), 0);
        if (ed != nullptr) {
            yyjson_mut_arr_append(evs, yyjson_val_mut_copy(d, yyjson_doc_get_root(ed)));
            yyjson_doc_free(ed);
        }
    }
    jset_val(d, m, "events", evs);
    if (G->engine) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_int(d, e, "pid", G->engine->pid);
        jset_int(d, e, "heartbeat_ms", static_cast<int64_t>(G->engine->heartbeat_ms));
        jset_val(d, m, "engine", e);
    }
    if (G->have_state) {
        int i = gw_input_slot();
        if (i >= 0) {
            const auto& capture = G->state.streams[i];
            auto* input = stream_info(d, i, capture);
            if (capture.stream_state == ST_RUNNING && capture.generation == G->stream_key_gen)
                input_levels(d, input, G->level_stream);
            jset_val(d, m, "input", input);
        }
        int o = gw_output_slot();
        if (o >= 0) jset_val(d, m, "output", stream_info(d, o, G->state.streams[o]));
        if (G->state.last_error) jset_str(d, m, "last_error", field_text(G->state.last_error_text, sizeof(G->state.last_error_text)));
    }
    device_view(d, m);
    main_state(d, m);
    gen_state(d, m);
    preview_state(d, m);
    lockin_state(d, m);
    fra_state(d, m);
    sti_levels_state(d, m);
    meters_state(d, m);
    histogram_state(d, m);
    zoom_state(d, m);
    correlation_state(d, m);
    filter_state(d, m);
    incontrols_state(d, m);
    genfilter_state(d, m);
    sweep_state(d, m);
    impedance_state(d, m);
    calibration_state(d, m);
    files_state(d, m);
    record_state(d, m);
    preset_state(d, m);
    remote_state(d, m);  // a program's last change, which the pages' headers show (framework_plan.md, Section 50.9)
    gw_replies_state(d, m);  // last: the tags of the replies the parts wrote above (interfaces.md, Section 8.3)
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

// ---- the loop's pace ---------------------------------------------------------------------------------------------------
// Each pass starts one period after the last deadline, so that the passes keep their rate whatever each takes; a pass
// late by more than a period starts the schedule again from now instead of catching up in a burst. On Windows a sleep
// ends on the system timer's tick, 15.625 ms unless a program asks for less, which made the period of 1/30 s last
// 46.9 ms (21 passes a second): the wait there is a high-resolution waitable timer, as the engine's WASAPI thread uses
// (performance_review.md, "The gateway runs at 21 passes a second on Windows").
#if defined(_WIN32) && !defined(CREATE_WAITABLE_TIMER_HIGH_RESOLUTION)
#define CREATE_WAITABLE_TIMER_HIGH_RESOLUTION 0x00000002  // Windows 10 1803 and later; older systems refuse it
#endif
class Pacer {
public:
    explicit Pacer(double period) : period_(period), next_(mono_seconds()) {
#ifdef _WIN32
        timer_ = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        if (timer_ == nullptr) timer_ = CreateWaitableTimerExW(nullptr, nullptr, 0, TIMER_ALL_ACCESS);
#endif
    }
    ~Pacer() {
#ifdef _WIN32
        if (timer_ != nullptr) CloseHandle(timer_);
#endif
    }
    Pacer(const Pacer&) = delete;
    Pacer& operator=(const Pacer&) = delete;
    void wait() {
        next_ += period_;
        const double now = mono_seconds();
        if (next_ < now - period_) next_ = now;
        const double left = next_ - now;
        if (left <= 0) return;
#ifdef _WIN32
        if (timer_ != nullptr) {
            LARGE_INTEGER due;
            due.QuadPart = -static_cast<LONGLONG>(left * 1e7);  // relative, in units of 100 ns
            if (SetWaitableTimer(timer_, &due, 0, nullptr, nullptr, FALSE) &&
                WaitForSingleObject(timer_, INFINITE) == WAIT_OBJECT_0)
                return;
        }
#endif
        std::this_thread::sleep_for(std::chrono::duration<double>(left));
    }

private:
    double period_, next_;
#ifdef _WIN32
    HANDLE timer_ = nullptr;
#endif
};

// ---- the main loop ----------------------------------------------------------------------------------------------------

static void pump() {
    double t_retry = 0, t_state = 0, t_readout = 0, t_check = 0, t_sources = 0, t_avail = 0;
    bool output_gone_seen = false;  // the output's loss already told to the generator (plan Section 61.5)
    Pacer pacer(G->period);
    while (true) {
        const double t = mono_seconds();
        gw_lock();
        if (G->quit) {
            gw_unlock();
            return;
        }
        try {  // fix E: a pass that throws is abandoned, said in the console, and the loop goes on
            if (!G->engine) {
                if (t >= t_retry) {
                    t_retry = t + 1.0;
                    connect_engine();
                }
            }
            if (G->engine) {
                if (!engine_alive(G->engine.get())) {
                    // A heartbeat that lapses while the same engine process still runs and the directory still
                    // names it belongs to an engine that is busy or paused, not gone: the gateway keeps the link
                    // and the settings the engine holds, and waits. Only an engine that stopped or was replaced is
                    // let go; the next one found gets every setting again (interfaces.md, Section 8).
                    if (!engine_same_runs(G->engine.get())) {
                        disconnect_engine("the engine stopped (its heartbeat stopped)");
                    } else if (G->engine_quiet_since == 0.0) {
                        G->engine_quiet_since = t;
                        gw_set_status("the engine is not answering; waiting for it, settings kept", "warning");
                    }
                } else {
                    if (G->engine_quiet_since != 0.0) {  // the status follows the stream again at the next check
                        gw_log("the engine answers again after %.1f s; its settings kept", t - G->engine_quiet_since);
                        G->engine_quiet_since = 0.0;
                        t_check = 0.0;
                    }
                    if (t >= t_check) {
                        t_check = t + 0.25;
                        check_stream();
                        preview_check();
                        genfilter_check();
                        read_events();
                        meters_check();
                    }
                    // A lost or failed output (plan Section 61.5): the engine dropped every tone and source, so
                    // the generator's state says so once, and the sources' status is not asked for while it
                    // lasts, since the engine refuses it until the output is reopened
                    const bool out_gone = gw_output_gone();
                    if (out_gone && !output_gone_seen) gen_output_lost();
                    output_gone_seen = out_gone;
                    if (G->engine && t >= t_sources && gw_output_slot() >= 0 && !out_gone) {
                        t_sources = t + 1.0;
                        gen_poll();
                    }
                    if (G->engine) fra_tick(t);
                    if (G->engine && G->reader_on) {
                        main_read();
                        // for the pages, and for a program through the remote page once it is made (Section 50.9)
                        const bool traces = G->running && (page_count() > 0 || remote_page_id() > 0);
                        if (traces) main_send_traces();
                        if (G->results != nullptr) {  // also without a page: the lock-in history keeps filling
                            lockin_tick(t);
                            meters_tick(t);
                            filter_tick(t);
                            zoom_tick();  // the zoom runs on without a page; its rows are kept for one to come
                            correlation_tick();  // the entries as the streams allow; the newest rows to the pages
                        }
                        // the readout only to the connections that show it (the view "readout", on unless a page
                        // says otherwise), and built only while one does (performance_review.md); a page shows only
                        // the newest, so a newer one takes the place of one still waiting (interfaces.md, Section 8.11)
                        // and while the Meters trend's log is being saved with a spectrum or waveform trace, with or
                        // without a page (framework_plan.md, Section 56.4), from the engine's newest results also when
                        // the pages' copies were not taken in this pass (Section 131)
                        if ((view_wanted(V_READOUT) || meters_log_wants("readout")) && t >= t_readout) {
                            t_readout = t + 0.2;
                            main_readout_due(traces);
                        }
                    }
                    if (G->engine) preview_tick(t);
                    if (G->engine && G->stream != nullptr) histogram_tick(t);  // only while a page shows it
                }
            }
            record_tick(t);
            sti_levels_tick(t);  // a measurement of the STI's levels, live or from a file
            // the traces offered changed (a result arrived, or a restart withdrew one): the state at once
            if (page_count() > 0 && t >= t_avail) {
                t_avail = t + 0.2;
                if (files_available_changed()) G->state_dirty = true;
            }
            // Newest-only (interfaces.md, Section 8.11): every state carries every field and every stored reply as it
            // is now (Section 8.3), so a newer state loses nothing of one still waiting for a slow page and takes its
            // place.
            if (page_count() > 0 && (G->state_dirty || t >= t_state)) {
                t_state = t + 1.0;
                G->state_dirty = false;
                send_all_newest(KEY_STATE, state_message());
            }
            if (t - G->t_compact > 60.0) {
                G->t_compact = t;
                json_store_compact(&G->store);
            }
        } catch (const std::exception& e) {
            gw_caught("the main loop", e.what());
        } catch (...) {
            gw_caught("the main loop", "an error that is not a standard exception");
        }
        if (gw_lock_held()) gw_unlock();
        pacer.wait();
    }
}

// ---- page messages ----------------------------------------------------------------------------------------------------

static void handle(const char* kind, const Msg* m) {
    // Every reply stored while a page's request is handled answers that page (interfaces.md, Section 8.3); a message
    // the gateway makes itself (page 0) while it handles a page's request belongs to that request.
    const GwOrigin origin(m->page > 0 ? m->page : gw_origin());
    if (std::strcmp(kind, "views") == 0) {
        if (!page_open(m->page)) return;
        unsigned old = page_views(m->page), now = 0;
        for (int v = 0; v < V_COUNT; ++v) {
            bool dflt = (kDefaultViews >> v & 1u) != 0;
            if (mbool(m, kViewNames[v], dflt)) now |= 1u << v;
        }
        set_page_views(m->page, now);
        unsigned added = now & ~old;
        // The latest trace of a view just asked for, at once, from the cache that the pages share. A persistence
        // picture fades with time from its publication, and the page counts its fade from the picture's arrival: one
        // that waited in the cache (a tab shown again) goes to this page as a copy faded by the time it waited
        // (interfaces.md, Section 24.5), the cached one unchanged for the other pages.
        for (int v = 0; v < V_COUNT; ++v) {
            if (!(added >> v & 1u) || v == V_SPECTROGRAM || !g_cached[v]) continue;
            std::string aged;
            if (persist_aged(*g_cached[v], mono_seconds() - g_cached_at[v], &aged))
                send_page_frame(m->page, v, std::make_shared<const std::string>(std::move(aged)));
            else
                send_page_frame(m->page, v, g_cached[v], g_cached_span[v][0], g_cached_span[v][1]);
        }
        main_views_added(m->page, added);
        fra_views_added(m->page, added);
        sweep_views_added(m->page, added);
        calibration_views_added(m->page, added);
        impedance_views_added(m->page, added);
        zoom_views_added(m->page, added);
        preview_check();
    } else if (std::strcmp(kind, "run") == 0) {
        G->running = mbool(m, "running", true);
    } else if (std::strcmp(kind, "display") == 0) {
        // The page's rate (interfaces.md, Section 8.11): its newest-only views' frames and the spectrogram's rows go
        // to it at most max_rate times a second, 0 for no limit. A number outside 0 to 120 is held to that range;
        // anything else leaves the rate as it was. Nothing of the state changes, so no state message follows.
        yyjson_val* v = mget(m, "max_rate");
        if (v != nullptr && yyjson_is_num(v)) {
            const double r = yyjson_get_num(v);
            if (!std::isnan(r)) set_page_rate(m->page, r < 0.0 ? 0.0 : r);  // no upper bound (plan Section 57)
        }
        return;
    } else if (main_handle(kind, m) || preview_handle(kind, m) || gen_handle(kind, m) || lockin_handle(kind, m) ||
               meters_handle(kind, m) || filter_handle(kind, m) || incontrols_handle(kind, m) ||
               genfilter_handle(kind, m) || fra_handle(kind, m) || sti_levels_handle(kind, m) ||
               sweep_handle(kind, m) || impedance_handle(kind, m) || calibration_handle(kind, m) ||
               histogram_handle(kind, m) || zoom_handle(kind, m) || correlation_handle(kind, m) ||
               files_handle(kind, m) || record_handle(kind, m) || preset_handle(kind, m)) {
    }
    G->state_dirty = true;
}

void gw_page_opened(int page) {
    gw_lock();
    gw_log("page connected (%d open)", page_count());
    G->state_dirty = true;
    main_page_opened(page);
    gw_unlock();
}

void gw_page_message(int page, const char* text, size_t len) {
    Msg m;
    if (!msg_parse(text, len, &m)) return;
    m.page = page;
    std::string kind = mstr(&m, "type", "");
    gw_lock();
    try {  // fix E: a message that throws is abandoned, not the gateway
        handle(kind.c_str(), &m);
    } catch (const std::exception& e) {
        gw_caught(("a page's " + kind + " message").c_str(), e.what());
    } catch (...) {
        gw_caught(("a page's " + kind + " message").c_str(), "an error that is not a standard exception");
    }
    if (gw_lock_held()) gw_unlock();
    msg_free(&m);
}

void gw_page_closed(int page) {
    gw_lock();
    meters_log_page_closed(page);  // its trend's traces leave the meters log (plan Section 55)
    gw_log("page disconnected (%d open)", page_count());
    gw_unlock();
}

// ---- routes -----------------------------------------------------------------------------------------------------------

// A page's HTML with a validator: the browser asks each time and gets 304 for a page that did not change
// (http_send_file; interfaces.md, Section 8.11).
static int page_file(mg_connection* conn, const char* file) {
    http_send_file(conn, web_dir() + "/" + file, "Cache-Control: no-cache\r\n");
    return 200;
}

static int r_index(mg_connection* c, void*) { return page_file(c, "index.html"); }
static int r_generator(mg_connection* c, void*) { return page_file(c, "generator.html"); }
static int r_meters(mg_connection* c, void*) { return page_file(c, "meters.html"); }
static int r_filters(mg_connection* c, void*) { return page_file(c, "filters.html"); }
static int r_lockin(mg_connection* c, void*) { return page_file(c, "lockin.html"); }
static int r_sweeps(mg_connection* c, void*) { return page_file(c, "sweeps.html"); }
static int r_fra(mg_connection* c, void*) { return page_file(c, "fra.html"); }
static int r_correlation(mg_connection* c, void*) { return page_file(c, "correlation.html"); }

static int r_favicon(mg_connection* c, void*) { return page_file(c, "favicon.ico"); }

static int r_theme(mg_connection* c, void*) {
    gw_lock();
    std::string css = "/* The user's Windows accent, read with UISettings.GetColorValue when the gateway started\n"
                      "   (interfaces.md, Section 9, [U2]); fallback #0F6CBD, Fluent 2 brandWeb 80 [U3].\n"
                      "   Source of these values: " + G->accent_source + ". */\n:root {\n    --accent: " + G->accent +
                      ";\n    --accent-dark1: " + G->accent_dark1 +
                      ";  /* AccentFillColorDefault in the light theme [U1] */\n    --accent-dark2: " +
                      G->accent_dark2 + ";  /* AccentTextFillColorPrimary in the light theme [U1] */\n    --accent-light2: " +
                      G->accent_light2 + ";  /* AccentFillColorDefault in the dark theme [U1] */\n    --accent-light3: " +
                      G->accent_light3 + ";  /* AccentTextFillColorPrimary in the dark theme [U1] */\n}\n";
    gw_unlock();
    http_send(c, 200, "text/css", css, "Cache-Control: no-store\r\n");
    return 200;
}

static int r_stop(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    if (std::strcmp(ri->request_method, "POST") != 0) {
        http_not_found(c);
        return 404;
    }
    const char* ct = mg_get_header(c, "Content-Type");
    if (ct == nullptr || std::strncmp(ct, "application/json", 16) != 0) {
        http_send(c, 415, "text/plain", "415: Unsupported Media Type");
        return 415;
    }
    // The body carries no parameters. Signal the engine as soon as the request headers are
    // accepted, before waiting for the gateway state lock or a command-ring slot.
    std::shared_ptr<EngineLink> e;
    {
        std::lock_guard<std::mutex> lock(g_stop_engine_mu);
        e = g_stop_engine.lock();
    }
    if (!e) {
        http_send(c, 503, "application/json", "{\"message\": \"Engine disconnected.\"}");
        return 503;
    }
    const uint64_t generation = engine_stop_now(e.get());
    gw_lock();
    if (G->engine == e) {
        gen_stop_output();
        sweep_stop("stop");  // a sweep ends without playing its stimulus again
        fra_stop_output();
        G->state_dirty = true;
        gw_log("stop output sent (generation %llu)", static_cast<unsigned long long>(generation));
    }
    gw_unlock();
    char body[128];
    std::snprintf(body, sizeof(body), "{\"generation\": %llu, \"message\": \"Output stopped.\"}",
                  static_cast<unsigned long long>(generation));
    http_send(c, 200, "application/json", body);
    return 200;
}

// POST /shutdown (interfaces.md, Section 8): the engine and the gateway stop, each as on its own Ctrl+C, so that a
// program started on a computer reached over the network can be ended from the page (Shut down in the pages' Settings
// dialog, behind a question). Tones, sources and the meters' bank go off as at the gateway's own stop, the engine gets
// SHUTDOWN (code 99), its link is closed so that nothing more is sent to it, and the gateway answers and then ends its
// loop. A launcher that started both sees them end and ends too. The body carries no parameters, as for /stop.
static int r_shutdown(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    if (std::strcmp(ri->request_method, "POST") != 0) {
        http_not_found(c);
        return 404;
    }
    const char* ct = mg_get_header(c, "Content-Type");
    if (ct == nullptr || std::strncmp(ct, "application/json", 16) != 0) {
        http_send(c, 415, "text/plain", "415: Unsupported Media Type");
        return 415;
    }
    gw_lock();
    const std::shared_ptr<EngineLink> e = G->engine;
    if (e) {
        gen_shutdown();
        meters_shutdown();
    }
    gw_unlock();
    CmdResult r{};
    r.status = -1;
    if (e) engine_command(e.get(), CMD_SHUTDOWN, 0, nullptr, 0, nullptr, 0, nullptr, 2.0, &r);
    const bool engine_stops = e && cmd_ok(&r);
    gw_lock();
    if (e && G->engine == e) disconnect_engine("shut down from a page", "warning");
    G->quit = true;
    gw_log("shutdown from a page (%s): %s", ri->remote_addr,
           !e ? "no engine was attached; the gateway stops"
              : engine_stops ? "the engine stops, then the gateway" : "the engine did not answer; the gateway stops");
    gw_unlock();
    const char* body = !e ? "{\"engine\": false, \"message\": \"No engine was attached; the gateway stops.\"}"
                       : engine_stops ? "{\"engine\": true, \"message\": \"The engine and the gateway stop.\"}"
                                      : "{\"engine\": false, \"message\": \"The engine did not answer; the gateway "
                                        "stops.\"}";
    http_send(c, 200, "application/json", body);
    return 200;
}

void gw_wire_parts();  // wiring.cpp

// ---- running ------------------------------------------------------------------------------------------------------------

void gw_run() { pump(); }

void gw_shutdown() {
    gw_lock();
    if (G->engine) {
        gen_shutdown();
        meters_shutdown();
    }
    disconnect_engine("gateway stopped", "ok");
    gw_unlock();
}

void gw_init(double fps) {
    G->period = 1.0 / (fps > 0 ? fps : 30.0);
    G->quit = false;
    G->have_state = false;
    G->status = "looking for the engine";
    G->level = "error";
    G->state_dirty = true;
    G->running = true;
    G->event_next = 0;
    G->stream = nullptr;
    G->stream_key_gen = 0;
    G->reader_on = false;
    G->results = nullptr;
    G->devices = nullptr;
    G->t_compact = mono_seconds();
    gw_replies_reset();
    json_store_init(&G->store);
    read_accent();
    main_init();
    gen_init();
    preview_init();
    lockin_init();
    zoom_init();
    correlation_init();
    fra_init();
    sti_levels_init();
    meters_init();
    filter_init();
    incontrols_init();
    genfilter_init();
    sweep_init();
    impedance_init();
    calibration_init();
    files_init();
    record_init();
    preset_init();

    server_route("/$", r_index);
    server_route("/generator$", r_generator);
    server_route("/meters$", r_meters);
    server_route("/filters$", r_filters);
    server_route("/lockin$", r_lockin);
    server_route("/sweeps$", r_sweeps);
    server_route("/fra$", r_fra);
    server_route("/correlation$", r_correlation);
    server_route("/theme.css$", r_theme);
    server_route("/favicon.ico$", r_favicon);
    server_route("/stop$", r_stop);
    server_route("/shutdown$", r_shutdown);
    gen_route_init();
    fra_route_init();
    remote_init();  // the REST front end, /api/v1/ (framework_plan.md, Section 50.9)
    gw_wire_parts();
}

std::string gw_state_message() { return state_message(); }
void gw_handle(const char* kind, const Msg* m) { handle(kind, m); }
