# The sound card as a lock-in amplifier: range, reserve and stability measured on a Topping E2x2

The program's lock-in (`framework/framework_plan.md`, Section 22) demodulates an input in software after the sound
card's converter, with up to eight demodulators, four low-pass sections each and a PLL. How useful that is as an
instrument depends on three things this note measures on one USB interface, a Topping E2x2 at 192 kHz: how far the
smallest signal it resolves lies below the largest it takes (Sections 1 and 2), how far apart the two stay when a strong
signal shares the input (Section 3), what the inputs give in volts at their highest gain (Section 4), and how steady the
level and the phase it reads stay over seconds and hours (Sections 5 to 7). The first part rests on spectra the user
took for this note; the second on the lock-in records of `framework/gain_stability.md` and of the Linux frame-drop
study, `framework/e2x2_frame_drops.md`, whose figures it reuses.

*Table 1. The headline numbers, each explained in the section named.*

| Quantity | Value | Section |
|---|---|---|
| Noise of the inputs alone near 1 kHz (input 1 at minimum gain, input 2 at a low gain) | $-156.8$ and $-156.3$ dBFS/√Hz | 2 |
| Signal-to-noise ratio from 20 Hz to 20 kHz at a $-4$ dBFS tone, the inputs alone | 110.5 and 109.4 dB | 2 |
| The same through the interface's own loop, line output to input 1 | 100.1 dB | 2 |
| The INST mode of input 2 at a low gain: noise alone near 1 kHz; range from 20 Hz to 20 kHz below a $-4$ dBFS tone, alone and through the loop | $-156.7$ dBFS/√Hz; 110.3 and 94.1 dB (the loop's with mains hum) | 2 |
| Range below the test level to the noise in the lock-in's band at 1 kHz, $\tau = 0.1$, 1 and 10 s, the inputs alone | 154, 164 and 174 dB | 3 |
| The same through the loop | 140, 150 and 160 dB | 3 |
| At the highest gain, the input-referred noise near 1 kHz, inputs shorted: line, microphone and INST | 32.8, 1.79 and 12.3 nV/√Hz | 4 |
| At the highest gain, the response 3 dB below its level at 1 kHz: line, microphone and INST | at 19.2, 23.2 and 21.2 kHz | 4 |
| At the highest gain, the input that reaches $-4$ dBFS (estimated); the range below it from 20 Hz to 20 kHz, and in the lock-in's band at 1 kHz with $\tau = 1$ s: line, microphone and INST | 26.5, 4.80 and 9.43 mVpp; 65.2, 77.5 and 67.2 dB; 120.2, 130.6 and 119.7 dB | 4 |
| Level: repeatability over seconds (Allan deviation at 1.3 s), line and microphone input | 1.09 and 1.26 ppm | 5 |
| Level: drift over 11.6 h, and its temperature coefficient | about 1000 ppm; $+265$ and $+180$ ppm/K | 5 |
| Phase at 1 kHz: Allan deviation over 0.8 s, microphone input | 74 nrad, 12 ps of delay | 6 |
| Phase: drift over 11.6 h, and its temperature coefficient | 26 and 16 µrad; $-10.7$ and $-6.2$ µrad/K | 6 |
| Output-to-input alignment in the Linux records of 2.15 h and 29 min | held to 0.16 and 0.11 ns, no slip | 6 |
| Crosstalk from the playing output into a shorted input, an upper bound: at the tone's frequency on input 1, input 2 and its INST mode; at the second harmonic on input 1 | at most 0.10, 0.09 and 0.09 ppm of the test level (140.0, 140.7 and 140.6 dB below it); 0.19 ppm (134.5 dB) | 2 |

## 1. What sets the range of a lock-in that runs after the converter

A lock-in multiplies the input by the reference and averages the product through its low-pass filter. Whatever lies
outside the filter's noise bandwidth $B$ around the reference frequency is rejected, so the noise that reaches its
output is the input's noise density $S$ at the reference times $B$ (`framework/framework_plan.md`, Eq. 28):

$$
\sigma_X = \sqrt{S\,B} ,
\tag{1}
$$

with $X$ the in-phase output in FS rms and $S$ the one-sided density in FS²/Hz. A commercial analog lock-in places gain
and filters before its converter and trades its sensitivity against its dynamic reserve by switching them. The sound
card has one fixed analog path ahead of a 24-bit converter, and the program demodulates the converter's samples; the
lock-in reads them without the input filter of `framework/framework_plan.md`, Section 27, which would scale the signal
and the noise at the reference alike (Section 27.6). Two quantities of that path therefore set the range:

- the **largest clean signal**, which no setting of the program can raise. The converter's full scale, a sine of
  0 dBFS, bounds it, but the analog path can clip or raise its harmonics before the converter reaches full scale, at
  some gain settings well before. This note therefore gives every range below the level at which it measured, the
  **test level** of about $-4$ dBFS (Section 2), rather than below full scale;
- the **noise density** $S$ of the analog path and the converter near the reference, which Eq. (1) integrates over $B$.

The 24 bits do not limit it: a converter step of $q = 2^{-23}$ of full scale spreads its rounding noise, $q^2/12$, over
the band to $f_s/2 = 96$ kHz, a density of $10\log_{10}[2 \times (2^{-23})^2 / (12 \times 96\,000)] = -196$ dBFS/√Hz,
40 dB below what the inputs measure in Section 2.

**The units.** Every level here is referred to a full-scale sine, as dBFS is: a full-scale sine reads 0 dBFS, and a
density in dBFS/√Hz is $10\log_{10}(2S)$, the density relative to that sine's power of ½ FS². A signal-to-noise ratio is
then a plain difference of two such numbers, and no further factor of two enters it. The density's absolute value in
FS²/Hz, one-sided, is $S = 10^{D/10}/2$, 3.01 dB below the number in dBFS/√Hz. The lock-in's reading agrees: the
manual's example of $S = 10^{-15}$ FS²/Hz and four sections of $\tau = 1$ s reads $-158.1$ dBFS on the Lock-in page
(`manual/ch22_lockin.md`), and $10\log_{10}(2 \times 10^{-15}) + 10\log_{10}(0.0781) = -147.0 - 11.1 = -158.1$ dBFS.

## 2. The noise and the dynamic range of the two inputs, in bands

**The measurements.** On 31 December 2026 the user took four spectra on the main page, and on 1 January 2027 two more
of input 2 in its INST mode, all at 192 kHz with 65 536 points, Heinzel's HFT144D flat-top window (a noise bandwidth of
4.5386 bins, 13.30 Hz), 50 % overlap and linear averaging over 115 to 662 segments (Figures 1 to 4 for the first
four):

