"""frontend/README.md and gateway/PORTING.md: where the Linux builds go and how they start (engine/README.md), and the
gateway's --host. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (rel, old[:60])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


edit("frontend/README.md",
     "The gateway listens on 127.0.0.1 only; `--port` changes the port and `--web` the folder of the pages (by default this\n"
     "folder's `web`). `recorder.exe` must stay beside `gateway.exe`. The checks find both programs in the same build folders,\n"
     "or in the folders the environment variables `SCM_ENGINE_BIN` (the engine's) and `SCM_GATEWAY_BIN` (the gateway's\n"
     "program or folder) name.\n",
     "The gateway listens on 127.0.0.1 by default; `--host` sets another address (`0.0.0.0`: every network interface, with\n"
     "no password), `--port` the port and `--web` the folder of the pages (by default this folder's `web`). `recorder.exe`\n"
     "must stay beside `gateway.exe`. The checks find both programs in the same build folders, or in the folders the\n"
     "environment variables `SCM_ENGINE_BIN` (the engine's) and `SCM_GATEWAY_BIN` (the gateway's program or folder) name\n"
     "(`scm_client/programs.py`).\n\n"
     "On Linux the programs are `engine`, `gateway` and `recorder`, built with the presets `linux-release` and\n"
     "`linux-debug` into `~/soundcard-engine-build` and `~/soundcard-gateway-build`, and the render checks use a headless\n"
     "Google Chrome or Chromium; `engine/README.md` (\"Setting up a Linux machine\" and \"Building and checking on Linux\")\n"
     "has the commands.\n")

edit("gateway/PORTING.md",
     "The build gives `gateway.exe`, `recorder.exe` beside it, and the check programs. `start.ps1` in the repository's root\n"
     "starts the engine and the gateway from these folders (`frontend/README.md`, \"Building and starting\").\n",
     "The build gives `gateway.exe`, `recorder.exe` beside it, and the check programs. `start.ps1` in the repository's root\n"
     "starts the engine and the gateway from these folders (`frontend/README.md`, \"Building and starting\").\n\n"
     "On Linux the presets `linux-release` and `linux-debug` build `gateway`, `recorder` and the check programs into\n"
     "`~/soundcard-gateway-build/<preset>` (`engine/README.md`, \"The gateway on Linux\"; framework_plan.md, Section 37.4).\n")
print("ok")
