# Scripts of the framework plan

Every script behind the figures, numbers and test records of `../framework_plan.md`. Run each from this folder with
the Anaconda interpreter (`python <script>`); figures go to `../figures/` as a 600 dpi PNG and a PDF with editable
text, and records to `../research_records/`.

| Script | Purpose | Output |
|---|---|---|
| `flow_style.py` | Block-diagram helper with a layout checker (text fit, overlaps, lines through blocks); a copy of the one in `../../scripts_archive/`. | Imported by `fig_framework.py` |
| `fig_framework.py` | The plan's diagrams: data path, capture loop, shared-memory layout, the two recording formats, control path, order of work, the two ways to obtain the reference and the output path, with verdict badges and the layout check. | Figures 1–7 and 11–13, `framework_*` |
| `framework_numbers.py` | Check runner (instant): the raw data rate and hours per terabyte (Eq. 1), the ring memory for 2, 10 and 60 s (Eq. 2), the duration a plain WAV file can hold (Eq. 9), and the exactness of all 24-bit codes after scaling to 32-bit float. | Printed; `../research_records/framework_numbers_output.txt` |
| `position_diagnostics.py` | Reads the block log of an FFT-demo run (`fft_demo --out DIR --blocks`): position residuals of Eq. (10), repeats dropped, positions corrected, sessions, and the engine index minus the clock. | Printed; with `--json`, a summary file |
| `archive_first_build.py` | Copies the outputs of the first demo runs into `../research_records/first_build/` without the raw frames and without the endpoint identifier, runs `engine_diagnostics/welch_reference_check.py` on each run and `position_diagnostics.py` on the copies, and saves both outputs. | `../research_records/first_build/` |
| `fig_latency_options.py` | Capture latency (Eq. 11) and slack of the ways of capturing in Table 22, on a logarithmic axis. | Figure 10, `framework_latency_options` |
| `fig_first_build.py` | The position residuals in exclusive event- and timer-driven mode, and the averaged spectra of the four ways of capturing, from the archived records. | Figures 8 and 9, `framework_position_residuals`, `framework_first_spectra` |
| `archive_output_tests.py` | Copies the outputs of loopback-probe runs into `../research_records/output_tests/`, with local paths replaced by the run's name, and tables the main numbers of every run (modes, queue requested and measured, input packets, latency outside the time stamps, change of the offset, underruns, stale packets dropped). | `../research_records/output_tests/`, with `runs.json` and `runs.csv` |
| `fig_output_tests.py` | The output queue requested and measured, the correlation curves of a run without and with a render stall, and the run with stale buffers against the clock of the time stamps, from the archived records. | Figures 14 to 16, `framework_output_queue`, `framework_correlation_shapes`, `framework_stale_buffers` |
| `lockin_numbers.py` | Check runner for the lock-in design: noise bandwidths and settling of one to four poles, attenuation of the 2f term, the quadrature noise of a simulated demodulator, PLL coefficients with a simulated pull-in and jitter, the output-rate rule, common-mode rejection of a difference input. | Printed; `../research_records/lockin_numbers_output.txt` |
| `fig_lockin.py` | The demodulator bank, the PLL and the rejected direct correlation (flow diagrams with the layout check), and the step response and 2f attenuation of the filters. | The figures of Section 22, `framework_lockin_*` |
| `fig_meters.py` | The meters in the engine (chosen), in the gateway (limited) and as the figures of the trace (rejected), flow diagrams with the layout check; the A and C weighting filters, designed as the engine designs them, against the analytic curves at 44.1, 48 and 96 kHz, with the deviations printed. | The figures of Section 23, `framework_meters_*` |
| `feedback_delta_numbers.py` | Numbers of Section 24 (instant): the loop delay of Eq. (41) on the measured rows of Table 27 with the bank in the processing or the capture thread, the crossover of Eq. (42), the filter example's delay and $2f_r$ attenuation, the part of the offset outside the time stamps (Eq. 43), the phase errors of an offset error (Eqs. 44 and 45) and the walk between two clocks (Eq. 46). | Printed; `../research_records/feedback_delta_numbers_output.txt` |
| `fig_feedback_delta.py` | The loop delay of Eq. (41) (bars), and one flow diagram for each design of Section 24: the fast demodulator in the capture thread with the controller in the render thread (chosen), the fast demodulator only displayed (limited), the controller in the gateway (rejected), one duplex callback (open); the offset by correlation of the two rings (chosen), from an FRA sweep (limited), by the phase slope (limited) and from the time stamps (rejected); with the layout check. | Figures 38 to 46, `framework_feedback_*`, `framework_delta_*` |
| `delta_repeat_diagnostic.py` | Six offset measurements in one engine session through the room (plays six noise bursts), printing the offset, the peak ratio and where the next peak lies: the data behind the 2 ms guard of Section 24.5. | Printed |
| `distortion_floor.py` | Check runner (a few seconds): the highest sidelobe of the rectangular, Hann, 4- and 7-term Blackman–Harris and SciPy flat-top windows; the quantisation floor of ideal 16- and 24-bit converters (Eq. 20); the bin offset of a 100 ppm clock difference (Eq. 23); the THD+N floor of the FFT estimator against the tone's distance from a bin centre; the floors set by 32-bit float samples and a 32-bit float transform; Daqarta's published digital floors against the white-noise model of Eq. (24); a 997 Hz tone on a record of $f_s$ frames with the 64-bit phase increment; the A-weighting with its published pole frequencies and its noise bandwidth; and the SMPTE intermodulation of a known nonlinearity against its analytic sidebands. | Printed; `../research_records/distortion_floor_output.txt` and `distortion_floor_curves.csv` (Table 32) |
| `fig_parity_distortion.py` | The feature matrix of 16 established programs against this program (data from `parity_data.py`), the proposed tracks of work, one flow diagram for each distortion-measurement design (bin-centred tones, windowed FFT, sine fit, software notch, sweep, stepped sine, loopback beside and loopback subtracted) with verdict badges and the layout check, the leakage floor from `distortion_floor_curves.csv`, and the tones and products of three intermodulation methods through a test nonlinearity. | Figures 17 to 28, `framework_feature_parity`, `framework_tracks`, `framework_distortion_*`, `framework_leakage_floor`, `framework_imd_methods` |
| `parity_data.py` | The marks of the feature matrix: 59 features, 16 programs and this program's state, with the research record behind each group of programs; run alone it prints the counts quoted in Section 20. | Imported by `fig_parity_distortion.py`; printed |
| `research_helpers/distortion/` | Helpers of the research on distortion standards: PDF page rendering and text location, HTML to text, and the arithmetic checks behind `../research_records/distortion_standards_findings.md`. | Used during the research |
| `recording_numbers.py` | Check runner (instant) for `../recording.md`: data rates and the plain-WAV limit for four stream sizes (Eqs. 1 and 2), the ring the engine allocates (Eq. 3), how far a reader may fall behind (Eq. 4) and the memory of a queue in RAM (Eq. 5). | Printed; `../research_records/recording_numbers_output.txt` |
| `fig_recording.py` | One flow diagram for each way of recording in `../recording.md` (a recorder thread in the engine or in the gateway, a recorder process of its own, a client that holds the ring, the page, rebuilding the output) with verdict badges and the layout check, and the stall budget of a recorder. | Figures 1 to 7 of `../recording.md`, `recording_*` |
| `fig_frontend_tests.py` | The gain from the output to the input measured by the stepped-sine loopback probe in exclusive mode, in shared mode earlier and in shared mode during the front end's tests, with the gains per step and their differences. | Figure 3 of `../frontend_tests.md`, `frontend_probe_gain`; `../research_records/frontend_tests/probe_gain_comparison.txt` |
| [`engine_diagnostics/`](engine_diagnostics/README.md) | Optional native checks, endpoint tools, demo and probe. | Built on demand |
| [`fra/`](fra/README.md) | FRA checks and swept-sine troubleshooting. | Local test output |

