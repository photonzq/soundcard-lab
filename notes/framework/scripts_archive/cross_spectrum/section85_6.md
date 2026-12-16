### 85.6 Case 3, as the user chose it: the peak keeps its sign, and Invert second reverses channel $b$

The user chose case 3 of Section 85.5: the correlation's peak finder takes the value of largest magnitude, and a tick
in the Cross-spectrum box takes the second input with the opposite sign. With both, a pair whose second input inverts
the common signal reads correctly in every form.

**The engine.** `welch_set_cross` (`engine/src/spectrum.cpp`) gains an argument `invert`. While it is set,
`process_segment` multiplies each segment's product $X_a^{*}X_b$ by $-1$ before averaging it, so the average holds
$\langle X_a^{*}(-X_b)\rangle$, the cross-spectrum of $a$ with $-b$. The cross row's two spectral forms and both
correlations follow from that average and so all see the inverted input in phase. Multiplying by $-1$ is exact in
floating point, and each step of the average, $\bar G \leftarrow \bar G + (G - \bar G)\,w$, is symmetric in sign, so
the inverted average is exactly the negative of the plain one. `live_spectrum_cross` passes the setting on, code 37
takes it as `iargs[3]` (not 0: inverted), and the spectrum result carries the new flag bit 10,
`RESF_CROSS_INVERTED`, while it applies. Setting the form Off drops it, and any change of the cross settings starts
the average again, as before.

**The gateway.** The spectrum settings keep `invert`, which the gateway sends as code 37's `iargs[3]` and which counts
as a change of the settings. The gateway's own spectrum, used when no engine results mapping is open, applies it in
the same way (`spectrum_set_invert`, `gateway/src/processing.cpp`). `meas_correlation_peak` (`gateway/src/measure.cpp`)
now takes the value of largest magnitude, fits the parabola of Section 51 to the values multiplied by that peak's
sign, and reports the height with the sign. The parabola's vertex $\delta$ is unchanged by the sign, since the
numerator and the denominator of its formula both change sign. The finder now finds no peak only in a row that is
zero throughout. The correlation readout gains `inverted`, true while the result carries bit 10, and the exported
spectrum and correlation traces carry the key `"second_input": "inverted"` while it is set.

**The main page.** The Cross-spectrum box gains the tick Invert second after Channels, shown while a form is chosen,
with its own information tip. The box's summary adds "second inverted" while it is ticked. The correlation's line
marks a negative peak "(inverted)" and reads "No peak: the correlation is zero" for a row of zeros. The Cross-spectrum
tip now names the tick and describes the peak as the value of largest magnitude.

In the terms of Table 192, the tick turns the inverted case's real part, which drew nothing, into the in-phase case's:
the check's $-\mathrm{Re}\,\hat G_{ab}$ for the inverted input read $+0.05$ dB relative to $G_{cc}$. The correlation's
peak moves from a noise value far from the true lag to the true lag with a positive height.

**What was checked.**

- **The engine.** Part 5 of `engine/diagnostics/spectrum_extras_checks.cpp` covers channel $b$ inverted, white noise
  37 frames late, with 11 new checks.
  - Without the tick, both correlations read $-1$ at lag 37: $-0.999998$ for the plain form and $-1.0005$ for the
    phase transform.
  - With the tick, both peak at lag 37 with height $+0.999998$ and $+1.0005$.
  - The cross-spectrum with the tick is exactly the negative of the plain one, with a largest $|G + G'|$ of 0.
  - Off drops the setting.
- **The live path.** `core_checks` adds 6 checks of the cross row. With the tick the result is flagged, the real part
  at 1 kHz is written as $-300$ dB, and the magnitude stays at $20\log_{10} 0.25 = -12.04$ dB.
- **The gateway.** `gateway/checks/main_check.cpp` adds the peak of a negative parabola at lags 37.3 and $-12.75$
  frames, found within $6 \times 10^{-7}$ frame with height $-0.8$. It also checks that a row of zeros gives no peak.
  That check replaces the old one of a row without a positive value, which now has a peak. Finally, the gateway's own
  spectrum with the tick starts its average again and gives exactly the negative cross-spectrum.
- **The reference data.** `main_gateway.json` was updated with the change: its six recorded code 37 commands gain
  `iargs[3]` $= 0$, and a new case with `"invert": true` expects `iargs[3]` $= 1$. All 988 checks of `main_check`
  pass.
- **The main page.** `page_logic_check.js` gains 8 checks, covering the tick's message and summary, a state from
  another page setting and clearing it, and a negative peak marked inverted. All page checks pass.

`build.ps1 -RunChecks` from an empty build folder compiled everything with 0 compiler warnings. All engine
diagnostics, gateway check programs and page checks it runs passed. `build.ps1` does not run
`spectrum_extras_checks`; it was run by hand and passed all 31 of its checks.
