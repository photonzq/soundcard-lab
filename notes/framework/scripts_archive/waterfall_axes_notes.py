"""The notes of the 3D waterfall's two axis switches, each logarithmic or linear, as the user asked: plan Section 80.7
(the range of frequencies the main page sends; the paragraph on the axes with Eq. 300 and Figure 210; Table 181 and
its text with the fourth run of the render check, 0.97, 1.34 and 17.36 ms); interfaces.md Section 35 (the context
without `log`, the settings `wf-faxis` and `wf-laxis`, the frequency axis, the linear levels and their labels);
frontend/README.md (the window's Look panel and its two checks). Figure 210 is waterfall_render_check.py's screenshot
waterfall_linear.png, copied to figures/framework_waterfall_linear.png. Every passage must match once and no new line
of prose may pass 120 characters, or nothing is written. Run from this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
CONTRACT = HERE.parent / "interfaces.md"
README = HERE.parents[2] / "frontend" / "README.md"

PLAN_PAIRS = [
    (r"""page posts the window every frame of spectrogram rows it receives, with the level offset, the unit and the frequency
axis it draws its spectrogram with, and while the window is open it asks for the rows even with the spectrogram
unticked.""",
     r"""page posts the window every frame of spectrogram rows it receives, with the level offset, the unit and the range of
frequencies it draws its spectrogram with, and while the window is open it asks for the rows even with the
spectrogram unticked."""),
    (r"""slices of 613 columns took 21.8 to 27.7 ms, against the lower bound of Section 80.4 for its lines,
$N M c_v = 60 \times 613 \times 0.425\ \mu\mathrm{s} = 15.6$ ms; the fills take the rest. A slice added by the shift
took 2.0 to 2.3 ms. Its own line and fill take about a sixtieth of a repaint, $21.8/60 = 0.36$ ms, so that the copy
of the picture's 678 276 pixels takes the rest, 1.7 to 1.9 ms. With a frame drawn for each slice, the window's cost at
$r$ slices a second is""",
     r"""slices of 613 columns took 17.4 to 27.7 ms in four runs, against the lower bound of Section 80.4 for its lines,
$N M c_v = 60 \times 613 \times 0.425\ \mu\mathrm{s} = 15.6$ ms; the fills take the rest. A slice added by the shift
took 1.0 to 2.3 ms, the runs differing by up to a factor of two with the computer's load. Its own line and fill take
about a sixtieth of the same run's repaint, 0.29 to 0.46 ms, so that the copy of the picture's 678 276 pixels takes
the rest, 0.7 to 1.8 ms. With a frame drawn for each slice, the window's cost at $r$ slices a second is"""),
    (r"""747 device pixels, $N = 60$ slices of $M = 613$ columns: three runs of `frontend/checks/waterfall_render_check.py`,
each time the mean over 200 slices, 50 frames or 10 repaints, each followed by `getImageData` of one pixel so that the
browser draws what was recorded; beside it the estimate of Section 80.4 with $c_v$ of Eq. (298).*""",
     r"""747 device pixels, $N = 60$ slices of $M = 613$ columns: four runs of `frontend/checks/waterfall_render_check.py`,
the fourth after the axes' switches were added, the drawing it times being the same, each time the mean over 200
slices, 50 frames or 10 repaints, each followed by `getImageData` of one pixel so that the browser draws what was
recorded; beside it the estimate of Section 80.4 with $c_v$ of Eq. (298).*"""),
    ("| Drawing | Measured, three runs (ms) | Estimate of Section 80.4 (ms) |",
     "| Drawing | Measured, four runs (ms) | Estimate of Section 80.4 (ms) |"),
    ("| A slice added by the shift (design B) | 2.11, 2.03, 2.28 |",
     "| A slice added by the shift (design B) | 2.11, 2.03, 2.28, 0.97 |"),
    ("| A frame drawn without a repaint: the floor, the picture copied into the plot, the labels | 1.38, 1.57, 1.57 |",
     "| A frame drawn without a repaint: the floor, the picture copied into the plot, the labels | 1.38, 1.57, 1.57, 1.34 |"),
    ("| Every slice drawn again (design A), 60 slices | 21.92, 21.76, 27.72 |",
     "| Every slice drawn again (design A), 60 slices | 21.92, 21.76, 27.72, 17.36 |"),
]

