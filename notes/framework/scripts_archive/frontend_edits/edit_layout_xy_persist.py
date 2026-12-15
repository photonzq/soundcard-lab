r"""The results layout's version 7 outside the engine (framework_plan.md, Section 76.7): frontend/scm_client/layout.py
(RESULTS_VERSION 7, MAX_RESULT_SLOTS 11, RES_XY_PERSIST and its slot), frontend/scm_client/results.py and
gateway/src/engine_link.cpp (an X-Y picture's values are bytes, as a persistence picture's are). Each anchor must
occur exactly once. Argument: the repository root.

    python edit_layout_xy_persist.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {rel}")


patch("frontend/scm_client/layout.py", [
    ("""RESULTS_VERSION = 6  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;""",
     """RESULTS_VERSION = 7  # the results mapping (kResultsLayoutVersion); 3 added slot 8, harmonics, and 48 meter columns;"""),
    ("""# 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), plan Section 57
MAX_RESULT_SLOTS = 10""",
     """# 6 carries the stepped-sine table in windows (FraResultInfo's first_column, columns and norm), plan Section 57
# 7 added slot 10, the X-Y picture (kind 11), after the others, plan Section 76.7
MAX_RESULT_SLOTS = 11"""),
    ("""RES_SCOPE_AVG, SCOPE_AVG_SLOT = 10, 9""",
     """RES_SCOPE_AVG, SCOPE_AVG_SLOT = 10, 9
# The X-Y picture (plan Section 76.7; interfaces.md, Section 33.5): slot 10, `xy_persist`, kind 11, one picture of
# bytes as a persistence picture's channel, PERSIST_INFO at byte 152; command 49 sets it.
RES_XY_PERSIST, XY_PERSIST_SLOT = 11, 10
CMD_XY_PERSIST_SET = 49
PERSIST_XY = 1 << 3"""),
])

patch("frontend/scm_client/results.py", [
    ("""            # max_points counts 32-bit units (Sections 16.3, 20.3 and 26.2). A persistence picture (kind 8) holds
            # bytes, four per 32-bit unit (Section 24): its values come as channels x (4 points) bytes.""",
     """            # max_points counts 32-bit units (Sections 16.3, 20.3 and 26.2). A persistence picture (kind 8) and the
            # X-Y picture (kind 11) hold bytes, four per 32-bit unit (Sections 24 and 33.5): their values come as
            # channels x (4 points) bytes."""),
    ("""            if kind == L.RES_PERSIST:""", """            if kind in (L.RES_PERSIST, L.RES_XY_PERSIST):"""),
])

patch("gateway/src/engine_link.cpp", [
    ("""        const uint64_t bytes = kind == RES_PERSIST ? 4 * n : (wide ? 8 : 4) * n;""",
     """        const uint64_t bytes = (kind == RES_PERSIST || kind == RES_XY_PERSIST) ? 4 * n : (wide ? 8 : 4) * n;"""),
])
