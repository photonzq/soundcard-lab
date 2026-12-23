"""Commits the files named, as read from the working tree, on top of main through a temporary index (plan Section 147's
fixes, one commit each): every other file stays as HEAD has it, so other sessions' uncommitted edits stay out; text is
checked for NUL bytes (a stale read of the Drive checkout) and passed through git's own conversion of line endings
(hash-object --path); update-ref takes the old HEAD as its guard. Run from the repository's root:

    python <this file> MESSAGE_FILE FILE [FILE ...]

Each file must differ from HEAD by the commit's own changes only; check `git diff --numstat HEAD -- FILE` first.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
BINARY = (".png", ".pdf", ".zip")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    files = sys.argv[2:]
    head = git("rev-parse", "HEAD").decode().strip()
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f in files:
        data = (REPO / f).read_bytes()
        if not f.endswith(BINARY) and b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: " + msg.splitlines()[0][:60], "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
