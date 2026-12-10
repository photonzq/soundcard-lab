"""notes/framework/interfaces.md: the gateway's and the pages' side of the general sweeper and of the Meters page's
harmonic readings as built. Section 21.2 now says that the level sweep moved to Section 26; Sections 26.3 and 26.4
gain an "As built" paragraph each, Section 26.6 one for the gateway and the page, and Section 19.4 a sentence on the
Harmonics setting. Each anchor must match once.
Usage: python sweeper_docs.py <repository root>"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"


def once(t, old, new):
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:80]!r}")
    return t.replace(old, new)


S21_2 = """### 21.2 Distortion against level

The level sweep that this section described has moved to the Sweeps page and the gateway's sweeper (Sections 26.3 and
26.4), which step the level, the frequency or both. The frequency-response page no longer has the Level sweep method,
its fields and its two plots, and the gateway no longer takes or sends its messages (`fra` with `action` `level_start`
or `level_cancel`, `fra_level_status`, `fra_level_result`). `frontend/scm_client/levelsweep.py` is gone: its block
measurement (`power_spectrum`, `measure_point` and the 7-term Blackman–Harris window) is in
`frontend/scm_client/sweeper.py`, where the calibration's tone reading (Section 22.4) also takes it, and its checks
`level_sweep_check.py` and `fra_level_render_check.py` have given way to `sweeper_check.py` and
`sweeps_page_check.js`. The stepped sine's distortion plot stays on the frequency-response page.

"""

S26_3 = """**As built (gateway).** `SweepService` in `frontend/scm_client/sweeper.py` is the gateway's `sweeps`; pages ask
for the view `sweep`, and the state message carries `sweep` (`running`, `run`, `phase`, `done`, `total` and `slot`,
`tone0` or `source7` while a sweep plays there), which the shared header's output indicator names as "sweep". The
levels run from the start up to the stop in the step given (one level when start and stop are equal), from $-140$ to
0 dBFS; the frequencies are spaced evenly on a logarithmic axis with both ends included,
$n = \\max(2, \\lceil p \\log_{10}(f_2/f_1) \\rceil + 1)$ of them for $p$ points per decade. One frequency makes a
sweep of level and one level a sweep of frequency, whatever order is asked. A start is refused, with the reason, without an engine or an
input stream, while a sweep or an FRA measurement runs, when the engine has no harmonics slot, when the output's rate
differs from the input's, for the filtered input without a filtered stream, for a tone outside the main page's
measurement band or a twin tone outside $f_\\mathrm{lo}$ to $0.49 f_s$, for a dwell of fewer than 4 periods of the
lowest tone, a settling time outside 10 ms to 10 s, a dwell outside 20 ms to 5 s, $K$ outside 2 to 10, more than 2000
steps, a reference equal to the response, and for a step beyond an output limit (named), a limit without the output's
calibration, or a power limit without a load.

Tone 0 plays with code 20 at the step's frequency and peak $10^{L/20}$, phase 0 at output frame 0, on the outputs'
mask. Two tones play with code 40, kind 9 + 256 × 2 (zero phases, so that the two peaks meet and the pair's peak is
$a_\\mathrm{low} + a_\\mathrm{high}$), on engine source 7, with a period of the smallest power of two of at least
$f_s$ frames (65536 at 48 kHz, bins 0.73 Hz apart), both frequencies locked to the nearest bin and sent in `text` as
"$f$ $a$" pairs, $a_\\mathrm{low} = A\\,r/(r+1)$ and $a_\\mathrm{high} = A/(r+1)$ for the ratio $r$ (4 or 1) and
$A = 10^{L/20}$. In a sweep of frequency the upper tone of SMPTE, DIN and AES17 is the step's frequency and the lower
stays at 60, 250 or 41 Hz; the CCIF pair is $f$ and $f + 1$ kHz; the page fills in each method's own pair. Tone 0's
settings, or source 7's record, are kept at the start; at the end tone 0 plays again with its own settings (code 20)
or is switched off (code 21), and source 7 plays its own source again (code 40 from the Generator page's settings, and
its bursts) or is switched off (code 41). Source 7 is the Generator page's Input 2 row (Section 25.5), whose
pass-through stops while a twin-tone sweep plays there. While a sweep plays, a `tone` message for tone 0, a `source`
message for source 7, an FRA start and the Calibration page's tone are refused, with the reason in their messages.
Stop output ends a sweep without playing anything again, and an engine that goes away fails it.

