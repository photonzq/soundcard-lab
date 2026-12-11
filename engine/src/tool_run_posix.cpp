// Running an outside tool on POSIX (tool_run.h): found on the PATH first, so that a missing tool is told as missing
// rather than as an error of the start; started with posix_spawn, its output and error output read through pipes
// with a time limit, and stopped (SIGKILL) when it does not answer in time. Called from the engine's main thread.
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "tool_run.h"

extern char** environ;

namespace {

bool find_on_path(const char* tool, char* out, size_t n) {
    if (std::strchr(tool, '/') != nullptr) {
        std::snprintf(out, n, "%s", tool);
        return access(out, X_OK) == 0;
    }
    const char* path = std::getenv("PATH");
    if (path == nullptr || *path == 0) path = "/usr/local/bin:/usr/bin:/bin";
    const char* p = path;
    while (*p != 0) {
        const char* colon = std::strchr(p, ':');
        const size_t len = colon != nullptr ? static_cast<size_t>(colon - p) : std::strlen(p);
        if (len > 0) {
            std::snprintf(out, n, "%.*s/%s", static_cast<int>(len), p, tool);
            struct stat sb;
            if (stat(out, &sb) == 0 && S_ISREG(sb.st_mode) && access(out, X_OK) == 0) return true;
        }
        if (colon == nullptr) break;
        p = colon + 1;
    }
    out[0] = 0;
    return false;
}

long long now_ms() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return static_cast<long long>(ts.tv_sec) * 1000 + ts.tv_nsec / 1000000;
}

void first_line(const std::string& err, char* out, size_t n) {
    out[0] = 0;
    size_t i = 0;
    while (i < err.size()) {
        size_t e = err.find('\n', i);
        if (e == std::string::npos) e = err.size();
        size_t a = i, b = e;
        while (a < b && (err[a] == ' ' || err[a] == '\t' || err[a] == '\r')) ++a;
        while (b > a && (err[b - 1] == ' ' || err[b - 1] == '\t' || err[b - 1] == '\r')) --b;
        if (b > a) {
            std::snprintf(out, n, "%.*s", static_cast<int>(b - a), err.c_str() + a);
            for (char* q = out; *q != 0; ++q)
                if (*q == '"') *q = '\'';
            return;
        }
        i = e + 1;
    }
}

}  // namespace

void tool_run(const char* tool, const char* const* args, int timeout_ms, size_t max_out, std::string* out,
              ToolOutcome* o) {
    std::memset(o, 0, sizeof(*o));
    o->timeout_ms = timeout_ms;
    out->clear();
    if (!find_on_path(tool, o->path, sizeof(o->path))) {
        o->status = SRC_MISSING;
        return;
    }
    int po[2] = {-1, -1}, pe[2] = {-1, -1};
    if (pipe(po) != 0 || pipe(pe) != 0) {
        o->status = SRC_FAILED;
        std::snprintf(o->detail, sizeof(o->detail), "no pipe for its output: %s", std::strerror(errno));
        if (po[0] >= 0) close(po[0]), close(po[1]);
        return;
    }
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_adddup2(&fa, po[1], 1);
    posix_spawn_file_actions_adddup2(&fa, pe[1], 2);
    posix_spawn_file_actions_addclose(&fa, po[0]);
    posix_spawn_file_actions_addclose(&fa, pe[0]);
    // The child must not inherit the engine's real-time scheduling or its blocked signals.
    posix_spawnattr_t at;
    posix_spawnattr_init(&at);
    sigset_t none, all;
    sigemptyset(&none);
    sigfillset(&all);
    posix_spawnattr_setsigmask(&at, &none);
    posix_spawnattr_setsigdefault(&at, &all);
    short flags = POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_SETSIGDEF;
#ifdef POSIX_SPAWN_SETSCHEDULER
    sched_param sp{};
    sp.sched_priority = 0;
    posix_spawnattr_setschedpolicy(&at, SCHED_OTHER);
    posix_spawnattr_setschedparam(&at, &sp);
    flags |= POSIX_SPAWN_SETSCHEDULER;
#endif
    posix_spawnattr_setflags(&at, flags);
    const char* argv[24];
    int argc = 0;
    argv[argc++] = tool;
    for (int i = 0; args != nullptr && args[i] != nullptr && argc < 23; ++i) argv[argc++] = args[i];
    argv[argc] = nullptr;
    pid_t pid = -1;
    const int rc = posix_spawn(&pid, o->path, &fa, &at, const_cast<char* const*>(argv), environ);
    posix_spawn_file_actions_destroy(&fa);
    posix_spawnattr_destroy(&at);
    close(po[1]);
    close(pe[1]);
    if (rc != 0) {
        close(po[0]);
        close(pe[0]);
        o->status = rc == ENOENT ? SRC_MISSING : SRC_FAILED;
        std::snprintf(o->detail, sizeof(o->detail), "%s", rc == ENOENT ? "" : std::strerror(rc));
        return;
    }
    std::string err;
    bool open_out = true, open_err = true, too_much = false, timed_out = false;
    const long long deadline = now_ms() + timeout_ms;
    char buf[65536];
    while (open_out || open_err) {
        const long long left = deadline - now_ms();
        if (left <= 0) {
            timed_out = true;
            break;
        }
        pollfd fds[2];
        int nf = 0;
        if (open_out) fds[nf++] = {po[0], POLLIN, 0};
        if (open_err) fds[nf++] = {pe[0], POLLIN, 0};
        const int r = poll(fds, static_cast<nfds_t>(nf), static_cast<int>(left));
        if (r < 0) {
            if (errno == EINTR) continue;
            break;
        }
        for (int k = 0; k < nf; ++k) {
            if ((fds[k].revents & (POLLIN | POLLHUP | POLLERR)) == 0) continue;
            const ssize_t got = read(fds[k].fd, buf, sizeof(buf));
            const bool is_out = fds[k].fd == po[0];
            if (got <= 0) {
                if (got < 0 && errno == EINTR) continue;
                (is_out ? open_out : open_err) = false;
                continue;
            }
            if (is_out) {
                if (out->size() + static_cast<size_t>(got) > max_out) {
                    too_much = true;
                    open_out = open_err = false;
                    break;
                }
                out->append(buf, static_cast<size_t>(got));
            } else if (err.size() < 8192) {
                err.append(buf, static_cast<size_t>(got));
            }
        }
    }
    close(po[0]);
    close(pe[0]);
    int st = 0;
    if (timed_out || too_much) {
        kill(pid, SIGKILL);
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {
        }
        if (timed_out) {
            o->status = SRC_TIMEOUT;
        } else {
            o->status = SRC_BAD_OUTPUT;
            std::snprintf(o->detail, sizeof(o->detail), "was longer than %zu bytes", max_out);
        }
        out->clear();
        return;
    }
    // The pipes are closed: the tool has ended or is ending; wait for it, but no longer than its time.
    for (;;) {
        const pid_t w = waitpid(pid, &st, WNOHANG);
        if (w == pid) break;
        if (w < 0 && errno != EINTR) break;
        if (now_ms() > deadline) {
            kill(pid, SIGKILL);
            waitpid(pid, &st, 0);
            o->status = SRC_TIMEOUT;
            out->clear();
            return;
        }
        usleep(2000);
    }
    first_line(err, o->err_line, sizeof(o->err_line));
    if (WIFSIGNALED(st)) {
        o->status = SRC_FAILED;
        o->signal = WTERMSIG(st);
        return;
    }
    o->exit_code = WIFEXITED(st) ? WEXITSTATUS(st) : -1;
    o->status = o->exit_code == 0 ? SRC_OK : SRC_FAILED;
}
