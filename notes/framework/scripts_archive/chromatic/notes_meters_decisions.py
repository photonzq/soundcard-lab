"""Plan Section 93.9: the user's answers to the questions of Section 93.8 and to the six that followed in the dialog,
which settle the Note reading of the Meters page and the samples, s and RPM units of its two frequency readings; the
note's correct frequency (Eq. 352) and the events per revolution (Eq. 353), with a worked example of each; and this
script's row in the archive's README. Run from the repository's root; run again, it replaces the section it wrote,
provided nothing was appended after it.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""
### 93.9 The user's answers settle the Note reading and three new units of the frequency readings

The user answered the twelve questions of Section 93.8 and six more that followed from them: how a Note panel picks
its frequency, what a panel set to cents shows, the side lines' layout, the gate a new panel starts with, notes above
G9, and the reference's range.

**The Note reading** is a reading of its own in the Meters page's list, beside the Peak frequency and the Frequency
(crossings), and no Note panel is open at first.

- *Its frequency* is the Peak frequency or the Frequency (crossings), chosen by a Source setting behind the panel's
  gear (the panel's existing settings), the Peak frequency first. Its reference and its gate are set there too.
- *Its reference* is A4, 440 Hz for a new panel, and any positive value is accepted. The note follows scientific
  pitch notation: Eq. (346) with the panel's $f_\mathrm{ref}$, then Eq. (347). The page and the gateway both take the
  nearest semitone as $N = \lfloor n + 1/2 \rfloor$, so $c$ runs from $-50$ up to, but not including, $+50$, and a
  tone exactly 50 cents above a note names the note above.
- *Its units* are Note and Cents. With Note, the trend and the log keep the MIDI number $m$ of Eq. (347), an integer;
  with Cents they keep $c$. The panel looks the same with either. The numbering continues past 127 (G9, 12 544 Hz):
  20 kHz gives $69 + 12 \log_2 (20\,000/440) = 135.08$, so $m = 135$, D♯10. It continues below 0 by the same rule.
- *Its names* are the sharps throughout, counted from C: C, C♯, D, D♯, E, F, F♯, G, G♯, A, A♯ and B. The note is
  drawn with the music signs and the octave as a subscript, by a CSS class of the Note panel's own.
- *Its side lines* stand on the right of the note, one above the other: the note's correct frequency $f_N$ of
  Eq. (352), with 2 decimals; the offset in cents, with the panel's Digits, 1 by default; and the offset in hertz,
  $f - f_N$, in smaller type.

$$
f_N = f_\mathrm{ref}\,2^{N/12}. \tag{352}
$$

For example, a tone of 463.00 Hz against $f_\mathrm{ref}$ = 440 Hz gives
$n = 12 \log_2 (463.00/440) = 0.8821$, $N = \lfloor 0.8821 + 0.5 \rfloor = 1$ and
$c = 100\,(0.8821 - 1) = -11.79$ cents. Eq. (347) gives $m = 70$, name[$70 \bmod 12$] = name[10] = A♯ and octave
$\lfloor 70/12 \rfloor - 1 = 4$: A♯4. Eq. (352) gives $f_N = 440 \times 2^{1/12} = 466.16$ Hz, so the side lines
read 466.16 Hz, $-11.8$ ¢ and $463.00 - 466.16 = -3.16$ Hz.

- *A level gate*, behind the gear, is a level of the fundamental in dBFS, $-60$ dBFS for a new panel. It is compared
  with the spectrum's fundamental level (`level_dbfs`) on the panel's channel. Below it, or with no level, the panel
  shows a dash, and the trend and the log keep nothing. The harmonic limit of Eq. (349) blanks nothing; the Note
  panel's information tip states it.
- *The trend's axis* for a Note trace has whole-number ticks labelled with the note names. A Cents trace has numbers.
- *The log's unit column* names the reference: `MIDI (A4=440 Hz)` and `cents (A4=440 Hz)`.

**Periodicity and RPM** are units of the Peak frequency and the Frequency (crossings), after Hz, which stays the
first:

- *samples*, the periodicity $P$ of Eq. (350), with $f_s$ the input stream's rate;
- *s*, the period $T = 1/f$, shown with an SI prefix: 440 Hz gives $T = 1/440 = 2.273$ ms;
- *RPM*, Eq. (351), with the kind and the count behind the panel's gear. The kind is Events per revolution,
  Two-stroke engine or Four-stroke engine, and $k$ follows from the count $n$ by Eq. (353):

$$
k =
\begin{cases}
n & \text{for } n \text{ events per revolution, or a two-stroke engine of } n \text{ cylinders,} \\
n/2 & \text{for a four-stroke engine of } n \text{ cylinders.}
\end{cases}
\tag{353}
$$

A four-stroke engine of 4 cylinders at 3000 RPM has $k = 4/2 = 2$ and fires at $f = 3000 \times 2/60 = 100$ Hz;
Eq. (351) gives back $60 \times 100/2 = 3000$ RPM. The log's unit column reads `samples`, `s`, or RPM with its machine,
such as `RPM (four-stroke, 4 cylinders)`, `RPM (two-stroke, 1 cylinder)` or `RPM (2 events per revolution)`.
"""

ROW = """| `chromatic/notes_meters_decisions.py` | Plan Section 93.9: the user's answers that settle the Note reading (source, reference, MIDI and cents units, names, side lines, level gate, trend ticks, log units) and the samples, s and RPM units of the frequency readings; Eqs. 352 and 353 with examples; this row. | Historical |
"""


def edit_plan(s):
    head = "\n### 93.9 The user's answers settle the Note reading"
    last = "    - *Both*: a kind (events per revolution, two-stroke engine, four-stroke engine) and its count.\n"
    if head in s:
        i = s.index(head)
        assert "\n### 94" not in s[i:] and "\n## " not in s[i:], "text was appended after Section 93.9"
        s = s[:i]
    assert s.endswith(last), "Section 93.8 is no longer the end of the plan"
    return s + SECTION


def edit_readme(s):
    if "| `chromatic/notes_meters_decisions.py` |" in s:
        return s
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `chromatic/notes_meters_design.py` |"))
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
