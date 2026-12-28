"""Add the rows of the measured expm comparison and of fig_expm_compare.py to the citation_check section of the
scripts archive index (README.md), after the row of readme_citation_expm.py, keeping its CRLF line ends.
Argument: the index path.
"""
import sys
path = sys.argv[1]
ANCHOR = ("| `citation_check/readme_citation_expm.py` | These three rows and its own, after `readme_citation_check.py`'s. "
          "Argument: this index's path. | Historical |\n")
ROWS = (
    "| `citation_check/expm_compare.py` | Section 167.6's comparison: `mat_expm`, `mat_mul_sq`, `real_monic_poly` and "
    "the march of `pz_time_response` ported operation for operation, against SciPy's `expm` and a 50-digit mpmath "
    "reference (checked at 70 digits), for 16 repeated-pole sets at steps of 0.01 to 100: the matrix errors and the "
    "1000-sample step and impulse errors, with the floor of a march from the rounded reference (Table 392). Optional "
    "argument: a CSV path for `fig_expm_compare.py`. | Check |\n"
    "| `citation_check/section167_measured.py` | Section 167.6 with the measured result, Table 392 and Figure 492, in "
    "the plan and in `section167.md` alike. Arguments: the plan's path, then `section167.md`'s path. | Historical |\n"
    "| `citation_check/readme_citation_measured.py` | These rows and the figure's, after `readme_citation_expm.py`'s. "
    "Argument: this index's path. | Historical |\n"
)
FIG_ROW = ("| `fig_expm_compare.py` | Section 167.6: the relative error of $e^{hA_\\mathrm{aug}}$ from `mat_expm` and from "
           "SciPy's `expm` for the 80 cases of `citation_check/expm_compare.py`, against `mat_expm`'s squarings. Argument: "
           "the CSV that `expm_compare.py` writes. | Figure 492, `framework_expm_compare` |\n")
with open(path, encoding="utf-8", newline="") as f:
    text = f.read()
crlf = "\r\n" in text
body = text.replace("\r\n", "\n")
if body.count(ANCHOR) != 1:
    sys.exit("refused: anchor")
if "`citation_check/expm_compare.py`" in body:
    sys.exit("refused: rows already there")
body = body.replace(ANCHOR, ANCHOR + ROWS + FIG_ROW)
with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(body.replace("\n", "\r\n") if crlf else body)
print("added rows")
