"""framework_plan.md, Section 90: Table 212's rows for the sweeper, the Sweeps page and the tips as built, and the
Sections 90.5 (what was built) and 90.6 (the checks), appended after Table 212.
Usage: python edit_plan_dwell_built.py <path to notes/framework/framework_plan.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ROWS_OLD = """| Gateway, sweeper (`sweeper.cpp`) | The Dwell at every step; under 4 periods refused | Eq. 338 per step; the refusal removed; the input ring must hold the longest |
| FRA page (`fra.js`) | "240 ms/point" | the range where the dwell varies |
| Sweeps page (`sweeps.js`) | Eq. 106 | Eq. 339 |
"""
ROWS_NEW = """| Gateway, sweeper (`sweeper.cpp`, `sweep_calc.cpp`) | The Dwell at every step; under 4 periods refused | Eq. 338 per step (`sweep_step_dwell_s`); the refusal removed; the input ring must hold the longest |
| FRA page (`fra.js`) | "240 ms/point" | the range where the dwell varies |
| Sweeps page (`sweeps.js`) | Eq. 106 | Eq. 339, each step's lowest tone as the gateway takes it |
| Information tips (FRA, Impedance, Sweeps) | 16 periods of the lowest frequency played (of Start (Hz) on the Impedance page); the Sweeps tip names the 4-period refusal | 16 periods of the step's own frequency, or of its lowest tone |
"""

SECTIONS = """
### 90.5 What was built

**The engine.** The stepped sine's schedule (`StepSchedule`, `engine/src/generator.h`) holds, beside each step's
frequency and phase step, the step's own dwell and its start: step $k$ starts `begin[k]` frames after the prelude, with
`begin[k+1] = begin[k] + settle + dwell[k] + ramp + gap`, and `begin[n]` is the end of the last gap. The one step
length and the one dwell of the schedule are gone. `gen_add_stepped_sine_dwells` adds a schedule with a dwell per step;
`gen_add_stepped_sine` keeps its form and gives every step the same dwell. The renderer finds the step of a frame by a
binary search over `begin` (`gen_step_at`), and a source's end (`gen_end_index`, `gen_commands.cpp`) is `begin[n]`
after the prelude. The FRA run (`engine/src/fra_run.cpp`, `prepare_steps`) works out each step's dwell by Eq. 335
(`fra_step_dwell_s`, `engine/src/fra_run.h`), the 1 kHz point of a normalized run included. It refuses a run whose
longest dwell, the lowest frequency's, does not fit in the input ring ("Dwell too long for the buffers."), and it reads
each step's window at `prelude + begin[k]` over that step's own dwell, for the fit, the coherence's segments and the
SNR. The result's `FraResultInfo` gives the shortest dwell as `dwell_s` and the longest as the new `dwell_max_s`, at
its byte 80 (88 bytes in all, within the 104 from byte 152 of the buffer header); the results layout's version is 10
(`engine/src/results_layout.h`, `frontend/scm_client/layout.py`).

**The gateway.** `fra_result` carries `dwell_ms`, the shortest step's dwell, and `dwell_max_ms`, the longest
(`gateway/src/fra.cpp`); an info whose `dwell_max_s` is below `dwell_s` gives `dwell_s` for both. The sweeper
(`gateway/src/sweeper.cpp`) dwells each step by Eq. 338 through `sweep_step_dwell_s` (`gateway/src/sweep_calc.cpp`),
which takes the lower of the two tones `sweep_twin_tones` gives, each locked to the multitone's bins (60 Hz becomes
60.06 Hz at 48 kHz). For SMPTE, DIN and AES17 the lower tone is the method's own unless the frequency swept lies below
it. The refusal of a dwell of fewer than 4 periods is gone, and the input ring must hold the longest step.

**The pages.** The FRA page's result line gives the dwell through `dwellText` (`frontend/web/fra.js`): "240 ms/point"
where the shortest and the longest dwell round to the same millisecond, and "240–1600 ms/point" where they do not; a
result stored before, without `dwell_max_ms`, gives its one value. The Impedance page starts its runs with the same
command (code 70), so its steps dwell by the same rule; it shows no dwell. The Sweeps page's steps line adds each
step's own dwell by Eq. 339 (`stepsLine`, `frontend/web/sweeps.js`), over the frequencies spaced as the gateway spaces
them (`stepFrequencies`), with each step's lowest tone as the gateway takes it (`lowestTone`: the tone, or the lower of
the method's tone and the frequency swept), but without the bins' locking, which moves a tone by at most 1 Hz. Five
information tips described the rule before: the FRA page's Magnitude, Coherence and SNR, the Impedance page's At the
cursor, and the Sweeps page's Sweep. They now give the step's own frequency, or its lowest tone, and the Sweeps tip no
longer names the four-period refusal (`frontend_edits/info_tips_texts_*.py`, written with `info_tips_apply.py`).

**interfaces.md.** Section 8's table gives `fra_result`'s `dwell_ms` and `dwell_max_ms`; Section 10's results header
gives layout version 10; Section 12's generator table gives a dwell per step; Section 13 gives the dwell per point and
`FraResultInfo`'s `dwell_max_s`; Section 26.3 gives the sweeper's dwell per step without the four-period refusal, and
Section 26.4 the Sweeps page's line by Eqs. 338 and 339.

### 90.6 Checks

