"""The level scale beside the newest slice, the user's choices of framework_plan.md, Section 156.15, in the documents:

- framework_plan.md: the user's choices and the build at the end of Section 156.15;
- interfaces.md: Section 35.4's labels and perspective paragraphs, and Section 13.10's drawing paragraph;
- ui_audit.md: the level scale's item in the 3D waterfall's section;
- frontend/README.md: the render check's entry;
- scripts_archive/README.md: the rows of the change's scripts.

Anchored edits that a second run finds made, with notes_section156_13.py's helpers.

    python notes_section156_15_built.py REPO
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_section156_13 import insert, read, replace, rewrap, write  # noqa: E402

REPO = Path(sys.argv[1])
NOTES = REPO / "notes" / "framework"

PLAN = r"""**The user's choices.** Choice 1 (a), the oblique view's scale at the newest slice's right end; Choice 2 (a), the
perspective view's scale at the back end of the times' edge; Choice 3 (a), all three views; the work in a clone on C:,
as for Section 156.13.

**As built.** `Wf3d.drawLabels` draws the scale on the plot area's right edge, from the back slice's baseline ($y_0$ of
Eq. 296) to its full height, the ticks pointing into the right margin and the labels 6 px right of the plot area; a
label within 14 px of the back baseline is left out, so that the first time (the 3D waterfall window and the zoom
window's 3D view) or the first delay (the decay views, whose delays `fra_decay.js` draws beside the scale) keeps that
corner. The unit stands above the plot area, right-aligned at the scale, where `Plot.frame` puts a y unit: the back
slice's top lies at or near the plot area's top, at most $n - 2$ device pixels below it, since the step of Eq. (296)
is rounded down, so that there may be no room above the scale (in the render check's window, 1400 by 900 px with 60
slices, it lay 47 px below). The left margin keeps no labels; the slices past the front still sink out under it. In the
perspective view (`waterfall.js`) the level scale's vertical stands at the back end of the edge the times take
($z = -0.5$), its ticks along $x$ or out of the back along $z$, whichever is the longer on the screen; the times are
placed before the levels, so that a level label that would overlap the first time is the one left out.

`waterfall_page_check.js` checks the level labels right of the plot area at the back slice's heights, none within 14 px
of its baseline, the unit above the plot area at the scale and no label in the left margin; on a linear Level axis
from 0.2 to 0.5 FS, the label at the baseline (0.20) left out and 0.25 to 0.50 drawn; and the scale's corner at
$z = -0.5$ from five camera places, its ticks along $x$ from 30° and out of the back from 90° (170 checks in all; all 32
page checks pass). `wf_gl_render_check.py` finds the oblique view by WebGL as by the 2D canvas as before (43 pixels
after the mean, at most 200), and the level labels off the slices from 30° and from 95° (0 %); from −160°, where the
scale stands at the corner nearest the camera, in front of the stack, its labels lie over the slices' ends (printed,
not checked). `zoomspectrum_render_check.py` and `fra_decay_render_check.py` pass, and their screenshots show the scale
beside the newest slice and the first delay. The change was made by
`scripts_archive/waterfall_webgl/edit_level_scale.py`, and this text by `notes_section156_15_built.py`.

