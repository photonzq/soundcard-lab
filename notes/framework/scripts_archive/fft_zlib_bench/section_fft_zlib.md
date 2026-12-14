## The FFT engines and zlib on the Linux computer

With the Linux computer free, the user asked whether the FFT library limits the program's performance and whether a
faster zlib exists. The deflate libraries were to be measured against the gateway's own coding of the persistence
pictures, the zero-run coding of "What compressing the pictures saves and costs" above. This section times five FFT
libraries and eight compression libraries on that computer, on the code the engine and the gateway run and on the
pictures saved for that section. Nothing in the program was changed; the choices are listed at the end.

### How the libraries were built and timed

Everything ran on the Linux computer: an Intel Core i7-7567U (Kaby Lake, two cores and four threads, up to 4.0 GHz, with
AVX2 and FMA) under Ubuntu 24.04.5, with the processor's governor as installed (`powersave`), reached over the wireless
network. No engine or gateway was running, which was checked before each run, and nothing else ran beside the
benchmarks. Every program was compiled with GCC 13.3 at `-O3`, the optimisation of the engine's Release build. The
libraries not already on the computer were downloaded with the user's approval and built outside the repository, in a
folder deleted afterwards:

- FFTW 3.3.10, the release archive of fftw.org (SHA-256
  `56c932549852cddcfafdab3820b0200c7742675be92179e59e6215b340e26467`), configured with `--enable-sse2 --enable-avx --enable-avx2 --enable-fma` and built as a static library; its version
  string reports the codelets it holds, `fftw-3.3.10-sse2-avx-avx2-avx2_128`.
- PFFFT, the double-precision fork at github.com/marton78/pffft (commit `4d219e1fa29609b74b6026aa41b902b91d67db1c`),
  built with double precision only. It picks its SIMD variant at run time and took `AVX/x86_64_v3` here.
- KissFFT, github.com/mborgerding/kissfft (commit `de93ec32a1bed6360d6c37a71bea4d984394bb42`), compiled with double as
  its scalar.
- MKL 2025.0, the run-time library that the computer's Anaconda installation already holds (`libmkl_rt`), with the
  headers of the matching package `mkl-include` 2025.0.0, used single-threaded.
- zlib-ng 2.2.4, github.com/zlib-ng/zlib-ng at tag 2.2.4 (commit `860e4cff7917d93f54f5d7f0bc1d0e8b1a3cb988`), built
  as a static library with its own interface (`zng_` functions) and its default choice of SIMD routines at run time.

pocketfft was the engine's own: `engine/src/fft.cpp` with the vendored header, called as the engine calls it. The
computer already had the other compression libraries: Ubuntu's zlib 1.3, linked statically, and Anaconda's zlib 1.3.2,
zlib-ng 2.0.7, libdeflate 1.22, brotli 1.2.0, zstd 1.5.7 and LZ4 1.9.4.

The FFT benchmark (`scripts_archive/fft_zlib_bench/fftbench.cpp`) times the forward real transform of $N$ doubles into
$N/2 + 1$ complex values on one thread, for $N = 2^4$ to $2^{22}$. Each library transforms out of place where it can;
pocketfft, as `fft_reald_forward` calls it, copies the input into a work array, transforms it in place and reorders the
result into (re, im) pairs, and a second row times the copy and the transform without the reordering. Planning is not
counted (FFTW plans with `FFTW_MEASURE`). Each time is the median of seven repetitions, each repeated until it lasted at
least 50 ms; the whole program ran three times, and the tables give the median of the three runs
(`research_records/fft_zlib_bench/fft_run_*.txt`, `fft_small_*.txt` and `summary.txt`). Every library's output was
compared with pocketfft's: the largest $\lvert X_k - X_k^\mathrm{ref} \rvert$ over the largest
$\lvert X_k^\mathrm{ref} \rvert$ was at most $9.4 \times 10^{-16}$ for every library and length, so all of them are
equally exact and the choice between them is one of speed and licence.

The compression benchmark (`compbench.cpp`) takes the 48 pictures that `persist_measure.py --save-pictures` kept for
"What compressing the pictures saves and costs": twelve of each of its four cases, each 511 584 bytes ($1168 \times 219$
pixels for each of two channels), as the gateway codes them. It is built once for each library, so that two zlibs never
share a program. Every coder codes each picture, decodes it and compares the result with the picture before it is timed.
The deflate and inflate streams are made once for each level and reset for each picture, as a gateway would keep them;
brotli's one-shot functions set up their state on every call. Each time is the median of five runs over the twelve
pictures, each run repeated until it lasted at least 0.1 s, divided by twelve; each build ran three times, and the
tables give the median (`comp_run_*.txt`, `comp_summary.txt`).

