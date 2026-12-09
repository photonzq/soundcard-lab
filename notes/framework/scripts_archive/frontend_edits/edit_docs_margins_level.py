"""Documentation of the loop margins, the group delay and distortion against level. framework_plan.md: the new Section
28 (Eqs. 67 to 74, Table 53, Figure 55), the rows of Table 29 that are built (smoothing, distortion against frequency
and against level, group delay, the margins, impedance and component values, the input filter), Figure 17's caption
and the status paragraphs of Section 20. interfaces.md: the new Section 21 and a pointer in Section 13.
frontend/README.md: the page's new controls and the three checks. scripts_archive/README.md: the rows of the new
scripts. scripts_archive/parity_data.py: this program's state of five features. Keeps CRLF. Run from the repository
root."""
import pathlib

ROOT = pathlib.Path(".")


def once(t, old, new):
    n = t.count(old)
    assert n == 1, f"expected one occurrence, found {n}: {old[:90]!r}"
    return t.replace(old, new)


def row(t, start, new):
    """Replace the whole table row that starts with `start`."""
    assert t.count(start) == 1, f"row {start[:60]!r} found {t.count(start)} times"
    a = t.index(start)
    b = t.index("\n", a)
    return t[:a] + new + t[b:]


SEC28 = r"""## 28. Loop margins, group delay and distortion against level

A measured response is often the open-loop response of a servo loop, and what matters about it then is how far the
loop is from oscillating: its gain and phase margins, which none of the 16 programs of Table 29 computes. The group
delay says how late each frequency arrives, which the phase shows only through its slope. Distortion against level
is the usual curve of an amplifier or a converter: THD+N falls while the level rises out of the noise and rises
again where the device distorts, and its minimum marks the level at which the device is best used. The first two are
calculations on a response that the frequency-response page already holds; the third steps the test tone through a
list of levels and measures each level as the main page measures a spectrum. This section derives the margins and
the delay with their errors on the page's points, describes the sweep and what its curve shows, and lists the checks
(Table 53). The messages and the page's controls are in the interface note, Section 21. Figure 55 comes from
`scripts_archive/fig_margins_level.py`.

### 28.1 The margins are read where the magnitude crosses 0 dB and where the phase reaches the unstable phase

A loop whose loop gain is $T(f)$, the factor by which a signal comes back after one turn with the loop's sign
inversion left outside $T$, oscillates where $T = -1$: where $|T| = 1$ and $\angle T = -180^\circ$. The phase margin
is how far the phase stays from $-180^\circ$ at the frequency $f_c$ where the magnitude is 1, and the gain margin how
far the magnitude stays below 1 at the frequency $f_{180}$ where the phase reaches $-180^\circ$:

$$
\mathrm{PM} = 180^\circ + \angle T(f_c), \qquad |T(f_c)| = 1, \tag{67}
$$

$$
\mathrm{GM} = -20 \log_{10} |T(f_{180})|, \qquad \angle T(f_{180}) = -180^\circ + k \cdot 360^\circ. \tag{68}
$$

A loop in use is usually measured closed, with a small source added in series with the loop at one point: the
response is the ratio of the signal that comes back to that point, $V_r$, over the signal that leaves it into the
loop, $V_s$. With $V_s = V_r + V_\mathrm{inj}$ and $V_r = -T V_s$,

$$
H = \frac{V_r}{V_s} = -T, \qquad \angle H = \angle T + 180^\circ, \tag{69}
$$

so the unstable phase of an injection ratio is $0^\circ$. The page's Loop margins list offers both cases: unstable at
$-180^\circ$ when the response is the loop gain, measured with the loop opened, and at $0^\circ$ when it is an
injection ratio. With two inputs the page measures the ratio directly, with the reference input on the side that goes
into the loop and the response input on the side that comes back, and the stimulus output as the injected source.

The page finds each crossing between two neighbouring points by linear interpolation against $\log f$: $f_c$ from the
magnitude in dB, $f_{180}$ from the phase, each step of the phase taken modulo $360^\circ$, so that a wrapped and an
unwrapped phase give the same crossings as long as the response moves by less than $180^\circ$ from one point to the
next. The other quantity is interpolated at the crossing, the least margin of each kind is written above the plots,
and every crossing is marked on them, as Figure 55 (a) marks them. The interpolation errs where the phase bends
against $\log f$. Between two points a factor $r$ apart, linear interpolation in $u = \ln f$ errs by at most
$(\ln r)^2/8$ times the largest $|d^2\varphi/du^2|$, and a pure delay $\tau$, with $\varphi = -360^\circ f \tau$, has
$d^2\varphi/du^2 = -360^\circ f \tau$, so

$$
|\delta\varphi| \leq \frac{(\ln r)^2}{8} \, 360^\circ f \tau. \tag{70}
$$

With 60 points from 100 Hz to 20 kHz, $\ln r = \ln 200 / 59 = 0.0898$, and a delay of 125 µs, the phase at 1 kHz errs
by at most $0.0898^2/8 \times 360^\circ \times 1000 \times 125 \times 10^{-6} = 0.045^\circ$. The same error shifts a
phase crossing at $f$ by $f (\ln r)^2/8$, 2.0 Hz at 2 kHz, and the gain margin there by
$20 \log_{10}(1 + 0.0898^2/8) = 0.0087$ dB. The page's default of 20 points from 100 Hz to 10 kHz has
$\ln r = \ln 100 / 19 = 0.242$ and errs by up to $0.33^\circ$ at 1 kHz for the same delay, so a loop measurement wants
more points near its crossings.

The group delay is the phase's slope,

$$
\tau_g = -\frac{1}{360^\circ} \frac{d\varphi}{df}, \tag{71}
$$

taken as the difference across each point's two neighbours, each step of the phase modulo $360^\circ$ as above. It is
exact for a phase linear in $f$, a pure delay, and for a first-order low-pass at 100 points a decade it errs by at most
$1.8 \times 10^{-4}$ of the delay (Table 53). The magnitude's smoothing selection smooths the delay too, as a
fractional-octave mean. The delay has its own plot below the phase, in ms or µs.

### 28.2 Distortion against level: the test tone stepped, each level measured as the main page measures a spectrum

The gateway runs the sweep. For each level from the start level to the stop level in the step given, it sets tone 0,
the main page's test tone, at that peak level on the outputs chosen (code 20, which ramps the amplitude), waits the
settling time from the capture index at which the command returned, takes the next block of the dwell's length from
the raw input, and measures the response channel as the main page measures a spectrum (`measure.spectrum`, interface
note, Section 18). The spectrum uses the engine's 7-term Blackman–Harris window, whose sidelobes lie below
$-180$ dB. THD+N is the power in the band outside the fundamental's main lobe over the fundamental's, and THD the
power of harmonics 2 to 10 over the fundamental's, in the main page's measurement band (20 Hz to 20 kHz by default).
The gain is the input's level minus the generator's. A level where the largest line in the band is not the tone, as
below the noise, is kept without values. The sweep stops after the first level where the input reaches 0.999 FS,
since beyond it the input's own clipping would be measured, and it puts the tone back as it was before the sweep,
unless Stop output ended it.

The gateway runs it, not the engine's stepped sine, for two reasons. The engine's stepped sine plays every step at one
amplitude (its step schedule holds frequencies only, `engine/src/generator.h`) and measures the harmonics but not the
noise; a level sweep there needs an amplitude per step in the generator and THD+N in `engine/src/fra_run.cpp`. The
gateway already has the tone and the measurement, needs no new engine code, and its THD+N is the main page's by
construction. Its timing is coarser: the settling time must cover the loop through the interface, 132 to 167 ms as
measured on this computer (Section 24.1), which the default of 300 ms does. With the default dwell of 500 ms at
48 kHz the bins are 2 Hz apart; the live check took 0.83 s per level (Table 53), so the default 31 levels from
$-60$ to 0 dBFS take about 26 s.

What the curve shows follows from a device $y = g x - c x^3$ driven at a peak amplitude $A$. With
$x^3 = A^3 (3 \sin \omega t - \sin 3 \omega t)/4$, the output's fundamental is $gA - 3cA^3/4$ and its third harmonic
$cA^3/4$, so

$$
\mathrm{THD} = \frac{c A^2 / 4}{g - 3 c A^2 / 4}, \tag{72}
$$

which rises by 2 dB for every dB of level. White noise of variance $\sigma^2$ on the measured channel puts the power
$P_N$ into the band, and THD+N adds it to the harmonics' power $P_H$ over the fundamental's $P_1$:

$$
\mathrm{THD{+}N} = 10 \log_{10} \frac{P_H + P_N}{P_1}, \qquad
P_N = \sigma^2 \, \frac{f_\mathrm{hi} - f_\mathrm{lo}}{f_s / 2}. \tag{73}
$$

The noise's share falls by 1 dB for every dB of level, and the curve's minimum lies near where the two shares meet.
Figure 55 (b) shows the curve for $g = 1$, $c = 0.05$ and $\sigma = 3 \times 10^{-6}$ FS, each level measured by
`frontend/scm_client/levelsweep.py` itself on 0.5 s at 48 kHz. THD+N follows the noise's share up to $-40$ dBFS
($-68.27$ dB against $-68.24$ dB from Eq. 73) and Eq. (72) from $-20$ dBFS up ($-37.73$ dB at 0 dBFS, as the
equation gives), with its least value, $-82.2$ dB, at $-24$ dBFS.

THD read from a spectrum includes the noise inside the harmonics' lobes. With $n_h$ harmonics, lobes of $2h + 1$ bins
and $N_b$ bins in the band, its noise floor lies below that of THD+N by

$$
\Delta = 10 \log_{10} \frac{n_h (2h + 1)}{N_b} = 10 \log_{10} \frac{9 \times 15}{9991} = -18.7\ \mathrm{dB} \tag{74}
$$

for the window's $h = 7$ and 0.5 s at 48 kHz, where the band from 20 Hz to 20 kHz holds 9991 bins of 2 Hz. The
figure's points from $-80$ to $-40$ dBFS lie $18.9 \pm 0.13$ dB below THD+N. A THD read at a level where THD+N follows
the noise is therefore a reading of the noise, not of the device's harmonics; THD measures the device only near and
above the level where the two curves meet.

Through the computer's own loudspeaker and microphone (shared mode, raw), the live check swept from $-50$ to
$-10$ dBFS in 11 levels. The tone lay below the room's noise at $-50$ and $-46$ dBFS, and THD+N fell from $+1.3$ dB at
$-42$ dBFS to $-32.8$ dB at $-10$ dBFS, the noise-limited side of the curve; the test tone was off again at the end.

![Figure 55](figures/framework_margins_level.png)

*Figure 55. (a) Magnitude and phase of an integrator with a pure delay ($f_c = 1$ kHz, $\tau = 125$ µs) at the page
check's 60 points from 100 Hz to 20 kHz, with the phase margin at the 0 dB crossing (Eq. 67) and the gain margin where
the phase reaches $-180^\circ$ (Eq. 68). (b) THD+N and THD against the generator's level for $y = x - 0.05 x^3$ with
white noise of $3 \times 10^{-6}$ FS rms at its input, each level measured by `frontend/scm_client/levelsweep.py` on
0.5 s at 48 kHz, beside THD from Eq. (72) and the noise's share from Eq. (73). Drawing:
`scripts_archive/fig_margins_level.py`.*

*Table 53. The checks of the loop margins, the group delay and distortion against level.*

| Check | What it runs | Result |
|---|---|---|
| `frontend/checks/fra_math_check.js` (Node) | `web/fra_math.js` on an integrator with a delay of 125 µs ($f_c = 1$ kHz, 50 points a decade from 10 Hz to 40 kHz) | Phase margin $45^\circ$ exactly; gain margin 6.0202 dB at 1999.9 Hz against 6.0206 dB at 2 kHz, within Eq. (70); the five phase crossings below 40 kHz; the same margins from the wrapped phase and from $H = -T$ unstable at $0^\circ$; the group delay exact to $3 \times 10^{-17}$ s |
| | The same functions on a first-order low-pass and on an integrator with a resonance ($f_c = 100$ Hz, $f_n = 1$ kHz, damping 0.04) | The low-pass's delay within $1.8 \times 10^{-4}$ of $(2\pi f_p)^{-1}/(1 + (f/f_p)^2)$; three gain crossings within 0.004 Hz of the roots found by bisection and their phase margins within $0.015^\circ$, the least $-32.6^\circ$; one phase crossing at 1 kHz with a gain margin of $-1.94$ dB, an unstable loop |
| `frontend/checks/level_sweep_check.py` | `levelsweep.py` and the gateway's sweep through stand-ins for the engine and the input | One block: the fundamental within $6 \times 10^{-6}$ dB, THD $-60.004$ dB against $-60$ dB, THD+N within 0.005 dB of Eq. (73); a device $y = 0.5x - 0.2x^3$ at 10 levels: THD within 0.0011 dB of Eq. (72), the gain within $10^{-7}$ dB; the stop at the first clipped level; Cancel and Stop output; the tone set back; the refusals |
| `frontend/checks/fra_level_render_check.py` (Edge, engine and gateway; plays sound) | The page given the delayed integrator at 60 points from 100 Hz to 20 kHz, then a level sweep from $-50$ to $-10$ dBFS through the loudspeaker and the microphone | Phase margin $44.96^\circ$ and gain margin 6.013 dB at 1998 Hz, within Eq. (70); the group delay 125 µs; 11 levels in 9.1 s, the tone found at 9; the tone off again; no script errors |

**What is not built.** The page's CSV holds one row per frequency and leaves the margins out; they are on the page
only. The level sweep measures the raw input, not the filtered input of Section 27, at one frequency per sweep.
Minimum phase from the magnitude, the other part of the row "Windows, minimum phase, group delay" of Table 29, is still
to build.

"""

