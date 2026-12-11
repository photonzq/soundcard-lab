#include "engine_dir.h"

#include <cstdio>
#include <cstring>
#include <new>

#include "engine_host.h"
#include "seqlock.h"

const char* engine_dir_name() {
    static char name[64];
    if (name[0] == 0) std::snprintf(name, sizeof(name), "%s-engine", plat_name_prefix());
    return name;
}

bool engine_dir_publish(SharedMapping* m, uint32_t pid, uint64_t start_utc_100ns, const char* control_mapping,
                        const char* command_mapping, char* err, size_t errlen) {
    // Opened if it exists already: a client may still hold the one of an earlier run (shm.h).
    char why[160];
    if (!shm_create_or_open(m, engine_dir_name(), kDirectoryBytes, why, sizeof(why))) {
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
