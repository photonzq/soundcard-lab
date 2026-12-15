r"""Notes of the X-Y window's end-to-end check on this computer and of what it changed (framework_plan.md, Section
76.8, appended after Section 76.7; its table and figure take the next free numbers, read from the plan when this
runs; the Persistence panel's sentence of Section 76.7 brought to the buttons; interfaces.md, Sections 33.2 and 33.4;
the archive README's rows). Each anchor must occur exactly once. Argument: the repository root.

    python xy_e2e_notes.py <repository root>"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
NOTES = ROOT / "notes" / "framework"


def load(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(path, s, crlf):
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"wrote {path.name}")


def sub(s, old, new, name):
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{name}: anchor found {n} times: {old[:90]!r}")
    return s.replace(old, new)


plan = NOTES / "framework_plan.md"
s, crlf = load(plan)
for tag in ("tag{276}", "tag{284}"):  # the equations the section cites, as they are numbered now
    if s.count(tag) != 1:
        raise SystemExit(f"the plan has {s.count(tag)} of {tag}: renumbered since; bring the citations up to date")
TABLE = max(int(x) for x in re.findall(r"^\*Table (\d+)\.", s, re.M)) + 1
FIGURE = max(int(x) for x in re.findall(r"!\[Figure (\d+)\]", s)) + 1
print(f"Section 76.8 takes Table {TABLE} and Figure {FIGURE}")
if "### 76.8" in s:
    raise SystemExit("Section 76.8 is there already")
end = "### 76.7 The colour grading in the engine, and the heading's scale controls"
if s.count(end) != 1 or "\n## " in s[s.index(end):] or "\n### 77" in s[s.index(end):]:
    raise SystemExit("Section 76.7 is not the end of the plan as expected")

S768 = rf"""

### 76.8 The end-to-end check on this computer, and what it changed

The user asked for an end-to-end check of the X–Y window on this computer, whose only audio devices are the Surface's
own speakers and stereo microphones, and chose a tone through the speakers, of at most 30 s. The check,
`frontend/checks/xy_live_check.py`, starts the engine (shared input and output) and the gateway, built from main in
folders apart from the shared builds (`scripts_archive/frontend_edits/xy_e2e_build.cmd`). It opens the main page in a
headless Edge, sets a span of 10 ms and opens the X–Y window from the scope's button. It checks the window silently
first; then it plays a 1 kHz tone at −20 dBFS through the speakers into the microphones, an acoustic loopback, turns
the persistence on and checks the engine's picture; then, silent again, it turns the persistence off, reloads the main
page and closes it.

**What the first runs found.**

- Auto ranges restarted the picture. The microphones' signal changes from trace to trace with the room's noise and
  reverberation, each new fit of an axis numbers new settings, and the engine starts the picture again for each. Clear
  found 12 000 frames counted 1 s after the start before it, a quarter of a second of input, and the picture of a 2 s
  length rarely showed; with the axes held by a zoom it drew as designed. The user chose to hold the axes. On fixes each
  axis on Auto at the 1-2-5 value at or above its extent from zero, $\max(|a|, |b|)$ of the range $[a, b]$ Auto drew
  last, so that the range held contains the trace even off centre. On equal scales the one value $v$ for the shorter
  axis is the 1-2-5 value at or above $\max(e_s, e_l \min(W, H)/\max(W, H))$, $e_s$ and $e_l$ being the shorter and the
  longer axis's extents, which holds both axes by Eq. (284). The picture then starts again only on a deliberate change:
  a step, Auto pressed again, a zoom, By hand, another input or a new window size. As the user asked, the persistence
  has three buttons, On, Off and Clear, beside a Length list. Clear also sets the heading's axes back to Auto, fits
  them afresh without the last fit's hysteresis, and holds that fit; with By hand it only starts the picture again.
- The window did not close when the main page closed. Edge gives `window.opener` as null once the opener is closed, so
  the window took itself for one not opened from the main page: it closed once it relied instead on whether it had an
  opener when it loaded, which it now keeps.
- The panel's line showed the engine's reply "X-Y picture set" in place of the frames counted. It now counts the
  frames once a picture of the settings in force has come, and shows the reply only until then.
- Headless Edge opened the window 774 px wide rather than 980 px, and the heading's zoom buttons and two scale controls
  overflowed the plot's panel, which then scrolled sideways. The X–Y window's heading now wraps onto a second line when
  the window is narrow. The longer axis's box, "±0.0214 FS", did not fit its 9 characters; both boxes are 11 wide.
- Two of the check's own measures were wrong. The newest trace can be newer than the newest picture (pictures come 10 a
  second, traces up to 30), so a noisy sample may lie on a pixel that has no hit yet: the check now asks for 99 % of
  the samples on lit pixels. The frames counted per second, read at the moments the check asked the window, were skewed
  by pictures read some time after they came: they are now the slope of a straight line, by least squares, through the
  pictures' arrivals.

The last run passed every check (Table {TABLE}); the tone played 12.5 s. Figure {FIGURE} shows its picture. On held the
axes at ±0.02 FS on the shorter axis, the 1-2-5 value just above the tone's fit, so the noise's peaks reach the edges;
one press of + would give ±0.05 FS.

*Table {TABLE}. The end-to-end check of the X–Y window on this computer (`xy_live_check.py`; the Surface's speakers and
microphones at 48 kHz, a 1 kHz tone at −20 dBFS).*

