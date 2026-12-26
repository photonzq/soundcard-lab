"""Plan Section 156.10, the spectrogram's picture inside the frame (the user's choice), put after 156.9 (before Section
157), adding no numbered item; the rows of edit_inside_frame.py and this script under the folder's README block; and
the commit: HEAD's tree with the working files below (CRLF turned to LF) and the plan and README edited from HEAD's
blobs, through a temporary index, main moved with the old HEAD as guard. A code file is refused if HEAD's blob differs
from the merge it was changed on (208bc831), or if it holds NUL bytes. The working plan and README are written as
committed.

    python commit_inside_frame.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "208bc831"
FILES = ["frontend/web/plot.js", "frontend/web/app.js", "frontend/checks/page_logic_check.js",
         "frontend/checks/sgram_gl_render_check.py", "notes/framework/interfaces.md",
         "notes/framework/scripts_archive/webgl2d_prototype/edit_inside_frame.py",
         "notes/framework/scripts_archive/webgl2d_prototype/commit_inside_frame.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

TEXT = r"""### 156.10 The picture inside the frame, by WebGL and by the 2D canvas

The user chose to draw the spectrogram's picture inside the plot's frame, which Section 156.9 had found covering the
newest rows with WebGL. The picture now fills the plot area less one CSS pixel on each side, where the frame's line lies
(`Plot.inner()`: with tiles the plot area's tile, its edges on the screen's pixels; without, on the canvas's), by WebGL
and by the 2D canvas alike, so that no row lies under the frame either way; under low-power drawing's tiles the 2D copy
had had the same loss. The frequency axis stays exact: column $c$ of $F$ covers the axis's fraction
$f_0 + f_w c/F$ to $f_0 + f_w (c+1)/F$, with $f_0$ and $f_w$ the inner rectangle's place and width as fractions of the
plot area (`sgColumns`), so that each pixel column shows the frequency the axis gives at its place and a tone stays on
its grid line. The time axis is fitted into the inner rectangle, two CSS pixels shorter than the plot area (1 % of the
194-pixel plot area of the 1400 by 900 window), the newest row just under the frame; the time grid's lines and labels,
the break ticks, the held point and the cursor's age follow the same mapping, so that they agree with the picture
(interfaces.md, Section 9.14).

What the checks found: the render check now finds the one-row event in all 17 WebGL draws from the draw in which it is
the newest row, where it had to be moved past the frame first, and in 3 of 17 by the 2D canvas; the whole plot drawn
both ways differs in 0.03 % of its pixels against 1.24 % before, all of which had lain along the frame; the steady rows'
two lines lie 0.17 and 0.34 CSS pixels from where the axis puts their frequencies; the page check's picture widths are
two pixels less (668 for the plot area of 670); the 32 page checks in Node and the tiles' render check pass as before.
The script is `scripts_archive/webgl2d_prototype/edit_inside_frame.py`.
"""

README_ROWS = """| `webgl2d_prototype/edit_inside_frame.py` | Plan Section 156.10: the spectrogram's picture inside the plot's frame, by WebGL and by the 2D canvas (`plot.js`'s `inner()`, `app.js`, the checks, interfaces.md Section 9.14); `python edit_inside_frame.py REPO_ROOT`. | Historical |
| `webgl2d_prototype/commit_inside_frame.py` | Plan Section 156.10 and these rows, and the commit through a temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    if "\n### 156.10 " in text:
        sys.exit("plan: a 156.10 is there already")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.9 ") != 1:
        sys.exit("plan: Section 157 or 156.9 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + TEXT.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    if "`webgl2d_prototype/edit_inside_frame.py`" in text:
        sys.exit("README: the rows are there already")
    anchor = "| `webgl2d_prototype/notes_section156_9.py` |"
    if text.count(anchor) != 1:
        sys.exit("README: the folder's last row not found once")
    i = text.index(anchor)
    j = text.index("\n", i) + 1
    return text[:j] + README_ROWS + text[j:]


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    for f in FILES:
        if f.endswith(("edit_inside_frame.py", "commit_inside_frame.py")):
            continue
        a = subprocess.run(["git", "rev-parse", f"{BASE}:{f}"], capture_output=True).stdout.strip()
        b = subprocess.run(["git", "rev-parse", f"{head}:{f}"], capture_output=True).stdout.strip()
        if a != b:
            sys.exit(f"{f}: changed on main since {BASE}; merge by hand")
    blobs = {}
    for f in FILES:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    blobs[PLAN] = plan_edit(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8")
    blobs[README] = readme_edit(git("show", f"{head}:{README}").decode("utf-8")).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" in sys.argv:
        git("update-ref", "-m", "commit: spectrogram picture inside the frame", "refs/heads/main", c, head)
        for f in (PLAN, README):  # the working files as committed, in their own line endings
            p = Path(f)
            crlf = b"\r\n" in p.read_bytes()
            data = blobs[f]
            p.write_bytes(data.replace(b"\n", b"\r\n") if crlf else data)
        git("reset", "-q", "--", *blobs.keys())
        print("main ->", c[:8])


if __name__ == "__main__":
    main()
