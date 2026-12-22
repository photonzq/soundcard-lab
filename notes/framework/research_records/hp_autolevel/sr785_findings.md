# The SR785's swept-sine Source Auto Level, as its manual documents it

Findings from the Stanford Research Systems SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference,
Revision 1.6 (September 2023), https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf (548 pages; a copy in the
git-ignored `local/` beside this file). The pages were rendered at 160 dpi and read; citations give the printed page and
the 0-based PDF page index, as "4-83/p278". Pages 2-54/p133 and 4-84/p279 were rendered again and read for the record.

## The feature and where it lives

- It is "Source Auto Level", the key <Auto Level Ref> of the Swept Sine Source Menu ([Source] in the Swept Sine
  measurement group), 4-83/p278 to 4-86/p281; the menu index at 4-3/p198.
- The concept: "Source Auto Level and Ramping", chapter 2, 2-53/p132 to 2-54/p133 (contents 2-2/p81).
- The tutorial: the Swept Sine Measurement example, step 11, 1-45/p60 to 1-46/p61.
- The specifications list the swept sine's automatic functions as source level, input range and frequency resolution,
  with 145 dB dynamic range (xiv/p15).
- The remote commands: 5-58/p457 and 5-59/p458 (index 5-5/p404, 5-18/p417).

## The parameters

| Label | Command | Meaning | Unit and range | Pages |
|---|---|---|---|---|
| Auto Level Reference | SSAL i | Off (0), Channel 1 (1), Channel 2 (2): the input held at the Ideal Reference; Off gives a constant amplitude | enumeration | 4-83/p278, 5-58/p457 |
| Amplitude | SSAM x | The fixed sine amplitude, set only while Auto Level is Off; may be changed during a sweep | 0 to 5000 mV (mV, V, dBVpk) | 4-83/p278, 4-84/p279, 5-58/p457 |
| Ideal Reference | SSRF x | The level the source keeps at the reference channel within the Reference Limits; set only while Auto Level is Ch1 or Ch2; may be changed during a sweep | 0 to 5000 mV (mV, V, dBVpk) | 4-84/p279, 5-58/p457 |
| Reference Upper Limit | SSUL x | The tolerance above the Ideal Reference | +0.1 to +30.0 dB | 4-85/p280, 5-58/p457 |
| Reference Lower Limit | SSLL x | The tolerance below the Ideal Reference | −0.1 to −30.0 dB | 4-85/p280, 5-59/p458 |
| Maximum Source Level | SMAX x | The largest amplitude the source may take, set by the source's own limit or the device's input limit; set only while Auto Level is on | 0 to 5000 mV (mV, V, dBVpk) | 4-85/p280, 4-86/p281, 5-59/p458 |
| Source Ramping | SRMP i | Off: level changes instant; On: at the Ramp Rate | Off, On | 4-84/p279, 5-58/p457 |
| Source Ramp Rate | SRAT x | The rate of amplitude change while ramping | 0.001 to 500 V/s | 4-84/p279, 4-85/p280, 5-58/p457 |
| Offset | SOFF x | The source's DC offset; offset plus amplitude (or plus Max Source with Auto Level) at most 5 V | −5 to +5 V | 4-86/p281, 5-59/p458 |

- The levels are peak values by inference: the commands take dBVpk, and the source's specification is in Vpk; the menu
  entries do not say "peak".
- The source resolves 0.1 mVpk from 0.1 mVpk to 5 Vpk (xiii/p14); hence the remark on 4-84 that a very small required
  amplitude may leave the reference channel outside the tolerance.
- No defaults table. The menu's screenshot (4-83/p278) shows Channel 1, Ideal Reference 100.0 mV, Ramping Off, 1 V/s,
  limits ±3.0 dB, Max Source 1000.0 mV, Offset 0; the tutorial from Preset (1-41/p56) sets only Ch2 and 10 mV and then
  describes a 3 dB tolerance and a 1 V maximum (1-46/p61), so after Preset the limits are ±3 dB and the maximum 1 V,
  and Auto Level is Off (1-43/p58), by inference.
- With Auto Level on the menu shows Ideal Reference where Amplitude was (4-83/p278 screenshot): the key is replaced,
  not greyed.

## The algorithm as described

- **Each point** (2-50/p129, 2-51/p130; 4-119/p314 to 4-121/p316): the source steps to the frequency, waits the settle
  (the longer of Settle Time, 7.8125 ms to 1 ks, and Settle Cycles, 1 to 32767), then each input is multiplied by
  $\sin\omega t$ and $\cos\omega t$ and averaged over a whole number of cycles (the longer of Integration Time, 15.625 ms
  to 1 ks, and Integration Cycles, 1 to 32767).
- **The rule** (2-53/p132, 2-54/p133, 4-84/p279, 4-85/p280): the source amplitude is adjusted so that the reference
  channel stays at the Ideal Reference; it is changed only when the reference channel reads above Ideal + Upper Limit
  or below Ideal + Lower Limit; inside that window it is left alone. The tutorial describes the level changing at each
  point (1-45/p60). Where the reference input must stay below a limit, Ideal Reference plus Upper Limit must not exceed
  it (2-54/p133, 4-85/p280).
