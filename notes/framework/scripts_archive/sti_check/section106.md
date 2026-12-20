## 106. Speech intelligibility from the FRA page's impulse response: the levels it needs and where it appears

The speech transmission index (STI) is the row of Table 29 still to build among the acoustic measurements, and the
user asked for its measurement to be planned, the page and the code. The FRA page already measures the impulse
response, and the gateway already turns it into the room parameters of Section 47. The STI needs more than the
response: the speech level and the background noise at the listener, in octave bands, and for two of its steps in
absolute sound pressure. This section says which step needs which input, the ways each level can reach the program,
what the microphone's calibration decides, which octave filters the STI needs, where it appears and what the code
needs; Table 250 lists the decisions. Nothing is built.

The method is that of IEC 60268-16:2020, which has not been read here. Its steps and constants are taken from benchmark
problem A-21 of the Architectural Institute of Japan [AIJ benchmark A-21, "Speech Transmission Index",
https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html], which works an example through in 18 steps to the 2020
edition and prints the standard's Tables A.1 to A.4, and they were checked against MATLAB's `speechTransmissionIndex`
(Audio Toolbox R2026a, which states that it follows the 2020 edition): on A-21's impulse response and levels MATLAB
gives an STI of 0.3120 against the 0.311, 0.311 and 0.310 of the benchmark's three contributors
(`scripts_archive/sti_check/sti_aij_a21.m`).

### 106.1 The impulse response gives reverberation's share; the speech and noise levels give the rest

The STI measures how much of the slow fluctuation of speech's intensity survives the path to the listener, in seven
octave bands $k$ from 125 Hz to 8 kHz and at fourteen modulation frequencies $F$ from 0.63 to 12.5 Hz,
$F = 10^{n/10}$ Hz for $n = -2, \dots, 11$. Four steps make it (A-21, Steps 3 to 18). The impulse response filtered
into band $k$, $h_k(t)$, gives the fluctuation that reverberation and echoes leave, by Schroeder's formula (Step 3):

$$
m_k(F) = \frac{\left| \int_0^\infty h_k^2(t)\, e^{-j 2\pi F t}\, dt \right|}{\int_0^\infty h_k^2(t)\, dt} .
\tag{433}
$$

The background noise fills the troughs of the fluctuation (Steps 4 to 7). With $L_k$ the band's level while speech
plays, the noise included, and $L_{N,k}$ the noise alone, both in dB,

$$
L_{S,k} = 10 \log_{10}\!\left(10^{L_k/10} - 10^{L_{N,k}/10}\right), \qquad \rho_k = L_{S,k} - L_{N,k}, \qquad
m'_k(F) = \frac{m_k(F)}{1 + 10^{-\rho_k/10}} .
\tag{434}
$$

The ear adds two effects (Steps 8 to 14): a loud band masks the band above it, by a factor $a_k$ that grows with the
lower band's level, and a band near the threshold of hearing is partly lost. With $I_k = 10^{L_k/10}$ the intensity of
speech and noise together, $L_{a,k}$ the masking slope of Table A.2 against the lower band's level $L_{k-1}$, and
$A_k$ the reception threshold of Table A.3,

$$
a_k = 10^{L_{a,k}/10}, \qquad I_{am,k} = a_k I_{k-1}\ (I_{am,1} = 0), \qquad I_{rt,k} = 10^{A_k/10}, \qquad
m''_k(F) = m'_k(F)\, \frac{I_k}{I_k + I_{am,k} + I_{rt,k}} .
\tag{435}
$$

The result becomes an apparent signal-to-noise ratio, clipped, averaged and weighted (Steps 15 to 18), with the male
weights $\alpha_k$ and redundancy factors $\beta_k$ of Table A.1:

$$
\rho_{\mathrm{eff},k}(F) = 10 \log_{10} \frac{m''_k(F)}{1 - m''_k(F)}\ \ \text{clipped to}\ [-15, 15]\ \mathrm{dB},
\qquad \mathrm{TI} = \frac{\rho_\mathrm{eff} + 15}{30}, \qquad \mathrm{MTI}_k = \frac{1}{14} \sum_F \mathrm{TI}_k(F),
$$

