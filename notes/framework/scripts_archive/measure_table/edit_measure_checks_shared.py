"""frontend/checks/page_logic_check.js for the units in the row labels when the channels share them (interfaces.md,
Section 9.4): in full scale the labels carry the unit and the cells hold the number only; with a calibration that
converts channel 1 and not channel 2 every cell has its unit slot. Run from the repository's root.
"""
from pathlib import Path

P = Path("frontend/checks/page_logic_check.js")
raw = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:90]
    s = s.replace(old, new)


rep('''const harmRows = () => [...elements["m-spec"].innerHTML.matchAll(/<td class="mt-label">Harmonic (\\d+)<\\/td>/g)]''',
    '''const harmRows = () => [...elements["m-spec"].innerHTML.matchAll(/<td class="mt-label">Harmonic (\\d+) \\(dBc\\)<\\/td>/g)]''')
rep('''/<td class="mt-label">Harmonic 3<\\/td><td class="num"><span class="mt-n">-<\\/span><span class="mt-u">dBc<\\/span>/''',
    '''/<td class="mt-label">Harmonic 3 \\(dBc\\)<\\/td><td class="num"><span class="mt-n">-<\\/span><\\/td>/''')
rep('''/<td class="mt-label">Tone 1<\\/td><td class="num"[^>]*><span class="mt-n">60.0<\\/span><span class="mt-u">Hz/''',
    '''/<td class="mt-label">Tone 1 \\(Hz\\)<\\/td><td class="num"[^>]*><span class="mt-n">60.0<\\/span>/''')
rep('''/<td class="mt-label">Tone 2<\\/td><td class="num"[^>]*><span class="mt-n">7000.0<\\/span><span class="mt-u">Hz/''',
    '''/<td class="mt-label">Tone 2 \\(Hz\\)<\\/td><td class="num"[^>]*><span class="mt-n">7000.0<\\/span>/''')
rep('''    const freq = (mtRows("m-wave").find(r => r.label === "Frequency") || {cells: [{}]}).cells[0].t;''',
    '''    const freq = (mtRows("m-wave").find(r => r.label === "Frequency (Hz)") || {cells: [{}]}).cells[0].t;''')
rep('''          /<td class="mt-label">Frequency<\\/td><td class="num" title="123456789.1 Hz">/''',
    '''          /<td class="mt-label">Frequency \\(Hz\\)<\\/td><td class="num" title="123456789.1 Hz">/''')
rep('''// The unit slot: as wide as the longest unit the settings give, here "dB re FS²/Hz" in full scale (12 characters), so
// a channel column of 10 + 1 + 12 = 23 characters.
check("in full scale the unit slot holds dB re FS²/Hz: channel columns of 23 characters", colsSmall.wave[1], 23, 0);
check("the units sit in their slots, the label without one (Level: dBFS, dBFS; 1 = yes)",
      (mtRows("m-spec").find(r => r.label === "Level") || {cells: []}).cells.map(c => c.u).join() === "dBFS,dBFS" ?
          1 : 0, 1, 0);''',
    '''// In full scale every channel shares each row's unit: the labels carry it, the cells have no unit slot, the label
// column is 13 characters and a channel's 10 + 1, so two channels take 35 characters (the side column holds them).
check(`in full scale the units are shared: label column 13 and channel columns 11 characters (${colsSmall.wave.join(", ")})`,
      colsSmall.wave.join() === "13,11,11" ? 1 : 0, 1, 0);
check("and the table is 35 characters wide", parseFloat(colsSmall.width), 35, 0);
check("the unit in the label, the cells without a slot (Level (dBFS); 1 = yes)",
      (() => { const r = mtRows("m-spec").find(x => x.label === "Level (dBFS)");
               return r && r.cells.length === 2 && r.cells.every(c => c.u === null); })() ? 1 : 0, 1, 0);''')
rep('''      /<td class="mt-label">Multitone TD\\+N<\\/td><td class="num"[^>]*><span class="mt-n">-70.0<\\/span><span class="mt-u">dB</''',
    '''      /<td class="mt-label">Multitone TD\\+N \\(dB\\)<\\/td><td class="num"[^>]*><span class="mt-n">-70.0<\\/span>/''')
rep('''      /<td class="mt-label">Crosstalk<\\/td>(<td class="num"[^>]*>.*?<\\/td>)*?<td class="num"[^>]*><span class="mt-n">-80.0<\\/span><span class="mt-u">dB</''',
    '''      /<td class="mt-label">Crosstalk \\(dB\\)<\\/td>(<td class="num"[^>]*>.*?<\\/td>)*?<td class="num"[^>]*><span class="mt-n">-80.0<\\/span>/''')
rep('''      /<td class="mt-label">Dynamic range, tone at -60 dBFS<\\/td><td class="num"><span class="mt-n">-<\\/span>/''',
    '''      /<td class="mt-label">Dynamic range, tone at -60 dBFS \\(dB\\)<\\/td><td class="num"><span class="mt-n">-<\\/span>/''')
# the mixed case: channel 1 converted, channel 2 in full scale
rep('''      mtCellsOf("m-spec", "Level").map(c => c.u).join() === "dBV,dBFS" ? 1 : 0, 1, 0);''',
    '''      mtCellsOf("m-spec", "Level").map(c => c.u).join() === "dBV,dBFS" ? 1 : 0, 1, 0);
check(`dBV, channels in different units: the labels carry none, every cell a unit slot of 12 characters for ` +
      `dB re FS\\u00b2/Hz, channel columns of 10 + 1 + 12 + 1 (${mtCols("m-wave").join(", ")})`,
      mtCols("m-wave").join() === "13,24,24" && mtRows("m-spec").every(r => r.cells.every(c => c.u !== null)) ? 1 : 0,
      1, 0);''')
P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", P)
