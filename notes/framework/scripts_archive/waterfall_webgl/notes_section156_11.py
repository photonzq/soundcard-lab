"""framework_plan.md, Section 156.11: what a build of the 3D window's WebGL2 drawing takes from Section 156.2 as
settled, two conventions, and the four choices it leaves to the user, each with what follows from it; and this
script's row in scripts_archive/README.md. Committed on main through a private index, from main's blobs plus these
inserts (never the working files, which other sessions may be editing), on a branch `notes-156-11` that
`auto_refinement/merge_into_main.py` then moves main to. Adds no numbered equation, table or figure.

    python notes_section156_11.py <repository root>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1])
SELF = "notes/framework/scripts_archive/waterfall_webgl/notes_section156_11.py"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
BRANCH = "notes-156-11"

TEXT = r"""### 156.11 The 3D window drawn by WebGL2: what Section 156.2 settles, and four choices before the build

The user asked for the 3D waterfall to be built with WebGL, after the main page's spectrogram (case D4, Sections 156.9
and 156.10). Section 156.2 sets out the framework; this subsection says what a build takes from it as settled and the
four choices it leaves, each with what follows from it. Nothing is built yet.

**Taken from Section 156.2 without a question.**

- The rows and the slices are kept as now (`waterfall.js`), and each slice is reduced to the plot's pixel columns as now
  (`Wf3d.columns`).
- The column levels, in dB with the calibration offset added, go into a ring texture (R32F, read with `texelFetch`),
  one row a slice, uploaded with one `texSubImage2D` for each run of new rows; a change of the columns uploads every
  slice kept once.
- One strip of $2M$ vertices for $M$ columns is drawn once for each slice shown (`drawArraysInstanced`), once for the
  fills and once for the lines, Eq. (554). The vertex shader turns a level into a height by Top, Bottom, the floor and
  the linear rule of Eq. (301), so that a change of the scale uploads nothing.
- The lines are triangles of the 2D drawing's width, $\max(1, \mathrm{round}(\mathrm{dpr}))$ device pixels, since
  WebGL's lines are one pixel wide on most systems.
- The colours are those of `Wf3d.styles`: the channel's colour, or the colour map by the fragment's share of the
  slice's height; the fills at 15 or 40 % over the background; the background for the lines look; the marker colour
  after a break.
- A depth test hides what lies behind. The slices are drawn from the front to the back, and the fills are pushed back by
  `polygonOffset`, so that a slice's own line stays on top of its fill.
- The plot area is a WebGL canvas inside the frame (`Plot.inner()`, Section 156.10), and the margins are the 2D tiles of
  Section 153. The times at the slices' right ends, which fall inside the plot area, are page text, so that no 2D
  canvas is blended over the picture at every frame.
- WebGL2 is asked for with `failIfMajorPerformanceCaveat` where the choice is Automatic. A lost context, or textures
  that cannot hold the columns or the slices, goes back to the 2D drawing.
- The page checks in Node keep testing the 2D path. A render check in a headless Edge draws the same slices both ways
  and compares the pictures, loses the context and refuses WebGL.

Two conventions besides, which the user may change:

- The picture steps with each message, as now. Sliding it between messages, as the first waterfall of Section 156.1
  does, would draw at every frame of the display, twice the draws at 60 Hz, for a step of one slice.
- The edges are smoothed by the context's multisampling (`antialias: true`), since the 2D canvas smooths its strokes;
  without it the lines show steps of whole pixels. It costs the graphics processor several samples where an edge
  crosses a pixel, and the memory of a multisampled picture.

**Choice 1: which views.**

- (a) Case D1, the 3D window alone. The renderer goes into `wf3d.js` beside the 2D drawing, shaped so that the other
  views can call it later; `waterfall.js` chooses between them; the zoom window and the FRA page are not touched.
- (b) Case D2: also the zoom window's 3D view (`zoomspectrum.js`) and the FRA page's decay views (`fra_decay.js`). Each
  page's drawing calls the renderer and gets a render check of its own: about twice the work and the checks of (a).
  The decay views draw a few slices once a run rather than a stream, where WebGL gains the least.
- (c) Case D3: D2, and a perspective view turned by dragging. It needs a camera matrix, the pointer's dragging and axes
  whose labels follow the camera. The 2D fallback keeps the oblique view, so that the two drawings would no longer show
  the same.

Recommended: (a), and D2 once D1 has been seen working.

**Choice 2: how the drawing is chosen, and its default.**

