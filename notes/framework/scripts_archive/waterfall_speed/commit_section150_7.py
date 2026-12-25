"""Plan Section 150.7 (case G, the picture at fewer pixels: what it saves and costs, and the ways to offer it, as
cases), committed through a private index: Section 150 of framework_plan.md replaced by section150.md beside this
script, this work's rows added to the waterfall rows of scripts_archive/README.md, the scripts and Figure 440 from
their working files; every committed blob checked, the shared index given the new blobs for these paths alone, and
the working plan and README written with the committed text where they held HEAD's. The identity is the repository's
own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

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
SCRIPTS = [AL + n for n in ("section150.md", "wf_resolution_bench.py", "fig_wf_resolution.py",
                            "commit_section150_7.py")]
FIGURES = ["notes/framework/figures/framework_wf_resolution.png"]
STATE = pathlib.Path(".git") / "section150_7_head"
LAST_ROW = "| `waterfall_speed/commit_section150_6.py` |"
ROWS = """| `waterfall_speed/wf_resolution_bench.py` | The 3D window's picture at a fraction q of the screen's resolution, tried in a headless Edge without changing the window's code (its geometry given the pixel ratio times q in the page): screenshots of the plot, and the times of three slices a message, a frame and the frame's copy of the picture, at a pixel ratio of 1 (q = 1, 0.6126, 0.5) and of 2 (q = 1, 0.5, and low-power drawing). Arguments: `--out`, `--rounds`, `--port`, `--cdp-port`. | Its printed lines and `wf_resolution_bench.json`, in Table 357; screenshots in `research_records/waterfall_speed/local/` |
| `waterfall_speed/fig_wf_resolution.py` | Figure 440, the same two regions of the window at a pixel ratio of 2 at full resolution, with low-power drawing and with the picture alone at one pixel per CSS pixel, from the screenshots of `wf_resolution_bench.py`. | `figures/framework_wf_resolution.png` |
| `waterfall_speed/commit_section150_7.py` | Section 150 with 150.7 and these rows, committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 150.7: case G, the 3D waterfall's picture at fewer pixels, as the user asked whether it could"
       " be a light default or an option. Low-power drawing (Settings, Display) is case G for every page already: "
       "every canvas at one pixel per CSS pixel, the compositor scaling it; at a pixel ratio of 2 it took the "
       "window from 613 to 143 ms of each second at the spectrogram's defaults, with softer lines and labels and "
       "half the slices' columns (Figure 440). The picture alone at fewer pixels, tried in the page without "
       "changing the window's code (wf_resolution_bench.py), costs more than it saves when drawn on the processor:"
       " the frame's copy, now scaling the picture up, took 19 ms against 2.1 for the copy of the same size, "
       "smoothing on or off, 837 against 613 ms of each second (Table 357). Cases for the user: as it is; a Full "
       "or Light list of the window's own, its default Full or Light at a pixel ratio of 2 or more; automatic by "
       "the window's own drawing time; the picture alone Light only with case A's layer. Section 150.6 notes a "
       "second run in which the one copy's saving at the larger picture lies within the spread between runs. "
       "Nothing in the code changed\n")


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
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    i = text.find("\n## 150. ")
    if i < 0:
        raise SystemExit("the plan has no Section 150")
    j = text.find("\n## ", i + 1)
    rest = "" if j < 0 else "\n" + text[j:].lstrip("\n")
    return text[:i + 1] + section + rest


def edit_readme(text):
    if "waterfall_speed/wf_resolution_bench.py" in text:
        raise SystemExit("the README already has these rows")
    i = text.find(LAST_ROW)
    if i < 0:
        raise SystemExit("the README's waterfall rows are not where they were")
    j = text.index("\n", i) + 1
    return text[:j] + ROWS + text[j:]


EDITS = {PLAN: edit_plan, README: edit_readme}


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
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish():
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in EDITS:  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == git("cat-file", "-p", f"{head}:{path}"):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