1. **Input 1, the microphone input, looped from the interface's line output.** One leg of a balanced line output went,
   single-ended, into input 1's XLR connector, with the input's gain at its minimum; the output's level was raised until
   the 1 kHz tone read $-4.05$ dBFS. This is the loop a frequency-response measurement with the interface's own output
   uses: the noise is that of the output and the input together.
2. **Input 1 shorted,** at the same minimum gain, with the interface's output still playing its tone: the input's own
   noise, with whatever reaches it from the output. Against the $-4.05$ dBFS of the first spectrum it gives the lower
   bound of the signal-to-noise ratio that an external, quieter or filtered excitation could reach.
3. **Input 2, the line input, from an external generator** at 5 Vpp, single-ended, with the gain at a low position, not
   its minimum, to reach $-3.78$ dBFS (the line input could not be driven that high from the interface's output). Only
   the tone's level is taken from it: the generator brings its own noise, its hum at 60 Hz and lines of its own
   (Figure 3), so a loop's range does not apply here.
4. **Input 2 shorted,** at the same gain, with the interface's output still playing its tone: the input's own noise,
   with whatever reaches it from the output.
5. **Input 2 in its INST mode, looped from the interface's line output** as input 1 was, at a low gain, the 1 kHz tone
   at $-3.99$ dBFS: the same loop into the instrument input, unbalanced and of high impedance.
6. **Input 2 in its INST mode, shorted,** at the same gain, with the output playing: the spectrum shows the tone's
   frequency as a faint line in the shape of the window's main lobe, 0.9 dB above the floor beside it.

![Figure 1](figures/lockin_dr_input1_loop.png)

*Figure 1. Input 1 (microphone input at its minimum gain) looped from the E2x2's line output, a 1 kHz tone at
$-4.05$ dBFS; each bin reads the power in 13.30 Hz. The picture as the main page saved it, its bar carrying the
spectrum's settings.*

![Figure 2](figures/lockin_dr_input1_shorted.png)

*Figure 2. Input 1 shorted, at the same minimum gain.*

![Figure 3](figures/lockin_dr_input2_generator.png)

*Figure 3. Input 2 (line input at a low gain) from an external generator at 5 Vpp, the tone at $-3.78$ dBFS; the hum at
60 Hz and the lines beside the tone are the generator's and its connection's.*

![Figure 4](figures/lockin_dr_input2_shorted.png)

*Figure 4. Input 2 shorted, at the same gain as in Figure 3.*

**How a spectrum is read.** A bin of the main page's spectrum reads $L = 10\log_{10}(2P)$, $P$ the one-sided power in
the bin in FS², so that noise of the one-sided density $S$ reads $10\log_{10}(2 S\,E\,\Delta f)$, with $E = 4.5386$ bins
the window's noise bandwidth and $\Delta f = 192\,000 / 65\,536 = 2.9297$ Hz the bin spacing (`framework/interfaces.md`,
Section 10, the spectrum's values). The noise in a band and the density near a frequency are therefore

$$
N_B = 10\log_{10}\frac{\sum_k 10^{L_k/10}}{E} , \qquad
D = 10\log_{10}\Big\langle 10^{L_k/10}\Big\rangle - 10\log_{10}(E\,\Delta f) ,
\tag{2}
$$

the sum over the band's bins and the mean over the bins within 15 % of the frequency. In the looped spectrum the tone's
and its harmonics' main lobes are left out, 8 bins each side of their centres (HFT144D's lobe reaches its first zero at
7 bins), and replaced in the sum by the mean of the band's other bins. In the INST mode's loop the lines of the mains,
at odd multiples of 60 Hz, are left out of the densities the same way, though not of the bands' noise, which they are
part of. For the shorted input near 1 kHz, for instance,
the bins read about $-145.6$ dBFS on average, so that
$D = -145.6 - 10\log_{10}(4.5386 \times 2.9297) = -145.6 - 11.2 = -156.8$ dBFS/√Hz. The range in a band is the test
level $L_t$ less the band's noise, $L_t - N_B$: the ratio of the tone as measured to the noise.
`scripts_archive/lockin_dynamic_range.py` does this for every band and prints Tables 2 to 4 for the first four spectra,
and `scripts_archive/lockin_inst_and_maxgain.py` for the INST mode's two; the spectra themselves are kept outside the
repository.

*Table 2. The noise in each band (dBFS) and, after the slash, the range it leaves below the test level (dB):
$-4.05$ dBFS for input 1, $-3.78$ dBFS for input 2 and $-3.99$ dBFS for its INST mode. The INST mode's loop includes
the mains hum.*

