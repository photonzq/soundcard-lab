// platform.h on Linux (and other POSIX systems).
#include "platform.h"

#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>

#include <pthread.h>
#include <signal.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <unistd.h>

static std::atomic<int>* g_stop_flag = nullptr;

static void on_signal(int) {
    if (g_stop_flag != nullptr) g_stop_flag->store(1);  // a lock-free atomic store is safe in a signal handler
}

const char* plat_name_prefix() {
    static char prefix[32];
    if (prefix[0] == 0) std::snprintf(prefix, sizeof(prefix), "/scm-%u", static_cast<unsigned>(getuid()));
    return prefix;
}

uint32_t plat_pid() { return static_cast<uint32_t>(getpid()); }

// Seconds from 1601-01-01 to 1970-01-01: 369 years with 89 leap days.
constexpr uint64_t kUnixEpochFrom1601s = 11644473600ull;

uint64_t plat_utc_100ns() {
    timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (static_cast<uint64_t>(ts.tv_sec) + kUnixEpochFrom1601s) * 10000000ull +
           static_cast<uint64_t>(ts.tv_nsec) / 100u;
}

uint64_t plat_monotonic_100ns() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return static_cast<uint64_t>(ts.tv_sec) * 10000000ull + static_cast<uint64_t>(ts.tv_nsec) / 100u;
}

void plat_local_time(unsigned* hour, unsigned* minute, unsigned* second) {
    const time_t t = time(nullptr);
    struct tm tm = {};
    localtime_r(&t, &tm);
    *hour = static_cast<unsigned>(tm.tm_hour);
    *minute = static_cast<unsigned>(tm.tm_min);
    *second = static_cast<unsigned>(tm.tm_sec);
}

void plat_local_clock(uint64_t utc_100ns, unsigned* hour, unsigned* minute, unsigned* second, unsigned* millisecond) {
    const uint64_t epoch = kUnixEpochFrom1601s * 10000000ull;
    const uint64_t unix_100ns = utc_100ns > epoch ? utc_100ns - epoch : 0;
    const time_t t = static_cast<time_t>(unix_100ns / 10000000ull);
    struct tm tm = {};
    localtime_r(&t, &tm);
    *hour = static_cast<unsigned>(tm.tm_hour);
    *minute = static_cast<unsigned>(tm.tm_min);
    *second = static_cast<unsigned>(tm.tm_sec);
    *millisecond = static_cast<unsigned>((unix_100ns % 10000000ull) / 10000ull);
}

void plat_sleep_ms(uint32_t ms) {
    timespec ts{static_cast<time_t>(ms / 1000u), static_cast<long>(ms % 1000u) * 1000000L};
    while (nanosleep(&ts, &ts) != 0 && errno == EINTR) {
    }
}

void plat_sleep_ms_precise(uint32_t ms) { plat_sleep_ms(ms); }

bool plat_process_alive(uint32_t pid) {
    if (pid == 0) return false;
    // kill with signal 0 only checks: EPERM means the process runs under another user.
    return kill(static_cast<pid_t>(pid), 0) == 0 || errno == EPERM;
}

#if defined(__ANDROID__)
// Android: no instance lock (framework_plan.md, Section 159.48, the user's choice L2). bionic has no shm_open;
// Android keeps one instance of the app's engine service, which refuses a second start, and an engine started
// from adb's shell stops at the hub, whose name a running engine holds (shm_android.cpp, Section 159.17).
int plat_lock_take(const char*, char*, size_t) { return 1; }
bool plat_lock_held(const char*) { return false; }
bool plat_lock_taken_by(const char*, uint32_t) { return false; }
#else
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
            const int n = std::snprintf(text, sizeof(text), "%u\n", static_cast<unsigned>(getpid()));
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
#endif  // __ANDROID__

bool plat_init(std::atomic<int>* stop, char*, size_t) {
    g_stop_flag = stop;
    struct sigaction sa = {};
    sa.sa_handler = on_signal;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_RESTART;
    sigaction(SIGINT, &sa, nullptr);
    sigaction(SIGTERM, &sa, nullptr);
    struct sigaction ign = {};
    ign.sa_handler = SIG_IGN;
    sigemptyset(&ign.sa_mask);
    sigaction(SIGPIPE, &ign, nullptr);
    return true;
}

void plat_done() {}

void plat_thread_begin() {
    sigset_t s;
    sigemptyset(&s);
    sigaddset(&s, SIGINT);
    sigaddset(&s, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &s, nullptr);
}

void plat_thread_end() {}

// UTF-8 to UTF-32 and back, independent of the locale. Invalid sequences make the conversion fail.
bool plat_utf8_to_wide(const char* s, wchar_t* out, size_t n) {
    out[0] = 0;
    if (s == nullptr || s[0] == 0) return false;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(s);
    size_t k = 0;
    while (*p != 0) {
        uint32_t c = *p++;
        int more = 0;
        if (c >= 0xF0 && c <= 0xF4) {
            c &= 0x07;
            more = 3;
        } else if (c >= 0xE0) {
            c &= 0x0F;
            more = 2;
        } else if (c >= 0xC2 && c <= 0xDF) {
            c &= 0x1F;
            more = 1;
        } else if (c >= 0x80) {
            out[0] = 0;
            return false;
        }
        for (int i = 0; i < more; ++i) {
            if ((*p & 0xC0) != 0x80) {
                out[0] = 0;
                return false;
            }
            c = (c << 6) | (*p++ & 0x3Fu);
        }
        const bool overlong = (more == 2 && c < 0x800) || (more == 3 && c < 0x10000);
        if (overlong || c > 0x10FFFF || (c >= 0xD800 && c <= 0xDFFF)) {
            out[0] = 0;
            return false;
        }
        if (k + 1 >= n) {  // no room: refused
            out[0] = 0;
            return false;
        }
        out[k++] = static_cast<wchar_t>(c);
    }
    out[k] = 0;
    return k > 0;
}

void plat_wide_to_utf8(const wchar_t* w, char* out, size_t n) {
    out[0] = 0;
    if (w == nullptr) return;
    size_t k = 0;
    for (; *w != 0; ++w) {
        uint32_t c = static_cast<uint32_t>(*w);
        if (c > 0x10FFFF || (c >= 0xD800 && c <= 0xDFFF)) c = 0xFFFD;
        char b[4];
        int m;
        if (c < 0x80) {
            b[0] = static_cast<char>(c);
            m = 1;
        } else if (c < 0x800) {
            b[0] = static_cast<char>(0xC0 | (c >> 6));
            b[1] = static_cast<char>(0x80 | (c & 0x3F));
            m = 2;
        } else if (c < 0x10000) {
            b[0] = static_cast<char>(0xE0 | (c >> 12));
            b[1] = static_cast<char>(0x80 | ((c >> 6) & 0x3F));
            b[2] = static_cast<char>(0x80 | (c & 0x3F));
            m = 3;
        } else {
            b[0] = static_cast<char>(0xF0 | (c >> 18));
            b[1] = static_cast<char>(0x80 | ((c >> 12) & 0x3F));
            b[2] = static_cast<char>(0x80 | ((c >> 6) & 0x3F));
            b[3] = static_cast<char>(0x80 | (c & 0x3F));
            m = 4;
        }
        if (k + static_cast<size_t>(m) >= n) break;  // truncated at a whole character
        for (int i = 0; i < m; ++i) out[k++] = b[i];
    }
    out[k] = 0;
}
