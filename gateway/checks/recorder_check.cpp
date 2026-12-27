// Offline recorder and gateway check. A synthetic engine publishes only zero frames and never opens an audio device.
#include <chrono>
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <thread>

#include "civetweb.h"
#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "record_web.h"
#include "recorder_core.h"
#include "shm.h"

#ifndef _WIN32
#include <sys/mman.h>
#include <unistd.h>
#endif

namespace {
using namespace std::chrono_literals;
namespace fs = std::filesystem;
int failures = 0;

// The prefix of the mappings' names (interfaces.md, Sections 3 and 27.1).
std::string name_prefix() {
#ifdef _WIN32
    return "Local\\scm";
#else
    return "/scm-" + std::to_string(getuid());
#endif
}

void check(const char* label, bool ok) {
    std::printf("%s %s\n", ok ? "ok  " : "FAIL", label);
    if (!ok) ++failures;
}

struct Mapping {
    SharedMapping shm{};
    ~Mapping() { shm_close(&shm); }
    bool create(const std::string& name, uint64_t bytes) {
        char err[160]{};
        if (shm_create(&shm, name.c_str(), bytes, err, sizeof(err))) return true;
        std::printf("%s\n", err);
        return false;
    }
};

struct Silence {
    Mapping map;
    StreamViews views{};
    static constexpr uint64_t capacity = 256, largest = 10, blocks = 64;
    bool create(const std::string& name) {
        return map.create(name, stream_layout(capacity, 2, blocks).total_bytes) &&
               stream_init(map.shm.base, map.shm.bytes, 1, 1000, 2, capacity, largest, blocks, &views);
    }
    void publish(uint32_t channel_map = CHMAP_COUNT) {
        const uint64_t first = ring_write_count(&views.ring);
        const BlockRecord packet{first, first, first * 10000, largest, BLK_SILENT | block_channel_map_flags(channel_map)};
        blocks_append(&views.blocks, &packet);
        ring_write_zeros(&views.ring, largest);
    }
};

struct StandIn {
    Silence input, output, filtered;
    Mapping control, command, directory;
    ControlViews ctl{};
    StateFields state{};
    bool init(const std::string& prefix) {
        CommandViews commands;
        const auto pid = own_process_id();
        if (!input.create(prefix + "-str-in") || !output.create(prefix + "-str-out") ||
            !filtered.create(prefix + "-flt-in") || !command.create(prefix + "-cmd", command_total_bytes()) ||
            !command_init(command.shm.base, command.shm.bytes, &commands) ||
            !control.create(prefix + "-ctl", control_layout(32).total_bytes) ||
            !control_init(control.shm.base, control.shm.bytes, 32, pid, 0, 500, &ctl)) return false;
        state.stream_count = 2;
        for (uint32_t i = 0; i < 2; ++i) {
            auto& s = state.streams[i];
            s.in_use = s.generation = 1;
            s.direction = i == 0 ? DIR_CAPTURE : DIR_RENDER;
            s.sample_rate = 1000;
            s.channels = 2;
            std::snprintf(s.device_name, sizeof(s.device_name), "synthetic silence");
            const char* nm = i ? output.map.shm.name : input.map.shm.name;  // short: "<prefix>-rchk-..."
            const size_t len = std::min(std::strlen(nm), sizeof(s.stream_mapping) - 1);
            std::memcpy(s.stream_mapping, nm, len);
            s.stream_mapping[len] = 0;
        }
        state_write(ctl.state, &state);
        // Creating the fixed mapping fails if a real engine owns it. Its contents are never replaced.
        const std::string dir_name = name_prefix() + "-engine";
#if !defined(_WIN32) && !defined(__ANDROID__)  // Android's regions have no names to outlive them
        // On Linux the directory's name outlives its engine (shm.h): remove it when that engine no longer runs.
        SharedMapping old{};
        char why[160];
        if (shm_open_existing(&old, dir_name.c_str(), why, sizeof(why))) {
            const bool live = process_alive(static_cast<const EngineDirectory*>(old.base)->engine_pid);
            shm_close(&old);
            if (!live) shm_unlink(dir_name.c_str());
        }
#endif
        if (!directory.create(dir_name, kDirectoryBytes)) return false;
        auto* d = new (directory.shm.base) EngineDirectory();
        seq_write_begin(&d->sequence);
        std::memcpy(d->magic, kMagicDirectory, sizeof(d->magic));
        d->layout_version = kDirectoryLayoutVersion;
        d->engine_pid = pid;
        std::snprintf(d->control_mapping, sizeof(d->control_mapping), "%s", control.shm.name);
        std::snprintf(d->command_mapping, sizeof(d->command_mapping), "%s", command.shm.name);
        seq_write_end(&d->sequence);
        return true;
    }
    void publish() {
        input.publish(CHMAP_RL);
        output.publish();
        filtered.publish(CHMAP_RL);
        ctl.hdr->heartbeat.fetch_add(1, std::memory_order_relaxed);
    }
};

void message(const std::string& json, const char* kind = "record") {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        check("message parsed", false);
        return;
    }
    gw_lock();
    const bool handled = std::strcmp(kind, "record") == 0 ? record_handle(kind, &m) : files_handle(kind, &m);
    gw_unlock();
    check("message handled", handled);
    msg_free(&m);
}

