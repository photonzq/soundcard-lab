// The recorder program: a port of frontend/recorder/record.py and export.py (notes/framework/recording.md, Sections
// 3.3, 5 and 6; notes/framework/interfaces.md, Section 15.5), so that a machine without Python records the engine's
// input, output or both in a process of its own, with the same command line, files, status and ways to stop.
//
//     recorder [--streams input,output] [--seconds T] [--pre S] [--dir DIR] [--name NAME]
//              [--queue-seconds Q] [--poll-ms P]
//     recorder --stop PID
//     recorder --export NAME_input.json [--format auto|wav|rf64] [--out FILE]
//
// Each stream gets three files in DIR: NAME_<stream>.f32 (frames), NAME_<stream>.blocks (block records) and
// NAME_<stream>.json (sidecar). The recording starts S seconds in the past (at most the ring's slack) and lasts T
// seconds, or until it is stopped: by Ctrl+C, by a file NAME.stop in DIR, by `recorder --stop PID` (a named event
// Local\scm-rec-stop-PID), or when the engine stops. While it runs, NAME.status.json in DIR and PID.json in
// %LOCALAPPDATA%\soundcard-recorder hold its status, so that a gateway can find it. `--export` writes a recording's
// samples as WAV (32-bit float) or, past the WAV limit, as RF64 beside them, as export.py does.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "engine_link.h"
#include "record_files.h"
#include "recorder_core.h"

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
                 "       recorder --export SIDECAR [--format {auto,wav,rf64}] [--out OUT]\n"
                 "recorder: error: %s\n",
                 err.c_str());
    return 2;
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
    yyjson_mut_val* arr = yyjson_mut_obj_add_arr(d, o, "streams");
    for (Recording& x : *recs) yyjson_mut_arr_append(arr, rec_status(x.r, d));
    return o;
}

static int record_main(std::vector<Option>* opts) {
    std::string err;
    double seconds = 0.0, pre = 0.0, queue_seconds = 60.0, poll_ms = 30.0;
    bool has_seconds = opt(opts, "--seconds")->seen;
    if (!float_opt(opt(opts, "--seconds"), &seconds, &err) || !float_opt(opt(opts, "--pre"), &pre, &err) ||
        !float_opt(opt(opts, "--queue-seconds"), &queue_seconds, &err) ||
        !float_opt(opt(opts, "--poll-ms"), &poll_ms, &err))
        return usage_error(err);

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
    if (name.empty()) name = local_time_text("rec-%Y%m%d-%H%M%S");
    std::string folder = py_path(opt(opts, "--dir")->seen ? opt(opts, "--dir")->value : recorder_default_dir());
    if (!rec_valid_name(name) || !std::isfinite(pre) || pre < 0 || !std::isfinite(queue_seconds) ||
        queue_seconds < 0 || !std::isfinite(poll_ms) || poll_ms <= 0 ||
        (has_seconds && (!std::isfinite(seconds) || seconds < 0))) {
        say("invalid recording name, duration, pre-roll, queue length or poll interval");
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
        std::vector<std::string> wanted;
        {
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
        }
        bool failed = wanted.empty();
        if (failed) say("choose at least one recording stream");
        for (const std::string& want : wanted) {
            uint32_t direction;
            if (want == "input" || want == "filtered") direction = DIR_CAPTURE;
            else if (want == "output") direction = DIR_RENDER;
            else {
                say("no stream named " + py_repr_str(want) + " (input, output or filtered)");
                failed = true;
                break;
            }
            int slot = -1;
            uint32_t count = st.stream_count < kMaxStreams ? st.stream_count : kMaxStreams;
            for (uint32_t i = 0; i < count && slot < 0; ++i)
                if (st.streams[i].in_use && st.streams[i].direction == direction) slot = static_cast<int>(i);
            if (slot < 0) {
                say("the engine has no " + want + " stream");
                failed = true;
                break;
            }
            StreamMap* s = nullptr;
            std::string mapping = field_text(st.streams[slot].stream_mapping, sizeof(st.streams[slot].stream_mapping));
            if (want == "filtered") {  // the filtered stream beside the input's (interfaces.md, Section 20.2)
                size_t at = mapping.find("-str-");
                std::string name_f = at == std::string::npos ? mapping : mapping.substr(0, at) + "-flt-" +
                                                                             mapping.substr(at + 5);
                s = stream_open(name_f.c_str());
                if (s == nullptr) {
                    say("the engine has no filtered input stream");
                    failed = true;
                    break;
                }
            } else {
                StateFields now;  // the slot's mapping from the state record as it is now (Engine.stream)
                if (!engine_state(eng, &now) || !now.streams[slot].in_use) {
                    say("stream slot " + std::to_string(slot) + " is not in use");
                    failed = true;
                    break;
                }
                std::string m = field_text(now.streams[slot].stream_mapping, sizeof(now.streams[slot].stream_mapping));
                s = stream_open(m.c_str());
                if (s == nullptr) {
                    say(m + ": not a stream mapping of this layout");
                    failed = true;
                    break;
                }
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

int main(int argc, char** argv) {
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
                                {"--format", "", false},  {"--out", "", false},           {"--help", "", false}};
    std::vector<std::string> positional;
    std::string err;
    for (const std::string& a : args)
        if (a == "-h" || a == "--help") {
            usage_error("help asked for");
            return 0;
        }
    if (!parse_args(args, &opts, &positional, &err)) return usage_error(err);
    if (!positional.empty()) return usage_error("unrecognized arguments: " + positional[0]);
    if (opt(&opts, "--export")->seen) return export_main(&opts);
    return record_main(&opts);
}
