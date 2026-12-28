"""The launcher takes nothing of the engine's processing core (framework_plan.md, Section 43.3, item 4, the user's
choice: solve it at its origin, and drop unused sections as well). The platform layer is split: engine_base holds the
platform files, the shared memory, the engine directory and the crash report, which call nothing of engine_core or of
the engine host (checked with nm on the package build's objects), and links no engine_core; engine_platform keeps the
engine host and links engine_base and engine_core, so that the engine, its diagnostics and the Android build take what
they took. The launcher links engine_base alone. engine_dir.cpp includes engine_host.h no more, which it never used
(it compiles without it with GCC and MSVC). The package build on Linux puts every function and datum in a section of
its own and lets the linker drop what nothing reaches, as MSVC's /Gy and /OPT:REF do. Each edit is made on HEAD's text
and must match once; a file whose working copy differs from HEAD is not touched. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

OLD_PLATFORM = '''# The platform layer (framework plan, Section 37.3): the names' prefix, the clocks, the console's stop and the shared
# memory (platform.h, shm.h), and the engine host and directory built on them.
if(WIN32)
    add_library(engine_platform STATIC src/platform_win.cpp src/shm_win.cpp src/engine_host.cpp src/engine_dir.cpp
                src/crash_report.cpp)
    target_link_libraries(engine_platform PUBLIC engine_core ole32 dbghelp)
elseif(ANDROID)
    # Android (framework_plan.md, Sections 159.9 and 159.10): bionic has no POSIX shared-memory objects and no separate
    # librt, so the mappings are ASharedMemory regions (shm_android.cpp, libandroid); the crash report names each
    # frame's module through dladdr (libdl).
    add_library(engine_platform STATIC src/platform_posix.cpp src/shm_android.cpp src/engine_host.cpp
                src/engine_dir.cpp src/crash_report.cpp)
    target_link_libraries(engine_platform PUBLIC engine_core android ${CMAKE_DL_LIBS})
else()
    add_library(engine_platform STATIC src/platform_posix.cpp src/shm_posix.cpp src/engine_host.cpp src/engine_dir.cpp
                src/crash_report.cpp)
    # shm_open lives in librt with glibc before 2.34 and in libc since; linking rt is harmless on both.
    target_link_libraries(engine_platform PUBLIC engine_core rt)
endif()
'''

NEW_PLATFORM = '''# The platform layer (framework plan, Section 37.3), in two parts. engine_base: the names' prefix, the clocks, the
# console's stop and the shared memory (platform.h, shm.h), the engine directory (engine_dir.h) and the crash report
# (crash_report.h), which call nothing of the processing core; the launcher links it alone, so that it takes nothing of
# engine_core or of the FFT library behind it (framework_plan.md, Section 43.3, item 4). engine_platform: the engine
# host (engine_host.h), on engine_base and engine_core.
if(WIN32)
    add_library(engine_base STATIC src/platform_win.cpp src/shm_win.cpp src/engine_dir.cpp src/crash_report.cpp)
    # ole32: COM for the threads (platform_win.cpp); dbghelp: the crash report's stack walk
    target_link_libraries(engine_base PUBLIC ole32 dbghelp)
elseif(ANDROID)
    # Android (framework_plan.md, Sections 159.9 and 159.10): bionic has no POSIX shared-memory objects and no separate
    # librt, so the mappings are ASharedMemory regions (shm_android.cpp, libandroid); the crash report names each
    # frame's module through dladdr (libdl).
    add_library(engine_base STATIC src/platform_posix.cpp src/shm_android.cpp src/engine_dir.cpp src/crash_report.cpp)
    target_link_libraries(engine_base PUBLIC android ${CMAKE_DL_LIBS})
else()
    add_library(engine_base STATIC src/platform_posix.cpp src/shm_posix.cpp src/engine_dir.cpp src/crash_report.cpp)
    # shm_open lives in librt with glibc before 2.34 and in libc since; linking rt is harmless on both.
    target_link_libraries(engine_base PUBLIC rt)
endif()
target_include_directories(engine_base PUBLIC src)
target_link_libraries(engine_base PUBLIC Threads::Threads)  # pthread_sigmask (platform_posix.cpp)
add_library(engine_platform STATIC src/engine_host.cpp)
target_link_libraries(engine_platform PUBLIC engine_base engine_core)
'''

EDITS = {
    "engine/CMakeLists.txt": [(OLD_PLATFORM, NEW_PLATFORM)],
    "launcher/CMakeLists.txt": [
        ("# the engine and the gateway and stops them together. It finds a running engine through the engine's own directory\n"
         "# mapping code (engine/src: engine_dir, shm, platform).\n",
         "# the engine and the gateway and stops them together. It finds a running engine through the engine's own directory\n"
         "# mapping code (engine/src: engine_dir, shm, platform), which engine_base holds without the engine's processing core\n"
         "# (framework_plan.md, Section 43.3, item 4).\n"),
        ("target_link_libraries(launcher PRIVATE engine_platform)\n", "target_link_libraries(launcher PRIVATE engine_base)\n"),
    ],
    "engine/src/engine_dir.cpp": [
        ('#include "engine_host.h"\n#include "platform.h"\n', '#include "platform.h"\n'),
    ],
    "CMakeLists.txt": [
        ('    string(APPEND CMAKE_EXE_LINKER_FLAGS " -static-libstdc++ -static-libgcc")\nendif()\n',
         '    string(APPEND CMAKE_EXE_LINKER_FLAGS " -static-libstdc++ -static-libgcc")\n'
         '    # Every function and datum in a section of its own, and the linker dropping what nothing reaches, as MSVC\'s /Gy\n'
         '    # and /OPT:REF do for the Windows build (framework_plan.md, Section 43.3, item 4); the libraries built before\n'
         '    # (FFTW, HDF5, zlib-ng) lose their objects that nothing reaches.\n'
         '    add_compile_options(-ffunction-sections -fdata-sections)\n'
         '    add_link_options(LINKER:--gc-sections)\n'
         'endif()\n'),
    ],
}


def main():
    new = {}
    for path, edits in EDITS.items():
        head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
        work = (root / path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
            sys.exit(f"{path}: the file in {root} differs from HEAD; nothing written")
        text = head
        for old, rep in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path}: {n} matches for {old[:70]!r}; nothing written")
            text = text.replace(old, rep)
        new[root / path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
