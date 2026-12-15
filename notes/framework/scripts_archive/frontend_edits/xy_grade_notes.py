r"""Notes of the X-Y window's colour grading in the engine and its scale controls (framework_plan.md, Section 76.7,
appended after Section 76.6, the last of the file: Eq. 278, Table 161, Figure 183; interfaces.md, Section 33.5 after
Section 33.4, the table rows of Section 33.2 and a paragraph of Section 33.4, the kinds of Sections 8 and 10, the view
`xy_persist`, the layout version and the slot directory's size; frontend/README.md, the X-Y bullet). Each anchor must
occur exactly once. Argument: the repository root.

    python xy_grade_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
NOTES = ROOT / "notes" / "framework"


def patch(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {path.name}")


S767 = r"""

### 76.7 The colour grading in the engine, and the heading's scale controls

The user chose the engine's grading (Section 76.6, Figure 181), asked for a slot of its own in the results mapping, and
asked for the independent ranges to have the scale controls of the other plots: − and + around the value in force, and
Auto (`interfaces.md`, Section 9.2). This section records what was built; the contract is `interfaces.md`, Section 33.5.

**The engine.** A persistence state of its own (`PERSIST_XY` in `engine/src/persistence.h`; `Live.xy`) takes every
piece of input the live processor reads, after the input filter as the scope shows it, and adds it to one picture by
Eq. (274) with the per-sample rule (`persist_add_xy`). A piece is joined to the one before, the line from the earlier
piece's last frame to its first drawn as within one piece, unless a break lies between them. The weights fade in seconds
of capture, as the scope's persistence does with a length in seconds, and the picture is published on the same
schedule, at most `--persist-rate` pictures a second of capture while frames are added. It needs no trigger and no
scope trace, so it counts every frame of the stream at any span. Code 49 (`CMD_XY_PERSIST_SET`) carries the picture's
size, the two channels, both ranges in FS, the length, the rate and a tag; the engine keeps the setting and sets it
again after a reopen of the input. The results mapping is of layout version 7, with an eleventh slot after the others,
slot 10 (`xy_persist`, kind 11), of one picture of up to 1600 by 800 bytes: two buffers of
$256 + 4 \times 320\,000 = 1\,280\,256$ bytes and a control block of 64, 2 560 576 bytes more in the mapping. Adding a
piece costs one line walk per frame and one step per pixel crossed; a picture costs one pass over its rows touched, as
the scope's persistence does (`interfaces.md`, Section 24.4).

**The gateway and the main page.** The X–Y window's settings go with its hellos to the main page, which sends a change
to the gateway as the message `xy_persist`, and sends it off when the window goes. The gateway keeps them, sends code
49 with a tag of its own, sends it again to every engine it finds (off as well), and forwards each picture of the
latest tag to the pages that ask for the view `xy_persist` as a binary message of kind 9. Kind 9 is laid out as the
scope's persistence pictures (kind 7) with one picture, zero-run coded and deflated by the same builder
(`picture_frame`). The main page asks for that view while the window's persistence is on, decodes the pictures with its
own persistence code and posts their bytes on to the window. While the window is open, the main page now also asks
for the scope's traces with its tab hidden, so that the window keeps its traces when the main page is minimised; before,
a hidden main page stopped them.

**The window.** The Persistence panel offers Off, 0.5 s, 2 s, 10 s and Infinite, the Y input's colour or a colour map,
and Clear. The picture covers the axes drawn. Its size is the plot area's in CSS pixels, the width rounded down to a
multiple of 4 and both held within 16 to 1600 by 16 to 800: 528 by 466 for a plot area of 530 by 466 px. Its ranges are
the axes divided by each channel's factor, so that a zoom, a new range or a new window size starts the picture again at
the view, sharp. Each change of the settings is numbered, and a picture of older settings is not shown. The picture
replaces the trace, coloured and faded with time by the main page's rules (`interfaces.md`, Section 24.5). With the
persistence on, a trace of minima and maxima, which cannot be drawn, still sets the auto ranges, so the persistence
works at any span.

**The scale controls.** The heading has an x and a y control, as the other plots have: Auto, or ± a value about zero
stepping through 1, 2 and 5 times a power of ten in the axis's unit, from $10^{-9}$ to 10, as the Lock-in page's y
scale does. On equal scales the two act as one, as the user chose: a value $v$ sets the plot's shorter axis, and the
longer one follows at 1:1,

$$
h_\mathrm{long} = v \, \frac{\max(W, H)}{\min(W, H)} , \tag{278}
$$

