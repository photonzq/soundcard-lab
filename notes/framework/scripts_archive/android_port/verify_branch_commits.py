"""Verifies commits made in a worktree: every file that the commits in the given range changed is, in HEAD, byte for
byte the working file with CRLF taken as LF (the repository stores LF), files the range deleted are gone, and the
worktree's index ends in the SHA-1 of its contents. Prints one line per mismatch and a summary. Run from the
worktree's root.

Usage: python verify_branch_commits.py <base>..<head>
"""
import hashlib
import subprocess
import sys
from pathlib import Path


def git(*args, binary=False):
    out = subprocess.run(["git", *args], check=True, capture_output=True).stdout
    return out if binary else out.decode("utf-8")


rng = sys.argv[1]
paths = sorted({p for p in git("diff", "--name-only", rng).splitlines() if p})
equal = bad = gone = 0
for p in paths:
    f = Path(p)
    listed = git("ls-tree", "HEAD", "--", p).strip()
    if not listed:
        if f.exists():
            print(f"deleted in HEAD but present: {p}")
            bad += 1
        else:
            gone += 1
        continue
    blob = git("cat-file", "blob", f"HEAD:{p}", binary=True)
    work = f.read_bytes().replace(b"\r\n", b"\n")
    if blob == work:
        equal += 1
    else:
        print(f"differs: {p} (blob {len(blob)} bytes, working file {len(work)} bytes)")
        bad += 1
index = Path(git("rev-parse", "--git-path", "index").strip()).read_bytes()
index_ok = hashlib.sha1(index[:-20]).digest() == index[-20:]
print(f"{equal} equal, {gone} deleted, {bad} differing, of {len(paths)} paths; index checksum {'ok' if index_ok else 'BAD'}")
sys.exit(0 if bad == 0 and index_ok else 1)
