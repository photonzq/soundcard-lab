"""Adds Section 70.4 to framework_plan.md (the slip test's 23 openings on the E2x2 with and without its external power,
pooled; Tables 137 and 138, Figure 171, Eqs. (256) and (257)) and corrects the statements of Sections 69.4, 69.5
and 70 on when slips come. Each anchor must occur exactly once.

    python notes_slip_stats.py <framework_plan.md>"""
import sys
from pathlib import Path

SECTION = r"""
### 70.4 Twenty-three openings with and without the external power: no effect of the supply, and slips at any time

The test ran on the E2x2 at 192 kHz on the Linux computer of Section 65 with its default settings (openings of 100 s,
1 kHz at $-10$ dBFS on outputs 1 and 3, inputs 1 to 3 recorded) and the E2x2 on its Type-C cable: first 17 openings
with the E2x2's external power connected, then 6 openings without it. Every opening was recorded for 100 s from 0.53 to
0.59 s after the streams started. The two results files, the analysis's output and its JSON summary are in
`research_records/e2x2_link/slip_test/`; `scripts_archive/e2x2_rate/slip_records_analysis.py` produces the numbers of
this section from them and `scripts_archive/e2x2_rate/fig_slip_stats.py` draws Figure 171.

Fourteen of the 17 openings with the external power slipped, and all 6 without it (Table 137). The two shares, 82 %
and 100 %, lie inside each other's intervals, and Fisher's exact test gives $p = 0.54$. The slips counted per second
recorded, 17 in 1700 s against 9 in 600 s, compared as Poisson counts by the binomial test of 17 of the 26 slips
against the share 1700/2300 = 0.739 of the recorded time, give $p = 0.37$. Neither shows an effect of the supply, and
the two sets are pooled below. Six openings can only reveal a large effect: against 14 of 17, a share of 2 of 6
(33 %) would have given $p = 0.045$, one of 3 of 6 (50 %) only $p = 0.28$. The 6 openings without the external power
all came after the 17 with it, so a change over that hour would also have added to, or hidden, an effect of the supply.

*Table 137. The slip test on the E2x2 at 192 kHz, openings of 100 s, by the E2x2's external power; the intervals are
Clopper and Pearson's 95 % intervals.*

| External power | Openings | Slipped | Share slipped (95 % interval) | Slips | Slips per opening | Slips per second recorded |
|---|---|---|---|---|---|---|
| Connected | 17 | 14 | 82 % (57 to 96 %) | 17 | 1.00 | 0.0100 |
| Not connected | 6 | 6 | 100 % (54 to 100 %) | 9 | 1.50 | 0.0150 |
| Both | 23 | 20 | 87 % (66 to 97 %) | 26 | 1.13 | 0.0113 |

All 26 slips came on inputs 1 to 3 together, each with a run of exact zeros on the digital loop (input 3) exactly as
long as the lasting step, and none came with an event on the output ring, an increment of the engine's counters or a
kernel message: they are the insertions inside the device of Section 69.5. Sixteen were 48 frames (two packets of 24
frames), and the others 45 frames (once), 46 (twice), 47 (three times) and 49 (four times). Slips of 46 and 47 frames
are two packets of which one or both carry 23 frames, the two sizes seen on the wire in Section 69.5, while slips of 45
and 49 frames are not two whole packets of 23 or 24 frames. No slip of three packets (72 frames, Section 69.3) came.
Three openings had no slip, fourteen had one and six had two.

The slips come at any time, most densely just after the streams open (Figure 171, Table 138). The first slip of an
opening had come in 22 % of the openings by 1 s, 39 % by 2 s, 52 % by 5 s, 61 % by 10 s, 70 % by 30 s and 87 % by the
end of the 100 s. The rate of slips in a span of time after the streams started is

$$
\lambda = \frac{n}{E} , \tag{256}
$$

with $n$ the slips in the span and $E$ (s) the seconds of recording that all openings together had in it. It falls from
0.24 per s before 2 s to between 0.004 and 0.006 per s after 20 s, and stays there to the end of the recording. From
20 s on, $n = 10$ and $E = 1853$ s give $\lambda = 10/1853 = 0.0054$ per s, one slip in about 3.1 min, with Garwood's
95 % interval for a Poisson count (from the chi-squared distribution) of 0.0026 to 0.0099 per s.

*Table 138. Slips per second of recording after the streams started, the 23 openings of Table 137 pooled; the seconds
of recording are those all openings together had in each span.*

| Span after the streams started (s) | Slips | Seconds of recording | Slips per second |
|---|---|---|---|
| 0.5 to 2 | 8 | 33 | 0.24 |
| 2 to 5 | 4 | 69 | 0.058 |
| 5 to 10 | 2 | 115 | 0.017 |
| 10 to 20 | 2 | 230 | 0.0087 |
| 20 to 30 | 1 | 230 | 0.0043 |
| 30 to 50 | 2 | 460 | 0.0043 |
| 50 to the end (100.6) | 7 | 1163 | 0.0060 |

![Figure 171](figures/framework_e2x2_slip_stats.png)

*Figure 171. The slips of the 23 openings of Table 137. Top, one row per opening in the order run (rows 1 to 17 with
the external power connected, rows 18 to 23 without it): the span recorded and a marker at each slip, on a logarithmic
time axis from the start of the streams. Bottom, the share of the openings whose first slip had come by each time, for
each condition and for both. Script: `scripts_archive/e2x2_rate/fig_slip_stats.py`; data:
`research_records/e2x2_link/slip_test/`.*

The earlier openings agree where they overlap. The nine of Sections 69.3 and 69.5 all recorded from 1.9 to 31.9 s
after the streams started and slipped in that window in 4 cases (44 %), against 9 of these 23 openings (39 %; Fisher's
$p = 1.0$). They missed the early slips because they began recording at 1.9 s, and the late ones because they ended at
35 to 62 s. Slips therefore do not come only within about a minute of the streams opening, and no fixed wait after
opening avoids them: after 30 s an opening still slips about once in three minutes.

The late rate does not fit the 2.15 h record of Section 67, which held no step in 7735 s of one stream from 237.6 s
on. At that rate the record would have held, on average,

$$
\bar{n} = \lambda T \tag{257}
$$

slips, with $T = 7735$ s the record's length: $\bar{n} = 0.0054 \times 7735 = 42$, and $0.0026 \times 7735 = 20$ at the
lower end of the interval, where the chance of none, $e^{-\bar{n}}$, is $2 \times 10^{-9}$. A slip of 48 frames at
1 kHz and 192 kHz is a phase step of $\pi/2$ rad by Eq. (255), far above the record's step thresholds of about
1 µrad (Section 67.2), so the record would have shown every one. Either the slips stop some minutes after the streams
open, which openings of 100 s cannot show, or something in that run differed from these openings, such as the engine's
settings when it is started from the program's pages, or the conditions on the USB link that day. Openings much longer
than 100 s tell the two apart: with `--seconds 600`, a constant rate of 0.0054 per s gives about three slips after the
first 20 s of each opening ($0.0054 \times 580 = 3.1$), and ten such openings, about 1.7 h with the pauses, would show
whether the rate falls toward zero after a few minutes.
"""

