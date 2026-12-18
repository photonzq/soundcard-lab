"""Plan Section 93: the fundamental is not read as a note of the chromatic scale yet (what the program reads now, what
baudline's chromatic measurement and piano keys do, the precision a reading in cents needs, the user's choices), the
reference [M22] after [M21], and this folder's row in the archive's README.

Each document has a function from its text to the edited text, so that a shared document can be edited from its
committed version as well as from the working copy. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""## 93. The fundamental is not read as a note of the chromatic scale yet

The user asked whether the program's FFT measurements already show the dominant tone on the chromatic scale, as
baudline's chromatic measurement does [M22]: the fundamental as an octave number, a note and cents, for transcription
and for tuning instruments. They do not. This section records what the program reads now, what baudline does, how
precise such a reading must be, and the choices it would leave to the user.

### 93.1 The program reads the fundamental in hertz only

Two readings give a tone's frequency, and no page converts either of them to a note:

- The main page's Measurements table gives the spectrum's **Fundamental**: the largest line in the measurement band
  (20 to 20 000 Hz by default) of the spectrum as averaged. Its frequency is the power-weighted centre of its main
  lobe (`gateway/src/measure.cpp`, `meas_spectrum`), shown to 0.001 Hz.
- The same table's **Frequency** comes from the waveform: the trace's crossings of its own moving average over one
  period, placed between samples by linear interpolation (`meas_crossing_frequency`).
- The Meters page shows both as readings, "Peak frequency" and "Frequency (crossings)", with large figures and a
  trend.

The cursor readouts give hertz, and the tone generator takes a frequency in hertz. Of the programs the survey read,
Visual Analyser has a chromatic and 88-key piano tuner (`research_records/va_findings.md`, S14). The comparison of
Section 20 has no row for one, and baudline is not among its 16 programs.

### 93.2 Baudline reads the fundamental as octave, note and cents, and sets notes from a keyboard

Baudline's manual describes its chromatic measurement as a display of "the fundamental frequency in units of the
chromatic scale" [M22, chromatic measurement]. It shows the octave number, the semitone's note and cents, with 100
cents to a semitone and the notes A, Bb, B, C, C#, D, Eb, E, F, F#, G and G#; a semitone is rounded up or down at 50
cents. Its A2 calibration can be set to one of several fixed values or taken from the tone generator. The frequency it
converts is the fundamental, whose default rule takes the primary peak: the largest bin, its frequency refined by
baudline's "uHz-rotator" algorithm in the complex domain. The manual gives no example and does not say whether the
octave number changes at A or at C.

Its piano keys window is "a chromatic scale controller for the play deck and tone generator output sources" [M22,
piano keys]. A click on one of its keys, three octaves of them, also reachable from the computer's keyboard, sets
those sources to the note; the window makes no sound itself. Its default calibration is A2 = 880 Hz, which standard
notation calls A5. Pitch bend is set in cents, and highlighted keys follow the crosshairs in the spectrum, as an aid
to transcription.

### 93.3 A cent is a small part of an FFT bin

A reading on the chromatic scale counts semitones from a reference frequency $f_\mathrm{ref}$, Eq. (346):

$$
n = 12 \log_2 \frac{f}{f_\mathrm{ref}}, \qquad N = \operatorname{round}(n), \qquad c = 100\,(n - N), \tag{346}
$$

with $N$ the nearest semitone and $c$ the cents from it, from $-50$ to $+50$. In scientific pitch notation, with
$f_\mathrm{ref}$ = A4 = 440 Hz, the key number $m$ gives the note, counted from C as C, C#, D, Eb, E, F, F#, G, G#,
A, Bb and B, and the octave, Eq. (347):

$$
m = 69 + N, \qquad \text{note} = \text{name}[\,m \bmod 12\,], \qquad \text{octave} = \lfloor m/12 \rfloor - 1. \tag{347}
$$

So 440 Hz gives $n = 0$, $m = 69$: A4 and 0 cents. Middle C, 261.626 Hz, gives
$n = 12 \log_2 (261.626/440) = -9.000$ and $m = 60$: C4.

Since $100\,n = 1200 \log_2 (f/f_\mathrm{ref})$ cents, differentiating gives the cents a hertz is worth at $f$, and the
hertz one cent is worth, Eq. (348):

$$
\frac{\mathrm{d}c}{\mathrm{d}f} = \frac{1200}{f \ln 2} = \frac{1731.2}{f}\ \frac{\text{cent}}{\text{Hz}},
\qquad \Delta f_{1\,\text{cent}} = \frac{f}{1731.2}. \tag{348}
$$

At the guitar's lowest string, E2 = 82.407 Hz, one cent is $82.407/1731.2 = 0.0476$ Hz; at A4 it is
$440/1731.2 = 0.254$ Hz. At the piano's lowest key, A0 = 27.5 Hz, it is 0.0159 Hz, and at its highest, C8 =
4186.0 Hz, 2.42 Hz. The spectrum's bin at 48 kHz and 8192 points is $48\,000/8192 = 5.859$ Hz, so one cent is 1/123
of a bin at E2, 1/23 at A4 and 1/369 at A0.

A reading in cents therefore depends on how far below one bin the frequency estimate is right, and neither estimate of
Section 93.1 has been measured for that. The lobe centre's error depends on the window and on where the tone falls
between two bins. The crossings are exact for a clean tone but count extra crossings where harmonics bring the waveform
back across its mean within a period. A tone of known frequency, swept across one bin, would show each estimate's error
in cents before a reading is trusted. The largest line also need not be the fundamental: a low piano note, for
example, can carry more power in a harmonic than in its fundamental, and a reading of the largest line then names the
note an octave, or an octave and a fifth, above. Baudline's default rule has the same limit. An estimate of the pitch
from the whole harmonic series, the common factor of its lines or the period of its autocorrelation, avoids it, at the
cost of a new estimator.

### 93.4 Four choices are the user's

1. **Which frequency is read.** The spectrum's fundamental (the largest line, its lobe centre), the crossings, or a
   new estimate of the pitch from the harmonic series. The first two exist; the third finds a weak fundamental but is
   new work. Each would first be checked for its error in cents, Section 93.3.
2. **How octaves are counted, and against which reference.** Scientific pitch notation, Eq. (347): A4 = 440 Hz and
   the octave changing at C, as tuners and MIDI count. Or baudline's calibration, A2 = 880 Hz by default [M22]. The
   reference could be set, for example to 442 or 415 Hz.
3. **The note names.** Baudline's set, flats and sharps mixed as in Section 93.2, or sharps throughout.
4. **Where it shows.** A line under the Fundamental in the Measurements table; a reading on the Meters page, whose
   large figures and trend suit tuning; the spectrum cursor's readout; and, as baudline's piano keys do, a keyboard
   that sets the tone generator to a note.
"""