- (a) A list "3D waterfall drawing" in the Settings dialog's Display section, beside Spectrogram drawing, with the same
  three choices (Automatic, 2D canvas, WebGL) and Automatic as the default. It is kept for every page of the gateway in
  this browser, as the spectrogram's is, and the two views can be set apart, so that one can be compared with the
  other.
- (b) One list for both views, renamed "WebGL drawing": one control fewer, and the two views can no longer be set
  apart.
- (c) A list Drawing in the 3D window's own Look panel (Section 156.5's wording for D1), default Automatic. The choice
  stands next to the view it changes, but the spectrogram's stays in Settings: two places for one kind of choice.
- (d) As (a), with the default 2D canvas: nothing changes until the user picks WebGL.

Recommended: (a), the default confirmed after measuring (Choice 4). On this computer the 2D canvas already gives its
pixel work to the graphics processor (Section 157), and the spectrogram drawn by WebGL saved no processor time (Section
156.9), so the default is better set from numbers.

**Choice 3: where the work is done.**

- (a) A worktree `scm-wt-webgl-waterfall` in the user's home folder, outside Drive, on a branch `webgl-waterfall` from
  main. It is merged when the user accepts the result; then the worktree, the branch and the build folders are
  removed, as for the spectrogram's prototype.
- (b) The shared Drive checkout, with diff-guarded commits of the files touched (`wf3d.js`, `waterfall.js`,
  `sgramgl.js`, `plot.js`, `display.js`, `settings.js` and the notes). No separate checkout is made, but other
  sessions' edits of the same files can interleave with the build's, and git in the Drive checkout can read a file
  stale.

Recommended: (a).

**Choice 4: whether to measure before merging.**

- (a) Measure with Section 157's method (`waterfall_speed/wf_gpu_cost.py`): the window alone in a headless Edge,
  streaming at the spectrogram's defaults, the processor time of Edge's processes in Table 376's three windows, with
  the 2D canvas and with WebGL, the graphics processor allowed. A headless Edge loads the computer for about four
  minutes. The results go into a table with the next free Table number, claimed when written, and the default of
  Choice 2 is set from them.
- (b) No measurement: the build and its checks only, the default as Choice 2 sets it.
- (c) The build now, and the measurement when the user asks for it.

Recommended: (a).
"""

ROW = ("| `waterfall_webgl/notes_section156_11.py` | Plan Section 156.11, the 3D window's WebGL2 drawing: what Section "
       "156.2 settles, two conventions and the four choices left to the user; and this row. Committed on main through a "
       "private index from main's blobs plus the inserts, on a branch `notes-156-11` that "
       "`auto_refinement/merge_into_main.py` moves main to. Argument: the repository root. | Historical |")
AFTER_ROW = "| `waterfall_webgl/notes_section156.py` |"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "-C", str(REPO), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


for line in TEXT.split("\n"):
    if len(line) > 120 and not line.startswith("|"):
        sys.exit(f"a line of {len(line)} characters: {line[:60]}")
main = git("rev-parse", "refs/heads/main").decode().strip()
if git("for-each-ref", f"refs/heads/{BRANCH}").strip():
    sys.exit(f"the branch {BRANCH} exists already")
plan = git("cat-file", "blob", f"{main}:{PLAN}").decode("utf-8")
readme = git("cat-file", "blob", f"{main}:{README}").decode("utf-8")
if "### 156.11 " in plan:
    sys.exit("Section 156.11 is in the plan already")
anchor = "\n## 157. "
if plan.count(anchor) != 1:
    sys.exit("Section 157's heading not found once")
plan = plan.replace(anchor, "\n" + TEXT.rstrip("\n") + "\n" + anchor, 1)
lines = readme.split("\n")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER_ROW)]
if len(at) != 1:
    sys.exit("the row after which this one goes was not found once")
lines.insert(at[0] + 1, ROW)
readme = "\n".join(lines)
own = Path(__file__).read_bytes().replace(b"\r\n", b"\n")

with tempfile.TemporaryDirectory() as d:
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(d) / "index"))
    git("read-tree", main, env=env)
    for path, data in [(PLAN, plan.encode("utf-8")), (README, readme.encode("utf-8")), (SELF, own)]:
        sha = git("hash-object", "-w", "--stdin", data=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
message = ("Plan Section 156.11: the 3D window drawn by WebGL2, what Section 156.2 settles, two conventions and four "
           "choices for the user (notes only)\n").encode("utf-8")
commit = git("commit-tree", tree, "-p", main, "-F", "-", data=message).decode().strip()
git("update-ref", f"refs/heads/{BRANCH}", commit, "0" * 40)
changed = git("diff", "--stat", main, commit).decode()
print(changed)
print(f"commit {commit} on {BRANCH}, child of main {main}")