AXES = r"""
The user then asked for each axis to be logarithmic or linear at will. The window's Look panel has a Frequency axis,
logarithmic or linear, over the main page's lowest and highest frequency, and a Level axis, dB or linear; the main
page no longer sends its own axis's kind. On a linear Level axis a slice's height is the level's amplitude over
Top's,

$$s = \min\!\left(1,\ 10^{(L - L_\mathrm{top})/20}\right) \tag{300}$$

with $L$ the level and $L_\mathrm{top}$ Top, both in the units shown, so that zero amplitude lies at the baseline and a
level $20 \log_{10} 2 = 6.02$ dB below Top at half the height. Bottom then has no use, and its list and heading control
are off; the floor still sets the levels below it at the baseline. The scale is labelled with the amplitude
$A = A_\mathrm{ref}\,10^{L/20}$ in the level unit's linear counterpart, with the references by which units.js defines
the levels: $A_\mathrm{ref}$ = 1 FS for dBFS (0 dBFS is a full-scale sine, of peak 1 FS), 1 V for dBV and
$\sqrt{0.6}$ V = 0.7746 V for dBu (both rms), and 20 µPa for dB SPL (rms), per √Hz in the density view. With Top at
0 dBu, for instance, the full height stands for 0.7746 V, and the scale runs from 0 to 600 mV in steps of 200 mV.
Figure 210 shows both axes linear in dBFS, the heights by Eq. (300).

![Figure 210](figures/framework_waterfall_linear.png)

*Figure 210. The 3D waterfall with both axes linear: the frequencies from 0 Hz to half the rate, and the levels as
amplitudes from zero to Top's, 1 FS at 0 dBFS, so that the resonances at −10 to −25 dBFS stand at 0.32 to 0.06 of a
slice's height and the floor near −110 dBFS lies on the baseline. The made-up rows of Figure 209; screenshot from
`frontend/checks/waterfall_render_check.py`.*
"""

CONTRACT_PAIRS = [
    ("| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the shift "
     "of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `log`, `fLo` and `fHi` (the "
     "frequency axis, logarithmic or not, and its lowest and highest frequency, 0 for the defaults; Section 8);",
     "| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the shift "
     "of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `fLo` and `fHi` (the Display "
     "panel's lowest and highest frequency, 0 for the defaults; Section 8; the window chooses its axis's kind);"),
    (r"""`wf-cmap`: viridis, magma, inferno, cividis, plasma or turbo); Floor (`wf-floor`: `none`, the default, or −160 to −60
dBFS in steps of 20 dB); Top (`wf-top`: 0, the default, −20, −40 or −60 dBFS) and Bottom (`wf-bottom`: −200 to −80
dBFS in steps of 20 dB, −140 by default). The level lists are labelled in the unit shown, each value plus `shift`, as
the spectrogram's (Section 22.6), and the heading's Top and Bottom (`wf-top-dn`, `-val`, `-up` and the same for
`wf-bottom`; Section 9.2) step through them. Clear (`wf-clear`) empties the stack, which starts again from the next
row.""",
     r"""`wf-cmap`: viridis, magma, inferno, cividis, plasma or turbo); Frequency axis (`wf-faxis`: `log`, the default, or
`lin`); Level axis (`wf-laxis`: `db`, the default, or `lin`); Floor (`wf-floor`: `none`, the default, or −160 to −60
dBFS in steps of 20 dB); Top (`wf-top`: 0, the default, −20, −40 or −60 dBFS) and Bottom (`wf-bottom`: −200 to −80
dBFS in steps of 20 dB, −140 by default). The level lists are labelled in the unit shown, each value plus `shift`, as
the spectrogram's (Section 22.6), and the heading's Top and Bottom (`wf-top-dn`, `-val`, `-up` and the same for
`wf-bottom`; Section 9.2) step through them; on a linear Level axis Bottom's list and heading control are off, its box
a dash. Clear (`wf-clear`) empties the stack, which starts again from the next row."""),
    (r"""right. A slice's level in each pixel column is the largest bin in the column, or where the bins are wider than a pixel
the two around its centre interpolated (as the spectrogram's `sgColumns`), plus `off`; it is drawn from the bottom of
the scale (the baseline) to its top (the slice's height), and at the baseline below the floor. The drawing is design B""",
     r"""right. The frequency axis lies along the front slice, logarithmic or linear as `wf-faxis` says, over the Display
panel's lowest and highest frequency (`fLo`, `fHi`; from 20 Hz on a logarithmic axis and 0 Hz on a linear one where
the lowest is Auto). A slice's level in each pixel column is the largest bin in the column, or where the bins are wider
than a pixel the two around its centre interpolated (as the spectrogram's `sgColumns`), plus `off`; in dB it is drawn
from Bottom (the baseline) to Top (the slice's full height), and on a linear Level axis at its amplitude over Top's,
$10^{(L - L_\mathrm{top})/20}$ (plan, Eq. 300); above Top at the full height, and at the baseline below the floor. The
drawing is design B"""),
    (r"""The labels: the frequencies under the front slice, with the axis's unit at its end; the level scale at the front
slice's left edge, with the unit above it; the times at the slices' right ends, 0 at the newest and negative toward the
front, in steps of 1, 2 or 5 times a power of ten (`niceStep`), each kept 16 px from the last. The plot is marked held
as the main page's display is, and "no new row for 3 s" after $\max(3, 3\,T_\mathrm{row})$ seconds without a row, for
rows $T_\mathrm{row}$ apart. The side panel has two value lines, the slices held of $N$ with the time between them,
the stack's span and the angle drawn where whole pixels make it differ by more than half a degree from the one chosen
(the whole line in its tooltip), and the rows' input, FFT length and window; and one message line, about the main page.""",
     r"""The labels: the frequencies under the front slice, with the axis's unit at its end; the level scale at the front
slice's left edge, with the unit above it, in dB or, on a linear Level axis, as amplitudes from 0 to Top's in steps of
1, 2 or 5 times a power of ten, in FS for dBFS (a sine's peak), V for dBV and dBu and Pa for dB SPL (rms), per √Hz in
the density view, with the unit's prefix (mV, µPa; FS takes none); the times at the slices' right ends, 0 at the
newest and negative toward the front, in steps of 1, 2 or 5 times a power of ten (`niceStep`), each kept 16 px from
the last. The plot is marked held as the main page's display is, and "no new row for 3 s" after
$\max(3, 3\,T_\mathrm{row})$ seconds without a row, for rows $T_\mathrm{row}$ apart. The side panel has two value
lines, the slices held of $N$ with the time between them, the stack's span and the angle drawn where whole pixels make
it differ by more than half a degree from the one chosen (the whole line in its tooltip), and the rows' input, FFT
length and window; and one message line, about the main page."""),
]

