"""Commits the SIGABRT and invalid-parameter handlers (crash_report.cpp, crash_report.h), the crash report's check,
interfaces.md Section 38 and these scripts through a temporary index (TEMP_INDEX) built from HEAD: blobs from an ordinary
read with LF line ends, modes kept, the branch moved only if it is still at HEAD. Run from the repository root with the
repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
C = A + "crash_abort/"
FILES = ["engine/src/crash_report.cpp", "engine/src/crash_report.h", "gateway/checks/crash_report_check.cpp",
         "notes/framework/interfaces.md", A + "README.md", C + "notes_fault4_fixed.py", C + "commit_fault4_fixed.py"]
MSG = (b"Crash report on Windows: a SIGABRT handler and an invalid-parameter handler report abort(), terminate(), a pure "
       b"virtual call and an invalid C library argument, one report per process, exit code 0xC0000409 as before; "
       b"crash_report_check adds abort() and an invalid argument; interfaces.md 38.1, fault 4 fixed in part\n")


def git(*args, input=None, env=None):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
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
