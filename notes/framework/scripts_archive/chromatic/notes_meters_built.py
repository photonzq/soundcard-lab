"""The notes of plan Section 93.9's build: interfaces.md gains the readout's `rate` (the message table), the Note row and
the new units in Section 19.4's table, the log's rules and CSV units in Section 19.5, and Section 19.6 (the Note
reading, its documented MIDI mapping with a table, periodicity, period and RPM, what is kept and sent, the checks);
framework_plan.md's Section 93 gets a heading and an opening that say it is built, 93.1 its past tense, 93.8's
account of the crossings below 200 Hz corrected, and Section 93.10, the build with Figure 238 and its three findings;
the archive's README the rows of this build's scripts. Each edit replaces text that must occur exactly once; nothing
is written unless every edit applies. Run from the repository's root.
"""
from pathlib import Path

IFACE = Path("notes/framework/interfaces.md")
PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION_19_6 = r"""
### 19.6 The Note reading and the frequency's periodicity, period and RPM

The Meters page names a frequency on the chromatic scale, and gives its two frequency readings in three more units
(framework_plan.md, Sections 93.9 and 93.10). None of it shows at first: a Note panel is added from the list of
readings, and Hz stays the frequencies' first unit.

**The Note reading.** A Note panel or trace converts its channel's Peak frequency (`source` `peak`, the spectrum's
`f1_hz`) or its frequency from crossings (`crossings`, the waveform's `freq_hz`), as the panel's Source says, against
its reference A4 in Hz (`ref`, 440 for a new panel, any positive value):

$$
n = 12 \log_2 \frac{f}{f_\mathrm{ref}}, \qquad N = \lfloor n + 1/2 \rfloor, \qquad c = 100\,(n - N), \qquad
m = 69 + N, \qquad f_N = f_\mathrm{ref}\,2^{N/12},
$$

with $n$ the semitones from A4, $N$ the nearest semitone, $c$ the cents from it ($-50 \le c < 50$, so that a tone
exactly 50 cents above a note names the note above), $m$ the MIDI number and $f_N$ the note's own frequency. The note
is the name of $m \bmod 12$ among C, C♯, D, D♯, E, F, F♯, G, G♯, A, A♯ and B, counted from C, and its octave is
$\lfloor m/12 \rfloor - 1$; $m$ continues past 127 and below 0 by the same rule. While the spectrum's fundamental
level on the channel (`level_dbfs`) is below the panel's gate (`gate`, in dBFS, $-60$ for a new panel), or is not
given, the reading has no value.

The whole number kept for a note is its MIDI number. At A4 = 440 Hz the mapping gives, for example:

| MIDI number $m$ | Note | Frequency (Hz) |
|---|---|---|
| 0 | C−1 | 8.176 |
| 21 | A0, the piano's lowest key | 27.500 |
| 40 | E2, the guitar's lowest string | 82.407 |
| 60 | C4, middle C | 261.626 |
| 69 | A4 | 440.000 |
| 70 | A♯4 | 466.164 |
| 108 | C8, the piano's highest key | 4186.009 |
| 127 | G9, the end of the MIDI range | 12 543.854 |
| 135 | D♯10, near 20 kHz | 19 912.127 |

The unit Note keeps $m$, the unit Cents keeps $c$, and the panel shows the same with either: the note in large type,
its sharp as the music sign and its octave as a subscript (the CSS class `meter-note`), and on its right three lines,
$f_N$ with 2 decimals, $c$ with the panel's Digits and, smaller, $f - f_N$ in Hz with 2 decimals, each number in a box
of fixed width and the units in a column after them. Its settings hold Source, A4 (Hz) and Gate (dBFS). The trend
labels a Note axis's whole-number ticks with the note names. The panel's title reads "Ch 1 · Note", or
"Ch 1 · Note (crossings)"; its tooltip and the trace's title in a CSV add the source, the reference and the gate
("Channel 1: note of the peak frequency, A4 = 440 Hz, gate -60 dBFS").

**Periodicity, period and RPM.** The Peak frequency and the frequency from crossings also read in `samples`, the
periodicity $f_s/f$, with $f_s$ the readout's `rate` (Section 18); in `s`, the period $1/f$, with an SI prefix; and in
`RPM`, $60 f/k$. The events per revolution $k$ follow from the panel's Machine (`kind`) and its count (`count`, a
whole number from 1): $k$ is the count for Events per revolution (`events`) and for a Two-stroke engine (`two`, the
count being its cylinders), and half the count for a Four-stroke engine (`four`). Machine and the count, labelled
Events or Cylinders, show while the unit is RPM. A value typed that is no number, an A4 at or below 0, and a count
that is not a whole number from 1 are refused, and the field shows the value kept again.

**Kept and sent.** A panel keeps `source`, `ref` and `gate` (a Note) or `kind` and `count` (a frequency) in the
layout (Section 19.4). A trace keeps them too, and its log key adds them: `note|<ch>|<unit>|<source>|<ref>|<gate>` and
`<reading>|<ch>|RPM|<kind>|<count>`. The page's `log_traces` entries carry them and `csv_unit`, the unit as the CSV
names it: `MIDI (A4=440 Hz)`, `cents (A4=440 Hz)`, and RPM with its machine, `RPM (four-stroke, 4 cylinders)`,
`RPM (two-stroke, 1 cylinder)` or `RPM (2 events per revolution)`; samples and s keep their own. A CSV field holding a
comma is quoted, its quotes doubled, in the page's file and the gateway's alike. The gateway's log computes the same
values from each readout (`meters_log.cpp`, `note_value` and `frequency_in`). A trace added from the trend's own list
takes the defaults, the Peak frequency, A4 440 Hz, a gate of $-60$ dBFS and one event per revolution; "Add to trend"
in a panel's settings takes the panel's.

**Checks.** `frontend/checks/meters_page_check.js` ("the Note reading and the samples, s and RPM units") and
`gateway/checks/meters_log_check.cpp` (the same values from readouts, and the CSV's unit column); the readout's `rate`
in `gateway/checks/data/main_gateway.json`.
"""

