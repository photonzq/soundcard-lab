"""Updates the remote_fra_example/ index row for the extended stand-in check and adds commit_progress.py's row."""
p = "README.md"
t = open(p, encoding="utf-8", newline="").read()
old = ("`standin_check.py` runs it against a stand-in for the three routes (a complete run with a partial result first, "
       "and a failed run);")
new = ("`standin_check.py` runs it against a stand-in for the three routes (a complete run with a partial result first, "
       "its CSV of every row, and a failed run), and `rest_fra_progress_example.py` against a stand-in that plays a run "
       "in time from its start (each point printed as it comes, another run's results passed over, a failed run, and a "
       "run that never ends cancelled after --timeout);")
row_after = "| `remote_fra_example/commit_rows15.py` |"
added = ("| `remote_fra_example/commit_progress.py` | The FRA example's CSV of every row and the second FRA example, "
         "`frontend/examples/rest_fra_progress_example.py`, with the stand-in check, the live check's runs, the package "
         "checks' lists, the examples' README and the notes (plan Section 50.11 and Table 303, interfaces.md Section 39), "
         "through `../si_prefix/commit_si_prefix.py`'s review and commit with its own lists of files. Run from the "
         "repository's root. | Historical |")
assert t.count(old) == 1 and t.count(row_after) == 1 and "commit_progress.py" not in t
t = t.replace(old, new)
nl = "\r\n" if "\r\n" in t else "\n"
lines = t.split(nl)
i = next(k for k, line in enumerate(lines) if line.startswith(row_after))
lines.insert(i + 1, added)
open(p, "w", encoding="utf-8", newline="").write(nl.join(lines))
print("ok")
