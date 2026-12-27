"""Commits the fix of the information bubble that opened with seven dialogs (the user's choice A; ui_audit.md, the
section on it): the seven titles, info_icons_check.js and interfaces.md in one commit (edit_info_focus_fix.py), then
the notes: the audit's section with the fix's commit (edit_audit_info_focus.py), the scripts of
scripts_archive/info_focus/ and the archive's index (readme_info_focus.py).

Each shared file's blob is built from HEAD's text by this work's own script, and accepted when it equals the working
file; otherwise only if every block the script changed or added stands in the working file word for word and every
block it deleted is absent from it. Every other path's blob comes from the working file through git's own conversion
(hash-object --path), checked against an ordinary read of the file and for NUL bytes. Main moves only from the HEAD
read before each commit; the shared index then takes the new blobs for these paths alone. The identity is the
repository's own (git config). The same method as webgl_review/commit_correctness_fixes.py.

    python commit_info_focus.py code <repository root> <private index path>
    python commit_info_focus.py notes <repository root> <private index path> HASH
"""
import difflib
import os
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
FIX = sys.argv[4] if MODE == "notes" else None

A = "notes/framework/scripts_archive/info_focus/"
EDIT = "edit_info_focus_fix.py"
KEYS = {"frontend/web/settings.js": "settings", "frontend/web/index.html": "index",
        "frontend/web/generator.html": "generator", "frontend/web/lockin.html": "lockin",
        "frontend/web/refine_ui.js": "refine", "frontend/web/fra_decay.js": "decay",
        "frontend/web/nyquist_popup.js": "nyquist", "frontend/web/fra_fit.js": "fit",
        "frontend/checks/info_icons_check.js": "check", "notes/framework/interfaces.md": "interfaces"}
CODE_MSG = ("Information icons: the seven dialogs whose opening focus, and with it the bubble, fell on an information "
            "icon give their title the opening focus (tabindex -1 and autofocus), as the user chose (case A): Settings "
            "on every page, the knob, FFT length and window, Automatic refinement, Decay views, the Nyquist popup and "
            "Curve fit; the knob and FFT dialogs then focus the chosen digit or row as before. info_icons_check.js: no "
            "dialog of a page's markup opens with the focus on an icon, and a script that builds a floating dialog with "
            "icons names an element with autofocus (it fails for the seven on the code before the fix); interfaces.md "
            "Sections 9.3 and 9.10. All 32 page check programs pass in Node; no browser run")

NOTE = "notes/framework/ui_audit.md"
README = "notes/framework/scripts_archive/README.md"
NOTES_PATHS = [NOTE, README] + [A + n for n in ("edit_audit_info_focus.py", "commit_info_focus.py",
                                                "readme_info_focus.py")]
NOTES_MSG = ("ui_audit.md: the user's report of the information bubble that opened with the Settings dialog: its cause "
             "(a dialog's opening focus on an icon), the seven dialogs found by reading the markup and the scripts, "
             "the two fixes put to the user and the two set aside, and the user's choice A, fixed in {h}; the scripts "
             "in scripts_archive/info_focus/ and their rows in the index")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script_args):
    """The text of path in commit old with this work's script run on it, in a copy beside the private index. Accepted
    when the copy equals the working file; otherwise only if every block the script changed or added stands in the
    working file word for word and every block it deleted is absent from it."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    script, *rest = script_args
    args = [a if a != "COPY" else copy for a in rest]
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), *args], check=True)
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
    if b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def commit(sources, msg, env):
    """sources: path -> the file whose bytes become the path's blob. Returns the new commit."""
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src(old) if callable(src) else src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    # the shared index for these paths alone; another git process's lock (a status left hanging on the Drive) is waited
    # for a while, and if it stays, the commands that finish the step are printed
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
    return new


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if MODE == "code":
        sources = {p: (lambda old, p=p, k=k: built(p, old, [EDIT, "--file", "COPY", k])) for p, k in KEYS.items()}
        sources[A + EDIT] = os.path.join(ROOT, A + EDIT)
        print("commit:", commit(sources, CODE_MSG, env)[:8])
    elif MODE == "notes":
        sources = {p: os.path.join(ROOT, p) for p in NOTES_PATHS}
        sources[NOTE] = lambda old: built(NOTE, old, ["edit_audit_info_focus.py", "COPY", FIX])
        sources[README] = lambda old: built(README, old, ["readme_info_focus.py", "COPY"])
        print("commit:", commit(sources, NOTES_MSG.format(h=FIX[:8]), env)[:8])
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
