r"""The notes after the histogram of the samples was built and run live (framework plan, Section 41): Section 41's cost
with the measured processor time and bytes, its checks, the live results and Figure 112 (the panel live); Section 20's
counts (46 built, 18 to build), Figure 17's caption, the Meters page's sentence and Table 29's row; Section 25's
comparison with HP's analysers brought up to the matrix (46 offered, 36 of them by the analysers; 8 the analysers offer
that the program does not); the live checks' table; interfaces.md Section 29 (the sending rule over the last seconds,
the checks); frontend/README.md (the Meters page, its page check, the live checks); gateway/tools/live_suite.py.

Each replacement must occur exactly once, or nothing is written. Argument: the repository root.

    python histogram_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


PLAN = [
    # ---- Section 41 ----
    ("A setting that changes the bins or the range clears the histogram;",
     "A setting that changes the bins, the range or the time clears the histogram;"),
    ("""**Cost.** A sample costs a comparison, a division and some twenty multiplications and additions for the moments: at
192 kHz and eight channels, $1.5 \\times 10^6$ samples a second, about $3 \\times 10^7$ operations a second, a percent or
two of a core (an estimate, measured in Section 41's checks). Each update carries $12 + B$ numbers of 8 bytes per channel:
two channels of 256 bins are 4.3 kB, 17 kB/s at four updates a second; eight channels of 4096 bins, the most, are
263 kB, about 1 MB/s.""",
     """**Cost.** A sample costs a comparison, a division and some twenty multiplications and additions for the moments,
besides the reader's copy from the ring. The cost was measured on the Windows test computer with
`frontend/checks/histogram_live_check.py`, two input channels at 48 kHz, that is $9.6 \\times 10^4$ samples a second,
with a tone playing and the meters on. The share of one core that the gateway takes is its processor time (user and
system) $t_\\mathrm{cpu}$ over a window of wall time $T$,

$$
u = \\frac{t_\\mathrm{cpu}(T)}{T}. \\tag{136}
$$

Over $T = 20$ s it was 0.86 % with the panel closed, and 1.02 % with it open, both with 256 bins counted until cleared
and with 4096 bins over the last ten seconds, the largest sum per update. Windows counts processor time in ticks of
15.6 ms, so that over 20 s a step of $u$ is $15.6\\ \\mathrm{ms} / 20\\ \\mathrm{s} = 0.08$ %; a first run with $T = 10$ s
gave 0.47 % and 0.94 %. The histogram thus takes between $1.02 - 0.86 = 0.16$ % and $0.94 - 0.47 = 0.47$ % of a core
for $9.6 \\times 10^4$ samples a second. In proportion, eight channels at 192 kHz, $1.5 \\times 10^6$ samples a second or
16 times as many, would take 16 times as much, 2.6 to 7.5 % of a core. The page reads an update and draws
the plot and the table in 1.2 ms at 256 bins and 2.7 ms at 4096 bins (headless Edge on the same computer,
`scripts_archive/histogram_shots.py`), so that at 3.7 updates a second it spends $1.2 \\times 3.7 = 4.4$ ms and
$2.7 \\times 3.7 = 10$ ms of each second, 0.4 % and 1.0 % of its main thread. Each update carries 80 bytes of header and
$12 + B$ numbers of 8 bytes per channel: two channels of 256 bins are $80 + 2 \\times 8 \\times (12 + 256) = 4368$ bytes,
17 kB/s at four updates a second, and two channels of 4096 bins 65 808 bytes, as the live check read them; eight
channels of 4096 bins, the most, would be 263 kB, about 1 MB/s."""),
    ("""**Checks.** `gateway/checks/histogram_check.cpp` sorts the three signals above and Gaussian noise into bins and compares
the counts and the statistics with their exact values and their sampling tolerances; it checks the bins' edges, the
counts below and above the range and at full scale, the combination of blocks against one pass, the last seconds
against the blocks they hold, and the layout of the message. `frontend/checks/histogram_page_check.js` checks the page:
the message read, the density and the cumulative distribution against Eq. (131), the normal curve, the table, the Fit
button's span, and the views asked for while the panel is open. The contract is in the interface note, Section 29.""",
     """**Checks.** `gateway/checks/histogram_check.cpp` sorts the three signals above and Gaussian noise into bins and compares
the counts and the statistics with their exact values and their sampling tolerances; it checks the bins' edges, the
counts below and above the range and at full scale, the combination of blocks against one pass, the last seconds
against the blocks they hold, and the layout of the message (60 checks pass). `frontend/checks/meters_page_check.js`,
in its section on the histogram, checks the page: the message read, the density and the cumulative distribution
against Eq. (131), the normal curve, the table, the status line within its 34 characters, the vertical axis ending on a
labelled step and, for the cumulative distribution, at 1, the Fit button's span, Clear, Hold, the settings' numbers,
the gateway's refusal, and the views asked for while the panel is open (29 checks pass).
`frontend/checks/histogram_live_check.py` runs it through the gateway with the built-in speaker and microphone. The
contract is in the interface note, Section 29.

**Live results.** On the Windows test computer, with two input channels at 48 kHz and tone 0 at 1 kHz and $-16$ dBFS
from the built-in speaker to the built-in microphone, the live check's 68 checks pass. The gateway counted 0.9992 s of
samples per second of wall time over 4 s, missed no frame and sent 3.75 updates a second; every channel's bins and its
samples below and above the range added up to its samples exactly, and the mean from the bins' centres lay within
$10^{-3}$ of a bin of the mean counted. Over the last second, channel 1's RMS was $-25.53$ dB relative to full scale,
and the meters over the same second read $-25.53$ dB as well (0.002 dB apart); the room alone read $-36.3$ dB. The
excess kurtosis was $-1.266$. For a sine of power $P_s$ with the room's noise of power $P_n$ added, taken as Gaussian,
the odd cross terms vanish and the fourth central moment is $\\tfrac{3}{2}P_s^2 + 6P_sP_n + 3P_n^2$, so that

$$
\\gamma_2 = \\frac{\\tfrac{3}{2}P_s^2 + 6P_sP_n + 3P_n^2}{(P_s + P_n)^2} - 3 = -\\frac{3}{2}\\,\\frac{P_s^2}{(P_s + P_n)^2}. \\tag{137}
$$

With $P_n = (10^{-36.3/20})^2 = 2.344 \\times 10^{-4}$ and $P_s + P_n = (10^{-25.53/20})^2 = 2.799 \\times 10^{-3}$ (in
$\\mathrm{FS}^2$), so that $P_s = 2.564 \\times 10^{-3}$, Eq. (137) gives $-1.5 \\times (2.564/2.799)^2 = -1.26$. With the range set
to half the tone's amplitude, $\\pm A/2$ with $A = \\sqrt{2P_s}$, 0.327 of the samples lay above it and 0.326 below,
against $\\arccos(1/2)/\\pi = 1/3$ for a sine, the room's noise moving samples across the edges. Hold kept the count
still for 1.5 s with the held flag set and no update sent, Clear started it again, the five settings out of range were
refused with the reply in the state, and with the panel closed no update came. Figure 112 shows the panel.

![Figure 112](figures/framework_histogram_page.png)

*Figure 112. The histogram panel on the Windows test computer: tone 0 at 1 kHz and $-16$ dBFS from the built-in speaker
to the built-in microphone, both input channels, 256 bins counted until cleared (2.4 s), after Fit. Each channel shows
the sine's two peaks at its extremes, widened by the room's noise, and its normal curve (dashed) with the same mean,
deviation and number of samples; the table gives the statistics of the samples. Fit chose $\\pm 0.5$ FS, the smallest
span holding $\\lvert\\mu\\rvert + 6\\sigma = 0.44$ FS of channel 2, while its largest sample was 0.16 FS: a sine's largest
value is only $\\sqrt{2}\\,\\sigma$. Screenshot: `scripts_archive/histogram_shots.py`.*"""),
    # ---- Section 20 ----
    ("""of each in this program as committed up to the calibration of Section 29, the persistence's frame-rate work and the
engine's directory withdrawal (performance_review.md): built and offered""",
     """of each in this program as committed up to the calibration of Section 29, the persistence's frame-rate work, the
engine's directory withdrawal (performance_review.md) and the histogram of the samples (Section 41): built and offered"""),
    ("Of the 67 features, 45 are built and offered to the user.",
     "Of the 67 features, 46 are built and offered to the user."),
    ("""the sound level meter and the harmonic readings (Sections 23 and 26), and the
lock-in's demodulators""",
     """the sound level meter, the harmonic readings (Sections 23 and 26) and the
histogram of the samples with their statistics (Section 41), and the lock-in's demodulators"""),
    ("The remaining 19 are still to build.", "The remaining 18 are still to build."),
    ("| Histogram of the samples | Daqarta [M5, dw_0vhh]; partly VA, histograms of readings [M1, uncertainty] | To build | The trace's frames in the gateway |",
     "| Histogram of the samples | Daqarta [M5, dw_0vhh]; partly VA, histograms of readings [M1, uncertainty] | Built | The gateway's own reader of every sample, the Meters page (Section 41) |"),
    # ---- Section 25 ----
    ("Of the 39 that the program offers, they offer 29 at least in part. The other",
     "Of the 46 that the program offers, they offer 36 at least in part. The other"),
    ("""In turn, the analysers fully offer 13 features that the
program does not offer yet: the zoom FFT, the histogram of the samples, order tracking with a tachometer, arbitrary
waveforms, the stepped sine with automatic resolution and level, curve fitting with pole-zero synthesis,
calibration in volts and in sound pressure, the automation interface, math on traces, the delay
from a cross-correlation, limit lines with pass/fail, and programmed test runs. Three of them, the arbitrary
waveforms, the automation interface and the cross-correlation, exist in the engine already. Of the 13, math on traces is offered
by the most of the 16 programs (Section 20).""",
     """In turn, the analysers fully offer 8 features that the
program does not offer yet: order tracking with a tachometer, arbitrary waveforms, the stepped sine with automatic
resolution and level, curve fitting with pole-zero synthesis, the automation interface, math on traces, limit lines
with pass/fail, and programmed test runs. The zoom FFT is also still to add, the program analysing chosen frequencies
with the lock-in's demodulators and the harmonic meters instead (Section 20). Two of the 8, the arbitrary waveforms and
the automation interface, exist in the engine already. Of the 8, math on traces is offered by the most of the 16
programs (Section 20)."""),
    # ---- the live checks' table ----
    ("""| `meters_live_check` | Every level against the room and the tone's coherent fundamental, holds and Leq across resets, the interval and the harmonic window, the CSV | Tone | Pass |
""",
     """| `meters_live_check` | Every level against the room and the tone's coherent fundamental, holds and Leq across resets, the interval and the harmonic window, the CSV | Tone | Pass |
| `histogram_live_check` | The histogram of the samples (Section 41): samples counted per second, the sums, the RMS against the meters', the kurtosis against a sine with the room's noise, a range of half the amplitude, Hold, Clear, 4096 bins, refusals, the view off, the gateway's processor time | Tone | 68 checks pass |
"""),
]

