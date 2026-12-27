# PFFFT (vendored)

The files below are copied unchanged from <https://github.com/marton78/pffft>, release `v1.3.2` (commit
`74d3570c5f29`, 29 November 2026), with their folders kept:

- `LICENSE.txt`, the licence;
- `include/pffft/pffft_double.h` and `include/pffft/pffft.h` (the second for `pffft_common.c`);
- `src/pffft_double.c`, `src/pffft_common.c`, `src/pffft_priv_impl.h` and `src/fmv.h`;
- `src/simd/pf_double.h` with the headers it includes, `pf_neon_double.h`, `pf_scalar_double.h`, `pf_avx_double.h`,
  `pf_sse2_double.h`, `pf_fma_x86.h`, `pf_wasm_double.h` and `pf_rvv_double.h`, each of which defines its code only on
  its own processor.

PFFFT is distributed under the BSD-style licence in `LICENSE.txt` (FFTPACK's notice from UCAR with the PFFFT authors'
copyrights); a binary distribution must reproduce the copyright notices, the conditions and the disclaimer.

The engine uses only the real double-precision transform (`pffftd_*`) on AArch64, where its NEON code needs no alignment
(`VREQUIRES_ALIGN 0` in `pf_neon_double.h`), in an Android build (`ENGINE_PFFFT`, `GATEWAY_PFFFT`; `src/fft.h`,
`src/fft.cpp`; framework_plan.md, Sections 158.5, 159.33 and 159.34). To update it, replace these files with those of a
newer release and record the release and commit here.
