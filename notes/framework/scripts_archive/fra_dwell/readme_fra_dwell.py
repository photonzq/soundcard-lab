"""The rows of notes/framework/scripts_archive/README.md for the dwell worked out for each point (plan Section 90),
appended at its end. Usage: python readme_fra_dwell.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ROWS = [
    ("fig_fra_dwell.py",
     "Prints the worked examples of plan Section 90 (an FRA run from 1 Hz to 10 kHz, 20 points and the 1 kHz point: "
     "338.4 s before, 46.4 s now; a Sweeps run from 20 Hz to 20 kHz: 8.40 s before, 8.70 s now) and draws Figure 234, "
     "each step's dwell against its frequency before and now; the PNG to `figures/`, the PDF to the git-ignored "
     "`research_records/fra_dwell/local/`. Run with no argument.", "Plan"),
    ("fra_dwell/edit_plan_dwell.py",
     "Plan Section 90.1 to 90.4 (the user's choices, Eqs. 335 to 339, Figure 234, Table 212) appended after Section 89, "
     "and the row of Section 57's table on the minimum dwell. Argument: the path of `framework_plan.md`. Run first.",
     "Historical"),
    ("fra_dwell/edit_engine_dwell.py",
     "The engine's stepped sine with a dwell per step and each step's start (`generator.h`, `generator.cpp`, "
     "`gen_add_stepped_sine_dwells`, `gen_step_at`), a source's end (`gen_commands.cpp`), the FRA run's dwell per point "
     "(`fra_run.cpp`), `FraResultInfo.dwell_max_s` and results layout version 10 (`results_layout.h`, "
     "`frontend/scm_client/layout.py`), and the render length in `dsp_checks.cpp`. Argument: the repository root.",
     "Historical"),
    ("fra_dwell/edit_engine_checks_dwell.py",
     "`fra_step_dwell_s` (Eq. 335) in `fra_run.h`, which `prepare_steps` uses; the check of a stepped sine with a dwell "
     "per step in `core_checks.cpp`; the three Eq. 335 checks in `dsp_checks.cpp`. Argument: the repository root.",
     "Historical"),
    ("fra_dwell/edit_gateway_dwell.py",
     "Gateway: `fra_result`'s `dwell_max_ms` (`fra.cpp`); the sweeper's dwell per step by Eq. 338, the four-period "
     "refusal removed and the ring check over the longest step (`sweeper.cpp`). Argument: the repository root.",
     "Historical"),
    ("fra_dwell/edit_pages_dwell.py",
     "The FRA page's result line by `dwellText` (one value or the range) and the Sweeps page's steps line by Eq. 339 "
     "(`fra.js`, `sweeps.js`), with their checks in `fra_page_check.js` and `sweeps_page_check.js`. Argument: the "
     "repository root.", "Historical"),
    ("fra_dwell/edit_interfaces_dwell.py",
     "`interfaces.md`: `fra_result`'s fields (Section 8), the results layout version 10 (Section 10), the generator's "
     "stepped sine (Section 12), the dwell per point and `FraResultInfo` (Section 13), the sweeper's dwell (Section "
     "26.3) and the Sweeps page's line (Section 26.4). Run from the repository root.", "Historical"),
    ("fra_dwell/edit_live_check_dwell.py",
     "`frontend/checks/fra_live_check.py`: `dwell_max_ms` printed and two Eq. 335 checks of the shortest and longest "
     "dwell; the `.gitignore` line of `research_records/fra_dwell/local/`. Argument: the repository root.",
     "Historical"),
    ("fra_dwell/edit_fra_check_dwell.py",
     "`gateway/checks/fra_check.cpp`: `dwell_ms` and `dwell_max_ms` of a complete result whose info leaves "
     "`dwell_max_s` 0, and of a windowed run's complete table with 0.24 s and 1.6 s. Argument: the repository root.",
     "Historical"),
    ("fra_dwell/edit_dsp_check_loop_dwell.py",
     "`engine/diagnostics/dsp_checks.cpp`: \"FRA dwell per point\", a whole run from 20 Hz to 2 kHz through the "
     "alignment checks' loop: every point's gain and phase, the result's shortest and longest dwell, and the output's "
     "end where the dwells put it. Argument: the repository root.", "Historical"),
    ("fra_dwell/edit_sweep_dwell_helper.py",
     "`sweep_step_dwell_s` (Eq. 338) in `sweep_calc.h` and `.cpp`, used by the sweeper, with nine checks in "
     "`sweep_check.cpp`; the Sweeps page's `lowestTone` the lower of the method's tone and the frequency swept, with a "
     "SMPTE check; the same wording in plan Section 90.3 and `interfaces.md`. Argument: the repository root. Run after "
     "the plan, gateway, pages and interfaces scripts.", "Historical"),
    ("fra_dwell/tips_dwell.py",
     "The tips `fra-mag-help`, `fra-coherence-help`, `fra-snr-help`, `imp-coherence-help` and `sw-help` in "
     "`frontend_edits/info_tips_texts_*.py`: 16 periods of the step's own frequency or lowest tone, the four-period "
     "refusal gone; then `info_tips_apply.py . <the fra, impedance and sweeps texts> --only <the five ids>`. Argument: "
     "the repository root.", "Historical"),
    ("fra_dwell/edit_plan_dwell_built.py",
     "Plan Sections 90.5 (what was built) and 90.6 (the checks), and Table 212's rows for the sweeper, the Sweeps page "
     "and the tips. Argument: the path of `framework_plan.md`. Run after `edit_sweep_dwell_helper.py`.", "Historical"),
    ("fra_dwell/readme_fra_dwell.py", "These rows. Argument: the path of this README.", "Historical"),
]

head = ("\n## The dwell worked out for each point (`fra_dwell/`, plan Section 90)\n\n"
        "Each FRA point and each Sweeps step dwells the longer of the minimum and 16 periods of its own frequency or "
        "lowest tone. The scripts run in the order listed.\n\n"
        "| Script | What it did | Status |\n|---|---|---|\n")
if "## The dwell worked out for each point" in s:
    raise SystemExit("the section is there already")
if not s.endswith("\n"):
    s += "\n"
s += head + "".join(f"| `{name}` | {what} | {status} |\n" for name, what, status in ROWS)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
