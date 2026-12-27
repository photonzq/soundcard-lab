// Named shared-memory mappings (framework plan, Sections 5 and 37). The engine creates each mapping under a fresh name
// and refuses a name that already exists, so that it never meets a mapping an old client still holds open.
//
// Windows (shm_win.cpp): a named file mapping backed by the paging file, in the session-local namespace (Local\...);
// the system removes it when the last handle closes.
// Linux (shm_posix.cpp): a POSIX shared-memory object in /dev/shm (shm_open, ftruncate, mmap with MAP_SHARED), created
// with mode 0600 for its owner alone. An object stays in /dev/shm until its name is removed, so the process that created
// it removes the name in shm_close; a client's view stays valid after that until the client closes it
// (notes/framework/interfaces.md, Section 27.1).
// Android (shm_android.cpp): an ASharedMemory region, which has no name another process could open. The engine is the
// hub that hands the regions' descriptors out over its socket in the abstract namespace (framework_plan.md, Section
// 159.17): the gateway and the recorder open the engine's regions through it, and the gateway registers there the
// regions it creates for the engine. Each process opens the regions it created itself directly.
#pragma once

#include <cstddef>
#include <cstdint>

struct SharedMapping {
    void* handle;    // Windows: the HANDLE of the file mapping; Linux: unused (the descriptor is closed after mmap)
    void* base;      // address of the view
    uint64_t bytes;  // a mapping opened by name: Windows rounds it up to whole pages, Linux gives the object's size
    char name[96];
    bool unlink_on_close;  // Linux: this process created the object and removes its name in shm_close
};

// Create a new mapping of `bytes` bytes (zero-filled by the system). Fails if the name exists.
bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen);

// Open the mapping of this name if it exists, or create it with `bytes` bytes, and map `bytes` bytes of it. Used for
// the directory mapping, which a client may still hold from an earlier run. On Linux shm_close leaves its name in
// place, as a client's handle keeps the mapping on Windows, so that a client holding it sees the next engine's entry;
// the engine removes the directory's name itself when it stops (engine_dir_withdraw).
bool shm_create_or_open(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen);

// Open an existing mapping read-write and map all of it.
bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen);

void shm_close(SharedMapping* m);

// Linux: remove the objects whose names begin with `prefix` followed by "-<kind>-<pid>-" and whose process no longer
// runs (an engine that ended without stopping, for example after a crash, leaves them in /dev/shm). Returns the number
// removed. Windows: the system removes such mappings itself; returns 0.
int shm_remove_stale(const char* prefix);

#if defined(__ANDROID__)
// The hub (shm_android.cpp; framework_plan.md, Section 159.17): its socket soundcardlab-engine and the thread that
// serves it. The engine starts it before it creates its first region and stops it at its end; a check that stands in
// for the engine does the same. False, with the reason, if the socket cannot be opened (another engine holds it).
bool shm_serve_start(char* err, size_t errlen);
void shm_serve_stop();
#endif
