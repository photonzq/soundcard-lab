"""The FRA page's room decay plot named as the energy decay (Schroeder) curve, the user's wording, since "energy decay
curve" is the more familiar name to some: the band picker's label, the canvas's accessible name, the empty plot's
message, the Room acoustics tip (and both tips now say that the band energy the backward filter moves before the start
counts, plan Section 109), the code comments, interfaces.md Section 13.4 and frontend/README.md.
Each replacement must find its text exactly once. Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
EDITS = {
    "frontend/web/fra.html": [
        ('<label class="small fra-room-pick">Decay curve <select id="fra-room-band" aria-label="Band of the Schroeder '
         'decay curve"></select></label>',
         '<label class="small fra-room-pick">Energy decay (Schroeder) curve <select id="fra-room-band" '
         'aria-label="Band of the energy decay (Schroeder) curve"></select></label>'),
        ('<canvas id="fra-room-decay" aria-label="Schroeder decay curve against time"></canvas>',
         '<canvas id="fra-room-decay" aria-label="Energy decay (Schroeder) curve against time"></canvas>'),
        ("each filtered by a 3rd-order Butterworth band-pass on the time-reversed response so the filter's own decay falls "
         "before the start.",
         "each filtered by a 3rd-order Butterworth band-pass on the time-reversed response so the filter's own decay falls "
         "before the start; the band energy the filter moves before the start, the direct sound's, counts at the start."),
        ("Decay curve picks the band whose",
         "Energy decay (Schroeder) curve picks the band whose energy decay curve, also called the Schroeder curve,"),
        ("is filtered by an 8th-order Butterworth band-pass run on the time-reversed response, over the part the room "
         "parameters analyse,",
         "is filtered by an 8th-order Butterworth band-pass run on the time-reversed response, over the part the room "
         "parameters analyse and the energy the filter moves before its start,"),
    ],
    "frontend/web/fra.js": [
        ("let roomCursor = null;      // sample index into the selected band's Schroeder decay curve",
         "let roomCursor = null;      // sample index into the selected band's energy decay (Schroeder) curve"),
        ('        p.message(r?.message || "No decay curve");', '        p.message(r?.message || "No energy decay curve");'),
    ],
    "frontend/web/fra.css": [
        ("parameter table per band and the selected band's Schroeder decay. */",
         "parameter table per band and the selected band's energy decay (Schroeder) curve. */"),
    ],
    "notes/framework/interfaces.md": [
        ("band's Schroeder decay curve against time with a dashed marker",
         "band's energy decay (Schroeder) curve against time with a dashed marker"),
    ],
    "frontend/README.md": [
        ("together with the selected band's Schroeder decay curve and **Save CSV**",
         "together with the selected band's energy decay (Schroeder) curve and **Save CSV**"),
    ],
}
for rel, pairs in EDITS.items():
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: {s.count(old)} matches for {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
print("renamed")
