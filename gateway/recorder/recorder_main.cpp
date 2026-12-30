// The recorder program: a port of frontend/recorder/record.py and export.py (notes/framework/recording.md, Sections
// 3.3, 5 and 6; notes/framework/interfaces.md, Section 15.5), so that a machine without Python records the engine's
// input, output or both in a process of its own, with the same command line, files, status and ways to stop.
//
//     recorder [--streams input,output] [--seconds T] [--pre S] [--dir DIR] [--name NAME]
//              [--queue-seconds Q] [--poll-ms P] [--instance K]
//     recorder --trigger once|repeat --post A [--pre S] [--streams ...] [--dir DIR] [--name PREFIX] ...
//     recorder --stop PID
//     recorder --disarm PID
//     recorder --export NAME_input.json [--format auto|wav|rf64] [--out FILE]
//
// Each stream gets three files in DIR: NAME_<stream>.f32 (frames), NAME_<stream>.blocks (block records) and
// NAME_<stream>.json (sidecar). The recording starts S seconds in the past (at most the ring's slack) and lasts T
// seconds, or until it is stopped: by Ctrl+C, by a file NAME.stop in DIR, by `recorder --stop PID` (a named event
// Local\scm-rec-stop-PID), or when the engine stops. While it runs, NAME.status.json in DIR and PID.json in
// %LOCALAPPDATA%\soundcard-recorder hold its status, so that a gateway can find it. `--export` writes a recording's
// samples as WAV (32-bit float) or, past the WAV limit, as RF64 beside them, as export.py does.
//
// With --trigger the recorder is armed (notes/framework/recording.md, Section 7; interfaces.md, Section 15.6): it reads
// the engine's recording trigger (set by the gateway, code 83) about every poll and records each event, from S seconds
// before its first trigger (as far as the ring reaches) to A seconds after its last, into files of its own,
// PREFIX-YYYYMMDD-HHMMSS-N_<stream>.*, once or repeatedly. NAME.disarm in DIR, or `recorder --disarm PID`, starts no
// new event and lets one that runs finish; a stop ends the event that runs and the recorder.
//
// --instance K attaches the recorder to the engine of instance K (framework_plan.md, Sections 148 and 179.5), which
// the gateway of an instance from 2 on passes, and writes K into its status, so that only that instance's gateway
// lists it. The Android app runs instance 1 alone, so there the option is taken and never given.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <string>
#include <thread>
#include <vector>

#include "engine_link.h"
#include "instance.h"  // gw_set_instance, gw_instance: the engine's instance (--instance)
#include "record_files.h"
#include "recorder_core.h"
#include "trigger_events.h"
#include "crash_report.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <shellapi.h>
#else
#include <csignal>
#endif

static const uint32_t kEngineWide = kMaxStreams;  // the event's stream number for events of the engine as a whole

static std::atomic<bool> g_interrupted{false};  // Ctrl+C (Python's KeyboardInterrupt)

#ifdef _WIN32
static BOOL WINAPI on_console(DWORD what) {
    if (what == CTRL_C_EVENT) {
        g_interrupted.store(true);
        return TRUE;
    }
    return FALSE;
}
#else
static void on_sigint(int) { g_interrupted.store(true); }
#endif

static void say(const std::string& line) {
    std::fwrite(line.data(), 1, line.size(), stdout);
    std::fputc('\n', stdout);
    std::fflush(stdout);
}

static void sleep_s(double s) {
    if (s > 0) std::this_thread::sleep_for(std::chrono::duration<double>(s));
}

// ---- the command line, as argparse reads it -----------------------------------------------------------------------

struct Option {
    const char* name;  // "--streams"
    std::string value;
    bool seen;
};

// Options given as "--name value" or "--name=value", a name abbreviated to any unique prefix (argparse's allow_abbrev);
// the words that are not options in *positional. False with argparse's message in *err.
static bool parse_args(const std::vector<std::string>& args, std::vector<Option>* opts,
                       std::vector<std::string>* positional, std::string* err) {
    for (size_t i = 0; i < args.size(); ++i) {
        const std::string& a = args[i];
        if (a.size() < 2 || a[0] != '-' || a[1] != '-' || a == "--") {
            positional->push_back(a);
            continue;
        }
        std::string key = a, val;
        bool has_val = false;
        size_t eq = a.find('=');
        if (eq != std::string::npos) {
            key = a.substr(0, eq);
            val = a.substr(eq + 1);
            has_val = true;
        }
        Option* hit = nullptr;
        std::vector<Option*> prefixed;
        for (Option& o : *opts) {
            if (key == o.name) hit = &o;
            else if (std::strncmp(o.name, key.c_str(), key.size()) == 0) prefixed.push_back(&o);
        }
        if (hit == nullptr && prefixed.size() == 1) hit = prefixed[0];
        if (hit == nullptr) {
            if (prefixed.size() > 1) {
                *err = "ambiguous option: " + key + " could match";
                for (size_t k = 0; k < prefixed.size(); ++k) *err += std::string(k ? ", " : " ") + prefixed[k]->name;
            } else {
                *err = "unrecognized arguments: " + a;
            }
            return false;
        }
        if (!has_val) {
            if (i + 1 >= args.size() || (args[i + 1].size() > 1 && args[i + 1][0] == '-' &&
                                         !std::isdigit(static_cast<unsigned char>(args[i + 1][1])) &&
                                         args[i + 1][1] != '.')) {
                *err = std::string("argument ") + hit->name + ": expected one argument";
                return false;
            }
            val = args[++i];
        }
        hit->value = val;
        hit->seen = true;
    }
    return true;
}

static Option* opt(std::vector<Option>* opts, const char* name) {
    for (Option& o : *opts)
        if (std::strcmp(o.name, name) == 0) return &o;
    return nullptr;
}

static int usage_error(const std::string& err) {
    std::fprintf(stderr,
                 "usage: recorder [--streams STREAMS] [--seconds SECONDS] [--pre PRE] [--dir DIR] [--name NAME]\n"
                 "                [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS] [--stop PID]\n"
                 "                [--instance INSTANCE]\n"
                 "       recorder --trigger {once,repeat} --post POST [--pre PRE] [--streams STREAMS] [--dir DIR]\n"
                 "                [--name PREFIX] [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS]\n"
                 "                [--instance INSTANCE]\n"
                 "       recorder --disarm PID\n"
                 "       recorder --export SIDECAR [--format {auto,wav,rf64}] [--out OUT]\n"
                 "recorder: error: %s\n",
                 err.c_str());
    return 2;
}

