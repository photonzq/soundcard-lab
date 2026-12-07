#include "shm_win.h"

#include <cstdio>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

static void set_err(char* err, size_t errlen, const char* what, DWORD code) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s failed, error %lu", what, code);
}

bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    HANDLE h = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, static_cast<DWORD>(bytes >> 32),
                                  static_cast<DWORD>(bytes & 0xFFFFFFFFu), name);
    if (h == nullptr) {
        set_err(err, errlen, "CreateFileMapping", GetLastError());
        return false;
    }
    if (GetLastError() == ERROR_ALREADY_EXISTS) {
        CloseHandle(h);
        set_err(err, errlen, "CreateFileMapping (name already exists)", ERROR_ALREADY_EXISTS);
        return false;
    }
    void* p = MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, static_cast<SIZE_T>(bytes));
    if (p == nullptr) {
        set_err(err, errlen, "MapViewOfFile", GetLastError());
        CloseHandle(h);
        return false;
    }
    m->handle = h;
    m->base = p;
    m->bytes = bytes;
    std::snprintf(m->name, sizeof(m->name), "%s", name);
    return true;
}

bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    HANDLE h = OpenFileMappingA(FILE_MAP_ALL_ACCESS, FALSE, name);
    if (h == nullptr) {
        set_err(err, errlen, "OpenFileMapping", GetLastError());
        return false;
    }
    void* p = MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, 0);
    if (p == nullptr) {
        set_err(err, errlen, "MapViewOfFile", GetLastError());
        CloseHandle(h);
        return false;
    }
    MEMORY_BASIC_INFORMATION info;
    VirtualQuery(p, &info, sizeof(info));
    m->handle = h;
    m->base = p;
    m->bytes = info.RegionSize;
    std::snprintf(m->name, sizeof(m->name), "%s", name);
    return true;
}

void shm_close(SharedMapping* m) {
    if (m->base != nullptr) UnmapViewOfFile(m->base);
    if (m->handle != nullptr) CloseHandle(static_cast<HANDLE>(m->handle));
    std::memset(m, 0, sizeof(*m));
}
