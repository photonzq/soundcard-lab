"""The commit of the Settings dialog's two notes rewritten (frontend/web/settings.js and style.css) and plan Section
78.4, on main in the shared checkout, through a temporary index: main's tree with these paths alone replaced.
settings.js and style.css come from the working files, which held this change's hunks alone when it was made; the
commit refuses if main's versions of them are no longer the ones the change started from. The scripts come from the
working files too (line endings made LF); the plan and the archive README, which other sessions also edit, are main's
versions with notes_settings_notes.py's edits applied. Then main moved with its old value as a guard, the real index of
these paths reset to it, and every committed blob compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/settings_dialog/commit_settings_notes.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_settings_notes as notes  # noqa: E402

SD = "notes/framework/scripts_archive/settings_dialog/"
BASE_BLOBS = {  # main's versions this change started from
    "frontend/web/settings.js": "cd1cf0cbf2cc6121b5be6fde1151d1d18c5c2261",
    "frontend/web/style.css": "9e152b2c9017a9f2ec06abba328f8d457ef901f9",
}
OWN = ["frontend/web/settings.js", "frontend/web/style.css", SD + "render_settings_notes.py",
       SD + "notes_settings_notes.py", SD + "commit_settings_notes.py"]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Settings dialog: the notes on the audio interface and on ASIO rewritten to be read at a glance, as the user asked "
    "(\"current too difficult for the user to read\"): the same facts in short sentences under the heads Mode, Buffer "
    "and Buttons, one bulleted line to each point with its wrapped lines hanging (settings.js nHead/nText/nItem, laid "
    "out as blocks by style.css), in a bubble 460 px wide and up to 640 px tall (info-wide) so that neither scrolls. "
    "Plan Section 78.4; settings_check, info_icons_check, header_check and page_logic_check pass; the notes rendered "
    "in a headless Edge and looked at"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, blob in BASE_BLOBS.items():
        now = git("rev-parse", f"{head}:{path}").decode().strip()
        if now != blob:
            raise SystemExit(f"{path} changed on main since this change began ({blob[:8]} -> {now[:8]}): redo it")
    meant = {p: content(p) for p in OWN}
    for path, edit in SHARED.items():
        old = git("show", f"{head}:{path}").decode("utf-8")
        meant[path] = edit(old).encode("utf-8")
        print(f"{path}: main's version with these edits equals the working file: {meant[path] == content(path)}")
    fd, index = tempfile.mkstemp(prefix="settings-notes-index-")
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


if __name__ == "__main__":
    main()
