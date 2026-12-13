"""Auto phase from the newest 10 time constants: the Lock-in page's texts (frontend/web/lockin.html: the button's
tooltip and the strip chart's information bubble), interfaces.md (command 52, Section 16.5) and framework_plan.md
Section 58. Run from the repository's root; each passage must be found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


BUBBLE_OLD_START = " Auto phase adds <math"
BUBBLE_OLD_END = "to the phase offset, so that the mean phase becomes 0.</div>"

p = Path("frontend/web/lockin.html")
t = p.read_text(encoding="utf-8")
i = t.index(BUBBLE_OLD_START)
j = t.index(BUBBLE_OLD_END, i) + len(BUBBLE_OLD_END)
assert t.count(BUBBLE_OLD_START) == 1
t = t[:i] + (" Auto phase does not use this window: it takes the mean phase of the newest 10 time constants of settled"
             " outputs (10 lengths of a synchronous mean), whatever the window, and waits for them while fewer are in"
             " hand.</div>") + t[j:]
p.write_text(t, encoding="utf-8")

edit("frontend/web/lockin.html", [
    ('title="Sets the phase offset to the mean phase over the statistics window, so that θ reads about 0 and Y about 0 in '
     'full-scale units; in volts or pascals θ then reads the phase of the input\'s equaliser at that frequency, 0 without '
     'one"',
     'title="Sets the phase offset so that the mean phase of the newest 10 time constants of settled outputs (10 lengths '
     'of a synchronous mean) becomes 0: θ then reads about 0 and Y about 0 in full-scale units; in volts or pascals θ '
     'then reads the phase of the input\'s equaliser at that frequency, 0 without one. With fewer settled outputs in hand, '
     'as just after Set demodulator, it waits for them and the reply line says the time left; Set demodulator, '
     'Demodulator off or Restart cancels the wait"'),
])

edit("notes/framework/interfaces.md", [
    ("| 52 | `LOCKIN_AUTOPHASE` | demodulator | none | `results[0]` the new phase offset (rad) | Sets the phase offset to the "
     "mean phase over the statistics window |",
     "| 52 | `LOCKIN_AUTOPHASE` | demodulator | `iargs[0]` 0 to ask for Auto phase, 1 to read how it stands | `results[0]` "
     "the phase offset in force (rad, $-\\pi$ to $\\pi$ after an Auto phase), `results[1]` the time a wait still needs "
     "(s), `results[2]` the state: 0 none, 1 applied, 2 waiting | Sets the phase offset so that the mean phase of the "
     "newest 10 time constants of settled outputs (10 lengths of a synchronous mean; a ratio waits for its divisor to "
     "settle too) becomes 0 (the user's choice; framework_plan.md, Section 58): at once when they are in hand (\"phase "
     "offset set\"), otherwise the engine waits for them (\"averaging 10 tau\") and applies it at the end of the packet "
     "that completes them. A Set, Off or Restart of the demodulator, a restart of every filter and a change of the means "
     "cancel a wait; a retune starts its sums again and the wait goes on. A read changes nothing and says \"phase offset "
     "set\", \"averaging 10 tau\" or \"no auto phase\"; \"applied\" holds from the request until the next Set, Off or "
     "Restart |"),
    ("Auto-phase uses the mean phase over the same window.",
     "Auto phase does not use this window: it takes the mean phase of the newest 10 time constants of settled outputs "
     "(command 52) from sums the engine keeps for it, whatever the window and its Clear. While the engine waits for "
     "them, the gateway asks for Auto phase's state every half second and the demodulator's reply line says the time "
     "left (\"demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left\"), to the page that asked; "
     "when it applies, the gateway stores the new offset and the reply line says \"phase offset set\"."),
])

SECTION = r"""## 58. Auto phase from the newest 10 time constants of settled outputs

Auto phase sets a demodulator's phase offset so that its phase reads 0, after which $X$ carries the whole component
and $Y$ only noise. A phase taken from a noisy estimate leaves a fixed error in every later $X$ and $Y$, so the estimate
should be averaged. The user found that Auto phase seemed to take the immediate value and asked that it take the phase
averaged over several time constants instead.

**What it did.** Command 52 took the mean of $X + iY$ over the outputs in the statistics window, which is the strip
chart's time span (30 s at first; interfaces.md, Section 16.5), and turned the offset by its argument. That window's
history starts again at a Set of the demodulator, at Restart, at Clear and when the output rate changes, and nothing
asked for a least length. Pressed a moment after a Set, Auto phase therefore averaged a fraction of a time constant
while the output still rose from the filter's start, which is the immediate value. The window also follows the strip
chart and not the filter, so a span shorter than a few time constants gave much the same.

