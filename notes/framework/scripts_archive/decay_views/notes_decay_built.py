r"""The decay views as built: framework_plan.md Section 122 brought to REW's meaning of the Window (Eqs. 480 and 481,
Tables 304 and 305, the intro's last sentence), Section 122.8 appended after 122.7 with Table 306, and interfaces.md
Section 13.10 inserted after Section 13.9. Runs after notes_decay_choices.py; each file keeps its line endings.

Usage: python notes_decay_built.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from md_wrap import wrap_md  # noqa: E402


def load(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(p, s, crlf):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def once(s, old, new, what):
    if s.count(old) != 1:
        raise SystemExit(f"{what}: found {s.count(old)} times")
    return s.replace(old, new)


root = Path(sys.argv[1])
plan_p = root / "notes" / "framework" / "framework_plan.md"
iface_p = root / "notes" / "framework" / "interfaces.md"
plan, plan_crlf = load(plan_p)
iface, iface_crlf = load(iface_p)
if "### 122.7" not in plan or "### 122.8" in plan or "### 13.10" in iface:
    raise SystemExit("122.7 missing, or 122.8 or 13.10 there already")

# ---- Section 122: the Window as REW means it ---------------------------------------------------------------------------
plan = once(plan, "the settings and questions for the user. Nothing is built yet.",
            "the settings and questions for the user; Section 122.8 says what was built.", "the intro's last sentence")

plan = once(plan, """**The cumulative spectral decay (CSD).** The integral of Eq. 479, with a taper $w_L$ that rises over the rise time $T_r$
up to the delay, so that the cut makes no step, and with its right end fixed at $t_0 + T_w$, $t_0$ the impulse's peak
and $T_w$ the window's width:""", wrap_md(
    "**The cumulative spectral decay (CSD).** The integral of Eq. 479, with a taper $w_L$ that rises over the rise time "
    "$T_r$ up to the delay, so that the cut makes no step, and with its right end fixed at $t_0 + T_w$, $t_0$ the "
    "impulse's peak and $T_w$ the width of the window's right side, which REW calls the Window [M6, "
    "graph_waterfall.html]:"), "Eq. 480's lead")

plan = once(plan, "**The sliding window (waterfall).** The whole window, of fixed width $T_w$, moves with the delay:",
            wrap_md("**The sliding window (waterfall).** The whole window, the rise time $T_r$ before the delay and the "
                    "right side $T_w$ after it, moves with the delay, and the two widths together set the resolution "
                    "[M6, graph_waterfall.html]:"), "Eq. 481's lead")
plan = once(plan, r"\qquad \Delta f \approx \frac{1}{T_w} . \tag{481}",
            r"\qquad \Delta f \approx \frac{1}{T_r + T_w} . \tag{481}", "Eq. 481")
plan = once(plan, """Every slice keeps the resolution $\\Delta f$ of its width: 500 ms gives 2 Hz, enough for the modes of Figure 374, and 10
ms, a gated loudspeaker measurement, gives 100 Hz. REW draws its waterfall so, with a Hann left side of width $T_r$
ending at the delay and a Tukey 0.25 right side [M6, graph_waterfall.html].""", wrap_md(
    "Every slice keeps the resolution $\\Delta f$ of its whole width: a rise time of 100 ms and a window of 500 ms give "
    "$1/(0.1\\ \\mathrm{s} + 0.5\\ \\mathrm{s}) = 1.67$ Hz, enough for the modes of Figure 374, and a rise time of 1 ms "
    "with a window of 10 ms, a gated loudspeaker measurement, give $1/(0.011\\ \\mathrm{s}) = 90.9$ Hz. REW draws its "
    "waterfall so, with a Hann left side of width $T_r$ ending at the delay and a Tukey 0.25 right side of width $T_w$ "
    "[M6, graph_waterfall.html]."), "the resolution's paragraph")

plan = once(plan, "| Coarser with each slice, $1/(t_0 + T_w - \\tau)$ |",
            "| Coarser with each slice, $1/(t_0 + T_w + T_r - \\tau)$ |", "Table 304, CSD")
