"""Case F of plan Section 150 as built, in three commits on main through a private index: the shift (one copy of k
steps for the slices of one message, the zoom window's newest slice alone), then a frame only on a change, then the
notes (Section 150 with the measured parts and Section 150.6, this work's rows in scripts_archive/README.md). The code
of the first commit is the working code without the second's hunks; each commit's files are built from HEAD's text
or from the working files, line ends as LF, and every committed blob is checked; the shared index gets the final blobs
for these paths alone. The identity is the repository's own (git config).

  prepare     writes the three trees on HEAD, runs the 3D window's page check on the first commit's code, and prints
              each tree's diff with the files
  finish      commits the three trees on the HEAD they were built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
WEB = "frontend/web/"
CHK = "frontend/checks/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
AL = "notes/framework/scripts_archive/waterfall_speed/"
CODE1 = [WEB + "wf3d.js", WEB + "waterfall.js", WEB + "zoomspectrum.js", CHK + "waterfall_page_check.js",
         CHK + "waterfall_render_check.py"]
CODE2 = [WEB + "waterfall.js", CHK + "waterfall_page_check.js"]
SCRIPTS = [AL + n for n in ("wf_cost_model.py", "fig_wf_cost.py", "wf_shift_bench.py", "section150.md",
                            "reflow_note.py", "commit_section150_6.py")]
FIGURES = ["notes/framework/figures/framework_wf_cost.png"]
STATE = pathlib.Path(".git") / "section150_6_head"

# The first commit's waterfall.js and page check: the working files without the frame-only-on-a-change hunks.
WF_BACK = [
    ("// No row from the main page for 3 s, or for three row intervals where those are longer: the plot's stale mark.\n"
     "const stale = () => performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval);\n\n", ""),
    ('    else if (stale()) P.stale("no new row for 3 s");',
     '    else if (performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval)) '
     'P.stale("no new row for 3 s");'),
    ("    // a frame only where something shown changes: a slice added, the stack started again, or the stale mark "
     "gone with\n"
     "    // this row (plan Section 150.4, case F); with One slice every above 1 most messages add none\n"
     "    const restart = !sameSource(m), wasStale = !!src && stale();\n"
     "    if (restart) {\n", "    if (!sameSource(m)) {\n"),
    ('    if (added.length || restart || (wasStale && m.rows)) requestDraw("wf");', '    requestDraw("wf");'),
]
CHK_BACK = [
    ("// (Section 142.4); the slices of one message added by one shift, and no frame for a message that adds no slice\n"
     "// (Section 150.4, case F). No browser is used; the drawing calls are recorded, not rendered.",
     "// (Section 142.4); the slices of one message added by one shift (Section 150.4, case F). No browser is used; "
     "the\n"
     "// drawing calls are recorded, not rendered."),
    ('const frames = () => elements.wf.ctx.ops.filter(o => o.name === "drawImage").length;  '
     '// a frame copies the picture once\n'
     "let framesBefore = frames();\n"
     "deliver(rowsMsg([-15, -16, -17, -18], [0, 1, 0, 0]));\n"
     'check("four more rows make none yet (slices)", run("slices.length"), 3, 0);\n'
     'check("  and no frame is drawn for them: nothing shown changed (frames)", frames() - framesBefore, 0, 0);\n'
     "framesBefore = frames();\n"
     "deliver(rowsMsg([-19]));\n",
     "deliver(rowsMsg([-15, -16, -17, -18], [0, 1, 0, 0]));\n"
     'check("four more rows make none yet (slices)", run("slices.length"), 3, 0);\n'
     "deliver(rowsMsg([-19]));\n"),
    ("      yes(run(\"slices.length\") === 4 && sliceLevel(0) === -19 && run(\"slices[0].brk\") === true), 1, 0);\n"
     'check("  and one frame is drawn for it (frames)", frames() - framesBefore, 1, 0);\n',
     "      yes(run(\"slices.length\") === 4 && sliceLevel(0) === -19 && run(\"slices[0].brk\") === true), 1, 0);\n"),
    ("framesBefore = frames();\ndeliver(rowsMsg([-49, -48, -47], undefined, {channel: 1}));",
     'const frames = () => elements.wf.ctx.ops.filter(o => o.name === "drawImage").length;  '
     '// a frame copies the picture once\n'
     "const framesBefore = frames();\ndeliver(rowsMsg([-49, -48, -47], undefined, {channel: 1}));"),
]

ROWS = """| `waterfall_speed/wf_cost_model.py` | Eq. 536, the window's drawing time on the main thread before case F, per pixel with Table 181's four runs, and Eq. 537 with the parts that `wf_shift_bench.py` measured; prints the coefficients and the rows of Tables 354 to 356. Imported by `fig_wf_cost.py`. | Its printed lines, in Sections 150.1, 150.4 and 150.6 |
| `waterfall_speed/fig_wf_cost.py` | Figure 439, the main thread's drawing time against the picture's size: Eq. 536's bands for Table 181's rate and the spectrogram's defaults, Table 181's runs, and at the defaults the benchmark's before case F, as built and with case A. | `figures/framework_wf_cost.png` |
| `waterfall_speed/section150.md` | The text of plan Section 150 as inserted, with Section 150.6 and the model on the measured parts. | Historical |
| `waterfall_speed/commit_section150.py` | Section 150, these rows and the git-ignore line applied to the working files, or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
| `waterfall_speed/wf_shift_bench.py` | The 3D window's drawing taken apart in a headless Edge drawing on the processor (the render check's rows and setup): the shift before and after case F, one and three steps, a slice drawn behind and over, a frame, `addSlice` and `addSlices` of three, the flush; 200 times each, three rounds, medians. Arguments: `--width`, `--height`, `--rounds`, `--port`, `--cdp-port`. | Its printed lines, in Table 356 |
| `waterfall_speed/reflow_note.py` | Re-wraps the paragraphs of a markdown note that hold a line over 120 characters, keeping `$...$` and code spans whole; used on `section150.md`. Arguments: the file, the width. | The file, re-wrapped |
| `waterfall_speed/commit_section150_6.py` | Case F's code in two commits (the shift, then a frame only on a change) and the notes in a third, through a private index from HEAD's text, the first commit's page check run on its own code. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""

