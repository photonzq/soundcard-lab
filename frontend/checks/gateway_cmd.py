"""The command line that starts a gateway for the live checks: the Python gateway (frontend/gateway.py), or the compiled
gateway (gateway/, framework_plan.md Section 36) when SCM_GATEWAY_BIN names its executable, so that every live check
runs against either one alike:

    set SCM_GATEWAY_BIN=<build folder>\\gateway.exe
    python frontend/checks/lockin_end_to_end_check.py"""
import os
import sys
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]


def gateway_command():
    """[executable, ...]: the gateway to start, without its --port argument."""
    exe = os.environ.get("SCM_GATEWAY_BIN", "")
    return [exe] if exe else [sys.executable, str(FRONTEND / "gateway.py")]


def gateway_name():
    return "the compiled gateway" if os.environ.get("SCM_GATEWAY_BIN") else "gateway.py"