### pocketfft takes about three times as long as the libraries that use SIMD within one transform

| $N$ | pocketfft, as the engine calls it | pocketfft without the reordering | FFTW 3.3.10 | PFFFT | MKL 2025.0 | KissFFT |
|---|---|---|---|---|---|---|
| 16 | 0.0739 | 0.0690 (1.07) | 0.0211 (3.50) | no plan | 0.0299 (2.47) | 0.0548 (1.35) |
| 256 | 0.717 | 0.646 (1.11) | 0.234 (3.07) | 0.197 (3.63) | 0.242 (2.96) | 1.18 (0.61) |
| 1024 | 3.44 | 3.23 (1.07) | 0.977 (3.52) | 0.872 (3.95) | 1.06 (3.24) | 5.38 (0.64) |
| 2048 | 7.76 | 7.02 (1.11) | 2.11 (3.67) | 2.44 (3.18) | 2.48 (3.13) | 10.1 (0.77) |
| 8192 | 42.4 | 38.3 (1.11) | 12.4 (3.41) | 13.4 (3.17) | 14.4 (2.95) | 46.1 (0.92) |
| 32 768 | 202 | 193 (1.05) | 67.2 (3.01) | 75.2 (2.69) | 75.3 (2.68) | 232 (0.87) |
| 131 072 | 1035 | 955 (1.08) | 337 (3.07) | 392 (2.64) | 368 (2.82) | 1228 (0.84) |
| 524 288 | 5475 | 5081 (1.08) | 2002 (2.73) | 2282 (2.40) | 2390 (2.29) | 8954 (0.61) |
| 1 048 576 | 11 994 | 11 375 (1.05) | 4835 (2.48) | 5034 (2.38) | 4959 (2.42) | 27 302 (0.44) |
| 4 194 304 | 72 435 | 56 954 (1.27) | 28 798 (2.52) | 25 716 (2.82) | 23 046 (3.14) | 164 169 (0.44) |

The time of one real forward transform of $N$ doubles in microseconds, the median of three runs, and in brackets the
speed against pocketfft as the engine calls it (above 1: faster). PFFFT has no plan for $N = 16$ (below). Every length
from $2^4$ to $2^{22}$ is in `summary.txt` with the smallest and largest run. The three runs of a cell differed by at
most 6 % of its median in 91 of the 113 cells and by more than 10 % in 11, the most (33 and 35 %) for MKL and FFTW at
$N = 4096$.

![Figure 8](figures/performance_fft_engines.png)

Figure 8. The time of one real transform over $N \log_2 N$ against its length for each library, the median of three runs
on the Linux computer (`scripts_archive/fft_zlib_bench/fig_fft_zlib.py`). A flat line would be a cost exactly
proportional to $N \log_2 N$; every library's line rises above about $2^{17}$ points.

FFTW, PFFFT and MKL took 2.2 to 4.5 times less time than pocketfft at every length from 16 to 4 194 304 points, and no
one of them is fastest everywhere: FFTW at 16 points, PFFFT from 32 to 1024, FFTW from 2048 to 1 048 576, PFFFT at 2 097
152 and MKL at 4 194 304. KissFFT was slower than pocketfft from 64 points on. The reordering into (re, im) pairs is 2
to 10 % of pocketfft's time (21 % at the largest length, where pocketfft's runs also differed by 21 %), so the
difference lies in pocketfft's transform itself. The engine calls it with `double` as its type (`fft.cpp`), and
pocketfft's passes then work on one value at a time: its vector types serve only its multi-dimensional interface, which
transforms several arrays side by side in vector registers when it has several to do (`pocketfft_hdronly.h`,
`general_r2c` and the `VLEN` sizes from line 159). FFTW, PFFFT and MKL vectorise within a single transform. pocketfft
also allocates a work array of $N$ values inside every call (`pocketfft_hdronly.h`, line 2435); what that costs was not
separated here.

### The FFT takes at most a few per cent of a core per channel

A view that transforms segments of $N$ values every $h$ frames at the sample rate $f_s$ runs $f_s / h$ transforms a
second for each channel, so the transforms take the share of a core

