// sysfx.h on Linux: no system effects to switch (interfaces.md, Section 27.4). No journal is kept, so the engine's
// start and stop have nothing to put back; the value reads as unknown, and codes 61 and 62 are refused with this note.
#include "sysfx.h"

#include <cstdio>

static int refuse(char* err, size_t errlen) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "Linux applies no system effects to a PCM");
    return -1;
}

bool sysfx_default_journal(char* path, size_t len, unsigned) {
    if (len > 0) path[0] = 0;
    return false;
}

int sysfx_get(const wchar_t*, int32_t* value, char* err, size_t errlen) {
    *value = -1;
    return refuse(err, errlen);
}

int sysfx_disable(const wchar_t*, const char*, char* err, size_t errlen) { return refuse(err, errlen); }

int sysfx_restore(const wchar_t*, const char*, char* err, size_t errlen) { return refuse(err, errlen); }

int sysfx_restore_all(const char*, char* err, size_t errlen) {
    if (err != nullptr && errlen > 0) err[0] = 0;
    return 0;
}
