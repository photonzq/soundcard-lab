"""gateway/PORTING.md after the Python gateway's retirement (framework_plan.md, Section 36.9): the gateway as the one
gateway, how it is built, where each retired Python module went, the reference data frozen, and the recorder alone.
Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "gateway" / "PORTING.md"
s = p.read_text(encoding="utf-8")


def replace(old, new):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)


replace("""# Porting the Python gateway to the compiled gateway

The compiled gateway (`gateway/`) replaces `frontend/gateway.py` and the services of `frontend/scm_client`, so that a
small machine can run the program without Python (`notes/framework/framework_plan.md`, Section 36). It must behave as
the Python gateway does: the same page messages in, the same state message and the same binary messages out, the same
commands to the engine with the same arguments, in the same order. The pages (`frontend/web`) do not change. This note
states the rules each part follows.
""",
        """# The gateway, ported from the Python gateway

The gateway (`gateway/`) is the program between the engine and the pages (`frontend/web`), compiled so that a small
machine can run the program without Python (`notes/framework/framework_plan.md`, Section 36). It was ported from the
Python gateway, `frontend/gateway.py` and the services of `frontend/scm_client`, with one rule: it behaves as the
Python gateway did, with the same page messages in, the same state message and binary messages out, and the same
commands to the engine with the same arguments, in the same order. Once both had passed the end-to-end test
(framework_plan.md, Section 36.8) the Python gateway was retired (Section 36.9); its code is in the repository's history
up to commit `eed46f5`, and the table below names where each of its modules went. This note states the rules each part
follows.

## Building

The presets of `CMakePresets.json` build into `%LOCALAPPDATA%\\soundcard-gateway-build\\<preset>` (`msvc-release`,
`msvc-debug`), as the engine's build into `soundcard-engine-build`, from a "Developer PowerShell for VS" window in this
folder:

```powershell
cmake --preset msvc-release
cmake --build --preset msvc-release
```

The build gives `gateway.exe`, `recorder.exe` beside it, and the check programs. `start.ps1` in the repository's root
starts the engine and the gateway from these folders (`frontend/README.md`, "Building and starting").

## Where the Python modules went

*The retired Python gateway's modules and the files of `gateway/src` that port them.*

| Python | C++ |
|---|---|
| `frontend/gateway.py` (server, state, dispatch, polling, Stop) | `gw.h`, `gw_core.cpp`, `server.*`, `main.cpp`, `engine_link.*`, `defaults.*`, `state_defaults.inc`, `modules.h`, `wiring.cpp`, `json.*` |
| `layout`, `engine`, `reader`, `results`, `shm`, `atomics` | the engine's headers, through `engine_link.*` |
| `processing`, `measure` (the main page) | `main_page.*`, `processing.*`, `measure.*` |
| `monitor` (the output preview) | `preview.*` |
| tone and sources (in `gateway.py`) | `generator.*` |
| `genfilter` | `genfilter.*`, `genfilter_design.*` |
| `input_filter` | `input_filter.*`, `filter_design.*` |
| `meters` | `meters.*` |
| `lockin`, `delta` | `lockin.*`, `delta.*`, `delta_est.*` |
| `fra` | `fra.*`, `fra_calc.*` |
| `sweeper` | `sweeper.*`, `sweep_calc.*` |
| `impedance`, `impedanceweb` | `impedance.*`, `impedance_calc.*` |
| `calibration`, `calibrationweb` | `calibration_calc.*`, `lsq_trf.*`, `calibration.*` |
| `calexport` | `calexport.*` |
| `filesweb`, `datafiles` | `files.*`, `files_data.*` |
| `recordings` | `record.*`, `record_web.*`, `record_files.*`, `record_zip.*`, `record_hdf5.*` |
| `frontend/recorder` (`core`, `record`, `export`) | `recorder/recorder_main.cpp`, `recorder/recorder_core.*` |

`frontend/scm_client` keeps the modules the checks use (`frontend/README.md`): the engine access and the reference
computations.
""")

replace("""- Numerical code is checked against the Python code: a script in `gateway/tools/` writes reference values from the
  Python functions into a JSON file under `gateway/checks/data/`, and the check reads it. Python runs only on the
  desktop computer; the gateway never needs it.
- Message handling is checked by calling `gw_handle(kind, &msg)` with a stand-in engine where needed, and by comparing
  the resulting state fields or the commands sent with what the Python code sends.""",
        """- Numerical code is checked against values the Python code wrote: scripts ran the Python functions and wrote reference
  values into JSON files under `gateway/checks/data/`, which the checks read. With the Python gateway retired, the
  scripts that needed it are archived in `notes/framework/scripts_archive/gateway_port/reference_tools/` and their data
  is frozen. A deliberate change of the gateway's behaviour changes the reference data with it, by hand or through a
  check of its own, and says why in the commit. `tools/calibration_reference.py` and `tools/eqfit_reference.py`, which
  use only the check library's `calibration`, still run. The gateway never needs Python.
- Message handling is checked by calling `gw_handle(kind, &msg)` with a stand-in engine where needed, and by comparing
  the resulting state fields or the commands sent with what the Python code sent (the frozen data).""")

replace("""The recorder writes the same float32 files, block records, status files and sidecars as the Python recorder. The
gateway discovers both kinds of recorder through the same status folder and named stop events. The Files page serves
raw downloads, ZIP64 archives, WAV or RF64, and HDF5 when enabled.""",
        """The recorder writes the float32 files, block records, status files and sidecars of `interfaces.md`, Section 15.5,
as the retired Python recorder did; the gateway finds a running recorder through the status folder and stops it
through its named stop event. The Files page serves raw downloads, ZIP64 archives, WAV or RF64, and HDF5 when enabled.
`recorder/recording_guide.md` explains how to make, read and line up recordings.""")

p.write_text(s, encoding="utf-8", newline="")
print("gateway/PORTING.md updated")
