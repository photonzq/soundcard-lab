"""Appends this folder's section to the scripts index, refusing if it is already there; keeps the index's line ends.
Argument: the index's path.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
if "dsp_comments/comment_only_check.py" in t:
    sys.exit("refused: the section is already there")
nl = "\r\n" if "\r\n" in t else "\n"
rows = [
    "",
    "## The engine's DSP comments, citations and sources of constants (`dsp_comments/`)",
    "",
    "The comments were written into the engine's files by five reviewers working in parallel, each on its own files; "
    "the scripts below check and commit what they wrote.",
    "",
    "| Script | What it did | Status |",
    "|---|---|---|",
    "| `dsp_comments/comment_only_check.py` | Checks that edits to C and C++ files changed comments only: the text at a "
    "commit and on disk, both stripped of every comment (string, character and raw-string literals kept), compared token "
    "by token; also lines over 120 columns, a // comment ending in a backslash, new non-ASCII bytes and mixed line ends. "
    "Arguments: the repository root, the commit, the files. | Check |",
    "| `dsp_comments/comment_only_selftest.py` | The checker's self-test: a comment change passes, a code change and a "
    "change inside a string literal do not. | Check |",
    "| `dsp_comments/commit_paths.py` | Commits named files on main from their text as Python reads it (git here can read "
    "stale copies), through a private index read from HEAD, moving main only if it is still there; files given as "
    "insert-only must differ from HEAD by insertions alone; verifies each committed blob. Arguments: the repository root, "
    "the message's file, the repository's name and e-mail, then the files. | Reusable |",
    "| `dsp_comments/readme_dsp_comments.py` | This section. Argument: this index's path. | Historical |",
]
t = t.rstrip("\r\n") + nl + nl.join(rows) + nl
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(t)
print("section added")
