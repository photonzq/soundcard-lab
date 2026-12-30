# The Lock-in page {#sec:lockin-page}

A lock-in amplifier measures the amplitude and the phase of one component of a signal, at a frequency it knows, in a
band far narrower than any bin of a spectrum: it multiplies the input by a reference at that frequency and low-pass
filters the product, so that what it reads is the component's in-phase part X and its quadrature part Y. The Lock-in
page, at `/lockin`, runs eight such demodulators on the input at once, with three kinds of reference, two phase-locked
loops that can follow a tone on an input, and a feedback loop that holds a reading by adjusting a generator tone.
[@sec:lockin-theory] derives what each part computes; this chapter is about the page.

The page receives the lock-in's own stream and nothing else, no scope, spectrum or spectrogram ([@fig:lockin-page]).
Its plot column holds, from the top:

- the **Demodulators** panel, which is never folded: the readout table, with the output rate in its heading and a
  **Save CSV** link;
- a row with the **Strip chart** panel on the left, its heading holding the chart's controls and its statistics table
  underneath, and on the right the **X-Y plot** ("Y up, X across") above the **Phasors** ("R and θ now").

The side bar holds, from the top, the panels **Demodulator**, **Output rate**, **Output-to-input offset** (folded),
**Feedback** (folded), **PLL** and **Plots**, the last with the folded box **History for Save CSV** and the
**Snapshot** button. A movable separator lies between the plots and the side bar, 320 pixels from the right at first;
a double click puts it back. In a window narrower than 1300 pixels each readout row's reference and state move to a
second line.

