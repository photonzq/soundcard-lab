# Taking the J-test of a converter

A converter's clock decides when each sample becomes a voltage, and any wobble of that clock, its jitter, turns a pure
tone into a tone with sidebands. A converter that recovers its clock from a digital link is exposed to a jitter that
depends on the data it receives, because the link's transitions move with the bits before them. The J-test is the
signal that provokes this data jitter as strongly as a simple signal can, and it is built so that the jitter shows as
lines at known frequencies beside a high-level tone [J1, Sections 2.5 and 2.6, printed pages 3 and 4]. This note gives
the protocol for taking the J-test of a converter with this program: what the test shows, how to connect the
converter and what each connection tests, what the input must be able to resolve, the steps, how to read the result,
and what spoils it.

The program plays the pattern bit for bit from the Generator page (`framework_plan.md`, Section 48.3) and reads it in
the main page's Measurements panel (`interfaces.md`, Section 18.1; `framework_plan.md`, Section 87). The numbers below
come from `scripts_archive/jtest_reading/jtest_protocol_numbers.py` and `scripts_archive/jtest_reading/jtest_numbers.py`.

## 1. The J-test shows a converter's data jitter as lines beside a tone at a quarter of the rate

**The pattern.** Dunn and Dennis define the J-test as a square wave of period 4 samples at half of full scale, which
is a tone at $f_s/4$, added to a square wave of one least significant bit that repeats every 192 samples
[J1, Section 2.6, printed page 4]. The tone tests the converter; the small square wave makes all the low bits of every
word change together at $f_s/192$, which moves the link's transitions and so its recovered clock. With $b$ the word
length, $a = 2^{-b}$ half a least significant bit in full-scale units, and $P = 192$, the tone and the square wave's
odd harmonic $k$ stand at

$$
L_{f_s/4} = 20\log_{10}\frac{\sqrt{2}}{2} = -3.01\ \mathrm{dBFS}, \qquad
L_k = 20\log_{10}\frac{4a}{P\sin(\pi k/P)}\ \mathrm{dBFS}, \quad k\ \text{odd}.
\tag{1}
$$

For $k = 47$ in 16 bits, $L_{47} = 20\log_{10}\!\left(4 \times 2^{-16}/(192 \times \sin(47\pi/192))\right) = -126.80$ dBFS,
which is $-126.80 + 3.01 = -123.79$ dB below the tone. Table 1 lists the lines the program reads.

*Table 1. The J-test's lines relative to the tone (Eq. 1), dBc, for the lines the reading lists: $k = 1$ and 3, and
Stereophile's band of $k = 35$ to 61 about the tone [J4].*

| $k$ | Frequency | Offset from the tone | 16 bit (dBc) | 24 bit (dBc) |
|---|---|---|---|---|
| 1 | $f_s/192$ | $47 f_s/192$ | $-91.22$ | $-139.39$ |
| 3 | $3 f_s/192$ | $45 f_s/192$ | $-100.76$ | $-148.92$ |
| 35 | $35 f_s/192$ | $13 f_s/192$ | $-121.62$ | $-169.79$ |
| 45 | $45 f_s/192$ | $3 f_s/192$ | $-123.49$ | $-171.65$ |
| 47 | $47 f_s/192$ | $f_s/192$ | $-123.79$ | $-171.95$ |
| 49 | $49 f_s/192$ | $f_s/192$ | $-124.07$ | $-172.24$ |
| 51 | $51 f_s/192$ | $3 f_s/192$ | $-124.34$ | $-172.50$ |
| 61 | $61 f_s/192$ | $13 f_s/192$ | $-125.43$ | $-173.60$ |

**Jitter as sidebands.** A sinusoidal jitter of the converter's clock with peak-to-peak amplitude $J$ at the angular
frequency $\omega_j$ puts a pair of sidebands at $\omega_i \pm \omega_j$ around a tone at $\omega_i$, each at the
ratio [J1, Section 3.1, printed page 5, Model 1]

$$
R_j = 20\log_{10}\frac{J\,\omega_i}{4}\ \mathrm{dB}.
\tag{2}
$$

