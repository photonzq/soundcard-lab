// Plain check runner for the platform layer (framework plan, Section 37.3; interfaces.md, Section 27): the names'
// prefix, the clocks, whether a process runs, UTF-8 and wide strings, the shared memory (create, open, refuse a name
// that exists, remove the name at close), the engine's directory withdrawn at the engine's stop and, on Linux, the
// removal of stale objects and the stop signals, and the instances' directory names (Section 148). Each check
// prints its value, reference, error and tolerance; the program returns 1 if any check fails.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <cwchar>
#include <thread>

#include "engine_dir.h"
#include "platform.h"
#include "shm.h"

#if !defined(_WIN32)
#include <csignal>
#include <fcntl.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
#if defined(__ANDROID__)
#include <spawn.h>
#include <sys/wait.h>
extern char** environ;
#endif

static int g_failures = 0;

static void check(const char* name, double value, double reference, double tolerance) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

// A process id that cannot run: Windows' ids are multiples of 4, and Linux's are at most pid_max (2^22 at most).
constexpr uint32_t kNoSuchPid = 2147483001u;

static void check_names_and_clocks() {
    std::printf("names and clocks\n");
    char expect[32];
#if defined(_WIN32)
    std::snprintf(expect, sizeof(expect), "Local\\scm");
#else
    std::snprintf(expect, sizeof(expect), "/scm-%u", static_cast<unsigned>(getuid()));
#endif
    std::printf("  prefix %s\n", plat_name_prefix());
    check("the names' prefix is the platform's", std::strcmp(plat_name_prefix(), expect) == 0 ? 1 : 0, 1, 0);

    // UTC since 1601 against the C library's seconds since 1970 (11 644 473 600 s apart).
    const double utc_s = static_cast<double>(plat_utc_100ns()) * 1e-7;
    const double ref_s = static_cast<double>(std::time(nullptr)) + 11644473600.0;
    check("UTC since 1601, s", utc_s, ref_s, 2.0);

    // The monotonic clock against the standard library's steady clock, which uses the same clock on both systems.
    const double mono_s = static_cast<double>(plat_monotonic_100ns()) * 1e-7;
    const double steady_s =
        std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
    check("monotonic clock against steady_clock, s", mono_s, steady_s, 1e-3);

    const uint64_t t0 = plat_monotonic_100ns();
    plat_sleep_ms(20);
    const uint64_t t1 = plat_monotonic_100ns();
    // A sleep may last longer than asked, by the scheduler's tick at most on an idle machine: 19 to 50 ms.
    check("a 20 ms sleep on the monotonic clock (19 to 50 ms), ms", static_cast<double>(t1 - t0) * 1e-4, 34.5, 15.5);

    check("this process runs", plat_process_alive(plat_pid()) ? 1 : 0, 1, 0);
    check("an impossible process id does not run", plat_process_alive(kNoSuchPid) ? 1 : 0, 0, 0);
}

static void check_strings() {
    std::printf("UTF-8 and wide strings\n");
    // a German, a Chinese and an emoji sample in one UTF-8 literal: the "e" after the sharp s is written \x65, which
    // ends the escape before it (a plain "e" would join \x9F's hex digits)
    const char* samples[] = {"hw:CARD=PCH,DEV=0", "default",
                             "Mikrofon (Gr\xC3\xB6\xC3\x9F\x65) \xE2\x80\x94 \xE5\xA3\xB0\xE5\x8D\xA1 \xF0\x9F\x8E\xA4"};
    for (const char* s : samples) {
        wchar_t w[256];
        char back[512];
        const bool ok = plat_utf8_to_wide(s, w, 256);
        plat_wide_to_utf8(w, back, sizeof(back));
        std::printf("  \"%s\"\n", s);
        check("converted to wide", ok ? 1 : 0, 1, 0);
        check("round trip equals the input", std::strcmp(back, s) == 0 ? 1 : 0, 1, 0);
    }
    wchar_t w[8];
    check("empty input refused", plat_utf8_to_wide("", w, 8) ? 1 : 0, 0, 0);
    const bool fits = plat_utf8_to_wide("abcdefghij", w, 4);
    check("an identifier longer than the room is refused", fits ? 1 : 0, 0, 0);
    check("and leaves an empty string", static_cast<double>(std::wcslen(w)), 0, 0);
    // A name cut to the room at a whole character: "a\u00e9b" is 4 bytes, cut to a room of 3 it is "a" alone.
    const wchar_t name[] = {L'a', static_cast<wchar_t>(0xE9), L'b', 0};
    char cut[3];
    plat_wide_to_utf8(name, cut, sizeof(cut));
    check("a long name is cut at a whole character (1 byte)", static_cast<double>(std::strlen(cut)), 1, 0);
#if !defined(_WIN32)
    check("an overlong sequence refused", plat_utf8_to_wide("\xC0\xAF", w, 8) ? 1 : 0, 0, 0);
    check("a lone continuation byte refused", plat_utf8_to_wide("a\x80" "b", w, 8) ? 1 : 0, 0, 0);
#endif
}

