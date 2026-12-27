// Offline check of recording on a trigger (notes/framework/recording.md, Section 7): the recorder's joining of the
// engine's records into events (trigger_events.h) on its own, then the whole chain without sound. A stand-in engine
// publishes an input whose channel 0 carries its own frame index and an output whose channel 0 carries 100000 plus its
// index, both at 1000 frames a second in packets of 10, with block records whose times put output frame o at the time
// of input frame o + 37, and the recording trigger's slot (results_layout.h, RES_REC_TRIGGER) with triggers at chosen
// fractional indices; command 83 and 84 are answered by a stand-in (gw_set_command_hook). The gateway arms the real
// recorder program (beside this check) with the panel's own trigger, and each event's files are checked to the frame:
// the input from floor(t1) - n_pre to floor(t_last) + n_post (Eqs. 7 and 8), the output from the frame played at the
// time of the input's first frame. Needs the engine's directory free: no engine may run.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <new>
#include <thread>
#include <vector>

#include "defaults.h"
#include "gw.h"
#include "json.h"
#include "modules.h"
#include "record_files.h"
#include "trigger_events.h"
#include "shm.h"

#ifndef _WIN32
#include <unistd.h>
#endif

namespace {
using namespace std::chrono_literals;
namespace fs = std::filesystem;
int failures = 0, checks = 0;

void check(const char* what, double value, double reference, double tolerance) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tolerance;
    ++checks;
    if (!ok) ++failures;
    std::printf("  %s %s: value %.12g, reference %.12g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what, value,
                reference, err, tolerance);
}

std::string name_prefix() {
#ifdef _WIN32
    return "Local\\scm";
#else
    return "/scm-" + std::to_string(getuid());
#endif
}

// ---- the join on its own --------------------------------------------------------------------------------------------

struct Reading {
    std::vector<double> pairs;  // all records so far, (first, last)
};

std::vector<TrigAction> read(TrigJoin* j, uint64_t generation, const std::vector<double>& all, uint64_t scanned,
                             uint32_t ring = 64) {
    const uint64_t count = all.size() / 2;
    const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(count, ring));
    std::vector<TrigAction> out;
    trig_join(j, generation, count, all.data() + 2 * (count - n), n, scanned, &out);
    return out;
}

