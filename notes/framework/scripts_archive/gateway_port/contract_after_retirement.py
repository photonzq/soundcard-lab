"""interfaces.md after the Python gateway's retirement (framework_plan.md, Section 36.9): the contract's parties, the
gateway as the compiled program in Section 8, the ownership table, and the recorder as recorder.exe in Section 15.5.
Later sections that name a Python module or function of the gateway are left as written; Section 8 says where
gateway/PORTING.md maps them. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = p.read_text(encoding="utf-8")


def replace(old, new):
    global s
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)


replace("""This note is the contract between the parts of the program that are written separately: the engine (C++), the Python
client library, the gateway and the web page.""",
        """This note is the contract between the parts of the program that are written separately: the engine (C++), the
gateway (C++, `gateway/`), the web pages, and the Python library the checks use (`frontend/scm_client`).""")

replace("""| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9), measurements (Section 18) |
""",
        """| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9), measurements (Section 18) |
| Gateway | `gateway/` | The gateway and the recorder as compiled programs (Sections 8 and 15.5; plan Section 36) |

The Python gateway, `frontend/gateway.py` with the services of `frontend/scm_client`, and the Python recorder,
`frontend/recorder/`, which the paragraphs below name as they were when written, were retired once the compiled
gateway had passed the end-to-end test (plan Sections 36.8 and 36.9); the repository's history keeps them up to commit
`eed46f5`.
""")

replace("""The gateway is a Python process on the engine's computer. It sets the engine's live oscilloscope and spectrum with
the commands of Section 11.3 and forwards their results (Section 10), computes the rows of the spectrogram and the
measurements of Section 18 with NumPy, serves the page and its files over HTTP, and talks to the page over one WebSocket. It listens on
127.0.0.1 unless told otherwise.

The gateway is `frontend/gateway.py`; it uses the client package `frontend/scm_client` (Sections 3 to 7) and serves""",
        """The gateway is a compiled program on the engine's computer (`gateway/`, plan Section 36). It sets the engine's live
oscilloscope and spectrum with the commands of Section 11.3 and forwards their results (Section 10), computes the rows
of the spectrogram and the measurements of Section 18, serves the page and its files over HTTP, and talks to the page
over one WebSocket. It listens on 127.0.0.1 unless told otherwise:
`gateway.exe [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]`, with `recorder.exe` (Section 15.5) in the same
folder; `--web` names the folder of the pages, by default `frontend/web`. `start.ps1` in the repository's root starts
the engine and the gateway together.

The gateway reaches the engine through the engine's own headers (Sections 2 to 6) and serves""")

replace("""A second, compiled gateway implements the same contract for machines without Python (`gateway/`, plan Section 36):
`gateway.exe [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]`, with `recorder.exe` in the same folder. The
build points `--web` at `frontend/web` by default. It serves the same routes and messages; the differences it makes on
purpose are listed in the plan's Section 36.7. A change to this contract goes into both gateways. The live checks of
`frontend/checks` run against the compiled one when the variable `SCM_GATEWAY_BIN` names `gateway.exe`.""",
        """The gateway was ported from a Python gateway (`frontend/gateway.py` with the services of `frontend/scm_client`),
retired once both had passed the end-to-end test (plan Sections 36.8 and 36.9). Where a later section names a Python
module or function as the gateway's, `gateway/PORTING.md` names the C++ file that ports it; the differences the port
made on purpose are in the plan's Section 36.7. The live checks of `frontend/checks` start `gateway.exe` from its preset
build, or the one the variable `SCM_GATEWAY_BIN` names.""")

replace("""The recorder is `frontend/recorder/record.py`, a process of its own that the gateway, a script or a terminal starts.""",
        """The recorder is `recorder.exe` (`gateway/recorder`, ported from the retired `frontend/recorder/record.py`), a process
of its own that the gateway, a script or a terminal starts; `gateway/recorder/recording_guide.md` explains its use.""")
replace("""```
python frontend/recorder/record.py [--streams input|output|input,output] [--seconds T] [--pre S]
                                   [--dir DIR] [--name NAME] [--queue-seconds Q] [--poll-ms P]
```""",
        """```
recorder.exe [--streams input|output|input,output] [--seconds T] [--pre S]
             [--dir DIR] [--name NAME] [--queue-seconds Q] [--poll-ms P]
```""")
replace("""`events` as the dictionaries of the client package's `Engine.events`, and `error`). `frontend/recorder/export.py SIDECAR [--format
auto|wav|rf64]` writes a WAV or RF64 file of the samples beside them.""",
        """`events` as the dictionaries of the engine's events, and `error`). `recorder.exe --export SIDECAR [--format
auto|wav|rf64] [--out OUT]` writes a WAV or RF64 file of the samples beside them.""")
replace("""is what `record.py --stop PID` does)""", """is what `recorder.exe --stop PID` does)""")

p.write_text(s, encoding="utf-8", newline="")
print("interfaces.md updated")