// On Android a process opens the regions it created by name as on Linux (shm_android.cpp; framework_plan.md, Section
// 159.17), so the checks below hold there too, but for the parts that are Linux's own: the directory's name left after
// its holders closed it, and the stale objects of /dev/shm.
static void check_shared_memory() {
    std::printf("shared memory\n");
    char name[96];
    std::snprintf(name, sizeof(name), "%s-chk-%u-%llu", plat_name_prefix(), plat_pid(),
                  static_cast<unsigned long long>(plat_utc_100ns()));
    char err[256] = "";
    SharedMapping a, b, c;
    const uint64_t bytes = 65536;
    const bool created = shm_create(&a, name, bytes, err, sizeof(err));
    if (!created) std::printf("  %s\n", err);
    check("created", created ? 1 : 0, 1, 0);
    if (!created) return;
    bool zero = true;
    for (uint64_t i = 0; i < bytes; ++i) zero = zero && static_cast<unsigned char*>(a.base)[i] == 0;
    check("a new mapping is zero-filled", zero ? 1 : 0, 1, 0);
    for (uint64_t i = 0; i < bytes; ++i) static_cast<unsigned char*>(a.base)[i] = static_cast<unsigned char>(i * 7 + 3);

    const bool again = shm_create(&c, name, bytes, err, sizeof(err));
    std::printf("  creating it again: %s\n", again ? "succeeded" : err);
    check("a name that exists is refused", again ? 1 : 0, 0, 0);
    if (again) shm_close(&c);

    const bool opened = shm_open_existing(&b, name, err, sizeof(err));
    if (!opened) std::printf("  %s\n", err);
    check("opened by name", opened ? 1 : 0, 1, 0);
    if (opened) {
        check("its size covers the mapping, bytes", b.bytes >= bytes ? 1 : 0, 1, 0);
        check("it shows the creator's bytes", std::memcmp(a.base, b.base, bytes) == 0 ? 1 : 0, 1, 0);
        static_cast<unsigned char*>(b.base)[100] = 0xA5;
        check("the creator sees the client's write", static_cast<unsigned char*>(a.base)[100], 0xA5, 0);
        shm_close(&b);
    }
    shm_close(&a);
    const bool after = shm_open_existing(&b, name, err, sizeof(err));
    if (after) shm_close(&b);
    check("gone once its creator and its clients closed it", after ? 1 : 0, 0, 0);

#if !defined(_WIN32)
    // The client's view outlives the creator's close (the name is removed, the memory stays until the client lets go).
    char name2[96];
    std::snprintf(name2, sizeof(name2), "%s-chk-%u-2", plat_name_prefix(), plat_pid());
    if (shm_create(&a, name2, bytes, err, sizeof(err)) && shm_open_existing(&b, name2, err, sizeof(err))) {
        static_cast<unsigned char*>(a.base)[5] = 42;
        shm_close(&a);
        check("a client's view stays valid after the creator closed", static_cast<unsigned char*>(b.base)[5], 42, 0);
        const bool reopened = shm_open_existing(&c, name2, err, sizeof(err));
        if (reopened) shm_close(&c);
        check("but the name is gone for new clients", reopened ? 1 : 0, 0, 0);
        shm_close(&b);
    } else {
        check("the second mapping could be made", 0, 1, 0);
    }

    // The directory's kind of mapping: opened if it exists, and on Linux its name kept after close.
    char dname[96];
    std::snprintf(dname, sizeof(dname), "%s-chkdir-%u", plat_name_prefix(), plat_pid());
    const bool d1 = shm_create_or_open(&a, dname, 4096, err, sizeof(err));
    if (d1) static_cast<char*>(a.base)[0] = 'D';
    const bool d2 = shm_create_or_open(&b, dname, 4096, err, sizeof(err));
    check("created or opened twice", (d1 && d2) ? 1 : 0, 1, 0);
    if (d1 && d2) check("the second sees the first's byte", static_cast<char*>(b.base)[0], 'D', 0);
    if (d1) shm_close(&a);
    if (d2) shm_close(&b);
#if !defined(__ANDROID__)  // Linux's own: names that outlive their holders, and the stale objects of /dev/shm
    const bool kept = shm_open_existing(&c, dname, err, sizeof(err));
    if (kept) {
        check("its name stays after both closed, and so does its content", static_cast<char*>(c.base)[0], 'D', 0);
        shm_close(&c);
    } else {
        check("its name stays after both closed", 0, 1, 0);
    }
    shm_unlink(dname);

    // A stale object: named as an engine's mapping, with the id of a process that does not run.
    char stale[96], live[96];
    std::snprintf(stale, sizeof(stale), "%s-str-%u-1-1", plat_name_prefix(), kNoSuchPid);
    std::snprintf(live, sizeof(live), "%s-str-%u-1-1", plat_name_prefix(), plat_pid());
    for (const char* n : {stale, live}) {
        const int fd = shm_open(n, O_RDWR | O_CREAT, 0600);
        if (fd >= 0) {
            if (ftruncate(fd, 4096) != 0) std::printf("  ftruncate(%s) failed\n", n);
            close(fd);
        }
    }
    const int removed = shm_remove_stale(plat_name_prefix());
    std::printf("  stale objects removed: %d\n", removed);
    check("at least the stale object was removed", removed >= 1 ? 1 : 0, 1, 0);
    const int fs = shm_open(stale, O_RDONLY, 0);
    if (fs >= 0) close(fs);
    check("the stale object is gone", fs >= 0 ? 1 : 0, 0, 0);
    const int fl = shm_open(live, O_RDONLY, 0);
    if (fl >= 0) close(fl);
    check("the object of a running process stays", fl >= 0 ? 1 : 0, 1, 0);
    shm_unlink(live);
#endif
#endif
}

