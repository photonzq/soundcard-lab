r"""framework_plan.md Section 140 (design): the zoom window's record-in-progress bar and its basic information in a
Status panel at the top of the side column, two layouts of it (A: Status takes the Reading panel's place; B: a short
Status above, Reading kept), and the cursor readout in slots of fixed width. Appended at the plan's end; the file keeps
its line endings.

Usage: python notes_zoom_status_design.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "\n## 140." in s:
    raise SystemExit("Section 140 there already")

S140 = r"""
## 140. The zoom window's progress and basic information in a Status panel at the top, and a cursor readout of fixed width (design)

The user asked that the zoom spectrum window put the progress bar at the very top, in a separate panel called Status, with some basic information, instead of squeezed into the zoom spectrum's heading, and that the cursor readout use a display of fixed width. Now the Zoom spectrum plot's heading holds, in one row, its title and information icon, the cursor readout, the record in progress's bar (120 px) with its text in a slot of 36 characters ("512 of 2048, 2.73 s of 10.9 s", Section 99.15), and the Top and Bottom scale controls. At the window's usual width that row is full. The readout is plain text in the proportional font, so it changes width with every value and the row moves as the pointer moves. The facts of the running zoom (the centre, the span, the resolution, the state) are in the Reading panel at the foot of the side column, below Zoom, Average, Display and 3D view, where its longer lines are cut at the panel's width ("output 187.5 S…", "reco…").

### 140.1 Two layouts of the Status panel

Both put a panel headed Status at the top of the side column, above Zoom, with the bar across the panel's width and its text in its fixed slot under it, and both leave the plot's heading to its title, the readout and the scale controls.

- **Layout A, Status takes the Reading panel's place.** Under the bar: the state (Running, settling, off, a clipped sample, records lost), the records averaged, then the centre with its demodulator and reference, the span with the lines' spacing and the output rate, and the resolution now and whole with the record's length, each on its own line and wrapped where it is long rather than cut. The Reading panel goes, and its information note moves to Status. The running zoom's facts are then in one place at the top, and the side column grows by no more than the bar's two lines.
- **Layout B, a short Status above, Reading kept.** Under the bar: the state, the records averaged and the resolution now. Reading stays at the foot with the centre, the span and the resolution in full. The state and the resolution then show twice, and the centre and the span stay at the foot.

### 140.2 The cursor readout in slots of fixed width

The readout keeps its place in the plot's heading, which the bar leaves. Its three values, the frequency under the pointer, the average's (or the last record's) level there and the record in progress's level, each go in a slot of fixed width in the monospace font (`.fw`, as the progress text and the resolution are, Section 99.15), each slot as wide as its longest text, so that nothing moves as the pointer moves or a value changes sign. An empty value leaves its slot empty but kept.

### 140.3 The question for the user

Layout A or layout B (Section 140.1). The readout's fixed slots (Section 140.2) need no choice.
"""

s = s.rstrip("\n") + "\n" + wrap_md(S140).rstrip("\n") + "\n"
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md written")
