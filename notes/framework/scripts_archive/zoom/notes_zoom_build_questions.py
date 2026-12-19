"""Plan Section 99.10: the questions that building the zoom spectrum of Section 99.9 raises, each with its options,
how each works and what can happen, and the choices the build makes on its own (written before the user is asked).

Appends the section to the end of notes/framework/framework_plan.md (Section 99 is the plan's last), in the file's
own line endings. Refuses to run twice (the heading is looked for first).

Run:  python notes_zoom_build_questions.py REPO_ROOT
"""
import sys
from pathlib import Path

TEXT = r"""
### 99.10 Questions the build raises

Building the list of Section 99.9 in the engine, the gateway and a window brings out six choices that the decided
design leaves open. Each is given with its options, how each works and what can happen; the first option of each is
the one suggested.

1. **Where the zoom window is opened, and how it gets the main page's cursor.** One of the window's centres is the main
   page's spectrum cursor (Section 99.9, item 5). The X–Y and 3D windows are opened by the main page and hear only from
   it, through `window.postMessage` (interfaces.md, Sections 33 and 35); a window opened from another page has no hold
   on the main page.
   - *A Zoom button in the main page's spectrum heading and one beside each demodulator on the Lock-in page.* Both open
     the same window, the second with that demodulator chosen. The window has a connection of its own to the gateway,
     as every page has, for the zoom's frames and the lock-in's settings, and the main page sends its cursor on a
     channel that every window of the same origin hears (the browser's `BroadcastChannel`), so that the cursor is there
     whichever page opened the window, while the main page is open.
   - *Only in the main page's spectrum heading*, as the 3D button sits in the spectrogram's: the main page is the
     opener and hands the window its cursor, as it hands the 3D window its rows.
   - *Only on the Lock-in page*, beside each demodulator; the cursor then needs the channel of the first option.
2. **A demodulator that is off.** The window chooses one of the bank's eight, and the zoom takes its product with its
   input and harmonic as the Lock-in page set them (Section 99.9, item 1).
   - *All eight listed; a centre set in the window switches an off one on*, with the settings the gateway keeps for it
     (its input, harmonic and filter as last set on the Lock-in page, or that page's defaults: input 1 alone,
     harmonic 1) and the window's reference. The Lock-in page then shows it on.
   - *Only the demodulators that are on*: the user sets one on the Lock-in page first, and the window says so while
     none is on.
   - *All eight, and the window also sets the input and the harmonic*, so that the zoom needs no visit to the Lock-in
     page.
3. **The window over a record**, $w$ of Eq. (377). A component lying between two lines spreads over the others
   through the window's sidelobes: one half way between two lines leaves, ten and a half lines away, $-71.1$ dB with
   Hann, $-144.3$ dB with HFT144D and $-183.2$ dB with Albrecht's 7-term window, and a hundred and a half lines away
   $-130.1$, $-180.6$ and $-183.5$ dB (`scripts_archive/zoom/zoom_window_leakage.py`). A component exactly on a line,
   as a carrier whose centre is locked to its generator tone or followed by a PLL, leaks into no line beyond the
   window's main lobe while the record is whole, but the record in progress, padded with zeros, spreads even that one.
   The windows' noise bandwidths and sidelobes are those of Table 123.
   - *The spectrum's list of Table 123, HFT144D by default as on the main page*: a line between two read within
     0.002 dB, sidelobes below $-144$ dB, but 4.54 lines of noise bandwidth, a floor of one line 4.8 dB above Hann's,
     and lines three times as broad.
   - *The same list, Albrecht's 7-term window by default*: sidelobes below $-180$ dB, beyond the chain's 160 dB; 2.63
     lines; a line half way between two reads up to 0.49 dB low.
   - *The same list, Hann by default*: the narrowest lines, 1.5, and the lowest floor, but a strong component between
     lines masks what lies within a few tens of lines of it.
4. **How long the average runs.** Section 99.9 decided RMS over completed records only, not its length.
   - *Every completed record until Clear, or a count after which the average is complete and stops, as the spectrum's
     linear average; with Clear, Stop and Continue.*
   - *Every completed record until Clear*, with Clear alone.
   - *A count alone*, after which the average stops until Clear.
5. **The frequency axis.**
   - *Absolute frequencies, the centre $f_z$ and $\pm S/2$ about it, with a switch to the offset from the centre.*
     With a centre that follows a PLL, the absolute labels move with the carrier while the lines stay where they are
     relative to it.
   - *The offset from the centre, with a switch to absolute frequencies*, as a phase-noise plot reads.
   - *Absolute frequencies alone*, as the 35670A shows its zoom.
6. **When the window closes.** A record of 12 800 lines takes 5.8 min at $m = 10$ and 99.4 h at $m = 20$ (Section
   99.8), and an average of many records longer still.
   - *The zoom runs on in the engine until it is switched off in the window*, which has On and Off: a window opened
     again shows the average so far, and the tapped demodulator stays in use meanwhile.
   - *It stops when the last window that shows it closes*, as the X–Y window's persistence does (interfaces.md,
     Section 33.5); a window opened again starts again.

**What the build does without a question**, as the way to carry out what was decided:

- *The record's ring holds more than $N$ outputs*: at least $2N$, and $N$ more than the outputs of a quarter of a
  second, so that a record that has just completed is still whole while the next one fills and while the worker thread
  wakes to read it (it wakes at most 50 ms apart). A record overwritten before the worker could read it is counted as
  lost and logged.
- *The transform of $N$ complex points as two real ones* of the double-precision FFT (`engine/src/fft.h`): the real and
  the imaginary parts are transformed apart and joined, $Z_k = A_k + i B_k$ and $Z_{N-k} = A_k^{*} + i B_k^{*}$. The
  plans come from the wisdom as the spectrum's do, and `fft_wisdom` already measures every power of two from 16 to
  1 048 576 points (Section 98), the lengths 128 to 16 384 among them, so that nothing is measured while the engine
  runs.
- *A phase offset set on the Lock-in page while the zoom runs* (Auto phase or one typed, interfaces.md, Section 16.9)
  turns the tapped product by a constant angle. The zoom turns it back, by the difference from the offset in force at
  its last reset, so that a record goes on without a step; the power of its lines would be the same either way.
- *Rows come at most 100 a second.* Where records complete faster, consecutive records are averaged (power) into one
  row, as the main page's spectrogram averages its segments beyond 100 rows a second (interfaces.md, Section 8). At
  48 kHz this happens only at $m = 1$ with 128 lines, 187.5 records a second.
"""


def main(root):
    plan = Path(root) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes()
    text = raw.decode("utf-8")
    if "### 99.10 " in text:
        print("Section 99.10 is there already; nothing written")
        return 1
    eol = "\r\n" if "\r\n" in text else "\n"
    body = TEXT.replace("\n", eol)
    if not text.endswith(eol):
        text += eol
    plan.write_bytes((text + body).encode("utf-8"))
    print(f"appended Section 99.10 ({TEXT.count(chr(10))} lines) to {plan.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