#if !defined(_WIN32)
static void check_signals() {
    std::printf("stop signals\n");
    std::atomic<int> stop{0};
    char err[64];
    plat_init(&stop, err, sizeof(err));
    raise(SIGTERM);
    check("SIGTERM sets the stop flag", stop.load(), 1, 0);
    stop.store(0);
    raise(SIGINT);
    check("SIGINT sets the stop flag", stop.load(), 1, 0);
    int blocked = -1;
    std::thread t([&] {
        plat_thread_begin();
        sigset_t s;
        pthread_sigmask(SIG_BLOCK, nullptr, &s);
        blocked = (sigismember(&s, SIGINT) == 1 && sigismember(&s, SIGTERM) == 1) ? 1 : 0;
        plat_thread_end();
    });
    t.join();
    check("a stream thread blocks the stop signals", blocked, 1, 0);
}
#endif

// The engine's directory (interfaces.md, Section 3) under a test name: published, then withdrawn as the engine does
// when it stops. A client still holding it reads process number 0, and once every holder has closed it the name is
// gone for new clients (on Linux the withdrawal removes it at once); an entry that names another engine is left.
// The directory's name of each instance (engine_dir.h; framework_plan.md, Section 148), written out as the gateway's
// instance.h and the Python client's engine.py write them, so that the three agree: instance 1 the fixed name,
// instance k from 2 on with "-k" added, and engine_dir_name() following engine_dir_set_instance.
static void check_instance_names() {
    std::printf("the instances' directory names\n");
    char base[48], want[64], got[64];
#if defined(_WIN32)
    std::snprintf(base, sizeof(base), "Local\\scm-engine");
#else
    std::snprintf(base, sizeof(base), "/scm-%u-engine", static_cast<unsigned>(getuid()));
#endif
    engine_dir_name_for(1, got, sizeof(got));
    std::printf("  instance 1: %s\n", got);
    check("instance 1: the fixed name", std::strcmp(got, base) == 0 ? 1 : 0, 1, 0);
    engine_dir_name_for(0, got, sizeof(got));
    check("instance 0 taken as 1", std::strcmp(got, base) == 0 ? 1 : 0, 1, 0);
    for (unsigned k : {2u, 16u, kMaxInstance}) {
        std::snprintf(want, sizeof(want), "%s-%u", base, k);
        engine_dir_name_for(k, got, sizeof(got));
        std::printf("  instance %u: %s\n", k, got);
        check("instance k from 2 on: the fixed name and \"-k\"", std::strcmp(got, want) == 0 ? 1 : 0, 1, 0);
    }
    check("this program's instance before it is set", engine_dir_instance(), 1, 0);
    engine_dir_set_instance(3);
    std::snprintf(want, sizeof(want), "%s-3", base);
    check("engine_dir_name() after engine_dir_set_instance(3)", std::strcmp(engine_dir_name(), want) == 0 ? 1 : 0, 1,
          0);
    engine_dir_set_instance(1);
    check("engine_dir_name() back at instance 1", std::strcmp(engine_dir_name(), base) == 0 ? 1 : 0, 1, 0);
}

