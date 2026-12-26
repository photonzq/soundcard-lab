"""Commits FFTW's NEON code and the ARMv8 counter in the AArch64 dependency build (plan Section 158.10) through a
temporary index (TEMP_INDEX): packaging/build_deps_linux.sh and BUILDING.md rebuilt from HEAD's versions by
edit_fftw_neon_build.py, and the plan by notes_section158_10.py, in a scratch copy, each compared with the working
file; the archive index from HEAD's version with this change's rows (also written into the working file); and the new
files as they are: packaging/fftw_neon.cmake and the scripts. What other sessions have changed in the same working
files stays out. Modes kept (build_deps_linux.sh stays executable); the branch moves only if it is still at HEAD. Run
from the repository root with the repository's own identity set.

Usage: python commit_section158_10.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "fft_neon/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
SHARED = {"packaging/build_deps_linux.sh": "edit_fftw_neon_build.py", "BUILDING.md": "edit_fftw_neon_build.py",
          PLAN: "notes_section158_10.py"}
NEW = ["packaging/fftw_neon.cmake", D + "edit_fftw_neon_build.py", D + "section158_10.md", D + "notes_section158_10.py",
       D + "commit_section158_10.py"]
ROWS = (
    "| `fft_neon/edit_fftw_neon_build.py` | `build_deps_linux.sh` applies `packaging/fftw_neon.cmake` and passes "
    "`-DENABLE_NEON=ON -DENABLE_ARMV8_CNTVCT=ON` on aarch64/arm64 only, its header and comment saying so; BUILDING.md's "
    "sentence on FFTW's vector code on ARM corrected. Idempotent. Argument: the repository root. | Historical |\n"
    "| `fft_neon/section158_10.md` | The text of plan Section 158.10: the patch script and the dependency build as built, "
    "the static inspection (the edits, inert with the options off, what NEON and the counter need), FFTW's NEON probe "
    "that on AArch64 executes `ands x16, x10, ...`, what is left (QEMU, a board). | Historical |\n"
    "| `fft_neon/notes_section158_10.py` | Inserts `section158_10.md` at the end of plan Section 158 and corrects "
    "158.9's sentence on `config.h`. Idempotent. Argument: the repository root. | Historical |\n"
    "| `fft_neon/commit_section158_10.py` | The commit: the two build files and the plan rebuilt from HEAD by the scripts, "
    "these rows, `packaging/fftw_neon.cmake` and the scripts, through a temporary index. | Historical |\n")
MSG = (b"FFTW's NEON code for doubles and the ARMv8 cycle counter in the AArch64 dependency build, as the user decided "
       b"(plan Section 158.10): packaging/fftw_neon.cmake gives FFTW 3.3.10's CMake build the options ENABLE_NEON and "
       b"ENABLE_ARMV8_CNTVCT (off by default; after FFTW's pull request #275, with the counter and FFTW 3.3.11's "
       b"HAVE_NEON => HAVE_SIMD), exact-string edits checked before any write, a second run changing nothing. "
       b"build_deps_linux.sh applies it and passes both options on aarch64/arm64 only; x86-64 and Windows as before. "
       b"Inspected statically, not built: the edits as intended, inert with the options off, what NEON and the counter "
       b"need in place; FFTW's NEON probe executes an A32 encoding that AArch64 runs as ands x16 (left as upstream has "
       b"it, for the user). QEMU and a board still to come\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`fft_neon/commit_section158_10.py`" in text:
        return text
    if not text.endswith("\n"):
        raise SystemExit("the archive index does not end with a line end")
    return text + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="sec158-10-"))
try:
    for path in SHARED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    for script in sorted(set(SHARED.values())):
        r = subprocess.run([sys.executable, D + script, str(scratch)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{script} on HEAD's files failed: {r.stdout}{r.stderr}")
    for path in SHARED:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        w = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        print(("same as the working file: " if data == w else "DIFFERS from the working file: ") + path)
        blobs[path] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
w = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == w else "DIFFERS from the working file: ") + README)
for path in NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    print("dry run: nothing committed")
    raise SystemExit(0)

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    assert b"\x00" not in data and b"\r" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
