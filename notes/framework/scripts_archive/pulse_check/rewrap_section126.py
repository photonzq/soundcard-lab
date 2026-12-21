# After insert_section126.py: Section 126's first paragraph of 126.1 split the formula 2A(1 - d) across two lines and a
# line of 126.4 ran to 121 characters; both rewrapped, in section126.md and in the plan alike. Run from the repository
# root.
import pathlib

PAIRS = [
    ("The wave source's square (`wave_value` in `engine/src/generator.cpp`) is a pulse of duty $d$ with zero mean: $2A(1 -\n"
     "d)$ while the phase lies below $d$, $-2A d$ otherwise, $A$ being the level set. Each edge, the rising one at phase 0\n"
     "and the falling one at phase $d$,",
     "The wave source's square (`wave_value` in `engine/src/generator.cpp`) is a pulse of duty $d$ with zero mean:\n"
     "$2A(1 - d)$ while the phase lies below $d$, and $-2A d$ otherwise, $A$ being the level set. Each edge, the rising one\n"
     "at phase 0 and the falling one at phase $d$,"),
    ("edges' overshoots meet, at $1.168 \\times 2A = 2.34\\,A$ above its baseline. A square at 0 dBFS thus clips its overshoot at\n"
     "the output's level limit;",
     "edges' overshoots meet, at $1.168 \\times 2A = 2.34\\,A$ above its baseline. A square at 0 dBFS thus clips its\n"
     "overshoot at the output's level limit;"),
]
for name in ["notes/framework/scripts_archive/pulse_check/section126.md", "notes/framework/framework_plan.md"]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in PAIRS:
        if s.count(old) != 1:
            raise SystemExit(f"{name}: expected one match: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")
