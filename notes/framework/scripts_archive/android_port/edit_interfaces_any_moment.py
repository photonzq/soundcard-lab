"""Adds one paragraph at the end of Section 27.7 of the interface notes (notes/framework/interfaces.md), before Section
28: the three calls through which the app reports into libengine.so may come at any moment, before, during or after a
run, since the engine keeps the reports in static storage under a mutex (framework_plan.md, Section 159.32). Writes
nothing unless the anchor occurs once and the paragraph is absent; keeps the file's own line endings. Argument: the
repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
path = root / "notes" / "framework" / "interfaces.md"
text = path.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
t = text.replace("\r\n", "\n")

anchor = "\n\n## 28. The input's controls\n"
paragraph = (
    "\n\nThe three calls may come at any moment and from any thread: before `scm_engine_main` has started, while it "
    "runs, or\nafter it has returned. The engine keeps the reports and the output's device id in static storage under "
    "a mutex\n(`android_reports.cpp`), never in a run's state, so that no call depends on a run; the app's bridge finds "
    "the\nexports only once `libengine.so` is loaded, and reports nothing before that (framework_plan.md, Section "
    "159.32)."
)
marker = "The three calls may come at any moment"
if t.count(anchor) != 1:
    sys.exit(f"the anchor occurs {t.count(anchor)} times: nothing written")
if marker in t:
    sys.exit("the paragraph is there already: nothing written")
t = t.replace(anchor, paragraph + anchor)
path.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("interfaces.md: the paragraph added at the end of Section 27.7")
