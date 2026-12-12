"""The partial FRA results' section is interfaces.md Section 13.2 (Section 13 had only 13.1): the pointers written as
13.6 in the code, checks and these scripts renumbered.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
FILES = ["engine/apps/engine_main.cpp", "engine/src/fra_run.cpp", "gateway/checks/fra_check.cpp",
         "gateway/src/calibration.cpp", "gateway/src/fra.cpp", "gateway/src/fra_calc.h",
         "frontend/checks/fra_page_check.js", "frontend/scm_client/layout.py", "frontend/web/fra.js"] + \
        [f"notes/framework/scripts_archive/fra_live/{n}" for n in
         ("checks_gateway_partial.py", "checks_page_partial.py", "engine_partial.py", "gateway_partial.py",
          "page_partial.py")]
for rel in FILES:
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    n = s.count("Section 13.6")
    if n == 0:
        sys.exit(f"{rel}: no Section 13.6")
    p.write_text(s.replace("Section 13.6", "Section 13.2"), encoding="utf-8", newline="")
    print(rel, n)
