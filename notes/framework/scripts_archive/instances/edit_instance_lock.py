r"""One-off edit: plan Section 161's cases A and D1 as the user chose them. A: each engine takes the lock of its instance
at its first step and holds it until it ends, and an engine that finds the lock held ends with exit code 3; the
launcher tests the lock before it reads the directory, waits for its own engine's mark before it starts the gateway,
and on exit code 3 picks again. D1: the engine catches Ctrl+C from before the FFT wisdom, and a stop during the wisdom
ends it there, with 'stopped'.

engine/src/platform.h, platform_posix.cpp, platform_win.cpp: plat_lock_take, plat_lock_held, plat_lock_taken_by (Linux:
  flock on a file in /dev/shm opened by shm_open, close-on-exec, holding the holder's process number; Windows: a named
  mutex, and an event "<name>-<pid>" that marks the holder).
engine/src/engine_dir.h, engine_dir.cpp: the lock's name (the directory's with "-lock"), engine_dir_claim,
  engine_dir_claimed, engine_dir_claimed_by.
engine/apps/engine_main.cpp: plat_init before the FFT wisdom, the claim and exit code 3, the stop test after the wisdom.
launcher/launcher.cpp: pick_instance tests the lock; wait_claim (both systems); the pick, the engine's start and the
  wait in a loop that picks again on exit code 3.
engine/diagnostics/platform_checks.cpp: the lock's checks.
packaging/package_check_linux.py, package_check_windows.py: a second engine on an instance in use (13 and 11).
notes/framework/interfaces.md: Section 3's paragraph on instances.

Arguments: the repository root (every file edited in place), or --file PATH KEY to edit one file of a copy (KEY:
platform_h, platform_posix, platform_win, engine_dir_h, engine_dir_cpp, engine_main, launcher, platform_checks,
check_linux, check_windows, interfaces). Each old text must occur exactly once.
"""
import sys
from pathlib import Path

PLATFORM_H = [
    ("bool plat_process_alive(uint32_t pid);\n",
     """bool plat_process_alive(uint32_t pid);

// The lock of one instance of the program (framework_plan.md, Section 161, case A), which its engine takes at its first
// step and holds until it ends; the system lets it go when the process ends in any way, a crash included. On Linux a
// file in /dev/shm (named as a shared-memory object, with the leading slash) locked with flock, its descriptor
// close-on-exec, holding the holder's process number; on Windows a named mutex, with an event "<name>-<pid>" that marks
// the holder. plat_lock_take takes it, trying a few times within 100 ms since a launcher's test holds it for a moment,
// and keeps it until the process ends: 1 taken, 0 held by another process, -1 failed (err).
int plat_lock_take(const char* name, char* err, size_t errlen);
// Whether another process holds the lock now: taken and let go at once when it is free.
bool plat_lock_held(const char* name);
// Whether process pid has taken the lock, by the mark plat_lock_take leaves (the launcher waits for its engine's).
bool plat_lock_taken_by(const char* name, uint32_t pid);
"""),
]

