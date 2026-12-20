### 44.6 A rate difference between a playback and a capture device is to be treated as a PLL problem

The user asked how REW corrects the difference between the clock rates of a playback and a capture device, and prefers
that this program treat that difference as a PLL problem. REW plays a timing chirp before and after its sweep, or
analyses a loopback, takes one ratio of the two clocks per measurement from them, and corrects the impulse response
afterwards (`../research_records/rew_findings.md`, Section D.5). One device has no such difference: the output and the
inputs of the Topping E2x2 share one oscillator, and its 11.6 h loopback record bounds their fractional difference at
$9 \times 10^{-13}$ (`gain_stability.md`, Section 5). Two devices on their own oscillators differ by the fraction
$\delta$ of Eq. (148), for instance a USB microphone recording an interface's output. A computer's built-in microphone
and output on one codec most likely share one clock as the E2x2's do, but that has not been measured here. The test of
`gain_stability.md` Section 5 measures it in minutes, since a difference of 1 ppm turns the lock-in's phase by
6.3 mrad/s at 1 kHz.

The capture sees the playback's clock only through the phase of what it receives, which is the situation of every
receiver in Table 86: a word-clock input, an S/PDIF receiver or an adaptive USB device follows the source's clock with
a PLL. The engine already has such a loop (`engine/src/pll.h`), which follows a tone on an input and gives its
frequency $\hat{f}$ on the capture's clock in every frame (Section 92.5). Let the capture's clock run $1 + \delta$
times as fast as the playback's. A tone that the program plays at $f_\mathrm{g}$ on the playback's clock then arrives at
$\hat{f} = f_\mathrm{g}/(1 + \delta)$ on the capture's, so

$$
\delta = \frac{f_\mathrm{g}}{\hat{f}} - 1 \approx 1 - \frac{\hat{f}}{f_\mathrm{g}} . \tag{429}
$$

Treating the difference as a PLL problem gives four things that one ratio per measurement does not:

- **The estimate is continuous.** $\delta(t)$ follows a ratio that changes during a long measurement, for instance with
  the temperature of either oscillator, where two markers give one number per measurement.
- **A slip is told apart from a rate.** The engine's loop has an integrator, a second-order loop of type 2, so it
  follows a constant $\delta$ with no phase error left. A step of the alignment, such as the E2x2's two packets of
  silence (48 frames at 192 kHz, a step of 90° at 1 kHz; `e2x2_frame_drops.md`, Section 1), instead makes a transient
  of the phase error that dies away in a few $1/B_L$ and leaves $\hat{f}$ where it was. A ratio taken from two markers
  reads the same step as a rate: $B$ frames lost or added between markers $T_\mathrm{sep}$ apart read as
  $B/(T_\mathrm{sep} f_s)$, $48/(2 \times 192\,000) = 125$ ppm for markers 2 s apart.
- **The loop's bandwidth sets the trade.** $B_L$ decides how fast $\hat{f}$ follows a changing $\delta$ and how much
  noise it carries, by Eq. (149), the same rule as for the receivers of Table 86.
- **The estimate can be used in two ways.** It can steer the reference of the lock-in or of the harmonic demodulator,
  which is what a PLL reference already does. It can also drive a resampler of the capture by $1/(1 + \delta(t))$,
  which is the structure of an asynchronous sample-rate converter: a PLL that estimates the ratio, and a resampler
  that applies it.

The loop needs a tone to follow while the measurement runs: the measured tone itself in a stepped sine or a lock-in
measurement, or a pilot outside the band of interest during a sweep or a noise measurement. The pilot's frequency and
level, the loop's bandwidth, and whether to steer the reference or resample the capture are the design's open choices.
Nothing is designed or built yet.