// The state's record, with the gateway's lock held by the caller.
RecordJson state_locked() {
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* root = yyjson_mut_obj(d);
    record_state(d, root);
    auto* copy = yyjson_mut_val_imut_copy(yyjson_mut_obj_get(root, "record"), nullptr);
    yyjson_mut_doc_free(d);
    return RecordJson(copy, yyjson_doc_free);
}

RecordJson state() {
    gw_lock();
    auto out = state_locked();
    gw_unlock();
    return out;
}

// A record message and the state right after it, before an export the message starts can answer.
RecordJson message_and_state(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        check("message parsed", false);
        return RecordJson(nullptr, yyjson_doc_free);
    }
    gw_lock();
    record_handle("record", &m);
    auto out = state_locked();
    gw_unlock();
    msg_free(&m);
    return out;
}

std::string str(yyjson_val* object, const char* key) {
    const auto* s = yyjson_get_str(yyjson_obj_get(object, key));
    return s ? s : "";
}

// The data folder's reply line of the state's files record (record_web.h) with its tag from the state's replies
// (interfaces.md, Section 8.3): text, level and the page it answers (0: no tag).
struct FolderLine {
    std::string text, level;
    long long tag = 0;
};
FolderLine folder_line() {
    gw_lock();
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* root = yyjson_mut_obj(d);
    record_state(d, root);  // the record's replies too, so that their tags are kept
    auto* files = yyjson_mut_obj_add_obj(d, root, "files");
    record_web_state(d, files);
    gw_replies_state(d, root);
    gw_unlock();
    FolderLine out;
    const auto* text = yyjson_mut_get_str(yyjson_mut_obj_get(files, "folder_message"));
    const auto* level = yyjson_mut_get_str(yyjson_mut_obj_get(files, "folder_level"));
    out.text = text ? text : "";
    out.level = level ? level : "";
    auto* tag = yyjson_mut_obj_get(yyjson_mut_obj_get(root, "replies"), "files.folder_message");
    if (tag != nullptr && yyjson_mut_is_int(tag)) out.tag = yyjson_mut_get_sint(tag);
    yyjson_mut_doc_free(d);
    return out;
}

bool write_bytes(const std::string& path, const std::string& bytes) {
    std::ofstream out(fs_path(path), std::ios::binary);
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(out);
}

struct Reply {
    int status = 0;
    std::string body;
};

Reply get(int port, const char* uri) {
    Reply out;
    char err[160]{};
    auto* conn = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                             "GET %s HTTP/1.0\r\nHost: localhost\r\nConnection: close\r\n\r\n", uri);
    if (!conn) return out;
    if (const auto* info = mg_get_response_info(conn)) out.status = info->status_code;
    char bytes[4096];
    for (int n; (n = mg_read(conn, bytes, sizeof(bytes))) > 0;) out.body.append(bytes, n);
    mg_close_connection(conn);
    return out;
}