REFERENCE = """- [M22] SigBlips, baudline manual: the measurements, among them the chromatic measurement and the fundamental's
  rules, https://www.baudline.com/manual/measurements.html#chromatic; the piano keys window,
  https://www.baudline.com/manual/piano_keys.html
"""

ROW = """| `chromatic/notes_chromatic.py` | Plan Section 93: no chromatic reading of the fundamental yet; what the program reads, baudline's chromatic measurement and piano keys, the precision in cents against the FFT's bin (Eqs. 346-348), the user's four choices; reference [M22]; this row. | Historical |
"""


def edit_plan(s):
    if "## 93. The fundamental is not read as a note" in s:
        raise SystemExit("already done")
    anchor = "  `doc/ALGORITHMS.md`; GNU AGPL 3.0. https://github.com/dgo42/Phonalyser\n"
    assert s.count(anchor) == 1
    s = s.replace(anchor, anchor + REFERENCE)
    if not s.endswith("\n"):
        s += "\n"
    return s + "\n" + SECTION


def edit_readme(s):
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `port_taken/notes_hold_page.py` |"))
    assert s.count(anchor) == 1
    return s.replace(anchor, anchor + ROW)


def apply(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


if __name__ == "__main__":
    apply(PLAN, edit_plan)
    apply(README, edit_readme)
