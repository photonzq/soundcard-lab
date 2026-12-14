## 73. FFTW for the double-precision transforms, and the persistence pictures deflated with zlib-ng

performance_review.md ("The FFT engines and zlib on the Linux computer") measured pocketfft, as the engine calls it,
at 2.2 to 4.5 times the time of FFTW, PFFFT and MKL, and deflate after the zero-run coding shrinking the persistence
pictures 1.3 to 2.6 times. The user then decided: build with FFTW, whose GPL is no problem for the releases, minding
the library's size; deflate the pictures with zlib-ng 2.2.4 at level 1, slightly larger pictures than zlib's being
fine; leave the HDF5 snapshots alone for now. Asked how FFTW should plan and what it should carry (73.1), the user chose
measured plans kept in a wisdom file, FFTW's SSE2 and AVX2 code, and FFTW in both the engine and the gateway. This
section gives how that was built, checked and measured on the Linux test computer. The Windows build was not run yet
(73.6).

### 73.1 The variants that the choice was made from

FFTW 3.3.10 was built with its CMake build, static, in double precision, without threads, in four variants of its SIMD
code, and timed by `scripts_archive/fftw_build/fftwvar.cpp`: the time to plan a real forward transform with
`FFTW_ESTIMATE` and with `FFTW_MEASURE`, and the time of one transform with each plan (the median of seven runs of at
least 50 ms, through the new-array interface as the engine runs it). The library's size and the size it adds to a
stripped program that plans and runs a transform (against an empty program, 14 336 bytes) come from `fftwvar.sh`.

TABLE_VARIANTS