// The sidecar's time (interfaces.md, Section 15.5): the clock's name, the anchors of the start and the end (each read
// within 1 ms, the clock and UTC advancing alike between them, UTC near now), and the first frame's time. The synthetic
// packets carry 10 000 x their first index at 1000 frames a second, so the first frame's clock is 10 000 x first_index
// exactly, from the four packets of the span that carry a time (the first, at index 0, carries none).
void check_time(yyjson_val* side, int64_t first_index) {
    auto* t = yyjson_obj_get(side, "time");
#ifdef _WIN32
    const char* clock_name = "QueryPerformanceCounter";
#else
    const char* clock_name = "CLOCK_MONOTONIC";
#endif
    check("time: the packet clock named, in 100 ns, UTC from 1601",
          yyjson_is_obj(t) && str(t, "clock") == clock_name && str(t, "units") == "100 ns" &&
              str(t, "utc_epoch") == "1601-01-01T00:00:00Z");
#if defined(_WIN32) || defined(__ANDROID__)
    // not known on Windows, nor on Android, whose apps may not call adjtimex (recorder_core.cpp, clock_sync)
    check("time: synchronization not known on Windows and Android (null)",
          yyjson_is_null(yyjson_obj_get(t, "synchronized")));
#else
    check("time: synchronization from adjtimex (true or false)", yyjson_is_bool(yyjson_obj_get(t, "synchronized")));
#endif
    auto* anchors = yyjson_obj_get(t, "anchors");
    const size_t na = yyjson_arr_size(anchors);
    check("time: anchors of the start and the end", na >= 2);
    if (na < 2) return;
    const auto at = [anchors](size_t i, size_t k) { return yyjson_get_uint(yyjson_arr_get(yyjson_arr_get(anchors, i), k)); };
    bool close = true;
    for (size_t i = 0; i < na; ++i) close = close && at(i, 2) < 10000;
    check("time: each anchor read within 1 ms", close);
    const double dclock = static_cast<double>(at(na - 1, 0)) - static_cast<double>(at(0, 0));
    const double dutc = static_cast<double>(at(na - 1, 1)) - static_cast<double>(at(0, 1));
    std::printf("     anchors %zu, start to end %.3f ms on the clock, %.3f ms in UTC\n", na, dclock / 1e4, dutc / 1e4);
    check("time: the clock and UTC advance alike between the anchors (within 2 ms)", std::abs(dutc - dclock) < 20000);
    const auto now = std::chrono::duration_cast<std::chrono::microseconds>(
                         std::chrono::system_clock::now().time_since_epoch()).count();
    const double now_1601 = (static_cast<double>(now) / 1e6 + 11644473600.0) * 1e7;
    check("time: the end's anchor is UTC now (within 60 s)", std::abs(now_1601 - static_cast<double>(at(na - 1, 1))) < 6e8);
    const int64_t clock = yyjson_get_sint(yyjson_obj_get(t, "first_frame_clock_100ns"));
    std::printf("     first frame on the clock %lld (10 000 x %lld), from %llu packets, UTC %s\n",
                static_cast<long long>(clock), static_cast<long long>(first_index),
                static_cast<unsigned long long>(yyjson_get_uint(yyjson_obj_get(t, "first_frame_packets"))),
                str(t, "first_frame_utc").c_str());
    check("time: the first frame's clock is 10 000 x first_index, from 4 packets",
          clock == 10000 * first_index && yyjson_get_uint(yyjson_obj_get(t, "first_frame_packets")) == 4);
    size_t nearest = 0;
    for (size_t i = 1; i < na; ++i)
        if (std::llabs(static_cast<int64_t>(at(i, 0)) - clock) < std::llabs(static_cast<int64_t>(at(nearest, 0)) - clock))
            nearest = i;
    const int64_t utc = static_cast<int64_t>(yyjson_get_uint(yyjson_obj_get(t, "first_frame_utc_100ns")));
    check("time: the first frame's UTC is the nearest anchor's UTC plus the clock's difference",
          utc - static_cast<int64_t>(at(nearest, 1)) == clock - static_cast<int64_t>(at(nearest, 0)));
    const std::string text = str(t, "first_frame_utc");
    check("time: the first frame's UTC as text, to the microsecond",
          text.size() == 27 && text[10] == 'T' && text[19] == '.' && text.back() == 'Z');
}

// What one anchor costs: the mean over 100 000 (the recorder takes one a minute).
void check_anchor_cost() {
    const auto t0 = std::chrono::steady_clock::now();
    uint64_t sink = 0;
    for (int i = 0; i < 100000; ++i) sink += rec_time_anchor().half_gap_100ns;
    const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count() / 1e5;
    std::printf("     one anchor takes %.3f us (%llu)\n", us, static_cast<unsigned long long>(sink % 7));
    check("time: one anchor takes under 50 us", us < 50.0);
}

