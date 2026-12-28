"""The launcher's split from the engine's processing core and the unused sections dropped, as built (the user: solve
it at its origin, keep std::string only if avoiding it does not pay, and drop unused sections too): plan Section 43
(its opening, item 4 of 43.3 with what test_split_linux.sh, test_split_windows.cmd and launcher_libstdcxx.py
measured, Table 84 and 43.4), BUILDING.md's compiler settings, and the archive index's rows. Each edit is made on
HEAD's text and must match once; a file whose working copy differs from HEAD is not touched; the paragraphs and list
items touched are filled again to 120 characters (the fill of am_fold/edit_notes_am_fold.py), tables left as they
are. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "am_fold"))
from edit_notes_am_fold import reflow  # noqa: E402

ITEM4_OLD = ("   the recorder, which do call FFTW, is still to measure, and so is whether the checks pass with it.\n")
ITEM4_NEW = (
    "   the recorder, which do call FFTW, is still to measure, and so is whether the checks pass with it. Built, as the user\n"
    "   chose: the chain cut at its origin, and the unused sections dropped as well. The platform layer is split\n"
    "   (`engine/CMakeLists.txt`): `engine_base` holds the platform files, the shared memory, the engine directory and the\n"
    "   crash report, which call nothing of `engine_core` or of the engine host (by `nm` of their objects), and links no\n"
    "   `engine_core`; `engine_platform` keeps the engine host on `engine_base` and `engine_core`, so that the engine, its\n"
    "   diagnostics and the Android build take what they took. The launcher links `engine_base` alone, and\n"
    "   `engine_dir.cpp` no longer includes `engine_host.h`, which it never used. The package build on Linux compiles with\n"
    "   `-ffunction-sections -fdata-sections` and links with `--gc-sections` (the root `CMakeLists.txt`). The split alone\n"
    "   takes the Linux launcher from 3.68 MB to 257 KB stripped, no member of FFTW in it\n"
    "   (`scripts_archive/launcher_size/test_split_linux.sh`); with the unused sections dropped too, against the package of\n"
    "   main f39d7f63, the launcher is 183 KB, the engine 3.31 MB in place of 4.53 MB (27 % less), the gateway 11.93 MB in\n"
    "   place of 12.22 MB (2 %), the recorder 556 KB in place of 998 KB (44 %), `fft_wisdom` 2.40 MB in place of 3.62 MB\n"
    "   (34 %), and the archive 9.42 MB in place of 12.11 MB (22 %), built without a warning; every engine diagnostic and\n"
    "   gateway check that needs no sound card passes (63 programs), and `package_check_linux.py` passes every case. The\n"
    "   Windows launcher is unchanged at 243 712 bytes, MSVC having dropped that code already, and `platform_checks`\n"
    "   passes (`test_split_windows.cmd`). `std::string` stays in the launcher: after the split it takes 7 KB of the\n"
    "   106 KB that libstdc++ and libgcc give it, 0.4 KB with the unused sections dropped\n"
    "   (`launcher_libstdcxx.py`), while the demangler that the default terminate handler uses for an uncaught exception's\n"
    "   type takes 47 KB and the exception handling 27 KB, the C++ runtime's own in every program.\n")

EDITS = {
    "notes/framework/framework_plan.md": [
        ("are the user's. Three of them have been made since: the pages' caching and their compression by gzip were built (Section\n"
         "43.3, items 1 and 2) and the debug files are an option (item 5); the scripts stay as they are, not minified.",
         "are the user's. Four of them have been made since: the pages' caching and their compression by gzip were built\n"
         "(Section 43.3, items 1 and 2), the Linux package's unused sections are dropped with the launcher freed of the\n"
         "engine's processing core (item 4), and the debug files are an option (item 5); the scripts stay as they are, not\n"
         "minified."),
        (ITEM4_OLD, ITEM4_NEW),
        ("| | Link-time optimisation on both | Smaller and possibly faster programs, a longer build; gains to measure |\n",
         "| | Link-time optimisation on both | Smaller and possibly faster programs, a longer build; gains to measure |\n"
         "| | Unused sections dropped on Linux, the launcher linking `engine_base` without the processing core (built; the "
         "user's choice) | The Linux archive 9.42 MB in place of 12.11 MB; the launcher 183 KB in place of 3.68 MB, the "
         "engine 27 %, the recorder 44 % and `fft_wisdom` 34 % smaller, the gateway 2 %; every check passes |\n"),
        ("Table 84 lists the decisions with their cases and consequences. Three have been made: the pages' caching, built for\n"
         "every build (Section 43.3, item 1), their compression by gzip in a gateway with zlib-ng (item 2), and the debug symbols,\n"
         "an option off by default (item 5). The others stand as they are: the scripts not minified, the archives as they are and\n"
         "the linking as it is.",
         "Table 84 lists the decisions with their cases and consequences. Four have been made: the pages' caching, built for\n"
         "every build (Section 43.3, item 1), their compression by gzip in a gateway with zlib-ng (item 2), the unused\n"
         "sections dropped on Linux with the launcher freed of the processing core (item 4), and the debug symbols, an option\n"
         "off by default (item 5). The others stand as they are: the scripts not minified, the archives as they are, and no\n"
         "link-time optimisation."),
    ],
    "BUILDING.md": [
        ("reference data, and whole-program optimisation lengthens every build for little on such loads. A setting is worth\n"
         "trying only where a profile shows these programs' own processor time to matter, and then measured before and after.\n",
         "reference data, and whole-program optimisation lengthens every build for little on such loads. A setting is worth\n"
         "trying only where a profile shows these programs' own processor time to matter, and then measured before and after.\n"
         "The package build on Linux (the root `CMakeLists.txt`) adds `-ffunction-sections -fdata-sections` and the linker's\n"
         "`--gc-sections`, so that the linker drops the functions and data that nothing reaches, as MSVC's `/OPT:REF` does\n"
         "on Windows: the Linux archive is 22 % smaller with it (`notes/framework/framework_plan.md`, Section 43.3, item 4).\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("| `launcher_size/launcher_size_note.py` | Section 43.3, item 4, Table 84's row and these rows. Run from the "
         "repository root. | Historical |\n",
         "| `launcher_size/launcher_size_note.py` | Section 43.3, item 4, Table 84's row and these rows. Run from the "
         "repository root. | Historical |\n"
         "| `launcher_size/split_engine_base.py` | `engine_base` split from `engine_platform` (`engine/CMakeLists.txt`), "
         "the launcher on it (`launcher/CMakeLists.txt`), `engine_dir.cpp` without `engine_host.h`, and the Linux package's "
         "`-ffunction-sections -fdata-sections` and `--gc-sections` (root `CMakeLists.txt`). Argument: the tree (default the "
         "repository root). | Historical |\n"
         "| `launcher_size/test_split_linux.sh` | On the Linux build machine: the launcher with the split alone (size, "
         "symbols by library, link map), then the whole change (package, the programs' sizes beside a package given, every "
         "check that needs no sound card, `package_check_linux.py`). Arguments: the two trees, the work folder, the package "
         "to compare. | Printed |\n"
         "| `launcher_size/test_split_windows.cmd` | The package built on Windows with the split, `platform_checks` and "
         "`layout_dump` built, `platform_checks` run, the launcher's version and size. Arguments: the tree, the build "
         "folder, the log folder. | Printed |\n"
         "| `launcher_size/launcher_libstdcxx.py` | What libstdc++ and libgcc give the launcher, by purpose (std::string, "
         "the demangler, exception handling, new and delete, streams). Run on the Linux build machine; argument: the "
         "build folder. | Printed |\n"
         "| `launcher_size/split_notes.py` | Section 43 (opening, item 4, Table 84, 43.4), BUILDING.md's compiler "
         "settings and these rows. Run from the repository root. | Historical |\n"),
    ],
}

# the end of each new text, by which the paragraph or list item to fill again is found, per file
MARKS = {
    "notes/framework/framework_plan.md": ["(item 5); the scripts stay as they are, not minified.",
                                          "the C++ runtime's own in every program.", "and no link-time optimisation."],
    "BUILDING.md": ["the Linux archive is 22 % smaller with it (`notes/framework/framework_plan.md`, Section 43.3, item 4)."],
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
        if path in MARKS:
            text = reflow(text, MARKS[path])
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