PLATFORM_POSIX = [
    ("#include <cstdio>\n#include <ctime>\n", "#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n#include <ctime>\n"),
    ("#include <unistd.h>\n", "#include <fcntl.h>\n#include <sys/file.h>\n#include <sys/mman.h>\n#include <unistd.h>\n"),
    ("""    return kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM;
}
""", """    return kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM;
}

int plat_lock_take(const char* name, char* err, size_t errlen) {
    // shm_open opens the file /dev/shm/<name without its slash> close-on-exec, so that no program this one starts
    // keeps the lock after it ends (flock's lock belongs to the open file, which a child's copy of the descriptor
    // would share)
    const int fd = shm_open(name, O_RDWR | O_CREAT, 0600);
    if (fd < 0) {
        std::snprintf(err, errlen, "the instance's lock %s could not be opened: %s", name, std::strerror(errno));
        return -1;
    }
    for (int i = 0; i < 5; ++i) {
        if (flock(fd, LOCK_EX | LOCK_NB) == 0) {
            char text[16];
            const int n = std::snprintf(text, sizeof(text), "%u\\n", static_cast<unsigned>(getpid()));
            const bool marked = ftruncate(fd, 0) == 0 && pwrite(fd, text, static_cast<size_t>(n), 0) == n;
            (void)marked;  // the mark tells the launcher that this process holds the lock; the lock holds without it
            return 1;      // the descriptor stays open, and the lock held, until the process ends
        }
        if (errno != EWOULDBLOCK) {
            std::snprintf(err, errlen, "the instance's lock %s could not be taken: %s", name, std::strerror(errno));
            close(fd);
            return -1;
        }
        plat_sleep_ms(20);
    }
    close(fd);
    return 0;
}

bool plat_lock_held(const char* name) {
    const int fd = shm_open(name, O_RDWR, 0600);
    if (fd < 0) return false;  // no lock file: no engine has taken it
    const bool held = flock(fd, LOCK_EX | LOCK_NB) != 0 && errno == EWOULDBLOCK;
    close(fd);  // lets go of the lock if this test took it
    return held;
}

bool plat_lock_taken_by(const char* name, uint32_t pid) {
    const int fd = shm_open(name, O_RDONLY, 0600);
    if (fd < 0) return false;
    char text[16] = {};
    const ssize_t n = pread(fd, text, sizeof(text) - 1, 0);
    close(fd);
    return n > 0 && std::strtoul(text, nullptr, 10) == pid;
}
"""),
]

PLATFORM_WIN = [
    ("#include <cstring>\n", "#include <cstring>\n#include <cwchar>\n"),
    ("""    const bool alive = WaitForSingleObject(h, 0) == WAIT_TIMEOUT;
    CloseHandle(h);
    return alive;
}
""", """    const bool alive = WaitForSingleObject(h, 0) == WAIT_TIMEOUT;
    CloseHandle(h);
    return alive;
}

int plat_lock_take(const char* name, char* err, size_t errlen) {
    wchar_t w[128];
    if (!plat_utf8_to_wide(name, w, 128)) {
        std::snprintf(err, errlen, "the instance's lock name %s is too long", name);
        return -1;
    }
    HANDLE h = CreateMutexW(nullptr, FALSE, w);
    if (h == nullptr) {
        std::snprintf(err, errlen, "the instance's lock %s could not be made (Windows error %lu)", name,
                      GetLastError());
        return -1;
    }
    for (int i = 0; i < 5; ++i) {
        const DWORD r = WaitForSingleObject(h, 0);
        if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) {  // abandoned: an engine before this one ended holding it
            // owned by this thread, its handle open, until the process ends; the event marks the holder
            wchar_t ev[160];
            std::swprintf(ev, 160, L"%ls-%lu", w, static_cast<unsigned long>(GetCurrentProcessId()));
            CreateEventW(nullptr, TRUE, TRUE, ev);  // kept open until the process ends
            return 1;
        }
        if (r != WAIT_TIMEOUT) {
            std::snprintf(err, errlen, "the instance's lock %s could not be taken (Windows error %lu)", name,
                          GetLastError());
            CloseHandle(h);
            return -1;
        }
        Sleep(20);
    }
    CloseHandle(h);
    return 0;
}

bool plat_lock_held(const char* name) {
    wchar_t w[128];
    if (!plat_utf8_to_wide(name, w, 128)) return false;
    HANDLE h = OpenMutexW(SYNCHRONIZE | MUTEX_MODIFY_STATE, FALSE, w);
    if (h == nullptr) return false;  // no such mutex: no engine has it
    const DWORD r = WaitForSingleObject(h, 0);
    if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) ReleaseMutex(h);
    CloseHandle(h);
    return r == WAIT_TIMEOUT;
}

bool plat_lock_taken_by(const char* name, uint32_t pid) {
    wchar_t w[128], ev[160];
    if (!plat_utf8_to_wide(name, w, 128)) return false;
    std::swprintf(ev, 160, L"%ls-%lu", w, static_cast<unsigned long>(pid));
    HANDLE h = OpenEventW(SYNCHRONIZE, FALSE, ev);
    if (h == nullptr) return false;
    CloseHandle(h);
    return true;
}
"""),
]

