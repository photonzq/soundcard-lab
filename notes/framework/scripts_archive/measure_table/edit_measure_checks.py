"""frontend/checks/page_logic_check.js for the measurements tables in a fixed layout (interfaces.md, Section 9.4): a
row's label no longer carries its unit; each cell holds the value and a unit slot. rowCells still takes a name
"Label (unit or unit)" and finds the row of that label whose cells' units are those named, returning each cell as the
page wrote it before (the unit appended only where the row's channels differ), so that the checks of physical units
keep their expectations; the checks that read the old markup directly read the new one.
Run from the repository's root:  python edit_measure_checks.py
"""
from pathlib import Path

P = Path("frontend/checks/page_logic_check.js")
raw = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


# the table's cells and rows as the page writes them now
HELPERS = r'''// The measurements tables in a fixed layout (interfaces.md, Section 9.4): a row is its label, then per channel the value
// and its unit slot. mtRows gives every row of a table as {label, cells: [{t, u}]}.
function mtRows(id) {
    return [...elements[id].innerHTML.matchAll(/<tr><td class="mt-label">(.*?)<\/td>(.*?)<\/tr>/g)].map(r => ({
        label: r[1],
        cells: [...r[2].matchAll(/<td class="num"[^>]*><span class="mt-n">(.*?)<\/span><span class="mt-u">(.*?)<\/span><\/td>/g)]
            .map(c => ({t: c[1], u: c[2]}))}));
}
const mtCellsOf = (id, label) => (mtRows(id).find(r => r.label === label) || {cells: []}).cells;
'''
rep('''console.log("physical units");''', HELPERS + '''console.log("physical units");''')

rep('''// The cells of a measurements row by its name (with its unit, as the page writes it), as text and as numbers.
function rowCells(id, name) {
    const re = new RegExp(`<tr><td>${name.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&")}</td>(.*?)</tr>`);
    const m = re.exec(elements[id].innerHTML);
    return m ? [...m[1].matchAll(/<td class="num">(.*?)<\\/td>/g)].map(x => x[1].replace(/<[^>]*>/g, "")) : [];
}''',
'''// The cells of a measurements row named "Label (unit)" or "Label (unit or unit)": the row of that label whose cells'
// units are the ones named (the units sit in the cells now, Section 9.4), each cell as the page wrote it before the
// fixed layout, the number alone, or with its unit where the row's channels differ in unit.
function rowCells(id, name) {
    const m = /^(.*) \\((.*)\\)$/.exec(name);
    const label = m ? m[1] : name, units = m ? m[2].split(" or ") : null;
    const row = mtRows(id).find(r => r.label === label && (!units ||
        (new Set(r.cells.map(c => c.u)).size === units.length && r.cells.every(c => units.includes(c.u)))));
    if (!row) return [];
    const same = new Set(row.cells.map(c => c.u)).size <= 1;
    return row.cells.map(c => same || c.t === "-" ? c.t : `${c.t} ${c.u}`);
}''')

# the old markup read directly
rep('''const harmRows = () => [...elements["m-spec"].innerHTML.matchAll(/<td>Harmonic (\\d+) \\(dBc\\)<\\/td>/g)].map(x => +x[1]);''',
    '''const harmRows = () => [...elements["m-spec"].innerHTML.matchAll(/<td class="mt-label">Harmonic (\\d+)<\\/td>/g)]
    .map(x => +x[1]);''')
rep('''/<td>Harmonic 3 \\(dBc\\)<\\/td><td class="num">-<\\/td>/.test(elements["m-spec"].innerHTML)''',
    '''/<td class="mt-label">Harmonic 3<\\/td><td class="num"><span class="mt-n">-<\\/span><span class="mt-u">dBc<\\/span>/
          .test(elements["m-spec"].innerHTML)''')
rep('''      elements["m-spec"].innerHTML.includes("Modulation (SMPTE, DIN)") &&
      elements["m-spec"].innerHTML.includes("60.0 and 7000.0") && elements["m-spec"].innerHTML.includes("0.0590") ? 1 : 0,''',
    '''      /<td class="mt-label">Intermodulation<\\/td><td class="num" title="Modulation \\(SMPTE, DIN\\)"><span class="mt-n">SMPTE\\/DIN<\\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Tone 1<\\/td><td class="num"[^>]*><span class="mt-n">60.0<\\/span><span class="mt-u">Hz/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Tone 2<\\/td><td class="num"[^>]*><span class="mt-n">7000.0<\\/span><span class="mt-u">Hz/
          .test(elements["m-spec"].innerHTML) && elements["m-spec"].innerHTML.includes("0.0590") ? 1 : 0,''')
rep('''      elements["m-spec"].innerHTML.includes("Multitone TD+N (dB)") && elements["m-spec"].innerHTML.includes("-70.0") ? 1 : 0, 1, 0);''',
    '''      /<td class="mt-label">Multitone TD\\+N<\\/td><td class="num"[^>]*><span class="mt-n">-70.0<\\/span><span class="mt-u">dB</
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);''')
rep('''      elements["m-spec"].innerHTML.includes("Crosstalk (dB)") && elements["m-spec"].innerHTML.includes("-80.0") ? 1 : 0, 1, 0);''',
    '''      /<td class="mt-label">Crosstalk<\\/td>(<td class="num"[^>]*>.*?<\\/td>)*?<td class="num"[^>]*><span class="mt-n">-80.0<\\/span><span class="mt-u">dB</
          .test(elements["m-spec"].innerHTML) ? 1 : 0, 1, 0);''')
rep('''      /<td>Intermodulation<\\/td><td class="num">-<\\/td>/.test(elements["m-spec"].innerHTML) &&
      /<td>Dynamic range, tone at -60 dBFS \\(dB\\)<\\/td><td class="num">-<\\/td>/.test(elements["m-spec"].innerHTML)''',
    '''      /<td class="mt-label">Intermodulation<\\/td><td class="num"><span class="mt-n">-<\\/span>/
          .test(elements["m-spec"].innerHTML) &&
      /<td class="mt-label">Dynamic range, tone at -60 dBFS<\\/td><td class="num"><span class="mt-n">-<\\/span>/
          .test(elements["m-spec"].innerHTML)''')
rep('''    const cells = id => [...elements[id].innerHTML.matchAll(/<td class="num">([^<]*)<\\/td>/g)].map(x => x[1]);''',
    '''    const cells = id => [...elements[id].innerHTML.matchAll(/<span class="mt-n">([^<]*)<\\/span>/g)].map(x => x[1]);''')

# the RMS level row is "RMS level" now (two rows named RMS would differ only by their units)
for old in ['cellNum("m-wave", "RMS (dBV or dBFS)", 0)']:
    rep(old, old.replace('"RMS (dBV or dBFS)"', '"RMS level (dBV or dBFS)"'))
# the unit of each channel's level cell: now its unit slot
rep('''      /dBV$/.test(rowCells("m-spec", "Level (dBV or dBFS)")[0]) &&
      /dBFS$/.test(rowCells("m-spec", "Level (dBV or dBFS)")[1]) ? 1 : 0, 1, 0);''',
    '''      mtCellsOf("m-spec", "Level").map(c => c.u).join() === "dBV,dBFS" ? 1 : 0, 1, 0);''')

P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", P)
