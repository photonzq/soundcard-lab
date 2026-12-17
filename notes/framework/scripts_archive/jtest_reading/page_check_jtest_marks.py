"""Page checks of the J-test's marks on the spectrum (interfaces.md, Section 18.1) in
frontend/checks/page_logic_check.js: after the readout with two lines above the floor, the page keeps the reading
(jtestMarks), and drawJtestMarks on a recording canvas draws 2 filled and 14 open triangles, the tip of line 47 at the
tone's level plus its expected dBc; with the J-test off the marks are gone. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "checks" / "page_logic_check.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "drawJtestMarks" in s:
    sys.exit("the marks' checks are there already")

after_rows = 'deliver(jtReadout({bits: 24, margin_db: 10, tone_hz: 12000, tone_dbfs: -3.01, rate_hz: 48000,\n                   lines: jLines.map('
marks = r'''// the marks on the spectrum: one triangle per line, filled where the line counts, its tip at the expected level
const markRec = {fills: 0, strokes: 0, path: [], tips: []};
const markCtx = {beginPath() { markRec.path = []; }, moveTo(x, y) { markRec.path.push([x, y]); },
                 lineTo(x, y) { markRec.path.push([x, y]); }, closePath() {},
                 fill() { markRec.fills++; markRec.tips.push(markRec.path[2]); },
                 stroke() { markRec.strokes++; markRec.tips.push(markRec.path[2]); }};
sandbox.__markP = {m: {l: 0, t: 0}, ph: 1000, ctx: markCtx};
run("drawJtestMarks(__markP, {fmin: 20, fmax: 24000}, f => f / 24, ch => db => -db)");
const tip47 = markRec.tips[8];  // the ninth line, k = 47, at 47 x 250 Hz
check(`the marks: 2 filled and 14 open triangles, line 47's tip at 11750 Hz and -(-3.01 - 171.9) (${markRec.fills} filled, ${markRec.strokes} open, tip ${tip47}; 1 = yes)`,
      markRec.fills === 2 && markRec.strokes === 14 && Math.abs(tip47[0] - 11750 / 24) < 1e-9 &&
      Math.abs(tip47[1] - 174.91) < 1e-9 ? 1 : 0, 1, 0);
'''
if s.count(after_rows) != 1:
    sys.exit("anchor for the marks' check not found once")
s = s.replace(after_rows, marks + after_rows)

off_anchor = 'check("J-test off in the state: the message hidden, no J-test rows (1 = yes)",\n      jmsg.hidden && !spec().includes("J-test") ? 1 : 0, 1, 0);\n'
if s.count(off_anchor) != 1:
    sys.exit("anchor for the off check not found once")
s = s.replace(off_anchor, off_anchor +
              'check("J-test off: no marks kept for the spectrum (1 = none)", run("jtestMarks") === null ? 1 : 0, 1, 0);\n')
if crlf:
    s = s.replace("\n", "\r\n")
path.write_bytes(s.encode("utf-8"))
print("marks' checks added")