// The help (--help or -h): the usage lines that an error prints too, then what each option does, with this system's
// folders (framework_plan.md, Section 179; gateway/recorder/recording_guide.md, Table 1).
static void print_help() {
    std::fputs(
        "usage: recorder [--streams STREAMS] [--seconds SECONDS] [--pre PRE] [--dir DIR] [--name NAME]\n"
        "                [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS] [--instance INSTANCE]\n"
        "       recorder --trigger {once,repeat} --post POST [--pre PRE] [--streams STREAMS] [--dir DIR]\n"
        "                [--name PREFIX] [--queue-seconds QUEUE_SECONDS] [--poll-ms POLL_MS]\n"
        "                [--instance INSTANCE]\n"
        "       recorder --stop PID\n"
        "       recorder --disarm PID\n"
        "       recorder --export SIDECAR [--format {auto,wav,rf64}] [--out OUT]\n\n"
        "Records the engine's input, output or both into three files per stream: NAME_<stream>.f32 (the\n"
        "samples), NAME_<stream>.blocks (block records) and NAME_<stream>.json (the sidecar); its guide is\n"
        "gateway/recorder/recording_guide.md in the sources.\n"
        "  --streams STREAMS    input, output, filtered (the input after the input filter), or several\n"
        "                       separated by commas, such as input,output (default input)\n"
        "  --seconds SECONDS    the length; without it the recording runs until it is stopped\n"
        "  --pre PRE            seconds before now to start from, as far as the engine's ring holds them\n"
        "                       (default 0)\n",
        stdout);
    static const char* const folders =
#if defined(_WIN32)
        "  --dir DIR            the folder of the files (default: soundcard-recordings in %USERPROFILE%)\n";
#else
        "  --dir DIR            the folder of the files (default: ~/soundcard-recordings)\n";
#endif
    std::fputs(folders, stdout);
    std::fputs(
        "  --name NAME          the files' name (default rec- and the local date and time; armed: rec)\n"
        "  --queue-seconds Q    seconds of audio the queue in memory may hold while the disk is slow\n"
        "                       (default 60)\n"
        "  --poll-ms P          the interval at which the recorder copies new frames (default 30)\n"
#if defined(_WIN32)
        "  --instance K         the instance whose engine it records, 1 to 100 (default 1), whose directory from 2\n"
        "                       on is Local\\scm-engine-K; the status names it, so that only that instance's\n"
        "                       gateway lists the recorder; the gateway of an instance from 2 on passes its own\n"
#elif defined(__ANDROID__)
        "  --instance K         the instance whose engine it records, 1 to 100 (default 1), whose directory from 2\n"
        "                       on is /scm-<uid>-engine-K; the app runs instance 1 alone\n"
#else
        "  --instance K         the instance whose engine it records, 1 to 100 (default 1), whose directory from 2\n"
        "                       on is /scm-<uid>-engine-K; the status names it, so that only that instance's\n"
        "                       gateway lists the recorder; the gateway of an instance from 2 on passes its own\n"
#endif
        "  --trigger once|repeat  armed on the engine's recording trigger, which a page sets: each event from\n"
        "                       PRE seconds before its first trigger to POST seconds after its last, into\n"
        "                       PREFIX-YYYYMMDD-HHMMSS-N_<stream>.*, once or repeatedly\n"
        "  --post POST          with --trigger: the seconds recorded after an event's last trigger\n"
        "  --stop PID           stop the recorder PID; a recording also stops on Ctrl+C, on a file NAME.stop\n"
        "                       in its folder, and when the engine stops\n"
        "  --disarm PID         an armed recorder PID starts no new event and lets one that runs finish (so\n"
        "                       does a file NAME.disarm in its folder)\n"
        "  --export SIDECAR     write a recording's samples (SIDECAR: its NAME_<stream>.json) beside them as\n"
        "                       WAV (32-bit float), or as RF64 past WAV's size limit\n"
        "  --format {auto,wav,rf64}  the export's format (default auto: WAV, RF64 when WAV cannot hold it)\n"
        "  --out OUT            the export's file (default: beside the recording)\n"
        "  --help, -h           this text\n",
        stdout);
    static const char* const status =
#if defined(_WIN32)
        "While it records, NAME.status.json in its folder and PID.json in %LOCALAPPDATA%\\soundcard-recorder hold its\n"
        "status, so that a gateway finds it.\n";
#else
        "While it records, NAME.status.json in its folder and PID.json in soundcard-recorder under $XDG_RUNTIME_DIR\n"
        "(else ~/.local/state) hold its status, so that a gateway finds it.\n";
#endif
    std::fputs(status, stdout);
}

// A whole number as argparse's type=int reads it (py_int_of on the option's text); false when the text is none.
static bool int_text(const std::string& text, int64_t* out) {
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_doc* sd = yyjson_mut_val_imut_copy(yyjson_mut_strcpy(md, text.c_str()), nullptr);
    const bool ok = py_int_of(yyjson_doc_get_root(sd), out);
    yyjson_doc_free(sd);
    yyjson_mut_doc_free(md);
    return ok;
}

// A float option (argparse's type=float); false with argparse's message.
static bool float_opt(Option* o, double* out, std::string* err) {
    if (!o->seen) return true;
    if (!py_float_text(o->value, out)) {
        *err = std::string("argument ") + o->name + ": invalid float value: " + py_repr_str(o->value);
        return false;
    }
    return true;
}

// ---- the export (export.py's main) ----------------------------------------------------------------------------------

static int export_main(std::vector<Option>* opts) {
    std::string fmt = opt(opts, "--format")->seen ? opt(opts, "--format")->value : "auto";
    if (fmt != "auto" && fmt != "wav" && fmt != "rf64")
        return usage_error("argument --format: invalid choice: " + py_repr_str(fmt) +
                           " (choose from 'auto', 'wav', 'rf64')");
    RecExport r;
    if (!rec_export(opt(opts, "--export")->value, opt(opts, "--out")->value, fmt, &r)) {
        say("export failed: " + r.error);
        return 1;
    }
    say("wrote " + r.out + " (" + r.fmt + ", " + std::to_string(r.frames) + " frames)");
    return 0;
}

// ---- recording (record.py's main) -----------------------------------------------------------------------------------

// The sidecar's "stream" of a slot (record.py, stream_info).
static yyjson_mut_val* stream_info(yyjson_mut_doc* d, int slot, const StreamStatus& s) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_int(d, o, "slot", slot);
    yyjson_mut_obj_add_str(d, o, "direction", s.direction == 0 ? "input" : "output");
    yyjson_mut_obj_add_strcpy(d, o, "device", utf8_replace(s.device_name, sizeof(s.device_name)).c_str());
    yyjson_mut_obj_add_str(d, o, "share_mode", s.share_mode == 0 ? "exclusive" : "shared");
    yyjson_mut_obj_add_str(d, o, "wait_mode", s.wait_mode == 0 ? "event" : "timer");
    yyjson_mut_obj_add_uint(d, o, "session", s.session);
    yyjson_mut_obj_add_uint(d, o, "generation", s.generation);
    yyjson_mut_obj_add_strcpy(d, o, "stream_mapping", utf8_replace(s.stream_mapping, sizeof(s.stream_mapping)).c_str());
    return o;
}

// The first characters of UTF-8 text (Python's text[:n]).
static std::string first_chars(const std::string& s, size_t n) {
    size_t i = 0, count = 0;
    while (i < s.size() && count < n) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        i += c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        ++count;
    }
    return s.substr(0, i < s.size() ? i : s.size());
}

// Python's round(x) to an integer (halves to even); false where Python raises (NaN, infinities, too large).
static bool py_round(double x, int64_t* out) {
    if (!std::isfinite(x) || std::fabs(x) > 9.0e18) return false;
    *out = static_cast<int64_t>(std::nearbyint(x));
    return true;
}

// The streams of --streams: split at commas, trimmed, empty and repeated names left out.
static std::vector<std::string> split_streams(const std::string& streams) {
    std::vector<std::string> wanted;
    size_t a = 0;
    while (a <= streams.size()) {
        size_t b = streams.find(',', a);
        if (b == std::string::npos) b = streams.size();
        std::string w = streams.substr(a, b - a);
        size_t x = w.find_first_not_of(" \t\r\n"), y = w.find_last_not_of(" \t\r\n");
        w = x == std::string::npos ? "" : w.substr(x, y - x + 1);
        if (!w.empty() && std::find(wanted.begin(), wanted.end(), w) == wanted.end()) wanted.push_back(w);
        a = b + 1;
    }
    return wanted;
}

