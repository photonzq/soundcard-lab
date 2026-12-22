"""Plan Section 142.3, a slice of the 3D waterfall dropped only once its whole render has left the plot box, and the
cases, inserted at the end of Section 142 of framework_plan.md from section142_3.md beside this script, with Figures
414 to 417, this work's rows in scripts_archive/README.md and the PDFs' folder in .gitignore; committed through a
private index, the shared files built from HEAD's text, the scripts and figures from their working files, every
committed blob checked, and the shared index given the new blobs for these paths alone. The identity is the
repository's own (git config).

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
AL = "notes/framework/scripts_archive/waterfall_redraw/"
SCRIPTS = [AL + n for n in ("fig_waterfall_drain.py", "section142_3.md", "commit_section142_3.py")]
FIGURES = ["notes/framework/figures/framework_waterfall_drain_" + n + ".png"
           for n in ("edges", "now", "margins", "check")]
LOCAL_LINE = "notes/framework/research_records/waterfall_redraw/local/"
ROWS_AFTER = "| `waterfall_redraw/commit_section142.py` |"
ROWS = (
    "| `waterfall_redraw/fig_waterfall_drain.py` | Plan Section 142.3: the geometry of `Wf3d.geometry` and "
    "`Wf3d.spill` for the window's default settings on a 1200 by 600 px canvas, the places kept now and with the "
    "picture under the left and lower margins, and Eq. 522's slices and pixels a draw; Figure 414 (the stack, the pile "
    "and the edges past which a slice is dropped, drawn as the window draws them with a toy geometry) and Figures 415 "
    "to 417 (cases A, B and C), with `flow_style.py`'s layout check. | `../figures/framework_waterfall_drain_*.png`; "
    "the PDFs and `drain_numbers.txt` in `../research_records/waterfall_redraw/local/` (git-ignored) |\n"
    "| `waterfall_redraw/section142_3.md` | The text of plan Section 142.3 as inserted. | Historical |\n"
    "| `waterfall_redraw/commit_section142_3.py` | Section 142.3, its figures, these rows and the PDFs' folder in "
    "`.gitignore` applied to the working files, or committed through a private index from HEAD's text. Arguments: "
    "`apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |\n"
)
MSG = ("Plan Section 142.3: a slice of the 3D waterfall is dropped only once its whole render has left the plot box, "
       "the rule the user proposed, as the code already has it: Eq. 369 keeps the places past the front up to one past "
       "the last that can show, the line's half width included (77 against 76 with the default settings on a 1200 by "
       "600 px canvas). The slices that seem dropped at the bottom left are the pile moved several steps a draw: the "
       "window draws once a batch of rows, s = r/(e f) slices (Eq. 522), 3.3 slices or 13.3 px a draw at 100 rows and "
       "30 batches a second, so a low slice sinks out between two draws. The cases for the user, nothing built: A as "
       "now; B the picture under the left and lower margins (7 places more, the slices behind the labels); C a drop "
       "of slices that could still show reported with its count, cause and time. Figures 414 to 417\n")
STATE = pathlib.Path(".git") / "section142_3_head"


def edit_plan(text):
    if "\n### 142.3 " in text:
        raise SystemExit("the plan already has a Section 142.3")
    for taken in ("\\tag{522}", "![Figure 414]", "![Figure 415]", "![Figure 416]", "![Figure 417]"):
        if taken in text:
            raise SystemExit(f"the plan already holds {taken}: renumber first")
    start = text.find("\n## 142. ")
    if start < 0:
        raise SystemExit("the plan has no Section 142")
    nxt = text.find("\n## ", start + 1)
    section = (HERE / "section142_3.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    if nxt < 0:
        return text.rstrip("\n") + "\n\n" + section + "\n"
    head, tail = text[:nxt].rstrip("\n"), text[nxt:].lstrip("\n")
    return head + "\n\n" + section + "\n\n" + tail


def edit_readme(text):
    if "`waterfall_redraw/fig_waterfall_drain.py`" in text:
        raise SystemExit("the README already has these rows")
    at = text.find(ROWS_AFTER)
    if at < 0:
        raise SystemExit("the README has no row of commit_section142.py")
    end = text.index("\n", at) + 1
    return text[:end] + ROWS + text[end:]


def edit_ignore(text):
    if LOCAL_LINE in text.split("\n"):
        return text
    return text.rstrip("\n") + "\n" + LOCAL_LINE + "\n"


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


def png(path):
    b = pathlib.Path(path).read_bytes()
    if not (b.startswith(b"\x89PNG\r\n\x1a\n") and b.endswith(b"IEND\xaeB`\x82")):
        raise SystemExit(f"{path} is not a whole PNG")
    return b


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = png(path)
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
