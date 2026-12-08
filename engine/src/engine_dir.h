// The directory mapping (notes/framework/interfaces.md, Section 3): a mapping with a fixed name through which clients
// find the engine's current control and command mappings, whose names are fresh for every run.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "shm_win.h"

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

// The fixed name of the directory mapping, from the engine's name prefix.
const char* engine_dir_name();

// Engine: create the directory mapping, or open the one an earlier run left while a client still held it, and write
// the entry. The mapping stays open in *m for the engine's lifetime.
bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen);
