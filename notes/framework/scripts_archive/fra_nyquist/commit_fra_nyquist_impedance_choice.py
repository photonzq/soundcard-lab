"""Plan Section 144.6: the user's two choices on the Impedance page (both pages at once with one module of its own; Im Z
upward), added as the subsection's last paragraph, with this script's row in the archive README, and the commit through
a temporary index (main's tree with these paths alone replaced). The plan and the README are main's versions with these
edits, applied to the working files right before the commit; then main moves with its old value as a guard, the real
index of these paths is reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:
  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_impedance_choice.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_impedance_choice.py"
AFTER = "as the page's panel draws it, with 10c only if electrochemical cells are to be measured."
CHOICE = (
    "The user chose 9a and 10a: one module of its own, `nyquist_popup.js`, built with the FRA page and the Impedance "
    "page at once, and $\\mathrm{Im}\\,Z$ upward on the Impedance page, as its panel draws it."
)


def edit_plan(text):
    assert "The user chose 9a and 10a" not in text
    i = text.index(AFTER) + len(AFTER)
    return text[:i] + "\n\n" + wrap(CHOICE) + text[i:]


ROW = (
    "| `fra_nyquist/commit_fra_nyquist_impedance_choice.py` | Plan Section 144.6: the user's choices on the Impedance "
    "page (both pages at once, Im Z upward), this row, and the commit through a temporary index. | Historical |"
)


def edit_readme(text):
    assert "fra_nyquist/commit_fra_nyquist_impedance_choice.py" not in text
    anchor = "| `fra_nyquist/commit_fra_nyquist_impedance.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROW + "\n" + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Plan Section 144.6: the user's choices for the Nyquist pop-up on the Impedance page: one module of its own, "
    "nyquist_popup.js, built with the FRA page and the Impedance page at once, and Im Z upward as the page's panel "
    "draws it. Nothing built yet"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    return open(path, "rb").read().replace(b"\r\n", b"\n")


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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-impedance-choice-index-")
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
