"""Plan Section 43.3, item 5, and Table 84: what the release packages do with symbols, as measured with
release_symbols_check.sh on the Linux package of b2fe5cc: the Linux package stripped by CPack, the Windows build writing
no PDB, what stripping takes and that it leaves a crash report as it was. Each edit is made on HEAD's text and must
match once; a file whose working copy differs from HEAD is not touched (a peer's uncommitted edit). Also the archive
index's rows. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

ITEM5_OLD = (
    "   files or the separated debug files beside each release outside the archive, would let a crash dump that a user sends\n"
    "   be read, at no cost to the package's size.\n")
ITEM5_NEW = (
    "   files or the separated debug files beside each release outside the archive, would let a crash dump that a user sends\n"
    "   be read, at no cost to the package's size. The Linux package is stripped already: `CPACK_STRIP_FILES` in the root\n"
    "   `CMakeLists.txt` runs `strip` on the four programs as they are packed, and the Windows build writes no PDB. With no\n"
    "   `-g` there is no debug information to strip, so `strip` takes only the symbol table, the functions' names: on the\n"
    "   package of b2fe5cc (Ubuntu 24.04, GCC 13.3) it takes the four programs from 26.09 MB to 22.93 MB, 12 % (the\n"
    "   engine 5.11 to 4.46 MB, the gateway 14.07 to 12.67 MB, the recorder 2.63 to 2.13 MB and the launcher 4.27 to\n"
    "   3.67 MB). It leaves a crash report as it was: `backtrace_symbols_fd` takes a name only from the dynamic symbols,\n"
    "   which hold none of a program's own functions, so the report gives the module and the offset, as `engine(+0x...)`,\n"
    "   stripped or not, as a small program built both ways shows (`scripts_archive/release_symbols_check.sh`). The\n"
    "   function is then found by `addr2line` in the unstripped program of the same build, which only the build folder\n"
    "   keeps, until the next build; `strip` leaves the build ID, by which that program can be told.\n")

EDITS = {
    "notes/framework/framework_plan.md": [
        (ITEM5_OLD, ITEM5_NEW),
        ("| Debug symbols | None, as now | A crash dump cannot be read |\n",
         "| Debug symbols | None built, the Linux programs stripped, as now | A crash dump cannot be read; a crash report's "
         "module and offset name a function only while the build folder keeps the unstripped programs |\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("| `fig_release_web.py` | Section 43: the bytes each page loads, four ways (Figure 116). Argument: the repository "
         "root. | Figure 116, `framework_release_web` |\n",
         "| `fig_release_web.py` | Section 43: the bytes each page loads, four ways (Figure 116). Argument: the repository "
         "root. | Figure 116, `framework_release_web` |\n"
         "| `release_symbols_check.sh` | Section 43.3, item 5, on the Linux build machine: the four programs' sizes "
         "unstripped and stripped, their debug sections and functions, and a small program showing that "
         "`backtrace_symbols_fd` prints the same module and offset stripped or not. Arguments: the package build folder, "
         "the package's folder name. | Printed |\n"
         "| `release_symbols_note.py` | Section 43.3, item 5, and Table 84's symbols row, from HEAD's text. Run from the "
         "repository root. | Historical |\n"),
    ],
}


def main():
    new = {}
    for path, edits in EDITS.items():
        head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        work = Path(path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
            sys.exit(f"{path}: the working file differs from HEAD; nothing written")
        text = head
        for old, rep in edits:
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
