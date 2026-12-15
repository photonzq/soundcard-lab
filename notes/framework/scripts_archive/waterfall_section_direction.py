"""framework_plan.md, Section 80: the stack of slices turned to run from the bottom left to the top right, as the user
asked: the front slice at the bottom left and the back slice at the top right, as ARTA draws its decays and the SR785
with a negative Scroll Angle. Eq. 295 takes the step (-dx, dy) toward the front, Eq. 297's horizon is taken from the
column dx to the right, the columns the shift empties start at the plot's bottom, and Table 178, Section 80.2, design
B and the captions of Figures 203 and 205 say which way the stack runs. Two lines that waterfall_section_fixes.py
left over 120 characters, on REW's 96 points per octave and on the decay views, are wrapped again. The same
replacements are made in
waterfall_section.py, so that it holds the text as written. Every passage must match once in each file, and no line of
prose in Section 80 may pass 120 characters afterwards, or nothing is written. Run from this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = (HERE.parent / "framework_plan.md", HERE / "waterfall_section.py")

PAIRS = [
    (r"""Trace Height allow, and Fast Angles for those that scroll faster (pp. 4-138 to 4-141) | perspective along x, y and z, each of which can be turned off | oblique (Figure 6.21, p. 115) |""",
     r"""Trace Height allow, the older records shifted right as they scroll down for a positive angle and left for a negative one, and Fast Angles for those that scroll faster (pp. 4-138 to 4-141) | perspective along x, y and z, each of which can be turned off | oblique, the front at the bottom left and the back at the top right (Figures 6.19 and 6.21, pp. 113 and 115) |"""),
    (r"""Let the plot be $W$ by $H$ device pixels with $y$ downward, slice $k = 0$ the newest and $k = N - 1$ the oldest,