$$
\mathrm{STI} = \sum_{k=1}^{7} \alpha_k\, \mathrm{MTI}_k
- \sum_{k=1}^{6} \beta_k \sqrt{\mathrm{MTI}_k\, \mathrm{MTI}_{k+1}} .
\tag{436}
$$

The steps differ in what they need (Table 248). Eq. 433 is a ratio of two integrals of the same response, so the
response's gain, the stimulus level and the input's calibration all cancel. Eq. 434 needs only the difference of two
levels per band: if both are measured through the same microphone and input, an error in the calibration shifts both
alike and cancels. Eq. 435 needs absolute levels in dB SPL, because $L_{a,k}$ depends on the level itself and $I_{rt,k}$
is fixed in dB SPL. The response alone, without Eqs. 434 and 435, gives the STI of a quiet room heard loud enough:
0.3544 for A-21, against 0.3120 with its levels.

*Table 248. What each step of the STI needs, and whether a calibration enters.*

| Step | Input | Levels needed |
|---|---|---|
| Fluctuation left by the room (Eq. 433) | The impulse response, filtered into octaves | None: the gain cancels |
| Background noise (Eq. 434) | $L_k$ and $L_{N,k}$ per band | Their difference only, which cancels a common calibration error |
| Masking and threshold (Eq. 435) | $L_k$ per band, in dB SPL | Absolute: the microphone channel's calibration |
| Apparent ratio, indices, weights (Eq. 436) | Constants of Table A.1 | None |

### 106.2 The levels are octave-band levels at the listener: the speech with the noise included, and the noise alone

A-21 states how the levels are measured (its Step 1): a test noise with the male speech spectrum of Table A.4 plays
from the talker's position, adjusted to the speech's A-weighted level at 1 m, 60 dB for normal effort or 66 dB for
raised effort, and the octave levels are measured at the listener with the background noise included; the background
noise is measured alone with the test noise off (Step 2); Eq. 434 then separates the speech. Table A.4 gives the
octave levels relative to the A-weighted speech level: $-2.5$, $0.5$, $0$, $-6$, $-12$, $-18$ and $-24$ dB from
125 Hz to 8 kHz. Weighted by the A curve the program already uses (IEC 61672-1 Annex E, poles at 20.598997,
107.65265, 737.86223 and 12 194.217 Hz, `engine/src/meters.cpp`) at the nominal centres, $-16.19$, $-8.67$, $-3.25$,
$0$, $+1.20$, $+0.96$ and $-1.15$ dB, they sum to $-0.016$ dB, so the spectrum at "60 dB" is 60 dB(A)
(`scripts_archive/sti_check/sti_design_numbers.py`).

The program's periodic speech-shaped noise (FRA excitation 5, `gen_add_periodic_noise` in `engine/src/generator.cpp`,
amplitude $f/\sqrt{f^2 + (150\ \mathrm{Hz})^2}\,/\sqrt{1 + (f/500\ \mathrm{Hz})^2}$ per bin) is not that spectrum.
Relative to its own A-weighted level its octaves lie at $-10.5$, $-6.0$, $-4.1$, $-4.8$, $-6.9$, $-9.7$ and
$-12.6$ dB, from $-8.0$ dB at 125 Hz to $+11.4$ dB at 8 kHz away from Table A.4. Played as the test noise it would
weigh the high bands' signal-to-noise ratios up by as much, so the STI's test noise needs its own shape.

### 106.3 Five ways a level can reach the program

A level, the speech's or the noise's, can come from five places, each with its diagram.

**Measured at the listener by the program (Figure 308).** The microphone at the listener, the same input that measured
the impulse response: for the noise, the system silent for a set time; for the speech, the test noise of Table A.4's
spectrum playing from the generator at the speech level for the same time. The octave levels are energy means over
that time. It is the standard's own procedure, and both levels come through one chain, so Eq. 434 needs no
calibration. It needs a generator source with Table A.4's spectrum, an octave-band level over a set time, and the
user's care that the noise during the measurement is the noise of interest; a fluctuating noise needs a longer time.
Setting the test noise to 60 dB(A) at 1 m needs a calibrated microphone at 1 m first, or the speech level is typed
instead.

