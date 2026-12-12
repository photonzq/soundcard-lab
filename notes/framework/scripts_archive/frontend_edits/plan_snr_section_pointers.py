"""Correct the section pointers of plan Section 43 (the FRA's signal-to-noise ratio): the frequency-response
measurements are described in interfaces.md, Section 13; the main page's SNR and the sweep's harmonics in plan
Section 21. Edits only lines after the heading of Section 43; prints each change.
Run:  python plan_snr_section_pointers.py <path to framework_plan.md>
"""
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")
head = "## 43. The signal-to-noise ratio of a measured frequency response"
cut = text.index(head)
before, section = text[:cut], text[cut:]
end = section.index("\n## References")
body, rest = section[:end], section[end:]

changes = [
    ("the coherence of Section 13,", "the coherence of interfaces.md, Section 13,"),
    ("from the spectrum (Section 18)", "from the spectrum (Section 21)"),
    ("with Hann weights (Section 13, `fra_stepped_point`", "with Hann weights (interfaces.md, Section 13, `fra_stepped_point`"),
    ("lowest frequency, Section 13)", "lowest frequency, `prepare_steps` in `engine/src/fra_run.cpp`)"),
    ("divided as a whole record (Section 13, `fra_sweep_deconvolve`)",
     "divided as a whole record (interfaces.md, Section 13, `fra_sweep_deconvolve`)"),
    ("harmonics lie before the origin (Section 20)", "harmonics lie before the origin (Section 21)"),
    ("(`fra_impulse_gate`, Section 13)", "(`fra_impulse_gate`, interfaces.md, Section 13)"),
]
for old, new in changes:
    count = body.count(old)
    if count != 1:
        raise SystemExit(f"expected one '{old}', found {count}")
    body = body.replace(old, new)
    print("changed:", old, "->", new)
path.write_text(before + body + rest, encoding="utf-8", newline="")