| Band | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|
| 20 Hz to 200 Hz | $-111.7$ / 107.6 | $-128.1$ / 124.1 | $-129.0$ / 125.2 | $-110.3$ / 106.3 | $-128.8$ / 124.9 |
| 200 Hz to 2 kHz | $-110.8$ / 106.8 | $-124.1$ / 120.0 | $-123.5$ / 119.8 | $-99.8$ / 95.8 | $-124.0$ / 120.0 |
| 2 kHz to 20 kHz | $-106.3$ / 102.3 | $-115.3$ / 111.2 | $-113.7$ / 109.9 | $-104.0$ / 100.0 | $-114.9$ / 110.9 |
| 20 Hz to 20 kHz | $-104.1$ / 100.1 | $-114.5$ / 110.5 | $-113.2$ / 109.4 | $-98.1$ / 94.1 | $-114.2$ / 110.3 |
| 20 kHz to 40 kHz | $-107.3$ / 103.3 | $-113.1$ / 109.1 | $-111.8$ / 108.1 | $-106.1$ / 102.1 | $-112.8$ / 108.8 |
| 40 kHz to 90 kHz | $-91.1$ / 87.0 | $-90.8$ / 86.8 | $-91.1$ / 87.4 | $-91.0$ / 87.0 | $-91.1$ / 87.1 |
| 20 Hz to 90 kHz | $-90.8$ / 86.7 | $-90.8$ / 86.7 | $-91.1$ / 87.3 | $-90.1$ / 86.1 | $-91.1$ / 87.1 |

*Table 3. The noise density near three frequencies (dBFS/√Hz, Eq. 2); the INST mode's loop between the mains lines,
and near 1 kHz also with them, in parentheses.*

| Near | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|
| 100 Hz | $-136.0$ | $-151.9$ | $-152.4$ | $-137.9$ | $-152.4$ |
| 1 kHz | $-143.0$ | $-156.8$ | $-156.3$ | $-140.6$ ($-129.9$) | $-156.7$ |
| 10 kHz | $-149.2$ | $-157.9$ | $-156.3$ | $-148.6$ | $-157.6$ |

What the tables say:

- **The inputs alone are alike.** At minimum gain on the microphone input and at a low gain on the line input and on
  the INST mode, all lie near $-156$ to $-158$ dBFS/√Hz above 1 kHz and rise by 4 to 5 dB toward 100 Hz. With a tone at
  $-4$ dBFS they leave 110.5, 109.4 and 110.3 dB from 20 Hz to 20 kHz, and 120 to 125 dB in the two lower decades.
- **Through the interface's own loop the output sets the floor.** The looped input's density near 1 kHz, $-143.0$
  dBFS/√Hz, is 13.8 dB above the same input shorted, and 16 dB above it near 100 Hz: the output's noise, raised with the
  output's level, dominates. A measurement that excites a device from the interface's output therefore has about 100 dB
  from 20 Hz to 20 kHz at this level, and a quieter or filtered excitation can gain up to 10 dB more in that band.
- **Above 40 kHz the converter's noise rises** on every input alike, from about $-145$ to $-120$ dBFS per bin toward
  the Nyquist frequency (Figures 1, 2 and 4), which takes the range above 40 kHz down to about 87 dB. A lock-in at a
  reference above 40 kHz sees that density; below 20 kHz it sees the floor of Table 3.
