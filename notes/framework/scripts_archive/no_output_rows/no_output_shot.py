"""A look at a row on with no output (framework_plan.md, Section 119) on the Generator page: runs
frontend/checks/generator_render_check.py with its stand-in state changed so that Source 1 is on with mask 0 (it
also plays on no output in the line of what plays), on ports of its own, and writes its screenshots to the folder
given. The render check's own counts of what plays are made for its unchanged state, so a failure among them here says
nothing of the change; the screenshot of the page is what this is for.

Usage: python no_output_shot.py <repository root> <out dir>"""
import json
import random
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, str(root / "frontend" / "checks"))
import generator_render_check as grc  # noqa: E402

_original = grc.state_message


def patched():
    s = json.loads(_original())
    s["sources"][0].update(on=True, playing=True, channels=0, applied_db=-20.0, message="playing")
    return json.dumps(s)


grc.state_message = patched
sys.argv = [sys.argv[0], "--out", out, "--port", str(random.randint(20000, 29999)),
            "--cdp-port", str(random.randint(30000, 39999))]
grc.main()
