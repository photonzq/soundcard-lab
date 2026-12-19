### How each claim was checked and measured

Each claim was read against the code of main at ebed497a, the functions it names and their callers, and its arithmetic
was done again from the code's own rules. Where a claim holds and has a small, local fix, the fix was made at once, one
commit per claim, each with a check of its own. The fixed tree, an export of ebed497a with the changed files copied over
it, was built on the Linux computer with the release options (FFTW, zlib-ng, HDF5 static) and passed all thirteen of the
engine's diagnostic programs and the gateway's main, generator, sweep and calibration checks, with no compiler warning.
The time each fix saves was measured there by two benchmark programs, `opt_bench_engine.cpp` and `opt_bench_gateway.cpp`
(`scripts_archive/opt_triage`), each built twice, once against the libraries of main and once against the same libraries
with the fixes, and run alternately twice, before, after, before, after, with no engine, gateway or build running. Every
case also prints a hash of what it computed, so that the two builds can be compared for identical output as well as for
time. The times are the means of the two rounds' medians; all are in the tables of the subsection "Measured before and
after" below. The larger claims, which would need a redesign, are marked with a read instead of a fix.

### Most latest-frame transforms at high rates and overlaps are never published (C1, C2)

The engine transforms every segment as soon as it is complete, whatever the average: `welch_feed` (`spectrum.cpp`) calls
`process_segment` for each segment, and `live.cpp` publishes the spectrum only when the newest segment ends at least $P$
frames after the end last published, with $P$ = `min_publish_frames`, the gateway's 1/30 s (`kSpectrumPublishS`),
$\mathrm{round}(f_s/30)$ frames, so that the page gets at most 30 spectra a second. In the latest-frame mode
(`AVG_NONE`) each segment replaces the one before. With $N$ points, the overlap $o$ and the hop
$h = \mathrm{round}\big(N(1-o)\big)$, a spectrum is therefore published every $\lceil P/h \rceil$ segments, and the
share of transforms never published is

$$u = 1 - \frac{1}{\lceil P/h \rceil} \quad \text{for } h < P, \qquad u = 0 \quad \text{for } h \ge P.$$

| $f_s$ | $N$ | $o$ | $h$ | $P$ | $\lceil P/h \rceil$ | $u$ | the review |
|---|---|---|---|---|---|---|---|
| 48 kHz | 8192 | 50 % | 4096 | 1600 | 1 | 0 | |
| 192 kHz | 8192 | 50 % | 4096 | 6400 | 2 | 50 % | 36 % |
| 192 kHz | 8192 | 87.5 % | 1024 | 6400 | 7 | 85.7 % | 84 % |
| 192 kHz | 8192 | 96.875 % | 256 | 6400 | 25 | 96 % | |
| 192 kHz | 1024 | 96.875 % | 32 | 6400 | 200 | 99.5 % | 99.5 % |
| 192 kHz | 524 288 | 96.875 % | 16 384 | 6400 | 1 | 0 | |

Both claims hold. The review's 36 % and 84 % are the continuous share $1 - h/P$, $1 - 4096/6400$ and $1 - 1024/6400$,
where the code publishes whole segments, which gives 50 % and 85.7 %; C2's 99.5 % is exact, since $6400/32 = 200$ is
whole. There is one more case of the same waste: after a stall of the engine's command thread, `live_poll` feeds
everything the input ring gathered meanwhile, up to its 10 s, and transforms all of it in one burst, although only the
newest segment can be shown.

The cost is that of the transforms themselves. At 1024 points a forward transform took 1.3 µs on the Linux computer, so
the 6000 transforms a second of C2 take $6000\ \mathrm{s^{-1}} \times 1.3\ \mu\mathrm{s} = 7.8\ \mathrm{ms/s}$, 0.8 % of
a core per channel before the window and the powers, 6 % for eight channels, and 99.5 % of that is never shown. At the
default settings nothing is lost.

