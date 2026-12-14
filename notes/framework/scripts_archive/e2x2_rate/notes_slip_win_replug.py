"""Rewrites plan Section 72 of framework_plan.md with all 33 Windows openings of the slip test (five runs, the last two
with the E2x2 plugged in afresh before every opening): Tables 143 and 144, Figure 173 and Eq. (260) keep their numbers.
The section is replaced as a whole, from its heading to the next "## " heading; it must occur exactly once.

    python notes_slip_win_replug.py <framework_plan.md>"""
import re
import sys
from pathlib import Path

SECTION = r"""## 72. The slip test under Windows: no early slips in 33 openings, even with the device plugged in afresh

Under Linux the E2x2 slipped in 20 of 23 openings of 100 s, most of the slips within 2 s of the streams starting
(Section 70.4). The same test under Windows, run as Section 70.5 describes, found a step in 3 of 33 openings. This
section compares the two sets statically, separates the early slips from the later ones, and states what the comparison
cannot tell apart.

### 72.1 Thirty-three openings under three settings of the vendor's control panel

The test ran on the Windows computer at 192 kHz in shared mode on the E2x2's stereo devices 'Analog 1/2' and
'Playback 1/2', playing 1 kHz at $-10$ dBFS on output 1 and recording the cabled analog loop on inputs 1 and 2, for
100 s per opening from 0.42 to 0.61 s after the streams started. In shared mode Windows' audio engine runs the device at
the rate and with the buffer set in the control panel of Topping's driver (version 5.74.0), which also offers a buffer
safe mode and an automatic standby function. The openings followed each other in this order: both settings off
(6 openings in three runs of the test), both on (2 openings in one run), the buffer safe mode on alone (8 openings in
one run), the buffer safe mode on alone again (11 openings in one run) and both on again (6 openings in one run). The
E2x2 was plugged in afresh before each run, and in the last two runs before every opening, so 22 of the 33 openings
began with a freshly enumerated device. Lines of the results files that record a failed start came from faults of earlier builds of the test
and the engine and are left out. The five results files and the comparison's output are in
`research_records/e2x2_link/slip_test/windows/`; `scripts_archive/e2x2_rate/slip_windows_compare.py` produces the
numbers of this section from them and from the Linux files of Section 70.4, finding each opening's steps again with the
test's rule (a lasting step of a whole, non-zero number of frames, merged across inputs within 0.1 s), and
`scripts_archive/e2x2_rate/fig_slip_windows.py` draws Figure 173.

Three of the 33 openings under Windows had a step, against 20 of 23 under Linux (Table 143, Figure 173). Fisher's exact
test gives $p = 3 \times 10^{-9}$ for any step and $p = 4 \times 10^{-11}$ for a step of at least one packet
(24 frames), which one Windows opening had. None of the Windows openings stepped within the first 2 s, against 9 of
the Linux openings ($p = 1 \times 10^{-4}$), and one within the first 20 s, against 15 ($p = 4 \times 10^{-7}$). The
settings are not told apart from each other: 1 of 6 with both off, 2 of 8 with both on and 0 of 19 with the buffer safe
mode alone, where the last two give Fisher's $p = 0.08$.

*Table 143. The slip test on the E2x2 at 192 kHz, openings of 100 s: under Windows in shared mode on the analog loop,
by the settings of the vendor's control panel and for the openings that followed a fresh plug-in, and under Linux in
exclusive mode (Section 70.4, both power settings); the intervals are Clopper and Pearson's 95 % intervals.*

| System and openings | Openings | With a step | Share with a step (95 % interval) | Steps |
|---|---|---|---|---|
| Windows, buffer safe mode and automatic standby off | 6 | 1 | 17 % (0 to 64 %) | $+24$ frames at 72.40 s |
| Windows, buffer safe mode and automatic standby on | 8 | 2 | 25 % (3 to 65 %) | $-2$ frames at 26.85 s and at 15.33 s |
| Windows, buffer safe mode on | 19 | 0 | 0 % (0 to 18 %) | None |
| Windows, the openings after a fresh plug-in | 22 | 2 | 9 % (1 to 29 %) | The two of $-2$ frames |
| Windows, all | 33 | 3 | 9 % (2 to 24 %) | 3 |
| Linux, exclusive mode | 23 | 20 | 87 % (66 to 97 %) | 26, of $+45$ to $+49$ frames |

![Figure 173](figures/framework_e2x2_slip_windows.png)

*Figure 173. The slip test's 33 openings under Windows against the 23 under Linux. Top, one row per Windows opening in
the order run, grouped by the settings of the vendor's control panel (both off; automatic standby and buffer safe mode
on; buffer safe mode on): the span recorded, a marker at each lasting step of a whole number of frames, and a mark at
each opening that followed a fresh plug-in of the E2x2. Bottom, the share of the openings that had stepped by each time,
Linux (Figure 171, both power settings pooled) against Windows. Script: `scripts_archive/e2x2_rate/fig_slip_windows.py`;
data: `research_records/e2x2_link/slip_test/`.*

### 72.2 The early slips are missing even when every opening starts the device afresh

Linux's rate in each span after the streams started (Eq. (256), Table 138), applied to the seconds that the Windows
openings recorded in the same span, gives the steps the Windows openings would have shown at Linux's rates:

$$
\bar{n}_\mathrm{W} = \sum_i \lambda_{\mathrm{L},i} \, E_{\mathrm{W},i} , \tag{260}
$$

with $\lambda_{\mathrm{L},i}$ (per s) Linux's rate in span $i$ and $E_{\mathrm{W},i}$ (s) the seconds that all Windows
openings together recorded in it (Table 144). Before 20 s,
$\bar{n}_\mathrm{W} = 0.2423 \times 48.70 + 0.05797 \times 99 + 0.01739 \times 165 + 0.008696 \times 330$
$= 11.80 + 5.74 + 2.87 + 2.87 = 23.28$, and one step came; the chance of one or none at that mean,
$e^{-23.28} (1 + 23.28)$, is $2 \times 10^{-9}$. From 20 s on, Eq. (260) gives 14.34 and two came, a chance of
$7 \times 10^{-5}$ for two or fewer.

These chances take Linux's rates as exact, while they are themselves estimates from 26 slips. A test that does not take
them as exact compares the two systems' counts within a span: the Windows openings had 59 % of the seconds recorded in
each span (their spans are nearly the same as Linux's, 33 openings of 56), so if both systems had the same rate, 59 %
of the steps of a span would fall in the Windows openings. Before 20 s, 1 of the two systems' 17 steps did, a
conditional binomial $p = 7 \times 10^{-6}$; from 20 s on, 2 of their 12 did, $p = 0.005$. From 20 s on the Windows
openings had 2 steps in 2657 s, 0.00075 per s (Garwood's 95 % interval 0.00009 to 0.0027), against Linux's 0.0054 per s
(0.0026 to 0.0099), about seven times as many.

The 22 openings that followed a fresh plug-in show the same. None of them stepped within 2 s, against 9 of the 23 Linux
openings (Fisher's $p = 0.0015$), and before 20 s they had one step where Linux's rates give 15.5, a conditional
binomial $p = 0.0003$ against the Linux openings. The early slips are therefore missing under Windows also when each
opening starts the device's streams from a fresh enumeration, and the later steps are rarer as well.

*Table 144. Linux's rate of slips in each span after the streams started (Table 138) and the steps it predicts for the
33 Windows openings by Eq. (260), against the steps they had.*

| Span after the streams started (s) | Linux's rate (per s) | Seconds the Windows openings recorded | Steps expected at Linux's rate | Steps under Windows |
|---|---|---|---|---|
| 0.5 to 2 | 0.2423 | 48.7 | 11.80 | 0 |
| 2 to 5 | 0.0580 | 99 | 5.74 | 0 |
| 5 to 10 | 0.0174 | 165 | 2.87 | 0 |
| 10 to 20 | 0.0087 | 330 | 2.87 | 1 |
| 20 to 30 | 0.0043 | 330 | 1.44 | 1 |
| 30 to 50 | 0.0043 | 660 | 2.87 | 0 |
| 50 to the end (100.6) | 0.0060 | 1667 | 10.03 | 1 |
| Before 20, in all | | 643 | 23.28 | 1 |
| From 20 on, in all | | 2657 | 14.34 | 2 |

### 72.3 The three steps under Windows are unlike Linux's slips

The first step under Windows lengthened the loop by 24 frames (one packet) at 72.40 s, with both settings off and not
after a fresh plug-in, while the tone fell to 0.21 of its median amplitude. The other two shortened it by 2 frames, read
as $-2$ rather than $+190$ frames, both with the automatic standby and the buffer safe mode on and both in an opening
after a fresh plug-in: at 26.85 s the tone fell to 0.41 of its median amplitude, and at 15.33 s it vanished to the
noise floor, $10^{-4}$ of its median amplitude or about $-109$ dBFS on input 1, for about four cycles. In that opening
the same pattern came again 0.62 s later without a lasting step, which a gap of a whole number of tone periods
(192 frames each, Section 70.3) would also give. In all three steps two disturbances of the tone came 8 to 14 ms
apart. All 26 of Linux's slips lengthened the delay, by 45 to 49 frames, and the tone fell to 0.35 to 0.76, mostly
about 0.65, of its median amplitude during them.

Neither input held a run of exact zeros during any of the three steps, so the missing signal passed through the
device's converters: the playback carried the silence, whether the host sent it or the device inserted it, rather
than the capture losing samples that Windows' audio engine filled with zeros. Without a digital loop under Windows
(Section 70.5) the length of a silence is not seen directly. Whether the steps come from the device, from Topping's
driver or from Windows' audio engine is not established, and that both steps of $-2$ frames came with the automatic
standby on (2 of 8 openings against 0 of 19 with the buffer safe mode alone) is too few to blame that function.

### 72.4 What the comparison cannot separate

- The two sets differ in more than the operating system: the driver (Topping's under Windows, Linux's USB audio driver
  under Linux), shared against exclusive mode and with them who sets the device's rate and buffering (the driver's
  control panel under Windows, the program's own period settings through ALSA under Linux), the computer and its USB
  controller, and the port and cable, which the Windows openings do not record. Any of these may hold the cause.
- A fresh start of the device's streams does not bring the early slips back under Windows: 22 openings followed a
  fresh plug-in, in which the device's streams started with the opening, and none stepped within 15 s.
- The analog loop alone does not miss Linux's kind of slip: every one of Linux's 26 slips showed on inputs 1 and 2
  with the same step, so the Windows openings would have shown them.
- Exclusive mode under Windows, if the driver accepts it, removes the audio engine from the comparison; larger or
  smaller ALSA periods and buffers under Linux test whether the amount of playback queued ahead of the device decides
  the slips; and either system on the other's computer separates the computer and its USB controller from the system.
"""


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^## 72\. .*?(?=^## )", text, flags=re.S | re.M)
    if not m or len(re.findall(r"^## 72\. ", text, flags=re.M)) != 1:
        sys.exit("Section 72 not found exactly once")
    text = text[:m.start()] + SECTION + "\n" + text[m.end():]
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 72 rewritten")


if __name__ == "__main__":
    main()