INTERFACES = [
    ("""**Gateway to page.** Binary messages of kind 8 to the pages that ask for the view `histogram`, at most four a second
and only when something was counted since the last:""",
     """**Gateway to page.** Binary messages of kind 8 to the pages that ask for the view `histogram`, at most four a second;
counting until cleared, only when something was counted since the last, and over the last seconds every time, the
window moving on:"""),
    ("""layout. `frontend/checks/histogram_page_check.js`: the page reads a message, draws the counts, the density and the
cumulative distribution, the normal curve and the table, picks the Fit span, and asks for the view while the panel is
open.""",
     """layout. `frontend/checks/meters_page_check.js`, its section on the histogram: the page reads a message, draws the
counts, the density and the cumulative distribution, the normal curve and the table, keeps its status line within its
34 characters and the vertical axis on labelled steps (from 0 to 1 for the cumulative distribution), picks the Fit
span, and asks for the view while the panel is open. `frontend/checks/histogram_live_check.py`, through the gateway
with a tone from the built-in speaker to the microphone: the messages' layout and rate, the samples counted per second
of wall time, the sums, the RMS against the meters' over the same second, the excess kurtosis against a sine with the
room's noise, a range of half the tone's amplitude holding a third of the samples above and a third below, Hold,
Clear, 4096 bins, the refusals, no message with the view off, and the gateway's processor time (plan, Section 41)."""),
]

