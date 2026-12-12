"""The measurements tables' units in the row label when every channel shares them (the user's choice after the render
in the 291 px side panel; interfaces.md, Section 9.4): frontend/web/app.js decides from the settings whether the
channels' units differ (mtMixed); if not, each row's label carries its unit, the cells hold the number only, the label
column is 13 characters and a channel's column 11, so two channels fit the panel; if they do, the labels carry none and
every cell has its unit slot, as before. Also the checks of page_logic_check.js for both cases.
Run from the repository's root:  python edit_measure_shared_units.py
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


patch("frontend/web/app.js", [
("""// ---- The measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// The two tables share one set of column widths that never depend on the values: a column of row labels, MT_LABEL
// characters of the monospaced font wide, its long labels wrapped, and one column per channel holding the value in
// MT_NUM characters, right-aligned, then a unit slot as wide as the longest unit the settings can give (mtUnitSlot).
// The widths change only with the channel count, the unit system and the calibration. A value is shown with its
// row's decimals, fewer while it needs more than MT_NUM characters, then in scientific notation (mtFit); its full
// value is the cell's tooltip. More channels than the panel holds scroll sideways, the labels staying in place.
const MT_LABEL = 24, MT_NUM = 10;""",
"""// ---- The measurements tables in a fixed layout (interfaces.md, Section 9.4) ----------------------------------------
// The two tables share one set of column widths that never depend on the values: a column of row labels, MT_LABEL
// characters of the monospaced font wide, its long labels wrapped, and one column per channel holding the value in
// MT_NUM characters, right-aligned, and a character of space. Where every channel shares each row's unit (mtMixed
// false: no calibration, or one that converts every channel alike) the unit is in the row's label; where the
// calibration gives the channels different units, each cell has a unit slot after its value, as wide as the longest
// unit the settings can give (mtUnitSlot), and the labels carry none. The widths change only with the channel count,
// the unit system and the calibration. A value is shown with its row's decimals, fewer while it needs more than MT_NUM
// characters, then in scientific notation (mtFit); its full value is the cell's tooltip. More channels than the panel
// holds scroll sideways, the labels staying in place. With the units in the labels two channels take 13 + 2 x 11 =
// 35 characters, which fit the main page's side column.
const MT_LABEL = 13, MT_NUM = 10;"""),
("""// The longest unit the tables can show with the settings in force, counting a prefix (mV, µV/√Hz) on the units that
// take one, so that a value moving between prefixes does not widen the slot.""",
"""// Whether the channels' units differ, from the settings alone: a channel's linear, level and density units.
function mtMixed(n) {
    const sig = c => [linUnit(c), lvlUnit(c), densUnit(c)].join("|");
    for (let c = 1; c < n; c++) if (sig(c) !== sig(0)) return true;
    return false;
}

// The longest unit the tables can show with the settings in force, counting a prefix (mV, µV/√Hz) on the units that
// take one, so that a value moving between prefixes does not widen the slot."""),
("""// One cell: {v, dec, unit} for a value, or {text, title, unit} for a short code; v null for none.
function mtCell(c) {
    const t = c.text !== undefined ? c.text : mtFit(c.v, c.dec);
    const unit = c.unit || "";
    const full = c.title !== undefined ? c.title :
        Number.isFinite(c.v) ? `${+c.v.toPrecision(10)}${unit ? " " + unit : ""}` : "";
    return `<td class="num"${full ? ` title="${full}"` : ""}><span class="mt-n">${t}</span>` +
        `<span class="mt-u">${unit}</span></td>`;
}""",
"""// One cell: {v, dec, unit} for a value, or {text, title, unit} for a short code; v null for none. With `slot` the
// unit follows in its slot; without, the row's label carries it.
function mtCell(c, slot) {
    const t = c.text !== undefined ? c.text : mtFit(c.v, c.dec);
    const unit = c.unit || "";
    const full = c.title !== undefined ? c.title :
        Number.isFinite(c.v) ? `${+c.v.toPrecision(10)}${unit ? " " + unit : ""}` : "";
    return `<td class="num"${full ? ` title="${full}"` : ""}><span class="mt-n">${t}</span>` +
        (slot ? `<span class="mt-u">${unit}</span>` : "") + "</td>";
}"""),
("""    const slot = mtUnitSlot(n), colCh = MT_NUM + 1 + slot;""",
 """    const mixed = mtMixed(n), slot = mixed ? mtUnitSlot(n) : 0, colCh = MT_NUM + 1 + (mixed ? slot + 1 : 0);"""),
("""    // A row: cellOf(x, c) gives channel c's cell from its measurement x (null where it has none).
    const row = (name, list, cellOf) => `<tr><td class="mt-label">${name}</td>` + Array.from({length: n}, (_, c) =>
        mtCell(cellOf(list[c] || null, c))).join("") + "</tr>";""",
"""    // A row: cellOf(x, c) gives channel c's cell from its measurement x (null where it has none). Its label carries
    // the unit where the channels share them, the cells where they do not.
    const row = (name, list, cellOf) => {
        const cells = Array.from({length: n}, (_, c) => cellOf(list[c] || null, c));
        const unit = cells.length ? cells[0].unit || "" : "";
        const label = !mixed && unit ? `${name} (${unit})` : name;
        return `<tr><td class="mt-label">${label}</td>` + cells.map(c => mtCell(c, mixed)).join("") + "</tr>";
    };"""),
])

patch("frontend/web/style.css", [
("""table.mtable .mt-u {
    display: inline-block;
    width: var(--mt-unit, 0ch);  /* the slot's width, set on the table by app.js (mtUnitSlot) */
    padding-left: 1ch;
    text-align: left;
}""",
"""table.mtable .mt-u {
    display: inline-block;
    width: var(--mt-unit, 0ch);  /* the slot's width, set on the table by app.js (mtUnitSlot) */
    padding-left: 1ch;
    text-align: left;
}

table.mtable td.num:not(:last-child), table.mtable th.num:not(:last-child) {
    padding-right: 1ch;  /* the space between two channels' columns, inside each column's width */
}"""),
])

# the checks: labels may now carry the unit, and a cell may have no unit slot
patch("frontend/checks/page_logic_check.js", [
("""function mtRows(id) {
    return [...elements[id].innerHTML.matchAll(/<tr><td class="mt-label">(.*?)<\\/td>(.*?)<\\/tr>/g)].map(r => ({
        label: r[1],
        cells: [...r[2].matchAll(/<td class="num"[^>]*><span class="mt-n">(.*?)<\\/span><span class="mt-u">(.*?)<\\/span><\\/td>/g)]
            .map(c => ({t: c[1], u: c[2]}))}));
}""",
"""function mtRows(id) {
    return [...elements[id].innerHTML.matchAll(/<tr><td class="mt-label">(.*?)<\\/td>(.*?)<\\/tr>/g)].map(r => ({
        label: r[1],
        cells: [...r[2].matchAll(/<td class="num"[^>]*><span class="mt-n">(.*?)<\\/span>(?:<span class="mt-u">(.*?)<\\/span>)?<\\/td>/g)]
            .map(c => ({t: c[1], u: c[2] === undefined ? null : c[2]}))}));
}"""),
("""function rowCells(id, name) {
    const m = /^(.*) \\((.*)\\)$/.exec(name);""",
"""function rowCells(id, name) {
    const shared = mtRows(id).find(r => r.label === name);  // the units shared, in the label
    if (shared) return shared.cells.map(c => c.t);
    const m = /^(.*) \\((.*)\\)$/.exec(name);"""),
])
