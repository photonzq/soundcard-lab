"""The perspective view's scales on the edges nearer the camera, the user's choice of framework_plan.md, Section 156.14,
in the documents:

- framework_plan.md: the user's choice and the build at the end of Section 156.14;
- interfaces.md: Section 35.4's perspective paragraph, the scales' edges and their labels as they now are;
- ui_audit.md: the labels' item of the 3D waterfall's section;
- frontend/README.md: the render check's entry;
- scripts_archive/README.md: the rows of the change's scripts.

Anchored edits that a second run finds made, as notes_section156_13.py's (whose helpers this imports).

    python notes_section156_14.py REPO
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_section156_13 import insert, read, replace, rewrap, write  # noqa: E402

REPO = Path(sys.argv[1])
NOTES = REPO / "notes" / "framework"

PLAN = """\
**The user's choice.** (b), each scale on the edge nearer the camera.

**As built.** `perspectiveEdges` (`waterfall.js`) takes the edges from the camera's place: the frequencies along the
floor's front edge while the camera stands in front of the box's middle, else along its back edge; the times along its
left edge while the camera stands left of the middle, else along its right edge; the level scale's vertical at the
corner where the two meet. The times' ticks point out of the box along $x$, and the level scale's along $x$ or $z$,
whichever is the longer on the screen over a tick's length, so that from the side, where $x$ points at the camera,
they point along $z$. Each label stands a few pixels off its edge on the screen, on the side away from the box's
middle, and is aligned to lie on that side; a label that would overlap one placed before it, of any scale, is left
out, the units being placed first and always shown. The level scale's labels stand beside its vertical at the corner
nearest the camera, in front of the stack, and so over the slices' ends, as before. From the side, near 90° and
−90°, both frequency edges are seen end on and the slices stand along them, so that the frequencies' labels lie over
the slices whichever edge they take; the times' edge is seen broadside there, and their labels stay clear.

`waterfall_page_check.js` checks the edges from 30°, −30°, 150°, −160° and 90°, the level scale's ticks along $x$ from
30° and along $z$ from 90°, and the segments from −160° (166 checks in all; all 32 page checks pass).
`wf_gl_render_check.py` measures, with the labels hidden, the share of each label's box over the slices' colours: 0 %
for the frequencies' and the times' labels from 30° and from −160°, and for the times' from 95°; the check takes at most
5 %. The same measure on the pages with the scales on fixed edges (`wf_gl_label_edges_probe.py`, on the pages of the
commit before the change) gives up to 100 % for the times from 30° and from 95°, and from −160° up to 100 % for the
frequencies and 68.9 % for the times. The change was made by `scripts_archive/waterfall_webgl/edit_nearer_edges.py`, in
`waterfall.js` and in `edit_webgl_waterfall.py`'s text of it, and this text by `notes_section156_14.py`.