**The user's choices.** The average covers 10 time constants $\tau$ of outputs taken after the filter has settled (10
lengths of a synchronous mean). When fewer are in hand, Auto phase waits for them and applies on its own; meanwhile the
demodulator's reply line says the time left, and a Set, Off or Restart of the demodulator cancels the wait. Only the
newest $10\tau$ are averaged, also when the statistics window holds more, so that the phase follows a device whose
phase drifts.

**How much 10 time constants gain.** A demodulator's output is its input's component near the reference, filtered by
$n$ first-order sections of time constant $\tau$, whose power response is
$\lvert H_n(f) \rvert^2 = [1 + (2\pi f \tau)^2]^{-n}$. Noise of flat one-sided density $S$ near 0 Hz gives the
immediate output's $Y$ a variance $S B_n$, where $B_n = \int_0^\infty \lvert H_n(f) \rvert^2\, df$ is the equivalent
noise bandwidth. The mean over a time $T$ multiplies the response by $\mathrm{sinc}(fT) = \sin(\pi f T) / (\pi f T)$.
For a component of amplitude $R$ well above the noise the phase error is $\sigma_\theta \approx \sigma_Y / R$, so the
ratio of the mean's phase error to the immediate output's is

$$
\rho_n(T) = \frac{\sigma_{\theta,T}}{\sigma_{\theta,0}}
= \left[ \frac{\int_0^\infty \lvert H_n(f) \rvert^2\, \mathrm{sinc}^2(fT)\, df}{\int_0^\infty \lvert H_n(f) \rvert^2\, df}
\right]^{1/2} . \tag{233}
$$

For $T$ long against the filter's memory, the sinc lets through only frequencies near 0, where $\lvert H_n \rvert = 1$,
and $\int_0^\infty \mathrm{sinc}^2(fT)\, df = 1/(2T)$, so that

$$
\rho_n(T) \to \frac{1}{\sqrt{2 T B_n}} , \qquad
B_n = \frac{\Gamma(n - \tfrac{1}{2})}{4 \sqrt{\pi}\, \Gamma(n)\, \tau} . \tag{234}
$$

For $n$ = 1 to 4 sections, Eq. (234) gives $B_n = 1/(4\tau)$, $1/(8\tau)$, $3/(32\tau)$ and $5/(64\tau)$. With one
section and $T = 10\tau$ the limit is $1/\sqrt{2 \times 10\tau \times 1/(4\tau)} = 1/\sqrt{5} = 0.447$, and the full
integral of Eq. (233), evaluated numerically, gives 0.424. With the default four sections the limit is
$1/\sqrt{2 \times 10 \times 5/64} = 0.800$ and the integral gives 0.707: four sections already average over about
$1/(2 B_4) = 6.4\tau$, so 10 time constants gain less than they do after one section. For a synchronous mean of length
$L$, $B = 1/(2L)$, and 10 lengths give 0.311. Table 115 gives Eq. (233) for averages of 5 to 50 time constants.

**Table 115.** The phase error of Auto phase's mean over $T$ relative to the immediate output's, $\rho_n(T)$ of
Eq. (233), evaluated numerically (`scripts_archive/engine_edits/autophase_gain_numbers.py`); for the synchronous mean,
$T$ in its lengths.