$$\eta = \frac{t(N)\, f_s}{h}, \qquad h = \mathrm{round}\big(N (1 - o)\big),$$

with $t(N)$ the time of one transform and $o$ the overlap (the engine's and the page's rule for the hop,
`welch_hop_from_overlap`). The spectrum runs in the engine, on every channel one after the other (`spectrum.cpp`,
`process_segment`), with $N$ from 1024 to 524 288 and overlaps up to 96.875 %; the spectrogram runs in the gateway on
one channel (`main_page.cpp`, `spectrogram_feed`), with $N$ from 16 to 1 048 576 and overlaps up to 87.5 % (the choices
of `frontend/web/index.html`). At the spectrum's default of 8192 points and 50 % overlap at 48 kHz,
$t = 42.38\ \mu\mathrm{s}$ and $h = \mathrm{round}(8192 \times 0.5) = 4096$:

$$\eta = \frac{42.38 \times 10^{-6}\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}}}{4096} = 4.97 \times 10^{-4} = 0.050\ \%.$$

At the longest spectrum with the most overlap, 524 288 points at 96.875 % and 192 kHz, $t = 5.475\ \mathrm{ms}$ and
$h = \mathrm{round}(524\,288 \times 0.03125) = 16\,384$:

$$\eta = \frac{5.475 \times 10^{-3}\ \mathrm{s} \times 192\,000\ \mathrm{s^{-1}}}{16\,384} = 0.0642 = 6.4\ \%.$$

| View | Setting | $N$ | Overlap | $f_s$ (kHz) | Transforms per second | pocketfft (%) | FFTW 3.3.10 (%) | PFFFT (%) | MKL 2025.0 (%) |
|---|---|---|---|---|---|---|---|---|---|
| Spectrum | default | 8192 | 50 % | 48 | 11.7 | 0.050 | 0.015 | 0.016 | 0.017 |
| Spectrum | default | 8192 | 50 % | 192 | 46.9 | 0.199 | 0.058 | 0.063 | 0.067 |
| Spectrum | shortest, most overlap | 1024 | 96.875 % | 192 | 6000 | 2.06 | 0.59 | 0.52 | 0.64 |
| Spectrum | longest, most overlap | 524 288 | 96.875 % | 192 | 11.7 | 6.42 | 2.35 | 2.67 | 2.80 |
| Spectrogram | default | 2048 | 75 % | 48 | 93.8 | 0.073 | 0.020 | 0.023 | 0.023 |
| Spectrogram | default | 2048 | 75 % | 192 | 375 | 0.291 | 0.079 | 0.091 | 0.093 |
| Spectrogram | shortest, most overlap | 16 | 87.5 % | 192 | 96 000 | 0.71 | 0.20 | no plan | 0.29 |
| Spectrogram | longest, most overlap | 1 048 576 | 87.5 % | 192 | 1.46 | 1.76 | 0.71 | 0.74 | 0.73 |

The share of one core that the transforms take for each channel of the spectrum and for the spectrogram's channel, from
the median times above (`summary.txt`).

At the defaults the transforms are a small part of what the program costs. The spectrum's take 0.050 % of a core for
each channel at 48 kHz, and the whole engine took 4.3 % of a core on this computer at the main page's defaults (The
frame-rate benchmark again on the Linux computer, 30 passes a second, persistence off), so with one or two inputs the
transforms are 1.2 to 2.3 % of the engine's time. The spectrogram's take 0.073 % of a core, about 5 % of the gateway's
1.6 %. The FFT's share grows only with the settings: the longest spectrum with the most overlap at 192 kHz takes 6.4 %
of a core for each channel, 13 % for two channels and 51 % for eight, the channels one after the other on one thread.
With FFTW, PFFFT or MKL these would be 2.3 to 2.8 %, 4.7 to 5.6 % and 19 to 22 %.

The transforms are also most of what a spectrum segment costs. `welchbench.cpp` times one segment of the engine's own
spectrum (`welch_feed`: the copy into the segment, the mean removed, the window, the transform and the average of each
channel) against its transforms alone, for two channels with the main page's window (HFT144D) and averaging (the latest
segment only), three runs (`welch_run_*.txt`):

