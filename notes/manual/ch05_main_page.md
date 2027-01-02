# Scope and spectrum: the main page {#sec:main-page}

The main page, titled "Scope and spectrum", shows what the inputs carry as a waveform, a spectrum and a spectrogram,
reads the distortion and noise figures of [@sec:distortion] from them, and plays a test tone and the signal sources. Its
plots column holds three plot panels, Scope, Spectrum and Spectrogram. Its side column holds these panels in order:
Input, Output, Display, Scope, Spectrum, Spectrogram, Measurements, "Tone generator (tone 1)", Signal sources, Engine
and Events. Display, Scope and Spectrum open unfolded; the others start folded, and the page remembers each panel's
state across reloads.

Most settings live in the gateway, not in the page: the scope's trigger and span, the spectrum's and the spectrogram's
analysis, the measurement band, the tone and the sources. Every page of one gateway shares them, and every page follows
them whenever the gateway reports its state, so that a second browser shows the same analysis; a field being edited
keeps its entry until the gateway confirms it. The display's own choices, marked in the page as kept per page, stay in
the browser: the Show boxes and the frequency axis, the vertical range, Draw and the persistence lists, the scales'
Top and Bottom, Units, the level axes, the octave bands and the band power, the spectrogram's orientation, history,
colour map and slices, and the background's settings. The spectrum's view choices (Units, both level axes, the octave
bands with their resolution and the band power with its edges) are also kept by the gateway, so that they follow from
one page to another.

**Typing numbers.** The fields of a frequency and of a level in a linear unit (FS, V or W) take the SI prefixes M, k,
m, u and n, in that case, as keys: 1.5 followed by **k** shows 1500 at once, and 100 followed by **m** shows 0.1; Enter
or leaving the field then takes the number as one typed in full. A pasted number with one of the prefixes after it,
such as "2.2 u", is converted too. Other letters, the micro sign µ, K and a unit after the prefix are not taken. The
conversion is the page's own: a program sends plain numbers ([@sec:main-page-rest-routes]).

The page starts with the spectrum at 8192 points through the flat top HFT144D, 50 % overlap and the latest FFT frame
alone; the scope at 10 ms, triggered in Auto mode on a rising edge through 0 on channel 1, the trigger at 10 % of the
width; the spectrogram at 2048 points through Hann with 75 % overlap; and the measurement band from 20 Hz to 20 kHz with
nine harmonics.

[@fig:main-page] shows the page with tone 1 played through the computer's own speaker into its microphone. The
pictures of this chapter were taken in the light theme, in a window of 1600 by 1000 pixels.

