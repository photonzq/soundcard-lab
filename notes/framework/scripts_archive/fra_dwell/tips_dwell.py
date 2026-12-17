"""The information tips that described the dwell before plan Section 90, in frontend_edits/info_tips_texts_*.py:
- fra.html: fra-mag-help, fra-coherence-help, fra-snr-help: the window is the Minimum dwell or 16 periods of the step's
  own frequency, not of the lowest frequency played;
- impedance.html: imp-coherence-help: the same, not 16 periods of Start (Hz);
- sweeps.html: sw-help: the block lasts the Dwell or 16 periods of the step's lowest tone, and the refusal of a dwell
  of fewer than four periods is gone.
Then, from the repository root:
  python notes/framework/scripts_archive/frontend_edits/info_tips_apply.py . <the three texts modules>
      --only fra-mag-help,fra-coherence-help,fra-snr-help,imp-coherence-help,sw-help
Usage: python tips_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
TIPS = root / "notes/framework/scripts_archive/frontend_edits"


def edit(name, pairs):
    p = TIPS / name
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in pairs:
        if s.count(old) != count:
            raise SystemExit(f"{name}: {s.count(old)} occurrences, not {count}, of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(name, "edited;", "CRLF" if crlf else "LF")


edit("info_tips_texts_fra.py", [
    ("16 periods of the lowest frequency played if that is longer",
     "16 periods of the step's own frequency if that is longer", 3),
])

edit("info_tips_texts_impedance.py", [
    ("Minimum dwell (ms) or 16 periods of Start (Hz), whichever is longer,",
     "Minimum dwell (ms) or 16 periods of the step's own frequency, whichever is longer,", 1),
])

edit("info_tips_texts_sweeps.py", [
    ("""and lasts
Dwell (ms): $N$ frames of the Response input (and of the Reference input unless it is None), $N$
being Dwell times the sample rate $f_s$, which the input and the output must share.""",
     """and lasts
Dwell (ms) or 16 periods of the step's lowest tone, whichever is longer (of two tones the lower: for SMPTE, DIN and
AES17 the method's tone, or $f$ where that is lower; for CCIF $f$): $N$ frames of the Response input (and of the
Reference input unless it is None), $N$ being that time times the sample rate $f_s$, which the input and the output
must share.""", 1),
    (""", and the dwell must hold at least four periods of the lowest tone. A step whose""",
     """. A step whose""", 1),
])
