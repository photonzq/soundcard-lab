"""The documents of the 3D window drawn by WebGL2 and its perspective view, as built (framework_plan.md,
Section 156.13):

- framework_plan.md: the user's choices at the end of Section 156.12; Section 156.13, the build, what the render check
  found and what each check shows; Section 156.14, the one choice the build raised (the perspective view's labels
  where the stack hides their edge);
- interfaces.md: Section 9.14 (the Settings list), Section 35.4 (View, the WebGL drawing, the perspective view and its
  camera) and Section 35.5 (the checks);
- ui_audit.md: a section for the new controls;
- frontend/README.md: the 3D waterfall's bullet and the render check's entry;
- scripts_archive/README.md: the rows of this build's scripts.

Each edit is an anchored insertion or replacement that a second run finds made; the paragraphs it lengthens are
wrapped again at 120 characters by rewrap156.py's rule (never inside $...$).

    python notes_section156_13.py REPO
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rewrap156 import wrap  # noqa: E402

REPO = Path(sys.argv[1])
NOTES = REPO / "notes" / "framework"

PLAN_CHOICES = """\
**The user's choices.** The view is chosen by a list View in the Look panel, Oblique by default (Choice 1, (a)). The
camera turns as Choice 2 (a) says, and only while a button with a gimbal drawn on it, in the plot's heading, is
pressed, so that a drag or the wheel over the plot does nothing otherwise. The labels are page text at the projected
places of the ticks (Choice 3, (a)).

"""

PLAN_156_13 = r"""### 156.13 The 3D window drawn by WebGL2, with its perspective view, as built

The user's choices of Sections 156.11 and 156.12 are built on the branch `webgl-waterfall`, in a clone outside Drive
rather than a worktree, since git could not make a worktree's folder inside the Drive checkout's `.git`. What follows is
what was built, what the render check found and changed, and what each check shows.

**The choice of the drawing.** The Settings dialog's Display section has a list 3D waterfall drawing (`hdr-wfgl`) under
Spectrogram drawing, with the same three choices, kept with the display settings as `wf` (`display.js`), apart from the
spectrogram's `gl`. Automatic, the default, asks for WebGL2 with `failIfMajorPerformanceCaveat` and takes the 2D canvas
where the browser would draw WebGL on the processor; WebGL takes WebGL2 wherever it exists, a software renderer
included; 2D canvas never takes it. The window asks once for each kind whether WebGL2 can draw (`SgramGl.available`)
and changes its drawing when the setting changes in any tab.

**The plot area.** The window's plot is drawn in tiles, as the spectrogram's is with WebGL (Section 156.9): the plot
area is a canvas with a WebGL2 context made by `sgramgl.js` (`SgramGl.area`), asked here for a depth buffer and for
multisampling (`depth: true`, `antialias: true`), and the four margins are 2D canvases. The area records the 2D calls
the page makes in the plot area, as for the spectrogram; the renderer records its drawing as one more of them
(`area.custom`), so that the slices lie over the plot area's fill and the oblique view's floor, recorded before them,
and under what is recorded after them.

**The renderer** (`frontend/web/wf3dgl.js`, new):