The data jitter the J-test provokes lies at $f_s/192$ and its odd multiples, so its sidebands fall on the square
wave's own lines, $(48 \pm m)\,f_s/192$ for odd $m$. A sideband therefore adds to a line as a vector of unknown phase,
and a line can read above or below its level in Table 1. With $M_j$ the line's measured amplitude, $E_j$ its level from
Eq. (1), both relative to the tone, and $f_{a,j}$ the amplitude the noise floor may put into the line's lobe (the
floor $F_j$ raised by the reading's margin, $f_{a,j} = \sqrt{10^{\mathrm{margin}/10}F_j}$), the sideband $S_j$ lies
within

$$
\max\!\left(0,\ \lvert M_j - E_j \rvert - f_{a,j}\right) \le S_j \le M_j + E_j + f_{a,j},
\qquad J = \frac{4 S_j}{\omega_i},
\tag{3}
$$

which is the plan's Eq. (326). The reading's "J-test jitter, at least" is the largest lower end of Eq. (3) over the
lines that stand above their floor: the least jitter the lines prove. For example, a sideband of $-110$ dBc on a line
at 12 kHz is, by Eq. (2), $J = 4 \times 10^{-110/20}/(2\pi \times 12\,000) = 167.8$ ps peak to peak.

## 2. The input's floor, not the window, decides which lines the test can see

The lines are read in the input's averaged spectrum, so a line is seen only where it stands above the input's floor
in its bin. For an input whose noise is white over a band $B$ with a dynamic range $D$ (dB below a full-scale sine in
that band), the floor in one bin of an $N$-point spectrum with a window of noise bandwidth $\nu$ bins is

$$
F = -D - 10\log_{10}B + 10\log_{10}\frac{\nu f_s}{N}\ \ \mathrm{dBFS},
\tag{4}
$$

and a sideband just at that floor, $R = F - L_{f_s/4}$, is by Eq. (2) the jitter

$$
J_F = \frac{4 \times 10^{R/20}}{\omega_i}.
\tag{5}
$$

With $D = 120$ dB, $B = 20$ kHz, the 7-term Blackman-Harris window ($\nu = 2.6319$), $f_s = 48$ kHz and
$N = 65\,536$: $F = -120 - 43.01 + 10\log_{10}(2.6319 \times 48\,000/65\,536) = -120 - 43.01 + 2.85 = -160.16$ dBFS,
$R = -160.16 + 3.01 = -157.15$ dBc, and $J_F = 4 \times 10^{-157.15/20}/(2\pi \times 12\,000) = 0.74$ ps. A line
counts only when it stands the reading's margin above the floor; with the default of 10 dB the smallest sideband that
counts is $J_F \times 10^{10/20} = 2.33$ ps. Table 2 gives the same for an input of 110 dB.

*Table 2. The floor per bin (Eq. 4) and the jitter at the floor and at the floor plus the default margin (Eq. 5), for
a tone at $-3.01$ dBFS at the input, 48 kHz, 65 536 points, the 7-term Blackman-Harris window. $D$ is a case, not a
measured input.*

| $D$ over 20 kHz | Floor $F$ (dBFS) | $R$ (dBc) | $J_F$ (ps) | $J_F$ with 10 dB margin (ps) |
|---|---|---|---|---|
| 110 dB | $-150.16$ | $-147.15$ | 2.33 | 7.37 |
| 120 dB | $-160.16$ | $-157.15$ | 0.74 | 2.33 |

**The 16-bit pattern reads; the 24-bit pattern shows only what rises above the floor.** On the input of 120 dB, the
16-bit lines beside the tone ($-123.79$ and $-124.07$ dBc for $k = 47$ and 49) stand about 33 dB above the floor of
$-157.15$ dBc, so the reading compares every line with its level. The 24-bit lines ($-171.95$ and $-172.24$ dBc) lie
about 15 dB below that floor, so the reading cannot see them; it shows only a sideband that rises above the floor, and
a run without one reads "<" and the most jitter the lines allow. Seeing the 24-bit lines themselves would take a floor
near $-178$ dBFS, about $4 \times 10^6$ points (`framework_plan.md`, Section 87.2).

**The averaging sets the floor's spread, not its level.** An average of $K$ independent frames has a bin's power
spread by $1/\sqrt{K}$ of its mean, which is, in dB,

