"""Adds the meters to notes/framework/interfaces.md: Section 19, the page-message rows of Section 8, the result kind
of Section 10 and the ownership paragraph of Section 1. Hash-guarded; keeps CRLF."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\interfaces.md")
EXPECT = "9a8db1d5b1aa1513"

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"interfaces.md changed since it was read: {h}"
t = raw.decode("utf-8").replace("\r\n", "\n")

OWNERSHIP = """and the same hint in `checks/engine_results_check.py`.

The meters of Section 19, made by the same line of work in its own commit: in the engine core, `meters.h` and
`meters.cpp` (new), the meters in the live processor (`live.h`, `live.cpp`: `live_meters_init`, `live_meters_set`,
`live_meters_reset`, a sixth results slot), `RES_METERS` and `kMetersSlot` in `results_layout.h` and `meters.cpp` in
`engine/CMakeLists.txt`; in the command path, codes 80 and 81 in `command_ring.h` and `engine_main.cpp`; the
diagnostic `meters_checks.cpp`; in the front end, `scm_client/meters.py` (new), the `meters` view, messages and route
and the interval sent again to a new engine in `gateway.py`, the Meters page `web/meters.html` and `web/meters.js`
(new), the checks `checks/meters_page_check.js` and `checks/meters_page_render_check.py` (new), and `/meters` among
the pages of `checks/pages_header_check.py`.
"""

VIEWS_OLD = ("| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin` (true or false): the "
             "traces this page shows; the gateway sends a page only these. A new page starts with the first three; "
             "`out_scope`, `out_spectrum` and `lockin` are sent only to a page that asks for them,")
VIEWS_NEW = ("| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin`, `meters` (true or "
             "false): the traces this page shows; the gateway sends a page only these. A new page starts with the "
             "first three; `out_scope`, `out_spectrum`, `lockin` and `meters` are sent only to a page that asks for "
             "them,")

DEVICES_OLD = "| `devices` | `action`: `refresh` (code 63) |\n"
DEVICES_NEW = DEVICES_OLD + (
    "| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or "
    "`action` `reset`: code 81. The gateway keeps the interval and sends it again to an engine it finds later. "
    "Section 19 |\n")

READOUT_ROW = "| `out_readout` | five times a second, to pages that show `out_scope` or `out_spectrum` |"
METERS_ROW = (
    "| `meters` | when the engine has published a newer result, at most at the gateway's update rate, to pages that "
    "show the `meters` view; with an interval shorter than the gateway's update period, only the newest interval is "
    "sent | `first_index`, `end_index` (the interval's capture indices), `sample_rate`, `interval_s`, `channels` (per "
    "input channel, from the row of Section 19.2: `rms`, `mean`, `ac_rms`, `peak`, `max`, `min`, `pkpk` (FS), "
    "`crest`, `peak_hold`, `max_hold`, `min_hold` (FS), `leq_seconds`, `interval_s`, `levels` with `zf`, `zs`, `af`, "
    "`as`, `cf`, `cs`, `zeq`, `aeq`, `ceq`, `zfmax`, `afmax`, `cfmax` (dB re a full-scale sine; `null` for a mean "
    "square of zero), `valid`, `break`, `clipped`) |\n")

KIND_OLD = "| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 frequency response |"
KIND_NEW = ("| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 frequency response, 4 lock-in snapshot, 5 impulse "
            "response, 6 meters |")

SECTION = r"""## 19. The meters

A meter tells how large a signal is over time rather than over the span of one trace: the true rms value of every
sample, the sound level with its frequency and time weighting, the equivalent level over minutes, and the largest
values since a reset. The waveform measurements of Section 18 cover only the frames of the trace on view, so they are
not meters. This section gives the interfaces of the meters, which the engine computes on every frame of every input
channel; the design, the comparison with the other places they could run and the checks are in the framework plan's
meters section. Built: the engine core's part (`engine/src/meters.h`, `meters.cpp` and the live processor), codes 80
and 81, the gateway's forwarding and the Meters page at `/meters`.

### 19.1 What the engine computes

For each channel the engine sums over an update interval of $N = \mathrm{round}(f_s T)$ frames, where $f_s$ is the
capture stream's sample rate and $T$ the interval set by code 80 (0.1 s at start-up). With $x_i$ the interval's
samples in full-scale units (FS):

