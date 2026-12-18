"""framework_plan.md: Section 90, the dwell worked out for each point (the user's request of 2026-12-17), appended after
Section 89; and the row of Section 57's table on the minimum dwell. The numbers are those fig_fra_dwell.py prints.
Usage: python edit_plan_dwell.py <path to notes/framework/framework_plan.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

OLD_ROW = "| FRA, Impedance | Minimum dwell | 50 to 2000 ms | above 0 | the input ring (16 periods of the start frequency included) |"
NEW_ROW = ("| FRA, Impedance | Minimum dwell | 50 to 2000 ms | above 0 | the input ring (16 periods of the lowest point's "
           "frequency included; each point's own dwell, Section 90) |")
assert s.count(OLD_ROW) == 1
s = s.replace(OLD_ROW, NEW_ROW)

SECTION = r"""

## 90. The dwell worked out for each point

The stepped sine of the FRA and Impedance pages gave every point of a run the same dwell, the Minimum dwell or 16
periods of the run's lowest frequency, whichever is longer. A run that starts at a low frequency therefore dwelt as long
at its highest points as at its lowest: from 1 Hz, 16 s at every point, 10 kHz included, where 240 ms would have held
2400 periods. The user asked first for an upper limit on the dwell, then, on seeing the rule, for the rule to be worked
out for each frequency point instead of once per run, with the result line showing a range where the dwell varies with
frequency, and for the Sweeps page to follow the same rule. This section is the design; Section 90.5 gives what was
built and Section 90.6 the checks.

### 90.1 What the user chose

- **The FRA's stepped sine:** each point dwells the longer of the Minimum dwell and 16 periods of its own frequency
  (Eq. 335), not of the run's lowest. The 1 kHz point a normalized run adds is a point like any other. No upper limit:
  the per-point rule removes what made one necessary.
- **The display:** the result line above the plots gives "240 ms/point" as before where every point has the same dwell,
  and the range, "240–16000 ms/point", where it varies.
- **The Sweeps page:** the same rule with the same 16 periods (the user chose 16 over the sweeper's own floor of 4),
  for each step's lowest tone (Eq. 338); its Dwell (ms) becomes a minimum, and the sweeper no longer refuses a dwell of
  fewer than 4 periods of the lowest tone, since no step can then have fewer than 16.
- The Impedance page sends the same command (code 70) as the FRA page, so its runs take the per-point rule too.
- The work is done in the repository's own checkout (the user's choice for this change).

### 90.2 The rule, and the run's time

With $T_\mathrm{min}$ the Minimum dwell and $f_k$ the frequency of step $k$ (Hz), step $k$ dwells

$$
T_k = \max\!\left(T_\mathrm{min},\ \frac{16}{f_k}\right). \tag{335}
$$

A run of $N$ steps lasts, with $T_\mathrm{pre}$ the prelude (the 0.35 s noise pilot and the 0.10 s of silence after
it, or the silence alone with a delay kept, Section 89), $T_s$ the Settle time, $T_r = 5$ ms the ramp down and
$T_g = 20$ ms the gap after it (`engine/src/fra_run.cpp`, `prepare_steps`),

$$
T_\mathrm{run} = T_\mathrm{pre} + \sum_{k=1}^{N} \left(T_s + T_k + T_r + T_g\right). \tag{336}
$$

The rule before gave every step the dwell of the lowest frequency, $f_\mathrm{min} = \min_k f_k$:

$$
T_\mathrm{run,\,before} = T_\mathrm{pre} + N \left(T_s + \max\!\left(T_\mathrm{min},\ \frac{16}{f_\mathrm{min}}\right)
+ T_r + T_g\right). \tag{337}
$$

A run whose lowest frequency is at least $16/T_\mathrm{min}$ is unchanged: with the page's $T_\mathrm{min} = 240$ ms,
$16/0.240\ \mathrm{s} = 66.7$ Hz, so the page's default run from 100 Hz to 10 kHz keeps 240 ms at every point.

**Example.** A run from 1 Hz to 10 kHz with 20 points, normalized at 1 kHz, which 20 log-spaced points miss, so that
$N = 21$, with $T_s = 70$ ms, $T_\mathrm{min} = 240$ ms and $T_\mathrm{pre} = 0.45$ s. Each step's fixed part is
$T_s + T_r + T_g = 70 + 5 + 20 = 95$ ms. Before, Eq. 337 with $f_\mathrm{min} = 1$ Hz:

$$
T_\mathrm{run,\,before} = 0.45\ \mathrm{s} + 21 \times (0.095\ \mathrm{s} + 16\ \mathrm{s}) = 338.4\ \mathrm{s}.
$$

Now, Eq. 335 gives 16 s at 1 Hz, 9.85 s at 1.62 Hz, 6.07 s at 2.64 Hz and so on down to 331 ms at 48.3 Hz, and 240 ms
at the 12 steps from 78.5 Hz up (Figure 234); the dwells add up to 44.00 s, and Eq. 336 gives

