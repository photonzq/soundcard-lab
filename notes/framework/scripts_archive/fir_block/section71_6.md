### 71.6 The compiler's optimisation level does not change the chosen kernel

The user asked to try `-O3` on the Linux test computer. Its Release build already compiles with `-O3 -DNDEBUG`, CMake's
default for GCC, so the timings of Table 140 are `-O3`; the engine's diagnostics were built twice more there, with
`-DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG"` and with `-DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -march=native"`, which lets GCC
use AVX2 and FMA everywhere instead of only in the kernels chosen at run time. Both built without a warning and passed
`simd_checks` (the 3744 exact cases) and `dsp_checks`, and each was timed 3 and 3 times
(`research_records/fir_block/linux_O2`, `linux_native`; 7 runs of Table 140 for `-O3`).

| Kernel | 31 taps (ns) | 1023 taps (ns) | 4095 taps (ns) |
|---|---|---|---|
| Plain loop, one output at a time | 20.1 / 18.9 / 18.5 | 1009 / 995 / 991 | 4106 / 4092 / 4084 |
| AVX dot product (plan Section 64) | 11.1 / 10.9 / 11.1 | 135 / 134 / 136 | 806 / 804 / 559 |
| Block, SSE2 | 4.87 / 4.49 / 4.23 | 156 / 144 / 136 | 624 / 579 / 545 |
| Block, AVX | 2.14 / 2.12 / 2.12 | 65 / 65.7 / 66.1 | 259 / 263 / 264 |
| Block, AVX with FMA (chosen) | 1.65 / 1.64 / 1.63 | 48.5 / 48.5 / 48.5 | 198 / 198 / 198 |

*Table 142. The Linux test computer: the time of one FIR output frame under `-O2` / `-O3` / `-O3 -march=native`, the
minimum over the runs.*

The kernel chosen, block AVX with FMA, takes the same time under all three (48.5 / 48.5 / 48.5 ns at 1023
taps), as do the block AVX kernel and the dot product up to 1023 taps: they are written with intrinsics, so the
compiler has little left to choose. What it generates itself moves: the plain loop and the SSE2 block kernel are up to
8 % slower under `-O2`, and under `-march=native` the dot product at 4095 taps is faster
(804 against 559 ns); why was not examined, since
the filters no longer use it. `-march=native` also makes a program that stops
with an illegal instruction on a processor without this one's instructions, so the release builds keep their present
flags: `-O3` with GCC and `/O2` with MSVC, the kernels chosen at run time.
