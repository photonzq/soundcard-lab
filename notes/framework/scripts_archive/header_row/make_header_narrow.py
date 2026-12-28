"""Writes header_narrow.py into the folder given: header_row_render_check.py cut down to the main page at 1024 and 800
px, importing zoom_render_check from the folder named by the environment variable HDR_CHECKS, so that the same check
runs on the working tree's frontend or on one exported from a commit (framework_plan.md, Section 68.7). Run in the
repository's root. Argument: the folder to write into. Then:

    HDR_CHECKS=<frontend/checks of the tree to check> python <folder>/header_narrow.py
"""
import re
import sys
from pathlib import Path

s = Path(sys.argv[1])
src = Path("frontend/checks/header_row_render_check.py").read_text(encoding="utf-8")
src = re.sub(r"PAGES = \[[^\]]*\]", 'PAGES = ["/"]', src, count=1, flags=re.S)
src = src.replace("for width in (1600, 1440, 1280):", "for width in (1024, 800):")
src = src.replace("import zoom_render_check as zr",
                  "import os\nsys.path.insert(0, os.environ['HDR_CHECKS'])\nimport zoom_render_check as zr")
(s / "header_narrow.py").write_text(src, encoding="utf-8")
print("ok")
