"""Plan Section 134, the triggered spectrum's repeated publication and the live reader's unreported lost frames with
the cases for a fix, appended to framework_plan.md from section134.md beside this script, with rows 25 and 27 of
meters_csv_and_dsp_review.md pointing to it, this work's rows in scripts_archive/README.md and the git-ignore line of
research_records/live_analysis_gaps/local/; applied to the working files or committed through a private index, the
shared files built from HEAD's text, the scripts and the figure from their working files, every committed blob
checked, and the shared index given the new blobs for these paths alone. The identity is the repository's own (git
config).

  apply       edits the working plan, review, README and .gitignore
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
PLAN = "notes/framework/framework_plan.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/live_analysis_gaps/local/"
AL = "notes/framework/scripts_archive/live_analysis_gaps/"
SCRIPTS = [AL + n for n in ("fig_live_gaps_flow.py", "section134.md", "commit_section134.py")]
FIGURE = "notes/framework/figures/framework_live_gaps_flow.png"
ROWS = """
## The triggered spectrum's repeats, the analysis's lost frames and the cases (`live_analysis_gaps/`, plan Section 134)

| Script | Purpose | Output |
|---|---|---|
| `live_analysis_gaps/fig_live_gaps_flow.py` | Figure 401, the engine's live analysis as the code stands with its two gaps, with `flow_style.py`. | `figures/framework_live_gaps_flow.png` |
| `live_analysis_gaps/section134.md` | The text of plan Section 134 as inserted. | Historical |
| `live_analysis_gaps/commit_section134.py` | Section 134, the review's rows 25 and 27, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 134: the triggered spectrum is published again at every trigger once its average is complete or "
       "held, and the frames the engine's live reader loses are counted but reported nowhere; both confirmed by "
       "reading and set out for the user's choice. Table 333 compares the two publication paths; Eq. 516 and 517 "
       "bound the gateway's repeated readout work (3.4 % of its thread at eight channels and 192 kHz); Eq. 518 gives "
       "the lag of 10.91 s at which the analysis starts to lose frames; Figure 401 shows both gaps. The cases: "
       "publish on a change, the untriggered rule, skip repeats in the gateway; a console line, the count on the "
       "pages, both; and a console line for the lag. Nothing built; meters_csv_and_dsp_review.md's rows 25 and 27 "
       "point to the section\n")
STATE = pathlib.Path(".git") / "section134_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 134. " in text:
        raise SystemExit("the plan already has a Section 134")
    section = (HERE / "section134.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_review(text):
    text = swap(text, "the values are right, the work is wasted | For the user's list |",
                "the values are right, the work is wasted | Confirmed by reading; the cases are in plan Section 134 "
                "for the user's choice |")
    return swap(text, "frames lost by the analysis show only as breaks | For the user's list |",
                "frames lost by the analysis show only as breaks | Confirmed by reading; the cases are in plan Section "
                "134 for the user's choice |")


def edit_readme(text):
    if "(`live_analysis_gaps/`, plan Section 134)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, REVIEW: edit_review, README: edit_readme, IGNORE: edit_ignore}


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
    for path, edit in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    want[FIGURE] = pathlib.Path(FIGURE).read_bytes()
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
