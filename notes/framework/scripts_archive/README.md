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
| `archive_first_build.py` | Copies the outputs of the first demo runs into `../research_records/first_build/` without the raw frames and without the endpoint identifier, runs `engine/checks/welch_reference_check.py` on each run and `position_diagnostics.py` on the copies, and saves both outputs. | `../research_records/first_build/` |
| `fig_latency_options.py` | Capture latency (Eq. 11) and slack of the ways of capturing in Table 22, on a logarithmic axis. | Figure 10, `framework_latency_options` |
| `fig_first_build.py` | The position residuals in exclusive event- and timer-driven mode, and the averaged spectra of the four ways of capturing, from the archived records. | Figures 8 and 9, `framework_position_residuals`, `framework_first_spectra` |
| `archive_output_tests.py` | Copies the outputs of loopback-probe runs into `../research_records/output_tests/`, with local paths replaced by the run's name, and tables the main numbers of every run (modes, queue requested and measured, input packets, latency outside the time stamps, change of the offset, underruns, stale packets dropped). | `../research_records/output_tests/`, with `runs.json` and `runs.csv` |
| `fig_output_tests.py` | The output queue requested and measured, the correlation curves of a run without and with a render stall, and the run with stale buffers against the clock of the time stamps, from the archived records. | Figures 14 to 16, `framework_output_queue`, `framework_correlation_shapes`, `framework_stale_buffers` |
| `recording_numbers.py` | Check runner (instant) for `../recording.md`: data rates and the plain-WAV limit for four stream sizes (Eqs. 1 and 2), the ring the engine allocates (Eq. 3), how far a reader may fall behind (Eq. 4) and the memory of a queue in RAM (Eq. 5). | Printed; `../research_records/recording_numbers_output.txt` |
| `fig_recording.py` | One flow diagram for each way of recording in `../recording.md` (a recorder thread in the engine or in the gateway, a recorder process of its own, a client that holds the ring, the page, rebuilding the output) with verdict badges and the layout check, and the stall budget of a recorder. | Figures 1 to 7 of `../recording.md`, `recording_*` |
| `fig_frontend_tests.py` | The gain from the output to the input measured by the stepped-sine loopback probe in exclusive mode, in shared mode earlier and in shared mode during the front end's tests, with the gains per step and their differences. | Figure 3 of `../frontend_tests.md`, `frontend_probe_gain`; `../research_records/frontend_tests/probe_gain_comparison.txt` |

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