#if !defined(__ANDROID__)  // Android has no instance lock (framework_plan.md, Section 159.48)
// The instance's lock (framework_plan.md, Section 161, case A), under a name of this run's own: free before anyone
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
#endif

static void check_engine_directory() {
    char err[160] = {};
    char name[96];
    std::snprintf(name, sizeof(name), "%s-chkengdir-%u", plat_name_prefix(), plat_pid());
    SharedMapping m{}, client{};
    const bool pub = engine_dir_publish_at(&m, name, plat_pid(), 1, "control-name", "command-name", err, sizeof(err));
    check("the directory published under a test name", pub ? 1 : 0, 1, 0);
    if (!pub) return;
    const bool held = shm_open_existing(&client, name, err, sizeof(err));
    check("a client opens it", held ? 1 : 0, 1, 0);
    if (held)
        check("the client reads this engine's process number",
              static_cast<const EngineDirectory*>(client.base)->engine_pid, plat_pid(), 0);
    engine_dir_withdraw(&m, plat_pid());
    if (held) {
        check("withdrawn: the client still holding it reads process number 0",
              static_cast<const EngineDirectory*>(client.base)->engine_pid, 0, 0);
        shm_close(&client);
    }
    SharedMapping again{};
    const bool reopened = shm_open_existing(&again, name, err, sizeof(err));
    check("withdrawn, and closed by its holders: the name is gone for new clients (1 = gone)", reopened ? 0 : 1, 1, 0);
    if (reopened) shm_close(&again);

    // An entry that names another engine is left as it is (a client holds it, so that it outlives the withdrawal).
    SharedMapping other{}, look{};
    const bool pub2 = engine_dir_publish_at(&other, name, kNoSuchPid, 2, "control-other", "command-other", err,
                                            sizeof(err));
    const bool held2 = pub2 && shm_open_existing(&look, name, err, sizeof(err));
    check("a directory naming another engine, and a client holding it", held2 ? 1 : 0, 1, 0);
    if (pub2) engine_dir_withdraw(&other, plat_pid());
    if (held2) {
        check("withdrawn by this engine: the other engine's process number stays",
              static_cast<const EngineDirectory*>(look.base)->engine_pid, kNoSuchPid, 0);
#if !defined(_WIN32) && !defined(__ANDROID__)  // Linux's names outlive their holders; Android's regions have none
        SharedMapping still{};
        const bool named = shm_open_existing(&still, name, err, sizeof(err));
        check("  and on Linux its name stays (1 = stays)", named ? 1 : 0, 1, 0);
        if (named) shm_close(&still);
#endif
        shm_close(&look);
    }
#if !defined(_WIN32) && !defined(__ANDROID__)
    shm_unlink(name);
#endif
}

#if defined(__ANDROID__)
// The hub across two processes (shm_android.cpp; framework_plan.md, Section 159.17). This program serves, as the engine
// does, and runs copies of itself as clients: one opens a region of this program's through the hub, checks its bytes
// and writes one this program then reads; one registers a region of its own and ends without closing it, which this
// program then opens from the hub's list; one registers a region and closes it, which withdraws it from the list.
constexpr uint64_t kHubBytes = 65536;

static unsigned char hub_byte(uint64_t i, unsigned k) { return static_cast<unsigned char>(i * k + 1); }

// A copy's role, as a client: its exit status, 0 if its part held.
static int hub_copy(const char* role, const char* name) {
    SharedMapping m{};
    char err[256] = "";
    if (std::strcmp(role, "hub-open") == 0) {
        if (!shm_open_existing(&m, name, err, sizeof(err))) {
            std::printf("  the copy: %s\n", err);
            return 2;
        }
        bool same = m.bytes >= kHubBytes;
        for (uint64_t i = 0; same && i < kHubBytes; ++i) same = static_cast<unsigned char*>(m.base)[i] == hub_byte(i, 7);
        static_cast<unsigned char*>(m.base)[100] = 0x5A;  // for this program to see
        shm_close(&m);
        return same ? 0 : 3;
    }
    if (std::strcmp(role, "hub-register") == 0 || std::strcmp(role, "hub-withdraw") == 0) {
        if (!shm_create(&m, name, kHubBytes, err, sizeof(err))) {
            std::printf("  the copy: %s\n", err);
            return 2;
        }
        for (uint64_t i = 0; i < kHubBytes; ++i) static_cast<unsigned char*>(m.base)[i] = hub_byte(i, 5);
        if (std::strcmp(role, "hub-withdraw") == 0) shm_close(&m);
        return 0;  // hub-register ends with its region registered and open
    }
    return 4;
}

