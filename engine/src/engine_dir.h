// The directory mapping (notes/framework/interfaces.md, Section 3): a mapping with a fixed name through which clients
// find the engine's current control and command mappings, whose names are fresh for every run.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "shm.h"

constexpr char kMagicDirectory[8] = {'S', 'C', 'M', 'D', 'I', 'R', '0', '1'};
constexpr uint32_t kDirectoryLayoutVersion = 1;
constexpr uint64_t kDirectoryBytes = 4096;

struct EngineDirectory {
    char magic[8];  // kMagicDirectory
    uint32_t layout_version;
    uint32_t engine_pid;
    uint64_t engine_start_utc_100ns;
    std::atomic<uint64_t> sequence;  // odd while the engine writes the entry
    char control_mapping[96];
    char command_mapping[96];
};
static_assert(sizeof(EngineDirectory) == 224, "the directory entry is 224 bytes");

// Several instances of the program on one computer (framework_plan.md, Section 148): each instance's engine writes a
// directory of its own, so that its gateway finds it and no other. Instance 1 keeps the fixed name, and instance k
// from 2 on adds "-k" to it: Local\scm-engine and Local\scm-engine-2 on Windows, /scm-<uid>-engine and
// /scm-<uid>-engine-2 on Linux. The launcher numbers the instances it starts from 1 up to its --port-tries.
constexpr unsigned kMaxInstance = 100;

// The directory's name of instance `instance` (1 to kMaxInstance; 0 is taken as 1), from the engine's name prefix.
void engine_dir_name_for(unsigned instance, char* out, size_t len);

// This program's instance, 1 until set; engine_dir_name() follows it.
void engine_dir_set_instance(unsigned instance);
unsigned engine_dir_instance();

// The name of this program's instance's directory mapping (engine_dir_name_for of engine_dir_instance()).
const char* engine_dir_name();

// Engine: create the directory mapping, or open the one an earlier run left while a client still held it, and write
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
void engine_dir_withdraw(SharedMapping* m, uint32_t pid);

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