void check_join() {
    std::printf("the join: records into events (n_post = 1000 frames, armed from frame 100)\n");
    TrigJoin j;
    j.n_post = 1000;
    j.arm_index = 100;
    std::vector<double> r;
    auto acts = read(&j, 1, r, 200);
    check("no records: no action", static_cast<double>(acts.size()), 0, 0);
    r = {50.5, 50.5};
    acts = read(&j, 1, r, 300);
    check("a record before the arming starts nothing", static_cast<double>(acts.size()), 0, 0);
    r.insert(r.end(), {500.25, 520.75});
    acts = read(&j, 1, r, 600);
    check("a record after the arming: START", acts.size() == 1 && acts[0].kind == TRIG_START, 1, 0);
    check("  its first trigger", acts[0].t_first, 500.25, 0);
    check("  its end, floor(520.75) + 1000 (Eq. 8)", static_cast<double>(acts[0].end), 1520, 0);
    r.insert(r.end(), {1400.5, 1410.5});
    acts = read(&j, 1, r, 1500);
    check("a record within the end: JOIN, the end moved to 1410 + 1000", acts.size() == 1 && acts[0].kind == TRIG_JOIN ?
          static_cast<double>(acts[0].end) : -1.0, 2410, 0);
    check("  scanned to 1500 (< 2411): still open", j.open ? 1 : 0, 1, 0);
    r[5] = 1450.5;  // the engine joined a later trigger to the newest record
    acts = read(&j, 1, r, 1600);
    check("the newest record's last moved: MOVE, the end 1450 + 1000", acts.size() == 1 && acts[0].kind == TRIG_MOVE ?
          static_cast<double>(acts[0].end) : -1.0, 2450, 0);
    check("progress at frame 1700: (1700 - 1450) / 1000 (Eq. 10)", trig_progress(&j, 1700), 0.25, 1e-12);
    r.insert(r.end(), {2450.5, 2450.5});  // its frame is the end's: the next event
    acts = read(&j, 1, r, 2500);
    check("a record at the end's frame: CLOSE then START", acts.size() == 2 && acts[0].kind == TRIG_CLOSE &&
          acts[1].kind == TRIG_START ? 1 : 0, 1, 0);
    check("  the first event's end", static_cast<double>(acts[0].end), 2450, 0);
    acts = read(&j, 1, r, 3450);
    check("scanned to 3450 = end (3450): not yet final", static_cast<double>(acts.size()), 0, 0);
    acts = read(&j, 1, r, 3451);
    check("scanned to 3451 = end + 1: CLOSE", acts.size() == 1 && acts[0].kind == TRIG_CLOSE ? 1 : 0, 1, 0);
    check("events started", static_cast<double>(j.events), 2, 0);

    TrigJoin once;
    once.n_post = 100;
    once.once = true;
    std::vector<double> o = {10.5, 10.5, 500.5, 500.5};
    acts = read(&once, 7, o, 600);
    check("once: the first record starts, the event closes at the second, no second event", acts.size() == 2 &&
          acts[0].kind == TRIG_START && acts[1].kind == TRIG_CLOSE && !once.armed ? 1 : 0, 1, 0);

    TrigJoin dis;
    dis.n_post = 100;
    std::vector<double> d = {10.5, 10.5};
    read(&dis, 1, d, 20);
    dis.armed = false;  // Disarm during the event
    d.insert(d.end(), {50.5, 50.5, 400.5, 400.5});
    acts = read(&dis, 1, d, 500);
    check("disarmed: a record within the event still JOINs, one after it starts nothing",
          acts.size() == 2 && acts[0].kind == TRIG_JOIN && acts[1].kind == TRIG_CLOSE && !dis.open ? 1 : 0, 1, 0);
    check("  the event's end from the joined record, 50 + 100", static_cast<double>(acts[1].end), 150, 0);

    TrigJoin lost;
    lost.n_post = 10;
    std::vector<double> many;
    for (int k = 0; k < 70; ++k) many.insert(many.end(), {100.0 * k + 0.5, 100.0 * k + 0.5});
    read(&lost, 1, many, 7000);
    check("70 records read through a ring of 64 at once: 6 lost", static_cast<double>(lost.lost), 6, 0);

    TrigJoin gen;
    gen.n_post = 10;
    std::vector<double> g = {5.5, 5.5, 50.5, 50.5};
    read(&gen, 1, g, 60);
    std::vector<double> g2 = {80.5, 80.5};
    acts = read(&gen, 2, g2, 90);
    // the open event (from 50.5, end 60) closes at the new setting's first record, which starts the next
    check("a new setting: its first record is read (count 1 after 2): CLOSE, then START at 80.5",
          acts.size() == 2 && acts[0].kind == TRIG_CLOSE && acts[1].kind == TRIG_START && acts[1].t_first == 80.5 ? 1 : 0,
          1, 0);
}

// The records taken as seen at the arming (race_audit.md, RACE-6): the slot as the recorder's first reading finds it.
uint64_t seen_at_arming(const std::vector<double>& all, int64_t arm_index, uint32_t ring = 64) {
    const uint64_t count = all.size() / 2;
    const uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(count, ring));
    return trig_seen_at_arming(count, all.data() + 2 * (count - n), n, arm_index);
}

void check_arming() {
    std::printf("the records taken as seen at the arming (race_audit.md, RACE-6; armed from frame 100)\n");
    check("an empty slot: none", static_cast<double>(seen_at_arming({}, 100)), 0, 0);
    check("two records, both before the arming: both", static_cast<double>(seen_at_arming({10.5, 10.5, 20.5, 30.5}, 100)),
          2, 0);
    const std::vector<double> r = {50.5, 60.5, 120.5, 130.5, 400.5, 400.5};
    check("one record before the arming, two after it already in the slot: only the first",
          static_cast<double>(seen_at_arming(r, 100)), 1, 0);
    TrigJoin j;
    j.n_post = 100;
    j.arm_index = 100;
    j.have = true;
    j.generation = 1;
    j.seen = seen_at_arming(r, 100);
    auto acts = read(&j, 1, r, 600);
    check("  the join then starts an event at the record after the arming (first trigger 120.5)",
          !acts.empty() && acts[0].kind == TRIG_START ? acts[0].t_first : -1.0, 120.5, 0);
    check("  and a second at the next one (two events, none lost)",
          static_cast<double>(j.events * 10 + j.lost), 20, 0);
    std::vector<double> many;  // record m (1 to 70) at 100 (m - 1) + 0.5; the slot holds records 7 to 70
    for (int k = 0; k < 70; ++k) many.insert(many.end(), {100.0 * k + 0.5, 100.0 * k + 0.5});
    check("70 records through a ring of 64, armed from frame 6650: records up to 67 (first 6600.5)",
          static_cast<double>(seen_at_arming(many, 6650)), 67, 0);
    check("70 records, armed from frame 0: none before it, so the one before the oldest in the slot (6)",
          static_cast<double>(seen_at_arming(many, 0)), 6, 0);
    TrigJoin late;
    late.n_post = 10;
    late.arm_index = 6650;
    late.have = true;
    late.generation = 1;
    late.seen = seen_at_arming(many, 6650);
    read(&late, 1, many, 7000);
    check("  armed from 6650: the join starts the three events after it, none lost",
          static_cast<double>(late.events * 10 + late.lost), 30, 0);
}