"""

INTERFACES_OLD = ("Angle is disabled. The floor's outline, a line across it at each frequency of the axis's grid, the "
                  "level scale's vertical at the floor's front left corner and the ticks are drawn in the box; their "
                  "labels are page text at the projected ticks: the frequencies along the front edge, the levels "
                  "beside the front left vertical, the times along the right edge, each axis's unit at its end, a "
                  "label that would crowd the one before it left out and one behind the camera or outside the plot "
                  "area hidden.")
INTERFACES_NEW = ("Angle is disabled. The floor's outline, a line across it at each frequency of the axis's grid, the "
                  "level scale's vertical and the ticks are drawn in the box. The scales stand on the box's edges "
                  "nearer the camera and move as it turns (framework_plan.md, Section 156.14): the frequencies along "
                  "the floor's front or back edge, the times along its left or right edge, the level scale's vertical "
                  "at the corner where those meet. Their labels are page text at the projected ticks, each a few "
                  "pixels off its edge on the side away from the box, with each axis's unit; a label that would "
                  "overlap one placed before it, a level or a time within 16 px of the one before, and one behind the "
                  "camera or outside the plot area are left out.")

AUDIT_OLD = """\
- **The labels** over the plot area are page text in the plot's font and label colour and do not take the pointer, so
  that a drag over a label turns the camera as a drag over the plot does."""
AUDIT_NEW = ("- **The labels** over the plot area are page text in the plot's font and label colour and do not take "
             "the pointer, so that a drag over a label turns the camera as a drag over the plot does. The scales take "
             "the box's edges nearer the camera (plan Section 156.14), so that the frequencies' and the times' labels "
             "stay off the slices as the camera turns, but for the frequencies' from the side, where their edges are "
             "seen end on.")

README_OLD = "the perspective view must draw the stack with\nits labels inside the plot;"
README_NEW = ("the perspective view must draw the stack with\nits labels inside the plot, the frequencies' and the "
              "times' off the slices from the start and from behind, the times' also from the side (plan Section "
              "156.14);")

ROWS = """\
| `waterfall_webgl/edit_nearer_edges.py` | Plan Section 156.14: the perspective view's scales on the edges nearer the camera (`perspectiveEdges`, the segments and the labels of `waterfall.js`), the same replacements made in `edit_webgl_waterfall.py`'s text of it. Argument: the repository root. | Historical |
| `waterfall_webgl/wf_gl_label_edges_probe.py` | Plan Section 156.14: the share of the perspective view's labels' boxes over the slices from 30°, −160° and 95°, as `wf_gl_render_check.py` measures it, for the pages in a folder given: a copy of the pages with the scales on fixed edges (`git archive` of the commit before the change) against the pages as they are. Argument: the pages' folder. | Printed |
| `waterfall_webgl/notes_section156_14.py` | The user's choice and the build at the end of plan Section 156.14, `interfaces.md` Section 35.4's perspective paragraph, the audit's labels, the render check's entry in `frontend/README.md` and these rows. Argument: the repository root. | Historical |
"""


def main():
    made = 0
    p = NOTES / "framework_plan.md"
    s = read(p)
    s, k = insert(s, "## 157. The 3D waterfall with the graphics processor allowed", PLAN,
                  done="**The user's choice.** (b), each scale on the edge nearer the camera.")
    made += k
    write(p, s)

    p = NOTES / "interfaces.md"
    s = read(p)
    flat_old = INTERFACES_OLD
    if "The scales stand on the box's edges nearer the camera" not in " ".join(s.split()):
        joined = s.replace("\n", " ")
        assert joined.count(flat_old) == 1, joined.count(flat_old)
        # the paragraph's lines joined, the sentence replaced, the paragraph wrapped again
        start = s.index("**The perspective view.** View set to Perspective")
        end = s.index("\n\n", start)
        para = " ".join(s[start:end].split("\n"))
        assert para.count(flat_old) == 1
        s = s[:start] + para.replace(flat_old, INTERFACES_NEW) + s[end:]
        s = rewrap(s, "The scales stand on the box's edges nearer the camera")
        made += 1
    write(p, s)

    p = NOTES / "ui_audit.md"
    s = read(p)
    s, k = replace(s, AUDIT_OLD, AUDIT_NEW, "The scales take the box's edges nearer the camera (plan Section 156.14)")
    made += k
    if k:
        s = rewrap(s, "The scales take the box's edges nearer the camera (plan Section 156.14)")
    heading = "## The 3D waterfall window's View list, gimbal button and Reset view (framework_plan.md, "
    s, k = replace(s, heading + "Section 156.13)", heading + "Sections 156.13 and 156.14)",
                   "Reset view (framework_plan.md, Sections 156.13 and 156.14)")
    made += k
    write(p, s)

    p = REPO / "frontend" / "README.md"
    s = read(p)
    s, k = replace(s, README_OLD, README_NEW, "the times' also from the side (plan Section 156.14);")
    made += k
    if k:
        s = rewrap(s, "the times' also from the side (plan Section 156.14);")
    write(p, s)

    p = NOTES / "scripts_archive" / "README.md"
    s = read(p)
    row = next(ln for ln in s.split("\n") if ln.startswith("| `waterfall_webgl/notes_section156_13.py` |"))
    s, k = insert(s, row + "\n", ROWS, before=False, done="| `waterfall_webgl/notes_section156_14.py` |")
    made += k
    write(p, s)
    print(f"{made} edits made")


if __name__ == "__main__":
    main()