SEC21 = r"""## 21. Loop margins, group delay and distortion against level on the FRA page

The reasons and the derivations are in `framework_plan.md`, Section 28.

### 21.1 On a measured response

The page computes both from the response it shows, in `frontend/web/fra_math.js` (loaded before `fra.js`), with no
message to the gateway. The response must not move by $180^\circ$ or more between neighbouring points.

- **Loop margins**, a list in the Phase plot's head, kept across reloads: Off, Unstable at −180° (the response is the
  loop gain) or Unstable at 0° (the response is an injection ratio, minus the loop gain). From the first gain and phase
  rows (H1 with two inputs, or the single-channel response) the page finds every crossing of 0 dB and of the unstable
  phase (modulo $360^\circ$) between neighbouring points, by linear interpolation against $\log f$. It writes the least
  phase margin and the least gain margin with their frequencies in the result bar, with "the least of n gain and k phase
  crossings" when there are more, and draws dashed lines at 0 dB and at the unstable phase, dotted lines at each
  crossing, the phase margin on the phase plot and the gain margin on the magnitude plot.
- **Group delay**, a check box in the Phase plot's head, kept: a plot below the phase of
  $-(1/360^\circ)\, d\varphi/df$ for each estimator shown, by central differences with each phase step modulo
  $360^\circ$, smoothed with the magnitude's smoothing selection, in ms, or in µs when its largest value is below 1 ms.
  The cursor reads it.
- The CSV is unchanged.

### 21.2 Distortion against level

**Level sweep** in the Method list shows, in place of the frequency range and the stimulus peak: Frequency (Hz, 20 to
20 000), Start level and Stop level (dBFS peak, −120 to 0), Step (dB, 0.1 to 20), Settle (ms, 10 to 5000) and Dwell
(ms, 50 to 5000), with the stimulus outputs and the response input. The Inputs list and the filtered input are hidden:
the sweep measures one raw input. The plots are THD+N, THD and the 2nd and 3rd harmonics against the generator's level,
and the gain against it, with a ring round a level where the input clipped. Run and Cancel send

| Message | Fields |
|---|---|
| `fra` with `action` `level_start` | `outputs` (mask, bit $c$ = output $c + 1$), `response` (input from 0), `freq_hz`, `start_dbfs`, `stop_dbfs`, `step_db`, `settle_ms`, `dwell_ms` |
| `fra` with `action` `level_cancel` | none |

The gateway answers the sender with `fra_reply` (`action` `level_start` or `level_cancel`, `ok`, `message`, and for a
start `run` and `total`, the number of levels), and sends these to every page that shows the `fra` view, the newest of
each also to a page that starts to show it:

| Message | Fields |
|---|---|
| `fra_level_status` | `run`, `phase` (`measuring`, `complete`, `cancelled` or `failed`), `done`, `total`, `message` |
| `fra_level_result` | `run`, `freq_hz`, `response`, `outputs`, `band_hz` (low and high, Hz), `settle_ms`, `dwell_ms`, `sample_rate`, `phase`, `message`, and `points`, one record per level measured: `generator_dbfs`, `input_dbfs`, `gain_db`, `thdn_db`, `thdn_pct`, `thd_db`, `thd_pct`, `snr_db`, `hd_dbc` (the 2nd to the 5th harmonic, dBc) and `clipped`; the values are null where the tone was not found |

The gateway refuses a start without an engine or an input stream, while a sweep or an FRA run is going, with a
frequency outside the main page's measurement band (`measure.f_lo` to `measure.f_hi`, at most half the sample rate),
with a settling time or a dwell out of range, an input that does not exist, no output, or levels that
`levelsweep.levels` refuses (a start not below the stop, a step not above 0, a stop above 0 dBFS, more than 121
levels). Its `_level_sweep` sets tone 0 with code 20 for each level (`args`: the frequency, the peak amplitude
$10^{L/20}$ and phase 0; `iargs[0]`: the output mask). The block's first frame is the capture's write count when the
command returns plus the settling time in frames; once written, the block of the dwell's length is copied from the raw
input stream (`copy_range`) and measured by `levelsweep.measure_point`: the 7-term Blackman–Harris window, then
`measure.spectrum` with the main page's band and harmonics, and no point when the largest line lies more than two main
lobes from the tone. The sweep stops after a level whose block reaches 0.999 FS on the response input. At the end the
gateway sets tone 0 back as it was (code 20 with its settings, or code 21), except after Stop output, which ends the
sweep without playing anything, or when the engine went away. While it runs, an FRA `start` is refused, and a `tone`
message of the main page changes nothing (the tone's `message` says why). Save CSV in this mode writes
`generator_dbfs`, `input_dbfs`, `gain_db`, `thdn_db`, `thdn_pct`, `thd_db`, `thd_pct`, `snr_db`, `hd2_dbc` to
`hd5_dbc` and `clipped` (1 or 0), one row per level.

### 21.3 Checks

`node frontend/checks/fra_math_check.js` (the calculations of Section 21.1), `frontend/checks/level_sweep_check.py`
(the sweep through stand-ins for the engine and the input) and `frontend/checks/fra_level_render_check.py` (the page
in a headless Edge with the engine and the gateway; plays sound). Their results are in `framework_plan.md`, Table 53.

"""

