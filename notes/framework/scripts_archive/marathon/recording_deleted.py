"""framework_plan.md Section 41: the three-hour run's raw recording was deleted after the analysis, at the user's
request (Sections 41.4 and 41.5). Applies to the file named, keeping its line endings."""
import sys
from pathlib import Path
p = Path(sys.argv[1]); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("""The WAVs were removed after the check;
the raw recording (two sample files of 4.15 GB and two block files of 0.16 GB) stays in `~/soundcard-recordings` on the
test machine until the user deletes it.""",
     """The WAVs were removed after the check,
and the raw recording (two sample files of 4.15 GB and two block files of 0.16 GB) after the analysis, at the user's
request; the numbers behind the figures are in `scripts_archive/marathon/data/`."""),
    ("""| The default; about 8.3 GB, kept after the test until the user deletes them |""",
     """| The default; about 8.3 GB, deleted after the analysis |"""),
]
for o, n in pairs:
    assert s.count(o) == 1, o[:60]
    s = s.replace(o, n)
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", p)