- **Out of reach** (4-84/p279, 4-86/p281; 1-46/p61): the source is held at Max Source and the reference channel falls
  below the Ideal Reference; the point is measured and shown as usual (in the tutorial's notch the source reaches 1 V
  and Ch2 falls to −60 dBV, the response still correct). No message, flag or status bit was found (the status words,
  5-127/p526 and 5-128/p527, have none).
- **Not said:** how the new amplitude is computed (a jump to the Ideal Reference or steps), how many corrections per
  point, whether an out-of-tolerance reading is measured again or the correction carried to the next point, and the
  first point's amplitude.
- **Ramping** (4-84/p279, 4-85/p280, 2-54/p133): with Ramping On every level change runs at the Ramp Rate and the settle
  starts once the level is reached, so that fast changes do not disturb the device; the source is off before a sweep,
  at the end of a single sweep and while paused, ramping off and back on for the first point; slow rates lengthen the
  sweep; the sweep status shows "Ramping" (3-20/p177).
- **Input autorange** (4-83/p278; 2-49/p128; 2-52/p131, 2-53/p132; 3-34/p191, 3-35/p192; 4-90/p285, 4-91/p286;
  5-60/p459, 5-61/p460): turning Auto Level on turns autorange on for both inputs, since the other channel must follow
  each source change. In swept sine autorange tracks at each point, holding the signal within −6 dB of full scale where
  it can and ranging up on an overload; ranges run −50 to +34 dBVpk in 2 dB steps; an under-range is seen only after the
  integration, an overload at once; changes under 6 dB between points add little time. Autorange reacts to all the
  input, DC included unless AC coupled.
- **Overloads** (3-18/p175; 5-128/p527; 4-119/p314; 4-88/p283): an overload bar and alarm, status bits; no overload
  reject in swept sine.
- **Auto Resolution** (4-119/p314 to 4-121/p316; 2-51/p130, 2-52/p131; 4-16/p211 to 4-18/p213; 5-32/p431, 5-33/p432):
  each new point is compared with the previous one on both channels; under the Faster Threshold (0.01 to 3 dB) the step
  grows to the Maximum Step Size, over the Slower Threshold (0.05 to 6 dB) the sweep goes back point by point; skipped
  points are interpolated and marked "?". The manual does not say how this meets Auto Level's changes of the source.

## What the result holds

- No source-level trace: the swept-sine measurements are the two spectra, their normalized variances, the cross
  spectrum, the frequency response and user functions (4-34/p229; 2-49/p128, 2-50/p129; 5-38/p437). The level used
  shows only as Ch1's spectrum when Ch1 monitors the source (1-46/p61). No query of the amplitude used (SSAM? only with
  Auto Level off).
- The frequency response is unaffected, being Ch2/Ch1; with Auto Level the measurement must be a frequency response,
  since the single-channel measurements are not normalized (2-54/p133; 4-83/p278). The cross spectrum scales with the
  square of the source amplitude and is changed too (by inference).

## Purpose and uses

- Swept sine already reaches more dynamic range than an FFT chirp; adjusting the source adds to it: lower where the
  device has gain, avoiding overloads, higher where it attenuates, keeping the signal-to-noise ratio (2-47/p126).
- For responses with gain as well as loss, or tests needing a constant level at the device's input, inside it or at
  its output (2-53/p132, 4-83/p278, 1-45/p60); constant amplitude for flat or mostly attenuating responses.
- The worked example (2-53/p132): +30 dB of gain at one frequency and −80 dB at another, overload at 1 V: at a constant
  −30 dBV the output spans 0 to −110 dBV; with Auto Level at Ch2 (Ideal Reference 1 V, Max Source 1 V) it spans 0 to
  −80 dBV, the source at −30 dBV where the gain is and 1 V where the loss is. (The example's Ideal Reference equals the
  overload level, against its own rule of keeping Ideal plus Upper Limit below it.)
- The reference is usually Ch2, the device's output; Ch1 where the device is not driven straight from the source.

## Inconsistencies in the manual

Integration Cycles given as SSCY on 4-121/p316 but SICY on 5-73/p472; "SSUL or SSLL" for the upper limit on 4-85/p280;
points 10 to 2048 on 4-17/p212 but 10 to 2047 elsewhere; maximum step 2 to 256 on 4-17 but SSKP 2 to 200 on 5-33;
I1AR and I2AR name their modes differently; the integration minimum 15.6 ms on 2-51 and 15.625 ms on 4-120; SSCY and
SICY describe cycle counts as seconds; the units list of SSAM, SSRF and SMAX leaves the default unit unclear.

## Pages read

xiii/14, xiv/15; 1-41 to 1-46/56 to 61; 2-2/81; 2-47 to 2-54/126 to 133; 2-65/144; 3-3/160; 3-14/171; 3-18/175;
3-20/177; 3-34/191, 3-35/192; 4-3/198; 4-15 to 4-18/210 to 213; 4-34/229, 4-35/230; 4-67/262; 4-83 to 4-86/278 to 281;
4-88/283; 4-90/285, 4-91/286; 4-106/301; 4-119 to 4-121/314 to 316; 5-5/404; 5-18/417; 5-32/431, 5-33/432; 5-38/437;
5-58 to 5-61/457 to 460; 5-73/472; 5-127/526, 5-128/527.
