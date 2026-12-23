"""The commit of plan Section 144 (a Nyquist pop-up for the FRA page, design and cases), its two figures and its
scripts, on main in the shared checkout, through a temporary index: main's tree with these paths alone replaced. The
scripts and the figures come from the working files (the scripts' line endings made LF, the PNGs as they are); the
plan, the archive README and .gitignore, which other sessions also edit, are main's versions with
notes_fra_nyquist.py's edits applied, and the working files get the same edits right before the commit. Then main moves
with its old value as a guard, the real index of these paths is reset to it, and every committed blob is compared with
what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_fra_nyquist as notes  # noqa: E402

FN = "notes/framework/scripts_archive/fra_nyquist/"
FIGS = "notes/framework/figures/framework_fra_nyquist_"
OWN = [FN + "fig_fra_nyquist.py", FN + "notes_fra_nyquist.py", FN + "commit_fra_nyquist.py", FIGS + "flow.png",
       FIGS + "example.png"]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
    ".gitignore": notes.edit_gitignore,
}
MESSAGE = (
    "Plan Section 144: a Nyquist pop-up for the FRA page, the design and the cases for the user (nothing built). The "
    "page's Loop plot panel (Section 51.6) draws the measurement picked last on a view that always holds the unit "
    "circle, so a response far below 1 is a dot (the E2x2's loop, at most 0.021 FS/FS, in Figure 423a). The pop-up, "
    "front end only, would draw every measurement shown in the history as the magnitude plot does (1k Norm, Ref), the "
    "curve fit's response, marks at each decade and a view fitted to the curves (Figure 422 its sources, Table 344 its "
    "parts, Figure 423b the example). Six cases: where it opens, the Range list's first choice, the marks, which fit, "
    "the readout, saving; recommendations given"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if path.endswith(".png") else data.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {p: content(p) for p in OWN}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in SHARED:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
