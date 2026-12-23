"""The Nyquist pop-up's dashed curves with the colours by frequency: each coloured segment was stroked on its own, so a
dashed curve's pattern started again at every point and a curve whose points lie closer than one dash and gap (the
fit's response, 600 points) was drawn solid. nyquist_popup.js now runs the pattern on from segment to segment
(lineDashOffset) and strokes a solid curve's segments of one colour in one path; the render check draws a dashed curve
of 400 points under 1 px apart and counts its gaps (negative_dash_check.py shows that the check fails with the pattern
restarted). Plan Section 144.7 says so, its count of the render check's checks follows, these scripts get their rows
in the archive README, and the commit goes through a temporary index (main's tree with these paths alone replaced).

The plan and the README are main's versions with these edits, applied to the working files right before the commit;
the module and the render check, this work's own files, go in as they are. Then main moves with its old value as a
guard, the real index of these paths is reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_dashes.py
                                  (--preview OUT.md writes the subsection as it becomes)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "pz_fit"))
import commit_fra_nyquist_built as built  # noqa: E402
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_dashes.py"
OWN = [
    "frontend/web/nyquist_popup.js",
    "frontend/checks/nyquist_popup_render_check.py",
    "notes/framework/scripts_archive/fra_nyquist/negative_dash_check.py",
    "notes/framework/scripts_archive/fra_nyquist/rewrap_literals.py",
    SELF,
]

COLOUR_OLD = "on a logarithmic scale that spans the frequencies of every curve drawn. "
COLOUR_NEW = (
    "on a logarithmic scale that spans the frequencies of every curve drawn. A dashed curve's pattern runs on from "
    "segment to segment, so that a curve whose points lie closer than one dash and gap, such as the fit's response of "
    "600 points, stays dashed. "
)
CHECKS_OLD = "and both headings at 1280 and 1600 px; its 43 checks pass"
CHECKS_NEW = (
    "both headings at 1280 and 1600 px, and a dashed curve of 400 points under 1 px apart keeping its dashes with the "
    "colours (with the pattern restarted at each segment that check finds no gap); its 44 checks pass"
)


def subsection_now():
    items = list(built.ITEMS)
    k = next(n for n, t in enumerate(items) if t.startswith("**Colour by frequency.**"))
    assert items[k].count(COLOUR_OLD) == 1 and built.S_B.count(CHECKS_OLD) == 1
    items[k] = items[k].replace(COLOUR_OLD, COLOUR_NEW)
    s_b = built.S_B.replace(CHECKS_OLD, CHECKS_NEW)
    return "\n\n".join([built.HEAD, wrap(built.S_A), bullets(items), wrap(s_b)])


def edit_plan(text):
    old = built.subsection()
    assert text.count(old) == 1, "Section 144.7 is not as committed in e4c4779d"
    return text.replace(old, subsection_now())


ROWS = (
    "| `fra_nyquist/commit_fra_nyquist_dashes.py` | The dashed curves kept dashed with the colours by frequency (the "
    "pattern run on across segments in `nyquist_popup.js`, a render check of a dense dashed curve), plan Section 144.7 "
    "updated, these rows, and the commit through a temporary index. `--preview OUT.md` writes the subsection as it "
    "becomes. | Historical |\n"
    "| `fra_nyquist/negative_dash_check.py` | Runs the render check's Impedance part with `lineDashOffset` ignored by "
    "the page's canvases: the dense dashed curve's check then fails (no gap found), which shows that the check tells "
    "the two drawings apart. Takes the repository's root and a folder for the screenshots. | Historical |\n"
    "| `fra_nyquist/rewrap_literals.py` | Rewraps runs of concatenated Python string literals to 120 characters at "
    "spaces, as the notes scripts write their text; used on `commit_fra_nyquist_built.py`, whose texts it left "
    "unchanged (compared before and after). | Reusable |\n"
)


def edit_readme(text):
    assert "fra_nyquist/commit_fra_nyquist_dashes.py" not in text
    anchor = "| `fra_nyquist/debug_dialog_geometry.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROWS + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Nyquist pop-up: dashed curves stay dashed with the colours by frequency (plan Section 144.7). Each coloured "
    "segment was stroked on its own, so a dashed curve's pattern restarted at every point and a curve whose points "
    "lie closer than one dash and gap, as the fit's response of 600 points does, was drawn solid. The pattern now runs "
    "on from segment to segment (lineDashOffset), and a solid curve's segments of one colour are stroked in one path. "
    "The render check draws a dashed curve of 400 points under 1 px apart with the colours and counts 12 gaps over "
    "26 ohm (none with the pattern restarted, negative_dash_check.py); its 44 checks and the module's 44 pass"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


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
    meant = {path: content(path) for path in OWN}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-dashes-index-")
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
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection_now() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
