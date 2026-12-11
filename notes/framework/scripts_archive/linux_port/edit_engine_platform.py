"""Make the engine's host, directory and device list portable (framework plan, Section 37.3)."""
import pathlib, sys

src = pathlib.Path(sys.argv[1])


def edit(name, pairs):
    p = src / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, (name, n, old[:60])
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")


WINH = "#ifndef WIN32_LEAN_AND_MEAN\n#define WIN32_LEAN_AND_MEAN\n#endif\n#include <windows.h>\n"

edit("sysfx.h", [(
    "// each device by listing the effects of a new stream (wasapi_stream.h).\n#pragma once",
    "// each device by listing the effects of a new stream (wasapi_stream.h).\n//\n"
    "// Windows: wasapi_sysfx.cpp. Linux applies no system effects to a PCM (interfaces.md, Section 27.4): sysfx_none.cpp\n"
    "// gives no journal, reports every endpoint's value as unknown and refuses every change.\n#pragma once")])

edit("wasapi_sysfx.cpp", [('#include "wasapi_sysfx.h"', '#include "sysfx.h"')])

edit("engine_host.h", [
    ('#include "shm_layout.h"\n#include "shm_win.h"\n\nconstexpr const char* kNamePrefix = "Local\\\\scm";\n',
     '#include "platform.h"\n#include "shm.h"\n#include "shm_layout.h"\n'),
    ("<prefix>-str-<pid>-<start>-<generation>, in the session-local namespace. The prefix is a placeholder until the program\n"
     "// has a name.",
     "<prefix>-str-<pid>-<start>-<generation>, the prefix plat_name_prefix() (platform.h): \"Local\\scm\" in Windows'\n"
     "// session-local namespace, \"/scm-<uid>\" on Linux."),
])

edit("engine_host.cpp", [
    ("\n" + WINH, "\n"),
    ("uint64_t host_utc_now_100ns() {\n    FILETIME ft;\n    GetSystemTimePreciseAsFileTime(&ft);\n"
     "    return (uint64_t{ft.dwHighDateTime} << 32) | ft.dwLowDateTime;\n}",
     "uint64_t host_utc_now_100ns() { return plat_utc_100ns(); }"),
    ("h->pid = GetCurrentProcessId();", "h->pid = plat_pid();"),
])
p = src / "engine_host.cpp"
s = p.read_text(encoding="utf-8")
k = s.count("kNamePrefix")
s = s.replace("kNamePrefix", "plat_name_prefix()")
p.write_text(s, encoding="utf-8", newline="\n")
print("engine_host.cpp: kNamePrefix replaced", k, "times")

edit("engine_dir.h", [('#include "shm_win.h"', '#include "shm.h"')])
edit("engine_dir.cpp", [
    ("#include <new>\n\n" + WINH, "#include <new>\n"),
    ('std::snprintf(name, sizeof(name), "%s-engine", kNamePrefix);',
     'std::snprintf(name, sizeof(name), "%s-engine", plat_name_prefix());'),
    ("""    std::memset(m, 0, sizeof(*m));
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

    EngineDirectory* d = static_cast<EngineDirectory*>(p);""",
     """    // Opened if it exists already: a client may still hold the one of an earlier run (shm.h).
    char why[160];
    if (!shm_create_or_open(m, engine_dir_name(), kDirectoryBytes, why, sizeof(why))) {
        std::snprintf(err, errlen, "directory: %s", why);
        return false;
    }

    EngineDirectory* d = static_cast<EngineDirectory*>(m->base);"""),
])

edit("device_list.h", [(
    "// Windows (device_list.cpp). List the active endpoints",
    "// device_list.cpp, through the platform's audio layer (audio.h). List the active endpoints")])
edit("device_list.cpp", [
    ("// The engine's list of audio endpoints (device_list.h), filled from WASAPI.",
     "// The engine's list of audio endpoints (device_list.h), filled from the platform's audio layer (audio.h): WASAPI on\n"
     "// Windows, ALSA on Linux."),
    ("#include <vector>\n\n" + WINH + "\n#include \"shm_layout.h\"\n#include \"wasapi_devices.h\"\n",
     "#include <vector>\n\n#include \"audio.h\"\n#include \"platform.h\"\n#include \"shm_layout.h\"\n"),
    ("    out[0] = 0;\n    if (w != nullptr && w[0] != 0) WideCharToMultiByte(CP_UTF8, 0, w, -1, out, static_cast<int>(n), nullptr, nullptr);\n"
     "    out[n - 1] = 0;\n",
     "    plat_wide_to_utf8(w, out, n);\n"),
    ("const int n = wasapi_list(capture,", "const int n = audio_list(capture,"),
    ("const int nf = wasapi_exclusive_formats(d.id,", "const int nf = audio_exclusive_formats(d.id,"),
])
print("done")
