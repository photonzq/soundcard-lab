# Scripts of the sound-card measurement survey

Every script behind the figures, numbers and checks of `../Soundcard_measurement_apps_survey.md`. Run each from this
folder with the Anaconda interpreter (`python <script>`); figures go to `../figures/` as a 600 dpi PNG and a PDF with
editable text. All are current unless marked otherwise. The scripts of the framework plan are in
`../framework/scripts_archive/`.

## Figures and numbers

| Script | Purpose | Output |
|---|---|---|
| `flow_style.py` | Block-diagram helper with a layout checker (text fit, overlaps, lines through blocks). A copy of the helper of the Rigol OOS notes with roles for audio software and drivers. | Imported by `fig_windows_audio_paths.py`, `fig_soundcard_mca_chain.py`, `fig_software_stacks.py`, `fig_process_layouts.py`, `fig_image_paths.py`, `fig_wasm_designs.py`, `fig_engine_threads.py`, `fig_phase_ring.py` and `fig_tonebench_designs.py` |
| `fig_windows_audio_paths.py` | The six Windows audio interfaces and their paths to the hardware. | Figure 1, `windows_audio_paths` |
| `fig_program_matrix.py` | The five programs against audio interfaces and capabilities; also holds `draw_matrix()`, the dot-matrix drawing shared with the next script. | Figure 2, `program_matrix` |
| `fig_library_matrix.py` | Audio libraries against interfaces, operating systems, WASAPI gap reporting and licence type. | Figure 3, `library_matrix` |
| `fig_peak_sample_error.py` | Height error of the largest sample of a sampled Gaussian pulse against its width in samples, with the three-point parabola. | Figure 4, `peak_sample_error` |
| `mca_pulse_estimates.py` | Check runner for Eqs. 3–6: the closed forms of the largest-sample error against a direct phase average for Gaussian pulses, the parabola and logarithmic-parabola errors, the CR-RC⁴ case, and the pile-up fractions of Eq. 3. Prints value, reference, error and tolerance per check. | Printed |

### Section 12: a software MCA on a USB audio interface

| Script | Purpose | Output |
|---|---|---|
| `soundcard_mca_budget.py` | Eqs. 8–12: white density from a dynamic range, the trapezoid's noise behind a pole-zero correction (closed form and numerical integral over a measured noise shape, with an optional software low-pass), the line width in energy, pile-up and the drift a line tolerates; check runner plus the tables quoted in Sections 12.3, 12.5 and 12.8. | Printed |
| `decimation_ringing.py` | Worst flat-top error over the arrival phase for a step through each converter's decimation filter (built to the CS5381 and AK4621 datasheet specifications) and a trapezoid. | Table 8, printed |
| `fig_soundcard_mca_chain.py` | The chain with analog hardware, fixed digital hardware and software kept apart, and the verdict badge. | Figure 5, `soundcard_mca_chain` |
| `fig_mca_noise_and_rate.py` | The converter's share of a line's width against the rise time, and accepted against input count rate with Amptek's PX5 for comparison. | Figures 6 and 7, `converter_noise_share`, `mca_throughput` |
| `fig_gain_drift.py` | Gain temperature coefficients of converters, pulse processors and detector chains, with the Eq. 12 budgets. | Figure 8, `gain_drift` |
| `lockin_dynamic_range.py` | The noise and the dynamic range of the E2x2's two inputs in frequency bands, the noise density near 100 Hz, 1 kHz and 10 kHz, the range below the test level in the lock-in's noise bandwidths at 1 kHz, and an upper bound on the crosstalk from the playing output into the shorted inputs, from four spectra saved with the main page's Save CSV (kept outside the repository); run as `python lockin_dynamic_range.py <spectrum 1> <spectrum 2> <spectrum 3> <spectrum 4>`. | Tables 2 to 4 of `../lockin_performance.md` (printed) |
| `lockin_inst_and_maxgain.py` | The INST mode of input 2 at a low gain, looped and shorted (the noise and range in bands, the densities, with the floor between the mains lines for the loop, the lock-in's range, the loop's harmonics and mains lines, the bound on the output's crosstalk), and the three inputs at their highest gain (a 5 mVpp tone swept by hand under the peak hold, a moving maximum over ±1.2 kHz cropped to 1 to 90 kHz: the response, the volts per full-scale unit, the input-referred noise, and the dynamic range below a fixed test level of $-4$ dBFS in bands and in the lock-in's bandwidths, with the noise there in volts and the input that reaches the test level), from spectra saved with the main page's Save CSV (kept outside the repository); run as `python lockin_inst_and_maxgain.py inst <loop> <shorted>` or `python lockin_inst_and_maxgain.py maxgain <six spectra>`. | Tables 2 to 5 of `../lockin_performance.md` |
| `fig_lockin_maxgain.py` | The response and the input-referred noise of the three inputs at their highest gain, by `lockin_inst_and_maxgain.py`'s method. | Figure 5 of `../lockin_performance.md`, `lockin_maxgain_response_noise` (PDF in the git-ignored `../framework/research_records/lockin_benchmarks/local/`) |
| `lockin_note_edits/` | One-off edits of `../lockin_performance.md` for the INST mode and the highest gain (`edit_inst_maxgain.py`, then `fixups_1.py` to `fixups_3.py`), and `record_inst_maxgain.py`, their commit with plan Subsection 183.6 and these rows; then the dynamic range at the highest gain (`edit_maxgain_range.py`, `fixups_4.py`, `fixups_5.py`), taken below a fixed $-4$ dBFS with the input that reaches it (`fixups_6.py` to `fixups_8.py`). Historical. | Note edited |
| `remap_detector_refs.py` | One-off edit that gave the detector references their own keys (DT1...). Historical. | Note edited |
| `fix_new_reference_titles.py` | One-off edit that put the Crossref and arXiv titles into five new references. Historical. | Note edited |

