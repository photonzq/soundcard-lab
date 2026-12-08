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
    Generator gen;
    GenCommandQueue queue;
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

    // ---- main loop: commands, heartbeat, clients ------------------------------------------------------------------
    const double limit = std::pow(10.0, o.limit_dbfs / 20.0);
    const uint32_t all_channels = rslot >= 0 ? ((rs.channels >= 32) ? 0xFFFFFFFFu : ((1u << rs.channels) - 1u)) : 0;
    int tone_owner[kMaxTones];
    for (int& t : tone_owner) t = -1;
    uint64_t last_beat[kClientSlots] = {}, beat_seen_ms[kClientSlots] = {};
    uint64_t since = 0, t_state = 0, t_clients = 0;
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
                    c->in_use.store(0, std::memory_order_release);
                    beat_seen_ms[i] = 0;
                }
            }
        }
        if ((cslot >= 0 && cend.load() >= 0) || (rslot >= 0 && rend.load() >= 0)) {
            std::printf("a stream ended (input %d, output %d)\n", cend.load(), rend.load());
            break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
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
    host_publish_state(&host);
    shm_close(&dir_map);
    shm_close(&cmd_map);
    host_close(&host);
    if (have_gen) gen_free(&gen);
    CoUninitialize();
    std::printf("stopped\n");
    return 0;
}
