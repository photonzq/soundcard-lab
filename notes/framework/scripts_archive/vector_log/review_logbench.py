"""performance_review.md: the subsection on the dB conversion as timed (logbench.sh, logbench.ps1; Figure 12), after the
subsection "A table for the dB conversion would save little...", with the libraries' weight and the choices L1 to L4
for the user; and this folder's section at the end of the archive index. Both files must equal HEAD's (LF line ends,
no NUL byte) first.

usage: python -I review_logbench.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

REVIEW = "notes/framework/performance_review.md"
INDEX = "notes/framework/scripts_archive/README.md"
ANCHOR = "### Measured before and after\n"

TEXT = r"""### The dB conversion timed: the compilers' own vector logarithms make it 1.4 to 4.6 times faster, a portable one up to 5.3 times with clang

The user found the vectorised logarithm worth taking and asked for it to be timed. The benchmark,
`scripts_archive/vector_log/logbench.cpp`, times four forms of the engine's conversion (`publish_spectrum`) over a
spectrum of 2 × 4097 and of 2 × 32 769 bins (8192 and 65 536 points, two channels), the best of 15 trials, as ns a bin,
and compares each form's floats with the engine's:

- *ref*, the engine's loop as written: a branch for the floor and the library's scalar `log10`;
- *select*, the floor as a select rather than a branch;
- *vector*, the floor applied in an ordinary file, then a plain loop of `std::log10` in a file of its own built with
  fast-math (`-ffast-math`, `/fp:fast`), which GCC turns into glibc's vector log10 (`_ZGVbN2v_log10` with SSE2,
  `_ZGVdN4v_log10` with AVX2) and MSVC into its own (`__vdecl_log102`, `__vdecl_log104`);
- *portable*, the floor, then a branch-free natural logarithm in plain C++, fdlibm's (its reduction of $x$ to $2^k m$
  with $m$ in $[\sqrt{2}/2, \sqrt{2})$ and its polynomial for $\log(1+f)$, without its special cases, since the input is
  a positive normal number), times $1/\ln 10$, which a compiler can vectorise without fast-math.

Each was built at the engine's own level, `-O3` or `/O2` for baseline x86-64 with SSE2, which is what ships, and with
AVX2: g++ 13.3 and clang++ 18 on the Linux computer (i7-7567U, one core, `taskset -c 3`, `logbench.sh`), MSVC 19.52 on
the Windows computer (`logbench.ps1`), whose processor is another, so that its times compare among themselves only.
The table gives the times for 2 × 32 769 bins; those for 2 × 4097 bins lie within 0.1 ns of them on Linux and within
1.4 ns with MSVC. Every form gave floats identical to the engine's for every bin of both spectra, the floor's inputs
included (0, $10^{-35}$, $0.5 \times 10^{-30}$, NaN, −1).

| Build | ref (ns a bin) | vector | portable |
|---|---:|---:|---:|
| g++ -O3 (SSE2) | 10.57 | 4.25 | 8.99 |
| g++ -O3 -mavx2 -mfma | 10.43 | 2.28 | 7.27 |
| clang++ -O3 (SSE2) | 10.59 | 10.20, not vectorised | 4.63 |
| clang++ -O3 -mavx2 -mfma | 10.66 | 10.03, not vectorised | 1.99 |
| MSVC /O2 (SSE2) | 7.42 | 5.20 | 12.29 |
| MSVC /O2 /arch:AVX2 | 7.91 | 3.04 | 13.05 |

![Figure 12](figures/performance_logbench.png)

*Figure 12. The engine's dB conversion, ns a bin over 2 × 32 769 bins: as written (grey), through the compiler's own
vector log10 from a file built with fast-math (blue), and through a portable log10 in plain C++, fdlibm's (red), for
g++ and clang++ on the Linux computer and MSVC on the Windows computer, at the shipped level (SSE2) and with AVX2.
clang++ does not use the vector log10, and MSVC does not vectorise the portable one.*

- *The best form depends on the compiler.* GCC and MSVC are fastest through their own vector library with fast-math
  in one file: 2.5 and 1.4 times faster at the shipped level, 4.6 and 2.6 times with AVX2. clang is fastest through
  the portable function, 2.3 and 5.3 times, while MSVC runs that function slower than its scalar `log10`, 12.29 ns
  against 7.42 ns.
