"""Plan Section 157, the 3D waterfall's processor time with the graphics processor allowed and without, committed
through a private index: section157.md appended after Section 156 (refused while Section 156 is not on main, or while
a section follows it), Section 150 replaced by section150.md (its pointer to Section 157), this work's rows added to
the waterfall rows of scripts_archive/README.md, the scripts and Figure 469 from their working files; every committed
blob checked, the shared index given the new blobs for these paths alone, and the working plan and README written with
the committed text where they held HEAD's. The identity is the repository's own.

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
SCRIPTS = [AL + n for n in ("wf_gpu_cost.py", "fig_wf_gpu_cost.py", "section157.md", "section150.md",
                            "commit_section157.py")]
FIGURES = ["notes/framework/figures/framework_wf_gpu_cost.png"]
STATE = pathlib.Path(".git") / "section157_head"
LAST_ROW = "| `waterfall_speed/commit_section150_text.py` |"
ROWS = """| `waterfall_speed/wf_gpu_cost.py` | The 3D window's processor time in a headless Edge with the drawing on the processor and with the graphics processor allowed, by Section 153.1's method: the window streams at the spectrogram's defaults (30 messages, 93.75 rows a second) and psutil sums Edge's processes by kind over 10 s, three rounds, for three windows; Edge's feature status from SystemInfo. Arguments: `--seconds`, `--rounds`, `--json`. | Its printed lines and `wf_gpu_cost.json`, in Table 376 |
| `waterfall_speed/fig_wf_gpu_cost.py` | Figure 469, the processor time by process for each window of Table 376, on the processor and with the graphics processor, from `wf_gpu_cost.json`. | `figures/framework_wf_gpu_cost.png` |
| `waterfall_speed/section157.md` | The text of plan Section 157 as appended. | Historical |
| `waterfall_speed/commit_section157.py` | Section 157 appended after Section 156, Section 150's pointer and these rows, committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 157: the 3D waterfall with the graphics processor allowed, as the user asked to measure it. In a "
       "headless Edge on this PC (Intel Iris Xe), the window streaming at the spectrogram's defaults, Section 153.1's "
       "method (wf_gpu_cost.py): the renderers, which hold the page, keep 9.3 to 11.7 % of a core whatever the window "
       "against 33.2 to 75.4 % with the drawing on the processor; what grows with the picture moves to the GPU process "
       "(14.3 to 56.4 %); all of Edge takes 0.58 to 0.69 of what it took; every case kept about 31 frames and 94.8 "
       "slices a second (Table 376, Figure 469). What it means for cases A to D and G; Section 150.5 points to it. "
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
    if "\n## 157. " in text:
        raise SystemExit("the plan already has a Section 157")
    k = text.find("\n## 156. ")
    if k < 0:
        raise SystemExit("Section 156 is not on main yet: wait for it, so that 157 follows it")
    if text.find("\n## ", k + 1) >= 0:
        raise SystemExit("a section follows Section 156: look where 157 belongs before appending")
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    i = text.find("\n## 150. ")
    j = text.find("\n## ", i + 1)
    text = text[:i + 1] + section + "\n" + text[j:].lstrip("\n")
    sub = (HERE / "section157.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "waterfall_speed/wf_gpu_cost.py" in text:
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