ENGINE_DIR_H = [
    ("void engine_dir_withdraw(SharedMapping* m, uint32_t pid);\n",
     r"""void engine_dir_withdraw(SharedMapping* m, uint32_t pid);

// The lock of instance `instance` (framework_plan.md, Section 161, case A): the directory's name with "-lock" added,
// /scm-<uid>-engine-lock on Linux and Local\scm-engine-lock on Windows for instance 1. The engine takes it at its first
// step and holds it until it ends, so that a second engine on the instance refuses instead of writing over the first's
// directory; the launcher tests it before it reads the directory, and waits for its engine's mark (platform.h).
void engine_dir_lock_name_for(unsigned instance, char* out, size_t len);
// Engine: take this instance's lock (plat_lock_take): 1 taken, 0 held by another engine, -1 failed (err).
int engine_dir_claim(unsigned instance, char* err, size_t errlen);
// Launcher: whether another process holds the instance's lock now.
bool engine_dir_claimed(unsigned instance);
// Launcher: whether process pid, its engine, has taken the instance's lock.
bool engine_dir_claimed_by(unsigned instance, uint32_t pid);
"""),
]

ENGINE_DIR_CPP = [
    ('#include "seqlock.h"\n', '#include "platform.h"\n#include "seqlock.h"\n'),
    ("""        if (m->name[0] != 0) shm_unlink(m->name);
#endif
    }
    shm_close(m);
}
""", """        if (m->name[0] != 0) shm_unlink(m->name);
#endif
    }
    shm_close(m);
}

void engine_dir_lock_name_for(unsigned instance, char* out, size_t len) {
    char dir[64];
    engine_dir_name_for(instance, dir, sizeof(dir));
    std::snprintf(out, len, "%s-lock", dir);
}

int engine_dir_claim(unsigned instance, char* err, size_t errlen) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_take(name, err, errlen);
}

bool engine_dir_claimed(unsigned instance) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_held(name);
}

bool engine_dir_claimed_by(unsigned instance, uint32_t pid) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_taken_by(name, pid);
}
"""),
]

ENGINE_MAIN = [
    ("""    engine_dir_set_instance(o.instance);
    if (o.instance > 1) std::printf("instance %u\\n", o.instance);
""", """    engine_dir_set_instance(o.instance);
    if (o.instance > 1) std::printf("instance %u\\n", o.instance);
    // Ctrl+C is caught from here on, before the FFT wisdom, so that a stop during the start ends the engine in order
    // (framework_plan.md, Section 161, case D1).
    char err[256];
    if (!plat_init(&g_stop, err, sizeof(err))) {
        std::printf("%s\\n", err);
        return 1;
    }
    // The instance's lock, held until the engine ends (Section 161, case A): a second engine on this instance stops
    // here, with exit code 3, instead of writing over the first engine's directory.
    {
        const int claim = engine_dir_claim(o.instance, err, sizeof(err));
        if (claim == 0) {
            std::printf("instance %u is in use by another engine (its lock is held); this engine stops (exit code 3)\\n",
                        o.instance);
            plat_done();
            return 3;
        }
        if (claim < 0) std::printf("%s; the engine goes on without it\\n", err);
    }
"""),
    ("""    g_rate_req[0] = g_rate_req[1] = o.rate;
    g_buffer_req[0] = g_buffer_req[1] = o.buffer_ms;
    char err[256];
    if (!plat_init(&g_stop, err, sizeof(err))) {
        std::printf("%s\\n", err);
        return 1;
    }
""", """    // A stop during the FFT wisdom ends the engine here, before it has made anything (Section 161, case D1); a later
    // one ends the run loop at once, and the engine then stops as it always does.
    if (g_stop.load()) {
        std::printf("stopped\\n");
        plat_done();
        return 0;
    }
    g_rate_req[0] = g_rate_req[1] = o.rate;
    g_buffer_req[0] = g_buffer_req[1] = o.buffer_ms;
"""),
]