- The levels. Each slice is reduced to the drawing's pixel columns by `Wf3d.levels` (`wf3d.js`), as the 2D drawing
  reduces it: the largest bin in a column, or the two around its centre interpolated, in dBFS before the offset. They
  are kept in a texture of $M + 1$ columns by `cap` rows (R32F, read with `texelFetch`) used as a ring, column $M$
  holding 1 for a slice that follows a break. A new slice is written into the ring as it comes and uploaded at the
  next draw, one `texSubImage2D` for each run of rows. A change of the columns, of the slices kept, or of the stack as
  a whole (Clear, a restart, the answer to the window's request) fills the ring again from the slices kept.
- The slices. One instance a place, the front first, with a depth test: the fills as a strip of $2(M + 2)$ vertices
  from the curve down to the baseline, then the lines as $6(M - 1)$ vertices, two triangles a segment. The vertex
  shader turns a level into a height by Top, Bottom, the floor, the offset and the linear rule of Eq. (301), so that a
  change of the scale uploads nothing. A line is $\max(1, \mathrm{round}(\mathrm{dpr}))$ device pixels wide on the
  screen, as the 2D drawing's, each segment made from its two projected ends and reaching half the width past an end
  inside the curve, so that the joins close. The colours are those of `Wf3d.styles`.
- The fills are pushed back by `polygonOffset` with a factor of 1 and 64 units of the depth buffer, so that a slice's
  own line stays on top of its fill; why 64 is said below.
- The oblique view takes the geometry of Eqs. (295) and (296) in device pixels of the plot area, as the 2D drawing
  does, and draws the slices past the front as well (the places of Eq. 369), so that the pile sinks out of the picture
  as in 2D; the depth of a slice falls from the back to the front in steps of $2/(\mathrm{places} + 1)$ in clip space.
  The floor and the labels are drawn as in 2D.

**The perspective view.**

- The box. The floor is 1 wide and 1 deep, $x$ from $-0.5$ to $0.5$ along the frequency axis and $z$ from $-0.5$, where
  the newest slice stands, to $0.5$; its height is the Height list's share $\eta$. The $n$ slices of the Z range stand
  $1/(n - 1)$ apart from the back; while the stack holds fewer, the front of the floor stays empty, as the oblique view
  leaves the front of its picture.
- The camera. It looks at the box's centre $(0, \eta/2, 0)$ with a field of view 35° high, from the distance at which
  the box's bounding sphere, of radius $R = \sqrt{0.5 + \eta^2/4}$, fills the narrower field:
  $d = s\,R/\sin(\min(35^\circ, \phi_h)/2)$, with $\phi_h$ the horizontal field of view at the plot area's aspect and
  $s$ the camera's zoom, 1 at the start. The near and far planes lie at $\max(0.01, d - 2R)$ and $d + 2R$.
- The columns are the plot area's width in device pixels, so that the levels hold the detail the screen can show at
  any turn; the oblique view keeps its own columns, and a change of the view fills the ring again.
- The floor's outline, a line across the floor at each frequency of the axis's grid, the level scale's vertical at the
  floor's front left corner and the ticks of the three scales are segments of a second program, drawn after the
  slices with the depth test, translucent where their colours are.
- The labels are page text (spans of the class `wf-label` over the plot), placed at the projected ticks as Choice 3
  (a) has them: the frequencies along the floor's front edge with Hz at its end, the levels beside the front left
  vertical with the unit above them, the times along the floor's right edge from the back slice's age. A frequency
  label that would overlap the one before it is left out, and a level or a time within 16 px of the one before; a
  label behind the camera or outside the plot area is hidden.
- The camera's controls. The gimbal button (`wf-gimbal`), in the plot's heading, is off when the window opens and
  shows its state by `aria-pressed`. While it is on, a drag over the plot turns the camera by 0.4° a pixel across and
  0.3° a pixel down (down looks more from above), all the way round and from 5° to 85° above the floor; a notch of
  the wheel moves it 10 % further or nearer, between 0.35 and 3 times the distance above; a double click, or Reset
  view (`wf-reset-view`) in the Look panel, brings back its start, 30° to the left of the front and 25° above the
  floor. The browser keeps the camera (`scm-wf-camera` in local storage) for the next time the window opens. Angle is
  disabled while the perspective view is drawn, and the gimbal button and Reset view are enabled only then.
- Where the drawing is 2D, Perspective is drawn oblique, and the message line under Clear says "Perspective needs the
  WebGL drawing, which this window does not have here (Settings, 3D waterfall drawing): drawn oblique."

**The labels in the oblique view.** The times at the slices' right ends, which lie inside the plot area, are page text
too when WebGL draws: the oblique view's label code draws through a stand-in for the plot's context that writes a text
anchored inside the plot area as a span and any other into the margins, so that no 2D canvas lies over the picture.

**A lost context**, or a renderer that cannot be made, goes back to the 2D drawing, which draws from the slices kept,
until the Settings list changes.

**What the render check found.** The first run of the render check (below) showed one slice's line pale along some 50
pixels in the oblique view drawn by WebGL, where the 2D canvas drew it whole. The fills had been pushed back by one
unit of the depth buffer; the depth interpolated at a sample rounds by a few units of the 24-bit buffer, and the line
lost samples to its own fill. With the fills pushed back by 64 units, $3.8 \times 10^{-6}$ of the depth range, the
line is whole (`scripts_archive/waterfall_webgl/wf_gl_depth_offset_probe.py`). That is far below the depth between two
slices, $1/(\mathrm{places} + 1)$ of the range in the oblique view and some $10^{-5}$ or more in the perspective view
with 200 slices and the camera at its nearest, so that no fill moves behind the slice behind it; in the perspective
view the change moved a few pixels by at most 14 of 255.

**The checks.**

- **In Node.** `display_check.js` checks the setting `wf`: Automatic by default, kept apart from `gl`, an unknown value
  taken as Automatic. `settings_check.js` checks the list, that it reaches `display.js` apart from Spectrogram drawing,
  and that a change from another page shows in it. `waterfall_page_check.js` runs the window's controls with the 2D
  drawing, as Node has no WebGL: the scripts in their order, the View list and the gimbal button, the controls'
  states, Perspective drawn oblique with every slice repainted and its message, the drag and the wheel doing nothing
  there, the camera's start and its limits, `Wf3d.levels` against the 2D drawing's heights in dB and linear (within
  $1.2 \times 10^{-8}$), the camera's projection (the box in view, the newest slice nearest from behind), the level
  ticks and the segments; 163 checks in all. All 32 page checks pass.
- **In a headless Edge.** `frontend/checks/wf_gl_render_check.py` serves the window without an engine or a gateway and
  posts it the made-up rows of `waterfall_render_check.py`, 43 slices. With the graphics processor allowed, Automatic
  draws by WebGL. In the oblique view 4.92 % of the plot area's pixels differ from the 2D drawing by more than 8 of 255
  and 0.33 % by more than 40, nearly all of them on the lines' edges, where four samples a pixel and the 2D canvas's
  own smoothing share a line's coverage between neighbouring pixels differently, and on the time labels, which the
  canvas smooths in colour and the page in grey. After a mean over 5 by 5 pixels, the labels left out, 43 pixels
  differ by more than 16 of 255; with the fills pushed back by one unit it was 814, and the check takes at most 200.
  The perspective view paints 20.9 % of the plot area and shows 22 labels, all inside the plot. The drag, the wheel,
  the double click and Reset view move the camera by exactly the amounts above, only with the gimbal on, and the
  browser keeps it. A lost context draws the stack in 2D, oblique, with the message, and WebGL chosen again draws by
  WebGL. With the drawing on the processor (`--disable-gpu`), Automatic draws in 2D, and WebGL draws with the software
  renderer the same pictures as the graphics processor, oblique and in perspective: no pixel differs after the mean,
  and pixel by pixel 0.001 % by at most 34 of 255. The 2D canvas drawn on the processor smooths its one-pixel lines
  lighter than the one drawn with the graphics processor (5496 pixels differ after the mean), so that comparison is
  printed and not checked.

**Not done.** The measurement of Choice 4 of Section 156.11 waits until the user asks for it, and the default stays
Automatic; the zoom window and the FRA page (case D2) draw in 2D as before. The scripts are in
`scripts_archive/waterfall_webgl/`: `edit_webgl_waterfall.py` made the changes to the existing files (`wf3dgl.js` and
the render check are new files), `wf_gl_depth_offset_probe.py` and `wf_gl_picture_compare.py` found the cause of the
pale line, and this subsection came from `notes_section156_13.py`.

### 156.14 The perspective view's labels where the stack hides their edge: one choice

The labels stand at fixed edges of the box, as Choice 3 (a) of Section 156.12 has them: the frequencies along the
floor's front edge, the levels at its front left corner, the times along its right edge. Page text is not hidden by
what lies in front of its place, so a label whose edge lies behind the stack is drawn over the slices. At the camera's
start, 30° to the left of the front, the floor's right edge lies behind the stack, and the times from 0.0 s to −1.5 s
stand over the slices; seen from behind, the frequencies and the level scale do. The labels' places are right, but
they show through the picture.

- (a) As built: the scales keep their edges, and a label shows over the slices where its edge lies behind them.
- (b) Each scale on the edge nearer the camera, so that its labels stay in front of the stack: the frequencies along
  the floor's front or back edge, whichever is nearer the camera; the times along its left or right edge, whichever is
  nearer; the level scale at the corner where those two edges meet. At the start the times move to the left edge and the
  other two stay; seen from behind, the frequencies move to the back edge and the levels to a back corner. The
  frequencies change edges when the camera passes 90° or −90°, the times when it passes 0° or 180°, and the ticks move
  with their labels. The three scales then start at one corner, where a label that would overlap one of another scale is
  left out.
- (c) As (a), with each label hidden while the slices cover its place, found by reading back the depth under it after
  each draw (`readPixels` of a few dozen pixels, which waits for the graphics processor at every frame while the camera
  turns), so that a scale whose edge lies behind the stack shows only the labels that are not covered.

Recommended: (b).

"""

INTERFACES_914 = """\
The 3D waterfall window has a list of its own beside this one, 3D waterfall drawing (`hdr-wfgl`, kept as `wf`), with
the same three choices and Automatic as the default, so that the two drawings can be set apart; Section 35.4 says what
it draws (framework_plan.md, Sections 156.11 to 156.13).

"""

INTERFACES_354 = """\
**Drawn by WebGL2** (framework_plan.md, Sections 156.11 to 156.13). The Settings dialog's 3D waterfall drawing
(Section 9.14) decides whether the window's slices are drawn by WebGL2: Automatic, the default, where the browser draws
WebGL on a graphics processor; WebGL wherever WebGL2 exists; 2D canvas never. With WebGL the plot is drawn in tiles,
the plot area a WebGL2 canvas with a depth buffer and multisampling (`sgramgl.js`, `SgramGl.area`) and the margins 2D
canvases with the labels, the units and the frame as before. Each slice's levels per pixel column (`Wf3d.levels`,
reduced as the heights above) are kept in a texture on the graphics processor, and every slice is drawn again at each
frame, its fill and its line as the 2D drawing draws them, a slice's line over its own fill and the slices in front
hiding those behind them by a depth test (`frontend/web/wf3dgl.js`). The times inside the plot area are page text
(spans of the class `wf-label`), so that no 2D canvas lies over the picture. A lost context, or a renderer that cannot
be made, goes back to the 2D drawing until the setting changes. The oblique view drawn by WebGL is the 2D drawing's
picture but for the smoothing of the edges.

