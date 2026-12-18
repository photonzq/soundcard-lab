### 89.8 The pilot's search widened to the buffering plus 2 s

On the Linux test computer, with PipeWire's default devices switched to the USB interface's loop (the shared path at 48
kHz), the FRA's live check of a stepped run failed under Section 89.3's rule with "No alignment signal found.". The
build before Section 89 had completed the same run, but its points read nothing. The received levels were $-99$ to
$-112$ dBFS, at or below the room's noise, against a loop of $-20.4$ dB at full volume (the PipeWire sink stood at
0.40). The gains read $-83$ to $-96$ dB, the phases were scattered, and two points had no value. That run had taken a
noise peak for its pilot, at a quality between the former 0.02 and the new $6/\sqrt{N} = 0.046$, where Eq. (329) puts
unrelated noise at 0.35 s and 48 kHz (0.035). Its windows then lay off the tones. Two other checks on the same path saw
the previous tone for about 0.87 s after a change.

A run looks for its pilot from the input written at its start, over the streams' buffering plus 0.5 s: the engine's
search, its output queue, the output's and the input's buffers and 0.5 s. A path of about 0.87 s puts the pilot past
that, where no lag in the search lines it up, and the largest correlation is noise's. Section 89's alignment does not
change this: Align delay searches the same span, and a longer pilot only lengthens what is sought.

**What changed.** A stepped run and Align delay now search for their pilot over the engine's search plus 1.5 s, the
streams' buffering plus 2 s, as far as the input ring holds it after the pilot, and never over less than the engine's
search (`fra_pilot_search` and `kFraPilotSearchExtraSeconds` in `engine/src/fra_run.h`). The input ring holds at least
10 s at every rate, so a run's 0.35 s pilot always gets the whole 2 s. At 48 kHz an Align time up to 8.9 s does too, a
longer one a shorter search, down to the engine's own at 10.4 s; beyond that Align delay refuses, as before.

The impulse methods keep the 0.5 s. They place the response by the streams' time stamps, the search being only slack,
and it enters their record and their impulse result: the frames before the origin, the search and the tail must fit in
524288 frames, 2.7 s at 192 kHz, so a wider one would refuse tails they accept now. Whether their failures on the same
path come from this is not known.

**What it costs.** The alignment waits for its whole window, pilot and search, so a run without a delay kept starts
measuring about 1.5 s later, and Align delay takes its time plus about 2.1 s. A wider search also gives unrelated noise
more lags: with an assumed 0.1 s of buffering, $L = 2.1\ \mathrm{s} \times f_s$, 100800 lags at 48 kHz and 403200 at 192
kHz, and by Eq. (330) noise passes $6/\sqrt{N}$ in $2 \times 100800 \times 9.87 \times 10^{-10} = 2.0 \times 10^{-4}$ of
the alignments at 48 kHz and $8.0 \times 10^{-4}$ at 192 kHz, against $5.7 \times 10^{-5}$ and $2.3 \times 10^{-4}$
before. Its largest correlation at 0.35 s and 48 kHz rises from 0.035 to
$\sqrt{2\ln 100800}/\sqrt{16800} = 4.80 \times 0.00772 = 0.037$, still below 0.046.

**Checks.** `engine/diagnostics/dsp_checks.cpp`: `fra_pilot_search` gives 96000 frames for the 0.35 s pilot in a ring of
$2^{19}$ (24000 plus 72000), 91808 for a 9 s pilot there (what the ring holds after it), 48256 for the 0.35 s pilot in a
ring of $2^{16}$, and 24000, the engine's search, for a 1.25 s pilot in that ring. Through the check's loop, a path of
0.75 s (36000 frames, past the 0.5 s) is found by a stepped run, which reads every point at the loop's gain within
$7 \times 10^{-8}$ dB and 0° within $4 \times 10^{-9}$°. A path of 2.1 s, past the widened search, still ends "No
alignment signal found.". All 826 checks pass, three times running. The check's writer stops 400000 frames past
a run's start, less than its rings hold, so that a worker reading late on a busy computer still finds its frames: one
full check run, with other builds running, had failed in this program and passed when run again.

Not tried live: the stepped run on the Linux test computer's loop through PipeWire, which needs an engine started there.
