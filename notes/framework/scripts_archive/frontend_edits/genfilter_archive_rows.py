r"""Adds the rows of genfilter_field_names.py and of this script to ../README.md and writes both with CRLF line endings,
as the worktree checks text out. Usage: python genfilter_archive_rows.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
HERE = ROOT / "notes/framework/scripts_archive/frontend_edits"
ROWS = [
    "| `frontend_edits/genfilter_field_names.py` | `frontend/scm_client/genfilter.py`: a field that is no number named in "
    "words in the refusal; `frontend/checks/genfilter_check.py`: the phase compared within the plots' six significant "
    "digits. Argument: the repository root. | Historical |",
    "| `frontend_edits/genfilter_archive_rows.py` | Added the row above and its own, and wrote both scripts with CRLF line "
    "endings. Argument: the repository root. | Historical |",
]
for name in ("genfilter_field_names.py", "genfilter_archive_rows.py"):
    p = HERE / name
    raw = p.read_bytes().decode("utf-8")
    p.write_bytes(raw.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
readme = ROOT / "notes/framework/scripts_archive/README.md"
raw = readme.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
assert "genfilter_archive_rows.py" not in t
t = t.rstrip("\n") + "\n" + "\n".join(ROWS) + "\n"
readme.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("rows added")