MSG1 = ("3D waterfall: the slices of one message added by one shift, in one copy (plan Section 150.4, case F, as the "
        "user chose). wf3d.js: Wf3d.shift moves the picture k steps with drawImage and the operation copy, which "
        "composites over the whole canvas and needs no clear before it, and clears the uncovered bands after it; "
        "Wf3d.drawBehind draws the k new slices front to back with destination-over; the heights go into one kept "
        "buffer; Wf3d.stack().add takes k. waterfall.js: keepSlice keeps each slice as before and addSlices moves the "
        "picture once a message. zoomspectrum.js: a new row hands the shift the newest slice alone. Checks: "
        "waterfall_page_check (the copy and its bands; three rows moved by one copy of three steps, drawn front to "
        "back), waterfall_render_check (three rows in one message against a full repaint in a headless Edge: largest "
        "difference 7 of 255, none above 8; the timing of three slices a message). At the spectrogram's defaults the "
        "main thread's drawing for a window maximised on a 2560 by 1440 screen falls from 450 to 295 ms of each "
        "second, drawing on the processor (plan Section 150.6)\n")
MSG2 = ("3D waterfall: a frame only when something shown changed (plan Section 150.4, case F). takeRows asked for a "
        "frame after every message of rows, and with One slice every above 1 most messages add no slice. It now asks "
        "only when a slice was added, the stack started again or the row ends the stale mark; the stale test is one "
        "function for the frame and the message. waterfall_page_check: no frame for rows that add no slice, one for "
        "the row that does\n")
