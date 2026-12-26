"""framework_plan.md, Sections 155.10 (the user's choices) and 155.11 (as built, with the checks), put after 155.9 and
before Section 156. They add no numbered equation, table or figure. Run once; it stops if 155.10 is there already.

    python plan_155_10_11.py <repository root>
"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
ANCHOR = "\n## 156. "

TEXT = r"""### 155.10 The user's choices: Auto whenever samples come, three ways to read the peaks, True peak and an over flag

The user asked for the recommendations of Section 155.9 to be built, in a worktree of their own, and answered four of
its questions, each with the recommended option:

1. Auto draws the band-limited curve whenever the page receives samples, up to two frames a pixel (question 2), not
   only below one frame a pixel.
2. The Draw list offers Auto, the new default, Auto and dots, Lines and Dots (question 3), each explained behind the
   list's information icon.
3. The Meters page's gear offers the samples, a parabola through the samples (case P-b) and four points a frame in two
   half-band steps with a parabola (case P-c), the default (question 5). The setting belongs to the meter bank and
   applies to every channel.
4. While the peaks are not the samples', the readings are named True peak and the like, and an interval whose true
   peak exceeds full scale while no sample reaches it is flagged (questions 7 and 8). The unit dBTP is not used.

The other questions keep their recommendations: case B at short spans (question 1), drawn by half-band steps to eight
points a frame and a Catmull-Rom cubic (question 10); the long spans, the persistence and the measurements on the raw
samples (question 4); four points a frame at every rate (question 6); and the filter with $H = 16$ and $\beta = 5$
(question 9).

### 155.11 The scope's curve and the meters' true peaks as built

The choices of Section 155.10 are built. The engine sends the scope's trace with frames beyond its span, the main page
draws the curve from them, and the meters read their peaks by the method that the Meters page's gear sets.

**The frames beyond the span.** For a trace of samples the engine's scope result holds 20 frames before its span and
20 after it (`kScopeMargin` in `engine/src/live.h`), flagged by bit 11 (`RESF_MARGIN`, results layout version 15). Its
`first_index`, `end_index`, `x0` and `trace_frames` stay the span's, so that value $m + i$ is the span's frame $i$. The
steps of Section 155.3 need $15 + 1.5 + 0.5 = 17$ frames beyond each end and the cubic one more, which 20 cover. So
that the 20 frames after a trace are in the ring when it is published, the live processor gives the trigger the stream
only up to 20 frames before its newest frame. A free-running or untriggered trace therefore ends 20 frames, 0.42 ms at
48 kHz, before the newest, and a triggered one is published 20 frames later than before. A trace goes without them when
the frames before it have left the ring, when a break lies among them, or when the span and 40 frames exceed the
slot; a trace of minimum-maximum pairs never has them. The triggered average is kept over the span and the 40 frames
(`scope_average_set` with the span and 40 more, the trigger 20 frames later in it), so that the averaged trace in slot
0 carries them too, while slot 9, the full-rate average that the waveform measurements and the CSV read, holds the span
alone. The gateway passes the frames on in the page's binary frame with its flag bit 20 and the count in bits 24 to 31
(`send_engine_traces` in `gateway/src/main_page.cpp`). The page's `parseFrame` keeps the span as the frame, as every
reader took it before, and the whole as `f.wide`. The Python client's `Result.span()`, the REST example and the
end-to-end check leave the frames out; the gateway's readout and the scope's CSV read the stream by `first_index` and
`end_index`, as before (interfaces.md, Sections 8, 10, 11.1, 31.1 and 39.5).

**The curve.** `frontend/web/bandlimit.js` holds the three half-band steps of Section 155.3, Kaiser-windowed sincs of
32, 8 and 6 taps ($H$ = 16, 4 and 3; $\beta$ = 5, 7 and 7.25, the values of `halfband_drawing_numbers.py`), each
normalised to a gain of 1 at 0 Hz, and the Catmull-Rom cubic between the grid's points. `scopeCurvePath` in `plot.js`
reads it at two points a pixel over the part of the span on view. The Draw list's Auto draws the curve whenever the
frame came with the frames beyond its span, and Auto and dots adds a square at each sample; a frame without them, or
of pairs, is drawn as by Lines. Lines and Dots are as before (interfaces.md, Section 9.13).

