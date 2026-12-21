
## 123. Standard two- and three-tone signals in the multitone source, after REW's Dual Tone and Triple Tone panels

The user asked whether a CCIF twin tone is built in. The main page measures intermodulation from any two tones on an
input, choosing the method from their frequency ratio, and the Sweeps page plays SMPTE, DIN, AES17 and CCIF pairs while
it sweeps (interfaces.md, Section 26.3). The Generator page offers none of them: its multitone source takes up to four
frequencies at one level for all, so a 1:1 pair can be typed by hand while the 4:1 pairs cannot. The user asked for the
multitone source to offer standard signals as REW's Dual Tone and Triple Tone panels do. This section gives what REW
offers, the tones of each signal and their sources, how the level can be defined, where the choice appears and how the
main page measures each signal; Table 309 lists the decisions, which are the user's.

### 123.1 REW offers five two-tone and three three-tone signals, its level the rms of their sum

REW's signal generator help (https://www.roomeqwizard.com/help/help_en-GB/html/siggen.html), section "Dual Tone",
offers presets for AES17-2015, SMPTE, DIN, CCIF and TDFD, and custom pairs at an amplitude ratio of 1:1 or 4:1 with the
second tone above the first. The rms level of the combined signal is the generator's rms level, so a 1:1 pair clips
3 dB below a sine of the same setting and a 4:1 pair 1.7 dB below it. Its section "Triple Tone" offers the signals of
Borberly, Cordell and Klingelnberg, all tones at one level, clipping 4.8 dB below a sine, and cites A. Klingelnberg,
"Non-linear distortion revisited", 29th Tonmeistertagung, VDT International Convention, November 2016 (not read). The
RTA help (spectrum.html), section "Intermodulation distortion", says which figures each signal gives: DFD2 and DFD3 for
CCIF, AES17's DFD and MD, IMD after DIN for SMPTE and DIN, TDFD in a Phono and a Bass form, and TD+N for every signal.
Neither page states the frequencies of the two-tone presets; those come from the sources of Table 307.

### 123.2 The tones of each signal, and where they come from

*Table 307. The two- and three-tone signals: their tones, their amplitudes, each tone's level re the combined peak, the
crest factor of the sum, where the tones fall on the multitone's bins at 48 kHz with a period of 65 536 frames (Eq.
487), and the source of each.*

| Signal | Tones (Hz) | Amplitudes | Each tone (dB re the combined peak) | Crest factor (dB) | Played at 48 kHz (Hz) | Source |
|---|---|---|---|---|---|---|
| SMPTE | 60, 7000 | 4:1 | −1.94, −13.98 | 4.69 | 60.06, 6999.76 | SMPTE RP120-1983, as B. Metzler, Audio Measurement Handbook (Audio Precision), pp. 36–38, gives it |
| DIN | 250, 8000 | 4:1 | −1.94, −13.98 | 4.69 | 249.76, 8000.24 | DIN 45403, which also allows 70 Hz with 7 kHz (Metzler, pp. 36–38) |
| CCIF | 19 000, 20 000 | 1:1 | −6.02, −6.02 | 6.02 | 18 999.76, 20 000.24 | The CCIF (ITU-R) twin tone; 13 and 14 kHz for systems limited to 15 kHz (Metzler, pp. 38–40) |
| AES17 MD | 41, 7993 | 4:1 | −1.94, −13.98 | 4.69 | 41.02, 7992.92 | Rohde & Schwarz application note 1GA64, p. 18; the FADGI guideline, p. 21 |
| AES17 DFD | 18 000, 20 000 | 1:1 | −6.02, −6.02 | 6.02 | 18 000.00, 20 000.24 | The FADGI guideline, p. 22; REW's RTA help, "Intermodulation distortion" (the first tone 18 kHz, products at 2, 16 and 22 kHz) |
| Borberly | 9000, 19 030, 20 000 | 1:1:1 | −9.54 each | 7.78 | 9000.00, 19 029.79, 20 000.24 | REW's signal generator help, "Triple Tone" |
| Cordell | 9000, 10 050, 20 000 | 1:1:1 | −9.54 each | 7.78 | 9000.00, 10 050.29, 20 000.24 | REW's signal generator help, "Triple Tone" |
| Klingelnberg | 10 504, 19 027, 19 997 | 1:1:1 | −9.54 each | 7.78 | 10 503.66, 19 026.86, 19 997.31 | REW's signal generator help, "Triple Tone" |

TDFD is not among them: REW names it, with its Phono and Bass forms, but neither help page gives its tones, and IEC
60268-3, clause 15.12.10 ("Total difference frequency distortion"), was not read. The Sweeps page's stimuli use the same
pairs (`sweep_twin_tones` in `gateway/src/sweep_calc.cpp`). Figure 377 shows the eight signals.

The multitone source places each tone on the nearest bin of its period of $N$ frames
(`gen_add_multitone` in `engine/src/generator.cpp`), so that the table repeats seamlessly:

$$
f_\mathrm{played} = \mathrm{round}\!\left(\frac{f N}{f_s}\right) \frac{f_s}{N} .
\tag{487}
$$

At $f_s = 48$ kHz and $N = 65\,536$ the bins are $48\,000/65\,536 = 0.732\,421\,875$ Hz apart. Klingelnberg's first
tone, 10 504 Hz, gives $10\,504 \times 65\,536/48\,000 = 14\,341.46$, so bin 14 341 and
$14\,341 \times 0.732\,421\,875 = 10\,503.66$ Hz. No tone moves by more than 0.37 Hz at 48 kHz or at 44.1 kHz
(`scripts_archive/multitone_presets/preset_numbers.py`). The products move with the tones, and the main page measures
at the frequencies played, so the offsets leave the figures unchanged.