void exercise_channel_maps(const std::string& folder) {
    Silence capture;
    if (!capture.create(name_prefix() + "-rec-maps-" + std::to_string(own_process_id()))) {
        check("channel map stream created", false);
        return;
    }
    capture.publish(CHMAP_RR);
    capture.publish(CHMAP_RR);
    StreamRecorder r{};
    const auto base = path_join(folder, "channel_map_input");
    std::string error;
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* info = yyjson_mut_obj(d);
    yyjson_mut_obj_add_str(d, info, "direction", "input");
    const bool initialized = rec_init(&r, &capture.views, base, 5, true, 45, 1, info, 10);
    yyjson_mut_doc_free(d);
    if (!initialized || !rec_start(&r, &error)) {
        check("channel map recorder started", false);
        rec_free(&r);
        return;
    }
    {
        const auto started = rec_read_json(base + ".json");
        check("initial sidecar uses the map at the first pre-roll frame",
              str(yyjson_doc_get_root(started.get()), "channel_map") == "RR");
    }
    capture.publish(CHMAP_LL);
    capture.publish();
    capture.publish(CHMAP_RL);
    capture.publish(CHMAP_LR);
    check("bounded recording finalizes", !rec_poll(&r));
    rec_wait(&r);
    const auto finished = rec_read_json(base + ".json");
    auto* side = yyjson_doc_get_root(finished.get());
    check("final sidecar keeps the pre-roll map after later changes", str(side, "channel_map") == "RR");
    auto* segments = yyjson_obj_get(side, "channel_map_segments");
    const auto segment_is = [segments](size_t i, uint64_t first, uint64_t frames, const char* map) {
        auto* s = yyjson_arr_get(segments, i);
        return yyjson_is_obj(s) && yyjson_get_uint(yyjson_obj_get(s, "first_index")) == first &&
               yyjson_get_uint(yyjson_obj_get(s, "frames")) == frames && str(s, "map") == map;
    };
    check("channel maps coalesce adjacent packets and clip to the recorded span",
          yyjson_arr_size(segments) == 3 && segment_is(0, 5, 15, "RR") && segment_is(1, 20, 10, "LL") &&
              segment_is(2, 40, 5, "RL"));
    check_time(side, 5);
    rec_free(&r);

    StreamRecorder stopped{};
    const auto stopped_base = path_join(folder, "channel_map_stopped_input");
    std::atomic<bool> resume{false};
    d = yyjson_mut_doc_new(nullptr);
    info = yyjson_mut_obj(d);
    yyjson_mut_obj_add_str(d, info, "direction", "input");
    const bool stopped_init = rec_init(&stopped, &capture.views, stopped_base, 20, false, 0, 0.01, info, 10);
    yyjson_mut_doc_free(d);
    stopped.gate = &resume;
    if (!stopped_init || !rec_start(&stopped, &error)) {
        check("stalled channel map recorder started", false);
        rec_free(&stopped);
        return;
    }
    check("the queue goes full after two packets", rec_poll(&stopped) && stopped.next_index == 40);
    rec_finish(&stopped, "stopped");
    check("RACE-7: finished behind a stalled disk, the recorder has ended at once and its writer is not done",
          rec_ended(&stopped) && !rec_writer_done(&stopped));
    resume.store(true);
    const auto drained = std::chrono::steady_clock::now() + 5s;
    while (!rec_writer_done(&stopped) && std::chrono::steady_clock::now() < drained) std::this_thread::sleep_for(1ms);
    check("RACE-7: once the disk lets it, the writer says it is done", rec_writer_done(&stopped));
    rec_wait(&stopped);
    const auto stopped_doc = rec_read_json(stopped_base + ".json");
    auto* stopped_side = yyjson_doc_get_root(stopped_doc.get());
    check("Stop after a stalled poll keeps the map of frames already queued",
          str(stopped_side, "channel_map") == "LL" &&
              yyjson_arr_size(yyjson_obj_get(stopped_side, "channel_map_segments")) == 1);
    rec_free(&stopped);
}

void exercise_overrun(const std::string& folder) {
    Silence silent;
    if (!silent.create(name_prefix() + "-rec-overrun-" + std::to_string(own_process_id()))) {
        check("overrun stream created", false);
        return;
    }
    StreamRecorder r{};
    const auto base = path_join(folder, "overrun_input");
    std::string error;
    std::atomic<bool> resume{false};
    const bool initialized = rec_init(&r, &silent.views, base, 0, true, 420, 0.01, nullptr, 10);
    r.gate = &resume;
    if (!initialized || !rec_start(&r, &error)) {
        std::printf("%s\n", error.c_str());
        check("overrun recorder started", false);
        rec_free(&r);
        return;
    }
    for (int i = 0; i < 42; ++i) silent.publish();
    check("a stalled writer bounds the queued zero fill", rec_poll(&r) && r.next_index == 20);
    resume.store(true);
    const auto deadline = std::chrono::steady_clock::now() + 5s;
    while (rec_poll(&r) && std::chrono::steady_clock::now() < deadline) std::this_thread::sleep_for(1ms);
    rec_finish(&r, "stopped");
    rec_wait(&r);
    const auto doc = rec_read_json(base + ".json");
    auto* side = yyjson_doc_get_root(doc.get());
    const auto expected = 420 + Silence::largest - Silence::capacity;
    check("overrun writes exactly the requested 420 frames", yyjson_get_uint(yyjson_obj_get(side, "frames")) == 420);
    check("overrun coalesces the missed chunks",
          yyjson_get_uint(yyjson_obj_get(side, "frames_missed")) == expected &&
          yyjson_arr_size(yyjson_obj_get(side, "missed")) == 1);
    std::string raw;
    check("overrun output is silence", read_file(base + ".f32", &raw) && raw == std::string(420 * 8, '\0'));
    StreamRecorder duplicate{};
    check("existing raw recording is refused",
          rec_init(&duplicate, &silent.views, base, 0, false, 0, 1, nullptr, 10) && !rec_start(&duplicate, &error));
    rec_free(&duplicate);
    rec_free(&r);
}
}  // namespace

