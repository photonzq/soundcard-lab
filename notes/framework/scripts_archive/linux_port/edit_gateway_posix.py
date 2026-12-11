"""The compiled gateway and the recorder on Linux (framework plan, Section 37.4; interfaces.md, Section 27.5): the
engine's directory /scm-<uid>-engine, the recorder started with posix_spawn and reaped, SIGTERM as its stop (sent only
to a registered recorder), its status folder in the user's runtime folder, and SIGINT and SIGTERM stopping the
gateway. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "gateway"


def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (rel, old[:70])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


# ---- engine_link.cpp: the directory's name ----------------------------------------------------------------------------
edit("src/engine_link.cpp",
     """// The directory mapping's fixed name: the engine's name prefix (engine_host.h, kNamePrefix) and "-engine", as
// engine_dir_name() writes it.
static const char* kDirectoryName = "Local\\\\scm-engine";
""",
     """// The directory mapping's fixed name: the engine's name prefix (platform.h, plat_name_prefix) and "-engine", as
// engine_dir_name() writes it: Local\\scm-engine on Windows, /scm-<uid>-engine on Linux (interfaces.md, Section 27.1).
static const char* directory_name() {
#ifdef _WIN32
    return "Local\\\\scm-engine";
#else
    static char name[48];
    if (name[0] == 0) std::snprintf(name, sizeof(name), "/scm-%u-engine", static_cast<unsigned>(getuid()));
    return name;
#endif
}
""")
edit("src/engine_link.cpp", "shm_open_existing(&e->dir, kDirectoryName, why, sizeof(why))",
     "shm_open_existing(&e->dir, directory_name(), why, sizeof(why))")

# ---- record_files.h / .cpp: status folder, stop and the recorder's process on Linux -----------------------------------
edit("src/record_files.h",
     "// The status folder (record.py, REGISTRY): soundcard-recorder in %LOCALAPPDATA%, or in the home folder without it.\n",
     "// The status folder (record.py, REGISTRY): soundcard-recorder in %LOCALAPPDATA% on Windows, or in the home folder\n"
     "// without it; on Linux in the user's runtime folder $XDG_RUNTIME_DIR (/run/user/<uid>, emptied at logout), or in\n"
     "// ~/.local/state without it.\n")
edit("src/record_files.h",
     """// The named event Local\\scm-rec-stop-PID (record.py, stop_event): created by the recorder (manual reset), set by
// `--stop PID` and by the gateway. rec_stop_event_set returns false when no recorder of that process takes a stop.
void* rec_stop_event_create(uint32_t pid);
bool rec_stop_event_signalled(void* h);
bool rec_stop_event_set(int64_t pid);
void rec_handle_close(void* h);
""",
     """// The recorder's stop (record.py, stop_event): on Windows the named event Local\\scm-rec-stop-PID, created by the
// recorder (manual reset) and set by `--stop PID` and by the gateway; on Linux SIGTERM, which the recorder catches,
// sent only to a process that registered as a recorder in the status folder (interfaces.md, Section 27.5).
// rec_stop_event_set returns false when no recorder of that process takes a stop.
void* rec_stop_event_create(uint32_t pid);
bool rec_stop_event_signalled(void* h);
bool rec_stop_event_set(int64_t pid);
// Closes a stop handle or a recorder's process handle. On Linux a recorder that has not ended yet is waited for by a
// thread of its own, so that it leaves no zombie.
void* rec_child_handle(int64_t pid);           // Linux: the handle of a child process started by the gateway
bool rec_child_running(void* h, uint32_t* code);  // Linux: false once it ended, with its exit code
void rec_handle_close(void* h);
""")

edit("src/record_files.cpp",
     "#include <signal.h>\n#include <sys/stat.h>\n#include <unistd.h>\n",
     "#include <signal.h>\n#include <sys/stat.h>\n#include <sys/wait.h>\n#include <unistd.h>\n\n#include <thread>\n")
edit("src/record_files.cpp",
     """std::string recorder_registry() {
    std::string base;
    if (!env_text("LOCALAPPDATA", &base)) base = py_path(home_dir());
    return path_join(base, "soundcard-recorder");
}""",
     """std::string recorder_registry() {
    std::string base;
#ifdef _WIN32
    if (!env_text("LOCALAPPDATA", &base)) base = py_path(home_dir());
#else
    if (!env_text("XDG_RUNTIME_DIR", &base) || base.empty()) base = path_join(path_join(home_dir(), ".local"), "state");
#endif
    return path_join(base, "soundcard-recorder");
}""")
edit("src/record_files.cpp",
     """void* rec_stop_event_create(uint32_t pid) {
#ifdef _WIN32
    return CreateEventW(nullptr, TRUE, FALSE, stop_event_name(pid).c_str());
#else
    (void)pid;
    return nullptr;  // no named events: the recorder stops by its stop file or Ctrl+C
#endif
}

