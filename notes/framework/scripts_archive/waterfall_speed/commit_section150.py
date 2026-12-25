"""Plan Section 150, the 3D waterfall window's drawing cost and the ways to cut it, as cases, appended to
framework_plan.md from section150.md beside this script, with this work's rows in scripts_archive/README.md and the
git-ignore line of research_records/waterfall_speed/local/; applied to the working files or committed through a private
index, the shared files built from HEAD's text, the scripts and the figures from their working files, every committed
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
IGNORE_LINE = "notes/framework/research_records/waterfall_speed/local/"
AL = "notes/framework/scripts_archive/waterfall_speed/"
SCRIPTS = [AL + n for n in ("fig_wf_passes_flow.py", "wf_cost_model.py", "fig_wf_cost.py", "section150.md",
                             "commit_section150.py")]
FIGURES = ["notes/framework/figures/framework_wf_passes_flow.png", "notes/framework/figures/framework_wf_cost.png"]
ROWS = """
## The 3D waterfall's drawing cost and the ways to cut it (`waterfall_speed/`, plan Section 150)

| Script | Purpose | Output |
|---|---|---|
| `waterfall_speed/fig_wf_passes_flow.py` | Figure 438, what one new slice of the 3D waterfall window and the frame after it do, the passes over the whole picture marked, with `flow_style.py`. | `figures/framework_wf_passes_flow.png` |
| `waterfall_speed/wf_cost_model.py` | Eqs. 536 and 537, the window's drawing time on the main thread, with the coefficients per pixel and per column taken from the four runs of Table 181; prints the coefficients and the rows of Tables 354 and 355. Imported by `fig_wf_cost.py`. | Its printed lines, in Section 150.1 and Tables 354 and 355 |
| `waterfall_speed/fig_wf_cost.py` | Figure 439, the main thread's drawing time against the picture's size for Table 181's rate and the spectrogram's defaults, with cases A and F dashed. | `figures/framework_wf_cost.png` |
| `waterfall_speed/section150.md` | The text of plan Section 150 as inserted. | Historical |
| `waterfall_speed/commit_section150.py` | Section 150, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 150: the 3D waterfall window's drawing, read from the code, passes over a picture-sized "
       "canvas about five times for each slice and its frame (the shift's clear and copy, the frame's two fills "
       "and the picture's copy), plus the commit and the compositing (Figure 438). With the coefficients of Table "
       "181's four runs, Eq. 536 gives the main thread's time: at the spectrogram's defaults (2048 points, 75 % "
       "overlap, 93.75 rows and 30 messages a second at 48 kHz) 131 to 261 ms of each second at the render check's"
       " picture, 431 to 877 for a window maximised on a 2560 by 1440 screen and 932 to 1911 on a 3840 by 2160 "
       "screen at 150 % (Table 354, Figure 439), drawing on the processor. The window shares the main page's "
       "thread (HTML Standard's agent clusters; Chromium's process model). The cases (Table 355, Eq. 537): F, one "
       "shift per message and other small fixes; A, the picture as a layer of its own; B, the drawing in a worker "
       "with OffscreenCanvas; C, the window in a browsing context group of its own; D, WebGL2; E, WebAssembly, "
       "nothing to gain; G and H, fewer pixels or slices as parameters. What to measure in the user's browser "
       "first; nothing in the code changed\n")

STATE = pathlib.Path(".git") / "section150_head"


def edit_plan(text):
    if "\n## 150. " in text:
        raise SystemExit("the plan already has a Section 150")
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_readme(text):
    if "(`waterfall_speed/`, plan Section 150)" in text:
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
