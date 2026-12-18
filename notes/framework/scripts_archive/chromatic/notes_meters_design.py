"""Plan Sections 93.5 to 93.8: the Note, Periodicity and RPM readings for the Meters page, what the user settled, the
Peak frequency's error in cents from centroid_cents_error.py (Eq. 349), the definitions of periodicity and RPM (Eqs.
350 and 351), and the open questions with each option's mechanism and consequence; and this folder's rows in the
archive's README. Each document has a function from its text to the edited text. Run from the repository's root; run
again, it replaces the sections it wrote, provided nothing was appended after them.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTIONS = r"""
### 93.5 The user put a Note reading on the Meters page, beside Periodicity and RPM

The user chose where the chromatic reading shows and what goes with it:

- **The Meters page alone, off by default.** No other page shows a note.
- **A note shown, and kept as a whole number.** A Note panel shows the note; the trend and its log on disk keep it as
  a sequential integer whose mapping to notes is documented.
- **Proper rendering**, with a CSS class of its own where the panel needs one.
- **Two side lines on the right of the note, for tuning:** the correct frequency of the note detected, and the measured
  offset from it.
- **Two more readings from the same frequency**, after baudline's fundamental family [M22]: Periodicity and RPM
  (Section 93.7).

A panel's value is computed twice today: in the page for its display, and in the gateway for the trend's log on disk
(`gateway/src/meters_log.cpp`, `mlog_value`), by the same rule from the same message. Both will compute the new
readings. A setting a reading needs, such as a reference pitch or the events per revolution, then travels with each
trace to the gateway, as a sound level's weighting and time already do.

### 93.6 The Peak frequency is exact for a clean tone, until a harmonic's lobe overlaps the fundamental's

`scripts_archive/chromatic/centroid_cents_error.py` applies the gateway's estimate (Section 93.1) to a tone swept across
one bin, with the page's defaults: 48 kHz, 8192 points, the HFT144D window and its lobe half width $h = 7$ bins
(`research_records/chromatic/centroid_cents_error.txt`):

- **A clean tone:** the largest error is $2.3 \times 10^{-12}$ bin at E2 and $5.8 \times 10^{-14}$ bin at A4, below
  0.001 cent. With Hann ($h = 2$) it is $9.9 \times 10^{-4}$ bin at E2 and $9.8 \times 10^{-4}$ bin at A4, 0.121 and
  0.023 cent.
- **With a second harmonic at $-6$ dB and a third at $-10$ dB:** E2 is out by $8.4 \times 10^{-8}$ bin and A2 by
  $1.2 \times 10^{-11}$ bin, both below 0.001 cent. A1 (55 Hz) is out by 0.615 bin at most, 113 cents, more than a
  semitone, so the note named can be wrong. At 32768 points all three are below $4 \times 10^{-13}$ bin.

The fundamental's lobe covers bins $k_0 - h$ to $k_0 + h$ and the second harmonic's $2k_0 - h$ to $2k_0 + h$. They
are apart when $2k_0 - h > k_0 + h$, that is $k_0 > 2h$, Eq. (349):

$$
f_0 > 2h\,\frac{f_s}{N} = 14\,\frac{f_s}{N} \quad (h = 7,\ \text{HFT144D}). \tag{349}
$$

With $f_s$ = 48 000 Hz, $N$ = 8192 gives $14 \times 5.859 = 82.0$ Hz, and $N$ = 32768 gives
$14 \times 1.465 = 20.5$ Hz. Below that frequency a tone with strong harmonics can read wrong. The guitar's low E,
E2 at 82.41 Hz or bin 14.06, is just inside at 8192 points; the piano's keys below it, down to A0 at 27.5 Hz, need 32768
points. The test has no noise; noise adds a random error, which averaging lowers and which is not computed here.

### 93.7 Periodicity counts samples per cycle, and RPM divides by the events per revolution

Baudline's periodicity is "the fundamental frequency in the units samples of periodicity" [M22], Eq. (350):

$$
P = \frac{f_s}{f} \quad \text{samples}, \tag{350}
$$

with $f_s$ the input stream's rate. At 48 kHz a tone of 440 Hz gives $48\,000/440 = 109.09$ samples. Its RPM is "like
a tachometer", with the machine's parameters set by the user, a cycle type and a number of cylinders [M22]. With $k$
events per revolution, the frequency's events are counted per minute, Eq. (351):

$$
\text{RPM} = \frac{60\,f}{k}. \tag{351}
$$

A two-stroke engine of $n$ cylinders fires each cylinder once a revolution, $k = n$. A four-stroke engine fires each
once every two revolutions, $k = n/2$. A fan of $b$ blades gives $k = b$ at its blade-pass frequency, and a shaft read
once a turn gives $k = 1$.

### 93.8 The questions for the user

The questions are numbered in the order they are asked.

1. **Where the three mappings sit on the Meters page.**
   - *As units of the two frequency readings.* The Peak frequency and Frequency (crossings) panels have a Unit list
     that holds Hz alone. It gains Note, Samples (periodicity) and RPM, and Hz stays the default, so the mappings are
     off until a panel's unit is changed. Each panel converts the frequency it already reads, and a trend trace keeps
     the unit chosen, as a level's dBFS or FS does now (`traceSpec` in `meters.js`).
   - *As three readings of their own*, Note, Periodicity and RPM, in the list of readings, with no panel of them open
     at first. Each then needs a frequency source (question 2), fixed or chosen per panel.
   - *Out of the lists until a setting of the page lets them in*, in either form above.
