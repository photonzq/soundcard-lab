// The engine executable (framework plan, Sections 2, 3 and 7; notes/framework/interfaces.md): it opens one capture
// stream and one render stream from its command line, keeps them running, publishes the control, stream, directory and
// command mappings, and executes the commands that clients write into the command ring: tones on the output, ping and
// shutdown. Clients (the Python gateway, scripts) read the samples from the stream mapping.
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
#include "wasapi_devices.h"
#include "wasapi_stream.h"
#include "wasapi_sysfx.h"

static std::atomic<int> g_stop{0};

static BOOL WINAPI on_ctrl(DWORD) {
    g_stop.store(1);
    return TRUE;
}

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
    ProcessingMode processing;  // shared input: raw (default) or Windows' processing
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
        "  --ramp-ms R          ramps of tone starts, stops and level changes (default 10)\n"
        "  --processing raw|default  shared input: bypass Windows' processing (raw, the default) or keep it\n"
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
        else if (!std::strcmp(a, "--processing")) {
            const char* m = argv[++i];
            if (!std::strcmp(m, "raw")) o->processing = PROC_RAW;
            else if (!std::strcmp(m, "default")) o->processing = PROC_DEFAULT;
            else return false;
        }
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

static bool open_stream(WasapiStream* ws, bool render, int index, ShareMode share, ProcessingMode processing,
                        const Options& o, char* err, size_t errlen) {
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
    sc.processing = processing;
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

// The processing state of an input (interfaces.md Section 17).
static void set_processing(StreamStatus* st, const WasapiStream& ws, ProcessingMode mode, bool sysfx_held) {
    st->raw_supported = ws.raw_supported;
    st->raw_active = ws.raw_active;
    st->effects_known = ws.effects_known;
    st->effects_on = ws.effects_on;
    st->effects_fixed = ws.effects_fixed;
    st->effects_switched_off = ws.effects_switched_off;
    int32_t v = -1;
    char e[128];
    st->sysfx_value = sysfx_get(ws.id, &v, e, sizeof(e)) == 0 ? v : -1;
    st->sysfx_changed = sysfx_held ? 1u : 0u;
    st->processing_mode = mode;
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

// The input: its stream, slot, thread and stop flag, so that it can be reopened in another mode while the output runs.
struct Input {
    WasapiStream ws;
    int slot;
    std::thread thread;
    std::atomic<int> stop{0};
    std::atomic<int> end{-1};
    long hr;
    ShareMode share;
    ProcessingMode processing;
};

static bool input_open(Input* in, EngineHost* host, const Options& o, ShareMode share, ProcessingMode processing,
                       bool sysfx_held, char* err, size_t errlen) {
    if (!open_stream(&in->ws, false, o.capture_device, share, processing, o, err, errlen)) return false;
    StreamSizing csz = {};
    csz.sample_rate = in->ws.rate;
    csz.channels = in->ws.channels;
    csz.device_format = in->ws.format;
    csz.largest_write_frames = in->ws.buffer_frames;
    csz.min_packet_frames = in->ws.rate / 1000;
    csz.ring_seconds = o.ring_seconds;
    csz.gap_max_seconds = 2.0;
    csz.position_tolerance_seconds = o.position_tolerance_ms * 1e-3;
    csz.drop_repeats = true;
    csz.time_tolerance_seconds = 5e-3;  // the time rule of ingest.h, with the tolerance of the FFT demo
    in->slot = host_open_capture(host, &csz, err, errlen);
    if (in->slot < 0) {
        wasapi_close(&in->ws);
        return false;
    }
    in->share = share;
    in->processing = processing;
    StreamStatus* st = host_status(host, in->slot);
    set_status(st, in->ws);
    set_processing(st, in->ws, processing, sysfx_held);
    return true;
}

static void input_start(Input* in, EngineHost* host) {
    in->stop.store(0);
    in->end.store(-1);
    in->thread = std::thread([in, host] {
        CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (wasapi_start(&in->ws) != 0) in->end.store(LOOP_ERROR);
        else {
            in->end.store(wasapi_capture_loop(&in->ws, &host->slots[in->slot].ingest, &in->stop, &in->hr));
            wasapi_stop(&in->ws);
        }
        CoUninitialize();
    });
    host_status(host, in->slot)->stream_state = ST_RUNNING;
}

static void input_close(Input* in, EngineHost* host) {
    in->stop.store(1);
    if (in->thread.joinable()) in->thread.join();
    if (in->slot >= 0) {
        host_status(host, in->slot)->stream_state = ST_CLOSED;
        host_close_stream(host, in->slot);
        wasapi_close(&in->ws);
        in->slot = -1;
    }
}

// Reopen the input in a mode; if that fails, reopen it as it was. Returns true if the new mode is in use.
static bool input_reopen(Input* in, EngineHost* host, const Options& o, ShareMode share, ProcessingMode processing,
                         bool sysfx_held, char* err, size_t errlen) {
    const ShareMode old_share = in->share;
    const ProcessingMode old_processing = in->processing;
    input_close(in, host);
    if (input_open(in, host, o, share, processing, sysfx_held, err, errlen)) {
        input_start(in, host);
        return true;
    }
    char err2[128];
    if (input_open(in, host, o, old_share, old_processing, sysfx_held, err2, sizeof(err2))) input_start(in, host);
    return false;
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
    // Put back any endpoint setting that an earlier run changed and could not restore (for example after a crash).
    char journal[MAX_PATH * 3] = "";
    if (sysfx_default_journal(journal, sizeof(journal))) {
        int restored = sysfx_restore_all(journal, err, sizeof(err));
        if (restored > 0) std::printf("put back the enhancements setting of %d endpoint(s) left by an earlier run\n", restored);
        if (restored < 0) std::printf("could not put back an earlier change: %s\n", err);
    }
    EngineHost host;
    if (!host_create_control(&host, 4096, 100, err, sizeof(err))) {
        std::printf("control mapping: %s\n", err);
        return 1;
    }

    // ---- streams -------------------------------------------------------------------------------------------------
    WasapiStream rs = {};
    Input in;
    in.slot = -1;
    int rslot = -1;
    bool sysfx_held = false;  // the engine holds the input endpoint's enhancements off
    int sysfx_owner = -1;     // the client that asked for it
    Generator gen;
    GenCommandQueue queue;
    bool have_gen = false;
    if (!o.no_capture) {
        if (!input_open(&in, &host, o, o.capture_share, o.processing, false, err, sizeof(err))) {
            std::printf("capture stream: %s\n", err);
            return 1;
        }
        print_stream("input", in.ws);
    }
    if (!o.no_render) {
        if (!open_stream(&rs, true, o.render_device, o.render_share, PROC_RAW, o, err, sizeof(err))) {
            std::printf("render stream: %s\n", err);
            return 1;
        }
        print_stream("output", rs);
        gen_init(&gen, rs.channels, rs.rate);
        have_gen = true;
        gen_commands_init(&queue, static_cast<uint32_t>(o.ramp_ms * 1e-3 * rs.rate));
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
        host.slots[rslot].output.commands = &queue;
        set_status(host_status(&host, rslot), rs);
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

    // ---- threads -------------------------------------------------------------------------------------------------
    long rhr = 0;
    std::atomic<int> rend{-1};
    std::thread render;
    if (in.slot >= 0) input_start(&in, &host);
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

    // ---- main loop: commands, heartbeat, clients ------------------------------------------------------------------
    const double limit = std::pow(10.0, o.limit_dbfs / 20.0);
    const uint32_t all_channels = rslot >= 0 ? ((rs.channels >= 32) ? 0xFFFFFFFFu : ((1u << rs.channels) - 1u)) : 0;
    int tone_owner[kMaxTones];
    for (int& t : tone_owner) t = -1;
    uint64_t last_beat[kClientSlots] = {}, beat_seen_ms[kClientSlots] = {};
    uint64_t since = 0, t_state = 0, t_clients = 0, t_effects = 0;
    bool shutdown = false;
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
                    reply(r, 1, "no output stream");
                    status = CS_FAILED;
                    break;
                }
                if (r->target >= kMaxTones) {
                    reply(r, 2, "tone number out of range");
                    status = CS_FAILED;
                    break;
                }
                GenCommand c = {};
                c.tone = r->target;
                c.kind = r->code == CMD_TONE_SET ? GC_TONE_SET : GC_TONE_OFF;
                const char* text = r->code == CMD_TONE_SET ? "tone set" : "tone off";
                if (r->code == CMD_TONE_SET) {
                    double f = r->args[0], a = r->args[1];
                    if (!(f > 0.0 && f < 0.5 * rs.rate) || !(a >= 0.0)) {
                        reply(r, 3, "frequency or amplitude out of range");
                        status = CS_FAILED;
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
                if (!gen_commands_post(&queue, &c)) {
                    reply(r, 4, "output queue full");
                    status = CS_FAILED;
                    break;
                }
                tone_owner[c.tone] = r->code == CMD_TONE_SET ? static_cast<int>(r->client) : -1;
                r->results[0] = static_cast<double>(
                    host.slots[rslot].views.ring.counts->write_count.load(std::memory_order_acquire));
                reply(r, 0, text);
                break;
            }
            case CMD_INPUT_REOPEN: {
                if (in.slot < 0) {
                    reply(r, 1, "no input stream");
                    status = CS_FAILED;
                    break;
                }
                const int64_t m = r->iargs[0];
                ShareMode sh = m == 2 ? SHARE_EXCLUSIVE : SHARE_SHARED;
                ProcessingMode pm = m == 1 ? PROC_DEFAULT : PROC_RAW;
                if (input_reopen(&in, &host, o, sh, pm, sysfx_held, err, sizeof(err))) {
                    r->results[0] = in.slot;
                    reply(r, 0, m == 2 ? "input exclusive" : (m == 1 ? "input shared, default" : "input shared, raw"));
                } else {
                    reply(r, 6, "reopen failed; input as before");
                    std::printf("reopening the input: %s\n", err);
                    status = CS_FAILED;
                }
                break;
            }
            case CMD_SYSFX_DISABLE:
            case CMD_SYSFX_RESTORE: {
                if (in.slot < 0 || !journal[0]) {
                    reply(r, 1, "no input stream");
                    status = CS_FAILED;
                    break;
                }
                if (r->code == CMD_SYSFX_DISABLE && r->iargs[0] != 1) {
                    reply(r, 7, "needs the user's consent");
                    status = CS_FAILED;
                    break;
                }
                if (r->code == CMD_SYSFX_DISABLE) {
                    if (sysfx_disable(in.ws.id, journal, err, sizeof(err)) != 0) {
                        std::printf("switching the enhancements off: %s\n", err);
                        reply(r, 8, std::strstr(err, "administrator") ? "needs administrator rights" : "write refused");
                        status = CS_FAILED;
                        break;
                    }
                    sysfx_held = true;
                    sysfx_owner = static_cast<int>(r->client);
                    input_reopen(&in, &host, o, in.share, in.processing, true, err, sizeof(err));
                    // If the reopened stream still lists effects, the switch did not help on this device: undo it.
                    if (in.ws.share == SHARE_SHARED && in.ws.effects_on != 0) {
                        sysfx_restore(in.ws.id, journal, err, sizeof(err));
                        sysfx_held = false;
                        sysfx_owner = -1;
                        input_reopen(&in, &host, o, in.share, in.processing, false, err, sizeof(err));
                        reply(r, 9, "no effect on this device; undone");
                    } else {
                        reply(r, 0, "enhancements off");
                    }
                } else {
                    if (sysfx_restore(in.ws.id, journal, err, sizeof(err)) != 0) {
                        std::printf("putting the enhancements back: %s\n", err);
                        reply(r, 8, "restore refused");
                        status = CS_FAILED;
                        break;
                    }
                    sysfx_held = false;
                    sysfx_owner = -1;
                    input_reopen(&in, &host, o, in.share, in.processing, false, err, sizeof(err));
                    reply(r, 0, "enhancements restored");
                }
                r->results[0] = host_status(&host, in.slot)->sysfx_value;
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
        if (t - t_state >= 100) {
            t_state = t;
            host_publish_state(&host);
        }
        if (t - t_clients >= 1000) {  // free the slots of clients that stopped, and ramp out their tones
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
                            gen_commands_post(&queue, &off);
                            tone_owner[k] = -1;
                        }
                    if (sysfx_held && sysfx_owner == static_cast<int>(i)) {  // the client that asked has gone
                        if (sysfx_restore(in.ws.id, journal, err, sizeof(err)) == 0) {
                            sysfx_held = false;
                            sysfx_owner = -1;
                            input_reopen(&in, &host, o, in.share, in.processing, false, err, sizeof(err));
                            std::printf("the client that switched the enhancements off stopped; put back\n");
                        }
                    }
                    c->in_use.store(0, std::memory_order_release);
                    beat_seen_ms[i] = 0;
                }
            }
        }
        if (t - t_effects >= 1000 && in.slot >= 0 && in.ws.share == SHARE_SHARED) {
            t_effects = t;
            if (wasapi_effects_refresh(&in.ws)) {
                set_processing(host_status(&host, in.slot), in.ws, in.processing, sysfx_held);
                event_write(&host.control.events, static_cast<uint32_t>(in.slot), EV_EFFECTS_CHANGED,
                            ring_write_count(&host.slots[in.slot].views.ring), 0, 0, in.ws.effects_on,
                            in.ws.effects_fixed, nullptr);
            }
        }
        if ((in.slot >= 0 && in.end.load() >= 0) || (rslot >= 0 && rend.load() >= 0)) {
            std::printf("a stream ended (input %d, output %d)\n", in.end.load(), rend.load());
            break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }

    // ---- stop ------------------------------------------------------------------------------------------------------
    g_stop.store(1);
    input_close(&in, &host);
    if (render.joinable()) render.join();
    if (journal[0] && sysfx_restore_all(journal, err, sizeof(err)) < 0)  // the engine stops: put every change back
        std::printf("could not put the enhancements back now (%s); the next start will\n", err);
    if (rslot >= 0) {
        host_status(&host, rslot)->stream_state = ST_CLOSED;
        wasapi_close(&rs);
    }
    host_publish_state(&host);
    shm_close(&dir_map);
    shm_close(&cmd_map);
    host_close(&host);
    if (have_gen) gen_free(&gen);
    CoUninitialize();
    std::printf("stopped\n");
    return 0;
}
