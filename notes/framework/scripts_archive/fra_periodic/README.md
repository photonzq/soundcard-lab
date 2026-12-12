# Scripts of the averaged periodic impulse runs

The scripts that made the changes of framework_plan.md, Section 40 (the impulse method's periodic stimuli averaged over
their periods, and their level set as the peak or as the rms). Each patches text in place and stops if an expected
passage is not found exactly once; line endings are kept.

| Script | What it changed |
|---|---|
| `edit_fra_start.py` | `engine/src/fra_run.cpp`: `fra_start` for the periodic runs (the level limit for an rms level, the reference rendered for two periods, the impulse record's new fields, the run's total, the worker `run_periodic`). Run with the file's path |
| `edit_gw_impulse.py` | `gateway/src/fra_calc.h` and `fra_calc.cpp`: the impulse record's `rms_dbfs`, `periods` and `level`, read and sent in `fra_impulse`. Run with the gateway folder |
| `edit_gw_check.py` | `gateway/checks/fra_check.cpp`: the level bit, the refusals of an unknown level and of more periods than 16 bits hold, the new fields. Run with the gateway folder |
| `edit_dsp_checks.py` | `scripts_archive/engine_diagnostics/dsp_checks.cpp`: the periodic runs through the slot's filter averaged as the run does, and the new refusals. Run in `engine_diagnostics` |
| `edit_fra_page.py` | `frontend/web/fra.html` and `fra.js`: the level choice, the periods averaged, the decay tail hidden for the periodic stimuli, the period count and the levels in the result line. Run in `frontend/web` |
| `update_files_references.py` | `gateway/checks/data/files_snapshots.json` and `files_traces.json`: the impulse record's new fields in the saved `fra_impulse.csv` and the files' sizes. Run from the repository's root |
