"""Plan Section 167.6 with the comparison the user asked for ("Run the comparison"): the closing paragraph replaced by
the measured result, Table 392 and Figure 492, and the heading changed to say what was found; in the plan and in the
archived copy section167.md alike, keeping each file's line ends. Refuses when an anchor is not found exactly once.
Arguments: the plan's path, then section167.md's path.
"""
import sys

HEAD_OLD = "### 167.6 The Taylor exponential is not better than SciPy's; its extra squarings are the open question"
HEAD_NEW = ("### 167.6 The Taylor exponential is less accurate than SciPy's, by up to 700 times in the matrix, but no step "
            "response shows it")

PARA_OLD = """So the answer is no: for a general matrix SciPy's algorithm is the better one, by the paper's own comparison and by its
scaling. Whether the extra squarings cost visible accuracy in the step responses is not known, because no comparison
was run. The marching of the state by one transition matrix per sample is what the paper's update describes for
EigTool's graph of $\\lVert e^{tA}\\rVert$ (its Section 12): the errors are the approximant's truncation and the rounding
of the repeated products. The comments of `mat_expm` and `pz_time_response` now say this."""

PARA_NEW = """So the answer is no: for a general matrix SciPy's algorithm is the better one, by the paper's own comparison and by its
scaling. The marching of the state by one transition matrix per sample is what the paper's update describes for
EigTool's graph of $\\lVert e^{tA}\\rVert$ (its Section 12): the errors are the approximant's truncation and the rounding
of the repeated products.

The user then asked for the comparison to be run. `scripts_archive/citation_check/expm_compare.py` ports `mat_expm`,
`mat_mul_sq`, `real_monic_poly` and the march of `pz_time_response` operation for operation into Python, whose
floating-point operations round as the compiled code's do without fused multiply-adds. It builds $A_\\mathrm{aug}$ for
16 sets of scaled poles in which some poles coincide, which is when the step response takes this path: $(s+1)^P$ for
$P = 2$ to 12, one to four coinciding pole pairs of damping ratio 0.1 and 0.01 at modulus 1, and four sets that mix a
repeated pole with a pole a hundred or a thousand times slower or faster. Each set is tried at the steps
$h = \\omega_\\mathrm{scale}\\,\\Delta t$ of 0.01, 0.1, 1, 10 and 100. The FRA page asks for 1000 samples from $-t_\\mathrm{pre}$ to
$t_\\mathrm{post}$ (`frontend/web/fra.js`), so $h = 1$ is a pole at 1 kHz shown over 160 ms, and $h = 10$ a pole at 10 kHz
over 160 ms.

For each case the script exponentiates $hA_\\mathrm{aug}$ with the port and with SciPy 1.18.1. It compares both against
mpmath's exponential of the same double matrix at 50 digits (70 digits agree with it in every case), then marches
1000 samples in double from each matrix and from the reference rounded to double, against a 50-digit march. The march
from the rounded reference is the floor that no exponential can beat. The step errors are taken relative to the step
response's largest value, because four coinciding resonances with a damping ratio of 0.01 ring to $2.8\\times10^{4}$
times the final value.

| Poles (scaled) | $h$ | $s$ | $\\lVert hA_\\mathrm{aug}\\rVert_1$ | Matrix, `mat_expm` | Matrix, SciPy | Step, `mat_expm` | Step, SciPy | Step, floor |
|---|---|---|---|---|---|---|---|---|
| $(s+1)^8$ | 0.1 | 7 | 7.1 | $5.9\\times10^{-15}$ | $9.9\\times10^{-17}$ | $6.9\\times10^{-14}$ | $1.8\\times10^{-15}$ | $1.6\\times10^{-15}$ |
| $(s+1)^8$ | 1 | 10 | 71 | $5.0\\times10^{-14}$ | $7.8\\times10^{-16}$ | $2.7\\times10^{-14}$ | $1.9\\times10^{-15}$ | $3.4\\times10^{-16}$ |
| $(s+1)^8$ | 10 | 14 | 710 | $5.0\\times10^{-13}$ | $3.1\\times10^{-15}$ | $6.9\\times10^{-14}$ | $6.6\\times10^{-16}$ | $1.2\\times10^{-16}$ |
| $(s+1)^{12}$ | 1 | 14 | 925 | $5.8\\times10^{-13}$ | $8.0\\times10^{-16}$ | $1.6\\times10^{-14}$ | $6.6\\times10^{-15}$ | $5.2\\times10^{-16}$ |
| $(s+1)^{12}$ | 10 | 18 | 9250 | $8.4\\times10^{-13}$ | $2.2\\times10^{-15}$ | $5.8\\times10^{-15}$ | $4.9\\times10^{-15}$ | $4.4\\times10^{-16}$ |
| Four pairs, $\\zeta = 0.1$ | 0.1 | 4 | 0.75 | $1.4\\times10^{-15}$ | $1.1\\times10^{-16}$ | $1.5\\times10^{-11}$ | $1.5\\times10^{-12}$ | $9.8\\times10^{-13}$ |
| Four pairs, $\\zeta = 0.1$ | 10 | 10 | 75 | $4.4\\times10^{-14}$ | $1.9\\times10^{-15}$ | $2.4\\times10^{-11}$ | $4.3\\times10^{-12}$ | $1.4\\times10^{-12}$ |
| Four pairs, $\\zeta = 0.01$ | 0.1 | 3 | 0.70 | $5.9\\times10^{-16}$ | $1.5\\times10^{-16}$ | $6.0\\times10^{-11}$ | $8.0\\times10^{-12}$ | $3.7\\times10^{-12}$ |
| Four pairs, $\\zeta = 0.01$ | 1 | 7 | 7.0 | $6.5\\times10^{-15}$ | $4.8\\times10^{-16}$ | $1.2\\times10^{-7}$ | $3.6\\times10^{-9}$ | $1.0\\times10^{-9}$ |
| Four pairs, $\\zeta = 0.01$ | 10 | 10 | 70 | $1.5\\times10^{-13}$ | $4.3\\times10^{-15}$ | $2.2\\times10^{-7}$ | $2.2\\times10^{-8}$ | $1.5\\times10^{-8}$ |
| Four pairs, $\\zeta = 0.01$ | 100 | 13 | 700 | $1.4\\times10^{-9}$ | $1.0\\times10^{-9}$ | $9.7\\times10^{-4}$ | $2.4\\times10^{-4}$ | $6.6\\times10^{-7}$ |
| $-0.001$ three times, $-1$ | 10 | 7 | 20 | $7.0\\times10^{-15}$ | $8.0\\times10^{-16}$ | $3.5\\times10^{-12}$ | $7.6\\times10^{-14}$ | $1.4\\times10^{-14}$ |

*Table 392. The exponential of $hA_\\mathrm{aug}$ from `mat_expm` and from SciPy's `expm` for a selection of the 80
cases: the squarings $s$ that `mat_expm` takes, the relative error of each matrix in the 1-norm against the 50-digit
reference, and the largest error of the 1000-sample step response over its largest value, marched from each matrix and
from the reference rounded to double (the floor). All 80 rows: the output of
`scripts_archive/citation_check/expm_compare.py`.*

![Figure 492](figures/framework_expm_compare.png)

*Figure 492. The relative error of $e^{hA_\\mathrm{aug}}$ from `mat_expm` and from SciPy's `expm` for all 80 cases of
Table 392's run, against the number of squarings `mat_expm` takes: its error grows with its squarings, while SciPy's
stays near $10^{-16}$ to $10^{-15}$. The two points of each method near $10^{-9}$ are four coinciding pairs at
$h = 100$, where the exponential itself is ill-conditioned. Drawing: `scripts_archive/fig_expm_compare.py`.*

The matrix errors bear out the mechanism of the paper's Table 1 and its remark on the squarings. `mat_expm`'s error
grows with its squarings, to $5.0\\times10^{-13}$ for $(s+1)^8$ at $h = 10$ and $8.4\\times10^{-13}$ for $(s+1)^{12}$, while
SciPy's stays at or below $7\\times10^{-15}$ in every case with $h \\le 10$. SciPy's is the smaller in 62 of those 64
cases, by up to 725 times ($(s+1)^{12}$ at $h = 1$); `mat_expm`'s is the smaller in one (a single pair of damping ratio
0.1 at $h = 10$) and the two are equal in one. At $h = 100$ the four coinciding pairs leave both near $10^{-9}$, an
exponential that no algorithm gets much better.

The step responses do not show the difference. With $h \\le 10$ SciPy's matrix keeps every step response within 20 times
the floor (46 of the 64 cases within 3 times), and `mat_expm`'s within 600 times. `mat_expm`'s step error is at most
$2.2\\times10^{-7}$ of the largest value, in the case of four
coinciding resonances with a damping ratio of 0.01, where SciPy reaches $2.2\\times10^{-8}$ and the floor
$1.5\\times10^{-8}$. Every other case stays below $4\\times10^{-11}$ with either exponential. A plot resolves a few parts in $10^{4}$, so no step
response drawn on the FRA page changes. The one case that reaches a part in $10^{3}$ is the same quadruple resonance at
$h = 100$, sampled every 16 periods of its ringing: `mat_expm` errs by $9.7\\times10^{-4}$ and SciPy by
$2.4\\times10^{-4}$, both far above the floor of $6.6\\times10^{-7}$, and the samples show nothing of the response.

So `mat_expm` is the less accurate exponential, by up to 700 times, and it would gain that back by following
Al-Mohy and Higham. The step responses it serves do not need it. Whether to replace it is the user's decision. The
comments of `mat_expm` and `pz_time_response` say this."""


def main():
    for path in sys.argv[1:3]:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        crlf = "\r\n" in text
        body = text.replace("\r\n", "\n")
        for old, new in ((HEAD_OLD, HEAD_NEW), (PARA_OLD, PARA_NEW)):
            if body.count(old) != 1:
                sys.exit(f"refused: anchor found {body.count(old)} times in {path}: {old[:60]}")
            body = body.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(body.replace("\n", "\r\n") if crlf else body)
        print(f"edited {path}")


if __name__ == "__main__":
    main()