| $N$ | Overlap | Vector average | One segment of two channels ($\mu$s) | Its two transforms ($\mu$s) | Transforms' share |
|---|---|---|---|---|---|
| 1024 | 96.875 % | off | 10.6 | 6.83 | 64 % |
| 8192 | 50 % | off | 123 | 83.8 | 68 % |
| 8192 | 50 % | on | 175 | 83.9 | 48 % |
| 65 536 | 75 % | off | 1200 | 889 | 74 % |
| 524 288 | 96.875 % | off | 13 812 | 11 322 | 82 % |
| 524 288 | 96.875 % | on | 16 923 | 11 365 | 67 % |

The time of one spectrum segment of two channels and of its two transforms, the median of three runs, with and without
the vector average (Trigger with scope).

Without the vector average the transforms are 64 to 82 % of a segment's time, the more the longer the segment. The
vector average rotates every bin by a cosine and a sine (`process_segment`), which adds 52 $\mu$s to a segment of 8192
points and 3.1 ms to one of 524 288; the transforms are then 48 to 67 %. At the longest setting the whole segment of two
channels takes 13.8 ms, so at 192 kHz, with $f_s / h = 192\,000 / 16\,384 = 11.72$ segments a second, the spectrum takes
$13.81\ \mathrm{ms} \times 11.72\ \mathrm{s^{-1}} = 162\ \mathrm{ms/s}$, 16.2 % of a core. With FFTW, 2.73 times faster
at that length, the segment would take $13.81 - 11.32 + 11.32 / 2.73 = 6.64$ ms, about half; at 8192 points, with FFTW
3.41 times faster, $123.4 - 83.8 + 83.8 / 3.41 = 64.2\ \mu$s instead of 123.4 $\mu$s. These two are computed from the
measured times, not measured with FFTW in the spectrum.

### The zero-run coding stays the cheapest step, and deflate belongs after it

| Library | Level | Raw picture: size (kB) | Code (ms) | Decode (ms) | After the zero-run coding: size (kB) | Code, both (ms) | Decode, both (ms) |
|---|---|---|---|---|---|---|---|
| The gateway's zero-run coding alone | - | 45.9 | 0.118 | 0.018 | - | - | - |
| zlib 1.3 (Ubuntu) | 1 | 22.4 | 1.327 | 0.384 | 18.9 | 0.643 | 0.215 |
| zlib 1.3 (Ubuntu) | 4 | 18.9 | 2.524 | 0.829 | 17.6 | 0.893 | 0.208 |
| zlib 1.3 (Ubuntu) | 6 | 17.9 | 3.364 | 0.809 | 16.7 | 1.727 | 0.200 |
| zlib 1.3 (Ubuntu) | 9 | 17.5 | 9.404 | 0.793 | 16.5 | 4.775 | 0.196 |
| zlib-ng 2.2.4 | 1 | 27.5 | 0.331 | 0.145 | 22.6 | 0.325 | 0.121 |
| zlib-ng 2.2.4 | 4 | 19.3 | 1.264 | 0.131 | 17.9 | 0.751 | 0.110 |
| zlib-ng 2.2.4 | 6 | 18.6 | 1.685 | 0.126 | 17.4 | 1.092 | 0.106 |
| zlib-ng 2.2.4 | 9 | 17.4 | 4.524 | 0.127 | 16.4 | 2.308 | 0.108 |
| libdeflate 1.22 | 1 | 19.9 | 1.183 | 0.164 | 18.8 | 0.389 | 0.097 |
| libdeflate 1.22 | 4 | 18.5 | 1.280 | 0.149 | 17.4 | 0.579 | 0.091 |
| libdeflate 1.22 | 6 | 17.5 | 1.737 | 0.149 | 16.6 | 0.785 | 0.093 |
| libdeflate 1.22 | 9 | 17.3 | 3.261 | 0.146 | 16.5 | 2.298 | 0.091 |
| libdeflate 1.22 | 12 | 15.6 | 50.634 | 0.157 | 15.3 | 9.608 | 0.104 |
| brotli 1.2.0 | 1 | 21.4 | 0.364 | 0.701 | 21.4 | 0.338 | 0.228 |
| brotli 1.2.0 | 4 | 18.6 | 1.476 | 0.788 | 18.5 | 1.031 | 0.223 |
| brotli 1.2.0 | 6 | 16.3 | 2.313 | 0.778 | 16.4 | 1.758 | 0.236 |
| zstd 1.5.7 | 1 | 21.5 | 0.287 | 0.114 | 20.7 | 0.274 | 0.082 |
| zstd 1.5.7 | 3 | 19.5 | 0.337 | 0.144 | 19.2 | 0.327 | 0.081 |
| LZ4 1.9.4 | default | 28.0 | 0.191 | 0.064 | 25.6 | 0.221 | 0.052 |

