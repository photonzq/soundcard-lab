"""The clients' copies of the results layout version 10 (recording.md, Section 7): the gateway's reader (engine_link.cpp) and the Python client (layout.py, results.py) take kind 12 as 64-bit values and twelve slots. Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])
def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
edit("gateway/src/engine_link.cpp", [
("""        const bool wide = kind == RES_LOCKIN || kind == RES_FILTER || kind == RES_HARMONICS;""",
 """        const bool wide = kind == RES_LOCKIN || kind == RES_FILTER || kind == RES_HARMONICS || kind == RES_REC_TRIGGER;"""),
])
edit("frontend/scm_client/layout.py", [
("""RESULTS_VERSION = 9  # the results mapping""", """RESULTS_VERSION = 10  # the results mapping"""),
("""# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
MAX_RESULT_SLOTS = 11""",
"""# 9 fills frames_held in the scope's pictures too, the traces the picture holds, plan Section 81
# 10 added slot 11, the recording trigger (kind 12, 64-bit values), after the others, recording.md Section 7
MAX_RESULT_SLOTS = 12"""),
])
edit("frontend/scm_client/results.py", [
("""            wide = kind in (4, 7, 9)""", """            wide = kind in (4, 7, 9, 12)  # lock-in, filter, harmonics, recording trigger"""),
])
print("ok")
