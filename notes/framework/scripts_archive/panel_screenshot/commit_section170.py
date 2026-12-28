"""Plan Section 170, a picture of a plot panel (an assessment, notes only, the user's question how hard a "screenshot"
of the panels would be), with Table 395 and Figure 494; and this folder's rows at the end of the archive index.
Commits HEAD's blobs of the plan and the index plus these edits, and the figure, its script and this script from their
files, through the procedure of ../remote_fra_example/commit_example.py. Run from the repository's root:

    python commit_section170.py <commit message file> <own path> ...
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))

SECTION = r"""
## 170. A picture of a plot panel: the page can copy its own canvases into a PNG, while the heading and the cursor are HTML and stay out

The user asked how hard a "screenshot" of the panels would be, a picture of a plot dumped from its canvas, and said it
could be left to the user's own screenshots if it were too hard. It is not too hard: every plot is drawn by one class,
on canvases that a page can copy, and the one part that needs care, the plot area that WebGL draws, can be copied in
the task that draws it. What follows is what a panel is drawn on (170.1), five ways to a picture (170.2), what the
page's own capture takes (170.3) and the choices it leaves (170.4). This is an assessment; nothing is built.

### 170.1 A panel's plot is drawn on canvases, its heading and cursor in HTML

The pages hold 53 canvases on 13 pages, and the class `Plot` of `frontend/web/plot.js` draws the plots on them
(`new Plot` appears 41 times in 18 scripts). Everything `Plot` and the pages draw goes onto the canvases: the frame,
the grid, the tick labels and units, the traces, the legend (`plotLegend`), and the banners for held plots, stale data
and messages (`held`, `stale`, `message`). What a panel shows in HTML is not on a canvas: the heading (`.plot-head`,
with the title, the information icon and the Save buttons, and readouts such as the persistence's count of traces),
the cursor's readout and hairline (`scope-cursor` and `scope-hair` on the main page, `.sg-gl-cursor` over a plot area
that WebGL draws), and the zoom rectangle while it is dragged (`.zoom-rect`).

A plot is one 2D canvas, or five canvases side by side (Section 153): the four margins at the screen's density and the
plot area at `ScmDisplay.pixelRatio()`, which is 1 under low-power drawing. It is split so under low-power drawing on a
screen denser than one pixel per CSS pixel, and always when WebGL draws its plot area. The plot's own canvas then stays
in the layout for the pointer, with an opacity of 0, and is not drawn on; the five canvases let the pointer through
(`pointer-events: none`). By default low-power drawing is off, and the spectrogram and the 3D views are drawn by WebGL
wherever the graphics processor allows it without a major performance caveat (the display settings' "automatic",
`sgGlApply` in `frontend/web/app.js`, and `waterfall.js` likewise). The 3D views of the waterfall page and of the zoom
window draw through the same WebGL area (`wf3d.js`, `wf3dgl.js`).

The WebGL area asks for `preserveDrawingBuffer: false` (`sgramgl.js`). Once the browser has shown a frame it may clear
the canvas's buffer, so a copy taken later, by `drawImage` or `toBlob`, can come out blank. A copy taken in the same
task that drew the frame holds it. The area draws each frame at its `flush`, after recording the page's calls.

![Figure 494](figures/framework_panel_capture.png)

*Figure 494. What a picture of a plot panel taken by the page itself would hold. The plot draws on one 2D canvas, or,
split, on four 2D margins and a plot area that WebGL draws for the spectrogram and the 3D views; the capture copies them
at their places into one canvas at the screen's density and makes a PNG, which the browser downloads or the gateway's
upload keeps in the data folder. The heading and the cursor's readout, hairline and zoom rectangle are the page's HTML
and stay out.*

### 170.2 Five ways to a picture, from one's own screenshot to the page's own capture

Table 395 sets the ways side by side. The first two need nothing built. A screenshot taken by hand, with Windows'
Snipping Tool (Win + Shift + S) or the browser's own capture of a part of the page, holds the panel exactly as it is
seen, heading and cursor included, at the screen's resolution and cropped by hand. Whether the browser offers its own
"Save image as" in a plot's context menu was not checked here. Where it does, it saves the canvas under the pointer,
which is the whole plot while the plot is one canvas, and the hidden canvas, blank or out of date, while the plot is
split: under low-power drawing, and for the spectrogram and the 3D views drawn by WebGL as they are by default.

*Table 395. Five ways to a picture of a plot panel: what the picture holds, what each way takes, and its limits.*