README_FRA = r"""
**Loop margins** in the Phase plot's head reads the gain and phase margins off a measured open-loop response: choose
Unstable at −180° for a loop gain measured with the loop opened, or Unstable at 0° for the ratio across an injection
point in a closed loop (the reference input on the side that goes into the loop, the response input on the side that
comes back). **Group delay** adds a plot of the phase's slope. **Level sweep** in the Method list steps the test tone
through a list of levels at one frequency and plots THD+N, THD, the 2nd and 3rd harmonics and the gain against the
level; it stops at the first level where the input clips and sets the tone back afterwards. Details: interface note,
Section 21.
"""

README_CHECKS = r"""
```powershell
node frontend\checks\fra_math_check.js
```

runs `fra_math.js` in Node: the loop margins and the group delay of an integrator with a delay, of a first-order
low-pass and of an integrator with a resonance, against their formulas.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\level_sweep_check.py
```

runs the level sweep through stand-ins for the engine and the input: one block's THD and THD+N, a device with a known
cubic distortion at ten levels, the stop at a clipped input, Cancel and Stop output, the tone set back, and the
refusals.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\fra_level_render_check.py
```

starts the engine and the gateway, opens the FRA page in a headless Edge, gives it a response with known margins and
reads back the margins and the group delay, then runs a level sweep from −50 to −10 dBFS on the default output and
input. It plays sound and saves screenshots (`--out DIR`).
"""


