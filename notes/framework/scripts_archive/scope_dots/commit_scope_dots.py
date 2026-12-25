"""Commits the scope's dots display on main in two commits through a private index, so that the shared index and the
other sessions' changes in the working tree stay as they are: the code (index.html, plot.js, app.js,
page_logic_check.js), then the notes (interfaces.md, the archive's index, this work's scripts). Each changed file is
built from HEAD's text by edit_scope_dots.py (the index by readme_scope_dots.py) in a copy beside the private index,
and each block they change must stand word for word in the working file. Main moves only from the HEAD read at the
start; the shared index then takes the new blobs for these paths alone. The identity is the repository's own.

Run after both scripts have been run on the working files.
Usage: python commit_scope_dots.py <repository root> <private index path>
"""
import difflib
import os
import shutil
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/scope_dots/"
CODE = ["frontend/web/index.html", "frontend/web/plot.js", "frontend/web/app.js", "frontend/checks/page_logic_check.js"]
NOTES = ["notes/framework/interfaces.md", "notes/framework/scripts_archive/README.md"]
NEW = [A + n for n in ("edit_scope_dots.py", "commit_scope_dots.py", "readme_scope_dots.py")]

MSG_CODE = ("Scope: the trace drawn as dots, as the user asked for a first step: the Scope panel's list Draw (Lines, "
            "the default, or Dots, remembered by the browser) draws each value as a square of 2 px with nothing "
            "between, a minimum-maximum frame's pairs as two dots; page_logic_check.js checks a square for every "
            "value of every channel shown, for samples and for pairs, and none with Lines")
MSG_NOTES = "interfaces.md Section 9.13: the scope's trace as lines or as dots; archive rows for scope_dots/"


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def check_in_working(path, old, built):
    base = git("show", f"{old}:{path}").decode("utf-8").replace("\r\n", "\n").split("\n")
    mine = open(built, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    blocks = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            sys.exit(f"{path}: the script deleted lines of HEAD's text (line {i1 + 1})")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        blocks += 1
    if blocks == 0:
        sys.exit(f"{path}: the script changed nothing")
    print(f"{path}: {blocks} changed blocks, each in the working file")


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")) or b"\0" in stored:
        sys.exit(f"{path}: the blob differs from the file as read, or holds NUL bytes")
    return blob


def commit_paths(env, parent, items, msg):
    for p, src in items:
        b = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    return git("commit-tree", tree, "-p", parent, "-m", msg, env=env).decode().strip()


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    base = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_copy")
    if os.path.exists(base):
        shutil.rmtree(base)
    for p in CODE + NOTES:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    subprocess.run([sys.executable, os.path.join(ROOT, A, "edit_scope_dots.py"), base], check=True, capture_output=True)
    subprocess.run([sys.executable, os.path.join(ROOT, A, "readme_scope_dots.py"),
                    os.path.join(base, "notes/framework/scripts_archive/README.md")], check=True, capture_output=True)
    for p in CODE + NOTES:
        check_in_working(p, old, os.path.join(base, p))
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    c1 = commit_paths(env, old, [(p, os.path.join(base, p)) for p in CODE], MSG_CODE)
    items = [(p, os.path.join(base, p)) for p in NOTES] + [(p, os.path.join(ROOT, p)) for p in NEW]
    c2 = commit_paths(env, c1, items, MSG_NOTES)
    git("update-ref", "refs/heads/main", c2, old)
    for p in CODE + NOTES + NEW:
        b = git("rev-parse", f"{c2}:{p}").decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {c2[:8]} (code {c1[:8]}, notes {c2[:8]})")


if __name__ == "__main__":
    main()
