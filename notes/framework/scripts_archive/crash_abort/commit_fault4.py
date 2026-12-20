"""Commits interfaces.md Section 38.1's further probe of fault 4, the probe's output, the scripts and the index rows
through a temporary index (TEMP_INDEX) built from HEAD: blobs from an ordinary read with LF line ends, modes kept, the
branch moved only if it is still at HEAD. Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
C = A + "crash_abort/"
FILES = ["notes/framework/interfaces.md", A + "README.md",
         "notes/framework/research_records/crash_abort/crash_abort_probe_output.txt"] + [C + n for n in [
    "crash_abort_probe.cpp", "crash_abort_probe.ps1", "crash_abort_probe.sh", "fault4_text.md", "insert_fault4.py",
    "commit_fault4.py"]]
MSG = (b"interfaces.md 38.1, fault 4 probed further: on Windows abort(), terminate() (noexcept, a thread's exception), a "
       b"pure virtual call and an invalid C library argument end without a report (0xC0000409); a SIGABRT handler and an "
       b"invalid-parameter handler run before the fail-fast; Linux reports all, its SIGABRT 'address' is not one\n")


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