The note checkers (`check_note_structure.py`, `check_previewer_rules.py`, `check_math_extract.py`, `katex_check.js`)
are in `../../scripts_archive/` and take the note's path, so they also check `../framework_plan.md`.

The runs behind `../research_records/first_build/` were made with the engine's debug build:
`fft_demo --exclusive --event`, `--exclusive --timer --buffer-ms 200`, `--shared --event`, `--shared --timer`, and
`--test 1000:0.25,3000:0.01 --test-noise 1e-5 --test-faults`, each with `--seconds 10 --out DIR --blocks --raw`.

The runs behind `../research_records/output_tests/` were made with `loopback_probe` of the engine's debug build, on
the built-in loudspeakers and microphone, each with `--out DIR` and otherwise the default programme (noise 2 s,
24 steps from 100 Hz to 16 kHz at -20 dBFS, noise 2 s, level limit -6 dBFS). The options per run:
`excl_timer_q100` none (queue 100 ms); `excl_timer_q50` `--queue-ms 50`; `excl_timer_q20` and the runs whose names
begin with `excl_timer_q20_` `--queue-ms 20`; `excl_timer_2ms_q20` `--period-ms 2 --queue-ms 20`; `excl_event`
`--event`; `shared_timer` `--render-shared --capture-shared`; `excl_timer_stall` and `excl_timer_stall_2`
`--render-stall-at 6 --render-stall-ms 400`. The run `excl_timer_q20_stale_buffer` was made before the time rule
existed, `excl_timer_q20` and the two `rule1` runs with its first form (a new session at each stale buffer), and the
`rule2` and `interfere` runs with the final form; during `excl_timer_q20_interfere_lister` the device lister ran
repeatedly, and during `excl_timer_q20_interfere_open` the FFT demo tried again and again to open the microphone.