![Figure 308](figures/framework_sti_level_measured.png)

*Figure 308. A level measured at the listener by the program: the noise with the system silent, the speech with the
test noise playing; one chain for both.*

**Typed per band (Figure 309).** Seven numbers in dB SPL from a sound level meter with octave filters, or from a
specification. Nothing is measured, and the numbers are absolute: mixed with a measured level they need the
microphone's calibration.

![Figure 309](figures/framework_sti_level_typed.png)

*Figure 309. Levels typed per band: absolute numbers from elsewhere, for the speech, the noise or both.*

**A standard curve at a typed level (Figure 310).** For the speech, Table A.4's spectrum at a typed A-weighted level
at the listener, 60 dB(A) as MATLAB assumes by default; for the noise, a noise criterion curve, NC-35 as MATLAB assumes
by default, which would need the curves' own source (ANSI/ASA S12.2, not read). It estimates a room in design or a
condition not present, not the room as measured.

![Figure 310](figures/framework_sti_level_curve.png)

*Figure 310. A standard curve at a typed level: Table A.4's speech spectrum, or a noise criterion curve; an estimate,
not a measurement.*

**Analysed from a recording (Figure 311).** A WAV file of the data folder, from the program's recorder
(`gateway/src/record.cpp`) or uploaded, analysed into the same octave levels. The noise of occupied hours can be
recorded and used later. The file's scale must be known: recorded on a calibrated channel of this program, or its
dB SPL of full scale entered.

![Figure 311](figures/framework_sti_level_file.png)

*Figure 311. Levels analysed from a recording of the data folder: the noise of another time, at the file's known
scale.*

**Derived from the impulse response itself (Figure 312).** The deconvolved response carries a noise floor, which
Section 47's Lundeby iteration already finds per band, and its energy depends on the stimulus's level. The floor is
the room's noise during the sweep, but filtered by the inverse sweep and scaled by the stimulus, so turning it into
$L_{N,k}$ needs the stimulus's spectrum and level at the listener; the speech level needs a second response at 1 m or
the loudspeaker's sensitivity. It saves a measurement and adds assumptions; it is limited.

![Figure 312](figures/framework_sti_level_from_ir.png)

*Figure 312. Levels derived from the impulse response: the noise from its floor, the speech from its energy against a
reference; limited by what has to be assumed.*

### 106.4 Calibration decides little at ordinary levels and much near the hearing threshold

A calibration error shifts every level by the same offset, which leaves each $\rho_k$ of Eq. 434 unchanged and moves
only Eq. 435's factor. On A-21, whose levels lie between 23 and 50 dB, that factor $I_k/(I_k + I_{am,k} + I_{rt,k})$ is
0.715 at 125 Hz, where the speech's 45.7 dB sits at the threshold's 46 dB, and 0.984 to 0.999 elsewhere (A-21, Step
13). Table 249 shows the STI with every level shifted together, from MATLAB on A-21's response and levels
(`sti_aij_a21.m`). From $-10$ to $+40$ dB the STI stays between 0.3065 and 0.3138; 20 dB down, with the speech under
the threshold in three bands, it falls to 0.2706; at the top, masking grows with level and lowers it again. Leaving
Eq. 435 out altogether gives 0.3141, 0.002 above the true 0.3120, while leaving out the noise of Eq. 434 gives 0.3522.
The noise therefore matters most, and it needs no calibration when both its levels come from one chain; the
calibration matters near the threshold, for quiet speech, and for loud speech through masking (Figure 313).

*Table 249. The STI of A-21 with every level shifted by one offset, as a calibration error would shift them, and
without the terms that need absolute levels, from MATLAB's `speechTransmissionIndex`.*

