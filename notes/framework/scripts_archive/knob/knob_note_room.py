"""style.css: the knob dialog's status line given room of its own, 300 px wide and two lines high, wrapped instead of
cut with an ellipsis (the first screenshots cut "The tone is off: Start tone plays this frequency." at the dialog's
width); its height stays the same whatever it says, so that nothing below it moves.

Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend/web/style.css"
s = p.read_text(encoding="utf-8")
a = ".knob-note { min-height: 16px; max-width: 280px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }"
b = ".knob-note { width: 300px; height: 2.6em; margin: 6px 0 0; overflow: hidden; }  /* two lines of its own */"
if s.count(a) != 1:
    sys.exit("rule not found once")
p.write_text(s.replace(a, b), encoding="utf-8", newline="")
print("ok")
