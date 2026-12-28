"""Plan Section 170.5, the user's two suggestions for the picture of a plot panel: a bar above the picture with the
heading and the cursor's readout, and a right-click that takes the picture, without the cursor when the click is in a
margin. A late subsection of Section 170, adding no numbered item; and this script's row in the archive index.
Commits HEAD's blobs of the plan and the index plus these edits, and this script, through the procedure of
../remote_fra_example/commit_example.py. Run from the repository's root:

    python commit_section170_5.py <commit message file> <own path> ...
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))

END_170_4 = """- *The theme.* As shown, dark in the dark theme; or always light, for printing, which needs the plot drawn again in
  the light theme's colours.
"""

SECTION = r"""
### 170.5 The user's suggestions: a bar with the heading and the cursor, and a right-click that takes the picture

The user suggested two additions: that the heading and the cursor be added to the picture, in a bar above the
captured canvases, and that the picture be taken by a right-click, working in the plot's margins too, so that a picture
need not show the cursor.

**A right-click in a margin means no cursor, on some pages already and on the others by the capture.** The plot's own
canvas receives the right-click in the plot area and in the margins alike, also while the plot is split, since the
five canvases over it let the pointer through (170.1), so one listener on each `Plot`'s canvas serves every plot. The
pages differ in where their cursor shows. The main page shows it only for a pointer inside the plot area, and hides
it when the pointer leaves (`pointermove` and `pointerleave` in `frontend/web/app.js`); the X-Y window empties its
readout outside the plot area (`cursorText` in `xy.js`); the Sweeps page's cursor takes only the points inside the
plot area. The FRA page follows the pointer's frequency over the whole width of the canvas, its margins included,
clamped to the first and the last point (`fra.js`), and the correlation page its lag likewise (`correlation.js`). So
that a right-click in a margin gives a picture without the cursor on every page, the capture sends the canvas a
`pointerleave` of its own before it copies. Every page answers that by hiding its cursor (`moveCursor(null)` in
`fra.js`, `hoverX = null` in `correlation.js`, `hover = null` in `app.js`) and asking for a drawing, and the capture
copies after that drawing; the pointer's next movement brings the cursor back. A right-click in the plot area
leaves the cursor at the click, with its lines and its readout. A cursor that the user has pinned with a click, as
the Impedance page allows (`pinned` in `impedance.js`), does not follow the pointer and stays in a margin's picture
unless the capture is told to leave it out.

**The picture is taken at the right-click, not when a menu item is chosen.** A menu opened at the pointer takes the
pointer off the canvas as soon as it moves to an item, and the page then hides the cursor and its readout. The
capture therefore takes the canvases, the cursor's place and the readouts' text when the right-click comes, and a
menu only says what to do with the picture. The copy waits for the page's next drawing where the cursor had to be
hidden first, and for the next `flush` with a WebGL plot area: one frame of the display, while the pointer is still at
the click.

**The bar above the picture.** The capture draws a band of the plot's width above the copied canvases, in the page's
font and the theme's colours, one or two lines cut with an ellipsis where too long:

- the panel's title, the text of its heading's `h2`;
- the heading's values as shown: the visible elements of class `value`, the marks such as "filtered", and readouts
  such as the persistence's count of traces; not its buttons, links, inputs or information bubbles. The pages differ
  in what their headings hold, so the elements that go into the bar would carry a mark of their own (a `data-capture`
  attribute) rather than follow a rule that guesses;
- the cursor's readout, when the right-click came in the plot area: the text of the plot's `cursor-readout` element
  (33 of them on 7 pages, such as `scope-cursor` and `spec-cursor` on the main page).

**The cursor's lines.** Where a page draws the cursor's lines on the canvas, as the main page does for the
spectrogram drawn in 2D (`crosshair` in `app.js`), they are in the copied canvas already. Where they are HTML, as for
the main page's scope and spectrum (the `trace-hair` elements) and over a WebGL plot area (`.sg-gl-cursor`), the
capture draws them at their places, dashed as on the screen, from the elements' positions.

**The menu.** A right-click on a plot opens a small menu at the pointer instead of the browser's own, built as the
information bubbles are (a popover holding buttons in the system's style); Escape or a click elsewhere closes it. Its
items, as the user chooses:

- *Save picture*: the PNG downloaded by the browser (way 3);
- *Copy picture*: the PNG put on the clipboard (`navigator.clipboard.write`), which browsers allow only in a secure
  context. The pages are one on the gateway's own computer, opened as `localhost` or `127.0.0.1`, and not when opened
  from another computer over plain HTTP, where the item would be left out;
- *Save to the data folder*: the PNG sent to the gateway's upload (way 4).

The browser's own menu stays on the rest of the page, and could be kept on a plot too for a right-click with Shift
held. On a touch screen a long press gives the same right-click event in Chromium's browsers; a download inside the
Android app's WebView depends on the app's handling of downloads, where copying or the data folder would serve.

**What the two additions take.** The bar and the cursor's lines, about 60 lines in the capture; the menu, about 60
lines and its style; the `data-capture` marks on the headings, a small edit on each page that has values in its
headings; a check that the bar holds the title and the readouts, and that a right-click in a margin gives no cursor.
With way 3 this stays a medium change, all of it in the pages. Figure 494 shows the capture without the bar.

**The choices these add.**

- *The menu or none.* A menu with the items above; or a right-click that saves at once, with a short note in the
  page's status, which spares a click but takes the browser's menu away from the plots without a choice.
- *The menu's items.* Save picture, Copy picture and Save to the data folder, or some of them.
- *What else goes into the bar.* The title, the heading's values and the cursor's readout, as suggested; and perhaps
  the page's name and the date and time of the picture, which the file's name already holds.
- *Shift with the right-click.* The browser's own menu on a plot with Shift held, or never on a plot.
- *A pinned cursor in a margin's picture.* Kept, being the user's own choice, or left out like a cursor that follows
  the pointer.
"""

ROW = """| `panel_screenshot/commit_section170.py` | Section 170, the figure, the scripts and these rows, committed from HEAD's blobs through `../remote_fra_example/commit_example.py`'s procedure. | Historical |
"""

EDITS = {
    "notes/framework/framework_plan.md": [(END_170_4, END_170_4 + SECTION)],
    "notes/framework/scripts_archive/README.md": [
        (ROW, ROW + """| `panel_screenshot/commit_section170_5.py` | Section 170.5, the user's suggestions (a bar with the heading and the cursor, a right-click that takes the picture, without the cursor from a margin), committed the same way. | Historical |
"""),
    ],
}

spec = importlib.util.spec_from_file_location(
    "commit_example", os.path.join(HERE, "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
