"""The engine's directory withdrawn when the engine stops (interfaces.md, Section 3): engine_dir_withdraw writes process
number 0 into the entry if it still names this engine, so that a client still holding the mapping finds no engine, and
on Linux removes the name, which a stopped engine left in /dev/shm otherwise (Windows removes a name with its last
handle); engine_dir_publish_at publishes under any name, for the checks. The gateway counts process 0 as no process.

    python engine_dir_fix.py REPOSITORY_ROOT"""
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


edit("engine/src/engine_dir.h", [(
"""// Engine: create the directory mapping, or open the one an earlier run left while a client still held it, and write
// the entry. The mapping stays open in *m for the engine's lifetime.
bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen);""",
"""// Engine: create the directory mapping, or open the one an earlier run left while a client still held it, and write
// the entry. The mapping stays open in *m for the engine's lifetime.
bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen);
// The same under another name (the checks).
bool engine_dir_publish_at(SharedMapping* m, const char* name, uint32_t pid, uint64_t start_utc_100ns,
                           const char* control_mapping, const char* command_mapping, char* err, size_t errlen);

// Engine, when it stops: if the entry still names this engine (pid), write process number 0 into it, so that a client
// still holding the mapping finds no engine, and on Linux remove the mapping's name, which outlives the engine there
// (Windows removes a name with its last handle); then close the mapping. An entry that names another engine is left
// as it is. A crash leaves the entry naming a process that no longer runs, which clients check (Section 2, rule 5).
void engine_dir_withdraw(SharedMapping* m, uint32_t pid);"""),
])

edit("engine/src/engine_dir.cpp", [
("""#include <cstdio>
#include <cstring>
#include <new>
""", """#include <cstdio>
#include <cstring>
#include <new>

#if !defined(_WIN32)
#include <sys/mman.h>
#endif
"""),
("""bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen) {
    // Opened if it exists already: a client may still hold the one of an earlier run (shm.h).
    char why[160];
    if (!shm_create_or_open(m, engine_dir_name(), kDirectoryBytes, why, sizeof(why))) {""",
 """bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen) {
    return engine_dir_publish_at(m, engine_dir_name(), pid, start_utc_100ns, control_mapping, command_mapping, err,
                                 errlen);
}

bool engine_dir_publish_at(SharedMapping* m, const char* name, uint32_t pid, uint64_t start_utc_100ns,
                           const char* control_mapping, const char* command_mapping, char* err, size_t errlen) {
    // Opened if it exists already: a client may still hold the one of an earlier run (shm.h).
    char why[160];
    if (!shm_create_or_open(m, name, kDirectoryBytes, why, sizeof(why))) {"""),
("""    std::snprintf(d->command_mapping, sizeof(d->command_mapping), "%s", command_mapping);
    seq_write_end(&d->sequence);
    return true;
}""", """    std::snprintf(d->command_mapping, sizeof(d->command_mapping), "%s", command_mapping);
    seq_write_end(&d->sequence);
    return true;
}

void engine_dir_withdraw(SharedMapping* m, uint32_t pid) {
    if (m->base == nullptr) return;
    EngineDirectory* d = static_cast<EngineDirectory*>(m->base);
    if (d->engine_pid == pid) {  // still this engine's entry: one engine writes it at a time
        seq_write_begin(&d->sequence);
        d->engine_pid = 0;
        seq_write_end(&d->sequence);
#if !defined(_WIN32)
        if (m->name[0] != 0) shm_unlink(m->name);
#endif
    }
    shm_close(m);
}"""),
])

edit("engine/apps/engine_main.cpp", [(
"""    host_publish_state(&host);
    shm_close(&dir_map);
    shm_close(&cmd_map);""", """    host_publish_state(&host);
    engine_dir_withdraw(&dir_map, host.pid);  // a stopped engine leaves no directory behind (interfaces.md, Section 3)
    shm_close(&cmd_map);""")])

edit("gateway/src/engine_link.cpp", [(
"""static bool process_runs(uint32_t pid) {
#ifdef _WIN32""", """static bool process_runs(uint32_t pid) {
    if (pid == 0) return false;  // an engine that stopped writes 0 (engine_dir_withdraw); kill(0, 0) would ask the group
#ifdef _WIN32""")])
