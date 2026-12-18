"""Appends plan Section 92 to framework_plan.md: the PLL's frequency in the lock-in's traces, its recording and the
demodulators' display. What exists (Table 214), the two ways into the history, the engine's stream (Figure 236) and
the snapshots (Figure 237), with Eqs. 343 to 345 and Table 215, the live display, and the choices left to the user
(Table 216). The numbers come from pll_freq_numbers.py. Refuses to run if "## 92." exists; keeps the file's line ends.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "notes" / "framework" / "framework_plan.md"

TEXT = r"""
## 92. The PLL's frequency in the lock-in's traces, its recording and the demodulators' display

A PLL follows a reference the program does not make, such as a chopper or another instrument's oscillator, and its
frequency over time is a reading in its own right: it shows a source drifting, a chopper's speed wandering, or the
moment a demodulator's reference moved. Today the frequency is shown only as it is now. The user asked for it in the
traces and in the recording, and shown in real time in the demodulators' display. This section sets out where the
frequency is now (Section 92.1), the two ways it could reach the history (Section 92.2), the display (Section 92.3) and
the choices left to the user (Section 92.4). Nothing is built. The numbers come from
`scripts_archive/pll_trace/pll_freq_numbers.py`.

### 92.1 The frequency reaches only the live readout

The engine's PLL (`engine/src/pll.h`) gives its frequency as the integrator's part of its loop, $(\delta_0 +
k_i \sum e)\,f_s$, on the capture stream's clock, in 64-bit floats, and 0 until it tracks (`pll_frequency`). Table 214
lists where it goes.

*Table 214. Where the PLL's frequency is today.*

| Place | The frequency | Source |
|---|---|---|
| The lock-in snapshot | Rows 8 and 9, column 1, in 64-bit floats, with the lock, the phase error, the amplitude and the capture index of the update; at most ten times a second | `interfaces.md`, Section 16.3 |
| The Lock-in page's PLL line | "PLL 1 on input 2:" the frequency with 4 decimals, the phase error, the amplitude, "locked for … s"; live | `showPlls` in `lockin.js` |
| The demodulators' readout table | The column of the reference, $h f_r$: for a demodulator on a PLL, the harmonic times the PLL's frequency, 4 decimals; live | Snapshot column 9; `showReadouts` |
| The lock-in stream | No: 16 channels, $X$ and $Y$ of the 8 demodulators | `interfaces.md`, Section 16.2 |
| The strip chart | No: R, X and Y, or θ of the demodulators | Strip chart shows |
| The history, Start saving and Save CSV | No: $X$ and $Y$ of the demodulators with values | `gateway/src/lockin_disk.h` |
| The recorder | No: it records the audio streams (input, output, filtered), not the lock-in; the lock-in's own recording is Start saving | `interfaces.md`, Section 15.5 |

### 92.2 Two ways into the history: the engine's stream or the snapshots

**Through the lock-in stream (Figure 236).** The engine writes each PLL's frequency into every frame of the lock-in
stream, beside the demodulators' $X$ and $Y$, so that the gateway's history, the history on disk, Save CSV and the
page's ring take it as they take $X$ and $Y$, at the output rate and on the frames' own capture time. The stream holds
32-bit floats, whose spacing at a frequency $f$ is

$$
\Delta f_{32} = 2^{\lfloor \log_2 f \rfloor - 23}.
\tag{343}
$$

At 12 kHz, $\lfloor \log_2 12\,000 \rfloor = 13$ and $\Delta f_{32} = 2^{-10} = 9.77 \times 10^{-4}$ Hz; at 1 kHz
$6.10 \times 10^{-5}$ Hz and at 20 kHz $1.95 \times 10^{-3}$ Hz, about $8 \times 10^{-8}$ of the frequency. The PLL
line shows 4 decimals, $10^{-4}$ Hz, so one float would round the frequency more coarsely than the readout shows it
from 1024 Hz up, where $\Delta f_{32} = 2^{10-23} = 1.22 \times 10^{-4}$ Hz. Two floats, the frequency rounded, $f_\mathrm{hi}$, and the rest, $f - f_\mathrm{hi}$, keep it to
the spacing of the rest: at 12 kHz the rest is at most $4.9 \times 10^{-4}$ Hz, whose spacing is
$2^{-11-23} = 5.8 \times 10^{-11}$ Hz. Two PLLs with two floats each take the stream from 16 to 20 channels; a lock
flag for each makes 22, a lock flag and the phase error 24. The page's ring of $N_\mathrm{ring}$ frames holds a time,
a spacing and $C$ values per frame,

$$
M_\mathrm{ring} = N_\mathrm{ring}\,(8 + 4 + 4C)\ \mathrm{bytes},
\tag{344}
$$

