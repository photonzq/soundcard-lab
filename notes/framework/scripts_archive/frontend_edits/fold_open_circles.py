"""The Impedance page's note "Points with a flag are drawn as open circles." moved from the cursor panel's heading
into the end of the coherence and flags bubble beside it (imp-coherence-help), as that bubble's author agreed. Run from
the repository root: python fold_open_circles.py ."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend" / "web" / "impedance.html"
t = p.read_text(encoding="utf-8")
old = ('negative resistance.</div><span class="small">Points with a flag are drawn as open circles.</span></div>')
new = 'negative resistance. Points with a flag are drawn as open circles.</div></div>'
if t.count(old) != 1:
    raise SystemExit(f"anchor found {t.count(old)} times; nothing written")
p.write_text(t.replace(old, new), encoding="utf-8", newline="\n")
print("done")
