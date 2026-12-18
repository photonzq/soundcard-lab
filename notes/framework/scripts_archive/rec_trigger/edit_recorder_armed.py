"""recorder_main.cpp: the armed mode (recording.md, Section 7; interfaces.md, Section 15.6): --trigger once|repeat,
--post S and --disarm PID, the armed loop (armed_code.cpp beside this script, inserted before record_main), and the
fixes found reading it (an event's end fixed once it is finished, the 32-bit event number checked at the start, the
status without a trigger stream). Arguments: the repository root and armed_code.cpp."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
code = Path(sys.argv[2]).read_text(encoding="utf-8")
p = root / "gateway/recorder/recorder_main.cpp"
s = p.read_text(encoding="utf-8")
def rep(a, b, text=None):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)

# fixes to the drafted code before it goes in
def fix(a, b):
    global code
    assert code.count(a) == 1, a[:80]
    code = code.replace(a, b)
fix("""static void events_finish(Armed* a, const char* how) {
    for (ArmedEvent* e : a->events) {
        if (!e->closed) e->end = write_count(a->trig);
        for (StreamRecorder* r : e->recs) {
            rec_set_trigger_info(r, event_json(*a, *e, how));
            rec_poll(r);
            rec_finish(r, how);
        }
    }
}""",
"""static void events_finish(Armed* a, const char* how) {
    for (ArmedEvent* e : a->events) {
        bool running = false;
        for (StreamRecorder* r : e->recs) running = running || !rec_ended(r);
        if (!running) continue;
        if (!e->closed) {  // its end: now, or its own end if that came first; fixed from here on
            e->end = std::min(e->end, write_count(a->trig));
            e->closed = true;
        }
        for (StreamRecorder* r : e->recs) {
            if (rec_ended(r)) continue;
            rec_set_trigger_info(r, event_json(*a, *e, how));
            rec_poll(r);
            rec_finish(r, how);
        }
    }
}""")
fix("""    auto* e = new ArmedEvent();
    e->number = static_cast<uint32_t>(a->j.events);""",
"""    auto* e = new ArmedEvent();
    e->number = static_cast<uint32_t>(a->j.events);
    if (a->j.events >= UINT32_MAX) a->j.armed = false;  // the event number is 32 bits (Section 7.9): the last one""")
fix("""                a->finished.push_back(e->base);
                ++a->events_done;
                if (a->j.events == UINT32_MAX) a->j.armed = false;  // the event number is 32 bits (Section 7.9)
""",
"""                a->finished.push_back(e->base);
                ++a->events_done;
""")
fix("""    const int64_t now = write_count(a->trig);
    if (e != nullptr) {""",
"""    const int64_t now = a->trig != nullptr ? write_count(a->trig) : 0;
    if (e != nullptr) {""")
fix("""        Result first;
        if (!results_read_slot(rm, "rec_trigger", 0, &first) ||
            (std::memcpy(&a->info, first.raw_header + 152, sizeof(a->info)), a->info.on == 0)) {
            say("no recording trigger is set in the engine (the gateway sets it when it arms)");
            code = 1;
            break;
        }""",
"""        Result first;
        bool set = results_read_slot(rm, "rec_trigger", 0, &first);
        if (set) {
            std::memcpy(&a->info, first.raw_header + 152, sizeof(a->info));
            set = a->info.on != 0;
        }
        if (!set) {
            say("no recording trigger is set in the engine (the gateway sets it when it arms)");
            code = 1;
            break;
        }""")
fix("""    for (ArmedEvent* e : a->events) {
        for (StreamRecorder* r : e->recs) {
            rec_wait(r);
            if (r->has_error) code = 1;
            rec_free(r);
            delete r;
        }
        a->finished.push_back(e->base);
        delete e;
    }""",
"""    for (ArmedEvent* e : a->events) {
        for (StreamRecorder* r : e->recs) {
            rec_wait(r);
            if (r->has_error) code = 1;
            rec_free(r);
            delete r;
        }
        a->finished.push_back(e->base);
        ++a->events_done;
        delete e;
    }""")

