## 137. Four costs of the readout, the harmonic fit and the Filters page's previews are cut, with the same results

The open items of meters_csv_and_dsp_review.md, read again at b0897c99, ended with four costs that are not defects:
the readout's A-weighting evaluated afresh for every row (its row 22, performance_review.md C8), the readout's waveform
readings and correlation peak made again at every readout (row 15), the harmonic fit's Gram matrix built from all its
products at every frame (C11), and the Filters page's FIR previews (C24). The user asked to fix them all, in a separate
checkout; they were built on a branch of a local clone and merged. Figure 407 shows the four. Each keeps its results:
bit for bit where the arithmetic is the same, and to within a few units of the last place where it is reordered.
Table 337 gives the times before and after on the Linux test computer (i7-7567U), Figure 408 shows them, and Table 338
lists the checks.

![Figure 407](figures/framework_cost_fixes_flow.png)

*Figure 407. The four costs as built: the readout's rows share one set of A-weighting gains and its waveform readings
are made once per scope trace taken; the harmonic fit adds a few sums per frame and forms its Gram matrix from them
once; the Filters page's FIR responses advance from tap to tap by a rotation, and its long time responses are
convolved by FFT in blocks.*

### 137.1 The A-weighting's gains are made once per bin spacing

`meas_spectrum` (`gateway/src/measure.cpp`) weighted every bin of the band by `a_weighting_power`, the analytic
expression of IEC 61672-1, Annex E (a square root, four quadratic factors and a division), for every row of every
spectrum it measured. `a_weighting_bins` now keeps, in each thread, the gains of bins 0 to $n - 1$ for the bin spacing
they were made for; the rows of a spectrum and the spectra that follow at the same settings use them. Each gain is
`a_weighting_power`'s own value, so the readings are the same bit for bit, which the equal hashes of Table 337 confirm.
The saving is about 0.7 of a row's 6.3 ms at 262 145 bins, smaller than the review's list suggested: the rest of a row's
measurement, its sums, guards and harmonics, takes the larger part.

### 137.2 The readout keeps its waveform readings and its correlation peak

The readout, built five times a second while a page shows it, copied the scope trace's frames out of the input ring
and measured every channel: the mean, the rms, the extremes, the crossing frequency (with a padded transform of the
whole trace when the spectrum gives no frequency hint) and the pulse levels. On the Linux test computer that takes 0.94
to 0.95 ms for two channels of 0.2 s at 48 kHz and 27.3 to 27.9 ms for two channels of 1 s at 192 kHz without a hint
(Table 337), at every readout, also while the trace stays the same: the scope stopped, Single, or Hold plots. With $r$
readouts a second and $t_w$ the time of one trace's readings, the readings take

$$
L_w = r\, t_w
\tag{519}
$$

of the gateway's time a second. For the 1 s trace at 192 kHz,
$L_w = 5\ \mathrm{s^{-1}} \times 27.6\ \mathrm{ms} = 0.138$, 13.8 % of the gateway's thread; for the 0.2 s trace at
48 kHz, $L_w = 5\ \mathrm{s^{-1}} \times 0.95\ \mathrm{ms} = 0.0048$, 0.5 %.

The readings are now kept with the count of the scope traces taken (the pages' copies' count, and the Meters log's own,
which the trace CSVs share since Section 135.3), the frequency hints compared bit for bit, the rate and the channels; a
readout of the same trace with the same hints uses them, so a trace that stays is measured once. The correlation form's
peak is kept likewise with the count of the spectra taken. Two consequences: a stopped trace keeps its readings after
the ring has overwritten its frames, where the readout used to lose them, and while the scope runs every readout still
sees a new trace and measures it, with the padded transform when there is no hint. Making that last part cheaper would
mean finding the hint another way, which changes the frequency readings; it is left for the user to decide.

### 137.3 The harmonic fit forms its Gram matrix from 4K + 1 sums

