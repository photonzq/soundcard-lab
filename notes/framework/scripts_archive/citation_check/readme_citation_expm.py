"""Add the rows of the expm follow-up to the citation_check section of the scripts archive's index (README.md), after
the row of readme_citation_check.py, keeping the index's CRLF line ends. Refuses when the anchor row is missing or the
rows are already there. Argument: the index's path.
"""
import sys

ANCHOR = ("| `citation_check/readme_citation_check.py` | This section of the index, appended at its end. Argument: this "
          "index's path. | Historical |\n")
ROWS = (
    "| `citation_check/section167_expm.py` | After the user supplied Moler and Van Loan (2003): Table 391's row 23 with "
    "Method 3 confirmed, Section 167.4 down to five open points, and Section 167.6 (the Taylor exponential against "
    "SciPy's), in the plan and in `section167.md` alike. Arguments: the plan's path, then `section167.md`'s path. "
    "| Historical |\n"
    "| `citation_check/companion_eta.py` | Section 167.6's numbers: for the companion matrix of $(s+1)^P$ with "
    "$P = 4$, 8 and 12, the largest row and column sums, the spectral radius, SciPy's $\\eta_p$, and the squarings of "
    "`mat_expm`'s rule and of SciPy's for steps of 0.01, 0.1 and 1. | Check |\n"
    "| `citation_check/section167_eta.py` | Section 167.6's repeated-pole sentence replaced by those numbers, in the "
    "plan and in `section167.md` alike. Arguments: the plan's path, then `section167.md`'s path. | Historical |\n"
    "| `citation_check/readme_citation_expm.py` | These three rows and its own, after `readme_citation_check.py`'s. "
    "Argument: this index's path. | Historical |\n"
)


def main():
    path = sys.argv[1]
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    if body.count(ANCHOR) != 1:
        sys.exit(f"refused: anchor row found {body.count(ANCHOR)} times")
    if "`citation_check/section167_expm.py`" in body:
        sys.exit("refused: the rows are already there")
    body = body.replace(ANCHOR, ANCHOR + ROWS)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body.replace("\n", "\r\n") if crlf else body)
    print("added the expm rows")


if __name__ == "__main__":
    main()