![The Lock-in page with tone 1 at 1 kHz and −30 dBFS peak played through a laptop's speaker into its two microphone
inputs. Demodulators 1 and 2 read the tone on inputs 1 and 2, and demodulator 3 reads the second harmonic on input 1
as a ratio to demodulator 1, all three on the generator tone with four poles of 0.1 s. The strip chart and the X-Y
plot draw demodulators 1 and 2 over a Time span of 10 s, after Auto phase on demodulator 1; the phasors draw all three,
and the Output-to-input offset box is unfolded after its
measurement.](figures/ch08_page.png){#fig:lockin-page width=100%}

The gateway holds the lock-in's settings, so that every page and window of one gateway shares them: the eight
demodulators, the two PLLs, the two fast demodulators, the controller, the output rate and its means, the statistics'
window and the history's length. They are not written to disk, so that a restarted gateway begins from its defaults;
a preset saves the demodulators, the PLLs, the feedback, the rate, the means and the window, but not the history's
length or the output-to-input offset. The browser keeps the plots' choices: what the strip chart shows, which
demodulators and PLLs are drawn, the X-Y plot's persistence and fading, the Units, the folded boxes and the separator.
The strip chart's y scale, Hold, the zoom views and the plots' history are not kept; a reloaded page starts with an
empty chart. The fields of frequencies, of the output rate and of levels in FS take the SI prefixes M, k, m, u and n as
the main page's fields do ([@sec:main-page]): 1.5 followed by **k** reads 1500.

## Setting a demodulator {#sec:lockin-page-demod}

The **Demodulator** panel ([@fig:lockin-demod-panel]) sets one demodulator at a time, the one chosen in its first list,
**Demodulator** 1 to 8; a demodulator that is on shows as, for example, "3 (on)". Choosing a number loads that
demodulator's settings from the gateway and drops edits not yet sent.

- **Input** is "One channel", the default, or "Difference A − B", which demodulates $x = A - B$. **Channel A** and
  **Channel B** list the active inputs, Ch 1 and Ch 2 by default; Channel B is enabled only for the difference. A
  channel in use that is not active shows as, for example, "Ch 3 (not active)".
- **Reference** is "Fixed oscillator", the gateway's default, "Generator tone" or "PLL" ([@sec:lockin-demod]).
  - A fixed oscillator runs at **Frequency (Hz)**, 1000 by default, on the interface's own clock, with its phase 0 at
    the input's first frame.
  - A generator tone takes the phase of tone **Tone (1: the tone generator)**, 1 to 4, as it left the output, which
    needs the output-to-input offset ([@sec:lockin-page-phase]). Tone 1 is the tone generator of the main and
    Generator pages; tones 2 to 4 are set on the Generator page.
  - A PLL takes the phase of PLL 1 or 2 of the PLL panel, which follows a tone on an input ([@sec:lockin-page-pll]);
    the Tone field then reads **PLL number**.
- **Harmonic**, 1 by default, demodulates at that multiple of the reference frequency, for example 2 for the second
  harmonic of a tone.
- **Phase offset (°)**, 0 by default, turns the reference: the demodulator reads the component's phase less this
  offset. Frequency and Phase offset each have a "±" button that opens a knob dialog ([@sec:lockin-page-phase]).
- **Filter** is "1 pole (6 dB/oct)" to "4 poles (24 dB/oct)", four poles by default, or "Synchronous mean". Its
  **Time constant (s)**, 0.1 by default, is that of each of the equal first-order sections; the synchronous mean
  averages over **Periods averaged** whole periods of the demodulation frequency instead ([@sec:lockin-filters]).
  The line beside them gives the filter as last set, "As set: ENBW … Hz, settles to 99 % in … s", the means before
  each output included, or "As set: -" while the demodulator is off.
- **Ratio to**, "none" by default, divides this demodulator's output by another's, which gives the amplitude ratio and
  the phase difference of two components at every output; the ratio reads 0 while the divisor is off or reads 0.

![The Demodulator panel of [@fig:lockin-page] with demodulator 1 chosen: input 1, generator tone 1 at harmonic 1,
four poles of 0.1 s, the phase offset that Auto phase set, and the "As set:" line with the noise bandwidth and the
settling time of the whole chain. The fields that these choices leave unused, Channel B, Frequency and Periods
averaged, are greyed.](figures/ch08_demod_panel.png){#fig:lockin-demod-panel width=40%}

**Set demodulator** checks the fields, names any that is empty or out of range in "Enter a valid value for: …", sends
the settings and switches the demodulator on; Enter in any field presses it. **Demodulator off** switches it off.
**Restart** starts the selected demodulator's filters again from zero, its settings and the others untouched.
**Auto phase** turns the phase offset so that θ reads 0 ([@sec:lockin-page-phase]). **Zoom spectrum** opens the zoom
spectrum on the selected demodulator, a narrow band around its frequency finely resolved ([@sec:spectrum-zoom]), in a
window of 1200 by 820 pixels; a middle click leaves it to the browser. When the demodulator is on, the window's Centre
takes its frequency times its harmonic, or names its tone or PLL; a demodulator that the window switches on is switched
off again when the zoom ends or moves to another one, unless it was set on this page meanwhile.

The engine refuses settings it cannot run, and the panel's reply line shows the refusal in the error colour, for
example "demodulator 1: refused: time constant at most 10000 s; the settings in force stay". The time constant must
lie above 0 and at most 10 000 s, a synchronous mean may span at most $2^{26}$ frames, the oscillator's frequency must
lie above 0 and the harmonic times it below half the rate, the two channels of a difference must differ, and a
demodulator cannot be its own divisor. Only refusals show there: the gateway's plain confirmations stay out of the way.

## The readout table {#sec:lockin-page-table}

The Demodulators panel has one row for each demodulator that is on ([@fig:lockin-demods]), or "No demodulator is on:
set one in the panel on the right." Its columns:

- **#**, the demodulator's number in its colour;
- **R**, **X** and **Y**, the magnitude and the two parts, in FS rms as numbers such as 1.2345e-03, or with physical
  units in V or Pa with an SI prefix, or as a ratio; **R (dB)** with two decimals; **θ (°)**, from −180 to 180;
- **Ref. (Hz)**, the demodulation frequency $h f_r$, to four decimals; for a PLL reference, as it was at Set
  demodulator;
- **ENBW (Hz)**, the filter's equivalent noise bandwidth, to four decimals;
- **Unit**, for example "FS rms; dBFS", "mV rms; dBV", "Pa rms; dB SPL" or "ratio; dB";
- **Input, reference**, for example "in 1, oscillator 1000 Hz", "in 1 - in 2, tone 1, harmonic 2, ratio to 1" or
  "in 2, PLL 1", with "; offset not set" or "; offset stale" in the caution colour for a generator reference;
- **State**: "settled" in the success colour, "settling" in the caution colour, and "overload", "no reference" or "no
  data" in the error colour, the last with since when and why in its tooltip.

![The readout table of [@fig:lockin-page]: demodulators 1 and 2 in FS rms on inputs 1 and 2, θ of demodulator 1 near
0 after Auto phase, and demodulator 3, the second harmonic as a ratio to demodulator 1, in "ratio; dB", about 52 dB
below the fundamental; all three settled, at the output rate of 100 Sa/s that the heading
gives.](figures/ch08_demods.png){#fig:lockin-demods width=100%}

A demodulator reads "settling" from its Set until its filter has settled to 99 % of a step, and "overload" for a
while after an input sample reached 0.999 of full scale. A demodulator that the engine runs but this gateway never
set, since it was set before the gateway started, reads "set before this gateway started: input and reference not
known here", and its form shows the engine's frequency as harmonic 1, with a note to check the input, the reference,
the harmonic and the phase before Set demodulator. Under the table a warning names any demodulator that the gateway
counts as on but the engine does not run, as after an engine's restart: "Demodulator 3 is on in the gateway's settings
but not running in the engine (it may have been restarted): Set it again."

## The output rate {#sec:lockin-page-rate}

One output rate serves all eight demodulators, $f_o = f_s/D$, with $D$ input frames per output and $D$ a divisor of the
sample rate. **Rate asked for (Sa/s)**, 100 by default, sets its lowest value: the engine takes the lowest such rate
that is at least the rate asked for and at least what each demodulator that is on needs, the rate at which its filter
stands 40 dB down at half the output rate ([@sec:lockin-filters]); four poles of 0.1 s need 9.55 Sa/s. The table's
heading shows the rate in force, for example "output rate 100.0 Sa/s".

**Means before each output**, 2 by default, or 1, sets how the D filtered values between outputs become one: with 1,
their mean; with 2, the mean of that mean over the last D outputs' worth, a triangle over $2D - 1$ frames. Their zeros
at the multiples of $f_o$ keep what the filter leaves there from landing on 0 Hz; two means reject more and delay the
output by about one output period, one mean by about half of one.

Both settings apply at the next Set demodulator, and the panel says "not applied: press Set demodulator" until then.
A change of the means starts every filter again. Switching a demodulator on or off can change the rate, since its
need may change; the lock-in then starts a new stream, and the first outputs after the change carry no value, a gap in
the plots.

## Phase: the offset, Auto phase and the knob {#sec:lockin-page-phase}

A phase is only as good as its reference. A demodulator on a generator tone needs to know how many frames the output
leads the input, the output-to-input offset $\Delta$, since the tone's phase at the output frame $n - \Delta$ is the
phase that the input frame $n$ carries ([@sec:lockin-feedback]). One offset serves the lock-in, the fast demodulators,
the scope's generator trigger and the other pages that demodulate a generator tone.

The folded box **Output-to-input offset** measures it. Its summary reads "Output-to-input offset: not set" or, for
example, "Output-to-input offset: 617.950 frames = 12.874 ms". **Measure** plays a burst of white noise of **Burst
length (s)**, 0.5 s by default (0.1 to 2 s), at **Burst level (dBFS)**, −20 dBFS by default (−60 to −6 dBFS, its rms
that of a sine of that peak), with ramps of 5 ms, on the **Outputs** chosen, "all" by default, from a source number that
is not playing, and correlates its middle half with the **Input channel**:

- the coarse offset comes from the two streams' time stamps, and the correlation looks for the burst within 0.25 s of
  it, widened to 1 s when the peak lies at the edge;
- the peak's lag gives the whole frames and the slope of the cross-spectrum's phase the fraction of a frame;
- the result is accepted when the peak stands at least twice the next one more than 2 ms away and lies within 1 s.

The status line then reads, for example, "measured for these streams; peak 2.14 times the next, quality 0.369"
through a laptop's speaker and microphone ([@fig:lockin-offset]), where the quality is 1 for a scaled copy. A rejected
measurement says why, for example "not accepted: the peak is 1.50 times the next, below 2, …; offset unchanged".
**Set by hand (frames)** with **Set** gives the offset directly. Either value belongs to the input and output streams
it was found on, and reads "stale: the streams were reopened" once either reopens: measure again then. The offset is
measured through a loopback cable, or through the room for acoustic work: six measurements through a laptop's
speakers and microphone lay within 617.87 to 618.01 frames.

Once measured, a line gives the loop through the interface, "Loop about … ms, crossover about … Hz": the time from a
change at the output to its arrival at the input, and the highest frequency that a feedback loop with this delay can
follow at a 45° phase margin, $1/(8T)$ for a loop of $T$ ([@sec:lockin-feedback]). Through a laptop's speakers the loop
was 134 ms, a crossover of 0.93 Hz.

![The Output-to-input offset box of [@fig:lockin-page] after Measure through the laptop's speaker and microphone: the
summary, "Output-to-input offset: 1867.696 frames = 38.910 ms", cut short by the side bar's width; the status line
with the peak 2.14 times the next and the quality 0.369; and the loop line, 134.1 ms and a crossover of 0.93 Hz, from
the measurement.](figures/ch08_offset.png){#fig:lockin-offset width=40%}

**Auto phase** sets the phase offset so that the mean phase of the newest settled outputs becomes 0: θ then reads about
0 and Y about 0 in full-scale units, so that the component lies in X. It averages the newest 10 time constants of
settled outputs, or 10 lengths of a synchronous mean ([@sec:lockin-autophase]); just after Set demodulator, with fewer
in hand, it waits for them: with four poles, up to $10.05\tau$ of settling and $10\tau$ of outputs, about $20\tau$ in
all ([@eq:li-autophase-wait]). While it waits, the reply line under the panel's buttons says the time left in the
caution colour, for example "demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left", and it
clears when Auto phase applies and the Phase offset field takes the new value; "Auto phase cancelled: the filter
started again" says that a break in the input or a change of the means started the filter again first. Set
demodulator, Demodulator off or Restart cancels the wait. Auto phase, Demodulator off and Restart for a demodulator
that is off are refused, "demodulator 1: refused: demodulator is off", and its phase offset stays. In volts or pascals,
θ after Auto phase reads the phase of the input's equaliser at that frequency.

The **±** buttons open a knob dialog for the frequency and the phase offset. A click on a digit, then + or −, steps it;
Left and Right choose the digit, Up and Down step it, and the wheel steps the digit under the pointer. On a demodulator
that is on, with nothing else waiting for its Set, a step acts at once:

- a step of a fixed oscillator's frequency retunes it, its phase running on and its filter keeping its state, so that
  the demodulator reads "settling" for a settling time and the statistics hold both frequencies for a while; a
  synchronous mean starts again at its new length;
- a step of the phase offset turns the output and every state that holds it, so that the output goes on without
  settling, θ changing by the step.

The frequency runs from 0.001 Hz to just below half the rate over the harmonic, in steps down to 1 mHz, and the phase
from −180 to 180°, round at its ends, in steps down to 0.001°. Steps go out at most every 50 ms, the last always. A
typed value, by contrast, waits for Set demodulator, which starts the filter again.

## Strip chart, X-Y plot and phasors {#sec:lockin-page-plots}

The **Plots** panel chooses what the plots draw. **Strip chart shows** is "R", the default, "X and Y" (Y dashed), "θ"
(on a fixed axis from −180 to 180°, the line breaking where it wraps), "PLL frequency" or "PLL phase error".
**Demodulators shown** ticks which demodulators the strip chart and the X-Y plot draw, each number in its
demodulator's colour; demodulators 7 and 8 repeat the colours of 1 and 2. **PLLs shown** does the same for the PLL
lines. **X-Y persistence (s, 0: until Clear)**, 10 s by default, is how long a point stays on the X-Y plot, and **X-Y
fading** is "Linear with age", the default, "Exponential with age" or "None".

The strip chart's heading ([@fig:lockin-strip]) holds its state, **Start saving**, **Save CSV** and **Clear CSV**
([@sec:lockin-page-history]), the zoom buttons, **Time span (s)** with − and +, the **y** scale and **Clear**:

- **Time span (s)**, 30 s by default, steps through 1, 2 and 5 times a power of ten from 1 s to 10 000 s, or takes any
  value of 1 s or more. It is also the window of the statistics under the chart, held by the gateway and shared by
  every page.
- **y** is Auto, the default, which follows the data in steps of 1, 2 and 5 and keeps its range while the data fill at
  least a third of it, or a fixed ±v for X and Y and 0 to v for R, in the unit above the plot. For θ it reads ±180°,
  and for the PLL's lines it stays on Auto.
- **Clear** empties the strip chart's and the X-Y plot's history and starts the statistics again; the gateway's history
  for Save CSV is kept.

![The Strip chart panel of [@fig:lockin-page]: R of demodulators 1 and 2 over the last 10 s, the y scale on Auto, and
under the chart the statistics of the three demodulators that are on over the same 10 s, in FS rms and, for the
ratio, as a ratio ([@sec:lockin-page-stats]).](figures/ch08_strip.png){#fig:lockin-strip width=80%}

The x axis is the time before the newest output, "s (0: latest)". The page keeps the newest 100 000 outputs, 1000 s at
100 Sa/s and 10 000 s at 10 Sa/s, whatever the span; a longer span shows only what that holds. A line breaks where the
outputs lie more than 1.5 spacings apart. **Hold plots** freezes the strip chart, the X-Y plot and the statistics while
the table and the phasors stay live; the button then reads **Resume plots**, and "held" shows in the caution colour.
The page's history is lost on a reload and starts again, with "started again" in the heading, when the capture starts
again.

The **X-Y plot** draws X against Y with equal scales in a square, the newest point as a dot and the older ones fading
over the persistence. The **Phasors** draw each demodulator that is on as an arrow of length R at the angle θ, whatever
the ticks, 0° along +X and angles growing anticlockwise, with circles of constant R.

The Lock-in page's plots have no cursor readout. Zoom by rectangle, Undo and Home work on all three. A right-click
gives a picture of a plot as on the main page ([@sec:main-page-plots]), whose bar names the page, the panel and the
moment; it has no "Settings:" or "Shown:" lines, which the main page's plots carry ([@fig:lockin-export-strip]). A
plot with nothing to draw says why: "no lock-in output yet", "no demodulator ticked in Demodulators shown", "no PLL
on" or "no data since hh:mm:ss: …".

![The strip chart of [@fig:lockin-strip] as a right-click exports it: the bar names the page, the panel and the
moment, over the plot as drawn.](figures/ch08_export_strip.png){#fig:lockin-export-strip width=100%}

## The statistics {#sec:lockin-page-stats}

Under the strip chart, a table gives for each demodulator that is on the mean and the sample standard deviation of X
and of Y over the last $W$ seconds, the Time span: **X mean**, **X std**, **Y mean**, **Y std**, and **Unit** with the
window in brackets, for example "Unit (30 s)". The engine computes them from its newest $m \le W f_o$ outputs, at
most $2^{20}$, after any ratio ([@sec:lockin-stats]). Only settled outputs count: the table shows "-" while a
demodulator settles, and its statistics start at the settled point. They start again at Clear, at Set demodulator or
Restart of that demodulator, at a change of the means, at a break in the input, and when the output rate changes,
which a Set or Off of another demodulator can cause; a new Time span keeps the newest outputs that fit.

The standard deviation over $\sqrt m$ understates the uncertainty of the mean unless the outputs lie further apart than
the settling time, since neighbouring outputs of a filter are not independent. In volts or pascals the deviations take
X and Y as varying independently, since the input's equaliser turns their phase.

## Units {#sec:lockin-page-units}

**Units** in the Plots panel is "Full scale (dBFS, FS)", the default, or, where the calibration in force provides
them, "Volts (dBV, V)", "Volts (dBu, V)" or "Pascals (dB SPL, Pa)". Each demodulator's $X + iY$ in FS rms is
multiplied by its input's factor in V/FS and, while the calibration's compensation is on, by the input equaliser's
response at Ref. (Hz); R then reads V rms, $20\log_{10} R$ dBV, or 2.2185 dB more in dBu, and θ takes the equaliser's
phase. Pascals multiply further by the pascals per volt of the calibration, and R (dB) reads dB SPL. A difference
input needs both inputs' factors within 1 % of each other and takes their mean. A demodulator that cannot be converted
stays in FS rms and says so in its Unit; ratios, the fast demodulators, the PLL and the controller stay in full scale.
The plots keep their history in full scale, so that a new unit redraws the past.

## Saving the history {#sec:lockin-page-history}

The page's two **Save CSV** links save different things.

- The one in the Demodulators heading saves the newest readouts, one row for each of the eight demodulators with its
  state, X, Y, R and the phase in radians, the statistics, the reference, the filter and the rate, and the PLLs in the
  file's info line, as `lockin-YYYYMMDD-HHMMSS.csv`.
- The one in the strip chart's heading saves the gateway's history of the lock-in stream, as
  `lockin_stream-YYYYMMDD-HHMMSS.csv`: the time, then X and Y of each demodulator that had a value in those outputs,
  whether on or off now, then each PLL's frequency, lock (1 when locked) and phase error, and, with a calibration, the
  demodulators in V rms. The Files page's History link gives the same file.

The gateway keeps the lock-in stream whether or not a page is open. In memory it always keeps the last 10 minutes. On
disk it keeps a history only after **Start saving**: saving is off when the gateway starts, it is a setting of the
gateway shared by every page, and it does not survive the gateway's restart. **Stop saving** keeps what was written,
and Start saving again appends to it after a gap. While nothing is saved, Save CSV gives the last 10 minutes. **Clear
CSV** deletes the history, on disk and in memory, after asking; the strip chart is a separate buffer and keeps its
points.

The folded box **History for Save CSV** sets **Kept by the gateway (h)**, from 0.01 to 1000 h, 10 h by default, and
its lines give the state, for example "History for Save CSV: 10 h, saving" and "room for N frames, N kept so far, X.X
MB on disk". The history lives in the data folder's `lockin_history` (or `lockin_history/k` for the program's
instance $k$ from 2 on), in blocks written every 10 s and files of at most an hour, the oldest deleted once they fall
outside the length. It takes 8 bytes per output for each demodulator, 29 MB for one demodulator at 100 Sa/s over 10 h
and 2.9 GB over 1000 h, and the CSV about 36 bytes a row, 129 MB for those 10 h. A new capture, another data folder
or Clear CSV starts it again empty.

The CSV's first lines give the title, "# unit: FS rms" and an info line with the rate, the time zero as an absolute
time, and each demodulator's and PLL's settings. The time zero is placed to well under 1 ms near the newest outputs;
over a long record it drifts with the difference between the interface's clock and the computer's, 0.36 s over 10 h
for 10 ppm. **Snapshot** keeps every result with all its settings, the lock-in's readouts and its last 10 minutes
among them, listed on the Files page.

## Feedback: the fast demodulators and the controller {#sec:lockin-page-feedback}

The folded box **Feedback** closes a loop through the interface: a fast demodulator reads the input, and the
controller adjusts a generator tone to hold that reading at a set value. Its summary reads "Feedback: off" or, for
example, "Feedback: fast demodulators 1 valid, 2 settling; controller holds R by the tone's amplitude: acting".

The two fast demodulators run in the capture thread on every input frame, on one channel's unfiltered samples, so that
the controller reads them with the least delay. **Fast demodulator** chooses 1 or 2, with **Input channel**,
**Reference** ("Generator tone", the default, or "Fixed oscillator"), **Tone (1: the tone generator)**, **Frequency
(Hz)**, **Harmonic** and **Phase offset (°)** as for a demodulator. **Filter** is "One section" or "Period mean, one
section", a mean over one period of the demodulation frequency before the section, which keeps the term at twice that
frequency out of the controller's reads, and **Time constant (s)** is 0.005 s by default. **Set fast demodulator** and
**Fast demodulator off** switch it. Its line reads "Fast 1: valid", "settling" or "no data", with R in FS rms and dBFS,
θ, X, Y and the ENBW, always in full scale.

The **Controller** reads the newest output of the chosen **Fast demodulator** at each block the output renders and
holds the quantity named in **Holds**, R (the default), X, Y or θ, at **Setpoint (FS rms)**, 0.01 by default, by
changing the tone's **By the tone's** Amplitude (the default), Phase or Frequency, of **Tone (1: the tone generator)**.
It is a proportional-integral controller ([@sec:lockin-feedback]): **Proportional gain**, 0 by default, changes the
actuator at once for each unit of error, and **Integral gain**, 1 per second by default, changes it per second, which
removes a lasting error. **Actuator minimum** and **Actuator maximum** bound the actuator, 0 to 0.5 FS peak for the
amplitude, −180 to 180° for the phase and 20 to 20 000 Hz for the frequency, filled in when the actuator changes, and
**Slew limit (… per s, 0: none)** bounds its rate of change. The labels' units follow the choices. **Set controller**
starts it and **Controller off** stops it, the tone keeping its present value.

The controller's line gives its state, "acting", "at a limit", "held: no valid fast output", "no tone to act on" or
"not started: the tone's present value lies outside the limits", and the measured value, the error and the actuator.
It does not start while the tone's present value lies outside the limits, since clamping it would step the output.

A change at the output reaches the input only after the loop through the interface, so that the loop line under the
box limits how fast the controller can follow, to about the crossover it gives. With a path gain $G$ from the tone's
amplitude to the fast demodulator's R, an integral gain $k_i$ gives a loop that crosses over at $f_c = G k_i/(2\pi)$,
which should stay below that crossover: through a laptop's speakers and microphone, with $G = 4.08\times10^{-2}$ FS rms
per FS peak and a loop of 127 ms, $k_i = 2\pi \times 0.3/0.0408 = 46.2\ \mathrm{s^{-1}}$ gave $f_c$ = 0.3 Hz, and a
setpoint step of 6 dB settled within 10 % in 1.11 s, through the one-period mean and a section of 20 ms.

## The PLL {#sec:lockin-page-pll}

The **PLL** panel starts a phase-locked loop that follows a tone on an input, so that demodulators can take it as their
reference when the tone comes from a source on another clock. **PLL** chooses 1 or 2, with **Input channel**, **Start
frequency (Hz, 0: find it)**, 1000 by default, where 0 lets the loop find the frequency from the input's rising zero
crossings, **Loop bandwidth (Hz)**, 10 by default, **Lock limit (rad rms)**, 0.05 by default, and **Minimum amplitude
(FS rms)**, $10^{-4}$ by default; **Start PLL** and **Stop PLL** switch it.

Each PLL that is on has a line, for example "PLL 1 on input 2: 1000.0000 Hz, phase error 0.0012 rad rms, amplitude
-20.00 dBFS; locked for 12.3 s", each value averaged over $1/B_L$ for the loop bandwidth $B_L$; it ends in "not
locked" while the PLL is not locked. A PLL counts as locked while the rms of its phase error stays below the lock limit
and its amplitude at or above the minimum, both for $2/B_L$ without a break; since the averaged error starts at 1 rad,
the lock takes at least $(2\ln(1/L) + 2)/B_L$ for a lock limit $L$, 0.80 s for 0.05 rad at 10 Hz. The default minimum
amplitude, $10^{-4}$ FS rms, reads −77.0 dBFS on the line. [@sec:lockin-pll] derives the loop.

The PLL's frequency, lock and phase error go into every output of the lock-in, so that the strip chart can draw "PLL
frequency" and "PLL phase error" and the history keeps them. The frequency is kept in two parts, exact to about
$6\times10^{-11}$ Hz at 12 kHz where one 32-bit number keeps only $10^{-3}$ Hz. Stop PLL makes the demodulators that use
it report "no reference".

## Measurements step by step {#sec:lockin-page-procedures}

**A small signal at a tone the program plays.**

1. Play the tone with the main page's tone generator ([@sec:main-page-sources]) or a tone of the Generator page.
2. For phases against the generator, measure the offset with **Measure** in the Output-to-input offset box, through
   a loopback cable or the room, and check that it reads "measured for these streams". Amplitudes alone do not need
   it.
3. Set a demodulator: Reference "Generator tone", Tone 1, Harmonic 1, Filter "4 poles (24 dB/oct)" and a time
   constant, then **Set demodulator**.
4. Wait for "settled", then read R, θ, X and Y; **Auto phase** puts the component into X.
5. Read the means and the standard deviations under the strip chart over the Time span.

**Harmonics over time.** Set demodulator 1 on the response input at Harmonic 1, and demodulators 2 to 8 at Harmonics 2
to 8 on the same generator tone, with poles rather than the synchronous mean, and Ratio to 1 on demodulators 2 to 8:
each then reads its harmonic against the fundamental at every output. The statistics' means of X and Y of a ratio row
are its vector mean, and $\sqrt{\bar X^2 + \bar Y^2}$ is the harmonic's level; THD is the root of the sum of their
squares, which the page leaves to the reader. A tone such as 997 Hz keeps the harmonics of the mains apart, and a source
on another clock wants a PLL reference rather than the generator tone.

**The gain stability of a loopback.** One balanced line output of an interface at 192 kHz played the generator's
1 kHz tone, one leg into the line input 1 and the other into the microphone input 2. Demodulators 1 and 2 read the two
inputs with four sections of 0.1 s, two means and 10 Sa/s, an ENBW of 0.757 Hz, and the history was saved for
11.6 h without a gap. The levels were repeatable over seconds to about 1.1 ppm on the line input and 1.3 ppm on the
microphone input, as Allan deviations at 1.3 s, with a flicker floor that longer averaging did not lower; each input
wandered 5 ppm over 94 s and drifted about −46 and −79 ppm per hour, mostly shared, so that their ratio cancelled 93 %
of the shared drift over a settled 3.7 h. The microphone input's phase held to 74 nrad over 0.8 s, 12 ps of delay at
1 kHz. The analysis of such a record runs outside the program, on the saved CSV.

**Recording the rate difference of two devices.** Play a pilot tone at $f_g$ on a spare output of one device and cable
it to a spare input of the other, start PLL 1 on that input at $f_g$, press **Start saving** before the measurement and
**Save CSV** after it: the rate difference is $f_g/\hat f - 1$ for the PLL's frequency $\hat f$, from the rows where
PLL1_locked is 1. This set-up has not yet been tried on two devices.

## The Lock-in page from a program {#sec:lockin-page-rest}

A program sets the demodulators, the PLLs, the feedback and the history with `lockin` messages over the REST routes of
[@sec:main-page-rest-routes], and reads the outputs from two names that the view `lockin` brings: the snapshot
`lockin`, a JSON message with the latest output of every demodulator and PLL, sent at most ten times a second, and the
frames `lockin_stream`, which hold every output. The settings are the gateway's, as the page's are, so that an open
Lock-in page follows what a program sets. A program asks for the view as the page does, and for none when it is done:

```json
{"type": "views", "lockin": true, "scope": false, "spectrum": false, "spectrogram": false, "readout": false}
```

### The lock-in's messages {#sec:lockin-page-rest-messages}

Each part of the page sends one `action` of the `lockin` message, which [@tbl:lockin-page-rest] lists with its fields
and its result; inputs, tones, PLLs and demodulators count from 0 in the messages. A `settings` object is merged into
the settings kept, so that a program may send only the fields it changes. The names must be exact, since the gateway
takes an unknown one without a refusal: in `set` an `input` other than `single` or `difference` as `single` and a `ref`
other than the three as the oscillator, in `fast_set` an unknown `ref` as the generator, and in `ctl_set` an unknown
`quantity` as `r` and an unknown `actuator` as `amplitude`; a field of the wrong type keeps its value. An `index`
outside its range or an unknown `action` sends nothing to the engine and leaves no reply, while `rate`, `means` and the
history's fields in the same message are taken.

| Part of the page | Message and its fields | What comes back |
|---|---|---|
| Set demodulator | `action` `set`, `index` (0 to 7), `settings`: `input` (`single`, `difference`), `a` and `b` (inputs), `ref` (`oscillator`, `generator`, `pll`), `ref_index` (a tone, 0 for the tone generator, or a PLL), `freq_hz` (the oscillator's), `harmonic`, `phase_deg`, `poles` (1 to 4, or 0 for the synchronous mean), `tau` (s), `periods` and `ratio_to` (a demodulator, or −1 for none) | State `lockin.demods.J`, with the `enbw` and `settle_s` the engine gave; reply `lockin.messages.demod`, "demodulator 1: ENBW … Hz, settles in … s, output rate … Sa/s" with the engine's values |
| Output rate | `rate` (Sa/s) and `means` (1 or 2), in any `lockin` message, taken at the next `set` | State `lockin.rate` and `lockin.means`; the snapshot's `rate` and `demods[J].rate` |
| Demodulator off, Restart, Auto phase | `action` `off`, `reset` or `autophase`, with `index` | Reply `lockin.messages.demod`; Auto phase's offset in `lockin.demods.J.phase_deg` |
| The knob | `action` `retune` with `index` and `freq_hz`; `action` `phase` with `index` and `phase_deg` | Reply `lockin.messages.demod` |
| Statistics | `action` `stats` with `window` (s), or with `reset` `true` | The snapshot's `mean_x`, `mean_y`, `std_x`, `std_y`; reply `lockin.messages.stats` |
| PLL | `action` `pll_set`, `index` (0 or 1), `settings`: `channel`, `f_start` (Hz, 0 to find it), `bandwidth` (Hz), `lock_limit` (rad rms), `min_amplitude` (FS rms); `action` `pll_off` | State `lockin.plls.P`; the snapshot's `plls[P]`; reply `lockin.messages.pll` |
| Fast demodulators | `action` `fast_set`, `index` (0 or 1), `settings`: `input`, `ref` (`generator`, `oscillator`), `tone`, `freq_hz`, `harmonic`, `phase_deg`, `poles` (1, or 2 for the period mean and one section), `tau` (s); `fast_off`; `fast_retune` and `fast_phase` as for the knob | State `lockin.fast.F`; the snapshot's `fast[F]`; reply `lockin.messages.fast` |
| Controller | `action` `ctl_set`, `settings`: `demod` (the fast demodulator, 0 or 1), `quantity` (`r`, `x`, `y`, `phase`), `actuator` (`amplitude`, `phase`, `frequency`), `tone`, `setpoint` (FS rms, or degrees for `phase`), and `kp`, `ki`, `out_min`, `out_max` and `slew` in the engine's units, radians where the page shows degrees; `action` `ctl_off` | State `lockin.ctl`; the snapshot's `ctl`; reply `lockin.messages.ctl` |
| History for Save CSV | `history_s` (s), `history_record` (`true` to start saving, `false` to stop), `history_clear` `true`, without an `action` | State `lockin.history_s`, `lockin.history_recording` and the other `lockin.history_` fields |
| Output-to-input offset | message `delta`: `action` `measure` with `level_db` (dBFS, −60 to −6), `seconds` (0.1 to 2), `outputs` (a mask, 0 for all) and `input`; or `action` `set` with `frames` | State `delta`: `frames`, `source`, `measuring`, `quality` and `message` |

: The Lock-in page's messages and their results. A demodulator's settings that the message leaves out keep their
values. {#tbl:lockin-page-rest}

```json
{"type": "lockin", "action": "set", "index": 0, "rate": 100, "means": 2,
 "settings": {"input": "single", "a": 0, "ref": "generator", "ref_index": 0, "harmonic": 1,
              "phase_deg": 0, "poles": 4, "tau": 0.1}}
```

The replies come in the answer's `replies` under their paths, since the gateway waits for the engine's answer to each
command. Two can end later. Auto phase sets the offset at once when the demodulator has enough settled outputs in
hand, and the reply says so; otherwise, as right after a Set, the reply says that it waits ("demodulator 1: Auto
phase averaging the newest 10 time constants, S s left"), and the outcome comes later, in the state alone: the new
offset in `lockin.demods.0.phase_deg` with the reply "phase offset set", or "Auto phase cancelled: …", in
`lockin.messages.demod`, which a program reads with `GET /api/v1/state?field=…`. The offset's measurement answers
"measuring: a noise burst plays" under `delta.message` and ends when `delta.measuring` turns `false`, its result in
`delta.frames` and `delta.message`. `wait=` waits for neither. Clear CSV, which the page asks to confirm, deletes the
history at once when a program sends `history_clear`.

### Reading the outputs {#sec:lockin-page-rest-outputs}

**The snapshot** `lockin` holds, for each demodulator `demods[J]`, the flags `enabled`, `settled`, `overload` and
`ref_missing`; `x`, `y` and `r` in FS rms, or as a ratio with Ratio to; `phase` in radians; the statistics `mean_x`,
`mean_y`, `std_x` and `std_y`; `ref_hz`, the reference's frequency times the harmonic; `tau`, `poles`, `enbw` and
`rate`; `index`, the capture index of the output; and `cal`, the factor that turns full scale into volts, as
`[re, im]`, or `null`. Each PLL `plls[P]` holds `enabled`, `locked`, `freq_hz`, `phase_err` (rad rms), `amplitude`
(FS rms), `bandwidth`, `channel` and `locked_s`; with the feedback, `fast` and `ctl` hold the fast demodulators and the
controller. A value that is not a number reads `null`. A demodulator's output is settled, `settled` true, once the
settling time has passed after its Set, a Restart, a retune or a change of the means.

**The frames** `lockin_stream` (kind 4) carry every output since the last frame, after the header of
[@sec:main-page-rest-routes]: 24 channels of 32-bit floats, `x0` the time of the first output in seconds and `dx` one
over the output rate.

| Channels | Content |
|---|---|
| $2j$, $2j + 1$ for $j = 0$ to 7 | X and Y of demodulator $j + 1$, in FS rms or as the ratio with Ratio to; NaN while it is off and for its first outputs after a change of the output rate |
| 16 to 19 | PLL 1: the frequency in two parts, $f_\mathrm{hi}$ and $f_\mathrm{lo}$, whose sum is the frequency in Hz; locked (1 or 0); the phase error (rad rms) |
| 20 to 23 | PLL 2, the same |

: The channels of the lock-in's frames. {#tbl:lockin-page-rest-frames}

Since the program's page keeps only the newest frame, a program that polls `lockin_stream` misses the outputs of the
frames between its requests. A record without gaps is the history that the gateway keeps whatever the views
([@sec:lockin-page-history]): `GET /api/trace/lockin_stream.csv` gives it as the strip chart's Save CSV link does,
with the columns `time_s`, `X1`, `Y1` and on for each demodulator with a value, the PLLs' frequency, lock and phase
error, and the outputs in volts where a calibration gives a factor. `GET /api/trace/lockin.csv` gives the readout
table's snapshot. These two routes are outside `/api/v1/` and their answers carry no `Access-Control-Allow-Origin`.

The page computes the rest from these values: R (dB) as $20\log_{10}(\sqrt 2\,R)$ in full scale, θ in degrees, the
state's word, the units in volts and pascals from `cal` ([@sec:lockin-page-units]), and the strip chart's R and θ,
the X-Y plot and the phasors from X and Y.

```python
import json
import math
import time

# post() and trace() as in the program of the main page's chapter
post({"type": "views", "lockin": True, "scope": False, "spectrum": False, "spectrogram": False, "readout": False})
try:
    post({"type": "tone", "on": True, "freq_hz": 1000, "dbfs": -20})  # the reference: tone 1
    answer = post({"type": "lockin", "action": "set", "index": 0, "rate": 100, "means": 2,
                   "settings": {"input": "single", "a": 0, "ref": "generator", "ref_index": 0,
                                "harmonic": 1, "phase_deg": 0, "poles": 4, "tau": 0.1}})
    said = answer["replies"].get("lockin.messages.demod", "")
    if "refused" in said:
        raise RuntimeError(said)
    seq, deadline = answer["sequences"].get("lockin", 0), time.monotonic() + 30
    while True:  # until demodulator 1 has settled after its Set
        if time.monotonic() > deadline:
            raise RuntimeError("demodulator 1 did not settle within 30 s")
        got = trace("lockin", after=seq, wait=2)
        if got is not None:
            seq, demod = got[0], json.loads(got[1])["demods"][0]
            if demod["enabled"] and demod["settled"]:
                break
    print(f"R = {demod['r']:.6g} FS rms, θ = {math.degrees(demod['phase']):.2f}° at {demod['ref_hz']:.3f} Hz")
finally:
    post({"type": "tone", "on": False})
    post({"type": "views", "lockin": False, "scope": False, "spectrum": False, "spectrogram": False,
          "readout": False})
```

## What spoils a lock-in measurement {#sec:lockin-page-pitfalls}

- **A source on another clock, read with a fixed oscillator.** At 1 kHz and 50 ppm the source lies 0.05 Hz off, so that
  X and Y turn once every 20 s, and four poles of 1 s pass only 0.83 of it, 1.6 dB low. Use a PLL reference, or a ratio
  to another demodulator on the same source.
- **Two devices with a generator reference.** The offset drifts at $\epsilon f_s$ frames a second for a rate difference
  $\epsilon$, and the phase walks at $360° \times h f \epsilon$ a second: 3.6° a second at 1 kHz for 10 ppm.
- **An error in the offset.** Half a frame at 48 kHz turns the phase by 3.75° at 1 kHz and 37.5° at 10 kHz. Auto phase
  hides it at one frequency only.
- **An offset measured through the device under test** takes the device's own delay out of its phase; measure it
  through a cable.
- **A stale offset** after either stream reopened.
- **Phase that is not a delay.** An AC-coupling high-pass leads by $\arctan(f_\mathrm{hp}/f)$: at 20 Hz, 5.7° for a
  2 Hz corner and 45° for a 20 Hz corner.
- **A difference input with mismatched gains** rejects the common signal only to $20\log_{10}(1/\epsilon)$ for a gain
  mismatch $\epsilon$: 38.7 dB for gains matched to 0.1 dB.
- **Overload.** A sample at 0.999 of full scale or more marks the demodulator "overload" for a while.
- **Breaks in the capture** restart every filter and break the PLLs' lock; frames lost in a dropout shift a
  generator-referenced phase for good, by 45° at 1 kHz for 24 frames at 192 kHz.
- **The term at twice the frequency** at a low reference frequency, with too few poles or too short a time constant:
  four poles of 0.1 s leave it 88 dB down at 10 Hz, two poles only 44 dB ([@sec:lockin-filters]).
- **A synchronous mean at a harmonic** with Periods averaged not a multiple of the harmonic lets the fundamental leak.
- **Statistics read too optimistically** when the outputs lie closer than the settling time.
- **Windows' input processing** on a shared input alters what the lock-in reads; the lock-in reads the input before the
  Filters page's input filter.
- **A slow page** loses outputs, which leave gaps in its chart; the gateway's history for Save CSV keeps them.
- **The Impedance page's spot mode** takes demodulators 7 and 8 while it runs.