bool rec_stop_event_signalled(void* h) {
#ifdef _WIN32
    return h != nullptr && WaitForSingleObject(static_cast<HANDLE>(h), 0) == WAIT_OBJECT_0;
#else
    (void)h;
    return false;
#endif
}

bool rec_stop_event_set(int64_t pid) {
#ifdef _WIN32
    HANDLE h = OpenEventW(EVENT_MODIFY_STATE, FALSE, stop_event_name(pid).c_str());
    if (h == nullptr) return false;
    SetEvent(h);
    CloseHandle(h);
    return true;
#else
    (void)pid;
    return false;
#endif
}
""",
     """#ifndef _WIN32
// Linux: the handles of the stop and of a child process, told apart by their kind.
namespace {
struct PosixHandle {
    int kind;  // 1: the recorder's stop, 2: a child process
    pid_t pid;
    bool ended;
    uint32_t code;
};
std::atomic<bool> g_term{false};
void on_term(int) { g_term.store(true); }  // a lock-free atomic store is safe in a signal handler
}  // namespace
#endif

void* rec_stop_event_create(uint32_t pid) {
#ifdef _WIN32
    return CreateEventW(nullptr, TRUE, FALSE, stop_event_name(pid).c_str());
#else
    (void)pid;
    struct sigaction sa = {};
    sa.sa_handler = on_term;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_RESTART;
    if (sigaction(SIGTERM, &sa, nullptr) != 0) return nullptr;
    return new PosixHandle{1, 0, false, 0};
#endif
}

bool rec_stop_event_signalled(void* h) {
#ifdef _WIN32
    return h != nullptr && WaitForSingleObject(static_cast<HANDLE>(h), 0) == WAIT_OBJECT_0;
#else
    return h != nullptr && g_term.load();
#endif
}

bool rec_stop_event_set(int64_t pid) {
#ifdef _WIN32
    HANDLE h = OpenEventW(EVENT_MODIFY_STATE, FALSE, stop_event_name(pid).c_str());
    if (h == nullptr) return false;
    SetEvent(h);
    CloseHandle(h);
    return true;
#else
    // Only a recorder takes the stop: its status file names it, and its program is the recorder. SIGTERM to any other
    // process of the user's would end it.
    if (pid <= 0 || pid > INT32_MAX || !path_is_file(path_join(recorder_registry(), std::to_string(pid) + ".json")))
        return false;
    char comm_path[48], comm[32] = "";
    std::snprintf(comm_path, sizeof(comm_path), "/proc/%lld/comm", static_cast<long long>(pid));
    if (FILE* f = std::fopen(comm_path, "r")) {
        if (std::fgets(comm, sizeof(comm), f) == nullptr) comm[0] = 0;
        std::fclose(f);
    }
    if (std::strncmp(comm, "recorder", 8) != 0) return false;
    return kill(static_cast<pid_t>(pid), SIGTERM) == 0;
#endif
}

void* rec_child_handle(int64_t pid) {
#ifdef _WIN32
    (void)pid;
    return nullptr;
#else
    return new PosixHandle{2, static_cast<pid_t>(pid), false, 0};
#endif
}

bool rec_child_running(void* h, uint32_t* code) {
#ifdef _WIN32
    (void)h;
    (void)code;
    return false;
#else
    PosixHandle* p = static_cast<PosixHandle*>(h);
    if (p == nullptr || p->kind != 2) return false;
    if (!p->ended) {
        int status = 0;
        const pid_t r = waitpid(p->pid, &status, WNOHANG);
        if (r == 0) return true;
        p->ended = true;
        p->code = r == p->pid && WIFEXITED(status) ? static_cast<uint32_t>(WEXITSTATUS(status))
                  : r == p->pid && WIFSIGNALED(status) ? 128u + static_cast<uint32_t>(WTERMSIG(status))
                                                       : 1u;
    }
    *code = p->code;
    return false;
#endif
}
""")
edit("src/record_files.cpp",
     """void rec_handle_close(void* h) {
#ifdef _WIN32
    if (h != nullptr) CloseHandle(static_cast<HANDLE>(h));
#else
    (void)h;
#endif
}""",
     """void rec_handle_close(void* h) {
#ifdef _WIN32
    if (h != nullptr) CloseHandle(static_cast<HANDLE>(h));
#else
    PosixHandle* p = static_cast<PosixHandle*>(h);
    if (p == nullptr) return;
    if (p->kind == 2 && !p->ended) {
        const pid_t pid = p->pid;
        std::thread([pid] {
            int status = 0;
            while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
            }
        }).detach();
    }
    delete p;