"""

LABELS_OLD = ("the level scale at the front slice's left edge, with the unit above it, in dB or, on a linear Level axis, "
              "as amplitudes")
LABELS_NEW = ("the level scale at the back slice's right end, where the times start (framework_plan.md, Section "
              "156.15): a line on the plot area's right edge from the back slice's baseline to its full height, its "
              "labels in the right margin, a label within 14 px of that baseline left out so that the first time keeps "
              "the corner, and the unit above the plot area at the scale; the levels in dB or, on a linear Level axis, "
              "as amplitudes")

PERSP_OLD = ("the times along its left or right edge, the level scale's vertical at the corner where those meet. Their "
             "labels are page text at the projected ticks, each a few pixels off its edge on the side away from the box, "
             "with each axis's unit; a label that would overlap one placed before it,")
PERSP_NEW = ("the times along its left or right edge, the level scale's vertical at the back end of the times' edge, "
             "where the time 0 stands (Section 156.15). Their labels are page text at the projected ticks, each a few "
             "pixels off its edge on the side away from the box, with each axis's unit; a label that would overlap one "
             "placed before it (the units first, then the frequencies, the times and the levels),")

DECAY_OLD = "its floor Level range below that (60 dB at first)."
DECAY_NEW = ("its floor Level range below that (60 dB at first); the level scale stands at the first slice's right end, "
             "where the delays start, as in the 3D waterfall window (Section 35.4).")

AUDIT_HEAD_OLD = ("## The 3D waterfall window's View list, gimbal button and Reset view (framework_plan.md, Sections "
                  "156.13 and 156.14)")
AUDIT_HEAD_NEW = ("## The 3D waterfall window's View list, gimbal button and Reset view (framework_plan.md, Sections "
                  "156.13 to 156.15)")
AUDIT_ANCHOR = "- **What each control does** is behind the plot's and the Look panel's information icons"
AUDIT_ITEM = ("- **The level scale** stands at the newest slice's right end in the three oblique views (plan Section 156.15): "
              "the right margin holds its labels above the corner where the time labels start, and its unit stands above "
              "the plot area at the scale, where the program puts a y axis's unit; the left margin holds no labels. A "
              "level label within 14 px of that corner is left out, so that the two scales never overlap, and nothing "
              "moves with the data.\n")

README_OLD = "the times' also\nfrom the side (plan Section 156.14);"
README_NEW = ("the times' also from the side (plan Section 156.14), the levels' from the start and the side (Section "
              "156.15);")

ROWS = """\
| `waterfall_webgl/edit_level_scale.py` | Plan Section 156.15: the level scale beside the newest slice, in `wf3d.js` (`Wf3d.drawLabels`, the three oblique views: the scale on the plot area's right edge from the back slice's baseline, its unit above the plot area), `waterfall.js` (the perspective view's scale at the back end of the times' edge) and the window's information text (`waterfall.html`). Argument: the repository root. | Historical |
| `waterfall_webgl/notes_section156_15_built.py` | The user's choices and the build at the end of plan Section 156.15, `interfaces.md` Sections 35.4 and 13.10, the audit's level scale, the render check's entry in `frontend/README.md` and these rows. Argument: the repository root. | Historical |
"""


def main():
    made = 0
    p = NOTES / "framework_plan.md"
    s = read(p)
    s, k = insert(s, "## 157. The 3D waterfall with the graphics processor allowed", PLAN,
                  done="Choice 1 (a), the oblique view's scale at the newest slice's right end")
    made += k
    write(p, s)

    p = NOTES / "interfaces.md"
    s = read(p)
    for old, new, anchor in ((LABELS_OLD, LABELS_NEW, "the level scale at the back slice's right end, where the times"),
                             (PERSP_OLD, PERSP_NEW, "the level scale's vertical at the back end of the times' edge"),
                             (DECAY_OLD, DECAY_NEW, "the level scale stands at the first slice's right end")):
        if anchor in " ".join(s.split()):
            continue
        flat = " ".join(s.split("\n"))
        assert flat.count(old) == 1, (flat.count(old), old[:50])
        # the paragraph holding old, its lines joined, old replaced, the paragraph wrapped again
        i = flat.index(old)
        start = s.rfind("\n\n", 0, i) + 2
        end = s.index("\n\n", i)
        para = " ".join(s[start:end].split("\n"))
        s = s[:start] + para.replace(old, new) + s[end:]
        s = rewrap(s, anchor)
        made += 1
    write(p, s)

    p = NOTES / "ui_audit.md"
    s = read(p)
    s, k = replace(s, AUDIT_HEAD_OLD, AUDIT_HEAD_NEW, AUDIT_HEAD_NEW)
    made += k
    s, k = insert(s, AUDIT_ANCHOR, AUDIT_ITEM, done="- **The level scale** stands at the newest slice's right end")
    made += k
    if k:
        s = rewrap(s, "- **The level scale** stands at the newest slice's right end")
    write(p, s)

    p = REPO / "frontend" / "README.md"
    s = read(p)
    s, k = replace(s, README_OLD, README_NEW, "the levels' from the start and the side (Section 156.15);")
    made += k
    if k:
        s = rewrap(s, "the levels' from the start and the side (Section 156.15);")
    write(p, s)

    p = NOTES / "scripts_archive" / "README.md"
    s = read(p)
    row = next(ln for ln in s.split("\n") if ln.startswith("| `waterfall_webgl/notes_section156_15.py` |"))
    s, k = insert(s, row + "\n", ROWS, before=False, done="| `waterfall_webgl/notes_section156_15_built.py` |")
    made += k
    write(p, s)
    print(f"{made} edits made")


if __name__ == "__main__":
    main()