| Way | What the picture holds | What it takes | Its limits |
|---|---|---|---|
| 1. One's own screenshot | The panel as seen, heading and cursor included | Nothing: Windows' Snipping Tool, or the browser's own capture | By hand; the screen's resolution; cropped by hand |
| 2. The browser's "Save image as" on a plot | The canvas under the pointer | Nothing, where the browser offers it on a canvas (not checked here) | A split plot gives its hidden canvas, blank or out of date: every plot under low-power drawing, and the WebGL spectrogram and 3D views by default |
| 3. A Save PNG button on each panel, the file downloaded | The plot's canvases copied at their places: frame, labels, units, legend, traces, banners | A capture in `plot.js`, a copy of the WebGL area within its `flush`, a button beside each plot's heading, a render check in headless Edge | No heading, cursor or zoom rectangle; under low-power drawing the plot area at its lower density; the file lands in the browser's download folder, on the computer that shows the page |
| 4. The same, kept in the data folder | As way 3 | Way 3, and the gateway's upload (Section 86.18) taking PNG files into a folder of their own | The file lands on the gateway's computer with the recordings and snapshots, and the Files page lists it |
| 5. The whole panel, HTML included, drawn by the page | The panel as seen, heading and readouts included | A library that draws the page's HTML again into a canvas, or the browser's screen capture (`getDisplayMedia`) | A large library that draws some styles wrongly, or a prompt to choose a screen or tab at every capture; not proposed |

### 170.3 What the page's own capture takes

Way 3 is a small to medium change, all of it in the pages, and way 4 adds one kind of file to the gateway's upload;
nothing changes in the engine.

- *The capture* (`Plot.capture` in `plot.js`, about 50 lines). An output canvas of the plot's CSS size times the
  screen's density, filled with the plot's backdrop. Without tiles the plot's canvas is drawn into it; with tiles each
  tile is drawn at its place relative to the plot's canvas (`getBoundingClientRect`), scaled to the output's density,
  so that the margins keep their sharpness and the plot area, under low-power drawing, is enlarged from its own.
- *The WebGL area* (about 30 lines in `sgramgl.js` and `plot.js`). The capture asks the page to draw the plot (the
  page's `requestDraw`), and the area copies the tiles into the output at the end of its next `flush`, in the same
  task, before the browser may clear the buffer; a promise then resolves with the picture. Asking for
  `preserveDrawingBuffer: true` instead would keep every frame for a copy, at a cost on every frame drawn that has not
  been measured, so it is not proposed.
- *The file.* `toBlob("image/png")`, named by the page, the plot and the time, such as
  `index-scope-20261227-143012.png`; downloaded through a link with a `download` name (way 3), or sent to
  `POST /api/data/upload` (way 4), whose kinds then include PNG.
- *The button.* One beside each plot's heading, about 50 on 13 pages, set up by one shared helper that finds the plot's
  heading from its canvas, so that the pages' HTML changes little and every button has its room from the start.
- *The checks.* A render check in headless Edge, as the other render checks: the PNG's pixels against the canvases'
  for a plot that is one canvas, a split plot and a WebGL plot area, and the file's name.

### 170.4 The choices it leaves

- *Which way.* Leave the pictures to one's own screenshots (way 1, nothing built), or build way 3, way 4, or both.
- *The button.* A text button, "Save PNG", beside the panel's other Save buttons; or an icon button in the heading,
  explained by its hover text.
- *A title in the picture.* As the canvases hold it, without the heading; or with a band above the plot that the
  capture writes, holding the panel's title, the page and the time.
- *The density.* As shown: the screen's density, and under low-power drawing the plot area at its own. Or the plot
  drawn once more at the screen's density, or at twice it, for the capture, which costs a second drawing and the
  tiles laid out again.
- *The theme.* As shown, dark in the dark theme; or always light, for printing, which needs the plot drawn again in
  the light theme's colours.
"""

INDEX_ROWS = """
## A picture of a plot panel (`panel_screenshot/`, plan Section 170)

| Script | What it does | Output |
|---|---|---|
| `panel_screenshot/fig_panel_capture.py` | Figure 494: what a picture of a plot panel taken by the page itself would hold, a flow diagram with `flow_style.py` whose layout check passes. | `figures/framework_panel_capture.png` |
| `panel_screenshot/commit_section170.py` | Section 170, the figure, the scripts and these rows, committed from HEAD's blobs through `../remote_fra_example/commit_example.py`'s procedure. | Historical |
"""

LAST_ROW = """| `import_results/commit_section169.py` | Section 169, the figure, the scripts and these rows, committed through a temporary index. | Historical |
"""

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""- *Z, the ZMA file's place.* Z1, Z2 or both.
""", """- *Z, the ZMA file's place.* Z1, Z2 or both.
""" + SECTION),
    ],
    "notes/framework/scripts_archive/README.md": [(LAST_ROW, LAST_ROW + INDEX_ROWS)],
}

spec = importlib.util.spec_from_file_location(
    "commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
