"""Commits on a branch through a private index, so that no other session's uncommitted edit goes in: new files whole
from the working tree, and each named shared file as HEAD's text with one's own script run on it (the script takes the
file's path as its only argument), taken only when the result equals the working file, line ends aside. A new file
must not be tracked yet; every blob is checked against an ordinary read of its source and for NUL bytes (the Drive
checkout can hand git stale content), and each built file keeps HEAD's mode. The new tree must differ from HEAD's in
the named paths alone, and the branch moves only from the HEAD read at the start (update-ref with the old value). The
checkout's index then takes the new blobs for these paths alone, and its SHA-1 trailer is checked. The identity is the
repository's own (git config).

    python commit_from_head.py <repository root> <private index> <branch> <message file> <spec> [<spec> ...]
      spec  new:<path>                 a file HEAD lacks, committed whole from the working tree
            built:<path>=<script>      HEAD's text of <path> with <script> (a path from the root) run on a copy of it
"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT, PRIVATE, BRANCH, MSGFILE, SPECS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    return open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if git("symbolic-ref", "HEAD").decode().strip() != f"refs/heads/{BRANCH}":
        sys.exit(f"HEAD is not {BRANCH}")
    old = git("rev-parse", "HEAD").decode().strip()
    scratch = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "built")
    shutil.rmtree(scratch, ignore_errors=True)
    os.makedirs(scratch)
    sources, modes = {}, {}
    for n, spec in enumerate(SPECS):
        kind, _, rest = spec.partition(":")
        if kind == "new":
            if git("ls-tree", old, "--", rest).strip():
                sys.exit(f"{rest} is tracked already")
            sources[rest], modes[rest] = os.path.join(ROOT, rest), "100644"
        elif kind == "built":
            path, _, script = rest.partition("=")
            modes[path] = git("ls-tree", old, "--", path).decode().split()[0]
            copy = os.path.join(scratch, f"{n}_{os.path.basename(path)}")
            open(copy, "wb").write(git("show", f"{old}:{path}"))
            subprocess.run([sys.executable, os.path.join(ROOT, script), copy], check=True)
            if text_of(copy) != text_of(os.path.join(ROOT, path)):
                sys.exit(f"{path}: {old[:8]}'s text with {script} run on it is not the working file: another edit "
                         f"stands in it")
            print(f"{path}: {old[:8]}'s text with this work's script equals the working file")
            sources[path] = copy
        else:
            sys.exit(f"unknown spec {spec}")
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"{modes[p]},{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = set(git("diff-tree", "-r", "--name-only", old, tree).decode().split())
    if changed != set(sources):
        sys.exit(f"the new tree differs from HEAD's in other paths too: {sorted(changed ^ set(sources))}")
    new = git("commit-tree", tree, "-p", old, "-F", os.path.abspath(MSGFILE), env=env).decode().strip()
    git("update-ref", f"refs/heads/{BRANCH}", new, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"{modes[p]},{b},{p}")
    path = git("rev-parse", "--git-path", "index").decode().strip()
    data = open(path if os.path.isabs(path) else os.path.join(ROOT, path), "rb").read()
    ok = hashlib.sha1(data[:-20]).digest() == data[-20:]
    print(f"{BRANCH} {old[:8]} -> {new[:8]}: {len(sources)} paths; index trailer {'ok' if ok else 'NOT OK'}")


if __name__ == "__main__":
    main()