- **The loop's distortion** at $-4.05$ dBFS is $-74.5$ dBc at the second harmonic, $-99.0$ dBc at the third, $-115.4$
  at the fourth and $-100.5$ at the fifth (the script's output). Section 3 uses it.
- **Through the loop, the INST mode picks up the mains.** Its looped spectrum carries lines at the odd multiples of
  60 Hz, the mains frequency here, from 180 Hz to beyond 3 kHz, at $-108.7$ to $-124.4$ dBFS and 10 to 23 dB above the
  floor between them; neither the shorted INST input nor the microphone input's loop shows them, so they come with the
  cable from the output to the unbalanced instrument input. They set the INST loop's noise in the bands, 94.1 dB below
  the tone from 20 Hz to 20 kHz against 100.1 dB through the microphone input's loop, but leave the floor between them
  at $-140.6$ dBFS/√Hz near 1 kHz, 2.4 dB above the microphone loop's. Within 25 to 50 Hz of the tone that floor rises
  to $-138.6$ dBFS/√Hz. A lock-in rejects the lines unless its reference falls on one; 999 Hz lies 21 Hz from the
  nearest, 1020 Hz.
- **The INST loop's distortion is lower:** $-94.5$ dBc at the second harmonic, $-118.5$ at the third, $-121.3$ at the
  fourth and $-108.3$ at the fifth, at $-3.99$ dBFS. The two loops differ both in the input and in the output level
  each needed for its $-4$ dBFS, so these spectra do not tell which stage makes the microphone loop's second harmonic.

**Crosstalk from the output, as an upper bound.** The interface's output kept playing its tone while each input was
shorted, so whatever reaches an input from the output, inside the interface or along its cables, is inside Figures 2
and 4 and Tables 2 and 3. At the output tone's frequency the shorted input 1 shows a faint line: the bins over the
window's flat top rise up to 1.6 dB above the floor beside them, and at the second harmonic up to 7.7 dB. Input 2 rises
0.6 dB at the tone's frequency and 0.1 dB, nothing distinct, at the second harmonic; its INST mode 0.9 dB at the
tone's frequency and 0.1 dB at the second harmonic. The note does not subtract the floor from these lines to estimate
them. It takes the highest bin within 2 bins of each line's place as an upper bound on the crosstalk there, with the
bin's noise counted as crosstalk: a line within 1.5 bins of that place has a bin within half a bin of it, where the
flat top reads the line's level within 0.01 dB, and no bin reads a line higher than that. The bounds are

- on input 1, at most $-144.1$ dBFS at the tone's frequency, 140.0 dB below the test level, and at most $-138.6$ dBFS
  at its second harmonic, 134.5 dB below it. As amplitudes, $10^{-140.0/20} = 1.0 \times 10^{-7}$ and
  $10^{-134.5/20} = 1.9 \times 10^{-7}$ of the test level, 0.10 and 0.19 ppm;
- on input 2, at most $-144.5$ dBFS at the tone's frequency, 140.7 dB below the test level, 0.09 ppm of it;
- on input 2's INST mode, at most $-144.6$ dBFS at the tone's frequency, 140.6 dB below its test level, 0.09 ppm of it.

Against the noise of Table 2 the crosstalk is negligible: even the largest bound, $-138.6$ dBFS, lies
$-114.5 - (-138.6) = 24.1$ dB below the shorted input 1's noise from 20 Hz to 20 kHz. Against the level's stability
of Section 5, 1.1 ppm over seconds, the bounds of 0.09 to 0.19 ppm are six to twelve times smaller. The crosstalk is
not below the lock-in's own noise at the reference in the narrow bandwidths of Section 3, and Section 3 says what that
means.

The lock-in records of Sections 5 and 6 give an independent reading of the same noise. There, the phase's scatter at
0.1 s bounds the noise added to the signal: at most $1.50 \times 10^{-8}$ FS in $X$ or $Y$ on the line input, in the
engine's noise bandwidth of 0.757 Hz (`framework/gain_stability.md`, Section 4). By Eq. (1) that is a density of
$10\log_{10}[2 \times (1.50 \times 10^{-8})^2 / 0.757] = -152.3$ dBFS/√Hz, between the inputs alone and the loop of
Table 3, as a loop of another output level and gain setting would be.

## 3. What this leaves the lock-in: its range and its reserve

**The range in the lock-in's band.** Eq. (1) turns the densities of Table 3 into the noise the lock-in reads at 1 kHz:
$N = D + 10\log_{10} B$, with $B$ the noise bandwidth of four low-pass sections, $5/(64\tau)$
(`framework/framework_plan.md`, Eq. 27), or 0.757 Hz as the engine records it for $\tau = 0.1$ s with the bank's two
means. For the shorted input 1, $N = -156.8 + 10\log_{10} 0.757 = -156.8 - 1.2 = -158.1$ dBFS at $\tau = 0.1$ s.

*Table 4. At 1 kHz, the range below the test level of Section 2 to the noise in the lock-in's noise bandwidth $B$
(dB). The INST mode's loop from its floor between the mains lines, which rises by 2 dB within 50 Hz of the tone.*

| Four sections, $\tau$ | $B$ | Input 1 looped | Input 1 shorted | Input 2 shorted | INST looped | INST shorted |
|---|---|---|---|---|---|---|
| 0.1 s | 0.757 Hz | 140.2 | 154.0 | 153.8 | 137.9 | 153.9 |
| 1 s | 0.0781 Hz | 150.1 | 163.9 | 163.6 | 147.7 | 163.8 |
| 10 s | 0.00781 Hz | 160.1 | 173.9 | 173.6 | 157.7 | 173.8 |

**Crosstalk at the reference.** The ranges of Table 4 count noise only. A lock-in referenced to the tone the
interface's own output plays also reads the crosstalk bounded in Section 2, as a steady offset in $X$ and $Y$ that is
coherent with the reference: at most 0.10 ppm of the test level on input 1 and 0.09 ppm on input 2 and on its INST
mode, 140.0, 140.7 and 140.6 dB below it. The bound lies above the noise of Table 4 for the inputs alone at every time
constant; the shorted input 1 reads $-158.1$ dBFS of noise at $\tau = 0.1$ s, 14.0 dB under the bound of $-144.1$
dBFS. An offset adds nothing to the readings' scatter while it stays steady, but a signal at the reference below the
bound cannot be told from the crosstalk unless the crosstalk itself is read, with the device under test removed, and
subtracted.

**The resolution of one reading.** A range $\mathrm{SNR}$ in dB from the signal to the noise leaves each reading of
$X$ or $Y$ a scatter of $10^{-\mathrm{SNR}/20}$ of the level, which is also the scatter of the level as a fraction and
of the phase in radians. Through the loop at $-4$ dBFS and $\tau = 0.1$ s, $10^{-140.2/20} = 9.8 \times 10^{-8}$:
0.1 ppm of level and 0.1 µrad of phase per reading. With the inputs alone, $10^{-154.0/20} = 2.0 \times 10^{-8}$.
Sections 5 and 6 show that the level's own fluctuation, about 1.1 ppm, is ten times larger than this over seconds,
while the phase comes close to it.

**The reserve.** A lock-in's dynamic reserve is how strong a signal away from the reference can be, against the
smallest signal at the reference that it still resolves, before the strong one spoils the reading. After the converter
nothing but the analog path's own limits bounds the strong signal, and the filter removes everything outside $B$. Taking
the strong signal at the test level, a level the path handled cleanly, the reserve against noise and against lines that
fall elsewhere is the range of Table 4: 154 to 174 dB with the inputs alone, at time constants from 0.1 to 10 s. It
holds only where the strong signal leaves nothing at the reference. Its harmonics and its intermodulation with other
lines can land there. Through the microphone input's loop, a tone at $-4$ dBFS has its
second harmonic $74.5$ dB below it: an interferer at half the reference frequency would put that much onto the
reference, far above the noise of Table 4. The reserve against such related frequencies is therefore about 75 dB through
that loop and about 95 dB through the INST mode's, whose second harmonic lies 94.5 dB down, and against all others the
138 to 174 dB of Table 4.

## 4. At the highest gain the inputs roll off above 10 kHz, and the microphone input's noise is 1.8 nV/√Hz

A comparison with commercial lock-in amplifiers needs the noise in volts at the connector, at the most sensitive
setting (`framework/framework_plan.md`, Section 183). The spectra of Section 2 are in full-scale units at low gains.
For volts, on 1 January 2027 the user took two spectra of each input at its highest gain: a tone of 5 mVpp from an
external generator swept by hand from below 1 kHz to above 90 kHz while the spectrum held each bin's peak, and the input
shorted. The line and microphone inputs were read with 8192 points (bins of 23.4 Hz), the INST mode with 65 536.

**The response from a sweep by hand.** The sweep visited the frequencies in steps, so its peak-hold trace falls to the
noise between them. A moving maximum over $\pm 1.2$ kHz, wider than the largest step (about 1 kHz, and 2.1 kHz once
near 86 kHz on the INST trace), closes the gaps; everything is cropped to 1 to 90 kHz. The maximum reads the highest
level within the window, so where the response falls it reads the level of a frequency up to 1.2 kHz lower. The
envelope's own fall over 1.2 kHz bounds that error: at most 0.6 dB below 20 kHz and 0.9 dB anywhere in the crop, on
every input. Its value near 1 kHz, the highest between 1.0 and 2.2 kHz, is the reference of the response.

**Volts.** A tone of peak amplitude $A$ at the connector reads $E$ dBFS, a peak of $10^{E/20}$ full-scale units, so each
unit is $K = A/10^{E/20}$ volts (`framework/framework_plan.md`, Eq. 75). The shorted input's density $D$ in dBFS/√Hz
is $10\log_{10}(2S)$ (Section 1), so $\sqrt{S} = 10^{D/20}/\sqrt{2}$ full-scale units per root hertz, which $K$ turns
into volts:

$$
K(f) = \frac{A}{10^{E(f)/20}} , \qquad e_n(f) = \frac{K(f)}{\sqrt{2}}\,10^{D(f)/20} ,
\tag{3}
$$

with $A = 2.5$ mV, half the generator's 5 mVpp, $E(f)$ the envelope and $e_n$ the input-referred noise density. For the
microphone input near 1 kHz, $E = -3.64$ dBFS gives $K = 2.5\ \mathrm{mV}/10^{-3.64/20} = 2.5/0.658 = 3.80$ mV, a
full-scale sine of $3.80/\sqrt{2} = 2.69$ mV rms, and $D = -123.5$ dBFS/√Hz gives
$e_n = 2.69\ \mathrm{mV} \times 10^{-123.5/20} = 2.69 \times 10^{-3} \times 6.68 \times 10^{-7} = 1.79$ nV/√Hz.
Figure 5 applies Eq. (3) bin by bin, and Table 5 lists the values.

*Table 5. The three inputs at their highest gain (`scripts_archive/lockin_inst_and_maxgain.py`).*

| Quantity | Line input | Microphone input | INST mode |
|---|---|---|---|
| The 5 mVpp tone near 1 kHz | $-18.47$ dBFS | $-3.64$ dBFS | $-9.51$ dBFS |
| $K$, volts per full-scale unit; a full-scale sine | 20.97 mV; 14.83 mV rms | 3.80 mV; 2.69 mV rms | 7.48 mV; 5.29 mV rms |
| Response 1, 3 and 6 dB below its level at 1 kHz at | 11.1, 19.2 and 30.6 kHz | 13.0, 23.2 and 35.3 kHz | 13.2, 21.2 and 31.5 kHz |
| Response at 90 kHz | $-20.7$ dB | $-18.7$ dB | $-20.6$ dB |
| Noise density near 1 kHz, shorted | $-113.1$ dBFS/√Hz | $-123.5$ dBFS/√Hz | $-112.6$ dBFS/√Hz |
| Input-referred noise near 1, 10, 20 and 40 kHz (Eq. 3) | 32.8, 42.3, 44.9 and 46.3 nV/√Hz | 1.79, 1.72, 1.73 and 3.14 nV/√Hz | 12.3, 10.9, 10.9 and 11.6 nV/√Hz |
| Input-referred noise from 1 to 20 kHz | 5.75 µV rms | 0.236 µV rms | 1.51 µV rms |
| The files' stored calibration against the tone's $K$ | $-13.21$ dB | $+1.70$ dB | $-4.26$ dB |
| The estimated input that reaches the test level of $-4$ dBFS | 9.35 mV rms, 26.5 mVpp | 1.70 mV rms, 4.80 mVpp | 3.34 mV rms, 9.43 mVpp |
| Range below $-4$ dBFS in 1 Hz near 1 kHz | 109.1 dB | 119.5 dB | 108.6 dB |
| Range below $-4$ dBFS from 20 Hz to 200 Hz, 200 Hz to 2 kHz and 2 to 20 kHz | 86.3, 76.5 and 65.6 dB | 91.4, 87.0 and 78.2 dB | 80.8, 76.0 and 68.0 dB |
| Range below $-4$ dBFS from 20 Hz to 20 kHz | 65.2 dB | 77.5 dB | 67.2 dB |
| Range below $-4$ dBFS in the lock-in's band at 1 kHz, four sections of $\tau = 0.1$, 1 and 10 s | 110.3, 120.2 and 130.2 dB | 120.7, 130.6 and 140.6 dB | 109.8, 119.7 and 129.7 dB |
| The noise in that band in volts, $e_n\sqrt{B}$ | 28.6, 9.17 and 2.90 nV rms | 1.56, 0.502 and 0.159 nV rms | 10.7, 3.45 and 1.09 nV rms |

![Figure 5](figures/lockin_maxgain_response_noise.png)

*Figure 5. The three inputs at their highest gain: (a) the response relative to its level at 1 kHz, from the moving
maximum over $\pm 1.2$ kHz of a 5 mVpp tone swept by hand under the spectrum's peak hold; (b) the shorted input's noise
referred to the connector through Eq. (3), bin by bin. Script: `scripts_archive/fig_lockin_maxgain.py`.*

What the measurements say:

- **All three inputs roll off well below the Nyquist frequency** at their highest gain: 3 dB down at 19 to 23 kHz and
  19 to 21 dB down at 90 kHz. A lock-in or a frequency response read at this gain above about 10 kHz therefore sees a
  level lowered by this response, which the calibration's response compensation (`framework/framework_plan.md`,
  Section 29) can take out; its phase, which such a roll-off turns as well, the peak hold does not give.