plan = once(plan, "| The same in every slice, $1/T_w$ |", "| The same in every slice, $1/(T_r + T_w)$ |",
            "Table 304, sliding window")
plan = once(plan, "| Window width $T_w$ | CSD, sliding window | Sets the resolution, shown beside it; around 10 ms for drive "
                  "units [M6, graph_csd.html] | To set |",
            "| Window $T_w$, the right side's width | CSD, sliding window | With the rise time it sets the resolution, "
            "shown beside it [M6, graph_waterfall.html]; around 10 ms for drive units [M6, graph_csd.html] | To set |",
            "Table 305, Window")

# ---- Section 122.8 ---------------------------------------------------------------------------------------------------
S1228 = r"""
### 122.8 The decay views as built

The decay views are built as design A (Figure 375) with the choices of Section 122.7, so that the analysis stays in C++
beside the gate and the room parameters and the page only draws. The gateway computes the slices from the impulse it
keeps (`gateway/src/decay_views.cpp`, the FRA's action `decay` in `gateway/src/fra.cpp`), and the pop-up of the Room acoustics panel asks for them and draws them (`frontend/web/fra_decay.js`, opened by **Decay…** beside the panel's band list). Interfaces.md, Section 13.10, gives the request, the computation, the reply, the page and the CSV. Building them settled what the design left open on the points below and moved one setting of the Speaker case. Neither a live measurement nor REW has been tried with them; REW is not installed on this computer.

**The Window is REW's right side, and the resolution takes both sides.** REW's help says that its Window control "sets the Right Hand window width" and that the overall width, left side plus right side, sets each slice's resolution [M6, graph_waterfall.html]. The design took the window as the whole width; Eqs. 480 and 481 and Tables 304 and 305 now say it as REW does. The resolution the pop-up shows is the first slice's, by Eq. 481: for the Room case $1/(0.1\ \mathrm{s} + 0.5\ \mathrm{s}) = 1.67$ Hz, where the design had 2 Hz, and for the Speaker case $1/(0.001\ \mathrm{s} + 0.010\ \mathrm{s}) = 90.9$ Hz, where it had 100 Hz.

**The Speaker case's time range is 9 ms.** In the CSD the right end stays at $t_0 + T_w$, so the slice at a delay $\tau$ after the peak is $T_r + T_w - \tau$ wide, and at $\tau = T_w$ only its rising left side would be left; REW's help says that in CSD mode the window should be longer than the time range [M6, graph_waterfall.html]. The gateway refuses a time range that is not shorter than the window. The user chose the Speaker case with a window of 10 ms and a range of 10 ms; the case starts with a range of 9 ms instead, 51 slices 0.18 ms apart, the last from 8 ms to 10 ms after the peak, 2 ms wide, a resolution of $1/(0.002\ \mathrm{s}) = 500$ Hz. A window of 11 ms with the range of 10 ms is the other way, keeping the user's range.

**The burst decay's level is its own band's.** Eq. 483 leaves the wavelet's scale open. Each frequency's band is a Gaussian of unit gain at $f$, and its envelope is divided by the band's own response, at its centre, to a unit impulse there, so that a unit impulse reads 0 dB at the reference at every frequency and for either band. REW's help gives no scale, so its burst levels may differ from these by a constant for each bandwidth; the slopes of Eq. 485 do not.

**The burst decay stops a little lower than REW's.** REW's help takes the burst from 10 Hz up to where its band reaches half the sample rate [M6, graph_waterfall.html]. Here the band's upper edge $f\,2^{b/2}$ stays under $0.45 f_s$, the top of the room parameters' band (interfaces.md, Section 13.4) and of the other two views. At 48 kHz with 1/3 octave the burst decay reaches $0.45 \times 48\,000 \times 2^{-1/6} = 19\,243$ Hz, where REW's would reach $24\,000 \times 2^{-1/6} = 21\,382$ Hz.

**Slices too many for the plot's height are thinned in the drawing only.** `wf3d.js` gives a slice its share of the height, $0.55 H$, and each step between two slices' baselines the rest shared out, at least one device pixel; more slices than the rest holds run off the plot's top, as the burst case's 201 slices did in the first render. The pop-up draws every slice while each step keeps 2 px, and otherwise every $s$-th from the first: $s$ the smallest step that fits, or a larger one that divides the slices less one, so that the slices drawn keep even delays and end on the last, as long as it still draws at least half as many as fit. In the render check's plot the burst case draws 51 of its 201 slices, every fourth, and the band line says "51 of 201 slices drawn"; the cursor reads the slices drawn, and Save CSV writes all 201.

**The level range is the pop-up's.** The plot's top is the next 10 dB step above the largest level plus 1 dB, and a field Level range (dB), 60 dB to begin with, sets how far below it the floor lies, as REW's colour scheme has a top and a range (Table 305).

**The delays are written as short decimals.** The gateway rounded each delay to $10^{-6}$ by multiplying a whole number by $10^{-6}$, which wrote 0.2 periods as 0.19999999999999998; it now divides the whole number by $10^{6}$, which gives the double nearest the decimal, so that Save CSV's column names read 0.2 periods. The check counts each delay's characters in the reply.

**The checks** (Table 306). The gateway's check program works on made-up responses at 48 kHz whose decay is known: the wavelet's width against Eq. 484, a unit impulse, one resonance at 1 kHz with $Q = 20$, and the three modes of Figure 374. A resonance $h(t) = e^{-\sigma t} \sin(2\pi f t)$ with $\sigma = \pi f/Q = \pi \times 1000/20 = 157.08\ \mathrm{s^{-1}}$ decays, by Eq. 486 with $60/T_{60} = 20 \log_{10}(e)\,\sigma$, at $8.6859 \times 157.08 = 1364.4$ dB/s, that is 1.3644 dB/ms ($T_{60} = 44.0$ ms), and by Eq. 485 at $27.29/20 = 1.3644$ dB per period. The render check runs the pop-up in a headless Edge against a stand-in gateway whose slices NumPy computes as interfaces.md, Section 13.10, says; `fra_page_check.js` loads the module with the page's other scripts. On Windows the full build with its checks (`build.ps1 -RunChecks`) passes, 82 check programs with none failing and no compiler warning, and the render check, which runs on its own, passes; the Linux test computer has not built it yet.

*Table 306. The decay views' checks: the gateway's on made-up responses at 48 kHz (`gateway/checks/decay_views_check.cpp`, 24 checks) and the pop-up's in a headless Edge (`frontend/checks/fra_decay_render_check.py`, 20 checks), all passing.*

| Check | Value | Reference | Error |
|---|---|---|---|
| Wavelet width of 1/3 octave, Eq. 484 | 1.144440 periods | 1.14444 periods | $1.1 \times 10^{-7}$ |
| Wavelet width of 1/6 octave, Eq. 484 | 2.292700 periods | 2.2927 periods | $3.1 \times 10^{-7}$ |
| Unit impulse: first slice of the sliding window and of the CSD, largest level from 100 Hz to 10 kHz | $1.9 \times 10^{-15}$ dB | 0 dB | $1.9 \times 10^{-15}$ dB |
| Unit impulse: burst decay at the reference, largest level | $1.2 \times 10^{-14}$ dB | 0 dB | $1.2 \times 10^{-14}$ dB |
| Resonance at 1 kHz, $Q = 20$: the sliding window's slope at 1 kHz, Eq. 486 | $-1.364376$ dB/ms | $-1.364376$ dB/ms | $6.9 \times 10^{-10}$ dB/ms |
| Resonance at 1 kHz, $Q = 20$: the burst decay's slope at 1 kHz, Eq. 485 | $-1.364355$ dB per period | $-1.364376$ dB per period | $2.1 \times 10^{-5}$ dB per period |
| Resonance at 1 kHz, $Q = 20$: the CSD's last slice under its first | at least 20 dB | 20 dB | held |
| Three modes of Figure 374 at 200 ms, Room case: 54 Hz under the lower of 50 Hz and 58 Hz | 15.7 dB (levels 25.3, 6.8 and 22.5 dB) | at least 10 dB | held |
| Refusals, the reach past the response's end, the reply's fields (957 points, 1.6667 Hz) | the texts and counts | as in interfaces.md, Section 13.10 | none |
| Delays in the burst decay's reply, 201 slices over 40 periods | 201 delays, the longest 4 characters | 4 characters | none |
| The pop-up: the three cases' requests, the form's pairs (9 and 7), the band line, the drawing, the cursor, the slices drawn (51 of 201), Save CSV, a refusal, no script errors | 20 checks | all pass | none |

Left for the user:

1. **The Speaker case's time range:** 9 ms as built, or a window of 11 ms with the range of 10 ms.
2. **The Level range's starting value,** 60 dB.
3. **The thinning of the drawing** at 2 px a step, or fewer slices in the burst case than 201.
4. **A measurement in a room and the same impulse in REW,** compared slice by slice, which only the user's setup can give.
"""

