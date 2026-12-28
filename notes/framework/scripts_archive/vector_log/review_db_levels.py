"""performance_review.md, the subsection "The dB conversion timed": the portable form's bullet made exact (what was
taken from fdlibm and where the code departs from it, its constants checked against netlib's copies after they had
been written from memory), and three paragraphs before "### Measured before and after": the user's choice L1 as
built, its checks, and why fast-math is kept off for the program as a whole (the user's question). And the rows of
this folder's new scripts in the archive index. Both files must equal HEAD's (LF line ends, no NUL byte) first.

usage: python -I review_db_levels.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

REVIEW = "notes/framework/performance_review.md"
INDEX = "notes/framework/scripts_archive/README.md"

OLD_BULLET = r"""- *portable*, the floor, then a branch-free natural logarithm in plain C++, fdlibm's (its reduction of $x$ to $2^k m$
  with $m$ in $[\sqrt{2}/2, \sqrt{2})$ and its polynomial for $\log(1+f)$, without its special cases, since the input is
  a positive normal number), times $1/\ln 10$, which a compiler can vectorise without fast-math.
"""
NEW_BULLET = r"""- *portable*, the floor, then a branch-free natural logarithm in plain C++ that a compiler can vectorise without
  fast-math, after fdlibm's `e_log.c` (1.3 95/01/18): its reduction to $x = 2^k (1 + f)$ with
  $\sqrt{2}/2 < 1 + f < \sqrt{2}$, its constants `ln2_hi`, `ln2_lo` and `Lg1` to `Lg7`, and its final form
  $k\,\mathrm{ln2\_hi} - ((h - (s(h + R) + k\,\mathrm{ln2\_lo})) - f)$ with $h = f^2/2$ and $s = f/(2 + f)$. Two
  departures are this program's own: `e_log.c` picks between that form, which it marks "(better accuracy)", and
  $f - s(f - R)$ by the mantissa's range, where the code always takes the first, and it has special cases (zero,
  negative, subnormal, infinite and NaN inputs, a shortcut for $|f| < 2^{-20}$) that are left out, since every input is
  a positive normal number. The logarithm is then multiplied by `ivln10`, $1/\ln 10$ from `e_log10.c`, where
  `e_log10.c` itself first splits off the exponent's part so that $\log_{10} 10^n = n$ exactly. The constants were
  first written from memory, and the user asked whether fdlibm had been read: it had not. Compared afterwards with
  netlib's copies (netlib.org/fdlibm/e_log.c and e_log10.c), every decimal and hexadecimal value and every step of the
  reduction agree.
"""

ANCHOR = "### Measured before and after\n"
TEXT = r"""*The user's choice, as built.* The user chose L1, for the engine's published spectrum and the gateway's spectrogram
rows alike. `engine/src/db_levels.h` declares the conversion, `db_levels(p, scale, n, out, q)`:
`out[i] = 10 log10(scale p[i])` as a float, $-300$ dB where `scale p[i]` is not above $10^{-30}$ or is NaN.
`db_levels.cpp`, built as the rest of the program is, applies that floor; `db_levels_log.cpp` takes the logarithm. GCC
and MSVC build that one file with fast-math (`-ffast-math`, `/fp:fast`), set for its compilation alone in
`engine/CMakeLists.txt` and `gateway/CMakeLists.txt` and never for the link, where GCC's `-ffast-math` would add
`crtfastmath.o`, which flushes subnormal numbers to zero in the whole program; they then call their vector log10.
Under clang the file holds the portable logarithm, and `licenses/README.txt` carries fdlibm's notice. The engine's
`publish_spectrum` converts each channel's row in place in its scratch row; the gateway's `spectrogram_feed`
(`processing.cpp`) converts each row through a scratch row of its own and puts NaN back where a bin's accumulated power
is NaN, as `std::max` let it through before. On Linux the call goes to glibc's `libmvec.so.1`, part of the C library
of x86-64 distributions; the package check, which flags libstdc++, HDF5 and zlib, lets it be.

