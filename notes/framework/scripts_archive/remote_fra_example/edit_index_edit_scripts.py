"""Adds the index rows of the archived one-off edit scripts: four after remote_fra_example/commit_no_output.py's row,
two after si_prefix/commit_si_rcl.py's."""
p = "README.md"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
groups = [
    ("| `remote_fra_example/commit_no_output.py` |", [
        ("remote_fra_example/edit_index_rows15.py", "Added `commit_rows15.py`'s row to this index."),
        ("remote_fra_example/edit_index_progress.py", "Added `commit_progress.py`'s row to this index and the "
         "progress example to the stand-in's mention."),
        ("remote_fra_example/edit_standin_no_output.py", "Added the no-output and external-mode cases to "
         "`standin_check.py`."),
        ("remote_fra_example/edit_index_no_output.py", "Added `commit_no_output.py`'s row to this index and the "
         "no-output cases to the stand-in's mention."),
    ]),
    ("| `si_prefix/commit_si_rcl.py` |", [
        ("si_prefix/edit_plan_1747_inline.py", "Turned plan Section 174.7's unnumbered display equation into inline "
         "math."),
        ("si_prefix/edit_plan_1747_move.py", "Moved Section 174.7, appended at the plan's end after Sections 175 and 176 "
         "had landed, to its place before Section 175."),
    ]),
]
lines = t.split(nl)
for anchor, rows in groups:
    assert sum(line.startswith(anchor) for line in lines) == 1, anchor
    i = next(k for k, line in enumerate(lines) if line.startswith(anchor))
    for j, (path, what) in enumerate(rows):
        assert f"`{path}`" not in t, path
        lines.insert(i + 1 + j, f"| `{path}` | {what} A one-off edit, run once in the folder it edits. | Historical |")
open(p, "w", encoding="utf-8", newline="").write(nl.join(lines))
print("ok")
