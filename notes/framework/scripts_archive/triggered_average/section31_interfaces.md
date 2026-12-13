## 31. The scope's triggered average and the spectrum's vector average

framework_plan.md, Section 52, defines both (Eqs. 202 to 210). This section gives the contract between the engine, the
gateway and the page.

### 31.1 The engine

Code 48 `SCOPE_AVERAGE` (target 0):

| `iargs` | Content |
|---|---|
| 0 | The action: 0 set the mode and count and start again, 1 stop (records are no longer added; the average stays), 2 continue, 3 start again |
| 1 | With action 0, the mode: 0 off, 1 linear, 2 exponential |
| 2 | With action 0, the count: linear, the records of a complete average (0: until stopped); exponential, the time constant in records, at least 1; at most $10^6$ |

The setting is kept and set again after a reopen of the input. The average starts again when code 30 changes the
trigger, the mode, the span or the position (not the pixel count alone). While it is on, the scope takes every trigger
whose trace does not overlap the one before. In single mode with a linear count the scope is armed again after each
trace until the average is complete.

The results mapping is of layout version 5, with a tenth slot after the others, so that none moved:

| Slot | Kind | Name | Channels | Points |
|---|---|---|---|---|
| 9 | 10, `RES_SCOPE_AVG` | `scope_average` | The input's | One second of the input (the longest span), 32-bit floats per channel |

While the average holds records, the scope's slot 0 holds the average instead of the newest trace, reduced as a trace is
(minimum-maximum pairs beyond `max_points`), with flag bit 9 `RESF_AVERAGED`, `x0` $= -P/f_s$ and `trigger_time` the
newest record's; at most 30 a second of capture. Slot 9 holds the same at full rate, one row of `points` = $S$ frames per
channel, at most 10 a second, and when the average completes or is stopped. Before the first record the scope's slot
holds the traces as before. Both carry `ScopeResultInfo` at byte 152 (each kind's own info, Section 30.2):

| Offset | Field | Type | Content |
|---|---|---|---|
| 152 | `records` | 64-bit unsigned | Records in the average |
| 160 | `skipped` | 64-bit unsigned | Triggered records not added: a break in their frames, or frames overwritten |
| 168 | `generation` | 64-bit unsigned | Incremented at every setting and start |
| 176 | `mode` | 32-bit unsigned | 0 off, 1 linear, 2 exponential |
| 180 | `count` | 32-bit unsigned | As code 48's `iargs[2]` |
| 184 | `held` | 32-bit unsigned | 1 while stopped |
| 188 | `complete` | 32-bit unsigned | 1 when a linear average of `count` records is complete |

Bit 18 of code 33's `iargs[2]` asks for the spectrum's vector average (Eq. 209 of the plan), with the linear, exponential
or latest-frame average code and only with the triggered spectrum (bit 16); peak hold or untriggered frames are refused
("vector average needs triggered frames").

### 31.2 The gateway and the page

The state gains `scope_average`: `mode` (`off`, `linear`, `exponential`), `length_by` (`count`, `unbounded`), `count`
(1 to $10^6$), `hold`, `message` (the engine's reply). The page message `scope_average` takes the same keys and
`action` (`restart`, `stop`, `continue`); a change of the settings starts the average again. The gateway sends the
setting when it finds an engine. The state's `spectrum` gains `vector` (true or false), sent as bit 18 when `triggered`
is true and `average` is not `peak`; the spectrum's CSV settings carry it.

The readout gains, while the average is on, `scope_average`: `mode`, `records`, `target` (the count), `complete`,
`held`, `skipped`, and `showing` (the scope's newest result is the average). While `showing`, the waveform measurements
(Section 18) and the scope's CSV trace (with `average_records` in its settings) are of slot 9's full-rate average.

The main page's Scope panel has the list "Averaging" (`savg`: `off:count`, `linear:count`, `linear:unbounded`,
`exponential:count`), "Triggers" (`savg-count`), the buttons Restart averaging and Stop/Continue averaging, a reply line
and the count in the heading (`scope-avg`); the list follows the state. The spectrum's Averaging list has
`vlinear:count`, `vlinear:unbounded` and `vexponential:count`, listed only while "Trigger with scope" is ticked.