// The stream `want` names (input, output or filtered), opened, its slot in *slot; null after saying why.
static StreamMap* open_wanted(EngineLink* eng, const StateFields& st, const std::string& want, int* slot) {
    uint32_t direction;
    if (want == "input" || want == "filtered") direction = DIR_CAPTURE;
    else if (want == "output") direction = DIR_RENDER;
    else {
        say("no stream named " + py_repr_str(want) + " (input, output or filtered)");
        return nullptr;
    }
    *slot = -1;
    uint32_t count = st.stream_count < kMaxStreams ? st.stream_count : kMaxStreams;
    for (uint32_t i = 0; i < count && *slot < 0; ++i)
        if (st.streams[i].in_use && st.streams[i].direction == direction) *slot = static_cast<int>(i);
    if (*slot < 0) {
        say("the engine has no " + want + " stream");
        return nullptr;
    }
    StreamMap* s = nullptr;
    std::string mapping = field_text(st.streams[*slot].stream_mapping, sizeof(st.streams[*slot].stream_mapping));
    if (want == "filtered") {  // the filtered stream beside the input's (interfaces.md, Section 20.2)
        size_t at = mapping.find("-str-");
        std::string name_f = at == std::string::npos ? mapping : mapping.substr(0, at) + "-flt-" +
                                                                     mapping.substr(at + 5);
        s = stream_open(name_f.c_str());
        if (s == nullptr) say("the engine has no filtered input stream");
        return s;
    }
    StateFields now;  // the slot's mapping from the state record as it is now (Engine.stream)
    if (!engine_state(eng, &now) || !now.streams[*slot].in_use) {
        say("stream slot " + std::to_string(*slot) + " is not in use");
        return nullptr;
    }
    std::string m = field_text(now.streams[*slot].stream_mapping, sizeof(now.streams[*slot].stream_mapping));
    s = stream_open(m.c_str());
    if (s == nullptr) say(m + ": not a stream mapping of this layout");
    return s;
}

struct Recording {
    StreamRecorder* r;
    int slot;
    StreamMap* map;
};

static yyjson_mut_val* status_obj(yyjson_mut_doc* d, const std::string& name, const std::string& folder,
                                  std::vector<Recording>* recs) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_uint(d, o, "pid", own_process_id());
    yyjson_mut_obj_add_strcpy(d, o, "name", name.c_str());
    yyjson_mut_obj_add_strcpy(d, o, "dir", folder.c_str());
    yyjson_mut_obj_add_uint(d, o, "instance", gw_instance());  // only this instance's gateway lists it (--instance)
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "streams");
    for (Recording& x : *recs) yyjson_mut_arr_append(arr, rec_status(x.r, d));
    return o;
}

// ---- recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6) -----------------------------------

// The packet clock's time of frame `index` of a stream (100-ns units), from the newest block record with a time that
// starts at or before it, at the nominal rate; false when the block ring holds none.
static bool block_time_of(const StreamViews* v, int64_t index, double* t) {
    const BlockRing* b = &v->blocks;
    const uint64_t c = b->count->load(std::memory_order_acquire);
    const uint64_t oldest = c + 2 > b->capacity ? c + 2 - b->capacity : 0;  // the oldest record may be overwritten
    for (uint64_t seq = c; seq > oldest; --seq) {
        const BlockRecord r = b->recs[(seq - 1) & b->mask];
        if (r.qpc_100ns == 0 || r.frames == 0 || (r.flags & BLK_GAP) || static_cast<int64_t>(r.first_index) > index)
            continue;
        *t = static_cast<double>(r.qpc_100ns) +
             static_cast<double>(index - static_cast<int64_t>(r.first_index)) * 1e7 / v->hdr->sample_rate;
        return true;
    }
    return false;
}

// The frame of a stream at packet-clock time t (100-ns units), from the newest block record with a time at or before
// it, at the nominal rate; false when the block ring holds none.
static bool block_index_at(const StreamViews* v, double t, int64_t* index) {
    const BlockRing* b = &v->blocks;
    const uint64_t c = b->count->load(std::memory_order_acquire);
    const uint64_t oldest = c + 2 > b->capacity ? c + 2 - b->capacity : 0;
    for (uint64_t seq = c; seq > oldest; --seq) {
        const BlockRecord r = b->recs[(seq - 1) & b->mask];
        if (r.qpc_100ns == 0 || r.frames == 0 || (r.flags & BLK_GAP) || static_cast<double>(r.qpc_100ns) > t) continue;
        *index = static_cast<int64_t>(r.first_index) +
                 static_cast<int64_t>(std::llround((t - static_cast<double>(r.qpc_100ns)) * v->hdr->sample_rate / 1e7));
        return true;
    }
    return false;
}

static const char* const kTrigTypeNames[] = {"edge", "window", "pulse", "generator"};
static const char* const kTrigSlopeNames[] = {"rising", "falling", "either"};
static const char* const kPulseNames[] = {"shorter", "longer", "inside", "outside"};

// The recording trigger as the engine's slot gives it (results_layout.h, RecTriggerResultInfo), for the sidecar.
static yyjson_mut_val* trigger_setting(yyjson_mut_doc* d, const RecTriggerResultInfo& t, bool filtered) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_str(d, o, "type", t.type < 4 ? kTrigTypeNames[t.type] : "?");
    yyjson_mut_obj_add_uint(d, o, "channel", t.channel);
    yyjson_mut_obj_add_str(d, o, "input", filtered ? "filtered" : "input");
    if (t.type == 0) {
        yyjson_mut_obj_add_str(d, o, "slope", t.slope < 3 ? kTrigSlopeNames[t.slope] : "?");
        yyjson_mut_obj_add_real(d, o, "level", t.level);
    } else if (t.type == 1) {
        yyjson_mut_obj_add_real(d, o, "low", t.low);
        yyjson_mut_obj_add_real(d, o, "high", t.high);
        yyjson_mut_obj_add_str(d, o, "when", t.sub ? "enter" : "exit");
    } else if (t.type == 2) {
        yyjson_mut_obj_add_real(d, o, "level", t.level);
        yyjson_mut_obj_add_bool(d, o, "negative", t.negative != 0);
        yyjson_mut_obj_add_str(d, o, "condition", t.sub < 4 ? kPulseNames[t.sub] : "?");
        yyjson_mut_obj_add_real(d, o, "width_min_s", t.width_min_s);
        yyjson_mut_obj_add_real(d, o, "width_max_s", t.width_max_s);
    }
    if (t.type != 3) yyjson_mut_obj_add_real(d, o, "hysteresis", t.hysteresis);
    yyjson_mut_obj_add_uint(d, o, "min_gap_frames", t.min_gap);
    yyjson_mut_obj_add_uint(d, o, "generation", t.generation);
    return o;
}

struct ArmedStream {        // a stream chosen, open for every event
    std::string want;       // input, output or filtered
    int slot;
    uint32_t generation;    // the slot's generation when armed
    StreamMap* map;
    yyjson_mut_doc* doc;
    yyjson_mut_val* info;   // the sidecar's "stream", in doc
    bool trigger_indices;   // input or filtered: the trigger's own indices
};

constexpr size_t kSidecarBursts = 10000;  // the bursts an event's sidecar lists at most (the count is always given)