**Read.** This is a change of the feed, not a local fix. Its cheapest form leaves everything as it is except the
transform: after each publication `live.cpp` would tell the Welch the earliest end it can publish next, the last one
plus $P$; in the latest-frame mode, with no trigger and $P > 0$, `welch_feed` would still check every segment for
clipping, so that the count of rejected segments stays the same, keep the hop grid and the indices, and leave out only
the transform of a segment that ends before that end. The segment that reaches it is transformed as now, so the
published spectra and their cross rows stay bit for bit the same, and the transforms fall by the factor
$\lceil P/h \rceil$. The one difference the page could show is Hold, which would keep the spectrum last published
instead of one up to a thirtieth of a second newer. The review's form, a transform at publication time of the newest
segment read back from the input ring, as the triggered path does it, saves the same but has to reproduce the hop grid,
the breaks, the rejected count, the indices, Hold, $P = 0$, the cross row and the input filter's output, which the ring
does not hold. Either matters only for short segments at high overlaps and rates, settings whose extra spectra the page
cannot show anyway. My read: the first form, if such settings are in use; otherwise leave it.

### A completed linear average was not published when it completed within the publication interval (C3)

A linear average of $M$ segments stops adding segments once it is complete: `welch_feed` skips `process_segment` while
`welch_complete` holds, so `acc_end_index` no longer moves. `live.cpp` published only when `acc_end_index` lay at least
$P$ frames past the end last published, so an average whose last segment ended less than $P$ frames after the last
publication stayed on the page at its last-but-one state for good, without its Complete flag. That happens whenever
$h < P$ and the average's last segment is not the $\lceil P/h \rceil$-th since the last publication. At 192 kHz, 8192
points and 50 % overlap, for example, $h = 4096 < P = 6400$: the first segment is published, then every second one, so
any even count of segments ended one short of its last. The claim holds. The fix publishes a completed average at once:
the publication test in `live.cpp` also passes when `welch_complete` holds. `core_checks` gains
`check_complete_average_published`: at 48 kHz, 4096 points, a hop of 2048 frames, an average of two and $P = 3200$
frames, the first segment is published, the second ends 2048 frames later and is now published with its Complete flag,
and later data publish nothing more. Taken, commit a349cfcd.

### Moving each segment's overlap costs a few per cent of the transforms that come with it (C4)

After every segment `welch_feed` moves the last $N - h$ samples of each channel to the start of the segment with
`memmove`, so for $C$ channels of 4-byte samples it moves

$$B = 4 f_s C\,\frac{N - h}{h} \approx 4 f_s C\,\frac{o}{1 - o}$$

bytes a second, $4 \times 192\,000 \times 8 \times 31 = 190$ MB/s for eight channels at 192 kHz and 96.875 %, as the
review says. The same setting at 8192 points transforms $8 \times 192\,000 / 256 = 6000$ segments a second at 20 µs
each, $6000\ \mathrm{s^{-1}} \times 20\ \mu\mathrm{s} = 12\ \%$ of a core, while moving 190 MB/s within the processor's
caches (31 KiB a channel per segment) takes about 1 %; the gateway's spectrogram moves at most 10.8 MB/s. The claim
holds, but the move is a few per cent of the work it comes with, and a circular segment buffer would change every reader
of the segment. Two things found beside it cost more. With overload rejection on, the clip scan in `welch_feed` reads
the whole segment again for every segment, each sample $N/h$ times (32 at 96.875 %); the index of the newest clipped
sample, kept while the segment fills, would make it one comparison per sample. And the Generator page's preview moves
its 2.2 s scope history with `memmove` at every pump pass, under the gateway's lock: 25 MB/s at 48 kHz in stereo, up to
400 MB/s at 192 kHz and eight channels. **Read:** leave the segment buffer; the clip scan's one-comparison form and a
circular history for the Generator preview are the parts worth doing, both small, if the user wants them.

### Every spectrum setting rebuilds the whole spectrum, but once per change (C5)

