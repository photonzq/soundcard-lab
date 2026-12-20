# Open STI code against MATLAB's IEC 60268-16:2020 implementation

The speech transmission index (STI) is a row still to build in plan Table 29. Its computation from an impulse response
needs the tables of IEC 60268-16:2020 Annex A, which the project does not hold. This record lists which sources hold
those tables and how their results compare, as a basis for deciding how to build it. The comparison ran on the Windows
computer in MATLAB R2026a with the Audio Toolbox, through `scripts_archive/sti_check/sti_compare.m`.

## REW cannot be used as a source

REW is free to use but closed source. Its licence says "You may not, and may not attempt to, modify, reverse engineer,
disassemble or decompile Room EQ Wizard" (REW EULA, §3.2, https://www.roomeqwizard.com/eula.html). Its STI is part of
the paid Pro upgrade.

## Three readable implementations hold the tables

- **Cieslar-Simon/STI** (https://github.com/Cieslar-Simon/STI) is MATLAB code under GPL-3.0, created on 26 May 2025
  with its last push on 3 June 2025. It covers the full direct STI (`fullsti.m`), STIPA (`stipa.m`) and the indirect
  method from an impulse response (`STI_IR.m`). Its `control_measurements` folder holds measurements at two positions:
  STIPA recordings, a 94 dB SPL calibration recording, impulse responses measured with REW, and files named
  `IR_ESS_*`. The `IR_ESS_*` files are recordings of the sweep, not impulse responses: their energy spreads over about
  3 s and their crest factor is 4 to 6, against 90 to 155 for the REW responses.
- **rajmic/Speech-Transmission-Index-STI** (https://github.com/rajmic/Speech-Transmission-Index-STI) has no licence
  file. It was created on 15 September 2025 and last pushed on 8 October 2025. It is the same code base:
  `fullsti.m`, `octave_band_analysis.m`, `convolution.m` and `analyze.m` are identical byte for byte, `sti_ir.m`
  differs from `STI_IR.m` in its help text, and `stipa.m` and `generateStipaSignal.m` differ. Its companion paper
  (Rajmic, Schimmel, Cieslar et al., arXiv:2510.03825, https://arxiv.org/abs/2510.03825) follows IEC 60268-16:2020 but
  prints none of the tables; it cites the standard's Tables A.1 to A.3 instead (Section II-A3, steps 6 and 10). The
  header of `sti_ir.m` names edition 3 of the standard, while its references and table citations are to the 2020
  edition.
- **MATLAB's `speechTransmissionIndex`** (Audio Toolbox R2026a, installed on the Windows computer) is readable source
  that states it follows IEC 60268-16:2020. The tables are in `+audio/+internal/mtf2sti.m`: Table A.1 (male weights),
  Table A.2 (masking against level), Table A.3 (reception threshold), and Table A.4 for the default operational speech
  levels in `speechTransmissionIndex.m`.

The weights $\alpha_k$ and $\beta_k$ (Table A.1, male), the three-piece masking slope of Table A.2 and the reception
threshold of Table A.3 are the same, value for value, in MATLAB's `mtf2sti.m` and in the repositories' `sti_ir.m`.
They are not reproduced here, because whether the standard's tables may be copied into the project is the user's
decision.

## The implementations differ in method, not in their tables

| Step | MATLAB `speechTransmissionIndex` | The repositories' `sti_ir.m` |
|---|---|---|
| Octave filters | One-octave bank of order 24 (72 dB per octave, after Cabrera et al., Building Acoustics 21(3), 181–198, 2014, doi:10.1260/1351-010X.21.3.181), run backwards | `octaveFilter` with a bandwidth of half an octave and order 18, run forwards |
| Modulation frequencies | Exact, $10^{n/10}$ Hz for $n = -2 \ldots 11$ | The nominal values 0.63 to 12.5 Hz |
| Span of the Schroeder sum | The whole response | The largest whole number of periods of each modulation frequency |
| Masking intensity | The total intensity of the band below, speech and noise (its Annex M steps 5e to 5h) | The speech intensity of the band below only |
| Levels when none are given | Table A.4's operational speech levels and a background noise following the NC-35 curve, with the noise's effect, masking and the reception threshold applied | No noise and no masking |

MATLAB's function needs only the impulse response, but takes the speech and noise levels as optional arguments
(`OperationalSignalLevel`, `OperationalNoiseLevel`, and `RawSignalLevel` and `RawNoiseLevel` for the levels while the
response was measured). Without them it uses its defaults, the NC-35 noise included, so a call with the response alone
computes the STI of the system in an NC-35 room. Without background noise the masking intensities of the two
implementations are the same.

## The comparison

The cases are exponential decays of white noise, one realisation each, with the same reverberation time $T$ in every
band. Their modulation transfer is $m(F) = 1/\sqrt{1 + (2\pi F T/13.8)^2}$ (Schroeder's formula for
$h^2 \propto e^{-13.8\,t/T}$), and the analytic column applies the STI chain to it without masking. The other two cases
are the repository's REW impulse responses for its positions 1 and 2. The MATLAB columns are, in order: the
response alone, with the operational noise and the auditory contributions turned off; Table A.4's speech levels with
masking and the threshold but no noise; the NC-35 noise against those speech levels without masking; and the
function's defaults, both together. "Repository method" is `sti_ir.m` as read, re-implemented in `sti_compare.m`
rather than run from the repository, without noise or masking; the last column is the same with one-octave filters.

| Case | Analytic | MATLAB, response alone | MATLAB, masking | MATLAB, NC-35 noise | MATLAB, defaults | Repository method | Same, one-octave filters |
|---|---|---|---|---|---|---|---|
| Decay, $T = 0.5$ s | 0.736 | 0.741 | 0.737 | 0.671 | 0.669 | 0.744 | 0.738 |
| Decay, $T = 1$ s | 0.588 | 0.584 | 0.581 | 0.538 | 0.536 | 0.575 | 0.582 |
| Decay, $T = 2$ s | 0.437 | 0.443 | 0.441 | 0.416 | 0.415 | 0.440 | 0.439 |
| REW response, position 1 | – | 0.781 | 0.779 | 0.694 | 0.693 | 0.766 | 0.783 |
| REW response, position 2 | – | 0.752 | 0.748 | 0.677 | 0.675 | 0.767 | 0.754 |

For the same two positions the paper reports 0.77 and 0.77 from REW itself, 0.79 and 0.76 from EASERA, and 0.75 and
0.73 from its own indirect method on its sweep measurements (arXiv:2510.03825, Tables II and III, means).

MATLAB with the response alone reproduces the analytic values within 0.006, which is the spread expected of a single
noise realisation. The repository's method differs from MATLAB by up to 0.015, and the half-octave filters account for
almost all of it: with one-octave filters it agrees with MATLAB within 0.002 on both REW responses. At Table A.4's
speech levels, masking and the reception threshold lower the STI by only 0.002 to 0.004. The drop of the defaults, 0.03
to 0.07 on the decays and 0.08 to 0.09 on the REW responses, comes almost entirely from the NC-35 background noise. The
assumed speech and noise levels therefore move the result more than any difference in the filters. REW's own 0.77 at
both positions lies nearer the values without noise; which levels REW assumed is not stated in the paper.

## A third open implementation, and a public benchmark that prints the tables

**ahmad-abosrea/ISIMPA-STI-tools** (https://github.com/ahmad-abosrea/ISIMPA-STI-tools) is Python under
GPL-3.0-or-later, created and last pushed on 10 September 2026. It adds the full STI (male weighting, from an impulse
response) and %ALcons to I-Simpa, the room-acoustics simulator, whose licence it must follow. Its `sti_math.py` holds
the weights, the masking slope and the reception thresholds, and applies background noise, masking from the band below
and the threshold together, $m' = m\,I_s/(I_s + I_n + I_{\mathrm{am}} + I_{\mathrm{rt}})$; its masking intensity comes
from the speech level of the band below. Its `sti_tool` separates the octave bands by setting the FFT bins outside
$f_c/\sqrt 2$ to $f_c\sqrt 2$ to zero. Its `THIRD-PARTY-NOTICES.md` states that it holds no third-party code, that the
rajmic repository was only consulted for lack of a licence, and that its constants were checked against two open
sources: H. J. M. Steeneken's "Basics of the STI measuring method" (https://www.steeneken.nl, Tables I and II, not read
here) and the benchmark below. It reports the benchmark's STI of 0.311 as 0.3107 (`tests/BENCHMARK_A21.md`).

**Benchmark problem A-21 of the Architectural Institute of Japan**
(https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html) gives an impulse response (`a21.fb`, 288 000
little-endian float32 samples at 48 kHz: white noise decaying with a reverberation time of about 3 s), the speech level
with the noise included and the background noise level per octave band, and the STI computed to IEC 60268-16:2020 by
three contributors: 0.311 (Hoshi), 0.311 (Okubo) and 0.310 (Nishikawa). The page works the calculation through in 18
steps, with the MTF to five decimals at every band and modulation frequency, and prints the standard's Table A.1
(weights), Table A.2 (masking against the level of the band below) and Table A.3 (reception threshold). Its Steps 8 to
11 take the masking from the speech and noise of the band below, $I_k = 10^{L_k/10}$ with $L_k$ the combined level,
as MATLAB does. The notes of its Steps 9 and 11 refer to Tables A.3 and A.2 the other way round from its own table
captions; the captions agree with MATLAB's and the GPL code's numbering. Its Step 3 lists 5.3 Hz where 6.3 Hz is
meant.

`scripts_archive/sti_check/sti_aij_a21.m` runs MATLAB's function on A-21 with the page's speech and noise levels:

| Quantity | MATLAB | A-21 |
|---|---|---|
| STI | 0.3120 | 0.311, 0.311, 0.310 |
| MTI, 125 Hz to 8 kHz | 0.132, 0.290, 0.329, 0.326, 0.324, 0.319, 0.292 | 0.131, 0.284, 0.330, 0.324, 0.322, 0.319, 0.292 |
| MTF at 0.63 Hz, 125 Hz to 8 kHz | 0.737, 0.764, 0.740, 0.759, 0.754, 0.751, 0.753 | 0.740, 0.770, 0.740, 0.760, 0.754, 0.752, 0.754 |

The STI agrees within 0.001 and every MTI within 0.006. The MTF differs most in the two lowest bands and at the highest
modulation frequencies, where it is small and its apparent signal-to-noise ratio is clipped at $-15$ dB in any case;
the octave filters differ there. Taking the masking from the speech intensity alone instead changes no MTI by more
than 0.00004 and leaves the STI at 0.3120: at A-21's levels, 50 dB and below, the masking intensity is $10^{-4}$ of
the band below or less. The choice matters only at high levels with loud noise in the lower bands.

## What this means for building STI here

- The tables themselves are in IEC 60268-16:2020 Annex A, which can be bought. The AIJ benchmark page prints Tables A.1
  to A.3 openly, with a complete worked example, so the numbers can be cited to a public source rather than taken from
  anyone's code. MATLAB's function, licensed to the user, can serve as an independent numerical reference for the
  project's checks, beside the analytic decays.
- Benchmark A-21 is a ready check for an implementation of our own: an impulse response, the levels, the MTF at every
  band and modulation frequency, and the STI from three contributors.
- The GPL repository adds a third implementation and measured data for comparison: REW impulse responses and STIPA
  recordings at two positions, and a 94 dB calibration recording.
- Copying the table values from the GPL code, from MathWorks' code or from the standard into the program is a licence
  question for the user.
- The level handling changes the result most: the speech level (Table A.4's defaults or a calibrated measurement), the
  background noise (none, a default curve such as MATLAB's NC-35, or a measured spectrum) and the masking intensity.
  It needs a decision of its own.
