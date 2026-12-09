"""Prints the flags of each point of the impedance page render check's simulated sweep (series mode, a loudspeaker-like
device behind 100 Ohm), to see which flag marks which point. It showed the first near-standard flag marking a 20 Ohm
device as near the open, which led to its present form (impedance_plan.md, Section 9.1).

    python impedance_flags_probe.py <path to the repository's frontend folder>"""
import asyncio
import sys
import tempfile
from pathlib import Path

FRONTEND = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND / "checks"))
import impedance_page_render_check as R  # noqa: E402
from scm_client import impedance as IM  # noqa: E402


async def main():
    gw, svc, _ = await R.simulated_service(Path(tempfile.mkdtemp()))
    a = svc.result_arrays
    for f, b in zip(a["f"], a["flags"]):
        print(f"{f:9.1f} {IM.flag_text(b)}")


asyncio.run(main())
