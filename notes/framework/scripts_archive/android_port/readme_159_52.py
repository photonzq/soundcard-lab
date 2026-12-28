"""The rows of plan Section 159.52 (a release APK) in the archive's index, after the row of readme_rows_159_51.txt,
refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_52.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/readme_rows_159_51.txt` |"
ROWS = [
    "| `android_port/section159_52.md` | Plan Section 159.52 as committed: a release APK from `build_apk.sh` (the user's own key, no debug mode, stripped libraries with unstripped copies kept, a version code), the libraries' sizes at each strip level, and the choices S1, S2, V and K for the user. | Plan |",
    "| `android_port/insert_159_52.py` | Inserts `section159_52.md` at the end of Section 159, before Section 160, refusing unless 159.51 stands before it and 159.52 is absent. Argument: the plan's path. | Historical |",
    "| `android_port/readme_159_52.py` | These rows, after the row of `readme_rows_159_51.txt`. Argument: this index's path. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/section159_52.md` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of readme_rows_159_51.txt occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of readme_rows_159_51.txt ({'CRLF' if crlf else 'LF'})")
