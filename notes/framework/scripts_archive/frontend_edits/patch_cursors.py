"""Cursor readouts on the main page: fixed-width fields, Hz only, ASCII (interfaces.md, Section 9)."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:60]!r}")
    s = s.replace(old, new)


rep('''const minus = t => t.replace(/-/g, "\\u2212");
const hzText = f => f >= 1000 ? (f / 1000).toPrecision(5) + " kHz" : f.toPrecision(4) + " Hz";
''', '''// Each number sits in a fixed-width box (fnum), frequencies always in hertz with one decimal, levels in dBFS with one
// decimal, so the readout holds still while the pointer moves; fields are separated by commas.
const hzField = f => fnum(f, 5, 1, false) + " Hz";
''')

rep('''    if (!hover || hover.plot !== "scope" || !scopeMap) { out.textContent = ""; return; }''',
    '''    if (!hover || hover.plot !== "scope" || !scopeMap) { out.innerHTML = ""; return; }''')
rep('''    const parts = [(t * xs).toFixed(Math.max(0, 3 - Math.floor(Math.log10(span * xs)))) + " " + xUnit,
                   v.toPrecision(4) + " FS"];''',
    '''    // The time takes its decimals from the span (fixed for one span), the values four decimals of full scale.
    const parts = [fnum(t * xs, 4, Math.max(0, 3 - Math.floor(Math.log10(span * xs))), true) + " " + xUnit,
                   fnum(v, 1, 4, true) + " FS"];''')
rep('''                parts.push(`Ch ${ch + 1} ${d[2 * i].toPrecision(4)} to ${d[2 * i + 1].toPrecision(4)}`);''',
    '''                parts.push(`Ch ${ch + 1} ${fnum(d[2 * i], 1, 4, true)} to ${fnum(d[2 * i + 1], 1, 4, true)}`);''')
rep('''                parts.push(`Ch ${ch + 1} ${d[i].toPrecision(4)}`);''',
    '''                parts.push(`Ch ${ch + 1} ${fnum(d[i], 1, 4, true)}`);''')

rep('''    if (!hover || hover.plot !== "spectrum" || !specMap) { out.textContent = ""; return; }''',
    '''    if (!hover || hover.plot !== "spectrum" || !specMap) { out.innerHTML = ""; return; }''')
rep('''    const parts = [hzText(fr), db.toFixed(1) + " dBFS"];''',
    '''    const parts = [hzField(fr), fnum(db, 3, 1, true) + " dBFS"];''')
rep('''            parts.push(`${ch === crossRow ? "Cross" : "Ch " + (ch + 1)} ${f.data[ch * f.points + i].toFixed(1)} dBFS`);''',
    '''            parts.push(`${ch === crossRow ? "Cross" : "Ch " + (ch + 1)} ${fnum(f.data[ch * f.points + i], 3, 1, true)} dBFS`);''')

rep('''    if (!hover || hover.plot !== "spectrogram" || !sgMap) { out.textContent = ""; return; }''',
    '''    if (!hover || hover.plot !== "spectrogram" || !sgMap) { out.innerHTML = ""; return; }''')
rep('''    const fr = ax.at(u), parts = [hzText(fr), (-age).toFixed(2) + " s"];''',
    '''    const fr = ax.at(u), parts = [hzField(fr), fnum(-age, 3, 2, true) + " s"];''')
rep('''        parts.push(sg.rows[slot * sg.bins + bin].toFixed(1) + " dBFS");''',
    '''        parts.push(fnum(sg.rows[slot * sg.bins + bin], 3, 1, true) + " dBFS");''')

old = '''    out.textContent = minus(parts.join(" · "));'''.replace("\n", nl)
if s.count(old) != 3:
    raise SystemExit(f"join found {s.count(old)} times")
s = s.replace(old, '''    out.innerHTML = parts.join(", ");''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
