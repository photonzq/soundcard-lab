"""Meters, harmonics table in a fixed layout (ui_audit.md, LAY-3; interfaces.md, Section 9.4): column widths from the
cells' number boxes in characters of the monospaced font and a character of space, the table the sum of its columns;
the fundamental's unit in its heading where the channels share it, else a fixed slot after each value. Run from the
repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:60]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/web/meters.js", [
("""    const tone = `tone ${parseInt($("mt-harm-tone").value, 10) + 1}`;
    let html = "<tr><th>Channel</th><th class=\\"num\\">f (Hz)</th><th class=\\"num\\">Fundamental</th>" +""",
"""    const tone = `tone ${parseInt($("mt-harm-tone").value, 10) + 1}`;
    // the fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-3): each column as wide as its cells' number box
    // (fnum keeps its width) and a character of space, in characters of the monospaced font; the fundamental's unit in
    // its heading where every channel shares it, else in a slot after each value as wide as the longest unit
    const n = Math.max(1, chans.length || channels);
    const units = Array.from({length: n}, (_, ch) => CalUnits.offset(ch, "input") === null ? "dBFS" :
        CalUnits.levelUnit(ch, "input"));
    const shared = new Set(units).size === 1, slot = shared ? 0 : Math.max(...units.map(u => u.length)) + 1;
    const widths = [6, 9, 8 + slot, 8, 8, 8, 7, 7, 7, 7];
    table.style.width = `${widths.reduce((a, b) => a + b, 0)}ch`;
    const cols = "<colgroup>" + widths.map(w => `<col style="width: ${w}ch">`).join("") + "</colgroup>";
    const fund = shared ? `Fundamental (${units[0]})` : "Fundamental";
    let html = cols + "<tr><th>Channel</th><th class=\\"num\\">f (Hz)</th><th class=\\"num\\">" + fund + "</th>" +"""),
("""            `<td class="num">${fnum(lv, 3, 2, true)} ${unit}</td><td class="num">${fnum(h.phase_deg, 3, 2, true)}</td>` +""",
 """            `<td class="num">${fnum(lv, 3, 2, true)}${shared ? "" : `<span class="mt-harm-unit">${unit}</span>`}</td>` +
            `<td class="num">${fnum(h.phase_deg, 3, 2, true)}</td>` +"""),
])
patch("frontend/web/meters.html", [
("""#mt-harm-table { width: auto; }
#mt-harm-table td, #mt-harm-table th { padding-right: 16px; }""",
"""/* The harmonics table in a fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-3): the widths meters.js sets in
   characters of the monospaced font, a character of space in each; the headings and the channel names in the system
   font, wrapped; a value that the box cannot hold is fitted in it (fnum), and a cell clips as the last resort. */
#mt-harm-table { table-layout: fixed; font-family: var(--mono); }
#mt-harm-table td, #mt-harm-table th { padding: 0 1ch 0 0; }
#mt-harm-table th, #mt-harm-table td:not(.num) { font-family: var(--sans); }
#mt-harm-table td.num { white-space: nowrap; overflow: hidden; }
#mt-harm-table .mt-harm-unit { padding-left: 1ch; }"""),
])