struct ArmedEvent {
    uint32_t number = 0;
    std::string base;              // PREFIX-YYYYMMDD-HHMMSS-N
    int64_t i0 = 0;                // the first input frame
    double pre_got = 0;            // seconds it holds before the first trigger
    double t_first = 0, t_last = 0;
    int64_t end = 0;               // the input index after its last frame
    bool closed = false;           // the end is final
    std::string aligned;           // how the output's frames were placed: "time stamps" or "write counts"
    std::vector<std::pair<double, double>> bursts;
    uint64_t burst_count = 0;
    std::vector<StreamRecorder*> recs;  // one per ArmedStream
    std::vector<int64_t> first;         // each stream's first frame
};

struct Armed {
    std::string folder, name, mode;   // mode "once" or "repeat"
    double pre = 0, post = 0, queue_seconds = 60;
    std::vector<ArmedStream> streams;
    StreamMap* trig = nullptr;        // the input, whose indices the triggers are in
    bool own_trig = false;            // opened for the trigger only
    uint32_t rate = 0;
    int64_t n_pre = 0, n_post = 0;
    TrigJoin j;
    std::vector<ArmedEvent*> events;  // in flight: open, or closed and still copying
    std::vector<ArmedEvent*> draining;  // copied, their writers still writing to disk; oldest first (RACE-7)
    std::vector<std::string> finished;  // the events' names, oldest first
    uint64_t events_done = 0;
    RecTriggerResultInfo info{};
    bool have_info = false, filtered = false, disarmed = false;
    std::string state = "armed", ended;
};

static int64_t write_count(const StreamMap* s) {
    return static_cast<int64_t>(s->v.ring.counts->write_count.load(std::memory_order_acquire));
}

// The oldest frame a copy can still take: the ring's slack less the recorder's tenth of a second (Eq. 6).
static int64_t oldest_copyable(const StreamMap* s) {
    const int64_t slack = static_cast<int64_t>(s->v.hdr->capacity_frames) -
                          static_cast<int64_t>(s->v.hdr->largest_write_frames) - static_cast<int64_t>(s->rate / 10);
    return std::max<int64_t>(0, write_count(s) - std::max<int64_t>(slack, 0));
}

// The frames of stream k that the event's input span [i0, input_end) covers: its own indices for the input and the
// filtered input, scaled by the rates for the output.
static int64_t stream_end(const Armed& a, const ArmedEvent& e, size_t k, int64_t input_end) {
    if (a.streams[k].trigger_indices) return input_end;
    const double ratio = static_cast<double>(a.streams[k].map->rate) / a.rate;
    return e.first[k] + static_cast<int64_t>(std::llround(static_cast<double>(input_end - e.i0) * ratio));
}

static std::string event_json(const Armed& a, const ArmedEvent& e, const char* state) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_uint(d, o, "event", e.number);
    yyjson_mut_obj_add_str(d, o, "mode", a.mode.c_str());
    yyjson_mut_obj_add_str(d, o, "state", state);
    yyjson_mut_obj_add_real(d, o, "pre_seconds", a.pre);
    yyjson_mut_obj_add_real(d, o, "pre_seconds_got", e.pre_got);
    yyjson_mut_obj_add_real(d, o, "post_seconds", a.post);
    yyjson_mut_obj_add_sint(d, o, "input_first_index", e.i0);
    yyjson_mut_obj_add_real(d, o, "first_trigger", e.t_first);
    yyjson_mut_obj_add_real(d, o, "last_trigger", e.t_last);
    if (e.closed) yyjson_mut_obj_add_sint(d, o, "input_end_index", e.end);
    else yyjson_mut_obj_add_null(d, o, "input_end_index");
    yyjson_mut_obj_add_uint(d, o, "bursts_total", e.burst_count);
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "bursts");
    for (const auto& [f, l] : e.bursts) {
        yyjson_mut_val* row = yyjson_mut_arr_add_arr(d, arr);
        yyjson_mut_arr_add_real(d, row, f);
        yyjson_mut_arr_add_real(d, row, l);
    }
    if (!e.aligned.empty()) yyjson_mut_obj_add_strcpy(d, o, "output_aligned_by", e.aligned.c_str());
    if (a.have_info) yyjson_mut_obj_add_val(d, o, "setting", trigger_setting(d, a.info, a.filtered));
    yyjson_mut_doc_set_root(d, o);
    std::string text = py_json(o, 0);
    yyjson_mut_doc_free(d);
    return text;
}

// The status of an armed recorder (interfaces.md, Section 15.6): the newest event's streams, and the trigger's line.
static yyjson_mut_val* armed_status(yyjson_mut_doc* d, Armed* a, bool final_status) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_uint(d, o, "pid", own_process_id());
    yyjson_mut_obj_add_strcpy(d, o, "name", a->name.c_str());
    yyjson_mut_obj_add_strcpy(d, o, "dir", a->folder.c_str());
    yyjson_mut_obj_add_uint(d, o, "instance", gw_instance());  // only this instance's gateway lists it (--instance)
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "streams");
    ArmedEvent* e = !a->events.empty() ? a->events.back() : !a->draining.empty() ? a->draining.back() : nullptr;
    if (e != nullptr)
        for (StreamRecorder* r : e->recs) yyjson_mut_arr_append(arr, rec_status(r, d));
    yyjson_mut_val* t = yyjson_mut_obj_add_obj(d, o, "trigger");
    yyjson_mut_obj_add_str(d, t, "mode", a->mode.c_str());
    yyjson_mut_obj_add_strcpy(d, t, "state", a->state.c_str());
    yyjson_mut_obj_add_bool(d, t, "armed", a->j.armed);
    yyjson_mut_obj_add_bool(d, t, "trigger_on", a->have_info && a->info.on != 0);
    yyjson_mut_obj_add_real(d, t, "pre_seconds", a->pre);
    yyjson_mut_obj_add_real(d, t, "post_seconds", a->post);
    yyjson_mut_obj_add_uint(d, t, "events", a->events_done);
    yyjson_mut_obj_add_uint(d, t, "records_lost", a->j.lost);
    const int64_t now = a->trig != nullptr ? write_count(a->trig) : 0;
    if (e != nullptr) {
        yyjson_mut_obj_add_uint(d, t, "event", e->number);
        yyjson_mut_obj_add_strcpy(d, t, "file", e->base.c_str());
        yyjson_mut_obj_add_uint(d, t, "bursts", e->burst_count);
        const int64_t upto = e->closed ? std::min(now, e->end) : now;
        yyjson_mut_obj_add_real(d, t, "event_seconds", static_cast<double>(std::max<int64_t>(upto - e->i0, 0)) / a->rate);
    } else {
        yyjson_mut_obj_add_null(d, t, "event");
        yyjson_mut_obj_add_null(d, t, "file");
        yyjson_mut_obj_add_null(d, t, "bursts");
        yyjson_mut_obj_add_null(d, t, "event_seconds");
    }
    // the bar (Eq. 10): the open event's time since its newest trigger against T_post; 1 while a closed one finishes
    const double p = a->j.open ? trig_progress(&a->j, now) : (e != nullptr ? 1.0 : -1.0);
    if (p >= 0) yyjson_mut_obj_add_real(d, t, "progress", p);
    else yyjson_mut_obj_add_null(d, t, "progress");
    yyjson_mut_val* fin = yyjson_mut_obj_add_arr(d, t, "finished");
    const size_t keep = final_status ? a->finished.size() : std::min<size_t>(a->finished.size(), 32);
    for (size_t i = a->finished.size() - keep; i < a->finished.size(); ++i)
        yyjson_mut_arr_add_strcpy(d, fin, a->finished[i].c_str());
    if (a->ended.empty()) yyjson_mut_obj_add_null(d, t, "ended");
    else yyjson_mut_obj_add_strcpy(d, t, "ended", a->ended.c_str());
    return o;
}

