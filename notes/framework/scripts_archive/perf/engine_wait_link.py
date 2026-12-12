"""gateway/src/engine_link.{h,cpp}: the engine this link attached to is remembered (its control mapping's name and, on
Windows, a handle on its process), and engine_same_runs() says whether that engine still runs and the directory still
names it, so that a lapsed heartbeat can be told from an engine that stopped or was replaced.

    python engine_wait_link.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/engine_link.h", [
("""    int client;
    uint32_t pid;
""", """    int client;
    uint32_t pid;
    std::string control_name;  // the control mapping the directory named when this link attached
    void* process;             // Windows: a handle on the engine's process, to see whether that process ended
"""),
("""// False once the engine's heartbeat has not changed for three heartbeat intervals.
bool engine_alive(EngineLink* e);""", """// False once the engine's heartbeat has not changed for three heartbeat intervals.
bool engine_alive(EngineLink* e);
// True while the engine process this link attached to still runs and the directory still names its control mapping:
// a heartbeat that lapses then belongs to an engine that is busy or paused, not to one that stopped or was replaced,
// and the gateway keeps the link and its settings (interfaces.md, Section 8).
bool engine_same_runs(EngineLink* e);"""),
])

edit("gateway/src/engine_link.cpp", [
("""#include <windows.h>
static uint32_t own_pid() { return static_cast<uint32_t>(GetCurrentProcessId()); }
#else
#include <unistd.h>
static uint32_t own_pid() { return static_cast<uint32_t>(getpid()); }
#endif""", """#include <windows.h>
static uint32_t own_pid() { return static_cast<uint32_t>(GetCurrentProcessId()); }
#else
#include <cerrno>
#include <csignal>
#include <unistd.h>
static uint32_t own_pid() { return static_cast<uint32_t>(getpid()); }
#endif"""),
("""static void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
""", """static void sleep_ms(int ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

// The directory entry under its sequence count (interfaces.md, Section 3); false while a writer keeps it busy.
static bool read_directory(const SharedMapping* dir, EngineDirectory* copy) {
    EngineDirectory* d = static_cast<EngineDirectory*>(dir->base);
    for (int attempt = 0; attempt < 1000; ++attempt) {
        uint64_t b = seq_read_begin(&d->sequence);
        if (b & 1) continue;
        std::memcpy(static_cast<void*>(copy), d, sizeof(*copy));
        if (seq_read_valid(&d->sequence, b)) return true;
    }
    return false;
}
"""),
("""    e->client = -1;
    e->beat_stop.store(false);""", """    e->client = -1;
    e->process = nullptr;
    e->beat_stop.store(false);"""),
("""    // The directory entry under its sequence count (interfaces.md, Section 3).
    EngineDirectory* d = static_cast<EngineDirectory*>(e->dir.base);
    EngineDirectory copy;
    bool got = false;
    for (int attempt = 0; attempt < 1000 && !got; ++attempt) {
        uint64_t b = seq_read_begin(&d->sequence);
        if (b & 1) continue;
        std::memcpy(static_cast<void*>(&copy), d, sizeof(copy));
        got = seq_read_valid(&d->sequence, b);
    }
    if (!got) {""", """    EngineDirectory copy;
    if (!read_directory(&e->dir, &copy)) {"""),
("""    e->pid = copy.engine_pid;
    std::string ctl_name = field_text(copy.control_mapping, sizeof(copy.control_mapping));""", """    e->pid = copy.engine_pid;
    std::string ctl_name = field_text(copy.control_mapping, sizeof(copy.control_mapping));
    e->control_name = ctl_name;"""),
("""    e->heartbeat_ms = e->cv.hdr->heartbeat_interval_ms;
    e->client = command_claim_client(&e->cmdv, own_pid(), client_name);""", """    e->heartbeat_ms = e->cv.hdr->heartbeat_interval_ms;
#ifdef _WIN32
    // A handle keeps telling this process's end even after its number is given to another process.
    e->process = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(e->pid));
#endif
    e->client = command_claim_client(&e->cmdv, own_pid(), client_name);"""),
("""    shm_close(&e->cmd);
    shm_close(&e->ctl);
    shm_close(&e->dir);
    delete e;
}""", """    shm_close(&e->cmd);
    shm_close(&e->ctl);
    shm_close(&e->dir);
#ifdef _WIN32
    if (e->process != nullptr) CloseHandle(static_cast<HANDLE>(e->process));
#endif
    delete e;
}"""),
("""bool engine_state(EngineLink* e, StateFields* out) { return state_read(e->cv.state, out); }""", """bool engine_same_runs(EngineLink* e) {
#ifdef _WIN32
    if (e->process == nullptr || WaitForSingleObject(static_cast<HANDLE>(e->process), 0) != WAIT_TIMEOUT) return false;
#else
    if (kill(static_cast<pid_t>(e->pid), 0) != 0 && errno != EPERM) return false;
#endif
    EngineDirectory copy;
    if (!read_directory(&e->dir, &copy)) return true;  // a writer busy with it now: an engine starting, so it runs
    return copy.engine_pid == e->pid &&
           field_text(copy.control_mapping, sizeof(copy.control_mapping)) == e->control_name;
}

bool engine_state(EngineLink* e, StateFields* out) { return state_read(e->cv.state, out); }"""),
])
