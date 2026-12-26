"""Commits plan Section 158.9 (the NEON patch leaves the x86-64 build as it is, and should carry FFTW's later fix of
HAVE_SIMD) through a temporary index (TEMP_INDEX): the plan rebuilt from HEAD's version by notes_section158_9.py in
a scratch copy and compared with the working file, the archive index from HEAD's version with this change's rows
(also written into the working file), and the new files as they are. What other sessions have changed in the same
working files stays out. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root
with the repository's own identity set.

Usage: python commit_section158_9.py [--dry-run]"""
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
NEW = [D + "section158_9.md", D + "notes_section158_9.py", D + "commit_section158_9.py"]
ROWS = (
    "| `fft_neon/section158_9.md` | The text of plan Section 158.9: the patch applied on AArch64 only and inert with "
    "NEON off (the same config.h and sources on x86-64); FFTW 3.3.10's HAVE_SIMD omits NEON, fixed upstream in "
    "806fb415 (3.3.11), a line the patch would carry; fft_checks under QEMU before it counts as done. | Historical |\n"
    "| `fft_neon/notes_section158_9.py` | Inserts `section158_9.md` at the end of plan Section 158, wrapped by "
    "`notes_section158.py`'s renderer. Idempotent. Argument: the repository root. | Historical |\n"
    "| `fft_neon/commit_section158_9.py` | The commit: the plan rebuilt from HEAD by that script, these rows and the "
    "scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 158.9: the NEON patch need not touch the x86-64 build, as the user asked. It would be applied "
       b"only in an aarch64 branch of build_deps_linux.sh, and each edit is inert with NEON off (HAVE_NEON renders as "
       b"today's #undef line, the neon sources join only under HAVE_NEON), so config.h and the compiled files stay "
       b"the same. FFTW 3.3.10's HAVE_SIMD omits NEON, which upstream fixed in April 2026 (806fb415, alignment "
       b"problems in single precision); the patch would carry that line too, with fft_checks run under QEMU\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`fft_neon/commit_section158_9.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="sec158-9-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_section158_9.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"notes_section158_9.py on HEAD's plan failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    w = pathlib.Path(PLAN).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == w else "DIFFERS from the working file: ") + PLAN)
    blobs[PLAN] = data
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
