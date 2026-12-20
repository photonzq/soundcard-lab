
### 106.11 The cross-check against MATLAB on synthetic responses: the direct sound is cut at the start

Section 106.10 checked the build against closed forms and A-21's printed steps, and against MATLAB only on A-21's
response at A-21's levels. The user asked for a cross-check with MATLAB on synthetic data. Both programs were therefore
given the same files: eight responses written from fixed seeds and six cases of levels, 48 cases in all (Table 261;
`scripts_archive/sti_check/gen_sti_cross_cases.py`). MATLAB's `speechTransmissionIndex` (Audio Toolbox R2026a) ran on
this computer (`sti_matlab_cross.m`); the program's own `sti_mtf` and `sti_result` ran on the Linux test computer,
built from the merged tree with a driver that reads the same files (`sti_matlab_cross.cpp`); `compare_sti_cross.py`
compares the STI, the seven MTI and the 98 transfer values of each case.

*Table 261. The synthetic responses and the level cases of the cross-check. Each response is 4 s after a lead of 0.3 s
of zeros; the levels are dB per octave from 125 Hz to 8 kHz, Table A.4 being the speech spectrum of Section 106.2.*

| Response | What it is | Level case | Speech alone | Noise |
|---|---|---|---|---|
| r1, r2, r3 | White noise decaying with $T = 0.5$, 1 and 2 s, 48 kHz | L0 | None: the response alone | None |
| r4 | Noise decaying with a $T$ per octave, 2.5 s at 125 Hz down to 0.6 s at 8 kHz | L1 | A-21's (Section 106.4) | A-21's, dB SPL |
| r5 | A direct spike, a diffuse decay with $T = 0.6$ s, an echo 150 ms later at 0.7 of the direct | L2 | Table A.4 at 80 dB(A) | 60, 55, 50, 45, 40, 35, 30 dB SPL |
| r6 | A decay with $T = 1$ s over a steady noise 40 dB under its start | L3 | Table A.4 at 40 dB(A) | None |
| r7 | A single spike: no reverberation | L4 | Table A.4 at 60 dB(A) | 50 dB SPL in every octave |
| r8 | As r2, at 44.1 kHz | L5 | L4's, 100 dB lower, without a calibration | L4's, 100 dB lower |

**As built, the program agreed with MATLAB on everything but the echo.** On the decays, the decay with a $T$ per
octave, the noise floor and 44.1 kHz the two STIs differ by at most 0.0053, across all six level cases, so the noise
factor, the masking, the threshold and the relative case agree. On the echo response r5 the program's STI is 0.036 to
0.057 lower than MATLAB's in every level case, and its 500 Hz transfer at 3.98 Hz is 0.214 against MATLAB's 0.557
(Table 262, Figure 337). Three references computed directly on the same file agree with MATLAB, not with the program:
the octave cut from the spectrum gives 0.547, and SciPy's 8th-order Butterworth band-pass run forward and run backward
over the whole record give 0.563 and 0.560 (`sti_cross_probe.py`).

**The cause: the backward filter moves each sample's band energy ahead of it, and the program starts at the start.**
Each octave is filtered on the time-reversed response (Section 106.5), from the analysis start of Section 47 to the
end. A filter run backward is anti-causal: with $g_k[i]$ the impulse response of octave $k$'s band-pass,

$$
y_k[n] = \sum_{i=0}^{\infty} g_k[i]\, x[n + i], \qquad
x[n] = A\, \delta[n - n_0] \;\Rightarrow\; y_k[n] = A\, g_k[n_0 - n]\ \ (n \le n_0), \qquad y_k[n] = 0\ \ (n > n_0) .
\tag{445}
$$

