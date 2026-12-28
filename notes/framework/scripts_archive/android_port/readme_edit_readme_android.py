"""The rows of README.md's Android edit in the archive's index, after the row of readme_159_53.py,
refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_52.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/readme_159_53.py` |"
ROWS = [
    "| `android_port/edit_readme_android.py` | README.md names the Android app, as the user asked: the introduction, an Android line among the supported platforms, a quick start for the APK and the `android/` row of the layout; the user's disclaimer untouched. Exact replacements, a second run changes nothing. Argument: README.md's path. | Historical |",
    "| `android_port/readme_edit_readme_android.py` | This row and the one above, after the row of `readme_159_53.py`. Argument: this index's path. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/edit_readme_android.py` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of readme_159_53.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of readme_159_53.py ({'CRLF' if crlf else 'LF'})")
