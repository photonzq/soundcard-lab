"""After fold_verbose_text.py: the Impedance page's warning line and symbols' heading as div elements with div bubbles.
A <ul> inside a <p> makes the HTML parser close the <p>, so the skipped steps' list fell out of its bubble and showed on
the page; the line now is a div, its text alone in the warning colour, and both bubbles are divs. Run from the
repository root: python fold_verbose_text_divs.py ."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "web" / "impedance.html"
t = p.read_text(encoding="utf-8")
EDITS = [
    ('<p class="small imp-defs-head"><span id="imp-defs-at">where (values at the cursor)</span>'
     '<button type="button" class="info" id="imp-defs-help-i" data-info="imp-defs-help" aria-label="Information" hidden>'
     '&#xE946;</button><span id="imp-defs-help" class="info-pop" popover="manual"></span></p>',
     '<div class="small imp-defs-head"><span id="imp-defs-at">where (values at the cursor)</span>'
     '<button type="button" class="info" id="imp-defs-help-i" data-info="imp-defs-help" aria-label="Information" hidden>'
     '&#xE946;</button><div id="imp-defs-help" class="info-pop" popover="manual"></div></div>'),
    ('<p class="small status-warning" id="imp-warn-line" hidden><span id="imp-warn-text"></span>'
     '<button type="button" class="info" id="imp-warn-help-i" data-info="imp-warn-help" aria-label="Information" '
     'hidden>&#xE946;</button><span id="imp-warn-help" class="info-pop" popover="manual"><ul id="imp-warnings" '
     'class="imp-warnings"></ul></span></p>',
     '<div class="small" id="imp-warn-line" hidden><span id="imp-warn-text" class="status-warning"></span>'
     '<button type="button" class="info" id="imp-warn-help-i" data-info="imp-warn-help" aria-label="Information" '
     'hidden>&#xE946;</button><div id="imp-warn-help" class="info-pop" popover="manual"><ul id="imp-warnings" '
     'class="imp-warnings"></ul></div></div>'),
]
for old, new in EDITS:
    if t.count(old) != 1:
        raise SystemExit(f"anchor found {t.count(old)} times: {old[:70]!r}; nothing written")
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("done")
