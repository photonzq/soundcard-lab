"""interfaces.md Section 13.2, the FRA's results while it measures (the user's request and choices), and Section 13's
opening, which said a cancelled run kept the preceding completed result.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes/framework/interfaces.md"
s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"

S132 = r"""### 13.2 Results while the measurement runs

The user asked to see a frequency response while it is measured, not only when the run ends. The user's choices: the
stepped sine and the periodic excitations (periodic noise and the MLS) show their result so far; the single swept sine
and the external trigger do not (their deconvolution needs the whole recording; a preview of the frequencies swept so
far was offered and not chosen); a run cut short, cancelled or failed, keeps what it showed, marked as incomplete; and
a stepped single-channel curve stays unnormalized until its 1 kHz point is measured, the order of the steps unchanged.

**In the engine.** A result of a run that has not completed carries `RESF_PARTIAL` (bit 8 of the result's flags), in
the FRA's slot (`fra`) and in the impulse slot (`impulse`). The run's worker publishes these into the run's slot
(`FraRun::results`, set before the worker starts); the command thread publishes the complete result, flagged
`RESF_COMPLETE`, after joining the worker. Each slot has one writer at a time, so the two never meet
(`publish_result`, `engine/src/fra_run.cpp`).

- *Stepped sine:* after each point, the table of the points measured so far in their order (the hidden 1 kHz point,
  outside the range, is not a column). Each point's values are final when its dwell ends: $H_1$, $H_2$ and the
  coherence, the THD and harmonics. The result's `normalized` is 1 once the 1 kHz point has been measured and was
  usable, and the gains are then relative to it; before, they are relative to the stimulus, as in an unnormalized run.
  With 1 kHz outside the range it is measured last, so the results so far stay unnormalized until the complete one.
- *Periodic noise and MLS:* after each period $p$ but the last, the impulse response of the means so far,
  $\bar{x}_p[i] = \frac{1}{p}\sum_{q=1}^{p} x_q[i]$ and $\bar{y}_p[i] = \frac{1}{p}\sum_{q=1}^{p} y_q[i]$ for
  $i = 0 \ldots N - 1$, by the deconvolution of the complete result, with `periods` $= p$ and its first and end
  indices origin $+ N$ and origin $+ (p + 1)N$. The noise in it falls as $1/\sqrt{p}$, so the curve settles as the
  periods come. The deconvolution of $N$ frames runs in the worker while the next period, $N/f_s$ long
  (0.34 s for $N = 2^{14}$ at 48 kHz), is recorded. A period whose mean is still silent, or that cannot be deconvolved,
  is skipped.
- A run cancelled or failed publishes nothing more: its last result so far stays in the slot. The `FRA_STATUS` reply
  is unchanged, so its phase (`cancelled`, `failed`) tells a cut-short result from a running one.

**In the gateway.** A partial stepped result goes to the pages as `fra_result` with `"partial": true`, and a partial
impulse as `fra_impulse` with `"partial": true`, which the gated reply `fra_gate` carries as well; the field is left
out of a complete result, which is unchanged. The Impedance page's step takes complete results only. The Calibration
page's curve from the FRA refuses a newest result that is partial ("the latest FRA result is incomplete; measure the
loopback to the end"). The Files part keeps the flag in a saved result's information, and its title says "partial".

**On the FRA page.** The curve is drawn as each result comes, and the result bar says "measuring: the result so far"
while the run measures and "incomplete: what was measured before the run ended" once it has ended early; a stepped
single-channel curve not yet normalized says "normalized at 1 kHz once that point is measured", or after an early end
"not normalized: its 1 kHz point was not measured". After a cancel or a failure the status line says what was kept:
"Measurement cancelled. The 3 points measured are kept." (one point: "The point measured is kept."; a periodic run:
"The average of the 5 periods measured is kept."). Save CSV names a partial result's file `fra-run-N-partial.csv`.

**Checks.** `frontend/checks/fra_page_check.js`, part "results so far": two points of a stepped run shown as measuring
and not yet normalized, then normalized once the 1 kHz point is measured; after the cancel the status line and the
result bar; a run cancelled before its 1 kHz point; a complete result without the note. `gateway/checks/fra_check.cpp`:
a complete result without the field, and a stepped result and an impulse flagged `RESF_PARTIAL` going out with
`"partial": true`. The engine's `dsp_checks` and `command_checks` pass unchanged.

"""

pairs = [
    ("""and lock-in views continue to receive data in their own sockets. The worker correlates a short captured noise burst
against the render-ring stimulus to locate the measuring windows. It checks those windows for gaps and clipping
and publishes a completed result from the command thread. Cancel ramps the stimulus down at the next render block
and keeps the preceding completed result.""",
     """and lock-in views continue to receive data in their own sockets. The worker correlates a short captured noise burst
against the render-ring stimulus to locate the measuring windows. It checks those windows for gaps and clipping,
publishes the result so far after each step (Section 13.2), and the command thread publishes the completed result.
Cancel ramps the stimulus down at the next render block; the result so far stays, marked as incomplete (Section 13.2)."""),
    ("""### 13.1 The impedance page""", None),
]
a = pairs[0][0].replace("\n", nl)
if s.count(a) != 1:
    sys.exit("opening not found once")
s = s.replace(a, pairs[0][1].replace("\n", nl))
# Section 13.2 after 13.1, before Section 14
anchor = (nl + "## 14. Requests from the front end to the engine: averaging and the cross-spectrum")
if s.count(anchor) != 1:
    sys.exit("Section 14 not found once")
s = s.replace(anchor, nl + S132.replace("\n", nl).rstrip(nl) + nl + anchor)
P.write_text(s, encoding="utf-8", newline="")
print("ok")
