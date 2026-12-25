"""One-off edit of framework_plan.md, plan Section 155, after the user asked why the scope's drawn trace was not to be
made by half-band steps as the Meters page's oversampler is: the comparison of halfband_drawing_numbers.py written into
the section. A paragraph after Section 155.3's paragraph on the half-band steps (steps to eight points a frame and a
Catmull-Rom cubic between them: 36 multiplies a frame, about 0.057 dB at worst, a third to a seventh of the sinc at the
pixels at spans up to 10 ms, cheaper below 1.56 frames per pixel); case B's paragraph and Table 370's row B name both
ways; Section 155.9's recommendation takes the steps and the cubic, and a tenth question asks which. The edited
paragraphs are rewrapped at 120 characters by cross_review/reflow_section.py's wrap. Each anchor must be found once
within Section 155; refuses to run twice.

Argument: the path of framework_plan.md.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cross_review"))
from reflow_section import wrap  # noqa: E402

NEW_PARAGRAPH = (
    "The same steps can draw the trace, with a short interpolator after them, and at short spans they cost less "
    "than the sinc read at every pixel. Steps to eight points a frame take $H$ = 16, 4 and 3, the last two the "
    "shortest within $10^{-3}$, so that they take $16 + 2 \\times 4 + 4 \\times 3 = 36$ multiplies a frame, Eq. "
    "(551)'s count with a third step; a Catmull-Rom cubic between the eight points then reads any pixel with 4 "
    "multiplies, within $7.3 \\times 10^{-4}$ for a band of 0.45/8 of the grid's rate. The errors add to at most "
    "about $6.5 \\times 10^{-3}$, 0.057 dB, against the sinc's $4.4 \\times 10^{-3}$ up to $0.45\\,f_\\mathrm{s}$. Per "
    "channel at 1200 px and two points a pixel, the steps and the cubic cost 10 464 multiplies for a span of 0.5 "
    "ms, 11 328 for 1 ms, 26 880 for 10 ms and 52 800 for 25 ms, against 76 800 for the sinc at the pixels; they "
    "cost less below 1.56 frames per pixel, and 96 000 at 2 "
    "(`scripts_archive/scope_interp/halfband_drawing_numbers.py`). "
    "The cubic's error depends on the band against the grid, not on the pixels, so a stopped trace zoomed far in "
    "stays as exact. Straight lines between the points would need 16 points a frame for $3.9 \\times 10^{-3}$, and "
    "their corners would show once the trace is zoomed far in."
)

CASE_B = [
    ("While the page receives samples ($s \\le 2$), it evaluates Eq. (545) at its own pixels, two points per pixel, "
     "and draws the curve (Figure 458).",
     "While the page receives samples ($s \\le 2$), it reconstructs the trace at its own pixels, two points per "
     "pixel, by Eq. (545) at each pixel or by half-band steps to eight points a frame and a cubic between them, the "
     "cheaper at short spans (Section 155.3), and draws the curve (Figure 458)."),
    ("The cost is $C_\\mathrm{short}$ per channel per drawn frame in the page, 76 800 MACs at 1200 px, at most "
     "$R_\\mathrm{page}$ times a second.",
     "Per channel and drawn frame the page spends $C_\\mathrm{short}$, 76 800 multiply-adds at 1200 px, with the sinc "
     "at the pixels, and 10 to 27 thousand at spans of 0.5 to 10 ms with the half-band steps and the cubic; it "
     "draws at most $R_\\mathrm{page}$ frames a second."),
]

ROW_B = [
    ("| B | The windowed sinc at the plot's pixels, at any zoom;",
     "| B | The band-limited curve at the plot's pixels, at any zoom;"),
    ("| The page: 76 800 MACs per drawn frame at 1200 px, at most $R_\\mathrm{page}$ a second |",
     "| The page, per drawn frame at 1200 px: 76 800 multiply-adds with the sinc at the pixels, 10 to 27 thousand "
     "at 0.5 to 10 ms with half-band steps and a cubic; at most $R_\\mathrm{page}$ a second |"),
]

RECOMMEND = [
    ("For the scope, case B is recommended at short spans, with the automatic setting as the Draw list's new "
     "default.",
     "For the scope, case B is recommended at short spans, with the automatic setting as the Draw list's new "
     "default, and the trace drawn by half-band steps to eight points a frame and a cubic between them, which at "
     "spans up to 10 ms costs a third to a seventh of the sinc read at every pixel (Section 155.3)."),
]

QUESTIONS = [
    ("9. The filter: $H = 16$ with $\\beta = 5$ (recommended), $H = 12$ (a quarter cheaper, within 0.16 dB), or "
     "$H = 24$ (half as dear again, within 0.003 dB).",
     "9. The filter: $H = 16$ with $\\beta = 5$ (recommended), $H = 12$ (a quarter cheaper, within 0.16 dB), or "
     "$H = 24$ (half as dear again, within 0.003 dB). 10. How case B draws the trace: by half-band steps to eight "
     "points a frame and a cubic between them (recommended), by the sinc at every pixel, or by each where it costs "
     "less, below or above about 1.6 frames per pixel."),
]


def paragraph(lines, start, prefix):
    """The lines of the paragraph that starts with prefix, from line index start on; found exactly once."""
    hits = [i for i in range(start, len(lines)) if lines[i].startswith(prefix)]
    if len(hits) != 1:
        sys.exit(f"paragraph not found once ({len(hits)}): {prefix[:60]}")
    i = j = hits[0]
    while j < len(lines) and lines[j].strip():
        j += 1
    return i, j


def edit(lines, i, j, pairs):
    text = " ".join(x.strip() for x in lines[i:j])
    for a, b in pairs:
        if text.count(a) != 1:
            sys.exit(f"not once ({text.count(a)}): {a[:60]}")
        text = text.replace(a, b)
    lines[i:j] = wrap(text, "", "")


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    s155 = [i for i, s in enumerate(lines) if s.startswith("## 155. ")]
    if len(s155) != 1:
        sys.exit("Section 155 not found once")
    s = s155[0]
    if any(x.startswith("The same steps can draw the trace") for x in lines[s:]):
        sys.exit("the paragraph is there already")
    # last edits first, so that the line numbers found earlier stay valid
    i, j = paragraph(lines, s, "1. The scope at short spans: case B")
    edit(lines, i, j, QUESTIONS)
    i, j = paragraph(lines, s, "For the scope, case B is recommended at short spans")
    edit(lines, i, j, RECOMMEND)
    rows = [k for k in range(s, len(lines)) if lines[k].startswith("| B | ") and ROW_B[1][0] in lines[k]]
    if len(rows) != 1:
        sys.exit("Table 370's row B not found once")
    for a, b in ROW_B:
        if lines[rows[0]].count(a) != 1:
            sys.exit(f"not once in row B: {a[:60]}")
        lines[rows[0]] = lines[rows[0]].replace(a, b)
    i, j = paragraph(lines, s, "**Case B: the page reconstructs the drawn trace at short spans.**")
    edit(lines, i, j, CASE_B)
    i, j = paragraph(lines, s, "$16 + 2 \\times 4 = 24$ multiplies (48 MACs) for $H_1 = 16$")
    if not lines[j - 1].endswith("That has not been computed here."):
        sys.exit("the half-band paragraph does not end as expected")
    lines[j:j] = [""] + wrap(NEW_PARAGRAPH, "", "")
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("Section 155 edited")


if __name__ == "__main__":
    main()
