"""The gateway's part of recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6): the record
trigger's command 83 beside the scope's (main_page.h/.cpp, main_record_trigger_command); and in record.cpp the panel's
own trigger (following the scope's until the user sets it), the time after the trigger, the actions arm (once or
repeat) and disarm, the free space for one event before arming, one armed recorder at a time, the engine's trigger
switched off when no armed recorder is left, the recorder's trigger line in the running list, and every event
exported when an armed recorder ends. Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")

edit("gateway/src/main_page.h", [
("""MainCmd main_scope_command(yyjson_mut_val* scope_cfg, const char* mode);""",
"""MainCmd main_scope_command(yyjson_mut_val* scope_cfg, const char* mode);
// The recording trigger's command 83 (recording.md, Section 7; command_ring.h): the trigger of a record panel's
// settings (the scope's fields: type, channel, slope, level, hysteresis, low, high, window_when, pulse_condition,
// pulse_negative, width_min, width_max, gen_tone, gen_phase_deg) packed as command 30 packs the scope's, without a mode,
// args[0] 0 for the engine's own 10 ms between records.
MainCmd main_record_trigger_command(yyjson_mut_val* trigger_cfg);"""),
])
edit("gateway/src/main_page.cpp", [
("""std::string main_scope_mode(yyjson_mut_val* c, const std::string& scope_state) {""",
"""MainCmd main_record_trigger_command(yyjson_mut_val* c) {
    MainCmd cmd = main_scope_command(c, "auto");  // auto is mode 0: the code carries no mode
    cmd.code = CMD_REC_TRIGGER_SET;
    cmd.args[0] = 0.0;  // the engine's own 10 ms between records
    cmd.args[1] = cmd.args[4] = cmd.args[5] = 0.0;  // the scope's position, holdoff and auto timeout: not used
    cmd.iargs[2] = 0;  // the scope's points: not used
    return cmd;
}

std::string main_scope_mode(yyjson_mut_val* c, const std::string& scope_state) {"""),
])

edit("gateway/src/record.cpp", [
('#include "gw.h"\n#include "modules.h"\n', '#include "gw.h"\n#include "main_page.h"\n#include "modules.h"\n'),
("""struct Settings {
    std::string streams = "input", dir, format = "none";
    double pre = 0;
    std::optional<double> seconds, limit;
};""",
"""struct Settings {
    std::string streams = "input", dir, format = "none";
    double pre = 0;
    std::optional<double> seconds, limit;
    double post = 10;  // recording on a trigger: the time after the last trigger (s; recording.md, Section 7)
};

// The record panel's own trigger (recording.md, Section 7.9): the scope's fields, in the store's "record_trigger"; until
// the user sets one of them it follows the scope's, which the panel thus takes when it first loads.
constexpr const char* kTriggerFields[] = {"type", "channel", "slope", "level", "hysteresis", "low", "high", "window_when",
                                          "pulse_condition", "pulse_negative", "width_min", "width_max", "gen_tone",
                                          "gen_phase_deg"};
bool g_trigger_own = false;"""),
("""struct Job {
    std::string name, folder, format;
    int page;  // the page whose request started the recording: its exports' replies answer that page (reply.h)
};""",
"""struct Job {
    std::string name, folder, format;
    int page;  // the page whose request started the recording: its exports' replies answer that page (reply.h)
    std::string mode = "";  // recording on a trigger: "once" or "repeat" (the name is then the events' prefix)
};"""),
("""bool g_scanning = false;
""",
"""bool g_scanning = false;
std::set<uint32_t> g_armed;  // armed recorders (their processes), while the engine's recording trigger is set for them
bool g_trigger_set = false;  // the gateway set the engine's recording trigger and has not switched it off
"""),
# the panel's trigger and its validation
("""void say(const std::string& text, bool error = false) {""",
"""// The record panel's trigger as it stands: its own once set, else the scope's (recording.md, Section 7.9).
yyjson_mut_val* trigger_settings(yyjson_mut_doc* d) {
    yyjson_mut_val* own = store_obj(&G->store, "record_trigger");
    yyjson_mut_val* scope = store_obj(&G->store, "scope");
    yyjson_mut_val* out = yyjson_mut_obj(d);
    for (const char* key : kTriggerFields) {
        yyjson_mut_val* v = g_trigger_own ? jget(own, key) : jget(scope, key);
        if (v == nullptr) v = jget(scope, key);
        if (v != nullptr) jset_val(d, out, key, jcopy(d, v));
    }
    return out;
}

void say(const std::string& text, bool error = false) {"""),
# start_process: the armed recorder's arguments, its log, no name check and no file-size check of a length
("""uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {
    // A recording with a length or a size limit whose file would pass the folder's file-size limit is not started
    // (the user's choice); one without stops there with a write error, which the Record panel says beforehand.
    if (est.seconds) {""",
"""uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {
    const bool armed = !job.mode.empty();
    // A recording with a length or a size limit whose file would pass the folder's file-size limit is not started
    // (the user's choice); one without stops there with a write error, which the Record panel says beforehand.
    if (est.seconds && !armed) {"""),
("""    for (const auto* stream : kStreams) {
        for (const auto* ext : {".f32", ".blocks", ".json", ".wav", ".h5"}) {
            if (path_exists(path_join(job.folder, job.name + "_" + stream + ext))) {""",
"""    for (const auto* stream : kStreams) {
        for (const auto* ext : {".f32", ".blocks", ".json", ".wav", ".h5"}) {
            if (!armed && path_exists(path_join(job.folder, job.name + "_" + stream + ext))) {"""),
("""    if (cfg.limit && !est.bytes_per_s) {
        *error = "A size limit needs the rate of every stream chosen, and one of them is not open in the engine.";
        return 0;
    }
    const auto free = free_space(job.folder);
    if (free && est.bytes_per_s && est.seconds) {""",
"""    if (cfg.limit && !est.bytes_per_s && !armed) {
        *error = "A size limit needs the rate of every stream chosen, and one of them is not open in the engine.";
        return 0;
    }
    const auto free = free_space(job.folder);
    // armed: one event's least size, R (T_pre + T_post), must fit (recording.md, Section 7.9)
    if (armed && free && est.bytes_per_s) {
        const double need = *est.bytes_per_s * (cfg.pre + cfg.post) * (cfg.format == "none" ? 1 : 2);
        if (need > static_cast<double>(*free)) {
            char text[220];
            std::snprintf(text, sizeof(text), "One event of %s s before and %s s after its trigger would need about "
                          "%.2f GB%s, and the folder's disk has %.2f GB free.", py_format_g(cfg.pre, 6).c_str(),
                          py_format_g(cfg.post, 6).c_str(), need / kGB, cfg.format == "none" ? "" : " with its export",
                          static_cast<double>(*free) / kGB);
            *error = std::string(text) + " Choose shorter times or another folder.";
            return 0;
        }
    }
    if (free && est.bytes_per_s && est.seconds && !armed) {"""),
# the log's name: the recording's, or for an armed recorder the prefix and the time it was armed
("""    module.resize(n);
    const auto executable = fs::path(module).parent_path() / L"recorder.exe";
    const auto log_path = fs_path(path_join(job.folder, job.name + ".log"));""",
"""    module.resize(n);
    const auto executable = fs::path(module).parent_path() / L"recorder.exe";
    const auto log_path = fs_path(path_join(job.folder, log_name(job)));"""),
("""    std::wstring command = quote(executable.native());
    // Use name=value for strings so a path or recording name beginning with a hyphen stays a value.
    for (const auto& arg : {"--streams=" + cfg.streams, "--dir=" + job.folder, "--name=" + job.name})
        command += L" " + quote(fs_path(arg).native());
    command += L" --pre";
    command += L" " + quote(fs_path(py_format_g(cfg.pre, 6)).native());
    if (est.seconds) command += L" --seconds " + quote(fs_path(py_format_g(*est.seconds, 6)).native());""",
"""    std::wstring command = quote(executable.native());
    // Use name=value for strings so a path or recording name beginning with a hyphen stays a value.
    for (const auto& arg : {"--streams=" + cfg.streams, "--dir=" + job.folder, "--name=" + job.name})
        command += L" " + quote(fs_path(arg).native());
    command += L" --pre";
    command += L" " + quote(fs_path(py_format_g(cfg.pre, 6)).native());
    if (armed) {
        command += L" " + quote(fs_path("--trigger=" + job.mode).native());
        command += L" --post " + quote(fs_path(py_format_g(cfg.post, 6)).native());
    } else if (est.seconds) {
        command += L" --seconds " + quote(fs_path(py_format_g(*est.seconds, 6)).native());
    }"""),
("""    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, job.name + ".log"));""",
"""    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, log_name(job)));"""),
("""    std::vector<std::string> args = {executable.string(), "--streams=" + cfg.streams, "--dir=" + job.folder,
                                     "--name=" + job.name, "--pre", py_format_g(cfg.pre, 6)};
    if (est.seconds) {
        args.push_back("--seconds");
        args.push_back(py_format_g(*est.seconds, 6));
    }""",
"""    std::vector<std::string> args = {executable.string(), "--streams=" + cfg.streams, "--dir=" + job.folder,
                                     "--name=" + job.name, "--pre", py_format_g(cfg.pre, 6)};
    if (armed) {
        args.push_back("--trigger=" + job.mode);
        args.push_back("--post");
        args.push_back(py_format_g(cfg.post, 6));
    } else if (est.seconds) {
        args.push_back("--seconds");
        args.push_back(py_format_g(*est.seconds, 6));
    }"""),
("""uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {""",
"""// The recorder's log in the folder: NAME.log, or for an armed recorder PREFIX-armed-YYYYMMDD-HHMMSS.log (its events
// have names of their own).
std::string log_name(const Job& job) {
    return job.mode.empty() ? job.name + ".log" : job.name + "-armed-" + local_time_text("%Y%m%d-%H%M%S") + ".log";
}

uint32_t start_process(const Job& job, const Settings& cfg, const Estimate& est, void** process, std::string* error) {"""),
# log_tail reads the job's log: for an armed recorder, its own
("""std::string log_tail(const Job& job) {
    std::ifstream in(fs_path(path_join(job.folder, job.name + ".log")), std::ios::binary | std::ios::ate);""",
"""std::string log_tail(const Job& job, const std::string& log) {
    std::ifstream in(fs_path(path_join(job.folder, log)), std::ios::binary | std::ios::ate);"""),
# start_recording: spawn shared with arming
("""void start_recording(std::string name) {
    if (name.empty()) name = local_time_text("rec-%Y%m%d-%H%M%S");
    if (!rec_valid_name(name)) {
        say("A name may hold letters, digits, dots, hyphens and underscores only.", true);
        return;
    }
    if (!g_starting.insert(name).second) {
        say("A recording named " + name + " is already starting.", true);
        return;
    }
    const Settings cfg = g_settings;
    const Estimate est = estimate(cfg);
    const Job job{name, cfg.dir, cfg.format, gw_origin()};
    gw_spawn([job, cfg, est] {
        gw_unlock();
        std::string error;
        void* process = nullptr;
        const uint32_t pid = start_process(job, cfg, est, &process, &error);
        gw_lock();
        if (!pid) {
            g_starting.erase(job.name);
            say(error, true);
            return;
        }""",
"""// Start a recorder now, or armed on a trigger (mode "once" or "repeat"; recording.md, Section 7): an armed recorder
// starts only after the engine has taken the panel's trigger (command 83), and one at a time, since the engine has one
// recording trigger.
void start_recording(std::string name, const std::string& mode = "") {
    if (name.empty()) name = mode.empty() ? local_time_text("rec-%Y%m%d-%H%M%S") : "rec";
    if (!rec_valid_name(name)) {
        say("A name may hold letters, digits, dots, hyphens and underscores only.", true);
        return;
    }
    if (!mode.empty()) {
        for (uint32_t pid : g_armed)
            if (process_alive(pid)) {
                say("Recorder " + std::to_string(pid) + " is armed already; disarm or stop it first.", true);
                return;
            }
    }
    if (!g_starting.insert(name).second) {
        say("A recording named " + name + " is already starting.", true);
        return;
    }
    const Settings cfg = g_settings;
    const Estimate est = estimate(cfg);
    Job job{name, cfg.dir, cfg.format, gw_origin()};
    job.mode = mode;
    yyjson_mut_doc* td = yyjson_mut_doc_new(nullptr);
    const MainCmd trig = main_record_trigger_command(trigger_settings(td));
    yyjson_mut_doc_free(td);
    gw_spawn([job, cfg, est, trig] {
        if (!job.mode.empty()) {  // the engine's recording trigger first (the lock released while it waits)
            const CmdResult r = gw_cmd_v(trig.code, 0, trig.args, trig.iargs, "", 2.0);
            if (!cmd_ok(&r)) {
                g_starting.erase(job.name);
                say("The recording trigger was not set: " + gw_said(r), true);
                return;
            }
            g_trigger_set = true;
        }
        gw_unlock();
        std::string error;
        void* process = nullptr;
        const uint32_t pid = start_process(job, cfg, est, &process, &error);
        gw_lock();
        if (!pid) {
            g_starting.erase(job.name);
            say(error, true);
            return;
        }
        if (!job.mode.empty()) g_armed.insert(pid);"""),
("""        const std::string why = registered ? "" : log_tail(job);""",
"""        const std::string why = registered ? "" : log_tail(job, log_name_of(job, pid));"""),
("""        if (registered) say("Recording " + label + " to " + job.folder + ".");""",
"""        if (registered && !job.mode.empty())
            say("Armed " + label + (job.mode == "once" ? " for one event" : " repeatedly") + " in " + job.folder + ".");
        else if (registered) say("Recording " + label + " to " + job.folder + ".");"""),
# record_handle: post, trigger, arm, disarm
("""    g_settings.pre = std::clamp(mnum(m, "pre", g_settings.pre), 0.0, 3600.0);""",
"""    g_settings.pre = std::clamp(mnum(m, "pre", g_settings.pre), 0.0, 3600.0);
    if (mhas(m, "post")) {  // the time after the last trigger (recording.md, Section 7)
        const double v = mnum(m, "post", g_settings.post);
        if (v > 0) g_settings.post = std::min(v, 86400.0);
    }
    if (yyjson_is_obj(mget(m, "trigger"))) {  // the panel's own trigger, from now on apart from the scope's
        yyjson_mut_val* own = store_obj(&G->store, "record_trigger");
        if (!g_trigger_own) {  // it starts from the scope's, the fields the page sends replacing them
            yyjson_mut_doc* td = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* now = trigger_settings(td);
            for (const char* key : kTriggerFields)
                if (yyjson_mut_val* v = jget(now, key)) jset_val(SD(), own, key, jcopy(SD(), v));
            yyjson_mut_doc_free(td);
        }
        std::vector<std::string> refused;
        jmerge_typed(SD(), own, mget(m, "trigger"), &refused);
        g_trigger_own = true;
    }"""),
("""    if (action == "start") start_recording(trim(mstr(m, "name", "")));
    else if (action == "stop" || action == "forget") {""",
"""    if (action == "arm" && folder_refused) return true;
    if (action == "start") start_recording(trim(mstr(m, "name", "")));
    else if (action == "arm") {
        const auto mode = mstr(m, "mode", "once");
        if (mode != "once" && mode != "repeat") say("Arm once or repeatedly.", true);
        else start_recording(trim(mstr(m, "name", "")), mode);
    } else if (action == "disarm") {
        int64_t pid = 0;
        std::string why;
        if (!py_int_of(mget(m, "pid"), &pid) || pid <= 0 || pid > UINT32_MAX) say("The recorder process ID is invalid.", true);
        else if (rec_disarm(pid, &why)) say("Asked recorder " + std::to_string(pid) + " to disarm.");
        else say("No armed recorder with process " + std::to_string(pid) + ": " + why + ".", true);
    } else if (action == "stop" || action == "forget") {"""),
# the trigger's line in the running list
("""            auto* item = jcopy_imm(d, s);
            duration(d, item, yyjson_obj_get(s, "frames"), yyjson_get_num(yyjson_obj_get(side, "sample_rate")));
            yyjson_mut_arr_append(streams, item);
        }
    }""",
"""            auto* item = jcopy_imm(d, s);
            duration(d, item, yyjson_obj_get(s, "frames"), yyjson_get_num(yyjson_obj_get(side, "sample_rate")));
            yyjson_mut_arr_append(streams, item);
        }
        // an armed recorder's state, event and bar (interfaces.md, Section 15.6)
        if (yyjson_val* trig = yyjson_obj_get(src, "trigger"); yyjson_is_obj(trig)) jset_val(d, row, "trigger", jcopy_imm(d, trig));
    }"""),
# the exports of an armed recorder: every event of its final status
("""        for (const auto& [pid, job] : watched) {
            if (process_alive(pid) || path_is_file(path_join(recorder_registry(), std::to_string(pid) + ".json"))) continue;
            auto& sides = due[pid];
            for (const auto* stream : kStreams) {
                auto file = job.name + "_" + stream + ".json";
                const auto side = rec_read_json(path_join(job.folder, file));
                if (str(yyjson_doc_get_root(side.get()), "phase") == "ended") sides.push_back(std::move(file));
            }
        }""",
"""        for (const auto& [pid, job] : watched) {
            if (process_alive(pid) || path_is_file(path_join(recorder_registry(), std::to_string(pid) + ".json"))) continue;
            auto& sides = due[pid];
            std::vector<std::string> names = {job.name};
            if (!job.mode.empty()) {  // armed: its events, from its last status beside them (recording.md, Section 7)
                names.clear();
                const auto st = rec_read_json(path_join(job.folder, job.name + ".status.json"));
                yyjson_val* fin = yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(st.get()), "trigger"), "finished");
                size_t i, n;
                yyjson_val* v;
                yyjson_arr_foreach(fin, i, n, v) if (yyjson_is_str(v) && rec_valid_name(yyjson_get_str(v)))
                    names.push_back(yyjson_get_str(v));
            }
            for (const auto& name : names)
                for (const auto* stream : kStreams) {
                    auto file = name + "_" + stream + ".json";
                    const auto side = rec_read_json(path_join(job.folder, file));
                    if (str(yyjson_doc_get_root(side.get()), "phase") == "ended") sides.push_back(std::move(file));
                }
        }
        // the engine's recording trigger off once no armed recorder is left (recording.md, Section 7)
        std::vector<uint32_t> gone;
        for (uint32_t pid : armed)
            if (!process_alive(pid)) gone.push_back(pid);"""),
("""    const auto folder = g_settings.dir;
    const auto watched = g_exports;
    gw_spawn([folder, watched] {""",
"""    const auto folder = g_settings.dir;
    const auto watched = g_exports;
    const auto armed = g_armed;
    gw_spawn([folder, watched, armed] {"""),
("""        g_scanning = false;
        if (changed) G->state_dirty = true;
    });""",
"""        for (uint32_t pid : gone) g_armed.erase(pid);
        if (g_armed.empty() && g_trigger_set && g_starting.empty()) {
            g_trigger_set = false;
            gw_cmd(CMD_REC_TRIGGER_OFF);  // the lock released while it waits
        }
        g_scanning = false;
        if (changed) G->state_dirty = true;
    });"""),
# state: the settings of a recording on a trigger
("""    number(d, cfg, "limit_gb", g_settings.limit);""",
"""    number(d, cfg, "limit_gb", g_settings.limit);
    jset_num(d, cfg, "post", g_settings.post);
    jset_val(d, cfg, "trigger", trigger_settings(d));
    jset_bool(d, cfg, "trigger_own", g_trigger_own);"""),
("""    number(d, est, "bytes", e.bytes_per_s && e.seconds ? std::optional(*e.bytes_per_s * *e.seconds) : std::nullopt);""",
"""    number(d, est, "bytes", e.bytes_per_s && e.seconds ? std::optional(*e.bytes_per_s * *e.seconds) : std::nullopt);
    // one event of a recording on a trigger at its least, T_pre + T_post (recording.md, Section 7.9)
    number(d, est, "event_bytes", e.bytes_per_s ? std::optional(*e.bytes_per_s * (g_settings.pre + g_settings.post))
                                                : std::nullopt);"""),
])
print("ok")