## Edits and debugging of the front end (`frontend_edits/`)

One-off scripts of the front-end work (the gateway, the pages, their checks and `../../frontend/README.md`, with the
interface note). Each edit script replaces exact pieces of text and refuses to write if a piece does not occur exactly
once, so each one applies only to the files as they were before it ran. They are kept as the record of those edits;
the files in the repository are the current state. Run them from the repository root; most take the file or folder
to edit as their argument.

| Script | What it did | Status |
|---|---|---|
| `copy_scratch_scripts.py` | Copied the scripts below into this folder from the working folder, with absolute paths made relative. | Current |
| `edit_layout.py` | `frontend/scm_client/layout.py`: layout version 4, the results mapping's structures, command codes 30 to 43. | Historical |
| `edit_processing.py` | `frontend/scm_client/processing.py`: the 7-term Blackman-Harris window, the hop rule, the spectrum's overlap. | Historical |
| `edit_index.py` | `frontend/web/index.html`: the trigger types' fields, the measurements panel and the signal-sources panel. | Historical |
| `edit_app.py` | `frontend/web/app.js`: the trigger types, the sources and the measurement tables wired to the gateway. | Historical |
| `edit_91.py` | `index.html` and `app.js`: Section 9.1 of the interface note (fields only where they apply, one button per state change, folded boxes remembered). | Historical |
| `edit_gateway_single.py` | `frontend/gateway.py`: Single in free-running mode takes the first trace, then stops the scope. | Historical |
| `edit_gateway_stale.py` | `frontend/gateway.py`: results published before a command that changed the settings are dropped. | Historical |
| `edit_pagecheck2.py`, `edit_pagecheck3.py` | `frontend/checks/page_logic_check.js`: the stand-in reads data-* attributes and attribute selectors; the generator trigger's fields. | Historical |
| `edit_results_check.py` | `frontend/checks/engine_results_check.py`: the `--silent` mode. | Historical |
| `edit_interfaces3.py` | `../interfaces.md`: command codes 30 to 43, the sources, the gateway's new messages and the measurements (Sections 1, 3, 5, 6, 8, 18). | Historical |
| `edit_readme3.py` | `frontend/README.md`: the engine's results, the measurements, the sources, the trigger types and the checks. | Historical |
| `edit_crossing.py` | `frontend/scm_client/measure.py`: `crossing_frequency` in array operations, after comparing it with the loop on 300 test signals (largest relative difference 0). | Historical |
| `edit_appjs_plot.py` | `frontend/web/app.js`: the shared drawing moved to `plot.js`. | Historical |
| `edit_sender.py` | `frontend/gateway.py`: a send queue and a writer task per page (`PageSender`). | Historical |
| `edit_interfaces_generator.py` | `../interfaces.md`: the generator page (Sections 1, 8, 8.1, 9, 15.4, reference U10) and the sending rule. | Historical |
| `edit_readme_generator.py` | `frontend/README.md`: the generator page, the output monitor, `plot.js`, the sending rule and the new checks. | Historical |
| `debug_gateway.py`, `debug_hold.py` | Started the engine and the gateway to find why the readout never showed a held average (the cause: results published before the settings command; fixed by `edit_gateway_stale.py`). | Historical |
| `render_record_panel.py` | Rendered the Record panel alone in a headless Edge (fresh profile) against a stand-in gateway that sends one state with running and finished recordings, to look at its layout in the 320 px sidebar. Arguments: the repository root and the PNG to write. | Current |
| `edit_docs_record.py` | `../interfaces.md` (Sections 1, 8, 15.5) and `frontend/README.md`: the Record panel and the gateway's side of the recorder. Argument: the repository root. | Historical |
| `render_files_page.py` | Rendered the Files page in a headless Edge (fresh profile) against the gateway's file routes, with a gateway object whose loop is not started, a stand-in recording and two snapshots of a synthetic sine in a temporary folder. Arguments: the repository root and the PNG to write. | Current |
| `edit_docs_files.py` | `../interfaces.md` (Sections 1, 8, 8.2, 15.5, references L1 and L2) and `frontend/README.md`: the Files page, the data folder, snapshots and the CSV downloads. Argument: the repository root. | Historical |
| `vsbuild.cmd` | Runs a command inside the Visual Studio x64 developer environment, from the `engine` folder (used for the engine's builds). | Current |
| `edit_interfaces_meters.py` | `../interfaces.md`: the meters (Section 19, the `meters` rows of Section 8, the result kind of Section 10, the ownership paragraph of Section 1). | Historical |
| `edit_plan_meters.py` | `../framework_plan.md`: Section 23, the meters, and the parity status of Section 20 (counts, Figure 17's caption, two rows of Table 29, the next major item). | Historical |
| `edit_readme_meters.py` | `frontend/README.md`: the Meters page and its two checks. | Historical |
| `edit_meters_header.py` | `frontend/web/meters.html`: the shared header (page links, indicators, `header.js`). The page's later layout fixes (a column layout, panels of their own height) and the short panel titles in `meters.js` were made by short snippets run once, not kept. | Historical |
| `edit_pages_header_meters.py` | `frontend/checks/pages_header_check.py`: `/meters` among the pages. | Historical |
| `edit_meters_check.py` | `frontend/checks/meters_page_check.js`: the channel chosen before adding the peak and crest panels, and a Leq value away from a rounding edge. | Historical |
| `edit_meters_trend.py` | `frontend/web/meters.html` and `meters.js`: the trend plot at the bottom of the Meters page (traces against time, two axes, an hour kept, CSV) and a panel's Add to trend button. | Historical |
| `edit_meters_check_trend.py` | `frontend/checks/meters_page_check.js`: a stand-in clock, animation frames and canvas size, and the checks of the trend plot. | Historical |
| `edit_docs_trend.py` | `../interfaces.md` (Section 19.4), `../framework_plan.md` (Section 23, Figure 37, Tables 41 and 42) and `frontend/README.md`: the trend plot. | Historical |
| `edit_docs_meters_save.py` | `../interfaces.md` (Section 19.4) and `frontend/README.md`: the Meters toolbar's Snapshot button and Save CSV link. The toolbar markup itself, its checks and the stand-in's camel-case data attributes were short snippets run once. | Historical |
| `edit_plan_calibrator_math.py` | `../framework_plan.md`, Section 23: the calibrator's level as one inline-math span on one line (a backslash at a line end had split it). | Historical |
| `edit_meters_render_diag.py` | `frontend/checks/meters_page_render_check.py`: the browser must show the Meters page before Default panels is pressed, and the click's or its handler's exception text is reported. | Historical |
| `edit_meters_render_wait.py` | `frontend/checks/meters_page_render_check.py`: the browser goes to /meters only once the gateway's web server answers there (it prints its address before it listens). | Historical |
| `patch_cursors.py` | `frontend/web/app.js`: the cursor readouts of the scope, spectrum and spectrogram in fixed-width boxes, frequencies always in hertz, fields separated by commas. Argument: the file. The page's other fixed-width readouts, the stand-in DOMs of the page checks and the trigger fields were short snippets run once, not kept. | Historical |
| `patch_generator_fw.py` | `frontend/web/generator.js`: clipped samples, missed and averaged frames in boxes; the preview's automatic axis in nice steps with hysteresis. Argument: the file. | Historical |
| `patch_lockin_fw.py` | `frontend/web/lockin.js`: the readout table in fixed formats (scientific notation for R, X, Y), the PLL, fast-demodulator and controller lines in boxes, automatic strip, X-Y and phasor ranges with hysteresis. Argument: the file. | Historical |
| `patch_cssvar_cache.py` | `frontend/web/plot.js` and `lockin.js`: the theme colours read once each instead of on every use. Arguments: the files. | Historical |
| `patch_lockin_ring.py` | `frontend/web/lockin.js`: the plots' history as a ring buffer of typed arrays, with a binary search for the first frame of the span. Argument: the file. | Historical |
| `patch_dirty_plots.py` | `frontend/web/app.js` and `lockin.js`: each plot drawn only when its data or view changed. Argument: the web folder. | Historical |
| `fix_history_cut.py` | `frontend/checks/lockin_history_check.js`: the lines that cut the page's history code from its source. Argument: the file. | Historical |
| `edit_docs_page_performance.py` | This index, `../interfaces.md` (Sections 9 and 16) and `frontend/README.md`: the page optimisations and the lock-in history check. Argument: the repository root. | Historical |
| `patch_engine_stats.py` | `engine/src/command_ring.h`, `lockin.h`, `lockin.cpp`: the statistics window of every demodulator and a new start of the statistics (command 65, `lockin_set_stats`). The handler in `apps/engine_main.cpp` was a short snippet run once, not kept. Argument: the repository root. | Historical |
| `patch_dsp_stats.py` | `engine_diagnostics/dsp_checks.cpp`: `check_lockin_stats` (window widened and narrowed, reset, filters not restarted). Argument: the file. | Historical |
| `patch_gateway_stats.py` | `frontend/gateway.py` and `scm_client/lockin.py`: one statistics window for all demodulators and the `stats` action. Argument: the frontend folder. | Historical |
| `patch_page_stats.py` | `frontend/web/lockin.html` and `lockin.js`: the engine's statistics in the strip-chart panel with the time span and Clear in its header; the table's statistics columns and the demodulator's window removed. Argument: the web folder. | Historical |
| `edit_docs_lockin_stats.py` | `../interfaces.md` (Sections 8, 16.4 and 16.5): command 65, the `stats` action and the page's statistics. Argument: the repository root. | Historical |
| `patch_thresholds_room.py`, `patch_thresholds_room2.py` | `frontend/gateway.py` and three live checks: thresholds lowered for a noisy room by the user's decision (offset acceptance ratio 2.0, delay beyond the time stamps from -5 ms, PLL lock limit 0.5 rad and frequency within 0.5 Hz, tone rises 12 dB and falls 10 dB). Argument: the frontend folder. | Historical |
| `edit_plan_feedback_hw.py` | `../framework_plan.md`, Section 24.2: the controller run on the hardware through the room. Argument: the repository root. | Historical |
| `edit_readme_feedback_check.py` | `frontend/README.md`: the feedback check on hardware. Argument: the repository root. | Historical |
| `patch_engine_counters_reset.py` | `engine/src/command_ring.h`, `ingest.h`/`.cpp`, `output.h`/`.cpp`, `apps/engine_main.cpp` and `engine_diagnostics/core_checks.cpp`: the streams' counters reset (command 66), applied by each stream's own thread through a request and an acknowledgement, with its checks. Argument: the repository root. | Historical |
| `patch_counters_reset_frontend.py` | `frontend/gateway.py`, `scm_client/layout.py` and the pages: the `counters` message and the Reset counters buttons (Engine panel, generator's output box), the clip badge's tooltip. The generator page's click handler was a short snippet run once, not kept. Argument: the frontend folder. | Historical |
| `patch_counters_checks.py` | `frontend/checks/page_logic_check.js` and `generator_page_check.js`: the two Reset counters buttons. Argument: the checks folder. | Historical |
| `edit_docs_counters_reset.py` | `../interfaces.md`: the `counters` message, `counters_message` and Section 8.4, the engine's accumulated statistics with their resets and controls. Argument: the repository root. | Historical |
| `render_pages_tour.py` | Renders every page in a headless Edge (fresh profile) against the engine (no output stream, nothing played) and the gateway, at 1600 x 1000 and 1280 x 720, as it opens and with every folded box opened, and lists console errors: the renders of `../usability_review.md`. Arguments: the repository root and the screenshot folder. | Current |
| `fix1_offset.py` | Usability review 1.1: `frontend/web/app.js`, `index.html` and `page_logic_check.js`: the offset sent only when edited, the field following the gateway's offset. Argument: the frontend folder. | Historical |
| `fix2_trigger_drag.py` | Usability review 1.2: `app.js` and `page_logic_check.js`: a trigger-level drag only within 8 px of a level line. Argument: the frontend folder. | Historical |
| `fix5_recording_names.py` | Usability review 1.7: `scm_client/recordings.py`, `filesweb.py` and `web/record.js`: no recording over an earlier one of the same name, the name cleared after a start, a stale WAV exported again. The check in `recordings_check.py` was a short snippet run once, not kept. Argument: the frontend folder. | Historical |
| `fix6_bursts.py` | Usability review 1.4: `frontend/gateway.py`: bursts sent again after every source set, stored only when valid and accepted. Argument: the frontend folder. | Historical |
| `fix7_controller.py`, `fix7_controller_page.py` | Usability review 1.5: `engine/src/feedback.h`, `.cpp`, `dsp_checks.cpp`, `scm_client/lockin.py` and the Lock-in page: no step of the output when the controller starts (flag 32), the amplitude limit at most 1 FS peak, limits per actuator, the controller's own reply line. Arguments: the repository root; the web folder. | Historical |
| `fix8_shared_fields.py` | Usability review 1.6: `app.js`: the tone and source fields follow the gateway's state, keeping unsent edits. The stand-in's `contains` and the checks in `page_logic_check.js` were short snippets run once, not kept. Argument: the frontend folder. | Historical |
| `fix9_fra_traces.py` | Usability review 1.8: `scm_client/filesweb.py`, `gateway.py`, `web/files.js` and `fra.js`: the impulse and the gated response as traces, ten named columns with the FRA page's names. Argument: the frontend folder. | Historical |
| `edit_docs_review_section1.py` | `../interfaces.md` and `../usability_review.md` after the fixes of the review's Section 1. The lock-in's dBFS and FRA's Run button were short snippets run once, not kept. Argument: the repository root. | Historical |
| `fix_trigger_offscreen.py` | `frontend/web/app.js` and `page_logic_check.js`: a trigger level outside the scope's visible range drawn as an edge marker with its value, grabbed there, and a drag kept within the visible range. Argument: the frontend folder. | Historical |
| `fix21_scope_spectrum_replies.py` | Usability review 2.1: `index.html` and `app.js`: the engine's scope and spectrum replies under their panels, the scope, spectrum and band fields following the gateway. Argument: the frontend folder. | Historical |
| `fix22_lockin_replies.py` | Usability review 2.2 and 2.3: `gateway.py` and the Lock-in page: one reply per panel, the last set's ENBW and settling time, settings stored only when accepted. The lock-in cases of `gateway_actions_check.py` were short snippets run once, not kept. Argument: the frontend folder. | Historical |
| `fix24_meters_replies.py` | Usability review 2.4 and 2.5: `gateway.py` and the Meters page: the interval's and the reset's replies in the toolbar, Add to trend opening the trend box. Argument: the frontend folder. | Historical |
| `fix26_generator_replies.py` | Usability review 2.6: `generator.js`: only refusals and warnings under the diagram, in their colours. Argument: the frontend folder. | Historical |
| `fix27_fra_status.py` | Usability review 2.7: `fra.js`: the gateway's status in the header, the missing stream named in the setup panel. Argument: the frontend folder. | Historical |
| `fix28_invalid_fields.py` | Usability review 2.8: the pages name empty or invalid number fields before sending; the gateway reports a request it cannot understand (`request_message`, shown by `header.js`). Argument: the frontend folder. | Historical |
| `fix29_small_replies.py` | Usability review 2.9: `app.js` and `header.js`: the tone's output note, Cancel of an output change, the device list refresh's note, Stop output's text, the consent text. Argument: the frontend folder. | Historical |
| `edit_docs_review_section2.py` | `../interfaces.md` (Sections 8 and 8.3) and `../usability_review.md` after the fixes of the review's Section 2 and the off-screen trigger. Argument: the repository root. | Historical |
| `fix31_stale_main.py` | Usability review 3.1: `plot.js` (`stale`) and `app.js`: the main page marks data that stopped coming and says when a change was not sent. The stand-in timer, canvas text and checks in `page_logic_check.js` were short snippets run once, not kept. Argument: the frontend folder. | Historical |
| `fix31_stale_lockin.py` | Usability review 3.1: `lockin.js`: the Lock-in page marks data that stopped coming. The X-Y plot's mark was a short snippet run once, not kept. Argument: the frontend folder. | Historical |
| `fix31_stale_meters.py` | Usability review 3.1: `meters.js`: stale readings as "-", held readout readings, no frozen trend points. Argument: the frontend folder. | Historical |
| `fix31_stale_generator.py` | Usability review 3.1: `generator.js`: the preview marks data that stopped coming. Argument: the frontend folder. | Historical |
| `fix32_feedback_summary.py` | Usability review 3.2: `lockin.js`: the Feedback summary from the engine's snapshot. Argument: the frontend folder. | Historical |
| `fix33_lockin_forms.py` | Usability review 3.3 and 3.5: the Lock-in page's forms follow the gateway, keep unsent edits, say what is pending, mark what is on, take Enter as Set; engine-only demodulators keep the engine's values. Argument: the frontend folder. | Historical |
| `fix34_dialog_snapshot.py` | Usability review 3.4: `generator.js` and `files.js`: the open dialogs and the snapshot boxes follow the gateway. The FRA ownership of 3.6 was a short snippet run once, not kept. Argument: the frontend folder. | Historical |
| `edit_docs_review_section3.py` | `../interfaces.md` (Section 8.3) and `../usability_review.md` after the fixes of the review's Section 3. Argument: the repository root. | Historical |
