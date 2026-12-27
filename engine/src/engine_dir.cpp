#include "engine_dir.h"

#include <cstdio>
#include <cstring>
#include <new>

#if !defined(_WIN32)
#include <sys/mman.h>
#endif

#include "engine_host.h"
#include "platform.h"
#include "seqlock.h"

static unsigned g_instance = 1;
static char g_name[64];  // engine_dir_name's, made again when the instance is set

void engine_dir_name_for(unsigned instance, char* out, size_t len) {
    if (instance <= 1) std::snprintf(out, len, "%s-engine", plat_name_prefix());
    else std::snprintf(out, len, "%s-engine-%u", plat_name_prefix(), instance);
}

void engine_dir_set_instance(unsigned instance) {
    g_instance = instance < 1 ? 1 : instance;
    g_name[0] = 0;
}

unsigned engine_dir_instance() { return g_instance; }

const char* engine_dir_name() {
    if (g_name[0] == 0) engine_dir_name_for(g_instance, g_name, sizeof(g_name));
    return g_name;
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
#if !defined(_WIN32) && !defined(__ANDROID__)  // Android's regions have no name to remove (shm_android.cpp)
        if (m->name[0] != 0) shm_unlink(m->name);
#endif
    }
    shm_close(m);
}

void engine_dir_lock_name_for(unsigned instance, char* out, size_t len) {
    char dir[64];
    engine_dir_name_for(instance, dir, sizeof(dir));
    std::snprintf(out, len, "%s-lock", dir);
}

int engine_dir_claim(unsigned instance, char* err, size_t errlen) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_take(name, err, errlen);
}

bool engine_dir_claimed(unsigned instance) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_held(name);
}

bool engine_dir_claimed_by(unsigned instance, uint32_t pid) {
    char name[80];
    engine_dir_lock_name_for(instance, name, sizeof(name));
    return plat_lock_taken_by(name, pid);
}
