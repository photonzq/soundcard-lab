// Named shared-memory mappings on Windows (framework plan, Section 5). The engine creates each mapping under a fresh
// name and refuses a name that already exists, so that it never meets a mapping an old client still holds open.
// On Linux this file is replaced by one built on shm_open and mmap.
#pragma once

#include <cstddef>
#include <cstdint>

struct SharedMapping {
    void* handle;  // HANDLE of the file mapping
    void* base;    // address of the view
    uint64_t bytes;
    char name[96];
};

// Create a new mapping of `bytes` bytes (zero-filled by the system). Fails if the name exists.
bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen);

// Open an existing mapping read-write and map all of it.
bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen);

void shm_close(SharedMapping* m);
