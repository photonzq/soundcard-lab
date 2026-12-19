## 98. A long FFT's first measurement holds the engine's loop

A run of the program with the gateway attached showed the wait that Section 73.2 foresaw and 73.7 left to be watched:
the first spectrum of 524288 points on that computer held the engine for 12.66 s, in which the gateway reported that
the engine was not answering. The wait is not intrinsic to a long FFT or to FFTW: the measurement takes that long, but
the engine waits for it only because it measures in the thread that also answers commands, processes the input and
beats the heartbeat. This section gives what happens, what stops, what measuring buys, and the ways out; the choice
is the user's (98.6).

### 98.1 What the log shows, and where the wait comes from

The engine's and the gateway's console lines, as the user saw them:

```
[22:50:30] [engine] cmd SPECTRUM_CROSS (target 0): ok - cross-spectrum set
fft: measuring the fastest transform of 524288 points on this computer (once per length)
[22:50:34] [gateway] status (warning): the engine is not answering; waiting for it, settings kept
fft: 524288 points measured in 12.66 s
[22:50:46] [engine] cmd SPECTRUM_SET (target 0): ok - spectrum set
[22:50:46] [gateway] the engine answers again after 12.6 s; its settings kept
```

`SPECTRUM_SET` (code `CMD_SPECTRUM_SET`, `engine/apps/engine_main.cpp`) calls `live_set_spectrum`, whose `welch_init`
(`engine/src/spectrum.cpp`) asks for a reused plan, `fft_reald_create_reused`. In `engine/src/fft.cpp` (`create`), under
the lock of FFTW's planner, a length already in the wisdom is planned from it at once; a new one is measured with
`FFTW_MEASURE`, which runs and times FFTW's candidate algorithms for that length, and the wisdom file is written again.
The engine has one control loop for its commands, its live processing (`live_poll`) and its state with the heartbeat
(`host_publish_state`, every 100 ms), so the loop stands still for the measurement. The gateway calls the engine silent
after three missed heartbeats, 0.3 s (`engine_alive`, `gateway/src/engine_link.cpp`), keeps the link and the settings
while the same engine process runs, and says so (`gw_core.cpp`).

The measurement comes once per length on a computer: the wisdom file keeps it for every later use and run, from which a
length is planned in under 0.1 ms (Section 73.2). It comes again with another build of FFTW or a lost wisdom file, and
each program keeps its own: the gateway measures its spectrogram's and the output spectrum's lengths
(`fft_plan_d(n, true)`, `gateway/src/processing.cpp`) in its own loop in the same way. On the Linux test computer the
first measurement of a length took 0.10 s at 1024 points, 0.25 s at 8192, 1.13 s at 65536 and 11.61 s at 524288
(Table 149); the log's computer took 12.66 s at 524288. A build with oneMKL (Section 94) or with pocketfft measures
nothing and never waits.

![Figure 251](figures/framework_fftm_now.png)

*Figure 251. As built: a new length's measured plan is made in the engine's control loop, which waits for FFTW's
measurement and so answers no command, beats no heartbeat and publishes no result; a wait longer than the input ring
leaves a gap in the live views. From `scripts_archive/fig_fft_measure_stall.py`.*

### 98.2 What stops while the loop waits

No command is answered: the gateway's commands wait in the command ring, and a page sees no reply. No result is
published: the scope, the spectrum, the meters and the lock-in's snapshots stand still. The render thread plays on, as
does the recorder, which reads the rings itself. The live processing reads the input ring from where it stopped; the
input ring holds $C$ frames, the power of two at or above the frames of $T_\mathrm{ring}$ (10 s by default,
`--ring-seconds`), and what the processing has not read by the time it is overwritten is lost to it:

$$
t_\mathrm{lost} = \max\left(0,\ t_\mathrm{m} - \frac{C}{f_s}\right), \tag{368}
$$

where $t_\mathrm{m}$ is the measurement's time and $f_s$ the input's rate. At 48 kHz, $C = 2^{19} = 524\,288$ frames,
$C/f_s = 10.92$ s, and the log's measurement gives $t_\mathrm{lost} = 12.66 - 10.92 = 1.74$ s; at 96 and 192 kHz
$C/f_s$ is 10.92 s too, at 44.1, 88.2 and 176.4 kHz 11.89 s. The engine's reader counts the overwritten frames as missed
and marks its next piece a break (`reader_poll`, `engine/src/stream_reader.h`), so that the spectrum's and the meters'
averages start again and the lock-in starts again with a new session in its stream.

### 98.3 What the measured plans buy

