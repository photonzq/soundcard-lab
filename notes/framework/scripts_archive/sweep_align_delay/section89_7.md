### 89.7 The Sweeps page shares the delay

The user asked that the Sweeps page align as the FRA does and share the FRA's delay rather than measure its own. Until
now a sweep placed each step's block Settle after the input frames written when its stimulus command returned, without
knowing how long the stimulus takes to reach the input, and read the tone's phase through the Lock-in page's offset
$\Delta$ (code 35), which is 0 until measured or set. The FRA's delay kept is the same quantity, the input's sample
count less the output's for the same sample, so the sweeper now uses it. The user chose:

- **Phase and window.** With a delay kept, each step's block starts Settle after the stimulus reaches the input, and the
  tone's phase is read by the delay rather than by $\Delta$.
- **Alignment at the sweep's highest level.** A sweep without a reference input and without a delay kept aligns first,
  as a stepped FRA run does: a pilot of the FRA's Align time, at the highest level of the sweep, on its outputs, found
  on its response input, on the input it reads (raw or filtered). A failed alignment fails the sweep with its cause.
- **A reference input uses a delay kept and never aligns.** Without a delay kept such a sweep runs as before.
- **The same controls as the FRA page.** The Sweeps page has Align time (s), the FRA's setting `align_s` shared by both
  pages, Align delay beside Save CSV, at the sweep's highest level, and the line of the delay kept with ×, which forgets
  it for both pages (Figure 233).

**Where the block starts.** Let $n_c$ be the output index at which the stimulus changed, $\ell$ the delay kept,
$N_s = \mathrm{round}(T_\mathrm{settle} f_s)$ the settling in frames, and $W$ the input's written count read right after
the command. The block now starts at the first, and without a delay at the second, of

$$
n_\mathrm{first} = n_c + \mathrm{round}(\ell) + N_s, \qquad n_\mathrm{first}' = W + N_s.\tag{333}
$$

Their difference,

$$
L = n_c + \mathrm{round}(\ell) - W,\tag{334}
$$

is the time from the command to the stimulus's arrival at the input, in input frames: the output's buffering ahead of
the converter, the path, and the input's buffering. The former placement spent $L$ of the Settle before the stimulus
arrived, so that the device settled for $N_s - L$ frames only; each step now takes those $L$ frames longer. The gateway
reads $n_c$ with code 77 after the command: for one tone, the tone's phase reference, which the generator publishes at
each of that tone's changes; for two tones, which keep no phase, the output index of the generator's last applied change
(code 77, `iargs[0]` 2). It reads until the value differs from the one read before the command, for at most 2 s. The
second can be early if another page changes the generator between the two reads: the block then starts early by at most
the time between those two changes. A block computed outside 10 s of $W + N_s$ means a delay kept that does not fit the
streams, and the sweep fails, saying to align again.

**The phase.** Code 97 with bit 21 of `iargs[2]` reads the reference tone's phase at input frame $n$ as the tone's phase
at output frame $n - \ell$, the formula of interfaces.md Section 26.2 with $\ell$ in place of $\Delta$. The engine takes
$\ell$ itself from the delay it keeps for the streams open now, and refuses a request with "no delay kept: align first"
when it keeps none, for instance after a stream reopened during the sweep. Since $\ell$ holds the path's delay, the
phase is the device's with that delay removed, as the FRA's with one input.

**The gateway and the page.** The FRA part accepts align and forget from a page that shows the sweep view, sends
`fra_align` and an alignment's `fra_status` to that view as well, gives a page that adds the view the delay kept, and
reads the FRA's status while a Sweeps page is open, so that the line follows a stream's reopening. The Sweeps page shows
an alignment's status on its message line only for the alignment it started. During a sweep's own alignment the sweep's
status says "Aligning output and input.". Align delay is disabled while the FRA measures or aligns, as well as while a
sweep runs. The tips say where the block and the phase come from (Sweep, Phase) and what the delay is (Align time); the
FRA page's Align time tip says the Sweeps page shares it.

![Figure 233](figures/framework_sweeps_align_panel.png)

*Figure 233. The Sweeps page's Sweep panel with the delay shared with the FRA page: Align time (s) after Dwell, Align
delay beside Save CSV, and the line of the delay kept, with none kept (left, × disabled) and one kept (right). Rendered
by headless Edge from the page's markup and style sheets, the line's text as `web/sweeps.js` writes it. From
`scripts_archive/sweep_align_delay/render_sweeps_panel.py`.*

**Checks.**

- `engine/diagnostics/command_checks.cpp`: with $\Delta$ wrong by 1234 frames and the delay kept 0, a request with bit
  21 reads $\theta_1 = 0$ and records 0 as its delta; one without it records 1234 and reads $\theta_1$ turned by
  $2\pi \times 1000 \times 1234/48000$ rad; bit 21 with no delay kept is refused with its cause. Bit 21 meant input
  selector 2 before, refused as unknown; that refusal now uses bit 22.
- `gateway/checks/sweep_check.cpp`: the stand-in engine answers codes 72, 77 and 79. The two scenarios of the reference
  data have a reference input and no delay kept, so they run as before after one read of code 79, which their command
  lists gain (`sweep_calc.json`). A sweep without a reference input and without a delay aligns first (code 79 measured
  at the highest level, $-10$ dBFS, for 1 s on output 1, its status read, the delay read again), says "Aligning output
  and input." before "Sweep started.", starts each block 480 frames, the stimulus's stand-in latency, plus Settle after
  the input written at its command, and reads the phase by the delay. A reference input with a delay kept uses it and
  measures none. A failed alignment fails the sweep with "No alignment signal found." and measures no step. A delay kept
  of $10^9$ frames fails the sweep, saying to align again. The cancel and Stop output checks keep a delay and count the
  stimulus's commands.
- `gateway/checks/fra_check.cpp`: `fra_align` and an alignment's status reach the sweep view with the same text as the
  FRA view, a stepped run's status does not; the first poll now sends six messages.
- `frontend/checks/sweeps_page_check.js`, "the delay shared with the FRA page": the Align time following and sending the
  FRA's setting, Align delay at the sweep's highest level ($-60$ to $-1$ dBFS in 2 dB steps: $-2$ dBFS), the status of
  this page's alignment on the message line and not another page's, the line with a delay kept, × and a refusal.
- `build.ps1 -RunChecks`: the 8 engine diagnostics, the 32 gateway check programs (`sweep_check` 210 checks, `fra_check`
  171) and the 27 page checks pass, with no compiler warning.
- Not tried live: a sweep with the engine on a device, and the pages in a browser; the Linux build.