README = [
    ("the Meters page `meters.html` with `meters.js`,",
     "the Meters page `meters.html` with `meters.js` and `histogram.js` (its histogram panel),"),
    ("""  over the last 30 s to 1 h. The browser keeps an hour of values per trace; Clear empties them and Save CSV
  downloads them.
""",
     """  over the last 30 s to 1 h. The browser keeps an hour of values per trace; Clear empties them and Save CSV
  downloads them.
- **Histogram of the samples** (bottom, folding): every sample of each input channel sorted into 64 to 4096 bins over
  full scale or a symmetric span (Fit picks the smallest that holds the mean and six deviations), counted while the
  panel is open, until cleared or over the last second or ten seconds; counts, probability density or cumulative
  distribution on a linear or logarithmic axis, each channel's normal curve, a table of the samples' statistics (mean,
  deviation, RMS, smallest and largest, skewness, excess kurtosis, the samples below and above the range and at full
  scale), Hold, Clear and Save CSV. The gateway counts (`notes/framework/interfaces.md`, Section 29).
"""),
    ("""moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), the layout
restored after a reload, and the Harmonics setting and table.""",
     """moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), the layout
restored after a reload, the Harmonics setting and table, and the histogram panel (the message read, the counts,
density and cumulative distribution, the normal curve, the axes, the table, Fit, Clear, Hold, Save CSV and the views)."""),
    ("""& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\meters_live_check.py
""",
     """& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\meters_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\histogram_live_check.py
"""),
    ("""was), the meters against a tone, the Generator page's rows,""",
     """was), the meters against a tone, the histogram of the samples against a tone (its counting, its statistics against
the meters' and a sine's, Hold, Clear, the range, the refusals and the gateway's processor time), the Generator page's
rows,"""),
]

SUITE = [
    ('''"files_live_check.py", "meters_live_check.py", "generator_live_check.py", "all_pages_render_check.py"]''',
     '''"files_live_check.py", "meters_live_check.py", "histogram_live_check.py", "generator_live_check.py",
          "all_pages_render_check.py"]'''),
]

if __name__ == "__main__":
    edit("notes/framework/framework_plan.md", PLAN)
    edit("notes/framework/interfaces.md", INTERFACES)
    edit("frontend/README.md", README)
    edit("gateway/tools/live_suite.py", SUITE)