IFACE_EDITS = [
("""`data_seconds` (the continuous data the averaged segments span), `equivalent_segments`, `source` (`engine` or `gateway`),""",
"""`data_seconds` (the continuous data the averaged segments span), `equivalent_segments`, `rate` (the input's sample rate the measurements were taken at, in Hz, or null without them; the Meters page's periodicity, Section 19.6), `source` (`engine` or `gateway`),"""),
("""| Peak frequency, THD, THD+N, SNR | The gateway's spectrum measurements in `readout` (Section 18) | Hz, %, %, dB |
| Frequency from crossings | The gateway's waveform measurements in `readout` (Section 18) | Hz |
""",
"""| Peak frequency, THD, THD+N, SNR | The gateway's spectrum measurements in `readout` (Section 18) | Hz, also samples, s and RPM (Section 19.6); %; %; dB |
| Frequency from crossings | The gateway's waveform measurements in `readout` (Section 18) | Hz; samples, s, RPM (Section 19.6) |
| Note | The Peak frequency or the frequency from crossings, as the panel's Source says, gated by the spectrum's fundamental level (Section 19.6) | Note (the MIDI number); Cents |
"""),
("""THD (fit) by its unit and `hd_dbc` for the harmonics, none where the message has none or the fit has no reading),""",
"""THD (fit) by its unit and `hd_dbc` for the harmonics, a Note and a frequency in samples, s or RPM as Section 19.6
gives them, none where the message has none or the fit has no reading),"""),
("""`seconds` (from the first value, three decimals), the trace's title in quotes, `value` (as JavaScript writes a
number) and `unit`, in full-scale terms.""",
"""`seconds` (from the first value, three decimals), the trace's title in quotes, `value` (as JavaScript writes a
number) and `unit`, in full-scale terms; a Note's, Cents' and RPM's unit is the one the page sends (Section 19.6),
quoted when it holds a comma."""),
("""sends `log_clear`; the entry "Kept by the gateway (h)", right of Clear CSV, sends `log_s` in seconds from hours, 0.01
to 1000.
""",
"""sends `log_clear`; the entry "Kept by the gateway (h)", right of Clear CSV, sends `log_s` in seconds from hours, 0.01
to 1000.
""" + SECTION_19_6),
]