- **The microphone input's noise is 1.7 to 1.8 nV/√Hz from 1 to 20 kHz.** Above about 25 kHz it rises, to 3.1 nV/√Hz
  at 40 kHz: there the response has fallen, and the converter's own noise, which rises above 40 kHz at every gain
  (Section 2), is referred back through the smaller gain. The INST mode lies at 11 to 12 nV/√Hz, and the line input
  between 33 and 46 nV/√Hz, rising with frequency. The INST mode's shorted spectrum also carries small lines at
  multiples of 8 kHz from 32 to 72 kHz, 6 to 9 dB above its floor, whose cause was not examined.
- **Against the benchmarks** of `framework/framework_plan.md`, Table 418, which state 2.5 to 6 nV/√Hz at their most
  sensitive input ranges, the microphone input at its highest gain is of the same class, with a full-scale sine of
  2.69 mV rms, the size of their smallest ranges.

**The dynamic range at the highest gain.** The ranges at this gain are taken below a fixed test level of $-4$ dBFS,
the level of the low gains, as the user chose: the 5 mVpp tone is an arbitrary level, set by the generator, not a test
of how high an input goes. It reached $-3.64$ dBFS on the microphone input, about the test level, but only $-18.47$ and
$-9.51$ dBFS on the line input and the INST mode, so that at this gain $-4$ dBFS is an estimate of a clean level there,
not a level seen. The input that reaches it is estimated, by Eq. (3), at 9.35, 1.70 and 3.34 mV rms, or 26.5, 4.80
and 9.43 mVpp: the 5 mVpp tone scaled by the 14.47, $-0.36$ and 5.51 dB between its level and $-4$ dBFS, for instance
$5 \times 10^{14.47/20} = 26.5$ mVpp on the line input. Below it the shorted inputs' noise leaves
65.2, 77.5 and 67.2 dB from 20 Hz to 20 kHz, and 120.2, 130.6 and 119.7 dB in the lock-in's band at 1 kHz with
$\tau = 1$ s: the last rows of Table 5, in the bands of Table 2 and the bandwidths of Table 4.

