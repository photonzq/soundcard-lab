"""performance_review.md: a paragraph on vectorised logarithms at the end of the subsection "A table for the dB
conversion would save little...", the user's question that followed it, with the libraries' facts as read at their
sources and the compilers' as probed by vector_log_probe.sh and vector_log_probe.ps1; and three rows after this
folder's last row of the archive index. Both files must equal HEAD's (LF line ends, no NUL byte) first.

usage: python -I review_vector_log.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

REVIEW = "notes/framework/performance_review.md"
INDEX = "notes/framework/scripts_archive/README.md"
ANCHOR = "the user's to decide if such settings come into use.\n\n### Measured before and after\n"

TEXT = r"""the user's to decide if such settings come into use.

*Vectorised logarithms.* The user asked next about a logarithm computed on several values at once, which has long
been optimised. Libraries offer it, and the compilers call one where fast-math allows it:

- SLEEF (Boost Software License 1.0) has a double log10 with an error bound of 1.0 ULP for AVX2, AVX-512 and the
  Advanced SIMD (NEON) of 64-bit ARM, with a dispatcher that picks the fastest at run time (sleef.org, its pages on
  x86 and AArch64).
- Google's Highway (Apache 2.0 or BSD 3-Clause) has Log10 among its contrib functions
  (`hwy/contrib/math/math-inl.h`), on targets from SSE2 to AVX-512, NEON and SVE, with dynamic dispatch; its stated
  error was not read here.
- Agner Fog's Vector Class Library (Apache 2.0) has log10 for 2, 4 and 8 doubles (`vectormath_exp.h`), for x86
  only.
- glibc's libmvec on the Linux box (Ubuntu 24.04, glibc 2.39) has log10 for 2 and 4 doubles, symbols of version
  2.35 (`_ZGVbN2v_log10`, `_ZGVdN4v_log10`), which `math.h` declares to the compiler only
  `#if defined __x86_64__ && defined __FAST_MATH__` (`bits/math-vector.h`). Compiled to assembly, the engine's loop
  calls `_ZGVdN4v_log10` from GCC 13.3 with `-ffast-math` and not without it; clang 18 calls the scalar `log10` even
  with `-fno-math-errno -fveclib=libmvec`.
- MSVC 19.52 with `/arch:AVX2` vectorises a plain log10 loop only under `/fp:fast`, calling `__vdecl_log104`, and the
  engine's loop, whose floor is a branch (or `fmax`), under neither `/fp:precise` nor `/fp:fast` (reasons 1100 and
  1102 of its vectoriser's report).

The probes (`scripts_archive/bg_subtract/vector_log_probe.sh` and `vector_log_probe.ps1`) compiled the loop and timed
nothing. The compilers' route needs fast-math, which the review keeps off for the whole program (C27): it would be
confined to one small file holding the conversion alone, its floor applied before the plain logarithm. The library
route adds a dependency to the three platforms' builds, SLEEF or Highway covering x86 and ARM. Either moves the levels
by about 1 ULP of a double, far below the float's step. The gain would be what a vector unit gives over the scalar
call, not measured here, on 0.1 % of a core at the defaults: left out there, and the way to take if the extreme
settings come into use, measured first.

### Measured before and after
"""

ROWS = [
    "| `bg_subtract/vector_log_probe.sh` | performance_review.md's vectorised logarithms: on the Linux box, glibc's "
    "vector log10 and which g++ and clang++ flags make the engine's dB loop call it, compiled to assembly only. "
    "Run with `ssh USER@HOST 'sh -s' < vector_log_probe.sh`. | Probed |",
    "| `bg_subtract/vector_log_probe.ps1` | The same with MSVC: the vectoriser's report and the calls in the assembly "
    "for the loop as written, branch-free, and log10, log and fmax alone. Argument: `-Dir`, a scratch folder. "
    "| Probed |",
    "| `bg_subtract/review_vector_log.py` | The paragraph on vectorised logarithms and these rows; committed with "
    "`../dsp_comments/commit_paths.py`. Argument: the repository's root. | Historical |",
]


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
    review = review.replace(ANCHOR, TEXT, 1)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `bg_subtract/review_db_table.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of review_db_table.py in the index")
    lines[at[0] + 1:at[0] + 1] = ROWS
    (root / REVIEW).write_bytes(review.encode("utf-8"))
    (root / INDEX).write_bytes("\n".join(lines).encode("utf-8"))
    print("written", REVIEW, INDEX)


main()
