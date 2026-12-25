"""The 3D waterfall's plot box crops the picture (plan Section 142.5), in three commits on main through a private index:
the crop with Wf3d.shown taking the box and the page check, then the render check's count after the main page's rows
taken as a range, then the notes (Section 142.5 inserted before Section 143, Section 150 replaced by section150.md,
this work's rows in scripts_archive/README.md). Each commit's files come from HEAD's text or the working files, line
ends as LF; every committed blob is checked, the shared index gets the new blobs for these paths alone, and the
working plan and README take the committed text where they held HEAD's. The identity is the repository's own.

  prepare     writes the three trees on HEAD and prints each with the diff's files
  finish      commits them on the HEAD they were built from and moves main only from that HEAD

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
AL = "notes/framework/scripts_archive/waterfall_speed/"
CODE1 = ["frontend/web/wf3d.js", "frontend/web/waterfall.js", "frontend/checks/waterfall_page_check.js"]
CODE2 = ["frontend/checks/waterfall_render_check.py"]
SCRIPTS = [AL + n for n in ("section142_5.md", "section150.md", "commit_section142_5.py")]
STATE = pathlib.Path(".git") / "section142_5_head"
LAST_ROW = "| `waterfall_speed/commit_section150_7.py` |"
ROWS = """| `waterfall_speed/section142_5.md` | The text of plan Section 142.5 as inserted: the plot box crops the 3D waterfall's picture, which still reaches under the margins. | Historical |
| `waterfall_speed/commit_section142_5.py` | The crop, the render check's count after the main page's rows and Section 142.5 in three commits through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG1 = ("3D waterfall: the plot box crops the picture, as the user decided (plan Section 142.5). draw copies only"
        " the plot area's part of the picture, W by H from (L, 0), into the plot area, so that nothing of the "
        "chart is drawn in the margins; the picture still reaches under the left and lower margins and Wf3d.spill"
        " keeps the places past the front through them, so the slices sink out behind the box's edges. "
        "Wf3d.shown, against which drops of slices that could still show are reported, takes the box alone. "
        "waterfall_page_check (143 checks): the copy's source and place, shown with the box's bounds, a taller "
        "plot that drops slices past the box unreported, and a low plot whose return reports the 18 that could "
        "show\n")
MSG2 = ("waterfall_render_check: the window opened from the main page holds 60 to 72 slices after the 72 rows. "
        "The window asks for the main page's kept rows when it opens and again with each hello, once a second, "
        "until the main page has rows, and the answer rebuilds the stack from at most 60 of them, so the count "
        "depends on where that hello falls among the rows; the check asked for exactly 60 and failed twice on a "
        "busy computer, with 64 and 72\n")
MSG3 = ("Plan Section 142.5: the 3D waterfall's plot box crops the picture, as the user decided, overriding the "
        "look of Section 142.4's case B; the picture keeps the margins' pixels (11 % more at the render check's "
        "window) so that the slices sink out behind the box's edges, and a slice that could still show is one in "
        "the box. The checks and the render check's count after the main page's rows. Section 150.1 names the "
        "crop\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_plan(text):
    if "\n### 142.5 " in text:
        raise SystemExit("the plan already has a Section 142.5")
    sub = (HERE / "section142_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    k = text.find("\n## 143. ")
    if k < 0:
        raise SystemExit("the plan has no Section 143")
    text = text[:k].rstrip("\n") + "\n\n" + sub + "\n" + text[k + 1:]
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    i = text.find("\n## 150. ")
    j = text.find("\n## ", i + 1)
    rest = "" if j < 0 else "\n" + text[j:].lstrip("\n")
    return text[:i + 1] + section + rest


def edit_readme(text):
    if "waterfall_speed/section142_5.md" in text:
        raise SystemExit("the README already has these rows")
    i = text.find(LAST_ROW)
    if i < 0:
        raise SystemExit("the README's waterfall rows are not where they were")
    j = text.index("\n", i) + 1
    return text[:j] + ROWS + text[j:]


EDITS = {PLAN: edit_plan, README: edit_readme}


def sets(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    one = {p: lf(pathlib.Path(p).read_bytes()) for p in CODE1}
    two = {p: lf(pathlib.Path(p).read_bytes()) for p in CODE2}
    three = {p: edit(head_text(p)).encode("utf-8") for p, edit in EDITS.items()}
    for p in SCRIPTS:
        three[p] = lf(pathlib.Path(p).read_bytes())
    return [one, two, three]


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def tree_on(base, files):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", base, env=env)
        for path, data in files.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        return git("write-tree", env=env).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    base, out = head, []
    for files in sets(head):
        base = tree_on(base, files)
        out.append(base)
    STATE.write_text(head + "\n" + "\n".join(out) + "\n")
    prev = head
    for k, t in enumerate(out, 1):
        print(f"tree {k} {t}")
        print(git("diff-tree", "-r", "--stat=150", prev, t).decode())
        prev = t


def finish():
    head, *ts = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    all_sets = sets(head)
    parent = head
    for t, msg, files in zip(ts, (MSG1, MSG2, MSG3), all_sets):
        c = git("commit-tree", t, "-p", parent, "-F", "-", data=msg.encode()).decode().strip()
        for path, data in files.items():
            if git("cat-file", "-p", f"{c}:{path}") != data:
                raise SystemExit(f"committed blob of {path} differs from its text")
        print("commit", c[:8])
        parent = c
    git("update-ref", "refs/heads/main", parent, head)
    final = {}
    for files in all_sets:
        final.update(files)
    for path, data in final.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in EDITS:  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == git("cat-file", "-p", f"{head}:{path}"):
            p.write_bytes(final[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else final[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