| Quantity | Definition |
|---|---|
| rms | $\sqrt{\frac{1}{N}\sum_i x_i^2}$, the true rms value |
| mean | $\bar{x} = \frac{1}{N}\sum_i x_i$ |
| ac rms | $\sqrt{\frac{1}{N}\sum_i x_i^2 - \bar{x}^2}$, the rms value without the mean |
| peak | $\max_i \lvert x_i \rvert$ |
| maximum, minimum, peak to peak | $\max_i x_i$, $\min_i x_i$ and their difference |
| crest factor | peak over rms, 0 when the rms value is 0 |

The sound levels run on every sample, independently of the interval. The signal is weighted in frequency ($x_w = x$
for the weighting Z, or the A or C filter below), squared and smoothed by an exponential time weighting with time
constant $\tau$:

$$
\overline{x_w^2}[n] = \overline{x_w^2}[n-1] + k\left(x_w[n]^2 - \overline{x_w^2}[n-1]\right), \qquad k = 1 - e^{-1/(f_s \tau)},
$$

with $\tau = 0.125$ s for Fast and 1 s for Slow. A level is $L = 10 \log_{10}\left(2\,\overline{x_w^2}\right)$ in dB
relative to full scale, so that a full-scale sine reads 0 dB, as the rms level of Section 18 does (the dBFS of AES17).
The equivalent continuous level since the last reset is
$L_\mathrm{eq} = 10 \log_{10}\left(\frac{2}{M} \sum_{n=1}^{M} x_w[n]^2\right)$ over the $M$ frames since the reset; the
largest Fast level since the reset is the level of the largest Fast mean square reached. The holds keep the largest
magnitude, the largest sample and the smallest sample since the reset. The level of a mean square of exactly zero is
$-999$ in the result.

The A and C weightings are the analytic curves of IEC 61672-1, Annex E, with the pole frequencies 20.598997,
107.65265, 737.86223 and 12194.217 Hz, built as cascades of biquad sections: the poles below 1 kHz by the bilinear
transform, the double pole at 12194.217 Hz by the bilinear transform prewarped to its own frequency, the zeros at 0 Hz
at $z = 1$ and those at infinite frequency at $z = -1$, and the gain normalised to 1 at 1 kHz. Their deviation from
the analytic curves depends on the sample rate only above a few kilohertz and is the same for A and C within 0.01 dB:

| Sample rate | Largest deviation up to 12.5 kHz | At 16 kHz | At 20 kHz |
|---|---|---|---|
| 44.1 kHz | +0.85 dB (near 8.4 kHz) | $-4.17$ dB | $-19.33$ dB |
| 48 kHz | +0.70 dB (near 8.3 kHz) | $-3.04$ dB | $-11.75$ dB |
| 96 kHz | +0.16 dB (near 8.0 kHz) | $-0.48$ dB | $-1.36$ dB |

Whether these lie within the tolerance limits of a class 1 or class 2 sound level meter has not been checked against
the standard's table. The levels and amplitudes stay in full-scale units in the engine: a calibration of a channel
(in volts or pascals) later adds one offset to every level of that channel and multiplies every amplitude by one
factor, in the gateway or the page, and changes nothing here. A break in the capture stream (a session start) marks
the interval that holds it; the filters and the averages run on across it.

### 19.2 The meters slot

The results mapping (Section 10) has a sixth slot, `meters` (slot 5), of kind 6, with `max_channels` equal to the
stream's channels and `max_points` 32. A result holds one row of 32 float32 values per channel: `points` is 32,
`first_index` and `end_index` are the capture indices of the interval, `sample_rate` is the stream's rate and `dx` the
interval asked for, in seconds. The engine publishes one result at the end of each interval while the meters are on.