*Table 147. FFTW 3.3.10's SIMD variants on the Linux computer (Intel Core i7-7567U, GCC 13.3): sizes, and the time
of one real transform with an estimated and with a measured plan (`research_records/fftw_build/fftwvar_runs`; these
builds still carried FFTW's version string 3.3.9, 73.4).*

With estimated plans the AVX2 code gained only 1.07 times at 8192 points and 1.13 times at 524288 over SSE2; with
measured plans, 1.6 and 1.5 times. The AVX code beside AVX2 added 0.48 MB and gained nothing on this processor, which
has AVX2; FFTW chooses at run time among the code it carries (by the processor's CPUID), so that a processor without
AVX2 runs the SSE2 code. Measuring is slow: with SSE2 and AVX2 it took 0.10 s at 1024 points, 0.24 s at 8192, 1.12 s
at 65536 and 11.2 s at 524288, against 0.6 to 8.0 ms for an estimate from 256 to 524288 points. FFTW's planning time limit
(`fftw_set_timelimit`) does not shorten that usefully: whenever the limit cut the measurement short, FFTW returned
exactly the estimated plan (the two plans' outputs identical), at 0.05 s for every length from 1024 up and at 0.2 s
from 8192 up (`run-tl-*.txt`).

### 73.2 Which plans are measured, and how the wisdom is kept

`engine/src/fft.h` keeps its plan-and-execute interface, and the engine and the gateway take FFTW for the
double-precision transform when the build links it (`SCM_FFTW`), pocketfft otherwise; the single-precision transform
(the delay estimate of `xcorr.cpp`) stays pocketfft. Two kinds of plan exist:

- `fft_reald_create_reused(n)`, for a transform run segment after segment: the engine's spectrum (`welch_init`) and
  cross-spectrum (`xspec_init`), and the gateway's spectrogram and spectrum (`fft_plan_d(n, true)`, its cache keyed
  by length and kind). These are measured when the program has configured measuring.
- `fft_reald_create(n)`, for every other transform (the FRA's deconvolution, the generator's tables, the filter
  designs, the gateway's measurements and sweeps): estimated, since measuring a length for 0.1 to 11 s would save at
  most a few milliseconds once. The inverse transform is always estimated, made on its first use; a measured inverse
  would double the first planning of a spectrum, which inverts once to make its window's correlation.

At start each program calls `fft_planning_configure`: with the default, it measures the reused plans and keeps what it
measured in `fftw-wisdom.txt`, in `soundcard-engine` or `soundcard-gateway` under `%LOCALAPPDATA%` on Windows and under
`$XDG_CACHE_HOME` (else `~/.cache`) on Linux; `--fftw-wisdom FILE` names another file, and `--fftw-wisdom off`
estimates every plan and keeps no file. A reused plan first asks FFTW for the length's plan from the wisdom alone
(`FFTW_WISDOM_ONLY`); only a length the wisdom lacks is measured, after which the wisdom is written into a file beside
the old one and then put in its place, so that no reader sees half a file. A wisdom file that cannot be read is
reported at start, and every length is measured again. Each program prints its FFT at start, for example `FFT: FFTW
3.3.10 (sse2-avx2-avx2_128), reused plans measured, wisdom in ...`, and a line before and after each measurement.
Without the call, as in the checks, every plan is estimated, which is quick and gives the same values every run.

FFTW's new-array execute runs one plan on other arrays from several threads at once, provided the arrays have the
alignment the plan was made for. The plans are made on arrays from `fftw_malloc`; `fftw_alignment_of` counts the
alignment modulo 16 bytes even with the AVX2 code built in (checked: offsets of 0, 16, 32 and 48 bytes from a 64-byte
boundary give 0, offsets of 8, 24, 40 and 56 give 8), so the arrays that `new[]`, `malloc` and `std::vector` return
take the planned code. For an array of another alignment, such as an offset into a larger array, a second plan is
made on first use with `FFTW_UNALIGNED`, which leaves out the SIMD code that needs alignment. The forward plans keep
their input (`FFTW_PRESERVE_INPUT`), so the wrapper no longer copies the input into the work array, and FFTW's output
is already the (re, im) pairs of fft.h, so nothing is reordered; a call with the output on the input reads the input
from the work array. The inverse copies the half spectrum (FFTW's complex-to-real transform overwrites its input),
sets the imaginary parts of $X_0$ and, for even $N$, $X_{N/2}$ to zero as fft.h says they are ignored, and scales by
$1/N$. FFTW's planner and wisdom are not thread-safe, so making, destroying and the wisdom run under one lock; the
transforms run without it.

The first use of a length on a computer waits for its measurement in the thread that makes the plan. In the engine
that is the control loop (`live_set_spectrum`), which then publishes nothing and beats no heartbeat: the gateway reports
that the engine is not answering and waits with the settings kept (performance_review.md, The engine's heartbeat
lapsed once on Windows), and a measurement longer than the capture ring (10 s by default, `--ring-seconds`) leaves a
gap in the live views, which restart their averages. The times are those of Table 148's last column: 0.10 s at 1024
points to 11.6 s at 524288. In the gateway the spectrogram's first use of a length holds the gateway's loop the same
way. Every later use, and every later run, plans the length from the wisdom: in the runs of Table 148 after the
first, the whole `welch_init`, the window's computation included, took 0 to 45 ms, against 0 to 38 ms with pocketfft;
`fft_checks` planned 2048 points in 0.133 s measuring and in under 0.1 ms from the wisdom.

### 73.3 The persistence pictures are deflated after their zero-run coding

A gateway built with zlib-ng (`GATEWAY_ZLIBNG`) deflates every persistence picture after its zero-run coding, at level
1, in the zlib format (RFC 1950), with zlib-ng's own interface (`zng_` functions), which stays apart from the zlib that
HDF5 links (`gateway/src/picture_deflate.h`). One stream is kept and reset for each picture. The deflated bytes go
when they are shorter, with bit 18 (262144) of the header's flags; otherwise the picture goes as before. The page
inflates a picture with bit 18 with the browser's `DecompressionStream("deflate")` and then reads it as before
(bit 16, the zero-run coding; bit 17, the fade and the rows); inflating is asynchronous, so of pictures that arrive while
one is inflated the page takes the newest and drops a picture that finishes after a newer one, and a picture that does
not inflate is left out with a warning on the page's console (interfaces.md, Section 24.5). A gateway without zlib-ng
never sets the bit.

On the 48 saved pictures, zlib-ng 2.2.4 at level 1 after the zero-run coding made the default case's picture 22.6 kB
instead of 45.9 kB, for 0.21 ms more per picture (performance_review.md, "The FFT engines and zlib on the Linux
computer"); at 10 pictures a second that is 226 kB/s instead of 459 kB/s for 0.2 % more of a core.
`gateway/checks/zero_runs_check` adds the deflate to its synthetic picture (a tone's band, 1168 by 219 pixels, two
channels): its zero-run coding of 10 659 bytes deflated to 5261 bytes, and coding and deflate together took 0.19 ms on
the Linux computer.

### 73.4 How the libraries come into a build

`packaging/build_deps_linux.sh` and `packaging\build_deps_windows.cmd` build FFTW 3.3.10 and zlib-ng 2.2.4 beside zlib
and HDF5 into the dependency folder (`soundcard-deps/install/fftw` and `zlib-ng`), static, from the release archives
whose SHA-256 the scripts check (FFTW's `56c93254...e467`, zlib-ng's `a73343c3...f5a3`; the Linux script downloads
them, the Windows one expects them in its `src` folder): FFTW in double precision only, without threads, with its SSE2
and AVX2 code on x86-64 (FFTW has no SIMD code for doubles on other processors), zlib-ng with its own interface. FFTW
3.3.10's `CMakeLists.txt` names its version 3.3.9, which its `fftw_version` string and its wisdom then carry;
`packaging/fftw_version.cmake` corrects that line before configuring. As with HDF5, the libraries carry no path of the
build computer: the source files that FFTW's assertions name are mapped to relative paths
(`fftw-3.3.10/kernel/planner.c`), checked with `strings` on the built library.

`build.sh` and `build.ps1` link them when the dependency folder has them (`--fftw` and `--zlib-ng`, `-Fftw` and
`-ZlibNg`: `auto`, `on`, `off`), through the CMake options `ENGINE_FFTW`, `GATEWAY_FFTW` and `GATEWAY_ZLIBNG`, and
write their versions into `build-info.txt`. On Windows the libraries are built with the static C runtime, as HDF5 is, so
a program that links one uses it too, the engine included. The package presets turn all three options on, and the
package carries FFTW's licence (`licenses/FFTW-COPYING.txt`, the GPL version 2, and `FFTW-COPYRIGHT.txt`) and
zlib-ng's (`zlib-ng-LICENSE.md`); `licenses/README.txt` says that the package as a whole is therefore distributed under
the GPL. Table 149 gives what the two libraries add to the programs.

### 73.5 The checks and the measured gain

| Check | On the Linux computer |
|---|---|
| `fft_checks` (new): against a direct DFT with compensated sums, 18 lengths from 1 to 4096 (primes and odd lengths among them); against pocketfft, $2^4$ to $2^{20}$; arrays one double off FFTW's alignment; the output on the input; the input left unchanged; the inverse with the ignored imaginary parts set to 123 and $-77$; the wisdom file written, read back and a damaged one reported; four threads making, using and destroying plans | 51 of 51 pass; the largest error against the DFT $1.6 \times 10^{-16}$ of $\sum \lvert x_n \rvert$, against pocketfft $5.7 \times 10^{-17}$, the inverse $5.0 \times 10^{-16}$ |
| `zero_runs_check`: the zero-run coding as before, and the deflate: the zlib header `78 01`, the round trip, the size, a picture that does not shrink sent as it is, damaged data refused, the time | 26 of 26 pass |
| The engine's other diagnostics (`core_checks`, `command_checks`, `dsp_checks`, `meters_checks`, `pass_checks`, `platform_checks`, `input_controls_checks`) and the 29 other gateway check programs, with FFTW and zlib-ng | all pass |
| `frontend/checks/page_logic_check.js`, the deflated pictures added (run with Node on the Windows laptop) | all pass |
| `build.sh --fresh --checks` with FFTW and zlib-ng: compiler warnings | 0 |

*Table 150. The checks of this section (`research_records/fftw_build/fft_checks_linux.txt` and
`zero_runs_check_linux.txt`).*

The gain in the engine was measured on its own spectrum segment, `welch_feed` with two channels, the main page's window
(HFT144D) and averaging (the latest segment only), timed by `scripts_archive/fftw_build/welchbench_fftw.cpp`: with
pocketfft, with FFTW's estimated plans, and with FFTW's measured plans, the latter first without a wisdom file (which
measures each length; its `welch_init` times are the last column) and then three times planned from the wisdom
(`measure_fftw_engine.sh`).

TABLE_SEGMENTS

*Table 148. One spectrum segment of two channels on the Linux computer, in microseconds, the median of three runs, and
the time of the first `welch_init` of each length in the run without wisdom, which is FFTW's measurement of it
(`research_records/fftw_build/fftw_engine`, `scripts_archive/fftw_build/fftw_summary.py`).*

![Figure 174](figures/framework_fftw_segment.png)

*Figure 174. The time of one spectrum segment of two channels over its length against the length, without the vector
average, from Table 148 (`scripts_archive/fftw_build/fig_fftw_engine.py`).*

A segment takes 1.80 to 1.99 times less time with the measured plans, and 1.53 to 1.68 times less with the vector
average, whose cosine and sine per bin are not the FFT's. At the longest spectrum with the most overlap at 192 kHz,
$h = 16\,384$ frames between segments, the spectrum of two channels takes the share of a core

$$
\eta = \frac{t_\mathrm{seg}\, f_s}{h}, \tag{262}
$$

$\eta = 13.85\ \mathrm{ms} \times 192\,000\ \mathrm{s^{-1}} / 16\,384 = 0.162$ with pocketfft and
$\eta = 7.13\ \mathrm{ms} \times 192\,000\ \mathrm{s^{-1}} / 16\,384 = 0.0836$ with FFTW's measured plans: 16.2 % of a
core then, 8.4 % now. At the main page's default (8192 points, 50 % overlap, 48 kHz, $h = 4096$) it is
$0.1257\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} / 4096 = 0.15\ \%$ then and
$0.0671\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} / 4096 = 0.079\ \%$ now.

TABLE_SIZES

*Table 149. The programs' sizes on Linux, stripped, built from this section's commit with and without FFTW and zlib-ng
(HDF5 static in both; `research_records/fftw_build/fftw_engine/sizes.txt`).*

FFTW adds 2.15 MB to the engine and, with zlib-ng, 2.26 MB to the gateway, as Table 147's SSE2 and AVX2 variant
foretold (2.21 MB); the recorder links neither.

### 73.6 What is still open

- The Windows side was not built or checked: the laptop was running an engine on the E2x2 at 192 kHz throughout, and a
  build's load could have disturbed it. Still to do there: `packaging\build_deps_windows.cmd` with the two new archives
  (FFTW's AVX2 code with MSVC), `build.ps1 -RunChecks`, the programs' sizes, and the page checks against a built
  gateway.
- The engine's wait at a first measurement was measured as `welch_init`'s time (Table 148), not watched in a running
  engine with a gateway attached.
- How long a browser takes to inflate a picture was not measured.
- The HDF5 snapshots keep zlib, as the user decided.