**The meters.** The meter bank (`engine/src/meters.cpp`) keeps for each channel the history its steps need: 32 samples
for the first step and the second step's 2× points. With a parabola, each sample above both its neighbours (below
both, for the minimum) gives the vertex of the parabola through the three (Eq. 549), which updates the interval's true
maximum or minimum and the holds (`tp_point`, `tp_extreme`). With four points a frame, each sample passes the first
step ($H = 16$, $\beta = 5$), each 2× point the second ($H = 4$, $\beta = 7$), and the parabola runs on the 4× points
(`tp_oversample`, `tp_push_z`), 18 frames late. At an interval's end the maximum is the larger of the largest sample
and the largest vertex, the minimum likewise the smaller, and the peak, the peak to peak and the crest factor follow
from them (`finish_interval`); the readings are never below the samples'. Flag bit 3 marks an interval whose true
peak exceeds 1 while no sample reached full scale, and column 36 records the method. Code 100 sets the method
(`meters_set_peaks`) and starts the holds and the steps again; a break starts the steps again. The engine executable
keeps the method whether or not the bank runs or an input is open and gives it to the bank whenever the bank starts,
so that the gateway's one code 100 for each results mapping is enough; it refuses only an unknown method. The setting
is a code of its own rather than an argument of code 80, so that the interval's command is unchanged.

**The gateway and presets.** The gateway keeps the setting in the state's `meters_peaks`, `oversample` at start, and
sends code 100 to every new results mapping that has a meters slot, whatever the bank, and at once when a page changes
it. A refusal is kept in `meters_peaks_message` and is not repeated until the setting or the mapping changes. Each
meters message carries the interval's `peaks` and each channel's `over`. A preset keeps the setting as its meters
section's `peaks` and loads it back, and skips an unknown value with a line that says so (`preset_file_format.md`,
Section 7.6). The meters' table behind the toolbar's Save CSV and in snapshots names its eight rows that the method
changes "true …" while the method is not the samples', adds an `over` row and gives the method as `peaks` in its
information; with the samples the file is as it was (interfaces.md, Sections 8, 19.2 and 19.3).

**The Meters page.** The toolbar's group Peaks holds the gear, the Settings glyph as on the other pages' gears, which
opens the popup Peaks from, not modal, with Close and Escape to shut it. Its three choices are radio buttons rather
than the list that Section 155.8 sketched, since the popup holds this one choice; its information icon gives each
method's reading of a single peak (Table 371), its cost and its lag. A choice goes to the gateway at once, and the
popup follows the state through `follow.js`, so that a state built before the gateway read a choice does not undo it.
While the method is not the samples', the six readings it changes are named True peak, True maximum, True minimum,
True peak to peak, True crest factor and True peak hold: in the panels' titles and tooltips, the lists of readings,
the trend's chips and the titles the trend's log writes into its CSV. A Peak panel shows OVER after its title for an
interval with the flag, in the error colour as CLIP is shown; the readings' own information text points to the gear
(interfaces.md, Section 19.4).

**What stays on the samples.** The scope at long spans, its persistence picture, its cursor's readout, the waveform
measurements and the X–Y window; the input panel's levels, the clip flag and the header's clipping badge; and the
meters' rms values, mean and sound levels.

What was checked, on the branch's release build of the engine and the gateway with their check programs, and with the
pages' checks in Node:

- **The engine's meters.** `meters_checks` (151 checks). A tone at $f_s/4$ whose peaks fall midway between samples
  reads 0.353553 FS of 0.5 from the samples, $0.5 \cos(\pi/4)$, and 0.441942 FS from the parabola, the value of
  Eq. (550); at $f_s/16$ the parabola reads 0.499725. Four points a frame read +0.0177 dB at $f_s/3$, $-0.0017$ dB at
  $f_s/4$, $-0.0004$ dB at $f_s/8$ and $-0.0050$ dB at $0.45 f_s$, within Table 371's $-0.085$ to $+0.033$ dB, and DC
  passes both methods unchanged. A tone of 1.2 FS at $f_s/4$ whose samples reach 0.849 is flagged (flags 9) by the
  parabola, which reads 1.06, and by four points a frame, which read 1.19976, and not by the samples; a tone of 0.9
  is not flagged, and samples at 1.5 are clipped without the flag (flags 5). A sample of 0.5 ten frames before an
  interval's end gives the next interval's maximum by four points a frame, 18 frames late, and not by the samples;
  after a break the quiet tone's 0.3 reads alone; a new method starts the peak hold again.
