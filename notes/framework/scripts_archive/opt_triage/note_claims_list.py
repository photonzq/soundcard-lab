"""performance_review.md: a new section before "Repeating the measurements" that lists each claim of the optimization
review the user passed on, numbered C1 to C27, with its verdict and outcome still open; the claims are checked one by
one afterwards and the table and the per-claim text filled in (later scripts of opt_triage/). Refuses to run twice.
Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "notes" / "framework" / "performance_review.md"

SECTION = r"""## Suggested optimizations, each claim checked against the code

The user passed on a static review of the program's processing (no benchmark behind it) with suggestions for making it
faster or its timing steadier, and asked for each to be triaged: the small ones fixed at once where they make sense,
each reported as taken, not making sense, or not helping by a benchmark on the Linux computer (never on the Windows
one); the larger ones, which would need a redesign, marked here with a read of them. Each claim is checked against the
code first, since a suggestion built on a wrong premise is not worth measuring. The claims below are the review's,
in its order, numbered here; "Verdict" is whether the claim holds in the code, "Outcome" what was done.

| ID | Review | The claim | Verdict | Outcome |
|---|---|---|---|---|
| C1 | 3.1 | The engine's spectrum transforms every segment as soon as it is complete, while the results are published at most 30 times a second, so at high rates and overlaps most transforms are never seen in the latest-frame mode (`welch_feed`, `live.cpp`) | not yet checked | |
| C2 | 3.1 | At 192 kHz, 1024 points and 96.875 % overlap that is 6000 transforms a second a channel for 30 published, 99.5 % of them unseen | not yet checked | |
| C3 | 3.3 | A finite linear average that completes less than the publication interval after the last publication stays unpublished, since the completed average no longer advances `acc_end_index` (`live.cpp`, `spectrum.cpp`) | not yet checked | |
| C4 | 4.1 | Each segment's overlap is moved with `memmove` in the engine's spectrum and the gateway's spectrogram, $f_s\,o/(1 - o)$ samples a second a channel, 190 MB/s for eight channels at 192 kHz and 96.875 %; a circular buffer would avoid it | not yet checked | |
| C5 | 4.2 | A change of the averaging, its count, the cross pair, its polarity or the overload rejection rebuilds the whole spectrum: the window (seven cosines a sample for HFT144D, 3.67 million at 524 288 points), the FFT plan and the buffers | not yet checked | |
| C6 | 4.3 | Every configuration allocates the cross-spectrum and vector-average buffers and an FFT work buffer, whether used or not: 32 MiB for the vector average at 524 288 points and eight channels, about 12 MiB for the cross spectrum, 4 MiB of work the FFTW forward path does not need | not yet checked | |
| C7 | 5.1 | The gateway's readout, up to five a second, converts the whole spectrum from dB back to power and repeats every spectral measurement although the spectrum has not changed (a 524 288-point spectrum at 48 kHz and 50 % comes every 5.46 s, a held one never); caching them by the spectrum's result number and the measurement settings saves that | not yet checked | |
| C8 | 5.2 | The A-weighting gain is evaluated for every bin of every channel at every measurement; it depends only on the rate and the length | not yet checked | |
| C9 | 5.3 | `meas_peak_frequency` falls back, without a frequency hint, to an FFT of $4 \times 2^{\lceil \log_2 n \rceil}$ points even on a silent trace: 8 388 608 points and 224 MiB of temporary arrays for 10 s at 192 kHz; a constant trace could be recognised first | not yet checked | |
| C10 | 5.3 | Its peak search could use squared magnitudes and the three bins around the peak for the logarithmic interpolation, which gives the same result without a magnitude array | not yet checked | |
| C11 | 6.1-6.2 | The harmonic fit updates the whole lower triangle of its Gram matrix for every sample, 231 elements for ten harmonics; by the product-to-sum identities the matrix follows from $4K + 1$ weighted trigonometric sums, 41 for ten harmonics | not yet checked | |
| C12 | 6.3 | For a constant frequency and a Hann or rectangular window the Gram matrix has a closed form (geometric sums) | not yet checked | |
| C13 | 7 | A filtered periodic waveform's preparation evaluates the filter at every harmonic below $0.45 f_s$, while playback uses at most 2047: at 1 Hz and 192 kHz, 86 400 harmonics times up to 4095 taps, about 354 million tap evaluations, 97.6 % of them unused | not yet checked | |
| C14 | 7 | The render loop evaluates the raised-cosine weights of the harmonics near half the rate for every output sample, although at a fixed frequency they are the same every sample | not yet checked | |
| C15 | 8.1 | The periodic FRA's impulse response and its noise transform the same mean reference and response again: five forward transforms a result could be three for one channel, six could be four for two | not yet checked | |
| C16 | 8.2 | The FFTW inverse transform allocates a temporary array and copies the spectrum at every call; a variant that may overwrite its input would avoid both | not yet checked | |
| C17 | 8.3 | The two-channel stepped sine demodulates reference and response separately and computes its segments twice; the window, the reference quadratures and the 2 x 2 normal matrix could be shared | not yet checked | |
| C18 | 9.1 | The lock-in's statistics scan the whole history twice per snapshot, ten a second: up to 32 MiB a demodulator per snapshot, 2.5 GB/s for eight at the largest history; blockwise running statistics (Chan's update) would not | not yet checked | |
| C19 | 9.2 | The synchronous mean rescans its whole buffer once per window to bound rounding, a burst of $O(L)$; a second, fresh sum swapped in at each wrap would spread it | not yet checked | |
| C20 | 9.3 | `lockin_piece` allocates a new `std::vector<float>` for every published batch | not yet checked | |
| C21 | 10 | The vector average evaluates a sine and a cosine per bin and channel for each triggered segment, although the rotation is the same for every channel; a recursive rotation with exact re-evaluation would do | not yet checked | |
| C22 | 10 | The correlation computes the largest cross-spectrum magnitude also without the phase transform, which does not use it, and two `hypot` per bin with it | not yet checked | |
| C23 | 10 | `sweep_power_spectrum` builds its 7-term Blackman-Harris window and its normalization at every call | not yet checked | |
| C24 | 10 | The gateway's FIR response previews evaluate a sine and a cosine per frequency and tap; the engine's recurrence with exact re-evaluation every 32 taps would be cheaper; the uniform grid spans 8192 points including half the rate, spacing $f_s/16382$ | not yet checked | |
| C25 | 11 | The channels' transforms run one after another on the engine's command thread, so a long transform delays commands; independent channels could be transformed in parallel, and the analysis moved to a worker of its own | not yet checked | |
| C26 | 12 | On the zoom spectrum (plan Section 99): transform only when a new decimated sample arrives; a complex-to-complex FFT that keeps the complex DC bin; the half-band's zero taps lie at even, not odd, distances from the centre (a wording error in 99.4); no sliding DFT at first | not yet checked | |
| C27 | 13 | Leave alone: single-precision transforms, the GPU, hand-written FFTs, global fast-math flags, FFT convolution in place of the streaming FIRs | not yet checked | |

"""

raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
if "## Suggested optimizations, each claim checked against the code" in s:
    sys.exit("the section is there already")
anchor = "## Repeating the measurements"
if s.count(anchor) != 1:
    sys.exit("the anchor was not found once")
s = s.replace(anchor, SECTION + anchor)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("inserted the claims")