A direct sound at the start $n_0$ therefore puts all of its band energy at and before the start, and the range from the
start keeps only $A^2 g_k[0]^2$, the share $g_k[0]^2 / \sum_i g_k[i]^2$ of it: under $2 \times 10^{-8}$ for the STI's
8th-order band-passes in every octave, and under $3 \times 10^{-3}$ (at 8 kHz) for the 3rd-order band-passes of the room
parameters. The direct sound is lost from every octave. Repeating the program's steps in Python on r5
(`sti_cross_cut.py`) reproduces its 500 Hz transfer to the third decimal, and the same steps with zeros placed before
the start give 0.559 to 0.560 at 3.98 Hz, against MATLAB's 0.557, whether the zeros last 20, 50, 100 or 200 ms (Figure
338). A noise decay loses only the sliver of its first milliseconds, which is why A-21 and the earlier checks did not
show it, and why the short decay r1 differed by 0.003 to 0.005. A measured direct sound peaks a little after the start,
which the first sample 20 dB under the peak sets; its loss is then largest in the low octaves, whose filters ring
longest (the 125 Hz band-pass of order 8 leaves $10^{-6}$ of its energy after 183 ms, the 8 kHz one after 2.6 ms). How
much is lost on measured responses was not measured here.

**With zeros before the start, the program agrees with MATLAB within 0.004 in all 48 cases.** On a copy of the tree
only, the trial `sti_pad_trial.py` places 0.3 s of zeros before the start, longer than any octave filter's ringing,
filters over both and takes the energy over both. The largest difference left is 0.0039, on the single spike r7, where
MATLAB's band-passes of order 24 ring longer than the program's of order 8; the echo agrees within 0.0011 and the decays
within 0.0017 (Table 262). On A-21's response at A-21's levels the zeros move the program's STI from 0.3119 to 0.3115,
and its response alone from 0.3543 to 0.3541, against MATLAB's 0.3120 and 0.3544 and the published 0.311, 0.311 and
0.310.

*Table 262. The cross-check per response: the largest difference between the program's STI and MATLAB's over the six
level cases, as built and with zeros before the start, and MATLAB's STI of the response alone with leads of 20 ms and
0.3 s.*

| Response | As built | With zeros before the start | MATLAB, 20 ms lead | MATLAB, 0.3 s lead |
|---|---|---|---|---|
| r1, $T = 0.5$ s | 0.0053 | 0.0017 | 0.7450 | 0.7435 |
| r2, $T = 1$ s | 0.0011 | 0.0007 | 0.5919 | 0.5915 |
| r3, $T = 2$ s | 0.0009 | 0.0003 | 0.4327 | 0.4322 |
| r4, $T$ per octave | 0.0007 | 0.0003 | 0.5638 | 0.5633 |
| r5, direct sound and echo | 0.0572 | 0.0011 | 0.6652 | 0.6630 |
| r6, noise floor | 0.0013 | 0.0003 | 0.5790 | 0.5785 |
| r7, single spike | 0.0076 | 0.0039 | 1.0000 | 0.9952 |
| r8, 44.1 kHz | 0.0004 | 0.0003 | 0.5802 | 0.5791 |

![Figure 337](figures/framework_sti_cross_diff.png)

*Figure 337. The program's STI less MATLAB's for the 48 cases: as built, the echo response r5 lies 0.036 to 0.057
low; with zeros before the start every case lies within 0.004.*

![Figure 338](figures/framework_sti_cross_cut.png)

*Figure 338. The 500 Hz octave of the echo response r5 filtered backward: the direct sound's band energy lies before
the start, where the program as built does not look; after the start the two curves are the same.*

**MATLAB has two behaviours of its own that the cross-check had to allow for.** First, MATLAB filters the whole record
backward from its first sample, with order-24 band-passes on base-2 octave centres and no zeros before the record
(`iOctaveFilterBankIndirect` in `speechTransmissionIndex.m`), so it loses the band energy its filters move ahead of the
first sample. A first run with only 20 ms of zeros before each response gave the single spike an STI of 1.0000; with
0.3 s it gives 0.9952, and the echo 0.6652 against 0.6630 (Table 262). MATLAB's result on a measured response
therefore depends on the silence recorded before it; the cases were written again with a lead of 0.3 s. Second, with
`AddOperationalAmbientNoise=false` MATLAB still puts its default noise level into the masking and the threshold: the
single spike with quiet speech and no noise gives 0.9885, and 0.9254 with the noise level typed as $-100$ dB, which
leaves the speech alone in those terms as Eq. 435 has it without noise; the program gives 0.9260. The speech-only cases
give MATLAB the noise at $-100$ dB.

