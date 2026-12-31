"""The 3D waterfall window's WebGL glue, labels as page text, perspective view and camera cut out of waterfall.js once
they moved into the shared module wf3dview.js (framework_plan.md, Section 181.6): the lines from the heading of the
section "the drawing by WebGL2" up to, not including, the heading of "the side panel". Each heading must occur once,
in that order, and the block must hold the functions that moved (glApply to the dblclick handler); the file is written
with its own line endings.

Usage:  python cut_waterfall_glue.py <frontend/web/waterfall.js>
"""
import sys
from pathlib import Path

START = "// ---- the drawing by WebGL2 (framework_plan.md, Sections 156.11 to 156.13; wf3dgl.js) "
END = "// ---- the side panel "
MOVED = ["function glApply()", "function glFail()", "function glRenderer()", "function glFill(", "function glAdd(",
         "function drawGl(", "function labelAdd(", "function labelContext(", "function perspectiveTicks(",
         "function perspectiveEdges(", "function perspectiveSegments(", "function perspectiveLabels(",
         "function clampCamera(", "function showControls()", 'wfCanvas.addEventListener("dblclick"']


def main():
    path = Path(sys.argv[1])
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
    starts = [i for i, s in enumerate(lines) if s.startswith(START)]
    ends = [i for i, s in enumerate(lines) if s.startswith(END)]
    if len(starts) != 1 or len(ends) != 1 or not starts[0] < ends[0]:
        raise SystemExit(f"the two headings are not there once each, in order: {starts}, {ends}")
    block = "\n".join(lines[starts[0]:ends[0]])
    missing = [m for m in MOVED if m not in block]
    if missing:
        raise SystemExit(f"the block lacks {missing}: nothing cut")
    out = lines[:starts[0]] + lines[ends[0]:]
    text = "\n".join(out)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"cut lines {starts[0] + 1} to {ends[0]} ({ends[0] - starts[0]} lines) of {path.name}")


if __name__ == "__main__":
    main()
