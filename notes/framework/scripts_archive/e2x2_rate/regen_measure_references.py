"""Maintains the measurement references after the measurement band started above DC's main lobe (edit_measure_dc_lobe.py):
gateway/checks/data/main_measure.json written again from main_reference.py's measure_refs() (scm_client/measure.py).
The parts of main_reference.py that need the retired Python gateway (main_gateway.json, main_processing.json) are not
run: the band does not reach them. sweep_calc.json is maintained by regen_sweep_measure.py, because sweep_reference.py
needs the retired Python sweeper.
Argument: the repository root.

    python regen_measure_references.py <repository root>"""
import json
import runpy
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
TOOLS = ROOT / "notes" / "framework" / "scripts_archive" / "gateway_port" / "reference_tools"
DATA = ROOT / "gateway" / "checks" / "data"


def committed(rel):
    """The file as the branch's last commit has it (the reference before this change)."""
    out = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(ROOT), capture_output=True, check=True)
    return json.loads(out.stdout.decode("utf-8"))


def prune(new, old):
    """The committed reference old with the values new gives for the keys both have, at every level: the reference
    keeps its own keys (fields added for the gateway, such as the waveform's low and high on a short signal) and gains
    none that scm_client added since (spectrum.dim), so that only the values of this change move."""
    if isinstance(new, dict) and isinstance(old, dict):
        return {k: (prune(new[k], v) if k in new else v) for k, v in old.items()}
    if isinstance(new, list) and isinstance(old, list) and len(new) == len(old):
        return [prune(a, b) for a, b in zip(new, old)]
    return new


def main():
    sys.path.insert(0, str(ROOT / "frontend"))
    mod = runpy.run_path(str(TOOLS / "main_reference.py"), run_name="main_reference_part")
    meas = prune(mod["clean"](mod["measure_refs"]()), committed("gateway/checks/data/main_measure.json"))
    (DATA / "main_measure.json").write_text(json.dumps(meas), encoding="utf-8")
    print("main_measure.json written")


if __name__ == "__main__":
    main()
