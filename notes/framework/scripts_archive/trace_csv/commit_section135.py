"""Plan Section 135, the trace CSVs that give old results while no page is open and the cases for a fix, appended to
framework_plan.md from section135.md beside this script, with this work's rows in scripts_archive/README.md and the
git-ignore line of research_records/trace_csv/local/; applied to the working files or committed through a private
index, the shared files built from HEAD's text, the scripts and the figure from their working files, every committed
blob checked, and the shared index given the new blobs for these paths alone. The identity is the repository's own
(git config).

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
IGNORE_LINE = "notes/framework/research_records/trace_csv/local/"
AL = "notes/framework/scripts_archive/trace_csv/"
SCRIPTS = [AL + n for n in ("fig_trace_csv_flow.py", "section135.md", "commit_section135.py")]
FIGURE = "notes/framework/figures/framework_trace_csv_flow.png"
ROWS = """
## The trace CSVs' old results with no page open and the cases for a fix (`trace_csv/`, plan Section 135)

| Script | Purpose | Output |
|---|---|---|
| `trace_csv/fig_trace_csv_flow.py` | Figure 403, the trace CSVs and the copies they read as the code stands, with `flow_style.py`. | `figures/framework_trace_csv_flow.png` |
| `trace_csv/section135.md` | The text of plan Section 135 as inserted. | Historical |
| `trace_csv/commit_section135.py` | Section 135, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 135: the trace CSVs scope, spectrum, correlation and measurements read the pages' copies, which "
       "the gateway keeps current only while plots run and a page or the REST page is open, so a program with no page "
       "open gets what the last page left; Table 335 gives what each route returns in each situation, Figure 403 the "
       "paths. The cases: the newest while no page keeps the copies current with the held traces under Hold plots, "
       "always the newest with the pages asking for what they show, or a trace request making the REST page. Nothing "
       "built\n")
STATE = pathlib.Path(".git") / "section135_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 135. " in text:
        raise SystemExit("the plan already has a Section 135")
    section = (HERE / "section135.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`trace_csv/`, plan Section 135)" in text:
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
