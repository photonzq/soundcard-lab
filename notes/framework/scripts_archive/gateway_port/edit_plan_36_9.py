"""framework_plan.md Section 36.9, the Python gateway retired, and the scripts archive's rows for the retirement's
scripts and the reference tools moved into it. Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

SECTION = """### 36.9 The Python gateway retired

Once both gateways had passed the end-to-end test of Section 36.8, the user retired the Python gateway, so that one
gateway is kept in step with the contract instead of two. The user chose to keep a Python library for the checks, to
build the compiled gateway with presets as the engine is built, and to start both programs with one script.

**What was removed.** `frontend/gateway.py`; its services in `frontend/scm_client` (`calibrationweb`, `filesweb`,
`impedanceweb`, `lockin`, `sweeper`, `recordings`, `datafiles`, `calexport`); the Python recorder, `frontend/recorder`;
and the 16 checks that tested those directly (the 13 that loaded `gateway.py`, the export, recordings and sweep
stand-in checks). Their behaviour is checked by the compiled gateway's check programs (Table 75) and the live checks of
Table 76. In all 33 files and 12 540 lines went; the repository's history keeps them up to commit `eed46f5`, and
`gateway/PORTING.md` names the C++ file that ports each module.

**What stays in Python.** `frontend/scm_client` keeps 17 modules, 4 133 lines: the engine access (`layout`,
`atomics`, `shm`, `engine`, `reader`, `results`) and the reference computations the checks judge results by
(`processing`, `measure`, `monitor`, `input_filter`, `genfilter`, `calibration`, `delta`, `meters`, `fra`,
`impedance`, `accent`). The live checks, the reference checks and the page checks' stand-ins use them; the program
itself does not.

**The reference data frozen.** The scripts that wrote the compiled gateway's reference data by running the Python
gateway (ten in `gateway/tools`) moved to `scripts_archive/gateway_port/reference_tools/`, and the data they wrote
stays in `gateway/checks/data` as it is. A deliberate change of the gateway's behaviour now changes its reference data
with it, by hand or through a check of its own, and says why. The two scripts that use only the check library
(`calibration_reference.py`, `eqfit_reference.py`) still run.

**Building and starting.** `gateway/CMakePresets.json` builds into `%LOCALAPPDATA%\\soundcard-gateway-build\\<preset>`
(`msvc-release`, `msvc-debug`), beside the engine's `soundcard-engine-build`. The checks find `gateway.exe` there, or
where `SCM_GATEWAY_BIN` points, and serve the pages of their own checkout (`--web`). `start.ps1` in the repository's
root starts the engine and the gateway in one window, the pages from its own checkout, opens the page once the
gateway answers, and stops both on Ctrl+C or when the window closes; an engine already running is used as it is.

**The contract and the notes.** `interfaces.md` names the compiled gateway as the gateway (Sections 1 and 8) and
`recorder.exe` as the recorder (Section 15.5); later sections that name a Python module of the gateway are left as
written, with Section 8 pointing to `gateway/PORTING.md` for the C++ file. The recording guide moved to
`gateway/recorder/recording_guide.md`. `frontend/README.md` describes the pages, the check library, building and
starting, and the checks that remain.

**Checks after the retirement.** The 15 check programs, the 13 page checks in Node and the Python checks without an
engine pass on the branch, except `generator_render_check.py`, which already failed on `main` before it: it looks for
the Generator diagram's routing boxes, which the diagram's newer layout no longer draws as it expects. The live checks
were run on `main` after the merge, with the presets built from it.

"""

anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("References heading not found once")
s = s.replace(anchor, "\n" + SECTION + "## References\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 36.9")

r = root / "notes" / "framework" / "scripts_archive" / "README.md"
t = r.read_text(encoding="utf-8").rstrip("\n")
rows = [
    ("gateway_port/retire_python_gateway.py", "Section 36.9: the Python gateway, its services, the Python recorder and their direct checks removed with `git rm`, the reference tools moved here, the recording guide moved to `gateway/recorder`, and the kept checks' wording edited. `gateway_cmd.py` and `start.ps1` were then edited by hand to serve the pages of their own checkout (`--web`). Argument: the repository root (a git work tree)."),
    ("gateway_port/readmes_after_retirement.py", "`frontend/README.md` and `README.md` after the retirement: the pages served by the compiled gateway, building with presets and `start.ps1`, the check library, the checks that remain. Argument: the repository root."),
    ("gateway_port/porting_after_retirement.py", "`gateway/PORTING.md` after the retirement: the gateway as the one gateway, building, where each Python module went, the reference data frozen, the recorder alone. Argument: the repository root."),
    ("gateway_port/contract_after_retirement.py", "`interfaces.md` after the retirement: the contract's parties, the gateway in Sections 1 and 8, the recorder as `recorder.exe` in Section 15.5. Argument: the repository root."),
    ("gateway_port/edit_plan_36_9.py", "Section 36.9 (the Python gateway retired) and these rows. Argument: the repository root."),
    ("gateway_port/reference_tools/", "The scripts that wrote the compiled gateway's reference data (`gateway/checks/data`) by running the Python gateway's code (`files_reference.py`, `filter_reference.py`, `fra_reference.py`, `gen_reference.py`, `impedance_reference.py`, `lockin_reference.py`, `main_reference.py`, `preview_reference.py`, `sweep_reference.py`) and the gateway's default state (`make_state_defaults.py`). Frozen with the data at the retirement (Section 36.9); they run only on a checkout of `eed46f5` or earlier."),
]
for name, text in rows:
    t += f"\n| `{name}` | {text} | Historical |"
r.write_text(t + "\n", encoding="utf-8", newline="")
print("scripts_archive/README.md: 6 rows")