The codings of the default persistence picture (32 traces, a 2 ms span; 8.7 % of the bytes lit), the means over its
twelve pictures and the median of three runs. After the zero-run coding, the time to code is the zero-run coding's and
the library's together, and the time to decode is the library's and the zero-run decoding's together, which is what the
gateway and a page would pay. Every case, level and run is in `comp_summary.txt`.

| Coding | 32 traces, 2 ms | 32 traces per sample, colour map | 32 traces, 1 ms | Infinite, 2 ms |
|---|---|---|---|---|
| The gateway's zero-run coding alone | 45.9 kB in 0.118 ms | 41.4 kB in 0.105 ms | 19.9 kB in 0.074 ms | 54.8 kB in 0.097 ms |
| Zero-run, then zlib 1.3, level 1 | 18.9 kB in 0.643 ms | 20.6 kB in 0.632 ms | 7.5 kB in 0.305 ms | 38.1 kB in 1.068 ms |
| Zero-run, then zlib-ng 2.2.4, level 1 | 22.6 kB in 0.325 ms | 23.5 kB in 0.306 ms | 8.8 kB in 0.158 ms | 48.6 kB in 0.475 ms |
| Zero-run, then libdeflate 1.22, level 1 | 18.8 kB in 0.389 ms | 20.5 kB in 0.372 ms | 7.7 kB in 0.188 ms | 41.2 kB in 0.560 ms |
| Zero-run, then libdeflate 1.22, level 6 | 16.6 kB in 0.785 ms | 18.7 kB in 0.724 ms | 6.5 kB in 0.319 ms | 37.7 kB in 0.965 ms |
| Zero-run, then brotli 1.2.0, quality 1 | 21.4 kB in 0.338 ms | 22.8 kB in 0.299 ms | 8.2 kB in 0.179 ms | 47.6 kB in 0.310 ms |

The zero-run coding alone and five libraries after it on the four cases of "What compressing the pictures saves and
costs": the mean coded size and the time to code a picture, both steps together, the median of three runs.

![Figure 9](figures/performance_picture_coding.png)

Figure 9. The mean coded size of a default persistence picture against the time to code it: each library after the
zero-run coding, the time including the zero-run coding's (solid lines and filled markers; zstd and LZ4 dashed, since a
browser has no decoder for them), and zlib on the raw picture as "What compressing the pictures saves and costs"
compared it (open markers). The zero-run coding alone lies above the plot at 45.9 kB and 0.118 ms (arrow). The labels
give the first and last level of each line. The median of three runs on the Linux computer
(`scripts_archive/fft_zlib_bench/fig_fft_zlib.py`).

The gateway's zero-run coding is the cheapest of the codings measured: 0.118 ms to code a default picture and 0.018 ms
to decode it, against 0.19 to 51 ms for the libraries on the same pictures, and it is the only one that lets the page
skip the zeros when it colours a picture. Its pictures are the largest, 45.9 kB on the default case.

Every deflate library coded the pictures smaller after the zero-run coding than on the raw picture, and in less time,
the zero-run coding's included (at zlib-ng's level 1 in the same time), because the library then reads about 46 kB
instead of 512 kB. brotli gave about the same sizes in less time; zstd and LZ4 changed little, and LZ4 took longer. zlib
at level 1 after the zero-run coding, the combination that "What compressing the pictures saves and costs" measured
through Python's zlib on the Windows laptop, gives 18.9 kB in 0.643 ms here, against 22.4 kB in 1.33 ms on the raw
picture.

libdeflate is the faster deflate at the same size. After the zero-run coding its level 1 gives 18.8 kB in 0.389 ms,
against zlib's 18.9 kB in 0.643 ms, and its level 6 gives 16.6 kB in 0.785 ms, against zlib's 16.7 kB in 1.727 ms; it
decodes in 0.14 to 0.54 of zlib's time. zlib-ng 2.2.4 is the fastest deflate at level 1, 0.325 ms, but its level 1
searches less and leaves the pictures 20 % larger than zlib's (22.6 kB), and with infinite persistence it shrinks the
zero-run coding only from 54.8 to 48.6 kB; at levels 4 to 9 it lies between zlib and libdeflate. The two other builds
give no reason to prefer them. Anaconda's zlib 1.3.2 codes the same bytes as Ubuntu's zlib 1.3 in 1 to 19 % more time.
Anaconda's zlib-ng 2.0.7 inflates its own level 4 to 9 codings of the raw pictures in 1.7 to 1.8 ms, 2.0 to 2.4 times
zlib's time and 8 to 22 times zlib-ng 2.2.4's, which no longer does so.