// The event's local date and time (its first trigger's, from the input's write count now) and number, a name that no
// file of the folder has yet.
static std::string event_base(const Armed& a, double t_first, uint32_t number) {
    const int64_t behind = write_count(a.trig) - static_cast<int64_t>(std::floor(t_first));
    std::time_t when = std::time(nullptr) - static_cast<std::time_t>(std::max<int64_t>(behind, 0) / a.rate);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &when);
#else
    localtime_r(&when, &tm);
#endif
    char stamp[32];
    std::strftime(stamp, sizeof(stamp), "%Y%m%d-%H%M%S", &tm);
    const std::string base = a.name + "-" + stamp + "-" + std::to_string(number);
    for (int k = 1; k < 100; ++k) {
        const std::string b = k == 1 ? base : base + "-" + std::to_string(k);
        bool taken = false;
        for (const ArmedStream& s : a.streams)
            for (const char* ext : {".f32", ".json", ".wav", ".h5"})
                taken = taken || path_exists(path_join(a.folder, b + "_" + s.want + ext));
        if (!taken) return b;
    }
    return base + "-" + std::to_string(number);
}

// Start an event at a trigger: its recorders from i0 = floor(t_first) - n_pre (Eq. 7), or the oldest frame the ring
// still holds, the output at the same time by the block records' time stamps; false after saying why.
static bool event_start(Armed* a, const TrigAction& act) {
    auto* e = new ArmedEvent();
    e->number = static_cast<uint32_t>(a->j.events);
    if (a->j.events >= UINT32_MAX) a->j.armed = false;  // the event number is 32 bits (Section 7.9): the last one
    e->base = event_base(*a, act.t_first, e->number);
    const int64_t t1 = static_cast<int64_t>(std::floor(act.t_first));
    e->i0 = std::min(t1, std::max(t1 - a->n_pre, oldest_copyable(a->trig)));
    e->pre_got = static_cast<double>(t1 - e->i0) / a->rate;
    e->t_first = act.t_first;
    e->t_last = act.t_last;
    e->end = act.end;
    e->closed = false;
    e->bursts.push_back({act.rec_first, act.rec_last});
    e->burst_count = 1;
    for (size_t k = 0; k < a->streams.size(); ++k) {
        ArmedStream& s = a->streams[k];
        int64_t first = e->i0;
        if (!s.trigger_indices) {  // the output: the frame played at the time of input frame i0 (Section 7.9)
            double t = 0;
            int64_t o = 0;
            const double ratio = static_cast<double>(s.map->rate) / a->rate;
            if (block_time_of(&a->trig->v, e->i0, &t) && block_index_at(&s.map->v, t, &o)) {
                e->aligned = "time stamps";
            } else {
                o = write_count(s.map) - static_cast<int64_t>(std::llround((write_count(a->trig) - e->i0) * ratio));
                e->aligned = "write counts";
            }
            first = std::max(o, oldest_copyable(s.map));
        }
        e->first.push_back(first);
    }
    std::string err;
    for (size_t k = 0; k < a->streams.size(); ++k) {
        ArmedStream& s = a->streams[k];
        yyjson_mut_obj_put(s.info, yyjson_mut_str(s.doc, "pre_seconds"), yyjson_mut_real(s.doc, e->pre_got));
        auto* r = new StreamRecorder();
        if (!rec_init(r, &s.map->v, path_join(a->folder, e->base + "_" + s.want), e->first[k], false, 0,
                      a->queue_seconds, s.info, 0)) {
            rec_free(r);
            delete r;
            err = "the recorder could not initialize the stream reader";
            break;
        }
        r->limit_index = stream_end(*a, *e, k, e->end);
        rec_set_trigger_info(r, event_json(*a, *e, "recording"));
        e->recs.push_back(r);
        if (!rec_start(r, &err)) break;
        err.clear();
    }
    a->events.push_back(e);
    if (!err.empty()) {
        say(err);
        return false;
    }
    say("event " + std::to_string(e->number) + ": " + e->base + "_*, from " + py_format_g(e->pre_got, 6) +
        " s before the trigger");
    return true;
}

static void event_limits(Armed* a, ArmedEvent* e) {
    for (size_t k = 0; k < e->recs.size(); ++k) e->recs[k]->limit_index = stream_end(*a, *e, k, e->end);
}

static void event_close(Armed* a, ArmedEvent* e) {
    e->closed = true;
    for (size_t k = 0; k < e->recs.size(); ++k) {
        StreamRecorder* r = e->recs[k];
        r->limit_index = stream_end(*a, *e, k, e->end);
        r->stop_index = r->limit_index;
        r->has_stop = true;
        rec_set_trigger_info(r, event_json(*a, *e, "complete"));
    }
}

// End every event in flight now (Stop, the engine stopping, a stream reopened).
static void events_finish(Armed* a, const char* how) {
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
}

// Take the slot's newest reading and turn it into the events' starts, ends and closes.
static bool armed_read(Armed* a, ResultsMap* rm, uint64_t* last_number) {
    Result res;
    if (!results_read_slot(rm, "rec_trigger", *last_number, &res)) return true;
    *last_number = res.number;
    std::memcpy(&a->info, res.raw_header + 152, sizeof(a->info));
    a->have_info = true;
    a->filtered = (res.h.flags & RESF_FILTERED) != 0;
    const uint32_t n = res.h.points / 2;
    std::vector<TrigAction> acts;
    trig_join(&a->j, a->info.generation, a->info.count, res.f64(), n, res.h.end_index, &acts);
    for (const TrigAction& act : acts) {
        ArmedEvent* e = nullptr;
        for (ArmedEvent* x : a->events)
            if (!x->closed) e = x;
        switch (act.kind) {
        case TRIG_START:
            if (!event_start(a, act)) return false;
            break;
        case TRIG_JOIN:
        case TRIG_MOVE:
            if (e == nullptr) break;
            if (act.kind == TRIG_JOIN) {
                ++e->burst_count;
                if (e->bursts.size() < kSidecarBursts) e->bursts.push_back({act.rec_first, act.rec_last});
            } else if (!e->bursts.empty() && e->bursts.size() < kSidecarBursts) {
                e->bursts.back().second = act.rec_last;
            }
            e->t_last = act.t_last;
            e->end = act.end;
            event_limits(a, e);
            break;
        case TRIG_CLOSE:
            if (e == nullptr) break;
            e->t_last = act.t_last;
            e->end = act.end;
            event_close(a, e);
            break;
        }
    }
    return true;
}

