
### 106.9 The test noise is built when it is added, from a seed, and needs no file

The speech level is measured with a test noise of Table A.4's spectrum playing (Section 106.2). The user asked that the
noise be made when it is used, because recordings of several megabytes shipped with the program do not suit the small
single-board computers the program also aims at, and asked whether a separate tool should make the noise once at the
first start, as FFTW keeps the wisdom of its planner. The noise is built when its Generator row is added, in about
10 ms, and kept only while it plays; a file made at the first start would save nothing, so none is made. Figures 319
to 323 show the five ways considered, and Table 251 compares them.

**A periodic table built when the noise is added (Figure 319), as built.** The Generator's periodic noise
(`gen_add_periodic_noise`, `engine/src/generator.cpp`) fills the bins $k$ of one period of $N = 2^m$ frames within its
band with random phases from its seed, turns them into a table of $N$ samples by one inverse transform, and plays the
table again and again. A third spectrum, Speech, IEC 60268-16 (`gen_add_sti_speech_noise`, sub-kind 2 of source kind
8), makes the noise pink within each of the seven octaves and scales each octave so that its power is Table A.4's on
the bins the period holds. With $K_o$ the bins of octave $o$ within the row's band, the bins with
$f_m 10^{-0.15} \le k f_s/N < f_m 10^{0.15}$ for the octave's midband $f_m$ of Section 106.1, and $T_o$ the octave's
level in Table A.4, the bin amplitude $a_k = g_o/\sqrt{k}$ gives the octave the power $\sum_{k \in K_o} g_o^2/k$. That
power equals $10^{T_o/10}$ when

$$
g_o = \sqrt{\frac{10^{T_o/10}}{\sum_{k \in K_o} 1/k}}, \qquad a_k = \frac{g_o}{\sqrt{k}}\ \ (k \in K_o), \qquad
a_k = 0\ \ \text{outside the seven octaves} .
\tag{438}
$$

The table is then scaled to the row's rms, which moves every octave by the same amount. At $f_s = 48$ kHz and
$N = 65\,536$ the bins lie $f_s/N = 0.732\,421\,875$ Hz apart. The 1 kHz octave, 707.95 to 1412.54 Hz, holds bins 967
to 1928, whose $\sum 1/k = 0.690\,816$; with $T = -6$ dB, $10^{-0.6} = 0.251\,189$ and
$g = \sqrt{0.251\,189/0.690\,816} = 0.603\,002$. The other octaves follow in the same way
(`scripts_archive/sti_check/sti_testnoise_numbers.py`). When an octave holds hundreds of bins the sum is close to
$0.3 \ln 10 = 0.690\,776$, but not at short periods: at $N = 4096$ the 125 Hz octave holds only bins 8 to 15, whose
$\sum 1/k = 0.725\,372$, and $0.3 \ln 10$ in its place would leave that octave
$10 \log_{10}(0.725\,372/0.690\,776) = 0.21$ dB off. Eq. 438 is exact at any period.

Nothing in the table depends on the machine: the phases come from the seed through the engine's own hash, so a seed
gives the same noise everywhere. The table holds $4N$ bytes, 256 KiB at $N = 65\,536$, for as long as the row plays.
While it is built, the spectrum ($N + 2$ doubles), the inverse transform's output ($N$ doubles) and the table ($N$
floats) take 1.25 MiB together for a moment, besides the transform's plan. The engine's check
(`engine/diagnostics/dsp_checks.cpp`) builds the noise at 65 536 frames and 48 kHz: every octave lies within
$2 \times 10^{-7}$ dB of Table A.4 relative to the 500 Hz octave, the power outside the seven octaves is
$1.1 \times 10^{-14}$ of the power inside, the 1 kHz octave is pink to $9.5 \times 10^{-7}$, and the build took 10.24
and 10.26 ms in two runs on the Linux test computer.

The row's band must hold the seven octaves, 89.1 Hz to 11.22 kHz. The Generator's dialog offers 1 to 10 kHz unless it
is changed, which would leave out the 125, 250, 500 Hz and 8 kHz octaves, so the tips of the Generator's Kind and of
the Levels dialog say so.

![Figure 319](figures/framework_sti_noise_periodic.png)

*Figure 319. The test noise as built: a periodic table of Table A.4's spectrum, made from the seed when the row is
added and played again and again; exact octave levels and no file.*

**Random noise streamed through a filter fitted to the table (Figure 320).** No table is kept, only a few filter
sections. But a filter of a few sections only approaches Table A.4's steps, so each octave misses by the fit's error,
and a random noise's octave level spreads from one measurement to the next (Eq. 439 below). The Generator's FIR from a
wanted response (Section 31.6) fed with Table A.4, the other case of Table 250, is of this kind as well.

