"""Follow-ups to the recording trigger's recorder, gateway and check (recording.md, Section 7), as applied after their
first builds and runs: the join's actions carry their record (START, JOIN, MOVE, CLOSE; trigger_events.h/.cpp); the
armed recorder's log name fixed once per start (Job.log) and the store reached through G->store in record.cpp; the
gateway library builds trigger_events.cpp and rec_trigger_check depends on the recorder (CMakeLists.txt); the recorder
waits up to 2 s for the trigger's slot to show the setting and says what it read (the engine answers code 83 at once
and publishes the slot at its next poll); a recorder that ends without output is reported with its exit code; and every
member of the armed recorder's state has an initialiser (an uninitialised `trig` pointer crashed the release build at
the start of about one run in eight, found with a temporary diagnostic build that printed the faulting stack).
Argument: the repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


edit("gateway/CMakeLists.txt", [
    ("target_sources(gateway_lib PRIVATE recorder/recorder_core.cpp)",
     "target_sources(gateway_lib PRIVATE recorder/recorder_core.cpp recorder/trigger_events.cpp)"),
    ("add_dependencies(recorder_check recorder)\n", "add_dependencies(recorder_check recorder)\nadd_dependencies(rec_trigger_check recorder)\n"),
])
edit("gateway/src/record.cpp", [
    ("""    std::string mode = "";  // recording on a trigger: "once" or "repeat" (the name is then the events' prefix)
};""",
     """    std::string mode = "";  // recording on a trigger: "once" or "repeat" (the name is then the events' prefix)
    std::string log;        // the recorder's log in the folder (log_name)
};"""),
    ("const auto log_path = fs_path(path_join(job.folder, log_name(job)));\n    SECURITY_ATTRIBUTES",
     "const auto log_path = fs_path(path_join(job.folder, job.log));\n    SECURITY_ATTRIBUTES"),
    ("""    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, log_name(job)));""",
     """    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, job.log));"""),
    ("""std::string log_tail(const Job& job, const std::string& log) {
    std::ifstream in(fs_path(path_join(job.folder, log)), std::ios::binary | std::ios::ate);""",
     """std::string log_tail(const Job& job) {
    std::ifstream in(fs_path(path_join(job.folder, job.log)), std::ios::binary | std::ios::ate);"""),
    ("log_tail(job, log_name_of(job, pid));", "log_tail(job);"),
    ("    job.mode = mode;\n", "    job.mode = mode;\n    job.log = log_name(job);\n"),
    ("jset_val(SD(), own, key, jcopy(SD(), v));", "jset_val(G->store.doc, own, key, jcopy(G->store.doc, v));"),
    ("jmerge_typed(SD(), own, mget(m, \"trigger\"), &refused);", "jmerge_typed(G->store.doc, own, mget(m, \"trigger\"), &refused);"),
    ("""see " + job.name + ".log.", true);""", """see " + job.log + ".", true);"""),
    ("""        else say(job.name + (code == 0 ? " ended: " : " did not record: ") + (why.empty() ? "no output" : why), code != 0);""",
     """        else {  // without output, the exit code tells an error from a crash (0xC0000005 an access violation)
            char exit_text[48];
            std::snprintf(exit_text, sizeof(exit_text), "no output (exit code 0x%X)", code);
            say(job.name + (code == 0 ? " ended: " : " did not record: ") + (why.empty() ? exit_text : why), code != 0);
        }"""),
])
edit("gateway/recorder/recorder_main.cpp", [
    ("""        Result first;
        bool set = results_read_slot(rm, "rec_trigger", 0, &first);
        if (set) {
            std::memcpy(&a->info, first.raw_header + 152, sizeof(a->info));
            set = a->info.on != 0;
        }
        if (!set) {
            say("no recording trigger is set in the engine (the gateway sets it when it arms)");""",
     """        // The engine answers code 83 at once and publishes the slot at its next poll: a recorder started right after
        // the answer may find the slot as it was, so it waits up to 2 s for the trigger to show as set. A setting older
        // than the gateway's is taken too: the generation changes when the new one comes (trigger_events.h).
        Result first;
        bool read = false;
        for (double until = mono_seconds() + 2.0;;) {
            read = results_read_slot(rm, "rec_trigger", 0, &first);
            if (read) std::memcpy(&a->info, first.raw_header + 152, sizeof(a->info));
            if ((read && a->info.on != 0) || mono_seconds() >= until) break;
            sleep_s(0.02);
        }
        if (!read || a->info.on == 0) {
            say(std::string("no recording trigger is set in the engine (the gateway sets it when it arms): ") +
                (read ? "its slot's result " + std::to_string(first.number) + " says off" : "its slot has no result"));"""),
    ("""    double pre, post, queue_seconds;
    std::vector<ArmedStream> streams;
    StreamMap* trig;                  // the input, whose indices the triggers are in
    bool own_trig;                    // opened for the trigger only
    uint32_t rate;
    int64_t n_pre, n_post;""",
     """    double pre = 0, post = 0, queue_seconds = 60;
    std::vector<ArmedStream> streams;
    StreamMap* trig = nullptr;        // the input, whose indices the triggers are in
    bool own_trig = false;            // opened for the trigger only
    uint32_t rate = 0;
    int64_t n_pre = 0, n_post = 0;"""),
    ("""    uint32_t number;
    std::string base;              // PREFIX-YYYYMMDD-HHMMSS-N
    int64_t i0;                    // the first input frame
    double pre_got;                // seconds it holds before the first trigger
    double t_first, t_last;
    int64_t end;                   // the input index after its last frame
    bool closed;                   // the end is final""",
     """    uint32_t number = 0;
    std::string base;              // PREFIX-YYYYMMDD-HHMMSS-N
    int64_t i0 = 0;                // the first input frame
    double pre_got = 0;            // seconds it holds before the first trigger
    double t_first = 0, t_last = 0;
    int64_t end = 0;               // the input index after its last frame
    bool closed = false;           // the end is final"""),
    ("    uint64_t burst_count;\n", "    uint64_t burst_count = 0;\n"),
])
print("ok")
