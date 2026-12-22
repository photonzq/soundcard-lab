"""Plan Section 132, the cases for a limit on the analysis load (C25), appended to framework_plan.md from section132.md
beside this script, with this work's rows in scripts_archive/README.md and the git-ignore line of
research_records/analysis_load/local/; applied to the working files or committed through a private index, the shared
files built from HEAD's text, the scripts and the figure from their working files, every committed blob checked, and
the shared index given the new blobs for these paths alone. The identity is the repository's own (git config).

  apply       edits the working plan, README and .gitignore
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
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/analysis_load/local/"
AL = "notes/framework/scripts_archive/analysis_load/"
SCRIPTS = [AL + n for n in ("load_cases.py", "fig_analysis_load.py", "section132.md", "commit_section132.py")]
FIGURE = "notes/framework/figures/framework_analysis_load.png"
ROWS = """
## The analysis load on the command thread and the cases for a limit (`analysis_load/`, plan Section 132)

| Script | Purpose | Output |
|---|---|---|
| `analysis_load/load_cases.py` | Eqs. 509 to 512 and Table 330: the spectrum's share of a core for eight channels at 192 kHz, the overlap's copy, at the hop each case allows, from the performance review's measured times. | `research_records/analysis_load/local/load_cases.txt` (git-ignored) |
| `analysis_load/fig_analysis_load.py` | Figure 396, the share of a core against the hop for three lengths. | `figures/framework_analysis_load.png` |
| `analysis_load/section132.md` | The text of plan Section 132 as inserted. | Historical |
| `analysis_load/commit_section132.py` | Section 132, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 132: C25, the analysis on the command thread with no limit on its load, set out for the user's "
       "choice. Eq. 509 gives the spectrum's share of a core and Eq. 510 the cost of a channel's segment with FFTW from "
       "the review's measured times; Table 330 and Figure 396: at the pages' highest overlap 13.7 to 30.4 % of a core "
       "for eight channels at 192 kHz (25 to 65 % with pocketfft), at the hop of one frame that the REST interface "
       "allows 4.4 to 49 cores and a copy of 50 GB/s (Eq. 511). The cases: a least hop in frames, in time, a refusal "
       "above a share of a core (Eq. 512), a time budget a pass, and a worker thread; nothing built\n")
STATE = pathlib.Path(".git") / "section132_head"


def edit_plan(text):
    if "\n## 132. " in text:
        raise SystemExit("the plan already has a Section 132")
    section = (HERE / "section132.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`analysis_load/`, plan Section 132)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, README: edit_readme, IGNORE: edit_ignore}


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
