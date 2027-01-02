"""The command line that starts the gateway for the live checks: the compiled gateway (gateway/, framework_plan.md
Section 36), the gateway program (gateway.exe on Windows, gateway on Linux) from SCM_GATEWAY_BIN when it names the
program or its folder, else from the gateway's preset builds in %LOCALAPPDATA%\\soundcard-gateway-build on Windows
(msvc-release, then msvc-debug) or ~/soundcard-gateway-build on Linux (linux-release, then linux-debug), as the
checks find the engine in soundcard-engine-build:

    python frontend/checks/lockin_end_to_end_check.py
    set SCM_GATEWAY_BIN=<another build folder>\\gateway.exe

Every gateway a check starts keeps its data folder apart from the user's (--data-dir, framework_plan.md, Section
185.18): one temporary folder for each check's process, which every gateway that process starts shares, so that what a
check saves survives a restart of its gateway, and which goes when the process ends. The user's data folder holds the
interface picked last, the active channels, the calibration in force, the presets and the logs; a check's gateway
neither reads nor writes any of them. A gateway built before the option refuses it and ends at once."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import programs  # noqa: E402


def gateway_exe():
    """The gateway program the checks start; FileNotFoundError when there is none."""
    env = os.environ.get("SCM_GATEWAY_BIN", "")
    if env:
        p = Path(env)
        p = p / programs.GATEWAY if p.is_dir() else p
        if p.is_file():
            return p
        raise FileNotFoundError(f"SCM_GATEWAY_BIN names {env}, where there is no {programs.GATEWAY}")
    for preset in programs.PRESETS[:2]:
        p = programs.build_root("gateway") / preset / programs.GATEWAY
        if p.is_file():
            return p
    raise FileNotFoundError(f"{programs.GATEWAY} not found: build the gateway with its presets (README.md) or set "
                            "SCM_GATEWAY_BIN")


_DATA_DIR = None


def gateway_data_dir():
    """The data folder of the gateways this process starts: a temporary folder made at the first call and removed when
    the process ends (a gateway still running then keeps its files, and the folder's rest stays)."""
    global _DATA_DIR
    if _DATA_DIR is None:
        _DATA_DIR = Path(tempfile.mkdtemp(prefix="scm-check-data-"))
        atexit.register(shutil.rmtree, _DATA_DIR, ignore_errors=True)
    return _DATA_DIR


def gateway_command():
    """[executable, ...]: the gateway to start, without its --port argument, serving the pages of this checkout
    (frontend/web), whichever checkout the gateway was built from, with the data folder of this process
    (gateway_data_dir). --local-only: the checks open the page on this computer, and a gateway listening on the
    network (its default) makes Windows's firewall ask about each new build."""
    return [str(gateway_exe()), "--local-only", "--data-dir", str(gateway_data_dir()),
            "--web", str(Path(__file__).resolve().parents[1] / "web")]


def gateway_name():
    return f"the gateway ({gateway_exe()})"
