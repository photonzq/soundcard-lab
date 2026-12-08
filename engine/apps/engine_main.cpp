// The engine executable (framework plan, Sections 2, 3 and 7; notes/framework/interfaces.md): it opens one capture
// stream and one render stream from its command line, keeps them running, publishes the control, stream, directory,
// command and results mappings, and executes the commands that clients write into the command ring: tones and the
// generator's other sources on the output, the live oscilloscope and spectrum of the input (published in the results
// mapping), ping and shutdown. Clients (the Python gateway, scripts) read the results and the samples.
//
// Usage: engine --help
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <objbase.h>

#include "command_ring.h"
#include "engine_dir.h"
#include "engine_host.h"
#include "gen_commands.h"
#include "live.h"
#include "wasapi_devices.h"
#include "wasapi_stream.h"

static std::atomic<int> g_stop{0};

static BOOL WINAPI on_ctrl(DWORD) {
    g_stop.store(1);
    return TRUE;
}

constexpr uint32_t kScopePoints = 8192;   // values per channel of a scope result (the gateway asks for 2 per pixel)
constexpr uint32_t kMaxNfft = 262144;     // longest spectrum segment
constexpr double kAutoTimeoutS = 0.25;    // auto trigger: an untriggered trace after this long without a trigger

struct Options {
    int capture_device;  // index among active capture endpoints; -1 = default
    int render_device;
    ShareMode capture_share;
    ShareMode render_share;
    WaitMode wait;
    double buffer_ms;
    uint32_t poll_ms;
    double queue_ms;
    double ring_seconds;
    double limit_dbfs;
    double ramp_ms;
    double position_tolerance_ms;
    bool no_capture;
    bool no_render;
};

static void usage() {
    std::printf(
        "usage: engine [options]\n"
        "  --capture-device N   capture endpoint index from device_lister (default: the default endpoint)\n"
        "  --render-device N    render endpoint index (default: the default endpoint)\n"
        "  --capture-shared     capture in shared mode (default exclusive)\n"
        "  --render-shared      render in shared mode (default exclusive)\n"
        "  --event | --timer    event-driven or timer-driven waiting (default timer-driven)\n"
        "  --buffer-ms B        buffer duration (default 200 ms timer-driven, the period event-driven)\n"
        "  --poll-ms P          poll interval in timer-driven mode (default 2)\n"
        "  --queue-ms Q         frames kept queued ahead of the output (default 100 ms)\n"
        "  --ring-seconds T     ring length (default 10)\n"
        "  --limit-dbfs L       output level limit (default -6 dBFS)\n"
        "  --ramp-ms R          ramps of tone and source starts, stops and level changes (default 10)\n"
        "  --no-capture | --no-render\n");
}

static bool parse(int argc, char** argv, Options* o) {
    std::memset(o, 0, sizeof(*o));
    o->capture_device = -1;
    o->render_device = -1;
    o->capture_share = SHARE_EXCLUSIVE;
    o->render_share = SHARE_EXCLUSIVE;
    o->wait = WAIT_TIMER;
    o->poll_ms = 2;
    o->queue_ms = 100;
    o->ring_seconds = 10;
    o->limit_dbfs = -6;
    o->ramp_ms = 10;
    o->position_tolerance_ms = 1;
    for (int i = 1; i < argc; ++i) {
        const char* a = argv[i];
        bool has_value = i + 1 < argc;
        if (!std::strcmp(a, "--help")) return false;
        else if (!std::strcmp(a, "--capture-shared")) o->capture_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--render-shared")) o->render_share = SHARE_SHARED;
        else if (!std::strcmp(a, "--event")) o->wait = WAIT_EVENT;
        else if (!std::strcmp(a, "--timer")) o->wait = WAIT_TIMER;
        else if (!std::strcmp(a, "--no-capture")) o->no_capture = true;
        else if (!std::strcmp(a, "--no-render")) o->no_render = true;
        else if (!has_value) return false;
        else if (!std::strcmp(a, "--capture-device")) o->capture_device = std::atoi(argv[++i]);
        else if (!std::strcmp(a, "--render-device")) o->render_device = std::atoi(argv[++i]);
        else if (!std::strcmp(a, "--buffer-ms")) o->buffer_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--poll-ms")) o->poll_ms = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--queue-ms")) o->queue_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ring-seconds")) o->ring_seconds = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ramp-ms")) o->ramp_ms = std::atof(argv[++i]);
        else return false;
    }
    return !(o->no_capture && o->no_render);
}

static bool open_stream(WasapiStream* ws, bool render, int index, ShareMode share, const Options& o, char* err,
                        size_t errlen) {
    std::vector<DeviceInfo> devs(32);
    const wchar_t* id = nullptr;
    if (index >= 0) {
        int n = wasapi_list(!render, devs.data(), static_cast<int>(devs.size()), err, errlen);
        if (index >= n) {
            std::snprintf(err, errlen, "no %s endpoint %d (found %d)", render ? "render" : "capture", index, n);
            return false;
        }
        id = devs[index].id;
    }
    StreamConfig sc = {};
    sc.device_id = id;
    sc.share = share;
    sc.wait = o.wait;
    sc.buffer_100ns = static_cast<uint64_t>(o.buffer_ms * 1e4);
    sc.poll_ms = o.poll_ms;
    sc.render = render;
    return wasapi_open(ws, &sc, err, errlen) == 0;
}