// ---- the stand-in engine ------------------------------------------------------------------------------------------------

struct Mapping {
    SharedMapping shm{};
    ~Mapping() { shm_close(&shm); }
    bool create(const std::string& name, uint64_t bytes) {
        char err[160]{};
        if (shm_create(&shm, name.c_str(), bytes, err, sizeof(err))) return true;
        std::printf("  %s\n", err);
        return false;
    }
};

// A stream of 2 channels at 1000 frames a second whose channel 0 is base + index and channel 1 its negative; packet
// times (100 ns) put frame i at (i + clock) ms.
struct Ramp {
    Mapping map;
    StreamViews views{};
    double base = 0;
    int64_t clock = 0;
    static constexpr uint64_t capacity = 4096, largest = 10, blocks = 1024;
    bool create(const std::string& name) {
        return map.create(name, stream_layout(capacity, 2, blocks).total_bytes) &&
               stream_init(map.shm.base, map.shm.bytes, 1, 1000, 2, capacity, largest, blocks, &views);
    }
    void publish() {
        const uint64_t first = ring_write_count(&views.ring);
        float f[2 * largest];
        for (uint64_t i = 0; i < largest; ++i) {
            f[2 * i] = static_cast<float>(base + static_cast<double>(first + i));
            f[2 * i + 1] = -f[2 * i];
        }
        const BlockRecord packet{first, first, static_cast<uint64_t>(static_cast<int64_t>(first) + clock) * 10000,
                                 static_cast<uint32_t>(largest), 0};
        blocks_append(&views.blocks, &packet);
        ring_write(&views.ring, f, largest);
    }
};

struct StandIn {
    Ramp input, output;
    Mapping control, command, directory, results;
    ControlViews ctl{};
    StateFields state{};
    // the recording trigger as the engine keeps it
    std::mutex mu;
    bool on = false;
    uint64_t generation = 0, sets = 0, offs = 0, off_named = 0;  // off_named: the setting the last off named
    double level = NAN;
    int64_t channel = -1;
    std::vector<double> planned;  // trigger times; each becomes a record once the input has passed its frame
    size_t next = 0;
    std::vector<std::pair<double, double>> recs;
    uint64_t start_index = 0;