- **The scope's frames.** `core_checks` (323 checks) finds a trace of 480 frames sent as 520 values with the flag,
  each equal to the ring's frame from 20 before the span to 20 after it; `triggered_average_checks` (38
  checks) finds the averaged trace with the flag and 520 values, and slot 9 with the span's 480 equal to the averaged
  trace's central values.
- **The gateway.** `meters_check` (138 checks; its part 2 leaves code 100 out, the Python reference being older)
  follows code 100: sent once to each new mapping with meters, whatever the bank; at once when a page chooses; never
  for an unknown method or an engine without meters; a refusal kept and not repeated. It decodes `over` and `peaks`,
  and reads the meters' table with its rows named true, its `over` row and its `peaks`, and as before with the samples.
  `preset_check` (179) saves the setting and loads it back, and skips an unknown one. The reference data of the
  decoded message (`gateway/checks/data/filter_meters.json`) gained the two fields. All 43 check programs of the
  gateway pass, `main_check` (1077) and `files_check` (507) among them.
- **The pages.** `page_logic_check.js` (869 checks) finds the Draw list's order and default, splits a frame with 20
  frames beyond each end into the span and the whole, reads the curve against tones at $0.2 f_s$ and $0.43 f_s$ within
  $1.1 \times 10^{-3}$ of their amplitude, counts two points a pixel (1450 over 724.5 px), the squares of Auto and dots
  and of Dots, and Lines' drawing for a frame without the frames and for pairs. `meters_page_check.js` (424) finds the
  gear and its popup, follows the state into the choices and the names, sends a choice at once and holds it against a
  state built before, marks OVER on the Peak panel alone, and shows the refusal of this page's choice only. The
  replies, header, information icons and other pages' checks pass as before.
- **By eye.** `render_peaks_pages.py` served a static copy of the pages to a headless Edge, which drew the Meters page
  with the popup open, a Peak panel reading 1.1998 FS with OVER and the readings named True, and the scope at 1 ms
  over a 9.6 kHz tone of 0.8 FS at 48 kHz: with Auto a sine whose every peak reaches 0.8, with Lines the polyline
  whose peaks fall to about 0.65.

Not checked: the live checks against an engine with an audio device (`engine_results_check.py`, whose scope part now
reads the span, `end_to_end_check.py`, the render checks with a gateway), and the meters' cost in the engine, which
Table 371 puts at 24 multiplies a frame per channel with four points a frame.

The scripts are in `scripts_archive/scope_peaks_build/`: `scope_peaks_build.cmd` built the engine and the gateway with
their checks, `edit_meters_peaks_html.py` added the Meters page's group and popup, `update_filter_meters_reference.py`
the decoded message's fields to the gateway's reference data, `edit_interfaces_peaks.py` the interfaces' text,
`rewrap_paragraph.py` wrapped a paragraph again, `render_peaks_pages.py` made the screenshots,
`edit_frontend_readme_peaks.py` added Draw and Peaks to `frontend/README.md`, `edit_ui_audit_peaks.py` the controls'
section to ui_audit.md, and this subsection came from `plan_155_10_11.py`.
"""

text = PATH.read_text(encoding="utf-8")
if "### 155.10 " in text:
    sys.exit("Section 155.10 is there already")
if text.count(ANCHOR) != 1:
    sys.exit("Section 156's heading not found once")
at = text.index(ANCHOR)
text = text[:at] + "\n" + TEXT.rstrip("\n") + "\n" + text[at:]
PATH.write_text(text, encoding="utf-8", newline="\n")
print("framework_plan.md: Sections 155.10 and 155.11 added before Section 156")
