"""Rebuilds a commit at the tip of main so that some shared files carry only one's own hunks: a commit BAD that took
in another session's uncommitted edits of those files is replaced by one with the same parent, the same message and
the same tree except that each named file is its parent's blob plus the inserts of BAD's diff that hold the file's
marker. Every other hunk of BAD's diff in those files (the other session's) is left out, to stay uncommitted in the
working file as it was. Gates, each of which stops the script before main moves: one insert per file holds its
markers, with the expected number of lines and no other change mixed into it; the new commit differs from BAD in
these files alone; main moves only from BAD (update-ref with the old value). Then the shared index takes the new blobs
for these files, so that the other session's edits show as unstaged changes again, as before BAD.

Usage: python rebuild_commit_own_hunks.py <repo> <BAD> <private index> <message file> <path>=<lines>=<marker>[|<marker>...] ...
"""
import difflib
import os
import subprocess
import sys

ROOT, BAD, PRIVATE, MSGFILE, SPECS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def own_version(path, want_lines, markers, parent):
    base = git("cat-file", "blob", f"{parent}:{path}")
    bad = git("cat-file", "blob", f"{BAD}:{path}")
    if b"\r" in base or b"\r" in bad:
        sys.exit(f"{path}: a blob holds CR; this script expects LF blobs")
    a, b = base.splitlines(keepends=True), bad.splitlines(keepends=True)
    out, mine, others = [], [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += a[i1:i2]
            continue
        text = b"".join(b[j1:j2]).decode("utf-8")
        if tag == "insert" and any(m in text for m in markers):
            out += b[j1:j2]
            mine.append((i1 + 1, j2 - j1, b[j1].decode("utf-8").rstrip()[:90]))
        else:
            out += a[i1:i2]  # the other session's change: keep the parent's lines
            others.append((tag, i1 + 1, i2 - i1, j2 - j1))
    if len(mine) != 1 or mine[0][1] != want_lines:
        sys.exit(f"{path}: own inserts {mine}, expected one of {want_lines} lines")
    block = b"".join(out).decode("utf-8")
    missing = [m for m in markers if m not in block]
    if missing:
        sys.exit(f"{path}: markers not in the result: {missing}")
    print(f"{path}: kept own insert at parent line {mine[0][0]}, {mine[0][1]} lines ({mine[0][2]!r}); "
          f"left out {len(others)} other change(s): {others}")
    return b"".join(out)


def main():
    if git("rev-parse", "main").decode().strip() != git("rev-parse", BAD).decode().strip():
        sys.exit("main is no longer the commit to rebuild")
    bad = git("rev-parse", BAD).decode().strip()
    parents = git("rev-list", "--parents", "-n", "1", bad).decode().split()[1:]
    if len(parents) != 1:
        sys.exit(f"{bad} has {len(parents)} parents")
    parent = parents[0]
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", bad, env=env)
    blobs = {}
    for spec in SPECS:
        path, lines, markers = spec.split("=", 2)
        content = own_version(path, int(lines), markers.split("|"), parent)
        mode = git("ls-tree", bad, "--", path).decode().split()[0]
        blob = git("hash-object", "-w", "--stdin", data=content).decode().strip()
        if git("cat-file", "blob", blob) != content:
            sys.exit(f"{path}: the stored blob differs from the content built")
        git("update-index", "--cacheinfo", f"{mode},{blob},{path}", env=env)
        blobs[path] = (mode, blob)
    tree = git("write-tree", env=env).decode().strip()
    changed = git("diff-tree", "-r", "--name-only", bad, tree).decode().split()
    if sorted(changed) != sorted(blobs):
        sys.exit(f"the new tree differs from {bad[:8]} in {changed}, not just {sorted(blobs)}")
    commit = git("commit-tree", tree, "-p", parent, "-F", MSGFILE).decode().strip()
    git("update-ref", "refs/heads/main", commit, bad)
    for path, (mode, blob) in blobs.items():
        git("update-index", "--cacheinfo", f"{mode},{blob},{path}")
    print(f"main {bad[:8]} -> {commit[:8]} (parent {parent[:8]})")


if __name__ == "__main__":
    main()
