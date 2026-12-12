# A recording of three hours on Linux

framework_plan.md, Section 41. `marathon.py` runs on the Linux test machine with Python 3, NumPy and aiohttp:
`start` starts the engine and the gateway from the preset builds, plays the 997 Hz tone at -60 dBFS on output 1 and
starts the recording of the input and the output with the Record panel's `record` message; `watch` (started by
`start`, detached) logs the recorder's status, the programs' memory and processor time, the disk and the load every
30 s, then stops the programs and runs `analyse`; `analyse` prints the checks of Table 81 into the log folder's
`report.txt` and the numbers for the figures into `analysis.npz`.

| Script | What it does |
|---|---|
| `marathon.py` | `start`, `watch` and `analyse`, as above (`python marathon.py start --log LOGDIR --seconds 10800`) |
| `make_figures.py` | Figures 110 to 112 of the plan (`figures/framework_marathon_phase`, `_memory`, `_clock`) from `data/analysis.npz` |
| `data/` | The three-hour run's `report.txt` (52 checks), `watch.csv` (every 30 s), `run.json` and `analysis.npz`, copied from the test machine with its home folder written as `~` |
| `marathon_results.py` | The edit of the plan: Table 81's results column, Section 41.5 with Figures 110 to 112, and Section 42's figures renumbered 113 to 115 |
| `recording_deleted.py` | The plan's Sections 41.4 and 41.5: the raw recording deleted after the analysis, at the user's request. Argument: the plan's path |
| `clock_reasoning.py` | The plan's Section 41.5: the card's offset as a ratio to `CLOCK_MONOTONIC`, that clock held to UTC by the time service (about 0.5 ppm over the run), and the one-crystal reading as an inference |
