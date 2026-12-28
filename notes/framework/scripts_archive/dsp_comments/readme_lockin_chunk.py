"""The rows of fix_live_lockin_chunk.py and of this script, after readme_dsp_fixes.py's row, in the scripts index.
Refuses unless the anchor row occurs once; keeps the index's line ends. Argument: the index's path.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
key = "| `dsp_comments/readme_dsp_fixes.py` |"
if t.count(key) != 1 or "dsp_comments/fix_live_lockin_chunk.py" in t:
    sys.exit("refused: the anchor row is not there once, or the rows are already there")
end = t.index(nl, t.index(key)) + len(nl)
rows = [
    "| `dsp_comments/fix_live_lockin_chunk.py` | The lock-in stream's copy buffer made small and fixed, on the user's "
    "choice: kLockinWriteChunk = 4096 outputs (384 KiB) instead of 1b43e2e8's worst-case size (the input ring's capacity "
    "times 96 bytes, 50 MB at 48 kHz, 201 MB at 192 kHz), a longer batch written in parts with a block record each; "
    "with a `core_checks` check of a 48000-output batch. Run from the repository root. | Historical |",
    "| `dsp_comments/readme_lockin_chunk.py` | These rows. Argument: this index's path. | Historical |",
]
t = t[:end] + nl.join(rows) + nl + t[end:]
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(t)
print("rows added")