**The room parameters of Section 47 have the same cut.** `room_acoustics.cpp` filters each octave backward from the
same start, so its octave $C_{50}$, $C_{80}$, $D_{50}$, $T_s$ and EDT leave out the direct sound's band energy, while
the broadband values, which no band-pass filters, keep it. On r5 the program's octave values (`room_cut_check.cpp` on
the Linux test computer) equal those of the same steps in Python (`room_cut_effect.py`); with zeros before the start,
and the energy that falls in them counted at the start, they change by 3.6 to 6.4 dB in $C_{50}$ (Table 263). The
octaves with zeros still differ from the broadband $C_{50}$ of 3.13 dB because a single noise realisation in a narrow
band over 50 ms is uncertain: the diffuse decay's early share is 0.49, 0.79 and 0.70 in the three octaves against
0.675 broadband (`room_split.py`).

*Table 263. The room parameters of three octaves of the echo response r5, as built (cut at the start) and with zeros
before the start, the energy in them counted at the start.*

| Octave | $C_{50}$ as built (dB) | $C_{50}$ with zeros (dB) | $D_{50}$ as built | $D_{50}$ with zeros | $T_s$ as built (ms) | $T_s$ with zeros (ms) |
|---|---|---|---|---|---|---|
| 125 Hz | $-5.18$ | 1.22 | 0.233 | 0.570 | 103.9 | 58.3 |
| 500 Hz | 1.22 | 4.92 | 0.570 | 0.757 | 64.9 | 36.7 |
| 2 kHz | $-0.16$ | 3.45 | 0.491 | 0.689 | 74.0 | 45.2 |

**Three ways to keep the direct sound, for the user to choose (Table 264).** Nothing in the repository was changed.

**Zeros before the start (Figure 339).** The response from the start, with zeros placed before it, is filtered
backward over both, and the energy over both is taken. Nothing recorded before the start enters, so a pre-delay's
noise and a sweep's harmonic responses, which lie before the linear response (Section 102), stay out. The zeros must
last as long as the slowest octave filter rings: a fixed length (0.3 s leaves under $10^{-9}$ of the energy of every
octave filter, the STI's and the room parameters', the slowest being the STI's 125 Hz octave after 278 ms), or each
octave's own. For the STI the time origin does not matter, since Eq. 433 takes a magnitude.
For the room parameters the energy that falls in the zeros belongs to the direct sound: counted at the start for
$C_{50}$, $C_{80}$ and $D_{50}$, and either at the start or at its own negative times for $T_s$ and the decay curve.
This is what the trial did, and it brought every case within 0.004 of MATLAB.

![Figure 339](figures/framework_sti_fix_zeros.png)

*Figure 339. Zeros before the start: the direct sound's band energy is kept and nothing recorded earlier is read.*

**The record's own samples before the start (Figure 340).** The analysis begins earlier than the start, by the same
length, on what the record holds there. It needs no zeros, but it reads the noise before the response, and in a sweep's
deconvolved response the harmonic responses that lie before the linear one, into every octave.

![Figure 340](figures/framework_sti_fix_before.png)

*Figure 340. The record's own samples before the start: the direct sound is kept, with whatever lies before it.*

**Forward filtering (Figure 341).** Run forward, each band-pass puts its ringing after each sound, inside the range,
so the direct sound stays. But the ringing then lengthens the decay, which backward filtering avoids: MATLAB's code
cites IEC 60268-16:2020, A.3.2.2, for filtering backward, and Section 47 filters backward so that the filter's own
decay falls before the start.

![Figure 341](figures/framework_sti_fix_forward.png)

*Figure 341. Forward filtering: the direct sound is kept, and the filters' ringing is added to the decay.*

*Table 264. The ways to keep the direct sound's band energy, for the STI and the room parameters.*

| Way | What enters the octaves | What is left to decide | Tried |
|---|---|---|---|
| Zeros before the start (Figure 339) | The response from the start; the energy the backward filter moves before it | A fixed length or each octave's own; where the room parameters count the energy before the start | On a copy: all 48 cases within 0.004 of MATLAB |
| The record's samples before the start (Figure 340) | That energy, and the noise and a sweep's harmonic responses before the start | How far back to read | No |
| Forward filtering (Figure 341) | The response from the start, with each filter's ringing after each sound | Whether the longer decay is accepted against the standards' backward filtering | No |