def edit_plan(t):
    t = once(t, "\n## References", "\n" + SEC28.rstrip("\n") + "\n\n## References")
    t = row(t, "| Distortion against frequency, stepped |",
            "| Distortion against frequency, stepped | VA, THD sweeps [M1, distortion]; STEPS [M3, p. 6]; REW [M6, "
            "spectrum.html] | Built | The frequency-response page's distortion plot, with `fra_stepped_point` |")
    t = row(t, "| Distortion against level |",
            "| Distortion against level | STEPS [M3, §3.4, pp. 44–45]; REW [M6, spectrum.html] | Built | The "
            "frequency-response page's level sweep, `frontend/scm_client/levelsweep.py` (Section 28) |")
    t = once(t, "with `src/fra_run.cpp`: gate and phase; minimum phase and group delay to add |",
             "with `src/fra_run.cpp`: gate, phase and group delay (Section 28); minimum phase to add |")
    t = row(t, "| Fractional-octave smoothing |",
            "| Fractional-octave smoothing | ARTA [M2, §4.1, p. 66]; REW [M6, analysis.html] | Built | The "
            "frequency-response page's smoothing, `frontend/web/fra.js` |")
    t = row(t, "| Gain and phase margin of a loop |",
            "| Gain and phase margin of a loop | None of the four | Built | The frequency-response page, "
            "`frontend/web/fra_math.js` (Section 28) |")
    t = row(t, "| Impedance with a reference resistor and calibration |",
            "| Impedance with a reference resistor and calibration | VA [M1, zrlc]; LIMP [M4, §2.1, p. 4; §4.7, pp. "
            "27–28]; Daqarta [M5, dw_0o0z]; REW [M6, impedancemeasurement.html] | Built | The Impedance page, "
            "`frontend/scm_client/impedance.py`, on the stepped sine |")
    t = row(t, "| Component values (L, C, Q, D) |",
            "| Component values (L, C, Q, D) | VA [M1, zrlc]; partly LIMP [M4, §6, p. 44]; Daqarta [M5, dw_0o0z]; "
            "partly REW, model fits [M6, impedancemeasurement.html] | Built | The Impedance page's series and parallel "
            "values, `frontend/scm_client/impedance.py` |")
    t = row(t, "| Digital filters on the signal |",
            "| Digital filters on the signal | VA [M1, filters] | Built | The input filter and the Filters page "
            "(Section 27) |")
    t = once(t, "of each in this program as committed up to 0c5d719:",
             "of each in this program as committed up to the loop margins and the level sweep of Section 28:")
    t = once(t, "Of the 67 features, 34 are built and offered to the user.",
             "Of the 67 features, 39 are built and offered to the user.")
    t = once(t, "magnitude in fractional octaves, and exports CSV and WAV files.",
             "magnitude in fractional octaves, and exports CSV and WAV files; it also reads a loop's gain and phase "
             "margins and the group delay off a response, and sweeps the test tone's level for distortion against "
             "level (Section 28). The Impedance page measures an impedance against a reference resistor, with the "
             "series and parallel component values (`frontend/scm_client/impedance.py`), and the Filters page sets a "
             "high-pass and a low-pass ahead of the measurements (Section 27).")
    t = once(t, "The remaining 28 are still to build.", "The remaining 23 are still to build.")
    t = once(t, "the gain and phase margin of a loop, and one in a single program,",
             "the gain and phase margin of a loop, which is now built here (Section 28), and one in a single program,")
    t = once(t,
             "Two more of the missing features\ndepend on them: the loopback calibration of the interface (7.5) and the "
             "impedance with a reference resistor (8.5, all\nfour programs surveyed in full), whose ratio of two channels "
             "needs their gains matched.",
             "One more of the missing features\ndepends on them, the loopback calibration of the interface (7.5); the "
             "impedance with a reference resistor, whose ratio\nof two channels needs their gains matched, is built "
             "with a calibration of its own on the Impedance page.")
    return t


