# The recorder

This folder holds a recorder of the engine's input and output that runs as a process of its own, as
`notes/framework/recording.md` suggests in Section 5 and describes as built in Section 6. It reads the engine's rings
like any client, so it changes nothing in the engine and does not slow the gateway or the page. Its interfaces for the
gateway and the page (command line, files, status and stopping) are stated in `notes/framework/interfaces.md`,
Section 15.5. `recording_guide.md` in this folder is the user's guide: making a recording from the page or a terminal,
choosing its settings, the files and their fields, reading them in Python and MATLAB, missing frames, lining up the
input with the output, and exporting.

## Recording

With the engine running, the following records the input and the output for 10 s, starting 2 s in the past:

```
python frontend/recorder/record.py --streams input,output --seconds 10 --pre 2
```

Without `--seconds` the recording runs until it is stopped by Ctrl+C, by a file `NAME.stop` in its folder, or by
`python frontend/recorder/record.py --stop PID`. The files go to `soundcard-recordings` in the home folder unless
`--dir` names another folder; a local folder is better than one that a cloud client synchronises while the files grow.
Each stream gets three files: the raw 32-bit float frames (`.f32`), the block records of the span (`.blocks`) and a
JSON sidecar with the format, the first index, the gaps and the engine's events (`.json`).

## Exporting

`python frontend/recorder/export.py NAME_input.json` writes a WAV file of 32-bit float samples, or an RF64 file when
the recording is longer than a WAV file can hold; `--format wav` or `--format rf64` chooses one.

## Checks

`recorder_checks.py` checks the recorder offline against a stand-in for a stream: a start in the past across the
ring's wrap, a stop after a set number of frames, missed frames written as zeros and listed in the sidecar, a full
queue, and both exports. `recorder_live_check.py` starts the engine, plays a 1 kHz tone at -20 dBFS through the
speakers and checks three recordings made by `record.py`. `guide_check.py` records the input and the output while
white noise plays, runs the Python blocks of `recording_guide.md` on the files as they stand in the guide, and
measures the offset between the streams by correlation against the offset the time stamps give; `--files DIR` checks
a recording made earlier without sound. Both live checks need the built engine and refuse to start while any engine
runs, since the engine's directory name is fixed and a second engine would take it from the first.
