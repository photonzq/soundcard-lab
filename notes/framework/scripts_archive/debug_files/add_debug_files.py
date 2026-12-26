"""The option SCM_DEBUG_FILES, off by default (framework_plan.md, Section 43.3, item 5, the user's choice): the root
CMakeLists.txt compiles with debug information when it is on and gains the target debug_files, which writes the
programs' debug information beside the package; packaging/README-debug.txt goes into that archive; the two package
scripts take --debug-files; BUILDING.md's package section says so. Each edit must match once in the tree given; the
script stops before writing anything if one does not. Line endings are kept as each file has them.

    python add_debug_files.py <source tree>      (a scratch export to test, or the repository root)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CMAKE_OPTION = r'''# ---- debug files, off by default (notes/framework/framework_plan.md, Section 43.3, item 5) ---------------------------
# With SCM_DEBUG_FILES the programs are compiled with debug information, which the package itself never carries (CPack
# strips the Linux programs; on Windows it stays in the PDB files): the target debug_files writes it beside the package,
# <package>-debug.tar.gz (.zip on Windows), so that a crash report's module and offset can be read as a function, a file
# and a line. Neither -g nor /Zi changes the code compiled; only the build takes longer. Off while the program is still
# changing fast (the user's choice); the package scripts take --debug-files.
option(SCM_DEBUG_FILES "Write the programs' debug information to files beside the package (not into it)" OFF)
if(SCM_DEBUG_FILES)
    if(MSVC)
        set(CMAKE_MSVC_DEBUG_INFORMATION_FORMAT ProgramDatabase)  # /Zi (policy CMP0141)
        # /DEBUG writes the PDB and would turn off /OPT:REF and /OPT:ICF, which a release link has: both given again.
        # /PDBALTPATH writes the PDB's file name alone into the program, not the build computer's folder.
        add_link_options(/DEBUG /OPT:REF /OPT:ICF /PDBALTPATH:%_PDB%)
    else()
        # The source, build and home folders written as /src, /build and ~ in the debug information, so that it names
        # no folder of the build computer and addr2line prints /src/engine/...; -fdebug-prefix-map changes the debug
        # information alone, not __FILE__, and the last map that matches wins, so the home folder's comes first.
        if(DEFINED ENV{HOME} AND NOT "$ENV{HOME}" STREQUAL "")
            add_compile_options("-fdebug-prefix-map=$ENV{HOME}=~")
        endif()
        add_compile_options(-g "-fdebug-prefix-map=${CMAKE_BINARY_DIR}=/build"
                            "-fdebug-prefix-map=${CMAKE_SOURCE_DIR}=/src")
    endif()
endif()

'''

CMAKE_TARGET = r'''
# ---- the debug files beside the package (SCM_DEBUG_FILES) ------------------------------------------------------------
#   <package>-debug/          in the package's layout, each program's debug information:
#     soundcardlab.debug, bin/engine.debug, ...     on Linux, by objcopy --only-keep-debug, with the program's build ID
#     soundcardlab.pdb, bin/engine.pdb, ...         on Windows, the linker's PDB files
#     README.txt                                     how a crash report is read with them (packaging/README-debug.txt)
#   cmake --build --preset package-linux --target debug_files    -> <package>-debug.tar.gz (.zip on Windows)
if(SCM_DEBUG_FILES)
    set(scm_debug_name "${scm_package_name}-debug")
    set(scm_debug_programs launcher engine gateway recorder)
    if(ENGINE_FFTW)
        list(APPEND scm_debug_programs fft_wisdom)
    endif()
    set(scm_debug_steps
        COMMAND "${CMAKE_COMMAND}" -E rm -rf "${scm_debug_name}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${scm_debug_name}/bin"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_CURRENT_SOURCE_DIR}/packaging/README-debug.txt"
                "${scm_debug_name}/README.txt")
    foreach(program IN LISTS scm_debug_programs)
        if(program STREQUAL "launcher")
            set(folder "")
        else()
            set(folder "bin/")
        endif()
        if(MSVC)
            list(APPEND scm_debug_steps
                 COMMAND "${CMAKE_COMMAND}" -E copy "$<TARGET_PDB_FILE:${program}>" "${scm_debug_name}/${folder}")
        else()
            list(APPEND scm_debug_steps
                 COMMAND "${CMAKE_OBJCOPY}" --only-keep-debug --compress-debug-sections "$<TARGET_FILE:${program}>"
                         "${scm_debug_name}/${folder}$<TARGET_FILE_NAME:${program}>.debug")
        endif()
    endforeach()
    if(WIN32)
        list(APPEND scm_debug_steps
             COMMAND "${CMAKE_COMMAND}" -E tar cf "${scm_debug_name}.zip" --format=zip "${scm_debug_name}")
    else()
        list(APPEND scm_debug_steps
             COMMAND "${CMAKE_COMMAND}" -E tar czf "${scm_debug_name}.tar.gz" "${scm_debug_name}")
    endif()
    add_custom_target(debug_files ${scm_debug_steps} WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
                      COMMENT "Writing ${scm_debug_name} beside the package" VERBATIM)
    add_dependencies(debug_files ${scm_debug_programs})
endif()
'''

README_DEBUG = """soundcardlab: debug files

