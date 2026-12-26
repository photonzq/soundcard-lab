"""Plan Section 43.3, item 5, Section 43.4 and Table 84: the option SCM_DEBUG_FILES as built (the user's choice: off by
default while the program still changes quickly), with what its builds measured (test_debug_files_linux.sh and
test_debug_files_windows.cmd); and the archive index's rows for debug_files/. Each edit is made on HEAD's text and must
match once; a file whose working copy differs from HEAD is not touched. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

ITEM5_TAIL = "   keeps, until the next build; `strip` leaves the build ID, by which that program can be told.\n"
ITEM5_ADD = (
    "   The user chose an option, off by default while the program still changes quickly: `SCM_DEBUG_FILES` in the root\n"
    "   `CMakeLists.txt`, which both package scripts turn on with `--debug-files` (BUILDING.md, \"A package to\n"
    "   redistribute\"). On, it compiles with `-g` (GCC and clang), the source, build and home folders written as `/src`,\n"
    "   `/build` and `~`, or with `/Zi` and `/DEBUG /OPT:REF /OPT:ICF /PDBALTPATH:%_PDB%` (MSVC); the target `debug_files`\n"
    "   then writes, beside the package, an archive named as the package's with `-debug` added: each program's\n"
    "   `objcopy --only-keep-debug` file, or its PDB, in the package's layout, with a README (`packaging/README-debug.txt`).\n"
    "   The package carries no debug information either way (on Windows each program holds its PDB's name alone), and\n"
    "   the code is the same: three files compiled with and without `-g` (the engine's generator and modulation, the\n"
    "   gateway's modulation) have all 26 code sections identical byte for byte. On Linux (GCC 13.3)\n"
    "   the debug archive takes 32.8 MB beside the package's 12.6 MB, the gateway's debug file 26.3 MB of it; each debug\n"
    "   file has its program's build ID, and `addr2line` reads a crash report's offsets as `crash_report_signal` at\n"
    "   `/src/engine/src/crash_report.cpp:400` and `main` at `/src/gateway/checks/crash_report_check.cpp:130`, with no home\n"
    "   folder in the debug information. On Windows the zip of PDB files takes {WIN_DBG} beside the package's {WIN_PKG};\n"
    "   each program names its PDB without a folder, and the crash report now adds the program's own folder to\n"
    "   DbgHelp's search path, so that with the PDB files beside the programs it names `main+0x8a` and\n"
    "   `crash_report_check.cpp:130` from any working folder (`crash_report_check` passes). The PDB files keep the build\n"
    "   computer's folders.\n")

EDITS = {
    "notes/framework/framework_plan.md": [
        (ITEM5_TAIL, ITEM5_TAIL + ITEM5_ADD),
        ("Table 84 lists the decisions with their cases and consequences; none is made.",
         "Table 84 lists the decisions with their cases and consequences; the user has made one, the debug symbols' (an\n"
         "option, off by default; Section 43.3, item 5)."),
        ("| | Built, kept beside each release, not shipped | A crash dump can be read; the package unchanged |\n",
         "| | Built, kept beside each release, not shipped | A crash dump can be read; the package unchanged |\n"
         "| | An option, off by default, on with the package scripts' `--debug-files` (the user's choice) | As the first "
         "case until it is turned on, then as the second; a longer build |\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("## The modulation dialog filled exactly (`genmod_dialog/`, interfaces.md Section 42.4)\n",
         "## Debug files beside the package (`debug_files/`, plan Section 43.3, item 5)\n"
         "\n"
         "| Script | What it did | Status |\n"
         "|---|---|---|\n"
         "| `debug_files/add_debug_files.py` | The option `SCM_DEBUG_FILES` (off by default) and the target `debug_files` in "
         "the root `CMakeLists.txt`, `packaging/README-debug.txt`, `--debug-files` in both package scripts, the crash "
         "report's search of its own folder for a PDB, and BUILDING.md's paragraph. Argument: the source tree. | "
         "Historical |\n"
         "| `debug_files/test_debug_files_windows.cmd` | The Windows package built with the option on in a folder of its "
         "own, the debug zip, and `crash_report_check`'s crashing copy's report. Arguments: the source tree, the build "
         "folder, the log folder. | Current |\n"
         "| `debug_files/test_debug_files_linux.sh` | The same on Linux, at low priority, then the programs stripped, the "
         "build IDs, `addr2line` on `engine.debug` and on the crash report's frames, and no home folder in the debug "
         "information. Arguments: the source tree, the build folder, the log folder. | Current |\n"
         "| `debug_files/debug_files_notes.py` | Section 43.3, item 5, Section 43.4 and Table 84 as built, and these "
         "rows. Run from the repository root. | Historical |\n"
         "\n"
         "## The modulation dialog filled exactly (`genmod_dialog/`, interfaces.md Section 42.4)\n"),
    ],
}


def main():
    win_dbg, win_pkg = sys.argv[1], sys.argv[2]  # the Windows build's measured sizes, as "17.6 MB" and "7.8 MB"
    new = {}
    for path, edits in EDITS.items():
        head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        work = Path(path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
            sys.exit(f"{path}: the working file differs from HEAD; nothing written")
        text = head
        for old, rep in edits:
            rep = rep.replace("{WIN_DBG}", win_dbg).replace("{WIN_PKG}", win_pkg)
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path}: {n} matches for {old[:70]!r}; nothing written")
            text = text.replace(old, rep)
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
