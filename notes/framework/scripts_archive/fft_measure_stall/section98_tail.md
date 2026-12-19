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
