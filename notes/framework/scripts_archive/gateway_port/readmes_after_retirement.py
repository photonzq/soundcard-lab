"""frontend/README.md and README.md after the Python gateway's retirement (framework_plan.md, Section 36.9): the pages
are served by the compiled gateway; building it with its presets and starting both programs with start.ps1; the
check library that stays in frontend/scm_client; the checks section without the removed checks, with the live checks
of the end-to-end test and gateway/tools/live_suite.py. Argument: the repository root.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
p = root / "frontend" / "README.md"
s = p.read_text(encoding="utf-8")


def replace(old, new):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)


def drop_block(start_marker):
    """Removes a check's paragraph: from its ```powershell fence holding start_marker to the next fence."""
    global s
    i = s.index(start_marker)
    a = s.rindex("```powershell\n", 0, i)
    b = s.index("```powershell\n", i)
    s = s[:a] + s[b:]


replace("""# First front end: scope, spectrum, spectrogram, measurements and signal generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram with basic
measurements of both, and sets a tone and the generator's other signals on the output, served by a Python gateway. The""",
        """# The pages and the checks: scope, spectrum, spectrogram, measurements and signal generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram with basic
measurements of both, and sets a tone and the generator's other signals on the output, served by the gateway
(`gateway/`, a compiled program; `gateway/PORTING.md`). The""")

# the table: the client package becomes the check library, the gateway row names the compiled gateway
lines = s.split("\n")
for i, l in enumerate(lines):
    if l.startswith("| Client package | `frontend/scm_client/` |"):
        lines[i] = ("| Check library | `frontend/scm_client/` | The Python code the checks use: `layout` (the shared structures "
                    "as NumPy types), `atomics`, `shm`, `engine` (finding the engine, state, events, client registration, "
                    "commands), `reader` (the stream mapping's reader, Eq. 7 of the plan), `results` (the results mapping's "
                    "reader), and the reference computations the checks judge results by: `processing` (scope, spectrum "
                    "and spectrogram rows), `measure` (the measurements), `monitor` (the output preview), `input_filter` "
                    "and `genfilter` (the filters' designs with SciPy), `calibration` (conversions and the equaliser), "
                    "`delta`, `meters`, `fra`, `impedance` and `accent` |")
    elif l.startswith("| Gateway | `frontend/gateway.py` |"):
        lines[i] = ("| Gateway | `gateway/`, built as `gateway.exe` and `recorder.exe` | Serves the pages, sets the "
                    "engine's processing with commands and sends the pages their results over a WebSocket, computes the "
                    "spectrogram rows and the measurements, runs the measurements of every page, and starts the recorder; "
                    "`gateway/PORTING.md` describes its parts and its checks |")
    elif l.startswith("| Checks | `frontend/checks/` |"):
        lines[i] = ("| Checks | `frontend/checks/` | The checks of the pages (`*.js`, in Node with stand-ins), the "
                    "reference checks of the check library, and the live checks that start the engine and the gateway "
                    "(below); the gateway's own check programs are in `gateway/checks` |")
s = "\n".join(lines)

# start-up
start = s.index("## Running it\n")
end = s.index("## Frequency response\n")
s = s[:start] + """## Building and starting

The engine and the gateway are built with their presets, from a "Developer PowerShell for VS" window (the engine's
targets `engine` and `shm_access`, `engine/README.md`; the gateway's `gateway` and `recorder`, `gateway/PORTING.md`):

```powershell
Push-Location engine
cmake --preset msvc-release
cmake --build --preset msvc-release --target engine shm_access
Pop-Location
Push-Location gateway
cmake --preset msvc-release
cmake --build --preset msvc-release
Pop-Location
```

They build into `%LOCALAPPDATA%\\soundcard-engine-build\\msvc-release` and `%LOCALAPPDATA%\\soundcard-gateway-build\\msvc-release`.
Then, from the repository folder,

```powershell
.\\start.ps1 -Shared
```

starts the engine and the gateway in that window and opens `http://127.0.0.1:8765/` once the gateway answers; Ctrl+C
or closing the window stops both. `-Shared` shares the input and the output with other programs; without it the engine
opens both exclusively, timer-driven, its default. `-EngineArgs` passes further engine options (`engine.exe --help`
lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, and `-NoBrowser` leaves the browser
alone. An engine already running is used as it is.

The two programs can also be started by hand, each in its own window: the engine first, then the gateway, which finds
the engine by itself and keeps looking if the engine starts later or restarts.

```powershell
& "$env:LOCALAPPDATA\\soundcard-engine-build\\msvc-release\\engine.exe" --capture-shared --render-shared
```

```powershell
& "$env:LOCALAPPDATA\\soundcard-gateway-build\\msvc-release\\gateway.exe"
```

The gateway listens on 127.0.0.1 only; `--port` changes the port and `--web` the folder of the pages (by default this
folder's `web`). `recorder.exe` must stay beside `gateway.exe`. The checks find both programs in the same build folders,
or in the folders the environment variables `SCM_ENGINE_BIN` (the engine's) and `SCM_GATEWAY_BIN` (the gateway's
program or folder) name.

""" + s[end:]

replace("- **Record**: starts the recorder (`frontend/recorder/record.py`, a process of its own that outlives the gateway) for",
        "- **Record**: starts the recorder (`recorder.exe`, a process of its own that outlives the gateway) for")
replace("(`scm_client/genfilter.py`) and loads it into the engine",
        "(`gateway/src/genfilter_design.cpp`) and loads it into the engine")

