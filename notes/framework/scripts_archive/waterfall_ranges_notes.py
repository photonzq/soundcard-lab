"""The notes of the 3D waterfall's Ranges panel, as the user asked: a from and a to for x, y and z in place of a zoom,
in a panel of the side panel with the two scale controls that stood in the plot's heading, the Top and Bottom lists
kept beside them. Plan Section 80.7: a paragraph with Eqs. 301 (a linear Level axis from an amplitude above zero) and
302 (the slices the Z range draws) and Figure 211; interfaces.md Section 35.4: the settings, the geometry and the labels
paragraphs written again, and 35.5's checks; frontend/README.md: the window's entry and its two checks;
waterfall_section_check.py: Eqs. 295 to 302 and Figures 203 to 211. Figure 211 is waterfall_render_check.py's
screenshot waterfall_ranges.png, copied to figures/framework_waterfall_ranges.png. Paragraphs written again are
wrapped at 120 characters with inline math and code whole. Every passage must match once and no new line of prose may
pass 120 characters, or nothing is written. Run from this folder."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
CONTRACT = HERE.parent / "interfaces.md"
README = HERE.parents[2] / "frontend" / "README.md"
CHECK = HERE / "waterfall_section_check.py"

RANGES = r"""
The user then asked for a from and a to on each axis in place of a zoom, which an oblique stack does not lend itself
to, all in a panel of the side panel together with the two scale controls that stood in the plot's heading, and with
the Top and Bottom lists kept beside them. The Ranges panel (Figure 211) has for each axis a from, a to and an Auto. X
takes frequencies in Hz, the main page's lowest and highest frequency while both are empty. Y takes the levels in the
units shown: in dB the same two values as Bottom and Top, whose lists and − and + still step through 20 dB, a value
typed between the steps becoming an option of its own in its list; on a linear Level axis Y takes amplitudes, its from
an amplitude below Top's at the baseline, so that Eq. (300) becomes

$$s = \frac{10^{(L - L_\mathrm{top})/20} - a}{1 - a}, \quad a = \frac{A_\mathrm{from}}{A_\mathrm{top}} \tag{301}$$

With from at 0.2 FS and Top at 0 dBFS, by Eq. (301) a level of −6.02 dBFS (0.5 FS) stands at
$(0.5 - 0.2)/(1 - 0.2) = 0.375$ of the height, and one of −20 dBFS (0.1 FS), below from, at the baseline. Z takes the
slices' ages in seconds back from the newest and draws part of the stack: with $\Delta t_s$ the time between slices,
the slices

$$i_0 = \left\lceil \frac{z_\mathrm{from}}{\Delta t_s} \right\rceil, \quad i_1 = \left\lfloor \frac{z_\mathrm{to}}{\Delta t_s} \right\rfloor, \quad n = i_1 - i_0 + 1 \tag{302}$$

fill the stack's depth, slice $i_0$ at the back, with $n$ in place of $N$ in Eq. (296). For rows 42.7 ms apart, one
slice a row, Z from 0.5 to 1.5 s draws by Eq. (302) slices $\lceil 0.5/0.0427 \rceil = \lceil 11.72 \rceil = 12$ to
$\lfloor 1.5/0.0427 \rfloor = \lfloor 35.16 \rfloor = 35$, $n = 24$ of the 60. A new slice still costs one copy and
one line: every slice becomes one slice older, the picture moves one step toward the front, and the slice that now
comes to the back, slice $i_0$, is drawn behind what is there. A from at or above its to is not taken, and the panel
says so.

![Figure 211](figures/framework_waterfall_ranges.png)

