# Auto gain on the HP 3562A and 3563A, as their manuals document it

Both analyzers call the feature **auto gain**. The 3563A works as the 3562A does, with one difference: its tolerance is
a setting (SOURCE CHANGE, 0.2 to 10 dB, default 1.0 dB), where the 3562A's is fixed at 1 dB. Every page cited was
rendered and read as an image (only the HP Journal has a usable text layer); citations give the printed page and the
0-based PDF index. The 3563A's Figure 5-4 (p. 5-11, idx 191), its p. 5-37 (idx 217) and the HP Journal's p. 19 (idx 18)
were rendered again and read for the record. Copies of the manuals are in the git-ignored `local/` beside this file.

## Sources

- **3563A Vol. I**: Hewlett-Packard, HP 3563A Control Systems Analyzer Operating Manual, Volume I, 03563-90000,
  February 1990 (printed page 5-n is index 180 + n; 3-n is 56 + n),
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf
- **3563A Vol. II**: the same, Volume II (in `notes/framework/sources/hp_curvefit/3563A_operating_v2.pdf`).
- **3563A Programming**: HP 3563A Programming Manual, 03563-90005, December 1989,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%203563A%20Programming.pdf
- **3562A Operating**: Hewlett-Packard, HP 3562A Operating Manual, 03562-90001, October 1985 (printed 3-n is index
  72 + n), https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03562-90001%203562A%20Operating%20Oct85.pdf
- **3562A Programming**: HP 3562A Programming Manual, 03562-90031, October 1985,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03562-90031%203562A%20Programming%20Oct85.pdf
- **HPJ**: J. W. Blackham, M. P. Vasil, D. H. Atkinson and R. W. Potter, "Measurement Modes and Digital Demodulation
  for a Low-Frequency Analyzer", Hewlett-Packard Journal, vol. 38, no. 1, January 1987, pp. 17–20,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1987-01.pdf

## The 3563A

