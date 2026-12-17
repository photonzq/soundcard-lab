### 9.2 U2's type Custom: a real resistance entered for another interface's input

The three types of Input U2's type are the stated input resistances of the interface the plan was written for
(Section 5.2). Another interface's input has another resistance, and the stand-in for a skipped open (series mode) or
load (shunt mode) would then use a wrong value. The user asked for a type Custom that takes a real resistance, for
reference only, since the calibration measures the input better.

**What the page offers.** The list Input U2's type offers Custom after Mic, Line and Instrument. With Custom chosen, a
field beside the list takes U2's input resistance $R_\mathrm{in2}$ in ohms, followed by its unit (Figure 14). The list
then narrows to its word, so that the list, the field and the unit fill the row the list filled alone. The field's
line height and vertical padding are cut so that it is no taller than the list, and nothing below the row moves. The
field takes a number above 0; anything else, or an empty field, sends nothing and gets the gateway's value back.
Custom starts at the resistance of the type chosen before it, 60 kΩ after Line, as the user chose, and a value entered
stays for later choices of Custom. The phantom-power line stays hidden, as for Line and Instrument.

![Figure 14](figures/impedance_custom_type.png)

*Figure 14. The Fixture form with Input U2's type Mic (left) and Custom (right), rendered by headless Edge from the
page's markup and style sheets: with Custom the list narrows to its word and the resistance in Ω follows it in the same
row, and the rows below keep their places. Script: `scripts_archive/impedance_custom_type/render_type_row.py`.*

**What the value does.** It is real: the stand-in is $Y_\mathrm{in2} = 1/R_\mathrm{in2}$, as for the other types,
without the input's capacitance or the reactance of its ac-coupling capacitor (Section 5.2). It enters only where the
open (series mode) or the load (shunt mode) is not used (Table 3), and in the open's check of Section 5.7, which then
speaks of the resistance "entered for Custom". With every step skipped, the series mode gives

$$
Z = \left(\frac{1}{Z_\mathrm{raw}} - \frac{1}{R_\mathrm{in2}}\right)^{-1}, \qquad Z_\mathrm{raw} = Z_R\,\frac{H_m}{1 - H_m},
\tag{31}
$$

and the shunt mode $Z = (Z_R \parallel R_\mathrm{in2})(1 - H_m)/H_m$. For $Z_R = 100$ Ω and $H_m = 0.5$,
$Z_\mathrm{raw} = 100 \times 0.5/(1 - 0.5) = 100$ Ω. Line's 60 kΩ then gives
$Z = 1/(0.01 - 1.667 \times 10^{-5}) = 100.17$ Ω, and Custom at 12 kΩ gives
$Z = 1/(0.01 - 8.333 \times 10^{-5}) = 100.84$ Ω. A fractional error $\epsilon$ of the value entered changes $Z$ by
about $|Z|/R_\mathrm{in2}$ times $\epsilon$ (Eq. 24): for 12 kΩ wrong by 10 %, $100.84/12000 \times 0.1 = 0.084$ %. A
measured open (series) or load (shunt) finds $Y_\mathrm{in2}$ itself, as a complex admittance at each frequency with
the input's capacitance, and is the more precise. The Fixture tip says so.

**What the gateway keeps.** The setting `input_ohm` is written into the state and into a set's `cfg` once a value has
been entered. While the type is Custom, it is also written into each measurement's settings, the CSV header
("U2's type: custom 12 kΩ") and the trace's information. Presets save and load it. As the user chose, only the type
counts as a setting of the calibration (Section 5.7). A step measured with Custom at one value and used with another
is therefore not marked as measured with other settings, while one measured with Line and used with Custom is.

**What was checked.**

- **The gateway.** Part 5 of `gateway/checks/impedance_check.cpp` adds 13 checks.
  - The stand-in is the value entered for Custom, Line's 60 kΩ when none was entered, and unchanged for Line.
  - With every step skipped, Custom at 1 MΩ gives exactly Instrument's $Z$ in both modes (100.010001 Ω and
    99.990001 Ω for the case above).
  - Custom at 12 kΩ in the series mode gives Eq. (31) within $1.4 \times 10^{-16}$.
  - Through the page's messages: Custom first chosen after Instrument starts at 1 MΩ, 12 kΩ is taken, −5 Ω and 0 Ω are
    refused, and Custom chosen again after Mic keeps 12 kΩ.
- **The page.** `frontend/checks/impedance_page_check.js` adds 10 checks: the field appears with Custom and goes with
  Line, the messages sent, the state's value, a refused and an empty value, and the phantom-power line.
- **The build.** `build.ps1 -RunChecks` from an empty build folder compiled with 0 warnings. All check programs and
  page checks passed, among them `impedance_check` (2117 checks) and `preset_check` (90).
