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

The note checkers (`check_note_structure.py`, `check_previewer_rules.py`, `check_math_extract.py`, `katex_check.js`)
are in `../../scripts_archive/` and take the note's path, so they also check `../framework_plan.md`.

The runs behind `../research_records/first_build/` were made with the engine's debug build:
`fft_demo --exclusive --event`, `--exclusive --timer --buffer-ms 200`, `--shared --event`, `--shared --timer`, and
`--test 1000:0.25,3000:0.01 --test-noise 1e-5 --test-faults`, each with `--seconds 10 --out DIR --blocks --raw`.
