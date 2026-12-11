// Named shared-memory mappings on Linux (shm.h): POSIX shared-memory objects in /dev/shm.
#include "shm.h"

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <dirent.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

static void set_err(char* err, size_t errlen, const char* what, const char* name, int code) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s(%s) failed: %s", what, name, std::strerror(code));
}

// Map `bytes` bytes of the open descriptor and close it; the view keeps the object.
static bool map_fd(SharedMapping* m, int fd, const char* name, uint64_t bytes, char* err, size_t errlen) {
    void* p = mmap(nullptr, static_cast<size_t>(bytes), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    const int code = errno;
    close(fd);
    if (p == MAP_FAILED) {
        set_err(err, errlen, "mmap", name, code);
        return false;
    }
    m->base = p;
    m->bytes = bytes;
    std::snprintf(m->name, sizeof(m->name), "%s", name);
    return true;
}

// An object of another user under our name is refused: the names carry the user's id, so it can only be planted.
static bool owned(int fd, const char* name, struct stat* st, char* err, size_t errlen) {
    if (fstat(fd, st) != 0) {
        set_err(err, errlen, "fstat", name, errno);
        return false;
    }
    if (st->st_uid != geteuid()) {
        if (err != nullptr && errlen > 0)
            std::snprintf(err, errlen, "%s belongs to user %u, not to this user", name, static_cast<unsigned>(st->st_uid));
        return false;
    }
    return true;
}

bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    const int fd = shm_open(name, O_RDWR | O_CREAT | O_EXCL, 0600);
    if (fd < 0) {
        set_err(err, errlen, "shm_open", name, errno);
        return false;
    }
    // Reserve the whole size now: tmpfs allocates pages as they are first written, and a write the file system has no
    // room for would stop the engine with SIGBUS in the middle of a measurement. posix_fallocate fails here instead.
    int code = ftruncate(fd, static_cast<off_t>(bytes)) == 0 ? 0 : errno;
    if (code == 0) code = posix_fallocate(fd, 0, static_cast<off_t>(bytes));
    if (code != 0) {
        set_err(err, errlen, code == ENOSPC ? "posix_fallocate (no room in /dev/shm)" : "ftruncate", name, code);
        close(fd);
        shm_unlink(name);
        return false;
    }
    if (!map_fd(m, fd, name, bytes, err, errlen)) {
        shm_unlink(name);
        return false;
    }
    m->unlink_on_close = true;
    return true;
}

bool shm_create_or_open(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    const int fd = shm_open(name, O_RDWR | O_CREAT, 0600);
    if (fd < 0) {
        set_err(err, errlen, "shm_open", name, errno);
        return false;
    }
    struct stat st;
    if (!owned(fd, name, &st, err, errlen)) {
        close(fd);
        return false;
    }
    if (static_cast<uint64_t>(st.st_size) < bytes && ftruncate(fd, static_cast<off_t>(bytes)) != 0) {
        set_err(err, errlen, "ftruncate", name, errno);
        close(fd);
        return false;
    }
    return map_fd(m, fd, name, bytes, err, errlen);
}

bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    const int fd = shm_open(name, O_RDWR, 0);
    if (fd < 0) {
        set_err(err, errlen, "shm_open", name, errno);
        return false;
    }
    struct stat st;
    if (!owned(fd, name, &st, err, errlen)) {
        close(fd);
        return false;
    }
    if (st.st_size <= 0) {
        set_err(err, errlen, "shm_open (empty object)", name, EINVAL);
        close(fd);
        return false;
    }
    return map_fd(m, fd, name, static_cast<uint64_t>(st.st_size), err, errlen);
}

void shm_close(SharedMapping* m) {
    if (m->base != nullptr) munmap(m->base, static_cast<size_t>(m->bytes));
    if (m->unlink_on_close && m->name[0] != 0) shm_unlink(m->name);
    std::memset(m, 0, sizeof(*m));
}

int shm_remove_stale(const char* prefix) {
    // The prefix is "/scm-<uid>"; the objects in /dev/shm are named without the leading slash.
    const char* stem = prefix[0] == '/' ? prefix + 1 : prefix;
    const size_t n = std::strlen(stem);
    DIR* d = opendir("/dev/shm");
    if (d == nullptr) return 0;
    int removed = 0;
    const pid_t self = getpid();
    while (dirent* e = readdir(d)) {
        const char* s = e->d_name;
        // <stem>-<kind>-<pid>-...: kind is three lowercase letters (ctl, str, flt, res, lck, dev, cmd).
        if (std::strncmp(s, stem, n) != 0 || s[n] != '-') continue;
        const char* k = s + n + 1;
        if (!(k[0] >= 'a' && k[0] <= 'z' && k[1] >= 'a' && k[1] <= 'z' && k[2] >= 'a' && k[2] <= 'z' && k[3] == '-'))
            continue;
        char* end = nullptr;
        const long pid = std::strtol(k + 4, &end, 10);
        if (end == k + 4 || *end != '-' || pid <= 0 || pid == self) continue;
        if (kill(static_cast<pid_t>(pid), 0) == 0 || errno != ESRCH) continue;  // still runs (or not ours to ask)
        struct stat st;
        if (fstatat(dirfd(d), s, &st, 0) != 0 || st.st_uid != geteuid()) continue;
        char name[300];
        std::snprintf(name, sizeof(name), "/%s", s);
        if (shm_unlink(name) == 0) ++removed;
    }
    closedir(d);
    return removed;
}