$$
\sigma_{\mathrm{dB}} \approx \frac{10\log_{10}e}{\sqrt{K}} = \frac{4.34}{\sqrt{K}}\ \mathrm{dB}.
\tag{6}
$$

At 65 536 points, half overlap and 48 kHz, $K$ frames take $(K + 1) \times 32\,768/48\,000$ s: $K = 32$ takes 22.5 s
for a spread of $4.34/\sqrt{32} = 0.77$ dB, and $K = 100$ takes 68.9 s for 0.43 dB. Frames of the 7-term window at half
overlap are nearly independent; the readout's equivalent frame count is the $K$ to use.

## 3. How the converter is connected decides which jitter the test shows

Figure 1 shows the chain for the first two of the three ways the pattern can reach the converter under test:

- **(a) As the output's own device.** The converter is the output stream's device: an interface's own output, looped
  to its input, or a USB converter. No digital link lies between the program and the converter, so the test shows
  the jitter the converter's clock takes from the data inside the device.
- **(b) Through the interface's digital output.** The interface sends the words over S/PDIF, AES3 or an optical link
  into the converter under test, which recovers its clock from the link. This is the case the J-test was made for
  [J1]: the jitter the receiver takes from the link's transitions. The cable belongs to the test; its type and length
  are part of the result.
- **(c) From another source.** A disc or file player plays the same pattern into the converter, and the program only
  measures. The reading runs as before; its message asks for the pattern, since it cannot see where it comes from.

![Figure 1](figures/framework_jtest_protocol.png)

*Figure 1. The J-test's chain: the preset's words through an exclusive output stream at their word length, either
straight to the converter under test or through the interface's digital output, from which the converter recovers its
clock; the converter's analog output to the input, the spectrum set for the J-test and averaged, and the reading with
its marks. A clock that the converter shares with the input passes only part of its jitter into the measurement.*

**A clock the converter shares with the input cancels in part.** When the converter's clock and the input's clock are
one, as in case (a) with the interface's own output, or follow one another, as in case (b) where the converter's
receiver locks to the interface's link, a timing error $\delta(t)$ of that clock moves both the conversion and the
sampling. The converter makes the voltage of the sample due at $t$ at $t + \delta(t)$; the input samples it after the
analog path's delay $\tau$ at $t + \tau + \delta(t + \tau)$, so the measurement sees only the difference
$\delta(t + \tau) - \delta(t)$. For a sinusoidal $\delta$ of peak-to-peak amplitude $J$ at $f_j$, the difference has
the peak-to-peak amplitude

$$
J_{\mathrm{seen}} = 2\left\lvert \sin(\pi f_j \tau) \right\rvert\, J.
\tag{7}
$$

Here $\tau$ is the delay from the converter's conversion to the input's sampling of the same signal, through the
analog filters and the cable; the converters' digital filters act on samples before and after these instants and do
not add to it. The delay is a case here, not a measured value. For $\tau = 10\ \mu$s, a jitter at $f_s/192 = 250$ Hz,
which the lines 47 and 49 show, reaches the measurement as $2\sin(\pi \times 250 \times 10^{-5}) = 0.0157$, or
$-36.1$ dB; at $13 f_s/192 = 3250$ Hz (lines 35 and 61) as 0.204, $-13.8$ dB; at $47 f_s/192 = 11\,750$ Hz (line 1)
as 0.72, $-2.8$ dB. A jitter the converter adds on its own path, such as the data jitter of its receiver or of its own
clock buffer, does not reach the input's clock and is seen whole. Case (a) with the interface's own output therefore
does not show the shared clock's jitter at the J-test's frequencies, and case (b) shows what the receiver adds to the
clock it follows. A converter on a clock of its own (a USB converter with its own oscillator) shares nothing, so the
test sees both the converter's jitter and the input's.

**The input's own jitter looks the same.** The input's sampling jitter puts sidebands on the tone just as the
converter's does, and the reading cannot tell the two apart. A reference run with a converter known to be clean, or
the same converter measured with another input, shows the input's share.

