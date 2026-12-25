"""Plan Section 156 (the 3D waterfall drawn by the graphics processor: a WebGL2 framework from two open-source
waterfalls, design; 156.6, the main page's spectrogram drawn as maia-sdr draws its waterfall and the bytes on the link,
measured; 156.7, the row limit as a setting; Eqs. 554-555, Tables 373-375, Figures 467-468), appended after Section
155 from section156.md beside this script; the ignore line of the figures' local folder; the rows of this folder in
scripts_archive/README.md. With --commit MESSAGE_FILE: HEAD's plan, README and .gitignore with the edits, this script,
section156.md, the figures' scripts, the benchmark, the editing helpers and the PNGs of Figures 467 and 468, committed
through a temporary index on top of main (update-ref with the old HEAD as guard). Without --commit the plan, README
and .gitignore edits are applied to the working files. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/waterfall_webgl"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
SECTION_FILE = f"{HERE}/section156.md"
TEXT_FILES = [f"{HERE}/notes_section156.py", SECTION_FILE, f"{HERE}/fig_webgl_flow.py", f"{HERE}/fig_sgram_bytes.py",
              f"{HERE}/rewrap156.py", f"{HERE}/sgram_draw_bench.py", f"{HERE}/edit_section156_results.py"]
PNGS = ["notes/framework/figures/framework_wf_webgl_flow.png", "notes/framework/figures/framework_sgram_link_bytes.png"]

IGNORE_AFTER = "notes/framework/research_records/layer_tiling/local/"
IGNORE_LINE = "notes/framework/research_records/waterfall_webgl/local/"

README_BLOCK = """
## The 3D waterfall in WebGL2 (`waterfall_webgl/`, plan Section 156)

| Script | What it does | Output |
|---|---|---|
| `waterfall_webgl/fig_webgl_flow.py` | Figure 467: the 3D waterfall drawn with WebGL2, a flow diagram with `flow_style.py`; the PNG to `notes/framework/figures`, the PDF to the ignored `research_records/waterfall_webgl/local/`. | Historical |
| `waterfall_webgl/fig_sgram_bytes.py` | Figure 468: the bytes a second of the main page's spectrogram rows on the link by Eq. (555), against the transform length, with maia-sdr's default and the slow-link test's rates; the PNG to `notes/framework/figures`, the PDF to the ignored `research_records/waterfall_webgl/local/`. | Historical |
| `waterfall_webgl/sgram_draw_bench.py` | Plan Section 156.6: the main page's spectrogram measured with its own code in a headless Edge, on the processor and with the graphics processor allowed, fed made-up messages in the gateway's format (the rows, the repaint, a draw and its copy, the stream's processor time by process, rows into pixel rows, WebGL2's texture limit); `python sgram_draw_bench.py [--seconds 10] [--rounds 3]`; the JSON to the ignored `research_records/waterfall_webgl/local/`. | Historical |
| `waterfall_webgl/edit_section156_results.py` | Wrote `sgram_draw_bench.py`'s results into `section156.md` (156.6, Table 375) and the user's choices into 156.7. | Historical |
| `waterfall_webgl/rewrap156.py` | Rewraps the paragraphs of a note that hold given anchors to 120 characters without breaking inside `$...$`; used on `section156.md`. Run as `python rewrap156.py FILE ANCHOR...`. | Historical |
| `waterfall_webgl/section156.md` | The text of plan Section 156, as `notes_section156.py` appends it. | Historical |
| `waterfall_webgl/notes_section156.py` | Plan Section 156 appended after Section 155, the ignore line of the figures' local folder and these rows; `--commit MESSAGE_FILE` commits HEAD's blobs with the edits, the scripts and the PNGs of Figures 467 and 468 through a temporary index. Run from the repository's root. | Historical |
"""


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n## 156. " in text:
        sys.exit("plan: a Section 156 is there already")
    if "\n## 155. " not in text:
        sys.exit("plan: Section 155 is not there yet; Section 156 waits for it, to keep the reading order")
    i = text.index("\n## 155. ")
    if text.find("\n## ", i + 1) >= 0:
        sys.exit("plan: Section 155 is not the last")
    for n in ("tag{554}", "tag{555}", "*Table 373.", "*Table 374.", "*Table 375.", "*Figure 467.", "*Figure 468."):
        if n in text:
            sys.exit(f"plan: {n} is taken")
    return text.rstrip("\n") + "\n\n" + section_text().rstrip("\n") + "\n"


def ignore_edit(text):
    lines = text.split("\n")
    if IGNORE_LINE in lines:
        return text
    at = [k for k, ln in enumerate(lines) if ln == IGNORE_AFTER]
    if len(at) != 1:
        sys.exit(".gitignore: the anchor line not found once")
    lines.insert(at[0] + 1, IGNORE_LINE)
    return "\n".join(lines)


def readme_edit(text):
    if "`waterfall_webgl/" in text:
        sys.exit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


EDITS = {PLAN: plan_edit, IGNORE: ignore_edit, README: readme_edit}


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    argv = sys.argv[1:]
    if "--commit" not in argv:
        for path, fn in EDITS.items():
            p = REPO / path
            raw = p.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            out = fn(raw.replace("\r\n", "\n"))
            p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
            print("written", path)
        return
    msg = Path(argv[argv.index("--commit") + 1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {path: fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8") for path, fn in EDITS.items()}
    for f in TEXT_FILES:
        blobs[f] = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
    for name in PNGS:
        png = (REPO / name).read_bytes()
        if not png.startswith(b"\x89PNG\r\n\x1a\n") or not png.endswith(b"IEND\xaeB`\x82"):
            sys.exit(f"{name}: not a whole PNG")
        blobs[name] = png
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 156", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