The page sends its spectrum settings to the gateway in one message (`spectrum_message`, `main_page.cpp`). A change of
any of them, the length, the window, the overlap, the averaging, its count or time, the cross form, the pair, the
polarity, the trigger, the overload rejection or the vector average, sends `CMD_SPECTRUM_SET` (`spectrum_set`) and, with
a cross form, `CMD_SPECTRUM_CROSS` after it. The engine's `live_set_spectrum` then frees the Welch and builds it again:
the window (one cosine per term and sample, $7 \times 524\,288 = 3.67$ million for HFT144D at the largest length), the
FFT plan (from the wisdom file) and its ten buffers. The claim holds and is broader than stated: the pair and the
polarity, which `welch_set_cross` alone would serve with a restart of the average, rebuild everything too. The rebuild
took 41.7 ms at 524 288 points and eight channels with HFT144D, and 0.65 ms at 8192 points and two channels. Not
helping: the rebuild happens once per change of a setting, and the average it restarts needs its first segment before
anything shows, 524 288 frames, 10.9 s at 48 kHz and 2.7 s at 192 kHz, beside which 42 ms is under 2 %; the engine's
input ring holds 10 s, so the thread's pause loses nothing. Keeping the plan, the window and the buffers when the
length, the window and the channels stay would save it if it ever matters.

### Buffers the configuration does not use are allocated and zeroed anyway, once per restart (C6)

`welch_init` allocates the two cross-spectrum copies, the cross average, the vector average and the FFT's work buffer
whatever the configuration: at 524 288 points and eight channels $4 + 4 + 4 + 32 + 4 = 48$ MiB. `welch_clear` zeroes the
cross and vector averages, 36 MiB of the 52 MiB it zeroes, at every restart, which also makes them resident when they
are not used. `live_init` allocates the triggered spectrum's frame buffer, $N_\mathrm{max} \times C \times 4$ bytes, 16
MiB for eight channels, once, used only by the triggered spectrum; it stays untouched, so it takes no memory until then.
The claim holds. The zeroing, the first touch of the pages included, took 22.4 ms at 524 288 points and eight channels
and 5 µs at 8192 and two. Not helping, for the reason of C5: it happens once per restart, before a segment of several
seconds; the 36 MiB it makes resident at the largest size are small beside the computer's memory. If the rebuild of C5
is ever avoided, allocating the cross and vector buffers only when they are used fits into that change.

### The readout repeats its spectral measurements on an unchanged spectrum (C7, C8)

