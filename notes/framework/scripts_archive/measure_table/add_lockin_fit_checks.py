"""Checks of lockinFit (the Lock-in page's readout values kept to their columns, interfaces.md, Section 9.4) added to
frontend/checks/lockin_units_check.js before its summary line. Run from the repository's root."""
from pathlib import Path
P = Path("frontend/checks/lockin_units_check.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
ANCHOR = 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'
BLOCK = r'''// ---- the readout table's values kept to their columns (interfaces.md, Section 9.4) --------------------------------
// The columns' room less their space: R in dB and the phase 8 characters, the reference 10, the ENBW 9.
console.log("the readout values kept to their columns");
for (const [v, dec, max, want] of [[-28.63, 2, 8, "-28.63"], [148.9, 2, 8, "148.90"], [-1234.567, 2, 8, "-1234.57"],
                                   [1020, 4, 10, "1020.0000"], [192000.12345, 4, 10, "192000.123"],
                                   [0.781, 4, 9, "0.7810"], [12345.6789, 4, 9, "12345.679"],
                                   [123456789012, 4, 10, "1.2346e+11"], [-Infinity, 2, 8, "-inf"], [null, 2, 8, "-"]]) {
    const got = page(`lockinFit(${v}, ${dec}, ${max})[0]`);
    checkText(`lockinFit(${v}, ${dec}, ${max})`, got, want);
}
check("and the tooltip holds the value to ten significant figures (192000.1235)", Number(page("lockinFit(192000.12345, 4, 10)[1]")),
      192000.1235, 0);

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, BLOCK + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