**Name and menus.** Auto gain, the softkeys A GAIN ON OFF and A GAIN SELECT in the MEAS MODE menu, shown once SWEPT
SINE is chosen (Fig. 5-1, p. 5-3, idx 183; p. 5-4, idx 184); A GAIN SELECT is blank until A GAIN is on, off being the
default (Fig. 5-1's footnote). A GAIN SELECT opens REF CHAN 1, REF CHAN 2, REF LEVEL, SOURCE LIMIT, SOURCE CHANGE,
RETURN (Fig. 5-1; p. 5-12, idx 192). The setup checklist puts it after the source and before the input range (p. 5-2,
idx 182, step 7). The source level itself is entered under SOURCE, and the output's ramp under SPCL FCTN, SOURCE
PROTCT (pp. 5-7 to 5-9, idx 187–189). HP-IB mnemonics AGON, AGSE, RFC1, RFC2, RFLV, SRLM, SRCH (Programming, chapter 2,
idx 34).

**Parameters.**

| Label | Meaning | Unit and range | Default | Pages |
|---|---|---|---|---|
| A GAIN ON OFF (AGON) | Auto gain on or off | 0 or 1 | OFF | Fig. 5-1, p. 5-3 (idx 183) |
| REF CHAN 1, REF CHAN 2 (RFC1, RFC2) | The input held constant: channel 1 the device's input, channel 2 its output (p. 5-17, idx 197) | choice | channel 1 | p. 5-10 (idx 190), p. 5-12 (idx 192) |
| REF LEVEL (RFLV) | The amplitude wanted on the reference channel | 5 mV to 31.5 V peak; V, mV, Vrms, mVrms, dBVrms or EU | not stated | p. 5-12 (idx 192); A-53 (Programming idx 228) |
| SOURCE LIMIT (SRLM) | A ceiling auto gain never exceeds; levels entered by hand are not bound by it | 5 mV to 5 V | 5 mV | p. 5-13 (idx 193); A-60 (idx 235) |
| SOURCE CHANGE (SRCH) | The window on the reference channel, the source's "tracking resolution" | 0.2 to 10 dB | 1.0 dB | p. 5-12 (idx 192); A-59 (idx 234) |

The source moves in 5 mV steps (p. 5-13): 0 to +5.1 V in 1024 steps of 5 mV, up to 20 mA, AC plus DC within ±10 V
(p. 3-10, idx 66). No minimum source, step size or count of tries. For SOURCE CHANGE the manual advises a large value
for a noisy reference signal and a small one for a clean signal, which tightens the control without lengthening the
measurement.

**The algorithm** (Fig. 5-4, p. 5-11, idx 191). At each frequency point:

1. Measure the point at the present source level (for a new point, the level the previous point left).
2. Calculate an optimum source level from REF LEVEL and the device's measured response (the formula is not given; the
   note on p. 5-13 says auto gain predicts the system's response).
3. Set the source to the optimum level or SOURCE LIMIT, whichever is lower.
4. If the source is at its maximum, accept the data and go to the next point.
5. Else, if the reference channel's level is within SOURCE CHANGE, accept the data and go on.
6. Else, if the adjustment has switched direction at this point, accept the data and go on (no endless hunting).
7. Else measure the point again (back to 1).

So no count of iterations is set: the loop ends when the level is in the window, the source is at the limit, or the
adjustment reverses. Out of reach, the data are accepted at the limit, with no warning, status or mark described (none
among Vol. II's status messages). The level chosen after a point's last measurement carries to the next point (a
reading of the flowchart, as HPJ says of the 3562A).

**Interactions** ("Hierarchy of Operation", p. 5-37, idx 217): at every point the automatic features run in the order
autorange, integration, gain, resolution (auto alignment in place of autorange on the digital channels); if any of them
changes a setting, the point is discarded and the sequence starts again at autorange, so a change of gain always checks
the input range again.

- Autorange (Fig. 5-15, p. 5-35, idx 215): an overload discards the point and the range goes up 4 dB; below half of
  full scale, the point is discarded and the range goes down 4 dB (with integration of at most 4 s; longer, the range
  is set to its minimum instead).
- Integration (pp. 5-30 to 5-33, idx 210–213): 50 ms to 32 767 s, default 50 ms, whole cycles, at least one; averages 1
  to 32 767, 5 to 10 for a meaningful coherence; auto integration from about 300 ms up to the integration time set,
  until a variance threshold is met, for each average; a sharp change of variance between points is treated as a
  settling problem, and the point measured again.
- Auto resolution (Fig. 5-12, p. 5-29, idx 209): a change of more than 0.2 dB from the previous point raises the
  resolution by a factor from the variance, up to 100 times the resolution set; else the step adapts to the next
  change expected.
- Settling: no settle is given for auto gain. Source protection (PROTCT ON OFF and RAMP TIME, p. 3-29, idx 85) ramps
  the output at any change of level, but for the Entry knob; whether it ramps auto gain's changes is not said.

**Display.** The one measurement is the frequency response $H = G_{yx}/G_{xx}$, channel 1 the $x$ (p. 5-18, idx 198),
normalized by channel 1 as measured, so that the drive level does not change $H$ for a linear device (from the
definition; not stated). POWER SPEC 1 and 2 show each channel's level at each point (p. 5-21, idx 201): with REF CHAN 2,
POWER SPEC 1 is the drive against frequency as channel 1 measures it. The source setting itself is not stored or
shown. Over HP-IB, SSWP returns each point's input and output power, the cross spectrum's real and imaginary parts
(V peak squared) and the frequency (Programming p. 6-16, idx 163); the trace header has no source level (Table 3-1,
p. 3-8, idx 53).

**Purpose and cautions.** To keep distorted data out of the measurement: REF CHAN 1 holds a constant drive at the
device's input, REF CHAN 2 a constant signal at its output (pp. 5-10, 5-12). SOURCE LIMIT limits the drive to prevent
damage, or the output to keep the analyzer's inputs from overloading (p. 5-13). The caution on p. 5-10: auto gain
judges a level only after measuring at it, so "it may not protect the system under test from damage". The note on
p. 5-13: SOURCE LIMIT does not bound the device's output, since a narrow resonance can slip past the prediction.

## The 3562A

**Name and menus** as on the 3563A: MEAS MODE, SWEPT SINE, A GAIN ON OFF, A GAIN SELECT (pp. 3-2 to 3-4, idx 74–76;
pp. 12-41 and 12-44, idx 305 and 308). The submenu is REF CHAN 1, REF CHAN 2, REF LEVEL, SOURCE LIMIT, RETURN, with no
SOURCE CHANGE; mnemonics AGON, AGSE, RFC1, RFC2, RFLV, SRLM (Programming, chapter 2, idx 23).

**Parameters.** A GAIN off by default (the swept-sine preset screen reads "AU GAIN: Off", Fig. 12-4, p. 12-52, idx
316); REF CHAN 1 by default; REF LEVEL 5 mV to 31.5 V peak, units as the 3563A's, no default stated (p. 3-4; B-18, idx
162); SOURCE LIMIT 5 mV to 5 V, default 5 mV, in 5 mV steps (p. 3-4; B-20, idx 164); the tolerance fixed at 1 dB
(Fig. 3-1, p. 3-3, idx 75).

**The algorithm.** Fig. 3-1 is the 3563A's flowchart with a fixed window of 1 dB of the reference level. HPJ p. 19
(idx 18) adds: the analyzer first estimates the source level from the result at the previous frequency, sets it and
measures; within 1 dB of the wanted level it goes on; else it adjusts the level, waits for the transients to die out
and measures again; it stops trying when the next adjustment would take the level back toward an earlier value. The
same page: after each frequency step it waits about 20 % of the integration time before measuring; auto resolution
judges the change by the complex difference of the last two response estimates over the geometric mean of their
magnitudes, and steps back closer to the previous frequency when it has stepped too far. As on the 3563A: the order
range, integration, gain, resolution, any adjustment discarding the point (pp. 3-12, 3-13, idx 84–85); autorange in
4 dB steps (Fig. 3-5); auto resolution at 0.2 dB with the 100-fold cap (Fig. 3-3, idx 79); source protection (p. 3-9,
idx 81).

**Display** as the 3563A's: POWER SPEC 1 and 2 give each point's level (p. 3-16, idx 88); the response is the same
normalized ratio. **Purpose**: the same caution (p. 3-3) and resonance note (p. 12-44); HPJ gives the reason: a nonlinear
device's transfer function depends on its input level, so one may want to control the level at its input or at its
output.

## The two compared

| | 3562A | 3563A |
|---|---|---|
| Tolerance | fixed, 1 dB | SOURCE CHANGE, 0.2 to 10 dB, default 1.0 dB |
| Digital channels in the sequence | none | auto alignment in place of autorange |
| Least integration time | 1 ms | 50 ms |
| Auto integration's floor | 500 ms in the text, 0.3 s in Fig. 3-4 | about 300 ms |
| Swept-sine frequencies | 64 µHz to 100 kHz | 50 mHz to 100 kHz |
| The limit binds auto gain only | not said | said (p. 5-13) |

The 3562A's swept-sine SOURCE menu gives −5 to +5 V (p. 3-8); its command reference 0 to 5 V.

## Not found, and cautions

No REF LEVEL default in either manual; no formula for the optimum level (read as a jump by the ratio of wanted to
measured, an inference); no maximum of tries, no warning or mark at the limit, nothing at the bottom of the range;
whether source protection ramps auto gain's changes; the 3563A's settle (the 20 % is the 3562A article's). Vol. II's
error messages B-4 to B-20 were not read. Two cross-references of Vol. I are wrong: p. 5-10 points to "Figure 5-2" for
the flowchart, which is Figure 5-4, and p. 5-7 to "figure 5-4" for the source menu, which is Figure 5-3.

## Pages read

3563A Vol. I: all of chapter 5, pp. 5-1 to 5-38 (idx 181–218; 5-38 blank); pp. 3-8, 3-10, 3-11, 3-29 (idx 64, 66, 67,
85); contents idx 6–8, 10. Vol. II: idx 3, 4, 7, 9, 171, 173–175, 193–197, 218, 219, 226, 230. 3563A Programming: idx
34, 53, 163, 228, 234, 235. 3562A Operating: idx 3, 9, 10, 73–91 (pp. 3-1 to 3-19), 305, 308, 316–318 (pp. 12-41,
12-44, 12-52 to 12-54). 3562A Programming: idx 23, 148, 162, 164. HPJ: idx 16, 18, 19, 22 (pp. 17, 19, 20, 23).
