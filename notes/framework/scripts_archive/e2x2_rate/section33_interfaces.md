## 33. Runs of exact zeros in the input

A run of more than 10 consecutive samples that are exactly zero on an input channel, after a non-zero sample on that
channel, is reported as a suspicion: a live input whose converter has 24 bits almost never gives exact zeros, so such a
run points to data replaced by silence between the converter and the program (framework_plan.md, Sections 69 and 71;
an idle input whose noise is small against the converter's step, as on a 16-bit converter, can give them by chance,
plan Section 71.4). The samples are left as they are and no count of the
stream status record changes.

### 33.1 The engine's event

The capture thread checks every packet it writes, per channel and after the channel mapping (`engine/src/ingest.cpp`,
`zero_runs_scan`; the length in `ingest.h`, `kZeroRunFlag` = 10). A channel is counted from its first non-zero sample on;
the zeros the ingest writes itself (a gap, a silent packet) and a new session send every channel back to waiting for
one. A run gives two events of code 25:

| Code | Name | `index` | `arg0` | `arg1` | `text` |
|---|---|---|---|---|---|
| 25 | `EV_ZERO_RUN` | the run's first frame (input index) | the channel, 0-based | 0 when the run passes 10 frames; its length in frames when it ends | none |

A run that has not ended when the stream stops gives the first event only. The control mapping's layout does not
change: the event ring holds the new code like the others, and its name is "zero run".

### 33.2 The gateway's count and the state

The gateway counts the events with `arg1` 0 whose `stream` is the input slot now open, for that slot and generation;
another input stream starts the count again. It keeps the channel (1-based) and length of the last run that ended.
The state's `input` carries them: `counters.zero_runs` (the count) and `zero_run_last` (`channel`, `frames`, or null).
The `counters` message with `streams` `input` or `both` sets both back to zero, with the engine's counters of the
input (code 66). The state's `events` name the code "zero run".

### 33.3 The status every page shows

While the count is above zero and the input has no break, the status reads "running, runs of exact zeros in the input"
in the caution colour (`level` `warning`, the user's choice of a wording of its own), after the stream's own state,
"input silent: every sample zero" and the breaks of Section 8.4, which come first. Its `status_detail`, which the pages
put in the status line's tooltip, gives the count, the last run that ended ("the last: input 3, 48 frames (0.25 ms)"),
that it is a suspicion only, and where to clear it. The header's Clear (Section 8.3), which resets both streams'
counters, shows with this status as it does with the breaks, and clears the count. The header's acquisition summary
does not show the count: the user chose the Input panel alone for it.

### 33.4 The main page

The Input panel's line under the levels reads "Clipped samples N · Zero runs N": the zero runs in the caution colour
above zero, "Zero runs -" without an input stream, an information icon beside them, and the last run's input, length,
duration and length in USB packets of 125 µs (Eq. 253 of the plan) in their tooltip. The × at the end of the line sends
the input's counters reset and clears both counts; it is off while both are zero or unknown.

### 33.5 Checks

`engine/diagnostics/core_checks` (runs of exact zeros), `gateway/checks/gen_check` (part 7),
`gateway/checks/main_check` (the status's detail), `frontend/checks/page_logic_check.js` (input zero runs) and
`frontend/checks/header_check.js` (the header's Clear with the status); framework_plan.md, Section 71.3.
