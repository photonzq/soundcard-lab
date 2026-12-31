# The frequency response (FRA) {#sec:fra-page}

The FRA page, at `/fra`, measures a device's frequency response: the gain and the phase of its output against its input,
at each frequency of a band. It plays a stimulus on the outputs chosen and records the device's response on one input,
or on two inputs when a reference is recorded beside the response. It measures in one of two ways: the stepped sine,
which plays one frequency at a time and reads each with a demodulator, and the impulse methods, which play a sweep, a
periodic noise or a maximum-length sequence and divide the response's spectrum by the stimulus's, or record what follows
an external trigger, which with one input is the impulse response itself. With two inputs the stepped sine gives three
estimates of the response at each frequency: $H_1$ and $H_2$, the estimates of dual-channel FFT analysis, and
$H_\mathrm{r}$, the ratio of the two inputs' amplitudes at the step's frequency, which noise on the response does not
bias and noise on the reference biases far less than it biases $H_1$ ([@sec:fr-stepped-two]). A device that something
else excites, such as a shaker on another generator or a structure struck with an impact hammer, is measured without
playing anything, from two inputs whose reference carries the excitation ([@sec:fra-page-external]): the Stepped sine
with every Stimulus output unticked averages the two inputs segment by segment until Cancel, and the External trigger
with more than one hit averages one record per hit, either giving $H_1$, $H_2$ and the coherence at every FFT bin of
the band. [@sec:freq-response] derives what each part computes and [@sec:curve-fit] the curve fit; this chapter is
about the page.

The side column on the left holds, from the top, the **Measurement setup** panel, the **Measurements** list, the
**Limits** panel and the **Impulse gate** panel, the last while Method is Impulse response and an impulse has arrived.
The plots column on the right holds, under a result bar: **Impulse response**, the newest impulse, while Method is
Impulse response; **Magnitude** and **Phase**, always; **Group delay** when ticked; the **Loop plot** when chosen;
**Coherence** for a stepped sine with two inputs and for a device excited from elsewhere; **SNR**; **Stimulus level**
for the automatic level; **Distortion**; **Room acoustics** and **Speech intelligibility (STI)**, while the newest
impulse's measurement is the one picked last; and **Time response**. For a stepped sine with two inputs the Magnitude,
Phase and Group delay plots draw $H_1$ solid, $H_2$ dashed and $H_\mathrm{r}$ dotted, which the cursor's readout
names; a device excited from elsewhere has no $H_\mathrm{r}$, which needs the program's own sine to fit the two inputs
against. Coherence, SNR, Stimulus level, Distortion, Room acoustics, STI and Time response fold to their heading with
the minimize button in their corner, and stay folded across reloads; the others do not fold. A movable separator lies
between the two columns: dragging it moves a guide line, a release applies it, the arrow keys move it by 16 pixels,
and a double click or Home restores the usual width of 320 pixels. In a window 720 pixels wide or narrower, the side
column moves above the plots.