static void print_stream(const char* what, const WasapiStream& ws) {
    std::printf("%s: %s\n  %s mode, %s, %s, %u Hz, %u channels; buffer %u frames = %.3f ms\n", what, ws.name,
                ws.share == SHARE_EXCLUSIVE ? "exclusive" : "shared",
                ws.wait == WAIT_EVENT ? "event-driven" : "timer-driven", format_name(ws.format), ws.rate, ws.channels,
                ws.buffer_frames, ws.buffer_100ns / 1e4);
}

static void set_status(StreamStatus* st, const WasapiStream& ws) {
    std::snprintf(st->device_name, sizeof(st->device_name), "%s", ws.name);
    WideCharToMultiByte(CP_UTF8, 0, ws.id, -1, st->device_id, sizeof(st->device_id), nullptr, nullptr);
    st->share_mode = ws.share;
    st->wait_mode = ws.wait;
    st->buffer_frames = ws.buffer_frames;
    st->period_100ns = ws.period_100ns;
}

static uint64_t now_ms() {
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
            .count());
}

static bool process_alive(uint32_t pid) {
    HANDLE h = OpenProcess(SYNCHRONIZE, FALSE, pid);
    if (h == nullptr) return false;
    bool alive = WaitForSingleObject(h, 0) == WAIT_TIMEOUT;
    CloseHandle(h);
    return alive;
}

static void reply(CommandRecord* r, int32_t code, const char* text) {
    r->result_code = code;
    std::snprintf(r->reply, sizeof(r->reply), "%s", text);
}

static uint64_t frames_of(double seconds, double fs) {
    return seconds > 0.0 ? static_cast<uint64_t>(std::llround(seconds * fs)) : 0;
}

// The oscilloscope's settings as the last SCOPE_SET gave them, kept so that the generator trigger can be set again
// when its tone or the offset Delta changes.
struct ScopeKeep {
    bool set;
    LiveScopeSettings s;
    uint32_t tone;            // generator trigger: the tone number
    uint64_t tone_index0, tone_phase0, tone_step;  // the tone's reference the trigger was set with
};

// Fill the generator trigger's reference from the tone's published phase. False if the tone does not play.
static bool fill_generator_reference(GenCommandQueue* q, uint32_t tone, double delta, TriggerConfig* tc,
                                     ScopeKeep* keep) {
    uint64_t i0 = 0, p0 = 0, st = 0;
    const bool playing = q != nullptr && gen_commands_tone_reference(q, tone, &i0, &p0, &st);
    tc->ref_index0 = i0;
    tc->ref_phase0 = p0;
    tc->ref_step = playing ? st : 0;  // 0: no tone, so no trigger (auto mode then shows untriggered traces)
    tc->ref_delta = delta;
    keep->tone_index0 = i0;
    keep->tone_phase0 = p0;
    keep->tone_step = tc->ref_step;
    return playing;
}

// A demodulator's settings as the last LOCKIN_SET gave them, kept so that a generator reference follows its tone.
struct LockinKeep {
    bool set;
    DemodConfig c;
    uint32_t tone;  // REF_GENERATOR: the tone number
};

// Give the bank a new lock-in stream whenever its output rate changes (interfaces.md, Section 16.2).
static void lockin_stream_follow(EngineHost* host, Live* live, uint32_t* stream_rate) {
    const uint32_t rate = static_cast<uint32_t>(std::llround(lockin_rate(live_lockin(live))));
    if (rate == *stream_rate) return;
    char err[160];
    StreamViews* v = host_create_lockin_stream(host, rate, 60.0, err, sizeof(err));
    if (v == nullptr) {
        std::printf("lock-in stream: %s\n", err);
        return;
    }
    live_lockin_stream(live, v, host->lockin_map.name, host->lockin_generation);
    *stream_rate = rate;
}

