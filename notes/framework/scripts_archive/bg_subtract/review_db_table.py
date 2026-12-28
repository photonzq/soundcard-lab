"""performance_review.md: a subsection after "What the review would leave alone (C27)" on whether the engine and the
gateway should take their dB levels from a table, as the page's background subtraction does (framework_plan.md,
Section 172.6), the user's question; and this script's row after this folder's last row of the archive index. Both
files must equal HEAD's (LF line ends, no NUL byte) first.

usage: python -I review_db_table.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

REVIEW = "notes/framework/performance_review.md"
INDEX = "notes/framework/scripts_archive/README.md"
ANCHOR = "### Measured before and after\n"

TEXT = r"""### A table for the dB conversion would save little at the default settings, a few per cent of a core at the extreme

The page's background subtraction takes its levels from a table of code differences (framework_plan.md, Section
172.6), and the user asked whether the engine could convert its spectrum to dB through a table too, or whether the
spectrum needs more precision than a table gives. Precision would not stand in the way; the time saved would be small.

*Where the logarithm is taken.* The engine converts a spectrum when it publishes it: $10\log_{10}(2P)$ for every bin of
every channel in double precision, rounded to a 32-bit float (`publish_spectrum`, `engine/src/live.cpp`). It publishes
after each new segment, at most 30 times a second (`kSpectrumPublishS` in `gateway/src/main_page.cpp`, the command's
`args[1]`). The gateway converts each spectrogram row (`gateway/src/processing.cpp`) and codes it in 0.01 dB
(`bin_append_centi_db`).

*How many conversions.* With $C$ channels, $N$ points and a hop of $h$ frames at the rate $f_s$, the engine converts
$C\,(N/2 + 1)\min(f_s/h, 30)$ bins a second. At the defaults, 2 channels, 8192 points and 50 % overlap at 48 kHz, that
is $2 \times 4097 \times 11.72 = 9.6 \times 10^4$ a second. The most comes with the largest overlap the command allows,
$h = N/32$, wherever that stays below 30 spectra a second ($N \ge 32 f_s/30$):
$C \times (N/2) \times 32 f_s/N = 16\,C f_s$, whatever the length, $16 \times 2 \times 192\,000 = 6.1 \times 10^6$ a
second at 192 kHz.

*What they cost.* In Node a power and a logarithm took 28 ns a bin (Section 172.6's benchmark); a library's `log10` in
C++ takes in the order of 10 ns, not measured here. At the defaults that is about 1 ms a second, 0.1 % of a core; at
the most, about 60 ms a second, 6 % of a core. In the server's profile above, before the spectrogram stopped running
without a page, `log10` held 11.7 % of the gateway's samples against the FFT's 15.4 %, with the gateway at 0.75 % of
a core: 0.09 % of a core.

*Precision.* The page's table is exact because its input is already a 16-bit code: 65 536 entries enumerate every
case. The engine's input is a double over some 600 dB, so a table would split it into its exponent and mantissa,
$\log_{10} x = \log_{10}2\,(e + \log_2 m)$, and interpolate $\log_2 m$ over the mantissa. With 4096 entries, a step
$h_m = 2^{-12}$, and linear interpolation the error is at most
$h_m^2/8 \times \max|(\log_2 m)''| = (2^{-12})^2/8 \times 1/\ln 2 = 1.1 \times 10^{-8}$ in $\log_2$, that is
$3.2 \times 10^{-8}$ dB, two hundred times below the step of the 32-bit float that carries the level,
$2^{-17} = 7.6 \times 10^{-6}$ dB at −100 dB. The levels would still move in their last bits, which the checks that
compare them with references would have to allow.

So at the default settings a table would save about 0.05 % of a core, and it is left out. At 192 kHz with the largest
overlap the conversion becomes a few per cent of a core; a vectorised logarithm or a table could halve that there,
the user's to decide if such settings come into use.

"""

ROW = ("| `bg_subtract/review_db_table.py` | performance_review.md's subsection on a table for the engine's and the "
       "gateway's dB conversion, and this row; committed with `../dsp_comments/commit_paths.py`. Argument: the "
       "repository's root. | Historical |")


def text_of(root, path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (Drive's stale copy); read again later")
    work = raw.decode("utf-8").replace("\r\n", "\n")
    head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{path}"],
                          capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    if work != head:
        raise SystemExit(f"{path} differs from HEAD's: another session's edit; nothing written")
    return head


def main():
    root = Path(sys.argv[1])
    review, index = text_of(root, REVIEW), text_of(root, INDEX)
    if review.count(ANCHOR) != 1:
        raise SystemExit(f"{review.count(ANCHOR)} matches for the anchor")
    review = review.replace(ANCHOR, TEXT + ANCHOR, 1)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `bg_subtract/commit_s172_6.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of commit_s172_6.py in the index")
    lines[at[0] + 1:at[0] + 1] = [ROW]
    (root / REVIEW).write_bytes(review.encode("utf-8"))
    (root / INDEX).write_bytes("\n".join(lines).encode("utf-8"))
    print("written", REVIEW, INDEX)


main()