LAUNCHER = [
    ("static const int kBrowserSeconds = 10;  // how long the launcher waits for the page; past it no page is named\n",
     "static const int kBrowserSeconds = 10;  // how long the launcher waits for the page; past it no page is named\n"
     "static const int kClaimSeconds = 10;    // how long it waits for its engine's lock (Section 161) before going on\n"),
    ("""// The instance this launcher serves (framework_plan.md, Sections 148.4 and 148.7), 0 when every one from 1 to the
// limit is taken: the first whose directory names no live engine (*reuse 0: a new engine is started for it), or whose
// live engine was started by hand, as start.ps1 and the checks start one (*reuse that engine's process: used and left
// running). A live engine that another launcher started belongs to that launcher: the next instance is tried.
static unsigned pick_instance(unsigned limit, uint32_t* reuse) {
    for (unsigned k = 1; k <= limit; ++k) {
        const uint32_t pid = running_engine(k);
        if (pid == 0 || !started_by_launcher(pid)) {
            *reuse = pid;
            return k;
        }
    }
    return 0;
}
""", """// The instance this launcher serves (framework_plan.md, Sections 148.4, 148.7 and 161), 0 when every one from 1 to the
// limit is taken: the first whose directory names no live engine and whose lock no engine holds (*reuse 0: a new engine
// is started for it), or whose live engine was started by hand, as start.ps1 and the checks start one (*reuse that
// engine's process: used and left running). A live engine that another launcher started belongs to that launcher, and
// an engine that holds the lock but has not yet named itself in the directory is still starting: the next instance is
// tried in both.
static unsigned pick_instance(unsigned limit, uint32_t* reuse) {
    for (unsigned k = 1; k <= limit; ++k) {
        const uint32_t pid = running_engine(k);
        if (pid != 0 ? !started_by_launcher(pid) : !engine_dir_claimed(k)) {
            *reuse = pid;
            return k;
        }
    }
    return 0;
}
"""),
    # Windows: wait_claim before main
    ("""int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    SetConsoleOutputCP(CP_UTF8);
""", """// After its engine starts (framework_plan.md, Section 161, case A): 1 once the engine has taken its instance's lock,
// its first step; 3 when it ended with exit code 3, the lock being held by an engine that another launcher started at
// the same moment; -1 when it ended otherwise (*code its exit code); 0 when neither came within kClaimSeconds, or on a
// stop.
static int wait_claim(HANDLE engine, unsigned instance, int* code) {
    const uint32_t pid = GetProcessId(engine);
    for (int i = 0; i < kClaimSeconds * 100; ++i) {
        if (engine_dir_claimed_by(instance, pid)) return 1;
        if (WaitForSingleObject(engine, 10) == WAIT_OBJECT_0) {
            *code = static_cast<int>(exit_code(engine));
            return *code == 3 ? 3 : -1;
        }
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;
    }
    return 0;
}

int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    SetConsoleOutputCP(CP_UTF8);
"""),
    ("""    HANDLE engine = nullptr;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    const unsigned instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
    if (instance == 0) {
        say("Every instance from 1 to %s has an engine that another launcher started, so nothing is started "
            "(--port-tries sets how many copies may run).", std::to_string(o.port_tries).c_str());
        return 1;
    }
    const std::wstring k = std::to_wstring(instance);
    if (other != 0) {
        say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is left "
            "running.", std::to_string(instance).c_str(), std::to_string(other).c_str());
    } else {
        if (instance > 1)
            say("Instance %s: other copies of the program run on this computer.", std::to_string(instance).c_str());
        run_fft_wisdom(bin, o.engine_args, job);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped while it measured
        std::vector<std::wstring> args;
        if (o.shared) {
            args.push_back(L"--capture-shared");
            args.push_back(L"--render-shared");
        }
        if (instance > 1) {
            args.push_back(L"--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(wide(a));
        engine = start(engine_exe, args, job);
        if (engine == nullptr) {
            say("the engine could not be started (Windows error %s).", std::to_string(GetLastError()).c_str());
            return 1;
        }
    }
""", """    HANDLE engine = nullptr;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    unsigned instance = 0;
    std::wstring k;
    // The pick, the engine's start and the wait for its lock, again from the pick when the engine ends with code 3: the
    // instance was taken by an engine that another launcher started at the same moment (framework_plan.md, Section
    // 161, case A). The gateway starts only once the engine holds the lock, so that nothing else has to be stopped.
    for (int tries = 0;; ++tries) {
        other = 0;
        instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
        if (instance == 0) {
            say("Every instance from 1 to %s has an engine that another launcher started or one still starting, so "
                "nothing is started (--port-tries sets how many copies may run).",
                std::to_string(o.port_tries).c_str());
            return 1;
        }
        k = std::to_wstring(instance);
        if (other != 0) {
            say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is "
                "left running.", std::to_string(instance).c_str(), std::to_string(other).c_str());
            break;
        }
        if (instance > 1)
            say("Instance %s: other copies of the program run on this computer.", std::to_string(instance).c_str());
        run_fft_wisdom(bin, o.engine_args, job);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) return 0;  // stopped while it measured
        std::vector<std::wstring> args;
        if (o.shared) {
            args.push_back(L"--capture-shared");
            args.push_back(L"--render-shared");
        }
        if (instance > 1) {
            args.push_back(L"--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(wide(a));
        engine = start(engine_exe, args, job);
        if (engine == nullptr) {
            say("the engine could not be started (Windows error %s).", std::to_string(GetLastError()).c_str());
            return 1;
        }
        int code = 0;
        const int claim = wait_claim(engine, instance, &code);
        if (WaitForSingleObject(g_stop_event, 0) == WAIT_OBJECT_0) {  // stopped while the engine started: it stops too
            if (WaitForSingleObject(engine, kStopSeconds * 1000) == WAIT_TIMEOUT) TerminateProcess(engine, 1);
            CloseHandle(engine);
            return 0;
        }
        if (claim == 3 && tries + 1 < o.port_tries) {
            say("Instance %s was taken by an engine started at the same moment; the next one is tried.",
                std::to_string(instance).c_str());
            CloseHandle(engine);
            engine = nullptr;
            continue;
        }
        if (claim == 3 || claim == -1) {  // the engine ended at its start
            say("The engine has stopped (exit code %s).", std::to_string(code).c_str());
            CloseHandle(engine);
            return code;
        }
        break;
    }
"""),
    # Linux: wait_claim before main
    ("""int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    std::signal(SIGPIPE, SIG_IGN);""", """// After its engine starts (framework_plan.md, Section 161, case A): 1 once the engine has taken its instance's lock,
// its first step; 3 when it ended with exit code 3, the lock being held by an engine that another launcher started at
// the same moment; -1 when it ended otherwise (*code its exit code); 0 when neither came within kClaimSeconds. The
// stop signals stay blocked meanwhile and are taken by the loop afterwards.
static int wait_claim(pid_t engine, unsigned instance, int* code) {
    for (int i = 0; i < kClaimSeconds * 100; ++i) {
        if (engine_dir_claimed_by(instance, static_cast<uint32_t>(engine))) return 1;
        int status = 0;
        if (waitpid(engine, &status, WNOHANG) == engine) {
            *code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
            return *code == 3 ? 3 : -1;
        }
        usleep(10 * 1000);
    }
    return 0;
}

int main(int argc, char** argv) {
    Options o;
    const int parsed = parse(argc, argv, &o);
    if (parsed >= 0) return parsed;
    std::signal(SIGPIPE, SIG_IGN);"""),
    ("""    pid_t engine = -1, gateway = -1;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    const unsigned instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
    if (instance == 0) {
        say("Every instance from 1 to %s has an engine that another launcher started, so nothing is started "
            "(--port-tries sets how many copies may run).", std::to_string(o.port_tries).c_str());
        return 1;
    }
    const std::string k = std::to_string(instance);
    if (other != 0) {
        say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is left "
            "running.", k.c_str(), std::to_string(other).c_str());
    } else {
        if (instance > 1) say("Instance %s: other copies of the program run on this computer.", k.c_str());
        if (!run_fft_wisdom(bin, o.engine_args, set, old_mask)) return 0;  // stopped while it measured
        std::vector<std::string> args;
        if (o.shared) {
            args.push_back("--capture-shared");
            args.push_back("--render-shared");
        }
        if (instance > 1) {
            args.push_back("--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(a);
        engine = start(engine_exe, args, old_mask);
    }
""", """    pid_t engine = -1, gateway = -1;
    uint32_t other = 0;  // an engine started by hand that this launcher uses (pick_instance)
    unsigned instance = 0;
    std::string k;
    // The pick, the engine's start and the wait for its lock, again from the pick when the engine ends with code 3: the
    // instance was taken by an engine that another launcher started at the same moment (framework_plan.md, Section
    // 161, case A). The gateway starts only once the engine holds the lock, so that nothing else has to be stopped.
    for (int tries = 0;; ++tries) {
        other = 0;
        instance = pick_instance(static_cast<unsigned>(o.port_tries), &other);
        if (instance == 0) {
            say("Every instance from 1 to %s has an engine that another launcher started or one still starting, so "
                "nothing is started (--port-tries sets how many copies may run).",
                std::to_string(o.port_tries).c_str());
            return 1;
        }
        k = std::to_string(instance);
        if (other != 0) {
            say("An engine started by hand already runs as instance %s (process %s); the gateway uses it and it is "
                "left running.", k.c_str(), std::to_string(other).c_str());
            break;
        }
        if (instance > 1) say("Instance %s: other copies of the program run on this computer.", k.c_str());
        if (!run_fft_wisdom(bin, o.engine_args, set, old_mask)) return 0;  // stopped while it measured
        std::vector<std::string> args;
        if (o.shared) {
            args.push_back("--capture-shared");
            args.push_back("--render-shared");
        }
        if (instance > 1) {
            args.push_back("--instance");
            args.push_back(k);
        }
        for (const std::string& a : o.engine_args) args.push_back(a);
        engine = start(engine_exe, args, old_mask);
        int code = 0;
        const int claim = engine > 0 ? wait_claim(engine, instance, &code) : 1;
        if (claim == 3 && tries + 1 < o.port_tries) {
            say("Instance %s was taken by an engine started at the same moment; the next one is tried.", k.c_str());
            engine = -1;
            continue;
        }
        if (claim == 3 || claim == -1) {  // the engine ended at its start
            say("The engine has stopped (exit code %s).", std::to_string(code).c_str());
            return code;
        }
        break;
    }
"""),
]

