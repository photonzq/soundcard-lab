"""Plan Section 167 after the user supplied Moler & Van Loan (2003): Method 3 confirmed, and the comparison of the
Taylor exponential with SciPy's as 167.6. Edits the plan and the archived copy section167.md the same way, keeping
each file's line ends; refuses when an anchor is missing or already edited.
Arguments: the plan's path, then section167.md's path.
"""
import sys

ROW23_OLD = ("| 23 | `pz_fit.cpp`, `mat_expm` | Moler & Van Loan 2003, Method 3; SciPy `expm` as the counterpart; \"14-term\" | "
             "Crossref; `_matfuncs.py` | Imprecise: SciPy uses Al-Mohy & Higham's Padé algorithm; the series has 15 terms "
             "(degree 14); the method number was not read in the paper | Corrected |")
ROW23_NEW = ("| 23 | `pz_fit.cpp`, `mat_expm` | Moler & Van Loan 2003, Method 3; SciPy `expm` as the counterpart; \"14-term\" | "
             "Crossref; the paper; `_matfuncs.py` and `_matfuncs_expm.c` | Imprecise: Method 3 is scaling and squaring "
             "(the paper's Section 3); SciPy uses Al-Mohy & Higham's Padé algorithm, now in C; the series has 15 terms "
             "(degree 14) | Corrected (Section 167.6) |")

HEAD_OLD = "### 167.4 Six points rest on what could not be read"
HEAD_NEW = "### 167.4 Five points rest on what could not be read"
INTRO_OLD = "Six points could not be confirmed against a primary source, and the corrected comments now say so where it matters:"
INTRO_NEW = "Five points could not be confirmed against a primary source, and the corrected comments now say so where it matters:"
BULLET_OLD = "- Moler and Van Loan's numbering of scaling and squaring as Method 3: the paper was not read.\n"

NEW_SUB = r"""
### 167.6 The Taylor exponential is not better than SciPy's; its extra squarings are the open question

The user then supplied Moler and Van Loan's paper and asked whether `mat_expm` is better than SciPy's `expm`. The paper
confirms that Method 3 is scaling and squaring (its Section 3), with the scaled exponential taken from either a Taylor
or a Padé approximant; its own rule scales until $\lVert A\rVert/2^s \le 1$. Its Table 1 compares the two at equal
accuracy: Padé needs about half the work of Taylor when $\lVert A\rVert$ is small, and the advantage shrinks as the
scaling grows. The same section names the rounding of the squarings as the method's weakest point: a computed square
errs relative to $\lVert R\rVert^2$, not to $\lVert R^2\rVert$, which matters when $R$ is far from normal.

SciPy's `expm` follows Al-Mohy and Higham (2009). It chooses a Padé degree of 3, 5, 7, 9 or 13 from
$\eta_p = \lVert A^p\rVert_1^{1/p}$, scales to $\theta_{13} = 4.25$, and adds squarings only where its bound asks for
them (`pick_pade_structure_d` in `scipy/linalg/src/batched_linalg/_matfuncs_expm.c`; the Python file
`scipy/linalg/_matfuncs.py` only calls it). The repository's routine scales by the largest row sum to $1/4$ and sums
the Taylor series to degree 14. Its truncation, $7.2\times10^{-22}$ at most, lies far below rounding, so truncation is
not where it loses. It loses in the squarings: it takes about $\log_2(4.25/0.25) \approx 4$ more of them when $\eta_p$
is close to $\lVert A\rVert$, and many more for the companion matrices of `pz_time_response`, whose $\eta_p$ lies far
below $\lVert A\rVert$. The gap is widest for the repeated poles that send the step response down this path: the
companion matrix of $(s+1)^P$ has a largest row sum of $2^P$ but a spectral radius of 1. The extra matrix products cost
nothing that matters for the few poles of a fit. The routine's only advantages are that it needs no linear solve and
no norm estimates.

So the answer is no: for a general matrix SciPy's algorithm is the better one, by the paper's own comparison and by its
scaling. Whether the extra squarings cost visible accuracy in the step responses is not known, because no comparison
was run. The marching of the state by one transition matrix per sample is what the paper's update describes for
EigTool's graph of $\lVert e^{tA}\rVert$ (its Section 12): the errors are the approximant's truncation and the rounding
of the repeated products. The comments of `mat_expm` and `pz_time_response` now say this.
"""


def edit(path, append):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    for old, new in ((ROW23_OLD, ROW23_NEW), (HEAD_OLD, HEAD_NEW), (INTRO_OLD, INTRO_NEW), (BULLET_OLD, "")):
        if body.count(old) != 1:
            sys.exit(f"refused: anchor found {body.count(old)} times in {path}: {old[:60]}")
        body = body.replace(old, new)
    if "### 167.6 " in body:
        sys.exit(f"refused: 167.6 already in {path}")
    if append:
        if not body.rstrip("\n").endswith("in `scripts_archive/citation_check/`."):
            sys.exit(f"refused: {path} does not end with 167.5")
        body = body.rstrip("\n") + "\n" + NEW_SUB
    out = body.replace("\n", "\r\n") if crlf else body
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(out)
    print(f"edited {path}")


def main():
    edit(sys.argv[1], True)
    edit(sys.argv[2], True)


if __name__ == "__main__":
    main()
