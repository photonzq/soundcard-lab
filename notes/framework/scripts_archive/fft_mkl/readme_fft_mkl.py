"""The scripts archive's index: a section for fft_mkl/ (oneMKL as a build option for the double-precision transforms,
framework_plan.md, Section 94), before the section of the built-in devices' formats. insert_rows(text) works on the
index's text; run as a script it edits the index in place. Run from the repository's root."""
import pathlib

HEAD = ("## oneMKL as a build option for the double-precision transforms (`fft_mkl/`, plan Section 94, BUILDING.md "
        "\"oneMKL instead of FFTW\")\n\n| Script | What it did | Status |\n|---|---|---|\n")
ROWS = [
    ("pe_imports.py", "The DLLs that Windows programs and DLLs import, read from their PE import tables (delay-loaded ones too), with no tools needed: oneMKL's runtime DLLs import only KERNEL32.dll. Arguments: the files.", "Kept"),
    ("edit_fft_mkl.py", "`engine/src/fft.h` and `fft.cpp`: oneMKL's DFTI as a third double-precision backend (`SCM_MKL`), the sequential layer chosen before the first call, the input copied, the inverse made on first use. Run from the repository root.", "Historical"),
    ("edit_cmake_checks_mkl.py", "`ENGINE_MKL` and `GATEWAY_MKL` through `engine/cmake/scm_mkl.cmake`, refused together with FFTW; `fft_checks.cpp`: one plan from four threads at once, oneMKL's one thread. Run from the repository root.", "Historical"),
    ("edit_build_scripts_mkl.py", "`build.ps1 -Mkl on|off -MklDir` and `build.sh --mkl on|off --mkl-dir`, FFTW left out with oneMKL, the build-info line with oneMKL's version. Run from the repository root.", "Historical"),
    ("fix_build_ps1_arrays.py", "`build.ps1`: the engine's and the gateway's CMake options kept as arrays (a one-element array had become a string, onto which += joined the next options as text, which broke `-Mkl on` and `-Hdf5 off`). Run from the repository root.", "Historical"),
    ("fix_build_sh_mode.py", "`build.sh` executable again (mode 100755): the option's first commit had written it as 100644, which the Linux checkout then refused to run. Run from the repository root.", "Historical"),
    ("edit_linux_copy_libs.py", "`scm_mkl.cmake` and `build.sh`: on Linux too, oneMKL's libraries copied beside the programs, whose run path had named conda's folder and so loaded its libstdc++ and libgcc_s. Run from the repository root.", "Historical"),
    ("edit_linux_link_name.py", "`scm_mkl.cmake`, Linux: the link name `libmkl_rt.so` beside the copied `libmkl_rt.so.2` (by the versioned name CMake passed `-lmkl_rt`, which found nothing). Run from the repository root.", "Historical"),
    ("edit_linux_interface_lib.py", "`scm_mkl.cmake`, Linux: `libmkl_intel_lp64.so.2` copied too, which `mkl_rt` loads there as a library of its own. Run from the repository root.", "Historical"),
    ("commit_fft_mkl.py", "Commits the option in two steps, `code` and `notes`, each blob from an ordinary read of the file, every file keeping its mode, the index as HEAD's plus this section, through a temporary index. Argument: code or notes. Run from the repository root.", "Historical"),
    ("building_mkl.md", "The text of `BUILDING.md`'s \"oneMKL instead of FFTW\", as inserted.", "Plan"),
    ("section94.md", "The text of plan Section 94, as inserted.", "Plan"),
    ("notes_fft_mkl.py", "Inserts `building_mkl.md` into `BUILDING.md` with the option rows of its table, and `section94.md` into the plan after Section 93. Run from the repository root.", "Historical"),
    ("readme_fft_mkl.py", "This section. Run from the repository root.", "Historical"),
]
NEXT = "\n## The built-in devices' formats (`device_formats/`, plan Section 16, after Table 19)\n"


def insert_rows(text):
    if "fft_mkl/readme_fft_mkl.py" in text:
        raise SystemExit("the section is there already")
    if text.count(NEXT) != 1:
        raise SystemExit("the next section's heading not found once")
    rows = "".join(f"| `fft_mkl/{n}` | {w} | {st} |\n" for n, w, st in ROWS)
    return text.replace(NEXT, "\n" + HEAD + rows + NEXT)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
