"""One-off edit of frontend/web/fra.js, already applied (first run inline as a heredoc; kept here as run): the
magnitude's, the phase's and the group delay's pictures' "Shown:" lines gain estimatorsText(), the line styles of a
measurement with a reference input (H1 solid, H2 dashed and, where a measurement drawn has it, Hr dotted; plan
Section 175.7). A second run stops at the first edit, whose old text is gone.
Run from the repository's root:  python notes/framework/scripts_archive/hr_estimator/edit_fra_shown_parts.py
"""
from pathlib import Path

p = Path("frontend/web/fra.js")
s = p.read_text(encoding="utf-8")
edits = [
    ('        return [...drawnParts(), (linear ? "linear" : "dB") + ", " + smoothText(),',
     '        return [...drawnParts(), estimatorsText(), (linear ? "linear" : "dB") + ", " + smoothText(),'),
    ('    phase: () => [...drawnParts(), PHASE_VIEWS[el("phase-kind").value] || "",',
     '    phase: () => [...drawnParts(), estimatorsText(), PHASE_VIEWS[el("phase-kind").value] || "",'),
    ('    delay: () => [...drawnParts(), "from the " + (PHASE_VIEWS[el("phase-kind").value] || "measured phase"),',
     '    delay: () => [...drawnParts(), estimatorsText(), "from the " +\n'
     '                  (PHASE_VIEWS[el("phase-kind").value] || "measured phase"),'),
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit(f"old text not found once: {old[:60]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("edited")