PLATFORM_CHECKS = [
    ("""static void check_engine_directory() {""", """// The instance's lock (framework_plan.md, Section 161, case A), under a name of this run's own: free before anyone
// takes it, taken, marked with this process, then held against a second taker and the launcher's test, both from
// another thread (on Windows a mutex's owner could take it again).
static void check_instance_lock() {
    char name[96], err[256] = "";
    std::snprintf(name, sizeof(name), "%s-engine-lockcheck-%u-lock", plat_name_prefix(), plat_pid());
    check("an instance's lock is free before anyone takes it (the launcher's test)", plat_lock_held(name) ? 1 : 0, 0,
          0);
    check("an engine takes it", plat_lock_take(name, err, sizeof(err)), 1, 0);
    check("  its mark names this process", plat_lock_taken_by(name, plat_pid()) ? 1 : 0, 1, 0);
    check("  and no other", plat_lock_taken_by(name, plat_pid() + 1) ? 1 : 0, 0, 0);
    int second = -2;
    bool held = false;
    std::thread other([&] {
        char e[256];
        second = plat_lock_take(name, e, sizeof(e));
        held = plat_lock_held(name);
    });
    other.join();
    check("  a second engine finds it held (0)", second, 0, 0);
    check("  and so does the launcher's test", held ? 1 : 0, 1, 0);
#if !defined(_WIN32)
    shm_unlink(name);  // the check's own lock file; an engine's stays for the next engine of its instance
#endif
}

static void check_engine_directory() {"""),
    ("""    check_engine_directory();
#if !defined(_WIN32)
    check_signals();""", """    check_engine_directory();
    check_instance_lock();
#if !defined(_WIN32)
    check_signals();"""),
]