static int armed_main(EngineLink* eng, const std::vector<std::string>& wanted, Armed* a, double poll_ms, void* stop_h,
                      const std::string& reg, const std::string& stop_file, const std::string& disarm_file) {
    StateFields st{};
    bool have = false;
    for (int k = 0; k < 100 && !have; ++k) {
        have = engine_state(eng, &st);
        if (!have) sleep_s(0.01);
    }
    if (!have) {
        say("the engine's state record stayed busy");
        return 1;
    }
    int code = 0;
    ResultsMap* rm = nullptr;
    do {
        if (wanted.empty()) {
            say("choose at least one recording stream");
            code = 1;
            break;
        }
        for (const std::string& want : wanted) {
            ArmedStream s{want, -1, 0, nullptr, nullptr, nullptr, want != "output"};
            s.map = open_wanted(eng, st, want, &s.slot);
            if (s.map == nullptr) {
                code = 1;
                break;
            }
            s.generation = st.streams[s.slot].generation;
            s.doc = yyjson_mut_doc_new(nullptr);
            s.info = stream_info(s.doc, s.slot, st.streams[s.slot]);
            if (want == "filtered") {
                yyjson_mut_obj_put(s.info, yyjson_mut_str(s.doc, "stream_mapping"), yyjson_mut_strcpy(s.doc, s.map->name.c_str()));
                yyjson_mut_obj_add_bool(s.doc, s.info, "filtered", true);
            }
            a->streams.push_back(s);
        }
        if (code != 0) break;
        // the triggers' indices are the input's (and the filtered input's, the same): its write count and its times
        for (const ArmedStream& s : a->streams)
            if (s.trigger_indices && a->trig == nullptr) a->trig = s.map;
        if (a->trig == nullptr) {
            int slot = -1;
            a->trig = open_wanted(eng, st, "input", &slot);
            a->own_trig = a->trig != nullptr;
            if (a->trig == nullptr) {
                code = 1;
                break;
            }
        }
        a->rate = a->trig->rate;
        int64_t n = 0;
        if (!py_round(a->pre * a->rate, &a->n_pre) || !py_round(a->post * a->rate, &n)) {
            say("the times before and after the trigger must be finite");
            code = 1;
            break;
        }
        a->n_post = std::max<int64_t>(n, 1);
        const std::string rname = field_text(st.results_mapping, sizeof(st.results_mapping));
        rm = rname.empty() ? nullptr : results_open(rname.c_str());
        if (rm == nullptr || results_slot(rm, "rec_trigger") == nullptr) {
            say("the engine has no recording trigger (a results mapping of another layout, or none)");
            code = 1;
            break;
        }
        uint64_t last_number = 0;
        a->j.n_post = a->n_post;
        a->j.once = a->mode == "once";
        a->j.arm_index = write_count(a->trig);
        // The engine answers code 83 at once and publishes the slot at its next poll: a recorder started right after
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
                (read ? "its slot's result " + std::to_string(first.number) + " says off" : "its slot has no result"));
            code = 1;
            break;
        }
        // the records whose first trigger came before the arming are taken as seen; one the engine found after the
        // arming index, published before this reading, is left for the join, which starts its event at the slot's
        // next publication, within 50 ms (race_audit.md, RACE-6)
        a->have_info = true;
        a->j.have = true;
        a->j.generation = a->info.generation;
        a->j.seen = trig_seen_at_arming(a->info.count, first.f64(), first.h.points / 2, a->j.arm_index);
        last_number = first.number;
        std::string list;
        for (size_t k = 0; k < wanted.size(); ++k) list += (k ? ", " : "") + wanted[k];
        say("armed " + std::string(a->j.once ? "for one event" : "repeatedly") + ": " + list + " to " +
            path_join(a->folder, a->name) + "-*; disarm with " + path_name(disarm_file) + " or recorder --disarm " +
            std::to_string(own_process_id()) + "; stop with Ctrl+C, " + path_name(stop_file) + ", or recorder --stop " +
            std::to_string(own_process_id()));
        uint64_t ev_next = engine_event_count(eng);
        double t_status = 0.0, t_check = 0.0;
        double t_anchor = mono_seconds() + 60.0;
        bool status_error = false;
        std::string err;
        for (;;) {
            std::vector<EventData> events;
            ev_next = engine_events(eng, ev_next, &events, nullptr);
            for (ArmedEvent* e : a->events)
                for (size_t k = 0; k < e->recs.size(); ++k) {
                    if (rec_ended(e->recs[k])) continue;
                    std::vector<EventData> mine;
                    for (const EventData& ev : events)
                        if (ev.stream == static_cast<uint32_t>(a->streams[k].slot) || ev.stream == kEngineWide)
                            mine.push_back(ev);
                    if (!mine.empty()) rec_add_events(e->recs[k], mine);
                }
            if (g_interrupted.load() || rec_stop_event_signalled(stop_h) || path_exists(stop_file)) {
                events_finish(a, "stopped");
                a->ended = "stopped";
            }
            if (a->ended.empty() && path_exists(disarm_file)) {  // Disarm: no new event; one in flight goes on
                path_unlink(disarm_file);
                if (a->j.armed || !a->disarmed) say("disarmed");
                a->j.armed = false;
                a->disarmed = true;
            }
            if (a->ended.empty() && !armed_read(a, rm, &last_number)) {
                events_finish(a, "write error");
                a->ended = "write error";
                code = 1;
            }
            for (ArmedEvent* e : a->events)
                for (StreamRecorder* r : e->recs) rec_poll(r);
            // The events whose recorders have all ended leave the list at once; their writers may still be writing
            // their queues to disk (up to the queue's 60 s by default). They are joined once each has finished,
            // oldest first, so that the names are listed in order: waiting for them here would stop the reading of
            // the trigger's records and the copying of every other event's frames (race_audit.md, RACE-7).
            for (size_t i = 0; i < a->events.size();) {
                ArmedEvent* e = a->events[i];
                bool done = true;
                for (StreamRecorder* r : e->recs) done = done && rec_ended(r);
                if (!done) {
                    ++i;
                    continue;
                }
                a->draining.push_back(e);
                a->events.erase(a->events.begin() + static_cast<std::ptrdiff_t>(i));
            }
            while (!a->draining.empty()) {
                ArmedEvent* e = a->draining.front();
                bool written = true;
                for (StreamRecorder* r : e->recs) written = written && rec_writer_done(r);
                if (!written) break;
                for (StreamRecorder* r : e->recs) {
                    rec_wait(r);
                    if (r->has_error) code = 1;
                }
                if (a->ended.empty())
                    for (StreamRecorder* r : e->recs)
                        if (r->has_error) a->ended = "write error";
                a->finished.push_back(e->base);
                ++a->events_done;
                for (StreamRecorder* r : e->recs) {
                    rec_free(r);
                    delete r;
                }
                delete e;
                a->draining.erase(a->draining.begin());
            }
            if (a->ended.empty() && a->events.empty() && a->draining.empty() && !a->j.armed)
                a->ended = a->disarmed ? "disarmed" : "complete";  // once: its event done; or the last number
            a->state = !a->ended.empty() ? "ended"
                       : !a->events.empty() || !a->draining.empty() ? (a->j.armed ? "recording"
                                                                       : "recording, disarmed")
                       : a->info.on == 0 ? "armed, no trigger set" : "armed";
            const double now = mono_seconds();
            if (now >= t_anchor) {
                t_anchor = now + 60.0;
                const RecTimeAnchor an = rec_time_anchor();
                for (ArmedEvent* e : a->events)
                    for (StreamRecorder* r : e->recs)
                        if (!rec_ended(r)) rec_add_anchor(r, an);
            }
            if (a->ended.empty() && now >= t_check) {  // once a second: the engine and the streams
                t_check = now + 1.0;
                StateFields now_st;
                const bool have_now = engine_state(eng, &now_st);
                for (const ArmedStream& s : a->streams)
                    if (have_now && (!now_st.streams[s.slot].in_use || now_st.streams[s.slot].generation != s.generation))
                        a->ended = "stream reopened";
                if (!engine_alive(eng)) a->ended = "engine stopped";
                if (!a->ended.empty()) events_finish(a, a->ended.c_str());
            }
            // the status four times a second, so that the panel's bar moves (Section 7.7)
            if (now >= t_status || !a->ended.empty()) {
                t_status = now + 0.25;
                yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
                std::string text = py_json(armed_status(d, a, false), 1);
                yyjson_mut_doc_free(d);
                const std::string status = path_join(a->folder, a->name + ".status.json");
                bool written = write_text(status + ".tmp", text, &err) && replace_file(status + ".tmp", status, &err) &&
                               write_text(reg + ".tmp", text, &err) && replace_file(reg + ".tmp", reg, &err);
                if (!written) {
                    if (!status_error) say("could not update recorder status: " + err);
                    status_error = true;
                } else {
                    status_error = false;
                }
            }
            if (!a->ended.empty() && a->events.empty() && a->draining.empty()) break;
            if (!a->ended.empty()) {  // ended with events still writing: let them drain
                for (ArmedEvent* e : a->events)
                    for (StreamRecorder* r : e->recs) rec_finish(r, a->ended.c_str());
            }
            sleep_s(poll_ms / 1000.0);
        }
    } while (false);
    // the end: every recorder finished, the last status beside the files (with every event's name); the events
    // still writing come first, being the older
    events_finish(a, a->ended.empty() ? "stopped" : a->ended.c_str());
    a->events.insert(a->events.begin(), a->draining.begin(), a->draining.end());
    a->draining.clear();
    for (ArmedEvent* e : a->events) {
        for (StreamRecorder* r : e->recs) {
            rec_wait(r);
            if (r->has_error) code = 1;
            rec_free(r);
            delete r;
        }
        a->finished.push_back(e->base);
        ++a->events_done;
        delete e;
    }
    a->events.clear();
    if (a->ended.empty()) a->ended = code ? "error" : "stopped";
    a->state = "ended";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    write_text(path_join(a->folder, a->name + ".status.json"), py_json(armed_status(d, a, true), 1), nullptr);
    yyjson_mut_doc_free(d);
    say(std::to_string(a->events_done) + " event" + (a->events_done == 1 ? "" : "s") + " recorded; ended: " + a->ended);
    for (ArmedStream& s : a->streams) {
        stream_close(s.map);
        yyjson_mut_doc_free(s.doc);
    }
    if (a->own_trig) stream_close(a->trig);
    if (rm != nullptr) results_close(rm);
    return code;
}