### Section 13: choosing a software stack

| Script | Purpose | Output |
|---|---|---|
| `python_dsp_benchmark.py` | Short benchmark (a few seconds, no audio device) of the analyser's operations in NumPy, SciPy and numba at 192 kHz: FFT, Welch, lock-in, single-frequency DFT, trapezoid in three forms (with a check that they agree), trigger. Prints the load as a share of one core. | Table 9; `../research_records/python_dsp_benchmark_output.txt` |
| `fig_python_dsp_load.py` | The loads of three benchmark runs on a logarithmic axis, with one core fully busy marked. | Figure 9, `python_dsp_load` |
| `fig_software_stacks.py` | One flow diagram per stack (Python with a native capture module, C++ with Qt, C# on .NET, engine with a web interface, everything in a browser), coloured by language or layer, with a verdict badge; uses `flow_style.py` and its layout check. | Figures 10–14, `stack_*` |
| `latency_ipc_benchmark.py` | Short benchmark (about 20 s, no audio device) of worst-case pauses: a Python stream worker on 10 ms blocks with its garbage-collector passes, a full collection with a large heap, thread wake-up and `time.sleep`, hand-over of audio blocks between processes through shared memory and a pipe, round trips through a pipe, localhost TCP and ZeroMQ, and PyQtGraph drawing on PySide6 offscreen. Prints medians, percentiles and maxima. | Table 11; `../research_records/latency_ipc_benchmark_output.txt` |
| `latency_budget.py` | Eq. 22 for three displays (Welch spectrum, lock-in, pulse into the MCA histogram), with a check runner for the lock-in filter's group delay against the analog prototype; computes the 1 % settling time. | Table 12, Figure 15, `latency_budget` |
| `fig_process_layouts.py` | One flow diagram per process layout around a native engine, the layout with two interfaces (window and web gateway) and the layout with one web interface, with a dashed frame per operating-system process and a verdict badge; uses `flow_style.py`. | Figures 16–21, `layout_*` |
| `web_gateway_benchmark.py` | Short benchmark (about 10 s) of a Python web gateway: encoding a result snapshot as raw bytes, MessagePack, orjson and JSON, and the one-way latency of binary and JSON WebSocket frames between two processes (aiohttp). | Table 15; `../research_records/web_gateway_benchmark_output.txt` |
| `browser_draw_benchmark.py` | Local test (127.0.0.1 only, about 12 s): a Python aiohttp server sends spectra, a histogram and a reduced trace as binary WebSocket frames at 30 Hz to a test page, which decodes and draws them on a Canvas 2D and reports its times; to be run by opening the printed address in a visible window of one's own browser; not yet run for the note. | Writes `../research_records/browser_draw_benchmark_output.txt` |
| `image_display_benchmark.py` | Short benchmark (about 15 s) of the Python side of spectrograms and colour-graded displays: spectrogram rows, density accumulation with `numpy.bincount`, persistence decay, CPU colour mapping, zlib compression of snapshots, and PyQtGraph ImageItem drawing offscreen. | Table 17; `../research_records/image_display_benchmark_output.txt` |
| `fig_image_paths.py` | One flow diagram per way of bringing spectrograms and colour-graded displays to a web page (shader in the page, colouring in the service, accumulation in the page), with verdict badges; uses `flow_style.py`. | Figures 22–24, `image_path_*` |
| `fig_image_data_rates.py` | Eqs. 24 and 25 with a check runner: data rates of spectrogram rows and density snapshots against nominal Ethernet line rates. | Figure 25, `image_data_rates` |
| `wasm_kernel_benchmark.py` | Short benchmark (a few seconds): writes a 207-byte WebAssembly module by hand (binary format, per-sample pole-zero trapezoid), runs it and the same loop in JavaScript under Node.js, and compares with numba and NumPy; checks that all outputs agree. Generated files go to `wasm_kernel/`. | Table 18; `../research_records/wasm_kernel_benchmark_output.txt` |
| `wasm_kernel/trapezoid.wasm`, `wasm_kernel/runner.js` | Generated by `wasm_kernel_benchmark.py`: the hand-assembled module and its Node.js runner. | Used by the benchmark |
| `fig_wasm_kernel_speed.py` | The four kernel timings of Table 18, two runs. | Figure 26, `wasm_kernel_speed` |
| `fig_wasm_designs.py` | One flow diagram per position of WebAssembly (processing core in the page: rejected; small jobs in the page: chosen; plug-ins in the engine: set aside), with verdict badges; uses `flow_style.py`. | Figures 27–29, `wasm_*` |
| `fig_tonebench_intensity.py` | The Tonebench analysis's illustration of an intensity-graded scope: a synthetic sine with a glitch once in 40 records, drawn as the newest record and as 128 records accumulated by Tonebench's rule (`../tonebench_analysis.md`, Eqs. 1–3). | `../tonebench_analysis.md` Figure 1, `tonebench_intensity_demo` |
| `fig_tonebench_designs.py` | One flow diagram per place of an intensity-graded scope (in the page: limited; in the engine: suggested) and the filter places of Tonebench and of our program, with the filter on each generator source as built; uses `flow_style.py`. | `../tonebench_analysis.md` Figures 2–5, `intensity_in_*`, `filters_*` |
| `edit_filters_ours_built.py` | Changed `fig_tonebench_designs.py` so that the diagram of our filter places shows the filter on each generator source as built (periodic sources exact, sweeps and noise streaming) instead of a suggested stimulus filter beside a direct path. | Historical |
| `page_decoding_benchmark.js` | Short benchmark in Node.js (`node page_decoding_benchmark.js`): the small page-side jobs in plain JavaScript (typed-array view, `DataView`, 24-bit unpacking, `DecompressionStream`, `JSON.parse`, min-max reduction, CPU colour mapping), with a check of the typed-array alignment rule. | Table 19; `../research_records/page_decoding_benchmark_output.txt` |
| `fig_engine_language_matrix.py` | C++, C# and Rust for the native engine against real-time behaviour, audio access and the parts around them; uses `draw_matrix()` of `fig_program_matrix.py`. | Figure 30, `engine_language_matrix` |
| `fig_engine_threads.py` | The engine's threads (capture, processing, results store, server tasks) and the kind of hand-over between each pair; uses `flow_style.py`. | Figure 31, `engine_threads` |
| `fig_phase_ring.py` | The ring buffer that keeps every sample's 64-bit index from the device packet to the lock-in, with lossless readers and a lossy tap; uses `flow_style.py`. | Figure 32, `phase_ring` |
| `phase_tracking_checks.py` | Check runner (a few seconds, numba): counter wrap times, integer-oscillator frequency bounds (Eq. 29), and the phase error over one hour of float32 and float64 accumulators, a 32-bit integer oscillator and float64 evaluation from the sample index, against an exact 64-bit integer oscillator. | Table 22, Figure 33, `phase_error_growth`; `../research_records/phase_tracking_checks_output.txt` |
| `phase_overhead_benchmark.py` | Short benchmark (numba, standing in for C): per-sample cost of the lock-in mixing core with five ways of forming the reference phase (none, float64 accumulator, 64-bit integer oscillator, float64 from the index, oscillator with a 4096-entry table), with agreement checks. | Table 23; `../research_records/phase_overhead_benchmark_output.txt` |
| `fig_phase_overhead.py` | The per-sample times of Table 23, two runs. | Figure 34, `phase_overhead` |
| `table_precision_checks.py` | Check runner (a few seconds): spur level and lock-in bias of cosine tables (4096 truncated, rounded, linearly interpolated; 65 536 rounded) driven by a 64-bit oscillator, for 200 reference frequencies, against exact sine and cosine; numba timing of each mixing core. | Table 24, Figure 35, `table_spurs`; `../research_records/table_precision_checks_output.txt` |
| `research_helpers/software_stack/find_passages.py` | Prints the passages of saved pages (HTML, or base64 source from googlesource) around given phrases; used to read the specifications, Chromium source and licence pages in `../sources/software_stack/`. | Printed |

## Checks of the note

Each check takes the path of the note it checks, so the same scripts also check `../framework/framework_plan.md`.

| Script | Purpose |
|---|---|
| `check_note_structure.py` | References cited and defined both ways; figures, tables and equation tags in reading order; figure files present. |
| `check_previewer_rules.py` | Inline math against the strictest Markdown previewer rules. Copy of the checker in the TIA notes. |
| `check_math_extract.py` | Extracts all math spans to JSON and converts them with latex2mathml. Copy of the checker in the TIA notes. |
| `katex_check.js` | Renders the extracted spans with KaTeX (`node katex_check.js <katex.min.js> <spans.json>`). Copy of the checker in the TIA notes. |

## Research records

| Script | Purpose |
|---|---|
| `save_research_record.py` | Saves a research report as `../research_records/<program>_findings.md` and rewrites the temporary local paths in it to the copies kept in `../sources/` and `research_helpers/`. |
| `research_helpers/<topic>/` | The helper scripts the research used, one folder per topic (arta, daqarta, others, rew, stack, theremino, va; for Section 12 interfaces, gain_stability, detectors; for Section 13 software_stack): HTML-to-text conversion, PDF page rendering at 160 dpi, page location, forum-post extraction and page fetching. Historical: they were run once to read the sources. The download folders they name are now `../sources/<topic>/` (`stack/fetch.sh` and `stack/locate.sh` take the folder from the `BASE` variable). |
| `fig_rew_clock_drift.py` | rew_findings.md, Section D.5: the numbers of Eqs. 1 to 4 (the delay a clock difference puts on a log sweep, the two estimates, a high-pass's bias, a lost buffer's apparent ppm) and Figure 1, `../figures/rew_clock_drift.png`; the PDF goes to a folder given as argument, not kept in git. |
| `research_helpers/rew/d5_clock_mechanism.md` | The text added to rew_findings.md, Section D.5. Historical. |
| `research_helpers/rew/insert_d5_clock.py` | Added that text, the sources S28 to S31, an unknown in Section H and these rows. Historical. |
| `research_helpers/rew/commit_d5_clock.py` | Committed them through a temporary index. Historical. |

The ROGA pages were fetched with plain `curl` commands and converted with `research_helpers/va/html2text.py`; no
separate script was written for them.

The Tonebench repository (`../tonebench_analysis.md`) was read through GitHub's public interface with plain `curl` commands into a temporary folder; nothing of it was built or run, and no copy of its code is kept here (it states no licence).
