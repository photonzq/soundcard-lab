r"""Plan Section 145.15: the user's choices on the cases of Section 145.14 (the spectrum's record lengths, the
spectrum's overlaps, the spectrum's averaging box without peak hold and the vector average, the main page's defaults
with nothing ticked), with what they fix for the engine's ranges and the page's controls. Inserted after Section 145.14
(before Section 146 if that is there); no new numbers. Runs after notes_correlation_page_build_cases.py; the file keeps
its line endings.

Usage: python notes_correlation_page_build_choices.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.15 " in plan:
    raise SystemExit("Section 145.15 is there already")
if "\n### 145.14 " not in plan:
    raise SystemExit("Section 145.14 is missing")

S = ["### 145.15 The user's choices: the spectrum's records, overlaps and averaging box, nothing ticked at first",
     wrap_md("The user chose, of the cases of Section 145.14:"),
     "\n".join(bullet(b) for b in [
         "**The spectrum's record lengths,** 1024 to 524 288 points in powers of two, which the engine's averager "
         "accepts and no other; at 48 kHz the circular estimator reaches 3.733 ms to 1.911 s and the linear one 21.31 "
         "ms to 10.92 s.",
         "**The spectrum's overlaps,** none, 50 %, 75 %, 87.5 %, 93.75 % and 96.875 %, for both estimators.",
         "**The spectrum's averaging box** without its peak hold and vector modes: Linear, until stopped; Linear, "
         "records; Linear, duration; Exponential, records; Exponential, seconds; None (the latest record); a count of "
         "records or seconds typed; Restart averaging and Stop averaging; and Skip clipped records.",
         "**The main page's defaults with nothing ticked:** 8192 points, the circular estimator, 50 % overlap and the "
         "latest record only; no entry ticked, so that the averager computes nothing until an entry is ticked; a cross "
         "entry's form plain when it is ticked; no offset for an output's pair.",
     ]),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.15 written")
