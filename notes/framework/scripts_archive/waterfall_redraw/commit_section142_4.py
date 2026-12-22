"""Plan Section 142.4 as built (cases B and C of Section 142.3: the 3D waterfall's picture under the left and lower
margins, and a drop of slices that could still show reported), with the code (frontend/web/waterfall.js and wf3d.js),
its check (frontend/checks/waterfall_page_check.js), interfaces.md Section 35.4 and this work's rows in
scripts_archive/README.md. Plan, interfaces and README are built from HEAD's text with these edits alone; the code,
the check and the scripts are taken from their working files, whose changes from HEAD are this work's alone. Applied to
the working files, or committed through a private index, every committed blob checked, and the shared index given the
new blobs for these paths alone. The identity is the repository's own (git config).

  apply       edits the working plan, interfaces and README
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
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"
AL = "notes/framework/scripts_archive/waterfall_redraw/"
FILES = ["frontend/web/waterfall.js", "frontend/web/wf3d.js", "frontend/checks/waterfall_page_check.js",
         AL + "section142_4.md", AL + "commit_section142_4.py"]
ROWS_AFTER = "| `waterfall_redraw/commit_section142_3.py` |"
ROWS = (
    "| `waterfall_redraw/section142_4.md` | The text of plan Section 142.4 as inserted: cases B and C as built. "
    "| Historical |\n"
    "| `waterfall_redraw/commit_section142_4.py` | Section 142.4, the code (`waterfall.js`, `wf3d.js`), "
    "`waterfall_page_check.js`, interfaces.md Section 35.4 and these rows, applied to the working files or committed "
    "through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's "
    "root. | Historical |\n"
)
IFACE_EDITS = [
    ("panel's message line (`wf-range-msg`) says so. Clear (`wf-clear`) empties the stack, which starts again from the "
     "next\nrow.\n",
     "panel's message line (`wf-range-msg`) says so. Clear (`wf-clear`) empties the stack, which starts again from the "
     "next\nrow, and the side panel's report of a drop (below).\n"),
    ("spectrum window, Section 40.5): the picture is a transparent canvas of $W \\times H$; a new slice makes\n"
     "every slice one slice older, copies the picture one step toward the front, $(-\\Delta x, \\Delta y)$, into a second\n",
     "spectrum window, Section 40.5): the picture is a transparent canvas of $(W + L) \\times (H + B)$ device pixels, "
     "the plot\narea and the margins left of it and below it, $L$ and $B$ being the margins' 64 and 30 CSS px in device "
     "pixels\nand the plot area lying at $x = L$ in it; the labels and the frame are drawn over it (plan Section 142.4; "
     "the\nzoom spectrum window's picture is its plot area). A new slice makes every slice one slice older, copies the "
     "picture\none step toward the front, $(-\\Delta x, \\Delta y)$, into a second\n"),
    ("them, as many places as still show by the plan's Eq. (369) (`spill`), and a repaint draws them where the shift has "
     "them\n(plan Section 80.8). Every slice is drawn again, back to front with `source-over`, after a change of the "
     "settings, of the\n",
     "them, as many places as still show by the plan's Eq. (369) (`spill`) with $h_s + w + B$ in place of $h_s + w$ and"
     "\n$M_w + L$ in place of $M_w$, so that a slice is dropped only once its whole render has passed the margins' "
     "outer\nedges, and a repaint draws them where the shift has them (plan Sections 80.8 and 142.4). Every slice is "
     "drawn again,\nback to front with `source-over`, after a change of the settings, of the\n"),
    ("whole line in its tooltip), and the rows' input, FFT length and window; and one message line, about the main page."
     "\n",
     "whole line in its tooltip), and the rows' input, FFT length and window; and one message line (`wf-message`, two\n"
     "lines, the whole text in its tooltip): about the main page, or otherwise the last drop of slices that could still "
     "show\nother than by the drain, Clear or a setting of the window (plan Section 142.4), with the time of day, the "
     "count\nand the cause (the slices kept fell with the plot's size; the stack rebuilt from the main page's rows that "
     "the\nwindow asked for when it opened; rows of other settings, naming what changed), also written once to the "
     "browser's\nconsole after \"3D waterfall: \", and kept until the next such drop or Clear.\n"),
]
MSG = ("3D waterfall: the picture covers the left and lower margins under the labels and the frame, so that a slice "
       "past the front sinks on under them and is dropped only once its whole render has passed their outer edges "
       "(Eq. 369 with B and L added: 84 places at the defaults instead of 77). Slices dropped while they could still "
       "show, other than by the drain, Clear or the window's own settings, are reported in the console and on the "
       "side panel's message line with the time, the count and the cause: a count kept that fell with the plot's "
       "size, the answer to the window's opening request, or rows of other settings. Cases B and C of plan Section "
       "142.3, as the user chose; plan 142.4, interfaces.md 35.4. Checks: waterfall_page_check 134, "
       "zoomspectrum_page_check 117, fra_page_check 373, replies_check 57; the render check in a browser not run "
       "while the program is in use\n")
STATE = pathlib.Path(".git") / "section142_4_head"


def edit_plan(text):
    if "\n### 142.4 " in text:
        raise SystemExit("the plan already has a Section 142.4")
    start = text.find("\n### 142.3 ")
    if start < 0:
        raise SystemExit("the plan has no Section 142.3")
    nxt = text.find("\n## ", start + 1)
    section = (HERE / "section142_4.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    if nxt < 0:
        return text.rstrip("\n") + "\n\n" + section + "\n"
    head, tail = text[:nxt].rstrip("\n"), text[nxt:].lstrip("\n")
    return head + "\n\n" + section + "\n\n" + tail


def edit_iface(text):
    for old, new in IFACE_EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"interfaces.md holds {text.count(old)} copies of: {old[:60]!r}")
        text = text.replace(old, new)
    return text


def edit_readme(text):
    if "`waterfall_redraw/section142_4.md`" in text:
        raise SystemExit("the README already has these rows")
    at = text.find(ROWS_AFTER)
    if at < 0:
        raise SystemExit("the README has no row of commit_section142_3.py")
    end = text.index("\n", at) + 1
    return text[:end] + ROWS + text[end:]


EDITS = {PLAN: edit_plan, IFACE: edit_iface, README: edit_readme}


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
    for path in FILES:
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
