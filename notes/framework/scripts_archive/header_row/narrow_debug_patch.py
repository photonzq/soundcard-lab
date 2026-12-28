"""Adds to header_narrow.py (make_header_narrow.py) a print of the messages' computed minimum width, their
--hdr-msgs-min, their computed `font`, the summary's --hdr-health-min and each message's box count and text, with a
status message shown: the probe that found the computed `font` empty in headless Edge (framework_plan.md, Section
68.8). Argument: the header_narrow.py to patch.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
t = p.read_text(encoding="utf-8")
t = t.replace("statusText: textWidth,", "statusText: textWidth, dbg: (() => { const m = q('.header-msgs'); "
              "return m ? [getComputedStyle(m).minWidth, m.style.getPropertyValue('--hdr-msgs-min'), "
              "getComputedStyle(m).font, q('#hdr-health').style.getPropertyValue('--hdr-health-min'), "
              "[...m.children].map(e => [e.id || e.className, e.getClientRects().length, "
              "e.textContent.trim().slice(0, 20)])] : null; })(),", 1)
a = '    check(f"{tag}: with a status message the summary\'s text is not cut", b["summaryCut"] is False,\n'
assert a in t
t = t.replace(a, '    print("DBG", json.dumps(b.get("dbg")))\n' + a)
p.write_text(t, encoding="utf-8")
print("ok")
