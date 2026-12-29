"""The commit of the evaluation of a third two-input estimate for the stepped sine, the ratio of the two inputs'
demodulated amplitudes (the user: "let's evaluate adding the double demodulation estimator to the code, which seem
straightforward to me but maybe i overlook"): the text of plan Section 175 as a draft (section175.md, inserted into the
plan once Section 174, claimed by another session, has landed), the seven flow diagrams (Figures 501 to 507, as bytes),
their script and the one-off edit of it, the git-ignore line for their PDFs, this script and the rows.

Through a temporary index: .gitignore is committed as HEAD's version with this work's line alone (the hunks between
HEAD's version and the working file whose text holds the marker; any other hunk is left out and listed); the new text
files as they are; the figures as their bytes; the archive's index as HEAD's version with this work's section appended,
and the working index gets the same section afterwards. main moves only if no other commit came first.

Run from the repository's root, first with --dry-run:
    python notes/framework/scripts_archive/ratio_estimator/commit_section175_draft.py [--dry-run]
"""
import difflib
import os
import subprocess
import sys
import tempfile

EDITED = {".gitignore": ["ratio_estimator"]}
FOLDER = "notes/framework/scripts_archive/ratio_estimator/"
NEW_TEXT = [FOLDER + name for name in ("section175.md", "fig_ratio_designs.py", "edit_arrow_fractions.py",
                                       "commit_section175_draft.py")]
NEW_BINARY = [f"notes/framework/figures/framework_ratio_{name}.png" for name in
              ("segments", "whole", "existing", "gateway", "third", "setting", "replace")]
INDEX = "notes/framework/scripts_archive/README.md"
SECTION = (
    "\n## A third two-input estimate, the ratio of the demodulated amplitudes (`ratio_estimator/`, plan Section "
    "175)\n\n"
    "| Script | What it does | Output |\n"
    "|---|---|---|\n"
    "| `ratio_estimator/section175.md` | The text of plan Section 175, the evaluation of adding $H_\\mathrm{r}$, the "
    "ratio of the two inputs' demodulated amplitudes, to the stepped sine: what it gains (Eqs. 572 to 574), what "
    "the engine computes today, four ways to compute it and three to show it (Tables 401 and 402, Figures 500 to "
    "507), what it touches and the user's choices; to be inserted into the plan after Section 174. | Draft |\n"
    "| `ratio_estimator/fig_ratio_designs.py` | Figures 501 to 507, a flow diagram for each design of Section 175 "
    "(flow_style.py, its layout check passing). The PNGs to `figures/`, the PDFs to the git-ignored "
    "`research_records/ratio_estimator/local/`. Arguments: figure names, or none for all. | `framework_ratio_*` |\n"
    "| `ratio_estimator/edit_arrow_fractions.py` | A one-off edit of `fig_ratio_designs.py`, first run inline: the "
    "legend rows per diagram and the exact side fractions that make the arrows from two-row blocks run straight. "
    "| Historical |\n"
    "| `ratio_estimator/commit_section175_draft.py` | The commit: the draft of Section 175, its figures (as bytes) "
    "and scripts, the git-ignore line and these rows, through a temporary index. | Historical |\n"
)
MESSAGE = (
    "Plan Section 175 drafted (inserted after Section 174 lands): a third two-input estimate for the stepped sine, "
    "the two inputs demodulated and divided, evaluated as the user asked: the same scatter as H1 and H2, a bias that "
    "falls as exp(-M S) (Eqs. 572-574); the engine already demodulates both inputs against one oscillator; four ways "
    "to compute it and three to show it (Tables 401-402, Figures 500-507, a checked flow diagram each); what it "
    "touches (results layout version 17, kFraRows 15, gateway, page, exports, checks, notes) and the choices for the "
    "user"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.decode("utf-8").replace("\r\n", "\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def with_my_hunks(path, head_text, work_text, markers, dry):
    a = head_text.splitlines(keepends=True)
    b = work_text.splitlines(keepends=True)
    out, taken, left = [], 0, 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend(a[i1:i2])
            continue
        old, new = "".join(a[i1:i2]), "".join(b[j1:j2])
        mine = any(m in new or m in old for m in markers)
        out.extend(b[j1:j2] if mine else a[i1:i2])
        taken, left = taken + mine, left + (not mine)
        if dry or not mine:
            print(f"--- {path}, lines {i1 + 1}-{i2} of HEAD -> {j1 + 1}-{j2}: {'TAKEN' if mine else 'LEFT OUT'}")
            for line in a[i1:i2]:
                print("  - " + line.rstrip("\n")[:150])
            for line in b[j1:j2]:
                print("  + " + line.rstrip("\n")[:150])
    print(f"{path}: {taken} hunk(s) taken, {left} left out")
    return "".join(out), taken


def edit_index(text):
    if "`ratio_estimator/commit_section175_draft.py`" not in text:
        text = text.rstrip("\n") + "\n" + SECTION
    return text


def main():
    dry = "--dry-run" in sys.argv
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    for path in NEW_TEXT + NEW_BINARY:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {}
    for path, markers in EDITED.items():
        text, taken = with_my_hunks(path, git("show", f"{head}:{path}").decode("utf-8"), text_of(path), markers, dry)
        assert taken > 0, f"{path}: no hunk of this work found"
        meant[path] = text.encode("utf-8")
    for path in NEW_TEXT:
        meant[path] = text_of(path).encode("utf-8")
    for path in NEW_BINARY:
        data = open(path, "rb").read()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: not a PNG"
        meant[path] = data
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    if dry:
        print(f"dry run: {len(meant)} paths would be committed on {head[:8]}")
        return
    fd, index = tempfile.mkstemp(prefix="section175-index-")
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
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        working = open(path, "rb").read()
        if path not in NEW_BINARY:
            working = working.replace(b"\r\n", b"\n")
        print(f"{path}: the working file equals the committed version: {working == meant[path]}")


if __name__ == "__main__":
    main()
