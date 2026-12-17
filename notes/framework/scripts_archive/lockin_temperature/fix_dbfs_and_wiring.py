"""Corrections after Section 8 was committed: the second record's levels in dBFS were printed and written without the
note's convention of a full-scale sine at 0 dBFS (20 log10 R instead of 20 log10(R sqrt 2), 3.01 dB too low), in
../lockin_temperature.py and in gain_stability.md, Section 8.1; Section 8.1 now gives the wiring as described for the
record and compares its levels with the first record's (compare_record_levels.py), and Section 8.6 names the open
question. Adds the archive's rows for this script and compare_record_levels.py. Each replacement must match once, so the
script stops on changed files.

    python fix_dbfs_and_wiring.py   (from this folder)
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent
NOTE = ARCHIVE.parent / "gain_stability.md"
SCRIPT = ARCHIVE / "lockin_temperature.py"


def replace_once(path, pairs):
    text = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    for old, new in pairs:
        old_n, new_n = old.replace("\n", nl), new.replace("\n", nl)
        if text.count(old_n) != 1:
            raise SystemExit(f"{path.name}: found {text.count(old_n)} times, expected once: {old[:60]!r}")
        for ln in new.split("\n"):
            if len(ln) > 120:
                raise SystemExit(f"{path.name}: line over 120 characters: {ln[:60]!r}")
        text = text.replace(old_n, new_n)
    path.write_bytes(text.encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


replace_once(SCRIPT, [(
    '({20 * math.log10(levels[n]):.2f} dBFS "',
    '({20 * math.log10(levels[n] * math.sqrt(2)):.2f} dBFS "')])

replace_once(NOTE, [(
    """The Calibration page's compensation was off. The levels are $R_1 = 0.272262$ FS rms ($-11.30$ dBFS) and
$R_2 = 0.465052$ FS rms ($-6.65$ dBFS), so $\\rho = R_1/R_2 = 0.585444$. In the 11.6 h record $\\rho$ was 0.640219, so at
least one input's gain or the output's level differs between the two records. The file records neither, nor the
wiring.""",
    """The Calibration page's compensation was off.

**The wiring and the levels.** The wiring was the first record's, as far as it was described: line output 1 to input
1's line input, and input 2 through its XLR connector, unbalanced, into the microphone preamplifier. The levels are
$R_1 = 0.272262$ FS rms ($-8.29$ dBFS) and $R_2 = 0.465052$ FS rms ($-3.64$ dBFS), with a full-scale sine at 0 dBFS,
so $\\rho = R_1/R_2 = 0.585444$ against 0.640219 in the 11.6 h record. Input 1's level is
$20\\log_{10}(0.272262/0.284737) = -0.389$ dB below the first record's and input 2's
$20\\log_{10}(0.465052/0.444749) = +0.388$ dB above it. The ratio therefore changed by $-0.777$ dB, while the product
$R_1 R_2$ changed by only $-162$ ppm, 0.126616 against 0.126636
(`scripts_archive/lockin_temperature/compare_record_levels.py`).

A change of the output's level moves both levels the same way, and a turn of one gain knob moves one of them. Equal
and opposite changes are what an exchange of the output's two legs between the inputs gives. With leg amplitudes $A$
and $B$ and input gains $g_1$ and $g_2$, the levels go from $g_1 A$ and $g_2 B$ to $g_1 B$ and $g_2 A$: each changes
by $B/A$ or $A/B$, and the product not at all. Here that would mean legs differing by 0.39 dB, 4.6 % in amplitude.
Two separate changes that happen to cancel in the product would look the same. The file records neither the knobs'
positions nor which leg fed which input."""), (
    """- **The humidity**, which the logger also recorded""",
    """- **The change of the levels between the records.** Noting the gain knobs' positions and which leg of the output
  feeds which input, or reading each leg alone on the same input, would show whether the ratio's change of
  $-0.777$ dB is a turn of a knob or an exchange of unequal legs.
- **The humidity**, which the logger also recorded""")])

ROWS = [
    "| `lockin_temperature/compare_record_levels.py` | The two records' levels compared (`../gain_stability.md`, "
    "Section 8.1): each in dBFS with a full-scale sine at 0 dBFS, each level's change in dB, the ratio's and the "
    "product's change, and the leg mismatch an exchange of the legs would imply. | Printed |",
    "| `lockin_temperature/fix_dbfs_and_wiring.py` | Corrected the second record's dBFS values (the full-scale sine's "
    "$\\sqrt{2}$ had been left out, 3.01 dB) in `lockin_temperature.py` and Section 8.1, and added the wiring, the "
    "comparison of the levels and its open point (Sections 8.1 and 8.6). | Historical |",
]
readme = ARCHIVE / "README.md"
text = readme.read_bytes().decode("utf-8")
if "`lockin_temperature/compare_record_levels.py`" in text:
    raise SystemExit("README.md: the rows are there already")
rnl = "\r\n" if text.endswith("\r\n") else "\n"
readme.write_bytes((text + rnl.join(ROWS) + rnl).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows added")
