"""Commits on main through a private index: new files whole from the working tree, and each named shared file as HEAD's
blob plus the one insert of the working file's diff against it that holds the given markers, so that other uncommitted
edits of that file stay out of the commit (they stay in the working file, as they were). Everything is read at the
moment of the commit, not from an earlier check.

Gates, each of which stops the script before main moves: HEAD must be main; a new file must not be tracked yet, a
file committed whole must be tracked, and neither may hold a NUL byte; each own insert of a shared file must be one
pure insert of the size given, in the file's order (its other changes are left out and listed); the new tree must
differ from HEAD's in the named paths alone. main moves only from
the HEAD read at the start (update-ref with the old value). The shared index then takes the new blobs for these paths
alone, and its SHA-1 trailer is checked, since on Google Drive a rewritten index can be served at a stale length.
The identity is the repository's own (git config). Line ends of text files are stored as LF; binary files (PNG, PDF,
JPEG, archives) are stored byte for byte.

Usage: python commit_own_inserts.py <repository root> <private index> <message file> <spec> [<spec> ...]
  spec  new:<path>                             a file HEAD lacks, committed whole
        whole:<path>                           a tracked file that nobody else edits, committed whole
        <path>=<lines>=<marker>[|<marker>...]  a shared file: HEAD's blob plus its one own insert of <lines> lines
        <path>=<n1>,<n2>,...=<marker>[|...]    a shared file with several own inserts, of n1, n2, ... lines in the
                                               file's order, each holding at least one of the markers
        sub:<path>|<old text>|<new text>       a shared file: HEAD's blob with one exact replacement of one's own
                                               text, which must occur once in HEAD's blob and which the working
                                               file already holds replaced
"""
import difflib
import hashlib
import os
import subprocess
import sys

ROOT, PRIVATE, MSGFILE, SPECS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


BINARY = (".png", ".pdf", ".jpg", ".zip", ".gz")  # stored byte for byte, without the text checks


def working(path):
    with open(os.path.join(ROOT, path), "rb") as fh:
        data = fh.read()
    if path.lower().endswith(BINARY):
        return data
    data = data.replace(b"\r\n", b"\n")
    if b"\0" in data:
        sys.exit(f"{path}: NUL bytes in the file as read")
    return data


def own_insert(path, want_lines, markers, head):
    base = git("cat-file", "blob", f"{head}:{path}")
    if b"\r" in base:
        sys.exit(f"{path}: HEAD's blob holds CR; this script expects LF blobs")
    a, b = base.splitlines(keepends=True), working(path).splitlines(keepends=True)
    out, mine, others = [], [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += a[i1:i2]
            continue
        if tag == "insert" and any(m in b"".join(b[j1:j2]).decode("utf-8") for m in markers):
            out += b[j1:j2]
            mine.append((i1 + 1, j2 - j1, b[j1].decode("utf-8").rstrip()[:90]))
        else:
            out += a[i1:i2]  # someone else's uncommitted change: keep HEAD's lines
            others.append((tag, i1 + 1, i2 - i1, j2 - j1))
    if [m[1] for m in mine] != want_lines:
        sys.exit(f"{path}: own inserts {mine}, expected {len(want_lines)} of {want_lines} lines")
    missing = [m for m in markers if m not in b"".join(out).decode("utf-8")]
    if missing:
        sys.exit(f"{path}: markers not in the result: {missing}")
    for at, n, first in mine:
        print(f"{path}: own insert at HEAD line {at}, {n} lines ({first!r})")
    print(f"{path}: left out {len(others)} other change(s) (tag, HEAD line, HEAD lines, working lines): {others}")
    return b"".join(out)


def index_readable(path):
    with open(path, "rb") as fh:
        data = fh.read()
    return len(data) > 32 and data[:4] == b"DIRC" and hashlib.sha1(data[:-20]).digest() == data[-20:]


def main():
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("HEAD is not main")
    head = git("rev-parse", "HEAD").decode().strip()
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", head, env=env)
    blobs = {}
    for spec in SPECS:
        if spec.startswith("new:"):
            path = spec[4:]
            if git("ls-tree", head, "--", path).strip():
                sys.exit(f"{path} is tracked already")
            content, mode = working(path), "100644"
            print(f"{path}: new, {len(content)} B")
        elif spec.startswith("sub:"):
            path, old, new = spec[4:].split("|", 2)
            base = git("cat-file", "blob", f"{head}:{path}")
            if b"\r" in base:
                sys.exit(f"{path}: HEAD's blob holds CR; this script expects LF blobs")
            o, w = old.encode("utf-8"), new.encode("utf-8")
            if base.count(o) != 1:
                sys.exit(f"{path}: the text to replace occurs {base.count(o)} times in HEAD's blob, not once")
            work = working(path)
            if o in work or w not in work:
                sys.exit(f"{path}: the working file does not hold the replacement")
            content = base.replace(o, w)
            mode = git("ls-tree", head, "--", path).decode().split()[0]
            print(f"{path}: one replacement, {len(old)} characters by {len(new)}")
        elif spec.startswith("whole:"):
            path = spec[6:]
            tracked = git("ls-tree", head, "--", path).decode().split()
            if not tracked:
                sys.exit(f"{path} is not tracked: use new:")
            content, mode = working(path), tracked[0]
            print(f"{path}: whole, {len(content)} B")
        else:
            path, lines, markers = spec.split("=", 2)
            content = own_insert(path, [int(n) for n in lines.split(",")], markers.split("|"), head)
            mode = git("ls-tree", head, "--", path).decode().split()[0]
        blob = git("hash-object", "-w", "--stdin", data=content).decode().strip()
        if git("cat-file", "blob", blob) != content:
            sys.exit(f"{path}: the stored blob differs from the content built")
        git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}", env=env)
        blobs[path] = (mode, blob)
    tree = git("write-tree", env=env).decode().strip()
    changed = git("diff-tree", "-r", "--name-only", head, tree).decode().splitlines()
    if sorted(changed) != sorted(blobs):
        sys.exit(f"the new tree differs from HEAD in {changed}, not just in {sorted(blobs)}")
    commit = git("commit-tree", tree, "-p", head, "-F", MSGFILE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    print(f"main {head[:8]} -> {commit[:8]}")
    for path, (mode, blob) in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}")
    ok = index_readable(os.path.join(ROOT, ".git", "index"))
    print(f"shared index after the update: {'readable' if ok else 'NOT READABLE (SHA-1 trailer wrong): tell the other sessions'}")


if __name__ == "__main__":
    main()