**The highest gain costs range.** At its lowest gain the microphone input leaves 110.5 dB from 20 Hz to 20 kHz and
163.9 dB in the lock-in's band at $\tau = 1$ s (Tables 2 and 4); at its highest gain 77.5 and 130.6 dB, 33 dB less,
because its noise in full-scale units rose from $-156.8$ to $-123.5$ dBFS/√Hz, by 33.3 dB, under the same test level.
What a higher gain can give instead is a lower noise in volts. On the microphone input at its highest gain, in the
lock-in's band at $\tau = 1$ s, that noise is
$e_n\sqrt{B} = 1.795\ \mathrm{nV}/\sqrt{\mathrm{Hz}} \times \sqrt{0.0781\ \mathrm{Hz}} = 0.502$ nV rms (with $e_n$
unrounded), and $-4$ dBFS, 1.697 mV rms, lies $20\log_{10}(1.697 \times 10^{-3} / 0.502 \times 10^{-9}) = 130.6$ dB
above it. Whether a higher gain does lower the noise in volts depends on the input, and the note has volts at a lower
gain for the line input alone. At the low gain of Section 2 the generator's 5 Vpp, 1.768 V rms, read $-3.78$ dBFS,
a full-scale sine of $1.768 \times 10^{3.78/20} = 2.73$ V rms, and the shorted input's $-156.3$ dBFS/√Hz is
$2.73\ \mathrm{V} \times 10^{-156.3/20} = 41.8$ nV/√Hz. At the highest gain the line input has 32.8 nV/√Hz, only 2.1 dB
less, while its range from 20 Hz to 20 kHz is 44.2 dB smaller (109.4 dB below $-3.78$ dBFS at the low gain against
65.2 dB below $-4$ dBFS at the highest). The line input therefore gains almost nothing in
volts from its gain and keeps its range at a low gain. The microphone input's noise in volts at its lowest gain was not
measured, so how much its highest gain gains in volts is open.

