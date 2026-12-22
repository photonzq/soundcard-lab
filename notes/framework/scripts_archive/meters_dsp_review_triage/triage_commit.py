"""The triage of meters_csv_and_dsp_review.md's claims (triage_section.md beside this script) appended to that note, and
its rows in scripts_archive/README.md, applied to the working files or committed through a private index: the note and
the README built from HEAD's text, the scripts from their working files with LF line ends, every committed blob checked
against its text, and the shared index given the new blobs for these paths alone. The identity is the repository's own
(git config).

  apply       appends the section to the working note (replacing a first listing of the claims, if one is there)
              and the rows to the working README
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
NOTE = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
TD = "notes/framework/scripts_archive/meters_dsp_review_triage/"
SCRIPTS = [TD + "triage_section.md", TD + "triage_commit.py"]
HEAD_LINE = "## Each claim of this note checked against the code"
ROWS = """
## The Meters CSV and DSP follow-up's claims checked (`meters_dsp_review_triage/`, meters_csv_and_dsp_review.md)

| Script | Purpose | Output |
|---|---|---|
| `meters_dsp_review_triage/triage_section.md` | The section appended to meters_csv_and_dsp_review.md: each of its 24 claims with a verdict from the code and an outcome, and four findings beside them. | Historical |
| `meters_dsp_review_triage/triage_commit.py` | That section and these rows applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("meters_csv_and_dsp_review.md: each of its 24 claims checked against the code, with a verdict and an outcome, "
       "and four findings beside them. The stale Meters log readout is real and wider than stated (any page, or the "
       "remote page made by one REST call and never removed, refreshes the results; Hold plots freezes them; blanks "
       "after a reconnect) and is the defect already recorded by reading in performance_review.md and plan 104.5; the "
       "DSP status is right in substance; wrong: the commit it follows (4e8eac1c is the zoom's answers) and savings "
       "that C15 and C16 measured as not helping; the load limit (C25) and the harmonic cap, per source not per frame, "
       "stay the user's decisions\n")
STATE = pathlib.Path(".git") / "meters_dsp_triage_head"


def section():
    return (HERE / "triage_section.md").read_text(encoding="utf-8").replace("\r\n", "\n")


def edit_note(text):
    at = text.find(HEAD_LINE)
    if at >= 0:  # a first listing of the claims, written before the verdicts
        text = text[:at]
    return text.rstrip("\n") + "\n\n" + section().rstrip("\n") + "\n"


def edit_readme(text):
    if "(`meters_dsp_review_triage/`" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply():
    for path, edit in ((NOTE, edit_note), (README, edit_readme)):
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in SCRIPTS}
    want[NOTE] = edit_note(head_text(NOTE)).encode("utf-8")
    want[README] = edit_readme(head_text(README)).encode("utf-8")
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "apply":
        apply()
    elif len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