![The FRA page after a stepped sine through an RC network wired from output 1 to input 1 of a USB interface at 192 kHz,
from 100 Hz to 60 kHz with Normalize at 1 kHz, the automatic level and the automatic refinement (#1, picked last), and
its curve fit added to the list (#2), the fit's response dashed over it. Below the network's corner the gain rises
20 dB a decade, from −20.01 dB at 100 Hz to +34.49 dB at 60 kHz relative to 1 kHz, where it was −23.52 dB. The phase
leads by 94.1° at 100 Hz and, taken relative to the delay that the alignment kept, rises to 355° at 60 kHz. The SNR,
Stimulus level and Distortion plots show the measurement picked
last.](figures/ch09_page.png){#fig:fra-page width=100%}

The gateway holds the measurement's settings, so that every window of one gateway shares them and a preset saves them:
the method, the stimulus, the inputs and outputs, the band, the levels, the timing, the gate, the automatic
refinement, the automatic level, the curve fit's setup and the STI's levels, apart from a recording's name. The browser
keeps the rest: the Units, the measurements list
in the browser's own database, the limits, the plots' view choices and the curve fit's tables. The list is kept per
browser until a measurement is deleted, and a preset does not carry it.

## Setting up a measurement {#sec:fra-page-setup}

The **Measurement setup** panel opens with a line that names the streams, for example "Speakers → Microphone array
(shared raw), 48000 Hz", or says what is missing, such as "No output stream running: open it from Scope and spectrum.",
in the error colour. Its grid shows the fields that the chosen method uses, and hides and disables the others
([@tbl:fra-setup]). The whole grid is disabled while a measurement runs.

| Field | Default | Choices or limits | Used by |
|---|---|---|---|
| **Method** | Stepped sine | Stepped sine, Impulse response | all |
| **Stimulus** | Logarithmic sweep | Logarithmic sweep, Linear sweep, Periodic white noise, Periodic pink noise, Periodic speech-shaped noise, MLS, External trigger | impulse methods |
| **Inputs** | Single channel | Single channel, Two channels | all |
| **Stimulus outputs** | output 1 | one tick box per output; none ticked, nothing played ([@sec:fra-page-external]) | all but External trigger |
| **Response input** | input 1 | the active inputs | all |
| **Reference input** | input 1 | the active inputs | two inputs |
| **Normalize at 1 kHz** | ticked | | stepped sine with an output, one input |
| **Start (Hz)**, **Stop (Hz)** | 100, 10 000 | above 0; Stop above Start and below half the rate | all |
| **Log-spaced points** | 20 | at least 2 | stepped sine with an output |
| **Level set as** | Peak | Peak, RMS | periodic noises and MLS |
| **Stimulus peak (dBFS)** | −24 | at most 0, in steps of 0.5 dB | all with an output but External trigger |
| **Settle (ms)** | 70 | at least 5 | stepped sine with an output |
| **Minimum dwell (ms)** | 240 | above 0 | stepped sine; with no output, the segment |
| **Delay (ms)** | 0 | from 0 to below one segment | stepped sine with no output |
| **Automatic refinement** | off | gear: its rule | stepped sine with an output |
| **Align time (s)** | 1 | at least 0.1 | stepped sine with an output, one input |
| **Sweep (s)** | 2 | above 0 | the two sweeps |
| **Sequence order** | 15 | 4 to 19 (5 to 19 for the MLS) | periodic stimuli |
| **Periods averaged** | 4 | 1 to 65 535 | periodic stimuli |
| **Trigger timeout (s)** | 10 | above 0 | External trigger |
| **Trigger level (FS)** | 0.05 | $10^{-5}$ to under 1 in size; the sign picks the slope | External trigger |
| **Decay tail (s)** | 1 | above 0 | the sweeps and External trigger |
| **Hits averaged** | 1 | 1 to 65 535; from 2, two inputs | External trigger |
| **Window time constant (s)** | 0 | 0 or more; 0 for none | External trigger, from 2 hits |
| **Excite below Start (oct)**, **Excite above Stop (oct)** | 0, 0 | 0 to 4 | impulse methods but External trigger |

: The Measurement setup's fields, their defaults and limits, and the methods that use them. {#tbl:fra-setup}

Start, Stop, the Trigger level and the curve fit's band and frequency scale take the SI prefixes M, k, m, u and n as
the main page's fields do ([@sec:main-page]): 20 followed by **k** reads 20000.

![The Measurement setup panel of [@fig:fra-page], under the line that names the streams: the stepped sine from 100 Hz
to 60 kHz on output 1 and input 1, Normalize at 1 kHz and Automatic refinement ticked, and the level field reading Auto
for the automatic level; below Run, the delay that the run's alignment kept. With six outputs the row of their boxes
runs past the column's edge.](figures/ch09_setup.png){#fig:fra-setup width=35%}

**Method and stimulus.** The stepped sine plays one test frequency at a time, spaced evenly in $\log f$ from Start to
Stop, waits the Settle time and measures for the Minimum dwell or 16 periods of the frequency, whichever is longer
([@sec:fr-dwell]). The impulse methods play the Stimulus chosen over the band. The two sweeps last about Sweep (s),
the logarithmic one rounded so that it stays synchronised ([@sec:fr-impulse]), and are followed by the Decay tail; a
periodic stimulus plays one lead-in period and then the Periods averaged, each of $2^n$ frames for the Sequence order
$n$ ($2^n - 1$ for the MLS). The tooltip of Periods averaged gives the length of the run as set, and its information
bubble two examples: at 48 kHz, 64 periods of order 17 take about 3 minutes, and 1000 periods of order 10 about 21
seconds.
External trigger plays nothing and waits up to the Trigger timeout for the input to cross the Trigger level, rising for
a positive level and falling for a negative one; it records from 0.1 s before that sample, the time zero, to the Decay
tail after it ([@sec:fr-impulse]). Given more than one hit, it averages them ([@sec:fra-page-external]).

**Inputs.** With one input, the reference is the stimulus itself and the gain is the response over the stimulus as
played: for the impulse methods the stimulus as the output rendered it, placed on the input's time line by the streams'
time stamps, and for the stepped sine the tone generated, with the path's delay taken out by the delay that Align delay
kept or that the run's own burst found. With **Two channels**, the
stimulus is routed to the Reference input and the device's output to the Response input, and the gain and phase are
the Response input's relative to the Reference input's, which removes the output's own response and any delay outside
the device ([@sec:fr-stepped-two]). Choosing Two channels with equal inputs moves the Response input to the next
channel.

**Stimulus outputs.** The tick boxes choose the outputs that play the stimulus, at once and for every page: the
Generator page shows the same choice in its row "FRA stimulus". A note under the buttons names other signals that the
chosen outputs play, for example "Output 1 also plays the tone generator: a run's response would contain it.", since a
response recorded through them would contain those signals too. With every box unticked the Stepped sine plays
nothing and averages the two inputs ([@sec:fra-page-external]).

**Normalize at 1 kHz.** With one input and the stepped sine, the engine measures a step at 1 kHz where 1 kHz is not
one of the points, last and not shown when 1 kHz lies outside Start to Stop, and the gateway divides the gain at every
point by the gain at 1 kHz, which so reads 0 dB; the phase stays as measured, since a phase divided by its
1 kHz value would turn by one angle at every frequency, which no real system does ([@sec:fr-gate-norm]). The
measurements list can also switch the normalisation of any measurement afterwards ([@sec:fra-page-list]).

**The level.** **Stimulus peak (dBFS)** sets the stimulus's peak against full scale. For the periodic noises and the
MLS, **Level set as** RMS sets instead their rms level as a sine's,
$\mathcal{L}_\mathrm{rms} = 20\log_{10}(\sqrt 2\,x_\mathrm{rms})$ after AES17, and the label then reads "Stimulus RMS
(dBFS)". Their peaks lie about 8.5 to 9 dB above that level for the noises of order 14 and 3.01 dB below it for the MLS,
and the run refuses an rms level whose peak would pass the engine's level limit ("Peak above the level limit."). In
dBFS, a positive entry is taken as its negative. Under a **Units** choice in volts or pascals, the field reads "Stimulus
level (dBV)", or "Stimulus level (dBu)" under Volts (dBu, V), the sine's rms at the connector of the lowest-numbered
output ticked, through that output's calibration factor $K$ in V/FS:
$\mathcal{L}_\mathrm{dBV} = \mathcal{L}_\mathrm{dBFS} + 20\log_{10}(K/\sqrt 2)$, and 2.2185 dB more in dBu; an output
without a factor keeps "Stimulus peak (dBFS)". Noise and the MLS set by their peak stay in dBFS. The field keeps its
value in dBFS, so that a change of the units or of the first output re-expresses it without changing what is played.

**Units** offers "Full scale (dBFS, FS)", "Volts (dBV, V)", "Volts (dBu, V)" and "Pascals (dB SPL, Pa)", each where
the calibration in force has the factors it needs. Under volts the gain is in V/V: the response input's factor over the
output's (over the reference input's with two inputs); under pascals in Pa/V. A gain without a factor stays in FS/FS,
and its axis says "dB re FS/FS". The phase, the group delay, the coherence, the distortion and a normalised gain do not
change with the units. The icon beside the result bar explains the factors in force, for example "Input 1, 0.7071 V/FS
(its K) over output 1, 1.000 V/FS (its K): -3.01 dB on the gain in FS/FS. Calibration NAME.", with the name of the
calibration in force.

**Measure on the filtered input**, offered while the Filters page has an input filter set, reads the input after the
filter and divides the measured gain and phase by the filter's response, or by the ratio of the two inputs' filters,
so that the result is the device's alone; each harmonic is corrected by $\lvert F(f)\rvert/\lvert F(kf)\rvert$, and
for the impulse methods the gated response is divided. A line in the accent colour under the tick box, "Measured on
the filtered input; gain and phase divided by the filter's response.", says so while the measurement shown was measured
that way.

**Excite below Start and above Stop.** The impulse methods play their stimulus only over Start to Stop by default, and
a gated response then reads 3 to 5 dB low at its first and last points. With one octave below Start and half an octave
above Stop, the top end reads true and the bottom end within about 0.5 dB; the grey shading on the Magnitude and Phase
plots shows where the gate still moves a response ([@sec:fr-gate-norm]). The wider band costs a little signal-to-noise
ratio, 0.9 dB for 50 Hz to 14 kHz instead of 100 Hz to 10 kHz, and excites the device below Start: a tweeter measured
from 2 kHz with one octave below receives energy down to 1 kHz.

## Running a measurement {#sec:fra-page-run}

**Run** checks the fields first and names a field out of its limits. It refuses "Choose different reference and
response inputs." and "Stop frequency must be above start frequency.", and, in the engine's own words and only for the
fields the method uses, a Start, Minimum dwell, Sweep, Trigger timeout or Decay tail of 0 ("Start: above 0 Hz.",
"Minimum dwell: above 0 ms.", "Sweep: above 0 s.", "Trigger timeout: above 0 s.", "Decay tail: above 0 s.") and a
trigger level under $10^{-5}$ FS in size ("Trigger level: 1e-5 to 1 FS."); then it starts the measurement. A
message of these goes once its field is corrected. It is disabled while the
FRA is not available, while a measurement runs, when the output and input rates differ ("Rates differ: output X Hz,
input Y Hz.", in the caution colour), except for External trigger, which plays nothing, and with two inputs on fewer
than two capture channels ("Two capture channels are
required."). Enter in a field does not start a run. **Cancel** stops the measurement and keeps what it measured; the
header's **Stop output** also ends it, as cancelled.

**Align delay**, for the stepped sine with one input, plays a burst of noise at the stimulus peak for the Align time
and keeps the delay it finds between the output and the Response input ([@sec:fr-stepped-one]). Its line reads "No
delay kept: the next stepped run aligns first." or, for example, "Delay kept: 12.874 ms (617.95 frames), quality 0.412,
14:03:27", and **×** forgets the delay kept. A stepped run with one input uses the delay kept and plays no burst of its
own, so that it starts about 0.35 s sooner; without one it plays a burst of 0.35 s first and keeps the delay it finds.
The delay belongs to the two streams and is kept until either reopens: a run on another output, another Response input
or the filtered input uses it as it is, so align again after changing the path. The burst counts as found when the
correlation's peak has the quality $q \ge 6/\sqrt N$ for a burst of $N$ frames, about a signal 31 dB below the noise
for 1 s at 48 kHz. The Sweeps page shares the delay and the Align time.

**The message line** under the buttons says what the run does: "Aligning output and input." for the stepped sine,
"Waiting for excitation." for the sweeps and the periodic stimuli, "Waiting for external trigger.", then "Measured N
of M steps." (with Normalize at 1 kHz, M counts the 1 kHz step too where 1 kHz is not one of the points), "Averaged N
of P periods, about T left.", or "Recording the response." followed by "Computing the impulse response.". A finished
run says nothing there, since the result bar describes it, unless points lacked a signal: "N points had insufficient
signal.", in the caution colour. A failed run gives its reason in the error colour, and a cancelled one says
"Measurement cancelled." in the ordinary colour, each with what was kept: "The N points measured are kept." or "The
average of the N periods measured is kept." The header's status line reads "measuring" while this page's run is
under way. While the Impedance page measures, the line reads "The Impedance page is measuring (run N); its result is
on that page." and Run stays disabled.

The engine refuses a start it cannot run, with a reason on the message line. The common ones are "Stop must be below
Nyquist.", "Stimulus above the level limit.", "Peak above the level
limit.", "Input and output rates differ.", "Choose two different inputs.", "Too many points for the range.", "Rate too
low to normalize.", "Dwell too long for the buffers.", "Sweep too long for the buffers.", "Period too long for
buffers.", "Too many points for auto level.", "Auto level needs a reference." and "Generator busy: try again.". A run
can end with "No alignment signal found." (the burst was not heard: raise the level or lengthen the Align time),
"Input clipped: lower the level.", "The 1 kHz point was too weak.", "The response was too weak.", "External trigger
timed out." or "No usable response detected."; Align delay ends with "Delay aligned.".

## Excitation from elsewhere {#sec:fra-page-external}

The page can measure a device that something else excites, playing nothing itself, in two ways
([@sec:fr-external]): with the Stepped sine and every Stimulus output unticked, the run averages the two inputs
segment by segment until Cancel; with the External trigger and more than one hit, it averages one record per hit, as
an impact hammer is used. Both need **Two channels**, the Reference input carrying the excitation (a shaker's drive or
its force, a hammer's force), and neither needs an output stream.

**No output ticked.** Unticking every box under Stimulus outputs, here or in the Generator page's row "FRA stimulus",
is kept as the setting for every page, and a line under the boxes reads "No output ticked: the run plays nothing and
averages the two inputs.". The Stepped sine then drops the fields that act on its own stimulus (Normalize at 1 kHz,
Log-spaced points, Stimulus peak and the automatic level, Settle, Automatic refinement, Align time and Align delay)
and shows **Delay (ms)**. The Minimum dwell sets each segment, rounded up to a power of two of samples, at most 262 144
(5.461 s at 48 kHz): 100 ms at 48 kHz gives segments of 8192 samples and bins 5.859 Hz apart, and the longer the
segment, the finer the bins and the fewer the segments a minute. The Delay is how long the response lags the
reference, for example a sound's 2.9 ms per metre of air; the run delays the reference by as much, which keeps the
coherence from falling by [@eq:fr-x-delay]. With one input the line above Run reads "No output ticked: choose a
reference input." and Run is disabled. The Impulse response's other stimuli have nothing to play on, and the line
reads "No output is ticked: use the Stepped sine or External trigger.". Ticking an output brings the fields back.

While the run averages, the message line reads, for example, "Averaged 37 segments; Cancel ends the run with the
average.", the progress bar runs without a value, and the plots take the average so far about four times a second, or
less often for a table of thousands of bins. **Cancel** ends the run and keeps its average as a complete
measurement.
A break in the input drops the segment being filled and a segment in which an input reaches 0.999 FS is left out,
and the result bar counts both; an input that delivers nothing for 3 s ends the run, "The input stopped: the average
so far is kept.". The engine refuses "Dwell too long: segments hold at most 262144 frames.", "No FFT bin between Start
and Stop: lengthen the dwell." and "Delay: from 0 to below a segment's length.".

**Hits averaged.** With the External trigger, **Hits averaged** sets how many hits go into the average: 1 records one
hit and shows its impulse response, as before ([@sec:fr-impulse]); from 2 the run averages the hits at every FFT bin.
The trigger is then looked for on the Reference input, the force, and each record runs from 0.1 s before the hit to
the Decay tail after it, so that a hit must wait until the record before it has ended. The message line reads "Waiting
for hit 3 of 5." and "Recording hit 3 of 5.". A record that holds a second hit, the force at the Trigger level again
after its pulse, or an input at 0.999 FS is left out and counted, and the next hit is waited for. The Trigger timeout
counts again from each hit; with hits averaged, a timeout ends the run with them, "Trigger timed out: the hits so far
are kept.", and Cancel keeps them too. **Window time constant (s)** weights the response of each hit by
$e^{-t/\tau_w}$ from the hit on, so that a lightly damped structure dies away within the Decay tail; every mode then
reads more damped by [@eq:fr-x-window], and 0, the default, applies no window. A fifth of the Decay tail is a start.
The engine refuses "Averaging hits needs a reference input.", "Window time constant: 0 s or more." and "Decay tail
too long to average hits." (a record of at most 262 144 samples, a tail of at most 5.36 s at 48 kHz).

**The result.** An external measurement is a two-input stepped result with one value per FFT bin, drawn as lines
without markers: H1 and H2, the coherence and the SNR of the average ([@eq:fr-x-snr]), with no distortion or drive.
The result bar reads, for example, "Measurement 26 · no output, running free · Input 1 / Input 2 · 186 segments of
170.7 ms, worth 176.3 · bins 5.859 Hz apart · delay 2.500 ms · 2 left out · 1 break", where "worth" is the number of
independent segments the overlapping ones amount to ([@eq:fr-x-equivalent]); a run of hits reads "external trigger,
hits averaged" with "4 of 4 hits" and "response window 0.2 s". The list, the plots' views, the exports, the limits and
the curve fit take it as a stepped measurement. For hits averaged with a window, the curve fit's table adds "Q, window
out", each root's Q with the window's added damping taken out ([@sec:fra-page-fit]).

**An impact test, step by step.**

1. Connect the hammer's force transducer to one input and the response sensor to another, each through its
   conditioning, and choose **Two channels** with the force as the Reference input.
2. Choose Impulse response, Stimulus External trigger, Start and Stop over the band of interest, a Trigger level
   above the force input's noise, positive or negative as the force reads, and a Decay tail long enough for the
   structure's ringing to die away or for the window to bring it down.
3. Set **Hits averaged**, for example 5, and **Window time constant (s)**, 0 for none or about a fifth of the Decay
   tail for a lightly damped structure.
4. Press **Run** and hit the structure once for each "Waiting for hit k of 5.", letting each record end first.
5. Read the coherence at the resonances: near 1 when the hits were consistent. A double hit or an overloaded record
   is left out and counted on the result bar.

## The measurements list {#sec:fra-page-list}

Every measurement is kept in the **Measurements** list, in this browser, newest first, until it is deleted. A row reads
"#N stepped|impulse|stored · In R[/F] · HH:MM", with the date before the time when it is not today's, "· measuring"
while it runs and "· incomplete" for a run that ended early, its colour square, a ✓ while it is shown, and the marks
"1k Norm" and "Ref". A click on a row shows or hides it. The measurement that a click showed last, the one picked last,
is outlined, and the result line, the Coherence, SNR, Distortion and loop plots, the limits and the buttons act on it;
hiding it passes the outline back to the one picked before. A new measurement is shown alone and picked. An imported
file reads "#N imported · NAME · HH:MM", and a curve fit's entry "#N fit of #M, 201.6 to 446.1 Hz · HH:MM", with
"table 1" or "table 2" in place of "fit of #M" for a free table's model and " relative to #R, times #R" after the band
for a fit made relative to a reference. The buttons under the list act on the measurement picked last
([@tbl:fra-buttons]).

| Button | What it does |
|---|---|
| **Import…** | adds a response from an FRD, CSV or text file to the list |
| **Delete** | deletes the measurement picked last for good, and its curve fits |
| **Ref** | marks it as the reference, against which every other measurement is drawn |
| **1k Norm** | shows it normalised at 1 kHz, or as measured |
| **Save** | saves it as CSV |
| **Save norm.** | saves its gain and phase relative to the reference |
| **Save .m**, **Save .py** | saves it, with its curve fit, as a MATLAB or Python script |
| **Fit…** | opens the curve fit of poles and zeros ([@sec:fra-page-fit]) |
| **Save harm.**, **Save room**, **Save STI** | saves a sweep's harmonics, the room parameters or the STI, when it has them |

: The buttons under the measurements list. {#tbl:fra-buttons}

![The Measurements panel of [@fig:fra-page]: the stepped sine #1, picked last (outlined), and its curve fit #2, which
Add to the list named "fit of #1, 100 Hz to 60 kHz", each with its colour square, the ✓ of a measurement shown and
the 1k Norm mark. Save norm. waits for a reference, and the buttons of a sweep's harmonics, room and STI are left out
for measurements that have none.](figures/ch09_list.png){#fig:fra-list width=40%}

**1k Norm** divides the gain of a measurement shown by its gain at 1 kHz, its 1 kHz point or a value interpolated
between the points either side ([@sec:fr-gate-norm]); the phase stays as measured. A run measured with Normalize at
1 kHz is shown as measured when the switch is off. A measurement that cannot be normalised says why, for example "#3
covers 2 kHz to 20 kHz, not 1 kHz: not normalized". The result line adds "· gain normalized at 1 kHz", and
"(interpolated)" for a value between two points.

**Ref** draws every measurement shown against the reference: the magnitude in "dB re Ref", or "× Ref" with the linear
scale, the phase in "° re Ref" and the group delay of the phase difference. The reference is interpolated in dB and in
unwrapped degrees, linearly in $\log f$, and gives no value outside its span, which the note line says in the caution
colour: "Ref #2 covers only 200 Hz to 5 kHz". The limits and the loop margins are not drawn while a reference is marked.

**Files.** Save writes `fra-N.csv` (`fra-N-gated.csv` for an impulse measurement, though an imported one keeps
`fra-N.csv`, and `-partial` for an incomplete run),
with the time it was written in its first lines and the columns `frequency_hz,gain_db,phase_deg` (normalised:
`relative_gain_db`), with two inputs `h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence` and, for a run that has
$H_\mathrm{r}$, `hr_db,hr_phase_deg`, then the distortion, the `snr_db`, the automatic level's drive and mark, and,
under volts or pascals, the gain in dB re 1 V/V or 1 Pa/V with the calibration's name, for $H_1$, $H_2$ and
$H_\mathrm{r}$ with two inputs and not for a normalised gain.
Save norm. writes `fra-N-re-M.csv` with the gain in dB and as a ratio and the phase, each relative to the reference
M. Save harm. writes `fra-N-harmonics.csv` with the THD and the 2nd to 5th harmonics and their noise floors, Save
room `fra-N-room.csv` and Save STI `fra-N-sti.csv`. The Impulse gate's Save WAV writes the impulse response as a
32-bit floating-point WAV with a cue at time zero.

**Import…** reads an FRD file (frequency, dB, degrees), this page's CSV, or a text file of frequency, dB and an optional
phase, its fields separated by semicolons, commas or white space, with lines starting `#`, `*` or `;` taken as comments;
a decimal comma is refused, and a file holds 2 to 200 000 points. A file without a phase gets the minimum phase of its
gain, which the gateway computes, so that the gateway must be connected. The note line says "Imported NAME as #N: P
points, F1 to F2", or why not, for example "Not imported: NAME: line 7 writes a decimal comma: the reader takes a
decimal point". The file picker offers .frd, .csv, .txt and .dat files; an impedance's ZMA file belongs to the
Impedance page.

**Limits.** **Load…** reads upper and lower limits of the magnitude from a CSV file of lines "frequency, upper, lower"
in dB of the gain's unit, an empty field or "-" meaning no limit, the frequencies rising from line to line; between two
lines a limit runs straight in dB against $\log f$ ([@sec:fr-limits]). The verdict uses the measurement picked last,
its unsmoothed gain at each measured frequency: "Limits NAME: pass, 20 points" in the success colour, or "Limits NAME:
fail at 3 of 20 points, worst 1.25 dB above at 8.000 kHz" in the error colour, the failing points circled. The limits
stay in this browser until **Clear**.

## The plots {#sec:fra-page-plots}

**Magnitude** shows the gain in dB of its unit, or linear with **Scale** on Linear, and **Smoothing** from 1/24 to 1/1
octave averages the magnitude as a power mean over the band, and the group delay linearly with the same weights; the
phase is not smoothed. Each measurement shown
is drawn in its colour, the one picked last on top: the stepped sine with dots, with two inputs its $H_2$ dashed with
hollow dots and its $H_\mathrm{r}$ dotted with hollow squares ([@sec:fr-stepped-two]), and the impulse methods as
lines. The automatic range shrinks to 0.2 dB when a response is that flat, so that
its ripple shows.

**Phase** is positive where the response leads. With one input the path's delay is removed, so that a pure delay shows
flat; with two inputs it is the Response input's phase relative to the Reference input's; for the impulse methods it is
relative to the time zero or to the peak, as the gate chooses. It is unwrapped by default, and **Wrap at ±180°** wraps
it. **View** shows the phase as measured (Measured), with the minimum phase dashed beside it (Meas. + min), the minimum
phase alone (Minimum), which the gateway computes from the magnitude by Bode's integral, or the excess phase, the
measured less the minimum (Excess); the Group delay plot follows it. **Group delay** adds the plot of the delay
$-\mathrm{d}\varphi/(360°\,\mathrm{d}f)$, with the phase in degrees, in ms, µs or s ([@sec:fr-margins]).

**Coherence** shows $\gamma^2$ of a stepped sine with two inputs, from four segments of each point's record: with so
few segments it is biased upwards, and two unrelated signals read about 0.25 ([@sec:fr-stepped-two]). **SNR** shows
each point's signal-to-noise ratio, which rises with a longer measurement and is not the device's own; 20 dB means a
gain uncertain by 0.61 dB and a phase by 4.1°, 40 dB by 0.061 dB and 0.41° ([@sec:fr-snr]). **Stimulus level** shows,
for the automatic level, the drive each point was measured at ([@sec:fra-page-refine]). **Distortion** shows the THD
and the 2nd to 4th harmonics of the stepped sine, or of a logarithmic sweep's harmonic responses with a dashed noise
floor ([@sec:fr-harmonics]); its note says when there are none, for example "No harmonics: the band is less than an
octave.".

The pointer over any plot over frequency picks the nearest point of the measurement picked last on all of them, and
each heading reads the values there, for example "1000.0 Hz, #3 -0.12, #5 H1 -0.10, #5 H2 -0.11 dB". The zoom buttons of
each heading zoom by a rectangle, undo the last zoom and show the whole range; the plots over frequency share one
frequency view. A right-click on a plot gives its picture as on the main page ([@sec:main-page-plots]). On this page
the bar's "Settings:" line gives the measurement picked last, the same on every plot: the result bar's line with the
method, the band, the number of points, a stepped sine's settle, a sweep's tail, an impulse's gate and the sample rate
added, or a file's or a curve fit's own line. Its "Shown:" line names the measurements that plot draws, as the list
names them, with the reference and the curve fit's dashed response, and how the plot is set: the Magnitude's scale,
smoothing, unit, loop margins and limits, the Phase's view and wrapping, the group delay's phase and smoothing, the
harmonics' source, the loop plot's range and critical point, the time response's view, DC and span, the impulse's
gate and view, the room's band and the STI's level sources.

![The Magnitude plot of [@fig:fra-page] as a right-click in its margin exports it. Under the page, the panel and the
moment, the "Settings:" line gives the measurement #1, a stepped sine of 40 points from 100 Hz to 60 kHz at the
automatic level, and the "Shown:" line the fit #2 of the list, #1 and the fit's response dashed, in dB without
smoothing, the gain in FS/FS.](figures/ch09_export_magnitude.png){#fig:fra-export width=100%}

**Loop margins** treats the response as a loop gain: "Unstable at -180°" for a loop gain measured with the loop opened,
"Unstable at 0°" for the ratio across an injection point in a closed loop, which is minus the loop gain. The result line
then gives the phase margin and the gain margin, for example "Phase margin 47.3° at 1.250 kHz, gain margin 12.40 dB at
4.800 kHz", the least of the crossings, with " (the least of N gain and K phase crossings)" when there are several,
and the plots mark them with dotted lines ([@sec:fr-margins]). A stepped sine's response must not turn by 180° or more
between neighbouring points, while the impulse methods' unwrapped phase keeps every crossing, and with Normalize at
1 kHz the 0 dB crossing has no meaning.
**Loop plot** adds a Nyquist plot, the imaginary against the real part on equal scales with the unit circle and the
critical point, or a Nichols plot, the gain in dB against the phase, and its **Range** shows All points, ±2, ±5 or
±20. The line under either plot gives the nearest approach to the critical point and the sensitivity peak, for example
"Nearest to −1: 0.500 at 1.250 kHz, sensitivity peak 6.02 dB", and the plot's information bubble adds that 6 dB is a
usual limit. **Nyquist…** opens a separate pop-up that
draws every measurement shown, and the curve fit's response, with an optional colouring by frequency.

**Time response** shows, as its **View** chooses, the Step response or the Impulse response of every measurement shown
and of the curve fit's model: for the newest impulse from the impulse measured; for the stepped sine, another impulse
measurement or a curve drawn relative to the reference by an inverse transform of the response interpolated onto a
uniform grid, with **DC** Hold or Taper (AC) setting what is assumed below the lowest frequency measured; and for a fit
exactly, from its poles and zeros, at 4000 points across the window ([@sec:fit-tables]). The measured curves come four
times as finely as the measurement's sample rate: the gateway pads the spectrum with zeros to four times its length
before the inverse transform, and the newest impulse's in the same way, which shows the response between the samples
without changing it ([@sec:fr-gate-norm]). The **Impulse response** panel above still shows the impulse's samples as
measured. **Span** runs from 1 to 500 ms, 50 by default. Its line gives,
for the step response, the final value, the rise time from 10 to 90 % and the overshoot, and for the impulse response
its peak in 1/s and any feedthrough; **Save CSV** writes the curves.

## The impulse, the gate and the room {#sec:fra-page-impulse}

**Impulse response** shows the measured impulse, the gate shaded between two lines and the peak marked; **Full
record** and **Fit gate** switch between the whole record and the gate with 10 ms either side. For a logarithmic
sweep, dashed lines labelled H2 to H5 mark where the harmonic responses lie, ahead of the linear response H1 in time
([@sec:fr-harmonics]); the gate should stay clear of them. With the default sweep, H2 lies 298 ms ahead of the peak,
while a sweep of 0.5 s from 20 Hz to 20 kHz brings it to 35 ms.

![The Impulse response panel after a logarithmic sweep of 2 s from 100 Hz to 10 kHz at −24 dBFS, through a laptop's
speaker and its microphone in a room: the peak 9.46 ms after the time zero, marked H1, and the default gate shaded from
5 ms before the peak to 50 ms after it.](figures/ch09_impulse.png){#fig:fra-impulse width=100%}

The **Impulse gate** panel sets the part of the impulse that the response is computed from: **Start (ms)** and **End
(ms)** relative to the time zero, **Taper per edge (ms)**, a raised-cosine fade at each end, and **Phase relative to
peak**, which takes the phase relative to the peak instead of the time zero. **Apply gate** computes the gated
response, which replaces the plots' curve; the gate's edges can also be dragged on the impulse plot, and releasing one
applies the gate. The first measurement's gate runs from 5 ms before the peak to 50 ms after it with a taper of 1 ms
and Phase relative to peak ticked, and later measurements keep the last gate relative to their own peak. The line
reads "Gate X ms, resolution 1/T about Y Hz": a gate of length $T$ resolves the response no finer than $1/T$
([@sec:fr-gate-norm]). Where the gate alone moves the response of a path that only delays the signal by more than
0.1 dB or 1°, the Magnitude and Phase plots shade the frequencies grey, for the measurement picked last when an impulse
method measured it. No grey is drawn in two cases: for the External trigger with one input, whose recording is itself
the impulse, so that no reference is divided to give that path's response; and for a gate that leaves out the peak, as
one around an echo alone does, since the program places that path at the peak.

![The Impulse gate panel for [@fig:fra-impulse]: the gate's edges relative to the time zero, 4.458 and 59.458 ms, the
taper of 1 ms, Phase relative to peak ticked, and its line, a gate of 55 ms that resolves about
18.2 Hz.](figures/ch09_gate.png){#fig:fra-gate width=40%}

**Room acoustics** gives, for an impulse measured in a room, the decay parameters of the broadband response and of the
octave bands from 63 Hz to 8 kHz inside the band measured: EDT, T20 and T30 in seconds, the curvature, the clarity C50
and C80, the definition D50 and the centre time Ts, with the impulse-to-noise ratio INR, and a note where a parameter
lacks the INR it needs ("INR under 35 dB: no T20") or where a band is too narrow for its decay; [@sec:room-params]
derives them and [@sec:room-scatter] says how far one measurement of them can be trusted. A click on a row shows
its band's energy decay curve, as does the panel's list **Energy decay (Schroeder) curve**. **Decay…** opens the
**Decay views**: a sliding window over the impulse, the cumulative spectral decay or the burst decay, with the Case
Room, for a room's modes, or Speaker, for a loudspeaker's drive units ([@sec:decay-views]). Its **Projection** draws
the slices Oblique or, where WebGL2 draws them as **3D drawing** in the Settings dialog's Display section chooses, in
Perspective, a box turned by dragging while the gimbal button above the plot is on; **Reset view** brings back its
start, and the cursor reads the slices in the oblique view.

**Speech intelligibility (STI)** gives the speech transmission index from the impulse response by IEC 60268-16's
indirect method, for each octave from 125 Hz to 8 kHz and in all, with "response alone", the index the impulse alone
allows ([@sec:sti]). The levels of the speech and the background noise at the listener lower it, and **Levels…** sets
them in four steps:

1. Measure the impulse response on this page with the impulse method, the microphone at the listener and the sweep
   from 89 Hz or lower to 11.22 kHz or higher, the edges of the octaves from 125 Hz to 8 kHz.
2. For the noise, with the system silent, pick Noise "Measured, system silent" and press **Measure noise**.
3. For the speech, play the test noise from the talker's loudspeaker (the Generator page's periodic noise with the
   Spectrum "Speech, IEC 60268-16"), its level set so that a sound level meter 1 m in front reads 60 dB(A) for normal
   vocal effort or 66 dB(A) for raised effort; pick Speech "Measured, test noise playing" and press **Measure speech**.
4. Read the STI in the panel, which follows every change of the levels.

The Speech starts as "Speech spectrum at a level", in dB(A), 60 by default, and can also be typed per octave; the Noise
starts as "None", and can also be typed per octave or taken from a recording in the data folder, chosen by
**Recording** and **Channel** and read by **Analyse recording**. **Measuring time (s)**, 10 by default and 1 to 600,
sets how long Measure noise and Measure speech listen, and **Cancel** stops them. In dB re full scale, without a
sound-pressure calibration of the input, masking and the hearing threshold are left out, as the note says.

## The curve fit {#sec:fra-page-fit}

**Fit…** opens the **Curve fit** dialog beside the plots, for the measurement picked last; it stays open while the page
is used, and Close or Escape shuts it. Its first line names the data, the list's row and what is fitted, for example
"#5 stepped · In 1 · 14:03 · relative to Ref #4 · 100 points", with " · no SNR" where the data have none: the gain as
shown, normalised or not, or relative to the reference, with each point's SNR. [@sec:curve-fit]
derives the fit; [@tbl:fra-fit-setup] gives its setup.

| Row | Choices | Default |
|---|---|---|
| **Order** | Max Order or Fixed Order; Poles and Zeros, 0 to 20 each, a pair counting two | Max Order, 20, 20 |
| **Region (Hz)** | from and to, empty for the measurement's span; **From the view**; **Zoom to band** | the whole span |
| **Test** | "χ², margin k", or "V0 ≤ S0 R" | χ² with k = 3; S0 = 2 |
| **Weights** | From the SNR, Uniform or Relative; **Floor** | From the SNR; 0.003 |
| **Delay** | None, Entered (in ms) or Fitted | Fitted |
| **Stability** | **Stable poles** | ticked |
| **Fixed poles**, **Fixed zeros** | roots in Hz, such as "-20; -500 ± 2000j" | none |

: The curve fit's setup, which the gateway keeps and presets save, apart from the region and the fixed roots.
{#tbl:fra-fit-setup}

**Fit** runs the fit, and the status line follows it ("Fitting #5: 4 poles, 4 zeros, score 3.21 (fit 4)") and then
gives the outcome, for example "Good fit: 3 poles and 1 zero, χ²/ν 0.829 (6 fits)", or "No good fit within the
bounds: the closest …", or, when the points do not allow more parameters, "No good fit before the points ran out: the
closest …". It adds a warning where a resonance has fewer than 8 points in its half-power band, which the automatic
refinement adds. **Refine** refines the table shown from its roots, the fixed ones kept; **Stop** stops the
fit; **Cancel pairs**, for Fixed Order, removes pole-zero pairs that the fit does not need.

The list under the buttons shows the fit, or **Table 1** or **Table 2**, two free tables that the user can type into:
**Copy to table 1** and **Copy to table 2** copy the fit into one, and **Add pole** and **Add zero** add rows. Each
root's row gives its value, its natural frequency and $Q$, a free table's rows can be deleted, and roots more than a
decade outside the region are grey. The list beside it shows the table as Pole-zero, Pole-residue or Polynomial, and
**Scale (Hz)** divides the frequencies, 0.159155 showing radians per second. **Show on the plots**, ticked by default,
draws the table's response dashed over the measurement; **Add to the list** adds it to the measurements list as an entry
at the measurement's frequencies, drawn solid inside the band fitted and, with **Fits dashed outside their band**
ticked, as by default, dashed outside it, or else inside the band only; **Save .m** and **Save .py** write the
measurement and the table as MATLAB and Python scripts. The map **Poles and zeros** draws the roots in the s-plane with
a logarithmic radius, so that the angle shows $Q$, or out to 100 Hz, 1 kHz or 10 kHz, or in the z-plane.

![The Curve fit dialog after Fit with its defaults on the stepped sine #1 of [@fig:fra-page]: "Good fit: 3 poles and
3 zeros, χ²/ν 0.0505 (14 fits)". The real zero at +6.259 Hz lies in the right half-plane, grey since it is more than
a decade below the region; above 100 Hz it acts as a zero at the origin followed by a high-pass with its pole at
6.259 Hz would, since $s^2/(s+p) = s - p + p^2/(s+p)$ and the last term is under 0.4 % of $s$ from 100 Hz. The real
pole at 134.8 kHz and the pole pair at 88.84 kHz, nearly mirrored by the zero pair at 87.16 kHz in the right
half-plane, lie above the band, with the delay $T$ of −17.2 µs
([@sec:fit-delay]).](figures/ch09_fit.png){#fig:fra-fit width=45%}

## Automatic refinement and the automatic level {#sec:fra-page-refine}

**Automatic refinement**, for the stepped sine, measures again between two points where the response changes fast, as
the HP 3563A's auto resolution does [@hp3563a{}, p. 5-29]: an interval whose gain changed by more than the threshold
gets new points in proportion to its change, and one that holds a peak or a notch between its neighbours is halved,
never closer than the finest spacing. The new points are measured in passes after the grid, within the same run, and the
result holds them in frequency order with the grid's ([@sec:fr-refine-level]). The gear sets **Threshold (dB)**, 2 by
default, **Finest spacing, 1 / n**, 200, so that no interval is split into parts closer than 1/200 of the grid's
spacing, **Noise margin (σ)**, 3, below which a change counts as noise, **Points added at most**, 200, or 0 for no
limit, and the optional **Phase test** with its **Phase step (°)**, 30 by default, and **Trend test**. On the RC network
of [@fig:fra-page] the gain rises 20 dB a decade, 2.92 dB across each interval of the 20 points, which are
$\log_{10}(60\,000/100)/19 = 0.146$ decade apart: more than the threshold, so that the refinement added one point in
each of the 19 intervals, 40 points with the 1 kHz point.

**Automatic level**, for the stepped sine, sets the stimulus at each point so that the input held reads a target, as
the auto gain of HP's 3562A and 3563A sets their source [@hp3562a{}, pp. 3-3 and 3-4; @hp3563a{}, pp. 5-10 and 5-11]
([@sec:fr-refine-level]). Its gear sets **On**, the **Input held**
(the Response input, or the Reference input with two inputs), the **Target (dBFS)**, −1 by default, within a **Band
(± dB)** of 2, the **Stimulus ceiling** and the **Other input's ceiling**, both −0.5 dBFS, the **Start level**, −15.5
dBFS, and the **Measurements a point**, 4. While it is on, the level field reads "Auto". The Target follows the
page's Units through the calibration of the input held, so that its label reads, for example, "Target (dBV)", and the
Start level follows the first output's units as the level field does; the ceilings stay in dBFS. A measurement in which
an input reaches full scale is never kept: the stimulus is lowered at once, and a point still overflowing at its last
measurement is left out. The Stimulus level plot draws each point's drive, a point kept outside the band hollow and a
point left out in the error colour, as [@fig:fra-drive] shows for the RC network.

![The Stimulus level plot of [@fig:fra-page] as exported. Up to 11.1 kHz input 1 stays below the band of −1 ± 2 dBFS
even at the stimulus's ceiling of −0.5 dBFS, and these 30 points are kept, hollow; above, the network's gain has risen
enough for the automatic level to hold input 1 in the band, and the stimulus falls from −1.50 dBFS at 13.2 kHz to
−12.12 dBFS at 60 kHz.](figures/ch09_export_drive.png){#fig:fra-drive width=100%}

## Measurements step by step {#sec:fra-page-procedures}

**A device with one input.**

1. Open the output and the input in the Settings dialog, behind the gear in the header, and connect the output to the
   device's input and the device's output to an input of the interface.
2. On the FRA page, keep Method "Stepped sine" and Inputs "Single channel", tick the output, choose the Response input,
   and set Start, Stop, the points and a stimulus level well below the device's clipping, such as −24 dBFS.
3. Press **Align delay** once, or let the first run align itself.
4. Press **Run**, and read the Magnitude, Phase and SNR plots; 1k Norm shows the gain relative to 1 kHz.
5. Repeat after a change: each run is a new entry in the list, and Ref compares two of them.

**A device with two inputs.** Feed the stimulus to the device and also to the Reference input, the device's output to
the Response input, and choose Inputs "Two channels": the response is then the device's alone, without the interface's
output and any cable, and Coherence shows how much of the response input the reference explains.

**A loudspeaker in a room.** Choose Method "Impulse response" with the logarithmic sweep, a band one octave wider
below Start and half an octave above Stop, and a sweep of a few seconds; after the run, set the gate on the impulse
plot to keep the direct sound before the first reflection, and read the gated response, whose resolution is about one
over the gate's length. The same measurement gives the room acoustics and, with the levels, the STI.

**A loop's margins.** Inject the stimulus at a point of a closed loop through a summing resistor or a transformer, with
the Reference input on the side going into the loop and the Response input on the side coming back; choose Inputs "Two
channels" and Loop margins "Unstable at 0°", and read the phase and gain margins in the result line and the Nyquist
plot. For a loop gain measured with the loop opened, choose "Unstable at -180°".

**A fit over a band.** Zoom the plots onto the band, open Fit…, press **From the view** and **Fit**, and add the result
to the list; each fit stays with its measurement and is deleted with it.

## A frequency response from a program {#sec:fra-page-rest}

A program measures a frequency response with `fra` messages over the REST routes of [@sec:main-page-rest-routes]. The
gateway takes the messages that start, stop or gate a run, and those of the decay views and the time responses, only
from a page that shows the view `fra`, and `align` and `forget` from one that shows `fra` or `sweep`; it drops them
from another page with no reply. The kept form (`settings`), the curve fit (`fit`, `fit_cancel`) and `fra_outputs`
come from any page. So a program asks for the view first, and for none when it is done:

```json
{"type": "views", "fra": true, "scope": false, "spectrum": false, "spectrogram": false, "readout": false}
```

Two programs come with the package: `frontend/examples/rest_fra_example.py` runs a stepped sine with one request that
waits until the run has ended, prints and draws the result and, with `--save`, writes every row to a CSV file, and
`frontend/examples/rest_fra_progress_example.py` measures the same way but prints each point as it comes. Without
`--outputs` both play on the outputs ticked on this page, measured against the lowest of them, which they name, and
refuse to start while none is ticked, since the run would then average the inputs with nothing played
([@sec:fra-page-external]); with `--outputs` they set the ticked outputs as a start's mask does.

### Starting a run {#sec:fra-page-rest-start}

`{"type": "fra", "action": "start", …}` starts a measurement with the fields of [@tbl:fra-page-rest-start]. The start
reads its own message alone, not the Measurement setup that the gateway keeps for the page: a field it leaves out
takes the gateway's fallback, 0 for the band, the level and the times. A start without `dbfs` therefore asks for a
peak at full scale, 0 dBFS, which the engine plays unless its level limit lies lower (with `level` `rms` a periodic
noise is then refused, its peak above the limit); with the automatic level on, the run starts at its `start_dbfs`
instead. A program sends every field the method uses.

| Field | Meaning | Fallback |
|---|---|---|
| `method` | `stepped`, the stepped sine; `impulse`, the impulse methods | `stepped` |
| `low_hz`, `high_hz` | Start and Stop, Hz | 0 |
| `points` | The steps, spaced evenly in $\log f$, at least 2 (stepped sine) | required |
| `dbfs` | The stimulus's peak, dBFS; with `level` `rms`, the periodic signals' rms level as a sine's | 0 |
| `settle_ms`, `dwell_ms` | Settle and Minimum dwell, ms (stepped sine); with no output, `dwell_ms` sets the segment | 0 |
| `outputs` | The Stimulus outputs, a mask with bit $c$ for output $c + 1$; left out or 0, the outputs ticked on the page; a mask given becomes the ticked outputs, on every page, once the gateway has taken the start | the page's |
| `output` | An output from 0, required; the run is measured against the lowest output of the mask | required |
| `response`, `reference` | The Response input and the Reference input, from 0; `reference` −1 measures against the generator, with one input | required |
| `normalize` | Normalize at 1 kHz (stepped sine, one input) | `false` |
| `filtered` | Measure on the filtered input, while an input filter is set | `false` |
| `excitation` | The impulse methods' Stimulus: 0 logarithmic sweep, 1 linear sweep, 2 periodic white noise, 3 periodic pink noise, 4 MLS, 5 periodic speech-shaped noise, 6 External trigger | 0 |
| `sweep_s`, `tail_s` | Sweep and Decay tail, s; for External trigger, `sweep_s` is the Trigger timeout | 0 |
| `order`, `repeats`, `level` | Sequence order, Periods averaged, and `peak` or `rms` (periodic stimuli) | 15, 4, `peak` |
| `trigger_level` | Trigger level, FS, its sign the slope (External trigger) | 0.05 |
| `hits`, `tau_w_s` | Hits averaged and the Window time constant, s (External trigger) | 1, 0 |
| `excite_below_oct`, `excite_above_oct` | Excite below Start and above Stop, octaves | 0, 0 |
| `delay_s` | Delay, s: the response's lag behind the reference (stepped sine with no output) | 0 |
| `refine` | Automatic refinement: `on`, `threshold_db`, `finest`, `k`, `cap`, `phase`, `phase_deg`, `trend` | off |
| `auto_level` | Automatic level: `on`, `hold` (`response`, `reference`, `difference`), `target_dbfs`, `band_db`, `ceiling_dbfs`, `other_ceiling_dbfs`, `start_dbfs`, `tries` | off |

: The fields of an FRA start, as the Measurement setup names them ([@tbl:fra-setup]), and what the gateway takes for a
field left out. {#tbl:fra-page-rest-start}

```json
{"type": "fra", "action": "start", "method": "stepped", "low_hz": 20, "high_hz": 20000, "points": 31,
 "dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "normalize": false, "output": 0, "outputs": 1,
 "response": 0, "reference": -1}
```

`POST /api/v1/message?wait=S` with the start answers once the run has ended or after `S` seconds, whichever comes first;
the answer's `done` is `false` when the run was still going. The FRA's reply, `fra_reply`, is among the answer's
`messages`: `ok`, the `message` that the page's message line shows, a `warning` such as another signal on the outputs,
and for a start taken the run's number `run` and its count of stages `total`: the steps of a stepped sine, the stages of
a sweep, the periods of a periodic stimulus with its lead-in, or the hits of External trigger. A start refused before
the engine says why there: "Invalid measurement settings." for a whole-number field (`points`, `output`, `response`,
`reference`, `outputs`, `repeats`, `hits`) missing or out of range, or a `level` other than `peak` and `rms`; "Invalid
refinement settings." and "Invalid auto level settings."; "A sweep is running on the Sweeps page: cancel it first.";
and, with no output ticked, "No output is ticked: use the Stepped sine or External trigger." for an impulse stimulus
that plays one. A number of the band, the level or the times that is missing or malformed takes its fallback, which the
engine then refuses by name where it must, as "Start: above 0 Hz."; the engine's refusals of [@sec:fra-page-run] follow
in the same field.

With no output ticked and no mask in the start, the stepped sine runs free, averaging the two inputs until it is
stopped ([@sec:fra-page-external]); `{"type": "fra_outputs", "mask": 0}` unticks every output, as the page's boxes do,
and the run then needs a reference input. It ends complete at a stop, a cancel, Stop output or its
stream closing, or fails when its input delivers nothing for 3 s; otherwise a `wait=` runs out.

`{"type": "fra", "action": "cancel"}` stops the run and keeps what it measured, as Cancel does. Align delay is
`{"type": "fra", "action": "align", "seconds": 1, "dbfs": -24, "output": 0, "outputs": 1, "response": 0}`, which also
takes `dbfs` as 0 when left out, sets the ticked outputs to a mask it gives as a start does, and is refused "Invalid
alignment settings." with no output ticked and none given. `{"type": "fra", "action": "forget"}` forgets the delay
kept, and the delay kept and its quality come as `fra_align`.

### Following a run and reading its result {#sec:fra-page-rest-result}

The view `fra` brings the run's status and result, which the program reads with `GET /api/v1/traces/NAME`:

- `fra_status`: the run's number `run`; its `phase`, one of `idle`, `aligning`, `measuring`, `analyzing`, `complete`,
  `cancelled` and `failed`, of which a run ends in one of the last three; `done` and `total`, the stages done and to do
  as in the reply (for a free run the segments averaged, and `total` 0); the `message` of the page's message line; and
  `kind`, `external` for a run of the external mode or `align` for an alignment;
- `fra_result`: the stepped sine's result, sent while the run measures with `partial` `true` and the points so far, and
  once more when it has ended: without `partial` when it completed, possibly just after the status that says `complete`,
  while a cancelled or failed run's last result keeps `partial`. It carries `run`, `level_dbfs`, `settle_ms`, `dwell_ms`
  and `dwell_max_ms`, `offset_frames`, `sample_rate`, `output`, `response`, `reference`, `normalized` (with `norm_db`
  and `norm_deg` when true, the value at 1 kHz that the gain was divided by, `norm_deg` 0 since the phase is not
  divided), `filtered`, and `rows`, fifteen lists over the points in the order of [@tbl:fra-page-rest-rows], `null`
  where the engine has no value. A run of the external mode adds `external`, its record of segments, and has `output` −1
  and `level_dbfs` `null`.

| Row | Content |
|---|---|
| 0 | The frequency, Hz |
| 1, 2 | The gain (dB) and the phase (°): $H_1$ with two inputs, the response over the generator with one |
| 3, 4, 5 | $H_2$'s gain and phase and the coherence (two inputs) |
| 6, 7 to 9 | THD and the harmonics 2 to 4, dBc |
| 10 | The SNR, dB |
| 11, 12 | The drive each point was measured at, dBFS, and the automatic level's mark |
| 13, 14 | $H_\mathrm{r}$'s gain and phase (two inputs) |

: The rows of a stepped sine's result. {#tbl:fra-page-rest-rows}

A program that only needs the end sends the start with `wait=`, then reads `fra_status` and, with `after=` and a short
`wait=`, `fra_result` until a result of its run without `partial` comes. A program that shows the run as it goes sends
the start without `wait=` and asks for each newer `fra_status` and `fra_result` in turn, taking the sequence numbers to
start from from the answer to its `views` message; since each partial result holds every point before it, polling
misses no point. `GET /api/trace/fra.csv` gives the newest result as a CSV file with the fifteen columns named as
`rest_fra_example.py --save` names them.

**The impulse methods** give their impulse response first. `fra_impulse` describes it: `run`, `sample_rate`,
`first_frame`, `end_frame` and `peak_frame` (sample frames from the time zero), the band, the stimulus and `partial`
while the periods are still averaged. Its samples come from `GET /fra/impulse/RUN`, the run's number in the path, as
32-bit floats, little-endian, sample $k$ at frame `first_frame` + $k$, or as a WAV file with `?wav=1`; `GET
/api/trace/fra_impulse.csv` gives them as a CSV file. The frequency response of an impulse is the gated one, which the
gateway computes only when a page asks: the page sends a gate when an impulse arrives while it shows the Impulse
response method, and a program sends it itself,

```json
{"type": "fra", "action": "gate", "run": 12, "revision": 1, "start_ms": 3.0, "end_ms": 58.0,
 "taper_ms": 1.0, "at_peak": true}
```

with `start_ms` and `end_ms` in milliseconds from the time zero, within the impulse, `taper_ms` each edge's taper, at
most half the gate, and `at_peak` `true` to refer the phase to the peak. The page's first gate runs from 5 ms before the
peak to 50 ms after it with a taper of 1 ms. The reply, `fra_gate`, comes among the answer's `messages` with the gate as
applied, `rows` of the frequency, the gain (dB) and the phase (°), `snr_db` where the impulse has an estimate of its
noise, and the `revision` sent; `GET /api/trace/fra_gated.csv` gives the newest. A synchronised sweep's harmonic
responses, and the room parameters and speech transmission index of a complete impulse, come by themselves as
`fra_harmonics`, `fra_room` and `fra_sti`.

**The curve fit** takes the measurement from the message itself, from any page: the `fra` message with the action
`fit` carries an `id` of the program's choosing, the frequencies `f`, the response's real and imaginary parts `re` and
`im`, each point's `snr_db`, and in `settings` the curve fit's setup (`mode`, `poles`, `zeros`, `delay_mode`, `delay`,
`f_lo`, `f_hi`, `stable` and the others of [@tbl:fra-fit-setup]), with `delay` in seconds where the dialog's field is
in milliseconds.
`wait=` waits for its reply, `fra_fit`, which comes among the answer's `messages` after the progress replies
`fra_fit_progress`; `{"type": "fra", "action": "fit_cancel"}` stops it.

### What stays in the page {#sec:fra-page-rest-page}

The page computes in its own script, from these results, what a program computes itself: the measurements list and
its 1k Norm switch, Ref with the difference and the ratio, the limits, the group delay and the loop margins, the
Nyquist and Nichols plots, Smoothing, the Units in V/V and Pa/V, the reading of imported FRD and CSV files, its Save
CSV with the physical units, and the scripts for MATLAB and Python. The gateway computes, for a page that shows the
view `fra`, the minimum and the excess phase (`min_phase`, which an imported file without phase also asks for), the
time responses of a measurement and of a model (`time_response`) and the decay views (`decay`). It keeps the newest
result of each kind, the stepped or external result, the impulse with its gated response, harmonics, room parameters
and STI, and the delay kept, but no list of measurements.

```python
import json

# post() and trace() as in the program of the main page's chapter
post({"type": "views", "fra": True, "scope": False, "spectrum": False, "spectrogram": False, "readout": False})
try:
    answer = post({"type": "fra", "action": "start", "method": "stepped", "low_hz": 20, "high_hz": 20000,
                   "points": 31, "dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "normalize": False,
                   "output": 0, "outputs": 1, "response": 0, "reference": -1}, wait=600)
    reply = next((m for m in answer["messages"] if m["type"] == "fra_reply"), None)
    if reply is None or not reply["ok"]:
        raise RuntimeError(reply["message"] if reply else "no reply")
    if not answer["done"]:
        post({"type": "fra", "action": "cancel"})
        raise RuntimeError("the run had not ended after 600 s: cancelled")
    status = json.loads(trace("fra_status")[1])
    if status["run"] != reply["run"] or status["phase"] != "complete":
        raise RuntimeError(f"the run ended {status['phase']}: {status['message']}")
    seq = 0
    for _ in range(10):  # the final result of this run, not a partial one sent while it measured
        got = trace("fra_result", after=seq, wait=1)
        if got is not None:
            seq, result = got[0], json.loads(got[1])
            if result["run"] == reply["run"] and not result.get("partial"):
                break
    else:
        raise RuntimeError("no result")
    for f, gain_db, phase_deg in zip(*result["rows"][:3]):  # None where a point has no value
        print(f"{f:10.2f} Hz", "-" if gain_db is None else f"{gain_db:8.2f} dB {phase_deg:8.1f}°")
finally:
    post({"type": "views", "fra": False, "scope": False, "spectrum": False, "spectrogram": False,
          "readout": False})
```

This program sends `"outputs": 1`, so that it measures on output 1 alone whatever the page has ticked, and leaves
output 1 alone ticked on every page afterwards; the example programs leave the ticks as they are unless `--outputs`
is given.

## What spoils a frequency-response measurement {#sec:fra-page-pitfalls}

- **Other signals on the outputs.** A tone or a source playing on an output that carries the stimulus is measured with
  it; the note under the buttons names them.
- **A path changed after Align delay.** The delay kept belongs to the streams, not to the path: after another output,
  input or cable, align again, since a wrong delay turns the phase by $360° f\,\Delta/f_s$ for an error of $\Delta$
  frames.
- **Clipping and the level limit.** "Input clipped: lower the level." ends a run; the automatic level lowers the
  stimulus instead.
- **Too few points near a resonance or a crossing.** A resonance needs about 8 points in its half-power band, and a
  loop's crossings points close enough that the phase does not turn by 180° between them; Automatic refinement adds
  points where the response changes fast.
- **1 kHz near a resonance.** The interpolated 1 kHz value of 1k Norm errs where the response bends sharply there.
- **Normalize at 1 kHz and loop margins.** A normalised gain has no meaningful 0 dB crossing.
- **A gate at the band's edge.** Played only from Start to Stop, a gated response reads 3 to 5 dB low at the ends;
  excite beyond the band, or start the gate earlier before the peak.
- **Harmonics inside the gate.** A short sweep over a wide band brings the harmonic responses close to the linear one;
  keep the gate clear of them.
- **A periodic stimulus shorter than the response.** A response longer than the period, less the path's delay, folds
  onto its start: raise the Sequence order.
- **Hum near a low test frequency** lowers that point's SNR.
- **The coherence of four segments** reads high even for unrelated signals.
- **A room's noise in the sweep's harmonics.** In a room, the harmonic levels from a sweep can be its noise floor:
  through a laptop's speaker and microphone they read −20 to −40 dBc, the floor, where the stepped sine read the
  device's 2nd and 3rd harmonics 12 to 18 dB lower ([@sec:fr-harmonics]). There, use the stepped sine or the Sweeps
  page, a higher level or a longer sweep.
- **STI octaves partly outside the band measured**, and an INR under 20 dB, lower the index, as the notes in its table
  say; the Room acoustics table notes a band too narrow for its decay.
