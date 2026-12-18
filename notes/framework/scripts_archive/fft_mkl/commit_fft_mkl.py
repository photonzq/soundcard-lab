"""Commits the oneMKL build option (framework_plan.md, Section 94) in two steps, each blob written from an ordinary read
of the file (git's own read on this Drive checkout can give stale bytes), through a temporary index (TEMP_INDEX) built
from HEAD; the branch moves only if it is still at HEAD. Argument: "code" (the programs, the build scripts and the
scripts that edited them), "linux" (the Linux fixes) or "notes" (BUILDING.md, the plan, the scripts archive's index as HEAD's plus this change's
section, and the notes' scripts). Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

D = "notes/framework/scripts_archive/fft_mkl/"
SETS = {
    "code": ([
        "build.ps1", "build.sh", "engine/CMakeLists.txt", "engine/cmake/scm_mkl.cmake",
        "engine/diagnostics/CMakeLists.txt", "engine/diagnostics/fft_checks.cpp", "engine/src/fft.cpp",
        "engine/src/fft.h", "gateway/CMakeLists.txt",
    ] + [D + n for n in ["pe_imports.py", "edit_fft_mkl.py", "edit_cmake_checks_mkl.py", "edit_build_scripts_mkl.py",
                         "fix_build_ps1_arrays.py", "commit_fft_mkl.py"]],
        b"oneMKL as a build option for the double-precision transforms, dynamically linked, FFTW still the default "
        b"(build.ps1 -Mkl on, build.sh --mkl on)\n"),
    "linux": (["build.sh", "engine/cmake/scm_mkl.cmake"] + [D + n for n in [
        "edit_linux_copy_libs.py", "edit_linux_link_name.py", "edit_linux_interface_lib.py"]],
        b"oneMKL on Linux: its libraries copied beside the programs (not conda's libstdc++ through the run path), a link "
        b"name for libmkl_rt.so.2, and libmkl_intel_lp64.so.2 too\n"),
    "notes": ([
        "BUILDING.md", "notes/framework/framework_plan.md",
    ] + [D + n for n in ["building_mkl.md", "section94.md", "notes_fft_mkl.py", "readme_fft_mkl.py",
                         "commit_fft_mkl.py", "fix_build_sh_mode.py"]],
        b"BUILDING.md \"oneMKL instead of FFTW\" and plan Section 94: the build option, its procedure and checks\n"),
}
README = "notes/framework/scripts_archive/README.md"


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    assert b"\x00" not in data
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


files, msg = SETS[sys.argv[1]]
old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in files:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    listed = git("ls-tree", old, "--", path)  # a file in HEAD keeps its mode (build.sh is 100755)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob_of(data)},{path}", env=env)
if sys.argv[1] == "notes":
    from readme_fft_mkl import insert_rows
    head = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
    git("update-index", "--cacheinfo", f"100644,{blob_of(insert_rows(head.replace(chr(13) + chr(10), chr(10))).encode('utf-8'))},{README}",
        env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=msg)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