SECTION_93_10 = r"""
### 93.10 The Note reading and the three units are built

The Meters page has the Note reading of Section 93.9 and the samples, s and RPM units of its two frequency readings
(`frontend/web/meters.js`, `meters.html`), and the gateway's log computes the same values
(`gateway/src/meters_log.cpp`). The readout carries the input's sample rate, `rate`, which the periodicity needs
(`gateway/src/main_page.cpp`). interfaces.md, Section 19.6, documents the readings, the mapping from MIDI numbers to
notes, the settings, the trace keys and the CSV units; Section 18's readout lists `rate`.

![Figure 238](figures/meters_note.png)

*Figure 238. Note panels and the frequency readings in the new units, with stand-in readouts: a Note of the Peak
frequency at 463 Hz, A♯4, beside it the note's own 466.16 Hz, −11.8 cents and −3.16 Hz; a Note of the crossings at
82.41 Hz, E2; a Note of channel 2, whose fundamental at −70 dBFS is below the gate of −60 dBFS; the Peak frequency of
463 Hz in RPM for a four-stroke engine of 4 cylinders (13 890) and in samples at 48 kHz (103.67); the crossings'
82.41 Hz as a period of 12.135 ms. Below, the trend with a Note trace stepping from A4 through A♯4 to B4, its ticks
named as notes. The pages served statically, without an engine or a gateway. Screenshot:
`scripts_archive/chromatic/render_meters_note.py`.*

The new checks pass: 48 of the page (`frontend/checks/meters_page_check.js`) and 24 of the gateway's log
(`gateway/checks/meters_log_check.cpp`), with the readout's `rate` added to the main page's reference
(`gateway/checks/data/main_gateway.json`). The gateway builds without warnings, and every page check passes.

The build found three things:

- **Section 93.8 was wrong about the crossings below 200 Hz.** The crossings follow the spectrum's fundamental only
  while the scope's trace holds two of its periods. Below that they take the trace's own largest line, which
  `meas_peak_frequency` seeks only at two periods or more, 200 Hz in 10 ms, so that a lower tone is read from one
  period or falls back to that other line, a harmonic or noise: a possibly wrong note, where 93.8 said none. The
  bullet of 93.8 is corrected, and the Note's information tip states this and the Peak frequency's limit,
  $2h\,f_s/N$ for a window of lobe half width $h$ (Eq. 349).
- **The side lines were staggered** in the first picture, their boxes being 8, 5 and 7 characters wide. They now
  stand in a grid of two columns, the numbers ending and the units starting at one place
  (`scripts_archive/chromatic/fix_meters_note_side_lines.py`).
- **A panel's open settings can be covered by the panel below.** In a window whose trend leaves the grid of panels
  258 px, two rows of panels get rows of 174 and 78 px, while a panel with its settings open is 243 px tall (six
  panels without a Note) or 319 px (a Note panel), so that the second row covers the settings. The panels'
  `min-height: 0` lets a grid of limited height shrink its rows instead of scrolling; it predates the Note reading
  (`render_meters_note.py` prints the panels' places), and the change is the user's to decide.
"""

PLAN_EDITS = [
("""## 93. The fundamental is not read as a note of the chromatic scale yet

The user asked whether the program's FFT measurements already show the dominant tone on the chromatic scale, as
baudline's chromatic measurement does [M22]: the fundamental as an octave number, a note and cents, for transcription
and for tuning instruments. They do not. This section records what the program reads now, what baudline does, how
precise such a reading must be, and the choices it would leave to the user.
""",
"""## 93. The Meters page reads the fundamental as a note of the chromatic scale

The user asked whether the program's FFT measurements already show the dominant tone on the chromatic scale, as
baudline's chromatic measurement does [M22]: the fundamental as an octave number, a note and cents, for transcription
and for tuning instruments. They did not. Sections 93.1 to 93.4 record what the program read then, what baudline
does, how precise such a reading must be and the choices it left to the user; Sections 93.5 to 93.9 the design the
user settled; and Section 93.10 the reading as built.
"""),
("""### 93.1 The program reads the fundamental in hertz only
""",
"""### 93.1 The program read the fundamental in hertz only
"""),
("""   - *The crossings* (`meas_crossing_frequency` in `measure.cpp`), counted on the scope's trace over the main page's
     time span, 10 ms by default, after the components slower than the tone are removed. They need two rising
     crossings in the trace, so a 10 ms span reads nothing below about 100 Hz and only one or two periods up to
     200 Hz; a longer span reads lower notes over more periods. A harmonic that takes the signal back below the mean,
     by more than the hysteresis of a tenth of half the peak-to-peak value, adds a crossing in every period and makes
     the reading an octave or more high.
""",
"""   - *The crossings* (`meas_crossing_frequency` in `measure.cpp`), counted on the scope's trace over the main page's
     time span, 10 ms by default, after the components slower than the tone are removed. They follow the spectrum's
     fundamental only while the trace holds two of its periods, 200 Hz at 10 ms. Below that they take the trace's own
     largest line at two periods or more, so that a lower tone is read from one period, or falls back to that line, a
     harmonic or noise, and can name a wrong note (corrected after the build, Section 93.10); a longer span reads
     lower notes over more periods. A harmonic that takes the signal back below the mean, by more than the hysteresis
     of a tenth of half the peak-to-peak value, adds a crossing in every period and makes the reading an octave or
     more high.
"""),
]

