## 173. A constant level at the device: the automatic level's target in the page's units now, an output curve later

The user asked whether the FRA can measure at a constant output level at each point when an output calibration is
present, remembering that it holds either a constant dBFS level or the automatic level's. It cannot, and the reason
lies in three places: the output calibration is one factor per channel with no frequency curve, the stepped sine plays
one level for the whole run, and the automatic level holds a level that an input measures, set in dBFS of that input.
The user chose to build first the smallest change that makes the closed loop usable in physical units (design A: the
automatic level's target in the page's units) and to keep an open loop through an output curve (design C) for the
longer term. Section 173.1 sets out what the program does now and compares the ways of holding a level (Table 399),
Section 173.2 gives design A (Figure 497, Eq. 570) and its cases, Section 173.3 design C (Figure 498, Eq. 571) as a
plan for later, and Section 173.4 the user's choices.

### 173.1 Today the stimulus is one level for the run, and only the automatic level changes it point by point

- **The output calibration is one factor.** Each output's entry in the calibration file holds its factor
  $K_\mathrm{out}$ in volts per full-scale unit, found with a DMM at the calibration frequency $f_\mathrm{cal}$ (Eq. 77,
  1 kHz unless changed), and no curve (interfaces.md, Section 22.3); only inputs carry a curve, and Section 29.4's
  decision gives a loopback's curve to the input, with the output taken as flat to its datasheet.
- **The level field converts by one offset.** With the Units list on volts, the FRA's level field shows the sine's rms
  level in dBV or dBu at the connector of the first output ticked, $L = L_\mathrm{dBFS} + 20\log_{10}(K_\mathrm{out} /
  \sqrt{2}\ \mathrm{V})$ (Eq. 76; `levelFields` in `frontend/web/fra.js`). The same offset holds at every frequency,
  so a constant field is a constant dBFS, and a constant voltage at the connector only where the output is as flat as
  its factor assumes. An output's own roll-off (a coupling capacitor at low frequencies, the converter's filter near
  half the sample rate) and an amplifier after it are not corrected.
- **The engine plays one drive per run.** Without the automatic level the stepped sine computes one amplitude from the
  run's level and writes it into every column's drive (`engine/src/fra_run.cpp`, "the drive of a run without the
  automatic level").
- **The automatic level holds an input.** With it on (Section 143.8), each point is measured and measured again at the
  drive of Eq. 523 until the input held lies within the band about the target: on the FRA and Sweeps pages the response
  input or the reference input, on the Impedance page $U_2$, $U_1$ or the current. Its target is in dBFS of that
  input, $-1$ dBFS by default, with a band of $\pm 2$ dB and at most 4 measurements a point (Section 143.7).

Holding the reference input, wired to the device's input in a two-channel run, is therefore the one way today to keep
the level at the device constant point by point: it is measured, so the output's roll-off, an amplifier and the cable
are all taken into account, but only within the band, and its target must be worked out in dBFS of that input by hand.
Table 399 compares it with the other ways, those built and those proposed.

*Table 399. The ways to keep a level at the device, as built (the first three) and as proposed (A and C): where the
level is constant, what it needs and what it costs.*

| Way | Where the level is constant | What it needs | Each point's drive | State |
|---|---|---|---|---|
| One stimulus level, in dBFS or through the output's factor in dBV or dBu | At the output's connector where the output is flat; its roll-off and an amplifier after it not corrected | Nothing; with volts, the output's factor | One drive for the run | Built |
| The automatic level, the response input held | At the device's output, as the response input reads it | The response input | Measured, within the band, 1 to 4 tries | Built (Section 143.8) |
| The automatic level, the reference input held | At the device's input, the reference input wired there | Two inputs and a cable to the device's input | Measured, within the band, 1 to 4 tries | Built; the target in dBFS of that input |
| A: the same, the target in the page's units | As above, the target in dBV, dBu or dB SPL | As above, and the held input's factor $K$ or $L_\mathrm{FS}$ | As above | Being built |
| C: an output curve, open loop | At the output's connector, its response corrected | An output curve, and a drive per point in the engine | Computed, one try | For later |

### 173.2 Design A gives the automatic level's target in the page's units, through the factor of the input held

The automatic level's popup shows its Target field in the units of the page's Units list, as the level field does,
through the calibration of the input held: on the FRA page the response input's channel when the response is held, the
reference input's when the reference is held. Nothing changes in what is sent: the field keeps its value in dBFS, the
start message carries `target_dbfs` as before, and the gateway, the engine, the kept form and the presets are untouched.
The page converts, as for the level field, with the offset $\Delta_c$ of the input held, channel $c$:

$$
L_\mathrm{t,dBFS} = L_\mathrm{t} - \Delta_c , \tag{570}
$$

where $L_\mathrm{t}$ is the target as shown and $\Delta_c$ is the offset of Eq. 76 for dBV,
$20\log_{10}(K_c/\sqrt{2}\ \mathrm{V})$, the same plus 2.2185 dB for dBu, and $L_{\mathrm{FS},c}$ of Eq. 79 for dB
SPL; for full scale, or for an input with no factor, $\Delta_c = 0$ and the field stays in dBFS. The target is the
peak level of the fundamental in dBFS, which Eq. 76 relates to the sine's rms level, so a target in dBV is the rms
voltage of the fundamental at the input. With the factor of Eq. 76's own example, $K_c = 1$ V/FS,
$\Delta_c = 20\log_{10}(1/\sqrt{2}) = -3.0103$ dB, and a target of $-10$ dBV is held at

$$
L_\mathrm{t,dBFS} = -10 - (-3.0103) = -6.99\ \mathrm{dBFS} .
$$

The field's top of 0 dBFS then reads $-3.01$ dBV, so that a target of 0 dBV, which would be $+3.01$ dBFS, cannot be
entered on that input: the field's limits move with its offset as the level field's do.

The rules are the level field's (interfaces.md, Section 22.6; Section 124; `syncLevelFields` in
`frontend/web/fra.js`):

