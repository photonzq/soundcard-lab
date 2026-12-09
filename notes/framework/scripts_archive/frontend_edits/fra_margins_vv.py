"""The FRA page's loop margins found on the gain in V/V once both factors are known (a loop gain is a ratio of
voltages; the FS/FS ratio is off by 20 log10(K_response / K_other)), on the FS/FS ratio otherwise and under sound
pressure, with the 0 dB line where they are found; and the Units bubble's sentence on them. Run from `frontend`."""
from pathlib import Path

p = Path("web/fra.js")
t = p.read_text(encoding="utf-8")
edits = [
    ("""// Eq. (82). A loop gain is a ratio of voltages, so where the two channels' factors differ the FS/FS ratio is off by
// 20 log10(K_response / K_other) and so would be its margins; the V/V gain gives the loop's own.
function marginsNow() {
    const setting = el("margins").value;
    if (!result || setting === "off" || levelMode()) return null;
    const rows = result.rows, db = gainScale(result).db;""",
     """// Eq. (82). A loop gain is a ratio of voltages, so where the two channels' factors differ the FS/FS ratio is off by
// 20 log10(K_response / K_other) and so would be its margins; the V/V gain gives the loop's own. A gain in Pa/V is not
// a loop gain, so under sound pressure the margins stay on the FS/FS ratio (marginsUnity).
const marginsShift = () => {
    const s = gainScale(result);
    return s.unit === "V/V" ? s.db : 0;
};
const marginsUnity = () => gainScale(result).db - marginsShift();
function marginsNow() {
    const setting = el("margins").value;
    if (!result || setting === "off" || levelMode()) return null;
    const rows = result.rows, db = marginsShift();"""),
    ("""// lies on the magnitude plot: 0, since the margins are found on the gain as shown (marginsNow).""",
     """// lies on the magnitude plot: 0 for a gain in V/V or FS/FS, on which the margins are found (marginsNow); the FS/FS
// ratio's 0 dB for a gain in Pa/V (marginsUnity)."""),
    ("""            drawMargins(p, item, margins, xpos, ypos, domain, 0);""",
     """            drawMargins(p, item, margins, xpos, ypos, domain, marginsUnity());"""),
]
for o, n in edits:
    assert t.count(o) == 1, o[:60]
    t = t.replace(o, n)
p.write_text(t, encoding="utf-8", newline="\n")
h = Path("web/fra.html")
s = h.read_text(encoding="utf-8")
o = "Loop margins are found on the gain in FS/FS, whose 0 dB is the dashed line."
n = ("Loop margins are found on the gain in V/V once both factors are known, since a loop gain is a ratio of voltages, "
     "and otherwise on the gain in FS/FS; their 0 dB is the dashed line.")
assert s.count(o) == 1
h.write_text(s.replace(o, n), encoding="utf-8", newline="\n")
print("ok")