![Figure 320](figures/framework_sti_noise_iir.png)

*Figure 320. Random noise through a filter fitted to Table A.4: no table, but the octaves miss by the fit and the
levels spread.*

**Pink noise through the Generator's graphic equaliser (Figure 321).** Nothing new is needed: the octave equaliser of
Section 31.5 with Table A.4's levels as its gains. Its peaking bands overlap and are not corrected for it (Section
31.5), so two neighbours with different gains add and the octaves miss the table. Its gains are held within
$\pm 18$ dB, so Table A.4's range of 24.5 dB needs an offset, and the bands at 31.5 Hz, 63 Hz and 16 kHz can lower the
noise outside the seven octaves by no more than 18 dB.

![Figure 321](figures/framework_sti_noise_geq.png)

*Figure 321. Pink noise through the graphic equaliser with Table A.4's gains: nothing new, but the overlapping bands
miss the table.*

**A file made at the first start (Figure 322).** A tool run once makes the noise and keeps it, as FFTW keeps its
wisdom. FFTW's wisdom keeps the planner's timings, which take seconds to measure and differ from one machine to
another. The test noise takes 10 ms to build and is the same on every machine, so a file would save nothing; it would
add a file to find, to check and to make again whenever the period, the rate or the program changes. This design was
considered, as the user asked, and is not needed.

![Figure 322](figures/framework_sti_noise_firstrun.png)

*Figure 322. A file made at the first start, as FFTW's wisdom is: it saves nothing the table built on use does not,
and adds a file to keep.*

**A recording shipped with the program (Figure 323).** Set aside by the user: a fixed noise takes room that a small
board lacks, 17.28 MB for 60 s of two channels at 24 bits and 48 kHz, and it fixes the rate and the length.

![Figure 323](figures/framework_sti_noise_shipped.png)

*Figure 323. A recording shipped with the program: set aside by the user for the room it takes on a small board.*

*Table 251. The ways of making the STI's test noise. The spread is the standard deviation of an octave level measured
over 10 s, from the 8 kHz octave to the 125 Hz octave (Eq. 439).*

| Design | Kept while it plays | Octave levels | Spread over 10 s | Verdict |
|---|---|---|---|---|
| A periodic table built when the row is added (Figure 319) | The table, $4N$ bytes: 256 KiB at $N = 65\,536$ | Exact on the period's bins (Eq. 438) | 0.004 to 0.031 dB; none over whole periods | Built |
| Random noise through a fitted filter (Figure 320) | A few filter sections | Off by the fit | 0.018 to 0.146 dB | Limited |
| Pink noise through the graphic equaliser (Figure 321) | The equaliser's sections | Off where the bands overlap | 0.018 to 0.146 dB | Limited |
| A file made at the first start (Figure 322) | The file read from disk, and the file | As made | That of the noise it holds | Limited: not needed |
| A recording shipped with the program (Figure 323) | The file on disk, 17.28 MB for 60 s | As made | That of the noise it holds | Set aside by the user |

**A periodic noise also holds its level better.** The octave level measured over a time $T_m$ is the mean of the
octave's power over that time, and for a random noise it spreads from one measurement to the next. An octave of
bandwidth $B$ gives about $2 B T_m$ independent samples in $T_m$; the square of a Gaussian sample of variance
$\sigma^2$ has the variance $2\sigma^4$, so the mean of $2 B T_m$ of them has the variance $\sigma^4/(B T_m)$ and the
relative standard deviation $1/\sqrt{B T_m}$. A periodic noise repeats its power exactly in each period, so only the
part $T_p$ of $T_m$ beyond its whole periods spreads, with the relative deviation $1/\sqrt{B T_p}$ weighted by
$T_p/T_m$. In dB, with $10 \log_{10}(1 + \epsilon) \approx 10 \log_{10}(e)\, \epsilon$ for a small $\epsilon$,

$$
s_\mathrm{random} = \frac{10 \log_{10} e}{\sqrt{B T_m}}, \qquad
s_\mathrm{periodic} = \frac{10 \log_{10} e}{T_m} \sqrt{\frac{T_p}{B}}, \qquad
T_p = T_m - \left\lfloor \frac{T_m f_s}{N} \right\rfloor \frac{N}{f_s} .
\tag{439}
$$