2. **Which frequency measurements feed them.**
   - *The Peak frequency*, the spectrum's fundamental: exact for a clean tone (Section 93.6). It follows the main
     page's FFT length, window and averaging, and below Eq. (349) a tone with strong harmonics can read wrong. When a
     harmonic is the largest line, it names that harmonic. The second or the fourth gives the right note one or two
     octaves high with the right cents. The third lies $1200 \log_2 3 = 1901.96$ cents above the fundamental, an
     octave and a fifth (1900 cents) and 1.96 cents, so it gives a wrong note.
   - *The crossings* (`meas_crossing_frequency` in `measure.cpp`), counted on the scope's trace over the main page's
     time span, 10 ms by default, after the components slower than the tone are removed. They need two rising
     crossings in the trace, so a 10 ms span reads nothing below about 100 Hz and only one or two periods up to
     200 Hz; a longer span reads lower notes over more periods. A harmonic that takes the signal back below the mean,
     by more than the hysteresis of a tenth of half the peak-to-peak value, adds a crossing in every period and makes
     the reading an octave or more high.
   - *Both*, each panel converting the one it reads.
   - *A pitch estimator added for them*, such as an autocorrelation, which follows the period rather than the largest
     line and is not misled by a strong harmonic. It is new code in the gateway, with checks of its own.

   The harmonic fit's frequency (interfaces.md, Section 26.6) is the generator's tone rather than a measurement of the
   input, so it cannot serve.
3. **How the note counts octaves, and against which reference.**
   - *Scientific pitch notation*, Eq. (347): A4 = 440 Hz and the octave changing at C, as tuners and MIDI count, with
     the reference fixed.
   - *The same with the reference set per panel*, 440 Hz by default, for an orchestra's 442 Hz or a baroque 415 Hz.
     Eq. (346) takes the panel's $f_{\text{ref}}$, so every note moves with it.
   - *Baudline's calibration*, A2 = 880 Hz by default [M22], whose octave counting its manual does not give.
4. **The whole number kept for a note.**
   - *The MIDI note number*, $m$ of Eq. (347): A4 = 69, middle C = 60, one step per semitone over every octave, from
     0 (C−1, 8.18 Hz) to 127 (G9, 12 544 Hz).
   - *Semitones from the reference*, $N$ of Eq. (346): A4 = 0, negative below.
   - *The piano key number*: A0 = 1 to C8 = 88, with nothing outside the piano's range.

   With a reference other than 440 Hz, the number names the nearest note on that reference, and the log's unit column
   says which reference.
5. **Whether the offset is kept as well.**
   - *The integer alone*, as asked.
   - *Also the offset in cents*, as a reading or unit of its own, with a trace of its own.
   - *The note as a number with its fraction*, the MIDI number plus cents/100, in place of the integer.
6. **The note names.** Baudline's set, A, B♭, B, C, C♯, D, E♭, E, F, F♯, G, G♯; sharps throughout; flats throughout;
   or a choice per panel.
7. **How a note is drawn.** The large figure holds the note: its letter; the sign drawn as ♯ or ♭, or written as # or
   b; and the octave on the line, A4, or as a subscript, A₄.
8. **The second side line's unit.** The first side line holds the correct frequency of the note detected, in hertz.
   The second holds the measured offset from it, in cents, in hertz, or both.
9. **The trend's axis for a note trace.** Plain numbers, or the integer ticks labelled with note names.
10. **When a Note panel shows no note.**
    - Whenever its frequency exists, as the Peak frequency panel does.
    - Below a level of the fundamental, a gate whose value the user sets per panel.
    - Below Eq. (349)'s limit for the FFT length in use, with the reason in its tooltip.
11. **Periodicity's unit.** Samples alone, as baudline, or also the period in seconds.
12. **RPM's machine parameters.**
    - *One number*, the events per revolution $k$ of Eq. (351), 1 by default, with the engine rules of Section 93.7
      in its information tip. A single-cylinder four-stroke engine needs $k$ = 0.5.
    - *Baudline's two settings*, the cycle type (two- or four-stroke) and the cylinders.
    - *Both*: a kind (events per revolution, two-stroke engine, four-stroke engine) and its count.
"""

ROWS = """| `chromatic/centroid_cents_error.py` | The spectrum's fundamental frequency estimate (power-weighted lobe centre) swept across one bin: its error in bins and cents for a clean tone (HFT144D and Hann, E2 and A4) and with harmonics at -6 and -10 dB (A1, E2, A2 at 8192 and 32768 points). Gave plan Section 93.6 and `research_records/chromatic/centroid_cents_error.txt`. | Check |
| `chromatic/notes_meters_design.py` | Plan Sections 93.5 to 93.8: the Note, Periodicity and RPM readings for the Meters page, what the user settled, the Peak frequency's error (Eq. 349), periodicity and RPM (Eqs. 350, 351), the twelve open questions; these rows. | Historical |
"""


def edit_plan(s):
    end = "   that sets the tone generator to a note.\n"
    head = "\n### 93.5 The user put a Note reading on the Meters page"
    if head in s:
        i = s.index(head)
        assert "\n### 94" not in s[i:] and "\n## " not in s[i:], "text was appended after Section 93.8"
        s = s[:i]
    assert s.endswith(end), "Section 93.4 is no longer the end of the plan"
    return s + SECTIONS


def edit_readme(s):
    if "| `chromatic/notes_meters_design.py` |" in s:
        return s
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `chromatic/notes_chromatic.py` |"))
    assert s.count(anchor) == 1
    return s.replace(anchor, anchor + ROWS)


def apply(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


if __name__ == "__main__":
    apply(PLAN, edit_plan)
    apply(README, edit_readme)