| Levels | STI |
|---|---|
| Shifted by $-20$ dB | 0.2706 |
| Shifted by $-10$ dB | 0.3065 |
| Shifted by $-6$ dB | 0.3091 |
| Shifted by $-3$ dB | 0.3106 |
| As given | 0.3120 |
| Shifted by $+3$ dB | 0.3129 |
| Shifted by $+6$ dB | 0.3134 |
| Shifted by $+10$ dB | 0.3137 |
| Shifted by $+20$ dB | 0.3138 |
| Shifted by $+30$ dB | 0.3123 |
| Shifted by $+40$ dB | 0.3085 |
| Without masking and threshold (Eq. 435 left out) | 0.3141 |
| Without the noise (Eq. 434 left out), masking and threshold kept | 0.3522 |
| The response alone | 0.3544 |

![Figure 313](figures/framework_sti_calibration.png)

*Figure 313. The STI of A-21 against a common offset of every level (Table 249), with the value without masking and
threshold and the published 0.311.*

Without a calibration of the microphone channel (`cal_fs_spl` unset), the program can do one of three things, cases
for the user (Table 250): compute without Eq. 435 and say so beside the result; assume the levels sit at Table A.4's
60 dB(A) and keep Eq. 435; or refuse the STI until the channel is calibrated.

### 106.5 The octave filters of the room parameters are too shallow for the STI

Section 47 filters each octave by a time-reversed 3rd-order Butterworth band-pass. An $n$-th order Butterworth
band-pass with edges $f_m 10^{\pm 0.15}$ attenuates a frequency $f$ by

$$
A(f) = 10 \log_{10}\!\left(1 + \Omega^{2n}\right), \qquad
\Omega = \frac{f/f_m - f_m/f}{10^{0.15} - 10^{-0.15}} ,
\tag{437}
$$

and at the next octave's centre, $f = 2 f_m$, $\Omega = (2 - 0.5)/(1.4125 - 0.7079) = 2.129$, so $n = 3$ gives
$10\log_{10}(1 + 2.129^6) = 19.7$ dB. MATLAB's `speechTransmissionIndex.m` states that IEC 60268-16:2020 A.3.2.2 asks
for at least 42 dB at the adjacent centres; $2n \ge 4.2/\log_{10} 2.129 = 12.8$ gives $n = 7$, 45.9 dB. A shallow
filter lets a neighbour's decay into the band; the comparison of `sti_compare.m` showed how much the filter matters,
half-octave against octave filters moving the STI of a measured response by 0.015. Three designs:

**The room parameters' filters reused (Figure 314).** One filtering for both panels, but 19.7 dB at the adjacent
centre, short of the 42 dB; limited.

![Figure 314](figures/framework_sti_filter_room.png)

*Figure 314. Section 47's 3rd-order filters reused: one filtering, but too shallow for the STI.*

**Steeper Butterworth filters of the STI's own, time-reversed (Figure 315).** Order 7 or more, run on the reversed
response as Section 47 runs its own, so that the filters' ringing falls before the start; MATLAB uses an order of 24
in its octave bank after D. Cabrera, D. Lee, G. Leembruggen and D. Jimenez, "Increasing robustness in the calculation
of the speech transmission index from impulse responses", Building Acoustics 21(3), 181–198, 2014 (not read). A second
filtering of the same response, at a cost small beside the measurement.

![Figure 315](figures/framework_sti_filter_steep.png)

*Figure 315. Steeper filters of the STI's own, run on the reversed response.*

**Bands cut from the spectrum (Figure 316).** The response's FFT with the bins outside each band set to zero, as the
open ISIMPA-STI-tools does: no skirts at all, but the sharp edges ring in time across the whole response, and the
standard's filters have finite skirts; ISIMPA's own benchmark note puts its largest band error, at 125 Hz on A-21, on
this cut.

![Figure 316](figures/framework_sti_filter_fft.png)

*Figure 316. Bands cut from the spectrum: no skirts, but ringing over the whole response; limited.*

### 106.6 Where the STI appears: a panel on the FRA page, or a page of its own