MSG3 = ("Plan Section 150.6: case F as built and measured, and Section 150's model on the measured parts. A benchmark "
        "of the drawing's parts in a headless Edge (wf_shift_bench.py, Table 356) at 777 600 and 2 665 000 pixels: a "
        "new slice drawn behind costs 2.29 and 2.49 times the same slice in a repaint, which the first form of the "
        "model had taken as a sixtieth of a repaint; the one copy costs 0.62 and 0.80 of the clear and the copy; every "
        "part grows with the pixels, not the columns, so Eq. 536 is now per pixel, C = (r a_s + f a_f) A, and Eq. 537 "
        "a message's cost m (t_0 + kbar t_1) + e f t_f. At the defaults case F takes 121.9 to 83.4 ms of each second "
        "at the check's window and 449.7 to 295.2 at a maximised one; Tables 354 and 355 and Figure 439 redone from "
        "the corrected model and the measured parts; the scripts' rows in scripts_archive/README.md\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def back(text, reps, what):
    for a, b in reps:
        if text.count(a) != 1:
            raise SystemExit(f"{what}: a hunk to take back is not there once: {a[:60]!r}")
        text = text.replace(a, b)
    return text


def edit_plan(text):
    section = (HERE / "section150.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    i = text.find("\n## 150. ")
    if i < 0:
        raise SystemExit("the plan has no Section 150")
    j = text.find("\n## ", i + 1)
    rest = "" if j < 0 else "\n" + text[j:].lstrip("\n")
    return text[:i + 1] + section + rest


def edit_readme(text):
    head = "## The 3D waterfall's drawing cost and the ways to cut it (`waterfall_speed/`, plan Section 150)"
    i = text.find(head)
    if i < 0 or "waterfall_speed/wf_shift_bench.py" in text:
        raise SystemExit("the README's Section 150 rows are missing or already updated")
    lines = text[i:].split("\n")
    keep = [ln for ln in lines[:12] if ln.startswith("| `waterfall_speed/fig_wf_passes_flow.py`")]
    end = 4
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    table = lines[:4] + keep + ROWS.rstrip("\n").split("\n")
    return text[:i] + "\n".join(table + lines[end:])


def trees():
    head = git("rev-parse", "HEAD").decode().strip()
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    final = {p: lf(pathlib.Path(p).read_bytes()) for p in CODE1}
    one = dict(final)
    one[WEB + "waterfall.js"] = back(final[WEB + "waterfall.js"].decode("utf-8"), WF_BACK, "waterfall.js").encode()
    one[CHK + "waterfall_page_check.js"] = back(final[CHK + "waterfall_page_check.js"].decode("utf-8"), CHK_BACK,
                                                "page check").encode()
    two = {p: final[p] for p in CODE2}
    three = {PLAN: edit_plan(head_text(PLAN)).encode("utf-8"), README: edit_readme(head_text(README)).encode("utf-8")}
    for p in SCRIPTS:
        three[p] = lf(pathlib.Path(p).read_bytes())
    for p in FIGURES:
        three[p] = pathlib.Path(p).read_bytes()
    return head, [one, two, three]


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def tree_on(base, files):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", base, env=env)
        for path, data in files.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        return git("write-tree", env=env).decode().strip()


def page_check(files):
    """The 3D window's page check on a copy of the pages with these files in place."""
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        shutil.copytree("frontend/web", root / "web")
        (root / "checks").mkdir()
        shutil.copy(CHK + "waterfall_page_check.js", root / "checks")
        for path, data in files.items():
            if path.startswith(WEB) or path == CHK + "waterfall_page_check.js":
                (root / path.split("/", 1)[1]).write_bytes(data)
        r = subprocess.run(["node", str(root / "checks" / "waterfall_page_check.js")], capture_output=True, text=True)
        last = r.stdout.strip().split("\n")[-1]
        return r.returncode, last, r.stdout.count("  ok ")


def prepare():
    head, sets = trees()
    code, last, oks = page_check(sets[0])
    print(f"the first commit's page check: exit {code}, {oks} ok; {last}")
    if code != 0:
        raise SystemExit("the first commit's code fails its page check")
    base, out = head, []
    for files in sets:
        t = tree_on(base, files)
        out.append(t)
        base = t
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
    _, sets = trees()
    parent = head
    for t, msg, files in zip(ts, (MSG1, MSG2, MSG3), sets):
        c = git("commit-tree", t, "-p", parent, "-F", "-", data=msg.encode()).decode().strip()
        for path, data in files.items():
            if git("cat-file", "-p", f"{c}:{path}") != data:
                raise SystemExit(f"committed blob of {path} differs from its text")
        print("commit", c[:8])
        parent = c
    git("update-ref", "refs/heads/main", parent, head)
    final = {}
    for files in sets:
        final.update(files)
    for path, data in final.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