where $W$ by $H$ is the plot area in pixels and $h_\mathrm{long}$ the longer axis's half-range, which its box shows. For
$v = 0.5$ FS on a plot area of 530 by 466 px, $h_\mathrm{long} = 0.5 \times 530 / 466 = 0.569$ FS (Figure 183). The
side panel's Range is From the heading or By hand. By hand serves ranges not centred on zero; the boxes then show each
axis's half-width, and a press of − or + returns to the heading's scales, the pressed axis stepping from its half-width
and the other set to the value at or above its own. Another unit on either axis sets both back to Auto.

![Figure 183](figures/xy_window_scale_controls.png)

*Figure 183. The X–Y window's heading on equal scales after one step down on y: the shorter axis (y) at ±0.5 FS, the
longer (x) at ±0.569 FS by Eq. (278), and the Persistence panel. The pages served statically, with a synthetic trace.
Screenshot: `scripts_archive/frontend_edits/xy_window_shots.py`.*

The checks are in Table 161. None of them runs the window, the main page, the gateway and an engine together with a
signal. The gateway's `engine_link_check` was not run: it opens the engine's real directory, so it could meet an engine
that another session is testing with.

*Table 161. The checks of the engine's colour grading and of the scale controls.*

| Check | Case | Measured | Expected |
|---|---|---|---|
| `dsp_checks`, `check_xy_persistence` | A circle of 0.5 FS, 4800 frames, on 64 by 64 pixels over ±1 FS | The hits add up to 4799 (error $3 \times 10^{-12}$); 124 pixels lit, each centre at most 0.557 px from the circle; the centre dark; the brightest byte 255 | 4799 intervals; at most half a diagonal, 0.707 px |
| | The same in ten joined pieces; a break before the sixth; a piece that does not follow on | The same picture (largest difference 0); 4798; 958 | One run's; one interval fewer; two pieces of 479 |
| | A run wholly right of the picture | No hits | None |
| | Length 2 s: a run at 1 s and one at 3 s | All hits over $4799 \times 256$: 1 (error $2 \times 10^{-16}$); the fade 2 s after the latest run 1/255 | The later run weighs 255 times as much |
| | Channel 3 of 2; an empty range along x; a range along y the wrong way round | All three refused | Refused |
| `core_checks`, `check_live_xy_persist` | 1 s of the test tone on two channels π/4 apart, through the live processor and the mapping | One picture, kind 11; 48 000 frames counted; the hits add up to 47 999 (error $2 \times 10^{-11}$); each lit centre at most 0.722 px from the ellipse; $x_0 = -0.5$, $dx = 0.01$ FS | Every interval, joined across the pieces; at most half a diagonal and the noise |
| `command_checks` | The mapping's slots | 11; slot 10 of kind 11, one picture, 320 000 units, starting where slot 9 ends | Slot 10 after the others |
| `layout_check.py` | `scm_client/layout.py` against the compiled headers | 252 comparisons, 0 problems; results version 7 | |
| `main_check` (gateway) | Code 49 for settings on, infinite, off and 8 rows | Every argument as set; off for the last two | |
| `page_logic_check.js` | The main page's relay, 13 checks | The settings sent once; the views; a zero-run coded picture of kind 9 posted with its bytes decoded and handed over; the scope's view with the tab hidden; off at a hello without settings and when the window goes | |
| `xy_window_shots.py` | The window, served statically | The controls on independent and equal scales and from By hand as above and Eq. (278); the settings sent with the plot's size and the axes; a posted picture in the Y input's colour (227, 0, 140) exactly and in viridis's brightest entry (253, 231, 37); its colour 0.99 s later (248, 190, 226), index 65 of 255 over white, where 1.00 s gives index 64; an older picture not shown; a zoom and Clear numbering new settings; no page error | |
"""

S335 = r"""### 33.5 The persistence, computed in the engine

The window's colour-graded picture of every frame (plan, Section 76.7) is computed in the engine and travels through
the gateway and the main page.

**Window to main page.** The hello carries `grade`: null while the persistence is off, or `{on: true, length_by:
"seconds" | "infinite", length, width, height, x, y, x_range: [lo, hi], y_range: [lo, hi], seq}`. The size is the
plot area's in CSS pixels, the width rounded down to a multiple of 4, both within 16 to 1600 by 16 to 800; `x` and `y`
are the inputs from 0, the ranges are the axes drawn divided by each input's factor (FS), and `seq` is the window's
number for these settings. The window says hello at once when they change.

