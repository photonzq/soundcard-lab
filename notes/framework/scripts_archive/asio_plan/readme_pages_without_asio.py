"""This work's rows in the archive's index (scripts_archive/README.md), in the section of asio_plan/ (plan Section 110),
right after the row of commit_own_inserts.py, refusing unless that row occurs once and these rows are absent. Line ends
are kept as the index has them.

    python readme_pages_without_asio.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `asio_plan/commit_own_inserts.py` | Commits on main through a private index:"
ROWS = [
    "| `asio_plan/section110_22.md` | Plan Section 110.22 as inserted: builds without ASIO ask for no logo file, and the "
    "generator page's Margin bubble shows its two sentences on ASIO only while the device lists hold a driver or the "
    "output runs on one. | Plan |",
    "| `asio_plan/edit_pages_without_asio.py` | The edits of Section 110.22: the Settings dialog's logo named in "
    "`data-src` and copied into `src` when the logo first shows (`settings.js`); the Margin bubble's ASIO sentences in "
    "a hidden span that `generator.js` shows only with a driver listed or the output on one (`generator.html`, "
    "`generator.js`); the checks in `page_logic_check.js` (an element's `src` from its markup, 2 checks) and "
    "`generator_page_check.js` (7 checks). Exact replacements, each found once; a second run changes nothing. "
    "Argument: the repository's root, or a folder with the same relative paths. | Historical |",
    "| `asio_plan/append_110_22.py` | Inserts `section110_22.md` before Section 111, refusing unless Section 111's "
    "heading occurs once, 110.21 stands before it and 110.22 is absent. Argument: the plan's path. | Historical |",
    "| `asio_plan/readme_pages_without_asio.py` | These rows, after the row of `commit_own_inserts.py`. Argument: this "
    "index's path. | Historical |",
    "| `asio_plan/commit_pages_without_asio.py` | Commits Section 110.22 on a branch through a private index: each "
    "edited file's blob built from HEAD's text by the scripts above and taken only when it equals the working file, "
    "the new files from the working tree, the branch moved only from the HEAD it read; used on main and on "
    "android-port. Arguments: the repository's root, a private index, the branch. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `asio_plan/section110_22.md` |") for line in lines):
    sys.exit("the index holds this work's rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of commit_own_inserts.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of commit_own_inserts.py ({'CRLF' if crlf else 'LF'})")