**The perspective view.** View set to Perspective draws the stack as a box seen through a camera, where WebGL draws:
the floor as deep as it is wide with the frequency axis across it, the slices of the Z range standing $1/(n - 1)$ of
the depth apart from the newest at the back, each as high as its level's share of the scale times the box's height,
which Height sets as a share of the floor's width; a field of view of 35°, the box filling the plot area at the start.
Angle is disabled. The floor's outline, a line across it at each frequency of the axis's grid, the level scale's
vertical at the floor's front left corner and the ticks are drawn in the box; their labels are page text at the
projected ticks: the frequencies along the front edge, the levels beside the front left vertical, the times along the
right edge, each axis's unit at its end, a label that would crowd the one before it left out and one behind the camera
or outside the plot area hidden. The gimbal button in the plot's heading (`wf-gimbal`, `aria-pressed`) is enabled only
while the perspective view is drawn and is off when the window opens; while it is on, a drag over the plot turns the
camera by 0.4° a pixel across and 0.3° a pixel up and down, all the way round and from 5° to 85° above the floor, a
notch of the wheel moves it 10 % further or nearer (from 0.35 to 3 times its start), and a double click brings back its
start, 30° to the left of the front and 25° above the floor, as does Reset view (`wf-reset-view`, under View, enabled
with the gimbal button). The camera is kept in the browser (`scm-wf-camera`). Where the slices are drawn in 2D,
Perspective is drawn oblique and the message line says so.

