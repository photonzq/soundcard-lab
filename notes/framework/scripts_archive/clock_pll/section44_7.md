### 44.7 Recording the rate difference with a PLL on a spare input, for a correction outside the program

Section 44.6 leaves the correction of a two-device measurement outside the program. The program can still record what
such a correction needs. A pilot tone carried from a spare output of the playback device to a spare input of the
capture device gives both the rate difference and the running time offset between the two clocks, as functions of time
on the capture's own index. The recorder writes its frames on that same index. Nothing below is new code: it uses the
generator, the Lock-in page's PLL and demodulators, Start saving and Save CSV as built.

**Why one pilot serves the measured channels too.** Each device runs all its channels from one oscillator; the E2x2's
output and inputs differ by at most $9 \times 10^{-13}$ (`gain_stability.md`, Section 5). The time map that the pilot's
channels give is therefore the time map of the measured channels as well. The pilot's cable and the converters' delay
at its frequency are constant, and they enter only the constant $\theta_0$ below.

**The setup.**

1. Open the engine on the two devices, with `--render-device` naming the playback device and `--capture-device` the
   capture device (`engine.exe --help`).
2. Play generator tone $k$ at $f_\mathrm{g}$ alone on a spare output of the playback device, and cable that output to a
   spare input of the capture device. Choose $f_\mathrm{g}$ outside the band the measurement reads, where its crosstalk
   into the measured channels does no harm, and its level well above that input's noise.
3. On the Lock-in page's PLL panel, set PLL 1's Input channel to that input and its Start frequency to $f_\mathrm{g}$,
   choose the Loop bandwidth $B_L$, and press Start PLL. Its frequency $\hat{f}$ is on the capture's clock (Section
   92.5). A narrower $B_L$ puts less noise on $\hat{f}$ and follows a changing $\delta$ more slowly (Eq. 149).
4. Set a demodulator on the same input with the reference "generator tone $k$" and harmonic 1. Its reference is tone
   $k$'s phase reckoned on the capture's index, as if one clock ran both devices (`interfaces.md`, Section 16.1), so
   its phase $\theta = \operatorname{atan2}(Y, X)$ turns at the rate of the clocks' difference, and its unwrapped
   value is the running time offset between them.
5. Press Start saving on the Lock-in page before the measurement, so that its history goes to disk, and Save CSV after
   it. Each row then holds `time_s`, the capture index over the capture rate as the info's `time_basis` says, with
   `time_zero` and `time_zero_unix` in the header (`interfaces.md`, Section 37), and the demodulator's `X` and `Y`
   columns, `PLL1_freq`, `PLL1_locked` and `PLL1_phase_err`. A recording of the measured channels made on the Record page writes its frame $k$ as engine index
   $\mathrm{first} + k$ (`recording.md`, Section 6.2), on the same capture index.

**The correction, outside the program.** Let $t$ be the capture's time, its index over $f_s$, and $t_\mathrm{P}(t)$ the
playback's time of what arrives at $t$. The pilot arrives with the phase $2\pi f_\mathrm{g} t_\mathrm{P}$ while the
demodulator's reference has the phase $2\pi f_\mathrm{g} t$, so the demodulator's phase is
$\theta(t) = 2\pi f_\mathrm{g}\bigl(t_\mathrm{P}(t) - t\bigr) + \theta_0$, and

$$
t_\mathrm{P}(t) = t + \frac{\theta(t) - \theta_0}{2\pi f_\mathrm{g}} . \tag{431}
$$

Since the capture's clock runs $1 + \delta$ times as fast as the playback's, $\mathrm{d}t_\mathrm{P}/\mathrm{d}t =
1/(1 + \delta)$, and the slope of Eq. (431) gives

$$
\delta \approx -\frac{1}{2\pi f_\mathrm{g}}\,\frac{\mathrm{d}\theta}{\mathrm{d}t} , \tag{432}
$$

which the PLL's frequency gives independently by Eq. (429); the two should agree. At $f_\mathrm{g} = 1$ kHz and
$\delta = 20$ ppm the phase turns at $2\pi \times 1000 \times 20 \times 10^{-6} = 0.126$ rad/s, one turn every
$1/(f_\mathrm{g}\delta) = 50$ s, so any output rate of the lock-in samples it often enough to unwrap. To correct a
recorded channel, the playback's sample $m$, at $t_\mathrm{P} = m/f_s$, is found at the capture's time $t$ that solves
Eq. (431). Interpolating the recording at those fractional indices, with a windowed sinc for instance, puts it on the
playback's grid. For a log sweep with a constant $\delta$, the phase-only correction of
`../research_records/rew_findings.md`, Section D.5, does the same.

**What the outside tool must watch.**

- **Rows that are not locked.** Rows with `PLL1_locked` 0, or with a NaN frequency, are skipped.
- **Slips.** A slip of either device's alignment by $B$ frames, such as the E2x2's two packets (`e2x2_frame_drops.md`,
  Section 1), steps $\theta$ by $2\pi f_\mathrm{g} B/f_s$ and leaves $\hat{f}$ where it was, apart from a transient of
  the PLL's phase error. The tool takes such a step as a shift of $t_\mathrm{P}$ by $B/f_s$, not as a rate.
- **A device without a spare input.** A USB microphone with one input cannot take the pilot. A stepped-sine or lock-in
  measurement can lock the PLL to the measured tone itself; a sweep cannot.

Not tried: no measurement on two devices has been made with this setup yet.