These files hold the debug information of the programs of the package with the same name and version, which the package
itself does not carry. They fit that build alone: programs built again, even from the same sources, need their own.

A crash report, which the engine, the gateway and the recorder write on their error output (and the launcher into its
log), gives each frame of the stack as a module and an offset in it, for example

    bin/engine(+0x5a3f2) [0x55d0c3a5f3f2]       on Linux
    engine.exe+0x5a3f2                          on Windows

Linux: addr2line gives the function, its file and its line, and the functions inlined there:

    addr2line -f -C -i -e bin/engine.debug 0x5a3f2

readelf -n prints the same build ID for a program and for its .debug file. In the debug information the source folder
reads /src, the build folder /build and the home folder ~; gdb finds the sources after
"set substitute-path /src <the sources' folder>".

Windows: put each .pdb file beside the program of the same name (soundcardlab.pdb beside soundcardlab.exe, the others
in bin), and the crash report itself names the functions and lines; a debugger opens a minidump (SCM_CRASH_DUMP) with
them when their folder is on its symbol path. The PDB files keep the build computer's folders.
"""

EDITS = {
    "CMakeLists.txt": [
        ("set(GATEWAY_SOURCE_WEB OFF)\n\nadd_subdirectory(engine)\n",
         "set(GATEWAY_SOURCE_WEB OFF)\n\n" + CMAKE_OPTION + "add_subdirectory(engine)\n"),
        ("set(CPACK_STRIP_FILES ON)\ninclude(CPack)\n",
         "set(CPACK_STRIP_FILES ON)\n"
         "# the package's name kept for the debug files: include(CPack) leaves the source package's in CPACK_PACKAGE_FILE_NAME\n"
         "set(scm_package_name \"${CPACK_PACKAGE_FILE_NAME}\")\n"
         "include(CPack)\n" + CMAKE_TARGET),
    ],
    "packaging/build_package_windows.cmd": [
        ("rem it is configured afresh (cmake --fresh). Needs Visual Studio's C++ tools with CMake and Ninja.\nsetlocal\n",
         "rem it is configured afresh (cmake --fresh). Needs Visual Studio's C++ tools with CMake and Ninja.\n"
         "rem With --debug-files it also writes soundcardlab-<version>-windows-x64-debug.zip, the programs' PDB files, beside\n"
         "rem the package (CMake's option SCM_DEBUG_FILES, off by default; BUILDING.md, \"A package to redistribute\").\n"
         "setlocal\n"
         "set \"DEBUG_FILES=OFF\"\n"
         "if /i \"%~1\"==\"--debug-files\" (set \"DEBUG_FILES=ON\") else if not \"%~1\"==\"\" (echo build_package_windows.cmd: "
         "unknown option %~1 ^(the one option is --debug-files^) & exit /b 1)\n"),
        ("cmake --preset package-windows %FRESH% || exit /b 1\n",
         "cmake --preset package-windows %FRESH% -DSCM_DEBUG_FILES=%DEBUG_FILES% || exit /b 1\n"),
        ("cmake --build --preset package-windows --target package || exit /b 1\n",
         "cmake --build --preset package-windows --target package || exit /b 1\n"
         "if \"%DEBUG_FILES%\"==\"ON\" cmake --build --preset package-windows --target debug_files || exit /b 1\n"),
    ],
}

# The Linux script with the clang build's option loop (main 9f16b959): --debug-files beside --compiler and --fresh.
LINUX = [
    ("#   build_package_linux.sh [--compiler gcc|clang] [--fresh]\n",
     "#   build_package_linux.sh [--compiler gcc|clang] [--fresh] [--debug-files]\n"),
    ("# builds as above. --fresh configures the build folder afresh.\n",
     "# builds as above. --fresh configures the build folder afresh. --debug-files also writes the programs' debug\n"
     "# information beside the package, in an archive named as the package's with -debug added (CMake's option\n"
     "# SCM_DEBUG_FILES, off by default; BUILDING.md, \"A package to redistribute\").\n"),
    ("COMPILER=gcc\nFRESH=\"\"\n", "COMPILER=gcc\nFRESH=\"\"\nDEBUG_FILES=OFF\n"),
    ("        --fresh) FRESH=\"--fresh\"; shift ;;\n"
     "        *) echo \"build_package_linux.sh: unknown option $1 ([--compiler gcc|clang] [--fresh])\" >&2; exit 1 ;;\n",
     "        --fresh) FRESH=\"--fresh\"; shift ;;\n"
     "        --debug-files) DEBUG_FILES=ON; shift ;;\n"
     "        *) echo \"build_package_linux.sh: unknown option $1 ([--compiler gcc|clang] [--fresh] [--debug-files])\" >&2\n"
     "           exit 1 ;;\n"),
    ("cmake --preset \"$PRESET\" $FRESH\n", "cmake --preset \"$PRESET\" $FRESH -DSCM_DEBUG_FILES=$DEBUG_FILES\n"),
    ("cmake --build --preset \"$PRESET\" --target package\n",
     "cmake --build --preset \"$PRESET\" --target package\n"
     "if [ \"$DEBUG_FILES\" = ON ]; then\n"
     "    cmake --build --preset \"$PRESET\" --target debug_files\n"
     "fi\n"),
]


# The crash report on Windows looks for a PDB in the program's own folder too (a program linked with /PDBALTPATH names
# its PDB without a folder, and DbgHelp's default path holds only the working folder and _NT_SYMBOL_PATH).
CRASH_EDITS = {
    "engine/src/crash_report.cpp": [
        ("    SymSetOptions(SYMOPT_LOAD_LINES | SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS);\n"
         "    SymInitialize(proc, nullptr, TRUE);\n",
         "    SymSetOptions(SYMOPT_LOAD_LINES | SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS);\n"
         "    SymInitialize(proc, nullptr, TRUE);\n"
         "    // the program's own folder after DbgHelp's default path (the working folder, _NT_SYMBOL_PATH): the PDB files of\n"
         "    // the option SCM_DEBUG_FILES (BUILDING.md) are put beside the programs, which name them without a folder\n"
         "    char search[4 * MAX_PATH] = {}, self[MAX_PATH] = {};\n"
         "    if (SymGetSearchPath(proc, search, MAX_PATH) && GetModuleFileNameA(nullptr, self, MAX_PATH) > 0) {\n"
         "        if (char* slash = std::strrchr(self, '\\\\')) *slash = 0;\n"
         "        if (std::strlen(search) + std::strlen(self) + 2 < sizeof(search)) {\n"
         "            if (search[0] != 0) std::strcat(search, \";\");\n"
         "            std::strcat(search, self);\n"
         "            SymSetSearchPath(proc, search);\n"
         "        }\n"
         "    }\n"),
    ],
    "engine/src/crash_report.h": [
        ("// debug information has none of its own, so release builds give module and offset: from those and the same build, a\n"
         "// map file or a debugger finds the function). It runs inside a process that has already failed, so it is best effort:\n",
         "// debug information has none of its own, so release builds give module and offset: from those and the same build, a\n"
         "// map file or a debugger finds the function; on Windows the PDB files of the option SCM_DEBUG_FILES, put beside the\n"
         "// programs, let the report name it, and on Linux addr2line finds it in their debug files). It runs inside a process\n"
         "// that has already failed, so it is best effort:\n"),
    ],
}


BUILDING_EDITS = {
    "BUILDING.md": [
        ("distributions whose glibc is at least as new as the build computer's, so an older build computer reaches more systems.\n",
         "distributions whose glibc is at least as new as the build computer's, so an older build computer reaches more systems.\n"
         "\n"
         "**Debug files.** With `--debug-files` either script also compiles the programs with debug information (CMake's\n"
         "option `SCM_DEBUG_FILES`, off by default while the program still changes quickly) and writes beside the package\n"
         "`soundcardlab-<version>-<system>-debug.tar.gz` (`.zip` on Windows): each program's debug information in the package's\n"
         "layout, by `objcopy --only-keep-debug` on Linux and the linker's PDB files on Windows, with a README. The package\n"
         "carries no debug information either way (its Linux programs stripped, no PDB file in the Windows one, whose programs\n"
         "hold only their PDB's name), and the code compiled is the same; the build takes longer, and turning the option on or\n"
         "off compiles everything again. A crash report gives each frame as a module and an offset: on Linux\n"
         "`addr2line -f -C -i -e bin/engine.debug <offset>` gives the function, file and line; on Windows the PDB files put\n"
         "beside the programs let the report name them itself. The files fit their build alone, so they are kept beside each\n"
         "release that is handed out, not in it; the Linux ones name the sources as `/src`, the PDB files keep the build\n"
         "computer's folders (`notes/framework/framework_plan.md`, Section 43.3).\n"),
    ],
}


def edit(root, rel, edits, out):
    path = root / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{rel}: {n} matches for {old[:70]!r}; nothing written")
        text = text.replace(old, new)
    out[path] = (text, crlf)


def main():
    root = Path(sys.argv[1])
    out = {}
    for rel, edits in EDITS.items():
        edit(root, rel, edits, out)
    edit(root, "packaging/build_package_linux.sh", LINUX, out)
    for rel, edits in CRASH_EDITS.items():
        edit(root, rel, edits, out)
    for rel, edits in BUILDING_EDITS.items():
        edit(root, rel, edits, out)
    for path, (text, crlf) in out.items():
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path.relative_to(root))
    (root / "packaging" / "README-debug.txt").write_bytes(README_DEBUG.encode("utf-8"))
    print("written packaging/README-debug.txt")


if __name__ == "__main__":
    main()
