"""frontend/web/waterfall.html for framework_plan.md Section 172.7: the heading's mark "background subtracted" (its room
kept while hidden, slot-hidden; data-capture="off", since a picture names the subtraction on its Shown line) before the
gimbal's tools, and an item of the plot's information bubble on the background. Argument: the repository's root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend/web/waterfall.html"
raw = p.read_bytes()
if b"\0" in raw:
    raise SystemExit("a NUL byte (a stale read)")
t = raw.decode("utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")

MARK = ('<span id="wf-bg-mark" class="small accent-text slot-hidden" data-capture="off">background subtracted</span>'
        '<span class="zoom-tools">')
ITEM = ('One slice is taken every so many rows (One slice every).</span>'
        '<span class="info-item">• While the main page\'s spectrogram subtracts its background (its Bkg switch), the '
        'rows come with the background subtracted, and each slice keeps the form it came in: the mark background '
        'subtracted above the plot and the line under Clear say so, and in how many of the slices held where the '
        'stack holds both. Bottom then takes the main page\'s level at the background\'s 5th percentile, until the '
        'subtraction stops.</span>')

for old, new in [('<span class="zoom-tools">', MARK),
                 ('One slice is taken every so many rows (One slice every).</span>', ITEM)]:
    if t.count(old) != 1:
        raise SystemExit(f"the anchor occurs {t.count(old)} times: {old[:60]!r}")
    t = t.replace(old, new)
p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
print("written", p.name)