**The test needs no loopback on one interface.** The engine opens its input and its output on separate devices (the
Settings dialog's Input and Output lists), and the reading places the lines from the tone it measures: the line $k$
at $k f_t/48$, with $f_t$ the centre of the tone's lobe, so the lines follow the clock the converter runs on, not the
input's. A converter whose clock differs from the input's by a fraction $\varepsilon$ moves the tone and every line by
$\varepsilon f$, and the reading moves with them. Its drift during an average blurs a line by the change of
$\varepsilon f$ over the average: a change of $10^{-6}$ at 12 kHz is $10^{-6} \times 12\,000 = 0.012$ Hz, against a
bin of $48\,000/65\,536 = 0.73$ Hz. The loopback on one interface is the arrangement that shows the least, since its
shared clock suppresses the clock's own jitter (Eq. 7). Table 3 sets the three arrangements side by side.

*Table 3. What the J-test shows in each arrangement of the converter's and the input's clocks.*

| Arrangement | The clocks | What the J-test shows |
|---|---|---|
| One interface, its own output looped to its own input (case a) | One clock for both | The jitter the converter adds on its own path; the shared clock's jitter is suppressed at the J-test's offsets (Eq. 7) |
| An external converter fed from the interface's digital output, measured by the same interface (case b) | The converter follows the interface through the link | The jitter the converter's receiver adds, which the J-test was made to provoke; the slow wander it follows is suppressed (Eq. 7) |
| A converter on a clock of its own: a USB converter as the output device (case a), or the pattern from another source (case c), measured by any input | Independent | The converter's jitter and the input's together; nothing is suppressed |

## 4. The steps

1. **Connect the converter** in case (a), (b) or (c) (Section 3, Table 3), with its analog output to an input the
   program measures with, on the same interface or another one. For case (b), note the link (coaxial, optical or AES3)
   and the cable's length.
2. **Set the converter.** Set its digital volume to 0 dB or bypass it: a volume below 0 dB scales and requantises the
   words, which changes the least significant bit's square wave. Note its filter and any upsampling as it will be
   used; a converter that resamples or requantises keeps the tone but changes the small lines, which can then read
   below their level for that reason rather than for jitter.
3. **Open the output.** In the header's Settings dialog (the gear), choose as Output the converter in case (a) or the
   interface whose digital output feeds it in case (b); in case (c) the output is not used, so go on to step 5. Set
   the Input to the device the converter's analog output reaches. Set Output mode to Exclusive and Output rate to
   44 100 or 48 000 Hz, the rates the published J-tests use [J4], and Reopen. The output's stream line must show a
   format of the pattern's word length or longer: int24, int24-in-32 or int32 for the 24-bit pattern; int16 is enough
   for the 16-bit one. A shared output passes the words through the system's mixer, which changes them.
4. **Play the pattern.** On the Generator page choose a source, Kind Arbitrary waveform, Waveform source Built-in
   preset, and the preset J-test, 24 bit (or J-test, 16 bit), on the converter's outputs only; the reply sets the level
   to 0 dB and Normalise peak off. Leave the source without a filter, and play no other source on the same outputs,
   since an output carries the sum of its sources. Start the source. The bench analysers likewise generate the
   J-test with no amplitude control and with dither off [J2, p. 9-14].
5. **Set the input.** Choose the input's range so that the tone reads a few dB below the input's full scale and
   Clipped samples stays at 0. The reading is relative to the tone, so a higher tone lowers the floor in dBc
   (Section 2).
6. **Turn the reading on.** In the Measurements panel's settings, set J-test to the pattern that plays. The line under
   the source line must read "Source N plays the 24-bit J-test pattern." in the ordinary colour; a warning in the
   caution colour names what keeps the words from the converter unchanged. With the pattern from another source the
   line asks for it, and the reading still runs.
7. **Set the spectrum.** Press Set for the J-test (65 536 points or more, the 7-term Blackman-Harris window, a linear
   average until stopped), then press Restart averaging and let the average run: about 100 frames, 69 s at 48 kHz, for a spread of
   0.43 dB (Eq. 6).
8. **Read and keep the result.** Read J-test jitter, at least, the count of lines above the floor and the lines' table,
   and look at the marks on the spectrum (Section 5). Save CSV keeps the table with the settings; a snapshot keeps the
   spectrum.
9. **Take a reference.** Repeat with a converter known to be clean, or the input's own output in case (a), to see the
   input's share (Section 3).

## 5. Reading the result

**The marks.** On the spectrum a small triangle in the channel's colour marks each of the 16 lines, its tip at the
level Eq. (1) gives the line: filled when the line stands above its floor by the margin, open when it lies within the
floor. A level outside the levels shown holds its triangle at that edge of the plot. Figures 2 and 3 show both cases
on a synthetic spectrum with a floor at $-150$ dBFS per bin.

![Figure 2](figures/framework_jtest_marks_16.png)

*Figure 2. The 16-bit pattern on a synthetic spectrum (floor at $-150$ dBFS per bin, every line at its level by
Eq. 1): every mark filled, its tip on its line.*

![Figure 3](figures/framework_jtest_marks_24.png)

*Figure 3. The 24-bit pattern on the same synthetic spectrum: the lines $k = 1$ and 3 near their marks, open because
they stand less than 10 dB above the floor, and the lines beside the tone expected below the plot's bottom, their
marks held open on the bottom edge.*

**The figures.** With the 16-bit pattern every line should count, and each line's measured level should equal its
level in Table 1 to within the floor's spread; "J-test jitter, at least" then reads 0 ps or a small value, and a line
well above its level is a sideband, read as a jitter by Eq. (3); Stereophile marks the lines' levels in the same way
and reads the components that stand above them as jitter [J3, J4]. With the 24-bit pattern on a converter and input of
about 120 dB, the lines beside the tone stay within the floor and only a sideband above it shows; the row reads "<"
with the most jitter the lines allow when none counts. Stereophile reads the 16-bit pattern at 44.1 kHz within
$\pm 3.5$ kHz of 11.025 kHz and labels the tone "at $-6$ dBFS", the samples' magnitude, half of full scale [J4]; the
program gives the tone as a sine's peak, $-3.01$ dBFS.

**What to record** with the reading: the converter and its settings (volume, filter), the connection and cable, the
rate, the pattern's word length, the output's mode and format, the input and its range, the spectrum's points, window
and frame count, the floor beside the tone (the lines' tooltips give each floor), the margin, and the reference run.

## 6. What spoils the test

- **Changed words.** A shared output, a format shorter than the pattern, a level other than 0 dB, a level limit below
  0 dBFS, a filter on the source, another source on the same outputs, or the converter's digital volume all change
  the words, so the small lines no longer are Dunn's. The reading warns of the first two only.
- **A clipped input.** Clipping adds harmonics and lines of its own; Clipped samples must stay at 0.
- **Lines from elsewhere.** Mains hum and its harmonics, and their intermodulation with the tone, appear as lines that
  are not jitter; the reading reads only the J-test's frequencies, and a line among them can still carry such a
  component.
- **A short spectrum.** At 16 384 points HFT144D leaves the tone's skirt only 5.5 to 5.8 dB below the 24-bit lines
  beside it (`framework_plan.md`, Section 87.2); Set for the J-test avoids this.
- **A shared clock.** Jitter common to the converter and the input is suppressed (Eq. 7); the test shows what the
  converter adds.
- **The input's own jitter.** It adds sidebands the reading cannot tell from the converter's; the reference run shows
  it.

## References

[J1] J. Dunn and I. Dennis, "The Diagnosis and Solution of Jitter-Related Problems in Digital Audio Systems", AES 96th
Convention, Amsterdam, February 1994, preprint 3868, [AES E-Library](https://www.aes.org/e-lib/browse.cfm?elib=6364).

[J2] Audio Precision, *System Two User's Manual for APWIN version 2*, August 1999, Chapter 9, "Special J-Test",
p. 9-14, [PDF](https://www.ap.com/fileadmin-ap/technical-library/APWINforSystemTwoUserManual20.pdf).

[J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, Figures 1 and 2, [web page](https://www.stereophile.com/content/case-jitters-0).

[J4] J. Atkinson, "Jitterbuggin' 2020 Measurements", *Stereophile*, posted 5 January 2020, Figures 1 to 6,
[web page](https://www.stereophile.com/content/jitterbuggin-2020-measurements).