int main(int argc, char** argv) {
    Options o;
    if (!parse(argc, argv, &o)) {
        usage();
        return 2;
    }
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        std::printf("COM initialisation failed\n");
        return 1;
    }
    char err[256];
    EngineHost host;
    if (!host_create_control(&host, 4096, 100, err, sizeof(err))) {
        std::printf("control mapping: %s\n", err);
        return 1;
    }

    // ---- streams -------------------------------------------------------------------------------------------------
    WasapiStream cs = {}, rs = {};
    int cslot = -1, rslot = -1;
    Generator gen, staging;
    GenCommandQueue* queue = nullptr;  // on the heap: each of its records holds a whole source
    bool have_gen = false;
    if (!o.no_capture) {
        if (!open_stream(&cs, false, o.capture_device, o.capture_share, o, err, sizeof(err))) {
            std::printf("capture stream: %s\n", err);
            return 1;
        }
        print_stream("input", cs);
        StreamSizing csz = {};
        csz.sample_rate = cs.rate;
        csz.channels = cs.channels;
        csz.device_format = cs.format;
        csz.largest_write_frames = cs.buffer_frames;
        csz.min_packet_frames = cs.rate / 1000;
        csz.ring_seconds = o.ring_seconds;
        csz.gap_max_seconds = 2.0;
        csz.position_tolerance_seconds = o.position_tolerance_ms * 1e-3;
        csz.drop_repeats = true;
        csz.time_tolerance_seconds = 5e-3;  // the time rule of ingest.h, with the tolerance of the FFT demo
        cslot = host_open_capture(&host, &csz, err, sizeof(err));
        if (cslot < 0) {
            std::printf("capture slot: %s\n", err);
            return 1;
        }
        set_status(host_status(&host, cslot), cs);
    }
    if (!o.no_render) {
        if (!open_stream(&rs, true, o.render_device, o.render_share, o, err, sizeof(err))) {
            std::printf("render stream: %s\n", err);
            return 1;
        }
        print_stream("output", rs);
        gen_init(&gen, rs.channels, rs.rate);
        gen_init(&staging, rs.channels, rs.rate);
        have_gen = true;
        queue = new GenCommandQueue;
        gen_commands_init(queue, static_cast<uint32_t>(o.ramp_ms * 1e-3 * rs.rate));
        StreamSizing rsz = {};
        rsz.sample_rate = rs.rate;
        rsz.channels = rs.channels;
        rsz.device_format = rs.format;
        rsz.largest_write_frames = rs.buffer_frames;
        rsz.min_packet_frames = rs.rate / 1000;
        rsz.ring_seconds = o.ring_seconds;
        rsz.level_limit_dbfs = o.limit_dbfs;
        rslot = host_open_render(&host, &rsz, &gen, err, sizeof(err));
        if (rslot < 0) {
            std::printf("render slot: %s\n", err);
            return 1;
        }
        host.slots[rslot].output.commands = queue;
        set_status(host_status(&host, rslot), rs);
    }

    // ---- results mapping and live processing (interfaces.md, Sections 10 and 11) -------------------------------------
    Live live;
    std::memset(&live, 0, sizeof(live));
    bool live_ready = false;
    uint64_t max_trace = 0;
    if (cslot >= 0) {
        max_trace = cs.rate;  // the longest trace: 1 s
        void* res = host_create_results(&host, cslot, kScopePoints, kMaxNfft, err, sizeof(err));
        if (res == nullptr) {
            std::printf("results mapping: %s\n", err);
            return 1;
        }
        if (!live_init(&live, &host.slots[cslot].views, res, 0, 1, max_trace, kMaxNfft)) {
            std::printf("live processing could not be set up\n");
            return 1;
        }
        live_ready = true;
    }
    uint32_t lockin_stream_rate = 0;
    LockinKeep lockin_keep[kMaxDemods] = {};
    if (live_ready && live_lockin_init(&live, 2)) {
        lockin_set_rate(live_lockin(&live), 100.0);
        lockin_stream_follow(&host, &live, &lockin_stream_rate);
        live_lockin_snapshot(&live);
    }

    // ---- command and directory mappings --------------------------------------------------------------------------
    SharedMapping cmd_map, dir_map;
    CommandViews cmd;
    char cmd_name[96];
    std::snprintf(cmd_name, sizeof(cmd_name), "%s-cmd-%u-%llu", kNamePrefix, host.pid,
                  static_cast<unsigned long long>(host.start_utc_100ns));
    if (!shm_create(&cmd_map, cmd_name, command_total_bytes(), err, sizeof(err)) ||
        !command_init(cmd_map.base, cmd_map.bytes, &cmd)) {
        std::printf("command mapping: %s\n", err);
        return 1;
    }
    if (!engine_dir_publish(&dir_map, host.pid, host.start_utc_100ns, host.control_map.name, cmd_name, err,
                            sizeof(err))) {
        std::printf("directory mapping: %s\n", err);
        return 1;
    }
    std::printf("directory: %s\ncontrol: %s\ncommands: %s\n", engine_dir_name(), host.control_map.name, cmd_name);
    if (live_ready) std::printf("results: %s\n", host.state.results_mapping);

    // ---- threads -------------------------------------------------------------------------------------------------
    long chr = 0, rhr = 0;
    std::atomic<int> cend{-1}, rend{-1};
    std::thread capture, render;
    if (cslot >= 0) {
        capture = std::thread([&] {
            CoInitializeEx(nullptr, COINIT_MULTITHREADED);
            if (wasapi_start(&cs) != 0) cend.store(LOOP_ERROR);
            else {
                cend.store(wasapi_capture_loop(&cs, &host.slots[cslot].ingest, &g_stop, &chr));
                wasapi_stop(&cs);
            }
            CoUninitialize();
        });
        host_status(&host, cslot)->stream_state = ST_RUNNING;
    }
    RenderLoopConfig rcfg = {};
    if (rslot >= 0) {
        rcfg.queue_frames = static_cast<uint64_t>(o.queue_ms * 1e-3 * rs.rate);
        rcfg.tolerance_frames = rs.rate / 1000;
        render = std::thread([&] {
            CoInitializeEx(nullptr, COINIT_MULTITHREADED);
            rend.store(wasapi_render_loop(&rs, &host.slots[rslot].output, &g_stop, &rhr, &rcfg));
            wasapi_stop(&rs);
            CoUninitialize();
        });
        host_status(&host, rslot)->stream_state = ST_RUNNING;
    }
    std::printf("running; Ctrl+C or the SHUTDOWN command stops the engine\n");

    // ---- main loop: commands, live processing, heartbeat, clients --------------------------------------------------
    const double limit = std::pow(10.0, o.limit_dbfs / 20.0);
    const uint32_t all_channels = rslot >= 0 ? ((rs.channels >= 32) ? 0xFFFFFFFFu : ((1u << rs.channels) - 1u)) : 0;
    const double fs_in = cslot >= 0 ? static_cast<double>(cs.rate) : 0.0;
    const double fs_out = rslot >= 0 ? static_cast<double>(rs.rate) : 0.0;
    int tone_owner[kMaxTones], source_owner[kMaxSourceSlots];
    for (int& t : tone_owner) t = -1;
    for (int& s : source_owner) s = -1;
    ScopeKeep scope = {};
    double delta = 0.0;  // n_in = n_out + delta (command 35)
    uint64_t last_beat[kClientSlots] = {}, beat_seen_ms[kClientSlots] = {};
    uint64_t since = 0, t_state = 0, t_clients = 0;
    bool shutdown = false;
    auto fail = [](CommandRecord* r, uint32_t* status, int32_t code, const char* text) {
        reply(r, code, text);
        *status = CS_FAILED;
    };
    while (!g_stop.load() && !shutdown) {
        const uint64_t t = now_ms();
        uint64_t number = 0;
        while (CommandRecord* r = command_next(&cmd, t, 1000, &since, &number)) {
            uint32_t status = CS_DONE;
            switch (r->code) {
            case CMD_PING:
                r->results[0] = static_cast<double>(host.control.hdr->heartbeat.load(std::memory_order_relaxed));
                reply(r, 0, "pong");
                break;
            case CMD_TONE_SET:
            case CMD_TONE_OFF: {
                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }
                if (r->target >= kMaxTones) {
                    fail(r, &status, 2, "tone number out of range");
                    break;
                }
                GenCommand c = {};
                c.tone = r->target;
                c.kind = r->code == CMD_TONE_SET ? GC_TONE_SET : GC_TONE_OFF;
                const char* text = r->code == CMD_TONE_SET ? "tone set" : "tone off";
                if (r->code == CMD_TONE_SET) {
                    double f = r->args[0], a = r->args[1];
                    if (!(f > 0.0 && f < 0.5 * rs.rate) || !(a >= 0.0)) {
                        fail(r, &status, 3, "frequency or amplitude out of range");
                        break;
                    }
                    if (a > limit) {
                        a = limit;
                        text = "held at the level limit";
                    }
                    c.freq_hz = f;
                    c.amplitude = a;
                    c.channel_mask = r->iargs[0] ? static_cast<uint32_t>(r->iargs[0]) & all_channels : all_channels;
                    r->results[1] = a;
                }
                if (!gen_commands_post(queue, &c)) {
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                tone_owner[c.tone] = r->code == CMD_TONE_SET ? static_cast<int>(r->client) : -1;
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                reply(r, 0, text);
                break;
            }
            case CMD_SCOPE_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                LiveScopeSettings s = {};
                const uint64_t span = frames_of(r->args[0], fs_in);
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                const uint32_t type = code & 0xFF, slope = (code >> 8) & 0xFF, mode = (code >> 16) & 0xFF;
                const uint32_t sub = (code >> 24) & 0xFF, negative = (code >> 32) & 1;
                if (span < 2 || span > max_trace || type > TRIG_GENERATOR || slope > SLOPE_EITHER ||
                    mode > TRIG_FREE || sub > PULSE_OUTSIDE) {
                    fail(r, &status, 3, "scope settings out of range");
                    break;
                }
                double pre = r->args[1];
                pre = pre < 0.0 ? 0.0 : (pre > 1.0 ? 1.0 : pre);
                s.scope.span = span;
                s.scope.pre_frames = static_cast<uint64_t>(std::llround(pre * static_cast<double>(span)));
                s.scope.mode = static_cast<TriggerMode>(mode);
                s.scope.holdoff = frames_of(r->args[4], fs_in);
                s.scope.auto_timeout = frames_of(r->args[5] > 0.0 ? r->args[5] : kAutoTimeoutS, fs_in);
                TriggerConfig* tc = &s.scope.trigger;
                tc->type = static_cast<TriggerType>(type);
                tc->channel = static_cast<uint32_t>(r->iargs[1]);
                tc->slope = static_cast<TriggerSlope>(slope);
                tc->level = r->args[2];
                tc->hysteresis = r->args[3] > 0.0 ? r->args[3] : 0.0;
                tc->low = r->args[6];
                tc->high = r->args[7];
                tc->window_when = static_cast<WindowWhen>(sub & 1);
                tc->pulse = static_cast<PulseCondition>(sub);
                tc->negative = negative;
                tc->width_min = r->args[6] * fs_in;
                tc->width_max = r->args[7] * fs_in;
                s.max_points = static_cast<uint32_t>(r->iargs[2]);
                const char* text = "scope set";
                scope.tone = static_cast<uint32_t>(r->iargs[3] & 0xFF);
                if (type == TRIG_GENERATOR) {
                    // The trigger phase in 1/65536 of a cycle, as a 64-bit phase: phase16 * 2^48.
                    tc->ref_phase = static_cast<uint64_t>((r->iargs[3] >> 8) & 0xFFFF) << 48;
                    if (!fill_generator_reference(queue, scope.tone, delta, tc, &scope))
                        text = "scope set; the trigger's tone does not play";
                }
                if (!live_set_scope(&live, &s)) {
                    fail(r, &status, 3, "scope settings out of range");
                    break;
                }
                scope.set = true;
                scope.s = s;
                r->results[0] = static_cast<double>(span);
                reply(r, 0, text);
                break;
            }
            case CMD_SCOPE_ARM:
            case CMD_SCOPE_OFF:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->code == CMD_SCOPE_ARM) live_scope_arm(&live);
                else live_scope_off(&live);
                reply(r, 0, r->code == CMD_SCOPE_ARM ? "scope armed" : "scope off");
                break;
            case CMD_SPECTRUM_SET: {
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                WelchConfig c = {};
                c.nfft = static_cast<uint32_t>(r->iargs[0]);
                const double overlap = r->args[0];
                const uint32_t window = static_cast<uint32_t>(r->iargs[1]);
                const uint32_t average = r->iargs[2] & 0xFF, scaling = (r->iargs[2] >> 8) & 0xFF;
                if (c.nfft < 16 || c.nfft > kMaxNfft || !(overlap >= 0.0 && overlap <= 0.875) ||
                    window > WIN_BLACKMAN_HARRIS_7 || average > AVG_NONE || scaling > SCALE_DENSITY_DB ||
                    r->iargs[3] < 0) {
                    fail(r, &status, 3, "spectrum settings out of range");
                    break;
                }
                c.hop = welch_hop_from_overlap(c.nfft, overlap);
                c.window = static_cast<WindowKind>(window);
                c.detrend_mean = true;
                c.average = static_cast<AverageMode>(average);
                c.average_count = static_cast<uint32_t>(r->iargs[3]);
                if (!live_set_spectrum(&live, &c, static_cast<SpectrumScaling>(scaling), frames_of(r->args[1], fs_in))) {
                    fail(r, &status, 3, "spectrum settings out of range");
                    break;
                }
                r->results[0] = fs_in / c.nfft;
                r->results[1] = c.hop;
                reply(r, 0, "spectrum set");
                break;
            }
            case CMD_SPECTRUM_CLEAR:
            case CMD_SPECTRUM_OFF:
            case CMD_SPECTRUM_HOLD:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->code == CMD_SPECTRUM_CLEAR) live_spectrum_clear(&live);
                else if (r->code == CMD_SPECTRUM_OFF) live_spectrum_off(&live);
                else live_spectrum_hold(&live, r->iargs[0] != 0);
                reply(r, 0, r->code == CMD_SPECTRUM_CLEAR ? "spectrum cleared"
                            : r->code == CMD_SPECTRUM_OFF ? "spectrum off"
                            : (r->iargs[0] != 0 ? "spectrum held" : "spectrum continues"));
                break;
            case CMD_SPECTRUM_CROSS:
                if (!live_ready) {
                    fail(r, &status, 1, "no input stream");
                    break;
                }
                if (r->iargs[0] < CROSS_OFF || r->iargs[0] > CROSS_REAL || r->iargs[1] < 0 || r->iargs[2] < 0 ||
                    !live_spectrum_cross(&live, static_cast<CrossForm>(r->iargs[0]), static_cast<uint32_t>(r->iargs[1]),
                                         static_cast<uint32_t>(r->iargs[2]))) {
                    fail(r, &status, 3, "cross-spectrum settings out of range, or no spectrum set");
                    break;
                }
                reply(r, 0, r->iargs[0] == CROSS_OFF ? "cross-spectrum off" : "cross-spectrum set");
                break;
            case CMD_DELTA_SET:
                if (!std::isfinite(r->args[0])) {
                    fail(r, &status, 3, "offset out of range");
                    break;
                }
                delta = r->args[0];
                if (live_ready && live.lockin_on) lockin_set_delta(live_lockin(&live), delta);
                if (live_ready && scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
                reply(r, 0, "offset set");
                break;
            case CMD_SOURCE_SET: {
                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                SourceRequest q = {};
                const uint64_t code = static_cast<uint64_t>(r->iargs[0]);
                q.kind = code & 0xFF;
                q.sub = (code >> 8) & 0xFF;
                q.channel_mask = r->iargs[1] ? static_cast<uint32_t>(r->iargs[1]) & all_channels : all_channels;
                switch (q.kind) {
                case SRK_WHITE_NOISE:
                case SRK_PINK_NOISE: q.seed = static_cast<uint64_t>(r->iargs[2]); break;
                case SRK_PERIODIC_NOISE:
                    q.period = static_cast<uint32_t>(r->iargs[2]);
                    q.seed = static_cast<uint64_t>(r->iargs[3]);
                    break;
                case SRK_MULTITONE:
                    q.period = static_cast<uint32_t>(r->iargs[2]);
                    q.n_tones = static_cast<uint32_t>(r->iargs[3]);
                    q.seed = 1;
                    break;
                case SRK_MLS: q.order = static_cast<uint32_t>(r->iargs[2]); break;
                default: break;
                }
                q.freq = r->args[0];
                q.amplitude = r->args[1];
                q.duty = r->args[2] > 0.0 ? r->args[2] : 0.5;
                q.freq2 = r->args[3];
                q.length_s = r->args[4];
                q.fade_s = r->args[5];
                q.period_s = r->args[6];
                q.phase_rad = r->args[7];
                const char* text = "source set";
                if (std::fabs(q.amplitude) > limit) {  // peak, rms or value: held at the level limit
                    q.amplitude = q.amplitude < 0.0 ? -limit : limit;
                    text = "held at the level limit";
                }
                if (q.kind == SRK_MULTITONE) {  // up to four pairs "frequency amplitude" in the text field
                    char buf[sizeof(r->text) + 1];
                    std::memcpy(buf, r->text, sizeof(r->text));
                    buf[sizeof(r->text)] = 0;
                    char* p = buf;
                    for (uint32_t i = 0; i < q.n_tones && i < 4; ++i) {
                        q.tone_freq[i] = std::strtod(p, &p);
                        q.tone_amp[i] = std::strtod(p, &p);
                        if (q.tone_amp[i] > limit) {
                            q.tone_amp[i] = limit;
                            text = "held at the level limit";
                        }
                    }
                }
                Source src;
                double info = 0.0;
                const char* why = "";
                if (!gen_commands_build(&staging, &q, queue->ramp_frames, &src, &info, &why)) {
                    fail(r, &status, 3, why);
                    break;
                }
                GenCommand c = {};
                c.kind = GC_SOURCE_SET;
                c.tone = r->target;
                c.source = src;
                if (!gen_commands_post(queue, &c)) {
                    gen_source_release(&src);
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                source_owner[r->target] = static_cast<int>(r->client);
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                r->results[1] = q.amplitude;
                r->results[2] = info;
                reply(r, 0, text);
                break;
            }
            case CMD_SOURCE_OFF:
            case CMD_SOURCE_BURST: {
                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }
                if (r->target >= kMaxSourceSlots) {
                    fail(r, &status, 2, "source number out of range");
                    break;
                }
                GenCommand c = {};
                c.tone = r->target;
                if (r->code == CMD_SOURCE_OFF) {
                    c.kind = GC_SOURCE_OFF;
                } else {
                    c.kind = GC_SOURCE_BURST;
                    c.burst_period = frames_of(r->args[0], fs_out);
                    c.burst_on = frames_of(r->args[1], fs_out);
                    if (c.burst_period > 0 && (c.burst_on == 0 || c.burst_on > c.burst_period)) {
                        fail(r, &status, 3, "burst settings out of range");
                        break;
                    }
                }
                if (!gen_commands_post(queue, &c)) {
                    fail(r, &status, 4, "output queue full");
                    break;
                }
                if (r->code == CMD_SOURCE_OFF) source_owner[r->target] = -1;
                reply(r, 0, r->code == CMD_SOURCE_OFF ? "source off" : "burst set");
                break;
            }
            case CMD_SOURCE_STATUS:
                if (rslot < 0) {
                    fail(r, &status, 1, "no output stream");
                    break;
                }
                r->results[0] = static_cast<double>(queue->slot_playing.load(std::memory_order_relaxed));
                r->results[1] = static_cast<double>(queue->dropped.load(std::memory_order_relaxed));
                reply(r, 0, "status");
                break;
            case CMD_LOCKIN_SET: {
                const uint32_t j = r->target;
                if (!live_ready || !live.lockin_on || j >= kMaxDemods) {
                    fail(r, &status, 1, "no lock-in, or no such demodulator");
                    break;
                }
                DemodConfig c;
                std::memset(&c, 0, sizeof(c));
                const uint64_t i0 = static_cast<uint64_t>(r->iargs[0]), i1 = static_cast<uint64_t>(r->iargs[1]);
                const uint64_t i2 = static_cast<uint64_t>(r->iargs[2]);
                c.input = static_cast<LockinInput>(i0 & 0xFF);
                c.a = static_cast<uint32_t>((i0 >> 8) & 0xFF);
                c.b = static_cast<uint32_t>((i0 >> 16) & 0xFF);
                c.ref = static_cast<LockinRef>(i1 & 0xFF);
                const uint32_t ref_number = static_cast<uint32_t>((i1 >> 8) & 0xFF);
                c.pll = ref_number;
                c.harmonic = static_cast<uint32_t>(i2 & 0xFF);
                c.poles = static_cast<uint32_t>((i2 >> 8) & 0xFF);
                c.sync_periods = static_cast<uint32_t>((i2 >> 16) & 0xFFFF);
                if (c.poles == 0 && c.sync_periods == 0) c.sync_periods = 1;
                c.ratio_to = static_cast<int32_t>(r->iargs[3]);
                c.freq = r->args[0];
                c.phase_offset = r->args[1];
                c.tau = r->args[2];
                c.stats_window = r->args[4] > 0.0 ? r->args[4] : 1.0;
                if (c.ref == REF_GENERATOR) {
                    uint64_t g0 = 0, p0 = 0, st = 0;
                    if (queue != nullptr) gen_commands_tone_reference(queue, ref_number, &g0, &p0, &st);
                    c.gen_index0 = g0;
                    c.gen_phase0 = p0;
                    c.gen_step = st;
                    lockin_set_delta(live_lockin(&live), delta);
                }
                if (r->args[3] > 0.0) lockin_set_rate(live_lockin(&live), r->args[3]);
                double enbw = 0.0, settle = 0.0;
                if (!lockin_set_demod(live_lockin(&live), j, &c, &enbw, &settle)) {
                    fail(r, &status, 3, "demodulator settings out of range");
                    break;
                }
                lockin_keep[j] = {true, c, ref_number};
                lockin_stream_follow(&host, &live, &lockin_stream_rate);
                live_lockin_snapshot(&live);
                r->results[0] = enbw;
                r->results[1] = settle;
                r->results[2] = lockin_rate(live_lockin(&live));
                r->results[3] = live_lockin(&live)->D;
                reply(r, 0, c.ref == REF_GENERATOR && c.gen_step == 0 ? "demodulator set; its tone does not play"
                                                                         : "demodulator set");
                break;
            }
            case CMD_LOCKIN_OFF:
            case CMD_LOCKIN_AUTOPHASE:
            case CMD_LOCKIN_RESET: {
                if (!live_ready || !live.lockin_on) {
                    fail(r, &status, 1, "no lock-in");
                    break;
                }
                LockinBank* k = live_lockin(&live);
                const int32_t j = static_cast<int32_t>(r->target);
                if (r->code == CMD_LOCKIN_RESET) {
                    lockin_restart(k, k->next_index);
                    reply(r, 0, "filters started again");
                } else if (j < 0 || j >= static_cast<int32_t>(kMaxDemods) || !k->d[j].enabled) {
                    fail(r, &status, 2, "no such demodulator");
                    break;
                } else if (r->code == CMD_LOCKIN_OFF) {
                    lockin_demod_off(k, static_cast<uint32_t>(j));
                    lockin_keep[j].set = false;
                    lockin_stream_follow(&host, &live, &lockin_stream_rate);
                    reply(r, 0, "demodulator off");
                } else {
                    r->results[0] = lockin_autophase(k, static_cast<uint32_t>(j));
                    lockin_keep[j].c.phase_offset = r->results[0];
                    reply(r, 0, "phase offset set");
                }
                live_lockin_snapshot(&live);
                break;
            }
            case CMD_PLL_SET:
            case CMD_PLL_OFF: {
                if (!live_ready || !live.lockin_on || r->target >= kMaxPlls) {
                    fail(r, &status, 1, "no lock-in, or no such PLL");
                    break;
                }
                if (r->code == CMD_PLL_OFF) {
                    lockin_pll_off(live_lockin(&live), r->target);
                    reply(r, 0, "PLL off");
                } else {
                    PllConfig pc;
                    pc.channel = static_cast<uint32_t>(r->iargs[0]);
                    pc.f_start = r->args[0];
                    pc.bandwidth = r->args[1] > 0.0 ? r->args[1] : 1.0;
                    pc.lock_phase_rms = r->args[2] > 0.0 ? r->args[2] : 0.05;
                    pc.min_amplitude = r->args[3] > 0.0 ? r->args[3] : 1e-4;
                    if (!lockin_set_pll(live_lockin(&live), r->target, &pc)) {
                        fail(r, &status, 3, "PLL settings out of range");
                        break;
                    }
                    r->results[0] = pc.f_start;
                    reply(r, 0, pc.f_start > 0.0 ? "PLL started" : "PLL started; finding the frequency");
                }
                live_lockin_snapshot(&live);
                break;
            }
            case CMD_SHUTDOWN:
                reply(r, 0, "shutting down");
                shutdown = true;
                break;
            default:
                reply(r, 5, "unknown command");
                status = CS_UNKNOWN;
                break;
            }
            command_finish(&cmd, r, number, status);
        }
        if (live_ready) {
            // The generator trigger follows its tone: when the render thread has published a new reference for it
            // (a new frequency, or the tone started or stopped), the scope is set again.
            if (scope.set && scope.s.scope.trigger.type == TRIG_GENERATOR) {
                uint64_t i0 = 0, p0 = 0, st = 0;
                if (!gen_commands_tone_reference(queue, scope.tone, &i0, &p0, &st)) st = 0;
                if (st != scope.tone_step || (st != 0 && (i0 != scope.tone_index0 || p0 != scope.tone_phase0))) {
                    fill_generator_reference(queue, scope.tone, delta, &scope.s.scope.trigger, &scope);
                    live_set_scope(&live, &scope.s);
                }
            }
            if (live.lockin_on) {
                for (uint32_t j = 0; j < kMaxDemods; ++j) {
                    LockinKeep* kp = &lockin_keep[j];
                    if (!kp->set || kp->c.ref != REF_GENERATOR) continue;
                    uint64_t g0 = 0, p0 = 0, st = 0;
                    if (queue == nullptr || !gen_commands_tone_reference(queue, kp->tone, &g0, &p0, &st)) st = 0;
                    if (st != kp->c.gen_step || (st != 0 && (g0 != kp->c.gen_index0 || p0 != kp->c.gen_phase0))) {
                        kp->c.gen_index0 = g0;
                        kp->c.gen_phase0 = p0;
                        kp->c.gen_step = st;
                        lockin_set_demod(live_lockin(&live), j, &kp->c, nullptr, nullptr);
                    }
                }
            }
            live_poll(&live);
        }
        if (queue != nullptr) gen_commands_reclaim(queue);
        if (t - t_state >= 100) {
            t_state = t;
            host_publish_state(&host);
        }
        if (t - t_clients >= 1000) {  // free the slots of clients that stopped, and ramp out their tones and sources
            t_clients = t;
            for (uint32_t i = 0; i < kClientSlots; ++i) {
                ClientSlot* c = &cmd.clients[i];
                if (c->in_use.load(std::memory_order_acquire) == 0) {
                    beat_seen_ms[i] = 0;
                    continue;
                }
                uint64_t beat = c->heartbeat.load(std::memory_order_acquire);
                if (beat != last_beat[i] || beat_seen_ms[i] == 0) {
                    last_beat[i] = beat;
                    beat_seen_ms[i] = t;
                }
                if (t - beat_seen_ms[i] > 3000 || !process_alive(c->pid)) {
                    std::printf("client %u (%s) stopped; its slot is freed\n", i, c->name);
                    for (uint32_t k = 0; k < kMaxTones; ++k)
                        if (tone_owner[k] == static_cast<int>(i)) {
                            GenCommand off = {};
                            off.kind = GC_TONE_OFF;
                            off.tone = k;
                            gen_commands_post(queue, &off);
                            tone_owner[k] = -1;
                        }
                    for (uint32_t k = 0; k < kMaxSourceSlots; ++k)
                        if (source_owner[k] == static_cast<int>(i)) {
                            GenCommand off = {};
                            off.kind = GC_SOURCE_OFF;
                            off.tone = k;
                            gen_commands_post(queue, &off);
                            source_owner[k] = -1;
                        }
                    c->in_use.store(0, std::memory_order_release);
                    beat_seen_ms[i] = 0;
                }
            }
        }
        if ((cslot >= 0 && cend.load() >= 0) || (rslot >= 0 && rend.load() >= 0)) {
            std::printf("a stream ended (input %d, output %d)\n", cend.load(), rend.load());
            break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(live_ready ? 2 : 5));
    }

    // ---- stop ------------------------------------------------------------------------------------------------------
    g_stop.store(1);
    if (capture.joinable()) capture.join();
    if (render.joinable()) render.join();
    if (cslot >= 0) {
        host_status(&host, cslot)->stream_state = ST_CLOSED;
        wasapi_close(&cs);
    }
    if (rslot >= 0) {
        host_status(&host, rslot)->stream_state = ST_CLOSED;
        wasapi_close(&rs);
    }
    if (live_ready) live_free(&live);
    host_publish_state(&host);
    shm_close(&dir_map);
    shm_close(&cmd_map);
    host_close(&host);
    if (have_gen) {
        gen_commands_free(queue);
        gen_free(&gen);
        gen_free(&staging);
        delete queue;
    }
    CoUninitialize();
    std::printf("stopped\n");
    return 0;
}
