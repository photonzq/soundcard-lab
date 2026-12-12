"""generator_page_check.js: back in full scale the source's level field has max 0 and step "any" (it was 0.5; the
level fields take any value since the knob steps them by 0.01 dB and from their absolute form, pages_knob_forms.py).

Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend/checks/generator_page_check.js"
s = p.read_text(encoding="utf-8")
for a, b in [("back in full scale: '-20' with the page's limits, max 0 and step 0.5, nothing sent (1 = yes)",
              "back in full scale: '-20' with the page's limits, max 0 and any step, nothing sent (1 = yes)"),
             ('elements["d-level"].max === "0" && elements["d-level"].step === "0.5" &&',
              'elements["d-level"].max === "0" && elements["d-level"].step === "any" &&')]:
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:50]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="")
print("ok")