Each step's block starts at the input's write count when the stimulus's command returns plus the settling time, and
holds the dwell's frames; the settling time must cover the offset $\\Delta$ between output and input and the ramp, as
code 97 refuses a block that a change of its reference tone reaches. On the raw input the gateway reads the capture
stream's own ring (it follows the filtered stream otherwise), through the input's equaliser from a pre-roll of up to
0.2 s; on the filtered input the filtered ring; clipping is judged on the raw samples either way. Code 97 goes to
target 0 with `args` ($f$, $K$) and `iargs` (the block's first index, its frames, the mask of the response and the
reference input + 65536 × the window + 1048576 for the filtered input, and 0, tone 0, as the reference); the gateway
reads the harmonics slot at once and takes the rows whose request number, at byte 152, is that of `results[0]`,
asking again, at most three times in all, when another client's result is there. Two tones are read one at a time
with $K = 1$, no reference and the Hann window, whatever window is set: over whole periods of one tone the other
would leak into its reading by about $a_\\mathrm{other}/(\\pi\\,\\Delta f\\,T)$, 0.005 dB for the CCIF pair in 0.5 s. The
amplitudes are made the device's: on the raw input multiplied by $\\lvert H_\\mathrm{eq}(kf)\\rvert$ (Section 22.2), on
the filtered input divided by the high-pass's and low-pass's $\\lvert H(kf)\\rvert$ (Section 20.4), the fundamental's
phase moved by the same factor's angle; THD follows from the corrected $a_2$ to $a_K$ below $0.49 f_s$. The received
level is $a_1$, or for two tones $a_\\mathrm{low} + a_\\mathrm{high}$, the received peak of the pair, and the gain is
the received level less the generator's; `ref_dbfs` is the same on the reference input. THD+N, the SNR and the noise
come from `measure_point` (the main page's band and harmonics count); for two tones `measure.intermod` reads up to
$0.49 f_s$, so that the CCIF product at $2f_2 - f_1$, 21 kHz for 19 and 20 kHz, counts beyond the main page's
20 kHz edge, and THD+N, THD and the SNR stay null. The compression rule acts in a sweep of level, against the median
gain of the earlier steps whose SNR exceeds 40 dB (for two tones every earlier step with a gain), from the fourth such
step; the output limits are checked only before the start, with $V_\\mathrm{rms} = K_\\mathrm{out}$ times the
stimulus's rms in FS for the largest $K_\\mathrm{out}$ of the outputs played on, and $P = V_\\mathrm{rms}^2/R$.

The messages carry more than the list above: `sweep_reply` has `warning` when other signals play on the stimulus's
outputs; each `sweep_status` of a step measured has `point`, its record, so that a page draws the sweep as it runs; a
page that starts to show the view during a sweep gets a `sweep_result` with `phase` `measuring` and the points so far;
`sweep_result` has `total`, and its settings the levels and frequencies run (`levels_dbfs`, `freqs_hz`), the order
run and `band_hz`. A point also has `index`, `tones_hz` (the pair as played), `noise_dbfs`, `frames` (the frames the
demodulator used) and `break` (the harmonics result's flag of a gap, a new session or a filter change in the block). A
readings record has `outer`, `kind` (`level` or `frequency`), `freq_hz` or `level_dbfs` of the inner sweep, `steps`,
`small_signal_gain_db`, `compression_dbfs` and `compression_input_dbfs`, `thdn_target_pct` and `thdn_target_dbfs`,
`least_thdn_db`, `least_thdn_pct`, `least_thdn_dbfs` and `least_thdn_hz`, `dynamic_range_db`,
`largest_unclipped_dbfs`, `clipped_dbfs` and `stopped_by`. The compression point is sought going up from the lowest
step whose SNR exceeds 40 dB; the level at the THD+N target going up from the least THD+N; the dynamic range is
$-L - \\mathrm{THD{+}N}(L)$ at the step nearest $-60$ dBFS within 1 dB of it, which is 60 dB less THD+N at $-60$ dBFS,
as Eq. (104) has it. In an inner sweep of frequency only the gain and the least THD+N with its frequency are read.
The CSV is written by the page (Section 26.4). `frontend/checks/sweeper_check.py` runs the gateway's sweeps through
`sweep_standin.py`, a stand-in for the engine whose code 97 fits the block as `engine/src/harmonics.h` does.

"""

S26_4 = """**As built (page).** The setup panel holds Stimulus, Outputs (a box per output, kept in the browser), Response
input, Reference input (None or an input), Input (Raw, Filtered), the levels (dBFS), Frequencies (One or Range, with
Stop and Points per decade), Order ("Levels first", "Frequencies first", shown for a grid), Settle and Dwell (ms),
Window, Harmonics up to ($K$), the THD+N reading (%), a folding box of the stop rules whose summary names those set,
and Units; a line gives the count of steps and their time at settle and dwell plus 40 ms each (plan, Eq. 106); Run,
Cancel and Save CSV; a progress bar, the gateway's message and its warning. The setup's fields, the inputs
excepted, are kept across reloads. Above the plots stand the sweep's line, Against (Generator level, Received level, Reference level, Power into
a load with its R, Frequency) and Plots…, a dialog that is not modal (Close or Escape shuts it) with a box per
quantity, the received level, the gain and THD+N ticked at first, the choice kept. Each inner sweep has a colour of
the page's six (`--ch1` to `--ch4`, `--cross`, `--marker`), named in a key above the plots; a quantity of several
series draws them solid, dashed, dotted and dash-dot (harmonics 2 to 5; IMD, $d_2$, $d_3$). Every point has a dot,
and a ring where the input clipped or a stop rule acted. The frequency and the power lie on logarithmic axes. A
measured axis is drawn only while it rises within each inner sweep, and the steps left out are counted beside the key.
The pointer reads the nearest point into the plot's head. The levels in the plots and the readings follow the units:
the generator's at the first output ticked, the received and the reference levels at their inputs, the gain in V/V
(`fra_math.js`, `levelAxisOffsets` and `fraGainScale`); the power uses the response input's $K$ and needs it. The
readings beside the plots are one block per inner sweep. Save CSV writes `sweep-run-<run>.csv`: a row per point
(`index`, `outer`, `level_dbfs`, `freq_hz`, `tone_low_hz`, `tone_high_hz`, `input_dbfs`, `gain_db`, `phase_deg`,
`thdn_db`, `thdn_pct`, `thd_db`, `thd_pct`, `snr_db`, `noise_dbfs`, `hd2_dbc` to `hd<K>_dbc`, `imd_pct`, `d2_pct`,
`d3_pct`, `ref_dbfs`, `clipped`, `break`, `stopped_by`, and in physical units the levels and the gain with the
calibration's name), a blank line, and a row per readings record under its own heading. Every page's header has the
link Sweeps after FRA (`header_check.js` checks the ten links of every page). `frontend/checks/sweeps_page_check.js`
runs the page in Node against a stand-in document.

"""

S26_6 = """**As built (gateway and page).** The Meters page sends `{type: "meters", harmonics: {on, tone, window}}`
(`tone` 0 to 3, `window` `periods` or `hann`) when it connects and at every change, from the setting it keeps with its
layout under `scm.meters.v1`; the state message carries `meters_harmonics` (`on`, `tone`, `window`, `active` while
the engine has them on, and `message`, a refusal). In its check of the engine every 0.25 s, and at once after a change
of the setting, the gateway compares what should be in force, on with the tone and the window while the setting is on,
the engine has a meters slot, the meters run (an interval above 0) and a page shows the `meters` view, with what it
last sent for the same engine (results mapping) and input stream, and sends code 82 when they differ. Off goes only to
the engine that had them on, as a new engine starts with them off; a refusal is not sent again until the setting, the
engine or the input changes; the gateway's own stop switches them off. `frontend/scm_client/meters.py` decodes columns
26 to 35 into each channel's `harmonics` (`reading`, `on`, `freq_hz`, `level_dbfs`, `phase_deg`, `thd_db`, `thd_pct`,
`hd_dbc` of harmonics 2 to 5, `periods`), every value null without a reading and $-999$ read as null; a row of 32
columns gives none. The page's toolbar has the box Harmonics with its information icon, Tone 1 to 4 and the window;
a table under the toolbar gives per channel $f$, the fundamental in the units chosen, its phase, THD in dB and %, and
harmonics 2 to 5, or "no reading (tone n off or changing)", and says so when the engine gives no readings. The CSV of
the newest interval holds rows "harmonics: …" for the reading's flag, $f$, the fundamental (dB re a full-scale sine,
with its dBV and dBu rows where $K$ is known), its phase, THD in dB and %, harmonics 2 to 5 and the periods. Checks:
the harmonic part of `meters_page_check.js`, and `frontend/checks/meters_harmonics_check.py` (the decoding, code 82
through a stand-in engine as pages open and close, after a new engine and a new input, a refusal, the meters off,
the gateway's stop, and the CSV's rows).

