"""The Lock-in page's readout and statistics tables in a fixed layout that holds their values (interfaces.md, Section
9.4): the columns were sized in characters of the system font while the numbers are drawn in the wider monospaced
font, less 8 px of padding, so a value of scientific notation ran into its neighbour. Now both tables take the
monospaced font for their widths (the headings and text cells keep the system font), each value column is as wide as
its widest format plus one character of space, and the values without a fixed width (R in dB, the phase, the
reference and the ENBW) are fitted to their columns as the main page's measurements are (lockinFit: fewer decimals,
then scientific notation), the full value in the cell's tooltip.
Run from the repository's root:  python edit_lockin_tables.py
"""
from pathlib import Path


def patch(path, pairs):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:70])
        s = s.replace(old, new)
    p.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("patched", path)


patch("frontend/web/lockin.html", [
("""                        <col style="width: 2.2em"><col style="width: 9.5ch"><col style="width: 8.5ch">
                        <col style="width: 8ch"><col style="width: 10.5ch"><col style="width: 10.5ch">
                        <col style="width: 10ch"><col style="width: 9.5ch"><col style="width: 6.5em">
                        <col><col style="width: 7.5em">""",
"""                        <col style="width: 2.2em"><col style="width: 11ch"><col style="width: 9ch">
                        <col style="width: 9ch"><col style="width: 12ch"><col style="width: 12ch">
                        <col style="width: 11ch"><col style="width: 10ch"><col style="width: 8em">
                        <col><col style="width: 7.5em">"""),
("""                            <col style="width: 2.2em"><col style="width: 11ch"><col style="width: 11ch">
                            <col style="width: 11ch"><col style="width: 11ch"><col>""",
"""                            <col style="width: 2.2em"><col style="width: 12ch"><col style="width: 12ch">
                            <col style="width: 12ch"><col style="width: 12ch"><col>"""),
])

patch("frontend/web/lockin.css", [
("""table.li-read-table, table.li-stats-table { table-layout: fixed; }
table.li-read-table { min-width: 780px; }
table.li-stats-table { min-width: 460px; }""",
"""/* The readout and statistics tables in a fixed layout that holds their values (interfaces.md, Section 9.4): the column
   widths of lockin.html are in characters of the monospaced font, in which the numbers are drawn, each value column
   as wide as its widest format (11 characters for -1.2345e-06) and one character of space; the headings and the text
   cells keep the system font. A value cell never spills into its neighbour (lockinFit keeps the values to their
   columns; overflow is clipped as a last resort). */
table.li-read-table, table.li-stats-table { table-layout: fixed; font-family: var(--mono); }
table.li-read-table th, table.li-stats-table th,
table.li-read-table td:not(.num), table.li-stats-table td:not(.num) { font-family: var(--sans); }
table.li-read-table td, table.li-read-table th, table.li-stats-table td, table.li-stats-table th { padding: 0 1ch 0 0; }
table.li-read-table td.num, table.li-stats-table td.num { white-space: nowrap; overflow: hidden; }
table.li-read-table td:nth-child(9) { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
table.li-read-table { min-width: 960px; }
table.li-stats-table { min-width: 500px; }"""),
])

patch("frontend/web/lockin.js", [
("""// The readout table: one row per demodulator that is on,""",
"""// A value kept to `max` characters, its column's width less its space (interfaces.md, Section 9.4): its decimals,
// fewer while it is too long, then scientific notation; [text, full value] for the cell and its tooltip.
function lockinFit(v, dec, max) {
    if (v === null || v === undefined || Number.isNaN(v)) return ["-", ""];
    let d = dec, t = fixedText(v, d);
    while (t.length > max && d > 0) t = fixedText(v, --d);
    if (t.length > max) t = sciText(v, Math.max(0, max - 6 - (v < 0 ? 1 : 0)));
    return [t, Number.isFinite(v) ? String(+v.toPrecision(10)) : ""];
}

// The readout table: one row per demodulator that is on,"""),
("""        const desc = describe(j);
        const cells = [[`${j + 1}`, ""], [val(v.r), "num"], [val(fixedText(u.db(d.r), 2)), "num"],
                       [val(fixedText(deg(u.phase(d.phase)), 2)), "num"], [val(v.x), "num"], [val(v.y), "num"],
                       [val(fixedText(d.ref_hz, 4)), "num"],
                       [val(fixedText(d.enbw, 4)), "num"],
                       [v.unit, ""],""",
"""        const desc = describe(j);
        // the columns' room (lockin.html, less a character of space): R in dB 8, the phase 8, the reference 10, the ENBW
        // 9; R, X and Y keep their own fixed width (sciText, 11 characters at most, or five significant digits)
        const fit = (x, dec, max) => { const [t, full] = lockinFit(x, dec, max); return [val(t), "num", full]; };
        const cells = [[`${j + 1}`, ""], [val(v.r), "num"], fit(u.db(d.r), 2, 8),
                       fit(deg(u.phase(d.phase)), 2, 8), [val(v.x), "num"], [val(v.y), "num"],
                       fit(d.ref_hz, 4, 10), fit(d.enbw, 4, 9),
                       [v.unit, "", v.unit],"""),
])