Measuring is slow by its nature: with FFTW's SSE2 and AVX2 code it took 11.2 s at 524288 points against 8.0 ms for an
estimate (Section 73.1). What it buys is the speed of each transform. One spectrum segment of two channels took 1.17 to
1.36 times as long with an estimated plan as with a measured one in Table 149: 6.9 against 5.9 $\mu$s at 1024 points,
80.8 against 67.1 $\mu$s at 8192, 712.4 against 609.1 $\mu$s at 65536 and 9700.2 against 7133.9 $\mu$s at 524288. As a
share of a core by Eq. (268), $\eta = t_\mathrm{seg} f_s / h$, with $h$ the frames between segments:

- 524288 points at 96.875 % overlap and 192 kHz ($h = 16\,384$), the most demanding spectrum:
  $9.7002\ \mathrm{ms} \times 192\,000\ \mathrm{s^{-1}} / 16\,384 = 11.37$ % estimated against
  $7.1339\ \mathrm{ms} \times 192\,000\ \mathrm{s^{-1}} / 16\,384 = 8.36$ % measured, 3.01 points more;
- 524288 points at 50 % overlap and 48 kHz ($h = 262\,144$): 0.178 % against 0.131 %;
- 65536 points at 75 % overlap and 192 kHz ($h = 16\,384$): 0.835 % against 0.714 %;
- 8192 points at 50 % overlap and 48 kHz ($h = 4096$), the main page's default: 0.095 % against 0.079 %.

### 98.4 The ways out

**Estimated plans above a set length (Figure 252).** `create` measures only a length up to a longest measured length
and plans every longer one by FFTW's estimate, at once. Nothing waits at a long length; its transforms take what 98.3
gives, at most 3.01 points more of a core in the most demanding spectrum. The longest measured length is a parameter
(98.5). The change is a test in one function of `fft.cpp`, shared by the engine and the gateway. Starting both
programs with `--fftw-wisdom off`, which exists, does this for every length today: every plan estimated, nothing
measured, no wisdom file.

![Figure 252](figures/framework_fftm_estimate.png)

*Figure 252. Estimated plans above a set length: a long length is planned at once from FFTW's model and runs a little
slower; only a short length is measured, with a short wait. From `scripts_archive/fig_fft_measure_stall.py`.*

**FFTW's planning time limit (Figure 253).** `fftw_set_timelimit` stops a measurement after the time given. Section 73.1
tried it: whenever the limit cut the measurement short, FFTW returned exactly the estimated plan, the two plans' outputs
identical, so the limit gives the first way's plan after waiting for the limit.

![Figure 253](figures/framework_fftm_timelimit.png)

*Figure 253. FFTW's planning time limit: the loop still waits, as long as the limit, and a measurement cut short gives
the estimated plan (Section 73.1). From `scripts_archive/fig_fft_measure_stall.py`.*

**A measuring thread (Figure 254).** The control loop makes an estimated plan at once and the spectrum runs; a thread of
the engine measures the length and hands the plan over, and the loop swaps it in between two polls, where nothing uses
it. The loop no longer waits for the measurement, but FFTW's planner is one, behind one lock (`g_planner`; FFTW's
planner is not thread-safe): while the thread measures, every other plan waits for it, an FRA run's (`fra_start`), a
generator source's tables (`generator.cpp`), a filter's design (`gen_filter.cpp`), another spectrum length, so that the
command that makes it holds the loop for what remains of the measurement. The wait comes less often and at other
commands.

![Figure 254](figures/framework_fftm_thread.png)

*Figure 254. A measuring thread: the spectrum runs on an estimated plan at once and the measured plan is swapped in
later, but every other plan waits for FFTW's one planner while the thread measures. From
`scripts_archive/fig_fft_measure_stall.py`.*