CHECK_LINUX = [
    ("""def browser_case(title, exe, root, port, log_path, how):""", '''def directory_pid(instance=1):
    """The process number that instance's directory names (interfaces.md, Section 3), or None."""
    name = f"/dev/shm/scm-{os.getuid()}-engine" + ("" if instance == 1 else f"-{instance}")
    try:
        data = Path(name).read_bytes()[:16]
    except OSError:
        return None
    return int.from_bytes(data[12:16], "little") if data[:8] == b"SCMDIR01" else None


def taken_instance_case(title, root, log_dir):
    """A second engine on an instance in use: it stops at its first step with exit code 3, and the first engine keeps
    its directory (framework_plan.md, Section 161, case A)."""
    print(title)
    elog = open(log_dir / "taken-first.txt", "wb")
    first = subprocess.Popen([str(root / "bin" / "engine"), "--capture-shared", "--render-shared"], stdout=elog,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "taken-first.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    second = subprocess.run([str(root / "bin" / "engine"), "--capture-shared", "--render-shared"],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    (log_dir / "taken-second.txt").write_text(second.stdout + second.stderr, encoding="utf-8")
    check("a second engine on instance 1 ends with exit code 3", second.returncode == 3, str(second.returncode))
    check("  and says that its instance is in use", "is in use by another engine" in second.stdout,
          second.stdout.strip()[-160:])
    check("  the first engine still runs", first.poll() is None)
    check("  and the directory still names it", directory_pid(1) == first.pid, f"{directory_pid(1)}, {first.pid}")
    first.send_signal(signal.SIGINT)
    try:
        first.wait(timeout=20)
    except subprocess.TimeoutExpired:
        first.kill()
    elog.close()
    check("  the first engine then stopped by its Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "taken-first.txt").read_text(encoding="utf-8", errors="replace")))
    time.sleep(0.5)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def browser_case(title, exe, root, port, log_path, how):'''),
    ("""    browser_case("12. A desktop session without xdg-open: the launcher says so", root / "soundcardlab", root, a.port,
                 log_dir / "browser-no-xdg-open.txt", "no-xdg-open")
""", """    browser_case("12. A desktop session without xdg-open: the launcher says so", root / "soundcardlab", root, a.port,
                 log_dir / "browser-no-xdg-open.txt", "no-xdg-open")
    taken_instance_case("13. A second engine on an instance in use", root, log_dir)
"""),
]