#endif
}""")

# ---- record.cpp: start the recorder with posix_spawn ------------------------------------------------------------------
edit("src/record.cpp",
     "#ifdef _WIN32\n#include <windows.h>\n#endif\n\nnamespace {",
     "#ifdef _WIN32\n#include <windows.h>\n#else\n#include <fcntl.h>\n#include <signal.h>\n#include <spawn.h>\n"
     "#include <unistd.h>\nextern char** environ;\n#endif\n\nnamespace {")
edit("src/record.cpp",
     """#else
    (void)process;
    *error = "The recorder requires the Windows engine.";
    return 0;
#endif
}""",
     """#else
    // The recorder beside the gateway's own program, its output into NAME.log (a new file), no input, in a session of
    // its own so that the gateway's Ctrl+C does not reach it, with the default signal mask and dispositions.
    char self[4096];
    const ssize_t len = readlink("/proc/self/exe", self, sizeof(self) - 1);
    if (len <= 0) {
        *error = "The gateway executable's folder could not be found.";
        return 0;
    }
    self[len] = 0;
    const auto executable = fs::path(self).parent_path() / "recorder";
    const auto log_path = fs_path(path_join(job.folder, job.name + ".log"));
    const int log = open(log_path.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0644);
    if (log < 0) {
        const int code = errno;
        *error = code == EEXIST ? "A recording named " + job.name + " is already in " + job.folder + "."
                                : "The recorder's log could not be opened: " + py_oserror(code, fs_text(log_path));
        return 0;
    }
    const int input = open("/dev/null", O_RDONLY | O_CLOEXEC);
    // name=value for strings, so that a path or recording name beginning with a hyphen stays a value.
    std::vector<std::string> args = {executable.string(), "--streams=" + cfg.streams, "--dir=" + job.folder,
                                     "--name=" + job.name, "--pre", py_format_g(cfg.pre, 6)};
    if (est.seconds) {
        args.push_back("--seconds");
        args.push_back(py_format_g(*est.seconds, 6));
    }
    std::vector<char*> argv;
    for (auto& a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    posix_spawn_file_actions_t files;
    posix_spawn_file_actions_init(&files);
    if (input >= 0) posix_spawn_file_actions_adddup2(&files, input, 0);
    posix_spawn_file_actions_adddup2(&files, log, 1);
    posix_spawn_file_actions_adddup2(&files, log, 2);
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    sigset_t none, defaults;
    sigemptyset(&none);
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGPIPE);
    sigaddset(&defaults, SIGINT);
    sigaddset(&defaults, SIGTERM);
    posix_spawnattr_setsigmask(&attr, &none);
    posix_spawnattr_setsigdefault(&attr, &defaults);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSID | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_SETSIGDEF);
    pid_t pid = 0;
    const int failure = posix_spawn(&pid, executable.c_str(), &files, &attr, argv.data(), environ);
    posix_spawnattr_destroy(&attr);
    posix_spawn_file_actions_destroy(&files);
    if (input >= 0) close(input);
    close(log);
    if (failure != 0) {
        path_unlink(fs_text(log_path));
        *error = "The recorder did not start: " + py_oserror(failure, fs_text(executable));
        return 0;
    }
    *process = rec_child_handle(pid);
    return static_cast<uint32_t>(pid);
#endif
}""")
edit("src/record.cpp",
     """#else
    (void)process;
    (void)code;
    return false;
#endif
}""",
     """#else
    return rec_child_running(process, code);
#endif
}""")

# ---- main.cpp: SIGINT and SIGTERM stop the gateway ---------------------------------------------------------------------
edit("src/main.cpp",
     """    return TRUE;
}
#endif
""",
     """    return TRUE;
}
#else
#include <csignal>
#include <pthread.h>
#include <signal.h>
#include <thread>
// SIGINT and SIGTERM are blocked in every thread and taken by a thread of their own, which may lock the gateway's
// state as a signal handler may not. SIGPIPE, from a page that went away while the server wrote to it, is ignored.
static void stop_on_signals() {
    std::signal(SIGPIPE, SIG_IGN);
    sigset_t set;
    sigemptyset(&set);
    sigaddset(&set, SIGINT);
    sigaddset(&set, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &set, nullptr);
    std::thread([set] {
        int sig = 0;
        sigwait(&set, &sig);
        gw_lock();
        G->quit = true;
        gw_unlock();
    }).detach();
}
#endif
""")
edit("src/main.cpp",
     "    gw_init(fps);\n    char err[160];\n",
     "#ifndef _WIN32\n    stop_on_signals();  // before the server starts its threads, which inherit the mask\n#endif\n"
     "    gw_init(fps);\n    char err[160];\n")
print("ok")
