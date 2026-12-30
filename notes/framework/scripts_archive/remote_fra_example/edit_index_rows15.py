"""Adds the index row of remote_fra_example/commit_rows15.py right after the remote_fra_example/ row."""
p = "README.md"
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
lines = t.split(nl)
idx = [i for i, line in enumerate(lines) if line.startswith("| `remote_fra_example/` |")]
assert len(idx) == 1
row = ("| `remote_fra_example/commit_rows15.py` | The REST live check's expectation of the stepped sine's rows raised "
       "from thirteen to fifteen once $H_\\mathrm{r}$'s gain and phase were added (plan Sections 50.11 and 175.8), "
       "committed through `../si_prefix/commit_si_prefix.py`'s review and commit with its own lists of files. Run "
       "from the repository's root. | Historical |")
assert "commit_rows15" not in t
lines.insert(idx[0] + 1, row)
open(p, "w", encoding="utf-8", newline="").write(nl.join(lines))
print("added after line", idx[0] + 1)