![The main page with tone 1, 1001.953 Hz (bin 171 of the spectrum's 8192 points at 48 kHz) at −30 dBFS peak, played
through the computer's own speaker into its microphone: the scope triggered on the tone, the vertical range on Auto;
the spectrum averaged over 16 FFT frames, the tone standing about 50 dB above the room's noise; the spectrogram's last
10 s, the room's sound and, in its newest 5 s, the tone; and the side column's Input, Output, Display and Scope
panels.](figures/ch05_page.png){#fig:main-page width=100%}

## The plots and what they share {#sec:main-page-plots}

Each plot panel has the same window buttons at the right of its heading. **Minimize** keeps the panel receiving data,
**Maximize** gives it the whole plot area, and **Close** stops the gateway sending that plot; the Show boxes of the
Display panel open it again. Closing the spectrogram drops its history and asks first.

The scope and the spectrum have three zoom buttons before their scale controls. **Zoom** is a switch: while it is on,
a rectangle dragged over the plot becomes the view, and Zoom turns off. A rectangle narrower than 5 pixels on an axis
leaves that axis as it was, and Escape cancels the drag. **Undo the last zoom** goes back one step and **Show the whole
range** shows everything. A scale control pressed, or a change of unit, drops that axis's view, and "zoomed" shows on
the plot while a view is held. While the scope's time axis is zoomed, the scope asks for more points, the width times
the span over the view, at most 32 768.

Moving the pointer over a plot draws a dashed crosshair and writes the values under it in the strip above the plot
area, to the right of the y unit. A long readout wraps, and the panel grows by a line while the pointer stays. With
more than one channel a small legend at the top left names each channel drawn, in its colour.

A right-click on a plot takes a picture of it and opens a menu: **Save picture**, **Copy picture** (offered only when
the page comes from localhost or 127.0.0.1) and **Save to the data folder**, which saves into the data folder's
`pictures/`. The bar over the picture holds the page's and the panel's titles, the date and time, the heading's values,
a "Settings:" line, a "Shown:" line and the cursor's readout, for example "Settings: 8192 points · Flat top, HFT144D ·
ENBW 26.59 Hz · overlap 50 % · averaging linear, 16 FFT frames". A right-click in a margin gives a picture without the
cursor, and Shift with the right-click gives the browser's own menu. The PNG also keeps the bar's lines as text, with
the moment and, as its source, the input device and its rate, so that a file found later says where it came from.
[@fig:main-export-spectrum], [@fig:main-export-scope] and [@fig:main-export-spectrogram] are pictures exported in this
way from the page of [@fig:main-page].

While one of the menu's items works, which on a slow computer can take seconds, its line says so ("Saving the
picture…", "Copying the picture…" or "Saving to the data folder…") and the items wait; once the work has taken 300 ms,
a moving bar under the line shows that it goes on. The line then says what was done, as "Sent to the browser's
downloads as" and the file's name. Closing the menu or a right-click on a plot meanwhile does not stop the work, which
then ends unseen.

![The Spectrum panel's picture as a right-click in its margin exports it: the bar with the page, the panel and the
moment, the settings and the channels shown, over the plot as
drawn.](figures/ch05_export_spectrum.png){#fig:main-export-spectrum width=100%}

![The Scope panel's picture as a right-click in its plot area exports it: the bar adds the heading's run state and a
"Cursor:" line with the time, the value under the pointer and each channel's value there, and the plot shows the
cursor's crosshair.](figures/ch05_export_scope.png){#fig:main-export-scope width=100%}

![The Spectrogram panel's picture: the bar carries the heading's line with the channel, the bin, the noise bandwidth,
the time between rows and the time
shown.](figures/ch05_export_spectrogram.png){#fig:main-export-spectrogram width=100%}

A plot that has nothing to draw says why: "no data", "input silent", "No channel ticked beside Scope in the Display
panel" (or beside Spectrum), "held" while the plots are held, or "no data since hh:mm:ss:" followed by the reason, "the
gateway is not reachable", "no engine" or "nothing from the engine".

## The Display panel {#sec:main-page-display}

**Show** has a box for Scope, for Spectrum and for Spectrogram, all ticked at first; the gateway sends no data for a
plot that is not shown. Beside Scope and Spectrum sit numbered channel boxes in the traces' colours; with more than two
input channels, only channels 1 and 2 are shown until another box is ticked. A channel unticked beside Scope leaves the
trace, the Auto vertical range and the persistence picture, but a trigger on it still works; unticked beside Spectrum,
it leaves the trace, the octave bands and the largest-tones line. The Measurements tables show the channels that either
plot shows.

**Frequency axis** is Logarithmic, the default, or Linear, for the spectrum and the spectrogram alike. **Lowest
frequency** is Auto (the default) or 10 Hz to 1 kHz, and **Highest frequency** 1 kHz to 20 kHz or "Half the rate", the
default. Auto starts at 20 Hz on a logarithmic axis and at 0 Hz on a linear one, and a logarithmic axis never starts
below one bin. Choices above half the rate are hidden, and one chosen before draws to half the rate; a lowest frequency
at or above the highest is not taken.

**Units** chooses between full scale and physical units for the whole page: "Full scale (dBFS, FS)", and, only where
the calibration in force provides them, "Volts (dBV, V)", "Volts (dBu, V)" and "Pascals (dB SPL, Pa)". Volts need each
channel's factor $K$ in V/FS, and pascals its full-scale level $L_\mathrm{FS}$, both set on the Calibration page; a
warning line says what is missing. The trigger levels and the levels of the tone and the sources stay in full scale
whatever Units says. This list is not the Spectrum panel's Units, which chooses between a level per bin and a density
([@sec:main-page-spectrum]).

**Hold plots** freezes the scope, the spectrum and the spectrogram while the engine goes on measuring; the hold is kept
by the gateway, as the analysis settings are, and the button reads **Resume plots** while the plots are held.
**Snapshot** keeps every result with all its settings, listed on the Files page.

## The scope {#sec:main-page-scope}

The scope draws the input as a waveform over a time span, triggered so that a repeating signal stands still.

**The heading.** After the title come a "filtered" mark while an input filter is applied, the run state ("triggered",
"waiting for a trigger", "free running", "stopped" or "single: waiting for a trigger"), the persistence count and the
triggered average's count. **Save CSV** saves the samples of the trace shown, with the settings, or the average while
it is shown. **X–Y** opens the X–Y display in a window of its own, one input against another, sample by sample, from
these traces. Then come the zoom buttons, the **x** control, whose − and + step the time span through its values of 1,
2 and 5 times a power of ten, and the **y** control, whose − and + step the vertical range and whose **Auto** lets it
follow the trace. The folded panel's summary reads, for example, "10 ms, Auto · running". [@fig:main-scope] shows the
panel.

![The Scope panel of [@fig:main-page]: the run state "triggered", Save CSV, X–Y, the zoom buttons and the x and y
controls in the heading; both microphone channels triggered on a rising edge through 0 FS on channel 1, the trigger at
10 % of the width and its level's handle at the left edge, and the trace drawn as the band-limited curve between the
samples.](figures/ch05_scope.png){#fig:main-scope width=100%}

**Time span** runs from 1 ms to 10 s, 10 ms by default; the engine's longest trace is 10 s of frames. A span of more
than two frames per pixel arrives as a minimum and a maximum for each pixel. A trace that is not triggered ends 20
frames, 0.42 ms at 48 kHz, before the newest frame, so that the curve described next is complete at its right edge.

**Vertical range** is "Auto (min/max)" or ±1 FS (the default) down to ±0.001 FS in steps of 1, 2 and 5. Auto follows
the channels ticked beside Scope. With physical units, each entry stands for a round value in volts or pascals.

**Draw** chooses how the trace is drawn. **Auto**, the default, draws the band-limited waveform between the samples
wherever the span holds at most two samples per pixel, within about 0.06 dB of the waveform up to 0.45 of the sample
rate, at any zoom ([@sec:spectrum-scope] derives it); next to a step or a clipped stretch the curve rings, as an
oscilloscope's sinc interpolation does, and a trace sent without the frames beyond its ends, such as the first after
the input opens, is joined by straight lines. **Auto and dots** marks the samples on that curve, **Lines** joins the
samples straight, and **Dots** draws each sample as a square of 2 pixels with nothing between. Draw changes only the
drawing: the persistence picture, the cursor's readout and the measurements keep the samples.

### The trigger

**Trigger mode** is **Auto**, the default, which gives a triggered trace when a trigger comes and an untriggered trace
of the newest frames when none has come for a while; **Normal**, which gives triggered traces only and keeps the last
one; or **Free running**, which takes the newest frames with no trigger and hides the trigger's fields. **Single trace**
is a button rather than a mode: it takes one triggered trace and stops the scope.

**Trigger type** chooses among four triggers, and only the chosen type's fields show. **Trigger channel** applies to
the first three and lists "Channel 1", "Channel 2" and so on, marking "(not active)" a channel in use that is not
active.

- **Edge.** **Slope** is Rising (the default), Falling or Either; **Trigger level (FS)** runs from −1 to 1, 0 by
  default; and **Hysteresis (FS)**, 0 by default, is how far the signal must come back past the level before the next
  crossing counts, so that noise on a slow edge does not trigger again and again.
- **Window.** **Window low (FS)** and **Window high (FS)**, −0.5 and 0.5 by default, and **Fires when the signal**
  "leaves the window" (the default) or "enters the window". The trigger arms with the signal the hysteresis inside the
  window, or outside it for "enters".
- **Pulse width.** **Pulse polarity**, "Above the level" (the default) or "Below the level"; **Pulse width is**
  "shorter than the minimum" (the default), "longer than the maximum", "between the two" or "outside the two"; and
  **Minimum width (ms)** and **Maximum width (ms)**, 1 and 2 by default. A pulse is timed from its leading to its
  trailing crossing, and the trigger falls on the trailing one.
- **Generator tone.** **Tone** is "Tone 1 (the tone generator)", the default, or tones 2 to 4 of the Generator page;
  **Trigger phase (degrees)** runs from 0 to 360; and **Output-to-input offset (frames)**, shared with the Lock-in
  page, where it can be measured ([@sec:lockin-page-phase]), places the tone's phase on the input. The engine computes
  this trigger from the tone's own phase and examines no input, so that a response buried in noise still stands still,
  without the jitter of an edge trigger.

**Trigger position** places the trigger at 0 % (the left edge), 10 % (the default), 25 %, 50 % (the centre), 75 %, 90 %
or 100 % (the right edge) of the width, and **Holdoff (ms)** ignores crossings for that time after a trigger. A
trigger with fewer frames before it than the position asks for is not taken. The crossing is interpolated between
frames, and the axis starts at the position set while the trace moves by the fraction, so that the line at $t = 0$
stands still rather than jumping by a frame.

The plot draws grey lines at $t = 0$ and $y = 0$, and the trigger level as a line with a handle at its left. Pressing
within 8 pixels of a level line and dragging sets the level, within the range shown and full scale, sent at most every
30 ms and rounded to the decimals that the vertical range gives: 3 at ±1 FS, 4 from ±0.5 to ±0.1 FS, 5 at ±0.05 and
±0.01 FS, 6 at ±0.001 FS. A level outside the view shows as a triangle at the plot's edge, with its value and "above"
or "below", and can be grabbed there. Dragging is off for the Generator tone trigger, in Free running and while Zoom is
on. The trigger's fields stay in full scale whatever the Units, and an entry that is not valid is refused with a note
until the next action.

**Stop scope** freezes the scope, and the button then reads **Run scope**. Under the buttons a line in the caution
colour reports frames that the engine's analysis or the gateway missed; **Reset counters** in the Engine panel starts
both counts again.

### The triggered average

**Averaging** is Off (the default), "Linear, triggers", "Linear, until stopped" or "Exponential, triggers", and
**Triggers** sets the count $N_t$, 64 by default. Each triggered trace adds one record, sample by sample: "Linear,
triggers" stops at $N_t$ records, "Linear, until stopped" goes on until **Stop averaging**, and "Exponential, triggers"
takes the mean of its first $N_t$ records and then weighs each new one by $1/N_t$, as the spectrum's averages do
([@eq:spec-avg-weights]). Each record is first moved to its trigger's interpolated time by a windowed sinc of 32 taps,
flat within 0.003 dB up to 0.40 of the rate. Noise that is not locked to the trigger falls as $1/\sqrt m$ for $m$
records, so that 64 records lower it by $10\log_{10} 64 = 18.1$ dB, while the signal locked to the trigger stays. In
Auto mode only triggered traces are added, and in Free running none.

**Restart averaging** drops the average, as does any change of the time span, the trigger position, the trigger mode,
the trigger's type or fields, or the holdoff; **Stop averaging** holds it and **Continue averaging** goes on. With
"Linear, triggers", **Single trace** collects $N_t$ triggers and stops. While the average is shown, the waveform
measurements and the scope's Save CSV are of the average, and the persistence still draws every trace. The heading
reads, for example, "averaged 37 of 64 traces", "averaged N traces, time constant M", "averaging: waiting for a
trigger" or "averaging: no trigger in free running", with ", complete" or ", stopped" added.

An edge trigger on a noisy signal jitters by about the noise's rms value over the slope, and the average then smooths
the high frequencies: for 0.5 FS at 1 kHz with 0.02 FS rms of noise, the slope at the crossing is
$2\pi \times 1000 \times 0.5 = 3142$ FS/s and the jitter $0.02/3142 = 6.4$ µs rms, which lowers a 10 kHz component by
$e^{-(2\pi \times 10^4 \times 6.4\times10^{-6})^2/2} = 0.923$, 0.70 dB. The Generator tone trigger has no such jitter.

### Persistence

**Persistence** is Off (the default), 8, 32 or 128 traces, 0.5, 2 or 10 s, or Infinite. While it is on, every trace
the engine takes goes into one picture, as on a digital-phosphor oscilloscope; traces that would overlap the one before
are not taken. With a length, a hit fades to 1/255 of a new one after that many traces or seconds of capture, and
Infinite keeps every hit ([@sec:spectrum-scope] gives the weights and the brightness). **Counts** is "Once per trace",
the default, which counts how often the waveform passes a pixel, or "Per sample (dwell)", which counts the time it
dwells there, as on an analog oscilloscope. **Colouring** is "Channel colour", the default, each pixel in its channel's
colour with an opacity that grows with the square root of its share of the channel's brightest pixel, or "Colour map",
the Spectrogram panel's map. **Clear persistence** starts the picture again. The newest trace is not drawn over the
picture.

A change of the span, the trigger position, the vertical range or the plot's size starts the picture again; a change of
the trigger or its mode keeps it, and so do Single trace, Run scope and Stop scope, so that single traces build a
picture one by one. The heading reads "persistence of N traces", the traces that the picture holds. A zoomed vertical
view becomes the picture's level range, and a zoomed time view crops and stretches the picture.

The scope's readout gives the time, the value under the pointer and each channel's value ("Ch 1 …"), or "Ch n a to b"
where the trace holds a minimum and a maximum per pixel.

## The spectrum {#sec:main-page-spectrum}

The spectrum shows each input channel's level against frequency, with the scaling, windows and averages that
[@sec:spectrum] derives.

**The heading.** After the title and its information button come the "filtered" mark and **Zoom**, which opens the
zoom spectrum in a window of its own: a narrow band around the centre of a lock-in demodulator, finely resolved, whose
centre can be the frequency under this spectrum's cursor. Then come the zoom buttons; **FFT** with − and +, which step
the FFT length; **Top** and **Bottom**, each with − and +; **Bkg** and its gear, for the background subtraction below;
and on the linear level axis a **Top** with −, + and **Auto**. The right margin holds **Save CSV** and, under it, the
FFT length and the noise bandwidth, or the octave bands' resolution, and "triggered" while the spectrum is triggered.
[@fig:main-spectrum] shows the panel.

![The Spectrum panel of [@fig:main-page]: 8192 points through the flat top HFT144D, averaged over 16 FFT frames; the
tone at 1 kHz on both channels, the room's noise below it, highest at the lowest frequencies, and the input's roll-off
toward half the rate; the right margin gives the length and the noise bandwidth, 26.59
Hz.](figures/ch05_spectrum.png){#fig:main-spectrum width=100%}

### FFT length, window and overlap

**FFT length** offers 1024 to 524 288 points in powers of two, 8192 by default, and **Window** the nine windows of
[@tbl:spec-windows], in this order: "Flat top, HFT144D" (the default), "Flat top, HFT116D", "Flat top, HFT90D", "Flat
top, SciPy", "Blackman-Harris, 7 terms", "Albrecht minimum sidelobe, 7 terms", "Blackman-Harris, 4 terms", "Hann" and
"Rectangular". The line under the buttons gives the bin and the noise bandwidth, for example "bin 5.859 Hz · ENBW
26.59 Hz". Either button opens the dialog "Spectrum: FFT length and window", which stays open beside the page: a Window
list, a line such as "At 48000 Hz (input); Flat top, HFT144D, ENBW 4.54 bins; overlap 50 %.", and a table of the
lengths with their bin, noise bandwidth, segment duration and the time between new frames. A click on a row applies its
length; **Close** or Escape shuts the dialog.

**Overlap** is None, 50 % (the default), 75 %, 87.5 %, 93.75 % or 96.875 %, and the hop is $\mathrm{round}(N(1 - o))$
frames, at least one. Through HFT144D, 50 % gives 2.0 independent segments per frame length, 75 % gives 3.98 and
87.5 % gives 5.56, and more overlap adds nothing ([@tbl:spec-overlap]).

### Scales, Units and the level axis

**Top of the scale** is 0 (the default), −20 or −40 dBFS, and **Bottom of the scale** −200 to −60 dBFS in steps of
20 dB, −160 dBFS by default. With physical units, or in the density view, the top moves to the full-scale level or the
density's shift, rounded up to 10 dB, and the texts follow.

The Spectrum panel's **Units** is "dBFS per bin", the default, or "dBFS/√Hz", the density view of
[@sec:spectrum-density]: each value less $10\log_{10}$ of the window's noise bandwidth in hertz, −14.25 dB at 8192
points through HFT144D at 48 kHz. The cross-spectrum, the octave bands, the spectrogram (with its own window and bin),
the cursors, the largest tones and Save CSV follow it; the measurements and the band power do not. With physical units
the unit becomes dBV/√Hz, dBu/√Hz or dB SPL/√Hz.

**Level axis** is "dB", the default, or "Linear", which draws each level as its rms amplitude ([@sec:spectrum-linear])
against a reference of 1/√2 FS for dBFS, so that a full-scale sine reads 0.7071 FS rms, 1 V for dBV, 0.7746 V for dBu
and 20 µPa for dB SPL, per √Hz in the density view. Levels more than about 50 dB under Top lie on the baseline.
Top then offers steps of 1, 2 and 5 and Auto, and Bottom is hidden. The cursor readouts, the largest tones, the
measurements' levels and Save CSV follow the axis; the measurements give ratios below 0 dB in per cent and SINAD, SNR
and the dynamic range as plain ratios, while their own Save CSV stays in dB.

### Averaging

The Averaging box's **Mode** lists "Linear, until stopped", "Linear, FFT frames", "Linear, duration", "Exponential,
FFT frames", "Exponential, seconds", "Peak hold" and "None (latest FFT frame)", the default; with **Trigger with scope**
ticked it adds "Vector, FFT frames", "Vector, until stopped" and "Vector, exponential". **FFT frames**, 100 by default,
and **Duration (s)**, 1 by default, show when the mode uses them. A linear average over a count or a duration stops
there and reports "complete"; a duration becomes a count by [@eq:spec-duration]; the exponential average takes the mean
of its first frames and then weighs each by $1/N_a$ ([@eq:spec-avg-weights]); peak hold keeps each bin's largest value;
and None shows the newest frame alone. **Restart averaging** starts again and **Stop averaging** holds; once a counted
average is complete, Stop averaging is hidden.

The line under the buttons reads, for example, "Latest FFT frame only", "Linear: 37 of 100 FFT frames (3.2 s of
data)", "Exponential, time constant 100 FFT frames; 12 so far" or "Peak hold over 250 FFT frames", with ", complete" or
", stopped" added; for a vector average, "Vector: 64 of 64 FFT frames; noise not locked to the trigger about 18.1 dB
down". Overlap lowers what an average's frames are worth in independent frames: 100 frames are worth 100 through
HFT144D at 50 % but 17.7 at 96.875 %, and through Hann 94.8 and 6.8 ([@sec:spectrum-overlap]).

**Skip clipped frames** leaves out of the average any frame in which a sample of any input channel, shown or not,
reaches 0.999 of full scale, tested after the input filter; the line "Clipped FFT frames left out: N" counts them, the
frames keep their places on the hop grid, and the count starts again with the average ([@sec:spectrum-clipped]).

**Trigger with scope** starts each FFT frame at the scope's trigger, one frame per trigger, so that a repeating event
is analysed from the same point; unticked, the frames follow each other with the overlap. The vector averages it offers
average complex spectra turned to each trigger's time, so that a locked tone keeps its level while noise that is not
locked falls by $10\log_{10} m$ dB ([@sec:spectrum-vector]); unticking it turns a vector mode into its power
counterpart.

**Stop spectrum** freezes the spectrum and **Run spectrum** updates it again, restarting a complete average.
**Single frame** captures one new FFT frame and stops; with Trigger with scope ticked and the scope stopped, it also
asks the scope for a single trace.

### The cross-spectrum row

With two input channels or more, the Cross-spectrum box draws a row computed from two channels together, which shows
the noise that both carry below the floor of either. **Form** is Off (the default); "Real part (preferred)", which
unshared noise does not bias, but which assumes that the common signal is in phase on both channels, leaving gaps where
it is not positive; "Real part, signed", whose negative values show below zero on the linear level axis and leave gaps
in dB; or "Magnitude", which is never negative but keeps a residue of the noise. **Channels** chooses the two, and
**Invert second** takes the second with the opposite sign, for balanced legs or an inverting path; changing it restarts
the average.

The line under the box reads "Noise the two channels do not share: about X dB below one channel's own floor; worth Y
independent frames", with $X = 5\log_{10} m_\mathrm{eq}$ for the average's equivalent count. Noise that the channels
share, from a common source or ground, stays. 10 dB takes about 100 frames, 8.5 s at the defaults, and 20 dB about
$10^4$ frames, 14 minutes, so that the method is practical for 10 to 20 dB. The row is labelled "Cross", the Display
panel's channel boxes do not hide it, and it is not drawn while the octave bands are on.

### Band power, octave bands and the largest tones

**Measure the band** gives, for each channel, the power between **From (Hz)** and **To (Hz)**, 20 Hz and 20 kHz by
default, as a level in dBFS (or dBV, dBu or dB SPL) and as an rms value in FS (or V or Pa), and shades the band on the
spectrum with dashed edges ([@sec:spectrum-band-power]). The band follows the spectrum's averaging, length and window,
leaves out the cross row, and counts a tone within a few bins of an edge only in part.

**Octave bands (RTA)** replaces the channels' traces by bars of **Resolution** 1/1, 1/3 (the default), 1/6, 1/12 or
1/24 octave, the base-ten bands of IEC 61260-1, from the band holding the plot's lowest frequency (20 Hz where that is
0 Hz, never below one bin) to the one holding half the rate. Each band sums the averaged bins it covers, each by its
share of the band, and divides by the window's noise bandwidth, so that a full-scale sine reads 0 dBFS, white noise
rises 3 dB per octave and pink noise is flat; in the density view each band reads its mean density
([@eq:spec-band-density]).

Under the boxes, each channel shown has a line "Channel n: largest tone F Hz, L dBFS", read from the power in the
window's main lobe, so that it does not depend on where the tone falls between bins.

### The background subtraction

**Bkg** in the heading subtracts a background from the spectrum, and its gear opens the dialog "Background: spectrum",
which stays open beside the page. **Average** is Mean (the default) or Median, **Length (s)** runs from 0.1 to 600 s,
1 s by default, and **Measure**, **Clear** and **Close** do what they say; Escape also shuts the dialog. Its status line
reads, for example, "Measuring: 0.4 of 1 s, 5 frames.", "Mean of 1 s, 12 frames, measured at 22:14:03; subtracted.",
"No background held." or "The FFT settings changed: the subtraction stopped; measure again." The spectrum and the
spectrogram each keep their own average and length across reloads.

Pressing Bkg with no background that matches the plot's FFT length, window and bin width measures one first, from the
frames that arrive over the length, and then subtracts it; the switch reads "Measuring the background, then subtracting
it" and then "Subtracting the background: a click stops it". The background is subtracted in power, bin by bin, and a
bin with nothing positive left goes to the floor ([@sec:spectrum-background]). A median is corrected to the mean of the
noise it measures, by 1.59 dB for single frames and less for averaged ones, and the status line shows the correction.
While the subtraction is on, **Bottom** gains an entry at the level below which 5 % of the background's bins lie,
rounded down to 1 dB, for example "-124 dBFS (background)"; releasing Bkg restores the earlier entry. The subtraction
removes steady lines and the mean floor, not the noise's scatter: with single frames the residue still reaches about
the background's own level, and averaging the live spectrum lowers it ([@tbl:spec-bg]). The plots, the cursors, the
octave bands, the band power and the pictures show the subtracted levels, and a picture names the subtraction on its
"Shown:" line; Save CSV, the Measurements panel and the zoom window keep the raw levels.

**Save CSV** saves the spectrum shown, in dBFS, dBFS/√Hz, FS rms or FS rms/√Hz as the view gives it, with the settings;
it holds the levels before any background subtraction, and in full scale even with physical units.

## The spectrogram {#sec:main-page-spectrogram}

The spectrogram shows one channel's spectrum as it changes, each row a spectrum and each level a colour, with the
scaling of [@sec:spectrum-spectrogram]. Its heading gives the channel, the bin, the noise bandwidth, the time between
rows and the time shown, for example "Ch 1 · bin 23.44 Hz · ENBW 35.16 Hz, row 10.7 ms, 10.0 s shown". Then come
**3D**, which opens the 3D waterfall of these rows in a window of its own; a channel button, "Ch 1", which steps to the
next channel; **FFT**, **Top** and **Bottom** with − and +; **Bkg** with its gear; and on the linear scale a **Top**
with −, + and **Auto**. The spectrogram itself has no zoom buttons; its slices do. A colour bar with its labels stands
in the right margin, and a short tick on the time axis marks each break in the data: a pause of the input, rows that
the connection could not carry, the time the page was hidden, or a page that the browser froze or that connected
again. While the page's tab is hidden, it asks for no rows unless the 3D waterfall window is open, so that a hidden page
costs its computer little; the time it was hidden then shows as a gap. With the pointer near a tick, the cursor readout
gives the gap's length, for example "gap 12.5 s", or "break" where no length is known. [@fig:main-spectrogram] shows
the panel.

![The Spectrogram panel of [@fig:main-page]: channel 1 at 2048 points through Hann, the rows of the last 10 s down the
time axis, the newest at the top, in the colour map viridis from −140 dBFS (Bottom) to 0 dBFS (Top); the room's sound
fills it, and the tone shows as a line at 1 kHz in the newest 5
s.](figures/ch05_spectrogram.png){#fig:main-spectrogram width=100%}

The panel's **Channel** chooses the channel. **FFT length** offers 16 to 1 048 576 points, 2048 by default, and
**Window** the spectrum's windows except "Blackman-Harris, 7 terms": "Hann" (the default), "Blackman-Harris, 4 terms",
"Albrecht minimum sidelobe, 7 terms", the four flat tops and "Rectangular". **Overlap** is None, 50 %, 75 % (the
default) or 87.5 %. **Orientation** is "Waterfall (time down)", the default, with frequency across on the spectrum's
axis and the newest row at the top, or "Classic (time across)", with time across, the newest row at the right and
frequency up. **History** is 5, 10 (the default), 20, 30 or 60 s. **Colour map** is viridis (the default), magma,
inferno, cividis, plasma or turbo: the first five grow steadily lighter from Bottom to Top, and cividis suits red-green
colour blindness too, while turbo is a rainbow whose bright middle can look like a band or an edge that is not in the
data. **Top of the colour scale** is 0 (the default) to −60 dBFS and **Bottom of the colour scale** −200 to −80 dBFS,
−140 dBFS by default. **Level axis** is dB or Linear; on the linear scale the colour follows the amplitude, levels more
than 54 dB under Top take the bottom colour ([@eq:spec-linear-colour]), and Top offers steps of 1, 2 and 5 and Auto.

For the spectrogram, the FFT dialog adds **Rows a second, at most**, 100 (the default), 50, 25, 10 or 5, and
**Combined by**, "Power mean" (the default) or "Peak hold". When the FFTs come faster than the limit, the gateway
combines the fewest of them per row that keep the rows within it ([@eq:spec-sgram-combine]). The power mean steadies the
floor, but an event inside one of $k$ combined FFTs reads $10\log_{10} k$ dB low; peak hold keeps such an event's level
and reads the floor higher. At 48 kHz, 2048 points and 75 % the rows come 93.75 times a second, so that a limit of 100
combines nothing; the limit acts at 48 kHz below 2048 points, and at 192 kHz below 8192.

The page keeps at most 4096 rows, in 64 MiB of levels coded in hundredths of a decibel, so that a short row interval
can keep less than History asks for: at the defaults 60 s keeps $4096 \times 10.67\ \mathrm{ms} = 43.7$ s, and the
heading's "… s shown" gives what is kept. A new History, FFT length, overlap, bin width or channel starts the history
empty, and closing the spectrogram drops it, which the page asks about first; Minimize keeps it running.

The spectrogram is drawn with WebGL2 or on a 2D canvas, as **Spectrogram drawing** in the Display section of the
Settings dialog chooses: Automatic (the default) takes WebGL2 where the browser draws it on a graphics processor and 2D
elsewhere, WebGL takes it wherever it exists, a software renderer included, and 2D canvas always draws in 2D; a lost
context or textures too small fall back to 2D. WebGL shows each pixel row as the largest level of the rows that fall
into it and 2D the nearest row, so that an event one row long shows in every WebGL drawing but only now and then in 2D.

**Slices at the cursor** adds two plots under the spectrogram: on the left the row under the pointer, level against
frequency on the spectrogram's axis, and on the right the bin under the pointer, level against time over the history,
newest at the right, both from Bottom to Top in the spectrogram's units. A click holds the point, marked with a cross,
and another click releases it; a held point keeps its place on the plot, so that it shows the row that many seconds
old, and Hold plots stops it. The line under them reads "Row −X s, bin F Hz; a click holds it", or "…; held (a click
releases it)". Each slice has its own zoom buttons, and the slices read the rows as drawn, with the background
subtracted while it is on. The spectrogram's readout gives the frequency, the age in seconds (negative) and the level
under the pointer.

While the 3D window is open, the page asks for the spectrogram's rows even with the spectrogram unticked, and hands the
window the rows it keeps; the window closes with the page. While the spectrogram's background is subtracted, the rows
handed to the window are subtracted too, and the window's Bottom takes the background's entry, while the slices already
in its stack stay as they came.

## The measurements {#sec:main-page-measurements}

The Measurements panel reads the figures of [@sec:distortion] from each channel's averaged spectrum, and the
waveform's figures from the scope's trace. Its summary gives the band, for example "20 to 20000 Hz", and **Save CSV**
saves the tables with the band, in dB and per cent whatever the level axis.

The settings box, whose summary reads "Band: 20 to 20000 Hz, 9 harmonics" (with ", J-test 24 bit" while the J-test
reading is on), holds **Band from (Hz)** and **Band to (Hz)**, 20 Hz and 20 kHz by default; **Harmonics**, 9 by default
and at least 1, where 9 means the second to the tenth harmonic; and **J-test**, Off (the default), "16-bit pattern" or
"24-bit pattern", with **Floor margin (dB)**, 10 by default, and **Set for the J-test** while it is on. A field that is
not valid gives "Enter a valid value for: …". The band's first bin is at least $h + 1$ for the window's half width $h$
([@eq:dist-band]), so that at 8192 points through HFT144D at 48 kHz the default band starts at
$(7 + 1) \times 5.859 = 46.9$ Hz; a longer FFT reaches lower. The source line under the box reads "By the engine" or
"By the gateway", for the process whose results the figures are read from, and gives the band used where it differs
from the band set.

The two tables have a column for each channel that either plot shows. Their rows keep their places and show "-" where
there is no value. The core rows always show; the groups for the dynamic range, the intermodulation, DIM, the multitone
and the crosstalk appear when the signal calls for them and then stay for the session. Where every channel shares a
unit the row's label carries it, for example "THD (%)", and with mixed calibrations each cell carries its own.
[@fig:main-measurements] shows the panel for the tone of [@fig:main-page].

![The Measurements panel for the acoustic loop of [@fig:main-page], unfolded: the waveform table from the scope's
trace and the spectrum table from the averaged spectrum. The speaker's harmonics do not stand out of the room's noise,
so that the harmonic rows and THD read largely that noise in the harmonics' bins ([@sec:distortion-thd-floor]), and
THD+N and SNR are set by the room's noise, most of it below a few hundred hertz; the intermodulation and multitone
rows show "-" for one tone.](figures/ch05_measurements.png){#fig:main-measurements width=40%}

**The waveform table** reads the samples of the trace shown, over the time span and after the input filter, or the
triggered average's samples while it is shown. Its rows are these:

- **RMS level**, in dBFS (or dBV, dBu or dB SPL), as AES17 defines it, so that a full-scale sine reads 0 dBFS and a
  full-scale square +3.01 dBFS; **AC RMS**; **Maximum**, **Minimum** and **Peak to peak**; and **Crest factor**.
- **Frequency (Hz)**. The page first takes a line $f_0$: the channel's fundamental where the trace holds at least two
  of its periods, and otherwise the trace's own largest line from a Hann transform padded to four times its length. It
  removes a moving average over one period of $f_0$, counts the rising crossings of the mean with a hysteresis of 10 %
  of half the peak to peak, and interpolates each crossing; with fewer than two crossings the frequency is $f_0$.
- **Low level**, **High level**, **Rise time**, **Fall time**, **Overshoot (%)**, **Pulse width** and **Duty cycle
  (%)**, after IEEE 181. The two levels are the modes of the two halves of a histogram of 100 bins; the rise and the
  fall run from 10 % to 90 % of the step, the width is taken at 50 %, the overshoot is a percentage of the step, and
  the duty cycle is shown up to 100 %. The trace counts as a pulse train only when the step exceeds a tenth of the peak
  to peak and at least half the samples lie within a tenth of the step of a level; otherwise these rows show "-". The
  edges are the trace's own, so that a rise time near one sample period is the trace's resolution. Times take µs or ms
  by the row's largest value.

**The spectrum table** reads each channel's averaged spectrum in power, whatever the spectrum's Units, with the rows of
[@tbl:main-page-rows].

| Row | What it gives | Defined in |
|---|---|---|
| Fundamental (Hz), Level | The largest line in the band, its lobe's power-weighted centre and its level | [@eq:dist-lobe] |
| THD (%), THD (dB) | The harmonics counted, against the fundamental | [@eq:dist-thd] |
| THD+N (%), THD+N (dB), SINAD (dB) | Everything in the band but the fundamental, against it | [@eq:dist-thdn] |
| SNR (dB), Noise in band, Noise density | The floor between the lines, taken as flat over the band | [@eq:dist-noise] |
| ENOB, full scale (bits) | SINAD referred to a full-scale sine | [@eq:dist-enob-fs] |
| Noise, A-weighted; SNR, A-weighted | The same through the A-weighting | [@eq:dist-a-weight], [@eq:dist-noise-a] |
| Dynamic range, tone at -60 dBFS; Dynamic range, A-weighted | While the level lies from −61 to −59 dBFS | [@eq:dist-dr] |
| Harmonic 2 to Harmonic $H + 1$ (dBc) | Each harmonic's lobe, against the fundamental | [@sec:distortion-measured] |
| IMD method, Tone 1 (Hz), Tone 2 (Hz), IMD (%), IMD (dB), Second order, d2 (%), Third order, d3 (%) | With a second tone within 20 dB of the first; the method's code is SMPTE/DIN, CCIF or Power | [@eq:dist-imd-mod] to [@eq:dist-imd-power] |
| DIM (%), DIM (dB), DIM d2 (%), DIM d3 (%) | With the DIM 30 or DIM 100 signal | [@eq:dist-dim] |
| Multitone tones, Multitone TD+N (%), Multitone TD+N (dB) | With three tones or more within 12 dB of the strongest | [@eq:dist-tdn] |
| Crosstalk (dB) | Each other channel at the strongest channel's line, where 20 dB or more below it | [@eq:dist-crosstalk] |
| J-test tone (Hz), J-test jitter, at least (ps), J-test lines above the floor, J-test line k = 1 to k = 61 (dBc) | While the J-test reading is on | [@eq:dist-jtest-bounds] |

: The rows of the spectrum table, and where the manual defines each. With physical units the levels take the channel's
offset and a second Noise density row gives V/√Hz or Pa/√Hz; ratios do not change. {#tbl:main-page-rows}

On the linear level axis, the levels show as rms amplitudes, the harmonics, the J-test's lines and the crosstalk in per
cent, and SINAD, SNR, the A-weighted SNR and both dynamic ranges as plain ratios; THD, THD+N, IMD, DIM and the multitone
TD+N keep their rows in per cent and in dB, and the frequencies, ENOB and the jitter do not change.

For noise, SNR and THD+N next to a strong tone, keep a window whose ends do not step, HFT144D (the default) or
"Blackman-Harris, 7 terms": through SciPy's flat top the noise reads 0.48 dB high ([@sec:distortion-measured]). For
the CCIF pair at 19 and 20 kHz, AES17's difference-frequency pair and the three-tone signals, raise Band to (Hz) above
20 kHz, or the intermodulation rows stay empty ([@sec:distortion-imd]).

**The J-test reading** needs the J-test pattern at the converter under test, which it does not check: load it on the
Generator page as an arbitrary waveform, preset J-test, 16 or 24 bit, which plays at 0 dB, on an output open in
Exclusive mode at the pattern's word length or longer, or play the same pattern from another source. Until a source
plays the preset, the line under the box asks "Load the J-test pattern to use this reading: Generator page, arbitrary
waveform, preset J-test, 24 bit; or play it from another source."; then it names the source, and warns in the caution
colour of a reading set for the other word length, of "a shared output: the mixer changes the words", or of an output
with shorter words. **Set for the J-test** sets the spectrum to 65 536 points or more, the 7-term Blackman–Harris window
and a linear average until stopped. Triangles in each channel's colour mark the lines on the spectrum, filled where a
line counts and open where it lies within the floor; a line outside the levels shown is held at the plot's edge. Each
line's tooltip gives its frequency and its measured, expected and floor levels, and "J-test jitter, at least" reads
"< X" when no line counts. [@sec:distortion-jtest] derives the reading.

## The tone generator and the signal sources {#sec:main-page-sources}

**Tone generator (tone 1)** plays a sine, the same tone 1 as the Generator page's. **Frequency (Hz)**, 1000 by
default and at least 1, and **Peak level (dBFS)**, −20 by default and at most 0, each have a "±" button that opens a
knob dialog. **Lock to a spectrum bin** plays the centre of the main page's spectrum bin nearest the frequency asked
for, the bin of the Spectrum panel's FFT length, not of the generator's preview, so that a rectangular window shows the
tone without leakage ([@sec:spectrum-coherent]); the field keeps the frequency asked for, and the state line gives the
bin: 997 Hz asked at 8192 points and 48 kHz, for example, reads "Playing 996.094 Hz (bin 170) at -20.0 dBFS peak".
**Outputs** has a numbered box for each output channel, all ticked at first, or reads "no output stream".
**Start tone** and **Stop tone** switch it; a start with no output ticked is refused with "Tick at least one output.",
and a playing tone keeps at least one output. [@fig:main-tone] shows the panel while the tone plays.

![The tone generator's panel while the tone of [@fig:main-page] plays: 1000 Hz asked and locked to a spectrum bin, so
that it plays 1001.953 Hz, bin 171 of the spectrum's 8192 points at 48 kHz, at −30 dBFS peak on outputs 1 and 2; the
panel's summary line says what plays.](figures/ch05_tone.png){#fig:main-tone width=45%}

A change of frequency or level while the tone plays is sent at once: a new frequency cross-fades to the tone's phase as
counted from the output's first frame, and a new level or set of outputs keeps the phase. A positive entry in Peak
level is taken as its negative, since the field takes only levels at or below 0 dBFS. The engine holds the level at its
limit, 0 dBFS unless the engine was started with a lower one, and reports the level it applied; stopping the gateway
switches the tone off, and the engine does so too if the gateway ends or hangs.

The knob dialog stays open beside the page. Frequency runs from 1 Hz to the last millihertz below half the output's
rate, to 1 mHz, and Peak level from −160 to 0 dBFS, to 0.01 dB, with a Unit list that shows it from FS to µFS. A click
on a digit, then + or −, steps it; Left and Right choose the digit, Up and Down step it, and the wheel steps the digit
under the pointer. A playing tone is retuned at each step, its phase running on, at most every 50 ms; a tone that is off
keeps the value for Start tone.

**Signal sources** holds eight sources, chosen by **Source**. **Kind** is "Square, triangle, sawtooth" (the default),
"White noise", "Pink noise", "Sine sweep", "Periodic noise", "Multitone", "Maximum-length sequence" or "DC", and only
the chosen kind's fields show:

- **The waves.** **Shape** is "Square or pulse" (the default), "Triangle" or "Sawtooth", with **Frequency (Hz)**, 1000
  by default, **Duty or symmetry (%)**, 50, **Pulse width**, in samples or µs, which applies to the square alone and,
  while set, makes the duty field show the duty it gives, and **Starting phase (degrees)**, 0.
- **The sweep.** **Sweep** is "Exponential" (the default), "Exponential, synchronized" or "Linear", from **Frequency
  (Hz)** to **To frequency (Hz)**, 1000 and 10 000 Hz by default, over **Length (s)**, 1 s, with **Fade (ms)**, 10 ms,
  and **Repeat every (s, 0: once)**, 0.
- **The noises.** **Distribution** for white noise is Gaussian (the default) or Uniform. Periodic noise has
  **Spectrum**, White (the default) or Pink, a band from **Frequency (Hz)** to **To frequency (Hz)**, and **Period
  (frames)**, 16 to 4 194 304, 65 536 by default. White, pink and periodic noise take a **Seed**, 1 by default.
- **The multitone.** **Signal** is Custom (the default), one of the two-tone signals ("SMPTE, 60 Hz + 7 kHz, 4:1",
  "DIN, 250 Hz + 8 kHz, 4:1", "DIN, 70 Hz + 7 kHz, 4:1", "CCIF, 19 + 20 kHz", "CCIF, 13 + 14 kHz", "AES17 MD, 41 Hz +
  7993 Hz, 4:1" and "AES17 DFD, 18 + 20 kHz") or one of the three-tone signals ("Borberly, 9 + 19.03 + 20 kHz",
  "Cordell, 9 + 10.05 + 20 kHz" and "Klingelnberg, 10.504 + 19.027 + 19.997 kHz") of [@tbl:dist-signals]. A custom
  multitone takes **Tones (Hz)**, "1000 3000" by default, at most four tones, and **Tone levels (dB)**, "0 0".
  **Phases** is Schroeder (the default), Random or Zero, and **Period (frames)** applies as for periodic noise.
- **The others.** **Order**, 2 to 20, 16 by default, sets the maximum-length sequence, and **Value (FS)**, −1 to 1,
  0 by default, the DC level. Every kind but the sweep, whose Fade serves instead, takes **Ramp (ms)**, 10 by default.

The level field's label follows the kind: "Peak level (dBFS)" for the waves, the sweeps and the sequences, "RMS level
(dBFS, a full-scale sine is 0)" for white, pink and periodic noise, and "Peak level of the sum (dBFS)" for a multitone,
so that 0 dBFS never clips the sum ([@eq:dist-crest]). Its default is −20. A band-limited square peaks above its level,
since its edges overshoot by 8.9 % of the step, $1 + 2 \times 0.089 = 1.18$ times or 1.4 dB, and a pulse two samples
wide peaks 7.4 dB above it. The engine holds every sample above the output's level limit at the limit, a digital
clipping; an analog stage may clip between the samples, which depends on hardware that the program does not know. A
level that keeps the waveform's peak under 0 dBFS avoids both.

One button reads **Start source n** or **Stop source n**; a changed setting of a playing source applies at once, with a
cross-fade, and a start with no output ticked is refused with "Tick at least one output.", since the source would
then play on no output. The state line reads, for example, "Source 1: square, -20.0 dBFS peak, bursts of 0.1 s every
1 s", and names the crest factor of a multitone and the length of a sweep. A sweep stopped finishes the sweep in
progress. The Bursts box, "Bursts: off" or "Bursts: X s on every Y s", sets **Burst period (s, 0: off)** and **On
time (s)** with **Set the bursts**.

## The Engine, Events, Input and Output panels {#sec:main-page-io}

**Engine** shows the engine process's id, and whether the scope and the spectrum are computed by "the engine" or by
"the gateway's reference code (the engine publishes no results)"; the input and output streams, each with its device,
rate, channels, format, mode, wait mode, buffer, measured rate and state; "Input packets: N" and a table of every input
counter; and the last error. **Reset counters** sets the input stream's counts (packets, gaps, discontinuities,
time-stamp errors, repeats, corrections) back to zero, and the frames the gateway missed too. The panel's summary is
the gateway's status. **Events** lists the newest engine events, newest first, as "number: name, stream s, index i",
with an argument where there is one; its summary reads "latest: name" or "none".

**Input** gives the input stream, for example "48000 Hz, 2 channels, float32.", its mode, and its gain, "Gain: not
reported" where the system gives none, with **Gain and microphone…**. That dialog lists the gains that act on the
input, each with its kind: an analog gain raises the signal before conversion and is offered for setting, while a
digital gain scales the samples and their noise together, so that the engine keeps each digital stage it knows at
0 dB, or at its step nearest 0 dB; a gain that the device does not identify is left as found and offered as an analog
one. The Gain line sums the known gains on the microphone in use. The dialog also chooses the microphone, and
**Channels** maps a two-channel device's channels to In 1 and In 2 for every measurement: "In 1 left, In 2 right",
"Both from left", "Both from right" or "In 1 right, In 2 left". The devices, modes and rates themselves are chosen in
the Settings dialog, which the gear in the header opens.

**On Windows.** The mode line reads "Mode: Exclusive. Windows does not process the input.", "Mode: Shared, raw.
Windows' processing is bypassed." or "Mode: Shared. Windows processes this input…". Where Windows applies effects to a
shared input, the panel opens with "Windows applies … to this input, which alters what is measured.", and offers **Use
Shared, raw**, **Use Exclusive**, **Open Windows sound settings** and **Switch enhancements off while measuring…**, the
last after a confirmation; **Restore Windows' setting** undoes it. In the gain dialog, Windows' Endpoint level is a
digital gain where Windows applies it in software, bypassed in Exclusive mode, and of unknown kind where the device
applies it.

**On Linux.** The mode line reads "Mode: Exclusive. The engine opens the card directly, without PipeWire." or "Mode:
Shared. The input goes through PipeWire." In Shared mode PipeWire sets the card's mixer: the gain dialog shows its
combined route gain for those stages, the card's controls read "set by PipeWire", and the Gain line leaves the combined
gain out.

**On Android.** The mode line reads "Mode: Exclusive. The input bypasses Android's mixer." or "Mode: Shared, raw.
Unprocessed input asked of Android."

The input filter's line reads "Input filter: none" or summarises the filter set on the Filters page, a high-pass, a
low-pass or imported coefficients per channel, which **Filters…** opens. The filter applies to the scope, the spectrum,
the spectrogram, the meters and the X–Y display, whose plots then say "filtered"; the lock-in reads the unfiltered
input. A table gives each channel's Peak, RMS and Headroom over the latest 250 ms before the filter, in dBFS with the
RMS of a full-scale sine as 0 dBFS, and the headroom relative to the largest absolute sample. The line under it gives
"Clipped samples N", in the error colour when N is above 0, and "Zero runs N" in the caution colour, runs of more than
10 exact zeros on a channel that carried signal, which suggest data replaced by silence; its "×" clears both, as Reset
counters does.

**Output** gives the output stream, for example "48000 Hz, 2 channels, float32. Mode: Shared.", and the volume, "Volume:
−x.xx dB, slider at y %." or "Volume: not readable.".

**On Windows.** The volume is the device's volume.

**On Linux.** The volume is the ALSA Master control, or PCM where the card has no Master.

**On Android.** The volume is the media volume.

## Measurements step by step {#sec:main-page-procedures}

**THD+N of a loopback at 1 kHz.**

1. Connect an output to an input with a cable. This measures the interface's own distortion, which every later
   measurement through it carries.
2. In the Settings dialog choose the devices. On Windows choose a mode without Windows' processing, Exclusive or
   Shared, raw; the Input panel warns when effects alter what is measured.
3. In "Tone generator (tone 1)" keep **Frequency (Hz)** at 1000 and **Peak level (dBFS)** at −20, tick the outputs and
   press **Start tone**. Tick **Lock to a spectrum bin** for a tone without leakage; AES17 measures THD+N at −1 and
   −20 dBFS, and 997 Hz is its test frequency ([@sec:spectrum-coherent] gives its bins).
4. Keep the window at HFT144D, or choose "Blackman-Harris, 7 terms", and choose an average, for example "Linear, FFT
   frames": the default, the latest frame alone, leaves the noise scattering from frame to frame.
5. Watch the header's "Input clipping" badge and the Input panel's Clipped samples and Headroom, and tick **Skip clipped
   frames** for a long average.
6. Unfold Measurements, check the band (20 Hz to 20 kHz, nine harmonics), and read THD+N, SINAD, SNR, THD, the
   harmonics and ENOB.
7. Measure the device the same way and read its figures beside the loopback's. Do not subtract the loopback: harmonics
   add as phasors, and a difference of powers can even turn negative ([@sec:distortion-sweeps]).
8. Save the tables with the Measurements panel's **Save CSV**, or keep everything with **Snapshot**.

**The dynamic range after AES17.** Play a tone at −60 dBFS, for example at 997 Hz, and read "Dynamic range, tone at
-60 dBFS" and "Dynamic range, A-weighted", which show while the level lies from −61 to −59 dBFS ([@eq:dist-dr]).

**The noise floor and its density.** Set the Spectrum panel's Units to "dBFS/√Hz", so that broadband noise reads the
same whatever the FFT length and the window, average linearly, and read "Noise in band" and "Noise density"; the
table's density is a density whatever Units says. The linear level axis shows a density in V/√Hz as data sheets give
it, but hides levels more than about 50 dB under Top.

**Noise below one channel's own floor.** Split the device's output to two inputs, choose the cross-spectrum's Form
"Real part, signed" and the pair, average with "Linear, until stopped" through HFT144D at 50 % overlap in the density
view, and check the polarity with a tone common to both channels; tick **Invert second** if one input inverts. The
line gives how far the unshared noise has fallen; 10 dB takes about 100 frames. The real part needs the common signal
in phase on both channels: at 45° it reads 1.51 dB low, since $10\log_{10}\cos 45° = -1.51$ dB, and one frame of delay
at 48 kHz is 150° at 20 kHz.

**Intermodulation.** In Signal sources choose Kind "Multitone" and a Signal such as "SMPTE, 60 Hz + 7 kHz, 4:1" or
"CCIF, 19 + 20 kHz", and press **Start source 1**. The Measurements panel adds the intermodulation rows, the method
following the tones' frequency ratio; a three-tone signal gives the multitone rows. For the signals with a tone at
20 kHz, raise **Band to (Hz)** first, to half the rate for example.

**The J-test.** Load the J-test preset on the Generator page and play it on an output in Exclusive mode at the
pattern's word length or longer. Choose the pattern in **J-test**, press **Set for the J-test**, and read the J-test
rows and the marks once the average has run long enough ([@sec:distortion-jtest]).

**A response buried in noise.** Choose Trigger type "Generator tone" with "Tone 1 (the tone generator)", which has no
trigger jitter, and Averaging "Linear, triggers" with 64 triggers, which lowers the noise by 18.1 dB. For the spectrum,
tick **Trigger with scope** and choose a vector average.

**Rare glitches.** Set Persistence to Infinite or 2 s with Counts "Once per trace", and press **Single trace** again and
again to build the picture one trace at a time.

**Steady hum or spurs.** Press **Bkg** with no signal present, then apply the signal, and average the spectrum to see
below the background, since single frames leave a speckle at about the background's level.

**Short events in the spectrogram.** Choose Combined by "Peak hold" where the row limit combines FFTs, so that an event
one FFT long keeps its level; WebGL drawing shows events one row long in every drawing.

**Pulse figures.** Choose a span that holds a few samples per edge and read the rise and fall times, the overshoot, the
pulse width and the duty cycle; a sine or noise gives "-".

## The main page from a program, over the REST routes {#sec:main-page-rest}

A program can do through the gateway what the main page does there: set the scope, the spectrum, the spectrogram, the
measurement band, the tone and the sources, and read the traces and the figures, over three HTTP routes on the gateway's
own port. It acts as one more page of the gateway, the program's page, so that a setting it changes is the instrument's:
an open page follows it as it follows another page, and after any message but `views` and `display` shows "A program at
ADDRESS sent TYPE" in its header for 5 s. What the main page computes in its own script, such as the cursors, the band
power or the background subtraction, a program computes itself ([@sec:main-page-rest-page]). This section gives the
routes, which [@sec:lockin-page-rest] and [@sec:fra-page-rest] use as well, and then the main page's messages.

### The three routes and the program's page {#sec:main-page-rest-routes}

The routes are on the gateway's port, 8765 unless `--port` set another or the gateway moved to the next free one, so
that a program on the same computer reaches them at `http://127.0.0.1:8765`. The gateway listens on every network
interface by default and asks for no password, so that any device on those networks can control the instrument through
them; `--local-only` keeps the gateway to this computer. [@tbl:rest-routes] lists the routes.

| Route | What it does |
|---|---|
| `POST /api/v1/message?wait=S` | Handles one message as the program's page's, as it handles a page's, and answers with the replies, the messages sent to the program meanwhile and the newest sequence numbers |
| `GET /api/v1/state?field=PATH` | The state, as the pages get it, or the one value at `PATH` |
| `GET /api/v1/traces/NAME?after=N&wait=S` | The newest result kept under `NAME`: a binary frame, such as a scope trace or a spectrum, or a JSON message, such as the readout |

: The REST routes; each query parameter may be left out. {#tbl:rest-routes}

**Messages.** The body of a `POST` is one message, a JSON object with its `type`, exactly as the pages send it, of at
most 1 MiB. Its numbers are plain JSON numbers: the pages' fields take SI prefixes such as `1.5k` and convert them in
the page's own script, while the routes, the gateway and the engine read no prefix, so that `"1.5k"` reaches the tone as
no number and the tone answers "frequency or level is not a number". A field left out keeps its value, as on the pages,
except the `run` message's `running`, which is `true` when left out. The answer is a JSON object with the message's
`type`, the program's page's number `page`, and:

- `replies`: the replies that the state tags for the program's page, by their paths, such as `tone.message` or
  `spectrum.message`; a refusal by the engine reads `"refused: …"`;
- `messages`: the messages sent to the program's page alone while the request was handled, such as the FRA's reply
  to a start;
- `sequences`: the newest sequence number of every name the program's page keeps, from which the program asks for
  what comes after its command;
- `done` and `waited_s`: `false` while a run that the program started was still going when the wait ended, `true`
  otherwise, and how long the request waited.

`wait=S` waits, after the message has been handled, until no run that the program started is still going, or for `S`
seconds: an FRA run or alignment, a curve fit, a sweep, an impedance sweep, the STI levels, a recording's start, an
export, a preset's load and the zoom spectrum's single acquisition. Nothing on the main page is such a run, so its
messages need no wait. A body that is not a JSON object with a `type` is answered `400`, a body over 1 MiB `413`.

**Views.** The program's page, made at the program's first request, shows no view at first. A `views` message names
the results it wants sent: `scope`, `spectrum`, `spectrogram` and `readout` for the main page's plots and figures,
`persist` for the scope's persistence, and the other pages' own, such as `lockin`, `fra`, `meters` and `impedance`. A
name left out of the message is off, except `scope`, `spectrum`, `spectrogram` and `readout`, which are on unless the
message says `false`, as they are on a page by default; a program therefore names those four every time. From the
program's first request on, the gateway reads the scope's and the spectrum's results as it does for an open page,
and it computes the readout and the spectrogram while a view asks for them. The views last until the program changes
them, also after it has ended, and the work they start in the gateway and the engine goes on with them, so that a
program asks for none when it is done:

```json
{"type": "views", "scope": true, "spectrum": true, "spectrogram": false, "readout": true}
```

```json
{"type": "views", "scope": false, "spectrum": false, "spectrogram": false, "readout": false}
```

**The state.** `GET /api/v1/state` gives the state message, the settings in force and the streams, as every page gets
it. `?field=` with a dotted path gives one value, members by name and a list's elements by their index from 0, for
example `?field=scope.span`, `?field=input.rate` or `?field=sources.0.on`; a path that the state does not hold is
answered `404`.

**Traces.** The program's page keeps the newest message under each name, numbered from 1 as they come: a binary frame
under the name of its kind (`scope`, `spectrum`, `spectrogram` and `persist` for the main page) and a JSON message under
its `type` (`readout`). `GET /api/v1/traces/NAME` answers with the newest, its number in the header `Message-Sequence`;
for a scope trace and a spectrum the headers `Message-First-Index` and `Message-End-Index` give the capture indices of
the input it was computed from. `after=N` asks for a message numbered above `N`, and `wait=S` waits up to `S` seconds
for one; when none comes, the answer is `204` with no body if `N` is 1 or more, and `404` if `N` is 0 and nothing has
come under the name, with the view to ask for when that view is off. Since only the newest message is kept, a program
that asks with `after=` the number it last read misses none of the newest, and skips those that came between two of its
requests, as a page that draws at a lower rate does.

**A binary frame** begins with a header of 32 bytes, little-endian: `kind`, `channels`, `points` and `flags` as
unsigned 32-bit integers, then `x0` and `dx` as 64-bit floats. For a scope trace (kind 1) and a spectrum (kind 2) the
header is followed by `channels` × `points` 32-bit floats, one channel after another: the samples in full scale, at
`x0 + k*dx` seconds from the trigger, or the levels in dBFS, at `x0 + k*dx` hertz. The flags say how to read them:

- `flags & 1`: the scope's values are minimum and maximum pairs, alternating, which it sends when the span holds more
  samples than the plot has room for; `points` counts both, and pair `k` lies at `x0 + k*dx`;
- `flags & 2`: the spectrum's last row is the cross-spectrum of the pair, and with `flags & 4` that row is the signed
  real part in linear values, not dB;
- `flags & (1 << 20)`: the scope's row also holds `m` samples before the span and `m` after it, `m` being
  `(flags >> 24) & 255`, for the band-limited curve; the span is values `m` to `points - m - 1`.

```python
import struct
import numpy as np

kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
m = (flags >> 24) & 255 if kind == 1 and flags & (1 << 20) else 0  # samples beyond each end of the span
values, points = values[:, m:points - m], points - 2 * m  # the span alone
x = x0 + dx * np.arange(points // 2 if flags & 1 else points)  # pairs: values[:, 0::2] and values[:, 1::2]
```

The spectrogram's frames hold rows of levels in hundredths of a dB after a longer header, and the persistence's frames a
picture of a byte a pixel after a header of its own, coded and compressed as its flags say;
`frontend/examples/rest_persist_example.py` decodes the persistence. Only the spectrogram's newest batch of rows is
kept, so that a program polling it loses the rows between its requests; a continuous record is a recording's.

**A fresh result.** A setting reaches a result only after input measured with it. For a spectrum measured with the
settings just sent, a program restarts the average, takes `sequences.readout` from the answer, follows `readout` with
`after=` and `wait=` until its `segments` reaches its `target`, or 1 where `target` is 0 (the latest frame alone, a
peak hold, an average without end), and then fetches `spectrum`; for a linear average of a count or of a length in
seconds the readout's `complete` turns `true` then too. the state's `spectrum` record carries no `complete` while the
engine computes the spectrum. The scope's trace after a change is the next one, since the gateway does not send a
trace published before the command; but a view just asked for receives the newest trace kept at once, so that a
program follows `scope` from the sequence number its command's answer gave.

### The main page's controls as messages {#sec:main-page-rest-messages}

[@tbl:main-page-rest] gives the message of each part of the page, the fields that the page sends and where the result
comes back; channels and outputs count from 0 in the messages, as they do not on the page.

| Part of the page | Message and its fields | What comes back |
|---|---|---|
| Scope | `scope`: `span` (s, 1e-4 to 10), `position` (0 to 1), `mode` (`auto`, `normal`, `free`), `trigger` (`edge`, `window`, `pulse`, `generator`), `channel`, `level` (FS), `slope` (`rising`, `falling`, `either`), `hysteresis` (FS), `holdoff` (s), `low` and `high` (FS) with `window_when` (`exit`, `enter`), `pulse_negative`, `pulse_condition` (`shorter`, `longer`, `inside`, `outside`), `width_min` and `width_max` (s), `gen_tone` (0 to 3) with `gen_phase_deg`, `pixels` (the plot's width, which sets how many points a trace carries), and `action` (`run`, `stop`, `single`) | Trace `scope`; state `scope`, the trigger's kind under `scope.type` and the run state under `scope.run_state`; reply `scope.message`; the readout's `triggered` |
| Triggered average | `scope_average`: `mode` (`off`, `linear`, `exponential`), `length_by` (`count`, `unbounded`), `count`, `action` (`restart`, `stop`, `continue`) | The `scope` trace is the average while the readout's `scope_average.showing` is true; the readout's `scope_average` gives `records`, `target` and `complete` |
| Persistence | `persist`: `on`, `count` (`record`, `sample`), `length_by` (`records`, `seconds`, `infinite`), `length`, `width` and `height` (pixels, at least 16), `ranges` (one pair of levels in FS a channel), `seq` | Trace `persist`, view `persist`; state `persist` |
| Spectrum | `spectrum`: `nfft` (a power of two, 256 to 524288), `window`, `overlap` (0 to 31/32), `average` (`none`, `linear`, `exponential`, `peak`) with `length_by` (`count`, `seconds`, `unbounded`), `count` and `seconds`, `vector`, `triggered`, `reject_overload`, `cross` (`off`, `real`, `real_signed`, `magnitude`) with `pair` and `invert`, and `action` (`restart`, `stop`, `continue`) | Trace `spectrum`; the readout's `segments`, `target`, `complete`, `equivalent_segments` and `rejected`; state `spectrum` with `bin_hz` and `enbw_bins`; reply `spectrum.message` |
| Spectrogram | `spectrogram`: `nfft`, `window`, `overlap`, `channel`, `max_rows` and `combine` (`mean`, `peak`) | Trace `spectrogram`; state `spectrogram` with `bin_hz` and `row_interval_s` |
| Measurements | `measure`: `f_lo` and `f_hi` (Hz), `harmonics`, `jtest` (0, 16 or 24) with `jtest_margin_db` | The readout's `measurements.spectrum` and `measurements.waveform`, one entry a channel, and `peaks`; the view `readout` alone |
| Tone generator | `tone`: `on`, `freq_hz`, `dbfs` (peak), `channels` (a mask of outputs, bit `c` for output `c + 1`), `lock_fft_bin` | State `tone`, with the frequency played and `applied_dbfs`; reply `tone.message` |
| Signal sources | `source`: `slot` (0 to 7; the gateway makes slots 6 and 7 the pass-through of inputs 1 and 2), `kind`, `on`, the kind's fields as the panel shows them, and `channels` | State `sources.K`; reply `sources.K.message` |
| Hold plots | `run`: `running` (`false` holds every page's plots, the program's too) | State `running` |

: The main page's messages and their results. The window's names are `hft144d`, `hft116d`, `hft90d`, `flattop`,
`blackmanharris7`, `albrecht7`, `blackmanharris`, `hann` and `rect`. {#tbl:main-page-rest}

The readout, which the gateway sends at most five times a second while the view `readout` is on, carries the
figures of the Measurements panel: `measurements.spectrum[c]` holds the fundamental's `f1_hz` and `level_dbfs`, the
`harmonics`, `thd_pct`, `thd_db`, `thdn_pct`, `thdn_db`, `sinad_db`, `snr_db`, `enob`, the noise figures and, where
they apply, `intermod`, `multitone`, `crosstalk` and `jtest`, or `null` for a channel without a fundamental in the band;
`measurements.waveform[c]` holds the waveform's figures, from `rms`, `pp` and `crest` to the pulse figures `rise_s`,
`fall_s`, `overshoot_pct`, `width_s` and `duty_pct`. The figures are the gateway's, computed whatever views the plots
have, and the same as the panel shows before its units.

Settings sent without an `action` while the scope is stopped are kept and reach the engine at the next `run` or
`single`. The page's Single frame of the spectrum and its Set for the J-test are sequences of these messages, not
messages of their own: Single frame sends `continue` and then `stop` when the next spectrum comes.

```json
{"type": "scope", "span": 0.01, "mode": "auto", "trigger": "edge", "channel": 0, "level": 0.0,
 "slope": "rising", "position": 0.1, "action": "run"}
```

```json
{"type": "spectrum", "nfft": 8192, "window": "hft144d", "overlap": 0.5, "average": "linear",
 "length_by": "count", "count": 16, "action": "restart"}
```

```json
{"type": "tone", "on": true, "freq_hz": 997, "dbfs": -20, "channels": 3}
```

### A program that plays a tone and reads its distortion {#sec:main-page-rest-program}

The program below plays tone 1, waits half a second for the tone to come through a wired interface to the input,
restarts a linear average of 16 FFT frames, so that the average holds only frames measured with the tone, waits until
it is complete, and reads the spectrum and the THD+N; it needs Python 3.9 or later and NumPy, its HTTP requests the
standard library alone. The functions `post` and `trace` serve the programs of the other chapters as well.
`frontend/examples/rest_example.py` takes the same steps with its checks, prints the strongest line and draws the
scope and the spectrum.

```python
import json
import struct
import time
import urllib.error
import urllib.request

import numpy as np

URL = "http://127.0.0.1:8765"


def post(message, wait=0):
    """Sends one message; returns the answer, with replies, messages and sequences."""
    request = urllib.request.Request(f"{URL}/api/v1/message?wait={wait}", data=json.dumps(message).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=wait + 30) as answer:
        return json.load(answer)


def trace(name, after=0, wait=0):
    """The newest message under a name after sequence number `after`: (sequence, body), or None when none came."""
    try:
        with urllib.request.urlopen(f"{URL}/api/v1/traces/{name}?after={after}&wait={wait}", timeout=wait + 30) as r:
            return None if r.status == 204 else (int(r.headers["Message-Sequence"]), r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:  # nothing has come under the name yet
            return None
        raise


post({"type": "views", "scope": False, "spectrum": True, "spectrogram": False, "readout": True})
try:
    post({"type": "tone", "on": True, "freq_hz": 997, "dbfs": -20})
    time.sleep(0.5)  # the tone's way from the output to the input
    answer = post({"type": "spectrum", "average": "linear", "length_by": "count", "count": 16, "action": "restart"})
    seq, deadline = answer["sequences"].get("readout", 0), time.monotonic() + 60
    while True:  # until the average of 16 frames measured with the tone is complete
        if time.monotonic() > deadline:
            raise RuntimeError("no complete average within 60 s")
        got = trace("readout", after=seq, wait=5)
        if got is not None:
            seq, readout = got[0], json.loads(got[1])
            if readout.get("complete"):
                break
    _, frame = trace("spectrum")
    kind, channels, points, flags, x0, dx = struct.unpack_from("<IIIIdd", frame, 0)
    level_dbfs = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=32).reshape(channels, points)
    first = readout["measurements"]["spectrum"][0]  # None without a fundamental in the band
    thdn = first and first.get("thdn_db")  # None where the figure has no value
    print(f"peak {level_dbfs[0].max():.1f} dBFS; THD+N", "-" if thdn is None else f"{thdn:.1f} dB")
finally:
    post({"type": "tone", "on": False})
    post({"type": "views", "scope": False, "spectrum": False, "spectrogram": False, "readout": False})
```

### What stays in the page {#sec:main-page-rest-page}

The main page computes some of what it shows in its own script, from the traces and the state that a program receives
as well; a program that wants them computes them the same way.

- **The display.** The cursors and their readouts, Zoom, the vertical range and Auto, Draw and the band-limited curve,
  the frequency axis, Top and Bottom, the spectrogram's history, orientation and slices, and the persistence's colours
  and fade.
- **The spectrum's views.** Units and the density view, the linear level axis, the octave bands and the band power are
  computed from the spectrum; the `spectrum_view` message only keeps the page's choice of them in the gateway. The
  background subtraction is the page's alone.
- **Physical units.** The page converts full scale to volts and pascals with the calibration that the state's
  `calibration` holds; the routes give full scale.
- **Sequences and checks.** Single frame and Set for the J-test (above); the J-test pattern line and its marks; the
  levels of a multitone's tones, which the page computes from the signal's tone levels and the sum's peak and sends as
  `tones`, so that a program sends `tones` itself; and the page's refusal of a tone or a source with no output ticked,
  which the gateway takes and plays on no output.
- **Pictures** of the plots, which the page draws from its own canvases.

The Save CSV buttons fetch files that the gateway builds: `GET /api/trace/scope.csv`, `GET /api/trace/spectrum.csv`
(with `?units=density`, `?axis=linear` or both for the other views) and `GET /api/trace/measurements.csv`, each with the
columns in physical units when a calibration is in force. These routes are outside `/api/v1/` and their answers carry
no `Access-Control-Allow-Origin`, so that a program reads them while a page of another site in a browser cannot.

## What spoils a measurement {#sec:main-page-pitfalls}

- **Clipping at the input.** One clipped frame carries the clipping's harmonics over the whole spectrum and can raise
  the floor of a long average for good: products 60 dB above the floor in one frame of a 100-frame average raise it by
  $10\log_{10}(1 + 10^6/100) = 40$ dB ([@eq:spec-clip-rise]). Skip clipped frames, the header's clipping badges and the
  Clipped samples count guard against it.
- **The output's level limit and overshoot.** Samples above the limit, 0 dBFS by default, are held at it; band-limited
  squares overshoot by 1.4 dB, and an analog stage may clip between samples. The tone's state line shows the level
  applied, and the Generator page warns "Tone generator: held at the level limit."
- **Windows' input processing.** Effects on a shared input alter what is measured; the Input panel says so.
- **Leakage.** A tone between two bins reads low by the window's scalloping loss, up to 3.92 dB through the rectangular
  window, while the flat tops read within 0.01 dB. SciPy's flat top leaks a skirt that falls only 6 dB per octave and
  changes from frame to frame ([@sec:spectrum-end-step]), and reads noise 0.48 dB high. Lock to a spectrum bin removes
  the leakage of the program's own tone.
- **Low frequencies and band edges.** The measurement band starts at least $h + 1$ bins up, so that low frequencies need
  a long FFT; a tone within a few bins of a band's edge counts only in part, and a lobe that crosses the measurement
  band's top is not read.
- **Averages.** The latest frame alone scatters from frame to frame; overlap lowers the frames' worth; a change of the
  FFT settings, the cross pair or Invert second restarts the average; and reopening the input loses the average and the
  spectrogram's history, which the Settings dialog asks about first.
- **The cross-spectrum.** Its real part needs the common signal in phase, an inverted input empties it, and noise that
  the channels share does not average away.
- **The background subtraction.** It removes the mean, not the scatter; a median left uncorrected would leave 31 % of
  the noise, which the page corrects; and a line whose level changes by 0.1 dB leaves −16.3 dB of itself.
- **The scope at long spans.** The raw samples' extremes miss peaks between samples, a moiré that can read up to
  6.02 dB low near a third of the rate ([@eq:spec-scope-beat]). The long spans, the persistence and the cursor stay on
  the raw samples; the spectrum, or the Meters page's true peak, gives the true amplitude.
- **The band-limited curve** rings next to steps and clipping, by design.
- **Trigger jitter in an average.** An edge trigger on a noisy signal smooths the high frequencies of the average; the
  Generator tone trigger does not.
- **The spectrogram.** The power mean reads events one FFT long $10\log_{10} k$ dB low, and the history kept can be
  shorter than History asks.
- **Gaps in the data.** Zero runs may be data replaced by silence; frames missed by the engine's analysis or the gateway
  are reported under the scope's buttons; and data that stop show "no data since …".
- **The interface's own distortion** is in every measurement through it, which is why a loopback is measured beside
  the device.
