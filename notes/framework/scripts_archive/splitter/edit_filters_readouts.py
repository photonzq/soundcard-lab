"""Filters readouts: the unit in each row's name, the two columns sharing it, and the values fitted to the 10
characters a column holds in the side bar (ui_audit.md, LAY-8; interfaces.md, Section 9.4): a settling time of 1.234 s
read "1234.567 ms", 11 characters, and spilled into the next column. Also the checks. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:60]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/web/filters.js", [
("""const fHz = f => fixedText(f, 1) + " Hz";
const fDb = v => (v === null || v === undefined || !isFinite(v) ? "-" : fixedText(v, 2) + " dB");
const fMs = s => (s === null || s === undefined || !isFinite(s) ? "-" : fixedText(s * 1e3, 3) + " ms");
const fPct = v => (v === null || v === undefined || !isFinite(v) ? "-" : fixedText(v, 2) + " %");""",
"""// The unit is in each row's name, the two columns sharing it, and each value is fitted to the 10 characters a column
// holds in the side bar (fitText: fewer decimals, then scientific notation; interfaces.md, Section 9.4; ui_audit.md,
// LAY-8).
const RO_CHARS = 10;
const fitRo = (v, dec) => (v === null || v === undefined || !isFinite(v) ? "-" : fitText(v, dec, RO_CHARS));
const fHz = f => fitRo(f, 1);
const fDb = v => fitRo(v, 2);
const fMs = s => (s === null || s === undefined || !isFinite(s) ? "-" : fitRo(s * 1e3, 3));
const fPct = v => fitRo(v, 2);"""),
])
patch("frontend/web/filters.html", [
('<tr><td title="Noise bandwidth">Noise bandwidth</td>', '<tr><td title="Noise bandwidth (Hz)">Noise bandwidth (Hz)</td>'),
('<tr><td title="Settles (80 dB)">Settles (80 dB)</td>', '<tr><td title="Settles to 80 dB (ms)">Settles to 80 dB (ms)</td>'),
('<tr><td title="Gain at the high-pass corner">At the high-pass corner</td>',
 '<tr><td title="Gain at the high-pass corner (dB)">At the high-pass corner (dB)</td>'),
('<tr><td title="Gain at the low-pass corner">At the low-pass corner</td>',
 '<tr><td title="Gain at the low-pass corner (dB)">At the low-pass corner (dB)</td>'),
('<tr><td title="The low-pass step\'s overshoot">Low-pass overshoot</td>',
 '<tr><td title="The low-pass step\'s overshoot (%)">Low-pass overshoot (%)</td>'),
('<tr><td title="The low-pass step\'s rise, 10 to 90 %">Low-pass rise, 10 to 90 %</td>',
 '<tr><td title="The low-pass step\'s rise, 10 to 90 % (ms)">Low-pass rise, 10 to 90 % (ms)</td>'),
(""".filter-readouts td:first-child { white-space: normal; }  /* fixed names: wrapping moves nothing */""",
 """.filter-readouts td:first-child { white-space: normal; }  /* fixed names: wrapping moves nothing */
.filter-readouts td.num { white-space: nowrap; overflow: hidden; }  /* values fitted (filters.js); a clip the last resort */"""),
])
patch("frontend/checks/filters_page_check.js", [
("""      ro("enbw-a") === "19980.5 Hz" && ro("settle-a") === "0.500 ms" && ro("hp-a") === "-3.01 dB" && ro("lp-a") === "-3.00 dB" &&
      ro("over-a") === "0.34 %" && ro("rise-a") === "0.018 ms" ? 1 : 0, 1, 0);""",
"""      ro("enbw-a") === "19980.5" && ro("settle-a") === "0.500" && ro("hp-a") === "-3.01" && ro("lp-a") === "-3.00" &&
      ro("over-a") === "0.34" && ro("rise-a") === "0.018" ? 1 : 0, 1, 0);
// LAY-8: the units in the rows' names, the values fitted to 10 characters
check("LAY-8: each row's name carries its unit (1 = Hz, ms, dB, dB, %, ms)",
      /Noise bandwidth \\(Hz\\)/.test(html) && /Settles to 80 dB \\(ms\\)/.test(html) && /high-pass corner \\(dB\\)</.test(html) &&
      /low-pass corner \\(dB\\)</.test(html) && /overshoot \\(%\\)</.test(html) && /10 to 90 % \\(ms\\)</.test(html) ? 1 : 0, 1, 0);
check(`LAY-8: a settling time of 1234.5678 s fitted to 10 characters, a decimal dropped ("${run("fMs(1234.5678)")}"; ` +
      "1 = 1234567.80)", run("fMs(1234.5678)") === "1234567.80" ? 1 : 0, 1, 0);"""),
("""      ro("lp-a") === "-" && ro("over-e") === "-" && ro("rise-a") === "-" && ro("hp-e") === "-3.01 dB" &&""",
 """      ro("lp-a") === "-" && ro("over-e") === "-" && ro("rise-a") === "-" && ro("hp-e") === "-3.01" &&"""),
])
