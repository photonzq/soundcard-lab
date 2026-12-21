# After insert_section126_7.py: one line of Section 126.7's first paragraph ran to 124 characters; rewrapped in
# section126_7.md and the plan alike, no formula or code span split. Run from the repository root.
import pathlib

OLD = ("48 kHz, harmonic 25 at 24 925 Hz folds to $48\\,000 - 24\\,925 = 23\\,075$ Hz at $1/25$ of the fundamental, $-28.0$ dB,\n"
       "and the folded harmonics fill the whole band down to about $-85$ dB (Figure 383, `scripts_archive/pulse_check/why_blep.py`).\n"
       "In the time domain")
NEW = ("48 kHz, harmonic 25 at 24 925 Hz folds to $48\\,000 - 24\\,925 = 23\\,075$ Hz at $1/25$ of the fundamental, $-28.0$ dB,\n"
       "and the folded harmonics fill the whole band down to about $-85$ dB (Figure 383,\n"
       "`scripts_archive/pulse_check/why_blep.py`). In the time domain")
for name in ["notes/framework/scripts_archive/pulse_check/section126_7.md", "notes/framework/framework_plan.md"]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    if s.count(OLD) != 1:
        raise SystemExit(f"{name}: the line is not there once")
    p.write_text(s.replace(OLD, NEW), encoding="utf-8", newline="")
    print(name, "rewrapped")