**A measuring helper process (Figure 255).** The control loop makes an estimated plan at once and starts the engine
again as a helper with a measuring option (for example `--fftw-measure N` with the wisdom file's name), which measures
the length with the same FFTW, writes the wisdom file and ends. The loop checks at each pass whether the helper ended;
then it imports the wisdom, plans the length from it (under 0.1 ms) and swaps the plan in between two polls. Nothing
waits, since the helper has a planner of its own. What it takes: starting, watching and ending a process on both
systems (a helper still measuring when the engine stops, a helper that fails); the wisdom file written by two processes,
so that each must read the file before writing it, or one would drop the other's lengths; a core busy for the
measurement, as now. The gateway would start itself in the same way for its spectrogram.

![Figure 255](figures/framework_fftm_process.png)

*Figure 255. A measuring helper process: the spectrum runs on an estimated plan at once, the engine started again as a
helper measures the length into the wisdom file, and the loop imports it and swaps the plan in. From
`scripts_archive/fig_fft_measure_stall.py`.*

**Every length measured ahead (Figure 256).** A start option or a button measures every spectrum length, the powers of
two from 16 to 524288, into the wisdom at a moment the user chooses, after which no length waits. The whole takes at
least the 13.1 s of the four lengths of Table 149 together; the other lengths were not timed. A length used before that
step still waits as now, so this goes with another way, not instead of one.

![Figure 256](figures/framework_fftm_ahead.png)

*Figure 256. Every length measured ahead: the wait moves to a step the user starts; a length used before it still
waits. From `scripts_archive/fig_fft_measure_stall.py`.*

**A heartbeat from a thread of its own (Figure 257).** The gateway would see the engine alive and not report it, while
the loop still answers nothing, publishes nothing and loses input past the ring: it hides the wait instead of removing
it.

![Figure 257](figures/framework_fftm_beat.png)

*Figure 257. A heartbeat from a thread of its own: the gateway sees a beat while the control loop answers no command
and loses input. From `scripts_archive/fig_fft_measure_stall.py`.*

### 98.5 The longest measured length, if longer lengths are estimated

| Longest measured length | Longest wait at a first use (Linux, Table 149) | The gateway reports the engine silent (over 0.3 s) | Lengths estimated | A core's share at the most demanding spectrum (98.3) |
|---|---|---|---|---|
| 524288, every length (as built) | 11.61 s at 524288 (12.66 s in the log) | yes | none | 8.36 % |
| 65536 | 1.13 s at 65536 | yes, for about a second | 131072 to 524288 | 11.37 % |
| 8192 | 0.25 s at 8192 | no | 16384 to 524288 | 11.37 % |
| none (`--fftw-wisdom off`) | none; an estimate takes 0.6 to 8.0 ms (73.1) | no | every length | 11.37 % |

*Table 220. The cases of the longest measured length: the wait it leaves at the first use of a length on a computer
and what the longer, estimated lengths cost; the default spectrum (8192 points) costs 0.079 % of a core measured and
0.095 % estimated. Lengths between those of Table 149 were not timed.*

### 98.6 Decisions

The user first chose the measuring thread (Figure 254), with a length up to 4096 points measured at once in the loop
and every longer one started on an estimated plan that the thread's measured plan would replace. Weighing what the
thread leaves waiting (98.7) and the pocketfft plans it would need meanwhile, the user then chose to measure every
length before any program needs it, in a program of its own: `fft_wisdom`, which the launcher and the start scripts
run before they start the engine, in builds with FFTW only (Figure 259). Neither the engine nor the gateway measures
while it runs, and the gateway reads the engine's wisdom file. The first start on a computer waits for the
measurement, about a minute; every later start finds every length measured and goes on at once. 98.8 gives what was
built.

### 98.7 What a measuring thread would have left waiting

FFTW has one planner, behind one lock, for every plan of a program, so three things would have followed for the thread.

- The estimated plans of the length handed to the thread would have to be made before the thread takes the planner,
  under the same lock as the request: the forward plan, the forward plan for unaligned arrays and the inverse, which
  `welch_init` uses at once for its window's correlation (`spectrum.cpp`). Made later, on first use, they would wait
  for the whole measurement.
- A plan destroyed while the thread measures (a spectrum switched off or changed) would have to be kept until the
  planner is free, so that destroying never waits.
- Any plan made while the thread measures would wait for the rest of the measurement: an FRA run's, a generator
  source's tables, a filter's design, and a second plan of the length being measured. The log is that case:
  `SPECTRUM_CROSS` made the cross-spectrum's plan of 524288 points first, which would hand the length to the thread,
  and the `SPECTRUM_SET` that followed makes the spectrum's plan of the same length, which would wait for the rest of
  the measurement, about 12 s: the log's wait, moved to the next command.

A plan asked for while the planner is busy could have been made with pocketfft, which needs no planner and agrees with
FFTW to within a few units in the last place (`fft.h`, `fft_checks`). That needs pocketfft's double precision, of
which a build with FFTW compiles only the single precision (the delay estimate of `xcorr.cpp`, Section 73.2), and a
reused plan would change twice, from pocketfft to FFTW's estimate to the measured plan. The design of 98.8 measures
nothing while the programs run, so none of this applies to it.

### 98.8 fft_wisdom measures before the engine starts

![Figure 259](figures/framework_fftm_tool.png)

*Figure 259. The design built: `fft_wisdom`, which the launcher or a start script runs before the engine, measures each
length the wisdom file lacks and says so; the engine and the gateway plan from the file at once, and a length it lacks
is estimated at once and said on the console. From `scripts_archive/fig_fft_measure_stall.py`.*

**What measures.** `fft_measure_lengths` (`engine/src/fft.cpp`) measures each of the lengths it is given that the
wisdom lacks, writes the wisdom file after each, so that a run cut short keeps what it measured, and says so on the
console: a line before the first (that this is once per computer for the engine and the gateway, about a minute the
first time), a line per length before and after it with its time, and a line at the end with the count, the total time
and the file. Only the program `fft_wisdom` (`engine/apps/fft_wisdom.cpp`) calls it, for every power of two from 16 to
1 048 576 (`kFftLongestMeasured`, the gateway's longest spectrogram; the engine's spectrum goes to 524288). With every
length measured it says so in one line and ends. `--fftw-wisdom FILE` names another file, as the engine's option of
that name does, `off` measures nothing, and `--longest N` stops at the power of two at or above $N$ (the checks take a
short one). It is built with FFTW only (`ENGINE_FFTW`, `engine/CMakeLists.txt`) and installed in a package's `bin/`
beside the engine; with oneMKL or pocketfft there is nothing to measure and no `fft_wisdom`.

**What runs it.** The launcher (`launcher/launcher.cpp`, on Windows and on Linux), `start.ps1` and `start.sh` run it
before they start the engine, in their own console, when it lies beside the engine and no engine runs yet, and wait for
it; with the engine's `--fftw-wisdom FILE` among the engine's arguments it measures into that file, with `off` it is not
run. A stop during it (Ctrl+C, closing the window) ends it and starts nothing. Since the gateway starts after it, the
launcher's and `start.ps1`'s wait of 10 s for the page begins after the measurement, and nothing else in them changed.

**What the programs do.** A reused plan (`fft_reald_create_reused`) is planned from the wisdom; when the wisdom in
memory lacks its length, the file is read once more (`fft_wisdom` may have measured it since the program read it), and a
length still missing is estimated, at once, with one console line per length that names it and `fft_wisdom`. Nothing
measures while a program runs. The gateway reads the engine's wisdom file (`fft_default_wisdom_path("engine")`), the one
`fft_wisdom` fills, and no longer its own; the engine's and the gateway's start lines say that `fft_wisdom` measures and
they measure nothing, and their `--help` texts, `engine/README.md`, `gateway/README.md`, `BUILDING.md` and both package
READMEs say what the first start does.

**Checks.** On Windows, built with FFTW and without a compiler warning, all 70 check programs pass: the 8 engine
diagnostics, the 35 gateway check programs and the 27 page checks. `fft_checks` passes its 61 checks; those of the
wisdom file find a reused plan of a length the wisdom lacks estimated, with no file written; `fft_measure_lengths`
measuring that length (2048 points in 0.16 to 0.18 s) and writing the file; a second call measuring nothing, in under a
tenth of that time; the measured length planned from the wisdom; with the wisdom in memory dropped, the file read again
and the length planned from it; a length still missing estimated, with the file unchanged; and a damaged file reported.
Built with oneMKL, `fft_checks` passes its 52 checks and with pocketfft its 51, measuring nothing and writing no file,
each without a compiler warning. `fft_wisdom` on an empty file up to 8192 points measured the ten lengths from 16 to
8192 in 1.1 s on the Windows laptop (0.00, 0.00, 0.01, 0.03, 0.06, 0.10, 0.13, 0.17, 0.23 and 0.34 s), and a second run
said that every length was measured already; with `--fftw-wisdom off` it measured nothing, and an unknown option ended
it with code 2. In the Windows package's build tree the launcher and `fft_wisdom` compile (`build_launcher_check.ps1`).

On the Linux test computer `build.sh --run-checks` passes all 43 check programs that run there, the 8 engine diagnostics
and the 35 gateway check programs (the page checks need Node.js, which it lacks), with the 4 compiler warnings of other
code seen before; `fft_checks` passes its 61 checks; `fft_wisdom` on an empty file up to 8192 points measured the ten
lengths in 0.8 s, and a second run said that every length was measured already; and in a package build tree (preset
`package-linux`) the launcher and `fft_wisdom` compile.

Not run: the launcher and the start scripts themselves, which would start the engine on the computer's sound card; the
package checks; and `fft_wisdom` over the real wisdom file, about a minute on each computer the first time, left for the
first start.
