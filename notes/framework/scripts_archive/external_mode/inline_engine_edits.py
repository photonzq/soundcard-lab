"""The inline edits of the engine during the build of the external mode (framework_plan.md, Section 176.11), first run
as heredocs and kept here as they ran. Historical: each replacement matched exactly once in the file as it stood then.

Besides this script, one shell command renamed the free run's plan and publisher when the per-hit form came to share
them: sed -i -e 's/\\bFreePlan\\b/XPlan/g' -e 's/\\bpublish_free\\b/publish_x/g' engine/src/fra_run.cpp (run from the
repository's root). That command left the working copy's line endings as LF; the edit below wrote them back as CRLF.
Git stores LF either way.
"""
from pathlib import Path

# before it: the files' line endings counted, CRLF and LF (first run inline as python -c), which showed fra_run.cpp's
# working copy turned to LF by the sed command
for f in ["engine/src/fra_run.cpp", "engine/src/fra_run.h", "engine/src/xspectrum.cpp", "engine/src/xspectrum.h",
          "engine/apps/engine_main.cpp", "engine/diagnostics/dsp_checks.cpp", "engine/src/results_layout.h",
          "engine/src/live.h", "engine/diagnostics/layout_dump.cpp", "frontend/scm_client/layout.py",
          "notes/framework/scripts_archive/README.md"]:
    b = open(f, "rb").read()
    print(f, b.count(b"\r\n"), b.count(b"\n"))

# run_hits without the unused timeout flag: the loop's only other exit is the Trigger timeout
p = Path("engine/src/fra_run.cpp")
t = p.read_bytes().decode("utf-8")
edits = [
    ("    bool armed = false, timed_out = false;\n", "    bool armed = false;\n"),
    ("        if (Clock::now() >= deadline) {\n            timed_out = true;\n            break;\n        }\n",
     "        if (Clock::now() >= deadline) break;  // no hit within the Trigger timeout\n"),
    ("    } else {\n        (void)timed_out;\n        run.message = m > 0",
     "    } else {  // the Trigger timeout\n        run.message = m > 0"),
]
for old, new in edits:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
t = t.replace("\r\n", "\n").replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
b = p.read_bytes()
print("edited; CRLF", b.count(b"\r\n"), "LF", b.count(b"\n"))
