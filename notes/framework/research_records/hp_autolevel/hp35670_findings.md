# The 35670A's and 35665A's swept-sine autolevel, as their manuals document it

The 35670A calls the feature "autolevel" (softkey [AUTOLEVEL ON OFF]; command `SOURce:VOLTage[:LEVel]:AUTO`), with
Option 1D2, Swept Sine. At each frequency point it adjusts the source so that the amplitude at the source's frequency
on one chosen input stays inside a dB tolerance band around a target, under two ceilings: a maximum source level and a
maximum amplitude on the other input. Its command reference sends the reader to the built-in online help for the
details, and no printed copy of that help was found; the 35665A, its predecessor, has the same feature with the same
softkeys, and its printed help (the Operator's Reference) and Concepts Guide give most of the algorithm below. Each
claim names its instrument. The pages were rendered and read; citations give the printed page and the 0-based PDF
index in brackets. 65R 4-17 [70] and OG 16-12 [299] were rendered again and read for the record.

Sources (copies in the git-ignored `local/` beside this file, but for OG, which is in `notes/framework/sources/
hp_curvefit/`):

- **OG**: Agilent 35670A Operator's Guide, 35670-90053, October 2000 (`35670A_operator.pdf`).
- **CR**: GPIB Programming with the Agilent 35670A, the command reference (1991–2000),
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035670A%20GPIB%20Command%20Reference.pdf
- **QR**: 35670A GPIB Commands Quick Reference,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035670A%20Quick%20Reference.pdf
- **65C**: HP 35665A Concepts Guide, 35665-90028, September 1991 (firmware A.01.00), scanned,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035665A%20Concepts%20Guide.pdf
- **65R**: HP 35665A Operator's Reference, 35665-90050, September 1993 (firmware A.01.08), the printed help, scanned,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/HP%2035665A%20Operator%201993.pdf

## Name and menus

- 35670A, under [Source] in Swept Sine (CR B-6 [677], B-5 [676]): [RAMP RATE], [AUTOLEVEL ON OFF], [AUTOLEVEL SETUP] with
  [REF CHAN CH1 CH2 CH3 CH4], [REFERENCE LEVEL], [REFERENCE TOLERANCE], [MAX SRC LEVEL], [MAX INPUT LEVEL]; the
  amplitude itself is [Source] [LEVEL]. The 35665A has the same tree with [REF CHAN CH1 CH2] (65R 5-3 [384]; 65R 4-17
  [70]).
- Settle, integrate and fast average under [Avg]; auto resolution under [Freq] [RESOLUTN SETUP] [AUTO RES ON OFF]
  (OG 4-12, 4-13 [109–110]; CR B-8 [679]; 65R 5-5 [386]).
- The Operator's Guide names autolevel once, as a concept, on 16-12 [299] (its header misprints "35607A"); the command
  reference says to refer to the online help (CR 19-9 [540]).

## Parameters

| Softkey | Command | Meaning | Unit and range | 35670A preset | 35665A default |
|---|---|---|---|---|---|
| AUTOLEVEL ON OFF | `SOUR:VOLT[:LEV]:AUTO OFF\|ON` | Autolevel on; swept sine only | boolean | OFF (CR 19-9 [540]) | not stated |
| REF CHAN | `SOUR:VOLT[:LEV]:REF:CHAN INP1..INP4` | The input regulated | channel | INP2 (CR 19-13 [544]) | not stated |
| REFERENCE LEVEL | `SOUR:VOLT[:LEV]:REF` | The amplitude held on the reference channel | DBVRMS, VPK, DBVPK, V, DBV, EU, DBEU, VRMS; −69.276 to 31.66 as listed | +2.0 VPK (CR 19-12 [543]) | 1 Vpk, 486 µVpk to 31.6 Vpk (65R 4-221 [274]) |
| REFERENCE TOLERANCE | `SOUR:VOLT[:LEV]:REF:TOL` | A band in dB inside which no correction is made | 0.1 to 20 dB | 2.0 (CR 19-14 [545]) | 2 dB, 0.1 to 20 dB (65R 4-222 [275]) |
| MAX SRC LEVEL | `SOUR:VOLT:LIM[:AMPL]` | A ceiling on any source level autolevel sets | DBVRMS, VPK, DBVPK, V, DBV, VRMS; up to 13.9794 dBVpk, 5 Vpk | +2.0 VPK (CR 19-15 [546]) | 2 Vpk, 254 µVpk to 5 Vpk (65R 4-165 [218]) |
| MAX INPUT LEVEL | `SOUR:VOLT:LIM:INP` | A ceiling on the amplitude at the measurement frequency on the other input(s): autolevel lowers the source to keep below it | as REFERENCE LEVEL | +2.0 VPK (CR 19-16 [547]) | 2 Vpk (65R 4-163 [216]) |
| RAMP RATE | `SOUR:VOLT:SLEW` | How fast the source's amplitude may change | V/S, VPK/S, VRMS/S; 0 to 10000 | 0 VPK/S (CR 19-17 [548]) | 0 V/s: instant (65R 4-212 [265]) |
| LEVEL | `SOUR:VOLT[:LEV][:IMM][:AMPL]` | The source's amplitude, used as set while autolevel is off | 0 to 5 Vpk for most waveforms | 0 VPK (CR 19-10 [541]) | 0 to 5 Vpk in 200 µVpk steps (65R 4-150 [203]) |

The ranges recur in QR p. 14 [13], CR A-15 [666] and CR B-6 [677]. Conversions:
$486\ \mu\mathrm{V_{pk}}/\sqrt{2} = 343.6\ \mu\mathrm{V_{rms}}$, $20\log_{10}(343.6\times10^{-6}) = -69.28$ dBVrms, the
lower limit of the reference and input levels; $31.66\ \mathrm{V_{pk}} = 22.39\ \mathrm{V_{rms}} = +27$ dBVrms, the top
input range (OG I-8 [27]); $20\log_{10} 5 = 13.979$ dBVpk, so the source ceiling is 5 Vpk. No minimum source level,
step of correction, number of tries or limit of iterations is documented.

## The algorithm, as far as described

1. **What is measured**: the amplitude at the measurement frequency, the narrow band of the swept sine's tracking
   filter (an FFT at the source frequency integrated over whole cycles, bandwidth 1/integrate time), not a broadband
   rms (65R 4-17 [70]; 65C 9-3 [102], 9-5 [104]; 65R 4-145 [198]).
2. **When the source changes**: at each point the analyzer adjusts the source amplitude until the reference channel is
   inside the tolerance band around the reference level (65R 4-17 [70]; CR 19-13, 19-14); the tolerance is how much the
   reference amplitude may change before the source is adjusted (65R 4-222; CR 19-14), a dead band. Not said: whether
   the band is ± the tolerance or its whole width, how many adjust-and-measure cycles a point may take, the correction
   law. 65C 9-3 [102] speaks of the "non-reference input" brought into tolerance, by the sense of the response's ratio
   (channel 2 the non-reference of CH2/CH1).
3. **Limits**: the source never goes above MAX SRC LEVEL (65R 4-165; CR 19-15), and is lowered to keep the other channel
   under MAX INPUT LEVEL (65R 4-163; CR 19-16).
4. **Out of reach**: no message, status bit or flag is documented (CR's error appendix and status registers: the
   operation bits cover settling, ranging and measuring, CR 1-23 [40]; the questionable-voltage bits are overloads and
   half range, CR 1-19 [36]). The sweep goes on at the limited level; the help's only advice is to look at CH1's linear
   spectrum, which then looks flattened (65R 4-165 [218]).
5. **Ramping**: the source ramps at RAMP RATE when a sweep starts, stops, pauses or continues; on the 35665A also when
   the user changes the level during a sweep and when autolevel changes it (65R 4-212; 65C 9-3). It ramps on at the
   right frequency and off at the stop; a change of mode shuts it off at once. The 35670A's command entry names only
   start and stop (CR 19-17), and its preset 0 makes level changes instant unless a rate is set.
6. **Input autorange**: in swept sine the analyzer ranges up and down at every point, up in 2 dB steps on an overload
   and down below half range; the up-only setting is ignored (CR 18-79 [516], 18-81 [518]; 65R 4-46 [99]; 65C 9-2
   [101]), HP's source of up to 120 dB dynamic range (65R 4-282 [335]). The 35670A has 40 ranges from −51 to +27 dBVrms
   with about 2 dB of headroom each (OG I-8 [27], I-10 [29]); an overload is reported only when it cannot range higher
   or the range is fixed (OG I-9 [28]); no overload reject in swept sine (OG I-16 [35]). Not said: in which order
   autorange and autolevel act within a point.
7. **Settle, integrate, resolution**: settle is the wait after a change of frequency, 0 s or cycles upward, preset 5
   cycles (CR 18-66 [503]; 65C 6-13 [80]); whether it is applied again after a change of level is not said. Integrate
   250 µs to 32768 s or 1 to 234 cycles, preset 5 cycles, at least one cycle (CR 18-61 [498]), at most 3200 / the
   equivalent span (65R 4-145). Auto resolution compares the response with the previous point (max change 0.00391 to
   100 %, preset 2 %; minimum resolution preset 401 points per sweep; past √2 times the max change it steps back and
   measures again; CR 18-34, 18-36, 18-37 [471, 473, 474]; 65R 4-16 [69]); working on the ratio, it should not see
   autolevel's changes (by inference). With fast average on the display updates after the sweep, off at each point
   (CR 18-7 [444]).

## What the result holds

The response is CH2's linear spectrum over CH1's (65C 9-7 [106]): a ratio, in which the source level cancels to first
order, but for the device's own nonlinearity. No source-level trace is kept or shown; the swept-sine data are linear
spectrum, time (the last point), frequency response, cross spectrum, normalized variance, math, data and waterfall
registers and capture (OG I-4, I-5 [23–24]; 65R 4-282). The drive against frequency shows only as the swept linear
spectrum of the channel that monitors the source, normally CH1 (65R 4-165). Each point keeps its latest measurement
(65R 4-279 [332]).

## Purpose and uses

OG 16-12 [299]: a broadband stimulus strong enough for a good signal-to-noise ratio in one part of the band can
overdrive another part, causing distortion and possibly making the device inoperable; a sine sets the level frequency
by frequency; autolevel holds a constant level on one input, typically the one on the device's output, so that the
output is held constant rather than the input, which lowers the distortion while keeping the signal-to-noise ratio.
OG 16-13 [300] and 65C 9-2: sweeps at several fixed levels show how nonlinear the device is. MAX SRC LEVEL and MAX INPUT
LEVEL bound the drive, for instance near a resonance where holding the output constant would need too much input (an
interpretation; the manuals state only the limits).

## The 35665A

Swept Sine as Option 1D2 with the same autolevel: reference channel CH1 or CH2, reference level, tolerance, maximum
source, maximum input and ramp rate (65C 9-3, firmware A.01.00, 1991; 65R 4-17 onward, firmware A.01.08, 1993). Its
reference level defaults to 1 Vpk, the 35670A's preset to 2 Vpk.

## Not found

The 35670A's own online help (the 35665A's printed help stands in for it, an inference); the control law and step,
the iterations or time per point, whether the tolerance is ± or the whole width, whether the settle repeats after a
change of level, the order of autorange and autolevel within a point, and any warning or flag for a limited point;
whether the 35670A's ramp rate applies to autolevel's changes (the 35665A's help says so; the 35670A's command
reference names only start and stop).

