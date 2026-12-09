"""The documents after the user's decision that a square or pulse shows its volts as peak to peak: framework_plan.md
Section 29.8 and Table 57, interfaces.md Section 22.6, frontend/README.md. Every anchor is checked before any file is
written. Run from the repository root: python edit_docs_pulse_pp.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EDITS = {
    "notes/framework/framework_plan.md": [
        ("One point is left for the user: the engine's pulse of duty $d$ runs from $-2ad$ to $2a(1-d)$, so "
         "the level the page calls its peak, $K a$, is half its peak to peak, and its true peak is "
         "$2 K a \\max(d, 1-d)$.",
         "The engine's pulse of duty $d$ runs from $-2ad$ to $2a(1-d)$, so $K a$ is half its peak to peak and its "
         "true peak depends on the duty; a square or pulse therefore shows its peak to peak, $2 K a$ (the user: "
         "\"show p-p\")."),
        ("| A pulse's level on the Generator page | $K a$ called its peak (as built) | Half its peak to peak; its true "
         "peak is $2 K a \\max(d, 1-d)$, for example 360 mV for a 10 % pulse shown as 200 mV. Open |\n"
         "| | Its peak to peak, $2 K a$, or its true peak | Says what the pulse swings; what is played does not change |",
         "| A pulse's level on the Generator page | Its peak to peak, $2 K a$, in the field and the block's line. "
         "Decided | Says what the pulse swings whatever its duty; what is played does not change |\n"
         "| | $K a$ called its peak (as first built) | Set aside: half its peak to peak; the true peak, "
         "$2 K a \\max(d, 1-d)$, is 360 mV for a 10 % pulse shown as 200 mV |"),
    ],
    "notes/framework/interfaces.md": [
        ("and a maximum-length sequence ($a$) beside their peak $K a$, from the engine's waveforms",
         "and a maximum-length sequence ($a$) beside their peak $K a$, a square or pulse beside its peak to peak "
         "$2 K a$ (it runs from $-2ad$ to $2a(1-d)$), from the engine's waveforms"),
    ],
    "frontend/README.md": [
        ("a square, triangle, sawtooth or sequence in V peak with its rms beside it",
         "a triangle, sawtooth or sequence in V peak and a square or pulse in V peak to peak, each with its rms beside "
         "it"),
    ],
}
out = {}
for rel, edits in EDITS.items():
    t = (ROOT / rel).read_text(encoding="utf-8")
    for old, new in edits:
        if t.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {t.count(old)} times: {old[:80]!r}; nothing written")
        t = t.replace(old, new)
    out[rel] = t
for rel, t in out.items():
    (ROOT / rel).write_text(t, encoding="utf-8", newline="\n")
    print(f"{rel}: {len(EDITS[rel])} edits")
