"""The bubbles' text after the bug fixes: the FRA on the filtered input (the harmonics, the THD, the normalization, the
impulse), the lock-in's statistics kept while the output rate stays, and the meters' weightings at low sample rates;
in the pages and in definition_bubbles.py, whose texts the bubbles were made from. Run once; it stops at the first
anchor that is not found exactly once.

    python edit_bubbles_after_fixes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"
SRC = ROOT / "notes" / "framework" / "scripts_archive" / "frontend_edits" / "definition_bubbles.py"

FILTERED_NOTE = (" On the filtered input the harmonics are corrected for the filter at their own frequencies, and the THD "
                 "follows from the corrected 2nd to 4th harmonics, with the 5th as measured.")
IMPULSE_NOTE = (" On the filtered input the impulse is shown as measured, through the filter; its gated response "
                "(Impulse gate) is divided by the filter's response.")
GATE_NOTE = (" On the filtered input the gated response is divided by the filter's response as it was set for the "
             "measurement.")
STATS_OLD = ("The statistics start again at Clear, and at a Set or Off of any demodulator, which may change the output "
             "rate.")
STATS_NEW = ("The statistics start again at Clear, at a Set of the demodulator itself, and when the output rate changes, "
             "which a Set or Off of another demodulator can cause.")
METERS_OLD = "falls below it above (−11.8 dB at 20 kHz)."
METERS_NEW = ("falls below it above (−11.8 dB at 20 kHz); below a sample rate of 27.1 kHz the pole at 12.2 kHz takes the "
              "plain transform, which keeps the filter stable.")

PAGES = {
    "fra.html": [
        ("The response is measured on the input after the input filter (Filters page) and then divided by the filter's "
         "known response, so the result is the device's. THD+N stays as measured, since its harmonics are not kept "
         "apart.",
         "The response is measured on the input after the input filter (Filters page) and then divided by the filter's "
         "known response, so the result is the device's: with Normalize at 1 kHz relative to its value at 1 kHz. The "
         "harmonics are corrected at their own frequencies and the THD follows from the corrected 2nd to 4th (the 5th "
         "as measured). For the impulse methods the gated response is divided in the same way; the impulse itself is "
         "shown as measured."),
        ("no harmonic lies in band.</div>", "no harmonic lies in band." + FILTERED_NOTE + "</div>"),
        ("with two, the division above.</div>", "with two, the division above." + IMPULSE_NOTE + "</div>"),
        ("which removes the pure delay up to it.</span>", "which removes the pure delay up to it." + GATE_NOTE + "</span>"),
    ],
    "lockin.html": [(STATS_OLD, STATS_NEW)],
    "meters.html": [(METERS_OLD, METERS_NEW)],
}


def patch(p, pairs):
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


for page, pairs in PAGES.items():
    patch(WEB / page, pairs)

# the same in the bubbles' sources (their prose is wrapped over lines there)
patch(SRC, [
    ("""$0.245f_s$ no harmonic lies in band.\"\"\"""",
     """$0.245f_s$ no harmonic lies in band.""" + FILTERED_NOTE + "\"\"\""),
    ("""window. External trigger: with one input the impulse is the recorded response itself from the trigger sample on; with
two, the division above.\"\"\"""",
     """window. External trigger: with one input the impulse is the recorded response itself from the trigger sample on; with
two, the division above.""" + IMPULSE_NOTE + "\"\"\""),
    ("""peak, which removes the pure delay up to it.\"\"\"""",
     """peak, which removes the pure delay up to it.""" + GATE_NOTE + "\"\"\""),
    ("""The statistics start again at Clear, and at a Set or Off of any
demodulator, which may change the output rate.""", STATS_NEW),
    ("""falls below it above (−11.8 dB at 20 kHz).""", METERS_NEW),
])
print("done")
