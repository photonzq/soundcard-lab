# Optional engine diagnostics

From the configured `engine/` folder, build an individual target or the complete diagnostics group.

```powershell
cmake --build --preset msvc-release --target dsp_checks sysfx_tool
cmake --build --preset msvc-release --target diagnostics
```

| Target | Purpose |
|---|---|
| `core_checks` | Checks ring buffers, ingest, generator and engine utilities with synthetic signals |
| `command_checks` | Checks the command protocol and render-time generator changes, and the harmonic commands 97 (its slot and refusals) and 82 (its refusals) |
| `dsp_checks` | Checks spectrum, triggering, frequency response, lock-in calculations and the harmonic demodulator (known harmonics, its noise floor, the stepped sine's rows) |
| `fra_periodic_checks` | Checks the impulse method's periodic stimuli (framework_plan.md, Section 40): the level set as the peak or the rms against what is played, the averaged circular deconvolution on a known device without noise, and the noise it leaves against Eq. (127), with the comparison of Table 80 (the whole record at once, a synchronized sweep) printed as table lines; its output is kept in `data/fra_periodic_checks_output.txt` for Figure 109 |
| `fra_snr_checks` | Checks the FRA's signal-to-noise ratio (framework_plan.md, Section 45): each method's noise estimate (the stepped sine's segments with one and two inputs, the periodic excitations' alternating sum, the sweep's noise after the impulse from a longer record, and the rejected design without it) against the error that Gaussian white noise of known level leaves on the response, over many trials with fixed seeds; Table 89 of the plan |
| `simd_checks` | Checks the vector kernels against the plain loops (the persistence picture's bytes with SSE2, AVX and NEON where the processor has them; the lock-in's rotating oscillator against the exact one); `--time` times them and the lock-in bank (performance_review.md, The engine on weak computers) |
| `meters_checks` | Checks the meter bank: weighting filters, levels, time weighting, Leq, holds and breaks, and the harmonic readings |
| `pass_checks` | Checks the pass-through and the control outputs: a software loopback in memory (the offset, the exact copy, gaps, breaks, a late capture, a latency set or refused, a drifting clock), the hand-over of the input, the control values |
| `asio_core_checks` | Checks the ASIO stream's work at each buffer switch (`asio_core.h`) with a simulated driver in a thread of its own: every sample type the stream converts, both ways, against the codes it wrote and the frames the output published; the times of Eq. (446) and the play positions in the block records; a jump of the position over missed periods, a burst of callbacks 3 us apart, a late callback, a change of the latencies, a position back and a restart; the output halves made silent when no output is attached. No SDK and no device needed |
| `platform_checks` | Checks the platform layer: the names' prefix, the clocks, whether a process runs, UTF-8 and wide strings, the shared memory (create, open, a name that exists refused, the name removed at close); on Linux also the directory's kind of mapping, the removal of stale objects and the stop signals |
| `capture_records_probe.py` | On Windows and Linux: starts the engine in a mode (default exclusive, event-driven, 10 ms) and prints the input's first block records with the position advance and the elapsed time from record to record: how the time rule saw them. Python; nothing is played |
| `filter_feed_tool` | Runs the engine's ingest with its input filter on packets from a script and an input file, and writes the filtered ring and its block records, for `input_filter_check.py` |
| `floor_flicker_tool` | Runs tones from the engine's generator through its spectrum frame by frame with every window, against the model of a window's step at the frame's ends; the generator's purity; unrecorded and recorded faults in the samples; sampling jitter (`notes/framework/framework_plan.md`, Section 63). Argument: an output folder for its CSV files |
| `layout_dump` | Prints the compiled shared-memory layouts for client checks |
| `device_lister` | Lists WASAPI endpoints and probes their supported formats and buffers |
| `sysfx_tool` | Inspects and changes audio enhancements when explicitly requested |
| `fft_demo` | Acquires samples and computes a Welch spectrum |
| `loopback_probe` | Measures offset and stepped response between render and capture endpoints |
| `asio_stream_check` | With `ENGINE_WITH_ASIO` only: runs the ASIO stream (`asio_stream.h`) on a driver for a few seconds with buffers for every channel, feeding rings in memory, and reports the callbacks and their work against the half, the frames in both rings, the jumps, the driver's messages and the spread of the time stamps; `--driver`, `--rate`, `--size`, `--seconds`. The outputs are silent unless `--noise DBFS` plays white noise on them, and then it measures the delay from each output to each input |

Executables are written beside the engine on Windows. The `linux-tsan` preset can build the portable checks.
Run `input_filter_check.py <path to filter_feed_tool.exe>` to compare the engine's input filter with SciPy (19
checks: pass-through, the audio band before and after a gap, the steady-state start, the Gaussian FIR, a parallel
group, the breaks). Run `welch_reference_check.py` on a local recording from `fft_demo --out DIR --raw` to compare its spectrum with
SciPy's. `gen_filter_coefficients.py` prints the filters of the generator filter's checks in `dsp_checks` (a
Butterworth high-pass, a peaking section, a 255-tap FIR, a parallel group, a shelf and an inverting section for DC),
designed with SciPy, as the C++ arrays pasted there. Keep diagnostic outputs in a local folder.