- *AVX2 roughly doubles the gain again*, but the engine is built for baseline x86-64, so AVX2 would need a second copy
  of the conversion built for it and chosen at run time, as the harmonic playback's sum already is
  (`harmonic_sum_avx2.cpp`, framework_plan.md, Section 133.4).
- *In time a second* on the Linux computer, at the defaults ($9.6 \times 10^4$ bins a second) the conversion takes
  $9.6 \times 10^4 \times 10.57\ \mathrm{ns} = 1.0$ ms a second as written, 0.41 ms with GCC's vector form and 0.22 ms
  with its AVX2 copy; at the most ($6.1 \times 10^6$ bins a second, 192 kHz and the largest overlap) 64 ms a second
  becomes 26 ms and 14 ms.

*How heavy the libraries are.* None of the portable ones is one file to include. SLEEF is built with CMake into a
library, its example linked with `-lsleef -ltlfloat`; an option, `SLEEF_BUILD_INLINE_HEADERS=TRUE`, builds header
files that inline its functions, which need `-ffp-contract=off` where they are included (sleef.org, "compile.xhtml").
Highway's math (`hwy/contrib/math/math-inl.h`) is header-only, but its choice of target and its run-time dispatch come
from the library's compiled sources (`hwy/targets.cc`, `per_target.cc`, `abort.cc`), unless the experimental
header-only mode of its CMake, `HWY_CMAKE_HEADER_ONLY`, is set (its `CMakeLists.txt`). Agner Fog's Vector Class Library
is mostly headers, for x86 only, with `instrset_detect.cpp` beside them. The compilers' own vector libraries add
nothing: glibc's libmvec is part of the C library on Linux and MSVC's part of its runtime; Android's C library has
neither.

*The choices left to the user.*

- *L1, the compilers' own.* A file of its own holding the plain loop, built with fast-math (a per-file option, as
  `-ffp-contract=off` already is for three of the engine's files), the floor applied before it; under clang, the LLVM
  build and Android's, the portable function in its place. No new dependency; 2.5 times on the Linux computer with
  GCC, 2.3 times with clang, 1.4 times with MSVC, at the shipped level.
- *L2, L1 and an AVX2 copy* chosen at run time, as the harmonic sum's: 4.6 times with GCC, 5.3 with clang and 2.6 with
  MSVC, on processors with AVX2, and as L1 on the others.
- *L3, the portable function everywhere.* One form and no fast-math, but MSVC runs it slower than now and GCC gains
  1.2 times.
- *L4, SLEEF or Highway.* One form for every compiler and processor, ARM's NEON included; a dependency built for each
  platform and listed with the licences the pages carry (framework_plan.md, Section 166); not timed here.

Either form could serve the gateway's spectrogram rows too (`gateway/src/processing.cpp`), which take a logarithm of
each bin as the engine's spectrum does.

"""

ROWS = """
## The engine's dB conversion timed (`vector_log/`)

performance_review.md, "The dB conversion timed": the engine's conversion as written, the compilers' own vector log10
and a portable one, for g++, clang++ and MSVC, at the shipped level and with AVX2; Figure 12.

| Script | What it did | Status |
|---|---|---|
| `vector_log/logbench.cpp` | The four forms (ref, select, portable, vector) timed over 2 × 4097 and 2 × 32 769 bins, best of 15 trials, and their floats compared with ref's. | Measured |
| `vector_log/logbench_fast.cpp` | The plain loop of `std::log10` that a fast-math build turns into the compiler's vector log10. | Measured |
| `vector_log/logbench.sh` | Builds and runs the benchmark on the Linux computer with g++ and clang++, at `-O3` and with AVX2, on one core. Run as its header says, with the host written USER@HOST. | Measured |
| `vector_log/logbench.ps1` | The same with MSVC, at `/O2` and with `/arch:AVX2`. Argument: `-Dir`, a scratch folder. | Measured |
| `vector_log/fig_logbench.py` | Figure 12 from the times the two runs printed. | `figures/performance_logbench.png` |
| `vector_log/review_logbench.py` | The review's subsection and this section. Argument: the repository's root. | Historical |
| `vector_log/commit_logbench.py` | The subsection, the figure, these scripts and this section, committed through a private index read from HEAD, the PNG byte for byte. | Historical |
"""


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
    index = index.rstrip("\n") + "\n" + ROWS
    (root / REVIEW).write_bytes(review.encode("utf-8"))
    (root / INDEX).write_bytes(index.encode("utf-8"))
    print("written", REVIEW, INDEX)


main()
