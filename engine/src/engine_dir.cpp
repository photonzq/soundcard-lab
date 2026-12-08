#include "engine_dir.h"

#include <cstdio>
#include <cstring>
#include <new>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#include "engine_host.h"
#include "seqlock.h"

const char* engine_dir_name() {
    static char name[64];
    if (name[0] == 0) std::snprintf(name, sizeof(name), "%s-engine", kNamePrefix);
    return name;
}

bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    // CreateFileMapping opens the mapping if it exists already (a client may still hold the one of an earlier run).
    HANDLE h = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0,
                                  static_cast<DWORD>(kDirectoryBytes), engine_dir_name());
    if (h == nullptr) {
        std::snprintf(err, errlen, "CreateFileMapping(directory) failed, error %lu", GetLastError());
        return false;
    }
    void* p = MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, static_cast<SIZE_T>(kDirectoryBytes));
    if (p == nullptr) {
        std::snprintf(err, errlen, "MapViewOfFile(directory) failed, error %lu", GetLastError());
        CloseHandle(h);
        return false;
    }
    m->handle = h;
    m->base = p;
    m->bytes = kDirectoryBytes;
    std::snprintf(m->name, sizeof(m->name), "%s", engine_dir_name());

    EngineDirectory* d = static_cast<EngineDirectory*>(p);
    seq_write_begin(&d->sequence);
    std::memcpy(d->magic, kMagicDirectory, 8);
    d->layout_version = kDirectoryLayoutVersion;
    d->engine_pid = pid;
    d->engine_start_utc_100ns = start_utc_100ns;
    std::memset(d->control_mapping, 0, sizeof(d->control_mapping));
    std::memset(d->command_mapping, 0, sizeof(d->command_mapping));
    std::snprintf(d->control_mapping, sizeof(d->control_mapping), "%s", control_mapping);
    std::snprintf(d->command_mapping, sizeof(d->command_mapping), "%s", command_mapping);
    seq_write_end(&d->sequence);
    return true;
}
