"""framework_plan.md: the user's choices at the end of Section 156.11 (case D1 with a perspective view of the 3D window,
the Settings list with Automatic, a worktree, the measurement later) and Section 156.12, the perspective view: what it
takes as settled and the three choices it leaves, each with what follows from it; and this script's row in
scripts_archive/README.md. Committed on main through a private index, from main's blobs plus these inserts, on a branch
`notes-156-12` that `auto_refinement/merge_into_main.py` then moves main to. Adds no numbered equation, table or figure.

    python notes_section156_12.py <repository root>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1])
SELF = "notes/framework/scripts_archive/waterfall_webgl/notes_section156_12.py"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
BRANCH = "notes-156-12"

TEXT = r"""**The user's choices.** Case D1, the 3D window alone, and with it a perspective view of that window, turned by
dragging, whose own choices Section 156.12 sets out; the zoom window and the FRA page are not touched. The drawing is
chosen by a list "3D waterfall drawing" in the Settings dialog's Display section, Automatic by default. The work is done
in a worktree `scm-wt-webgl-waterfall` outside Drive, on the branch `webgl-waterfall`. The build comes now and the
measurement later, when the user asks for it; until then the default stays Automatic.

### 156.12 The 3D window's perspective view: what it takes as settled, and three choices

The user chose a perspective view for the 3D window beside today's oblique one (Section 156.11). The oblique view puts
each slice a whole number of pixels from the next, which the 2D canvas can draw; a perspective view projects the stack
through a camera, which only the WebGL drawing does. This subsection says how the perspective view is built and the
three choices it leaves. Nothing is built yet.

**Taken as settled.**

- The scene is a box on a floor as deep as it is wide. The frequency axis runs across the floor as the Frequency axis
  and the Ranges panel's X set it; the slices of the Z range stand one behind another, evenly spaced, the newest at the
  back and the oldest at the front. A slice's height is its level's share of the scale (Top, Bottom, the floor, the
  linear rule of Eq. 301) times the box's height, which the Height list sets as a share of the floor's width. The
  slices past the front are not drawn: the oblique view's pile sinking out of the picture has no place in a box that
  can be seen from any side.
- The camera looks at the box's centre from a distance, its direction given by a turn around the vertical axis and an
  elevation above the floor, with a field of view of 35°; the projection takes the plot area's aspect.
- Each slice is drawn as in the oblique view: its fill a curtain from the curve down to the floor in the slice's plane,
  and its line as triangles of the 2D drawing's width on the screen, made in the vertex shader from the projected
  neighbouring points. The depth test hides what lies behind, from any side.
- The floor's outline, its lines at the frequency grid's ticks, and the level scale's vertical line at the box's front
  left corner with its ticks are drawn in 3D by the renderer, with the depth test.
- The Angle list belongs to the oblique view and is disabled in the perspective view. Height, the Ranges panel's X, Y
  and Z, Draw, Colouring and the slices' count apply to both.
- The 2D drawing has no perspective. Where the drawing is 2D (the Settings list, Automatic without a graphics processor,
  or a lost context), the perspective view is drawn oblique, and the side panel's message line says so.
- A turn of the camera draws at the display's rate while the pointer moves, as often as Plot redraws in the Settings
  dialog allows; the cost of a frame is that of Eq. (554) and the floor's few lines.

**Choice 1: how the view is chosen.**

- (a) A list View in the Look panel, with Oblique (the default) and Perspective. Nothing changes until the user picks
  Perspective, and Oblique looks the same in WebGL and in 2D, which the render check compares.
- (b) The same list, with Perspective the default. The window then opens in perspective where WebGL draws and oblique
  elsewhere, so that it looks different from one computer to the next.
- (c) No list: WebGL always draws the perspective view and the 2D canvas the oblique one, so that the Settings list
  chooses the view through the drawing. One control fewer, but the oblique view would need the 2D canvas, and the two
  drawings could no longer be compared.

Recommended: (a).

**Choice 2: how far the camera turns, and what moves it.**

- (a) Dragging turns the camera all the way round, and between 5° and 85° above the floor; the wheel moves it nearer or
  further; a double click, or Reset view in the Look panel, brings back its start, 30° to the left of the front and 25°
  above the floor. The browser keeps the camera. Seen from behind, the newest slice is nearest and the frequencies run
  from right to left on the screen.
- (b) As (a), with the turn held within 80° either side of the front, so that the frequencies always run from left to
  right and the oldest slice is always nearest.
- (c) As (a), without the wheel: the camera keeps its distance, and the whole box stays in view.

Recommended: (a).

**Choice 3: the labels.**

- (a) Page text at the projected places of the ticks: the frequencies along the floor's front edge, the levels beside
  the front left vertical, the times along the floor's right edge, and each axis's unit at its end. A label that would
  crowd the one before it is left out, and one behind the camera or outside the plot area is hidden. A few dozen
  elements move at each frame while the camera turns, and nothing is blended over the picture.
- (b) The labels drawn on a 2D canvas laid over the picture: simpler to write, but the browser blends that canvas over
  the picture at every frame, the cost Section 151.2 found.
- (c) No labels in the perspective view; the side panel gives the three axes' ranges.

Recommended: (a).
"""

ROW = ("| `waterfall_webgl/notes_section156_12.py` | The user's choices at the end of plan Section 156.11 and Section "
       "156.12, the 3D window's perspective view: what it takes as settled and the three choices it leaves; and this "
       "row. Committed on main as `notes_section156_11.py` was. Argument: the repository root. | Historical |")
AFTER_ROW = "| `waterfall_webgl/notes_section156_11.py` |"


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
if "### 156.12 " in plan or "### 156.11 " not in plan:
    sys.exit("Section 156.12 is in the plan already, or 156.11 is not")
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
message = ("Plan Sections 156.11 and 156.12: the user's choices (D1 with a perspective view, the Settings list with "
           "Automatic, a worktree, the measurement later), and the perspective view's three choices (notes only)\n"
           ).encode("utf-8")
commit = git("commit-tree", tree, "-p", main, "-F", "-", data=message).decode().strip()
git("update-ref", f"refs/heads/{BRANCH}", commit, "0" * 40)
print(git("diff", "--stat", main, commit).decode())
print(f"commit {commit} on {BRANCH}, child of main {main}")