**A panel beside Room acoustics on the FRA page (Figure 317).** It is computed, as the room parameters are, from the
impulse response of the run picked, again whenever the levels change. The panel shows the STI and the MTI per band,
the fourteen modulation transfer values per band as a plot, the levels used and where each came from, whether Eq. 435
was applied, and each band's impulse-to-noise ratio from Section 47's Lundeby iteration with a warning where it is
low; Save STI writes them as CSV. A Levels dialog, not modal, holds the speech and noise sources of Section 106.3 and,
for the measured ones, Measure noise and Measure speech with their time. It follows the FRA page's existing order:
measure the response, then read what follows from it.

![Figure 317](figures/framework_sti_page_fra.png)

*Figure 317. A panel on the FRA page beside Room acoustics, with a Levels dialog; the response comes from the run
picked.*

**A page of its own that leads through the steps (Figure 318).** Calibration check, noise, speech level, impulse
response, result, one after the other. It guides a first user, but repeats the FRA page's measurement controls or has
to send the user there for the response.

![Figure 318](figures/framework_sti_page_guided.png)

*Figure 318. A page of its own leading through calibration, noise, speech level, response and result.*

### 106.7 What the code needs

- **The computation**, in the gateway beside `room_acoustics.cpp` (`sti.cpp`): the octave filters of Section 106.5,
  Eq. 433 at the fourteen exact modulation frequencies, Eqs. 434 to 436 with the constants of Tables A.1 to A.3 cited
  to the standard and to A-21 where they are typed, and a message `fra_sti` replayed to pages that join, as `fra_room`
  is (interfaces.md, Section 13.4, gains its form when it is built).
- **The levels' settings**: the source and the seven values for the speech and for the noise, the measuring time, and
  the case of Table 250 without calibration, in the FRA state and its presets (Section 86).
- **The octave level over a time**, for the measured and the recorded levels: either the main page's averaged
  spectrum's octave bands, which exist but tie the STI to that spectrum's settings, or the gateway's own octave filters
  on the input over the measuring time, which are new but stand alone.
- **The test noise**: a generator noise with Table A.4's spectrum, either a new shape beside white, pink and the
  speech-shaped noise, or the generator's FIR from a wanted response (Section 31.6) fed with Table A.4.
- **The calibration**: `cal_fs_spl` of the microphone channel turns dB re full scale into dB SPL; unset, Table 250's
  case applies.
- **Checks**: Eq. 433 against the closed form $1/\sqrt{1 + (2\pi F T/13.8)^2}$ of exponential decays; A-21's levels and
  published values through the whole chain, with its response read from `a21.fb` where a user places it, since the
  benchmark page states its copyright and the file is not put into the repository; the masking and threshold steps
  against A-21's Steps 8 to 14, which need no response.

### 106.8 The decisions

*Table 250. The decisions of the STI, each with its cases and what follows; none is taken.*

| Decision | Cases | What follows |
|---|---|---|
| Sources offered for the speech level | Measured with the test noise; typed per band; Table A.4 at a typed dB(A); from a recording | Measured is the standard's procedure; typed and the curve need no playback |
| Sources offered for the noise | Measured with the system silent; typed per band; a noise criterion curve; from a recording; none | None gives the STI of a quiet room; a curve needs the curves' source |
| Levels derived from the impulse response | Offered as an estimate; not offered | Saves a measurement but rests on the stimulus's level and a reference |
| Without the microphone's calibration | Without Eq. 435, said beside the result; Table A.4 at 60 dB(A) assumed; no STI | 0.3141 against 0.3120 on A-21; the assumption hides the level; refusing needs a calibrator first |
| Octave filters | Section 47's reused; steeper time-reversed, order 7 or more; cut from the spectrum | 19.7 dB at the adjacent centre against 45.9 dB for order 7 |
| Masking from the band below | Speech and noise together, as A-21 and MATLAB; speech alone | No difference at A-21's levels; it differs where loud noise lies in the low bands |
| The octave level over a time | The main page's averaged spectrum; the gateway's own filters | Shared settings against a measurement that stands alone |
| The test noise | A new generator shape with Table A.4; the generator's FIR fed with Table A.4 | A fixed shape against a general tool the user sets |
| Where it appears | A panel on the FRA page; a page of its own | One page's order against a guided sequence |
| Scope | Full STI from the response only; later STIPA, direct, played and recorded | STIPA needs its test signal and the direct analysis |