"""

UI_AUDIT = """
## The 3D waterfall window's View list, gimbal button and Reset view (framework_plan.md, Section 156.13)

Section 156.13 added controls to the 3D waterfall window and a list to the Settings dialog; they were checked against
this audit's rules before they were merged, and none adds a finding.

- **The Settings dialog's 3D waterfall drawing** stands under Spectrogram drawing in the Display section, a label and
  a list of the same three choices; what each does is behind the section's information icon.
- **The View list** is the Look panel's last field, after Floor, with two short options, Oblique and Perspective; the
  panel's column of fields keeps its width, so that no field moves. Reset view stands under it in the panel's row of
  buttons, disabled unless the perspective view is drawn, as Angle is disabled while it is.
- **The gimbal button** stands at the right of the plot's heading, where the other pages' zoom tools stand
  (`zoom-tools`), with a drawn gimbal (a circle, two ellipses across it and a dot, in the text's colour) and a
  tooltip. It is a toggle whose state shows by `aria-pressed`, in the zoom tools' colours for a pressed button.
  Disabled, it keeps its place, so that the heading does not move when the view changes.
- **The labels** over the plot area are page text in the plot's font and label colour and do not take the pointer, so
  that a drag over a label turns the camera as a drag over the plot does.
- **The message** for Perspective drawn oblique joins the window's message line (`wf-message`, two lines, the whole
  text in its tooltip), so that the panel does not move.