PLAN_END = """such as `RPM (four-stroke, 4 cylinders)`, `RPM (two-stroke, 1 cylinder)` or `RPM (2 events per revolution)`.
"""

ROWS = """| `chromatic/build_meters_note_page.py` | The Meters page's Note reading (Source, A4, Gate; units Note and Cents; the note with a subscript octave and three side lines; note-name ticks; self-describing CSV units) and the samples, s and RPM units with a machine and count (`frontend/web/meters.js`, `meters.html`), and the information text; plan Section 93.9. | Historical |
| `chromatic/build_meters_note_gateway.py` | The gateway's log computing the Note and the three units as the page does (`meters_log.h/.cpp`: MlogTrace's fields, `note_value`, `frequency_in`, the CSV's unit column quoted at a comma), the trace list's new fields (`meters.cpp`) and the readout's `rate` (`main_page.cpp`). | Historical |
| `chromatic/build_meters_note_checks.py` | The checks of that build: 48 in `frontend/checks/meters_page_check.js`, 24 in `gateway/checks/meters_log_check.cpp`, and `rate` in `gateway/checks/data/main_gateway.json`. | Historical |
| `chromatic/fix_meters_note_side_lines.py` | The Note panel's side lines in a grid of two columns, numbers right-aligned and units after them, after the first render showed them staggered. | Historical |
| `chromatic/fix_meters_note_help.py` | The Note's information text: the Peak frequency's harmonic limit for any window, 2h fs/N, and what the crossings need, two periods in the time span. | Historical |
| `chromatic/render_meters_note.py` | Pictures of the Note panels, a Note panel's settings and the trend with a Note trace, the pages served statically with a stand-in socket; composes the plan's Figure 238 (`figures/meters_note.png`) and prints where the panels stand with a panel's settings open. Arguments: the repository root and an output folder. | Check |
| `chromatic/notes_meters_built.py` | interfaces.md: the readout's `rate`, the Note row and new units in Section 19.4, the log's rules and units in 19.5, Section 19.6 with the MIDI mapping; plan Section 93's heading and opening, 93.1 in the past tense, 93.8's crossings corrected, Section 93.10 with Figure 238; these rows. | Historical |
"""


def edit(text, edits, name):
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{name}: an anchor occurs {n} times, nothing written: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def main():
    raws = {p: p.read_bytes().decode("utf-8") for p in (IFACE, PLAN, README)}
    texts = {p: r.replace("\r\n", "\n") for p, r in raws.items()}
    if "### 19.6 The Note reading" in texts[IFACE] or "### 93.10 " in texts[PLAN]:
        raise SystemExit("already applied: nothing written")
    texts[IFACE] = edit(texts[IFACE], IFACE_EDITS, "interfaces.md")
    plan = edit(texts[PLAN], PLAN_EDITS, "framework_plan.md")
    if not plan.endswith(PLAN_END):
        raise SystemExit("Section 93.9 is no longer the end of the plan: nothing written")
    texts[PLAN] = plan + SECTION_93_10
    anchor = next(l for l in texts[README].splitlines(keepends=True)
                  if l.startswith("| `chromatic/notes_meters_decisions.py` |"))
    texts[README] = edit(texts[README], [(anchor, anchor + ROWS)], "README.md")
    for p, t in texts.items():
        p.write_bytes((t.replace("\n", "\r\n") if "\r\n" in raws[p] else t).encode("utf-8"))
        print("edited", p)


if __name__ == "__main__":
    main()
