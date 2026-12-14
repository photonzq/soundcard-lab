"""Adds Section 72 to framework_plan.md (the slip test's openings of the E2x2 under Windows against those under Linux;
Tables 143 and 144, Figure 173, Eq. (260)) and points the end of Section 70.5 at it. Each anchor must occur exactly
once.

    python notes_slip_win_compare.py <framework_plan.md>"""
import sys
from pathlib import Path

SECTION = r"""
## 72. The slip test under Windows: no early slips in 16 openings, and few later ones

Under Linux the E2x2 slipped in 20 of 23 openings of 100 s, most of the slips within 2 s of the streams starting
(Section 70.4). The same test under Windows, run as Section 70.5 describes, found far fewer steps. This section
compares the two sets statically, separates the early slips from the later ones, and states what the comparison cannot
tell apart.

### 72.1 Sixteen openings under three settings of the vendor's control panel

The test ran on the Windows computer at 192 kHz in shared mode on the E2x2's stereo devices 'Analog 1/2' and
'Playback 1/2', playing 1 kHz at $-10$ dBFS on output 1 and recording the cabled analog loop on inputs 1 and 2, for
100 s per opening from 0.43 to 0.60 s after the streams started. The control panel of Topping's driver offers a buffer
safe mode and an automatic standby function, and the openings ran with both off (6 openings in three runs of the test),
with both on (2 openings in one run) and with the buffer safe mode on alone (8 openings in one run), in that order. The
E2x2 was plugged in afresh before each run, so the first opening of each of the five runs began with a freshly
enumerated device. Lines of the results files that record a failed start came from faults of earlier builds of the
test and the engine and are left out. The three results files and the comparison's output are in
`research_records/e2x2_link/slip_test/windows/`; `scripts_archive/e2x2_rate/slip_windows_compare.py` produces the
numbers of this section from them and from the Linux files of Section 70.4, finding each opening's steps again with the
test's rule (a lasting step of a whole, non-zero number of frames, merged across inputs within 0.1 s), and
`scripts_archive/e2x2_rate/fig_slip_windows.py` draws Figure 173.

Two of the 16 openings under Windows had a step, against 20 of 23 under Linux (Table 143). Fisher's exact test gives
$p = 6 \times 10^{-6}$ for any step, $p = 5 \times 10^{-7}$ for a step of at least one packet (24 frames), and
$p = 0.005$ for a step within the first 2 s, which none of the Windows openings had and 9 of the Linux openings did.
The three settings cannot be told apart from each other: with 6, 2 and 8 openings, and 0 of 8 with the buffer safe
mode on, the interval of that setting still reaches 37 %.

*Table 143. The slip test on the E2x2 at 192 kHz, openings of 100 s: under Windows in shared mode on the analog loop,
by the settings of the vendor's control panel, and under Linux in exclusive mode (Section 70.4, both power settings);
the intervals are Clopper and Pearson's 95 % intervals.*

| System and setting | Openings | With a step | Share with a step (95 % interval) | Steps |
|---|---|---|---|---|
| Windows, buffer safe mode and automatic standby off | 6 | 1 | 17 % (0 to 64 %) | $+24$ frames at 72.40 s |
| Windows, buffer safe mode and automatic standby on | 2 | 1 | 50 % (1 to 99 %) | $-2$ frames at 26.85 s |
| Windows, buffer safe mode on | 8 | 0 | 0 % (0 to 37 %) | None |
| Windows, all | 16 | 2 | 12 % (2 to 38 %) | 2 |
| Linux, exclusive mode | 23 | 20 | 87 % (66 to 97 %) | 26, of $+45$ to $+49$ frames |

![Figure 173](figures/framework_e2x2_slip_windows.png)

*Figure 173. The slip test's 16 openings under Windows against the 23 under Linux. Top, one row per Windows opening in
the order run, grouped by the settings of the vendor's control panel (both off; automatic standby and buffer safe mode
on; buffer safe mode on): the span recorded, a marker at each lasting step of a whole number of frames, and a mark at
the first opening after the E2x2 was plugged in afresh. Bottom, the share of the openings that had stepped by each time,
Linux (Figure 171, both power settings pooled) against Windows. Script: `scripts_archive/e2x2_rate/fig_slip_windows.py`;
data: `research_records/e2x2_link/slip_test/`.*

### 72.2 The early slips are missing; the later ones are rarer or as frequent

Linux's rate in each span after the streams started (Eq. (256), Table 138), applied to the seconds that the Windows
openings recorded in the same span, gives the steps the Windows openings would have shown at Linux's rates:

$$
\bar{n}_\mathrm{W} = \sum_i \lambda_{\mathrm{L},i} \, E_{\mathrm{W},i} , \tag{260}
$$

with $\lambda_{\mathrm{L},i}$ (per s) Linux's rate in span $i$ and $E_{\mathrm{W},i}$ (s) the seconds that all Windows
openings together recorded in it (Table 144). Before 20 s,
$\bar{n}_\mathrm{W} = 0.2423 \times 23.48 + 0.05797 \times 48 + 0.01739 \times 80 + 0.008696 \times 160$
$= 5.69 + 2.78 + 1.39 + 1.39 = 11.25$, and none came; the chance of none at that mean, $e^{-11.25}$, is
$1.3 \times 10^{-5}$. From 20 s on, Eq. (260) gives 6.95 and two came, a chance of 0.031 for two or fewer.

These chances take Linux's rates as exact, while they are themselves estimates from 26 slips. A test that does not
take them as exact compares the two systems' counts within a span: the Windows openings had 41 % of the seconds recorded in each span
(their spans are nearly the same as Linux's, 16 openings of 39), so if both systems had the same rate, 41 % of the
steps of a span would fall in the Windows openings. Before 20 s none of the two systems' 16 steps did, a conditional
binomial $p = 0.0004$; from 20 s on, 2 of their 12 did, $p = 0.14$. From 20 s on the Windows openings had 2 steps in 1288 s,
0.0016 per s (Garwood's 95 % interval 0.0002 to 0.0056), against Linux's 0.0054 per s (0.0026 to 0.0099). The early
slips, which under Linux had come in 39 % of the openings by 2 s and in 65 % by 20 s, are therefore missing under
Windows; the later rate may be lower as well, but 16 openings do not show it. The five first openings after a fresh
plug-in, taken alone, had no step in their first 20 s; at Linux's 39 % by 2 s, five openings without a slip by 2 s have
a chance of $(1 - 9/23)^5 = 0.084$.

*Table 144. Linux's rate of slips in each span after the streams started (Table 138) and the steps it predicts for the
Windows openings by Eq. (260), against the steps they had.*

| Span after the streams started (s) | Linux's rate (per s) | Seconds the Windows openings recorded | Steps expected at Linux's rate | Steps under Windows |
|---|---|---|---|---|
| 0.5 to 2 | 0.2423 | 23.5 | 5.69 | 0 |
| 2 to 5 | 0.0580 | 48 | 2.78 | 0 |
| 5 to 10 | 0.0174 | 80 | 1.39 | 0 |
| 10 to 20 | 0.0087 | 160 | 1.39 | 0 |
| 20 to 30 | 0.0043 | 160 | 0.70 | 1 |
| 30 to 50 | 0.0043 | 320 | 1.39 | 0 |
| 50 to the end (100.6) | 0.0060 | 808 | 4.87 | 1 |
| Before 20, in all | | 312 | 11.25 | 0 |
| From 20 on, in all | | 1288 | 6.95 | 2 |

### 72.3 The two steps under Windows are unlike Linux's slips

The two steps under Windows were $+24$ frames (one packet) at 72.40 s with both settings off, and $-2$ frames at
26.85 s, in the first opening after a fresh plug-in with the automatic standby and the buffer safe mode on. All 26 of
Linux's slips lengthened the delay, by 45 to 49 frames. The cycles of the tone fell to 0.21 and 0.41 of the median
amplitude during the two Windows steps, against 0.35 to 0.76, mostly about 0.65, during Linux's slips. Read as
$-2$ rather than $+190$ frames, the second step shortened the loop, so frames were lost rather than silence inserted. Without a digital loop under Windows
(Section 70.5) no run of exact zeros shows whether silence was inserted, and a step is known only modulo the tone's
192 frames (Section 70.3). Whether the two steps come from the device, from Topping's driver or from Windows' audio
engine is not established.

### 72.4 What the comparison cannot separate

- The two sets differ in more than the operating system: the driver (Topping's under Windows, Linux's USB audio driver
  under Linux), shared against exclusive mode, the computer and its USB controller, and the port and cable, which the
  Windows openings do not record. Any of these may hold the cause.
- In shared mode an opening of the test opens a stream to Windows' audio engine, and whether the E2x2's USB streams
  restart with it, 3 s after the previous opening ended, is not recorded. The five first openings after a fresh plug-in
  did start them, and none had an early step; for the other eleven, the missing early slips may also mean that the
  device's streams kept running between openings.
- The analog loop alone does not miss Linux's kind of slip: every one of Linux's 26 slips showed on inputs 1 and 2
  with the same step, so the Windows openings would have shown them.
- A series in which every opening follows a fresh plug-in, or a pause long enough for the driver to stop the device's
  streams, tells whether the early slips need the device's streams to start; exclusive mode under Windows, if the
  driver accepts it, removes the audio engine from the comparison.
"""

OLD_705 = "own and are not pooled with the exclusive-mode openings under Linux of Section 70.4."
NEW_705 = ("own and are not pooled with the exclusive-mode openings under Linux of Section 70.4; Section 72 compares the\n"
           "two.")
ANCHOR = "\n## References\n"


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    for old in (OLD_705, ANCHOR):
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:60]!r}")
    if "\n## 72." in text:
        sys.exit("Section 72 is already there")
    text = text.replace(OLD_705, NEW_705).replace(ANCHOR, SECTION + ANCHOR)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 72 added; Section 70.5 points at it")


if __name__ == "__main__":
    main()
