r"""The pass-through's documentation as built: interfaces.md Section 23 (the sources, codes 44 and 45, the events, the
engine's behaviour, the gateway's messages, the page, the checks), rows for codes 44 and 45 and kinds 11 and 12 in the
command tables, and in framework_plan.md the decisions of Table 60, Section 30.7 as built with the live measurements,
the paragraph of Section 30.1 on the capture packet's fill, Section 24.1's loop, and the row of Table 17.
All text is in raw strings. Each anchor must occur once.
Run from the repository root:  python passthrough_docs.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    for bad in ("\t", "\r", "\x08", "\x0c", "\x0b", "\x07"):
        if bad in s:
            sys.exit(f"{rel}: a control character {bad!r} would be written")
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


SECTION_23 = r"""## 23. The pass-through and the control outputs

The pass-through plays input frames on the outputs while the program runs, and a control output plays a value of the
lock-in or of the feedback controller as an output level (framework plan, Section 30, with the decisions of its Table
60). Both are sources of the generator, started, changed and stopped with codes 40 and 41 like the others, so their
ramps, cross-fades, channel masks and the level limit are those of every source; code 44 sets the pass-through's
settings and code 45 reads its status. The engine's parts are `engine/src/passthrough.h` and `.cpp`, the two source
kinds in `generator.h` and `gen_commands.h`, and `control_block` in `output.cpp`.

### 23.1 The sources: code 40, kinds 11 and 12

