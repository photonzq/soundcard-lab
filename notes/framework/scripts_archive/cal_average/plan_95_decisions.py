"""One-off edit of framework_plan.md, Section 95: the figures of the three ways of taking the seconds (Figures 239 to
241) and of the two DMM fields (Figure 242), the field's name Amplitude (V pp), the user's decisions (Section 95.7) and
the reading and the field as built, with the page's figure (Section 95.8, Figure 243).

Argument: the path of framework_plan.md.
"""
import sys

FIGS_95_2 = r"""
![Figure 239](figures/framework_read_after.png)

*Figure 239. Design A: the newest second before the press read at once, and each further second read by a pass of the
gateway's loop once the engine has written it; the reading runs after the press, and a stall or a restart of the stream
ends it. From `scripts_archive/fig_cal_average.py`.*

![Figure 240](figures/framework_read_fresh.png)

*Figure 240. Design B: the gateway waits for $N$ new seconds after the press, so that nothing from before it enters the
reading, and every reading waits, a single second too. From `scripts_archive/fig_cal_average.py`.*

![Figure 241](figures/framework_read_ring.png)

*Figure 241. Design C, the one chosen (Section 95.7): the newest $N$ seconds taken from the engine's ring at once when
Read is pressed, copied oldest first and each checked intact, each read, and their rms values averaged; nothing runs
after the press. From `scripts_archive/fig_cal_average.py`.*
"""

FIG_95_6 = r"""
![Figure 242](figures/framework_dmm_vpp.png)

*Figure 242. The DMM's value in two fields: what the instrument shows, in V rms or in V pp, typed into either field,
which fills the other; Set K takes the field typed last, in V rms, and the gateway computes the factor as before. From
`scripts_archive/fig_cal_average.py`.*
"""