// Run a copy of this program in a role; its exit status, or -1.
static int run_copy(const char* role, const char* name) {
    char self[512];
    const ssize_t k = readlink("/proc/self/exe", self, sizeof(self) - 1);
    if (k <= 0) return -1;
    self[k] = 0;
    char* argv[] = {self, const_cast<char*>(role), const_cast<char*>(name), nullptr};
    pid_t pid = 0;
    if (posix_spawn(&pid, self, nullptr, nullptr, argv, environ) != 0) return -1;
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) return -1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}

static void check_hub() {
    std::printf("the hub across two processes\n");
    char err[256] = "";
    const bool serving = shm_serve_start(err, sizeof(err));
    if (!serving) std::printf("  %s\n", err);
    check("the hub's socket opened (no engine may run meanwhile)", serving ? 1 : 0, 1, 0);
    if (!serving) return;
    char a_name[96], b_name[96], c_name[96];
    std::snprintf(a_name, sizeof(a_name), "%s-chk-hub-a-%u", plat_name_prefix(), plat_pid());
    std::snprintf(b_name, sizeof(b_name), "%s-chk-hub-b-%u", plat_name_prefix(), plat_pid());
    std::snprintf(c_name, sizeof(c_name), "%s-chk-hub-c-%u", plat_name_prefix(), plat_pid());
    SharedMapping a{};
    const bool made = shm_create(&a, a_name, kHubBytes, err, sizeof(err));
    if (!made) std::printf("  %s\n", err);
    check("this program's region created", made ? 1 : 0, 1, 0);
    if (made) {
        for (uint64_t i = 0; i < kHubBytes; ++i) static_cast<unsigned char*>(a.base)[i] = hub_byte(i, 7);
        check("a copy opens it through the hub and finds its bytes (the copy's exit status)", run_copy("hub-open", a_name),
              0, 0);
        check("this program sees the copy's write", static_cast<unsigned char*>(a.base)[100], 0x5A, 0);
        shm_close(&a);
    }
    check("a copy registers a region of its own (the copy's exit status)", run_copy("hub-register", b_name), 0, 0);
    SharedMapping b{};
    const bool got = shm_open_existing(&b, b_name, err, sizeof(err));
    if (!got) std::printf("  %s\n", err);
    check("this program opens the copy's region from the hub's list after the copy has ended", got ? 1 : 0, 1, 0);
    if (got) {
        bool same = b.bytes >= kHubBytes;
        for (uint64_t i = 0; same && i < kHubBytes; ++i) same = static_cast<unsigned char*>(b.base)[i] == hub_byte(i, 5);
        check("  and finds the copy's bytes", same ? 1 : 0, 1, 0);
        shm_close(&b);
    }
    check("a copy registers a region and closes it (the copy's exit status)", run_copy("hub-withdraw", c_name), 0, 0);
    SharedMapping c{};
    const bool still = shm_open_existing(&c, c_name, err, sizeof(err));
    if (still) shm_close(&c);
    check("the closed region is withdrawn from the hub's list (1 = withdrawn)", still ? 0 : 1, 1, 0);
    shm_serve_stop();
}
#endif

int main(int argc, char** argv) {
#if defined(__ANDROID__)
    if (argc >= 3 && std::strncmp(argv[1], "hub-", 4) == 0) return hub_copy(argv[1], argv[2]);  // a copy of check_hub
#else
    (void)argc;
    (void)argv;
#endif
    check_names_and_clocks();
    check_strings();
    check_shared_memory();
    check_instance_names();
    check_engine_directory();
#if defined(__ANDROID__)
    check_hub();  // and no instance lock to check (Section 159.48)
#else
    check_instance_lock();
#endif
#if !defined(_WIN32)
    check_signals();
#endif
    if (g_failures == 0) std::printf("all checks passed\n");
    else std::printf("%d check(s) failed\n", g_failures);
    return g_failures == 0 ? 0 : 1;
}