Three limits qualify the volts. **The 5 mVpp is the generator's setting:** its accuracy at so small an amplitude, and
whether the generator was set for a high-impedance load (a generator set for 50 Ω delivers twice its setting into a high
impedance), were not checked, and $K$, $e_n$ and the test level in volts scale with it directly; the ranges in dB do
not depend on it. **The files' stored calibration disagrees:**
its factors lie 1.70 dB above the tone's on the microphone input, 4.26 dB below on the INST mode and 13.21 dB below
on the line input. On the line input at least it was therefore not made at the highest gain, and the files do not
record where it was made. With its factor the microphone input's noise would read 1.70 dB higher,
$1.79 \times 10^{1.70/20} = 2.18$ nV/√Hz. **The inputs were shorted:** the noise holds no source resistance's. A source
of 50 Ω adds its thermal noise in quadrature, $\sqrt{4kTR}$ with $k$ Boltzmann's constant, the temperature $T$ and the
resistance $R$: $\sqrt{4 \times 1.381 \times 10^{-23} \times 300 \times 50} = 0.91$ nV/√Hz at 300 K. A source of higher
impedance also turns the input's current noise into voltage.

## 5. The level: repeatable to about 1 ppm over seconds, wandering by hundreds of ppm over hours

`framework/gain_stability.md` recorded the lock-in for 11.6 h on the E2x2 at 192 kHz, one balanced line output feeding
input 1's line input with one leg and input 2's microphone input with the other, at $-7.90$ and $-4.03$ dBFS, four
sections of $\tau = 0.1$ s at 10 readings a second (Figure 6). A second record of 9.7 h beside a temperature logger
gave the temperature coefficients (Section 6). Its findings for the level:

- **Over seconds,** the Allan deviation of the level is 1.09 ppm on the line input and 1.26 ppm on the microphone input
  at 1.3 s, and stays near that to 10 s (Figure 7). Averaging longer does not lower it: it is a flicker of the gain, not
  an added noise, which by the phase's scatter accounts for at most about 1 % of it. The single-sideband AM noise is
  $-113.3$ and $-111.8$ dBc/Hz at 0.1 Hz.
- **Over minutes to hours,** each input wanders: 5 ppm at 94 s, about 33 ppm at 798 s, and about 1000 ppm peak to peak
  over the 11.6 h, at straight-line drifts of $-46.4$ and $-78.5$ ppm/h, in stages that both inputs mostly share.
- **The ratio of the two inputs** cancels what they share: over a settled stage of 3.7 h it stayed within 16 ppm, 93 %
  of the common drift removed. The two paths can also part, by 441 ppm in 80 minutes.
- **With the room's temperature,** the levels follow a warming at $+265$ ppm/K on the line input and $+180$ ppm/K on the
  microphone input, with lags of 13 and 6 minutes, but also drift by themselves through hours of a steady room.

![Figure 6](framework/figures/framework_lockin_stab_record_e2x2_balanced.png)

*Figure 6. The 11.6 h record: each input's level relative to its mean, and their ratio, from the lock-in's readings at
10 a second (`framework/gain_stability.md`, Figure 1).*

![Figure 7](framework/figures/framework_lockin_stab_adev_e2x2_balanced.png)

*Figure 7. The Allan deviation of the level (left) and of the phase (right) of both inputs, of the ratio and of the
phase difference; below 1 s the lock-in's filter shapes the curves (`framework/gain_stability.md`, Figure 3).*

## 6. The phase: picoseconds over seconds, no slip over hours, and a drift that follows the room

For the phase, the same records give:

- **Over seconds,** the microphone input's phase has an Allan deviation of 74 nrad at 0.8 s and 31 nrad at 11 s, which
  a phase change $\delta\theta$ at the frequency $f$ turns into a delay $\delta t = \delta\theta / (2\pi f)$ of
  $74 \times 10^{-9} / (2\pi \times 1000\ \text{Hz}) = 11.8$ ps and 4.9 ps (Figure 7, right). The line input's phase
  has 128 and 140 nrad there, 20 and 22 ps, raised by two slow lines near 9 and 12 mHz of about 0.2 µrad that the line
  input carries.
- **Over hours,** the two phases moved together by 26.0 and 16.0 µrad peak to peak in 11.6 h. Their ratio is the ratio
  of the two levels, as a small signal in quadrature added equally to both converters gives, not a delay. With the
  temperature record, that quadrature signal follows the room with a lag of 26 minutes at $-2.9 \times 10^{-6}$ FS per
  kelvin: $-10.7$ µrad/K on the line input and $-6.2$ µrad/K on the microphone input (Figure 9).
- **One clock.** The phase never turned faster than 5.9 nrad/s, a frequency difference of $9 \times 10^{-13}$ between
  output and input: they share one clock, as the lock-in's reference and the generator's tone must.
- **No slip of the alignment.** A search for lasting steps found none in 11.6 h beyond 760 nrad on the line input,
  about 0.1 ns of alignment.

The Linux frame-drop study checked the same on the records it took while it hunted the E2x2's slips, with the same
search for steps. On Linux the interface can insert two USB packets of silence into its playback, which moves the
output-to-input alignment by 48 frames at 192 kHz and would step a 1 kHz phase by $-90°$
(`framework/e2x2_frame_drops.md`, Section 1). Once the streams ran, they held: a record of 2.15 h in exclusive mode at
192 kHz found no step beyond 1.03 µrad, an alignment held to
$\Delta N = 1.03 \times 10^{-6} \times 192\,000 / (2\pi \times 1000) = 3.1 \times 10^{-5}$ frames, 0.16 ns (Figure 8);
a record of 29 min with the playback started first, the start that stops the slips, found none beyond 0.70 µrad,
0.11 ns. Without the playback started first, the slips come most often in the first minutes after the streams open
and thin out after them, though openings of 1200 s still slipped late (`framework/e2x2_frame_drops.md`, Section 7); a
long lock-in measurement on this interface under Linux should therefore start with the playback first.

