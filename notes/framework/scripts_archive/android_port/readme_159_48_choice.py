"""The rows of the user's choice for Section 159.48 and of the merge's scripts in the archive's index, after the row of
readme_rows_159_48.txt, refusing unless that row occurs once and these rows are absent. Line ends are kept as the
index has them.

    python readme_159_48_choice.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/readme_rows_159_48.txt` |"
ROWS = [
    "| `android_port/section159_48_choice.md` | The last paragraph of plan Section 159.48: the user chose L2, no "
    "instance lock on Android (one engine per app, a second engine from adb's shell stopped by the hub). | Plan |",
    "| `android_port/append_159_48_choice.py` | Adds that paragraph at the end of Section 159.48, refusing unless "
    "159.48 occurs once and the paragraph is absent. Argument: the plan's path. | Historical |",
    "| `android_port/readme_159_48_choice.py` | These rows, after the row of `readme_rows_159_48.txt`. Argument: this "
    "index's path. | Historical |",
    "| `android_port/commit_from_head.py` | Commits on a branch through a private index: new files whole from the "
    "working tree, and each named shared file as HEAD's text with one's own script run on it, taken only when it "
    "equals the working file; the new tree must differ from HEAD's in those paths alone, the branch moves only from "
    "the HEAD it read, and the checkout's index then takes the new blobs, its SHA-1 trailer checked. Arguments: the "
    "repository's root, a private index, the branch, a message file, then `new:<path>` or "
    "`built:<path>=<script>`. | Reusable |",
    "| `android_port/merge_prepare.py` | Builds the merge of android-port into main without moving any branch: "
    "`git merge-tree --write-tree` of the two tips, the three conflicts resolved as Section 159.48 proposes (each "
    "found exactly as expected, or nothing is made), the merge commit with main's tip as first parent through a "
    "private index, and on top of it the commit of the user's choice L2; prints both and writes them to a file. "
    "Arguments: the repository's root, a scratch folder. | Reusable |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/section159_48_choice.md` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of readme_rows_159_48.txt occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of readme_rows_159_48.txt ({'CRLF' if crlf else 'LF'})")