*Its checks.* `dsp_checks.cpp` gained `check_db_levels`: 20 000 powers log-uniform over 30 decades, with 0, $10^{-35}$,
$0.5 \times 10^{-30}$, $10^{-30}$, NaN, $-1$ and 0.5 among them, at the engine's two scales (1 for the density, 2 for
the power), out of place and in place, each float against the scalar form the engine had,
`x > 1e-30 ? 10 log10 x : -300`. With MSVC 19.52 on Windows, and with g++ 13.3 and clang++ 18 on the Linux computer,
no float differed and every floored input read $-300$ dB exactly. All builds had no compiler warning, and every engine
diagnostic and every gateway check passed with each compiler, `layout_check.py` too on Linux (296 comparisons, no
problem). The objects show the calls: MSVC's `db_levels_log.cpp` calls `__vdecl_log102`, the engine and the gateway
built by GCC call `_ZGVbN2v_log10`, and clang's call neither (`scripts_archive/vector_log/linux_db_checks.sh`, from an
export of the working tree by `export_working.py`, in build folders of its own on the Linux computer).

*Why fast-math is not the program's default.* The user asked. `-ffast-math` and `/fp:fast` allow the compiler to assume
that no value is NaN or infinite, to reorder sums and products, to fuse multiplications with additions and, with GCC
at the link, to flush subnormal numbers to zero in the whole process. The program relies on each of these not
happening: the engine and the gateway test for NaN and infinity in 78 source files, 508 times (`std::isnan`,
`std::isfinite`, `quiet_NaN`), which `-ffinite-math-only` lets GCC fold to constants; the generator's streaming filter
adds with Knuth's error-free TwoSum (`gen_filter.cpp`), whose error term reordering can cancel to zero;
`vector_kernels.cpp`, `gen_filter.cpp` and `gen_mod.cpp` are built with `-ffp-contract=off`, so that a stream filtered a
block at a time gives the values it gives frame by frame and the picture's codes do not move at a half-code boundary;
and the checks compare with references to $10^{-10}$ and tighter (Section 11.2 of interfaces.md: Welch's method within
$10^{-10}$ of SciPy, the cross-spectrum within $10^{-13}$), which a different order of summation would move. The file
that takes the logarithm holds nothing of this kind: powers already floored, finite and positive, no sums, no tests.

"""

ROWS = """| `vector_log/review_logbench.py` | The review's subsection and this section. Argument: the repository's root. | Historical |"""
NEW_ROWS = [
    "| `vector_log/export_working.py` | A tar of HEAD with the named working files laid over it, for a build of an "
    "uncommitted change on another computer. Arguments: the repository's root, the tar, the paths. | Tool |",
    "| `vector_log/linux_db_checks.sh` | The dB conversion as built, on the Linux computer: `build.sh --compiler gcc` "
    "and `clang` with `--checks` in build folders of its own (HOME set to the work folder's), every engine "
    "diagnostic, every gateway check, `layout_check.py`, and which log10 the programs call. | Measured |",
    "| `vector_log/review_db_levels.py` | The review's portable bullet made exact and its paragraphs on the choice as "
    "built, its checks and fast-math, and these rows. Argument: the repository's root. | Historical |",
    "| `vector_log/commit_db_levels.py` | The conversion's code, its check, the licence's paragraph, the notes and the "
    "scripts committed through a private index read from HEAD. | Historical |",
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
    for old in (OLD_BULLET, ANCHOR):
        if review.count(old) != 1:
            raise SystemExit(f"{review.count(old)} matches for {old[:50]!r}")
    review = review.replace(OLD_BULLET, NEW_BULLET, 1).replace(ANCHOR, TEXT + ANCHOR, 1)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `vector_log/review_logbench.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of review_logbench.py in the index")
    lines[at[0] + 1:at[0] + 1] = NEW_ROWS
    (root / REVIEW).write_bytes(review.encode("utf-8"))
    (root / INDEX).write_bytes("\n".join(lines).encode("utf-8"))
    print("written", REVIEW, INDEX)


main()