*Figure 211. The 3D waterfall window with its Ranges panel: X from 200 Hz to 10 kHz, Y from −100 to −10 dBFS (−10
typed between Top's steps, and so in Top's list), and Z from 0.5 to 1.5 s back, 24 of the 60 slices. The made-up rows
of Figure 209, the window opened alone, so that its message line asks for the main page. Screenshot from
`frontend/checks/waterfall_render_check.py`.*
"""

SETTINGS = r"""The settings, kept in the browser (`data-persist`, under `scm-ui:/static/waterfall.html:<id>`): Slices (`wf-slices`:
20, 40, 60, the default, 100 or 200); One slice every (`wf-every`: 1, the default, 2, 5, 10 or 20 rows); Angle
(`wf-angle`: 0, 20, 30, 45, the default, or 60°); Height (`wf-height`: 30, 40, 55, the default, or 70 %); Draw
(`wf-draw`: `filled`, the default, or `lines`); Colouring (`wf-colour`: `channel`, the default, or `map`, with
`wf-cmap`: viridis, magma, inferno, cividis, plasma or turbo); Frequency axis (`wf-faxis`: `log`, the default, or
`lin`); Level axis (`wf-laxis`: `db`, the default, or `lin`); Floor (`wf-floor`: `none`, the default, or −160 to −60
dBFS in steps of 20 dB); in the Ranges panel, X from and to (`wf-xlo`, `wf-xhi`, Hz, empty by default), Z from and to
(`wf-zlo`, `wf-zhi`, s, empty by default), Top (`wf-top`: 0, the default, −20, −40 or −60 dBFS) and Bottom
(`wf-bottom`: −200 to −80 dBFS in steps of 20 dB, −140 by default). The level lists are labelled in the unit shown, each
value plus `shift`, as the spectrogram's (Section 22.6), and the Ranges panel's Top and Bottom steps (`wf-top-dn`,
`-val`, `-up` and the same for `wf-bottom`; Section 9.2), which stood in the plot's heading, step through them; on a
linear Level axis Bottom's list and steps are off, its box a dash. Y from and to (`wf-ylo`, `wf-yhi`) are not kept:
they show the level scale in the unit shown, in dB Bottom and Top, a value typed between the lists' steps becoming an
option of its own in its list (marked typed, kept in the browser as the others, and gone once another value is
chosen); on a linear Level axis, from is an amplitude at the baseline, zero by default, not kept, and to sets Top to
the level of the amplitude typed. While X or Z is empty, its fields show the range in force greyed (placeholders).
Auto (`wf-x-auto`, `wf-y-auto`, `wf-z-auto`) empties X and Z, and sets Top and Bottom back to their defaults and Y's
linear from to zero. A from at or above its to is not taken, and the panel's message line (`wf-range-msg`) says so.
Clear (`wf-clear`) empties the stack, which starts again from the next row."""

GEOMETRY = r"""The geometry is the plan's Eqs. (295) and (296) in device pixels of the plot area, $W$ by $H$, for the $n$ slices the Z
range draws (plan, Eq. 302: slices $i_0$ to $i_1$ by their ages, the stack's $N$ while Z is empty): a slice takes
$h_s = \mathrm{round}(\eta H)$; the steps are $\Delta y = \max(1, \lfloor (H - h_s)/(n - 1) \rfloor)$ and
$\Delta x = \mathrm{round}(\Delta y \tan\varphi)$, at most what leaves the front slice half the width; the front slice's
baseline is the last row, and the back slice's, slice $i_0$, lies $(n - 1)\Delta y$ above it and $(n - 1)\Delta x$ to the
right. The frequency axis lies along the front slice, logarithmic or linear as `wf-faxis` says, over X's from and to,
or over the Display panel's lowest and highest frequency (`fLo`, `fHi`) while they are empty; from 20 Hz on a
logarithmic axis and 0 Hz on a linear one where the lowest is Auto. A slice's level in each pixel column is the largest
bin in the column, or where the bins are wider than a pixel the two around its centre interpolated (as the
spectrogram's `sgColumns`), plus `off`; in dB it is drawn from Bottom (the baseline) to Top (the slice's full height),
and on a linear Level axis at its amplitude between Y's from and Top's, $(10^{(L - L_\mathrm{top})/20} - a)/(1 - a)$
with $a$ their ratio (plan, Eqs. 300 and 301); above Top at the full height, and at the baseline below the floor or
below Y's from. The drawing is design B of the plan's Section 80.3: the picture is a transparent canvas of $W \times H$;
a new slice makes every slice one slice older, copies the picture one step toward the front, $(-\Delta x, \Delta y)$,
into a second canvas, and draws the slice that now comes to the back, slice $i_0$, there with `destination-over`, its
stroke first and its fill after it. Every slice is drawn again, back to front with `source-over`, after a change of the
settings, of the plot's size or of the context, after $n$ slices added by the shift, and once when no slice has come
for 1 s. A slice is filled with its colour at 15 % over the plot's background (by level, the colour map at 40 %), or,
drawn as lines, with the background; its line is its channel's colour (`--ch1` to `--ch4`), or a vertical gradient
through the colour map from its baseline to the top of its height; a slice with a break among its rows takes
`--marker`. Under the picture lie the floor's outline and a line from front to back at each frequency of the axis's
grid."""

LABELS = r"""The labels: the frequencies under the front slice, with the axis's unit at its end; the level scale at the front
slice's left edge, with the unit above it, in dB or, on a linear Level axis, as amplitudes from Y's from to Top's in
steps of 1, 2 or 5 times a power of ten, in FS for dBFS (a sine's peak), V for dBV and dBu and Pa for dB SPL (rms), per
√Hz in the density view, with the unit's prefix (mV, µPa; FS takes none); the times at the slices' right ends, from the
back slice's age, 0 while Z starts at the newest, and negative toward the front, in steps of 1, 2 or 5 times a power of
ten (`niceStep`), each kept 16 px from the last. The plot is marked held as the main page's display is, and "no new row
for 3 s" after $\max(3, 3\,T_\mathrm{row})$ seconds without a row, for rows $T_\mathrm{row}$ apart. The side panel has
two value lines, the slices held of $N$ with the time between them, the stack's span, the slices drawn where Z draws
part of the stack and the angle drawn where whole pixels make it differ by more than half a degree from the one chosen
(the whole line in its tooltip), and the rows' input, FFT length and window; and one message line, about the main page."""

CONTRACT_PAIRS = [
    ("`frontend/checks/waterfall_page_check.js` (the window in Node: its requests, the slices it keeps, the geometry and\n"
     "design B's drawing calls),",
     "`frontend/checks/waterfall_page_check.js` (the window in Node: its requests, the slices it keeps, the axes, the\n"
     "ranges, the geometry and design B's drawing calls),"),
]

README_PAIRS = [
    ("""  linear amplitudes (FS, V or Pa), a floor below which levels lie at the baseline, and the level scale's Top and
  Bottom, which its heading steps too. While it is open""",
     """  linear amplitudes (FS, V or Pa), and a floor below which levels lie at the baseline. Its Ranges panel sets each
  axis's from and to: the frequencies (x; the main page's range by default), the levels (y; the same values as the Top
  and Bottom lists, whose − and + step through 20 dB) and the slices' ages (z; part of the stack). While it is open"""),
]
README_PARAGRAPHS = [
    ("runs the 3D waterfall window's `waterfall.js`,",
     "runs the 3D waterfall window's `waterfall.js`, with `display.js`, `plot.js`, `units.js` and `colormaps.js`, in Node "
     "against stand-ins for the browser's document, its canvases and the main page, posts it the main page's messages, "
     "and checks what it asks for, the slices it keeps (the answer to its request, one slice every so many rows, the "
     "breaks, rows of other settings), the axes, each logarithmic or linear (linear levels by plan Eqs. 300 and 301, "
     "their units and labels), the Ranges panel's x, y and z (the slices of plan Eq. 302, typed levels kept in Top's "
     "and Bottom's lists, Auto), the geometry of plan Eqs. (295) and (296), and the drawing calls of design B: the "
     "picture copied one step toward the front, the slice that comes to the back drawn behind what is there with "
     "`destination-over`, its stroke and then its fill, and every slice drawn again after a change, after N slices and "
     "when the slices stop. No browser is used."),
    ("serves the pages from `frontend/web`, without an engine or a gateway, and opens the 3D waterfall",
     "serves the pages from `frontend/web`, without an engine or a gateway, and opens the 3D waterfall in a headless "
     "Edge: made-up rows posted as the main page posts them; in the browser's own canvas, a slice added by the shift must "
     "give the picture a full repaint gives, pixel for pixel as shown but for the edges' rounding; it prints the time a "
     "slice, a frame and a full repaint take, draws both axes linear, and sets the three ranges. Then the main page's 3D "
     "button, clicked as a person would, opens the window, and rows handed to the main page's spectrogram code reach "
     "it. Screenshots go to `--out DIR`."),
]

CHECK_PAIRS = [
    ("each of Eqs. 295 to 300 tagged once", "each of Eqs. 295 to 302 tagged once"),
    ("each of Figures 203 to 210 placed\n", "each of Figures 203 to 211 placed\n"),
    ("the screenshots of Figures 209 and 210 a PNG\nalone)", "the screenshots of Figures 209 to 211 a PNG\nalone)"),
    ("    for n in range(295, 301):", "    for n in range(295, 303):"),
    ("    for n in range(203, 211):", "    for n in range(203, 212):"),
    ("            pdf = n not in (209, 210)  # Figures 209 and 210 are screenshots, a PNG alone",
     "            pdf = n not in (209, 210, 211)  # Figures 209 to 211 are screenshots, a PNG alone"),
]


def reflow(paragraph, width=120):
    tokens = re.findall(r"(?:\$[^$]*\$|`[^`]*`|[^\s$`])+", paragraph)
    lines, line = [], ""
    for t in tokens:
        if line and len(line) + 1 + len(t) > width:
            lines.append(line)
            line = t
        else:
            line = f"{line} {t}" if line else t
    lines.append(line)
    return "\n".join(lines)


def read(path):
    raw = path.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit(f"{path.name}: mixed line endings; nothing written")
    return raw.replace("\r\n", "\n"), bool(crlf)


def pairs(text, name, prs):
    for old, new in prs:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{name}: a passage found {n} times:\n{old[:100]}\nnothing written")
        text = text.replace(old, new)
    return text


def paragraph(text, name, start, new):
    """The paragraph that starts with `start` (at a line's start) replaced by `new`, wrapped at 120."""
    if text.count("\n" + start) != 1:
        sys.exit(f"{name}: the paragraph '{start[:40]}' not found once; nothing written")
    a = text.index("\n" + start) + 1
    b = text.index("\n\n", a)
    return text[:a] + reflow(new) + text[b:]


def main():
    long = [l for t in [RANGES] + [b for _, b in README_PAIRS + CONTRACT_PAIRS] for l in t.split("\n")
            if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]
    if long:
        sys.exit(f"{len(long)} new lines over 120 characters, the first: {long[0][:80]}; nothing written")
    plan, plan_crlf = read(PLAN)
    if "\\tag{301}" in plan or "\\tag{302}" in plan or "\n![Figure 211]" in plan:
        sys.exit("plan: Eq. 301, 302 or Figure 211 already taken; nothing written")
    if plan.rfind("\n## ") != plan.find("\n## 80. "):
        sys.exit("plan: Section 80 is not the last section; nothing written")
    plan = plan.rstrip("\n") + "\n" + RANGES
    contract, contract_crlf = read(CONTRACT)
    contract = paragraph(contract, "interfaces.md", "The settings, kept in the browser (`data-persist`, under "
                         "`scm-ui:/static/waterfall.html:<id>`)", SETTINGS)
    contract = paragraph(contract, "interfaces.md", "The geometry is the plan's Eqs. (295) and (296) in device pixels",
                         GEOMETRY)
    contract = paragraph(contract, "interfaces.md", "The labels: the frequencies under the front slice", LABELS)
    contract = pairs(contract, "interfaces.md", CONTRACT_PAIRS)
    readme, readme_crlf = read(README)
    readme = pairs(readme, "README.md", README_PAIRS)
    for start, new in README_PARAGRAPHS:
        readme = paragraph(readme, "README.md", start, new)
    check, check_crlf = read(CHECK)
    check = pairs(check, CHECK.name, CHECK_PAIRS)
    if any(len(l) > 120 for l in check.split("\n")):
        sys.exit(f"{CHECK.name}: a line over 120 characters; nothing written")
    for path, text, crlf in [(PLAN, plan, plan_crlf), (CONTRACT, contract, contract_crlf), (README, readme, readme_crlf),
                             (CHECK, check, check_crlf)]:
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: written")


if __name__ == "__main__":
    main()