OLD_694 = ("none, and the slip of Section 69.3 came on the USB-C port; every slip seen came within about a minute of the streams\n"
           "opening.")
NEW_694 = ("none, and the slip of Section 69.3 came on the USB-C port; every slip seen up to then came within about a minute of\n"
           "the streams opening (the openings of 100 s in Section 70.4 later found slips at any time).")
OLD_695 = "choice the user's: wait about 30 s after opening the streams before measuring anything that relies on the alignment,"
NEW_695 = ("choice the user's: wait about 30 s after opening the streams (Section 70.4 later found slips throughout the first\n"
           "100 s, so no fixed wait avoids them) before measuring anything that relies on the alignment,")
OLD_70 = "inserts whole packets of silence into its playback soon after its streams open, which"
NEW_70 = "inserts whole packets of silence into its playback after its streams open, which"
ANCHOR = "\n## References\n"


def main():
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    for old in (OLD_694, OLD_695, OLD_70, ANCHOR):
        n = text.count(old)
        if n != 1:
            sys.exit(f"anchor found {n} times: {old[:60]!r}")
    if "### 70.4" in text:
        sys.exit("Section 70.4 is already there")
    text = text.replace(OLD_694, NEW_694).replace(OLD_695, NEW_695).replace(OLD_70, NEW_70)
    text = text.replace(ANCHOR, SECTION + ANCHOR)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("Section 70.4 added; Sections 69.4 and 69.5 corrected")


if __name__ == "__main__":
    main()
