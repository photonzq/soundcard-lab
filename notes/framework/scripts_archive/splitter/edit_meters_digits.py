"""Meters: the digit size fitted from widths that do not follow the value or its prefix (ui_audit.md, LAY-2): the
number's width is its box's (fixed by the unit and the panel's decimals; fnum keeps it, LAY-1), the unit's that of the
longest unit the setting can show, a prefix counted on V and Pa. Run from the repository's root."""
from pathlib import Path
P = Path("frontend/web/meters.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
pairs = [
("""// The width in characters of the box valueBox gives (fnum in plot.js), for the panel's fitted size (MTR-9).
function valueChars(v, unit, digits) {
    const [int, signed] = UNIT_WIDTH[unit] || [4, true];
    return Math.max((signed ? 1 : 0) + int + (digits > 0 ? digits + 1 : 0), fixedText(v, digits).length);
}""",
"""// The width in characters of the box valueBox gives (fnum in plot.js), for the panel's fitted size (MTR-9): the box's
// own width, which fnum keeps whatever the value (a longer value is fitted in it; ui_audit.md, LAY-1), so that the
// digits keep their size as the values change.
function valueChars(unit, digits) {
    const [int, signed] = UNIT_WIDTH[unit] || [4, true];
    return Math.max(5, (signed ? 1 : 0) + int + (digits > 0 ? digits + 1 : 0));  // fnum's least box for a fitted value
}

// The width in characters of the unit for the panel's fitted size: the longest the setting can show, a prefix counted
// on volts and pascals (mV, mPa), so that a change of prefix does not change the digits' size (LAY-2).
function unitChars(p, shown) {
    if (p.unit === "ratio") return 0;
    return shown.length + (shown === "V" || shown === "Pa" ? 1 : 0);
}"""),
("""    const chars = `${valueChars(scaled, shown, p.digits)} ${unitText.length}`;
    if (p.chars !== chars) {
        p.chars = chars;
        const box = p.el.querySelector(".meter-value");
        box.style.setProperty("--num-ch", String(valueChars(scaled, shown, p.digits)));
        box.style.setProperty("--unit-ch", String(unitText.length));
    }""",
"""    const numCh = valueChars(shown, p.digits), unitCh = unitChars(p, shown), chars = `${numCh} ${unitCh}`;
    if (p.chars !== chars) {
        p.chars = chars;
        const box = p.el.querySelector(".meter-value");
        box.style.setProperty("--num-ch", String(numCh));
        box.style.setProperty("--unit-ch", String(unitCh));
    }"""),
]
for o, n in pairs:
    assert s.count(o) == 1, o[:60]
    s = s.replace(o, n)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