# the checks section: the removed checks' paragraphs go
for marker in ["frontend\\checks\\gateway_send_check.py", "frontend\\checks\\files_check.py",
               "frontend\\checks\\recordings_check.py", "python frontend\\checks\\gateway_actions_check.py",
               "frontend\\checks\\sweeper_check.py", "frontend\\checks\\meters_harmonics_check.py"]:
    drop_block(marker)
replace("""```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\genfilter_check.py
node frontend\\checks\\genfilter_page_check.js
```

check the filter on each generator source without the engine and without sound. The first checks the designs against
SciPy (the cookbook sections against the bilinear transform of their analog prototypes, the high-pass and low-pass
against the input filter's, the graphic equaliser's base-10 centres and Q, the FIR from a response against `firwin2`
with its symmetry, delay and magnitude, a whole design against `sosfreqz`, the plots), the limits and refusals, and
the gateway's messages through a stand-in for the engine (codes 93 to 96 with their arguments, the state field
`generator.filters`, previews to one page, refusals keeping the previous filter, the load again after a new output
stream or rate, a gateway without an engine), and the rows (add, remove with codes 21, 41 and 96, convert both ways
with the settings and the filter, refusals, the state's rows). The second runs `genfilter.js` in Node and checks the
editor:""",
        """```powershell
node frontend\\checks\\genfilter_page_check.js
```

checks the filter editor of a generator source without the engine and without sound (the gateway's designs and
messages are checked by `gateway/checks/gen_check`). It runs `genfilter.js` in Node and checks the editor:""")
replace("""& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_service_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_page_render_check.py
```

check the impedance page without the engine and without sound. The first recovers simulated devices through the
corrections of both modes, for every combination of skipped steps, and checks the interpolation, the representations,
the swap check, the flags and the files. The second runs the gateway's side with a stand-in for the engine's commands:
the sweeps of each step, a swapped step refused, calibration sets saved, loaded and imported, the files and the spot
mode. The third renders the page in a headless Edge with a fresh profile against a simulated fixture, operates its
controls and saves screenshots (`--out DIR`).""",
        """& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\impedance_check.py
```

checks the impedance computations of the check library without the engine and without sound: simulated devices
recovered through the corrections of both modes, for every combination of skipped steps, the interpolation, the
representations, the swap check, the flags and the files (the gateway's side is checked by
`gateway/checks/impedance_check`).""")
replace("""& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_gateway_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_export_check.py
node frontend\\checks\\calibration_page_check.js
node frontend\\checks\\lockin_units_check.js
```

check the calibration without the engine and without sound: the conversions, the CSV readers and the equaliser
(within the tolerance at 48 and 192 kHz, the boost limit and the range rules kept, 0 dB at the calibration frequency,
every pole inside the unit circle); the gateway's procedures through stand-ins for the engine and the input, the
equaliser loaded with the input filter, the FRA and lock-in corrections, the volume warning and the files; the
physical units added to the exports; the Calibration page's panels and messages; and the lock-in page's conversions.""",
        """& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_check.py
node frontend\\checks\\calibration_page_check.js
node frontend\\checks\\lockin_units_check.js
```

check the calibration without the engine and without sound: the conversions, the CSV readers and the equaliser of the
check library (within the tolerance at 48 and 192 kHz, the boost limit and the range rules kept, 0 dB at the
calibration frequency, every pole inside the unit circle); the Calibration page's panels and messages; and the lock-in
page's conversions (the gateway's procedures are checked by `gateway/checks/calibration_check`).""")
replace("""filtered ring with SciPy on the raw ring, and with `--page` renders the Calibration page in a headless Edge.""",
        """filtered ring with SciPy on the raw ring (information only, as the gateway designs its own equaliser) and in
third-octave bands, and with `--page` renders the Calibration page in a headless Edge.""")

s = s.rstrip("\n") + """

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\fra_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\files_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\meters_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\generator_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\all_pages_render_check.py --out DIR
```

start the engine (shared input and output) and the gateway and check, through the gateway, the FRA (a stepped and a
swept sine through the speaker and the microphone, the impulse route, the gates and the CSV exports), the recorder and
the Files page (a recording, its downloads, zips and WAV, a snapshot and every trace's CSV, the data folder left as it
was), the meters against a tone, the Generator page's rows, a source and a filter read back from the output ring, and
every page rendered in a headless Edge (framework_plan.md, Section 36.8). The tone checks take `--dbfs` for a quiet
room.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" gateway\\tools\\live_suite.py --dbfs -16 --log live.txt
```

runs every live check through the gateway one after the other, each with its own engine, and prints a line per check
with the failed lines; `--only NAME ...` runs some of them.
"""
p.write_text(s, encoding="utf-8", newline="")
print("frontend/README.md updated")

r = root / "README.md"
t = r.read_text(encoding="utf-8")
old = "| `frontend/` | The first front end: a Python gateway and a web page with scope, spectrum and tone generator (see `frontend/README.md`). |"
new = ("| `gateway/` | The gateway, a compiled program between the engine and the pages, and its recorder (see "
       "`gateway/PORTING.md`). |\n"
       "| `frontend/` | The pages (`web/`), their checks and the live checks, and the Python check library (see "
       "`frontend/README.md`). |")
if t.count(old) != 1:
    sys.exit("README.md: the frontend row not found once")
t = t.replace(old, new)
old2 = "Windows first. See `engine/README.md` for the build commands and the tools they need."
new2 = ("Windows first. See `engine/README.md` for the engine's build commands and the tools they need, and "
        "`frontend/README.md` for building the gateway and starting both with `start.ps1`.")
if t.count(old2) != 1:
    sys.exit("README.md: the building line not found once")
r.write_text(t.replace(old2, new2), encoding="utf-8", newline="")
print("README.md updated")
