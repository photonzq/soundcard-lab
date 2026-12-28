## 172. A background subtracted from the spectrum and the spectrogram: it removes steady lines and the mean floor, not the noise's scatter

The user proposed a button on the main page's spectrum and spectrogram that subtracts a background. The background is
measured on request by an average, of 1 s by default, and a gear button sets the average's type and length. With the
subtraction on, the plot's Bottom is to be set to the background's bottom level, since the subtraction can leave
artificially low values. This section says what a subtraction can and cannot do (172.1), what the page already holds
for it (172.2), the design proposed (172.3), and the cases and choices it leaves (172.4). Nothing is built.

### 172.1 A subtraction removes the background's mean, not its scatter

In each bin $k$ the spectrum estimates a power $P_k = S_k + B_k$: a signal $S_k$ and a background $B_k$ add as powers
when they are independent, as the converter's noise, a room's noise or mains hum are of the signal measured. With
$\hat P_k$ the live estimate and $\hat B_k$ the background's, the subtraction and its level are

$$
\hat S_k = \hat P_k - \hat B_k, \qquad L_k = 10\log_{10}\hat S_k \quad \text{where } \hat S_k > 0, \tag{568}
$$

with $L_k$ in dBFS when the powers are in full-scale units, and the floor where $\hat S_k$ is not positive (the
frames' $-300$ dBFS, which the plots draw at their bottom; Section 162 for the rows).

Each estimate scatters about its mean. A power estimate of noise averaged over an equivalent count $K$ of segments
has a standard deviation of its mean over $\sqrt{K}$ (interfaces.md, Section 11.2, the equivalent count, which counts
overlapping segments by their correlation; Sections 84.4 and 101.2). With $K$ the live spectrum's count and $K_b$ the
background's, and the two estimates independent, $\hat S_k$ scatters by $\sigma_k = \sqrt{P_k^2/K + B_k^2/K_b}$. In a
bin that holds the background alone, $S_k = 0$ and $P_k = B_k$, so

$$
\frac{\sigma_k}{B_k} = \sqrt{\frac{1}{K} + \frac{1}{K_b}}, \qquad
10\log_{10}\frac{\sigma_k}{B_k} = 5\log_{10}\!\left(\frac{1}{K} + \frac{1}{K_b}\right) \tag{569}
$$

There $\hat S_k$ scatters about zero: about half such bins are negative and go to the floor, and the positive ones
reach the level of Eq. (569) relative to the background, with smaller ones far below it. For the page's default
spectrum, 8192 points with 50 % overlap and the flat top HFT144D at 48 kHz, a segment comes every 85.3 ms, and 1 s of
background holds 11 segments, which overlap so little (correlation 0.0009) that $K_b = 11.0$. With the live spectrum
at its default, the latest segment ($K = 1$), Eq. (569) gives $5\log_{10}(1/1 + 1/11.0) = 5\log_{10}1.091 = +0.19$ dB:
the residue's peaks reach the background's own level. With 10 s on both sides, $K = K_b = 117$:
$5\log_{10}(2/117) = 5 \times (-1.767) = -8.8$ dB. Table 397 gives these levels for the default spectrum and
spectrogram (`scripts_archive/bg_subtract/residue_table.py`, from the engine's windows and the equivalent count).

*Table 397. The level of the residue's scatter relative to the background, Eq. (569), in a bin that holds the
background alone, for a live spectrum averaged linearly for the time in the first column and a background averaged
linearly for the time in the head, at 48 kHz. The spectrum: 8192 points, 50 % overlap, HFT144D (11.7 segments per
second, nearly independent: $K_b$ = 11.0, 117 and 703). The spectrogram: 2048 points, 75 % overlap, Hann (93.75
segments per second, overlap correlation 0.659: $K_b$ = 48.6, 487 and 2923); each of its rows is one segment.*

| Plot | Live average ($K$) | Background 1 s | Background 10 s | Background 60 s |
|---|---|---|---|---|
| Spectrum | Latest segment (1) | +0.2 dB | +0.0 dB | +0.0 dB |
| Spectrum | 1 s linear (11.0) | −3.7 dB | −5.0 dB | −5.2 dB |
| Spectrum | 10 s linear (117) | −5.0 dB | −8.8 dB | −10.0 dB |
| Spectrogram | A row (1) | +0.0 dB | +0.0 dB | +0.0 dB |

Three things follow.

- *The noise floor the eye sees does not fall with single segments.* With the live spectrum at its default and in
  every spectrogram row, bins of background alone scatter between the floor and about the background's own level;
  the subtraction turns the floor into a speckle rather than lowering it. Averaging the live spectrum for 1 s lowers
  the speckle's top by 4 to 5 dB, 10 s on both sides by about 9 dB. A signal below the background shows where it
  stands clear of this scatter, and only there.
- *Steady lines are removed far better.* Mains hum and its harmonics, a switching supply's spurs or a fixed
  interfering tone scatter little from segment to segment when they stand well above the noise, so they are removed
  down to their own drift. A line whose level moves by 0.1 dB between the background's measurement and now leaves
  $10^{0.1/10} - 1 = 0.023$ of its power, $10\log_{10}0.023 = -16.3$ dB relative to the line.
- *The artificially low values the user expects are the small positive residues.* Eq. (568) turns a residue a
  thousandth of the background into a level 30 dB below it, lower than anything the background allows to be
  resolved. A Bottom at the background's bottom level keeps them off the plot.

A level difference, $L_k - L_{b,k}$, the spectrum relative to the background, is another display: it is never
undefined and reads 0 dB where only the background is, but it is a ratio, not the signal's level. It is not proposed,
since the user asked for a subtraction.

### 172.2 The page already holds everything a subtraction needs

- *The spectrum.* A frame of kind 2 carries each channel's levels in dBFS as 32-bit floats, and the cross-spectrum as a
  last row (interfaces.md, Section 8, the frames' header and data). The page keeps the newest as `specFrame` (`app.js`),
  and `drawSpectrum` adds each channel's level offset and the density view's shift to the dBFS values; the octave bands
  (`spectrumBands`), the band power and the cursor's readout read the same frame. A subtracted copy of each frame, at
  most 65 537 bins for each of three rows, costs nothing beside the drawing, and every reader of `specFrame` would take
  it.
- *The spectrogram.* Its rows come as 16-bit codes of 0.01 dB (Section 162), kept in the ring `sg.rows`. In 2D they are
  painted a row at a time as they arrive (`sgPaintRow`); with WebGL the shader reads them from an R16I texture
  (`sgramgl.js`). The subtraction fits both: in 2D a row is painted from its subtracted levels, and the whole history
  is painted again once when the subtraction or the background changes; with WebGL the shader turns a code into power,
  subtracts the bin's background from a one-row texture and takes the level again, for each pixel it draws.
- *What stays the gateway's.* The Save CSV link (`/api/trace/spectrum.csv`) and the Measurements panel are computed by
  the gateway from its own copy, and the 3D waterfall window and the zoom window take the rows and the spectrum from
  the gateway too; none of them would see a subtraction made in the page.
- *The Bottom lists.* The spectrum's Bottom offers −200 to −60 dB in steps of 20 dB, −160 by default; the
  spectrogram's −200 to −80, −140 by default, each in the axis's unit.

### 172.3 The design proposed

- *Controls.* In each of the two headings, beside Bottom, a switch "Background" (a button pressed or not) that
  subtracts the background, and a gear button (the icon font's Settings glyph, U+E713, as the FRA page's gears) that
  opens a dialog "Background", not modal, as the pages' other dialogs: the average's type and its length in seconds
  (1 s by default), Measure, Clear, and a line in a room of its own that says what is held ("mean of 1.0 s, 11 frames,
  8192 points, HFT144D, 22:14:03") or what is happening ("measuring, 0.4 of 1.0 s").
- *Measuring.* Measure averages the frames, or the rows, that arrive in the next seconds of the set length. Turning
  the switch on without a background that matches the plot measures one first with the dialog's settings.
- *Matching.* A background belongs to the FFT length, the window and the bin width (the sample rate), and for the
  spectrogram to its channel. A change of any of them suspends the subtraction, with the switch released and the
  line saying why, until a background is measured again. The units, the calibration offsets and the density view are
  applied after the subtraction, which is done in full-scale power, so they need none. A change at the input, its
  gain or the microphone, is the user's to measure again.
- *Rows.* Every row of the spectrum, the cross-spectrum's included, is subtracted with its own background row; the
  spectrogram, with the background of the channel it shows.
- *Bottom.* Turning the subtraction on puts the background's bottom level into the Bottom list as an entry of its own,
  "Background, −127 dBFS" for example, and chooses it; turning it off chooses the entry chosen before. Bottom can be
  changed meanwhile as now.
- *Kept.* The background lives as long as the page; the type and the length are kept with the page's other settings.
- *Shown.* The cursor's readout gives the subtracted level, and the picture's bar of a plot (Section 170.7) names the
  subtraction: "Background subtracted: mean of 1.0 s, 22:14:03".
- *Unchanged.* Save CSV, the Measurements panel, the 3D waterfall window and the zoom window keep the raw levels in
  this design (case W1 below).

![Figure 496](figures/framework_bg_subtract.png)

*Figure 496. A background subtracted from the main page's spectrum and spectrogram, as proposed (cases M1, W1 and B2
of Table 398). The gateway's frames and rows go on as now. On a press, or when the switch is turned on without a
background, the page averages them for the set length into a background for each bin and row, held with the FFT
settings it was measured with. Each frame or row is then drawn with the background's power subtracted, the floor where
nothing positive is left, and the plot's Bottom at the background's bottom level. Save CSV, the Measurements panel
and the 3D and zoom windows keep the raw levels.*

### 172.4 The cases, and the choices they leave to the user

Table 398 sets the cases side by side, four groups of them: how the background is measured (M), which averages the
gear offers (T), where the subtraction applies (W), and what the background's bottom level is (B).

*Table 398. The cases of a background subtraction on the main page: what each does and what can happen with it.*

| Case | What it does | What can happen |
|---|---|---|
| M1. The page averages what arrives | After a press, the page averages the frames or rows it receives for the set length | The gateway sends a page the newest spectrum, so a slow page skips some frames: fewer frames, no bias. With the live spectrum averaged, the frames are averages themselves, and the background's count is at least that of the live average |
| M2. The engine averages | For the spectrum, the page sets the live average to linear for the set length, keeps the result and sets the user's average back; the spectrogram as M1 | Every segment counts, with the engine's own equivalent count; but the live spectrum shows the measurement meanwhile and the user's average starts again after it. Mean and peak hold only, the engine's averages |
| M3. The page takes the last seconds | The background from the rows, or frames, already received over the set length, at once | No waiting, and the spectrogram's history is there already; the spectrum would need a short store of recent frames. The last seconds must have been free of the signal |
| T1. Mean | The mean of the power in each bin | The background's expected level, which Eq. (569) assumes; the default |
| T2. Peak hold | The largest power in each bin | Bins of background alone fall to the floor nearly always, but a real signal is lowered by more than the background's mean |
| T3. Median | The middle power in each bin | Not moved by a click or a passing sound during the measurement; for single segments of noise it reads $\ln 2$, 1.6 dB, below the mean, which needs a correction that depends on the frames' own averaging |
| W1. The page's plots | The spectrum and the spectrogram as drawn, their cursors, the octave bands, the band power and the pictures | Simple, all in the page; Save CSV and Measurements keep the raw levels and would differ from the plot |
| W2. W1 and the page's CSV | As W1, and while the subtraction is on Save CSV is written by the page, with the raw, the background's and the subtracted levels | The file matches the plot; the page writes a second form of the CSV |
| W3. The gateway subtracts | The gateway holds the background and subtracts it before anything reads its spectrum: every page and window, the CSV, the measurements | One subtraction everywhere; the most work: the gateway, its interface and its checks |
| B1. The lowest bin | The lowest level of the background over the bins shown, 0 Hz left out | The bins near 0 Hz (the mean removal, the converter's high-pass) and above the converter's pass band are far below the rest, so Bottom can land tens of dB under the band's floor |
| B2. A low percentile | The level below which 5 % of the background's bins over the bins shown lie | Bottom at the floor of the band, not at its deepest notch; a few notches go below it |
| B3. Each bin's scatter | Bottom as B2, and a residue below its bin's scatter (Eq. (569)) drawn at the floor | Hides the speckle of Section 172.1 bin by bin; the floor then depends on both averages |

The choices: how the background is measured (M1 proposed); which averages the gear offers (T1, with T2 or T3 if
wanted); where the subtraction applies (W1 proposed); and the bottom level (B2 proposed, as the most literal reading of
the user's "the background's bottom level" that does not land in the converter's stop band).
