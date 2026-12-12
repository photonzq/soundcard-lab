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