$$
T_\mathrm{run} = 0.45\ \mathrm{s} + 21 \times 0.095\ \mathrm{s} + 44.00\ \mathrm{s} = 46.4\ \mathrm{s},
$$

about a seventh of the time before. (The numbers are printed by `scripts_archive/fig_fra_dwell.py`.)

![Figure 234](figures/framework_fra_dwell.png)

*Figure 234. Each step's dwell against its frequency for the example's run from 1 Hz to 10 kHz (20 points and the
1 kHz point, Minimum dwell 240 ms): before, one dwell of 16 periods of 1 Hz for the whole run (Eq. 337, dashed); now,
each step the longer of 240 ms and 16 of its own periods (Eq. 335). From `scripts_archive/fig_fra_dwell.py`.*

**What a shorter dwell costs.** A point's estimate averages over its dwell, so its noise bandwidth is inversely
proportional to $T_k$ (Section 45: $1.5 f_s/W$ for a window of $W$ frames) and its SNR (Eq. 157) proportional to $T_k$.
A point that dwelt $T_\mathrm{before}$ under the old rule and $T_k$ under the new one has its SNR changed by
$10 \log_{10}(T_k/T_\mathrm{before})$ dB: in the example, $10 \log_{10}(0.240/16) = -18.2$ dB at the 12 points of
240 ms. Those points are measured as precisely as the Minimum dwell asks, as they would be in a run that starts above
66.7 Hz; a user who wants them quieter raises the Minimum dwell. Every point keeps at least 16 periods, so the SNR's
segments (Section 45: $M = \min(16, \max(4, \lfloor c/4 \rfloor))$ for $c$ cycles) keep at least 4 of 4 cycles each,
as at the lowest point before.

### 90.3 The Sweeps page

The sweeper (`gateway/src/sweeper.cpp`) measured every step over the Dwell as set and refused a dwell of fewer than 4
periods of the lowest tone. Now step $k$ dwells

$$
T_k = \max\!\left(T_\mathrm{dwell},\ \frac{16}{f_{\mathrm{low},k}}\right), \tag{338}
$$

with $f_{\mathrm{low},k}$ the lowest tone of step $k$: the tone itself, or of a twin tone the lower of the pair, 60 Hz
for SMPTE, 250 Hz for DIN and 41 Hz for AES17 whatever the frequency swept, and the frequency swept itself for CCIF,
whose pair is $f$ and $f + 1$ kHz (`sweep_twin_tones`, Table 66). The page's line of the steps' count and time takes
the same rule; with $T_c = 40$ ms of command per step (Eq. 106),

$$
T_\mathrm{sweep} \approx \sum_{k=1}^{N} \left(T_s + T_k + T_c\right), \tag{339}
$$

which is Eq. 106's $N\,(T_c + T_s + T_d)$ where every $T_k$ equals the Dwell. **Example:** a tone swept from 20 Hz to
20 kHz at 3 points per decade (10 frequencies) at one level, Settle 300 ms, Dwell 500 ms: before,
$10 \times (0.3 + 0.5 + 0.04)\ \mathrm{s} = 8.40$ s, the 20 Hz step holding 10 periods; now the 20 Hz step dwells
$16/20\ \mathrm{Hz} = 0.8$ s and the nine others 500 ms, $8.70$ s in all. A tone at 5 Hz with Dwell 500 ms, 2.5
periods, was refused; it now dwells 3.2 s.

### 90.4 Where the change lands

*Table 212. The parts the per-point dwell changes.*

| Part | Before | Now |
|---|---|---|
| Engine, stepped sine (`generator.h`, `generator.cpp`) | One `dwell` and one step `length` for the schedule; step $k$ starts at $k \cdot$ length | A dwell per step and each step's start, so that steps may differ in length; `gen_add_stepped_sine` keeps its one-dwell form and gains a form with a dwell per step |
| Engine, FRA run (`fra_run.cpp`) | One dwell, Eq. 337's | Eq. 335 per step; each step's window read over its own dwell; the input ring must hold the longest |
| Results layout | `FraResultInfo.dwell_s`, version 9 | `dwell_s` the shortest dwell and `dwell_max_s` the longest, version 10 |
| Gateway, FRA (`fra.cpp`) | `fra_result`'s `dwell_ms` | `dwell_ms` the shortest and `dwell_max_ms` the longest |
| Gateway, sweeper (`sweeper.cpp`) | The Dwell at every step; under 4 periods refused | Eq. 338 per step; the refusal removed; the input ring must hold the longest |
| FRA page (`fra.js`) | "240 ms/point" | the range where the dwell varies |
| Sweeps page (`sweeps.js`) | Eq. 106 | Eq. 339 |
"""
s = s.rstrip("\n") + SECTION
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md edited;", "CRLF" if crlf else "LF")
