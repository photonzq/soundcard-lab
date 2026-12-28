"""The notes for the picture of a plot panel as built, which commit_capture.py loads (EDITS): interfaces.md, Section 9.15
(new) and Section 8.2's upload (PNG among its kinds); plan Section 170.6 (the user's choices, as built, the checks);
frontend/README.md (a section on the pictures, and capture_check.py among the checks); the archive index.
"""

INTERFACES_9_15 = r"""### 9.15 The picture of a plot

A right-click on a plot takes a picture of it and opens a small menu at the pointer (`frontend/web/capture.js`;
framework_plan.md, Section 170). Shift with the right-click leaves the browser's own menu, and a right-click elsewhere
on a page is the browser's as before. Every page with plots loads `capture.js`, just before `header.js`.

**The picture.** What the plot's canvases hold, copied at their places into one canvas at the display's density
(`devicePixelRatio`) and in its theme, as shown: the plot's own canvas, or, while the plot is split into tiles
(framework_plan.md, Section 153), its visible tiles in the order they lie, up to the next plot's canvas; under low-power
drawing the plot area is enlarged from its own density, with the canvas's high-quality smoothing. A plot area that WebGL
draws is drawn once more from its last frame (`repaint` of `sgramgl.js`) and copied in the same task, since its buffer
is not preserved. Above the plot a bar in an 11 px font holds, line by line:

- the page's title, the panel's title (its heading's `h2`) and the date and time;
- the heading's values as shown: its visible elements of class `value` or `accent-text` and any marked
  `data-capture`, not those in buttons, links, labels, lists or information bubbles, nor one marked
  `data-capture="off"`, nor the cursor's readout;
- "Cursor:" and the plot's visible cursor readouts (`.cursor-readout` in the heading, or after it and before the next
  heading).

The cursor's lines that a page lays over the plot in HTML (`.trace-hair`, `.sg-gl-cursor`) are drawn into the picture,
dashed; those a page draws on the canvas are in the copy already.

**A right-click in a margin.** Outside the plot area (the margins `m` around `pw` by `ph`) the capture sends the canvas
a `pointerleave` of its own, which every page answers by hiding its cursor, and copies after the page's next drawing
(`ScmDisplay.nextDraw`, 400 ms at most), so that the picture holds no cursor on any page. A cursor that the user has
pinned with a click stays, as the page draws it. In the plot area the cursor stays where the click is.

**The menu.** The picture is taken at the right-click, before the pointer moves to the menu, which would hide the
cursor. The menu's items are enabled once the picture is ready; its status line, of a fixed height, shows the file's
name and then what was done:

- *Save picture*: the PNG downloaded as `PAGE-PLOT-YYYYMMDD-HHMMSS.png`, the plot named by its canvas's id (without the
  page's name when the id begins with it), in the characters the data folder's upload keeps;
- *Copy picture*: the PNG put on the clipboard (`navigator.clipboard.write`), offered only in a secure context, that
  is a page opened as `localhost` or `127.0.0.1`;
- *Save to the data folder*: the PNG sent to `POST /api/data/upload?dir=pictures&name=NAME` (Section 8.2), the
  gateway's answer shown.

Escape, a click elsewhere or leaving the window closes it. On a touch screen a long press gives the same event.

**For other code.** Each plot of both `Plot` classes (`plot.js`, and the lock-in page's own in `lockin.js`) puts itself
in `globalThis.ScmPlots`. `globalThis.ScmCapture.take(canvas, x, y)` gives the picture a right-click at `(x, y)` in the
canvas's CSS pixels would take, with its PNG as a data URL, its bar's lines and its file's name.

`frontend/checks/capture_check.py` checks it in a headless Edge (framework_plan.md, Section 170.6).

"""

INTERFACES = [
    ("""
## 10. Results computed by the engine: the results mapping
""", "\n" + INTERFACES_9_15 + """## 10. Results computed by the engine: the results mapping
"""),
    ("""  once whole. It takes WAV, RF64, CSV and text files. A `.json` file is read whole first, 16 MB at most, and goes by""",
     """  once whole. It takes WAV, RF64, CSV, text and PNG files (PNG: the pictures of the plots, Section 9.15). A `.json`
  file is read whole first, 16 MB at most, and goes by"""),
]