CHECK_WINDOWS = [
    ("""def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")""", '''def taken_instance_case(title, root, log_dir):
    """A second engine on an instance in use: it stops at its first step with exit code 3, and the first engine keeps
    running (framework_plan.md, Section 161, case A)."""
    print(title)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    elog = open(log_dir / "taken-first.txt", "wb")
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)  # Ctrl+C on for the engine, as in hand_engine_case
    first = subprocess.Popen([str(root / "bin" / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "taken-first.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    second = subprocess.run([str(root / "bin" / "engine.exe"), "--capture-shared", "--render-shared"],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    (log_dir / "taken-second.txt").write_text(second.stdout + second.stderr, encoding="utf-8")
    check("a second engine on instance 1 ends with exit code 3", second.returncode == 3, str(second.returncode))
    check("  and says that its instance is in use", "is in use by another engine" in second.stdout,
          second.stdout.strip()[-160:])
    check("  the first engine still runs", first.poll() is None)
    r = subprocess.run([sys.executable, "-c", HELPER, str(first.pid), "ctrl-c"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        first.wait(timeout=20)
    except subprocess.TimeoutExpired:
        first.kill()
    elog.close()
    check("  the first engine then stopped by its Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "taken-first.txt").read_text(encoding="utf-8", errors="replace")))
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")'''),
    ("""    hand_engine_case("10. An engine started by hand", root / "soundcardlab.exe", root, a.port, log_dir)
""", """    hand_engine_case("10. An engine started by hand", root / "soundcardlab.exe", root, a.port, log_dir)
    taken_instance_case("11. A second engine on an instance in use", root, log_dir)
"""),
]

