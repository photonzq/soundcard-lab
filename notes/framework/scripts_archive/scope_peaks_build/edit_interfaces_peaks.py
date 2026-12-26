"""interfaces.md for the scope's frames beyond the span and the meters' peaks between the samples (framework_plan.md,
Section 155.11): the frame flag bit 20 and the result flag bit 11, the layout version, the scope's 20 frames held back,
the triggered average, Section 9.13's Draw list, the meters' peaks (Sections 19.1 to 19.4: code 100, column 36, the
flags' bit 3, the gateway's setting, the page's gear, names and OVER), the page and gateway messages, and reading a
frame (Section 39.5). Each anchor must occur exactly once; the script stops at the first that does not. The status
strip's paragraph of Section 19.4 is wrapped again at 120 columns; the other new text is wrapped by hand.

    python edit_interfaces_peaks.py <repository root>
"""
import sys
import textwrap
from pathlib import Path

PATH = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"

EDITS = [
    # Section 8: the frame header's flags
    (r"""and its bytes start at 96 (Sections 24.5 and 33.5) |""",
     r"""and its bytes start at 96 (Sections 24.5 and 33.5); bit 20, scope (kind 1), never with bit 0: the values hold $m$ frames before the span and $m$ after it, $m$ in bits 24 to 31 (20 from the engine), so that `points` counts the span's frames and $2m$ and `x0` stays the time of the span's first frame, value $m + i$ lying at $x_0 + i\,\Delta x$ (the engine's result flag bit 11, Section 10; framework_plan.md, Section 155.11) |"""),
    # Section 8: what the frames beyond the span are for
    (r"""the t = 0 line by up to one frame instead (`page_logic_check.js` checks both).
""",
     r"""the t = 0 line by up to one frame instead (`page_logic_check.js` checks both).

A scope trace of samples comes with 20 frames before its span and 20 after it (flag bit 20 above), unless they were not
all in the input's ring, a break lies among them or the engine's slot cannot hold them. The main page draws the
band-limited waveform between the samples from them, near the span's ends as well as inside it (Section 9.13), and
keeps the span's values as the trace for everything else: the cursor's readout, the X–Y window and the persistence. A
program that reads the frames leaves them out as Section 39.5 shows. The gateway would send the span alone for $m$
above 255, which the engine's 20 never reach.
"""),
    # Section 8: the page's meters message
    (r"""the reply to a refused interval or to a reset. Section 19 |""",
     r"""the reply to a refused interval or to a reset; or `peaks` (`samples`, `parabola` or `oversample`): how the meters read their peaks, code 100, which the gateway keeps in the state's `meters_peaks` (`oversample` at start) and in presets and sends to every engine with meters, `meters_peaks_message` being the reply to a refused one (Section 19.3). Section 19 |"""),
    # Section 8: the meters message to the pages
    (r"""`valid`, `break`, `clipped`) |""",
     r"""`valid`, `break`, `clipped`, `over`: a true peak above full scale while no sample reached it, Section 19.2), `peaks` (`samples`, `parabola` or `oversample`: how the interval's peaks were read, the row's column 36) |"""),
    # Section 9.13
    (r"""### 9.13 The scope's trace as lines or as dots

The user asked for a dots display as a first step towards a better scope trace. The Scope panel's list Draw (`sdraw`,
remembered by the browser as the panel's other lists are) chooses how a trace is drawn: Lines, the default, joins the
values with straight lines as before; Dots draws each value as a square of 2 px in the channel's colour, with nothing
between, so that the samples themselves are seen. At short spans they lie several pixels apart, and the lines between
them are not what the input held. A frame of minimum-maximum pairs (a span of more frames than twice the plot's width,
Section 10) is drawn as each pair's minimum and maximum, two dots in each pixel column. The choice is the page's alone:
the engine, the gateway, the persistence picture, the cursor's readout and the measurements are unchanged. The code is
`scopePath` in `frontend/web/plot.js`; `page_logic_check.js` checks a square for every value of every channel shown,
for samples and for minimum-maximum pairs, and none with Lines.
""",
     r"""### 9.13 The scope's trace: the band-limited curve, lines or dots

The user asked for a dots display as a first step towards a better scope trace, and then for the waveform between the
samples (framework_plan.md, Section 155). The Scope panel's list Draw (`sdraw`, remembered by the browser as the
panel's other lists are) chooses how a trace is drawn:

- Auto, the default, draws the band-limited waveform that the samples stand for wherever the trace came with the frames
  beyond its span's ends (Section 8, flag bit 20), which the engine sends with samples, up to two frames a pixel. Three
  half-band steps take the samples to eight points a frame: Kaiser-windowed sincs of 32, 8 and 6 taps ($H$ = 16, 4 and
  3; $\beta$ = 5, 7 and 7.25), each read at the half points of the stream before it and normalised to a gain of 1 at
  0 Hz. A Catmull-Rom cubic between those points then gives two points a pixel. Up to $0.45 f_s$ the curve stays
  within about $6.5 \times 10^{-3}$ of the waveform (0.057 dB). The cubic's error is set by the band and not by the
  pixels, so a trace zoomed far in stays as exact. A trace of minimum-maximum pairs, or one without those frames, is
  drawn as by Lines.
- Auto and dots draws the same curve and each sample on it as a square.
- Lines joins the values with straight lines, as before.
- Dots draws each value as a square of 2 px in the channel's colour, with nothing between, so that the samples
  themselves are seen.

At short spans the samples lie several pixels apart, and the lines between them are not what the input held; the curve
is, for a signal below half the sample rate, with the ringing next to a step that a band-limited waveform has. A frame
of minimum-maximum pairs (a span of more frames than twice the plot's width, Section 10) is drawn as each pair's
minimum and maximum, two dots in each pixel column. The choice is the page's alone: the engine, the gateway, the
persistence picture, the cursor's readout and the measurements keep the samples. The code is `scopePath` and
`scopeCurvePath` in `frontend/web/plot.js` and `frontend/web/bandlimit.js`. `page_logic_check.js` checks the list's
order and default, a frame with frames beyond its span split into the span and the whole, the curve against tones at
0.2 and $0.43 f_s$ (largest error $1.1 \times 10^{-3}$ of the amplitude), two points a pixel, the squares of Auto and
dots and of Dots, and Lines' drawing for a frame without those frames and for pairs.
"""),
    # Section 10: the layout version
    (r"""Section 13.11). The current version is 13 |""",
     r"""Section 13.11; version 14 added slot 13, `correlation`, after the others, Section 41; version 15 lets a scope result hold frames beyond its span's ends, flag bit 11, and gives a meters row its peak method in column 36 and an over in its flags' bit 3, Sections 10 and 19.2). The current version is 15 |"""),
    # Section 10: the result header's flags and trace_frames
    (r"""in the cross row and in the correlations (framework_plan.md, Section 85.6) |""",
     r"""in the cross row and in the correlations (framework_plan.md, Section 85.6); bit 11, scope: the values hold (`points` − `trace_frames`)/2 frames before the span and as many after it (layout version 15; framework_plan.md, Section 155.11) |"""),
    (r"""| 120 | `trace_frames` | 64-bit unsigned | Scope: frames in the trace before any reduction to pairs |""",
     r"""| 120 | `trace_frames` | 64-bit unsigned | Scope: frames in the trace before any reduction to pairs; with flag bit 11, the span's frames alone |"""),
    # Section 10: the values beyond the span
    (r"""draw it below zero (plan Section 96).
""",
     r"""draw it below zero (plan Section 96).

**Frames beyond the span.** With flag bit 11 a scope result's values start $m$ frames before its span, where
$m = (\mathrm{points} - \mathrm{trace\_frames})/2$; `first_index`, `end_index`, `x0` and `trace_frames` stay the span's,
so that value $m + i$ lies at $x_0 + i\,\Delta x$, the span's frame $i$, and the last $m$ values follow the span.
`frontend/scm_client/results.py`'s `Result.span()` gives the span's values alone.
"""),
    # Section 11.1: the 20 frames held back
    (r"""minimum-maximum pairs, so the gateway can ask for twice the plot's width in pixels and send what it receives.
""",
     r"""minimum-maximum pairs, so the gateway can ask for twice the plot's width in pixels and send what it receives.

The live processor gives the trigger the stream only up to 20 frames before its newest frame (`kScopeMargin` in
`engine/src/live.h`), so that the 20 frames after each trace's span are in the ring when the trace is published: a
free-running or untriggered trace ends 20 frames, 0.42 ms at 48 kHz, before the newest. A trace of samples is published
with 20 frames before its span and 20 after it (flag bit 11, Section 10) when the frames before it are still in the
ring, no break lies among them and the slot holds them all; a trace of minimum-maximum pairs never has them
(framework_plan.md, Section 155.11).
"""),
    # Section 31.1: the triggered average
    (r"""
Bit 18 of code 33's `iargs[2]` asks for the spectrum's vector average""",
     r"""
The average is kept over the span and the 20 frames beyond each end of it (Section 11.1): slot 0's averaged trace of
samples carries them with flag bit 11 as a trace does, and slot 9 holds the span's $S$ frames alone (framework_plan.md,
Section 155.11).

Bit 18 of code 33's `iargs[2]` asks for the spectrum's vector average"""),
    # Section 19.1: the peaks
    (r"""the interval that holds it; the filters and the averages run on across it.
""",
     r"""the interval that holds it; the filters and the averages run on across it.

**Peaks between the samples.** Code 100 (Section 19.3) sets how the peak, the maximum, the minimum, the peak to peak,
the crest factor and the three holds are read (framework_plan.md, Sections 155.7 and 155.11). With the samples (0)
they are as in the table above. With a parabola (1), each sample above both its neighbours (below both, for the
minimum) adds the vertex of the parabola through the three (the plan's Eq. 549), one frame late. With four points a
frame (2), each channel's samples are interpolated in two half-band steps, a Kaiser-windowed sinc of 32 taps
($H = 16$, $\beta = 5$) at the half points of the samples and one of 8 taps ($H = 4$, $\beta = 7$) at those of the 2×
stream, each normalised to a gain of 1 at 0 Hz, and each of the four points a frame that lies above or below both its
neighbours adds the vertex of its parabola. These points come 18 frames ($16 + 2$) late, so an interval's true peaks are
those of the points from 18 frames before its first frame to 18 before its last; after a break the steps start afresh,
and their first frames are read as samples. The interval's maximum is the larger of its largest sample and its largest
vertex, the minimum likewise the smaller, the peak the larger magnitude of the two, the peak to peak their difference and
the crest factor the peak over the rms; the holds take the same values. A new method starts the holds and the steps
again. A single peak then reads within $-0.085$ and $+0.033$ dB of the true peak up to $0.45 f_s$ by four points a
frame, where the samples read down to $-16.1$ dB and the parabola down to $-12.7$ dB (the plan's Table 371). The rms
values, the mean, the sound levels and the clip flag stay the samples'.
"""),
    # Section 19.2: the columns
    (r"""| 0 | Flags: bit 0 valid, bit 1 the interval held a break in the data, bit 2 a sample reached full scale (magnitude 1) |""",
     r"""| 0 | Flags: bit 0 valid, bit 1 the interval held a break in the data, bit 2 a sample reached full scale (magnitude 1), bit 3 the true peak of a parabola or of four points a frame exceeded full scale while no sample reached it (layout version 15) |"""),
    (r"""| 1 to 8 | rms, mean, ac rms, peak, maximum, minimum, peak to peak (FS), crest factor |""",
     r"""| 1 to 8 | rms, mean, ac rms, peak, maximum, minimum, peak to peak (FS), crest factor; the last five read as column 36 says |"""),
    (r"""| 21 to 23 | Peak hold, maximum hold, minimum hold since the reset (FS) |""",
     r"""| 21 to 23 | Peak hold, maximum hold, minimum hold since the reset (FS), read as column 36 says |"""),
    (r"""| 26 to 35 | The harmonic readings of Section 26.6 (from layout version 3; zero while they are off) |
| 36 to 47 | Zero, room for later columns |""",
     r"""| 26 to 35 | The harmonic readings of Section 26.6 (from layout version 3; zero while they are off) |
| 36 | How the row's peaks were read (code 100): 0 the samples, 1 a parabola through them, 2 four points a frame and a parabola (layout version 15; zero before) |
| 37 to 47 | Zero, room for later columns |"""),
    # Section 26.6: the harmonics' columns of layout version 3, and column 36 since
    (r"""| 35 | Periods used (0 for Hann) |
| 36 to 47 | Zero, room for later columns |""",
     r"""| 35 | Periods used (0 for Hann) |
| 36 to 47 | Zero, room for later columns (column 36 holds the peaks' method from layout version 15, Section 19.2) |"""),
    # Section 19.3: the commands
    (r"""These codes extend the table of Section 5. The engine fails both with "no meters" while it has no live processor.""",
     r"""These codes extend the table of Section 5. The engine fails codes 80 and 81 with "no meters" while it has no live
processor; code 100's method it keeps even then."""),
    (r"""| 82 | `METERS_HARMONICS` | none | as in Section 26.6 | as in Section 26.6 | Switches the meters' harmonic readings on or off (Section 26.6) |
""",
     r"""| 82 | `METERS_HARMONICS` | none | as in Section 26.6 | as in Section 26.6 | Switches the meters' harmonic readings on or off (Section 26.6) |
| 100 | `METERS_PEAKS` | none | `iargs[0]` 0 the samples, 1 a parabola through them, 2 four points a frame and a parabola | `results[0]` the method | Sets how the meters read their peaks (Section 19.1) and starts the holds and the steps again. The engine executable keeps the method whether or not the bank runs or an input is open, and gives it to the bank whenever the bank starts; an unknown method is refused (result code 3) |
"""),
    (r"""one published before it went off, its `first_index` and `end_index` telling when it was measured.
""",
     r"""one published before it went off, its `first_index` and `end_index` telling when it was measured.

The gateway keeps the Meters page's choice of peaks in the state's `meters_peaks` (`oversample` at start, the user's
default) and sends code 100 once to every new results mapping that has a meters slot, whatever the bank, and at once
when a page changes it, so that the engine, which starts with the samples, has it before the bank comes on. A refusal
is kept in `meters_peaks_message`, shown by the page that asked, and is not repeated until the setting or the mapping
changes. A preset keeps the choice as its meters section's `peaks` (`preset_file_format.md`, Section 7.6).
"""),
    (r"""through a stand-in for the engine and a meters slot of
its own.
""",
     r"""through a stand-in for the engine and a meters slot of
its own. `meters_checks` also reads single peaks by each method against the plan's Table 371, the over flag, the 18
frames' lag, a break and a change of method; `meters_check`'s part 4 follows code 100, the decoded `over` and `peaks`
and the meters' table, and `preset_check` the choice's round trip through a preset.
"""),
    # Section 19.4: the gear, the names, OVER
    (r"""against the engine and the gateway.

The bottom of the page holds a trend plot""",
     r"""against the engine and the gateway.

The toolbar's group Peaks holds a gear, the Settings glyph as on the other pages' gears, that opens the popup Peaks
from, not modal (`show()`; Close and Escape shut it), with three choices: Samples, A parabola through the samples, and
Four points a frame and a parabola, the default. Its information icon gives each one's reading of a single peak, its
cost and its lag (framework_plan.md, Table 371). A choice goes to the gateway at once (`peaks`, Section 8), and the
popup follows the state's `meters_peaks` from any page or a preset. While it is not Samples, the six readings it
changes are named True peak, True maximum, True minimum, True peak to peak, True crest factor and True peak hold: in the
panels' titles and tooltips, the lists of readings, the trend's chips and the traces' names in the trend's CSV. The
toolbar's Save CSV table and a snapshot's name the rows likewise, add an `over` row and give the method as `peaks`. A
Peak panel shows OVER after its title, in the error colour as CLIP, for an interval whose true peak exceeds full scale
while no sample reached it (the message's `over`). The engine's refusal shows in the toolbar's reply cell, as one of
the interval or the reset does. `meters_page_check.js` checks the gear, the names, OVER and the refusal.

The bottom of the page holds a trend plot"""),
    (r"""the error colour), "a break in the data" (caution colour, held 5 s), the units warning, the interval or reset refusal,""",
     r"""the error colour), "a break in the data" (caution colour, held 5 s), the units warning, the interval's, reset's or peaks' refusal,"""),
    # Section 39.5: reading a frame
    (r"""$x_0 + k\,dx$; with flag bit 1 a spectrum's last row is the cross-spectrum of the channel pair. The other kinds' layouts
are those of Section 8 (spectrogram rows and the lock-in's frames) and Sections 24.5, 29 and 33.5 (the pictures and the
histogram). In Python:""",
     r"""$x_0 + k\,dx$; with flag bit 1 a spectrum's last row is the cross-spectrum of the channel pair. With flag bit 20
(1048576) a scope trace of samples also holds $m$ frames before its span and $m$ after it, $m$ in bits 24 to 31: values
$m$ to $\mathrm{points} - m - 1$ of a row are the span, value $m + k$ at $x_0 + k\,dx$ (Section 8). The other kinds'
layouts are those of Section 8 (spectrogram rows and the lock-in's frames) and Sections 24.5, 29 and 33.5 (the pictures
and the histogram). In Python:"""),
    (r"""values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
""",
     r"""values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
m = (flags >> 24) & 255 if kind == 1 and flags & (1 << 20) else 0  # frames beyond each end of the scope's span
values, points = values[:, m:points - m], points - 2 * m  # the span alone
"""),
    (r"""The example program draws the scope's pairs as a band and the spectrum on a logarithmic frequency axis.""",
     r"""The example program leaves out the frames beyond the scope's span, draws its pairs as a band and the spectrum on a
logarithmic frequency axis."""),
]

text = PATH.read_text(encoding="utf-8")
for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        sys.exit(f"anchor found {n} times: {old[:80]!r}")
    text = text.replace(old, new)

# Section 19.4's status-strip paragraph wrapped again at 120 columns (it holds no mathematics)
first = "Reset Leq and holds and its icon form one group;"
start = text.index(first)
end = text.index("\n\n", start)
para = " ".join(text[start:end].split("\n"))
text = text[:start] + textwrap.fill(para, width=120, break_long_words=False, break_on_hyphens=False) + text[end:]

PATH.write_text(text, encoding="utf-8", newline="\n")
print(f"interfaces.md: {len(EDITS)} edits and the status strip's paragraph wrapped again")
