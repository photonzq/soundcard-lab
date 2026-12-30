"""Adds commit_no_output.py's index row after commit_progress.py's, and the no-output cases to the stand-in's mention."""
p = "README.md"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
old = "and a run that never ends cancelled after --timeout);"
new = ("and a run that never ends cancelled after --timeout), with the state's `fra_out` 0 both refusing to start and "
       "an external result ending them;")
anchor = "| `remote_fra_example/commit_progress.py` |"
row = ("| `remote_fra_example/commit_no_output.py` | The FRA examples' refusal to start with no output ticked on the FRA "
       "page and their guard against a result of the external mode (plan Section 50.11, the user's choice), with the "
       "stand-in check's cases and the examples' README, through `../si_prefix/commit_si_prefix.py`'s review and "
       "commit with its own lists of files. Run from the repository's root. | Historical |")
assert t.count(old) == 1 and t.count(anchor) == 1 and "remote_fra_example/commit_no_output.py" not in t
t = t.replace(old, new)
lines = t.split(nl)
i = next(k for k, line in enumerate(lines) if line.startswith(anchor))
lines.insert(i + 1, row)
open(p, "w", encoding="utf-8", newline="").write(nl.join(lines))
print("ok")
