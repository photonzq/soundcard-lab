"""frontend/README.md for framework_plan.md Section 155.11: the Scope's list Draw in the Scope bullet, and the Meters
page's gear Peaks in its Toolbar bullet; each bullet is wrapped again at 120 columns (they hold no mathematics). Each
anchor must occur once; run once on the file before the change.

    python edit_frontend_readme_peaks.py <repository root>
"""
import re
import sys
import textwrap
from pathlib import Path

PATH = Path(sys.argv[1]) / "frontend" / "README.md"

EDITS = [
    ("Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. The settings",
     "Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. **Draw** chooses how a trace is "
     "drawn: Auto, the default, draws the band-limited waveform between the samples wherever they come, up to two "
     "frames a pixel, from 20 frames the engine sends beyond each end of the span; Auto and dots marks the samples on "
     "it, Lines joins them with straight lines and Dots shows them alone (`notes/framework/interfaces.md`, Section "
     "9.13). The settings"),
    ("- **Toolbar**: Add meter (channel and reading), the update interval (50 ms to 1 s), Reset Leq and holds,",
     "- **Toolbar**: Add meter (channel and reading), the update interval (50 ms to 1 s), Peaks (a gear: the peaks read "
     "from the samples, from a parabola through them, or from four points a frame and a parabola, the default; while "
     "they are not the samples', the six peak readings are named True peak and the like, and a Peak panel shows OVER "
     "for an interval whose true peak exceeds full scale while no sample reached it), Reset Leq and holds,"),
]


def bullet_bounds(text, at):
    """The bullet that holds position `at`: from its "- " at a line's start to the next bullet, blank line or heading."""
    start = text.rfind("\n- ", 0, at + 2) + 1  # a bullet that starts at `at` itself included
    end = start
    while True:
        nl = text.find("\n", end)
        if nl < 0:
            return start, len(text)
        nxt = text[nl + 1:nl + 3]
        if nxt in ("- ", "\n", "") or text[nl + 1:nl + 2] in ("#", "|"):
            return start, nl
        end = nl + 1


text = PATH.read_text(encoding="utf-8")
for old, new in EDITS:
    # the anchor may be split over lines in the file: its spaces match any whitespace
    pattern = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
    found = list(pattern.finditer(text))
    if len(found) != 1:
        sys.exit(f"anchor found {len(found)} times: {old[:60]!r}")
    m = found[0]
    text = text[:m.start()] + new + text[m.end():]
    start, end = bullet_bounds(text, m.start())
    para = " ".join(line.strip() for line in text[start:end].split("\n"))
    wrapped = textwrap.fill(para, width=120, subsequent_indent="  ", break_long_words=False, break_on_hyphens=False)
    text = text[:start] + wrapped + text[end:]
PATH.write_text(text, encoding="utf-8", newline="\n")
print("frontend/README.md: Draw in the Scope bullet, Peaks in the Meters page's Toolbar bullet")
