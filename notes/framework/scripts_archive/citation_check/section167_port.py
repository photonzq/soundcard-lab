"""Plan Section 167.7: mat_expm replaced by pz_expm, the port of SciPy's code, and the check against SciPy, as the user
asked ("let's still switch back to the better algo in scipy, by your own rewriting and verification of the result equal
to scipy"); and 167.6's closing sentence updated. Edits the plan and section167.md alike, keeping each file's line
ends; refuses when an anchor is not found exactly once or 167.7 exists. Arguments: the plan's path, then
section167.md's path.
"""
import sys

OLD_CLOSE = ("Al-Mohy and Higham. The step responses it serves do not need it. Whether to replace it is the user's decision. The\n"
             "comments of `mat_expm` and `pz_time_response` say this.")
NEW_CLOSE = ("Al-Mohy and Higham. The step responses it serves do not need it. The user nevertheless chose to replace it\n"
             "(Section 167.7).")

NEW_SUB = r"""
### 167.7 `mat_expm` replaced by a port of SciPy's code, which gives SciPy's degree, squarings and result

The user then asked for SciPy's algorithm in the program, written here and checked to give SciPy's result.
`pz_expm` in `gateway/src/pz_fit.cpp`, declared in `pz_fit.h`, replaces `mat_expm`. It follows SciPy's C code on its
main branch step by step (`scipy/linalg/src/batched_linalg/_matfuncs_expm.c`):

- `pick_pade_structure_d` chooses the degree $m$ and the squarings $s$;
- `pade_UV_calc_d` forms $U$ and $V$, and $r_m = I + 2(V-U)^{-1}U$ follows;
- `matrix_exponential_d` squares, with its shortcut for a diagonal matrix and Code Fragment 2.1 for a triangular one.

That code is Al-Mohy and Higham's Algorithm 6.1 (their p. 988: Algorithm 5.1 without the accuracy test (5.6) and the
return to Algorithm 3.1), with exact norms of $A^4$ to $A^{10}$ where the paper estimates them, which is SciPy's path for
$n < 400$. The constants are SciPy's: $\theta_m$ from Table 3.1, the Padé coefficients $b_j = (2m-j)!/(j!\,(m-j)!)$, and
$u/|c_{2m+1}|$ for the test $\ell(m) = 0$. Where SciPy calls BLAS and LAPACK the port has loops: the products in the
order $i, k, j$, and Gaussian elimination with partial pivoting for $(V-U)X = U$, where SciPy solves the transposed
system. These round in another order. `pz_time_response` calls `pz_expm` where it called `mat_expm`. An exponential
that fails, which can happen only for a matrix that is not finite, now returns an error instead of a matrix.

Two things turned up in SciPy's code on the way:

- SciPy's double-precision $u/|c_{2m+1}|$ for $m = 7$, 9 and 13 are the float32 roundings of
  $2^{-53}(2m)!\,(2m+1)!/(m!)^2$, off by $3.0\times10^{-8}$, $1.35\times10^{-8}$ and $1.5\times10^{-10}$ of themselves; for
  $m = 3$ and 5 the float32 value is exact. They move the threshold of $\ell(m) = 0$ by as much and no more. The port
  keeps them, so that its choices are SciPy's.
- The installed release, SciPy 1.18.1 (`scipy/linalg/src/_matfuncs_expm.c` at v1.18.1), has $\beta = 1$ in the last
  product of $U$ for $m = 13$ and so adds $A^6$ to $U$; the main branch has $\beta = 0$. A mirror of the C code in Python,
  which makes SciPy's BLAS and LAPACK calls through `scipy.linalg.blas` and `scipy.linalg.lapack`, reproduces the
  installed `scipy.linalg.expm` bit for bit in all 39 test cases when it keeps 1.18.1's $\beta = 1$, together with
  1.18.1's triangular superdiagonal $(e^{b}-e^{a})/(b-a)$, which main computes without cancellation. The flaw costs
  little: 1.18.1's error against 50 digits reaches $1.7\times10^{-14}$ where main's is $2.6\times10^{-15}$. Table 392's
  SciPy column comes from 1.18.1, so its cases with $m = 13$ carry the flaw; their errors stay at or below
  $7\times10^{-15}$.

`scripts_archive/pz_fit/expm_reference.py` runs the main-branch mirror on 39 matrices and writes
`gateway/checks/data/expm_reference.json`: for each matrix the exponential, the degree $m$, the squarings $s$, and a
50-digit reference, with which 70 digits agree in every case. The matrices are:

- the $A_\mathrm{aug}$ of `pz_time_response` for $(s+1)^P$ with $P$ = 2, 4, 8 and 12 at $h$ = 0.01 to 100, for four
  coinciding pairs of damping ratio 0.01, and for a repeated slow pole beside a fast one;
- random matrices of $\lVert A\rVert_1$ from $10^{-3}$ to 50, chosen so that each degree 3, 5, 7, 9 and 13 occurs, and
  one of norm near $10^{3}$ shifted to eigenvalues at $-1$ and below ($s = 8$);
- upper and lower triangular matrices, among them Al-Mohy and Higham's examples (1.2) with $b = 10^{3}$ and $10^{8}$,
  and (1.9);
- Moler and Van Loan's nilpotent example and their Taylor example, a diagonal matrix, and a $1\times1$ one.

`gateway/checks/expm_check.cpp` runs `pz_expm` on each. It checks $m$ and $s$ exactly. It also checks the difference
from SciPy's result and the port's own error against the reference, both within ten times SciPy's own error and never
tighter than $10^{-14}$. All 156 checks pass:

- the degree and the squarings are SciPy's in every case;
- the largest difference from SciPy's result is $6.9\times10^{-14}$, for the matrix of norm $10^{3}$, whose exponential
  SciPy itself gets to $3.4\times10^{-14}$; in six cases the two results are equal;
- against the 50-digit reference, the port's error is at or below SciPy's in 24 cases and at most 4.9 times it in the
  others, a few units in the last place.

Accumulating the products with fused multiply-adds lowered that factor only to 4.3. The user asked to take
fused multiply-adds if they made the code faster, and they do not, as the gateway is built: with no `/arch` flag
`std::fma` is a library call, and a $13\times13$ product takes 2.80 µs with it against 0.84 µs without, 3.3 times as
long. Only with `/arch:AVX2`, which the build does not use, would it be 9 % faster (0.67 against 0.73 µs;
`scripts_archive/citation_check/fma_bench.cpp`). Either way the exponential is small beside the march of a time
response: at most about 25 products, 21 µs, against 279 µs for the 1000 samples. The plain product was therefore kept.
On Android's arm64 build, clang's default contraction (`-ffp-contract=on`) fuses `c += a * b` into one instruction. `pzfit_check`, whose time responses
go through `pz_expm`, passes all 454 checks. On `pz_time_response`'s matrices the new exponential
is up to 75 times more accurate than `mat_expm` was: $1.1\times10^{-14}$ against $8.4\times10^{-13}$ for $(s+1)^{12}$ at
$h = 10$.
"""


def main():
    for path in sys.argv[1:3]:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        crlf = "\r\n" in text
        body = text.replace("\r\n", "\n")
        if body.count(OLD_CLOSE) != 1:
            sys.exit(f"refused: 167.6's closing sentence found {body.count(OLD_CLOSE)} times in {path}")
        if "### 167.7 " in body:
            sys.exit(f"refused: 167.7 already in {path}")
        body = body.replace(OLD_CLOSE, NEW_CLOSE)
        anchor = "### 167.6 "
        tail = body[body.index(anchor):]
        if "\n## " in tail:
            sys.exit(f"refused: Section 167 is no longer the last section of {path}")
        body = body.rstrip("\n") + "\n" + NEW_SUB
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(body.replace("\n", "\r\n") if crlf else body)
        print(f"edited {path}")


if __name__ == "__main__":
    main()
