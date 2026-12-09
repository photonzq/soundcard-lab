# Tonebench: evidence for the analysis note

Read on 9 December 2026 from https://github.com/breedj/tonebench-audio-equipment-analyzer at commit
`299c2cc5bec9f83b17dea873c3d4487e9863b36f` (8 December 2026, version 0.12.1), through GitHub's public interface; no
code of it was built or run. The repository states no licence (no licence file, and GitHub reports none), so its code
is all rights reserved by default: what follows describes its methods in our own words and copies no code. Paths are
relative to the repository's root; line numbers are at that commit.

## The project and its stack

- `README.md`: an analyser for QuantAsylum's QA402 and QA403 and for sound cards; eleven measurement kinds (FFT
  analysis with THD, IMD SMPTE/DIN/CCIF, multitone TD+N and weighted noise; THD against frequency and against
  amplitude; IMD against amplitude; frequency response from a periodic chirp with Bode, Nyquist, Nichols, pole-zero
  and H(s)-surface views; stepped-sine response; impulse response with gating, cumulative spectral decay and burst
  decay; oscilloscope with edge, pulse-width, window, dropout, runt and generator-repeat triggers, averaging,
  envelope, cursors, a math channel, X-Y and eye views and a pass/fail mask; impedance with open/short calibration
  and Thiele-Small parameters; output impedance by a two-load step; crosstalk); a simulator with synthetic devices
  under test; a filter patch editor; projects as SQLite files with stored results, overlays and a trash; CSV, PNG and
  PDF reports; LTspice and QSpice import; 37 calculators; a built-in manual; Windows installer, Linux .deb and tar.gz,
  macOS from source only.
- Project files (`src/*/*.csproj`, `web/package.json`, `Directory.Build.props`): .NET 10 (C#) in five assemblies,
  `Tonebench.App` (ASP.NET Core host, QuestPDF, Serilog, the web page embedded), `Tonebench.Data` (SQLite through
  Microsoft.Data.Sqlite and Dapper), `Tonebench.Device` (LibUsbDotNet for the QA40x; PortAudio for sound cards),
  `Tonebench.Dsp` (FftFlat, FftSharp, MathNet.Numerics), `Tonebench.Dsp.Benchmarks` (BenchmarkDotNet); tests in
  xUnit. The page is Vue 3 with TypeScript, built with Vite, charts drawn with uPlot, tested with Vitest. Languages
  by GitHub's count: C# 9.7 MB, TypeScript 5.7 MB, Vue 5.0 MB.
- `packaging/native/portaudio.md`: the PortAudio DLL is built by the project (PortAudio 19.8) with ASIO, because on
  their bench ASIO was the only host API that presented a card as one full-duplex device; WASAPI is used in exclusive
  mode only, WDM-KS refused a duplex open, DirectSound and MME resample.
- `README.md`, Running: one process (`Tonebench.App`) that serves the page to the browser; closing its console window
  is how it quits.

## The intensity-graded scope

- `web/src/scope/persistence.ts`, lines 1-21: the accumulation is across records, not within one: each record adds
  one to every pixel its trace passes through, so a pixel's value is how many of the recent records went through it;
  the dwell of the waveform inside one record is not measured (the wire carries only the minimum and maximum per
  column).
- Lines 26-65: persistence as a record count, Off, 8, 32, 128 or infinite, not a time, because records arrive at a
  rate set by the record length, the trigger and the device.
- Lines 76-88: the decay factor per record is $(1/255)^{1/N}$, so a pixel hit once has faded to one step of a
  256-level ramp after $N$ records; infinite persistence does not decay.
- Lines 147-171: zero hits is transparent; under the colour map the opacity rises linearly to full at 0.2 of the peak
  and the colour carries the rest; in the channel's colour the opacity is the square root of the intensity.
- Lines 176-183: the colour map starts at the palette's floor (no lift), the faint end being carried by the opacity.
- Lines 185-253: the buffer is a float array in CSS pixels of the plot (not device pixels, a quarter of the work on
  a high-resolution screen); a column's minimum-to-maximum span is added once per record, so a jittering edge reads as
  a wedge; the brightest cell is tracked and every intensity is read against it.
- Lines 255-325: X-Y figures are drawn as Bresenham lines clipped by Liang-Barsky, each cell counted once per segment;
  under infinite persistence the buffer is rescaled when its peak passes $10^6$, since only ratios are read.
- Lines 98-145: the newest trace is not drawn on top of the haze, which already shows it brightest.
- Lines 377-426 and 483-533: the buffer is cleared whenever a pixel stops meaning the same time and level (plot size,
  both axis windows), when the record's geometry changes (sample rate times record length, which a retune changes a
  moment after the axes), and when any capture setting changes (rate, length, pre-trigger, mode, trigger kind, source,
  slope, level, hysteresis, pulse widths, dropout, holdoff, averaging, channels); the generator is deliberately left
  out, so that sweeping a stimulus level while watching the haze keeps it.
