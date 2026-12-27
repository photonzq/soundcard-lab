### 159.22 The user's choice, E and C′ of Section 159.21: a tolerance scaled by the stream's period, and a console line for a stamp's step, as built

The user took the suggestion of Section 159.21, E and C′. This subsection records how they were built and what was
checked; they have not yet run on the phone.

**C′, the tolerance.** `input_open` in `engine_main.cpp` sets the time rule's tolerance for each capture stream once
the stream is open: 0, the rule off, on ASIO as before, and otherwise
$\epsilon_\mathrm{tol}=\max(5\ \mathrm{ms},\,T_p/2)$, with $T_p$ the stream's `period_100ns`. That is WASAPI's period
(the buffer in exclusive event-driven mode, else the period asked or the device's default), ALSA's period, or
AAudio's burst. Every reopen of the input runs `input_open`, so a stream reopened in another mode takes its own
tolerance. On the test phone the shared input, with bursts of 960 frames, gets 10 ms (480 frames), and the exclusive
input, with bursts of 96 frames, keeps 5 ms. On Windows, where an exclusive event-driven stream's period is the buffer
asked, a buffer longer than 10 ms now widens the tolerance to half of it; a stale packet of a whole period is still
dropped there.

**E, the console line.** For each new stamp, the AAudio capture loop takes the change of $t_s-p_s/f_s$, the time the
stamp gives frame 0, against the stamp before it, positive where the new stamp is later. Where the change exceeds the
stream's tolerance, the console says that AAudio's time stamp stepped by so many milliseconds against the one before,
more than the time rule's tolerance, with the stamp's frame. When the loop ends, a summary gives how many steps went
beyond the tolerance and the largest step of all, beyond it or not. That last figure goes past E as Section 159.21
worded it, at no cost: on the shared input E's own line now speaks only above 10 ms, and the largest step shows how
near the stamps come to the tolerance, which is what decides whether A is needed. The capture thread prints these
lines, as it prints its latency lines; steps beyond the tolerance are expected to be rare.

**The checks.** Built for Android on the Linux test computer without a warning. On Linux the same tree passes all its
checks, the 11 engine diagnostics, the 43 gateway check programs and the 32 page checks, and the files it recompiled,
`engine_main.cpp` among them, gave no warning. No check opens a device, so the new tolerance's values are not
exercised by them; E's code builds only for Android.

**Not yet run on the phone.** The shared input for some minutes, to see whether a packet is still dropped with the
tolerance at 10 ms, and what the summary gives as the largest step.