The fit (`engine/src/harmonics.cpp`), which the meters run frame by frame and the stepped measurements per block, added
at every frame the weighted products of its basis, the constant and $\cos k\varphi$, $\sin k\varphi$ for
$k = 1 \ldots K$, to the lower triangle of its Gram matrix: $(2K + 1)(2K + 2)/2 = 231$ products for $K = 10$. A frame
now adds $C_j = \sum w \cos j\varphi$ for $j = 0 \ldots 2K$ and $S_j = \sum w \sin j\varphi$ for $j = 1 \ldots 2K$,
$4K + 1 = 41$ sums, the cosines and sines above $K\varphi$ continuing the basis's own recurrence, and the factorisation
forms the matrix once from them by the product-to-sum identities, with $S_0 = 0$ and $S_{-j} = -S_j$:

$$
\begin{aligned}
\sum w \cos m\varphi \cos n\varphi &= \tfrac{1}{2} \left( C_{|m-n|} + C_{m+n} \right), &
\sum w \sin m\varphi \sin n\varphi &= \tfrac{1}{2} \left( C_{|m-n|} - C_{m+n} \right), \\
\sum w \sin m\varphi \cos n\varphi &= \tfrac{1}{2} \left( S_{m+n} + S_{m-n} \right), &
\sum w \cos m\varphi \sin n\varphi &= \tfrac{1}{2} \left( S_{m+n} - S_{m-n} \right),
\end{aligned}
\tag{520}
$$

with the constant's row $C_0$, $C_k$ and $S_k$. A frame of the meters' path took 147 ns at 192 kHz and takes 79 ns
(28.2 and 15.2 ms for a second of frames, Table 337); a whole fit with its projections, which do not change, is 1.4 to
1.7 times faster. The meters' harmonic readings cost 1 to 3 % of a core at 192 kHz (performance_review.md, C11), so
about half of that is saved. The sums are added in another order, so the results change in their last digits: the
existing checks, whose input is rounded to float, pass as before, and a new check on double-precision samples gives the
amplitudes, phases and constant within $7.4 \times 10^{-15}$ FS of the truth for both windows, at a whole and at a
fractional number of frames per period. The review's closed forms for a constant frequency (C12) were not taken: they
lose precision near 0 Hz and near half the rate.

### 137.4 The Filters page's FIR previews advance by rotations and convolve by FFT

The previews (`gateway/src/input_filter.cpp`) evaluate the FIR's response at 600 frequencies for the plots, 3000 for
the group delay and 8191 for the noise bandwidth, each with a cosine and a sine per tap: for the case of Table 337, a
Gaussian low-pass of 205 taps, $2 \times 205 \times 11\,794 = 4.84$ million calls. `fir_response_at` now advances each
term from the one before by a rotation through $-2\pi f / f_s$ and takes the angle exactly at every 32nd tap, so that
the rotations' rounding cannot build up beyond 31 steps: $2 (1 + \lceil 205 / 32 \rceil) = 16$ calls a frequency,
0.19 million in all. Against the plain sum the response stays within $7.3 \times 10^{-15}$ of the sum of the taps'
magnitudes.

The time responses convolve the IIR part's impulse response, up to $2^{20}$ frames long (882 795 in this case), with
the FIR's taps: $882\,795 \times 205 = 181$ million products directly. `fir_convolve` keeps the direct sum up to about a
million products and convolves longer inputs by overlap-add in blocks of an FFT length $N$, the smallest power of two
at least 1024 and four times the taps, here 1024, each block taking $N - L + 1 = 820$ inputs, 1077 blocks of one
forward and one inverse transform. Against the direct sum the output stays within $9.2 \times 10^{-16}$ of its largest
value. The previews take 8.3 ms instead of 37.4 without the time responses and 23.2 ms instead of 206.7 with them.

