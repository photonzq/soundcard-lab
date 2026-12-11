"""gateway/checks/recorder_check.cpp on Linux as well as Windows (framework plan, Section 37.5): the synthetic engine's
mappings under the platform's prefix, the directory's leftover name removed when its engine no longer runs, the
status folder in a temporary XDG_RUNTIME_DIR, and a UTF-8 folder name. Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "gateway" / "checks" / "recorder_check.cpp"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep('#include "recorder_core.h"\n\n#ifdef _WIN32\nnamespace {\n',
    '#include "recorder_core.h"\n\n#ifndef _WIN32\n#include <sys/mman.h>\n#include <unistd.h>\n#endif\n\n'
    'namespace {\n')
rep("int failures = 0;\n",
    "int failures = 0;\n\n"
    "// The prefix of the mappings' names (interfaces.md, Sections 3 and 27.1).\n"
    "std::string prefix() {\n"
    "#ifdef _WIN32\n"
    "    return \"Local\\\\scm\";\n"
    "#else\n"
    "    return \"/scm-\" + std::to_string(getuid());\n"
    "#endif\n"
    "}\n")
rep('        // Creating the fixed mapping fails if a real engine owns it. Its contents are never replaced.\n'
    '        if (!directory.create("Local\\\\scm-engine", kDirectoryBytes)) return false;\n',
    '        // Creating the fixed mapping fails if a real engine owns it. Its contents are never replaced.\n'
    '        const std::string dir_name = prefix() + "-engine";\n'
    '#ifndef _WIN32\n'
    '        // On Linux the directory\'s name outlives its engine (shm.h): remove it when that engine no longer runs.\n'
    '        SharedMapping old{};\n'
    '        char why[160];\n'
    '        if (shm_open_existing(&old, dir_name.c_str(), why, sizeof(why))) {\n'
    '            const bool live = process_alive(static_cast<const EngineDirectory*>(old.base)->engine_pid);\n'
    '            shm_close(&old);\n'
    '            if (!live) shm_unlink(dir_name.c_str());\n'
    '        }\n'
    '#endif\n'
    '        if (!directory.create(dir_name, kDirectoryBytes)) return false;\n')
rep('silent.create("Local\\\\scm-rec-overrun-" + std::to_string(own_process_id()))',
    'silent.create(prefix() + "-rec-overrun-" + std::to_string(own_process_id()))')
rep('engine.init("Local\\\\scm-rec-check-" + std::to_string(own_process_id()))',
    'engine.init(prefix() + "-rec-check-" + std::to_string(own_process_id()))')
rep('    const auto folder = temp / L"recording space \\u00e9";\n',
    '    const auto folder = temp / fs_path("recording space \\xc3\\xa9");\n')
rep('    _wputenv_s(L"LOCALAPPDATA", temp.c_str());\n',
    '#ifdef _WIN32\n    _wputenv_s(L"LOCALAPPDATA", temp.c_str());\n#else\n'
    '    setenv("XDG_RUNTIME_DIR", temp.c_str(), 1);  // the recorder\'s status folder (record_files.h)\n#endif\n')
rep('#else\nint main() {\n    std::printf("The recorder process check requires the Windows shared-memory transport.\\n");\n'
    '    return 0;\n}\n#endif\n', '')
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
# Then the helper was renamed name_prefix(), since StandIn::init's parameter `prefix` hid it.
