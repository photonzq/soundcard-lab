"""engine_main.cpp through audio.h and platform.h (framework plan, Section 37.3)."""
import pathlib, re, sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, (n, old[:70])
    s = s.replace(old, new)


rep("#ifndef WIN32_LEAN_AND_MEAN\n#define WIN32_LEAN_AND_MEAN\n#endif\n#include <windows.h>\n#include <objbase.h>\n\n", "")
rep('#include "wasapi_devices.h"\n#include "wasapi_stream.h"\n#include "wasapi_sysfx.h"\n', '#include "platform.h"\n#include "sysfx.h"\n')
rep('#include "command_ring.h"\n', '#include "audio.h"\n#include "command_ring.h"\n')

rep("static BOOL WINAPI on_ctrl(DWORD) {\n    g_stop.store(1);\n    return TRUE;\n}\n\n", "")

# Options: the threads' real-time priority on Linux.
rep("    ProcessingMode processing;  // shared input: raw (default) or Windows' processing\n};",
    "    ProcessingMode processing;  // shared input: raw (default) or Windows' processing\n"
    "    uint32_t rt_priority;       // Linux: SCHED_FIFO priority of the stream threads (0: normal scheduling)\n};")
rep('        "  --processing raw|default  shared input: bypass Windows\' processing (raw, the default) or keep it\\n"\n',
    '        "  --processing raw|default  shared input: bypass Windows\' processing (raw, the default) or keep it\\n"\n'
    '        "  --rt-priority P      Linux: SCHED_FIFO priority of the stream threads, 1 to 99 (default 80; 0: normal)\\n"\n')
rep("    o->position_tolerance_ms = 1;\n", "    o->position_tolerance_ms = 1;\n    o->rt_priority = 80;\n")
rep('        else if (!std::strcmp(a, "--ramp-ms")) o->ramp_ms = std::atof(argv[++i]);\n',
    '        else if (!std::strcmp(a, "--ramp-ms")) o->ramp_ms = std::atof(argv[++i]);\n'
    '        else if (!std::strcmp(a, "--rt-priority")) {\n'
    '            const int v = std::atoi(argv[++i]);\n'
    '            if (v < 0 || v > 99) return false;\n'
    '            o->rt_priority = static_cast<uint32_t>(v);\n'
    '        }\n')

rep("    return MultiByteToWideChar(CP_UTF8, 0, buf, -1, id, static_cast<int>(n)) > 0;\n",
    "    return plat_utf8_to_wide(buf, id, n);\n")
rep("    sc.processing = processing;\n", "    sc.processing = processing;\n    sc.rt_priority = o.rt_priority;\n")
rep("    WideCharToMultiByte(CP_UTF8, 0, ws.id, -1, st->device_id, sizeof(st->device_id), nullptr, nullptr);\n",
    "    plat_wide_to_utf8(ws.id, st->device_id, sizeof(st->device_id));\n")
rep("""static bool process_alive(uint32_t pid) {
    HANDLE h = OpenProcess(SYNCHRONIZE, FALSE, pid);
    if (h == nullptr) return false;
    bool alive = WaitForSingleObject(h, 0) == WAIT_TIMEOUT;
    CloseHandle(h);
    return alive;
}""", "static bool process_alive(uint32_t pid) { return plat_process_alive(pid); }")

rep("            CoInitializeEx(nullptr, COINIT_MULTITHREADED);\n", "            plat_thread_begin();\n")
rep("        CoInitializeEx(nullptr, COINIT_MULTITHREADED);\n", "        plat_thread_begin();\n")
rep("        CoUninitialize();\n    });", "        plat_thread_end();\n    });")
rep("            CoUninitialize();\n        });", "            plat_thread_end();\n        });")

rep("""    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCtrlHandler(on_ctrl, TRUE);
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) {
        std::printf("COM initialisation failed\\n");
        return 1;
    }
    char err[256];
""", """    char err[256];
    if (!plat_init(&g_stop, err, sizeof(err))) {
        std::printf("%s\\n", err);
        return 1;
    }
    // Linux: remove the mappings an engine of this user left when it ended without stopping (shm.h).
    const int stale = shm_remove_stale(plat_name_prefix());
    if (stale > 0) std::printf("removed %d mapping(s) left by an earlier run that did not stop\\n", stale);
""")
rep("    char journal[MAX_PATH * 3] = \"\";\n", "    char journal[1024] = \"\";\n")
rep("                    Sleep(1);\n", "                    plat_sleep_ms(1);\n")
rep("    host_close(&host);\n    CoUninitialize();\n", "    host_close(&host);\n    plat_done();\n")
rep("kNamePrefix", "plat_name_prefix()", 2)

n_ws = s.count("WasapiStream")
s = s.replace("WasapiStream", "AudioStream")
s, n_fn = re.subn(r"\bwasapi_(open|start|stop|close|capture_loop|render_loop|volume_read|effects_refresh|list)\b",
                  r"audio_\1", s)
left = re.findall(r"\b(?:wasapi_\w+|CoInitializeEx|CoUninitialize|WINAPI|DWORD|HANDLE|MAX_PATH|Sleep\(|WideCharToMultiByte|MultiByteToWideChar)", s)
p.write_text(s, encoding="utf-8", newline="\n")
print("WasapiStream:", n_ws, "wasapi_ calls:", n_fn, "left:", left)

# Added after the first Windows build: the log lines' local time through platform.h (plat_local_time), in place of
# GetLocalTime, in engine_main.cpp, platform.h, platform_win.cpp and platform_posix.cpp (a short second edit).
# Also after the first Windows run of platform_checks: both platforms refuse an identifier too long for its buffer, and
# both cut a long name at a whole character (platform.h, platform_win.cpp, platform_posix.cpp, platform_checks.cpp).
