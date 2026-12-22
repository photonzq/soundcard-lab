r"""The zoom window's Status panel as built: framework_plan.md Section 140.4 (the user's choice of layout A, what the
panel and the readout hold, the checks) appended after Section 140.3, and interfaces.md Section 40.5 brought to it (the
heading's readout in six slots; the Status panel in the Reading panel's place, with the progress bar), its paragraph
wrapped again. Runs after notes_zoom_status_design.py; each file keeps its line endings.

Usage: python notes_zoom_status_built.py <repository root>"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def load(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(p, s, crlf):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


root = Path(sys.argv[1])
plan_p = root / "notes" / "framework" / "framework_plan.md"
iface_p = root / "notes" / "framework" / "interfaces.md"
plan, plan_crlf = load(plan_p)
iface, iface_crlf = load(iface_p)
if "### 140.3" not in plan or "### 140.4" in plan:
    raise SystemExit("140.3 missing, or 140.4 there already")

S1404 = r"""
### 140.4 The user chose layout A: the Status panel as built

The user chose layout A. The zoom window's side column now opens with the panel Status (`zs-status-panel`): the record in progress's bar (`zs-progress`) across the panel's width, its text under it in its slot of 36 characters as before ("512 of 2048, 2.73 s of 10.9 s", Section 99.15), then the state with clipped and lost records (`zs-r-state`), the records averaged (`zs-r-avg`, the same words as the Average panel's own line, which stays beside its Clear and Stop), the centre with its demodulator and reference (`zs-r-centre`), the span with the lines' spacing and the output rate (`zs-r-span`), and the resolution now and whole with the record's length (`zs-r-res`, its two values in slots of 9 characters as before). The state, the centre, the span and the resolution each keep a room of two lines and wrap within it, and the bar's text and the records averaged a room of one, so that the panels below hold still as the lines change; each line's whole text stays its tooltip. The Reading panel is gone, and its information note, with a sentence for the bar, is Status's. The Zoom spectrum plot's heading keeps its title, its information icon, the cursor readout and the Top and Bottom controls.

The readout is six slots of fixed width in the monospace font (Section 140.2), each as wide as its longest text: the frequency with its unit, 16 characters ("86400.0000001 Hz"); "average" or "last record", 11; the level, 6 ("-123.4"); its unit, 10 ("dB SPL/√Hz"); "in progress", 11; and its level, 6; one character between slots. A slot without a value stays empty and keeps its width, and the whole line is the readout's title.

The checks. `frontend/checks/zoomspectrum_page_check.js` reads the readout from its slots ("58.5937500 Hz last record -92.0 dBFS in progress -105.0") and checks the new structure: Status is the side column's first panel and holds the bar, its text and the zoom's five lines; there is no Reading panel; the plot's heading holds no bar, and its six readout slots are of class `fw`; the Status panel's records averaged read as the Average panel's ("4 records averaged."). `frontend/checks/zoomspectrum_render_check.py` reads the readout in a headless Edge at 60 % of the plot's width ("14.648437500 Hz last record -102.0 dBFS in progress -101.5") and finds its box 457.0 px wide and the scale controls at 665.4 px both before and with the reading. Both checks pass, and the window's screenshot was looked at. Nothing was tried with a running engine.
"""

plan = plan.rstrip("\n") + "\n" + wrap_md(S1404).rstrip("\n") + "\n"
plan = plan.replace("### 140.3 The question for the user\n\nLayout A or layout B (Section 140.1). The readout's fixed slots "
                    "(Section 140.2) need no choice.",
                    "### 140.3 The question for the user\n\nLayout A or layout B (Section 140.1). The readout's fixed slots "
                    "(Section 140.2) need no choice. The user chose layout A (Section 140.4).")

# ---- interfaces.md Section 40.5 -----------------------------------------------------------------------------------------
sec = iface.index("### 40.5 The window")
end = iface.index("### 40.6", sec)
part = iface[sec:end]
m = re.search(r"The heading also has the progress bar\s+of the record in progress,.*?a readout of the line under\s+the "
              r"pointer\.", part, re.S)
if not m:
    raise SystemExit("interfaces.md 40.5: the heading's sentence not found")
heading = ("The heading also has a readout of the line under the pointer in six slots of fixed width (`.fw`, the "
           "monospace font; framework_plan.md, Section 140.2): the frequency with its unit (16 characters), \"average\" "
           "or \"last record\" (11), the level (6) and its unit (10), \"in progress\" (11) and its level (6), a slot "
           "without a value left empty but kept, and the whole line in the readout's title, so that nothing beside it "
           "moves.")
part = part[:m.start()] + heading + part[m.end():]
m = re.search(r"The Reading panel gives the centre and the reference,.*?each line's whole text is its tooltip\.", part,
              re.S)
if not m:
    raise SystemExit("interfaces.md 40.5: the Reading panel's sentence not found")
status = ("The Status panel (`zs-status-panel`, framework_plan.md, Section 140), the side column's first, holds the "
          "progress bar of the record in progress across its width, $n/N$, with \"n of N, t of T\" (its time and the "
          "record's) under it in a slot of fixed width (`.fw`, the monospace font, 36 characters): $n$ and $N$ padded to "
          "five digits and each time to eight characters, three significant digits in µs, ms, s, min or h, with "
          "no-break spaces. Then, each line in a reserved room (two lines for the state, the centre, the span and the "
          "resolution, one for the records averaged), so that the panels below hold still: the state, with clipped "
          "records and lost ones; the records averaged, as the Average panel's line says; the centre and the "
          "reference; the span, the spacing and the output rate; the resolution of the record in progress and of a "
          "whole record (each in a slot of fixed width, 9 characters of the monospace font, the line whole in its "
          "title) and a record's length. Each line's whole text is its tooltip.")
part = part[:m.start()] + status + part[m.end():]
# the paragraph that held both sentences wrapped again
blocks = part.split("\n\n")
for k, b in enumerate(blocks):
    if heading[:40] in b.replace("\n", " ") or status[:40] in b.replace("\n", " "):
        blocks[k] = wrap_md(b)
part = "\n\n".join(blocks)
iface = iface[:sec] + part + iface[end:]
save(plan_p, plan, plan_crlf)
save(iface_p, iface, iface_crlf)
print("framework_plan.md and interfaces.md written")
