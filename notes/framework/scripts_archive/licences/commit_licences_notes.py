"""Commits plan Section 166 (the licences carried by the web pages, design and cases for the user): the plan with the
section appended (append_section_166.py), the archive's index with this work's rows (readme_licences.py), the ignore
rule for the figure's PDF (edit_gitignore_licences.py), Figure 491's PNG, and the scripts and the section's copy in
scripts_archive/licences/.

Each shared file's blob is built from HEAD's text by this work's own script, and accepted when it equals the working
file; otherwise only if every block the script changed or added stands in the working file word for word and every
block it deleted is absent from it, so that another session's uncommitted edits stay out. Every other path's blob comes
from the working file through git's own conversion (hash-object --path), checked against an ordinary read of the file,
and a text file also for NUL bytes (the Drive checkout can hand git stale content). Main moves only from the HEAD read
before the commit; the shared index then takes the new blobs for these paths alone. The identity is the repository's
own (git config). The same method as norm_wav/commit_norm_wav.py.

    python commit_licences_notes.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/licences/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
EXTRA = ["notes/framework/figures/framework_licences_pages.png"] + [A + n for n in (
    "section166.md", "append_section_166.py", "fig_licences.py", "edit_gitignore_licences.py",
    "commit_licences_notes.py", "readme_licences.py")]
MSG = ("Plan Section 166: the licences carried by the web pages, as the user decided (the texts reach every package and "
       "the app with the pages, the gateway serves them as it serves the pages, a page lists them): what each package "
       "contains and carries today (Table 390; the APK only the fonts' two files), the gateway's /static/ serving every "
       "file of the pages, the cases for where the texts live, which list a page shows, where the pages show it and "
       "the pointer to the source that the GPL asks of a binary (Figure 491), and the questions for the user; notes "
       "only. The scripts in scripts_archive/licences/ with their rows in the index, and the ignore rule for the "
       "figure's PDF")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script):
    """The text of path in commit old with this work's script run on it, in a copy beside the private index."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path).lstrip("."))
    open(copy, "wb").write(head)
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if "\n".join(mine) == work:
        print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")
        return copy
    changed = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            gone = "\n".join(base[i1:i2])
            if gone.strip() and gone in work:
                sys.exit(f"{path}: lines {i1 + 1} to {i2} of {old[:8]}'s text, deleted, still stand in the working file")
            continue
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        changed += j2 - j1
    print(f"{path}: {changed} lines changed or inserted in {old[:8]}'s text, each block also in the working file")
    return copy


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if not path.endswith(".png") and b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    old = git("rev-parse", "HEAD").decode().strip()
    sources = {p: os.path.join(ROOT, p) for p in EXTRA}
    sources[PLAN] = built(PLAN, old, "append_section_166.py")
    sources[README] = built(README, old, "readme_licences.py")
    sources[IGNORE] = built(IGNORE, old, "edit_gitignore_licences.py")
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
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
            left = " ".join(f"100644,{bb},{pp}" for pp, bb in blobs.items())
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written: "
                     f"{r.stderr.decode(errors='replace').strip()}; finish with git update-index --add --cacheinfo for "
                     f"each of: {left}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")


if __name__ == "__main__":
    main()
