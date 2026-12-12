"""The merge of main's a29060a (the FRA page's foldable Coherence, SNR and Distortion panels) into sweep-harmonics,
resolved: fra_page_check.js keeps the branch's mock canvas, its record of fillText kept on whatever array the canvas
holds, since main's checks reset it by assignment;
fra.html takes the branch's Distortion heading (the sweep's paragraph, its Save CSV, the key "noise") with main's
minimize button after it; fra.js keeps both sides' new code, the branch's nearestIndex closed before main's folding
loop, which the shared closing brace ends. Argument: the repository root."""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def resolve(rel, choose):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    blocks = list(re.finditer(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", s, re.S))
    if len(blocks) != 1:
        raise SystemExit(f"{rel}: {len(blocks)} conflicts, not one")
    m = blocks[0]
    s = s[:m.start()] + choose(m.group(1), m.group(2)) + s[m.end():]
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("resolved", rel)


resolve("frontend/checks/fra_page_check.js", lambda ours, theirs: ours)
# then the record kept on whatever array the canvas holds now, as main's checks reset it by assignment
p = ROOT / "frontend/checks/fra_page_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
old = """            if (k === "fillText") return text => { texts.push(String(text)); };"""
new = """            // the texts drawn (the axis labels', the harmonics' marks), on whatever array the canvas holds now: a check
            // may reset it by assignment
            if (k === "fillText") return text => { (t.texts = t.texts || []).push(String(text)); };"""
if s.count(old) != 1:
    raise SystemExit("the mock's fillText not found once")
p.write_bytes((s.replace(old, new).replace("\n", "\r\n") if crlf else s.replace(old, new)).encode("utf-8"))
resolve("frontend/web/fra.html", lambda ours, theirs: ours + theirs.split("\n")[2] + "\n")
resolve("frontend/web/fra.js", lambda ours, theirs: ours + "}\n\n" + theirs)
