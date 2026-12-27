// Checks of the gateway's engine link against a stand-in engine (a directory, a control mapping with a heartbeat of
// 100 ms and a command mapping, in this process): the link attaches; a heartbeat that beats keeps it alive; a
// heartbeat that stops counts as lapsed after three intervals while engine_same_runs still says that the same engine
// runs, so that the gateway keeps the link and its settings (interfaces.md, Section 8); the beats coming back make it
// alive again; engine_same_runs says no once the directory names another engine, or once the engine's process ends
// (a child process stands in for it and is killed); and the link refuses an engine whose process does not run, as a
// killed engine's leftover mappings on Linux, and a directory naming process 0, which an engine writes when it stops. Each check prints ok or FAIL, its name, value, reference and tolerance.
// A real engine must not run: the stand-in takes the directory's fixed name.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

#include "command_ring.h"
#include "engine_dir.h"
#include "engine_link.h"
#include "record_files.h"
#include "shm.h"
#include "shm_layout.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <csignal>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

static int g_failed = 0, g_count = 0;

static void check(const std::string& name, double value, double reference, double tol) {
    const double err = value > reference ? value - reference : reference - value;
    const bool ok = err <= tol;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.6g, reference %.6g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static std::string name_prefix() {
#ifdef _WIN32
    return "Local\\scm-linkcheck";
#else
    return "/scm-" + std::to_string(getuid()) + "-linkcheck";
#endif
}

static std::string directory_name() {
#ifdef _WIN32
    return "Local\\scm-engine";
#else
    return "/scm-" + std::to_string(getuid()) + "-engine";
#endif
}

// A stand-in engine: its control mappings (two, so that the directory can name another engine), its command mapping
// and the directory, written as an engine writes them (interfaces.md, Section 3).
struct StandIn {
    SharedMapping dir{}, ctl{}, ctl2{}, cmd{};
    ControlViews cv{}, cv2{};
    bool owns_dir = false;  // the directory was made here (on Linux its name goes with the stand-in)
    bool init(uint32_t pid) {
        char err[160] = {};
        const std::string p = name_prefix();
        CommandViews commands;
        if (!shm_create(&cmd, (p + "-cmd").c_str(), command_total_bytes(), err, sizeof(err)) ||
            !command_init(cmd.base, cmd.bytes, &commands) ||
            !shm_create(&ctl, (p + "-ctl").c_str(), control_layout(32).total_bytes, err, sizeof(err)) ||
            !control_init(ctl.base, ctl.bytes, 32, pid, 0, 100, &cv) ||
            !shm_create(&ctl2, (p + "-ctl2").c_str(), control_layout(32).total_bytes, err, sizeof(err)) ||
            !control_init(ctl2.base, ctl2.bytes, 32, pid, 0, 100, &cv2)) {
            std::printf("  stand-in mappings: %s\n", err);
            return false;
        }
        if (!shm_create(&dir, directory_name().c_str(), kDirectoryBytes, err, sizeof(err))) {
            std::printf("  the engine directory exists (%s): stop the engine that runs, then run this check again\n", err);
            return false;
        }
        owns_dir = true;
        new (dir.base) EngineDirectory();
        name(ctl, pid);
        return true;
    }
    // The directory names control mapping m and the engine pid.
    void name(const SharedMapping& m, uint32_t pid) {
        auto* d = static_cast<EngineDirectory*>(dir.base);
        seq_write_begin(&d->sequence);
        std::memcpy(d->magic, kMagicDirectory, sizeof(d->magic));
        d->layout_version = kDirectoryLayoutVersion;
        d->engine_pid = pid;
        std::memset(d->control_mapping, 0, sizeof(d->control_mapping));
        std::memset(d->command_mapping, 0, sizeof(d->command_mapping));
        std::snprintf(d->control_mapping, sizeof(d->control_mapping), "%s", m.name);
        std::snprintf(d->command_mapping, sizeof(d->command_mapping), "%s", cmd.name);
        seq_write_end(&d->sequence);
    }
    void beat() { cv.hdr->heartbeat.fetch_add(1, std::memory_order_release); }
    ~StandIn() {
        shm_close(&dir);
        shm_close(&ctl2);
        shm_close(&ctl);
        shm_close(&cmd);
#if !defined(_WIN32) && !defined(__ANDROID__)  // Android's regions have no names to remove
        if (owns_dir) shm_unlink(directory_name().c_str());
        for (const char* n : {"-cmd", "-ctl", "-ctl2"}) shm_unlink((name_prefix() + n).c_str());
#endif
    }
};

static void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

// A child process that waits a minute, standing in for the engine's process, and its end.
#ifdef _WIN32
struct Child {
    PROCESS_INFORMATION pi{};
    uint32_t pid = 0;
    bool start() {
        STARTUPINFOA si{};
        si.cb = sizeof(si);
        char cmd[] = "ping.exe -n 60 127.0.0.1";
        if (!CreateProcessA(nullptr, cmd, nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi))
            return false;
        pid = pi.dwProcessId;
        return true;
    }
    void stop() {
        TerminateProcess(pi.hProcess, 1);
        WaitForSingleObject(pi.hProcess, 5000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }
};
#else
struct Child {
    pid_t pid = 0;
    bool start() {
        pid = fork();
        if (pid == 0) {
            sleep(60);
            _exit(0);
        }
        return pid > 0;
    }
    void stop() {  // killed and reaped: a process not yet reaped still answers kill 0
        kill(pid, SIGKILL);
        waitpid(pid, nullptr, 0);
    }
};
#endif

// On Linux the names outlive their mappings (shm.h): the stand-in's own names go before each stand-in and at the end,
// and the directory's name too when no live engine owns it (a stopped engine leaves it behind).
static void clear_names() {
#if !defined(_WIN32) && !defined(__ANDROID__)  // Android's regions have no names to outlive them
    for (const char* n : {"-cmd", "-ctl", "-ctl2"}) shm_unlink((name_prefix() + n).c_str());
    SharedMapping old{};
    char why[160];
    if (shm_open_existing(&old, directory_name().c_str(), why, sizeof(why))) {
        const bool live = process_alive(static_cast<const EngineDirectory*>(old.base)->engine_pid);
        shm_close(&old);
        if (!live) shm_unlink(directory_name().c_str());
    }
#endif
}

int main() {
    const uint32_t pid = own_process_id();
    std::printf("the link to a stand-in engine of this process (pid %u), heartbeat every 100 ms\n", pid);
    clear_names();
    {
        StandIn s;
        if (!s.init(pid)) {
            check("stand-in engine created", 0, 1, 0);
            std::printf("%d of %d checks failed\n", g_failed, g_count);
            return 1;
        }
        char err[160] = {};
        EngineLink* e = engine_connect("linkcheck", err, sizeof(err));
        check(std::string("the link attaches (1 = yes)") + (e ? "" : std::string("; ") + err), e ? 1 : 0, 1, 0);
        if (!e) {
            std::printf("%d of %d checks failed\n", g_failed, g_count);
            return 1;
        }
        check("its heartbeat interval (ms)", static_cast<double>(e->heartbeat_ms), 100, 0);
        check("the engine's pid as the directory names it", e->pid, pid, 0);

        // beating every 50 ms for 0.5 s: alive at every look
        int dead = 0;
        for (int i = 0; i < 10; ++i) {
            s.beat();
            sleep_ms(50);
            dead += engine_alive(e) ? 0 : 1;
        }
        check("beating every 50 ms for 0.5 s: looks that found it not alive", dead, 0, 0);

        // stopped for 0.5 s, more than the three intervals (0.3 s): lapsed, but the same engine runs
        sleep_ms(500);
        check("no beat for 0.5 s: lapsed (1 = engine_alive says no)", engine_alive(e) ? 0 : 1, 1, 0);
        check("  while its process runs and the directory names it: the same engine runs (1 = yes)",
              engine_same_runs(e) ? 1 : 0, 1, 0);

        // the beats come back
        s.beat();
        check("a beat again: alive (1 = yes)", engine_alive(e) ? 1 : 0, 1, 0);

        // the directory names another engine's control mapping: not the same engine any more
        s.name(s.ctl2, pid);
        check("the directory names another control mapping: the same engine runs (0 = no)", engine_same_runs(e) ? 1 : 0, 0,
              0);
        s.name(s.ctl, pid + 1);
        check("the directory names another pid: the same engine runs (0 = no)", engine_same_runs(e) ? 1 : 0, 0, 0);
        s.name(s.ctl, pid);
        check("the directory names this engine again: the same engine runs (1 = yes)", engine_same_runs(e) ? 1 : 0, 1, 0);
        engine_close(e);
    }

    // The engine's process ends while the link holds it, as an engine killed during a pause: a child process stands in.
    std::printf("a stand-in engine whose process (a child of this one) is killed\n");
    clear_names();
    {
        Child c;
        StandIn s;
        if (!c.start() || !s.init(static_cast<uint32_t>(c.pid))) {
            check("child process and stand-in engine created", 0, 1, 0);
        } else {
            char err[160] = {};
            EngineLink* e = engine_connect("linkcheck", err, sizeof(err));
            check(std::string("the link attaches (1 = yes)") + (e ? "" : std::string("; ") + err), e ? 1 : 0, 1, 0);
            if (e) {
                check("while the child runs: the same engine runs (1 = yes)", engine_same_runs(e) ? 1 : 0, 1, 0);
                c.stop();
                check("the child killed: the same engine runs (0 = no)", engine_same_runs(e) ? 1 : 0, 0, 0);
                engine_close(e);
            } else {
                c.stop();
            }
        }
    }

    // A directory naming process 0, as an engine leaves it when it stops (engine_dir_withdraw): no engine.
    std::printf("a directory naming process 0 (an engine that stopped)\n");
    clear_names();
    {
        StandIn s;
        if (!s.init(pid)) {
            check("stand-in engine created", 0, 1, 0);
        } else {
            s.name(s.ctl, 0);
            char err[160] = {};
            EngineLink* e = engine_connect("linkcheck", err, sizeof(err));
            check(std::string("the link refuses it (1 = refused") + (e ? ")" : std::string(": ") + err + ")"),
                  e ? 0 : 1, 1, 0);
            if (e) engine_close(e);
        }
    }

    // An engine whose process does not exist, as the mappings a killed engine leaves on Linux: a pid no process has (on
    // Windows process numbers are multiples of 4 and this one is not; on Linux it lies above the largest pid the kernel
    // gives by default, 4 194 304).
    const uint32_t none = 4194307;
    std::printf("a stand-in engine whose pid %u names no process\n", none);
    clear_names();
    {
        StandIn s;
        if (!s.init(none)) {
            check("stand-in engine created", 0, 1, 0);
        } else {
            char err[160] = {};
            EngineLink* e = engine_connect("linkcheck", err, sizeof(err));
            check(std::string("the link refuses it (1 = refused") + (e ? ")" : std::string(": ") + err + ")"),
                  e ? 0 : 1, 1, 0);
            check("  saying the engine has stopped (1 = yes)",
                  std::strcmp(err, "the engine named in the directory has stopped") == 0 ? 1 : 0, 1, 0);
            if (e) engine_close(e);
        }
    }
    clear_names();
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