int main(int argc, char** argv) {
#if defined(__ANDROID__)
    // The recorder program, a process of its own, reaches the stand-in engine's regions through the hub, which this
    // check opens on Android as the engine does (shm.h; framework_plan.md, Section 159.17).
    char hub_err[256];
    if (!shm_serve_start(hub_err, sizeof(hub_err))) {
        std::printf("  FAIL the hub: %s\n1 failed\n", hub_err);
        return 1;
    }
    struct HubStop {
        ~HubStop() { shm_serve_stop(); }
    } hub_stop;
#endif
    const auto nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    const auto unique = "scm-recorder-check-" + std::to_string(nonce);
    const auto temp = fs::temp_directory_path() / unique;
    std::error_code ec;
    const bool made = fs::create_directory(temp, ec);
    check("temporary directory created", made);
    if (!made) return 1;
    const auto folder = temp / fs_path("recording space \xc3\xa9");
    const auto folder_text = fs_text(folder);
    fs::create_directory(folder, ec);
#ifdef _WIN32
    _wputenv_s(L"LOCALAPPDATA", temp.c_str());
#else
    setenv("XDG_RUNTIME_DIR", temp.c_str(), 1);  // the recorder's status folder (record_files.h)
#endif
    exercise_overrun(folder_text);
    exercise_channel_maps(folder_text);
    check_anchor_cost();

    StandIn engine;
    if (!engine.init(name_prefix() + "-rec-check-" + std::to_string(own_process_id()))) {
        check("synthetic engine created (requires the directory to be free)", false);
        fs::remove_all(temp, ec);
        return 1;
    }
    const auto* web = GATEWAY_DEFAULT_WEB;
    const int port = 31000 + static_cast<int>(nonce % 24000);
    char err[160]{};
    gw_init(30);
    if (!server_start("127.0.0.1", port, web, err, sizeof(err))) {
        check("HTTP server started", false);
        fs::remove_all(temp, ec);
        return 1;
    }
    gw_lock();
    G->have_state = true;
    G->state = engine.state;
    G->stream = stream_open(engine.filtered.map.shm.name);
    gw_unlock();

    // The Record panel's folder (ui_audit.md, FIL-17): "~/" stands for the home folder, an empty field for the default
    // folder, and a path that is not absolute is refused, the folder kept, and starts nothing; and how far back a start
    // in the past reaches (FIL-21): the open stream's slack, (C - K)/f_s less the recorder's tenth of a second.
    {
        const auto settings_dir = [] { return str(yyjson_obj_get(yyjson_doc_get_root(state().get()), "settings"), "dir"); };
        message("{\"dir\":\"~/scm-check-folder\"}");
        const auto in_home = settings_dir();
        std::printf("     \"~/scm-check-folder\" -> %s\n", in_home.c_str());
        check("FIL-17: ~/ stands for the home folder", in_home == path_join(home_dir(), "scm-check-folder"));
        message("{\"dir\":\"relative-folder\",\"action\":\"start\",\"name\":\"refused\"}");
        const auto st = state();
        auto* rec = yyjson_doc_get_root(st.get());
        std::printf("     message: %s (%s)\n", str(rec, "message").c_str(), str(rec, "level").c_str());
        check("FIL-17: a relative folder is refused at the level error, the folder kept",
              settings_dir() == in_home && str(rec, "level") == "error" &&
                  str(rec, "message").starts_with("The folder must be a full path, such as "));
        check("FIL-17: a start with a relative folder starts nothing",
              yyjson_arr_size(yyjson_obj_get(rec, "starting")) == 0 && !path_exists("relative-folder"));
        message("{\"dir\":\"\"}");
        check("FIL-17: an empty folder field is the default folder", settings_dir() == recorder_default_dir());
        gw_lock();
        const auto* h = G->stream->v.hdr;
        const double reach = (static_cast<double>(h->capacity_frames) - static_cast<double>(h->largest_write_frames) -
                              static_cast<double>(G->stream->rate / 10)) / G->stream->rate;
        gw_unlock();
        const double said = yyjson_get_num(yyjson_obj_get(yyjson_doc_get_root(state().get()), "pre_max_s"));
        std::printf("     pre_max_s %.6f, (C - K - f_s/10)/f_s %.6f\n", said, reach);
        check("FIL-21: the state gives how far back a start reaches", reach > 0 && std::abs(said - reach) < 1e-12);
    }

    const std::string dir = fs_text(folder);
    auto* json = yyjson_mut_doc_new(nullptr);
    auto* quoted_dir = yyjson_mut_strcpy(json, dir.c_str());
    const auto qdir = json_text(json, quoted_dir);
    yyjson_mut_doc_free(json);
    for (int i = 0; i < 20; ++i) engine.publish();
    message("{\"streams\":\"filtered,output\",\"seconds\":2,\"pre\":0.05,\"limit_gb\":0.00000448,"
            "\"export\":\"wav\",\"dir\":" + qdir + ",\"action\":\"start\",\"name\":\"automatic\"}");
    auto settings = state();
    auto* est = yyjson_obj_get(yyjson_doc_get_root(settings.get()), "estimate");
    check("both selected streams contribute to the rate", yyjson_get_num(yyjson_obj_get(est, "bytes_per_s")) == 22400);
    check("size limit becomes 0.2 seconds", std::abs(yyjson_get_num(yyjson_obj_get(est, "seconds")) - 0.2) < 1e-9);

    const auto pump_until = [&engine](const auto& ready) {
        const auto end = std::chrono::steady_clock::now() + 8s;
        while (std::chrono::steady_clock::now() < end) {
            engine.publish();
            gw_lock();
            record_tick(mono_seconds());
            gw_unlock();
            if (ready()) return true;
            std::this_thread::sleep_for(10ms);
        }
        return false;
    };
    const auto auto_wav = path_join(dir, "automatic_filtered.wav");
    check("both streams recorded and automatically exported",
          pump_until([&] { return path_is_file(auto_wav) && path_is_file(path_join(dir, "automatic_output.wav")); }));
    // The exports answer on a line of their own (ui_audit.md, FIL-2): the start and stop slot keeps the recorder's
    // reply, and the export's text names the recording's stream and the format, not the sidecar.
    const auto exporting = [&dir](const char* name) {
        gw_lock();
        const bool busy = record_busy(dir, name);
        gw_unlock();
        return busy;
    };
    check("the automatic exports end", pump_until([&] { return !exporting("automatic"); }));
    {
        const auto st = state();
        auto* rec = yyjson_doc_get_root(st.get());
        const auto said = str(rec, "message"), exported = str(rec, "export_message");
        std::printf("     message: %s\n     export_message: %s (%s)\n", said.c_str(), exported.c_str(),
                    str(rec, "export_level").c_str());
        check("the start and stop reply is the recorder's, not an export's",
              said.find("automatic") != said.npos && !said.starts_with("Wrote") && !said.starts_with("Exporting"));
        check("the export line says which WAV was written, without the sidecar's .json",
              exported.starts_with("Wrote automatic_") && exported.find(".wav (WAV, ") != exported.npos &&
              exported.find(".json") == exported.npos && str(rec, "export_level") == "ok");
    }
    const auto side = rec_read_json(path_join(dir, "automatic_filtered.json"));
    auto* root = yyjson_doc_get_root(side.get());
    check("filtered stream records the pre-roll and the exact limit",
          str(root, "ended") == "complete" && yyjson_get_uint(yyjson_obj_get(root, "frames")) == 200 &&
          yyjson_get_num(yyjson_obj_get(yyjson_obj_get(root, "stream"), "pre_seconds")) == 0.05);
    auto* filtered_map = yyjson_obj_get(root, "channel_map_segments");
    check("gateway recording includes the filtered input's map",
          str(root, "channel_map") == "RL" && yyjson_arr_size(filtered_map) == 1 &&
              yyjson_get_uint(yyjson_obj_get(yyjson_arr_get_first(filtered_map), "frames")) == 200);
    const auto output_side = rec_read_json(path_join(dir, "automatic_output.json"));
    check("output sidecar omits the capture channel map",
          yyjson_obj_get(yyjson_doc_get_root(output_side.get()), "channel_map") == nullptr);
    std::string raw;
    check("automatic recording contains only zeros",
          read_file(path_join(dir, "automatic_filtered.f32"), &raw) && raw == std::string(200 * 8, '\0'));
    const auto list = get(port, "/api/files");
    check("Files lists filtered recordings", list.status == 200 && list.body.find("automatic_filtered.json") != list.body.npos);
    const auto wav = get(port, "/api/wav/automatic_filtered.json");
    check("WAV downloads with the untouched samples", wav.status == 200 && wav.body.starts_with("RIFF") &&
          wav.body.size() == 58 + raw.size() && wav.body.substr(58) == raw);
    RecExport rf64;
    std::string large_wave;
    check("forced RF64 retains the same silent samples and frame count",
          rec_export(path_join(dir, "automatic_filtered.json"), path_join(dir, "forced.wav"), "rf64", &rf64) &&
          rf64.frames == 200 && read_file(rf64.out, &large_wave) && large_wave.starts_with("RF64") &&
          large_wave.size() == 94 + raw.size() && large_wave.substr(94) == raw);
    const auto raw_download = get(port, "/api/download/automatic_filtered.f32");
    check("raw download contains the recording", raw_download.status == 200 && raw_download.body == raw);
    const auto zip = get(port, "/api/zip/recording/automatic");
    check("ZIP64 download contains the recorded members", zip.status == 200 && zip.body.starts_with("PK\x03\x04") &&
          zip.body.find("automatic_filtered.f32") != zip.body.npos);
    const auto hdf5 = get(port, "/api/h5/automatic_filtered.json");
    check("HDF5 endpoint follows build capability", rec_hdf5_available()
        ? hdf5.status == 200 && hdf5.body.starts_with("\x89HDF\r\n\x1a\n") : hdf5.status == 501);

    // Two exports at once (FIL-2): "broken" fails at once (its samples file is missing), "slow" (32 MB of samples)
    // succeeds well after it. The failure stays on the export line; the start and stop slot is left alone.
    const auto sidecar = [](const char* name, uint64_t frames) {
        return std::string("{\"phase\": \"ended\", \"started_utc\": \"\", \"stream\": {\"direction\": \"input\", "
                           "\"device\": \"synthetic silence\"}, \"sample_rate\": 1000, \"channels\": 2, \"files\": "
                           "{\"samples\": \"") + name + "_input.f32\"}, \"frames\": " + std::to_string(frames) +
               ", \"frames_missed\": 0, \"ended\": \"complete\", \"error\": null}";
    };
    const uint64_t slow_frames = uint64_t{1} << 22;
    check("stand-in sidecars written",
          write_bytes(path_join(dir, "slow_input.f32"), std::string(slow_frames * 8, '\0')) &&
          write_bytes(path_join(dir, "slow_input.json"), sidecar("slow", slow_frames)) &&
          write_bytes(path_join(dir, "broken_input.json"), sidecar("broken", 200)));
    const auto before = str(yyjson_doc_get_root(state().get()), "message");
    {
        const auto st = message_and_state("{\"action\":\"export\",\"file\":\"slow_input.json\"}");
        const auto line = str(yyjson_doc_get_root(st.get()), "export_message");
        std::printf("     export_message: %s\n", line.c_str());
        check("an export's start names the recording's stream and the format", line == "Exporting slow_input to WAV.");
    }
    message("{\"action\":\"export\",\"file\":\"broken_input.json\"}");
    check("both exports end", pump_until([&] { return !exporting("slow") && !exporting("broken"); }));
    {
        const auto st = state();
        auto* rec = yyjson_doc_get_root(st.get());
        const auto line = str(rec, "export_message");
        std::printf("     export_message: %s (%s)\n", line.c_str(), str(rec, "export_level").c_str());
        check("the slow export wrote its WAV", path_is_file(path_join(dir, "slow_input.wav")));
        check("the failure stays on the export line after the other export's success",
              line.starts_with("Export of broken_input to WAV failed: ") && line.find("Wrote") == line.npos &&
              line.find("broken_input.json") == line.npos && str(rec, "export_level") == "error");
        check("the start and stop reply is unchanged by the exports", str(rec, "message") == before);
    }
    {
        const auto st = message_and_state("{\"action\":\"export\",\"file\":\"automatic_output.json\"}");
        auto* rec = yyjson_doc_get_root(st.get());
        check("the next export replaces the error with its own line",
              str(rec, "export_message") == "Exporting automatic_output to WAV." && str(rec, "export_level") == "ok");
    }
    check("that export ends", pump_until([&] { return !exporting("automatic"); }));
    check("and says what it wrote", str(yyjson_doc_get_root(state().get()), "export_message")
                                        .starts_with("Wrote automatic_output.wav (WAV, "));
    for (const char* f : {"slow_input.f32", "slow_input.json", "slow_input.wav", "broken_input.json"})
        path_unlink(path_join(dir, f));

    // An export's progress in the listing (ui_audit.md, FIL-22, FIL-23): the share of the samples its temporary file
    // holds while it runs (OUT.PID.SERIAL.tmp), which is not listed among the recording's files.
    {
        check("stand-in recording with exports' temporary files written",
              write_bytes(path_join(dir, "partial_input.f32"), std::string(1000 * 8, '\0')) &&
              write_bytes(path_join(dir, "partial_input.json"), sidecar("partial", 1000)) &&
              write_bytes(path_join(dir, "partial_input.wav.4242.0.tmp"), std::string(2000, '\0')) &&
              write_bytes(path_join(dir, "partial_input.h5.4242.1.tmp"), std::string(4000, '\0')));
        const auto listed = get(port, "/api/files");
        yyjson_doc* doc = yyjson_read(listed.body.data(), listed.body.size(), 0);
        yyjson_val* row = nullptr;
        size_t i, n;
        yyjson_val* r;
        yyjson_arr_foreach(yyjson_obj_get(yyjson_doc_get_root(doc), "recordings"), i, n, r)
            if (str(r, "name") == "partial") row = r;
        auto* s = yyjson_arr_get(yyjson_obj_get(row, "streams"), 0);
        const double wav_done = yyjson_get_num(yyjson_obj_get(s, "wav_done"));
        const double h5_done = yyjson_get_num(yyjson_obj_get(s, "h5_done"));
        std::printf("     partial_input: wav_done %g, h5_done %g, wav %d, files %zu\n", wav_done, h5_done,
                    yyjson_get_bool(yyjson_obj_get(s, "wav")), yyjson_arr_size(yyjson_obj_get(row, "files")));
        check("FIL-22: the WAV export's share from its temporary file, 2000 of 8000 bytes", row && wav_done == 0.25 &&
              !yyjson_get_bool(yyjson_obj_get(s, "wav")));
        check("FIL-23: the HDF5 export's share from its temporary file, 4000 of 8000 bytes", row && h5_done == 0.5);
        check("FIL-22: neither export runs in the gateway (stand-in files)",
              yyjson_is_false(yyjson_obj_get(s, "wav_exporting")) && yyjson_is_false(yyjson_obj_get(s, "h5_exporting")));
        check("the temporary files are not the recording's files", yyjson_arr_size(yyjson_obj_get(row, "files")) == 2);
        yyjson_doc_free(doc);
        for (const char* f : {"partial_input.f32", "partial_input.json", "partial_input.wav.4242.0.tmp",
                              "partial_input.h5.4242.1.tmp"})
            path_unlink(path_join(dir, f));
    }

    message("{\"streams\":\"input\",\"seconds\":null,\"pre\":0,\"limit_gb\":null,\"export\":\"none\","
            "\"action\":\"start\",\"name\":\"manual\"}");
    uint64_t manual_pid = 0;
    check("the indefinite recorder registers", pump_until([&] {
        const auto st = state();
        size_t i, n;
        yyjson_val* row;
        yyjson_arr_foreach(yyjson_obj_get(yyjson_doc_get_root(st.get()), "running"), i, n, row) {
            if (str(row, "name") != "manual" || !yyjson_get_bool(yyjson_obj_get(row, "alive"))) continue;
            manual_pid = yyjson_get_uint(yyjson_obj_get(row, "pid"));
        }
        return manual_pid != 0;
    }));
    if (manual_pid) {
        message("{\"action\":\"stop\",\"pid\":" + std::to_string(manual_pid) + "}");
        check("the named Stop finalizes and unregisters the recorder", pump_until([&] {
            const auto done = rec_read_json(path_join(dir, "manual_input.json"));
            return str(yyjson_doc_get_root(done.get()), "ended") == "stopped" && !process_alive(manual_pid);
        }));
    }
    if (rec_hdf5_available()) {
        message("{\"seconds\":0.1,\"export\":\"h5\",\"action\":\"start\",\"name\":\"auto-h5\"}");
        check("HDF5 can be selected for automatic export",
              pump_until([&] { return path_is_file(path_join(dir, "auto-h5_input.h5")); }));
    }
    // A caller can inspect format interoperability using its own temporary folder.
    if (argc == 2) {
        const fs::path interop = fs_path(argv[1]);
        fs::copy_file(folder / "automatic_filtered.json", interop / "sidecar.json", ec);
        if (rec_hdf5_available()) fs::copy_file(folder / "automatic_filtered.h5", interop / "recording.h5", ec);
        std::FILE* f = std::fopen((interop / "recording.zip").string().c_str(), "wb");
        if (f) {
            std::fwrite(zip.body.data(), 1, zip.body.size(), f);
            std::fclose(f);
        }
    }
    // A deletion answers on the data folder's line (files.folder_message), tagged with the page that asked, also from
    // the task that deletes; the recorder's start and stop reply is left alone (ui_audit.md, FIL-10). The start's own
    // task says its last reply as it leaves `starting`, which may come after the Stop above: wait for it first.
    check("no recorder is starting", pump_until([] {
        return yyjson_arr_size(yyjson_obj_get(yyjson_doc_get_root(state().get()), "starting")) == 0;
    }));
    const auto record_said = str(yyjson_doc_get_root(state().get()), "message");
    {
        const GwOrigin from(5);  // the core's origin while it handles page 5's request (reply.h)
        message("{\"action\":\"delete_recording\",\"name\":\"automatic\"}", "files");
    }
    check("Files deletes the completed set", pump_until([&] { return !path_exists(auto_wav); }));
    const auto deleted = [](const char* start) {
        return [start] { return folder_line().text.starts_with(start); };
    };
    check("the deletion answers on the folder's line", pump_until(deleted("Deleted recording automatic (")));
    {
        const auto line = folder_line();
        std::printf("     folder_message: %s (%s, page %lld)\n", line.text.c_str(), line.level.c_str(), line.tag);
        check("  at the level ok, tagged with the page that asked (5)", line.level == "ok" && line.tag == 5);
    }
    {
        const GwOrigin from(6);
        message("{\"action\":\"delete_recording\",\"name\":\"automatic\"}", "files");
    }
    check("a second deletion of the same recording answers on the folder's line",
          pump_until(deleted("No recording automatic in the data folder.")));
    {
        const auto line = folder_line();
        std::printf("     folder_message: %s (%s, page %lld)\n", line.text.c_str(), line.level.c_str(), line.tag);
        check("  at the level error, tagged with the page that asked (6)", line.level == "error" && line.tag == 6);
    }
    {
        const auto now = str(yyjson_doc_get_root(state().get()), "message");
        std::printf("     record.message before: %s\n     record.message after: %s\n", record_said.c_str(), now.c_str());
        check("the recorder's start and stop reply is unchanged by the deletions", now == record_said);
    }
    server_stop();
    stream_close(G->stream);
    G->stream = nullptr;
    fs::remove_all(temp, ec);
    check("temporary recordings removed", !ec);
    std::printf("%d failed\n", failures);
    return failures != 0;
}
