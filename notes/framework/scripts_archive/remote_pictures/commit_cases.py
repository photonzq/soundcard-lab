"""Plan Section 50.13: pictures of the plots for a program (where each plot is drawn, what a program can take today, four
ways to give it a picture, as cases for the user), and this folder's row in the archive index. Commits HEAD's blobs of
the plan and the index plus these edits, and this script from its working file, through the procedure of
../remote_fra_example/commit_example.py (a temporary index, update-ref guarded by the old HEAD). Run from the
repository's root:

    python commit_cases.py <commit message file> notes/framework/scripts_archive/remote_pictures/commit_cases.py
"""
import importlib.util
import os

SECTION = r"""### 50.13 Pictures of the plots for a program

The user asked whether a program could get pictures of the plots on request, as screenshots, expecting that this is
hard without running a browser and suggesting the pictures that the engine already makes, the scope's persistence
among them, as the case that may work without one. What follows is where each plot is drawn, what a program can take
today, and four ways to give it a picture, as cases for the user.

**Where the plots are drawn.** The pages draw every plot: its frame, grid, tick labels and units, and the traces or
colours inside. Most plots are the class `Plot` of `frontend/web/plot.js`, on one 2D canvas, or, under low-power
drawing, on five canvases side by side, the plot area's and the four margins' (Section 153), the plot area's drawn by
WebGL2 for the spectrogram and the 3D waterfall (`sgramgl.js`, Section 156.9). The X-Y window, the 3D window, the
meters and the lock-in draw some plots on canvases of their own (`xy.js`, `wf3d.js`, `meters.js`, `lockin.js`). The
gateway draws nothing: it sends numbers. Two results are pictures already when they leave the engine, the scope's
persistence (kind 7; interfaces.md, Sections 24.4 and 24.5) and the X-Y picture (kind 9; interfaces.md, Section
33.5): a byte per pixel and channel, the hits of a pixel scaled to 0 to 255, at the size the page asked for. The
gateway codes their zero runs and, built with zlib-ng, deflates them. The histogram (kind 8) and the spectrogram's
rows (kind 3) are numbers that the page colours.

**What a program can take today.** The remote page asks for the views `persist` and `xy_persist` as a page does, and
`GET /api/v1/traces/persist` answers with the newest persistence picture byte for byte as the pages get it
(interfaces.md, Section 39.4). A program takes the scope's persistence in four steps:

1. It asks for the view, `{"type": "views", "persist": true}`, with the default views it does not want set to false.
2. It sets the persistence as the main page does, with the picture's size and each channel's level range in full
   scale: `{"type": "persist", "on": true, "count": "record", "length_by": "records", "length": 32, "width": 800,
   "height": 400, "ranges": [[-1, 1], [-1, 1]], "seq": 7}`.
3. It follows `GET /api/v1/traces/persist?after=N&wait=S` until a picture carries its `seq`, the 64-bit float at byte
   56; a picture of other settings carries another.
4. It reads the picture. After the 32-byte header come the width, the height, the generation and the flags as 32-bit
   unsigned integers (bytes 32 to 47) and the traces counted and the `seq` as 64-bit floats (bytes 48 to 63). With the
   header's flag bit 17 come 24 bytes more (the fade $F$, the rate $\lambda$, the first and the end row) and with bit
   19 eight more (what the picture holds), so that the bytes start at 96 when the gateway sets both, as it does on
   every picture. With bit 18 the bytes are inflated first (`zlib.decompress` in Python), and with bit 16 their zero
   runs are then expanded: tokens of the number of zero bytes and the number of literal bytes, each an unsigned
   LEB128, then the literal bytes, until the $C\,W\,H$ bytes of $C$ channels are filled. Channel $c$'s picture is the
   $W \times H$ bytes from byte $c\,W\,H$ on, row by row from the top.

With matplotlib, `imshow` draws each channel's bytes over the extent from $x_0$ to $x_0 + W\,dx$ in seconds from the
trigger and over the level range in full scale, in the channel's colour with the opacity $b/255$ of a byte $b$, or
through a colour map, and the program's own axes give the ticks, the labels and the units at any size. That is the
persistence screen as a plot of the program's own, with no change in the gateway. The X-Y picture is taken the same
way with `xy_persist` (its settings in interfaces.md, Section 33.5).

Three things go with it. No example decodes a picture yet, and interfaces.md, Section 39.5 points to Sections 24.5
and 33.5 for the layout without showing the decoding. The settings are the instrument's, not the program's: the main
page draws a picture only while it carries the page's own latest `seq`, so an open browser page's persistence stays
empty while the program's settings are in force, until the page sends its own again (it does when its plot's size or
range changes, and on Clear persistence), which then replace the program's. With one program at a time as one remote
page (Section 50.3) this is the expected behaviour. And the persistence that a program switches on stays on after
the program ends, with the engine counting every trace's hits, as the views stay (Section 50.12): the program
switches it off at its end, as it asks for no views.

A spectrogram is harder to take as a picture from today's routes. The remote page keeps the newest message under
each name (interfaces.md, Section 39.4) and the spectrogram's rows come as a stream of messages, so a program that
follows `traces/spectrogram` sees every row only while it asks at least as often as the messages come; a message
that came between two of its requests is missed.

**Four ways to give a program a picture.**

1. *The engine's pictures as data, with no change in the gateway.* An example program, `rest_persist_example.py`,
   sets the persistence, takes the picture, decodes it and draws it with axes, and switches the persistence off at
   its end; a paragraph in interfaces.md, Section 39.5 gives the decoding with the few lines of Python that do it;
   the stand-in check and the live check are extended for it. It gives the persistence and the X-Y picture with the
   program's own axes, not the browser's look, and needs numpy and matplotlib in the program, as the other examples
   do.
2. *A PNG of an engine picture from the gateway.* A route `GET /api/v1/pictures/persist.png` (and `xy_persist.png`)
   at which the gateway colours the newest picture as the main page does, each channel in its colour with the
   opacity $b/255$, or through the colour map, over the plot's background, and writes it as a PNG: deflated by
   zlib-ng where the gateway is built with it, else in stored blocks. The CRC-32 that PNG needs is in
   `gateway/src/record_zip.cpp` already, and Adler-32 is a few lines. The picture is the plot area alone, since the
   gateway has no font to draw ticks and labels with; the answer's headers can give $x_0$, $dx$ and the ranges so
   that a caller labels it. The colours are copies of the pages' (`--ch1` to `--ch4` of `style.css`, the colour maps
   of `colormaps.js`) and must be kept in step with them. It serves a caller without numpy: `curl`, a shell script,
   LabVIEW, or a page of another site that shows the picture in an `<img>`.
3. *An open browser page captures its own plot.* At a program's request the gateway asks a page that shows the plot
   for a picture. The page draws the plot, copies its canvases (the plot's own, or its five tiles at their places)
   into one canvas at the screen's density, makes a PNG of it (`toBlob`) and returns it, and the gateway answers the
   program with it. Everything drawn on a canvas comes out as the user sees it, the axes and labels included, for
   every plot: the spectrogram, the 3D waterfall, the FRA's and the impedance's plots. It needs a browser page open
   and showing that plot, else the request fails with a message. A page in a background tab draws nothing while
   hidden, since the browser stops its animation frames, so the page draws before it copies. A plot area drawn by
   WebGL must be copied in the same task that drew it, since `sgramgl.js` asks for `preserveDrawingBuffer: false`
   and the buffer reads empty afterwards. What a page lays over a plot as HTML (the cursor's readout, the zoom
   rectangle, the headings) is not on a canvas and not in the picture. A page sends the gateway text only over its
   WebSocket (`ws_data` in `gateway/src/server.cpp` reads text frames), so the PNG comes back by an HTTP POST or as
   base64 text. When two pages show the plot, the gateway picks one, which is a choice to make. The work: the
   request's forwarding and its answer with a time limit in the gateway, a capture function in `plot.js` and one for
   each plot drawn outside `Plot`, and checks in headless Edge.
4. *A browser run by the program.* A program opens the main page in a headless browser of its own, for example
   Playwright for Python driving the installed Edge, and takes a screenshot of a plot's element. Nothing in the
   program changes. That browser's page is one more page on the gateway: it asks for its views and sends its own
   persistence settings, its plot's size, as any page does, and it costs the browser's memory and a few seconds'
   start for each program. This is the browser route that the user set aside; it is listed as the one way that needs
   no change at all.

**A suggestion.** The first way costs least and gives the persistence and the X-Y picture with proper axes; the
second adds a picture for callers without numpy; the third is the only one that gives exactly what a page shows, and
only while a page is open. The user chooses which, if any, to build.

"""

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""
## 51. Eight additions on what the program already computes
""",
         "\n" + SECTION + """## 51. Eight additions on what the program already computes
"""),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""guarded by the old HEAD. Run from the repository's root. | Historical |
| `measure_table/` |""",
         """guarded by the old HEAD. Run from the repository's root. | Historical |
| `remote_pictures/` | `../framework_plan.md`, Section 50.13: pictures of the plots for a program (where each plot is drawn, what a program can take today, four ways to give it a picture, as cases for the user). `commit_cases.py` commits it with this row from HEAD's blobs, through `../remote_fra_example/commit_example.py`'s procedure. Run from the repository's root. | Historical |
| `measure_table/` |"""),
    ],
}

spec = importlib.util.spec_from_file_location(
    "commit_example",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
