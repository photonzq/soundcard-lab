"""The command line that starts the gateway for the live checks: the compiled gateway (gateway/, framework_plan.md
Section 36), the gateway program (gateway.exe on Windows, gateway on Linux) from SCM_GATEWAY_BIN when it names the
program or its folder, else from the gateway's preset builds in %LOCALAPPDATA%\\soundcard-gateway-build on Windows
(msvc-release, then msvc-debug) or ~/soundcard-gateway-build on Linux (linux-release, then linux-debug), as the
checks find the engine in soundcard-engine-build:

    python frontend/checks/lockin_end_to_end_check.py
    set SCM_GATEWAY_BIN=<another build folder>\\gateway.exe"""
import os
import sys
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


def gateway_command():
    """[executable, ...]: the gateway to start, without its --port argument, serving the pages of this checkout
    (frontend/web), whichever checkout the gateway was built from. --local-only: the checks open the page on this
    computer, and a gateway listening on the network (its default) makes Windows's firewall ask about each new build."""
    return [str(gateway_exe()), "--local-only", "--web", str(Path(__file__).resolve().parents[1] / "web")]


def gateway_name():
    return f"the gateway ({gateway_exe()})"
