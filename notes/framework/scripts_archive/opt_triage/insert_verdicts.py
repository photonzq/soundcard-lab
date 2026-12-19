"""performance_review.md, "Suggested optimizations, each claim checked against the code": fills the claims table's
Verdict and Outcome columns, inserts the text of verdicts_section.md (each claim's check, the fixes, the reads, the
measurements and Figure 10) after the table, and corrects the earlier section on the FIR filters' arithmetic, which took
the noise bandwidth's uniform grid as k fs / 16384 (it is k fs / 16382, k = 1 .. 8191; C24). Argument: the repository
root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent
p = root / "notes/framework/performance_review.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

ROWS = {
    "C1": ("holds; the review's 36 % and 84 % are 50 % and 85.7 % by the code's rule", "larger, read below"),
    "C2": ("holds exactly", "larger, read below with C1"),
    "C3": ("holds", "taken (a349cfcd)"),
    "C4": ("holds", "not worth a redesign, read below"),
    "C5": ("holds, and for every spectrum setting", "not helping, 42 ms once per change at the largest size"),
    "C6": ("holds", "not helping, 22 ms once per restart at the largest size"),
    "C7": ("holds, the J-test included", "worth doing, 23 ms a readout under the lock; read below"),
    "C8": ("holds", "part of C7"),
    "C9": ("holds", "taken (48b8caf1), 278 ms to 2.6 ms"),
    "C10": ("holds", "taken (241a3482), 308 ms to 267 ms"),
    "C11": ("holds", "larger, not now; read below"),
    "C12": ("holds", "larger, not now; read below"),
    "C13": ("holds, and the count's conversion could overflow", "taken (ffda6853), 1.09 s to 26 ms"),
    "C14": ("holds", "taken (75ecc619), 26 % less"),
    "C15": ("holds", "not helping, 0.4 ms a result"),
    "C16": ("holds", "not helping, 0.17 ms of a 5.1 ms inverse"),
    "C17": ("holds", "not helping, milliseconds against a dwell"),
    "C18": ("holds", "larger, worth doing; read below"),
    "C19": ("holds", "not helping"),
    "C20": ("holds", "not helping"),
    "C21": ("holds", "taken (d99e229a), 18 to 29 % less"),
    "C22": ("holds", "taken (2896eb64), 22 to 39 % less"),
    "C23": ("holds", "taken (96f90e14), 6.7 times faster"),
    "C24": ("holds, and corrects this note's grid", "larger, read below"),
    "C25": ("holds", "larger, read below; a load limit is the user's setting"),
    "C26": ("the half-band wording holds", "passed to the zoom spectrum's session"),
    "C27": ("agreed", "left alone"),
}

lines = s.split("\n")
done = set()
for i, line in enumerate(lines):
    for cid, (verdict, outcome) in ROWS.items():
        if line.startswith(f"| {cid} |") and line.endswith("| not yet checked | |"):
            lines[i] = line[: -len("| not yet checked | |")] + f"| {verdict} | {outcome} |"
            done.add(cid)
if done != set(ROWS):
    sys.exit(f"rows not found: {sorted(set(ROWS) - done)}")
s = "\n".join(lines)

anchor = "\n## Repeating the measurements\n"
if s.count(anchor) != 1:
    sys.exit("the anchor before the insertion is not there once")
section = (here / "verdicts_section.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
s = s.replace(anchor, "\n" + section + "\n" + anchor)

old = """And the responses need no cosine per tap: on the noise bandwidth's linear grid, $k f_s / 16384$, they are exactly an
FFT of the taps padded to 16384 points, and on the logarithmic grids the recurrence the engine already uses (one
complex multiply-add per tap, the exact angle taken again every 32 taps, `gen_filter.cpp`, `fir_at`) replaces the
cosine and the sine."""
new = """And the responses need no cosine per tap: on the logarithmic grids, and on the noise bandwidth's linear grid,
$k f_s / 16\\,382$ for $k = 1 \\ldots 8191$, the recurrence the engine already uses (one complex multiply-add per tap,
the exact angle taken again every 32 taps, `gen_filter.cpp`, `fir_at`) replaces the cosine and the sine. That linear
grid is not an FFT's (8191 is prime); an FFT of the taps padded to 16384 points would serve only a grid of
$k f_s / 16\\,384$, which moves the noise bandwidth's last digits (C24 below)."""
if s.count(old) != 1:
    sys.exit("the sentence on the linear grid is not there once")
s = s.replace(old, new)

p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("performance_review.md: table filled, section inserted, the grid's sentence corrected")