which at $N_\mathrm{ring} = 100\,000$ is $100\,000 \times 76 = 7.6$ MB for $C = 16$, 9.2 MB for $C = 20$ and 10.8 MB
for $C = 24$. On disk one PLL's two floats are 8 bytes a frame: $8 \times 100 \times 36\,000 = 28.8$ MB over 10 h at
100 Sa/s and 276.5 MB at 960 Sa/s, as much as one demodulator's $X$ and $Y$. The stream's layout changes: the engine's
frame writer and the stream's channels (`lockin_feed`, `host_create_lockin_stream`), the gateway's history and the
history files' blocks, which name the demodulators they hold and would name the PLLs too, Save CSV's columns, the
page's ring and the check programs that know 16 channels (`dsp_checks`, `lockin_check`, `files_check`,
`lockin_history_check.js`, the lock-in end-to-end check). A history file of the old layout would not be read by the
new gateway; the history is the gateway's own working store and starts again when it first runs.

![Figure 236](figures/framework_pll_trace_stream.png)

*Figure 236. The frequency through the lock-in stream: the PLL's frequency at each output, in the stream beside the
demodulators' X and Y, the gateway's history on capture time, the strip chart with the frequency as a quantity, Save
CSV with a column for each PLL, and the history's files under Start saving.*

**Through the snapshots (Figure 237).** The gateway takes the frequency from each lock-in snapshot it reads, with the
capture index of the update for its time, into a series of its own; the page keeps another from the `lockin` messages,
and Start saving and Save CSV take the series beside the frames. Nothing in the engine changes and the frequency stays
in 64-bit floats, but the series has at most ten points a second, fewer when the gateway skips a snapshot, and its
times are not the frames'. Whether ten a second follow the loop depends on its bandwidth. With the loop of `pll.h`,
$\zeta = 1/\sqrt{2}$, the natural frequency is

$$
\omega_n = \frac{2B_L}{\zeta + 1/(4\zeta)} = \frac{2B_L}{0.70711 + 0.35355} = 1.8856\,B_L\ \mathrm{rad/s},
\qquad f_n = \frac{\omega_n}{2\pi} = 0.300\,B_L,
\tag{345}
$$

which for the page's default $B_L = 10$ Hz is $f_n = 3.00$ Hz, near the 5 Hz that ten points a second can show; for
the plan's other cases, 0.1 and 1 Hz (Table 38), it is 0.030 and 0.300 Hz. Above $B_L = 5/0.300 = 16.7$ Hz the loop's
own motion is faster than the series can show, and the series aliases it.

![Figure 237](figures/framework_pll_trace_snapshot.png)

*Figure 237. The frequency through the snapshots: at most ten a second, some skipped, into a series of the gateway's
against capture time, apart from the frames; the page's strip chart from a series of its own, Save CSV with the series
beside the frames, and a file of its own under Start saving.*

*Table 215. The two ways compared.*

| Way | How | Consequence | Verdict |
|---|---|---|---|
| The lock-in stream | Each PLL's frequency in every frame, as two 32-bit floats | Every output, the frames' own time, the strip chart, Save CSV and Start saving as for $X$ and $Y$; the stream's layout, the history's files and the checks change | Good (Figure 236) |
| The snapshots | The gateway's series from each snapshot it reads | No engine change and 64-bit floats, but at most ten points a second, some skipped, on times of their own; a loop above 16.7 Hz aliases | Limited (Figure 237) |

### 92.3 The demodulators' display already shows the frequency, as the reference

The readout table's reference column shows $h f_r$ for every demodulator: for one on a PLL, the harmonic times the
PLL's frequency, from each snapshot, so up to ten times a second, with 4 decimals. What it does not show is the
frequency over time. With the frequency in the history, the strip chart can show it as one more quantity beside R,
X and Y and θ: a line for each PLL that is on, in hertz, or a line for each demodulator, its reference $h f_r$, in
which a demodulator on a fixed oscillator or a tone draws a flat line.

### 92.4 Choices left to the user

*Table 216. The choices, each with its cases and their consequences.*

| Decision | Cases | Consequence |
|---|---|---|
| 1. The way | The lock-in stream; the snapshots | Table 215 |
| 2. What each PLL records | The frequency; the frequency and the lock; the frequency, the lock and the phase error | 20, 22 or 24 channels (Eq. 344); the lock and the phase error show when a stretch of the frequency was not tracked |
| 3. The frequency's form in the stream | Two 32-bit floats; one float, the difference from the PLL's start frequency | Exact to $6 \times 10^{-11}$ Hz at 12 kHz; or one channel, exact while the difference stays small but tied to a start frequency the history must also keep |
| 4. The strip chart | A quantity Frequency with a line for each PLL; a line for each demodulator's reference $h f_r$; none, the readout's reference column only | The PLLs alone; every demodulator, flat lines for those not on a PLL; nothing new on the page |
| 5. Save CSV | The PLLs' columns after the demodulators' in the same file; a file of their own | One file on one time base; or the demodulators' files unchanged |
"""

raw = path.read_bytes().decode("utf-8")
if "\n## 92." in raw:
    sys.exit("framework_plan.md already holds Section 92")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n").rstrip("\n") + "\n" + TEXT
path.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("appended Section 92")
