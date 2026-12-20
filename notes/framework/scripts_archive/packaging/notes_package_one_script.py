"""Plan Section 38.5 brought to the package scripts that build everything themselves, Section 38.11 placed (one script
per system: the libraries built when missing, a build folder from another copy of the sources configured afresh,
Visual Studio found by vswhere, the line endings kept by .gitattributes; how it was checked; what a build on GitHub
still needs), BUILDING.md's package steps, and the archive README's rows. Each edit is a function of the text, so
that commit_package_one_script.py applies the same edits to the committed versions of these shared files. Adds no
numbered equation, table or figure.

Run:  python notes_package_one_script.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
REPO = FW.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"
BUILDING = REPO / "BUILDING.md"
WIDTH = 120


def wrap(text, first="", cont=""):
    """Fill to WIDTH characters, never breaking inside inline math or code."""
    tokens, cur, math, code = [], "", False, False
    for c in text:
        if c == "`" and not math:
            code = not code
        elif c == "$" and not code:
            math = not math
        if c == " " and not math and not code:
            if cur:
                tokens.append(cur)
            cur = ""
        else:
            cur += c
    if cur:
        tokens.append(cur)
    lines, line, prefix = [], "", first
    for t in tokens:
        if not line:
            line = prefix + t
        elif len(line) + 1 + len(t) <= WIDTH:
            line += " " + t
        else:
            lines.append(line)
            prefix = cont
            line = prefix + t
    lines.append(line)
    return "\n".join(lines)


def bullets(items):
    return "\n".join(wrap(i, "- ", "  ") for i in items)


# ---- BUILDING.md ----------------------------------------------------------------------------------------------------
BUILDING_OLD_START = "**Windows**, in a developer shell: `packaging\\build_deps_windows.cmd` once"
BUILDING_OLD_END = "computer's, so an older build computer reaches more systems."
BUILDING_NEW = "\n\n".join(wrap(p) for p in [
    "One script on each system builds the package from start to end. When one of the static libraries is missing, it "
    "builds them first, downloading their source releases and checking their SHA-256 (that first run needs a network "
    "connection and takes some minutes longer); when its build folder was set up from another copy of the sources, "
    "which CMake refuses, it configures the folder afresh (`cmake --fresh`).",
    "**Windows**: `packaging\\build_package_windows.cmd`, from any console (a `.cmd` file, which PowerShell's policy "
    "for scripts does not stop). It finds Visual Studio's C++ tools itself (vswhere, any edition), builds with the "
    "root preset `package-windows` and writes `soundcardlab-<version>-windows-x64.zip` into "
    "`%USERPROFILE%\\soundcard-package-build\\windows`. The libraries (zlib, HDF5, FFTW and zlib-ng) are built by "
    "`packaging\\build_deps_windows.cmd` into `%USERPROFILE%\\soundcard-deps\\install`, from the source releases it "
    "downloads into that folder's `src` with Windows' own `curl` and checks with `certutil`.",
    "**Linux**: `packaging/build_package_linux.sh`, which builds with the root preset `package-linux` and writes "
    "`soundcardlab-<version>-linux-<processor>.tar.gz` into `~/soundcard-package-build/linux`; its libraries are built "
    "by `packaging/build_deps_linux.sh` into `~/soundcard-deps/install` (it downloads with wget or curl). The package "
    "runs on distributions whose glibc is at least as new as the build computer's, so an older build computer reaches "
    "more systems.",
    "Unpacked anywhere, the zip runs by double-clicking `soundcardlab.exe`, and the archive for Linux with "
    "`./soundcardlab`."])


def edit_building(text):
    a = text.index(BUILDING_OLD_START)
    b = text.index(BUILDING_OLD_END, a) + len(BUILDING_OLD_END)
    assert text.count(BUILDING_OLD_START) == 1
    return text[:a] + BUILDING_NEW + text[b:]


# ---- plan Section 38.5 and 38.11 ------------------------------------------------------------------------------------
P385_ANCHOR = "On Windows, with Visual Studio's C++ tools, CMake and Ninja, `packaging\\build_deps_windows.cmd` once"
P385_NEW = wrap(
    "One script on each system builds a package from start to end (Section 38.11): on Windows, with Visual Studio's "
    "C++ tools, CMake and Ninja, `packaging\\build_package_windows.cmd`, which builds with the root preset "
    "`package-windows` into `%USERPROFILE%\\soundcard-package-build\\windows` and writes the zip there; on Linux, with "
    "a C++ compiler, CMake 3.25 or newer, Ninja, pkg-config and ALSA's headers, `packaging/build_package_linux.sh` "
    "(preset `package-linux`, into `~/soundcard-package-build/linux`). When one of the static libraries is missing "
    "from `soundcard-deps/install` in the user's folder, each first runs `packaging\\build_deps_windows.cmd` or "
    "`packaging/build_deps_linux.sh`, which download the source releases into `soundcard-deps/src`, check their "
    "SHA-256 and build them there; and when its build folder was set up from another copy of the sources, each "
    "configures it afresh (`cmake --fresh`). The new build and dependency folders are in the user's folder, not in "
    "`%LOCALAPPDATA%`, where folders a program of this desktop app creates are visible to that app alone. "
    "`BUILDING.md` at the repository's root gives these steps with the development builds and the checks that need no "
    "sound card; it and this section name the same scripts and folders, and a change to the scripts changes both.")
S3811 = "\n\n".join([
    "### 38.11 One script per system builds the package from nothing: the libraries when they are missing, and a "
    "build folder from another copy of the sources afresh",
    wrap("The user asked that the repository always hold one script per system that gives one archive for a release, "
         "which once unpacked runs by a double click on Windows and by `./soundcardlab` on Linux, and that the "
         "scripts be kept up to date. The two package scripts did so only once the static libraries were built and "
         "the build folder had been set up from the same copy of the sources. A computer without the libraries "
         "needed `build_deps_*` first, on Windows with the four source releases downloaded by hand; a build folder "
         "set up from another copy (an export, another clone) stopped CMake, as on the Linux test computer in "
         "December."),
    "**What changed.**",
    bullets([
        "`packaging\\build_package_windows.cmd` and `packaging/build_package_linux.sh` look for each library's file "
        "in `soundcard-deps/install` in the user's folder (`zlibstatic.lib`, `libhdf5.lib`, `fftw3.lib` and "
        "`zlibstatic-ng.lib` on Windows; `libz.a`, `libhdf5.a`, `libfftw3.a` and `libz-ng.a`, in `lib` or `lib64`, on "
        "Linux) and run the library script when one is missing.",
        "They read `CMAKE_HOME_DIRECTORY` from the build folder's `CMakeCache.txt` and configure with `--fresh` when it "
        "names another folder than the one they run from: on Linux the physical path (`pwd -P`), as CMake records "
        "it; on Windows compared without regard to letter case. A normal run keeps the folder and compiles only what "
        "changed.",
        "`packaging\\build_deps_windows.cmd` downloads each missing source release with Windows' own `curl.exe` into "
        "`soundcard-deps\\src` and checks its SHA-256 with `certutil` before using it; a sum that differs stops the "
        "script and says so. The Linux script did so already, with wget or curl and `sha256sum`.",
        "Both Windows scripts find Visual Studio's C++ tools with vswhere, in any edition, rather than in two "
        "Community folders, so that they also run where another edition is installed, as on GitHub's Windows "
        "machines. They put vswhere's folder on `PATH` before `vcvars64.bat`, which runs it by name and otherwise "
        "prints that it is not found. The package script checks the libraries before it calls `vcvars64.bat`, "
        "which the library script calls as well: two calls in one environment can overrun the length of `PATH`.",
        "`.gitattributes` keeps Windows batch files in CRLF and shell scripts in LF on every system. With LF alone, "
        "CMD can miss a label that `CALL` names, and the download step calls one (`:fetch`); a shell script with CRLF "
        "fails at its first command (`set: -: invalid option`), as an archive of the sources made on Windows, whose "
        "default line ending is CRLF, gave on Linux."]),
    "**How it was checked** (`research_records/packaging/one_script_checks.txt`).",
    bullets([
        "On the Linux test computer `packaging/build_package_linux.sh` ran with `sh` (dash) from an export of the "
        "sources, HOME pointed at an empty folder so that nothing was reused. Without libraries it named the first "
        "one missing, downloaded the four releases, matched their sums, and built them and the package in 4 min 42 s. "
        "From a second copy of the sources it named the folder the build folder came from, configured afresh and "
        "compiled the 122 files in 1 min 59 s. Run again, it compiled nothing (`ninja: no work to do.`) and wrote the "
        "archive in 2 s. The three runs gave no compiler warning.",
        "On Windows the user was running the program from the unpacked package, so nothing that loads the computer "
        "for long ran. `scripts_archive/packaging/check_package_scripts_windows.py` ran the library script's download "
        "step alone with USERPROFILE pointed at an empty folder: four downloads, four sums matched, a second run "
        "downloaded nothing, and an archive with one byte added was refused with exit code 1. It ran the build "
        "folder's check alone against four caches: this folder, the same path in other letter case, another folder, "
        "and none. All 22 checks passed. The package script itself, run from the repository's folder at idle "
        "priority, found the libraries and its own build folder, neither built the libraries nor configured afresh, "
        "and wrote the zip.",
        "Not yet run on Windows: the whole path without libraries (some 15 minutes, most of it HDF5) and the whole "
        "path from another copy of the sources. Their lines passed on their own above, and the Linux script, which "
        "takes the same steps, passed both in full."]),
    wrap("**What a build on GitHub still needs.** The user asked how far this is from GitHub's CI. The scripts can "
         "now run there as they are. What remains:"),
    bullets([
        "A workflow file in `.github/workflows/`, which the repository does not have: a Windows job and a Linux job, "
        "each running its script and keeping its archive, with `soundcard-deps/install` cached under the library "
        "script's hash, and a release that takes both archives when a tag is pushed.",
        "The Linux build packages, installed with apt: `build-essential cmake ninja-build pkg-config libasound2-dev`, "
        "and `libavahi-client-dev` for the announcement of Section 112.",
        "The choice of Ubuntu: 24.04 gives glibc 2.39; 22.04, with glibc 2.35, reaches more systems, but its GCC 11 "
        "may lack parts of C++20 that the code uses.",
        "The package checks: their launcher runs need an audio device, which GitHub's machines lack. The archive's "
        "layout, licences and version, the gateway's check programs and the engine's diagnostics need none.",
        "Signing the Windows programs, item 3 of Section 38.7."]),
])


def edit_plan(text):
    blocks = text.split("\n\n")
    hits = [i for i, b in enumerate(blocks) if " ".join(b.split("\n")).startswith(P385_ANCHOR)]
    assert len(hits) == 1, len(hits)
    blocks[hits[0]] = P385_NEW
    text = "\n\n".join(blocks)
    assert "### 38.11 " not in text
    at = text.index("\n## 39. ")
    return text[:at] + "\n\n" + S3811 + "\n" + text[at:]


# ---- the archive README ---------------------------------------------------------------------------------------------
ROWS = [
    ("`packaging/check_package_scripts_windows.py`",
     "Light checks of the Windows package scripts' new steps without building (plan Section 38.11): the library "
     "script's download step alone, with USERPROFILE an empty folder (four downloads with Windows' curl, four SHA-256 "
     "sums by certutil, a second run that downloads nothing, an archive with a byte added refused), and the package "
     "script's build-folder check alone against four caches (this folder, other letter case, another folder, none). "
     "Copies only those lines of the scripts into a scratch folder. `--keep` keeps it.", "Check"),
    ("`packaging/notes_package_one_script.py`",
     "Plan Section 38.5 rewritten for the package scripts that build everything themselves, Section 38.11 added (what "
     "changed, how it was checked on Linux and Windows, what a build on GitHub still needs), BUILDING.md's package "
     "steps and these rows; each edit a function of the text, which the commit applies to the committed versions.",
     "Historical"),
    ("`packaging/commit_package_one_script.py`",
     "The commit of the package scripts, `.gitattributes`, the record and these scripts through a temporary index; the "
     "shared files (the plan, BUILDING.md, this README) as their committed versions with these edits alone.",
     "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `packaging/edit_plan_38_pipeline.py` |")]
    assert len(at) == 1 and not any(ln.startswith(ROWS[0][0]) for ln in lines[:])
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


def apply(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    apply(BUILDING, edit_building)
    apply(PLAN, edit_plan)
    apply(README, edit_readme)
    sec = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    part = sec[sec.index("## 38. A package"):sec.index("\n## 39. ")]
    over = [ln for ln in part.split("\n") if len(ln) > WIDTH and not ln.startswith(("|", "#"))]
    print(f"BUILDING.md, plan Sections 38.5 and 38.11, README rows written; lines of Section 38 over {WIDTH}: {len(over)}")


if __name__ == "__main__":
    main()