- **What each control does** is behind the plot's and the Look panel's information icons; the visible text stays
  terse.

`waterfall_page_check.js` checks the controls' states with the 2D drawing, and `wf_gl_render_check.py` renders the
window in a headless Edge with the gimbal button pressed, the plot dragged and the wheel turned (plan Section 156.13).
"""

README_BULLET = ("Where WebGL draws (Settings, 3D waterfall drawing; Automatic takes it where the browser draws "
                 "WebGL on a graphics processor), every slice is drawn again at each frame from levels kept on the "
                 "graphics processor, and the Look panel's View can show the stack in perspective, a box turned by "
                 "dragging while the gimbal button in the plot's heading is on.")

README_CHECK = """```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\wf_gl_render_check.py
```

serves the 3D waterfall window the same way and draws it by WebGL2 and by the 2D canvas (interfaces note, Section 35.4;
framework plan, Section 156.13) in a headless Edge, first with the graphics processor allowed: Automatic must take
WebGL; the oblique view must look the same both ways after a mean over 5 by 5 pixels, the labels left out (at most 200
pixels differing by more than 16 of 255), with its times as page text; the perspective view must draw the stack with
its labels inside the plot; with the gimbal button off a drag and the wheel must leave the camera, and with it on they
must turn it 0.4° a pixel across and 0.3° down and move it 10 % a notch, a double click and Reset view bringing back
its start; a lost context must draw in 2D again, the perspective oblique and said so. Then with `--disable-gpu`:
Automatic must draw in 2D, and WebGL chosen must draw with the software renderer the graphics processor's pictures.
Screenshots go to `--out DIR`.

