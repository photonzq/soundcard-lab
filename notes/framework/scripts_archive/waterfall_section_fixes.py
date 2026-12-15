"""framework_plan.md, Section 80, after its pages were read again against the sources: the SR785's sentences in
Section 80.1 said in other words with their pages, the SR785's scroll without storage and its offered angles added,
ARTA's figure and dialog named, REW's waterfall sources and colour floor stated as its help states them, the floating
horizon's copy added to Table 179, the citations for Bunton and Small's definition and REW's 96 points per octave
placed on the pages that hold them, design A added to the live choices of Table 180, the row on filled slices or
lines corrected (a line hides what lies behind it only with a fill beneath it), and the benchmark of WebGL moved to a
browser with a graphics processor. The same replacements are made in waterfall_section.py, so that it holds the text
as written. Every passage must match once in each file, and no new line of prose may pass 120 characters, or nothing
is written. Run from this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = (HERE.parent / "framework_plan.md", HERE / "waterfall_section.py")

PAIRS = [
    (r"""This section reads how
three references draw one,""",
     r"""This section sets out how
three references draw one,"""),
    (r"""forms a ridge across them; the SR785 sets the step from its View Count and Trace Height and can scroll at an angle,
which "allows changes at a constant frequency to be viewed more easily but takes longer to update the display"
[H12, p. 2-31]. What lies behind a slice is hidden: ARTA draws lines with the hidden parts removed [M2, p. 115], REW
fills its slices [M6, graph_waterfall.html], and the SR785 removes "the portions of the new record which are 'behind'
older records" [H12, p. 4-141]. A live waterfall scrolls: the SR785 adds each new record at the top, at the back,
moves the older ones down toward the front, and redraws every visible record when the measurement is paused, since
while it runs "the display may not scroll fast enough to show every stored record" [H12, pp. 2-30 and 4-138]. Its
Fast Angles limit the angles to "those which scroll faster (due to the graphics architecture)" [H12, p. 4-139]: the
picture is moved as a whole, the idea of design B below.""",
     r"""forms a ridge across them. The SR785's View Count sets how many records are shown, its Trace Height the share of the
display's height that one record takes, and its Scroll Angle shifts each older record sideways, which, its manual says,
makes changes at a constant frequency easier to see but slows the display's updates [H12, p. 2-31]. What lies behind a
slice is hidden: ARTA draws lines with the hidden parts removed [M2, Figure 6.21, p. 115], REW fills its slices
[M6, graph_waterfall.html], and the SR785, with Hidden Lines set to Invisible, leaves out the parts of a new record
that lie behind the older ones [H12, p. 4-141]. A live waterfall scrolls: the SR785 adds each new record at the top, at
the back, moves the older ones down toward the front, and redraws every visible record when the measurement is paused,
since while it runs the scrolling can fall behind the records being stored [H12, pp. 2-30 and 4-138]. Without waterfall
storage it keeps no data of the older records at all, only their picture, which it scrolls as fast as it can
[H12, p. 2-30]: the picture is moved as a whole, the idea of design B below. The View Count and the Trace Height also
set which scroll angles are offered, the display takes the offered angle nearest to the one asked for, and Fast Angles
keeps only those that scroll faster, for a reason the manual gives only as the graphics architecture
[H12, pp. 4-138 to 4-139]; steps of whole pixels (Section 80.2) give such a discrete set of angles."""),
    (r"""| Total Slices | the maximum number of FFT blocks, 60 by default (p. 114) |""",
     r"""| Total Slices | the maximum number of FFT blocks, 60 in the dialog of Figure 6.20 (p. 114) |"""),
    (r"""| The view | Trace Height, 20 to 80 % of the plot's height (p. 4-140); a scroll angle, and Fast Angles for those that scroll faster (pp. 4-138 to 4-141) |""",
     r"""| The view | Trace Height, 20 to 80 % of the plot's height (p. 4-140); a scroll angle among those the View Count and Trace Height allow, and Fast Angles for those that scroll faster (pp. 4-138 to 4-141) |"""),
    (r"""| the colour scale's top, bottom and range |""",
     r"""| the colour scale's Top, Bottom and Range; levels below the Bottom take its colour |"""),
    (r"""| none: a measurement or an imported audio file |""",
     r"""| none: a sweep or stepped-sine measurement, or an imported audio file |"""),
    (r"""| C, a floating horizon | $W$ columns and the visible pixels written | $N W$ columns |""",
     r"""| C, a floating horizon | one copy as in B, $W$ columns tested and the visible pixels written | $N W$ columns |"""),
    (r"""REW draws its decay slices on a
logarithmic grid of 96 points per octave [M6, graph_csd.html],""",
     r"""REW's spectral decay graph uses
data on a logarithmic grid of 96 points per octave [M6, graph_csd.html],"""),
    (r"""the cumulative spectral decay with the window's end held, after Bunton and Small's definition [M2, pp. 112–113;
M6, graph_waterfall.html], or REW's burst decay""",
     r"""the cumulative spectral decay with the window's end held [M6, graph_waterfall.html], after Bunton and Small's
definition [M2, pp. 112–113], or REW's burst decay"""),
    (r"""| The design for a live waterfall | B; C; D | B: one slice and one copy per new slice, an oblique view only;""",
     r"""| The design for a live waterfall | A; B; C; D | A: every slice for each new one, 30.6 ms or more at $N = 60$; B: one slice and one copy per new slice, an oblique view only;"""),
    (r"""| Where the newest slice goes | At the back, as the SR785's [H12, p. 4-141]; at the front |""",
     r"""| Where the newest slice goes | At the back, as the SR785's while it runs; at the front, as its Oldest at Top when paused [H12, p. 4-141] |"""),
    (r"""| Fills cost more to draw and hide more; lines show more of what lies behind |""",
     r"""| Both hide the same parts. In designs A and B a line hides what lies behind it only with a fill of the background's colour beneath it, so both cost the same there; in design C a line writes fewer pixels than a fill |"""),
    (r"""| A canvas path takes one colour, so colour by level needs short segments or a gradient per slice |""",
     r"""| A canvas path is filled and stroked with one style, so colour by level needs short segments or a vertical gradient per slice, from its baseline to its top |"""),
    (r"""| A benchmark in headless Edge of the copy, the fills and WebGL; or a choice on Table 179 as it stands |""",
     r"""| A benchmark of the copy and the fills in headless Edge, and of WebGL in a browser with a graphics processor; or a choice on Table 179 as it stands |"""),
]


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
        out[path] = (text, bool(crlf))
    long = [l for _, new in PAIRS for l in new.split("\n")
            if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]
    if long:
        sys.exit(f"{len(long)} new lines over 120 characters, the first: {long[0][:80]}; nothing written")
    for path, (text, crlf) in out.items():
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: {len(PAIRS)} passages replaced")


if __name__ == "__main__":
    main()