The 125 Hz octave has $B = 125.89 \times (10^{0.15} - 10^{-0.15}) = 88.7$ Hz. Over the Levels dialog's 10 s,
$s_\mathrm{random} = 4.343/\sqrt{88.7 \times 10} = 0.146$ dB. The table of 65 536 frames at 48 kHz lasts 1.3653 s, so
10 s hold 7 periods and $T_p = 10 - 7 \times 1.3653 = 0.4427$ s, and
$s_\mathrm{periodic} = 4.343 \times \sqrt{0.4427/88.7}/10 = 0.031$ dB. At 8 kHz, $B = 5597$ Hz, they are 0.018 and
0.004 dB (Figure 324). A measuring time of whole periods would leave the test noise no spread at all; the dialog does
not round the time to whole periods, a case left to the user, and the background noise at the listener keeps its own
spread in either case.

![Figure 324](figures/framework_sti_noise_spread.png)

*Figure 324. The spread of an octave level of the test noise measured over 10 s (Eq. 439): random noise, and the
periodic table of 65 536 frames at 48 kHz, whose 10 s hold 7 periods and 0.44 s.*

### 106.10 The STI as built: computed in the gateway, levels from their sources, a panel on the FRA page

The user agreed with the suggested case of each decision of Table 250 and asked for the build; Table 252 gives each
choice and where it is built, and Figure 325 shows the whole. The method is that of Section 106.1, Eqs. 433 to 436
with the constants of Tables A.1 to A.4 as A-21 prints them. The constants alone were checked against the open
`Cieslar-Simon/STI` repository; no code was taken from it or from any other implementation.

*Table 252. The user's choices among the cases of Table 250, and where each is built.*

| Decision | Choice | Where |
|---|---|---|
| Sources offered for the speech level | Measured with the test noise playing; typed per band; Table A.4 at a typed dB(A) | `gateway/src/sti_levels.cpp`; the Levels dialog |
| Sources offered for the noise | Measured with the system silent; typed per band; a recording of the data folder; none | `sti_levels.cpp`; the Levels dialog |
| Levels derived from the impulse response | Not offered | |
| Without the microphone's calibration | Without Eq. 435, said beside the result | `sti_levels_current`; the panel's note |
| Octave filters | Steeper Butterworth band-passes of order 8, run on the reversed response | `gateway/src/sti.cpp`, `sti_octave_sos` |
| Masking from the band below | Speech and noise together, as A-21 and MATLAB | `sti_index` |
| The octave level over a time | The gateway's own octave filters | `StiBandMeter` in `sti_levels.cpp` |
| The test noise | A new Generator spectrum with Table A.4 | `engine/src/generator.cpp` (Section 106.9) |
| Where it appears | A panel on the FRA page | `frontend/web/fra.html`, `fra.js` |
| Scope | The full STI from the impulse response; STIPA later | |

![Figure 325](figures/framework_sti_built.png)

*Figure 325. The STI as built: the FRA page's impulse response through steep octave filters to the modulation
transfer, the levels of the Levels dialog through the octave meter and the calibration, both joined in the gateway
and shown in the panel.*

**The computation** (`gateway/src/sti.cpp`). When a complete impulse response arrives, the gateway computes the room
parameters of Section 47 and then the STI's modulation transfer, keeps it with the impulse and forgets it with the
impulse. It analyses the range the room parameters analyse: from the first sample within 0.1 s before the peak that
reaches $-20$ dB to the end of the kept impulse, or to the sweep's tail for a sweep (interfaces.md, Section 13.4).
Each of the seven octaves is filtered by an 8th-order Butterworth band-pass run on the reversed response: the
analogue low-pass prototype moved to the band by the low-pass to band-pass transform (`lp2bp_zpk` in
`filter_design.cpp`, now shared with the room parameters) and mapped by the bilinear transform with prewarped edges.
Eq. 437 gives it 52.5 dB at the adjacent centres, against the 42 dB that MATLAB states the standard asks for. Eq. 433
is evaluated at the fourteen modulation frequencies as a sum over the samples,
$\left| \sum_n h_k^2[n]\, e^{-j 2\pi F n/f_s} \right| / \sum_n h_k^2[n]$, with the phasor turned one sample at a time
and set again from its exact value every 4096 samples, so that its rounding does not grow over a long response. An
octave reaching outside the band measured is computed and noted "partly outside the band measured", and each octave
carries the impulse-to-noise ratio of the room parameters' Lundeby iteration, with a note when it is under 20 dB, where
the response's own noise lowers the transfer. Eqs. 434 to 436 then give the STI with the levels and, always, the STI
of the response alone.

