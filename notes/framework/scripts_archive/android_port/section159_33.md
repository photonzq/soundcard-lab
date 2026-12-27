### 159.33 PFFFT is not limited to powers of two, and the lengths it cannot transform belong to transforms that run once, which pocketfft would keep

The user asked whether PFFFT takes powers of two only, and whether that would be a problem. It takes more. The marton78
fork transforms real data of $N = 2^a 3^b 5^c$ points with $a \geq 5$, that is, a multiple of 32 whose other prime
factors are 3 and 5 (`research_records/fft_neon/open_source_libraries.md`, item 4, from the fork's `pffft_double.h`;
Section 158.2). Every power of two from 32 qualifies, and so do, for example, $48000 = 2^7 \cdot 3 \cdot 5^3$ and
$96000 = 2^8 \cdot 3 \cdot 5^3$; $44100 = 2^2 \cdot 3^2 \cdot 5^2 \cdot 7^2$ does not, nor does any odd length, such as
an MLS period $2^m - 1$. Of the program's candidates, the one that takes powers of two only is SLEEF's DFT (Section
158.2).

It would not be a problem, because Section 158.5's design (Figure 470) keeps a pocketfft plan for every length that
PFFFT does not transform, inside the same plan of `fft.h`. No caller changes and every length still works; only those
lengths would not gain PFFFT's speed. Reading the program's calls of `fft_reald_create` and `fft_reald_create_reused`
sorts them into three groups.

- Transforms that run continuously, all of powers of two (Section 158.1): the spectrum and the cross-spectrum
  (`spectrum.cpp`, `xspectrum.cpp`, 1024 to 524288 points), the correlation page's records (`correlation.cpp`,
  $M = N$ or $2N$), the zoom spectrum (`zoom.cpp`), and the gateway's reused plans (`processing.cpp`).
- Transforms that run once per measurement, with lengths rounded up to a power of two in the code: the swept FRA's
  deconvolution and its response (`fra.cpp`, where `fra_sweep_deconvolve` and `fra_ir_to_response` refuse any other
  length), the gateway's impulse, harmonics and decay calculations (`fra_calc.cpp`, `sweep_harmonics.cpp`,
  `decay_views.cpp`), the delay estimate (`delta_est.cpp`), the input filter's long convolutions (`input_filter.cpp`)
  and the measurements' spectra (`measure.cpp`, four times the next power of two).
- Transforms of any length, which would stay on pocketfft whenever their length has a prime factor above 5 or fewer
  than five factors of 2: the periodic FRA's deconvolution and noise over one period of its excitation (`fra.cpp`,
  `fra_periodic_deconvolve` and `fra_periodic_noise`; an MLS period is odd), the Sweeps page's spectrum of each step's
  record (`sweep_calc.cpp`, `sweep_power_spectrum`, the record's own length), and the generator's tables, its filtered
  periodic sources and the filter designs (`generator.cpp`, `gen_filter.cpp`, `genfilter_design.cpp`, `genmod.cpp`),
  which run when a source or a design changes.

The last group runs at most once per measurement, step or change. Taking pocketfft's 3.4 GFLOPS at 64k points in the
published phone chart (Section 159.30), a record of $N = 48000$ points, one second at 48 kHz, with
$\log_2 48000 = 15.55$, takes $2.5 \times 48000 \times 15.55 / (3.4 \times 10^{9}\ \mathrm{s^{-1}}) = 0.55$ ms, small
beside the second the record lasts. What PFFFT's length rule costs is therefore the two paths in one plan, which
`fft_checks` would test with lengths of each kind, as Section 158.6 asks.