| Kind | `iargs[0]` | `iargs[1]` | `iargs[2]` | `args[0]` | `args[1]` | `args[5]` |
|---|---|---|---|---|---|---|
| 11, pass-through | 11 + 256 × ring (0 the filtered ring, 1 the raw ring) | output channel mask | input channel (0-based) | not used | gain (linear) | ramp (s; 0 the queue's ramp; less than 0 none) |
| 12, control output | 12 + 256 × quantity (0 X, 1 Y, 2 R, 3 the phase, 4 the controller's actuator value) | output channel mask | fast demodulator (0 or 1) | offset (FS) | scale (FS per unit) | ramp, as for kind 11 |

A pass-through source is refused (`result_code` 3, the reason in `reply`) without an input stream ("no input stream"),
for an input channel the input does not have, when the input's and the output's sample rates differ, for a gain above
the gain limit of code 44 ("gain above the gain limit"), for a gain between 0 and $-60$ dB ("gain below -60 dB"), and
for a ring other than 0 or 1. A gain of 0 plays nothing. The gain is not held at the level limit as a level is (Section
5); the output is. A control output is refused for a quantity above 4, a demodulator other than 0 or 1, or a scale or
offset that is not a number. `results[1]` of the reply is the gain or the scale.

A pass-through source plays output frame $n$ as the gain times input frame $n - L$ of its channel, with one offset $L$
for all such sources (framework plan, Eq. 84). The filtered ring is the one the Filters page and the calibration's
equaliser write (Section 20); without a filtered stream the raw ring is read. A control output plays
$y = \mathrm{scale} \cdot x + \mathrm{offset}$ in FS, with $x$ the newest value of the fast demodulator (X, Y and R in
FS rms, the phase in rad, Section 16.6) or the controller's actuator value in its own units (a tone's amplitude in FS
peak, its phase in rad or its frequency in Hz). The render thread takes the value at every block and the output moves
from the last value to the new one in a straight line over the block; a value that is not valid (the demodulator off
or not settled, the controller off or not started) keeps the last one, and a control output plays nothing until a
first value comes. Almost every interface couples its outputs through a capacitor, so a value that changes slowly
reaches the jack only as its changes; a control output needs an output coupled down to DC.

### 23.2 The settings and the status: codes 44 and 45

| Code | Name | Arguments | Results | Effect |
|---|---|---|---|---|
| 44 | `PASS_SET` | `args[0]` margin $T_m$ (s, above 0 and at most 0.05), `args[1]` latency (s; 0: the least the interface allows plus the margin; otherwise the latency $D/f_s$ from input jack to output jack, at most half the input ring), `args[2]` gain limit (dB, $-60$ to 40) | none | The settings; the engine measures the offset again (the sources play silence for one second). The gain limit holds for pass-through sources started after it. The engine starts with 2 ms, 0 and 0 dB |
| 45 | `PASS_STATUS` | target 0 or 1 | target 0: `results[0]` the state (0 off, 1 measuring, 2 playing, 3 refused, 4 no input, 5 the rates differ), `results[1]` $L$ (frames), `results[2]` $D = L + \Delta$ (frames, with the $\Delta$ of code 35), `results[3]` missing frames played as silence since $L$ was chosen; target 1: `results[0]` the least offset measured (frames), `results[1]` the headroom (frames), `results[2]` its smallest value since $L$ was chosen, `results[3]` the drift (frames) | Reads the status the render thread published at its last block; "status busy, ask again" (`result_code` 4) if no consistent copy was had |

A latency set by the user gives $L = \mathrm{round}(\mathrm{latency} \cdot f_s - \Delta)$ with the $\Delta$ of code
35, and a new $\Delta$ sets it again; it is refused (state 3, silence) if $L$ is below the least offset plus the
margin. Without a measured $\Delta$ (code 35 never sent, so $\Delta = 0$), $D$ leaves out the latency of the converters
and the drivers, up to 32 ms on this computer (Section 30.7 of the plan).

### 23.3 The events

| Code | Name | `index` | `arg0` | `arg1` | `text` |
|---|---|---|---|---|---|
| 21 | `EV_PASS_OFFSET` | output index of the block at which $L$ was chosen | $L$ (frames, signed 64-bit) | the least offset (frames, signed) | `playing`, or `refused` |
| 22 | `EV_PASS_MISSING` | the first output index of a run of missing frames | frames of the run in this block | the first input index of the run | none |
| 23 | `EV_PASS_DRIFT` | output index | the drift (frames, signed) | $L$ | `drift` |

A run of missing frames that goes on into the next block gives no second event; the status counts every frame.
`EV_PASS_DRIFT` comes once per choice of $L$.

### 23.4 What the engine does

**The offset.** When a pass-through source first plays on an input, and again after code 44, a new input stream or a
new output session, the render thread measures for one second the largest value of $n_0 + B - w_\mathrm{in}$ over its
blocks of $B$ frames from $n_0$, with $w_\mathrm{in}$ the input's write count: the least $L$ for which the frames are
there. It then sets $L$ to that value plus $T_m f_s$ (or to the latency set) and writes `EV_PASS_OFFSET`; the gate
ramps in over $R$ frames. $L$ is kept while the input and the settings stay, also when every pass-through source is
switched off and one is started again.

**Missing frames.** At each block the render thread copies, with the lossy reader (Eq. 7 of the plan), the frames
$n_0 - L$ to $n_0 - L + B - 1$ of each ring a source reads, plus up to $R$ frames beyond, where
$R = \min(T_m f_s, \text{the generator's ramp})$. A frame is missing if it has not been written yet, was overwritten,
lies in a gap or silent record, or is the first frame after a break (a discontinuity, a new session, or a change of the
input filter in the filtered ring). Missing frames play as silence; the gate falls over the $R$ frames before them as
far as the lookahead shows them, and rises over the $R$ frames after them, with the weight
$w(d) = \tfrac{1}{2} - \tfrac{1}{2}\cos(\pi (d + \tfrac{1}{2})/R)$ for a frame $d$ frames from the nearest missing
one. A frame that has not been written cannot be seen ahead, so a late capture thread gives a ramp after its gap and a
step at its start.

**The clocks.** The headroom $w_\mathrm{in} + L - (n_0 + B)$ is how far the input is ahead of what the block needs. Its
smallest value in each second of output is compared with that of the first second after $L$ was chosen: on one clock
the two agree within a frame whatever the packets' jitter, while an input and an output on different clocks move it
steadily (about one frame a second for 20 ppm at 48 kHz). The difference is the drift of code 45; one beyond the margin
gives `EV_PASS_DRIFT`.

**Threads.** The input reaches the render thread as a pointer that the main thread exchanges: before the input is
reopened or closed, the main thread takes it back and waits until the render thread has finished a block without it
(at most 1 s; if it has not, the buffers are kept rather than freed). Settings come from the command thread under a
sequence count. Nothing in the render thread allocates, waits or takes a lock.

### 23.5 The gateway

The page's `source` message (Section 9) takes the kinds `pass` and `control` with the fields `sub` (the ring or the
quantity), `input` (0-based input channel), `gain_db`, `demod`, `scale` and `offset`; the gateway sends code 40 with
the gain $10^{\mathrm{gain\_db}/20}$. The message `{"type": "passthrough", "margin_ms", "latency_ms", "gain_limit_db"}`
sends code 44; a refusal keeps the settings before it, and the reply goes to the page as `passthrough.message`. The
gateway sends the settings again to an engine it finds, if they differ from the engine's defaults. While a pass-through
source plays it reads code 45 (targets 0 and 1) once a second. The state message carries `passthrough` with the
settings, `state` (the names of code 45), `L`, `D`, `latency_now_ms` ($D/f_s$ in ms), `least`, `headroom_ms`,
`headroom_min_ms`, `drift`, `missing`, `delta_measured` (whether $\Delta$ was measured, Section 8) and `acoustic`: true
when the input's endpoint name contains "microphone" and the output's "speaker", a rule from the names only, for the
warning that the pass-through can howl through the air.

### 23.6 The Generator page

The source dialog has the kinds "Pass-through of an input" and "Control output". For a pass-through: Input, Signal
(filtered or raw), Gain (dB) and Ramp, and a box with Margin (0.5, 1, 2 or 5 ms), Latency (ms, 0: the least), Gain
limit (dB), the button "Set the pass-through" and the status line (latency, $L$, headroom and its smallest value, drift,
missing frames), and the warning "Microphone and loudspeaker: the pass-through can howl." when `acoustic` is true. For a
control output: Value (X, Y, R, the phase or the controller's output), Fast demodulator, Scale (FS per unit), Offset
(FS) and Ramp. The explanations sit behind information icons.

### 23.7 Checks

`engine_diagnostics/pass_checks.cpp`: a software loopback in memory with the render path, checking the least offset and
$L$, silence while measuring, the output equal to the gain times the input $L$ frames earlier to the bit, the ramp-in,
a gap and a break (silence on their frames, raised-cosine ramps either side, one event at the right index), a late
capture (the frames not written counted as missing), a latency set and refused, rates that differ, a drifting clock (one
event) and jitter on one clock (none), the hand-over of the input, the control values (linear over a block, held when
not valid, X, Y, R and the phase), and the refusals of code 40. `frontend/checks/passthrough_gateway_check.py`: the
gateway's commands and status without an engine. `passthrough_render_check.py`: the dialog in a headless Edge with a
fresh profile. `passthrough_live_check.py`: the engine on the interface, playing input 1 on the outputs at $-20$ dB,
checking the state, $L$, no missing frames, no drift, the output against the input frame by frame, and measuring
$\Delta$ from a noise burst for $D = L + \Delta$.

"""

patch("notes/framework/interfaces.md", [
    ("\n## 24. The scope's persistence\n", "\n" + SECTION_23 + "## 24. The scope's persistence\n"),
    ("| 43 | `SOURCE_STATUS` | none | none |",
     "| 44 | `PASS_SET` | none | the pass-through's margin, latency and gain limit (Section 23.2) | none | Sets the "
     "pass-through and measures its offset again |\n"
     "| 45 | `PASS_STATUS` | 0 or 1 | none | the state, the offset, the latency, the missing frames; the least offset, "
     "the headroom and the drift (Section 23.2) | Reads the pass-through's status |\n"
     "| 43 | `SOURCE_STATUS` | none | none |"),
    ("`iargs[0]` kind (4 pink, 5 wave, 6 DC, 7 sweep, 8 periodic noise, 9 multitone, 10 maximum-length sequence)",
     "`iargs[0]` kind (4 pink, 5 wave, 6 DC, 7 sweep, 8 periodic noise, 9 multitone, 10 maximum-length sequence, 11 "
     "pass-through and 12 control output with the arguments of Section 23.1)"),
    ("| `source` | `slot` (source number 0 to 7), `kind` (`white`, `pink`, `wave`, `dc`, `sweep`, `periodic`, `multitone` or `mls`),",
     "| `source` | `slot` (source number 0 to 7), `kind` (`white`, `pink`, `wave`, `dc`, `sweep`, `periodic`, `multitone`, "
     "`mls`, or `pass` and `control` with the fields of Section 23.5),"),
])

TABLE_60_OLD = r"""| Design | A source in the render thread (Figure 63), proposed | One read and one multiply-add per frame; the input filter does the filtering; ramps, level limit and the other sources apply |
| | A processed ring in the capture thread (Figure 64) | A second ring and copy; only for a filter other than the input filter |
| Which ring it reads | The filtered ring | The input filter's response is in the path; a filter change is a break, heard as a short silence |
| | The raw ring | No filtering; for a delay line or a plain monitor |
| The offset $L$ | Chosen by the engine at start, the least the interface allows plus $T_m$ | Shortest latency; $D$ differs between runs and settings, and is reported |
| | Set by the user as a latency in milliseconds, refused if below the least | The same delay in every run, for a software device under test |
| The margin $T_m$ | 0.5, 1, 2 or 5 ms | A shorter margin lowers the latency by the difference but makes missing frames more likely when the capture thread wakes late |
| Missing frames | Silence with ramps and an event | No wrong samples; a short drop-out |
| | Hold the last frame | No drop-out, but a step and a flat stretch that a measurement may take for signal |
| | Re-choose $L$ after the gap | The latency changes, announced by an event |
| Protection against howling | A gain limit, for example 0 dB, unless the user raises it | Cannot howl where the coupling is below 0 dB; limits the uses that need gain |
| | A detector that mutes when a narrow peak grows steadily over a few hundred milliseconds | Allows gain; can mute a wanted steady tone that grows, so its threshold is a setting |
| | Off, with a warning when the input and the output are the built-in microphone and loudspeaker | The user's responsibility; the level limit still caps the howl |
| The gain range | −60 to 0 dB | No howling through a coupling below 0 dB, but no amplification of a weak input |
| | −60 to +40 dB | Amplifies a weak input; needs one of the protections |
| Interfaces | Input and output on one interface only | Fixed latency (Eq. 84) |
| | Two interfaces with a resampler that follows the drift | A design of its own, not planned here |
| Control outputs (Figure 65) | Later, as a second source kind, for DC-coupled outputs | Values of the lock-in or the controller as a voltage |
| | Not built | Values reach instruments through the gateway's files or streams only |
"""

TABLE_60_NEW = r"""| Design | A source in the render thread (Figure 63). Decided | One read and one multiply-add per frame; the input filter does the filtering; ramps, level limit and the other sources apply |
| | A processed ring in the capture thread (Figure 64) | A second ring and copy; only for a filter other than the input filter |
| Which ring it reads | Decided: a setting of each pass-through source, the filtered ring by default | The filtered ring puts the input filter's response in the path, and a filter change is a break, heard as a short silence; the raw ring is a plain delay line or monitor |
| The offset $L$ | Decided: chosen by the engine at start, the least the interface allows plus $T_m$, unless the user sets a latency in milliseconds, refused if below the least plus $T_m$ | The shortest latency by default, reported, differing between runs and settings; the same delay in every run when set, for a software device under test |
| The margin $T_m$ | Decided: a setting of 0.5, 1, 2 or 5 ms, 2 ms at start | A shorter margin lowers the latency by the difference but makes missing frames more likely when the capture thread wakes late |
| Missing frames | Silence with ramps and an event. Decided | No wrong samples; a short drop-out |
| | Hold the last frame | No drop-out, but a step and a flat stretch that a measurement may take for signal |
| | Re-choose $L$ after the gap | The latency changes, announced by an event |
| Protection against howling | A gain limit, 0 dB unless the user raises it. Decided, with the warning below | Cannot howl where the coupling is below 0 dB; limits the uses that need gain |
| | A detector that mutes when a narrow peak grows steadily over a few hundred milliseconds | Allows gain; can mute a wanted steady tone that grows, so its threshold is a setting |
| | A warning when the input is a microphone and the output a loudspeaker. Decided, with the gain limit | The user's responsibility above the limit; the level limit still caps the howl |
| The gain range | −60 to 0 dB | No howling through a coupling below 0 dB, but no amplification of a weak input |
| | −60 to +40 dB. Decided | Amplifies a weak input once the gain limit is raised |
| Interfaces | Input and output on one interface only | Fixed latency (Eq. 84) |
| | Two interfaces with a resampler that follows the drift | A design of its own, not planned here |
| Control outputs (Figure 65) | Now, as a second source kind sharing the render-thread code. Decided | Values of the lock-in or the controller as a voltage, on an output coupled down to DC |
| | Later, or not built | Values reach instruments through the gateway's files or streams only |
"""

SECTION_30_7 = r"""
### 30.7 The pass-through as built

The pass-through was built as Table 60 decided, with the control outputs; the interface note gives its contract
(interfaces.md, Section 23). Two choices were made while building it. The ramps at missing frames last
$R = \min(T_m f_s, \text{the generator's ramp})$, because the render thread can see a gap ahead only as far as the
frames beyond its block have arrived, which on average is the margin; a gap marked in the ring is then ramped on both
sides, and only a late capture thread, whose frames cannot be seen before they come, gives a step at its start. And the
drift that shows two clocks is taken from the smallest headroom of each second against that of the first second, not
from single blocks: with timer-driven streams the headroom jumps by a packet from block to block (2 to 13 ms in the
exclusive timer-driven runs below), which a comparison of single blocks took for a drift of 6 ms in the first live run.

The offline checks (`engine_diagnostics/pass_checks.cpp`) passed: the output equals the gain times the input $L$ frames
earlier to the bit, gaps and breaks are silent with raised-cosine ramps and one event at the right index, a late capture
counts the frames not written, a drift of 208 ppm gives one event, and jitter on one clock (packets of half and one
and a half blocks in turn) gives none.

The live check (`frontend/checks/passthrough_live_check.py`) ran on this computer's built-in microphone and loudspeaker
at 48 kHz, playing input 1 at $-20$ dB on both outputs, with the margin of 2 ms. In every run the state reached
"playing" 1.0 s after the source started, no frame was missing, the drift stayed 0, and over 1.8 s the output ring
equalled the gain times the input ring $L$ frames earlier with no frame different. Table 61 gives the latencies, with
$\Delta$ from a noise burst of 0.6 s at $-20$ dBFS and $T_q$ and $T_x$ measured in the same run.

*Table 61. The pass-through on the built-in microphone and loudspeaker: the offset, the latency $D/f_s$ from input jack
to output jack (Eq. 84; through the room, so $\Delta$ includes the 0.15 ms of air), the queue and the latency beyond the
time stamps measured in the same run, and the rest, $D/f_s - (T_q + T_x)$.*

| Streams | Run | $L$ (frames) | $D/f_s$ (ms) | $T_q$ (ms) | $T_x$ (ms) | Rest (ms) |
|---|---|---|---|---|---|---|
| Shared, the engine's period 10 ms | 1 | 5856 | 149.9 | 124.5 | 5.8 | 19.5 |
| Shared | 2 | 6336 | 146.9 | 124.3 | $-0.7$ | 23.3 |
| Shared | 3 | 5856 | 148.8 | 124.4 | 5.9 | 18.6 |
| Exclusive, timer-driven, buffer 53.3 ms | 1 | 7984 | 192.9 | 154.7 | 31.9 | 6.4 |
| Exclusive, timer-driven, buffer 53.3 ms | 2 | 8032 | 193.0 | 154.6 | 32.5 | 5.9 |

The rest is what Eq. (83) adds to $T_q + T_x$: the capture latency $L_c$, the wait for the render pass $T_r$ and the
margin $T_m$, at their largest over the measuring second. In shared mode it is 18.6 to 23.3 ms, so $L_c + T_r$ is 16.6
to 21.3 ms; the capture thread's poll (at most 2 ms) and the wait for a render pass (at most one period, 10 ms) give at
most 12 ms, so at least 4.6 ms of the 10 ms in which a capture packet fills lies outside $T_x$ there, as Section 30.1
supposed. In exclusive timer-driven mode the rest is 5.9 to 6.4 ms, so $L_c + T_r$ is 3.9 to 4.4 ms, within the two
polls of 2 ms; the packet's fill lies inside $T_x$ there, and Eq. (83) with a whole device period for $L_c$ is an upper
bound. Which part of the fill the time stamps leave out therefore depends on the mode, and $D/f_s$, which the engine
reports once $\Delta$ is measured, is the latency to rely on.

Exclusive event-driven mode, the best row of Table 27, could not be measured on this computer: its input dropped every
packet as a time mismatch (the ingest's rule that a packet's position and time stamp agree within 5 ms), with the two
apart by about 7 s and growing, and the pass-through then counted every frame as missing and reported the drift, as
designed. The timer-driven exclusive input with a buffer of 10.7 ms lost about 20 packets a second as gaps; with
53.3 ms it ran clean. The cable check of Section 30.6, which gives $D$ without the room, waits for the user's cabling.
"""

patch("notes/framework/framework_plan.md", [
    (TABLE_60_OLD, TABLE_60_NEW),
    ("The pass-through's settings are set in software, so they are stated as cases with their consequences, as in\n"
     "Section 15; the user picks them when it is built. Table 60 lists them.\n",
     "The pass-through's settings are set in software, so they are stated as cases with their consequences, as in\n"
     "Section 15. Table 60 lists them, with the cases the user decided.\n"),
    ("(Section 30.1). The interface note gets the source's settings, its events and the gateway's messages when the user has\n"
     "decided Table 60.\n",
     "(Section 30.1).\n" + SECTION_30_7),
    ("one capture device period longer than stated there, 10 ms on the measured rows; the check in Section 30.6 measures\n"
     "$T_\\mathrm{pass}$ end to end and settles it.\n",
     "one capture device period longer than stated there, 10 ms on the measured rows. The live runs of Section 30.7\n"
     "settle it by mode: in shared mode at least 4.6 ms of the fill lies outside $T_x$, in exclusive timer-driven mode none.\n"),
    ("$2.0/134.5 = 1.5$ %, $2.0/166.8 = 1.2$ % and $2.0/151.6 = 1.3$ % of these loops (Figure 38).\n",
     "$2.0/134.5 = 1.5$ %, $2.0/166.8 = 1.2$ % and $2.0/151.6 = 1.3$ % of these loops (Figure 38). In shared mode a\n"
     "capture packet's fill adds up to one device period that $T_x$ does not hold, at least 4.6 ms on this computer\n"
     "(Section 30.7); in exclusive timer-driven mode it adds none.\n"),
    ("| The pass-through from the input to an output | The design and settings of Table 60 (Section 30.5) | Before the pass-through is built |",
     "| The pass-through from the input to an output | Decided in Table 60 (Section 30.5) and built (Section 30.7) | Done |"),
])