INTERFACES = [
    ("""The launcher serves the first instance whose directory names no live
engine; it uses an engine started by hand, and passes over one whose parent process is a running launcher
(framework_plan.md, Section 148.7). One engine runs per directory: an engine started under an instance's name while
one runs there takes the directory over (or fails to open a device the first holds in exclusive mode).""",
     r"""The launcher serves the first instance whose directory names no live
engine; it uses an engine started by hand, and passes over one whose parent process is a running launcher
(framework_plan.md, Section 148.7). One engine runs per instance: the engine takes the instance's lock at its first
step and holds it until it ends, a name of its own beside the directory's with `-lock` added (`Local\scm-engine-lock`,
`/scm-<uid>-engine-lock` on Linux; framework_plan.md, Section 161). On Linux the lock is a file in `/dev/shm` locked
with `flock` and holding the holder's process number; on Windows it is a named mutex, beside which the holder makes the
event `<lock name>-<pid>`. The system lets go of either when the engine ends, a crash included. An engine started on an
instance whose lock another engine holds prints that the instance is in use and ends with exit code 3, so that it never
takes a running engine's directory over. The launcher also passes over an instance whose lock is held while its
directory names no live engine (an engine still starting), and after starting its engine waits for the engine's mark
before it starts the gateway, picking again on exit code 3."""),
]

FILES = {
    "platform_h": ("engine/src/platform.h", PLATFORM_H),
    "platform_posix": ("engine/src/platform_posix.cpp", PLATFORM_POSIX),
    "platform_win": ("engine/src/platform_win.cpp", PLATFORM_WIN),
    "engine_dir_h": ("engine/src/engine_dir.h", ENGINE_DIR_H),
    "engine_dir_cpp": ("engine/src/engine_dir.cpp", ENGINE_DIR_CPP),
    "engine_main": ("engine/apps/engine_main.cpp", ENGINE_MAIN),
    "launcher": ("launcher/launcher.cpp", LAUNCHER),
    "platform_checks": ("engine/diagnostics/platform_checks.cpp", PLATFORM_CHECKS),
    "check_linux": ("packaging/package_check_linux.py", CHECK_LINUX),
    "check_windows": ("packaging/package_check_windows.py", CHECK_WINDOWS),
    "interfaces": ("notes/framework/interfaces.md", INTERFACES),
}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:80]!r}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], FILES[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for rel, pairs in FILES.values():
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
