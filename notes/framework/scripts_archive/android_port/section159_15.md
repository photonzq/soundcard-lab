### 159.15 Exclusive mode takes AAudio's MMAP path on the test phone, and ran 10 s without a fault with either loop

Run 4 used the engine's defaults, exclusive mode and timer-driven in both directions (`engine_trial_phone.sh run4 10`,
no options), which the backend asks of AAudio with the low-latency performance mode. AAudio granted exclusive streams
on its MMAP path for both, the microphone (device 21) and the speaker (device 3), as its log said ("got MMAP ... perf
= LL, burst = 96"). The bursts are 96 frames, 2 ms: the hardware's burst is 48 frames, which AAudio raised to its
minimum of 2 ms. The capacities are 5760 frames, 120 ms, for the input and 1920 frames, 40 ms, for the output, both
below the 200 ms asked; both streams run float32 at 48 kHz with 2 channels. In 10 s the engine reported no gap, no time
mismatch, no underrun and no run of zeros, and it ended about 600 ms after SIGINT with exit status 0: AAudio's stop and
close took 100 to 200 ms for each MMAP stream, and the engine closes them one after the other. AAudio's own clock model
gave a largest lateness of 1.1 ms for the input and 3.7 ms for the output, and no stall of the device's processor.

Run 5 asked for the same streams with the event-driven loops (`engine_trial_phone.sh run5 10 --event`): the capture
loop waits for each 2 ms burst, and the render loop keeps a queue of the engine's 10 ms period, five bursts, writing a
burst at a time. AAudio granted the same MMAP streams; in 10 s the engine again reported no fault, and it ended about
500 ms after SIGINT with exit status 0. AAudio's clock model gave a largest lateness of 0.9 ms for each stream, against
1.1 and 3.7 ms with the timer-driven loops, as expected when the loops wake at the bursts rather than at polls that fall
anywhere between them. AAudio's estimate of the output's hardware latency at the stop came out negative, −0.92 ms, an
internal figure of AAudio's that the engine does not use.

Three observations from AAudio's log matter for later steps.

- **The format.** Asked for the device's own format, AAudio gave float32. Its log shows the input's MMAP buffer in
  32-bit integers (format 0x3), which AAudio converts to float for the engine, and the output's buffer in float. A
  capture without that conversion would ask for 32-bit integers, `AAUDIO_FORMAT_PCM_I32`, which AAudio has from API 31.
- **The volume.** On the exclusive output AAudio applies the phone's media volume itself: its log gave the stream a
  volume of 0.1409, −17.0 dB, at the start and 0 at the stop. What the engine writes thus reaches the speaker scaled by
  the phone's volume setting.
- **The runs of zeros.** The short runs of exact zeros of the shared input (Section 159.14) did not appear with the
  32-bit MMAP input, which fits reading them as the quiet room on the shared path's samples rather than as lost data.

Not yet tried: a run of some minutes, and a capture in 32-bit integers.