**Main page to gateway.** At a hello whose `grade` differs from the one sent last, `{"type": "xy_persist", ...}` with its
fields; `{"type": "xy_persist", "on": false}` when the window's persistence goes off or the window goes. The views
message has `xy_persist` true while it is on. A page that connects again sends the settings again at the next hello.

**Gateway to engine.** Code 49, with a new tag at each setting, at the gateway's `--persist-rate`, and to every engine
the gateway finds, off as well:

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 49 | `XY_PERSIST_SET` | `iargs[0]` width $W$ (16 to 1600, a multiple of 4), `iargs[1]` height $H$ (16 to 800), `iargs[2]` bit 0 on, `iargs[3]` the channels $x + 256 y$; `args[0]` the length in seconds (0 or less: infinite), `args[1]` pictures per second of capture (0.5 to 100; 0 gives 10), `args[2]` and `args[3]` X's range, `args[4]` a tag that the pictures carry back, `args[5]` and `args[6]` Y's range (FS) | `results[0]`: the generation | Takes the settings and clears the picture; without bit 0 the picture is off and its buffer freed. Refused (`result_code` 3, the reason in `reply`) for a size or a rate out of range, a length that is not a number, a channel the stream does not have, or an empty range. The engine keeps the last settings and sets them again after a reopen of the input |

**The slot.** Slot 10, `xy_persist`, of kind 11 (`RES_XY_PERSIST`), layout version 7: one picture of $W H$ bytes, row
by row from the top, each byte $b = \mathrm{round}(255\sqrt{h/h_\mathrm{max}})$ of the pixel's weighted hits $h$
(Section 24.2); `points` $W H / 4$, `x0` the lower end of X's range and `dx` one column's width (FS); and
`PersistResultInfo` at byte 152 as in Section 24.4, with `records` the frames counted and `skipped` and `dropped` 0.
Every piece of input the live processor reads, after the input filter, is added, its column from X's value and its row
from Y's (plan, Eq. 274), by the per-sample rule, joined to the piece before unless a break lies between them; the
weights are in seconds of capture. The slot is published as the persistence slot is (Section 24.4).

**Gateway to page.** Binary messages of kind 9 to the pages that ask for the view `xy_persist`, laid out as those of
kind 7 (Section 24.5) with `channels` 1 and the window's `seq`, sent only when they carry the latest tag. A picture sent
again from the gateway's cache is aged as one of kind 7 is. The state message has `xy_persist`: the settings, `message`
(the engine's reply) and the latest picture's `records`.

**Main page to window.** `scm-xy-picture`, with the picture decoded and inflated:

| Field | Meaning |
|---|---|
| `w`, `h` | The picture's size in pixels |
| `bytes` | A `Uint8Array` of `w` × `h` bytes, row by row from the top, handed over (transferred) |
| `fade`, `rate` | $F$ at the picture's publication and $\lambda$ per second (Section 24.5) |
| `rowFirst`, `rowEnd` | The rows touched; every byte outside them is 0 |
| `generation`, `records` | As the slot has them |
| `seq` | The window's number for the settings |
| `x0`, `dx` | The lower end of X's range and one column's width (FS) |

The trace messages carry `gradeMessage`, the gateway's `xy_persist.message` while the persistence is on.

**The window.** It shows a picture only while the picture carries its latest `seq`, stretched to the plot area in place
of the trace, through the colour tables and the fade of Section 24.5, in the Y input's colour or the colour map chosen;
the fade stops while the plots are held. With the persistence on, a trace of minima and maxima sets only the auto
ranges.

"""

patch(NOTES / "framework_plan.md", [
    ("""*Figure 182. Colour grading in the window: each trace the main page posts added to a picture of the window's own;
the gateway's one trace per pass limits what is counted (Eq. 275). Drawing: as Figure 181.*
""",
     """*Figure 182. Colour grading in the window: each trace the main page posts added to a picture of the window's own;
the gateway's one trace per pass limits what is counted (Eq. 275). Drawing: as Figure 181.*""" + S767),
])