## Pages read

OG I-4, I-5 [23–24]; I-8 to I-11 [27–30]; I-14 [33]; I-16 [35]; I-17 [36]; I-19 [38]; 4-11 to 4-13 [108–110]; 5-11,
5-12 [124–125]; 5-14, 5-15 [127–128]; 5-18, 5-19 [131–132]; 16-12, 16-13 [299–300]. CR 1-18, 1-19, 1-23 [35, 36, 40];
18-7 [444]; 18-34, 18-36, 18-37 [471, 473, 474]; 18-58 [495]; 18-61 to 18-63 [498–500]; 18-66 [503]; 18-79, 18-81
[516, 518]; 19-1, 19-5 [532, 536]; 19-9, 19-10 [540–541]; 19-12 to 19-17 [543–548]; A-15 [666]; B-5, B-6, B-8 [676,
677, 679]; index xi [790]. QR p. 14 [13]. 65C title and contents [0, 4, 6–9]; 4-4, 4-5 [55–56]; 6-13, 6-14 [80–81];
9-1 to 9-8 [100–107]. 65R title and contents [0, 4, 9]; 4-16 to 4-18 [69–71]; 4-46 [99]; 4-110 [163]; 4-145 [198];
4-150 [203]; 4-163 to 4-165 [216–218]; 4-212 [265]; 4-221, 4-222 [274–275]; 4-252 [305]; 4-279, 4-280, 4-282 [332, 333,
335]; 5-3, 5-5 [384, 386]; index i [398].
