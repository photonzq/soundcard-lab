"""Plan Section 170.13 (the 3D waterfall's picture: its labels drawn by WebGL, and its settings in the bar), put after
170.12 before Section 171; interfaces.md, Section 9.15, the page text marked data-plot-text and the waterfall's two
lines; and the scripts' rows at the end of scripts_archive/README.md. Exact replacements found once; the files keep
their line ends.

    python edit_wf_picture_notes.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

SECTION = """### 170.13 The 3D waterfall's picture: its labels drawn by WebGL, and its settings in the bar

**Why.** The user found that a picture of the 3D waterfall drawn by WebGL lost its axis labels, and asked that the
waterfall's picture carry a useful bar with its settings at the top, as the main page's plots have (170.7).

**What lost the labels.** Drawn by WebGL, the waterfall writes each label whose anchor lies inside the plot area as page
text, a `span` of class `wf-label` laid over the canvas (`waterfall.js`, `labelAdd`; Section 156.13), so that no 2D
canvas lies over the picture that WebGL draws; the labels in the margins go to the margins' canvases. The capture copies
the plot's canvases and draws the cursor's HTML lines (170.6), so a picture held the margins' labels and none of those
inside the plot area: in the oblique view the five labels that lie there, in the perspective view all of them, since
there every label stands at its projected place inside the plot area. Drawn in 2D, the labels are on the canvas, and
the pictures held them. A comparison of the whole plot with a screenshot did not see the loss: the labels' pixels are
0.04 % (oblique) and 0.20 % (perspective) of the plot's, under the 0.5 % it allows. Within the labels' own boxes, 18 %
and 26 % of the pixels differed.

**The fix.** A page marks the text it lays over a plot in HTML with the attribute `data-plot-text`, in the canvas's
parent, and the capture draws each such element shown at its box, in its font and colour, its font box centred in the
element's box as the page lays out a line (`capture.js`, `htmlTexts` and `compose`); `waterfall.js` marks its labels.
The capture draws them on a transparent canvas first and lays that over the picture: on the picture's own canvas,
which is opaque, the browser smooths text with coloured fringes, where it smooths the page's text and the plots' own
canvases in grey.

**The bar.** The waterfall gives `captureInfo` (170.7) both lines, from the last frame drawn:

- Settings: the rows (the input, the FFT's length and window) and the slices (those held of the stack's number, their
  spacing and the stack's span, as the side panel's lines give them), the view (oblique at its angle as drawn, or
  perspective, and the Height) and how the slices are drawn and coloured, for example "Settings: Input 1, 4096-point
  FFT, Hann · 40 of 60 slices 42.7 ms apart, over 2.52 s · perspective view, height 55 % · filled, in the channel's
  colour";
- Shown: the ranges of X (the frequency axis drawn, logarithmic or linear), Y (the level scale's Bottom and Top in the
  units shown, or the amplitudes on a linear Level axis) and Z (the slices' ages drawn), then the background
  subtracted as before (Section 172.7), for example "Shown: X 20 Hz to 24 kHz, logarithmic · Y -140 to 0 dBFS · Z 0 to
  2.517 s".

Before the first frame the Shown line is the background's alone, as before.

**Checks.** `frontend/checks/wf_capture_check.py` (new) draws the made-up rows in 2D (oblique) and by WebGL (oblique
and perspective), and compares the picture's plot with a screenshot and, drawn by WebGL, the labels' boxes alone: 0.0 %
of their pixels differ, against at most 10 %, where 18 % and 26 % differed before the fix. It also reads both lines of
the bar. All its checks pass on Windows; a browser without WebGL2 skips the WebGL parts with the reason
(`zoom_render_check.skip`). `waterfall_page_check.js` now asks that the Shown line end with the background's text, the
ranges coming first. `capture_check.py`, `waterfall_render_check.py`, `wf_gl_render_check.py` and the 36 Node checks
pass. In one of three runs the main page's low-power spectrogram at a density of 2 differed by 1.35 % in
`capture_check.py`, against its 0.5 %, and by 0.46 % in the other two runs, as on the code before this change: that
comparison lies close to its limit, and the change touches no part of that page.

"""

PLAN = [("## 171. The pages in Safari", SECTION + "## 171. The pages in Safari")]

IFACE = [
    ("""  delay's view and smoothing, the harmonics' source, the loop plot's range and critical point, the time response's
  kind, DC and span, the impulse's gate and view, the room's band and the STI's level sources (framework_plan.md,
  Section 170.10);""",
     """  delay's view and smoothing, the harmonics' source, the loop plot's range and critical point, the time response's
  kind, DC and span, the impulse's gate and view, the room's band and the STI's level sources (framework_plan.md,
  Section 170.10). The 3D waterfall's "Settings:" gives its rows and slices, its view and how the slices are drawn,
  and its "Shown:" the ranges of X, Y and Z drawn, then the background subtracted (framework_plan.md, Section
  170.13);"""),
    ("""The cursor's lines that a page lays over the plot in HTML (`.trace-hair`, `.sg-gl-cursor`) are drawn into the picture,
dashed; those a page draws on the canvas are in the copy already.""",
     """The cursor's lines that a page lays over the plot in HTML (`.trace-hair`, `.sg-gl-cursor`) are drawn into the picture,
dashed; those a page draws on the canvas are in the copy already. Text that a page lays over the plot in HTML, marked
with the attribute `data-plot-text` in the canvas's parent (the 3D waterfall's labels over a plot area that WebGL
draws), is drawn into the picture at its place, in its font and colour (framework_plan.md, Section 170.13)."""),
]

ROWS = """
## The 3D waterfall's picture (`wf_picture/`, plan Section 170.13)

| Script | What it does | Output |
|---|---|---|
| `wf_picture/edit_wf_picture_notes.py` | Plan Section 170.13, interfaces.md Section 9.15 (the page text marked \
`data-plot-text`, the waterfall's two lines) and these rows. Argument: the repository root. | Historical |
| `wf_picture/label_zoom.py` | A label cropped from a picture and from the screenshot of `wf_capture_check.py`, \
enlarged one above the other, as the coloured fringes of text on the picture's opaque canvas were seen. Arguments: \
the check's output folder. | A PNG beside them |
"""


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "notes" / "framework" / "framework_plan.md", PLAN)
apply(ROOT / "notes" / "framework" / "interfaces.md", IFACE)
readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
text = readme.read_bytes().decode("utf-8").replace("\r\n", "\n")
if "`wf_picture/" in text or not text.endswith("\n"):
    sys.exit("README: the rows are there already, or no final newline")
last = text.rstrip("\n").split("\n")[-1] + "\n"  # the index's last row, found once: the rows go after it
if text.count(last) != 1:
    sys.exit("README: its last row is not found once")
apply(readme, [(last, last + ROWS)])