rep('#include "recorder_core.h"\n', '#include "recorder_core.h"\n#include "trigger_events.h"\n')
rep('#include <cstring>\n#include <string>\n', '#include <cstring>\n#include <ctime>\n#include <string>\n')
rep("""//     recorder [--streams input,output] [--seconds T] [--pre S] [--dir DIR] [--name NAME]
//              [--queue-seconds Q] [--poll-ms P]
//     recorder --stop PID""",
"""//     recorder [--streams input,output] [--seconds T] [--pre S] [--dir DIR] [--name NAME]
//              [--queue-seconds Q] [--poll-ms P]
//     recorder --trigger once|repeat --post A [--pre S] [--streams ...] [--dir DIR] [--name PREFIX] ...
//     recorder --stop PID
//     recorder --disarm PID""")
rep("""// %LOCALAPPDATA%\\soundcard-recorder hold its status, so that a gateway can find it. `--export` writes a recording's
// samples as WAV (32-bit float) or, past the WAV limit, as RF64 beside them, as export.py does.""",
"""// %LOCALAPPDATA%\\soundcard-recorder hold its status, so that a gateway can find it. `--export` writes a recording's
// samples as WAV (32-bit float) or, past the WAV limit, as RF64 beside them, as export.py does.
//
// With --trigger the recorder is armed (notes/framework/recording.md, Section 7; interfaces.md, Section 15.6): it reads
// the engine's recording trigger (set by the gateway, code 83) about every poll and records each event, from S seconds
// before its first trigger (as far as the ring reaches) to A seconds after its last, into files of its own,
// PREFIX-YYYYMMDD-HHMMSS-N_<stream>.*, once or repeatedly. NAME.disarm in DIR, or `recorder --disarm PID`, starts no
// new event and lets one that runs finish; a stop ends the event that runs and the recorder.""")
rep("""static int record_main(std::vector<Option>* opts) {""", code + """static int record_main(std::vector<Option>* opts) {""")
rep("""    double seconds = 0.0, pre = 0.0, queue_seconds = 60.0, poll_ms = 30.0;
    bool has_seconds = opt(opts, "--seconds")->seen;
    if (!float_opt(opt(opts, "--seconds"), &seconds, &err) || !float_opt(opt(opts, "--pre"), &pre, &err) ||
        !float_opt(opt(opts, "--queue-seconds"), &queue_seconds, &err) ||
        !float_opt(opt(opts, "--poll-ms"), &poll_ms, &err))
        return usage_error(err);
""",
"""    double seconds = 0.0, pre = 0.0, queue_seconds = 60.0, poll_ms = 30.0, post = 0.0;
    bool has_seconds = opt(opts, "--seconds")->seen;
    if (!float_opt(opt(opts, "--seconds"), &seconds, &err) || !float_opt(opt(opts, "--pre"), &pre, &err) ||
        !float_opt(opt(opts, "--queue-seconds"), &queue_seconds, &err) ||
        !float_opt(opt(opts, "--poll-ms"), &poll_ms, &err) || !float_opt(opt(opts, "--post"), &post, &err))
        return usage_error(err);
    const bool armed = opt(opts, "--trigger")->seen;
    const std::string mode = armed ? opt(opts, "--trigger")->value : "";
    if (armed && mode != "once" && mode != "repeat")
        return usage_error("argument --trigger: invalid choice: " + py_repr_str(mode) + " (choose from 'once', 'repeat')");
    if (armed && has_seconds) return usage_error("argument --seconds: not allowed with argument --trigger");
    if (armed && !opt(opts, "--post")->seen) return usage_error("argument --trigger: needs --post");
    if (!armed && opt(opts, "--post")->seen) return usage_error("argument --post: only with argument --trigger");

    if (opt(opts, "--disarm")->seen) {  // a recorder armed on a trigger: no new event (recording.md, Section 7.6)
        int64_t pid = 0;
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_doc* sd = yyjson_mut_val_imut_copy(yyjson_mut_strcpy(md, opt(opts, "--disarm")->value.c_str()), nullptr);
        bool ok = py_int_of(yyjson_doc_get_root(sd), &pid);
        yyjson_doc_free(sd);
        yyjson_mut_doc_free(md);
        if (!ok) return usage_error("argument --disarm: invalid int value: " + py_repr_str(opt(opts, "--disarm")->value));
        if (!rec_disarm(pid, &err)) {
            say(err);
            return 1;
        }
        say("asked recorder " + std::to_string(pid) + " to disarm");
        return 0;
    }
""")
rep("""    if (name.empty()) name = local_time_text("rec-%Y%m%d-%H%M%S");""",
"""    if (name.empty()) name = armed ? "rec" : local_time_text("rec-%Y%m%d-%H%M%S");""")
rep("""        (has_seconds && (!std::isfinite(seconds) || seconds < 0))) {
        say("invalid recording name, duration, pre-roll, queue length or poll interval");""",
"""        (has_seconds && (!std::isfinite(seconds) || seconds < 0)) || (armed && (!std::isfinite(post) || post <= 0))) {
        say("invalid recording name, duration, pre-roll, time after the trigger, queue length or poll interval");""")
