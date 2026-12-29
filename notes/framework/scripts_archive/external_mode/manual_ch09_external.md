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
