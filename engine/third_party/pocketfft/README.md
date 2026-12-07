# pocketfft (vendored)

`pocketfft_hdronly.h` and `LICENSE.md` are copied unchanged from the C++ branch of
<https://github.com/mreineck/pocketfft>, at commit `2b80f5e8f323e5c5f5aa8f4f579265d9c364728d`. pocketfft is
distributed under the 3-clause BSD licence in `LICENSE.md`; the copyright notice and the licence must accompany any
redistribution of the engine.

The engine uses only its one-dimensional real transform, through `src/fft.h`, with `POCKETFFT_NO_MULTITHREADING`
defined. To update it, replace both files with those of a newer commit and record the commit here.