    bool init(const std::string& prefix) {
        CommandViews commands;
        const auto pid = own_process_id();
        input.clock = 1000;
        output.base = 100000;
        output.clock = 1037;  // output frame o plays at the time of input frame o + 37
        const ResultSlotRequest req[1] = {{RES_REC_TRIGGER, 0, 1, 4 * 64, "rec_trigger"}};
        if (!input.create(prefix + "-str-in") || !output.create(prefix + "-str-out") ||
            !command.create(prefix + "-cmd", command_total_bytes()) ||
            !command_init(command.shm.base, command.shm.bytes, &commands) ||
            !control.create(prefix + "-ctl", control_layout(32).total_bytes) ||
            !control_init(control.shm.base, control.shm.bytes, 32, pid, 0, 500, &ctl) ||
            !results.create(prefix + "-res", results_layout_bytes(req, 1)) ||
            !results_init(results.shm.base, results.shm.bytes, req, 1, pid))
            return false;
        state.stream_count = 2;
        for (uint32_t i = 0; i < 2; ++i) {
            auto& s = state.streams[i];
            s.in_use = s.generation = 1;
            s.direction = i == 0 ? DIR_CAPTURE : DIR_RENDER;
            s.sample_rate = 1000;
            s.channels = 2;
            std::snprintf(s.device_name, sizeof(s.device_name), "synthetic ramp");
            const char* nm = i ? output.map.shm.name : input.map.shm.name;
            // a name longer than the state's field would be cut and name another mapping: refused
            if (std::snprintf(s.stream_mapping, sizeof(s.stream_mapping), "%s", nm) >=
                static_cast<int>(sizeof(s.stream_mapping)))
                return false;
        }
        if (std::snprintf(state.results_mapping, sizeof(state.results_mapping), "%s", results.shm.name) >=
            static_cast<int>(sizeof(state.results_mapping)))
            return false;
        state_write(ctl.state, &state);
        const std::string dir_name = name_prefix() + "-engine";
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
    void publish_slot(uint64_t scanned) {
        ResultBuffer* b = results_begin(results.shm.base, 0);
        std::memset(reinterpret_cast<uint8_t*>(b) + 16, 0, kResultBufferHeaderBytes - 16);
        const size_t n = std::min<size_t>(recs.size(), 64);
        double* v = reinterpret_cast<double*>(results_values(b));
        for (size_t i = 0; i < n; ++i) {
            v[2 * i] = recs[recs.size() - n + i].first;
            v[2 * i + 1] = recs[recs.size() - n + i].second;
        }
        b->kind = RES_REC_TRIGGER;
        b->channels = 1;
        b->points = static_cast<uint32_t>(2 * n);
        b->first_index = start_index;
        b->end_index = scanned;
        b->sample_rate = 1000;
        RecTriggerResultInfo info{};
        info.count = recs.size();
        info.triggers = recs.size();
        info.generation = generation;
        info.min_gap = 10;
        info.on = on ? 1 : 0;
        info.level = level;
        info.channel = static_cast<uint32_t>(std::max<int64_t>(channel, 0));
        std::memcpy(b->pad, &info, sizeof(info));
        results_publish(results.shm.base, 0, b);
    }
    // 10 frames of each stream, the triggers they passed, the slot
    void publish() {
        input.publish();
        output.publish();
        ctl.hdr->heartbeat.fetch_add(1, std::memory_order_relaxed);
        const uint64_t w = ring_write_count(&input.views.ring);
        std::lock_guard<std::mutex> lock(mu);
        if (on)
            while (next < planned.size() && static_cast<double>(w) > std::floor(planned[next]) + 1) {
                recs.push_back({planned[next], planned[next]});
                ++next;
            }
        publish_slot(on ? w : 0);
    }
};

StandIn* g_engine = nullptr;
std::string g_commands;  // the order of commands 83 and 84, for a failure's report

// Commands 83 and 84 as the engine answers them: a new setting starts its records from none.
void command_hook(uint32_t code, uint32_t, const std::vector<double>& args, const std::vector<int64_t>& iargs, const char*,
                  CmdResult* out) {
    *out = CmdResult{};
    out->status = CS_DONE;
    std::lock_guard<std::mutex> lock(g_engine->mu);
    g_commands += code == CMD_REC_TRIGGER_SET ? "83 " : code == CMD_REC_TRIGGER_OFF ? "84 " : "? ";
    if (code == CMD_REC_TRIGGER_SET) {
        g_engine->on = true;
        ++g_engine->generation;
        ++g_engine->sets;
        g_engine->recs.clear();
        g_engine->planned.clear();
        g_engine->next = 0;
        g_engine->start_index = ring_write_count(&g_engine->input.views.ring);
        g_engine->level = args.size() > 2 ? args[2] : NAN;
        g_engine->channel = iargs.size() > 1 ? iargs[1] : -1;
        out->results[0] = static_cast<double>(g_engine->generation);
        std::snprintf(out->reply, sizeof(out->reply), "recording trigger set");
    } else if (code == CMD_REC_TRIGGER_OFF) {  // as the engine: an off for an older setting keeps the newer one
        ++g_engine->offs;
        const uint64_t g = iargs.empty() ? 0 : static_cast<uint64_t>(iargs[0]);
        g_engine->off_named = g;
        if (g == 0 || g == g_engine->generation) g_engine->on = false;
        std::snprintf(out->reply, sizeof(out->reply), g == 0 || g == g_engine->generation ? "recording trigger off"
                                                                                          : "a newer trigger kept");
    } else {
        std::snprintf(out->reply, sizeof(out->reply), "ok");
    }
}

void message(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        check("message parsed", 0, 1, 0);
        return;
    }
    gw_lock();
    record_handle("record", &m);
    gw_unlock();
    msg_free(&m);
}

RecordJson state() {
    gw_lock();
    auto* d = yyjson_mut_doc_new(nullptr);
    auto* root = yyjson_mut_obj(d);
    record_state(d, root);
    auto* copy = yyjson_mut_val_imut_copy(yyjson_mut_obj_get(root, "record"), nullptr);
    yyjson_mut_doc_free(d);
    gw_unlock();
    return RecordJson(copy, yyjson_doc_free);
}

std::string str(yyjson_val* o, const char* key) {
    const char* s = yyjson_get_str(yyjson_obj_get(o, key));
    return s ? s : "";
}

