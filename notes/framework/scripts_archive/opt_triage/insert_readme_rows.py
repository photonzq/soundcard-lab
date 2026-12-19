"""The scripts archive's index: a section for opt_triage/ at the end of scripts_archive/README.md; and the .gitignore
line for research_records/opt_triage/local/ (the benchmark's outputs and Figure 10's PDF). Argument: the repository
root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def rewrite(rel, change):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = change(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


SECTION = """
## The review's suggested optimizations, each checked and measured (`opt_triage/`, performance_review.md, "Suggested optimizations")

| Script | What it did | Status |
|---|---|---|
| `opt_triage/note_claims_list.py` | performance_review.md: the review's claims C1 to C27 as a table, each "not yet checked", before the section on repeating the measurements. Argument: the repository root. | Historical |
| `opt_triage/fix_c3_complete_published.py` | C3: `live.cpp` publishes a completed linear average at once; `core_checks` gains `check_complete_average_published`. Argument: the repository root. | Historical |
| `opt_triage/fix_c13_wave_harmonic_cap.py` | C13: `prepare_wave` and `prepare_phase_table` cap the harmonics at `kMaxCycleHarmonics` before the conversion to 32 bits; `dsp_checks` gains `check_gen_filter_wave_cap`. Argument: the repository root. | Historical |
| `opt_triage/fix_c9_constant_trace.py` | C9: `meas_peak_frequency` returns NaN for a constant trace before any transform; three constant traces in `main_check`. Argument: the repository root. | Historical |
| `opt_triage/fix_c10_peak_search_squares.py` | C10: its peak sought by squared magnitude, `hypot` for the parabola's three bins only; runs after the C9 script. Argument: the repository root. | Historical |
| `opt_triage/fix_c21_rotation_table.py` | C21: the vector average's rotation once per segment, in `Welch::rot`. Argument: the repository root. | Historical |
| `opt_triage/fix_c22_correlation_magnitudes.py` | C22: `welch_correlation` takes the magnitudes only for the phase transform, once. Argument: the repository root. | Historical |
| `opt_triage/fix_c23_window_cache.py` | C23: `sweep_power_spectrum` keeps the window of the last length with its sums. Argument: the repository root. | Historical |
| `opt_triage/fix_c14_fade_weights.py` | C14: `harmonic_value` keeps the fade weights of the step last seen, per thread. Argument: the repository root. | Historical |
| `opt_triage/stage_fix.py` | Stages one fix as a commit of its own: HEAD's copies of the files with that fix's script applied, through hash-object and update-index, and says whether the working file holds more. Arguments: the repository root, the fix script, `--`, the files. | Reusable |
| `opt_triage/nuc_build.sh` | Builds a source tree's engine and gateway with the release options into build folders of its own on the Linux computer, so that a tree before and one after a change build alike. Arguments: the source tree, the build root. | Reusable |
| `opt_triage/push_changed.sh` | Copies the files given from this working copy into a tree on the Linux computer, line ends made LF. Arguments: the ssh host, the tree, the paths. | Reusable |
| `opt_triage/nuc_checks.sh` | Rebuilds a tree and runs every diagnostic program of the engine and the gateway checks named, ok or FAIL each, a log per program. Arguments: the source tree, the build root, the gateway checks. | Reusable |
| `opt_triage/opt_bench_engine.cpp`, `opt_triage/opt_bench_gateway.cpp` | The before-and-after benchmarks: each case's median time and a hash of its output (C5, C6, C7, C9, C10, C13, C14, C16, C21, C22, C23, the transforms). | Current |
| `opt_triage/opt_bench.sh` | Builds both benchmarks against the before and the after tree and runs them alternately twice; the outputs to the folder given (on the computer's own disk, not the USB stick). Argument: the output folder. | Reusable |
| `opt_triage/fig_opt_bench.py` | Reads the benchmark's outputs, prints each case's rounds, ratio and whether the outputs agree, and draws Figure 10 of performance_review.md: the PNG to `figures/`, the PDF to the git-ignored `research_records/opt_triage/local/` beside the outputs. Arguments: the outputs' folder, the PNG, the PDF. | Current |
| `opt_triage/verdicts_section.md` | The text inserted after the claims table: each claim's check, the fixes, the reads, the measurements, the decisions left. | Historical |
| `opt_triage/insert_verdicts.py` | Fills the claims table's Verdict and Outcome columns, inserts `verdicts_section.md`, and corrects the FIR section's sentence on the noise bandwidth's linear grid ($k f_s/16\\,382$). Argument: the repository root. | Historical |
| `opt_triage/insert_readme_rows.py` | These rows and the `.gitignore` line. Argument: the repository root. | Historical |
"""


def readme(s):
    if "(`opt_triage/`" in s:
        sys.exit("README: the opt_triage section is there already")
    return s.rstrip("\n") + "\n" + SECTION


def ignore(s):
    anchor = "notes/framework/research_records/cal_read_window/local/\n"
    if s.count(anchor) != 1:
        sys.exit(".gitignore: the anchor is not there once")
    return s.replace(anchor, anchor + "notes/framework/research_records/opt_triage/local/\n")


rewrite("notes/framework/scripts_archive/README.md", readme)
rewrite(".gitignore", ignore)
