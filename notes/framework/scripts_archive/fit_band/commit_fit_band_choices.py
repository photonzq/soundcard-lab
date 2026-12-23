"""Plan Section 146.5: the user's choices for the curve fit over a band (1a, 2a, 3c, 4a and 5b, the recommendations) and
the rule the user added with case 4, that a measurement's fits are deleted with it ("follow, also need peaceful
handling for "dependency", so if a trace deleted all fits shall go as well"), with the dependencies it touches; this
script's row in the archive README; and the commit through a temporary index (main's tree with these paths alone
replaced). The plan and the README are main's versions with these edits, applied to the working files right before the
commit; then main moves with its old value as a guard, the real index of these paths is reset to it, and every
committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fit_band/commit_fit_band_choices.py
                                  (--preview OUT.md writes the subsection alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fit_band/commit_fit_band_choices.py"

HEAD = "### 146.5 The user's choices, and a measurement's fits deleted with it"

S_A = (
    "The user chose the recommendation in each case: Add to the list keeps each band's fit (case 1a), the band of the "
    "fit picked shaded on the magnitude, phase and group-delay plots (2a), a switch for drawing a fit outside its "
    "band, dashed at first (3c), From the view with Zoom to its band (5b), and the dialog following a picked fit's "
    "entry to the measurement it was fitted from (4a). With case 4 the user added a rule: \"follow, also need "
    "peaceful handling for \"dependency\", so if a trace deleted all fits shall go as well\". The design takes it as "
    "follows."
)

ITEMS = [
    "**A fit's entry names its measurement by id.** Add to the list keeps the measurement's id beside its number, "
    "since a number can come again after a deletion (interfaces.md, Section 30.6) and an id cannot.",
    "**Deleting a measurement deletes its fits.** Delete of a measurement removes, in the same step, every fit's entry "
    "made from it, as well as its own fit. Their marks follow as they do for one entry (the Ref mark, the shown state "
    "and the picks; `tidy` in `frontend/web/fra_history.js`), their stored copies are erased, and their keys are "
    "remembered as deleted, as any entry's are. The list's note line names what went: \"Deleted #3 and its 2 fits\". "
    "Delete stays one click, as it is now.",
    "**Deleting a fit's entry deletes only that entry.** Its measurement and the measurement's other fits stay.",
    "**A deleted reference leaves the fits made relative to it.** A fit made with a measurement marked Ref is a fit of "
    "its measurement, not of the reference: its entry keeps its response, stored as measured when it was added, and "
    "the dialog, following that entry, says that the reference it was fitted against is gone, as it says now of a "
    "measurement's own fit (no overlay and no Refine for it).",
    "**Entries added before the change.** A fit's entry added before this change names its measurement by number "
    "only, which may since name another measurement. Such an entry is deleted with no measurement, and picking it "
    "leaves the dialog asking for a measurement to be picked.",
    "**Hiding is not deleting.** Hiding or showing a measurement leaves its fits' entries as they are, each shown or "
    "hidden on its own as a trace.",
    "**Checks.** `fra_page_check.js`: a measurement with two fits, deleted, takes both with it and the note line names "
    "them; a fit's entry deleted alone leaves the rest; a deleted reference leaves the fit made relative to it, with "
    "the dialog's words; an entry without an id survives every deletion.",
]


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS)])


def edit_plan(text):
    assert "\n### 146.5" not in text, "Subsection 146.5 is already in the plan"
    start = text.index("\n### 146.4 The cases for the user\n")
    nxt = text.find("\n## 147.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


ROW = (
    "| `fit_band/commit_fit_band_choices.py` | Plan Section 146.5: the user's choices (1a, 2a, 3c, 4a, 5b) and the "
    "rule that a measurement's fits are deleted with it, with the dependencies it touches; this row; and the commit "
    "through a temporary index. `--preview OUT.md` writes the subsection alone. | Historical |"
)


def edit_readme(text):
    assert "fit_band/commit_fit_band_choices.py" not in text
    anchor = "| `fit_band/commit_fit_band.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROW + "\n" + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Plan Section 146.5: the user's choices for the curve fit over a band: Add to the list keeps each band's fit, the "
    "picked fit's band shaded on the magnitude, phase and group-delay plots, a switch for drawing a fit outside its "
    "band (dashed at first), From the view with Zoom to its band, and the dialog following a picked fit's entry to "
    "its measurement. The rule the user added: a measurement's fits are deleted with it. A fit's entry names its "
    "measurement by id; Delete of a measurement takes its fits' entries and its own fit in the same step, the note "
    "line naming them; a fit deleted alone leaves the rest; a deleted reference leaves the fits made relative to it; "
    "entries added before the change, which name their measurement by number only, are never deleted with one. "
    "Nothing built yet"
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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fit-band-choices-index-")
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
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
