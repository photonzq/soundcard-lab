"""Commits the store follow-up of notes/framework/webgl_drawing_review.md: the note (HEAD's text with
edit_review_note_store.py), the archive's index (HEAD's text with readme_review_store.py) and the three scripts, in one
commit through a private index, as webgl_review/commit_webgl_review.py commits the notes: a built text must equal the
working file or have every changed block in it; the scripts' blobs come from the working files (hash-object --path),
checked against an ordinary read; main moves only from the HEAD read before; the shared index then takes the new
blobs for these paths alone, retried while another git process holds its lock.

    python commit_review_store.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/webgl_review/"
NOTE = "notes/framework/webgl_drawing_review.md"
README = "notes/framework/scripts_archive/README.md"
BUILT = {NOTE: "edit_review_note_store.py", README: "readme_review_store.py"}
PATHS = [NOTE, README] + [A + n for n in ("edit_review_note_store.py", "readme_review_store.py",
                                          "commit_review_store.py")]
MSG = ("webgl_drawing_review.md, optimisation 2's status: the texture store's slots past count keep old levels after a "
       "same-size alloc, never read because the shader stops at count; anything that comes to read the whole ring needs "
       "alloc to clear the store. Written after a read of 544e98bc against sgramgl.js")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old):
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    subprocess.run([sys.executable, os.path.join(ROOT, A, BUILT[path]), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if "\n".join(mine) == work:
        print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")
        return copy
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            sys.exit(f"{path}: the script deleted lines {i1 + 1} to {i2} without a replacement")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
    print(f"{path}: every block of this work's edit stands in the working file")
    return copy


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p in PATHS:
        src = built(p, old) if p in BUILT else os.path.join(ROOT, p)
        raw = open(src, "rb").read()
        blob = git("hash-object", "-w", "--path", p, src, env=env).decode().strip()
        stored = git("cat-file", "-p", blob, env=env)
        if stored not in (raw, raw.replace(b"\r\n", b"\n")) or b"\0" in stored:
            sys.exit(f"{p}: the blob differs from the file as read, or holds NUL bytes")
        blobs[p] = blob
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                               cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            sys.exit(f"main moved to {new[:8]}, but the shared index could not take {p} ({b}): "
                     f"{r.stderr.decode(errors='replace').strip()}")
    print(f"main {old[:8]} -> {new[:8]}: {len(PATHS)} paths")


if __name__ == "__main__":
    main()
