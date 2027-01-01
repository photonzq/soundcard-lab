"""One fix of the fifth Linux run (framework_plan.md, Section 37.5) committed on main through a temporary index: the
named files whole from the working tree (a text file's line ends made LF, a picture's bytes as they are), each only if
HEAD's blob is still the one the fix was made on (BASE=BLOB pairs, from `git rev-parse HEAD:<path>` before the edit; NEW
for a file not in HEAD), main moved with the old HEAD as guard, then the shared index refreshed for those paths alone.

    python commit_paths.py MESSAGE_FILE PATH=BASE_BLOB [PATH=BASE_BLOB ...] [--update]   (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path


BINARY = (".png", ".jpg", ".pdf", ".zip", ".gz")  # committed as they are


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    pairs = [a.split("=", 1) for a in sys.argv[2:] if not a.startswith("--")]
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {}
    for path, base in pairs:
        r = subprocess.run(["git", "rev-parse", "--verify", "-q", f"{head}:{path}"], capture_output=True, text=True)
        now = r.stdout.strip() if r.returncode == 0 else ""  # "" for a path not in HEAD
        if base == "NEW":
            if now:
                sys.exit(f"{path}: in HEAD already")
        elif now != base:
            sys.exit(f"{path}: HEAD's blob is {now[:8]}, not the {base[:8]} the fix was made on")
        data = Path(path).read_bytes()
        if path.lower().endswith(BINARY):  # a picture's bytes as they are: no line ends to change, NULs belong there
            if path.lower().endswith(".png") and not data.startswith(b"\x89PNG\r\n\x1a\n"):
                sys.exit(f"{path}: not a PNG, a stale read")
        else:
            data = data.replace(b"\r\n", b"\n")
            if b"\0" in data:
                sys.exit(f"{path}: NUL bytes, a stale read")
        blobs[path] = data
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for path, data in blobs.items():
        mode = (git("ls-tree", head, "--", path).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={path}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: a fix of the fifth Linux run", "refs/heads/main", c, head)
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