- `engine/diagnostics/core_checks.cpp`, "generator": a stepped sine with dwells of 9600, 2400 and 4800 frames, settle
  2400, ramp 240 and gap 480 frames, starting at frame 1000. Each step starts where the lengths before it put it, and
  each window is as long as its own dwell, to 0 frames. The amplitude in each window is right within
  $2.4 \\times 10^{-9}$ and the phase within $1.3 \\times 10^{-13}$ rad, the gaps are silent, and the source ends at
  frame 27160. `gen_step_at` puts the last frame of step 1 in step 1, the first frame of step 2 in step 2, and the
  frame after the last step past it. All 272 checks pass.
- `engine/diagnostics/dsp_checks.cpp`: Eq. 335 gives 1.6 s at 10 Hz, 0.24 s at $16/0.24 = 66.67$ Hz and 0.24 s at
  10 kHz for a minimum of 0.24 s. "FRA dwell per point" plays a whole run through the loop of Section 89.6 (gain 0.5,
  a delay of 137 frames, no noise), from 20 Hz to 2 kHz in 5 points with a minimum dwell of 240 ms: 20 Hz dwells
  0.8 s, 63.2 Hz 16 of its periods (12143 frames, 0.253 s), and 200 Hz, 632 Hz and 2 kHz the minimum. Every point is
  measured at $20\\log_{10} 0.5$ dB within $7.1 \\times 10^{-8}$ dB and at 0° within $8.7 \\times 10^{-9}$°, so each
  window was read where its own tone played. The result gives 0.24 s and 0.8 s. The last step's tone plays at its full
  $-20$ dBFS (peak 0.1000) just before its ramp, and the output is silent from the ramp's end through the last gap,
  which ends 129503 frames (2.70 s) after the run's start, and 0.1 s beyond; under the rule before, 0.8 s at every
  point, the run would last until frame 236400. All 750 checks pass.
- `gateway/checks/fra_check.cpp`: a complete result whose info leaves `dwell_max_s` 0 gives `dwell_ms` and
  `dwell_max_ms` 240; a windowed run whose info gives 0.24 s and 1.6 s gives 240 and 1600, read from the complete
  table. Partial results go out at most about every $2.5 \\times 10^{-4}$ s per column held (`fra.cpp`), so the message
  read just after a window may still be the one before it: the existing check "windows: the first window's 3 columns
  held" passed on the earlier complete result's 3 columns, a run whose table also has 3 columns, and so does not show
  that the window was sent. It is left as it was. 175 checks pass.
- `gateway/checks/sweep_check.cpp`, `sweep_step_dwell_s`: a tone at 1 kHz with a Dwell of 0.5 s dwells 0.5 s, at
  20 Hz 0.8 s, and at 5 Hz, refused before at 2.5 periods, 3.2 s. SMPTE at 1 kHz with 0.1 s dwells 16 periods of its
  60 Hz tone locked to its bin (0.2664 s), and SMPTE swept at 30 Hz 16 periods of 30 Hz (0.5328 s). DIN at 8 kHz
  dwells 0.1 s with a Dwell of 0.1 s (16 periods of 250 Hz are 64 ms) and 16 periods of 250 Hz (0.0641 s) with 0.05 s.
  AES17 at 1 kHz dwells 16 periods of 41 Hz (0.3901 s), and CCIF at 20 Hz 16 periods of 20 Hz (0.8091 s), each
  against 16 over the tone locked to its bin to $10^{-15}$ s. 219 checks pass.
- `frontend/checks/fra_page_check.js`: the result line of a run whose steps dwelt alike reads "240 ms/point";
  `dwellText` gives "240–1600 ms/point" for 240 and 1600, one value for 240 and 240.2, and one value for a result
  without `dwell_max_ms`. The range is checked through the function itself, since a further run delivered in the check
  entered the history that later checks rely on (FRA-9 then failed). 300 checks pass.
- `frontend/checks/sweeps_page_check.js`: with 31 levels, Settle 300 ms and Dwell 500 ms, a tone from 10 Hz to 1 kHz
  at 1 point per decade (10 Hz, 100 Hz, 1 kHz) reads "about 1.9 min", $31 \\times (3 \\times 0.34 + 1.6 + 0.5 + 0.5)
  = 112.2$ s; SMPTE over the same frequencies reads the same, its 10 Hz step's lowest tone being 10 Hz, where 60 Hz
  would give 0.5 s and about 78 s. 172 checks pass.
- `frontend/checks/fra_live_check.py` gains two checks: the shortest point's dwell against Eq. 335 at the highest
  frequency and the longest against Eq. 335 at the lowest, to one frame. It needs the sound card and was not run.
- `build.ps1 -Checks -RunChecks`: the 8 engine diagnostics, the 32 gateway check programs and the 27 page checks pass,
  with no compiler warning; `frontend/checks/layout_check.py` makes 253 comparisons with no problem, the results
  version 10 in both.
- Each edit script in `scripts_archive/fra_dwell/`, run in order on the committed files, gives the working files byte
  for byte, line endings aside.
- Not tried live: an FRA, Impedance or Sweeps run with the engine on a device, the pages in a browser, and the Linux
  build.
"""

if s.count(ROWS_OLD) != 1:
    raise SystemExit("Table 212's rows not found once")
s = s.replace(ROWS_OLD, ROWS_NEW)
anchor = ROWS_NEW
i = s.index(anchor) + len(anchor)
if "### 90.5" in s:
    raise SystemExit("Section 90.5 is there already")
s = s[:i] + SECTIONS + s[i:]
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Table 212 rows and Sections 90.5, 90.6 written;", "CRLF" if crlf else "LF")