Of the formats a browser inflates by itself, brotli at quality 1 after the zero-run coding gives 21.4 kB in 0.338 ms,
between zlib-ng's level 1 and libdeflate's level 1 in size and close to both in time; its qualities 4 and 6 take more
time than libdeflate's levels for about the same size. The Compression Standard defines four formats for
`DecompressionStream`: `brotli`, `deflate`, `deflate-raw` and `gzip` [WHATWG, Compression Standard, Living Standard,
section 3, last updated 19 October 2026, https://compression.spec.whatwg.org/]. zstd and LZ4, which were faster still,
are not among them, so a page would need a decoder of its own for them, and they are in the tables only for comparison.
Whether every browser the pages run in already inflates `brotli` was not checked.

What deflate would buy is a smaller picture on the link. At 10 pictures a second, the zero-run coding alone takes 0.12 %
of a core and sends 459 kB/s on the default case; libdeflate's level 1 after it takes 0.39 % and sends 188 kB/s. Over
the four cases libdeflate's level 1 shrinks the zero-run coding 1.3 to 2.6 times, for 0.11 to 0.46 ms more per picture.
In one of the three runs its level 4 on the raw pictures took 2.2 times as long as in the other two, in all four cases;
these four are the only cells whose runs differ by more than 5 % of their median (216 of 220 within it), and the median
is not moved by one slow run. The page would inflate each picture before its zero-run decoding, with
`DecompressionStream`, which works asynchronously; the time a browser takes for that was not measured, and in compiled
code zlib and libdeflate took 0.04 to 0.30 ms per picture for both decoding steps.

### The choices left to the user

1. The FFT library. At the defaults the transforms take about 0.1 % of a core, so pocketfft does not limit the program
   there; a faster library would matter for long spectra with much overlap at high sample rates on many channels, up
   to 51 % of a core for the transforms with eight channels at the longest setting. The transforms are 64 to 82 % of a
   spectrum segment's time (48 to 67 % with the vector average), so such a library would make a segment about twice as
   fast. The candidates, each 2.2 to 4.5 times faster than pocketfft as measured, differ in licence and reach:
   - PFFFT: a licence in the BSD style (FFTPACK's notice from UCAR with its authors' notices, `LICENSE.txt`), a small
     C library with SSE, AVX and NEON chosen at run time. It transforms only lengths $2^a 3^b 5^c$ with $a \ge 5$ (its
     header), which covers the spectrum's and the spectrogram's lengths from 32 on; pocketfft would stay for 16 and
     for the other callers' lengths.
   - FFTW: the GNU General Public License, version 2 or later (its `COPYRIGHT`), which would extend to the engine as
     distributed.
   - MKL: the Intel Simplified Software License (October 2022, as Anaconda's package records it), x86 processors only,
     with run-time libraries of about 70 MB (41 MB for `libmkl_core`, 23 MB for its AVX2 kernels and 6 MB for
     `libmkl_rt`).
   - pocketfft as it is, which handles every length, under the 3-clause BSD licence that already accompanies the
     engine.
2. The persistence pictures' coding. The zero-run coding alone is the cheapest and needs no library. libdeflate's level
   1 after it would make the pictures 1.3 to 2.6 times smaller for 0.11 to 0.46 ms more per picture, 0.1 to 0.5 % of a
   core at 10 pictures a second. libdeflate is a C library under the MIT licence (as Anaconda's package records it); it
   would have to be in both builds, since the Windows build has no zlib ("What compressing the pictures saves and
   costs"), and the page would inflate with `DecompressionStream("deflate")` before its zero-run decoding. zlib-ng
   2.2.4 (zlib licence) is the faster choice at level 1 for larger pictures; zlib is slower than both at every level.
3. The snapshots' deflate. HDF5's deflate filter calls zlib's interface (`H5Pset_deflate` at level 4 in
   `gateway/src/files_data.cpp`; the recorder writes its files without compression). zlib-ng built with its
   zlib-compatible interface could stand in for zlib there; libdeflate, which codes whole buffers through its own
   interface only (`libdeflate.h`), could not. Neither was measured on snapshot data, and a snapshot is written once,
   not continuously.
