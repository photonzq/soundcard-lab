r"""framework_plan.md Section 122.7: the user's choices for the decay views (all three views, computed in the gateway,
drawn in 3D as the waterfall, the frequency range following the room table's picked band, Room and Speaker cases,
Save CSV), the user's request that the export be exchangeable with REW and what REW's documentation says of it.
Appended after Section 122.6, which must be the plan's last subsection; the file keeps its line endings.

Usage: python notes_decay_choices.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from md_wrap import wrap_md  # noqa: E402  (the span-safe wrapping of notes_decay_design.py)

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
ANCHOR = "5. **The settings' values** of Table 305, and whether the pop-up saves its slices as CSV, as REW exports them."
if s.count(ANCHOR) != 1 or "### 122.7" in s:
    raise SystemExit("122.6's end not found once, or 122.7 there already")

ADD = r"""
### 122.7 The user's choices, and the export exchangeable with REW

The user chose all three views of Table 304, computed in the gateway (design A, Figure 375), drawn in 3D as the
waterfall window draws its slices (`wf3d.js`), over the band picked in the Room acoustics table (Broadband the measured
band, an octave row that octave). The settings start from one of two cases the pop-up offers, each field editable
after: **Room**, the sliding window with a rise time of 100 ms, a window of 500 ms, 300 ms in 51 slices, 1/48
octave smoothing at 96 points per octave, and for the burst decay 1/3 octave over 40 periods in 201 slices at 48 points
per octave; and **Speaker**, the cumulative spectral decay with a rise time of 1 ms, a window of 10 ms and
10 ms in 51 slices. The pop-up saves its slices with **Save CSV**.

The user asked that the export be exchangeable with REW. REW's documentation says what it can take in: a frequency
response or an impedance as text, frequency then magnitude and, optionally, phase, one point per line, only lines that
begin with a number read, at least five of them with rising frequency; and an impulse response as WAV, AIFF, FLAC or
MP3, up to about 60 s, from which REW generates its own spectral decay and waterfall [M6, dataimport.html]. It takes in
no decay or waterfall data in any form: its spectral decay and waterfall need the impulse response, "not possible when
importing frequency response text files" [M6, dataimport.html]. Its own export of slices is "as text" [M6,
graph_csd.html; graph_waterfall.html], and no page of its help states that text's layout, so it cannot be copied
exactly. Hence:

1. **The impulse response is what goes to REW.** The FRA page's impulse WAV (`fra_impulse_wav`,
   `gateway/src/fra_calc.cpp`) is 32-bit IEEE float, mono, at the run's rate, with a cue at the reference origin, a few
   seconds long: within what REW documents it loads. REW sets its decay windows from the impulse's peak [M6,
   graph_csd.html], so the cue does not change its slices. Not tried in REW itself, which is not installed on this
   computer.
2. **The views compute as REW's do,** so that REW given the same impulse and settings draws the same slices: the
   reference at the impulse's peak, a Hann left side of the rise time ending at the reference, a Tukey 0.25 right side,
   the CSD with its right end fixed, 96 points per octave with 1/48 octave smoothing, and the burst decay from a complex
   Morlet wavelet of 1/3 or 1/6 octave at 48 points per octave from 10 Hz [M6, graph_csd.html; graph_waterfall.html].
   The pop-up names its settings as REW does (Rise time, Window, Time range, Slices, Smoothing, CSD mode; for the burst
   decay its bandwidth and the span in periods), so that the user can set REW the same way.
3. **The CSV follows REW's text conventions:** header lines that begin with `* ` and give the measurement, the view, the
   band and every setting; values separated by a comma and a space; the frequency in Hz first, rising; then one column of levels in dB
   per slice, headed by its delay in ms (or in periods for the burst decay). A spreadsheet or a script reads it as it
   reads REW's text exports. REW itself can import no file of slices; one slice saved alone, frequency and level, is a
   frequency response REW can import.
"""
s = s.replace(ANCHOR, ANCHOR + "\n" + wrap_md(ADD).rstrip("\n") + "\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"framework_plan.md written ({'CRLF' if crlf else 'LF'})")
