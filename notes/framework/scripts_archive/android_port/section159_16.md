### 159.16 The engine prints AAudio's latency estimates: on the test phone 3 ms in and 11 ms out on MMAP, 2 ms in and 208 ms out on the shared path

The user asked whether the engine could report the hardware's latency on Android, and wanted it added. It reported
none there: the engine prints an ASIO driver's input and output latencies when the stream starts (Section 110), but
not WASAPI's, and the stream status has no field for a latency. AAudio offers no call that gives a latency, but its time
stamps do. A stamp says that frame $p_s$ passed the device at the time $t_s$, so at the rate $f_s$ frame $k$ passes it at

$$
T(k) = t_s + \frac{k - p_s}{f_s} .
$$

On output, with $W$ the frames the engine has written and $R$ the frames the device has taken from AAudio's buffer, the
latency from a write to the device's output is $T(W) - t$ at the present time $t$, and the part of it after AAudio's
buffer is $T(R) - t$. On input, with $R$ the frames read and $W$ the frames the device has written into AAudio's buffer,
the latency from the device's input to the engine's read is $t - T(R)$, and the part of it before AAudio's buffer is
$t - T(W)$. Each loop now works out both at every packet with a stamp of the run, prints them once the stream's first
second is over, with their mean and range over that second, and prints a summary over the run when it ends. They are
AAudio's own estimates, as good as its stamps; the round trip from the speaker through the air to the microphone is to
be measured acoustically.

Runs 6 and 7, of 10 s each, printed them for the two paths.

- **MMAP, exclusive and event-driven (run 6, `--event`).** Capture: 3.0 ms on average, from 2.2 to 6.8 ms, of it
  1.0 ms before AAudio's buffer. Render: 10.8 ms on average, from 3.8 to 11.4 ms, of it 0.8 ms after AAudio's buffer;
  the rest is the engine's queue of 10 ms. The parts outside the buffer came out negative at times, down to −0.6 ms on
  input and −2.3 ms on output. On this path the device takes frames from the buffer within about a millisecond of
  their passing the converters, so these parts lie within the stamps' jitter of about a burst; AAudio's own estimate at
  a stop had come out negative as well (Section 159.15).
- **The shared path, timer-driven (run 7, `--capture-shared --render-shared`).** Capture: 2.3 ms on average, from 0.2
  to 21.6 ms, of it 2.3 ms before AAudio's buffer. Render: 208.1 ms on average, from 196.2 to 221.8 ms, of it 108.1 ms
  after AAudio's buffer; the rest is the engine's queue of 100 ms. Android's mixer and the output beyond it hold about
  108 ms on this path, which takes the speaker's frames in bursts of 100 ms. The input's figure is small beside its
  bursts of 20 ms: which point of the input path the legacy path's stamps describe is not established, so the figure
  may leave out buffering ahead of that point.

For measurements that depend on timing, the output's 11 ms on MMAP against its 208 ms on the shared path is the
difference that counts. The engine's own measurement of a loop, through a cable or through the air, can check both
figures against the real delay.
