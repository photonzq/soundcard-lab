### 13.5 The delay alignment kept for stepped runs with one input

The engine keeps the offset a stepped run without a reference input aligns on: the input index at which the pilot's
first frame arrives, less the output index at which it was played, which is the streams' random index offset plus the
path's delay. It keeps it with both streams' generation and session, and drops it when either changes
(framework_plan.md, Section 89). A stepped run without a reference input (code 70) uses the offset kept for the streams
open now and plays no pilot: its excitation starts with 0.10 s of silence, then the first step. Without one it plays
its 0.35 s pilot, as before, and keeps what it finds. A run with a reference input aligns on its own pilot and neither
uses nor replaces the offset kept. Any pilot counts as found when the correlation at its peak reaches $6/\sqrt{N}$,
$N$ the pilot's frames (framework_plan.md, Section 89.3); otherwise the run ends with "No alignment signal found.".

| Code 79, `iargs[0]` | Arguments and response |
|---|---|
| 0, read | `results`: [0] the offset kept (frames; NaN when none is kept for the streams open now), [1] its quality, [2] its age (s), [3] output + 256 × response input + 65536 × taken on the filtered input + 131072 × taken by a run's own pilot + 262144 × the pilot's length in ms (channels from 0). An offset kept for other streams is dropped here. Reply "delay kept" or "no delay kept"; a successful read is not logged. |
| 1, measure | `args`: [0] the level (dBFS, the pilot's peak), [1] the pilot's length (s, at least 0.1). `iargs`: [1] as code 70's (the output, a mask of outputs in bits 32 to 63, the filtered input in bit 16), [2] the response input. Starts an alignment: `results` [0] its run ID, [1] its total, 0; reply "Aligning output and input.". Refused as code 70 is when the streams or a run stand in the way, and with "Align time: at least 0.1 s.", "Align time exceeds the buffers." or "No memory for the pilot.". |
| 2, forget | Drops the offset kept. Reply "delay forgotten". |

An alignment is an FRA run without steps: its status (code 72) gives a total of 0 and the phase aligning, then
complete with "Delay aligned.", or failed with "No alignment signal found.", "Alignment recording incomplete.", "Output
stream interrupted." or "Output reached its level limit.". Code 71 cancels it. It publishes no result, so the result
in the `fra` slot stays.

**The gateway.** The FRA page sends `{type: "fra", action: "align", seconds, dbfs, output, outputs, response,
filtered}` (as for Run: the outputs mask, 0 for the shared `fra_out` setting) and `{type: "fra", action: "forget"}`, and
gets `fra_reply` with that action (with `run` and `total` for align). Align is refused while the Sweeps page runs a
sweep, as start is. The gateway reads the offset with code 79 when the FRA's phase changes, after forget, when either
stream's generation or session changes, and once after it starts, and sends `fra_align` to the sockets that show the
`fra` view when it changed, and to a new subscriber. A `fra_status` of a run with a total of 0 carries
`kind: "align"`.

| `fra_align` field | Meaning |
|---|---|
| `have` | Whether an offset is kept for the streams open now; the fields below only when it is |
| `frames`, `ms` | The offset in frames, and in ms when the stream's rate is known |
| `quality` | The correlation at the pilot's peak, 1 for a scaled, delayed copy |
| `at` | When it was taken (Unix seconds, the gateway's clock less the engine's age) |
| `output`, `response` | The output and the response input it was taken on, from 0 |
| `filtered` | Taken on the filtered input |
| `by`, `seconds` | `"align"` (code 79) or `"run"` (a run's own pilot), and the pilot's length (s) |

The FRA page keeps the pilot's length of code 79 as `align_s` (s, default 1) in `fra_settings`, and a preset saves it
with the FRA's other fields (preset_file_format.md, Section 7.7).