"""

t = PATH.read_text(encoding="utf-8")
a = t.index("### 21.2 Distortion against level\n")
b = t.index("### 21.3 Checks\n")
t = t[:a] + S21_2 + t[b:]
t = once(t, "sweep. The CSV holds one row per point and the readings after the points.\n\n### 26.4 The page\n",
         "sweep. The CSV holds one row per point and the readings after the points.\n\n" + S26_3 + "### 26.4 The page\n")
t = once(t, "plot. `frontend/scm_client/levelsweep.py`'s block measurement moves into the sweeper.\n\n### 26.5 Checks\n",
         "plot. `frontend/scm_client/levelsweep.py`'s block measurement moves into the sweeper.\n\n" + S26_4 +
         "### 26.5 Checks\n")
t = once(t, "while the tone is off or changing; the explanations sit behind an information icon. The CSV of the newest interval\n"
         "holds the new rows.\n\n",
         "while the tone is off or changing; the explanations sit behind an information icon. The CSV of the newest interval\n"
         "holds the new rows.\n\n" + S26_6)
t = once(t, "and a Save CSV link to `/api/trace/meters.csv`, the newest interval as a table with a row per quantity\n"
         "and a column per input channel.\n",
         "and a Save CSV link to `/api/trace/meters.csv`, the newest interval as a table with a row per quantity\n"
         "and a column per input channel. With Harmonics ticked in the toolbar, a table under it shows each channel's\n"
         "harmonic readings of Section 26.6, and the CSV holds their rows.\n")
PATH.write_text(t, encoding="utf-8", newline="\n")
print("interfaces.md edited")