`main_readout` (`main_page.cpp`) is built at most five times a second while a page shows the readout or the Meters log
saves it, under the gateway's lock. Each time it converts the published spectrum from float dB back to power
(`spectrum_power_rows`, a `pow` per bin and row), runs `meas_spectrum` per row and `meas_crosstalk` over the rows, and
with the J-test on `meas_jtest` per row, whether or not the spectrum has changed since. A 524 288-point spectrum at 48
kHz and 50 % overlap changes every $262\,144 / 48\,000 = 5.46$ s, so 26 of 27 readouts repeat the same work, and a held
or completed spectrum never changes. Inside `meas_spectrum` the A-weighting's power gain is evaluated for every bin of
the band and again for the fundamental's lobe (C8). Both claims hold; the review's list leaves out the J-test, and the
waveform measurements, which change with every scope trace, are not part of it. On the Linux computer, at 524 288 points
and two channels, the conversion took 8.9 ms, the two rows' measurements 13.6 ms and the crosstalk 0.47 ms, together 23
ms a readout: five a second are 12 % of a core, each holding the gateway's lock for 23 ms, all of it repeated while the
spectrum stays the same. **Read:** worth doing. A cache of the rows' measurements, the crosstalk and the frequency
hints, kept with the gateway's count of spectra taken from the engine (the result's own number starts again with each
engine) and with the measurement settings (the band, the harmonics, the J-test's word length and margin), would leave
only the JSON. It touches `main_page.cpp` only and is ready to be built if the user wants it.

Found beside it, by reading the code and not tested: the readout's spectrum and scope results are taken from the engine
only in `send_engine_traces`, which runs only while a page is open (`gw_core.cpp`), while the Meters log also builds
readouts without a page (plan Section 56.4). Without a page the log would therefore record the measurements of the last
results taken, again and again, as if they were new.

### A silent trace was transformed to find no line, through an array of magnitudes (C9, C10)

`meas_peak_frequency` (`measure.cpp`) gives the waveform's frequency when the spectrum gives no fundamental, with the
spectrum off or on a row without a line. It transforms the trace zero-padded to $4 \times 2^{\lceil \log_2 n \rceil}$
points: for 10 s at 192 kHz, $n = 1\,920\,000$ and $2^{\lceil \log_2 n \rceil} = 2\,097\,152$, so 8 388 608 points, in
three arrays of 64 MiB and one of 32 MiB for the magnitudes, 224 MiB, up to five times a second per channel under the
gateway's lock. On digital silence every bin is zero and the result is NaN after all that work. Both claims hold. The
fixes: the minimum and the maximum are tracked in the mean's loop and a constant trace returns NaN at once (C9); the
peak is sought by its squared magnitude, and only the parabola's three bins take a `hypot`, so no array of magnitudes is
kept (C10). For traces of float samples, which are all the gateway holds, C9 changes no result: $n$ equal floats sum
exactly below $2^{29}$ frames, a float carrying 24 significant bits and a double 53, so the old mean equalled every
sample and the old transform was all zeros. C10 finds the same bin unless two bins' magnitudes agree to within a few
parts in $10^{16}$; the main check's frequency cases against numpy still pass, and three constant traces were added to
it. Measured on 10 s at 192 kHz: silence 278 ms before and 2.6 ms after; a 1 kHz tone in noise 308 ms before and 267 ms
after, with the same result to the last digit. About half of the remaining time is the transform itself, 124 to 143 ms
at 8 388 608 points; the rest is the Hann window's cosine per sample and the zeroing of three 64 MiB arrays. Taken,
commits 48b8caf1 (C9) and 241a3482 (C10).

### The harmonic fit's Gram matrix could be formed from 4K + 1 sums (C11, C12)

The harmonic fit (`harmonics.cpp`), which the meters run frame by frame and the stepped measurements per block, adds
every frame the weighted products of its basis, the constant and a cosine and a sine of each of $K$ harmonics, to the
lower triangle of its Gram matrix: $(2K + 1)(2K + 2)/2 = 231$ elements for $K = 10$. Each product of two basis functions
is, by the product-to-sum identities, half the sum or difference of a cosine or sine of $(m \pm n)\varphi$, so the whole
matrix follows from the weighted sums of $\cos j\varphi$ for $j = 0 \ldots 2K$ and $\sin j\varphi$ for
$j = 1 \ldots 2K$, $4K + 1 = 41$ sums, as the review says (C11). For a constant frequency and a rectangular or Hann
window those sums are geometric series with closed forms (C12). Both claims hold. The payoff is smaller than the ratio
$231/41$ suggests: each frame also takes three trigonometric calls (the window's cosine and the cosine and sine of
$\varphi$) and the recurrence for the basis, which the sums need up to $2K$ instead of $K$, and the right-hand sides of
every channel stay. The fit costs the meters about 1 to 3 % of a core at 192 kHz, so the gain is at most a per cent or
so, against a different order of summation that changes the results' last digits, and closed forms that lose precision
for frequencies near zero and near half the rate. **Read:** not now; if the meters' load ever matters, C11 first, with
the checks' tolerances reviewed.

### Filtered periodic waves prepared harmonics never played, and the conversion could overflow (C13)

A filtered wave is prepared (`gen_filter.cpp`, `prepare_wave`) as a table played by harmonics: each of its harmonics
times the filter's response there, $C_k H(k f)$. It evaluated the response at every harmonic below $0.45 f_s$,
$K = \lfloor 0.45 / f \rfloor$ with $f$ in cycles per frame, while `harmonic_value` plays at most `kMaxCycleHarmonics` =
2047 of them. At 1 Hz and 192 kHz that is $K = 0.45 \times 192\,000 = 86\,400$ harmonics, 97.6 % of them never played,
each response taking up to 4095 taps and 48 sections: about $86\,400 \times 4095 = 354$ million tap evaluations on the
command thread. The claim holds and the case is worse than stated: the count was converted to 32 bits unchecked, which
is undefined below $0.45 f_s / 2^{32}$, $2.0 \times 10^{-5}$ Hz at 192 kHz, a frequency the engine accepts, and long
before that the coefficient array asks for gigabytes, 34.6 GB at $10^{-5}$ Hz and 48 kHz. The fix caps $K$ at 2047
before the conversion, and the phase-played table's preparation (`prepare_phase_table`) caps its count the same way.
Nothing played changes, since `harmonic_value` reads only the first $\min(K, 2047)$ coefficients and each is computed on
its own; the frames rendered after the benchmark's 1 Hz preparation are identical before and after. `dsp_checks` gains
`check_gen_filter_wave_cap` (21 Hz keeps all 1028 harmonics; 1 Hz, $10^{-5}$ Hz and $10^{-6}$ Hz keep 2047). The
preparation took 1.09 s before and 25.8 ms after at 1 Hz, 192 kHz, three sections and 4095 taps. Taken, commit ffda6853.
The section on the FIR filters' arithmetic above already counted "up to 2047 harmonics" for a filtered wave; that is now
true.

### The fade of the harmonics near half the rate was computed every frame (C14)

`harmonic_value` (`generator.cpp`) fades the harmonics between $0.40 f_s$ and $0.45 f_s$ with a raised cosine,
$w = \tfrac12 + \tfrac12 \cos\big(\pi (k f - 0.40)/0.05\big)$, evaluated at every frame for every such harmonic, about
$0.05/f$ of them: $0.05 \times 192\,000 / 100 = 96$ cosines a frame for 100 Hz at 192 kHz, beside 864 steps of Horner's
rule. At a fixed frequency they are the same every frame. The claim holds. The fix keeps the weights of the step last
seen per thread (the render thread renders one source's frames in a row, so a source fills them at most once per block
and step) and runs the faded harmonics with their weights and the rest without the multiplication by one, which changes
no bit; at most $0.05 \times 2047 / 0.45 + 3 = 230$ harmonics are ever faded, and a larger count, which cannot occur,
would fall back to the old loop. Rendering 10 s of a filtered square took 7.54 s before and 5.58 s after at 100 Hz and
192 kHz, 0.81 s and 0.60 s at 1 kHz and 192 kHz, and 0.48 s and 0.36 s at 100 Hz and 48 kHz, 26 % less in each case,
with identical frames. Taken, commit 75ecc619.

Found beside it, by the same measurement: even with the fix a harmonic costs about 3.4 ns a frame on the Linux computer,
$5.58\ \mathrm{s} / (1\,920\,000 \times 864) = 3.36$ ns (the frame's other work included), where plan Section 100.5
counts about two. A frame at 192 kHz lasts $1/192\,000\ \mathrm{s} = 5.21\ \mu\mathrm{s}$, so this computer's render
thread cannot keep up with more than $5.21\ \mu\mathrm{s} / 3.36\ \mathrm{ns} \approx 1550$ harmonics a frame, before
anything else it renders: a filtered wave, a modulated wave or a cycle table below $0.45 \times 192\,000 / 1550 = 56$ Hz
at 192 kHz. Before the fix, at $7.54\ \mathrm{s} / (1\,920\,000 \times 864) = 4.55$ ns a harmonic, the limit was 1145
harmonics, 75 Hz. The cap of 2047 allows more. At 96 kHz and below the cap stays within the frame. This limit is a
setting for the user, and its cases are these. Keeping 2047 leaves such sources underrunning at 192 kHz on a computer of
this speed. A cap on harmonics per second instead of per frame, $K f_s \le 2047 \times 96\,000$, would allow 1023 at 192
kHz: a 50 Hz wave's harmonics would then stop at 51 kHz instead of 86 kHz, all of it above the audio band, but the
waveform would no longer be band-limited at $0.45 f_s$. A cap from a measured cost per harmonic, taken when the engine
starts, would fit each computer but make the played waveform depend on the machine.

### The FRA's transforms, its inverse and its stepped sine repeat small amounts of work (C15, C16, C17)

The periodic FRA (`fra.cpp`) transforms the mean reference and response for the impulse response (`fra_periodic_ir`) and
again for the noise (`fra_periodic_noise`), each with a plan of its own: per result five forward and two inverse
transforms for one channel, six forward and two inverse for two. Sharing the means' transforms would make the forward
ones three and four, as the review says (C15). The FFTW inverse (`fft.cpp`) allocates a temporary of $N + 2$ doubles and
copies the spectrum into it at every call, because FFTW's complex-to-real transform overwrites its input (C16); its
callers are the correlation, the FRA and the gateway's impulse responses, and only `welch_correlation` keeps its plan.
The two-channel stepped sine demodulates reference and response separately and, with four segments for its noise
estimate, computes the pair's eight demodulations twice (C17). All three claims hold and none helps. A forward transform
of 65 536 points took 0.21 ms, so C15 would save about 0.4 ms a result, once per period of 1.37 s at 48 kHz. At 524 288
points the inverse's allocation and copy took 0.17 ms of the inverse's 5.1 ms, at most 30 times a second. C17's
duplicate work is a few milliseconds against a dwell of seconds. Found beside C16: the inverse plans are estimated, not
measured, 1.17 to 1.36 times slower than measured ones, and the `fft_wisdom` tool measures forward plans only; adding
the inverse to the wisdom would help the correlation more than avoiding the copy.

### The lock-in statistics rescan their whole history ten times a second (C18, C19, C20)

`lockin_stats` (`lockin.cpp`) computes each demodulator's mean and standard deviation by two passes over its whole
statistics history, at every snapshot, ten a second. The history holds the window's outputs at the output rate, at most
$2^{20}$ pairs of doubles, 16 MiB, so a snapshot reads up to 32 MiB per demodulator: 2.5 GB/s for eight demodulators. At
the defaults (100 outputs a second, 30 s) it is 3000 pairs and negligible; with a short time constant, a one-pole filter
of $\tau$ = 1 ms for example, the outputs come fast enough for a long window to reach the cap, and the scans then take
20 to 40 % of the processing thread (C18). The claim holds. The synchronous mean (C19) sums its whole buffer afresh once
per window to bound the rounding of its running sum, a burst of 3 to 5 ms every 10 s at worst; a second sum built while
the first is in use and swapped in at each wrap would spread it, with the same results. `lockin_piece` (`live.cpp`)
allocates a new `std::vector<float>` for every published batch (C20), about a hundred bytes a hundred times a second.
Both claims hold and neither helps: C19's burst is a fraction of a frame's processing budget spread over ten seconds,
C20's allocations cost microseconds a second. **Read on C18:** worth doing. Blockwise statistics, each block of outputs
keeping its count, mean and sum of squared deviations (Welford), merged by Chan's formula when a snapshot asks, with the
partial blocks at the window's ends summed directly, make a snapshot cost a few thousand operations instead of two
passes over a million pairs. The results differ from the two-pass ones in their last digits (about $10^{-12}$ relative),
so the checks' tolerances need a look.

### The vector average, the correlation and the sweep windows recomputed what did not change (C21, C22, C23)

The vector average (`spectrum.cpp`, `process_segment`) rotated each channel's spectrum to the trigger with a cosine and
a sine per bin, although the rotation depends only on the bin and the segment's shift (C21). It is now computed once per
segment into a table the channels share (`Welch::rot`, allocated only for the vector average), with the same
expressions, so every value is bit for bit the same. The correlation (`welch_correlation`) took the largest
cross-spectrum magnitude with a `hypot` per bin also for the plain correlation, which never uses it, and with the phase
transform took every bin's `hypot` twice (C22); the magnitudes are now taken only for the phase transform, once, and
kept in the scratch buffer the inverse transform overwrites afterwards, again with bit-identical results.
`sweep_power_spectrum` (`sweep_calc.cpp`) built its 7-term window, seven cosines a sample, and the window's sums at
every call (C23). For the sweeps the window is under 1 % of each point's dwell; the Calibration page's reading measures
up to ten blocks of one length in a row, 6.7 million cosines a block at 5 s and 192 kHz. The window of the last length
asked for is now kept with its sums, shared by the threads that measure under a mutex held only to look it up or replace
it, the sums taken in the same order as before; the calibration code is untouched. All three claims hold. A
vector-averaged segment of 524 288 points took 19.3 ms before and 15.9 ms after for two channels, 70.2 ms and 49.8 ms
for eight; the plain correlation 10.5 ms and 6.4 ms, the one with the phase transform 13.6 ms and 10.6 ms; ten 5 s
blocks at 192 kHz 786 ms and 117 ms; every output identical. Taken, commits d99e229a (C21), 2896eb64 (C22) and 96f90e14
(C23).

### The FIR previews' trigonometry is off the lock; their time response is the slow part (C24)

The input filter's previews (`input_filter.cpp`) evaluate the FIR's response with a cosine and a sine per frequency and
tap, on a logarithmic grid, a 3000-point grid for the group delay and a uniform grid for the noise bandwidth: at the
limits about 2.9 million trigonometric calls per view, computed off the gateway's lock, the newest request only, at most
ten a second. The uniform grid is `np_linspace(0, fs/2, 8192)` without its first point, so 8191 points spaced
$f_s/16\,382$ from $f_s/16\,382$ to $f_s/2$. The claim holds; it also corrects this note: the section on the FIR
filters' arithmetic above took that grid as $k f_s/16\,384$, an FFT's bins, which it is not, and 8191 is prime, so no
FFT of a convenient length lands on it. The engine's recurrence, with the exact angle taken again every 32 taps, would
remove the trigonometric calls but changes the last digits of `enbw_hz` and `gain_at_corner_db`. Found beside it: the
time response is a direct convolution of up to 267 million multiply-adds per view, by far the slower part. **Read:** the
time response first, by FFT convolution or the engine's vector kernel, if the previews feel slow at the largest filters;
the recurrence for the responses second.

### Commands and analysis share one thread, and nothing limits the load (C25)

The engine's main thread runs both the command loop and `live_poll`, which feeds the spectrum, the scope and the lock-in
(`engine_main.cpp`), sleeping 2 ms between passes; the gateway waits 2 s for a command's reply. A long transform delays
every command, and a long command delays the analysis, which then catches up in a burst (C1). Nothing limits the load:
an overlap of 0.9999 sent through the REST interface or a preset makes the hop one frame at 8192 points and saturates
the thread. The claim holds. **Read:** a worker thread for the analysis, which would own the Welch and the lock-in bank
and hand results to the publication, is a real redesign, and transforming channels in parallel on top of it only helps
computers whose other cores are idle. A limit on the load is the small part and a setting for the user. Its cases: a
least hop in frames (for example $N/64$, which caps the transforms at 64 per segment length of input), a least hop in
time (for example 1 ms, which caps them at 1000 a second per channel), or an estimate of the transforms' share of a core
from the length, the rate and the channels, refused above a share the user sets.

### The zoom spectrum's remarks went to the session building it (C26)

The review's four remarks on the zoom spectrum (plan Section 99) are to transform only when a new decimated sample
arrives, to use a complex transform that keeps the complex DC bin, to correct the half-band's description, and to leave
the sliding DFT for later. The half-band remark holds: a half-band filter's taps are zero at even, nonzero distances
from the centre, while plan Section 99.4 and the docstring of `zoom_design_numbers.py` say odd. All four were passed to
the session building the zoom spectrum, which owns Section 99; the wording is not corrected yet.

### What the review would leave alone (C27)

Single-precision transforms, the GPU, hand-written FFTs, global fast-math flags and FFT convolution in place of the
streaming FIRs: agreed for each. Single precision would cost the spectrum's 144 dB floor, a GPU's transfers outweigh
transforms of this size, the libraries already use SIMD within each transform, fast-math would break the bit-identical
checks and the NaN handling, and the streaming FIRs need the latency of a direct sum.

### Measured before and after

The fixed cases (Figure 10), each the mean of the two rounds' medians on the Linux computer, main against main with the
fixes; "identical" means the outputs' hashes agreed in every run:

| Case | Main (ms) | With the fixes (ms) | Ratio | Output |
|---|---|---|---|---|
| C9: `meas_peak_frequency`, 10 s of silence at 192 kHz | 277.6 | 2.63 | 105 | identical |
| C10: `meas_peak_frequency`, 10 s of a 1 kHz tone at 192 kHz | 307.7 | 266.5 | 1.15 | identical |
| C13: preparing a filtered 1 Hz square at 192 kHz, 3 sections, 4095 taps | 1090 | 25.8 | 42 | identical frames |
| C14: rendering 10 s of a filtered 100 Hz square at 192 kHz | 7540 | 5580 | 1.35 | identical |
| C14: the same at 1 kHz and 192 kHz | 807.7 | 597.6 | 1.35 | identical |
| C14: the same at 100 Hz and 48 kHz | 478.9 | 356.0 | 1.35 | identical |
| C21: a vector-averaged segment of 524 288 points, 2 channels | 19.3 | 15.9 | 1.22 | identical |
| C21: the same, 8 channels | 70.2 | 49.8 | 1.41 | identical |
| C22: the plain correlation at 524 288 points | 10.5 | 6.40 | 1.64 | identical |
| C22: the correlation with the phase transform | 13.6 | 10.6 | 1.28 | identical |
| C23: ten 5 s blocks at 192 kHz through `sweep_power_spectrum` | 786 | 117 | 6.7 | identical |

![Figure 10](figures/performance_opt_bench.png)

*Figure 10. The fixed cases' times on the Linux computer, main (grey) and with the fixes (blue), on a logarithmic
axis; the means of two rounds' medians, the outputs identical in every case.*

The costs measured for the claims left as they are, the same in both builds:

| Case | Time (ms) |
|---|---|
| C5: `welch_init` and `welch_free`, 524 288 points, 8 channels, HFT144D | 41.7 |
| C5: the same at 8192 points and 2 channels | 0.65 |
| C6: `welch_clear` at 524 288 points and 8 channels, first touch included | 22.4 |
| C6: the same at 8192 points and 2 channels | 0.005 |
| C7: the readout's dB rows back to power, 2 × 262 145 bins | 8.9 |
| C7, C8: `meas_spectrum` of the two rows | 13.6 |
| C7: `meas_crosstalk` of the two rows | 0.47 |
| C1, C2: a forward transform of 1024 points | 0.0013 |
| C4: a forward transform of 8192 points | 0.020 |
| C15: a forward transform of 65 536 points | 0.21 |
| A forward transform of 524 288 points | 3.6 |
| C9, C10: a forward transform of 8 388 608 points | 124 to 143 |
| C16: an inverse transform of 524 288 points | 5.1 |
| C16: the inverse's allocation, copy and release of 524 290 doubles | 0.17 |

### What is left for a decision

Eight fixes are taken (C3, C9, C10, C13, C14, C21, C22, C23). These reads wait for the user: the latest-frame skip of
unpublishable transforms (C1, C2); the readout's cache of its spectral measurements (C7, C8), which this computer's 23
ms a readout makes worth doing; blockwise lock-in statistics (C18); the FIR previews' time response (C24); a limit on
the analysis load and its cases (C25); and the harmonic playback's cap at 192 kHz and its cases (found with C14). One
finding is a bug rather than a cost, found by reading and not yet tested: the Meters log's readout without an open page
(found with C7). The half-band's wording in plan Section 99.4 (C26) is with the session building the zoom spectrum.
