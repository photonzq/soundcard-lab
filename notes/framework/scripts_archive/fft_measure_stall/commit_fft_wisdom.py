"""Commits fft_wisdom (framework_plan.md, Section 98) in two steps, each blob written from an ordinary read of the file
(git's own read on this Drive checkout can give stale bytes) and keeping the mode HEAD gives it, through a temporary
index (TEMP_INDEX) built from HEAD; the branch moves only if it is still at HEAD. Argument: "code" (the programs, the
runners, the package, the checks, the documents and the scripts that edited them) or "notes" (the plan, the figure, its
script and the scripts archive's index, which is HEAD's plus this change's rows: readme_fft_wisdom.insert_rows). Run
from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
A = "notes/framework/scripts_archive/"
D = A + "fft_measure_stall/"
SETS = {
    "code": ([
        "BUILDING.md", "CMakeLists.txt", "build.ps1", "build.sh", "start.ps1", "start.sh",
        "engine/CMakeLists.txt", "engine/README.md", "engine/apps/engine_main.cpp", "engine/apps/fft_wisdom.cpp",
        "engine/diagnostics/fft_checks.cpp", "engine/src/fft.cpp", "engine/src/fft.h",
        "gateway/README.md", "gateway/src/main.cpp", "launcher/launcher.cpp",
        "packaging/README-linux.txt", "packaging/README-windows.txt", "packaging/package_check_linux.py",
        "packaging/package_check_windows.py",
    ] + [D + n for n in ["edit_fft_wisdom_tool.py", "edit_runners_fft_wisdom.py", "edit_packaging_fft_wisdom.py",
                         "edit_fft_checks_wisdom.py", "docs_fft_wisdom.py", "build_launcher_check.ps1",
                         "commit_fft_wisdom.py"]],
        b"fft_wisdom measures FFTW's plans before the engine starts; the engine and the gateway never measure while "
        b"they run (plan Section 98)\n"),
    "notes": ([
        "notes/framework/framework_plan.md", "notes/framework/figures/framework_fftm_tool.png",
        A + "fig_fft_measure_stall.py",
    ] + [D + n for n in ["section98.md", "section98_tail.md", "update_section98.py", "readme_fft_wisdom.py",
                         "commit_fft_wisdom.py"]],
        b"Plan Section 98.6 to 98.8: fft_wisdom chosen and built, the thread and the fallback set aside, the checks\n"),
}
README = A + "README.md"


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


files, msg = SETS[sys.argv[1]]
old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in files:
    data = pathlib.Path(path).read_bytes()
    if not path.endswith(".png"):
        data = data.replace(b"\r\n", b"\n")
        assert b"\x00" not in data, path
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob_of(data)},{path}", env=env)
if sys.argv[1] == "notes":
    from readme_fft_wisdom import insert_rows
    head = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
    text = insert_rows(head.replace("\r\n", "\n")).encode("utf-8")
    git("update-index", "--cacheinfo", f"100644,{blob_of(text)},{README}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=msg)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
