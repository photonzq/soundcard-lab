"""Commits the fix of the Input panel's levels table on main in two commits through a private index, so that the shared
index and the other sessions' changes in the working tree stay as they are: first the code (app.js and
page_logic_check.js), built from HEAD's text by edit_input_levels_code.py; then the notes (interfaces.md, ui_audit.md,
the archive's index), built from HEAD's text by edit_input_levels_notes.py with the code commit's short hash, which the
same script then writes into the working files, and this work's scripts from their files. Each block the scripts
change must stand word for word in the working file. Main moves only from the HEAD read at the start; the shared index
then takes the new blobs for these paths alone. The identity is the repository's own (git config).

Run after edit_input_levels_code.py has been run on the working files.
Usage: python commit_input_levels.py <repository root> <private index path>
"""
import difflib
import os
import shutil
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/input_levels_active/"
CODE = ["frontend/web/app.js", "frontend/checks/page_logic_check.js"]
NOTES = ["notes/framework/interfaces.md", "notes/framework/ui_audit.md", "notes/framework/scripts_archive/README.md"]
NEW = [A + n for n in ("edit_input_levels_code.py", "edit_input_levels_notes.py", "commit_input_levels.py")]

MSG_CODE = ("Main page Input panel: the levels table (Ch, Peak, RMS, Headroom) lists the active inputs alone, the "
            "channels the Settings dialog keeps for the device, each under its own number, every channel while the "
            "gateway holds no list, as the user reported; page_logic_check.js checks inputs 1 and 2 alone, both and "
            "no list")
MSG_NOTES = ("ui_audit.md: the user's report of the Input panel's levels of inactive inputs, its cause and the fix; "
             "interfaces.md Sections 28.7 and 41.9; archive rows for input_levels_active/")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def copy_head(old, base, paths):
    for p in paths:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))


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
    copy_head(old, base, CODE)
    subprocess.run([sys.executable, os.path.join(ROOT, A, "edit_input_levels_code.py"), base], check=True,
                   capture_output=True)
    for p in CODE:
        check_in_working(p, old, os.path.join(base, p))
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    c1 = commit_paths(env, old, [(p, os.path.join(base, p)) for p in CODE], MSG_CODE)
    short = c1[:8]
    print(f"code commit {short}")
    copy_head(old, base, NOTES)
    subprocess.run([sys.executable, os.path.join(ROOT, A, "edit_input_levels_notes.py"), base, short], check=True,
                   capture_output=True)
    subprocess.run([sys.executable, os.path.join(ROOT, A, "edit_input_levels_notes.py"), ROOT, short], check=True)
    for p in NOTES:
        check_in_working(p, old, os.path.join(base, p))
    items = [(p, os.path.join(base, p)) for p in NOTES] + [(p, os.path.join(ROOT, p)) for p in NEW]
    c2 = commit_paths(env, c1, items, MSG_NOTES)
    git("update-ref", "refs/heads/main", c2, old)
    for p in CODE + NOTES + NEW:
        b = git("rev-parse", f"{c2}:{p}").decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {c2[:8]} (code {short}, notes {c2[:8]})")


if __name__ == "__main__":
    main()
