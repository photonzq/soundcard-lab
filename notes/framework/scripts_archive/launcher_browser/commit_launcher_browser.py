"""The commit of plan Section 141 (the cases for opening the page in a browser on Linux only when a desktop session can
show it), its three figures and its scripts, on main in the shared checkout, through a temporary index: main's tree
with these paths alone replaced. The scripts and the figures come from the working files (the scripts' line endings
made LF, the PNGs as they are); the plan, the archive README and .gitignore, which other sessions also edit, are
main's versions with notes_launcher_browser.py's edits applied, and the working files get the same edits right before
the commit. Then main moves with its old value as a guard, the real index of these paths is reset to it, and every
committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/launcher_browser/commit_launcher_browser.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_launcher_browser as notes  # noqa: E402

LB = "notes/framework/scripts_archive/launcher_browser/"
FIGS = "notes/framework/figures/framework_launcher_browser_"
OWN = [LB + "fig_launcher_browser.py", LB + "notes_launcher_browser.py", LB + "commit_launcher_browser.py",
       FIGS + "env.png", FIGS + "own_session.png", FIGS + "desktop.png"]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
    ".gitignore": notes.edit_gitignore,
}
MESSAGE = (
    "Plan Section 141: on Linux the launcher opens the page in a browser only when a desktop session can show it, "
    "the cases for the user (nothing built). Today the launcher runs xdg-open whatever session it runs in; start.sh "
    "already tests DISPLAY and WAYLAND_DISPLAY. What the Linux test computer shows (an SSH session shares the "
    "desktop's session bus, xdg-open finds GNOME through it; logind reports the automatic desktop session active "
    "while GNOME Shell does not run; the desktop's helpers and GNOME Terminal run under the user's service manager "
    "with no session), three ways to decide (A: the launcher's own environment; B: logind's record of its own "
    "session, rejected; C: the user's desktop session, opened through the desktop portal), Table 341 for each place "
    "the launcher is started, Figures 411 to 413, and the choices (A or C; a --browser flag or none)"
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
    fd, index = tempfile.mkstemp(prefix="launcher-browser-index-")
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
        same = content(path) == meant[path]
        print(f"{path}: the working file equals the committed version: {same}")


if __name__ == "__main__":
    main()
