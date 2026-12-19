"""Commits the named paths on main through a private index, so that the shared index and the other sessions' changes in
the working tree stay as they are: each blob from the working file through git's own conversion (hash-object --path),
checked against an ordinary read of the file (line ends converted) and for NUL bytes; the index is HEAD's plus these
paths; main moves only from the HEAD read at the start; the shared index then takes the new blobs for these paths
alone. The identity is the repository's own (git config). Prints the new commit's hash.

Usage: python commit_paths.py <repository root> <private index path> <message> <path> [<path> ...]
"""
import os
import subprocess
import sys

ROOT, PRIVATE, MSG, PATHS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    blobs = {}
    for p in PATHS:
        src = os.path.join(ROOT, p)
        raw = open(src, "rb").read()
        blob = git("hash-object", "-w", "--path", p, src, env=env).decode().strip()
        stored = git("cat-file", "-p", blob, env=env)
        if stored not in (raw, raw.replace(b"\r\n", b"\n")):
            sys.exit(f"{p}: the blob differs from the file as read")
        if not p.endswith(".png") and b"\0" in stored:
            sys.exit(f"{p}: NUL bytes in the blob")
        blobs[p] = blob
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    commit = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", commit, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {commit[:8]}")


if __name__ == "__main__":
    main()