def edit_iface(t):
    t = once(t, "\n## References", "\n" + SEC21.rstrip("\n") + "\n\n## References")
    t = once(t, "The broadband cross-spectral estimator in `xspectrum.h` is available to later modes.",
             "The broadband cross-spectral estimator in `xspectrum.h` is available to later modes. The page's loop "
             "margins, group delay and level sweep are in Section 21.")
    return t


def edit_frontend_readme(t):
    t = once(t, "A cancelled or failed run leaves the last completed result available.",
             README_FRA.strip("\n") + "\n\nA cancelled or failed run leaves the last completed result available.")
    t = once(t, "`meters_page_check.js`, `meters_page_render_check.py`,",
             "`meters_page_check.js`, `meters_page_render_check.py`, `fra_math_check.js`, `level_sweep_check.py`, "
             "`fra_level_render_check.py`,")
    t = once(t, "trend plot fills its traces, takes a panel's reading and draws it, and that no JavaScript error occurs; "
                "it saves\nscreenshots. Nothing is played.\n",
             "trend plot fills its traces, takes a panel's reading and draws it, and that no JavaScript error occurs; "
             "it saves\nscreenshots. Nothing is played.\n" + README_CHECKS)
    return t


def edit_scripts_readme(t):
    a = t.index("| `fig_alias.py` |")
    b = t.index("\n", a) + 1
    t = t[:b] + ("| `fig_margins_level.py` | Loop margins on an integrator with a pure delay at the page check's points, "
                 "and THD+N and THD against level for a device with cubic distortion and white noise, each level "
                 "measured by `frontend/scm_client/levelsweep.py`, beside Eqs. (72) and (73); prints the margins, the "
                 "least THD+N and the noise floor of THD against Eq. (74). | Figure 55 of Section 28, "
                 "`framework_margins_level` |\n") + t[b:]
    a = t.index("| `edit_plan_lockin_means_built.py` |")
    b = t.index("\n", a) + 1
    t = t[:b] + ("| `edit_gateway_level_sweep.py` | `frontend/gateway.py`: distortion against level, the actions "
                 "`level_start` and `level_cancel`, the sweep of tone 0, its messages, and the refusals and Stop output "
                 "while it runs (interface note, Section 21). Argument: the file. | Historical |\n"
                 "| `edit_docs_margins_level.py` | `../framework_plan.md` (Section 28, Table 29, Figure 17's caption and "
                 "Section 20's status), `../interfaces.md` (Section 21 and a pointer in Section 13), "
                 "`frontend/README.md`, this README, and the states in `parity_data.py`. | Historical |\n") + t[b:]
    return t


