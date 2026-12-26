"""framework_plan.md, Section 156.15: the level scale beside the newest slice, where the time axis starts, rather than at
the front slice where it stands now (the user's remark after Section 156.14): where the scales stand in the three
oblique views and the perspective view, and three choices, each with what follows from it; and this script's row in
scripts_archive/README.md. Committed on main through a private index, from main's blobs plus these inserts, on a branch
`notes-156-15` that `auto_refinement/merge_into_main.py` then moves main to, as `notes_section156_12.py` was. Adds no
numbered equation, table or figure.

    python notes_section156_15.py <repository root>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1])
SELF = "notes/framework/scripts_archive/waterfall_webgl/notes_section156_15.py"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
BRANCH = "notes-156-15"

TEXT = r"""### 156.15 The level scale beside the newest slice, where the time axis starts: three choices

The user asked for the level scale (the y axis) to stand near the time axis's zero rather than at the bottom left, where
it stands now. A level is read off the scale exactly only for the slice whose baseline the scale stands on, and in all
three oblique views that slice is the front one, the last in time, while the slice at time 0 stands at the back.
Nothing is built yet.

**Where the scales stand now.**

- The oblique view (`Wf3d.drawLabels`, `wf3d.js`) draws the scale at the front slice's left edge: a line on the plot
  area's left edge from the front slice's baseline to its full height, its ticks and labels in the left margin and the
  unit above it. The times stand at the slices' right ends along the floor's right edge, from the back slice's age (0
  while Z starts at the newest) at the back right corner down to the front. The newest slice's baseline lies
  $(n - 1)\,\Delta y$ above the scale's and its left end $(n - 1)\,\Delta x$ to the right of it (Eqs. 295 and 296), so
  that the slice most watched while rows stream is read against a scale that stands below it and to its left.
- The same function draws the zoom window's 3D view (Section 99.9) and the FRA page's decay views (Section 122.8),
  whose times and delays start at 0 at the back slice too.
- The perspective view draws its scale at the corner nearest the camera (Section 156.14), which from the start, 30° to
  the left of the front, is the floor's front left corner, beside the oldest slice, while the time 0 stands at the back
  end of the left edge.

**Choice 1: where the oblique view's scale stands.**

- (a) At the newest slice's right end, where the times start: a line on the plot area's right edge from the back
  slice's baseline to its full height, its ticks and labels in the right margin and the unit above it. The times keep
  their places along the floor's right edge below that corner, so that the right margin holds both, the levels above
  the corner and the times below it; a level label within 14 px of the back baseline is left out, so that the first
  time (0.0 s) keeps the corner. The left margin holds no labels any more; the slices past the front still sink out
  under it.
- (b) At the newest slice's left end, inside the plot area: a line from the back slice's left end to its full height,
  its labels left of it. They lie over the background above the floor's left edge, but the front slices' fills reach
  into that region wherever their levels at the low frequencies are high, so that labels and curves can overlap.
- (c) Both: the scale at the front slice as now, and one as (a).
- (d) As now.

Recommended: (a).

**Choice 2: where the perspective view's scale stands.**

- (a) At the back end of the edge the times take, where the time 0 stands. Seen from behind, that is the corner nearest
  the camera, as now. Seen from the front, it is the far end of the near side edge, beside the newest slice: on the
  box's outline while the camera looks at the box obliquely, as at the start, and hidden behind the stack, its labels
  then over the slices, while the camera looks nearly straight at the front.
- (b) As built (Section 156.14): the corner nearest the camera, beside the oldest slice when seen from the front.

Recommended: (a), as in the oblique view.

**Choice 3: which views take the oblique view's change.**

- (a) All three views that share `Wf3d.drawLabels`: the 3D waterfall window, the zoom window's 3D view and the FRA
  page's decay views, whose first slice also stands at the back.
- (b) The 3D waterfall window only, by an argument of `Wf3d.drawLabels`; the zoom window and the decay views keep the
  scale at the front slice.

Recommended: (a).
"""

ROW = ("| `waterfall_webgl/notes_section156_15.py` | Plan Section 156.15: the level scale beside the newest slice, where "
       "the time axis starts (the user's remark after Section 156.14): where the scales stand in the oblique views and "
       "the perspective view, and three choices; and this row. Committed on main as `notes_section156_12.py` was. "
       "Argument: the repository root. | Historical |")
AFTER_ROW = "| `waterfall_webgl/notes_section156_14.py` |"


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
if "### 156.15 " in plan or "### 156.14 " not in plan:
    sys.exit("Section 156.15 is in the plan already, or 156.14 is not")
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
message = ("Plan Section 156.15: the level scale beside the newest slice, where the time axis starts; where the scales "
           "stand now and three choices for the user (notes only)\n").encode("utf-8")
commit = git("commit-tree", tree, "-p", main, "-F", "-", data=message).decode().strip()
git("update-ref", f"refs/heads/{BRANCH}", commit, "0" * 40)
print(git("diff", "--stat", main, commit).decode())
print(f"commit {commit} on {BRANCH}, child of main {main}")
