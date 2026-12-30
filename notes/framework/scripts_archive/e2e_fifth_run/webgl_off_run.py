"""Runs one of the render checks with WebGL turned off in its browser (--disable-3d-apis added to
scm_client.programs.BROWSER_FLAGS), so that a computer whose browser has WebGL2 can see the check's parts that need it
skipped with their reason rather than failed (framework_plan.md, Section 37.5, the fifth run).

    python webgl_off_run.py <repository root> <check name, e.g. capture_check> [the check's own arguments]
"""
import runpy
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
name = sys.argv[2]
checks = root / "frontend" / "checks"
sys.path.insert(0, str(root / "frontend"))
sys.path.insert(0, str(checks))
from scm_client import programs  # noqa: E402

programs.BROWSER_FLAGS.append("--disable-3d-apis")
sys.argv = [str(checks / f"{name}.py"), *sys.argv[3:]]
runpy.run_path(str(checks / f"{name}.py"), run_name="__main__")