def edit_parity(t):
    for name in ("Distortion vs level", "Gain and phase margin", "Impedance, reference resistor",
                 "Component values (L, C, Q, D)", "Digital filters on the signal"):
        a = t.index(f'("{name}",')
        b = t.index("\n", a)
        line = t[a:b]
        assert line.endswith('"T"),'), line
        t = t[:a] + line[:-len('"T"),')] + '"B"),' + t[b:]
    t = once(t, "The status of this program follows the engine and front end as committed up to 0c5d719 (the meters of "
                "Section 23 in\nfull-scale units until the calibration exists; demodulation through the lock-in's "
                "amplitude and phase).",
             "The status of this program follows the engine and front end as committed up to the loop margins and the "
             "level sweep\nof Section 28 (the meters of Section 23 in full-scale units until the calibration exists; "
             "demodulation through the\nlock-in's amplitude and phase; impedance and component values on the Impedance "
             "page; the input filter).")
    return t


EDITS = {"notes/framework/framework_plan.md": edit_plan, "notes/framework/interfaces.md": edit_iface,
         "frontend/README.md": edit_frontend_readme, "notes/framework/scripts_archive/README.md": edit_scripts_readme,
         "notes/framework/scripts_archive/parity_data.py": edit_parity}

for path, fn in EDITS.items():
    p = ROOT / path
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    out = fn(t)
    out = out.replace("\n", "\r\n") if crlf else out
    assert p.read_bytes() == raw, f"{path} changed while it was edited"
    p.write_bytes(out.encode("utf-8"))
    print(f"{path} edited")