- the field keeps its value in dBFS, and a change of the units, of the input held, of that input's channel or of the
  calibration re-expresses it without changing what is held;
- its label names the unit, "Target (dBV)", and its information tip says that the level is the fundamental's rms
  through the input's calibration;
- its limits, $-200$ to 0 dBFS, move with the offset, rounded outwards to the 0.01 dB shown, and its step becomes "any"
  in other units;
- a positive entry is taken as its negative only while the field's top is at or under 0 (Section 124,
  `data-negative-level`), so that a target above 0 dBV on an input whose full scale lies above it is kept as typed;
- a target re-expressed and not edited is sent as it was set in dBFS, not as the rounded value shown.

Figure 497 shows the path: the target in the page's units, the factor from the calibration in force, the target in
dBFS, and the engine's loop, which is that of Section 143.8, holding the input point by point.

![Figure 497](figures/framework_auto_level_units.png)

*Figure 497. Design A: the automatic level's target entered in the page's units, turned into dBFS by the factor of the
input held (Eq. 570), and held by the engine's loop as before. Drawing:
`scripts_archive/auto_level_units/fig_auto_level_units.py`.*

Three cases remain for the user before the rest of design A is built:

- *A1, the popup's other level fields.* (a) Only the target in the page's units; the stimulus ceiling, the other
  input's ceiling and the start level stay in dBFS, since the two ceilings guard full scale and the start only seeds
  the first point. (b) The start level in the output's units too, as the level field, since it is a stimulus level to
  be compared with that field; the two ceilings in dBFS. (c) All four in the page's units: the stimulus ceiling and the
  start by the output's factor, the other input's ceiling by that input's. In (b) and (c) the popup shows two or three
  units at once, each named in its label.
- *A2, the Sweeps page.* It has the Units list and the same popup, holding its response or reference input, so the
  same conversion applies at a line's cost; or it waits.
- *A3, the Impedance page.* It has no Units list, so its target stays in dBFS. Held as a current, a target in amperes
  would need $R$ and the factors of $U_1$ and $U_2$; that is the Impedance page's own case, for later.

### 173.3 Design C would set each point's drive from an output curve, open loop, as good as that curve

An output's curve $C_\mathrm{out}(f)$, its gain against frequency normalised at $f_\mathrm{cal}$ as an input's curve is
(Eq. 80), would let the gateway set each point's drive so that the level at the output's connector is constant: the
stimulus level of the run, in dBFS by Eq. 76 at $f_\mathrm{cal}$, less the output's gain at the point, under the
stimulus ceiling $L_\mathrm{max}$,

$$
L_k = \min\!\left(L_\mathrm{s,dBFS} - 20\log_{10}\lvert C_{\mathrm{out},n}(f_k)\rvert ,\ L_\mathrm{max}\right) , \qquad
C_{\mathrm{out},n}(f) = \frac{C_\mathrm{out}(f)}{\lvert C_\mathrm{out}(f_\mathrm{cal})\rvert} . \tag{571}
$$

A point at which the output lies 1 dB below its level at $f_\mathrm{cal}$ is then played 1 dB higher, and a point the
ceiling stops is kept there and marked, as the automatic level marks it (mark 1). Figure 498 shows the path.

![Figure 498](figures/framework_output_curve_open_loop.png)

*Figure 498. Design C, for later: an output curve, the drive of each point computed from it (Eq. 571), and the engine
playing a given drive at each point, one try each. Drawing:
`scripts_archive/auto_level_units/fig_output_curve.py`.*

What it would take, and what stays open:

- **Where the curve comes from.** (i) DMM readings at several frequencies, each giving the factor of Eq. 77 at its
  frequency, as good as the DMM's flatness over frequency, which its specification states. (ii) A
  loopback through an input whose response is known otherwise, which runs against Section 29.4's decision to give a
  loopback's curve to the input: a calibration would have to say to which side each loopback belongs. (iii) A CSV, an
  amplifier's response measured elsewhere, read as an input's curve is. (iv) A two-channel run with the automatic level
  holding the reference input on the output, whose drives (row 11 of the stepped table) are the inverse of the output's
  gain at the run's points, within the band.
- **The engine's piece.** A run that takes a drive for each point and plays it once, posting one point at a time as the
  automatic level does: the stepping exists (Section 143.8), and the drive row and its marks are written already. The
  same piece would let a later run reuse the drives that a run with the automatic level found, which serves (iv) and,
  for a fixture used again, saves the second input.
- **The calibration file.** Outputs would gain a `curve` like the inputs' (`points`, `range_rule`), a new version of the
  format in `calibration_file_format.md`, and the Calibration page a procedure for each source above.
- **What it cannot do.** It is open loop: it holds the level at the output's connector as the curve says, not at the
  device's input. The output's source impedance against the device's input impedance, a cable, and an amplifier whose
  gain depends on its load stay uncorrected; only the closed loop of design A sees them. The impulse method plays one
  sweep at one level, and a sweep whose amplitude follows the curve would be a design of its own.
- **With the automatic level.** The drives of Eq. 571 could seed each point's first measurement in place of the drive
  carried from the point before, so that a closed-loop run needs fewer tries.

### 173.4 The user's choices

- **Design A is built first**: the automatic level's target in the page's units through the factor of the input held,
  on the FRA page; cases A1 to A3 above are the user's.
- **Design C is kept for the longer term**, as Section 173.3 sets it out; nothing of it is built yet.