rep("""    path_unlink(stop_file);  // a stop file left by an earlier recording of the same name
    std::vector<Recording> recs;""",
"""    path_unlink(stop_file);  // a stop file left by an earlier recording of the same name
    if (armed) {  // recording on a trigger (recording.md, Section 7)
        const std::string disarm_file = path_join(folder, name + ".disarm");
        path_unlink(disarm_file);
        Armed a;
        a.folder = folder;
        a.name = name;
        a.mode = mode;
        a.pre = pre;
        a.post = post;
        a.queue_seconds = queue_seconds;
        const int armed_code = armed_main(eng, split_streams(streams), &a, poll_ms, stop_h, reg, stop_file, disarm_file);
        path_unlink(reg);
        path_unlink(reg + ".tmp");
        path_unlink(path_join(folder, name + ".status.json.tmp"));
        path_unlink(stop_file);
        path_unlink(disarm_file);
        engine_close(eng);
        rec_handle_close(stop_h);
        return armed_code;
    }
    std::vector<Recording> recs;""")
# the streams' list, split as record_main splits it
rep("""        std::vector<std::string> wanted;
        {
            size_t a = 0;
            while (a <= streams.size()) {
                size_t b = streams.find(',', a);
                if (b == std::string::npos) b = streams.size();
                std::string w = streams.substr(a, b - a);
                size_t x = w.find_first_not_of(" \\t\\r\\n"), y = w.find_last_not_of(" \\t\\r\\n");
                w = x == std::string::npos ? "" : w.substr(x, y - x + 1);
                if (!w.empty() && std::find(wanted.begin(), wanted.end(), w) == wanted.end()) wanted.push_back(w);
                a = b + 1;
            }
        }""",
"""        std::vector<std::string> wanted = split_streams(streams);""")
rep("""// The stream `want` names (input, output or filtered), opened, its slot in *slot; null after saying why.""",
"""// The streams of --streams: split at commas, trimmed, empty and repeated names left out.
static std::vector<std::string> split_streams(const std::string& streams) {
    std::vector<std::string> wanted;
    size_t a = 0;
    while (a <= streams.size()) {
        size_t b = streams.find(',', a);
        if (b == std::string::npos) b = streams.size();
        std::string w = streams.substr(a, b - a);
        size_t x = w.find_first_not_of(" \\t\\r\\n"), y = w.find_last_not_of(" \\t\\r\\n");
        w = x == std::string::npos ? "" : w.substr(x, y - x + 1);
        if (!w.empty() && std::find(wanted.begin(), wanted.end(), w) == wanted.end()) wanted.push_back(w);
        a = b + 1;
    }
    return wanted;
}

// The stream `want` names (input, output or filtered), opened, its slot in *slot; null after saying why.""")
rep("""    std::vector<Option> opts = {{"--streams", "", false}, {"--seconds", "", false},       {"--pre", "", false},
                                {"--dir", "", false},     {"--name", "", false},          {"--queue-seconds", "", false},
                                {"--poll-ms", "", false}, {"--stop", "", false},          {"--export", "", false},
                                {"--format", "", false},  {"--out", "", false},           {"--help", "", false}};""",
"""    std::vector<Option> opts = {{"--streams", "", false}, {"--seconds", "", false},       {"--pre", "", false},
                                {"--dir", "", false},     {"--name", "", false},          {"--queue-seconds", "", false},
                                {"--poll-ms", "", false}, {"--stop", "", false},          {"--export", "", false},
                                {"--format", "", false},  {"--out", "", false},           {"--help", "", false},
                                {"--trigger", "", false}, {"--post", "", false},          {"--disarm", "", false}};""")
rep("""                 "usage: recorder [--streams STREAMS] [--seconds SECONDS] [--pre PRE] [--dir DIR] [--name NAME]\\n"
                 "                [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS] [--stop PID]\\n\"""",
"""                 "usage: recorder [--streams STREAMS] [--seconds SECONDS] [--pre PRE] [--dir DIR] [--name NAME]\\n"
                 "                [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS] [--stop PID]\\n"
                 "       recorder --trigger {once,repeat} --post POST [--pre PRE] [--streams STREAMS] [--dir DIR]\\n"
                 "                [--name PREFIX] [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS]\\n"
                 "       recorder --disarm PID\\n\"""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