| Filter | $T = 5\tau$ | $10\tau$ (the user's choice) | $20\tau$ | $50\tau$ |
|---|---|---|---|---|
| 1 section | 0.57 | 0.42 | 0.31 | 0.20 |
| 2 sections | 0.75 | 0.58 | 0.43 | 0.28 |
| 3 sections | 0.83 | 0.66 | 0.49 | 0.32 |
| 4 sections (the default) | 0.87 | 0.71 | 0.53 | 0.35 |
| Synchronous mean | 0.43 | 0.31 | 0.22 | 0.14 |

**The engine's sums.** Each demodulator keeps sums of $X$ and $Y$ of its settled outputs for Auto phase alone, apart
from the statistics window, so that neither the window's length nor its Clear limits them. An output counts as settled
as the settled flag does (the chain's settling to 99 % since the filter started, and $K + 1$ blocks of the means since
the last change of $D$), and for a ratio the divisor's output must be settled too. Each output enters weighted by the
$D$ frames it stands for, so that a change of the output rate leaves the sums a mean over time. The sums are kept in 40
blocks of $10\tau / 40 = \tau/4$ and one that fills, in a ring that drops the oldest; Auto phase adds the newest blocks
until they cover $10\tau$, which takes $10\tau$ to $10.25\tau$, and turns the offset by the argument of the sum. The
turn rotates everything that holds the output (the filter's states, the synchronous mean's buffer, the means before
each output, the latest output, the statistics window's history and these sums), so that the output goes on in the new
phase without settling again. A Set, Off or Restart of the demodulator, a restart of every filter and a change of the
means empty the sums and cancel a wait. A retune empties them, since they hold the old frequency's outputs, and a wait
goes on.

**Applied at once, or at the end of a packet.** With $10\tau$ of settled outputs in hand, command 52 applies Auto phase
at once. Otherwise the engine marks it waiting and `lockin_feed` applies it at the end of the packet whose outputs
complete the sums. The end of the packet matters: `lockin_feed` takes the oscillator's and the generator's phase once
per packet as it starts, so a new offset within a packet would leave the rest of that packet demodulated at the old
phase while the filter's states had already turned. The first build applied it at once within the packet, and
`dsp_checks` measured a kick of $4.2 \times 10^{-4}$ FS on an output of 0.14 FS, still there 0.2 s ($4\tau$) later;
applied at the packet's end, the error is $1.7 \times 10^{-7}$ FS, the size the 10 time constants' own error leaves.
While it waits, the time still needed is

$$
t_{\mathrm{left}} = \frac{\max\!\left(0,\ N_s - (n - n_0)\right) + \max\!\left(0,\ N_{10} - N_{\mathrm{have}}\right)}{f_s} ,
\tag{235}
$$

with $N_s$ the chain's settling time in frames (the divisor's too for a ratio, whichever is longer), $n$ the next
capture index, $n_0$ the capture index at which the filter started, $N_{10} = 10 \tau f_s$ the frames to average and
$N_{\mathrm{have}}$ the frames the sums cover. Command 52 with `iargs[0]` = 1 reads the state, the offset and
$t_{\mathrm{left}}$ without changing anything.

**The gateway and the page.** When the engine's reply says it waits, the gateway follows it: every half second, on a
thread of its own, it reads Auto phase's state; it says the time left in the demodulator's reply line when the whole
seconds change; and when Auto phase applies it stores the new offset, which the Lock-in page's phase field takes up, and
says "phase offset set". These replies go to the page that asked. A Set, Off or Restart of the demodulator drops the
wait in the gateway as in the engine, and so does the end of the engine's results. The Auto phase button's tooltip and
the strip chart's information bubble say the new rule.

**Checks.** `check_autophase` in `dsp_checks.cpp` uses a fixed oscillator at 1 kHz, four sections of 50 ms and 100
outputs a second, at which the chain settles in 0.512 s. Asked 0.25 s after the Set, Auto phase waits and needs
$0.512 - 0.25 + 0.5 = 0.762$ s by Eq. (235). Fed until 50 ms short, it still waits with 0.05 s left; 100 ms later it
has applied on its own, at the tone's phase of 0.4 rad within $1.2 \times 10^{-6}$ rad. That residue is the start-up
transient of the $2f$ term, which the first section passes at about $1/(4\pi f \tau) = 1/628$ of its size and which has
not quite died when the filter counts as settled. With the tone's phase stepped from 0.4 to −1.1 rad 1.5 s before the
request, Auto phase gives −1.09999952 rad, the phase after the step, while the 3 s statistics window's mean phase, the
rule before, reads −0.2176 rad. With a statistics window of 0.1 s, a fifth of $10\tau$, it still applies at once. A
Restart, a restart of every filter and a Set each cancel a wait. A retune keeps it waiting, with the settling from the
retune and $10\tau$ to go. The generator check's Auto phase now applies at once from its 3 s of tone. In
`gateway/checks/lockin_check.cpp`, `check_autophase_wait` uses a stand-in engine that waits twice and then applies.
The first reply line says 13 s left (12.3 s rounded up), the first tick asks nothing, half a second later the gateway
asks with `iargs[0]` = 1 and says 12 s, and then it stores 0.6 rad as 34.377°. It says "phase offset set" and asks
nothing more. A Restart while it waits stops the questions. `dsp_checks` (563 checks), `command_checks` (294),
`core_checks`, `fra_periodic_checks` (45), all 29 gateway check programs, `lockin_check` included (645), and the page
checks pass. It has not been tried live.

"""

edit("notes/framework/framework_plan.md", [("\n## References\n", "\n" + SECTION + "## References\n")])
print("ok")
