"""The command line that starts the gateway for the live checks: the compiled gateway (gateway/, framework_plan.md
Section 36), gateway.exe from SCM_GATEWAY_BIN when it names the program or its folder, else from the gateway's preset
builds in %LOCALAPPDATA%\\soundcard-gateway-build (msvc-release, then msvc-debug), as the checks find the engine in
soundcard-engine-build:

    python frontend/checks/lockin_end_to_end_check.py
    set SCM_GATEWAY_BIN=<another build folder>\\gateway.exe"""
import os
from pathlib import Path


def gateway_exe():
    """The gateway program the checks start; FileNotFoundError when there is none."""
    env = os.environ.get("SCM_GATEWAY_BIN", "")
    if env:
        p = Path(env)
        p = p / "gateway.exe" if p.is_dir() else p
        if p.is_file():
            return p
        raise FileNotFoundError(f"SCM_GATEWAY_BIN names {env}, where there is no gateway.exe")
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-gateway-build"
    for preset in ("msvc-release", "msvc-debug"):
        p = root / preset / "gateway.exe"
        if p.is_file():
            return p
    raise FileNotFoundError("gateway.exe not found: build the gateway with its presets (README.md) or set "
                            "SCM_GATEWAY_BIN")


def gateway_command():
    """[executable, ...]: the gateway to start, without its --port argument, serving the pages of this checkout
    (frontend/web), whichever checkout the gateway was built from."""
    return [str(gateway_exe()), "--web", str(Path(__file__).resolve().parents[1] / "web")]


def gateway_name():
    return f"the gateway ({gateway_exe()})"
