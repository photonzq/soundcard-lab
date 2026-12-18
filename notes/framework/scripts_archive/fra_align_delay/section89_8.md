### 89.8 The pilot's search widened to the buffering plus 2 s, and what the Linux loop needed

On the Linux test computer, with PipeWire's default devices switched to the USB interface's loop (the shared path at
48 kHz), the FRA's live check of a stepped run failed under Section 89.3's rule with "No alignment signal found.". The
build before Section 89 had completed the same run, its points at the level of the room's noise, its phases scattered,
and its offset 41981 frames. That offset, read as a path of 0.87 s, suggested that the pilot arrived after the run's
search, the streams' buffering plus 0.5 s, and the search was widened (below). It was the offset of a noise peak, not
the path.

**What the path is.** A probe (`scripts_archive/fra_align_delay/linux_path_probe.py`) played a 1 s pilot through Align
delay at $-16$ dBFS on output 1, copied the rendered output and both inputs for 6 s, and correlated the pilot with each
input over every lag of the record. The pilot arrives 0.119 s after the command on both inputs, an offset of 1213 frames,
inside even the 0.5 s search (the engine's buffers are 200 ms each way there, so that search spans about 0.9 s). Its
quality is 0.0247 on input 1 and 0.0243 on input 2, against $6/\sqrt{48000} = 0.0274$ for 1 s, and the largest
correlation elsewhere is 0.019 and 0.021. The inputs read $-67.5$ and $-68.9$ dBFS rms throughout, with the pilot playing
or not. By Eq. (331) a quality of 0.025 is a per-sample signal-to-noise ratio of $0.025^2 = 6 \times 10^{-4}$, $-32$ dB:
the pilot's rms of 0.0913 FS ($-20.8$ dBFS) arrives at about $-67.5 - 32 = -99.5$ dBFS, a loss of about 79 dB, where
the loop's $-20.4$ dB and the sink's volume of 0.40 ($-23.9$ dB if PipeWire's volume is cubic) would give about 44 dB.
Why the loss is 35 dB larger, and the noise $-67.5$ dBFS rms, was not looked into.

A run's 0.35 s pilot needs $-26.7$ dB per sample (Table 211), so on this path every run's own pilot fails, and the former
0.02 rule took a noise peak. **Section 89's remedy works:** Align delay of 3 s, whose limit is $6/\sqrt{144000} =
0.0158$, found the pilot at quality 0.0229 and kept a delay of 1169 frames, and a stepped run of 8 points, 100 Hz to
10 kHz, then completed using it, with no pilot of its own (`linux_align_probe.py`).

**The search widened.** Before the probe, a stepped run and Align delay were made to search for their pilot over the
engine's search plus 1.5 s, the streams' buffering plus 2 s, as far as the input ring holds it after the pilot, and never
over less than the engine's search (`fra_pilot_search` and `kFraPilotSearchExtraSeconds` in `engine/src/fra_run.h`). The
input ring holds at least 10 s at every rate, so a run's 0.35 s pilot always gets the whole 2 s; at 48 kHz an Align time
up to 8.9 s does too, a longer one a shorter search, down to the engine's own at 10.4 s, beyond which Align delay
refuses, as before. The impulse methods keep the 0.5 s, which enters their record and impulse result (at most 524288
frames, 2.7 s at 192 kHz). The probe shows this path did not need it; a path longer than the buffering plus 0.5 s, as
through a wireless or network link, would.

**What it costs.** The alignment waits for its whole window, pilot and search, so a run without a delay kept starts
measuring about 1.5 s later, and Align delay takes its time plus about 2.1 s. A wider search also gives unrelated noise
more lags: with an assumed 0.1 s of buffering, $L = 2.1\ \mathrm{s} \times f_s$, 100800 lags at 48 kHz and 403200 at
192 kHz, and by Eq. (330) noise passes $6/\sqrt{N}$ in $2 \times 100800 \times 9.87 \times 10^{-10} = 2.0 \times 10^{-4}$
of the alignments at 48 kHz and $8.0 \times 10^{-4}$ at 192 kHz, against $5.7 \times 10^{-5}$ and $2.3 \times 10^{-4}$
before. Its largest correlation at 0.35 s and 48 kHz rises from 0.035 to $\sqrt{2\ln 100800}/\sqrt{16800} = 4.80 \times
0.00772 = 0.037$, still below 0.046.

**Checks.** `engine/diagnostics/dsp_checks.cpp`: `fra_pilot_search` gives 96000 frames for the 0.35 s pilot in a ring
of $2^{19}$ (24000 plus 72000), 91808 for a 9 s pilot there (what the ring holds after it), 48256 for the 0.35 s pilot
in a ring of $2^{16}$, and 24000, the engine's search, for a 1.25 s pilot in that ring. Through the check's loop, a path
of 0.75 s (36000 frames, past the 0.5 s) is found by a stepped run, which reads every point at the loop's gain within
$7 \times 10^{-8}$ dB and 0° within $4 \times 10^{-9}$°. A path of 2.1 s, past the widened search, still ends "No
alignment signal found.". All 826 checks pass, three times running. The check's writer stops 400000 frames past a run's
start, less than its rings hold, so that a worker reading late on a busy computer still finds its frames: one full check
run, with other builds running, had failed in this program and passed when run again. On the Linux test computer the
build with its checks passes (page checks skipped, no Node.js there), and the three stepped live checks on the loop
still fail with "No alignment signal found.", as the probe explains.
