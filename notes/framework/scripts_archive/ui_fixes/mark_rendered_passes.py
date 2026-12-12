"""notes/framework/ui_audit.md: a "Fixed" line under each finding of the rendered pass (REN-1 to REN-18), naming the
commit and what was done, as the audit's other findings carry; the active pass (ACT-1 to ACT-12) as a section of its own
after it; and the counts sentence. Each finding must be found once; prints what it did.
Run:  python mark_rendered_passes.py <path to ui_audit.md>
"""
import re
import sys
from pathlib import Path

FIXED = {
    1: ("dbccc25", "Grid lines on the multiples of a tenth of the span counted from the trigger, the even ones labelled: "
                   "0, 2, 4 … ms on the main page's scope and 0.0 to 4.0 ms on the Generator."),
    2: ("dbccc25", "Labels at multiples of 45°, 90° or 180°, eight lines at most: -180, -90, 0, 90, 180 for the default range."),
    3: ("9c54a2b", "The gateway starts a clock when every channel's newest quarter second is exactly zero and, after 2 s, "
                   "says \"input silent: every sample zero\" in the header with the likely causes in its tooltip; the "
                   "main page's empty plots then say \"input silent\". Checked in page_logic_check.js; not yet seen live, "
                   "since the microphone gave sound in the later runs."),
    4: ("cbbe00f", "The Preview fields 210 px wide; every value shows whole."),
    5: ("dbccc25", "\"FFT frames averaged 1\", the count last in its box (left-aligned since e90f335, ACT-5)."),
    6: ("dbccc25", "The box shows the range in force, greyed, or \"–\" before any trace."),
    7: ("9c54a2b", "3 px more after an icon in a heading: the gaps measured 9 and 15 px."),
    8: ("cbbe00f", "The empty row and the hidden statistics table from the first paint, before any lock-in message."),
    9: ("9c54a2b", "Under 1300 px each demodulator's \"Input, reference\" and State go to a second line, so the table "
                   "fits; the square plots' empty text wraps onto two lines."),
    10: ("cbbe00f", "One-column forms keep their fields beside their labels; R's list beside the Ω (the label on one line "
                    "since e90f335, ACT-11)."),
    11: ("cbbe00f", "The legend's definitions get 13 em and its values wrap. \"Start spot\" at the column's bottom is the "
                    "column's scroll, not a fault."),
    12: ("9c54a2b", "The curve's file box behind a \"Load file…\" button, the curve's name 8 em, and narrower boxes and "
                    "padding under 1300 px: the row fits."),
    13: ("9c54a2b", "The sticky button bar takes the panel's colour over the page's, opaque; nothing shows through."),
    14: ("cbbe00f", "Links underlined 3 px below the text; \"lockin_stream.csv\" shows its underscore."),
    15: ("cbbe00f", "Folder and Name over the form's width, their labels above, the whole value as the title."),
    16: ("cbbe00f", "A tick box in a form starts at its field column's left edge."),
    17: ("cbbe00f", "Non-breaking spaces keep \"10 to 90 % (ms)\" and each unit with its word."),
    18: ("cbbe00f", "Said once, on the toolbar's line."),
}

