"""Plan Section 136, the Meters log after a write error and in physical units and the cases for a fix, appended to
framework_plan.md from section136.md beside this script, with this work's rows in scripts_archive/README.md and the
git-ignore line of research_records/meters_log_error/local/; applied to the working files or committed through a private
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
IGNORE_LINE = "notes/framework/research_records/meters_log_error/local/"
AL = "notes/framework/scripts_archive/meters_log_error/"
SCRIPTS = [AL + n for n in ("fig_log_error_flow.py", "fig_log_calibration_flow.py", "section136.md",
                            "commit_section136.py")]
FIGURES = ["notes/framework/figures/framework_log_error_flow.png",
           "notes/framework/figures/framework_log_calibration_flow.png"]
ROWS = """
## The Meters log after a write error and in physical units, and the cases for a fix (`meters_log_error/`, plan Section 136)

| Script | Purpose | Output |
|---|---|---|
| `meters_log_error/fig_log_error_flow.py` | Figure 405, the Meters log at a write error as the code stands, with `flow_style.py`. | `figures/framework_log_error_flow.png` |
| `meters_log_error/fig_log_calibration_flow.py` | Figure 406, the log's export in physical units as the code stands, with `flow_style.py`. | `figures/framework_log_calibration_flow.png` |
| `meters_log_error/section136.md` | The text of plan Section 136 as inserted. | Historical |
| `meters_log_error/commit_section136.py` | Section 136, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 136: after a write error the Meters log's history on disk can be neither saved (the export is "
       "refused, Save CSV writes the page's hour) nor kept going (Clear or another folder deletes it), and in "
       "physical units Save CSV converts the whole history with the calibration in force at export (Figures 405 and "
       "406). The cases: the history saved after an error, with or without the page's hour as a second link; logging "
       "stopped or tried again once a minute; the calibration recorded with the log, only the present calibration's "
       "rows converted, or said in the file. Nothing built\n")
STATE = pathlib.Path(".git") / "section136_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "\n## 136. " in text:
        raise SystemExit("the plan already has a Section 136")
    section = (HERE / "section136.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`meters_log_error/`, plan Section 136)" in text:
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
    for path in FIGURES:
        want[path] = pathlib.Path(path).read_bytes()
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