| Column | Content |
|---|---|
| 0 | Flags: bit 0 valid, bit 1 the interval held a break in the data, bit 2 a sample reached full scale (magnitude 1) |
| 1 to 8 | rms, mean, ac rms, peak, maximum, minimum, peak to peak (FS), crest factor |
| 9 to 14 | $L_\mathrm{ZF}$, $L_\mathrm{ZS}$, $L_\mathrm{AF}$, $L_\mathrm{AS}$, $L_\mathrm{CF}$, $L_\mathrm{CS}$ at the end of the interval (dB re a full-scale sine) |
| 15 to 17 | $L_\mathrm{Zeq}$, $L_\mathrm{Aeq}$, $L_\mathrm{Ceq}$ since the reset |
| 18 to 20 | $L_\mathrm{ZFmax}$, $L_\mathrm{AFmax}$, $L_\mathrm{CFmax}$, the largest Fast levels since the reset |
| 21 to 23 | Peak hold, maximum hold, minimum hold since the reset (FS) |
| 24 | Time integrated since the reset (s) |
| 25 | Length of this interval (s) |
| 26 to 31 | Zero, room for later columns |

The symbols follow IEC 61672-1: $L$, then the frequency weighting (A, C or Z), then the time weighting (F for Fast,
S for Slow), with "eq" for the equivalent level and "max" for the largest. `frontend/scm_client/meters.py` decodes a
result into the message of Section 8.

### 19.3 Commands

These codes extend the table of Section 5. The engine fails both with "no meters" while it has no live processor.

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 80 | `METERS_SET` | none | `args[0]` the interval (s); 0 or less switches the meters off; between 0 and 0.001 it is taken as 0.1 | `results[0]` the interval in force (s; 0 when off), `results[1]` its length in frames | Sets the interval and starts the current one again; Leq, the largest levels and the holds go on. The engine executable keeps the interval for an input it opens again |
| 81 | `METERS_RESET` | none | none | none | Starts Leq, the largest Fast levels and the holds again |

### 19.4 The Meters page

The page `frontend/web/meters.html` with `meters.js`, served at `/meters` and linked from the shared header, shows
the readings as small panels in a grid, in the manner of the numerical panels of laboratory instrument software. Each
panel shows one reading of one channel in a large number with its unit, and optionally a line of its recent history
(the newest 300 values, the newest at the right). The user adds a panel by channel and reading from the toolbar,
closes it with its close button, sets it with its gear button (channel, unit, the weighting and time weighting of a
sound level, the number of digits, the history line) and moves it by dragging. The layout and the interval are kept
in the browser's local storage under `scm.meters.v1`; "Default panels" restores the four default panels (rms, $L_\mathrm{AF}$,
peak to peak and peak frequency of channel 1), and "Reset Leq and holds" sends code 81.

| Reading | Source | Units offered |
|---|---|---|
| RMS, AC RMS | The engine's meters | dBFS, $20 \log_{10}(\sqrt{2}\,x_\mathrm{rms})$; FS |
| DC (mean), maximum, minimum, peak to peak | The engine's meters | FS |
| Peak, peak hold | The engine's meters | FS; dBFS, $20 \log_{10}(\mathrm{peak})$ |
| Crest factor | The engine's meters | ratio; dB |
| Sound level: A, C or Z with Fast, Slow, Leq or Max (Fast) | The engine's meters | dBFS (dB re a full-scale sine) |
| Peak frequency, THD, THD+N, SNR | The gateway's spectrum measurements in `readout` (Section 18) | Hz, %, %, dB |
| Frequency from crossings | The gateway's waveform measurements in `readout` (Section 18) | Hz |

The readings from `readout` follow the main page's spectrum and scope: the measurement band, the averaging and the
trace span set there, and they stop when the main page stops its traces. A panel title uses the standard's symbols
for a sound level ("Ch 1 · LAF") and spells the reading out in its tooltip. Checks: `frontend/checks/meters_page_check.js`
runs the script in Node against a stand-in document; `meters_page_render_check.py` runs the page in a headless Edge
against the engine and the gateway.

"""

for name, old, new in [("ownership", "and the same hint in `checks/engine_results_check.py`.\n", OWNERSHIP),
                       ("views row", VIEWS_OLD, VIEWS_NEW),
                       ("devices row", DEVICES_OLD, DEVICES_NEW),
                       ("kind", KIND_OLD, KIND_NEW)]:
    assert t.count(old) == 1, name
    t = t.replace(old, new)

i = t.index(READOUT_ROW)
t = t[:i] + METERS_ROW + t[i:]
assert t.count("\n## References\n") == 1
t = t.replace("\n## References\n", "\n" + SECTION + "## References\n")

out = t.replace("\n", "\r\n").encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
