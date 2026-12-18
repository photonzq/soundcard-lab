"""The pilot's search beyond the streams' buffering made an engine start option (framework_plan.md, Section 89.9; the
user's choice): --pilot-search-s S, default 0.5 s as before Section 89.8's widening, larger for a long path.
FraRun::pilot_search_extra_s (S - 0.5 s, never below 0) replaces the constant kFraPilotSearchExtraSeconds, and
fra_pilot_search takes it; the engine sets it once at start and prints the search when it is not the default. The
check of the clamp takes the extra explicitly; the check's long paths are run with the default (a 0.75 s path missed)
and with --pilot-search-s 2 (found). Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("engine/src/fra_run.h", [
    ("""// A pilot is searched for over the run's search (fra_start's search_frames: the streams' buffering plus 0.5 s, the
// impulse methods' slack) widened by this much, as far as the input ring holds it after the pilot, never less than the
// search itself (framework_plan.md, Section 89.8). A path through a sound server to a USB interface was seen to take
// about 0.87 s, which the 0.5 s missed.
constexpr double kFraPilotSearchExtraSeconds = 1.5;
""",
     """// A pilot is searched for over the run's search (fra_start's search_frames: the streams' buffering plus 0.5 s, the
// impulse methods' slack) widened by FraRun::pilot_search_extra_s, as far as the input ring holds it after the pilot,
// never less than the search itself (framework_plan.md, Sections 89.8 and 89.9). The engine's start option
// --pilot-search-s S sets it to S - 0.5 s; by default it is 0, the search alone (the user's choice), and a longer path,
// such as through a wireless or network link, needs the option.
"""),
    ("""    bool align_only = false;  // the run is code 79's alignment: it publishes no result
};
""",
     """    bool align_only = false;  // the run is code 79's alignment: it publishes no result
    // Seconds by which a stepped run's or an alignment's pilot is searched for beyond search_frames (fra_pilot_search):
    // the engine's --pilot-search-s less 0.5 s, set once at start (framework_plan.md, Section 89.9).
    double pilot_search_extra_s = 0.0;
};
"""),
    ("""// The frames over which a stepped run or an alignment searches for its pilot of `pilot` frames (framework_plan.md,
// Section 89.8): `search` widened by kFraPilotSearchExtraSeconds, shortened to what the input ring holds after the
// pilot, and never below `search` (the caller then refuses a pilot and search that do not fit).
uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input);
""",
     """// The frames over which a stepped run or an alignment searches for its pilot of `pilot` frames (framework_plan.md,
// Sections 89.8 and 89.9): `search` widened by `extra_s` seconds (FraRun::pilot_search_extra_s; 0 or less: not
// widened), shortened to what the input ring holds after the pilot, and never below `search` (the caller then refuses a
// pilot and search that do not fit).
uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input, double extra_s);
"""),
])

edit("engine/src/fra_run.cpp", [
    ("""uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input) {
    const uint64_t room = input.ring.capacity - input.hdr->largest_write_frames;
    const auto extra = static_cast<uint64_t>(std::llround(kFraPilotSearchExtraSeconds * input.hdr->sample_rate));
""",
     """uint64_t fra_pilot_search(uint64_t search, uint64_t pilot, const StreamViews& input, double extra_s) {
    const uint64_t room = input.ring.capacity - input.hdr->largest_write_frames;
    // at most 10^6 s (the engine's option refuses more), 7.7e11 frames at 768 kHz: inside 64 bits
    const uint64_t extra = extra_s > 0.0 ? static_cast<uint64_t>(std::llround(extra_s * input.hdr->sample_rate)) : 0;
"""),
    ("""// 0.10 s of silence, then the first step. Otherwise `search` becomes the pilot's search (fra_pilot_search, Section 89.8).
static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t& search, double amplitude, bool skip_pilot,
                                 StepPlan& plan) {
""",
     """// 0.10 s of silence, then the first step. Otherwise `search` becomes the pilot's search, widened by `pilot_extra_s`
// (fra_pilot_search, Sections 89.8 and 89.9).
static const char* prepare_steps(const FraSettings& cfg, Generator& staging, const StreamViews& input,
                                 const StreamViews& output, uint64_t& search, double amplitude, bool skip_pilot,
                                 double pilot_extra_s, StepPlan& plan) {
"""),
    ("""    if (!skip_pilot) search = fra_pilot_search(search, pilot, input);
""",
     """    if (!skip_pilot) search = fra_pilot_search(search, pilot, input, pilot_extra_s);
"""),
    ("""                             : prepare_steps(cfg, staging, input, output, search, amplitude, steps.kept, steps);
""",
     """                             : prepare_steps(cfg, staging, input, output, search, amplitude, steps.kept,
                                             run.pilot_search_extra_s, steps);
"""),
    ("""    search = fra_pilot_search(search, pilot, input);  // widened, as far as the ring holds it (Section 89.8)
""",
     """    // widened by --pilot-search-s, as far as the ring holds it (Sections 89.8 and 89.9)
    search = fra_pilot_search(search, pilot, input, run.pilot_search_extra_s);
"""),
])

edit("engine/apps/engine_main.cpp", [
    ("""    double ring_seconds;
    double limit_dbfs;
""",
     """    double ring_seconds;
    double pilot_search_s;   // FRA: a pilot searched for over the streams' buffering plus this (s; plan Section 89.9)
    double limit_dbfs;
"""),
    ("""        "  --ring-seconds T     ring length (default 10)\\n"
""",
     """        "  --ring-seconds T     ring length (default 10)\\n"
        "  --pilot-search-s S   FRA: a stepped run's and Align delay's pilot searched for over the streams' buffering\\n"
        "                       plus S seconds, as far as the input ring holds it after the pilot (default 0.5; a\\n"
        "                       smaller S searches 0.5); larger for a long path, such as through a wireless link\\n"
"""),
    ("""    o->ring_seconds = 10;
""",
     """    o->ring_seconds = 10;
    o->pilot_search_s = 0.5;  // the streams' buffering plus 0.5 s, the impulse methods' slack (plan Section 89.9)
"""),
    ("""        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
""",
     """        else if (!std::strcmp(a, "--pilot-search-s") && has_value) {
            if (!number_option(a, argv[++i], 0.0, 1e6, "its frame count is a 64-bit integer at up to 768 kHz",
                               &o->pilot_search_s))
                return false;
        }
        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
"""),
    ("""    if (!env_words.empty()) std::printf("options from SCM_ENGINE_ARGS: %s\\n", env_args.c_str());
""",
     """    if (!env_words.empty()) std::printf("options from SCM_ENGINE_ARGS: %s\\n", env_args.c_str());
    if (o.pilot_search_s > 0.5)
        std::printf("FRA: a pilot searched for over the streams' buffering plus %g s (--pilot-search-s)\\n",
                    o.pilot_search_s);
"""),
    ("""    FraRun fra;
    fra.urgent_stop = &urgent->stop_requested;
""",
     """    FraRun fra;
    fra.urgent_stop = &urgent->stop_requested;
    fra.pilot_search_extra_s = std::max(0.0, o.pilot_search_s - 0.5);  // --pilot-search-s (plan Section 89.9)
"""),
])