![Figure 8](framework/figures/framework_lockin_stab_phase_e2x2_192k.png)

*Figure 8. The phase of two demodulators at 1 kHz and their difference over 7735 s on Linux, the E2x2 at 192 kHz in
exclusive mode; no lasting step, where a slip of two USB packets would step the phase by $-90°$
(`framework/e2x2_frame_drops.md`, Figure 1).*

![Figure 9](framework/figures/framework_lockin_temp_xy_e2x2_temp.png)

*Figure 9. Each quantity of the temperature record against the room's temperature: with the straight drift removed and
the temperature lagged, both phases fall on one line (bottom row), while the levels follow it only in part
(`framework/gain_stability.md`, Figure 8).*

## 7. How the gain and the phase compare

Expressed as the same fraction, a phase in radians against a level's relative change, the phase is the steadier by an
order of magnitude at every time scale:

*Table 6. Level (ppm) against phase (µrad, the same fraction), line and microphone input.*

| Time scale | Level | Phase | Level over phase |
|---|---|---|---|
| Allan deviation at about 1 s | 1.09 and 1.26 ppm | 0.113 and 0.066 µrad (at 1.3 s) | 10 and 19 |
| Peak to peak over 11.6 h | 983 and 1203 ppm | 26.0 and 16.0 µrad | 38 and 75 |
| Temperature coefficient | $+265$ and $+180$ ppm/K | $-10.7$ and $-6.2$ µrad/K | 25 and 29 |

The reasons differ. The level passes through the analog gain of each path, its resistors, amplifiers and the
converter's reference, whose values flicker and follow the temperature. The phase is set by the sample clock, which
output and input share, and by delays in the converters and filters that change far less; what moves it is a small
signal in quadrature, not a change of delay. For a measurement, this means:

- **A phase, or a delay, is the lock-in's most reliable reading on a sound card:** tens of nanoradians over seconds,
  picoseconds of delay at 1 kHz, and a drift of about 10 µrad per kelvin.
- **An absolute level is good to about 1 ppm over seconds but drifts by hundreds of ppm over hours,** by the room's
  temperature and by the interface's own warming. A reference channel helps over minutes: the ratio of two inputs fed
  the same signal cancelled 93 % of the shared drift over 3.7 h, while it doubles the short-term scatter, since the
  two inputs' fast fluctuations are independent. A level measured against a recent reference reading, or referred to
  the ratio of two inputs, is better than one read against a calibration hours old.
- **The noise does not limit either over seconds** at the test level of about $-4$ dBFS: it leaves 0.1 ppm or less per
  reading
  (Section 3), below the gain's flicker; at lower levels or shorter time constants the noise of Table 4 takes over.

## 8. What these measurements do not cover

- **One interface, and gain settings not all recorded.** The spectra name the gain settings of Sections 2 and 4; the
  stability records do not keep the knobs' positions or the output's level. Another interface, or another gain, gives
  another floor and other drifts. Volts were measured only at the highest gain, and only as accurately as the
  generator's 5 mVpp setting (Section 4).
- **The inputs' own distortion** against a strong interferer at another frequency was not measured; the loop's
  harmonics of Section 2 include the output's.
- **Long-term records of the microphone input's phase at the minimum gain, and records at references above 20 kHz,**
  where the converter's noise rises, were not taken.
- **The crosstalk from the output** is bounded at one output level, one frequency and one layout of the cables
  (Section 2). Whether it stays steady over time, and how large it is at other levels and frequencies, was not
  measured.
- **The response's phase at the highest gain, and the response at lower gains,** were not measured; the peak-hold
  sweep of Section 4 gives the magnitude alone.

## References

- `framework/gain_stability.md`: the two lock-in records, the Allan and Hadamard deviations, the phase's lines, the
  temperature fit; its own references cite W. J. Riley, *Handbook of Frequency Stability Analysis*, NIST Special
  Publication 1065 (2008), https://tf.nist.gov/general/pdf/2220.pdf.
- `framework/e2x2_frame_drops.md`, Sections 1, 3 and 7: the E2x2's playback slips on Linux and the records of 2.15 h
  and 29 min.
- `framework/framework_plan.md`, Section 22 and Eqs. 27 and 28 (the lock-in, its noise bandwidth and output noise),
  Section 27.6 (the lock-in reads the raw samples, without the input filter), Section 63 (the flat-top windows),
  Section 65.2 (the E2x2's loopback check at 48 and 192 kHz).
- `framework/interfaces.md`, Section 10: the scaling of the spectrum's values.
- `manual/ch22_lockin.md`: the lock-in's noise on the page's scale.
- G. Heinzel, A. Rüdiger and R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier transform
  (DFT), including a comprehensive list of window functions and some new flat-top windows", Max-Planck-Institut für
  Gravitationsphysik, 2002, Section D.2 (HFT144D: 7 terms, a noise bandwidth of 4.5386 bins),
  hdl:11858/00-001M-0000-0013-557A-5.
- `framework/framework_plan.md`, Section 29.2 and Eq. 75 (volts per full-scale unit), Section 183 (the benchmarks
  against commercial lock-ins, their Table 418).
- `scripts_archive/lockin_dynamic_range.py`: Tables 2 to 4 from the first four spectra of Section 2.
- `scripts_archive/lockin_inst_and_maxgain.py`: the INST mode's columns of Tables 2 to 4, and Section 4's Table 5.
- `scripts_archive/fig_lockin_maxgain.py`: Figure 5.