"""

ARCHIVE_ROWS = """| `waterfall_webgl/edit_webgl_waterfall.py` | Plan Section 156.13: every change of the existing files for the 3D window drawn by WebGL2 and its perspective view (`sgramgl.js`, `wf3d.js`, `waterfall.js`, `waterfall.html`, `display.js`, `settings.js` and three Node checks), as anchored replacements that a second run finds made; `wf3dgl.js` and `frontend/checks/wf_gl_render_check.py` are new files written whole. Argument: the repository root. | Historical |
| `waterfall_webgl/wf_gl_depth_offset_probe.py` | Plan Section 156.13: the window drawn by WebGL in a headless Edge with the fills pushed back by 1 or 64 depth units, against the 2D drawing (oblique) and against each other (perspective, three azimuths); `--cpu` saves the software renderer's and the processor's 2D pictures. Found that one unit left a slice's line pale. Arguments: a folder for the pictures, `--cpu`. | Printed |
| `waterfall_webgl/wf_gl_picture_compare.py` | Plan Section 156.13: the probe's pictures read closely: a line's coverage in quarters around the pale line, zooms, the oblique differences by size and place, the software renderer against the graphics processor. Argument: the probe's folder. | Printed |
| `waterfall_webgl/notes_section156_13.py` | The user's choices at the end of plan Section 156.12, Section 156.13 (the build and its checks), Section 156.14 (the labels' choice), `interfaces.md` Sections 9.14, 35.4 and 35.5, a section of `ui_audit.md`, `frontend/README.md` and these rows. Argument: the repository root. | Historical |
"""


def read(p):
    return p.read_text(encoding="utf-8")


def write(p, s):
    p.write_text(s, encoding="utf-8", newline="\n")


def flat(s):
    """s with its line breaks and the indents after them as single spaces, for finding text that was wrapped again."""
    return re.sub(r"[ ]*\n[ ]*", " ", s)


def insert(s, anchor, text, before=True, done=None):
    """text inserted before (or after) the one place anchor occurs, unless done (or text's first line) is there."""
    if flat(done or text.strip().split("\n")[0]) in flat(s):
        return s, 0
    assert s.count(anchor) == 1, (s.count(anchor), anchor[:60])
    i = s.index(anchor) + (0 if before else len(anchor))
    return s[:i] + text + s[i:], 1


def replace(s, old, new, done):
    """old replaced by new, unless done is there already (line breaks aside)."""
    if flat(done) in flat(s):
        return s, 0
    assert s.count(old) == 1, (s.count(old), old[:60])
    return s.replace(old, new), 1


def rewrap(s, anchor):
    """The paragraph or bullet holding anchor wrapped again at 120 characters (rewrap156.py's rule)."""
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        if not ln.strip():
            continue
        j = i
        bullet = ln.startswith("- ")
        if not (i == 0 or not lines[i - 1].strip() or bullet or (lines[i - 1].startswith("- ") is False and
                                                                 lines[i - 1].startswith("|"))):
            continue
        stops = ("|", "$$", "#", "- ", "```")
        while j + 1 < len(lines) and lines[j + 1].strip() and not lines[j + 1].startswith(stops):
            if bullet and not lines[j + 1].startswith("  "):
                break
            j += 1
        joined = " ".join(b.strip() for b in lines[i:j + 1])
        if anchor in joined:
            new = wrap(joined[2:], "-", "  ") if bullet else wrap(joined, "", "")  # "-": wrap adds the space
            return "\n".join(lines[:i] + new + lines[j + 1:])
    raise SystemExit(f"paragraph not found: {anchor}")


def main():
    made = 0
    # the plan
    p = NOTES / "framework_plan.md"
    s = read(p)
    anchor = "## 157. The 3D waterfall with the graphics processor allowed"
    s, k = insert(s, anchor, PLAN_CHOICES, done="Oblique by default (Choice 1, (a)).")
    made += k
    s, k = insert(s, anchor, PLAN_156_13, done="### 156.13 The 3D window drawn by WebGL2")
    made += k
    write(p, s)

    # the interfaces note
    p = NOTES / "interfaces.md"
    s = read(p)
    s, k = insert(s, "`frontend/checks/sgram_gl_render_check.py` checks the WebGL drawing against the 2D canvas",
                  INTERFACES_914, done="The 3D waterfall window has a list of its own beside this one")
    made += k
    s, k = replace(s, "in steps of 20 dB); in the\nRanges panel, X from and to",
                   "in steps of 20 dB); View (`wf-view`: `oblique`, the default, or `perspective`; below); in the\n"
                   "Ranges panel, X from and to", "View (`wf-view`: `oblique`, the default")
    made += k
    if k:
        s = rewrap(s, "View (`wf-view`: `oblique`, the default")
    s, k = insert(s, "### 35.5 Checks", INTERFACES_354, done="**Drawn by WebGL2** (framework_plan.md, Sections 156.11")
    made += k
    s, k = replace(s, "the geometry and design B's drawing calls)",
                   "the geometry, design B's drawing calls and the WebGL drawing's controls drawn in 2D)",
                   "design B's drawing calls and the WebGL drawing's controls drawn in 2D)")
    made += k
    s, k = replace(s, "the button and the rows reaching the window) and the\npage lists",
                   "the button and the rows reaching the window), `frontend/checks/wf_gl_render_check.py` (in a "
                   "headless Edge: the WebGL drawing against the 2D canvas, the perspective view and its camera, a "
                   "lost context and the software renderer; plan Section 156.13) and the\npage lists",
                   "`frontend/checks/wf_gl_render_check.py` (in a headless Edge")
    made += k
    if k:
        s = rewrap(s, "`frontend/checks/wf_gl_render_check.py` (in a headless Edge")
    write(p, s)

    # the audit
    p = NOTES / "ui_audit.md"
    s = read(p)
    if "## The 3D waterfall window's View list, gimbal button and Reset view" not in s:
        s = s.rstrip("\n") + "\n" + UI_AUDIT
        made += 1
    write(p, s)

    # the frontend's README
    p = REPO / "frontend" / "README.md"
    s = read(p)
    s, k = replace(s, "whatever the count. It closes with the main", "whatever the count. " + README_BULLET +
                   " It closes with the main", README_BULLET)
    made += k
    if k:
        s = rewrap(s, "the gimbal button in the plot's heading is on")
    s, k = insert(s, "```powershell\n& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\"
                     "spectrum_margin_render_check.py", README_CHECK, done="frontend\\checks\\wf_gl_render_check.py")
    made += k
    write(p, s)

    # the archive's index
    p = NOTES / "scripts_archive" / "README.md"
    s = read(p)
    row = next(ln for ln in s.split("\n") if ln.startswith("| `waterfall_webgl/notes_section156_12.py` |"))
    s, k = insert(s, row + "\n", ARCHIVE_ROWS, before=False, done="| `waterfall_webgl/notes_section156_13.py` |")
    made += k
    write(p, s)
    print(f"{made} edits made")


if __name__ == "__main__":
    main()
