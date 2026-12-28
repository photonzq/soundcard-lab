"""Plan Section 43.3, item 4, and Table 84's row "Unused sections dropped on Linux": why the Linux launcher weighs
3.67 MB stripped against the Windows one's 244 KB and why FFTW is linked into it (the user asked), what
launcher_symbols.py and launcher_link_map.sh found, and what
launcher_gc_sections.sh measured with -ffunction-sections -fdata-sections and -Wl,--gc-sections; and the archive
index's rows for launcher_size/. Each edit is made on HEAD's text and must match once; a file whose working copy
differs from HEAD is not touched; the list item is filled again to 120 characters (the fill of
am_fold/edit_notes_am_fold.py). Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "am_fold"))
from edit_notes_am_fold import reflow  # noqa: E402

ITEM4_END = "   existing profilers (`perf_profile.py`) before it is adopted.\n"
ITEM4_ADD = (
    "   existing profilers (`perf_profile.py`) before it is adopted. The Linux launcher shows what GCC keeps: 3.67 MB\n"
    "   stripped on main f39d7f63, against the Windows launcher's 244 KB. Of its 2.40 MB of code and data symbols, each\n"
    "   assigned to the static library that defines it (`scripts_archive/launcher_size/launcher_symbols.py`), FFTW takes\n"
    "   1.96 MB, 82 %, libstdc++ 0.34 MB, 14 %, and the launcher's own code 16 KB. GNU ld's link map\n"
    "   (`launcher_link_map.sh`) shows how FFTW comes in. The launcher links `engine_platform`, of which ld takes only\n"
    "   `platform_posix`, `shm_posix` and `engine_dir`, and through it `engine_core`, which the engine host needs. The\n"
    "   launcher's object needs `std::string::_M_dispose()`, which the compiler leaves to libstdc++ (an extern template);\n"
    "   ld reads the libraries in order, `engine_core` before libstdc++, and its `fft.cpp.o` holds a weak copy of that\n"
    "   function, so ld takes `fft.cpp.o` whole; its calls of FFTW's planner bring in 1881 of FFTW's members, every\n"
    "   codelet through the planner's tables, though the launcher calls none of it. MSVC's `/OPT:REF` drops all of it\n"
    "   from the Windows launcher, since nothing calls it; GCC keeps every function of each object it takes. Built with\n"
    "   `-ffunction-sections -fdata-sections` and `-Wl,--gc-sections` (`launcher_gc_sections.sh`, only the launcher,\n"
    "   from main f39d7f63), the Linux launcher is 187 KB stripped, without a warning: FFTW gone, libstdc++ 60 KB, the\n"
    "   launcher's own code the same. Linking the launcher against the three objects it uses, without `engine_core`,\n"
    "   would end the chain too. What `--gc-sections` saves in the engine, the gateway and the recorder, which do call\n"
    "   FFTW, is still to measure, and so is whether the checks pass with it.\n")

EDITS = {
    "notes/framework/framework_plan.md": [
        (ITEM4_END, ITEM4_ADD),
        ("| | Unused sections dropped on Linux | A smaller Linux gateway, by an amount to measure |\n",
         "| | Unused sections dropped on Linux | The launcher 3.67 MB to 187 KB stripped (measured, item 4); the other "
         "programs by an amount to measure |\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("## The pages' files compressed by gzip (`page_gzip/`, plan Section 43.3, item 2)\n",
         "## The Linux launcher's size (`launcher_size/`, plan Section 43.3, item 4)\n"
         "\n"
         "| Script | What it did | Status |\n"
         "|---|---|---|\n"
         "| `launcher_size/launcher_symbols.py` | Each symbol of the unstripped launcher assigned to the static library "
         "that defines it (FFTW, libstdc++, libgcc, engine_core, engine_platform, yyjson, the launcher), summed, and the "
         "largest. Run on the Linux build machine; argument: the package build folder. | Printed |\n"
         "| `launcher_size/launcher_link_map.sh` | The launcher linked again by the package build folder's own command "
         "with GNU ld's map, and the map's reasons for taking each member of the engine's libraries and the number of FFTW "
         "members taken. Run on the Linux build machine; argument: the package build folder. | Printed |\n"
         "| `launcher_size/launcher_gc_sections.sh` | The launcher alone built with `-ffunction-sections -fdata-sections` "
         "and `-Wl,--gc-sections` in a folder of its own, its stripped size and its symbols by library. Arguments: the "
         "source tree, the build folder, `launcher_symbols.py`. | Printed |\n"
         "| `launcher_size/launcher_size_note.py` | Section 43.3, item 4, Table 84's row and these rows. Run from the "
         "repository root. | Historical |\n"
         "\n"
         "## The pages' files compressed by gzip (`page_gzip/`, plan Section 43.3, item 2)\n"),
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
        if path.endswith("framework_plan.md"):
            text = reflow(text, ["and so is whether the checks pass with it."])
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