- `web/src/composables/useOscilloscope.ts`, lines 25-31 and 325-335: a running scope is one long-poll request at a
  time, held until a new record is committed; the page fetches the newest record's slice for its window, so records
  committed between two fetches are not drawn and not accumulated.
- `src/Tonebench.Dsp/FractionalDelay.cs`, lines 1-45: averaged scope records are shifted onto the first record's
  fractional-sample grid by a Lanczos-windowed sinc (16 taps either side), because a uniform misalignment of up to half
  a sample attenuates a sinusoid by $\mathrm{sinc}(f\,\Delta t)$: 0.9 dB at a quarter of the sample rate.

## The filter definitions

- `src/Tonebench.Dsp/Biquad.cs`, lines 3-84: block kinds low-pass, high-pass, peaking, notch, graphic equaliser,
  response (a linear-phase FIR designed from a drawn magnitude), convolution (a measured impulse response from a WAV
  file), gain with an optional polarity flip, and delay.
- Lines 86-143: a block is stored as a specification (kind, frequency, Q, gain, order, bypass, settings), not as
  coefficients, so that it means the same filter at any sample rate.
- Lines 145-225: the graphic equaliser has one band per octave (ten bands from 31.25 Hz) or three per octave (31),
  gains to ±18 dB, and a Q derived from the spacing, $Q = \sqrt{2^b}/(2^b - 1)$ for bands $b$ octaves apart, so that
  neighbouring bands meet at their −3 dB points; a band at 0 dB is left out of the cascade, exactly.
- Lines 227-262: the response FIR is specified by points in rising frequency; outside them the nearest point is held;
  255 taps by default.
- Lines 264-354: the convolution block stores the file's path, the channel, a tap limit (16 to 8192, default 2048) and
  whether to normalise its loudest frequency to 0 dB; the taps are loaded at run time.
- Lines 371-434: the sections are the Audio EQ Cookbook's; low- and high-pass are Butterworth of any order, built from
  pole pairs with $Q_k = 1/(2\sin((2k+1)\pi/2n))$ and, for an odd order, a first-order section by the bilinear
  transform; corners are clamped at 0.45 of the sample rate.
- `src/Tonebench.Dsp/BiquadCascade.cs`, lines 1-15: direct-form II transposed, in double precision, state in a flat
  array.
- `src/Tonebench.Dsp/FirDesign.cs`, lines 12-54: the response FIR is designed by frequency sampling on a grid twice
  the kernel's length, inverted to a zero-phase impulse response, truncated to the kernel and windowed with a
  symmetric Hann; the tap count is odd (15 to 4095), so the delay is a whole number of samples; the wanted level is
  interpolated linearly in dB against log frequency.
- `src/Tonebench.Dsp/FilterStage.cs`, lines 1-20 and 63-85: every node takes a block and returns the same number of
  samples with no latency; a FIR is convolved by overlap-save with a transform size that follows the block; lines
  225-259: the delay is a ring buffer read at a fractional offset through a 32-tap Lanczos interpolator, rounded to
  whole samples below 16 samples of delay.
- `src/Tonebench.Dsp/FilterChain.cs`, lines 1-106, and `src/Tonebench.Dsp/FilterGraphProcessor.cs`, lines 1-26: a
  patch is a set of blocks and wires; a junction sums whatever arrives, so a split and a rejoin need no sum block;
  a patch is processed node by node in topological order a block at a time; a plain cascade of biquads takes the
  original cascade path unchanged.
- `README.md`, "Filters in the signal path": a patch can sit at six places, the generator (left, right), the
  pass-through from input back to output (left, right) and the analysis between the converter and the FFT (left,
  right); every measurement runner composes its own stimulus and switches the analysis chain off, so no stored
  measurement is filtered; named patches go to a library; the page designs and evaluates the same arithmetic in
  TypeScript, pinned to the C# by a fixture that the C# tests write and the page's tests check; a QA403 loopback read
  every Butterworth of order one to six within 0.0002 dB of its closed form at its corner.
- `src/Tonebench.App/Services/StimulusFilter.cs`, lines 1-40: a generator patch is applied without per-sample work in
  the output path: in closed form for tones and DC (each tone scaled by $|H|$ and turned by $\arg H$), by circular
  filtering of one period for every periodic stimulus (chirp, the switched waveforms, bursts, periodic noise), in
  pieces for an arbitrary waveform's table, and refused for continuous white and pink noise; the filter's loss is not
  normalised away, so the set level keeps meaning "before the filter".
