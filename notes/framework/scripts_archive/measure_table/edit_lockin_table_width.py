"""The Lock-in page's readout and statistics tables only as wide as their columns (the user: the readout table's
"Input, reference" column stretched across the panel, leaving an empty gap before "State"). The text columns get fixed
widths ("Input, reference" 20em with an ellipsis, its full text in the tooltip; the statistics' Unit 8em) and each table
the sum of its columns, so the rest of the panel stays free. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:60]); s = s.replace(old, new)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/web/lockin.html", [
("""                        <col><col style="width: 7.5em">""",
 """                        <col style="width: 20em"><col style="width: 7.5em">"""),
("""                            <col style="width: 12ch"><col style="width: 12ch"><col>""",
 """                            <col style="width: 12ch"><col style="width: 12ch"><col style="width: 8em">"""),
])
patch("frontend/web/lockin.css", [
("""table.li-read-table { min-width: 960px; }
table.li-stats-table { min-width: 500px; }""",
"""/* Each table is as wide as its columns (the sum of lockin.html's colgroup), not the panel's width, so no column
   stretches over the free room: the readout table 2.2em + 74ch + 8em + 20em + 7.5em, the statistics table
   2.2em + 48ch + 8em. */
table.li-read-table { width: calc(37.7em + 74ch); }
table.li-stats-table { width: calc(10.2em + 48ch); }"""),
])