PLAN_170_6 = r"""
### 170.6 The user's choices, as built

The user asked for it to be built, with the page's name and the date and time in the bar in a small font, Shift with
the right-click for the browser's own menu, pinned cursors drawn, and the resolution and the theme as the display shows
them. "Build it", in answer to whether to build it with a right-click menu, was taken as a yes to the menu, with the
three items of 170.5.

**As built.**

- `frontend/web/capture.js` (new): the right-click, the picture, the bar, the cursor's lines and the menu
  (interfaces.md, Section 9.15). Every page with plots loads it just before `header.js`: right after `display.js`, where
  it was first put, `settings_check.js` and `replies_check.js` found the pages' order of scripts broken.
- `display.js`: `ScmDisplay.nextDraw(timeout)`, which resolves after the next drawing of any of the page's schedulers.
- `plot.js` and `lockin.js`: each `Plot` puts itself in `globalThis.ScmPlots`; the lock-in page has a `Plot` class of
  its own and does not load `plot.js`, which is why the capture is a file of its own.
- `sgramgl.js`: the WebGL area keeps its last frame's list, and `repaint()` draws it again. The frame's solid vertices
  stay in the buffer until the next frame's flush uploads others, so that the repaint is the frame shown;
  `preserveDrawingBuffer` stays false.
- `style.css`: the menu's layout, with the information bubbles' border and the browser's own popover colours.
- `gateway/src/files.cpp`: the data folder's upload takes PNG files; `files.html`'s Upload offers them too.

Two points differ from 170.5. The heading's values are found by a rule (class `value` or `accent-text`, any element
marked `data-capture`) rather than by a mark on every page, so that no page's heading needed an edit; `data-capture`
and `data-capture="off"` remain for a page that wants another choice. And a cursor readout inside a heading, as the FRA
page has, goes to the cursor's line, not among the heading's values. Under low-power drawing the plot area is enlarged
with the canvas's high-quality smoothing, which came closest to the browser's own enlargement.

**Checks.** `frontend/checks/capture_check.py` serves the pages without an engine or a gateway, with a stand-in for the
upload, in a headless Edge drawing on the processor (`--disable-gpu`), and compares each picture's plot with a
screenshot of the plot on the page; 29 checks, all passed:

- the main page's scope, one canvas: 0.00 % of its 1044 by 241 pixels differ from the screen by more than 24 of 255;
- the spectrogram in 2D with the cursor on its canvas: 0.00 % after a right-click in the plot area (the cursor's lines
  and the readouts the page lays over the plot left out of the comparison) and in a margin; the cursor's readout in the
  bar after the first and not after the second, and the page's own cursor hidden by the capture's `pointerleave`;
- the spectrogram drawn by WebGL with the software renderer, split, the WebGL plot area repainted for the copy:
  0.00 % in the plot area and in a margin; the cursor's two HTML lines drawn into the picture, which differs from the
  margin's along 54 % and 50 % of the cursor's column and row, as dashes do;
- split by low-power drawing at a density of 2, the picture of 2088 by 485 pixels: 0.46 % differ by more than 24, at the
  edges of the text that the enlarged plot area holds, against a limit of 0.5 %;
- the menu: opened by a right-click with the file's name, Save picture downloading that PNG, Save to the data folder
  sending it to `pictures/` and showing the answer, Escape closing it, and Shift with the right-click leaving it shut;
  Copy picture offered on `127.0.0.1`;
- the FRA page, whose cursor follows the pointer into the margins: the readout in the bar after a right-click in the
  plot area, none after one in the bottom margin, where the page showed its cursor;
- the lock-in page's strip chart, through its own `Plot` class: its title in the bar, the picture the canvas's size
  under the bar.

`gateway/checks/files_check.cpp` gained a PNG uploaded into `pictures/` and kept byte for byte, and the list of the
user's files with it, 526 checks, all passed. The 34 Node checks of `frontend/checks` pass. All were run on main with
these edits, in a folder of its own, and the gateway was built there without the optional libraries, with no compiler
warning.
"""

PLAN = [
    ("""- *A pinned cursor in a margin's picture.* Kept, being the user's own choice, or left out like a cursor that follows
  the pointer.
""", """- *A pinned cursor in a margin's picture.* Kept, being the user's own choice, or left out like a cursor that follows
  the pointer.
""" + PLAN_170_6),
]

README_SECTION = """## Pictures of the plots

A right-click on a plot takes its picture and opens a small menu: **Save picture** downloads it as a PNG, **Copy
picture** puts it on the clipboard (when the page is opened on the gateway's own computer, as `localhost` or
`127.0.0.1`), and **Save to the data folder** keeps it in the data folder's `pictures` folder, which the Files page
lists. The picture is the plot as shown, at the screen's resolution and in its theme, under a bar with the page's name,
the panel's title, the date and time, the heading's values and, after a right-click in the plot area, the cursor's
readout; a right-click in a margin gives a picture without the cursor. Shift with the right-click opens the browser's
own menu (`notes/framework/interfaces.md`, Section 9.15).

"""

README = [
    ("""## What runs where
""", README_SECTION + """## What runs where
"""),
    ("""the software renderer the graphics processor's pictures. Screenshots go to `--out DIR`.
""", """the software renderer the graphics processor's pictures. Screenshots go to `--out DIR`.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\capture_check.py
```

serves the pages without an engine or a gateway, with a stand-in for the data folder's upload, and checks the picture
of a plot (interfaces note, Section 9.15; framework plan, Section 170) in a headless Edge drawing on the processor: each
picture's plot must match a screenshot of the plot on the page (the main page's scope, its spectrogram in 2D, drawn by
WebGL with the software renderer, and split by low-power drawing at a density of 2), the cursor's readout must be in
the bar after a right-click in the plot area and not after one in a margin, also on the FRA page, the menu must save,
send to the upload and close, Shift with the right-click must leave it shut, and the lock-in page's own plots must give
pictures too. Pictures and screenshots go to `--out DIR`.
"""),
]

INDEX = [
    ("""| `panel_screenshot/commit_section170_5.py` | Section 170.5, the user's suggestions (a bar with the heading and the cursor, a right-click that takes the picture, without the cursor from a margin), committed the same way. | Historical |
""", """| `panel_screenshot/commit_section170_5.py` | Section 170.5, the user's suggestions (a bar with the heading and the cursor, a right-click that takes the picture, without the cursor from a margin), committed the same way. | Historical |
| `panel_screenshot/commit_capture.py` | The picture of a plot as built: `frontend/web/capture.js` and `frontend/checks/capture_check.py` with the edits of the shared files (display.js, plot.js, lockin.js, sgramgl.js, style.css, the 13 pages, files.html, the gateway's upload and its check); its `export` writes main with the edits to a folder for a clean build and the checks. | Historical |
| `panel_screenshot/capture_notes.py` | The notes that `commit_capture.py` takes in: interfaces.md Sections 9.15 and 8.2, plan Section 170.6, the frontend README, these rows. | Historical |
"""),
]

EDITS = {
    "notes/framework/interfaces.md": INTERFACES,
    "notes/framework/framework_plan.md": PLAN,
    "frontend/README.md": README,
    "notes/framework/scripts_archive/README.md": INDEX,
}
