"""Commits one fix of fix_linux_warnings.py (argument "net" or "rec"), with the fix script in the first commit and this
script in the second, each blob written from an ordinary read of the file (git's own read on this Drive checkout can give
stale bytes) and keeping its mode, through a temporary index (TEMP_INDEX) built from HEAD; the branch moves only if it
is still at HEAD. Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess
import sys

A = "notes/framework/scripts_archive/linux_port/"
SETS = {
    "net": (["gateway/src/net_addresses.cpp", A + "fix_linux_warnings.py"],
            b"Gateway: add_ipv6 only on Windows, where it is called (gcc's unused-function warning on Linux)\n"),
    "rec": (["gateway/checks/rec_trigger_check.cpp", A + "commit_linux_warnings.py"],
            b"rec_trigger_check: a mapping's name too long for the state's field is refused, not cut (gcc's "
            b"format-truncation warnings)\n"),
}


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


files, msg = SETS[sys.argv[1]]
old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in files:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    assert b"\x00" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=msg)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