patch(NOTES / "interfaces.md", [
    ("""| `scm-xy-hello` | The window to the main page (`window.opener`) | Once a second, from when the window has loaded | None |""",
     """| `scm-xy-hello` | The window to the main page (`window.opener`) | Once a second, from when the window has loaded, and at once when its persistence's settings change | `grade` (Section 33.5) |"""),
    ("""| `scm-xy-trace` | The main page to the window | With every scope trace while the window counts as open, and at once at the first hello | Below |""",
     """| `scm-xy-trace` | The main page to the window | With every scope trace while the window counts as open, and at once at the first hello | Below |
| `scm-xy-picture` | The main page to the window | With every X–Y picture while the window's persistence is on | Section 33.5 |"""),
    ("""| `stopped`, `held` | The scope is stopped; the display is held (Hold), as the main page marks its plots |""",
     """| `stopped`, `held` | The scope is stopped; the display is held (Hold), as the main page marks its plots |
| `gradeMessage` | The gateway's reply about the window's persistence while it is on (Section 33.5), or empty |"""),
    ("""line, the main page's state first, then the note on units. The plot is marked held or stopped as the scope is, and
"no new trace for 3 s" from the hello after 3 s without a trace.
""",
     """line, the main page's state first, then the note on units. The plot is marked held or stopped as the scope is, and
"no new trace for 3 s" from the hello after 3 s without a trace.

The heading's scale controls (Section 9.2), x and y (`xy-x-scale-dn`, `-val`, `-up`, `-auto`, and the same for y):
Auto, or ± a value $v$ about zero in the axis's unit, $v$ from $10^{-9}$ to 10 in steps of 1, 2 and 5 times a power of
ten, not kept in the browser; on equal scales one value for the shorter axis, the longer one at 1:1 (plan, Eq. 278),
its box showing its own half-range. Range `auto` is labelled From the heading; while Range is `hand`, the boxes show the
four values' half-widths, and a press of − or + sets Range to `auto`, the pressed axis stepping from its half-width and
the other at the value at or above its own. The Persistence panel (Section 33.5): `xy-persist` (`off`, `0.5`, `2`, `10`
or `inf`), `xy-colour` (`channel` or `map`) and `xy-cmap` (viridis, magma, inferno or cividis), kept in the browser,
and Clear, which numbers the same settings anew so that the engine starts the picture again.

""" + S335),
    ("""7 the scope's persistence picture (Section 24.5), 8 the histogram of the samples (Section 29) |""",
     """7 the scope's persistence picture (Section 24.5), 8 the histogram of the samples (Section 29), 9 the X–Y window's picture (Section 33.5) |"""),
    ("""the main page asks for no `scope`, `spectrum` or `persist`, whose newest frame is all it would draw, and for them again when the tab shows; the spectrogram's rows and the readout keep coming (Section 24.5) |""",
     """the main page asks for no `scope`, `spectrum` or `persist`, whose newest frame is all it would draw, and for them again when the tab shows; the spectrogram's rows and the readout keep coming (Section 24.5). While the X–Y window is open the main page asks for `scope` with its tab hidden too, and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5) |"""),
    ("""version 4 gave the `fra` slot an eleventh row, the SNR, and the `impulse` slot a second channel, the noise impulse, Section 13) |""",
     """version 4 gave the `fra` slot an eleventh row, the SNR, and the `impulse` slot a second channel, the noise impulse, Section 13; version 5 added slot 9, `scope_average`, Section 31; version 6 carries the stepped-sine table in windows, plan Section 57; version 7 added slot 10, `xy_persist`, after the others, Section 33.5). The current version is 7 |"""),
    ("""| 64 | `slots` | 9 × 64 bytes | The slot directory below |""",
     """| 64 | `slots` | 11 × 64 bytes (`kMaxResultSlots`) | The slot directory below |"""),
    ("""8 the scope's persistence (Section 24.4), 9 harmonics (Section 26.2) |""",
     """8 the scope's persistence (Section 24.4), 9 harmonics (Section 26.2), 10 the scope's triggered average (Section 31), 11 the X–Y picture (Section 33.5) |"""),
])

patch(ROOT / "frontend" / "README.md", [
    ("""  of each axis and their correlation. While it is open the main page asks for every frame of the span, which comes
  whole up to 131 072 frames (2.7 s at 48 kHz). It closes with the main page (`notes/framework/interfaces.md`,
  Section 33).""",
     """  of each axis and their correlation, with x and y scale controls in its heading (Auto, or ± a 1-2-5 value; on equal
  scales the two act as one). While it is open the main page asks for every frame of the span, which comes whole up to
  131 072 frames (2.7 s at 48 kHz). Its Persistence panel shows the engine's colour-graded picture of every frame of
  the stream at any span, faded over 0.5 s, 2 s or 10 s or kept, in the Y input's colour or a colour map. It closes
  with the main page (`notes/framework/interfaces.md`, Section 33)."""),
])
