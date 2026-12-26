// Named shared-memory mappings on Android (shm.h; framework_plan.md, Sections 159.3 and 159.9). Bionic has no POSIX
// shared-memory objects (shm_open), so each mapping is an ASharedMemory region (android/sharedmem.h, API 26). A region
// has no name that another process could open: another process maps it only from its descriptor, which the engine will
// hand to its clients through a socket of its own in the abstract namespace (step 3 of the port). Until that broker
// exists a process maps only the regions it created itself: shm_create and shm_create_or_open work, so that the engine
// runs on its own, shm_open_existing refuses with a sentence that says why, and since no region outlives the processes
// that hold it, shm_remove_stale has nothing to remove.
//
// The region's descriptor stays open in the mapping's handle, for the broker to pass on; shm_close closes it. A region
// is zero-filled like the other systems' mappings; its pages are taken from memory as they are first written, as with
// Linux's objects before posix_fallocate reserved them (shm_posix.cpp), which has no counterpart for a region.
#include "shm.h"

#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstring>

#include <android/sharedmem.h>
#include <sys/mman.h>
#include <unistd.h>

static void set_err(char* err, size_t errlen, const char* what, const char* name, int code) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s(%s) failed: %s", what, name, std::strerror(code));
}

bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    if (bytes == 0 || bytes > SIZE_MAX) {
        set_err(err, errlen, "ASharedMemory_create", name, EINVAL);
        return false;
    }
    // The name labels the region in the process's memory map (/proc/<pid>/maps); it reaches no other process.
    const int fd = ASharedMemory_create(name, static_cast<size_t>(bytes));
    if (fd < 0) {
        set_err(err, errlen, "ASharedMemory_create", name, fd == -1 ? errno : -fd);
        return false;
    }
    void* p = mmap(nullptr, static_cast<size_t>(bytes), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (p == MAP_FAILED) {
        const int code = errno;
        close(fd);
        set_err(err, errlen, "mmap", name, code);
        return false;
    }
    m->handle = reinterpret_cast<void*>(static_cast<intptr_t>(fd));
    m->base = p;
    m->bytes = bytes;
    std::snprintf(m->name, sizeof(m->name), "%s", name);
    return true;
}

// No region of an earlier run can still exist under the name: a new one is made.
bool shm_create_or_open(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    return shm_create(m, name, bytes, err, errlen);
}

bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    if (err != nullptr && errlen > 0)
        std::snprintf(err, errlen,
                      "%s cannot be opened by its name on Android: another process's mapping comes through the "
                      "engine's socket, which the port's third step adds",
                      name);
    return false;
}

void shm_close(SharedMapping* m) {
    if (m->base != nullptr) munmap(m->base, static_cast<size_t>(m->bytes));
    const intptr_t fd = reinterpret_cast<intptr_t>(m->handle);
    if (m->base != nullptr && fd >= 0) close(static_cast<int>(fd));
    std::memset(m, 0, sizeof(*m));
}

int shm_remove_stale(const char*) { return 0; }
