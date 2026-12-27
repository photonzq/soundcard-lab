"""fra_impulse_review.md: the findings checked against the code (verdicts and where each stands), what decides the
error at the band ends (finding 1, from band_edge_cases.py), and the options for it. Appended at the end of the note.
Usage: python notes_triage.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/fra_impulse_review.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
if "## The findings checked against the code" in s:
    raise SystemExit("already there")

ADD = r"""
## The findings checked against the code

Each finding was read against the code on main (`fe8cb824`), not against the comments added with the review, and the
calculation of finding 1 was run again. The table gives the verdict, what was checked, and where each finding stands.

*Table R1. The findings, their verdicts and where they stand.*

| Finding | Verdict | What was checked | Where it stands |
| --- | --- | --- | --- |
| 1. Gating a band-limited impulse | Confirmed | The review's calculation gives its table to the last digit. The engine's regulariser (`regularised_divide`, `engine/src/fra.cpp`) is the one it models, and the page's Start and Stop set both the excitation band and the analysis band | Open: a choice for the user (below) |
| 2. Group delay on the reduced grid | Confirmed | `groupDelay` (`frontend/web/fra_math.js`) wraps every step, and the page passes it the wrapped row although the gateway sends `unwrapped_phase_deg`. `relativeTo` (`fra.js`) wraps the relative phase to ±180°. `loopMargins` follows the shortest arc between neighbouring points | Open, being fixed |
| 3. External trigger after Align delay | Confirmed | `fra_start_external` never resets `align_only`. It also keeps the previous run's table, frame range, window request and excitation | Open, being fixed |
| 4. Input-filter correction | Confirmed | `fra_gate_divide` subtracts the principal value of the filter's phase from the unwrapped row | Open, being fixed |
| 5. Periodic sequence order | Confirmed | Command 73 maps an order outside 10 to 17 to 0, while interfaces.md Section 13 documents 4 to 20. An order of 20 never fits the impulse result of 524,288 frames, and an order-4 MLS gives 15 samples, one below the gate's minimum of 16 | Open, being fixed |
| 6. Concurrent gating | Confirmed | The gate handler copies the impulse, releases the lock for the FFT and writes `g_gated_json` afterwards without checking that the poller kept the same impulse | Open, being fixed |
| 7. Identification of H1 | Confirmed as described | The peak is the largest absolute sample of the whole retained interval (`fra_run.cpp`), and the harmonic windows follow it | Kept as a documented limitation, as the review advises |
| 8. Periodic noise estimate | Confirmed as described | `fra_periodic_noise` keeps the first-order term $X^*(dY-H\,dX)/D$ of Eq. 160 | Kept as a documented limitation, as the review advises |

### What decides the error at the band ends

The review's comparison changed the excitation band and the gate together. Table R2 varies them separately for a unity
loopback, with the same model as the review's calculation: the engine's regularised division, the generator's
synchronised sweep and ideal periodic white noise, the gateway's gate with half-Hann tapers and its 1,800 points of a
32,768-point FFT at 48 kHz. The analysis band is the default 100 Hz to 10 kHz throughout; its first point is 101.07 Hz
and its last 9,999.02 Hz. Each cell gives the log sweep's value, then the periodic white noise's. The calculation is
`scripts_archive/fra_review/band_edge_cases.py`.

*Table R2. Gain and phase of a unity loopback at the ends of the analysis band.*

| Excitation | Gate before / after the peak, taper | Gain at 101 Hz (dB) | Phase at 101 Hz | Gain at 10 kHz (dB) | Phase at 10 kHz |
| --- | --- | ---: | ---: | ---: | ---: |
| 100 Hz to 10 kHz (as now) | 5 / 50 ms, 1 ms (as now) | −3.22 / −3.50 | +29.8° / +32.9° | −3.50 / −3.61 | −34.3° / −35.2° |
| 100 Hz to 10 kHz | 50 / 50 ms, 10 ms | −4.01 / −4.95 | 0.0° / 0.0° | −4.63 / −4.95 | 0.0° / 0.0° |
| 100 Hz to 10 kHz | 20 / 50 ms, 1 ms | −4.10 / −4.78 | +12.1° / +14.5° | −4.66 / −4.89 | −14.3° / −15.0° |
| 70 Hz to 12 kHz | 5 / 50 ms, 1 ms | −0.92 / −0.92 | −4.9° / −5.0° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 5 / 50 ms, 1 ms | −0.47 / −0.49 | −6.3° / −6.1° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 20 / 50 ms, 1 ms | −0.09 / −0.08 | −0.2° / +0.2° | 0.00 / 0.00 | 0.0° / 0.0° |
| 50 Hz to 14 kHz | 50 / 50 ms, 10 ms | +0.03 / +0.01 | 0.0° / 0.0° | 0.00 / 0.00 | 0.0° / 0.0° |

Two causes act separately.

- **The gain error comes from analysing up to the edge of the excited band.** The gate's spectrum spreads the edge of
  $B$ over neighbouring bins, so the last points read 3 to 5 dB low whatever the gate. A longer gate alone makes the
  edge point slightly worse, not better. Exciting beyond the analysis band removes the error at the top end entirely
  and leaves about 0.5 to 0.9 dB at the bottom end with the default gate.
- **The phase error comes from the gate's asymmetry.** The default 5 ms before the peak cuts the slow ringing that the
  band limit puts before the peak, most of all at the low edge. A symmetric gate removes the phase error; 20 ms before
  the peak removes most of it.

With the excitation from 50 Hz to 14 kHz and 20 ms before the peak, the whole band stays within ±0.12 dB and 0.9°.

### The choice for finding 1

The options, how each works, and what can happen:

- **A. Excite beyond the analysis band by default.** The engine plays the excitation from $f_1/r$ to $\min(r f_2,\ $a
  limit below Nyquist$)$ and keeps the analysis band $f_1$ to $f_2$. This removes the gain error. What can happen: the
  device receives energy outside the band the user chose; a tweeter measured from 2 kHz would receive energy down to
  1 kHz, which can damage it. The in-band signal-to-noise ratio falls by the ratio of the bandwidths: for the default
  band and 50 Hz to 14 kHz, by $10\log_{10}(\ln 280/\ln 100)=0.9$ dB for the log sweep and by
  $10\log_{10}(13950/9900)=1.5$ dB for periodic white noise.
- **B. The same as a setting, off by default.** A page setting "Excite beyond the band" with a margin in octaves.
  Nothing changes unless the user chooses it, so no device receives energy it was not asked to take, but the ends of
  the curve keep reading low until the user switches it on.
- **C. A longer gate before the peak by default**, for example 20 ms instead of 5 ms. This removes most of the phase
  error at the low end but leaves the gain error. The gate then keeps more of the noise, and any pre-echo, before the
  peak.
- **D. Mark the unreliable ends.** The gateway computes the gated response of a unity path from $B$ with the same gate
  ($C_g$ in the review) and the page shades the frequencies where it deviates by more than a set amount, for example
  0.1 dB or 1°. The measurement is unchanged; the user sees which part of the curve the gate distorts.
- **E. Divide by $C_g$ where its magnitude is adequate.** This removes the gate's edge error for a smooth response.
  What can happen: a resonance or a null near an edge is corrected wrongly, and a small $C_g$ amplifies noise.
- **F. Leave it and document it** in interfaces.md and the page's information text.

Suggested: B together with D. D shows the distortion honestly in every measurement, and B lets the user remove it when
the device can take the wider excitation; C could follow if the phase at the low end matters.
"""
s = s.rstrip("\n") + "\n" + ADD
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fra_impulse_review.md: the findings checked, finding 1's causes and options")
