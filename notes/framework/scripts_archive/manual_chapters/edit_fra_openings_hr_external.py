"""The openings of the manual's Chapters 9 and 23 name H_r and the excitation from elsewhere, as the user asked (the
chapters' openings only, not the outline), and the source map's rows of the two sections that changed list their
sources; the scripts' index gains this script's row and that of commit_fra_openings.py.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone, whatever the working file holds; the result is written to the working file as
UTF-8 with HEAD's line endings (LF). Every new line outside a table is at most 120 characters (the manual's and the
notes' rule).

Usage, from anywhere:
    python edit_fra_openings_hr_external.py <repository root> [--check]
--check writes nothing and says, for each file, whether the working file already holds HEAD's text with the edits.
commit_fra_openings.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

CH9 = "notes/manual/ch09_fra_page.md"
CH23 = "notes/manual/ch23_frequency_response.md"
MAP = "notes/manual/source_map.md"
INDEX = "notes/framework/scripts_archive/README.md"

EDITS = {
    CH9: [
        # The page's description: the three two-input estimates and the device excited from elsewhere.
        (r"""an external trigger, which with one input is the impulse response itself. [@sec:freq-response] derives what each part
computes and [@sec:curve-fit] the curve fit; this chapter is about the page.
""",
         r"""an external trigger, which with one input is the impulse response itself. With two inputs the stepped sine gives three
estimates of the response at each frequency: $H_1$ and $H_2$, the estimates of dual-channel FFT analysis, and
$H_\mathrm{r}$, the ratio of the two inputs' amplitudes at the step's frequency, which noise on the response does not
bias and noise on the reference biases far less than it biases $H_1$ ([@sec:fr-stepped-two]). A device that something
else excites, such as a shaker on another generator or a structure struck with an impact hammer, is measured without
playing anything, from two inputs whose reference carries the excitation ([@sec:fra-page-external]): the Stepped sine
with every Stimulus output unticked averages the two inputs segment by segment until Cancel, and the External trigger
with more than one hit averages one record per hit, either giving $H_1$, $H_2$ and the coherence at every FFT bin of
the band. [@sec:freq-response] derives what each part computes and [@sec:curve-fit] the curve fit; this chapter is
about the page.
"""),
        # The plots: Coherence also for a device excited from elsewhere, which has no H_r; the three line styles are a
        # stepped sine's (an impulse method with a reference draws one curve); the rest of the paragraph refilled.
        (r"""**Coherence** for a stepped sine with two inputs; **SNR**; **Stimulus level** for the automatic level; **Distortion**;
**Room acoustics** and **Speech intelligibility (STI)**, while the newest impulse's measurement is the one picked last;
and **Time response**. With two inputs the Magnitude, Phase and Group delay plots draw $H_1$ solid, $H_2$ dashed
and $H_\mathrm{r}$ dotted, which the cursor's readout names. Coherence, SNR, Stimulus
level, Distortion, Room acoustics, STI and Time response fold to their heading with the minimize button in their corner,
and stay folded across reloads; the others do not fold. A movable separator lies between the two columns: dragging it
moves a guide line, a release applies it, the arrow keys move it by 16 pixels, and a double click or Home restores the
usual width of 320 pixels. In a window 720 pixels wide or narrower, the side column moves above the plots.
""",
         r"""**Coherence** for a stepped sine with two inputs and for a device excited from elsewhere; **SNR**; **Stimulus level**
for the automatic level; **Distortion**; **Room acoustics** and **Speech intelligibility (STI)**, while the newest
impulse's measurement is the one picked last; and **Time response**. For a stepped sine with two inputs the Magnitude,
Phase and Group delay plots draw $H_1$ solid, $H_2$ dashed and $H_\mathrm{r}$ dotted, which the cursor's readout
names; a device excited from elsewhere has no $H_\mathrm{r}$, which needs the program's own sine to fit the two inputs
against. Coherence, SNR, Stimulus level, Distortion, Room acoustics, STI and Time response fold to their heading with
the minimize button in their corner, and stay folded across reloads; the others do not fold. A movable separator lies
between the two columns: dragging it moves a guide line, a release applies it, the arrow keys move it by 16 pixels,
and a double click or Home restores the usual width of 320 pixels. In a window 720 pixels wide or narrower, the side
column moves above the plots.
"""),
    ],
    CH23: [
        # The chapter's list of what it derives, in the chapter's order.
        (r"""gain and a phase, at every frequency of a band. This chapter derives what the engine and the gateway compute for it:
the stepped sine with one input and with two, the dwell of each point, the impulse methods, the harmonic responses of a
synchronised sweep, the signal-to-noise ratio of each point, the gate and the normalisation at 1 kHz, the group delay,
the loop's margins and the comparisons, and the automatic refinement and the automatic level. The curve fit of a
measured response has a chapter of its own ([@sec:curve-fit]).
""",
         r"""gain and a phase, at every frequency of a band. This chapter derives what the engine and the gateway compute for it:
the stepped sine with one input and with two, the latter with its three estimates $H_1$, $H_2$ and $H_\mathrm{r}$ and
the coherence, the dwell of each point, the impulse methods, the averages per FFT bin that measure a device excited
from elsewhere, the harmonic responses of a synchronised sweep, the signal-to-noise ratio of each point, the gate and
the normalisation at 1 kHz, the group delay, the loop's margins and the comparisons, and the automatic refinement and
the automatic level. The curve fit of a measured response has a chapter of its own ([@sec:curve-fit]).
"""),
        # The lead of the two-input section: the three estimates, H_r derived in the section's last subsection.
        (r"""whose phase does not matter since it cancels in the ratio, and the ratio removes whatever lies outside the device: the
output's own response, a cable, and the delay between the output and the inputs.
""",
         r"""whose phase does not matter since it cancels in the ratio, and the ratio removes whatever lies outside the device: the
output's own response, a cable, and the delay between the output and the inputs. The program forms three estimates of
the ratio from each step's window: $H_1$ and $H_2$, the two estimates of dual-channel FFT analysis, with the
coherence, and $H_\mathrm{r}$, the ratio of the two inputs' fitted amplitudes ([@eq:fr-ratio]), which noise on the
response does not bias and noise on the reference biases far less than it biases $H_1$ ([@tbl:fr-ratio]).
"""),
        (r"""it forms the two estimates of the response and the coherence,
""",
         r"""it forms the first two, $H_1$ and $H_2$, and the coherence,
"""),
    ],
    MAP: [
        # The two rows whose sections now draw on Section 175 (H_r) and Section 176 (the excitation from elsewhere).
        (r"""| `sec:fra-page`, the page and where its settings live | P45.7, P51, P86 | I13, I30.5, I30.6 |""",
         r"""| `sec:fra-page`, the page and where its settings live | P45.7, P51, P86, P175.7, P175.8, P176, P176.11 | I13, I13.13, I13.14, I30.5, I30.6 |"""),
        (r"""| `sec:fr-stepped-two`, the stepped sine with two inputs | P45 (its opening) | I13, I13.1 |""",
         r"""| `sec:fr-stepped-two`, the stepped sine with two inputs | P45 (its opening), P175 (Eqs. 572 to 574), P175.7, P175.8 | I13, I13.1, I13.13 |"""),
    ],
}

ROWS = r"""| `manual_chapters/edit_fra_openings_hr_external.py` | The openings of Chapters 9 and 23 name $H_\mathrm{r}$ and the excitation from elsewhere, as the user asked (the chapters' openings only, not the outline): Chapter 9's first paragraph (the three two-input estimates, a device excited from elsewhere measured with nothing played) and its list of plots (Coherence there too, no $H_\mathrm{r}$ there, the three line styles a stepped sine's), Chapter 23's list of what it derives and the lead of its two-input section; the source map's rows `sec:fra-page` and `sec:fr-stepped-two` gain P175, P176, I13.13 and I13.14; these rows. Each replaced text found once in HEAD's file, the new lines at most 120 characters. Arguments: the repository's root, `--check` to compare only. | Historical |
| `manual_chapters/commit_fra_openings.py` | The commit of that edit: HEAD's files with its edits alone, rebuilt by its `expected()` and compared with the working files, and the two scripts, through a temporary index; main moved only if still at the HEAD read, the shared index's entries for these paths set to the new blobs, the committed blobs read back. Arguments: the repository's root and the message file. | Historical |
"""
ANCHOR = "| `manual_chapters/commit_herlufsen.py` |"


def head_text(root, path):
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                         capture_output=True, check=True).stdout
    return out.decode("utf-8")


def apply(text, path):
    for old, new in EDITS.get(path, []):
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    if path == INDEX:
        lines = text.split("\n")
        at = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
        if len(at) != 1:
            raise SystemExit(f"{path}: the anchor row occurs {len(at)} times")
        lines[at[0] + 1:at[0] + 1] = ROWS.rstrip("\n").split("\n")
        text = "\n".join(lines)
    return text


def expected(root):
    """HEAD's text of each changed file with this work's edits, by path."""
    return {path: apply(head_text(root, path), path) for path in (CH9, CH23, MAP, INDEX)}


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    for path, text in expected(root).items():
        data = text.encode("utf-8")
        target = root / path
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