static int record_main(std::vector<Option>* opts) {
    std::string err;
    double seconds = 0.0, pre = 0.0, queue_seconds = 60.0, poll_ms = 30.0, post = 0.0;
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

    if (opt(opts, "--stop")->seen) {
        int64_t pid = 0;
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* sv = yyjson_mut_strcpy(md, opt(opts, "--stop")->value.c_str());
        yyjson_doc* sd = yyjson_mut_val_imut_copy(sv, nullptr);
        bool ok = py_int_of(yyjson_doc_get_root(sd), &pid);
        yyjson_doc_free(sd);
        yyjson_mut_doc_free(md);
        if (!ok) return usage_error("argument --stop: invalid int value: " + py_repr_str(opt(opts, "--stop")->value));
        if (!rec_stop_event_set(pid)) {
            say("no recorder with process " + std::to_string(pid));
            return 1;
        }
        say("asked recorder " + std::to_string(pid) + " to stop");
        return 0;
    }

    std::string streams = opt(opts, "--streams")->seen ? opt(opts, "--streams")->value : "input";
    std::string name = opt(opts, "--name")->seen ? opt(opts, "--name")->value : "";
    if (name.empty()) name = armed ? "rec" : local_time_text("rec-%Y%m%d-%H%M%S");
    std::string folder = py_path(opt(opts, "--dir")->seen ? opt(opts, "--dir")->value : recorder_default_dir());
    if (!rec_valid_name(name) || !std::isfinite(pre) || pre < 0 || !std::isfinite(queue_seconds) ||
        queue_seconds < 0 || !std::isfinite(poll_ms) || poll_ms <= 0 ||
        (has_seconds && (!std::isfinite(seconds) || seconds < 0)) || (armed && (!std::isfinite(post) || post <= 0))) {
        say("invalid recording name, duration, pre-roll, time after the trigger, queue length or poll interval");
        return 1;
    }
    if (!make_dirs(folder, &err)) {
        say("the folder cannot be made: " + err);
        return 1;
    }
    char why[200] = "";
    EngineLink* eng = engine_connect(first_chars("recorder " + name, 47).c_str(), why, sizeof(why));
    if (eng == nullptr) {
        say(std::string("no engine: ") + why);
        return 1;
    }
    const uint32_t pid = own_process_id();
    void* stop_h = rec_stop_event_create(pid);
    const std::string registry = recorder_registry();
    if (stop_h == nullptr || !make_dirs(registry, &err)) {
        say(stop_h == nullptr ? "the recorder's stop event could not be created" : "the status folder could not be made: " + err);
        engine_close(eng);
        rec_handle_close(stop_h);
        return 1;
    }
    const std::string reg = path_join(registry, std::to_string(pid) + ".json");
    const std::string stop_file = path_join(folder, name + ".stop");
    path_unlink(stop_file);  // a stop file left by an earlier recording of the same name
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
    std::vector<Recording> recs;
    int code = 0;
    do {  // record.py's try: every way out goes through the end below (its finally)
        StateFields st{};
        bool have = false;
        for (int k = 0; k < 100 && !have; ++k) {  // the state record is busy only while the engine rewrites it
            have = engine_state(eng, &st);
            if (!have) sleep_s(0.01);
        }
        if (!have) {
            say("the engine's state record stayed busy");
            code = 1;
            break;
        }
        std::vector<std::string> wanted = split_streams(streams);
        bool failed = wanted.empty();
        if (failed) say("choose at least one recording stream");
        for (const std::string& want : wanted) {
            int slot = -1;
            StreamMap* s = open_wanted(eng, st, want, &slot);
            if (s == nullptr) {
                failed = true;
                break;
            }
            const int64_t w = static_cast<int64_t>(s->v.ring.counts->write_count.load(std::memory_order_acquire));
            const int64_t rate = s->rate;
            const int64_t slack = static_cast<int64_t>(s->v.hdr->capacity_frames) -
                                  static_cast<int64_t>(s->v.hdr->largest_write_frames) - rate / 10;
            int64_t want_pre = 0, length = 0;
            if (!py_round(pre * static_cast<double>(rate), &want_pre) ||
                (has_seconds && !py_round(seconds * static_cast<double>(rate), &length))) {
                say("the length and the time before the start must be finite");
                stream_close(s);
                failed = true;
                break;
            }
            int64_t npre = want_pre;
            if (npre > (slack > 0 ? slack : 0)) npre = slack > 0 ? slack : 0;
            if (npre > w) npre = w;
            const int64_t first = w - npre;
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* info = stream_info(d, slot, st.streams[slot]);
            if (want == "filtered") {
                yyjson_mut_obj_put(info, yyjson_mut_str(d, "stream_mapping"), yyjson_mut_strcpy(d, s->name.c_str()));
                yyjson_mut_obj_add_bool(d, info, "filtered", true);
            }
            yyjson_mut_obj_add_real(d, info, "pre_seconds", static_cast<double>(npre) / static_cast<double>(rate));
            StreamRecorder* r = new StreamRecorder();
            const bool initialized = length <= INT64_MAX - first &&
                rec_init(r, &s->v, path_join(folder, name + "_" + want), first, has_seconds, first + length,
                         queue_seconds, info, 0);
            yyjson_mut_doc_free(d);
            if (!initialized) {
                rec_free(r);
                delete r;
                stream_close(s);
                say("the recorder could not initialize the stream reader");
                failed = true;
                break;
            }
            recs.push_back(Recording{r, slot, s});
        }
        if (failed) {
            code = 1;
            break;
        }
        for (Recording& x : recs) {
            if (!rec_start(x.r, &err)) {
                say(err);
                failed = true;
                break;
            }
        }
        if (failed) {
            code = 1;
            break;
        }
        std::string list;
        for (size_t k = 0; k < wanted.size(); ++k) list += (k ? ", " : "") + wanted[k];
        say("recording " + list + " to " + path_join(folder, name) + "_*; stop with Ctrl+C, " + path_name(stop_file) +
            ", or recorder --stop " + std::to_string(pid));
        uint64_t ev_next = engine_event_count(eng);
        double t_status = 0.0;
        double t_anchor = mono_seconds() + 60.0;  // an anchor of the packet clock against UTC every 60 s (Section 15.5)
        bool status_error = false;
        std::string how;
        for (;;) {
            bool any = false;
            for (Recording& x : recs) any = any || !rec_ended(x.r);
            if (!any) break;
            std::vector<EventData> events;
            ev_next = engine_events(eng, ev_next, &events, nullptr);
            for (Recording& x : recs) {
                if (rec_ended(x.r)) continue;
                std::vector<EventData> mine;
                for (const EventData& e : events)
                    if (e.stream == static_cast<uint32_t>(x.slot) || e.stream == kEngineWide) mine.push_back(e);
                if (!mine.empty()) rec_add_events(x.r, mine);
            }
            if (g_interrupted.load() || rec_stop_event_signalled(stop_h) || path_exists(stop_file)) {
                for (Recording& x : recs) {
                    rec_poll(x.r);
                    rec_finish(x.r, "stopped");
                }
                break;
            }
            for (Recording& x : recs) rec_poll(x.r);
            double now = mono_seconds();
            if (now >= t_anchor) {
                t_anchor = now + 60.0;
                const RecTimeAnchor a = rec_time_anchor();
                for (Recording& x : recs)
                    if (!rec_ended(x.r)) rec_add_anchor(x.r, a);
            }
            if (now >= t_status) {
                t_status = now + 1.0;
                StateFields now_st;
                bool have_now = engine_state(eng, &now_st);
                for (Recording& x : recs) {  // a reopened stream writes a new mapping: this recording's stream ended
                    if (!have_now || rec_ended(x.r)) continue;
                    const StreamStatus& g = now_st.streams[x.slot];
                    uint32_t gen = static_cast<uint32_t>(yyjson_mut_get_uint(yyjson_mut_obj_get(x.r->info, "generation")));
                    if (!g.in_use || g.generation != gen) {
                        rec_poll(x.r);
                        rec_finish(x.r, "stream reopened");
                    }
                }
                yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
                std::string text = py_json(status_obj(d, name, folder, &recs), 1);
                yyjson_mut_doc_free(d);
                const std::string status = path_join(folder, name + ".status.json");
                bool written = write_text(status + ".tmp", text, &err) &&
                               replace_file(status + ".tmp", status, &err) &&
                               write_text(reg + ".tmp", text, &err) && replace_file(reg + ".tmp", reg, &err);
                if (!written) {
                    if (!status_error) say("could not update recorder status: " + err);
                    status_error = true;
                } else {
                    status_error = false;
                }
                if (!engine_alive(eng)) how = "engine stopped";
                if (!how.empty()) {
                    for (Recording& x : recs) {
                        rec_poll(x.r);
                        rec_finish(x.r, how.c_str());
                    }
                }
            }
            sleep_s(poll_ms / 1000.0);
        }
    } while (false);
    // record.py's finally: let the writers finish, the last status beside the files, the registry file removed.
    for (Recording& x : recs) {
        rec_finish(x.r, "stopped");
        rec_wait(x.r);
        if (x.r->has_error) code = 1;
    }
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    write_text(path_join(folder, name + ".status.json"), py_json(status_obj(d, name, folder, &recs), 1), nullptr);
    for (Recording& x : recs) say(x.r->base_name + ": " + py_repr(rec_status(x.r, d)));
    yyjson_mut_doc_free(d);
    for (Recording& x : recs) {
        rec_free(x.r);
        delete x.r;
        stream_close(x.map);
    }
    path_unlink(reg);
    path_unlink(reg + ".tmp");
    path_unlink(path_join(folder, name + ".status.json.tmp"));
    path_unlink(stop_file);
    engine_close(eng);
    rec_handle_close(stop_h);
    return code;
}

