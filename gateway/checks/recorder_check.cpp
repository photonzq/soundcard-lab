// Offline recorder and gateway check. A synthetic engine publishes only zero frames and never opens an audio device.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <thread>

#include "civetweb.h"
#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "recorder_core.h"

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
    void publish() {
        const uint64_t first = ring_write_count(&views.ring);
        const BlockRecord packet{first, first, first * 10000, largest, BLK_SILENT};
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
            std::snprintf(s.stream_mapping, sizeof(s.stream_mapping), "%s", i ? output.map.shm.name : input.map.shm.name);
        }
        state_write(ctl.state, &state);
        // Creating the fixed mapping fails if a real engine owns it. Its contents are never replaced.
        const std::string dir_name = name_prefix() + "-engine";
#ifndef _WIN32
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
        input.publish();
        output.publish();
        filtered.publish();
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

RecordJson state() {
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* root = yyjson_mut_obj(d);
    gw_lock();
    record_state(d, root);
    gw_unlock();
    auto* copy = yyjson_mut_val_imut_copy(yyjson_mut_obj_get(root, "record"), nullptr);
    yyjson_mut_doc_free(d);
    return RecordJson(copy, yyjson_doc_free);
}

std::string str(yyjson_val* object, const char* key) {
    const auto* s = yyjson_get_str(yyjson_obj_get(object, key));
    return s ? s : "";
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
    const auto side = rec_read_json(path_join(dir, "automatic_filtered.json"));
    auto* root = yyjson_doc_get_root(side.get());
    check("filtered stream records the pre-roll and the exact limit",
          str(root, "ended") == "complete" && yyjson_get_uint(yyjson_obj_get(root, "frames")) == 200 &&
          yyjson_get_num(yyjson_obj_get(yyjson_obj_get(root, "stream"), "pre_seconds")) == 0.05);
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
    message("{\"action\":\"delete_recording\",\"name\":\"automatic\"}", "files");
    check("Files deletes the completed set", pump_until([&] { return !path_exists(auto_wav); }));
    server_stop();
    stream_close(G->stream);
    G->stream = nullptr;
    fs::remove_all(temp, ec);
    check("temporary recordings removed", !ec);
    std::printf("%d failed\n", failures);
    return failures != 0;
}