**The levels** (`gateway/src/sti_levels.cpp`, kept in the gateway's state as `sti`). The speech comes from Table A.4 at
a typed dB(A), 60 dB(A) by default, from seven typed levels, or measured; the noise from none, by default, from seven
typed levels, measured, or a recording. A measured level is taken on the FRA page's response input, refused while an
FRA run goes, after 0.25 s for the filters to settle, over the measuring time (1 to 600 s, 10 s by default): each
octave through the forward 8th-order band-pass, its level $10 \log_{10}(2\, \overline{y^2})$ dB re a full-scale sine.
A recording of the data folder is analysed whole in the same way, about one second of it per gateway tick, on the
channel given or on the mean of all channels. The response input's sound pressure calibration (`cal_fs_spl`, Section 29) turns
measured levels into dB SPL; typed levels and the curve are in dB SPL already. When both levels are measured, the
speech alone is the measured level less the noise, power from power ($L_{S,k}$ of Eq. 434), refused where an octave
lies less than 0.1 dB above the noise. A mixture of units, a measured level without calibration beside a typed one,
is refused. Levels that are all relative leave Eq. 435 out, and the panel says that masking and the reception
threshold were left out. When the levels cannot be used, the panel gives the STI of the response alone and says why.

**The page and the message.** The FRA page's STI panel, under Room acoustics and shown in the impulse method, gives the
STI with the levels, the response alone and the sources in one line; a row per octave with the MTI, the MTI of the
response alone, the speech and noise levels, the factors of the noise and of hearing, the impulse-to-noise ratio and
the note; and the fourteen transfer values of each octave against the modulation frequency. Levels… opens the Levels
dialog, which is not modal: the sources, the curve's level, the seven typed levels, the recording and its channel,
the measuring time, Measure noise, Measure speech, Analyse and Cancel, with the measurement's progress. Save STI writes
`fra-N-sti.csv`. The gateway sends `fra_sti` after `fra_room`, replays it to a page that joins, and sends it again
whenever the levels change (interfaces.md, Section 13.6).

**Presets.** A saved preset's FRA section holds `sti`: the measuring time, the sources, the curve's level and the typed
levels. The measured levels are measurements and the recording's name is a file, so a saved preset leaves both out
(Table 201); a recording is picked in the Levels dialog (`preset_file_format.md`, Section 7.7). A Generator row of
periodic noise now keeps its spectrum by name, speech included, and its band, which a preset left out before.

**Checks.** `gateway/checks/sti_check.cpp` checks each step against a closed form or A-21's printed steps, and the
whole chain against A-21's impulse response where the user places `a21.fb` beside it, since the benchmark page states
its copyright and the file is not put into the repository (Table 253). On the Linux test computer the engine and the
gateway built without a warning, every engine diagnostic and gateway check passed (`sti_check` 65 checks without
`a21.fb`, 74 with it; `preset_check` 108), and the 28 page checks passed. One of twelve runs of the engine's
`core_checks` failed in its stress case of the event ring, four writers and one reader, with 4 inconsistent records
among 1.88 million read; this build does not touch the event ring, and the case is reported apart.

*Table 253. The STI's checks: what each compares, its value and its reference.*

| Check | Value | Reference |
|---|---|---|
| Eq. 433 on exponential decays, $T = 0.5$, 1 and 2 s | Within $3.7 \times 10^{-8}$ | $1/\sqrt{1 + (2\pi F T/13.8)^2}$ |
| The 1 kHz octave's band-pass | 0 dB at the centre; 52 dB or more at both adjacent centres | Eq. 437 |
| Eqs. 434 and 435 on A-21's levels | Within $3.8 \times 10^{-6}$ of Steps 6 and 13 | A-21, five digits |
| Eq. 436 from A-21's Step 3 | MTI within $4.4 \times 10^{-6}$ of Step 17; STI 0.31087 | 0.311 (Step 18) |
| A decaying noise impulse, $T = 1$ s | STI of the response alone 0.5933 | 0.5883, the closed form |
| A-21's impulse response through the whole chain | Transfer at 0.63 Hz within 0.0061 of Step 3; STI 0.3119 | 0.311, 0.311 and 0.310; MATLAB 0.3120 |
| The octave meter, a 1 kHz sine of peak 0.5 | $-6.0206$ dB; the neighbouring octaves 50 dB under or more | $20 \log_{10} 0.5 = -6.0206$ dB |
| The test noise (`dsp_checks`) | Octaves within $2 \times 10^{-7}$ dB; $1.1 \times 10^{-14}$ outside; 10.24 ms | Table A.4 |

**What is left.** STIPA and the direct method, which need their own test signal and analysis; the speech level and the
noise derived from the impulse response, and a noise criterion curve, not offered; a measuring time rounded to whole
periods of the test noise; Measure speech starting and stopping the test noise itself, which the user now plays from
the Generator; and the Generator setting the band to 89.1 Hz to 11.22 kHz itself when Speech is picked. Each is a case
for the user.