| Check | Measured | Expected |
|---|---|---|
| Each trace of a span of 10 ms | 480 points of 480 frames, not minima and maxima | Every frame (Eq. 276) |
| Equal scales, silent | $8.18 \times 10^{{-5}}$ FS per pixel on both axes | One unit per pixel |
| The heading in a window 774 px wide | The plots' section 432 px of content in 432 px | No sideways scroll |
| The picture's size and X range | 340 by 318 for the settings' 340 by 318; $x_0 = -0.0213836$ FS, 340 columns of 0.000125786 FS | The settings' |
| The brightest byte and the fade rate | 255; 2.7706 per second | 255; $\ln 255 / 2$ s $= 2.7706$ per second |
| The axes held with the tone | One settings number over 3 s | No new start |
| Frames counted per second | 48 049 at 48 000 Hz, from 31 pictures in 3 s | The input's rate, within 5 % |
| The newest trace on lit pixels | 479 of 480 samples | At least 99 % |
| A zoom | The new picture's $x_0 = -0.0106918$ FS, the view's left | The view |
| Clear | 48 000 frames counted, then 4800; the axes fitted afresh and held at ±0.02 FS | Counted afresh; held |
| Off | `state.xy_persist.on` false at the gateway | Off |
| A reload of the main page | The window's traces came again, its message line empty | The window kept |
| Page errors | None in either page | None |
| The main page closed | The window closed itself within 5 s | Closed with it |

![Figure {FIGURE}](figures/xy_window_live_persistence.png)

*Figure {FIGURE}. The X–Y window in the end-to-end check: the Surface's two microphones recording a 1 kHz tone from its
speakers, colour-graded by the engine from every frame of the last 2 s (297 600 frames counted since On) through
viridis, on equal scales held at ±0.02 FS on the shorter axis, in a window 774 px wide. Screenshot:
`frontend/checks/xy_live_check.py`.*

The check does not cover an electrical loopback with a known figure: two tones 90° apart cabled from the E2x2's
outputs to its inputs would draw a circle to check the picture against. Nor does it hide the main page's tab, which
headless Edge does not do; that case is checked in `frontend/checks/page_logic_check.js`.
"""
s = s.rstrip("\n") + "\n" + S768
s = sub(s, "The Persistence panel offers Off, 0.5 s, 2 s, 10 s and Infinite, the Y input's colour or a colour map,\nand Clear.",
        "The Persistence panel has a Length list (0.5 s, 2 s, 10 s or Infinite), the Y input's colour or a colour map,\n"
        "and the buttons On, Off and Clear (Section 76.8).", "framework_plan.md")
save(plan, s, crlf)

ifc = NOTES / "interfaces.md"
s, crlf = load(ifc)
s = sub(s, """At each hello the window checks its opener: when `window.opener.closed`, it closes itself, and says that the main page
is closed if the browser keeps it open; without an opener it asks to be opened from the main page's scope.""",
        """At each hello the window checks its opener: when `window.opener.closed`, or when `window.opener` is null after the
window had an opener when it loaded (as Edge gives it once the opener is closed), it closes itself, and says that the
main page is closed if the browser keeps it open; without an opener from the start it asks to be opened from the main
page's scope.""", "interfaces.md")
s = sub(s, """The Persistence panel (Section 33.5): `xy-persist` (`off`, `0.5`, `2`, `10`
or `inf`), `xy-colour` (`channel` or `map`) and `xy-cmap` (viridis, magma, inferno or cividis), kept in the browser,
and Clear, which numbers the same settings anew so that the engine starts the picture again.""",
        """The Persistence panel (Section 33.5): `xy-persist-length` (`0.5`, `2`, `10`
or `inf`), `xy-colour` (`channel` or `map`) and `xy-cmap` (viridis, magma, inferno, cividis, plasma or turbo), kept in
the browser, and the buttons On (`xy-persist-on`), Off (`xy-persist-off`) and Clear (`xy-persist-clear`), whose state is not kept.
On holds the axes: each axis on Auto takes the 1-2-5 value at or above its extent from zero, on equal scales the one
shared value that holds both, so that the picture starts again only on a deliberate change (plan, Section 76.8). Clear
sets the heading's axes back to Auto, fits them afresh, holds them and numbers the settings anew, so that the engine
starts the picture again; with By hand it only numbers them anew. The heading wraps onto a second line in a narrow
window.""", "interfaces.md")
save(ifc, s, crlf)

readme = NOTES / "scripts_archive" / "README.md"
s, crlf = load(readme)
anchor = next(l for l in s.split("\n") if l.startswith("| `frontend_edits/xy_grade_merge_renumber.py` |")) + "\n"
rows = (f"| `frontend_edits/xy_e2e_build.cmd` | Builds the engine and the compiled gateway of the repository given as its "
        f"argument, release, each in a build folder of its own (`xy-e2e-engine`, `xy-e2e-gateway`), for "
        f"`frontend/checks/xy_live_check.py` with `SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` set to them. | Reusable |\n"
        f"| `frontend_edits/xy_e2e_notes.py` | `../framework_plan.md` Section 76.8 (Table {TABLE}, Figure {FIGURE}), the "
        f"end-to-end check of the X–Y window and what it changed, and 76.7's sentence on the Persistence panel; "
        f"`../interfaces.md` Sections 33.2 and 33.4; these rows. Argument: the repository root. | Historical |\n"
        f"| `frontend_edits/edit_colormaps_plasma_turbo.py` | The colour maps plasma (CC0) and turbo (Copyright 2019 "
        f"Google LLC, Apache License 2.0), copied unchanged from matplotlib as the other four: `make_colormaps.py`, "
        f"`colormaps.js` regenerated, `licenses/turbo-colormap-LICENSE.txt` and its README entry, the root "
        f"`CMakeLists.txt` and both package checks, the Spectrogram's and the X–Y window's lists and information "
        f"texts, interfaces.md's Section 9 row and references, frontend/README.md. Arguments: the repository root and "
        f"a local copy of the Apache License 2.0 text. | Historical |\n")
s = sub(s, anchor, anchor + rows, "README.md")
save(readme, s, crlf)
