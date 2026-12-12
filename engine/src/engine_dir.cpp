#include "engine_dir.h"

#include <cstdio>
#include <cstring>
#include <new>

#if !defined(_WIN32)
#include <sys/mman.h>
#endif

#include "engine_host.h"
#include "seqlock.h"

const char* engine_dir_name() {
    static char name[64];
    if (name[0] == 0) std::snprintf(name, sizeof(name), "%s-engine", plat_name_prefix());
    return name;
}

bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen) {
    return engine_dir_publish_at(m, engine_dir_name(), pid, start_utc_100ns, control_mapping, command_mapping, err,
                                 errlen);
}

bool engine_dir_publish_at(SharedMapping* m, const char* name, uint32_t pid, uint64_t start_utc_100ns,
                           const char* control_mapping, const char* command_mapping, char* err, size_t errlen) {
    // Opened if it exists already: a client may still hold the one of an earlier run (shm.h).
    char why[160];
    if (!shm_create_or_open(m, name, kDirectoryBytes, why, sizeof(why))) {
        std::snprintf(err, errlen, "directory: %s", why);
        return false;
    }

    EngineDirectory* d = static_cast<EngineDirectory*>(m->base);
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
}