README_PAIRS = [
    ("""  panel draws the slices filled or as lines with the hidden parts removed, in the channel's colour or by level
  through a colour map, with a floor below which levels lie at the baseline, and the level scale's Top and Bottom,
  which its heading steps too.""",
     """  panel draws the slices filled or as lines with the hidden parts removed, in the channel's colour or by level
  through a colour map, on a logarithmic or linear frequency axis over the main page's range, with levels in dB or as
  linear amplitudes (FS, V or Pa), a floor below which levels lie at the baseline, and the level scale's Top and
  Bottom, which its heading steps too."""),
    ("""rows of other settings), the geometry of plan Eqs. (295) and (296), and the drawing calls of design B: the picture
copied one step toward the front,""",
     """rows of other settings), the axes, each logarithmic or linear (linear levels by plan Eq. 300, their units and
labels), the geometry of plan Eqs. (295) and (296), and the drawing calls of design B: the picture copied one step
toward the front,"""),
    ("""a frame and a full repaint take. Then the main page's 3D button, clicked as a person would, opens the window, and""",
     """a frame and a full repaint take, and draws both axes linear. Then the main page's 3D button, clicked as a person
would, opens the window, and"""),
]


def edit(path, pairs, extra=None):
    raw = path.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit(f"{path.name}: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{path.name}: a passage found {n} times:\n{old[:100]}\nnothing written")
        text = text.replace(old, new)
    if extra:
        text = extra(text)
    return text, bool(crlf)


def main():
    new = [AXES] + [b for _, b in PLAN_PAIRS + CONTRACT_PAIRS + README_PAIRS]
    long = [l for t in new for l in t.split("\n") if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]
    if long:
        sys.exit(f"{len(long)} new lines over 120 characters, the first: {long[0][:80]}; nothing written")

    def append_axes(text):
        if "\\tag{300}" in text or "\n![Figure 210]" in text:
            sys.exit("plan: Eq. 300 or Figure 210 already taken; nothing written")
        if text.rfind("\n## ") != text.find("\n## 80. "):
            sys.exit("plan: Section 80 is not the last section; nothing written")
        return text.rstrip("\n") + "\n" + AXES

    out = [(PLAN, *edit(PLAN, PLAN_PAIRS, append_axes)), (CONTRACT, *edit(CONTRACT, CONTRACT_PAIRS)),
           (README, *edit(README, README_PAIRS))]
    for path, text, crlf in out:
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: written")


if __name__ == "__main__":
    main()