One check needed review: coeff_import_check compares the response of a Gaussian convolved with imported taps against
its own sum of the convolved FIR's terms, relative to each value and to a floor of $10^{-8}$ of the largest. Deep in
the Gaussian's stopband the terms cancel to below $10^{-8}$ of their size, and two evaluations whose angles round
differently then part by about $5 \times 10^{-17}$ of the largest response, $5 \times 10^{-9}$ of the floor, about
$4 \times 10^{-8}$ dB at $-160$ dB, against the check's $10^{-9}$. Evaluating each term's factor as the product of
two exactly computed values instead of a rotation gave $8.7 \times 10^{-9}$, so the difference comes from the
angles' rounding, not from the rotations. That one comparison is held to $10^{-8}$ of the floor, $10^{-16}$ of the
largest response; the other response checks, against SciPy at 23 frequencies, keep $10^{-9}$ and pass.

### 137.5 The times and the checks

*Table 337. The times before and after on the Linux test computer, the mean of the medians of two rounds run
alternately (cost_bench_run.sh), and whether the results' hash is the same.*

| Case | Before (ms) | After (ms) | Faster | Results |
|---|---:|---:|---:|---|
| Readout A-weighting, `meas_spectrum` of 2 rows of 262 145 bins | 12.51 | 11.13 | 1.12 times | The same bit for bit |
| The same, 8 rows | 50.46 | 44.69 | 1.13 times | The same bit for bit |
| Waveform readings, 2 channels of 0.2 s at 48 kHz, no hint | 0.94 to 0.95 | Once per trace | | The same function |
| Waveform readings, 2 channels of 1 s at 192 kHz, no hint | 27.3 to 27.9 | Once per trace | | The same function |
| Harmonic fit, 1 s at 192 kHz, 1 channel, Hann | 24.81 | 16.15 | 1.54 times | Last digits |
| The same, whole periods | 23.70 | 14.26 | 1.66 times | Last digits |
| The same, 8 channels, Hann | 34.73 | 25.53 | 1.36 times | Last digits |
| The meters' path, `harmonics_basis` and `harmonics_fit_frame`, 1 s at 192 kHz | 28.20 | 15.15 | 1.86 times | Last digits |
| FIR preview, a 1 Hz high-pass and a 205-tap Gaussian at 192 kHz, responses only | 37.46 | 8.28 | 4.53 times | Last digits |
| The same with the time responses over 882 795 frames | 206.68 | 23.17 | 8.92 times | Last digits |

![Figure 408](figures/framework_cost_times.png)

*Figure 408. The times of Table 337 before and after the fixes on the Linux test computer, on a logarithmic axis, the
mean of two rounds' medians; the waveform readings are left out, since their function did not change and a kept trace
is not measured again.*

*Table 338. The checks of the fixes, on Windows (MSVC) and on the Linux test computer.*

| Check | What it adds or covers | Windows | Linux |
|---|---|---|---|
| `dsp_checks` | The fit on double-precision samples, both windows, two frequencies (8 checks) | 974 checks pass | Pass |
| `meters_checks`, `meters_check` | The meters' harmonic readings by the new fit | 120 and 117 checks pass | Pass, and 117 checks pass |
| `main_check` | A second readout of the same trace measures nothing again and gives the same text; a new trace is measured again (6 checks) | 1061 checks pass | 1061 checks pass |
| `filter_check` | The FIR response by rotations and the FFT convolution against the plain sums (3 checks) | 2733 checks pass | 2733 checks pass |
| `coeff_import_check` | One tolerance reviewed (137.4) | 184 checks pass | 184 checks pass |
| `files_check` | The trace CSVs over the readout's kept readings (Section 135.3) | 517 checks pass | 517 checks pass |
| `build.sh --run-checks` | Every check program and page check | | 0 compiler warnings; 11 engine diagnostics and 41 gateway check programs pass; of the 30 page checks, `page_logic_check` failed once in this run and passed in 16 runs of the same tree after it, with no page changed by these fixes |