# ---- interfaces.md Section 13.10 ---------------------------------------------------------------------------------------
S1310 = r"""### 13.10 Decay views of the impulse response

The FRA page's decay views (framework_plan.md, Section 122): slices of the impulse response kept for the run, each a level against frequency at a delay after the impulse's peak, in three views, the sliding window, the cumulative spectral decay (CSD) and the burst decay, with REW's definitions and names (framework_plan.md, Section 122.7). The gateway computes them on the page's request (`gateway/src/decay_views.cpp`); a pop-up of the Room acoustics panel draws them (`web/fra_decay.js`).

**The request.** The page sends `{type: "fra", action: "decay", run, revision, view, low_hz, high_hz, ...}` with the fields of its view; a field left out takes the default.

| Field | Views | Meaning | Default |
|---|---|---|---|
| `run` | All | The run of the impulse kept (`fra_impulse`'s `run`) | Needed |
| `revision` | All | Any value, returned as it came, so that the page drops the replies to its older requests | `null` |
| `view` | All | `"window"` (sliding window), `"csd"` or `"burst"` | `"window"` |
| `low_hz`, `high_hz` | All | The band (Hz), low above 0 and below high | 20, 20 000 |
| `slices` | All | The slices, 2 to 401, whole | 51 |
| `ppo` | All | Points per octave of the frequency grid, 1 to 192, whole | 96 |
| `rise_ms` | Window, CSD | Rise time: the left side's width, before the delay (ms, more than 0) | 100 |
| `window_ms` | Window, CSD | Window: the right side's width, after the delay (sliding window) or after the peak (CSD) (ms, more than 0) | 500 |
| `range_ms` | Window, CSD | Time range: the last slice's delay (ms, 0 or more; in the CSD less than `window_ms`) | 300 |
| `smoothing` | Window, CSD | $N$ of the 1/$N$ octave smoothing, 1 to 96, 0 for none, whole | 48 |
| `bandwidth` | Burst | The band, 3 for 1/3 octave or 6 for 1/6 octave | 3 |
| `periods` | Burst | The span in periods of each frequency, more than 0 and at most 200 | 40 |

**What the gateway computes.** The delays count from the impulse's peak $t_0$ (`peak_frame`, the largest $\lvert h \rvert$); samples outside the kept impulse count as zeros. Below, $f_\mathrm{lo}$ and $f_\mathrm{hi}$ are `low_hz` and `high_hz`, $K$ the slices, $P$ the points per octave, $R$ the time range and $S$ the span in periods. The work runs on a copy of the impulse with the gateway's lock released, as the gate's response does.

- **Sliding window and CSD** (the plan's Eqs. 480 and 481). Slice $k$ lies at the delay $\tau_k = R\,k/(K - 1)$, rounded to a sample. Its window starts the rise time before the delay with a Hann half rising over $n_r$ samples, $w_j = 0.5 - 0.5\cos(\pi (j + 0.5)/n_r)$, and goes on with the right side of $n_w$ samples, flat and then a Hann half over its last quarter (Tukey 0.25), which starts at the delay in the sliding window and at the peak in the CSD, whose right end so stays at $t_0 +$ `window_ms` for every slice. The windowed samples are transformed with a real FFT of the power of two at least $\max(4(n_r + n_w), 16\,384)$, and each level is $10 \log_{10}$ of the power averaged over the bins within half of 1/$N$ octave on either side of the point, or, where no bin falls inside (or with no smoothing), interpolated linearly between the two bins around it; a unit impulse at the peak reads 0 dB in the first slice. The grid is $f_i = f_1\, 2^{i/P}$ from $f_1 = \max(f_\mathrm{lo}, 1\ \mathrm{Hz})$ up to $\min(f_\mathrm{hi}, 0.45 f_s)$. The resolution reported is the first slice's, $f_s/(n_r + n_w)$.
- **Burst decay** (the plan's Eqs. 483 and 484). The grid runs from $\max(f_\mathrm{lo}, 10\ \mathrm{Hz})$ up to $\min(f_\mathrm{hi}, 0.45 f_s\, 2^{-b/2})$, $b$ the band in octaves (1/3 or 1/6). At each frequency $f$, with $\sigma_t f$ from Eq. 484 and $\sigma_f = 1/(2\pi\sigma_t)$, the response from $t_0 - 6\sigma_t$ to $t_0 + S/f + 6\sigma_t$ is transformed, multiplied by the Gaussian $e^{-(f' - f)^2/(2\sigma_f^2)}$, and turned back with its Hilbert transform (the spectrum times $-j$); the envelope, the magnitude of the two, is divided by the band's own response to a unit impulse at its centre, $(1/N)$ times the Gaussian summed over all $N$ bins, so that a unit impulse reads 0 dB at the reference. Slice $k$ reads it at $t_0 + n_k/f$, $n_k = S\,k/(K - 1)$, linearly between samples, as $20 \log_{10}$ of it.

**The reply.** `fra_decay`, to the page that asked:

| Field | Meaning |
|---|---|
| `run`, `revision`, `view` | As asked (`run` 0 when the request had none) |
| `error` | Present only when refused, with none of the fields below |
| `settings` | The settings used: `low_hz`, `high_hz`, `slices`, `ppo`, and `rise_ms`, `window_ms`, `range_ms`, `smoothing` or `bandwidth`, `periods` |
| `freq_hz` | The grid (Hz, to $10^{-4}$) |
| `delays`, `delay_unit` | Each slice's delay from the peak, to $10^{-6}$ and written as the shortest decimal, in `"ms"` or, for the burst decay, `"periods"` |
| `levels` | One array per slice, the first at the peak: a level in dB (to 0.01) per point of `freq_hz`, `null` where there is none |
| `resolution_hz` | Sliding window and CSD only: the first slice's resolution, $1/(T_r + T_w)$ |
| `peak_ms` | The peak, the delays' reference, in ms after the reference origin (frame 0 of the impulse) |
| `note` | Empty, or "The later slices reach past the recorded response's end, N ms after its peak, and take zeros there." when the burst decay's span at its lowest frequency, the CSD's fixed right end (its window) or the sliding window's range plus window passes the kept impulse's end |

The refusals: "Choose the view: window, csd or burst."; "Enter whole numbers for the slices, the points per octave, the smoothing and the band."; "The impulse response is no longer available." (no `run`, another run kept, or none); "There is no impulse response."; "The impulse response has no peak inside it."; "Give the band a low frequency above 0 and below its high one."; "Take 2 to 401 slices."; "Take 1 to 192 points per octave."; for the burst decay "The burst decay's band is 1/3 or 1/6 octave.", "Take a span of more than 0 and at most 200 periods." and "The band lies outside what the burst decay shows: from 10 Hz to just under 0.45 times the rate."; for the other two "Enter finite times.", "Give the rise time more than 0 ms.", "Give the window more than 0 ms.", "Give a time range of 0 ms or more.", "The rise time and the window need a few samples each at this rate.", "Make the rise time and the window shorter: at most 2^20 samples together.", "Take a smoothing of 1/1 to 1/96 octave, or 0 for none.", in the CSD "In the cumulative spectral decay the window's right end stays: make the time range shorter than the window.", and "The band lies outside what the views show: up to 0.45 times the rate."; and "Out of memory for the transform.".

**The page.** **Decay…** (`#fra-room-decay-open`), beside the Room acoustics panel's band list, opens the floating dialog `#fra-decay-dialog` (Section 9.10) beside the panel; Close and Escape shut it, and it shuts when the panel is hidden. It holds View and Case, then the view's fields: Rise time (ms), Window (ms), Time range (ms) and Smoothing, or Band (1/3 or 1/6 octave) and Span (periods); then Slices, Points per octave and Level range (dB). Each field's label is hidden with it. The cases fill the fields: **Room**, the sliding window with 100 ms, 500 ms, 300 ms, 51 slices, 1/48 octave and 96 points per octave; **Speaker**, the CSD with 1 ms, 10 ms, 9 ms, 51 slices, 1/48 octave and 96 points per octave; both with the burst decay's 1/3 octave, 40 periods, 201 slices and 48 points per octave. The band is the room table's picked row (Broadband the measured band, up to $0.45 f_s$). The page asks when the dialog opens and at once when the view or the case changes, 250 ms after another field changes or a new impulse or band arrives (Level range only draws again), and ignores a reply whose `revision` is not its last. A line under the form gives the band, its edges and the resolution, and, when the plot cannot hold every slice, how many it draws; the message line gives the note or the refusal in the error colour.

The plot draws the slices one behind another in 3D with `wf3d.js` at 45 degrees, each slice $0.55$ of the plot's height, the first at the back, over a logarithmic frequency axis, its top the next 10 dB above the largest level plus 1 dB and its floor Level range below that (60 dB at first). It draws every slice while each step between two slices' baselines keeps 2 px, else every $s$-th from the first, $s$ the smallest step that fits or a larger one dividing the slices less one while it draws at least half as many (framework_plan.md, Section 122.8). The cursor line gives the frequency, the delay and the level of the slice drawn nearest the pointer, and is emptied by new slices.

**Save CSV** writes `fra-N-decay-<view>.csv` (N as Save room's) in REW's text conventions, lines ending in CR LF: header lines that begin with `* ` (the measurement and run, the view, the band and resolution, the settings, the reference, the unit), the last `* Freq(Hz), 0 ms, 6 ms, ...` (or periods); then a line per frequency, rising, the frequency to $10^{-4}$ Hz and a level per slice to 0.01 dB, empty where there is none, separated by a comma and a space. REW imports no decay data; it computes its own decay views from the impulse WAV (**Save WAV**, `fra_impulse_wav`), and with the same settings it should draw the same slices, which has not been tried (framework_plan.md, Section 122.8).

**Checks.** `gateway/checks/decay_views_check.cpp` (Eq. 484's widths, a unit impulse, a resonance's slopes against Eqs. 485 and 486, three modes, the refusals, the reach past the end, the reply's fields and its delays' text); `frontend/checks/fra_decay_render_check.py` (the pop-up in a headless Edge against a stand-in gateway: the cases' requests, the form's pairs, the band line, the drawing, the cursor, the slices drawn, Save CSV, a refusal); `fra_page_check.js` loads `wf3d.js` and `fra_decay.js` with the page.

"""

plan = plan.rstrip("\n") + "\n" + wrap_md(S1228).rstrip("\n") + "\n"
iface = once(iface, "\n## 14. Requests from the front end to the engine: averaging and the cross-spectrum",
             "\n" + wrap_md(S1310).rstrip("\n") + "\n\n## 14. Requests from the front end to the engine: averaging and "
             "the cross-spectrum", "13.10's place")
save(plan_p, plan, plan_crlf)
save(iface_p, iface, iface_crlf)
print(f"framework_plan.md ({'CRLF' if plan_crlf else 'LF'}) and interfaces.md ({'CRLF' if iface_crlf else 'LF'}) written")