// The running row of the recorder named `name`, as the state lists it (null if none).
uint64_t running_pid(const std::string& name, std::string* trig_state, uint64_t* event) {
    const auto st = state();
    size_t i, n;
    yyjson_val* row;
    yyjson_arr_foreach(yyjson_obj_get(yyjson_doc_get_root(st.get()), "running"), i, n, row) {
        if (str(row, "name") != name || !yyjson_get_bool(yyjson_obj_get(row, "alive"))) continue;
        yyjson_val* t = yyjson_obj_get(row, "trigger");
        if (trig_state) *trig_state = str(t, "state");
        if (event) *event = yyjson_get_uint(yyjson_obj_get(t, "event"));
        return yyjson_get_uint(yyjson_obj_get(row, "pid"));
    }
    return 0;
}

// An event's files: the sidecars of a stream whose name starts with "PREFIX-" and ends with "-N_<stream>.json".
std::string event_sidecar(const std::string& dir, const std::string& prefix, uint32_t number, const char* stream) {
    const std::string tail = "-" + std::to_string(number) + "_" + stream + ".json";
    std::error_code ec;
    for (fs::directory_iterator it(fs_path(dir), ec), end; !ec && it != end; it.increment(ec)) {
        const std::string f = fs_text(it->path().filename());
        if (f.starts_with(prefix + "-") && f.ends_with(tail)) return path_join(dir, f);
    }
    return "";
}

// An event's stream file checked to the frame: its first index, its frames, and channel 0 = base + index throughout.
void check_event_stream(const char* label, const std::string& sidecar, int64_t first, int64_t frames, double base) {
    const auto doc = rec_read_json(sidecar);
    yyjson_val* s = yyjson_doc_get_root(doc.get());
    std::printf("  %s: %s\n", label, sidecar.empty() ? "(no sidecar)" : path_name(sidecar).c_str());
    check((std::string(label) + ": the sidecar's first index").c_str(),
          static_cast<double>(yyjson_get_sint(yyjson_obj_get(s, "first_index"))), static_cast<double>(first), 0);
    check((std::string(label) + ": frames").c_str(), static_cast<double>(yyjson_get_uint(yyjson_obj_get(s, "frames"))),
          static_cast<double>(frames), 0);
    check((std::string(label) + ": frames missed").c_str(),
          static_cast<double>(yyjson_get_uint(yyjson_obj_get(s, "frames_missed"))), 0, 0);
    std::string raw;
    const std::string samples = sidecar.size() > 5 ? sidecar.substr(0, sidecar.size() - 5) + ".f32" : "";
    read_file(samples, &raw);
    const size_t n = raw.size() / 8;
    int64_t wrong = 0;
    for (size_t k = 0; k < n; ++k) {
        float v;
        std::memcpy(&v, raw.data() + 8 * k, 4);
        if (v != static_cast<float>(base + static_cast<double>(first) + static_cast<double>(k))) ++wrong;
    }
    check((std::string(label) + ": samples in the file").c_str(), static_cast<double>(n), static_cast<double>(frames), 0);
    check((std::string(label) + ": samples not equal to base + their index").c_str(), static_cast<double>(wrong), 0, 0);
}
}  // namespace