$v_{k,j}$ the level of slice $k$ at the frequency of pixel column $j$, in dB, and $v_\mathrm{b}$ and $v_\mathrm{t}$
the levels at a slice's baseline and at its top. Slice $k$ is drawn at""",
     r"""The user asked for the stack to run from the bottom left to the top right: the front slice at the bottom left and the
back slice at the top right, as ARTA draws its decays [M2, Figures 6.19 and 6.21, pp. 113 and 115] and as the SR785
does with a negative Scroll Angle, which shifts the older records to the left as they scroll down [H12, p. 4-138].
Let the plot be $W$ by $H$ device pixels with $y$ downward, slice $k = 0$ the newest, at the back, and $k = N - 1$
the oldest, at the front, $v_{k,j}$ the level of slice $k$ at the frequency of pixel column $j$, in dB, and
$v_\mathrm{b}$ and $v_\mathrm{t}$ the levels at a slice's baseline and at its top. Slice $k$ is drawn at"""),
    (r"""$$x_{k,j} = x_j + k\,\Delta x, \quad y_{k,j}""",
     r"""$$x_{k,j} = x_j - k\,\Delta x, \quad y_{k,j}"""),
    (r"""where $x_j$ is the column's place on
the frequency axis, $y_0$ the newest slice's baseline, $\eta$ the share of the plot's height that one slice takes (the
SR785's Trace Height, 20 to 80 % [H12, p. 4-140]) and $(\Delta x, \Delta y)$ the step from one slice to the next older
one, toward the front. The steps together take the rest of the height, so that""",
     r"""where $x_j$ is the column's place in
the newest slice, $y_0$ the newest slice's baseline, $\eta$ the share of the plot's height that one slice takes (the
SR785's Trace Height, 20 to 80 % [H12, p. 4-140]) and $(-\Delta x, \Delta y)$ the step from one slice to the next
older one, toward the front at the bottom left. The steps together take the rest of the height, so that"""),
    (r"""with $m$ a whole number of pixels and $\varphi$ the stack's angle from the vertical. Both steps are whole device
pixels, so that moving the picture by one step copies its pixels exactly. For a plot of $H = 400$ pixels, $\eta = 0.55$
and $N = 60$ slices, $\Delta y = \mathrm{round}(0.45 \times 400 / 59) = \mathrm{round}(3.05) = 3$ pixels, and the stack
takes $3 \times 59 = 177$ of the 180 pixels left. A step $\Delta x$ of 1, 2, 3 or 5 pixels gives $\varphi$ = 18.4°,
33.7°, 45.0° or 59.0°, the angles a scroll by whole pixels can reach.""",
     r"""with $m$ a whole number of pixels and $\varphi$ the stack's angle from the vertical, leaning to the right toward the
back. Both steps are whole device pixels, so that moving the picture by one step copies its pixels exactly. For a
plot of $H = 400$ pixels, $\eta = 0.55$ and $N = 60$ slices,
$\Delta y = \mathrm{round}(0.45 \times 400 / 59) = \mathrm{round}(3.05) = 3$ pixels, and the stack takes
$3 \times 59 = 177$ of the 180 pixels left. A step $\Delta x$ of 1, 2, 3 or 5 pixels gives $\varphi$ = 18.4°, 33.7°,
45.0° or 59.0°, the angles a scroll by whole pixels can reach."""),
    (r"""*Figure 203. The geometry of Eqs. (295) and (296): 24 slices, the newest at the back (top left) and each older one a
step $(\Delta x, \Delta y)$ further toward the front; a slice takes the height $\eta H$. The slices are synthetic,
three decaying resonances over a falling floor, drawn back to front so that each covers what lies behind it. Drawing:
`scripts_archive/fig_waterfall.py`.*""",
     r"""*Figure 203. The geometry of Eqs. (295) and (296): 24 slices, the newest at the back (top right) and each older one
a step $(-\Delta x, \Delta y)$ further toward the front (bottom left); a slice takes the height $\eta H$. The slices
are synthetic, three decaying resonances over a falling floor, drawn back to front so that each covers what lies
behind it. Drawing: `scripts_archive/fig_waterfall.py`.*"""),
    (r"""$(\Delta x, \Delta y)$ toward the front into a second canvas, and the new slice is drawn at the back with the canvas's
compositing operation""",
     r"""$(-\Delta x, \Delta y)$ toward the front, down and to the left, into a second canvas, and the new slice is drawn at
the back, at the top right, with the canvas's
compositing operation"""),
    (r"""the back is visible where it rises above the horizon of everything nearer, which the step has moved:

$$h'_j = h_{j - \Delta x} + \Delta y,""",
     r"""the back is visible where it rises above the horizon of everything nearer, which the step has moved $\Delta x$ to the
left and $\Delta y$ down:

$$h'_j = h_{j + \Delta x} + \Delta y,"""),
    (r"""Only the visible pixels are written into the picture: the line and, if the slices are filled, the run from the line
down to the old horizon.""",
     r"""The $\Delta x$ columns at the right edge, which the shift has emptied, start with their horizon at the plot's bottom.
Only the visible pixels are written into the picture: the line and, if the slices are filled, the run from the line
down to the old horizon."""),
    (r"""data on a logarithmic grid of 96 points per octave [M6, graph_csd.html], which over 20 Hz to 20 kHz is $96 \log_2 1000 = 957$
points a slice, about one point per column of such a plot. These are lower bounds: the fills, the copies and the work
of a graphics processor were not measured.""",
     r"""data on a logarithmic grid of 96 points per octave [M6, graph_csd.html], which over 20 Hz to 20 kHz is
$96 \log_2 1000 = 957$ points a slice, about one point per column of such a plot. These are lower bounds: the fills,
the copies and the work of a graphics processor were not measured."""),
    (r"""definition [M2, pp. 112–113], or REW's burst decay with Morlet wavelets [M6, graph_waterfall.html]. Computing them is the
work that the decay views' row""",
     r"""definition [M2, pp. 112–113], or REW's burst decay with Morlet wavelets [M6, graph_waterfall.html]. Computing them is
the work that the decay views' row"""),
    (r"""*Figure 205. Design B, the picture shifted: for each new slice the picture is copied one step forward in whole pixels
and only the newest slice is drawn, behind what is there (Destination Over); a change of the view draws every slice
once. Good: $M c_v$ and one copy a slice; the view is oblique only. Drawing: as Figure 204.*""",
     r"""*Figure 205. Design B, the picture shifted: for each new slice the picture is copied one step toward the front, down
and to the left, in whole pixels, and only the newest slice is drawn, at the back, behind what is there (Destination
Over); a change of the view draws every slice once. Good: $M c_v$ and one copy a slice; the view is oblique only.
Drawing: as Figure 204.*"""),
]


def long_lines(text):
    start = text.find("\n## 80. ")
    if start < 0:
        start = text.find("## 80. ")
    end = text.find("\n## ", start + 1)
    sec = text[start:] if end < 0 else text[start:end]
    return [l for l in sec.split("\n") if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]


def main():
    out = {}
    for path in FILES:
        raw = path.read_bytes().decode("utf-8")
        crlf = raw.count("\r\n")
        if crlf and raw.count("\n") != crlf:
            sys.exit(f"{path.name}: mixed line endings; nothing written")
        text = raw.replace("\r\n", "\n")
        for old, new in PAIRS:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path.name}: a passage found {n} times:\n{old[:100]}\nnothing written")
            text = text.replace(old, new)
        if path.suffix == ".md":
            long = long_lines(text)
            if long:
                sys.exit(f"{path.name}: {len(long)} lines over 120 characters, the first: {long[0][:80]}; nothing written")
        out[path] = (text, bool(crlf))
    for path, (text, crlf) in out.items():
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: {len(PAIRS)} passages replaced")


if __name__ == "__main__":
    main()