ACTIVE = """
## The active pass

The rendered pass saw the pages before any measurement. At the user's request this pass drove them as a user would,
with the engine and gateway built from the fixes above, the sound going from the Windows test computer's speakers to its
microphones through the air (`scripts_archive/ui_audit_render/render_active.py`): the tone started; the Generator and
the Meters seen with it; a lock-in demodulator set; a high-pass applied; a stepped sine of 12 points and a 1 s sweep on
the FRA page; a level sweep of 6 steps; an impedance sweep of 10 points; then every page at 1100 x 760. Each finding was
fixed on the same branch and the run repeated to see it fixed.

- **ACT-1.** The FRA page showed the Impedance page's measurement (run 3, "Input 2 / Input 1", 20 Hz to 20 kHz,
  800 ms/point) as its own result, beside settings that did not match it: the impedance service starts its sweeps on
  the same FRA engine. **Fixed** in e90f335: the gateway keeps the runs the impedance service started and marks their
  `fra_status` and `fra_result` with `"origin": "impedance"`; the FRA page keeps its own result and says "The Impedance
  page is measuring (run N); its result is on that page." while it runs.
- **ACT-2.** During a stepped sine the plots' frequency axis spanned only the points measured so far (100 to 500 Hz
  after five steps) and rescaled with every step. **Fixed** in e90f335: while the run measures, the axis spans the band
  it was started with.
- **ACT-3.** "Measured 5 of 13 steps." for 12 points asked: the 13th is the 1 kHz reference of a normalized run.
  **Fixed** in e90f335: "… steps: the points asked for and the 1 kHz reference."
- **ACT-4.** The sweep's gated phase held the path's delay (16 ms through the air) and ran to -70 000°. **Fixed** in
  e90f335: a new gate's phase is relative to the impulse's peak by default (the box stays for the user to clear); the
  phase then stays within about -2000° over the band, what is left being the peak's position to a whole frame.
- **ACT-5.** The Generator's "FFT frames averaged     1": the count's box, right-aligned, stood apart from its words
  (from the REN-5 fix). **Fixed** in e90f335: that box left-aligned.
- **ACT-6.** At 1100 px the Generator's "Output in time" heading cut "Save CSV". **Fixed** in e90f335: under 1300 px the
  preview's headings wrap their scale controls to a second line.
- **ACT-7.** The Meters page left a blank band of about 170 px between its four meters and the trend plot: the meters'
  grid grew to fill the column. **Fixed** in e90f335: the grid is as tall as its cards, up to the room there is.
- **ACT-8.** A meter's title "Ch 1 · Peak freque…" was cut. **Fixed** in e90f335: cards at least 230 px wide.
- **ACT-9.** The Lock-in's X-Y plot drew the x axis's first label under the y axis's lowest at the corner. **Fixed** in
  e90f335: the first bottom label starts at the corner, the last ends at the other.
- **ACT-10.** The Filters page's impulse response of a 20 Hz high-pass showed 640 µs (32 frames), its unit spike at
  t = 0 setting the scale, while the filter settles in 191 ms. **Fixed** in e90f335 and 2d97ba2: a first sample more
  than ten times all that follows is a direct term; the gateway then judges the length by the tail (4000 frames, its
  cap, for this filter; the reference data's case 4 updated) and the page scales to the tail, the spike clipped and its
  value written in the free corner.
- **ACT-11.** The REN-10 fix made "Reference resistor R" wrap to two lines on the Impedance page. **Fixed** in
  e90f335: the label on one line, the field 4.5 em.
- **ACT-12.** At 1100 px the Calibration curves' row still scrolled sideways by a few pixels. **Fixed** in e90f335:
  narrower cell padding under 1300 px.
"""

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
lines = text.split("\n")
out = []
i = 0
done = set()
while i < len(lines):
    out.append(lines[i])
    m = re.match(r"- \*\*REN-(\d+)[,.]", lines[i])
    if m:
        n = int(m.group(1))
        j = i + 1
        while j < len(lines) and lines[j].startswith("  ") and not lines[j].startswith("- "):
            out.append(lines[j])
            j += 1
        commit, what = FIXED[n]
        out.append(f"  **Fixed** in {commit}. {what}")
        done.add(n)
        i = j
        continue
    i += 1
if done != set(FIXED):
    raise SystemExit(f"findings not found: {sorted(set(FIXED) - done)}")
text = "\n".join(out)
old = "None is fixed yet: the user decides which to take."
if text.count(old) != 1:
    raise SystemExit("the rendered pass's opening sentence not found once")
text = text.replace(old, "The user asked for all eighteen to be fixed; each ends with its fix.")
old2 = "The rendered pass at the end (REN-1 to REN-18) is counted apart; all its findings are open."
if text.count(old2) != 1:
    raise SystemExit("the counts sentence not found once")
text = text.replace(old2, "The rendered pass (REN-1 to REN-18) and the active pass (ACT-1 to ACT-12) at the end are "
                          "counted apart; all thirty are fixed.")
text = text.rstrip("\n") + "\n" + ACTIVE
path.write_text(text, encoding="utf-8", newline="")
print("marked", len(done), "rendered findings; the active pass added")
