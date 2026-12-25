"""Plan Section 151 (low-power drawing with the text at full resolution: a text layer's cost measured, the margin
strips' design, the cases), committed through a private index: section151.md appended to framework_plan.md after its
last section, this work's rows in scripts_archive/README.md and the git-ignore line of
research_records/lowpower_text/local/; the scripts and Figures 441 and 442 from their working files, every committed
blob checked, the shared index given the new blobs for these paths alone, and the working plan, README and .gitignore
written with the committed text where they held HEAD's. The identity is the repository's own.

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
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/lowpower_text/local/"
AL = "notes/framework/scripts_archive/lowpower_text/"
SCRIPTS = [AL + n for n in ("text_layer_cost.py", "fig_text_layer_cost.py", "fig_lp_strips_flow.py", "section151.md",
                            "commit_section151.py")]
FIGURES = ["notes/framework/figures/framework_text_layer_cost.png",
           "notes/framework/figures/framework_lp_strips_flow.png"]
STATE = pathlib.Path(".git") / "section151_head"
ROWS = """
## Low-power drawing with the text at full resolution (`lowpower_text/`, plan Section 151)

| Script | Purpose | Output |
|---|---|---|
| `lowpower_text/text_layer_cost.py` | A synthetic streaming plot in a headless Edge drawing and compositing on the processor at a pixel ratio of 2: the processor time of all of Edge's processes (psutil) at full resolution, with low-power drawing, with a full-resolution text layer the size of the plot and with full-resolution strips over the margins, each with and without a readout redrawn at every frame. Arguments: `--seconds`, `--rounds`, `--json`. | Its printed lines and `text_layer_cost.json`, in Table 358 |
| `lowpower_text/fig_text_layer_cost.py` | Figure 441, the processor time per case, stacked by process, from the JSON. | `figures/framework_text_layer_cost.png` |
| `lowpower_text/fig_lp_strips_flow.py` | Figure 442, the margin strips' design, with `flow_style.py`. | `figures/framework_lp_strips_flow.png` |
| `lowpower_text/section151.md` | The text of plan Section 151 as inserted. | Historical |
| `lowpower_text/commit_section151.py` | Section 151, these rows and the git-ignore line committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 151: low-power drawing with the text at full resolution, as the user asked if it is simple and "
       "cheap. A canvas has one resolution, so the text needs canvases of its own over the plot. Measured on a "
       "synthetic streaming plot in a headless Edge drawing and compositing on the processor at a pixel ratio of 2 "
       "(text_layer_cost.py, Table 358, Figure 441): a text layer the size of the plot lies over the area that "
       "changes at every frame and is blended again each frame, 140.3 % of a core against 86.9 % for low-power "
       "drawing alone and 129.5 % at full resolution; strips over the margins lie outside it, 94.2 %, within a run's "
       "spread of about 7 %. Design (Figure 442): four strips at the screen's pixels over a plot's margins under "
       "low-power drawing, the tick labels and units painted into them only on a change, the text inside the plot "
       "area left on the canvas; work in plot.js, lockin.js's Plot and five page scripts. Cases for the user: margin "
       "strips, a full text layer, the labels as page text, the strips tied by CSS anchor positioning, or as it is. "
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
    if "\n## 151. " in text:
        raise SystemExit("the plan already has a Section 151")
    section = (HERE / "section151.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + section


def edit_readme(text):
    if "(`lowpower_text/`, plan Section 151)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, README: edit_readme, IGNORE: edit_ignore}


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