![Figure 377](figures/framework_multitone_presets_tones.png)

*Figure 377. The eight signals of Table 307: each tone at its frequency, the stem's height its level re the combined
peak (the levels in dB at the right); blue the 4:1 pairs, red the 1:1 pairs, green the three-tone signals.*

### 123.3 The level can be the peak of the sum, its rms, or the strongest tone's peak

With the tones' amplitudes $a_i$ in the ratios $r_i$ of Table 307 and a combined peak $A$,

$$
a_i = A\, \frac{r_i}{\sum_j r_j}, \qquad
\mathrm{rms} = \sqrt{\frac{1}{2} \sum_i a_i^2}, \qquad
\mathrm{crest\ factor} = 20 \log_{10} \frac{A}{\mathrm{rms}}\ \mathrm{dB} .
\tag{488}
$$

The sum reaches $A$ where every tone peaks at once, at frame 0 with zero phases, and never exceeds it. For a 4:1 pair,
$a = 0.8A$ and $0.2A$, that is $20 \log_{10} 0.8 = -1.94$ dB and $20 \log_{10} 0.2 = -13.98$ dB, and
$\mathrm{rms} = A \sqrt{(0.64 + 0.04)/2} = 0.5831\,A$, a crest factor of 4.69 dB. A 1:1 pair has $a = 0.5A$ each,
$\mathrm{rms} = 0.5A$ and 6.02 dB; three equal tones have $a = A/3$, $\mathrm{rms} = A/\sqrt{6} = 0.4082\,A$ and
7.78 dB. Less a sine's 3.01 dB, these are REW's clipping margins of 1.7, 3 and 4.8 dB. Three definitions of the level
field follow (Table 308).

*Table 308. Three definitions of the multitone's level, and the peak of the sum each gives when the field reads
0 dBFS.*

| The level field sets | The sum's peak at 0 dBFS | Same as |
|---|---|---|
| The sum's peak, $A$ | 0 dBFS for every signal, never more | The Sweeps page's twin tones |
| The sum's rms, read as a sine of that peak level | +1.68 dBFS for 4:1, +3.01 for 1:1, +4.77 for three tones: clipped | REW's generator |
| The strongest tone's peak | +1.94 dBFS for 4:1, +6.02 for 1:1, +9.54 for three tones: clipped | Today's "Peak level of each tone", for equal tones |

The first cannot clip at 0 dBFS or below and matches the Sweeps page; the second gives REW's numbers, but its safe
setting differs from signal to signal; the third keeps the field's present meaning for equal tones. A custom signal
can keep one level for all its tones, as now; offer REW's 1:1 or 4:1 ratio for two tones; or take a level for each
tone.

### 123.4 A Signal list in both multitone dialogs

The Generator page's source dialog and the main page's both gain a Signal list in the multitone's fields: Custom, then
the two-tone signals (SMPTE, DIN, CCIF, AES17 MD, AES17 DFD) and the three-tone signals (Borberly, Cordell,
Klingelnberg) of Table 307 (Figure 378). Picking one fills Tones (Hz) and each tone's level from Table 307 and the
level's definition; typing other tones returns the list to Custom. The signal's name is kept with the source, so that
the row reads "Multitone, CCIF" and a preset file keeps it. Both dialogs send one level for every tone today and must
keep each tone's own level instead. The gateway and the engine already carry a level per tone: the gateway hands the
engine each tone's frequency and amplitude (`gateway/src/generator.cpp`), and a preset file's multitone holds
$[\mathrm{Hz}, \mathrm{dBFS}]$ pairs (`preset_file_format.md`, Section 7.4).

![Figure 378](figures/framework_multitone_presets_flow.png)

*Figure 378. The design: the Signal list fills the multitone's tones and their levels, the gateway hands each tone its
own level to the engine's periodic table, and the main page measures the result.*

### 123.5 The main page measures each signal as it stands

A two-tone signal gives the spectrum table's intermodulation rows (interfaces.md, Section 18), the method chosen from
the ratio of the tones' frequencies (`meas_intermod` in `gateway/src/measure.cpp`). Below 2, for CCIF and AES17 DFD,
the difference-frequency method gives DFD2 and DFD3 referred to the sum of the two tones' amplitudes; AES17's own form,
each product measured over 500 Hz and referred to the first tone, is not computed. Above 7, for SMPTE, DIN and AES17
MD, the modulation method gives the sidebands' root-sum-square over the upper tone. A three-tone signal gives the
multitone TD+N row, from the tones within the set range of the strongest (`meas_multitone_tdn`). TDFD is neither
generated nor computed.

### 123.6 The decisions

*Table 309. The decisions of the standard signals, each with its cases and what follows.*

| Decision | Cases | What follows |
|---|---|---|
| The level field | The sum's peak; the sum's rms; the strongest tone's peak | No clipping at 0 dBFS and the Sweeps page's meaning; REW's numbers; today's meaning |
| A custom signal's levels | One level for all; 1:1 or 4:1 for two tones; a level per tone | Today's behaviour; REW's custom pair; any ratio |
| CCIF at 13 and 14 kHz | Offered beside 19 and 20 kHz; not offered | For systems limited to 15 kHz; REW offers only one CCIF |
| TDFD | Left out until its tones are found; added when IEC 60268-3 is read | Nothing generated or computed for it meanwhile |
