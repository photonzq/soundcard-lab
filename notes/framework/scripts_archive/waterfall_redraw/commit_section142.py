"""Plan Section 142, the 3D waterfall's pile at the bottom left lost during a run, as reading the code finds it,
appended to framework_plan.md from section142.md beside this script, with this work's rows in scripts_archive/README.md;
applied to the working files or committed through a private index, the shared files built from HEAD's text, the scripts
from their working files, every committed blob checked, and the shared index given the new blobs for these paths alone.
The identity is the repository's own (git config).

  apply       edits the working plan and README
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
AL = "notes/framework/scripts_archive/waterfall_redraw/"
SCRIPTS = [AL + n for n in ("waterfall_long_run.py", "section142.md", "commit_section142.py")]
ROWS = """
## The 3D waterfall's pile lost during a run, as the code reads (`waterfall_redraw/`, plan Section 142)

| Script | Purpose | Output |
|---|---|---|
| `waterfall_redraw/waterfall_long_run.py` | The 3D waterfall window over a long run in a headless Edge, with waterfall_render_check.py's server and rows: every repaint counted with its reason, the shifted picture against a full repaint every 70 rows, the repaint 1 s after the rows stop, rows in fours. Started once and stopped at the user's word, the program being in use; no result. Run from the repository's root. | None |
| `waterfall_redraw/section142.md` | The text of plan Section 142 as inserted. | Historical |
| `waterfall_redraw/commit_section142.py` | Section 142 and these rows applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 142: the 3D waterfall's pile at the bottom left lost during a run, as reading the code finds it "
       "(the program in use, nothing run): in a steady run every repaint draws the slices the shift shows; the pile "
       "goes when the plot is smaller for a while (the count kept follows the plot's size at each new slice), when the "
       "stack is rebuilt from the main page's rows, or when rows of other settings come. The moment of the loss, from "
       "the user, decides which\n")
STATE = pathlib.Path(".git") / "section142_head"


def edit_plan(text):
    if "\n## 142. " in text:
        raise SystemExit("the plan already has a Section 142")
    section = (HERE / "section142.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`waterfall_redraw/`, plan Section 142)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


EDITS = {PLAN: edit_plan, README: edit_readme}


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
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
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