int main() {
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
    std::printf("checks of recording on a trigger (recording.md, Section 7)\n");
    check_join();
    check_arming();

    const auto nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    const auto temp = fs::temp_directory_path() / ("scm-rec-trigger-check-" + std::to_string(nonce));
    std::error_code ec;
    fs::create_directory(temp, ec);
    const std::string dir = fs_text(temp / "events");
    fs::create_directory(fs_path(dir), ec);
#ifdef _WIN32
    _wputenv_s(L"LOCALAPPDATA", temp.c_str());
#else
    setenv("XDG_RUNTIME_DIR", temp.c_str(), 1);
#endif
    StandIn engine;
    g_engine = &engine;
    std::printf("the chain: gateway, recorder, stand-in engine (1000 frames a second)\n");
    if (!engine.init(name_prefix() + "-rtc-" + std::to_string(own_process_id()))) {
        check("stand-in engine created (needs the engine's directory free: no engine running)", 0, 1, 0);
        fs::remove_all(temp, ec);
        std::printf("%d checks, %d failed\n", checks, failures);
        return 1;
    }
    gw_init(30);
    gw_set_command_hook(command_hook);
    gw_lock();
    G->have_state = true;
    G->state = engine.state;
    G->stream = stream_open(engine.input.map.shm.name);
    store_default("scope", "scope");
    jset_num(G->store.doc, store_obj(&G->store, "scope"), "level", 0.25);
    gw_unlock();
    for (int i = 0; i < 300; ++i) engine.publish();  // 3 s of frames in the ring at once

    // The panel's trigger follows the scope's until it is set (Section 7.9).
    {
        const auto st = state();
        yyjson_val* cfg = yyjson_obj_get(yyjson_doc_get_root(st.get()), "settings");
        check("trigger: not the panel's own yet (trigger_own false)", yyjson_get_bool(yyjson_obj_get(cfg, "trigger_own")), 0, 0);
        check("trigger: the scope's level, 0.25", yyjson_get_num(yyjson_obj_get(yyjson_obj_get(cfg, "trigger"), "level")),
              0.25, 0);
    }
    message("{\"trigger\":{\"level\":0.3,\"hysteresis\":0.01}}");
    gw_lock();
    jset_num(G->store.doc, store_obj(&G->store, "scope"), "level", 0.4);  // the scope changes afterwards
    gw_unlock();
    {
        const auto st = state();
        yyjson_val* cfg = yyjson_obj_get(yyjson_doc_get_root(st.get()), "settings");
        yyjson_val* t = yyjson_obj_get(cfg, "trigger");
        check("trigger: set once, the panel's own (trigger_own true)", yyjson_get_bool(yyjson_obj_get(cfg, "trigger_own")), 1, 0);
        check("trigger: its level 0.3, the scope's change to 0.4 not taken", yyjson_get_num(yyjson_obj_get(t, "level")), 0.3, 0);
        check("trigger: its other fields from the scope's (type edge)", str(t, "type") == "edge" ? 1 : 0, 1, 0);
        check("trigger: hysteresis 0.01", yyjson_get_num(yyjson_obj_get(t, "hysteresis")), 0.01, 0);
    }

    auto* jd = yyjson_mut_doc_new(nullptr);
    const std::string qdir = json_text(jd, yyjson_mut_strcpy(jd, dir.c_str()));
    yyjson_mut_doc_free(jd);
    message("{\"streams\":\"input,output\",\"pre\":0.2,\"post\":0.5,\"export\":\"none\",\"dir\":" + qdir + "}");
    {
        const auto st = state();
        yyjson_val* est = yyjson_obj_get(yyjson_doc_get_root(st.get()), "estimate");
        // two streams of 2 channels at 1000 Hz: 2 x (8000 + 3200) B/s, for 0.2 + 0.5 s
        check("estimate: one event's least size, R (T_pre + T_post)", yyjson_get_num(yyjson_obj_get(est, "event_bytes")),
              22400 * 0.7, 1e-6);
    }
    double slowest_publish = 0, slowest_tick = 0, slowest_ready = 0;  // the pump's longest steps (s), for a failure
    const auto pump_until = [&](const auto& ready, double seconds) {
        const auto end = std::chrono::steady_clock::now() + std::chrono::duration<double>(seconds);
        auto next = std::chrono::steady_clock::now();
        while (std::chrono::steady_clock::now() < end) {
            double t0 = mono_seconds();
            engine.publish();
            double t1 = mono_seconds();
            gw_lock();
            record_tick(mono_seconds());
            gw_unlock();
            double t2 = mono_seconds();
            const bool done = ready();
            double t3 = mono_seconds();
            slowest_publish = std::max(slowest_publish, t1 - t0);
            slowest_tick = std::max(slowest_tick, t2 - t1);
            slowest_ready = std::max(slowest_ready, t3 - t2);
            if (done) return true;
            next += 10ms;  // 10 frames every 10 ms: 1000 frames a second
            std::this_thread::sleep_until(next);
        }
        return false;
    };

    // ---- armed repeatedly: two events, a disarm during the second ----
    message("{\"action\":\"arm\",\"mode\":\"repeat\",\"name\":\"chk\"}");
    uint64_t pid = 0;
    std::string trig_state;
    check("repeat: the armed recorder registers", pump_until([&] { return (pid = running_pid("chk", &trig_state, nullptr)) != 0; }, 8) ? 1 : 0, 1, 0);
    if (pid == 0) {  // why: the gateway's reply and the recorder's log
        std::printf("  (the gateway said: %s; commands so far: %s; the pump's slowest publish %.3f s, tick %.3f s, "
                    "state %.3f s)\n", str(yyjson_doc_get_root(state().get()), "message").c_str(), g_commands.c_str(),
                    slowest_publish, slowest_tick, slowest_ready);
        std::error_code lec;
        for (fs::directory_iterator it(fs_path(dir), lec), end; !lec && it != end; it.increment(lec)) {
            const std::string f = fs_text(it->path().filename());
            std::string text;
            if (f.ends_with(".log") && read_file(path_join(dir, f), &text)) std::printf("  (%s:\n%s)\n", f.c_str(), text.c_str());
        }
    }
    check("repeat: command 83 sent once before it started", static_cast<double>(engine.sets), 1, 0);
    check("repeat: with the panel's level, 0.3", engine.level, 0.3, 0);
    check("repeat: and channel 0", static_cast<double>(engine.channel), 0, 0);
    check("repeat: its state armed", trig_state == "armed" ? 1 : 0, 1, 0);
    message("{\"action\":\"arm\",\"mode\":\"once\",\"name\":\"second\"}");
    {
        const auto st = state();
        const std::string said = str(yyjson_doc_get_root(st.get()), "message");
        std::printf("  (a second arming: %s)\n", said.c_str());
        check("a second arming while one is armed is refused", said.find("is armed already") != std::string::npos ? 1 : 0,
              1, 0);
    }
    // the triggers: A and B 300 frames apart (one event), C 800 after B (a second), D 200 after C (joins it), E long
    // after D's end (no event: disarmed by then)
    double A, B, C, D, E;
    {
        std::lock_guard<std::mutex> lock(engine.mu);
        const double w = static_cast<double>(ring_write_count(&engine.input.views.ring));
        A = w + 300.5;
        B = A + 300;
        C = B + 800.25;
        D = C + 200;
        E = D + 3000;
        engine.planned = {A, B, C, D, E};
    }
    uint64_t event = 0;
    check("repeat: the second event starts", pump_until([&] {
        running_pid("chk", nullptr, &event);
        return event >= 2;
    }, 8) ? 1 : 0, 1, 0);
    message("{\"action\":\"disarm\",\"pid\":" + std::to_string(pid) + "}");
    check("repeat: the recorder ends after its second event", pump_until([&] { return !process_alive(static_cast<int64_t>(pid)); }, 10) ? 1 : 0, 1, 0);
    check("repeat: the engine's trigger switched off afterwards", pump_until([&] { return engine.offs >= 1; }, 3) ? 1 : 0, 1, 0);
    check("repeat: the off names the setting the gateway made (generation 1), so a newer one would stay",
          static_cast<double>(engine.off_named), 1, 0);
    {
        const int64_t a0 = static_cast<int64_t>(std::floor(A)) - 200, a1 = static_cast<int64_t>(std::floor(B)) + 500;
        const int64_t c0 = static_cast<int64_t>(std::floor(C)) - 200, c1 = static_cast<int64_t>(std::floor(D)) + 500;
        check_event_stream("event 1, input", event_sidecar(dir, "chk", 1, "input"), a0, a1 - a0, 0);
        check_event_stream("event 1, output (37 frames earlier by the time stamps)", event_sidecar(dir, "chk", 1, "output"),
                           a0 - 37, a1 - a0, 100000);
        check_event_stream("event 2, input", event_sidecar(dir, "chk", 2, "input"), c0, c1 - c0, 0);
        check_event_stream("event 2, output", event_sidecar(dir, "chk", 2, "output"), c0 - 37, c1 - c0, 100000);
        check("no third event (E came after the disarm)", event_sidecar(dir, "chk", 3, "input").empty() ? 1 : 0, 1, 0);
        const auto doc = rec_read_json(event_sidecar(dir, "chk", 2, "input"));
        yyjson_val* s = yyjson_doc_get_root(doc.get());
        yyjson_val* t = yyjson_obj_get(s, "trigger");
        check("event 2's sidecar: ended complete", str(s, "ended") == "complete" ? 1 : 0, 1, 0);
        check("event 2's sidecar: its number", static_cast<double>(yyjson_get_uint(yyjson_obj_get(t, "event"))), 2, 0);
        check("event 2's sidecar: first trigger C", yyjson_get_num(yyjson_obj_get(t, "first_trigger")), C, 0);
        check("event 2's sidecar: last trigger D", yyjson_get_num(yyjson_obj_get(t, "last_trigger")), D, 0);
        check("event 2's sidecar: input end floor(D) + 500", static_cast<double>(yyjson_get_sint(yyjson_obj_get(t, "input_end_index"))),
              static_cast<double>(c1), 0);
        check("event 2's sidecar: two bursts", static_cast<double>(yyjson_get_uint(yyjson_obj_get(t, "bursts_total"))), 2, 0);
        check("event 2's sidecar: the time before the trigger got, 0.2 s",
              yyjson_get_num(yyjson_obj_get(t, "pre_seconds_got")), 0.2, 1e-12);
        check("event 2's sidecar: the trigger's level from the slot", yyjson_get_num(yyjson_obj_get(yyjson_obj_get(t, "setting"), "level")),
              0.3, 0);
        const auto out = rec_read_json(event_sidecar(dir, "chk", 2, "output"));
        check("event 2's output: placed by the time stamps",
              str(yyjson_obj_get(yyjson_doc_get_root(out.get()), "trigger"), "output_aligned_by") == "time stamps" ? 1 : 0, 1, 0);
        const auto st = rec_read_json(path_join(dir, "chk.status.json"));
        yyjson_val* tr = yyjson_obj_get(yyjson_doc_get_root(st.get()), "trigger");
        std::printf("  (final status: %s, %llu events)\n", str(tr, "ended").c_str(),
                    static_cast<unsigned long long>(yyjson_get_uint(yyjson_obj_get(tr, "events"))));
        check("final status: ended disarmed", str(tr, "ended") == "disarmed" ? 1 : 0, 1, 0);
        check("final status: 2 events, both named", static_cast<double>(yyjson_get_uint(yyjson_obj_get(tr, "events")) * 10 +
              yyjson_arr_size(yyjson_obj_get(tr, "finished"))), 22, 0);
    }

    // ---- armed once: one event, then the recorder ends ----
    message("{\"action\":\"arm\",\"mode\":\"once\",\"name\":\"one\",\"streams\":\"input\"}");
    pid = 0;
    check("once: the armed recorder registers", pump_until([&] { return (pid = running_pid("one", nullptr, nullptr)) != 0; }, 8) ? 1 : 0, 1, 0);
    double F, G2;
    {
        std::lock_guard<std::mutex> lock(engine.mu);
        const double w = static_cast<double>(ring_write_count(&engine.input.views.ring));
        F = w + 200.75;
        G2 = F + 900;  // after F's end: would be a second event
        engine.planned = {F, G2};
    }
    check("once: the recorder ends after one event", pump_until([&] { return !process_alive(static_cast<int64_t>(pid)); }, 10) ? 1 : 0, 1, 0);
    {
        const int64_t f0 = static_cast<int64_t>(std::floor(F)) - 200, f1 = static_cast<int64_t>(std::floor(F)) + 500;
        check_event_stream("once: event 1, input", event_sidecar(dir, "one", 1, "input"), f0, f1 - f0, 0);
        check("once: no second event", event_sidecar(dir, "one", 2, "input").empty() ? 1 : 0, 1, 0);
        const auto st = rec_read_json(path_join(dir, "one.status.json"));
        check("once: ended complete", str(yyjson_obj_get(yyjson_doc_get_root(st.get()), "trigger"), "ended") == "complete" ? 1 : 0, 1, 0);
    }

    // ---- Stop during an event: it ends there, and the recorder with it (5 s after the trigger, so that the Stop,
    // sent once the state shows the event, comes within it) ----
    message("{\"action\":\"arm\",\"mode\":\"repeat\",\"name\":\"stp\",\"post\":5}");
    pid = 0;
    check("stop: the armed recorder registers", pump_until([&] { return (pid = running_pid("stp", nullptr, nullptr)) != 0; }, 8) ? 1 : 0, 1, 0);
    {
        std::lock_guard<std::mutex> lock(engine.mu);
        engine.planned = {static_cast<double>(ring_write_count(&engine.input.views.ring)) + 100.5};
    }
    event = 0;
    check("stop: its event starts", pump_until([&] {
        running_pid("stp", nullptr, &event);
        return event >= 1;
    }, 8) ? 1 : 0, 1, 0);
    message("{\"action\":\"stop\",\"pid\":" + std::to_string(pid) + "}");
    check("stop: the recorder ends", pump_until([&] { return !process_alive(static_cast<int64_t>(pid)); }, 8) ? 1 : 0, 1, 0);
    {
        const auto doc = rec_read_json(event_sidecar(dir, "stp", 1, "input"));
        yyjson_val* s = yyjson_doc_get_root(doc.get());
        const auto st = rec_read_json(path_join(dir, "stp.status.json"));
        std::printf("  (the event %s, %llu frames)\n", str(s, "ended").c_str(),
                    static_cast<unsigned long long>(yyjson_get_uint(yyjson_obj_get(s, "frames"))));
        check("stop: the event ended stopped", str(s, "ended") == "stopped" ? 1 : 0, 1, 0);
        check("stop: its trigger state stopped", str(yyjson_obj_get(s, "trigger"), "state") == "stopped" ? 1 : 0, 1, 0);
        check("stop: the recorder ended stopped",
              str(yyjson_obj_get(yyjson_doc_get_root(st.get()), "trigger"), "ended") == "stopped" ? 1 : 0, 1, 0);
    }
    gw_set_command_hook(nullptr);
    stream_close(G->stream);
    G->stream = nullptr;
    fs::remove_all(temp, ec);
    std::printf("%d checks, %d failed\n", checks, failures);
    std::printf("%s\n", failures ? "SOME CHECKS FAILED" : "all checks passed");
    return failures != 0;
}