DECISIONS = r"""### 95.7 Decisions

The user decided the four questions.

- **The seconds: C**, the newest $N$ seconds before the request, all from the engine's ring at once (Figure 241).
  Nothing runs after the press, so the progress and the ways of ending a run early of Section 95.4 do not arise. The
  user answered that question too, with Stop keeping the seconds read so far; that answer holds only for a reading
  that runs, and with C there is none.
- **The mean: the amplitude mean** $\bar{x}_\mathrm{A}$ of Eq. (356), the mean a DMM's statistics give of its readings
  in volts. By Eq. (358) a noise in the line's lobe makes it read $2.17\,r$ dB high, half the power mean's error: for a
  tone 40 dB above that noise, 0.0002 dB.
- **The largest $N$: 10 s.** The user first chose 60 s, asking for a note in the code that the gain-stability record
  makes a longer average hardly worth having. Since C takes every second from the ring, which holds 10.9 s at the
  standard rates (Section 95.1), the user then set the limit at 10 s. The gain-stability record (`gain_stability.md`,
  Sections 4 and 7) found the level's Allan deviation nearly flat from 1 to 10 s, a flicker floor of the gain of
  about 1.1 ppm on the line input and 1.26 ppm on the microphone input that a longer average does not lower; beyond
  10 s the gain wanders, by about 5 ppm at 94 s and 33 ppm at 798 s. The comment on `kReadAveragesMax` in
  `calibration.cpp` gives both reasons.
- **The V pp field** in both tables, as Section 95.6 and Figure 242 describe; the user asked for it as it is, without a
  design question.

### 95.8 The averaged reading and the V pp field as built

**The gateway** (`gateway/src/calibration.cpp`). `read` takes `averages`, a whole number from 1 to
`kReadAveragesMax` = 10, and 1 without it or with null; any other value is refused, "the averages must be a whole
number from 1 to 10". `do_read` takes $N$ blocks of `seconds` each (0.2 to 5 s as before; the page sends 1 s). Before
copying, it compares $N$ blocks with the ring's room, its capacity less the largest write the engine makes, and
refuses a reading that does not fit, "the engine's ring holds T s of the input, less than S s; take fewer averages",
which only an engine started with `--ring-seconds` below 10 can give. It notes the write count once and copies the
blocks oldest first, the oldest being the nearest to being overwritten, each copy checking that its frames were still
intact (`stream_copy_range`); it keeps the input's samples of each block and reads each block with the gateway's lock
released, as the single reading did. The reading holds the amplitude mean of the blocks' $x_\mathrm{rms}$, its level
$20 \log_{10}(\sqrt{2}\,\bar{x}_\mathrm{A})$ dBFS, the mean of the lines' frequencies, the power mean of their THD+N,
"clipped" when any block clipped, and the number of blocks, which the state gives as `reading.averages`. A block
without a tone refuses the whole reading and names it: "no tone near 1000 Hz on input 2 in reading 3 of 10". The reply
adds ", the mean of 10 readings of 1 s". One block gives the reading of before, its level now computed from its
$x_\mathrm{rms}$ and back, which changes it only by rounding. At 192 kHz and 10 s the blocks held take
$10 \times 192\,000$ samples of 8 bytes, 15.4 MB, for the time of the request; each copy takes one second of every
channel's frames at a time.

**The page** (`frontend/web/calibration.html`, `calibration.js`). A panel "Input reading" under the calibration
file's holds "Averages (s)", 1 to 10 in steps of 1, 1 by default, kept in the browser (`scm-ui:calibration:averages`).
Read sends it as `averages` with `seconds` 1, and refuses a value outside 1 to 10 or not whole before sending, on the
Inputs panel's line: "refused here: enter the Averages (s) under Input reading, a whole number from 1 to 10". The
panel's information gives Eq. (356) as the amplitude mean, the level shown, that the seconds come from before the
press, and why at most 10 s. An averaged reading's title adds ", the mean of N readings of 1 s". Both tables have the
column Amplitude (V pp) after DMM (V rms) (`dmmFields`, `dmmChecked`): typing in either writes the other, rounded to 6
significant digits, and Set K takes the field typed last, a V pp value divided by $2\sqrt{2}$ exactly; an empty or
non-positive value is refused as "enter input n's DMM reading, above 0 V rms or V pp". The Outputs and Inputs
information texts name the field and Eq. (359), the Inputs' also the load a generator's setting holds at. Figure 243
shows the panels.

![Figure 243](figures/framework_cal_average_page.png)

*Figure 243. The Outputs and Inputs panels with the column Amplitude (V pp), after 0.5 V rms was typed for output 1
(1.41421 V pp written) and 1 V pp for input 2 (0.353553 V rms written), with an averaged reading of input 2, and the
Input reading panel with Averages (s) at 10. Stand-in values, rendered by headless Edge from the page's markup, style
sheets and script. From `scripts_archive/cal_average/cal_average_shots.py`.*

**The checks.** `gateway/checks/calibration_check.cpp` runs 480 checks, 35 of them new. With a stand-in input whose
newest second has the amplitude 0.125 FS and the seconds before it 0.25 FS, two averages read
$x_\mathrm{rms} = 0.1875/\sqrt{2}$ FS and $20\log_{10} 0.1875 = -14.540$ dBFS, the amplitude mean (the power mean
would read $-14.082$ dBFS and the dB mean $-15.051$), with the reply "input 2: -14.540 dBFS at 1000.00 Hz, rms
0.132583 FS, the mean of 2 readings of 1 s" and `averages` 2 in the state. Without `averages` the newest second is
read alone; ten averages give $(9 \times 0.25 + 0.125)/10/\sqrt{2}$ FS; three averages over seconds that clipped give a
warning, and one over the newest second, which did not clip, an ordinary reading; 11, 0, 2.5, -1 and a string are
refused, the reading in force kept; null counts as 1. `frontend/checks/calibration_page_check.js` runs 277 checks, 16
of them new: the averages sent, kept in the browser, and refused before sending for 11, 2.5, 0 and an empty field; the
title of an averaged reading; 1 V rms writing 2.82843 V pp and 1 V pp writing 0.353553 V rms; Set K after V pp
sending $1/(2\sqrt{2})$ V rms exactly and after V rms the value typed; clearing one field clearing the other; an
output's 2 V pp sent as $1/\sqrt{2}$ V rms; and the Outputs table's header. The nine panels' information icons, the
Inputs table's header and the two refusals' texts were brought up to date. The other 26 page checks and the other 34
gateway check programs pass unchanged. `scripts_archive/cal_average/cal_average_shots.py` rendered the page in headless
Edge at 1600 and 1280 px: the typing and the averaged reading moved no element, and the Outputs and Inputs tables fit
their panels (1244 px in 1244 px at 1600 px, 924 px in 924 px at 1280 px).

Not done: a build and the checks on Linux, and a reading of a real tone through the engine, which would exercise the
ring's room and ten seconds of a live input.
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.replace("\r\n", "\n")

    def sub(old, new):
        nonlocal t
        if t.count(old) != 1:
            sys.exit(f"expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)

    sub("the user has to wait $N$ s before pressing Read.\n",
        "the user has to wait $N$ s before pressing Read.\n" + FIGS_95_2)
    sub('Both tables, Outputs and Inputs, get a field "(V pp)" to the right of "DMM (V rms)".',
        'Both tables, Outputs and Inputs, get a field "Amplitude (V pp)" to the right of "DMM (V rms)".')
    sub("what Eq. (77) needs.\n\n### 95.7 Decisions\n", "what Eq. (77) needs.\n" + FIG_95_6 + "\n### 95.7 Decisions\n")
    i = t.index("### 95.7 Decisions\n")
    rest = t[i:]
    if "\n## " in rest:
        sys.exit("Section 95 is not the last section")
    t = t[:i] + DECISIONS
    t = t.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("Section 95: figures, decisions and as built written")


if __name__ == "__main__":
    main()