// The program. Android's app loads the recorder as a shared library, which has no main, and its recorder service calls
// the program as scm_recorder_main on a thread of the recorder's own process (framework_plan.md, Section 159.10);
// everywhere else, the program from adb's shell on Android included, it is main as before.
#if defined(SCM_PROGRAM_LIBRARY)
extern "C" int scm_recorder_main(int argc, char** argv) {
#else
int main(int argc, char** argv) {
#endif
    crash_report_install();  // a crash's exception and stack in the log, best effort (crash_report.h)
    std::vector<std::string> args;
#ifdef _WIN32
    (void)argc;
    (void)argv;
    int n = 0;
    wchar_t** w = CommandLineToArgvW(GetCommandLineW(), &n);
    for (int i = 1; i < n; ++i) {
        int len = WideCharToMultiByte(CP_UTF8, 0, w[i], -1, nullptr, 0, nullptr, nullptr);
        std::string s(static_cast<size_t>(len), '\0');
        if (len > 0) {
            WideCharToMultiByte(CP_UTF8, 0, w[i], -1, s.data(), len, nullptr, nullptr);
            s.pop_back();
        }
        args.push_back(s);
    }
    LocalFree(w);
    SetConsoleCtrlHandler(on_console, TRUE);
#else
    for (int i = 1; i < argc; ++i) args.push_back(argv[i]);
    std::signal(SIGINT, on_sigint);
#endif
    std::vector<Option> opts = {{"--streams", "", false}, {"--seconds", "", false},       {"--pre", "", false},
                                {"--dir", "", false},     {"--name", "", false},          {"--queue-seconds", "", false},
                                {"--poll-ms", "", false}, {"--stop", "", false},          {"--export", "", false},
                                {"--format", "", false},  {"--out", "", false},           {"--help", "", false},
                                {"--trigger", "", false}, {"--post", "", false},          {"--disarm", "", false},
                                {"--instance", "", false}};
    std::vector<std::string> positional;
    std::string err;
    for (const std::string& a : args)
        if (a == "-h" || a == "--help") {
            print_help();
            return 0;
        }
    if (!parse_args(args, &opts, &positional, &err)) return usage_error(err);
    if (!positional.empty()) return usage_error("unrecognized arguments: " + positional[0]);
    // --instance K: the engine of instance K and its gateway's list (framework_plan.md, Sections 148 and 179.5), set
    // before anything attaches to the engine
    if (const Option* in = opt(&opts, "--instance"); in->seen) {
        int64_t k = 0;
        if (!int_text(in->value, &k))
            return usage_error("argument --instance: invalid int value: " + py_repr_str(in->value));
        if (k < 1 || k > 100) return usage_error("argument --instance: the instance must be from 1 to 100");
        gw_set_instance(static_cast<unsigned>(k));
    }
    if (opt(&opts, "--export")->seen) return export_main(&opts);
    return record_main(&opts);
}
