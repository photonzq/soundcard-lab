"""The Node page checks that run the main page, the Generator page and the Lock-in page whole load knob.js before the
page's script, as the pages do (generator_page_check.js, page_logic_check.js, lockin_units_check.js).

Argument: the repository root.
"""
import sys
from pathlib import Path

C = Path(sys.argv[1]) / "frontend/checks"
for name, old, new in [
    ("generator_page_check.js", '"fftdialog.js", "filterblocks.js"', '"fftdialog.js", "knob.js", "filterblocks.js"'),
    ("page_logic_check.js", '"fftdialog.js", "app.js"', '"fftdialog.js", "knob.js", "app.js"'),
    ("lockin_units_check.js", 'for (const f of ["units.js", "replies.js", "lockin.js"])',
     'for (const f of ["units.js", "replies.js", "knob.js", "lockin.js"])'),
]:
    p = C / name
    s = p.read_text(encoding="utf-8")
    if s.count(old) != 1:
        sys.exit(f"{name}: not found once")
    p.write_text(s.replace(old, new), encoding="utf-8", newline="")
    print("patched", name)
