# Recording guide: making, reading and lining up recordings

A recording made with this software is meant for measurements, not only for listening. It holds every frame of the
span it claims, or marks each frame it could not copy, and it states the engine index of its first frame exactly. A
replay of the file through the same processing then gives what the live processing gave, and a recording of the input
can be related frame by frame to a recording of the output. This guide explains how to make a recording from the page
or from a terminal, how to choose its settings, what the files hold, how to read them in Python and MATLAB, how to
recognise missing frames, how to line up the input with the output, and how to export a WAV file for audio programs
or an HDF5 file for analysis, and how to record on a trigger (Section 12). The design behind the recorder, and the
reasons it runs as a process of its own, are in `notes/framework/recording.md`; its interfaces for the gateway are in
`notes/framework/interfaces.md`, Sections 15.5 and 15.6.

## 1. Making a recording from the page

The quickest way to record is the Record panel of the Files page, `http://127.0.0.1:8765/files`, which every page
links from its header. It needs no terminal, says before the start how much space a recording will take, and lists the
recordings with their state. The panel holds a folded box of settings, whose summary line states what a recording
started now would be, a line with the size estimate, a Record button, and a list of the recordings that run. The
finished recordings are listed further down the same page, in its data folder.

The settings are these:

- **Streams**: the input, the output (the frames the engine hands to the sound card), or both; or the filtered input
  (the input after the input filter set on the Filters page), alone, with the output, or beside the unfiltered input.
  Each stream is recorded with all its channels. Filtered frame $n$ is input frame $n$ after the filter, so the two
  share their indices and time stamps, and a recording of both shows exactly what the filter did.
- **Length**: "Until stopped", or "A set time" with the length in seconds.
- **Size limit**: "None", or "Stop at a size" with the size in GB of $10^9$ bytes. The gateway turns the size into a
  length and the recording ends `complete` when it is reached (Section 3).
- **When it ends, also save as**: nothing more, a WAV file of 32-bit float samples (RF64 past 4 GB), or an HDF5 file
  with the samples, the block records and the sidecar (Section 9). HDF5 is offered only where the gateway's Python has
  the package `h5py`. The gateway writes the file when the recording ends, provided the gateway still runs then.
- **Start in the past (s)**: how far before the moment of the click the recording starts. The engine keeps the last
  seconds of each stream in a ring, so a recording can begin before the event that made you press Record. Section 3
  gives the limit.
- **Folder**: where the files go; at first `soundcard-recordings` in your home folder. The gateway keeps the last
  folder it was given, so clearing the field does not reset it.
- **Name**: the base name of the files. Empty means `rec-` followed by the local date and time, such as
  `rec-20261208-101500`. The page accepts letters, digits, dots, hyphens and underscores, up to 64 characters.

The estimate line gives the data rate of the streams chosen, the size of a recording with a length or a size limit,
the free space on the folder's disk and how long it lasts. A recording with a length or a size limit is not started
when its size, or twice its size when an export is chosen, exceeds the free space; the panel then says how much it
would need. A recording without either starts, and the line says how long the space lasts.

The settings are shared by every page of the gateway, so a second page shows the same ones. While a recording runs,
its line shows for each stream the seconds recorded, the frames missed so far and the seconds of audio waiting in the
recorder's queue for the disk; a Stop button ends it. A line with a Forget button instead belongs to a recorder that
was killed before it could remove its status file; Forget removes that file. Once a recording has ended, it appears
in the Files page's data folder, which lists every recording with, per stream, its length, rate, channels and the
frames missed, a WAV link and an HDF5 link that export first if the file does not exist yet (Section 9), a zip of the
raw files, and Delete, which asks first and removes the files from the disk.

The recorder runs as a process of its own, so closing the page or stopping the gateway does not stop a recording.
What the recorder prints goes to `NAME.log` in the recording's folder, which is the first place to look when a
recording does not start.

## 2. Making a recording from a terminal or a script

The same recorder can be started without the page, which suits scripted measurements and long recordings. With the
engine running, this records the input and the output for 10 s, starting 2 s in the past:

```
python frontend/recorder/record.py --streams input,output --seconds 10 --pre 2
```

*Table 1. The recorder's options.*

| Option | Meaning | Default |
|---|---|---|
| `--streams` | `input`, `output`, `filtered` (the input after the input filter), or several separated by commas, such as `input,output` or `input,filtered` | `input` |
| `--seconds T` | Length; without it the recording runs until it is stopped | until stopped |
| `--pre S` | Seconds before now to start from, limited as Section 3 explains | 0 |
| `--dir DIR` | Folder of the files | `soundcard-recordings` in the home folder |
| `--name NAME` | Base name of the files | `rec-` and the local date and time |
| `--queue-seconds Q` | Seconds of audio the queue in RAM may hold while the disk is slow | 60 |
| `--poll-ms P` | Interval at which the recorder copies new frames | 30 |
| `--instance K` | The instance of the program whose engine it records, 1 to 100; the gateway of an instance from 2 on passes its own | 1 |
| `--stop PID` | Stop the recorder running as process `PID` and exit | |

A recording without `--seconds` ends in one of four ways, whichever comes first:

- Ctrl+C in the recorder's terminal;
- a file named `NAME.stop` placed in the recording's folder, which suits scripts that cannot send a signal;
- `python frontend/recorder/record.py --stop PID`, with `PID` the process number that the recorder prints when it
  starts and writes into its status file;
- the engine stopping, or the recorded stream being reopened (Section 7).

The recorder exits with code 0 after a recording, and with code 1 if no engine runs or the engine has no stream of the
kind asked for. A script that starts it with Python's `subprocess.Popen` can wait for it with `wait()`, or stop it with
the `--stop` call above and then wait.

## 3. Choosing the settings

**How far back a recording can start.** The engine keeps each stream in a ring of $C$ frames. A reader can still copy
a frame as long as the writer has not come round to it again, less the $K$ frames the writer may publish at once (the
stream's largest write). The recorder keeps a further tenth of a second in hand for the time before its first copy, so
the time before the start, in frames, is limited to

$$
n_\mathrm{pre} \le C - K - \frac{f_s}{10}, \tag{1}
$$

with $f_s$ the sample rate. The engine sets $C$ at its start as the smallest power of two not below
$T_\mathrm{ring} f_s$, where $T_\mathrm{ring}$ is its option `--ring-seconds` (10 s by default). At 48 kHz,
$C = 524\,288$ frames; with the input's $K = 9600$ frames measured in shared, timer-driven mode,
$n_\mathrm{pre} \le 524\,288 - 9600 - 4800 = 509\,888$ frames, which is $509\,888 / 48\,000 = 10.62$ s. With
`--ring-seconds 60` the engine allocates $C = 4\,194\,304$ frames and the limit becomes
$(4\,194\,304 - 9600 - 4800)/48\,000 = 87.08$ s. A longer time asked for is cut to the limit, and the sidecar records
the time actually used as `pre_seconds`.

**How much disk and memory a recording takes.** A stream of $N_\mathrm{ch}$ channels of 4-byte samples writes

$$
R = 4\ \mathrm{B} \times N_\mathrm{ch} f_s \tag{2}
$$

per second of samples: $4 \times 2 \times 48\,000 = 384\,000$ B/s for stereo at 48 kHz, which is 1.38 GB per hour.
The block records add 32 bytes per packet, $32 \times 100 = 3200$ B/s at one packet every 10 ms, so the Record panel's
estimate counts $384\,000 + 3200 = 387\,200$ B/s, 1.39 GB per hour, for such a stream; the input and the output
together write twice that. The queue in RAM holds up to $R\,T_q$ bytes for a queue of $T_q$ seconds: 23.0 MB for the
default 60 s at 48 kHz stereo.

**How a size limit becomes a length.** The recorder itself knows only lengths. A size limit $S$ set in the Record
panel becomes the length $T = \min(T_\mathrm{set},\ S/R_\mathrm{all})$, with $T_\mathrm{set}$ the length set (if any)
and $R_\mathrm{all}$ the bytes per second of all streams chosen, samples and block records; the gateway passes $T$ to
the recorder as `--seconds`. For $S = 1$ GB and one stereo stream at 48 kHz,
$T = 10^9 / 387\,200 = 2583$ s, which is 43 min. The sidecar, the status file and the log add a few kilobytes. From a
terminal, the same limit is `--seconds` computed in the same way.

**How long the computer may stall.** If the disk does not accept writes for a while, the queue fills first and the
engine's ring then holds the frames, so a disk stall of up to $T_q + (C-K)/f_s = 60 + 10.72 = 70.7$ s at the defaults
loses nothing. If the recorder itself does not run, for instance because the computer is overloaded, only the ring
helps, for $(C-K)/f_s = 10.72$ s. A larger `--queue-seconds` bridges longer disk stalls; a larger `--ring-seconds` at
the engine's start bridges both kinds and also allows a longer start in the past.

**Where to put the files.** A local folder is the right place. A folder that a cloud client synchronises, such as a
Google Drive or OneDrive folder, would be uploaded while the files grow, which costs bandwidth and can hold the files
open at the wrong moment.

## 4. The files

Each recorded stream gives three files, named after the recording and the stream, plus two files for the recording as
a whole.

*Table 2. The files of a recording named `NAME`.*

| File | Content |
|---|---|
| `NAME_input.f32`, `NAME_output.f32`, `NAME_filtered.f32` | The frames as interleaved 32-bit floats, little-endian, full scale = 1. Frame $k$ of the file is engine index $n_0 + k$, with $n_0$ the sidecar's `first_index`. There is no header. |
| `NAME_input.blocks`, `NAME_output.blocks`, `NAME_filtered.blocks` | The stream's block records whose frames overlap the recording, 32 bytes each (Table 4) |
| `NAME_input.json`, `NAME_output.json`, `NAME_filtered.json` | The sidecar (Table 3) |
| `NAME.status.json` | The recorder's last status: per stream the frames written, the next index, the frames missed, the queue and how it ended |
| `NAME.log` | What the recorder printed, when the page started it |
| `NAME_input.wav`, `NAME_input.h5` (and the same for the output) | The exports of Section 9, when they have been made; an HDF5 export is named `.h5.tmp` until it is complete |

The raw file grows as the recording runs and is usable at any moment, even after a crash, because it has no header to
complete. Its length in frames is its size in bytes divided by $4 N_\mathrm{ch}$.

*Table 3. The fields of the sidecar. The first group is written when the recording starts (`phase` = `recording`), the
second when it ends (`phase` = `ended`).*

| Field | Content |
|---|---|
| `phase` | `recording` while the recording runs, `ended` once it has ended |
| `started_utc` | Start in UTC, ISO 8601 |
| `stream` | `slot`, `direction` (`input` or `output`; `input` for the filtered input too), `device` (its name), `share_mode`, `wait_mode`, `session`, `generation`, `stream_mapping`, `pre_seconds`, and `filtered` (true) for the filtered input |
| `sample_rate`, `channels`, `sample_format` | The format of the `.f32` file |
| `first_index` | Engine index of the file's first frame |
| `stop_index` | Engine index after the last frame for a recording of set length, otherwise null |
| `files` | The names of the `.f32` and `.blocks` files |
| `ended` | How it ended: `complete`, `stopped`, `engine stopped`, `stream reopened` or `write error` |
| `frames`, `last_index` | Frames written, and the engine index after the last one |
| `frames_missed`, `missed` | Frames the recorder could not copy in time and wrote as zeros, and their ranges as pairs of first index and length |
| `block_records_lost` | Block records overwritten before the recorder copied them (counted, not replaced) |
| `events` | The engine's events of the recording's stream and of the engine as a whole during the recording (Section 10) |
| `error` | The disk's error message after a `write error`, otherwise null |

*Table 4. A block record: one per packet the device delivered or took, 32 bytes, little-endian, the same layout as in
the engine's shared memory.*

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `first_index` | 64-bit unsigned | Engine index of the packet's first frame |
| 8 | `device_position` | 64-bit unsigned | Input: the device's position of that frame. Output: the frames the device had played when the packet was written |
| 16 | `qpc_100ns` | 64-bit unsigned | The performance-counter time, in units of 100 ns, of that device position (0 where there is none) |
| 24 | `frames` | 32-bit unsigned | Frames in the packet (0 for a dropped packet) |
| 28 | `flags` | 32-bit unsigned | Bits of Table 5 |

*Table 5. The flags of a block record.*

| Bit | Value | Name | Meaning |
|---|---|---|---|
| 0 | 1 | `DISCONTINUITY` | The driver marked a break in the data before this packet |
| 1 | 2 | `SILENT` | The driver marked the packet as silence; it was written as zeros |
| 2 | 4 | `TIMESTAMP_ERROR` | The driver marked the packet's time stamp as unreliable |
| 3 | 8 | `GAP` | Zeros the engine wrote for frames the device lost (input) or played without the engine writing them (output) |
| 4 | 16 | `AFTER_REFUSAL` | The gap followed a packet the engine refused because a reader held the ring |
| 5 | 32 | `SESSION_START` | The first record of a session: the index line starts again here and phase-sensitive processing should restart |
| 6 | 64 | `POSITION_CORRECTED` | A small error of the device position was taken as jitter |
| 7 | 128 | `REPEAT_DROPPED` | A repeated packet was dropped; the record covers no frames |
| 8 | 256 | `TIME_MISMATCH` | A packet whose time stamps cannot support its position was dropped; the record covers no frames |
| 9 | 512 | `FILTER_BREAK` | Filtered input only: the input filter changed at this record, or has settled after a change (its slowest pole decayed by 80 dB); processing that must not mix the old and the new filter starts again here |

## 5. Reading a recording in Python

The raw file maps directly into NumPy, so even a recording of many gigabytes is opened at once and read only where it
is used. This function returns the sidecar, the frames and the block records of one stream:

```python
import json
from pathlib import Path

import numpy as np

BLOCK_RECORD = np.dtype([("first_index", "<u8"), ("device_position", "<u8"), ("qpc_100ns", "<u8"),
                         ("frames", "<u4"), ("flags", "<u4")])


def load_recording(sidecar_path):
    """The sidecar as a dictionary, the frames (frames x channels, float32, mapped from the file rather than read
    into memory) and the block records of one stream's recording."""
    sidecar_path = Path(sidecar_path)
    side = json.loads(sidecar_path.read_text(encoding="utf-8"))
    samples = sidecar_path.with_name(side["files"]["samples"])
    x = np.memmap(samples, dtype="<f4", mode="r").reshape(-1, side["channels"])
    blocks = np.fromfile(sidecar_path.with_name(side["files"]["blocks"]), dtype=BLOCK_RECORD)
    return side, x, blocks


side, x, blocks = load_recording("rec-20261208-101500_input.json")
rate = side["sample_rate"]
print(f"{len(x)} frames, {len(x) / rate:.3f} s, {side['channels']} channels, ended: {side['ended']}")
```

Frame `k` of `x` has the engine index `side["first_index"] + k` and lies `k / rate` seconds after the recording's
first frame. `np.memmap` refuses a file of zero bytes, which a recording stopped before its first copy can leave.
Python's own `wave` module reads only integer WAV files, so for the exported files use `scipy.io.wavfile.read`, which
returns the 32-bit float samples unchanged.

An HDF5 export (Section 9) holds the same content in one file, which suits sharing a recording or opening it in a
program that reads HDF5. With the package `h5py` it reads as follows; a dataset is read only where it is sliced, so a
long recording does not have to fit in memory:

```python
import h5py

with h5py.File("rec-20261208-101500_input.h5", "r") as f:
    samples = f["samples"]  # frames x channels, float32, full scale = 1
    rate_h5 = float(samples.attrs["sample_rate"])
    first_index_h5 = int(samples.attrs["first_index"])
    first_second = samples[:int(rate_h5)]  # the first second as a NumPy array
    blocks_h5 = f["blocks"][()]  # a structured array with the fields of BLOCK_RECORD
    missed_h5 = f["missed"][()]  # first index and length of each span filled with zeros
    side_h5 = json.loads(f.attrs["sidecar_json"])  # the whole sidecar
print(f"read {len(first_second)} of {side_h5['frames']} frames; first index {first_index_h5}; "
      f"{len(blocks_h5)} block records; {len(missed_h5)} spans missed")
```

## 6. Reading a recording in MATLAB

MATLAB reads the same files with `fread`, and the block records by reinterpreting their bytes with `typecast`:

```matlab
sidecar = "rec-20261208-101500_input.json";
folder = fileparts(sidecar);
side = jsondecode(fileread(sidecar));
fid = fopen(fullfile(folder, side.files.samples), "r", "ieee-le");
x = fread(fid, [side.channels, Inf], "single=>single").';   % frames x channels
fclose(fid);
fid = fopen(fullfile(folder, side.files.blocks), "r", "ieee-le");
raw = fread(fid, [32, Inf], "uint8=>uint8");                 % one column per block record
fclose(fid);
field = @(a, b, type) typecast(reshape(raw(a:b, :), [], 1), type);
first_index     = double(field(1, 8, "uint64"));
device_position = double(field(9, 16, "uint64"));
qpc_100ns       = double(field(17, 24, "uint64"));
frames          = double(field(25, 28, "uint32"));
flags           = field(29, 32, "uint32");
rate = side.sample_rate;
t = (0:size(x, 1) - 1).' / rate;                            % seconds from the first frame
n = side.first_index + (0:size(x, 1) - 1).';                 % engine index of each frame
```

The conversion to `double` matters because MATLAB's unsigned integers saturate at zero when subtracted; doubles hold
the indices exactly up to $2^{53}$ frames. `jsondecode` turns `missed` into an array of two columns (first index and
length), empty when nothing was missed, and `stop_index` into an empty array when it is null. `audioread` opens the
exported WAV files as well.

An HDF5 export reads with `h5read`. MATLAB lists the dimensions of an HDF5 dataset in the reverse order, so the
samples arrive as channels × frames and are transposed:

```matlab
h5 = "rec-20261208-101500_input.h5";
x = h5read(h5, "/samples").';                     % frames x channels
rate = h5readatt(h5, "/samples", "sample_rate");
first_index = double(h5readatt(h5, "/samples", "first_index"));
blocks = h5read(h5, "/blocks");                    % a structure with one field per record field
side = jsondecode(h5readatt(h5, "/", "sidecar_json"));
```

## 7. Missing frames, zeros, and how a recording ended

Zeros in a recording can mean silence or missing data, and only the sidecar and the block records tell which.
Two kinds of missing frames exist, and both keep the file's time line intact: a missing frame is written as a zero, so
frame $k$ always stays engine index $n_0 + k$.

- **Frames the recorder missed.** If the recorder fell behind by more than the ring holds (Section 3), the frames it
  could no longer copy are zeros in the file, and their ranges are listed in the sidecar's `missed`, with the total in
  `frames_missed`. Their block records are still in the `.blocks` file when they were copied in time.
- **Frames the engine marked.** The device can lose frames on its own side, such as during a glitch on the input or
  an underrun on the output. The engine then writes zeros into its ring and a block record with the `GAP` flag over
  them, and the recorder copies both as they are. A `SILENT` packet is different: the driver reported silence, which
  is data, and its zeros are true.

This function returns a mask of the frames that hold data:

```python
BLK_GAP = 1 << 3


def valid_frames(side, x, blocks):
    """True for each frame of the file that holds data; False where the recorder missed frames (the sidecar's
    `missed`) or the engine wrote zeros for frames the device lost or played unwritten (block records with GAP)."""
    first = side["first_index"]
    ok = np.ones(len(x), dtype=bool)
    for start, n in side.get("missed", []):
        ok[max(0, start - first):max(0, start - first + n)] = False
    for r in blocks[(blocks["flags"] & BLK_GAP) != 0]:
        a = int(r["first_index"]) - first
        ok[max(0, a):max(0, a + int(r["frames"]))] = False
    return ok


ok = valid_frames(side, x, blocks)
print(f"{np.count_nonzero(~ok)} of {len(x)} frames hold no data")
```

The sidecar's `ended` says how the recording ended. `complete` means the set length was written. `stopped` means a
person or a script stopped it. `engine stopped` means the engine's heartbeat stopped for three heartbeat intervals.
`stream reopened` means the stream was opened again, for instance with a new device or a new input mode, so the
engine started writing a new ring that this recording does not follow: start a new recording for the new stream.
`write error` means the disk refused a write; `error` holds the message, and the frames written before it are intact.
A recorder that was killed leaves the sidecar in its `recording` phase, without the final fields; the `.f32` and
`.blocks` files are still usable up to their last complete frame.

When a recording reports missed frames, the status during the recording shows which stall caused them. A queue that
had filled up points to a slow disk, so choose a faster or less busy disk or a larger `--queue-seconds`. Misses with
an empty queue point to the recorder not running, because the computer was overloaded or asleep, so close other heavy
programs or start the engine with a longer `--ring-seconds`.

## 8. Lining up the input and the output

To relate what was played to what was captured, the two recordings must be put on one time line. Their engine indices
cannot do this on their own: the input and the output count their frames from different moments, and the stream that
started later has the smaller indices. The block records can, because each carries a time on the computer's
performance counter, which both streams share.

**The time of an input frame.** An input block record gives the performance-counter time $q_j$ at which the device
captured the packet's first frame, of engine index $f_j$. A frame $n$ of that packet, at the sample rate $f_s$, was
therefore captured at

$$
t_\mathrm{in}(n) = q_j + \frac{n - f_j}{f_s}. \tag{3}
$$

**The time of an output frame.** An output block record gives a reading of the device's clock taken just before the
packet was written: the device had played $p_j$ frames at the time $q_j$. Within one session the output's engine index
counts the same frames as the play position, because the engine advances the index also for frames the device played
without data (the `GAP` records). Frame $m$ of the output is therefore played at

$$
t_\mathrm{out}(m) = q_j + \frac{m - p_j}{f_s}. \tag{4}
$$

In both equations $q_j$ is the record's `qpc_100ns` times $10^{-7}$ s. Records whose time is 0 carry no clock reading
(the engine's own gap records on the input, and the output's first record, written before the device started) and
records of no frames are skipped. The extrapolation over one packet, at most some tens of milliseconds, adds an error
of the device clock's deviation from nominal times that time, which is far below one frame for any ordinary clock.

**The offset in frames.** The loopback probe defines the offset $\Delta$ between the streams by
$n_\mathrm{in} = n_\mathrm{out} + \Delta$ for an input frame and the output frame it captured. From the time stamps
alone, the output frame played at the moment input frame $n_\mathrm{in}$ was captured is the one with
$t_\mathrm{out}(m) = t_\mathrm{in}(n_\mathrm{in})$, which gives

$$
\Delta_t = n_\mathrm{in} - t_\mathrm{out}^{-1}\big(t_\mathrm{in}(n_\mathrm{in})\big). \tag{5}
$$

$\Delta_t$ leaves out every delay that the device positions do not include: the converters, the analog path, the
distance from loudspeaker to microphone, and any part of the driver's buffering that it does not report. The true
offset is $\Delta = \Delta_t + f_s \tau$, with $\tau$ the time from the output's play position to the input's capture
position along the path, which only a measurement through that path gives: the input captures an output frame $\tau$
later than the time stamps alone would pair them, so the captured frame's index is larger by $f_s \tau$. Once the engine publishes the loopback
probe's $\Delta$ (requested in `interfaces.md`, Section 15.2), the recorder will write it into both sidecars.

These functions apply Eqs. (3) to (5) to the recordings of the input and the output made together:

```python
def frame_times(side, blocks, index):
    """Performance-counter time in seconds of engine frame `index` (an integer or an array) of one stream: when the
    device captured it (input, Eq. (3)) or played it (output, Eq. (4))."""
    rate = side["sample_rate"]
    use = blocks[(blocks["qpc_100ns"] != 0) & (blocks["frames"] > 0)]
    first = use["first_index"].astype(np.int64)
    j = np.clip(np.searchsorted(first, index, side="right") - 1, 0, len(use) - 1)
    q = use["qpc_100ns"][j].astype(np.float64) * 1e-7
    if side["stream"]["direction"] == "input":
        return q + (np.asarray(index) - first[j]) / rate
    return q + (np.asarray(index) - use["device_position"][j].astype(np.int64)) / rate


side_in, x_in, b_in = load_recording("rec-20261208-101500_input.json")
side_out, x_out, b_out = load_recording("rec-20261208-101500_output.json")
n_in = side_in["first_index"] + np.arange(len(x_in))
n_out = side_out["first_index"] + np.arange(len(x_out))
t_in = frame_times(side_in, b_in, n_in)
t_out = frame_times(side_out, b_out, n_out)
inside = (t_in >= t_out[0]) & (t_in <= t_out[-1])  # input frames captured while the recorded output played
delta_t = n_in[inside] - np.interp(t_in[inside], t_out, n_out)  # Eq. (5), one value per input frame
print(f"the output's first frame plays {t_out[0] - t_in[0]:+.4f} s after the input's first frame was captured; "
      f"offset from the time stamps {delta_t.mean():.1f} frames (spread {np.ptp(delta_t):.2f})")
```

Two details matter here. The output is written ahead of playing by the length of its queue, so a recording of the
output started at the same moment as one of the input begins to play somewhat later than the input's first frame was
captured: in shared mode on the built-in devices, 0.14 s later. `np.interp` does not extrapolate but repeats the end
values outside the output's span, so Eq. (5) must be evaluated only where the two recordings overlap, as the mask
`inside` does. `np.interp` also needs the output's times to increase, which holds within one session. Finally,
`t_in - t_in[0]` and `t_out - t_in[0]` put both recordings on one axis in seconds.

**Measuring the true offset in a session.** Where the alignment must be exact to the frame, $\Delta$ is measured
through the path itself. Play a broadband signal, such as white noise, while recording both streams; the lag at
which the input best matches the output, frame by frame, then gives $\Delta$ directly, and Eq. (5) gives $\tau$ from
it. This function does it:

```python
def measured_offset(side_in, x_in, side_out, x_out, ch_in=0, ch_out=0, max_lag_s=0.5):
    """Delta, with n_in = n_out + Delta, measured by cross-correlating the input with the output frame by frame: the
    lag L of the largest c[L] = sum_k x_in[k + L] x_out[k], refined by a parabola, gives Delta = n_in0 - n_out0 + L.
    The output must hold a broadband signal, such as noise, that reached the input; max_lag_s must exceed the time
    between the two files' starts plus the path delay."""
    a = x_in[:, ch_in].astype(np.float64)
    b = x_out[:, ch_out].astype(np.float64)
    a, b = a - a.mean(), b - b.mean()
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    m = int(max_lag_s * side_in["sample_rate"])
    lags = np.arange(-m, m + 1)
    cl = c[lags % n]
    i = int(np.clip(np.argmax(cl), 1, len(cl) - 2))
    y0, y1, y2 = cl[i - 1], cl[i], cl[i + 1]
    lag = lags[i] + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
    return side_in["first_index"] - side_out["first_index"] + lag


delta = measured_offset(side_in, x_in, side_out, x_out)
tau = (delta - delta_t.mean()) / side_in["sample_rate"]
print(f"offset by correlation {delta:.1f} frames; path delay that the time stamps leave out {tau * 1e3:.2f} ms")
```

**What it gave with sound.** Three recordings of the built-in speakers and microphones of the development laptop,
both in shared mode at 48 kHz, each with white noise of rms 0.05 of full scale played for 2 s, give Table 6. Each run
started the engine afresh. `guide_check.py` in this folder makes such a recording and runs this guide's Python blocks
on it.

*Table 6. The offset by correlation ($\Delta$), the offset from the time stamps ($\Delta_t$, Eq. (5), mean over the
frames where the recordings overlap) and the path delay $\tau = (\Delta - \Delta_t)/f_s$, for the two microphone
channels, in three starts of the engine. The third run was taken while a second engine also captured from the same
microphones.*

| Start | $\Delta$ (frames) | $\Delta_t$ (frames) | Spread and trend of $\Delta_t$ | $\tau$ (ms) |
|---|---|---|---|---|
| 1 | 521.6, 520.6 | 233.9 | 4.1 frames over 4.9 s, $+0.2$ ppm | 5.99, 5.97 |
| 2 | 905.7, 904.7 | 460.0 | 4.0 frames over 3.9 s, $+1.4$ ppm | 9.29, 9.27 |
| 3 | 2056.7, 2055.8 | 1296.1 | 3.7 frames over 3.9 s, $-0.5$ ppm | 15.85, 15.83 |

Three things follow. First, the time stamps are consistent within a session: $\Delta_t$ moves by at most 4.1 frames,
85 µs, over several seconds, and shows no drift beyond 1.4 ppm, so Eqs. (3) and (4) relate the two streams reliably
once $\tau$ is known. Second, $\tau$ is not a constant of the hardware: it changed from 6.0 ms to 15.8 ms between
starts, because part of the buffering in shared mode is not reported in the device positions. The time stamps alone
therefore line up the input and the output to within some 10 to 20 ms on these devices, and frame-exact work needs
$\Delta$ measured in the same session, as above or with the loopback probe. Third, the two microphones agree to
0.02 ms, as they should, being a few centimetres apart.

A tone is a poor signal for this measurement on built-in speakers. In a recording with a 1 kHz tone switched on and
off, the tone's end reached the microphones about 15 to 25 ms after it was played, but its start about 57 ms after,
with an overshoot: the speakers' own processing evidently mutes the first 40 ms or so of a sound that follows silence.
A correlation over seconds of noise is not affected by the part that is missing.

## 9. Exporting to WAV and HDF5

Audio programs and most analysis tools do not read the raw files without being told their format, so a recording can
be exported to a standard file: WAV for audio programs, HDF5 for analysis and sharing. There are three ways to
export:

- **When the recording ends**, if "When it ends, also save as" was set to WAV or HDF5 in the Record panel. The gateway
  writes the file once the recorder has ended, provided the gateway still runs then.
- **From the Files page**: the WAV and HDF5 links of a recording in the data folder's list export first if the file
  does not exist yet, then download it. The WAV link writes RF64 when the recording is too long for WAV.
- **From a terminal or a script**, as below.

Either export needs as much free space again as the raw samples.

**WAV.** The WAV link, or

```
python frontend/recorder/export.py NAME_input.json
```

writes `NAME_input.wav` beside the raw file, with the 32-bit float samples unchanged. A WAV file cannot exceed
$2^{32}$ bytes, which at the rate $R$ of Eq. (2) is

$$
T_\mathrm{WAV} = \frac{2^{32}\ \mathrm{B}}{R}: \tag{6}
$$

$4\,294\,967\,296 / 384\,000 = 11\,185$ s, 3.1 h, for stereo at 48 kHz. A longer recording is written as RF64, the
extension of WAV with 64-bit sizes (EBU Tech 3306), which libsndfile and the programs built on it read; the file
keeps the extension `.wav`. `--format wav` or `--format rf64` forces one of the two. The WAV export holds the samples
only: the first index, the gaps and the time stamps stay in the sidecar and the block log, so keep them with the
exported file.

**HDF5.** The HDF5 export (`frontend/scm_client/datafiles.py`, `export_hdf5`) keeps everything in one file
`NAME_input.h5`: the dataset `samples` (frames × channels, 32-bit float, full scale = 1, with the attributes
`sample_rate`, `first_index` and `unit`), the dataset `blocks` (the block records of Table 4), the dataset `missed`
(first index and length of each span the recorder filled with zeros), and the whole sidecar as the text attribute
`sidecar_json` of the file's root. It copies the samples a million frames at a time, so a long recording never sits
in memory, and writes under the name `NAME_input.h5.tmp` until the file is complete. Sections 5 and 6 show how to read
it. From a script, with the folder `frontend` on Python's path:

```
python -c "import sys; sys.path.insert(0, 'frontend'); from scm_client.datafiles import export_hdf5; print(export_hdf5('NAME_input.json'))"
```

## 10. The engine's events in the sidecar

The sidecar's `events` list what the engine reported during the recording for the recorded stream and for the engine
as a whole, so that a recording explains its own irregularities. Each event has `number` (its count since the engine
started), `code` and `name`, `stream` (the stream's slot, or 8 for the engine as a whole), `index` (the engine index at
which it happened), `session`, and two arguments `arg0` and `arg1` whose meaning depends on the code. The names are
`session start`, `gap`, `refused`, `discontinuity`, `position back`, `long gap`, `timestamp error`, `device lost`,
`stream open`, `stream start`, `stream stop`, `error`, `mark`, `repeat dropped`, `underrun`, `clipped`,
`time mismatch` and `effects changed`. The recorder collects them once a second, from the engine's event ring, which
holds the most recent events only, so a burst of more events in one second than the ring holds can lose the oldest of
them. Changes of the generator (a tone set or stopped) are not events yet; they are requested of the engine in
`interfaces.md`, Section 15.1, so a recording of the input cannot yet say from its own files what was played.

## 11. The absolute time of a sample

`started_utc` says only to the second when the recorder began; the sidecar's `time` gives each sample's UTC
(`interfaces.md`, Section 15.5, "Its absolute time"). Frame $k$ of the file is engine index `first_index` $+ k$, and its
UTC, in 100-ns units since 1601, is about

$$u_k = u_0 + \frac{k}{f_s} \times 10^7,$$

with $u_0$ the sidecar's `first_frame_utc_100ns` and $f_s$ the `sample_rate`. Over a long recording the card's own
clock runs a few to tens of parts per million off (19 ppm slow on the Linux test machine, plan Section 41.5), so for a
frame far from the start take the packet clock's time from the block record that holds it, and the anchor nearest to
that time: UTC $=$ the anchor's UTC $+$ (the packet clock's time $-$ the anchor's clock). In Python:

```python
import json, datetime
side = json.load(open("NAME_input.json"))
t = side["time"]
u0, fs = t["first_frame_utc_100ns"], side["sample_rate"]
def utc_of_frame(k):  # k: the frame's position in the file
    u = u0 + k * 1e7 / fs
    return datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=u / 10)
print(t["first_frame_utc"], utc_of_frame(48000))
```

The time is that of the packet that carried the sample to the engine, not of the sound at the microphone: the
converter and the driver add a delay of their own, a few milliseconds, which only a loopback measurement finds. The
sidecar says whether the system's clock was synchronized (`synchronized`, on Linux); unsynchronized, UTC drifts with
the machine's crystal.

## 12. Recording on a trigger

A recording on a trigger keeps each event with the seconds before it and nothing of the quiet time between events, as a
security camera does: the recorder waits, armed, for the engine's recording trigger, and writes each event into files
of its own, from a set time before the event's first trigger to a set time after its last. A trigger that comes within
that time after the one before extends the event, so a train of triggers makes one event.

**From the page.** Open the Record panel's Trigger box. Its trigger starts as the scope's (the summary says "(the
scope's)") and becomes the panel's own at the first change of one of its fields; the scope can then change without
effect on it. Set the trigger as on the main page (edge, window, pulse width or the generator's tone, on Ch1 or Ch2 of
the input, or of the filtered input where an input filter is set), Start in the past (s) as the time before the
trigger and Time after the last trigger (s). Then press Arm once, for one event, or Arm repeatedly, for every event
until you disarm. The Name field is the events' prefix (`rec` when empty). The running list shows the armed recorder
with its state and a bar, the time since the event's last trigger against the time after it, which goes back to 0 at
each new trigger. Disarm starts no new event and lets one that runs finish; Stop ends the event at once and the
recorder with it. One recorder can be armed at a time, since the engine has one recording trigger; Record still starts
ordinary recordings beside it. Before arming, the folder's disk must hold one event of the two times (with its export,
twice that); the panel's last line in the Trigger box gives that size.

**From a terminal.** The gateway sets the engine's trigger (code 83 of `interfaces.md`, Section 15.6) when it arms; a
recorder started by hand finds the trigger the gateway set last, and refuses to start when none is set:

```
recorder.exe --trigger repeat --pre 2 --post 10 --streams input,output --dir D:\takes --name hits
recorder.exe --disarm 4242
```

The first command records every event with 2 s before its first trigger and 10 s after its last; the second disarms
recorder 4242 (it writes `hits.disarm` beside its files, which disarms it as well). Stop it as any recording
(Section 2).

**The files.** Each event is a recording of Section 4, named `PREFIX-YYYYMMDD-HHMMSS-N_<stream>`: the local date and
time of its first trigger, and its number from 1. The sidecar adds a `trigger` object: the event's number, its first and
last trigger (fractional input indices), `input_first_index` and `input_end_index` (the span it holds on the input),
`pre_seconds_got` (the time before the trigger it got), the bursts of triggers it holds (each a first and a last trigger
time), how it ended, and the trigger's setting. The input's frame $k$ is engine index `first_index` $+ k$ as always,
so the first trigger lies $t_1 -$ `first_index` frames into the file.

**How far back an event reaches.** The time before the trigger comes from the engine's ring, so it is bounded as a
start in the past is (Section 3; `recording.md`, Eq. (6)): about 10.6 s at 48 kHz with the engine's default ring, 87 s
with `--ring-seconds 60`. The recorder learns of a trigger within some tens of milliseconds, and the frames before it
must still be in the ring then, so with the time before at its bound an event can start that much later than asked;
`pre_seconds_got` says what it got. Just after the input has started, the ring does not hold the whole time yet, and
the event starts at the oldest frame it holds.

**Triggers at the signal's rate.** An edge on a tone fires at every period. The engine keeps a trigger as a record only
when it comes at least 10 ms after the first trigger of the record before, and joins the others to that record as its
last trigger, so the events' starts and ends stay exact while the engine writes at most 100 records a second. With a
time after the trigger below 10 ms, triggers within 10 ms of each other count as one event.

**The output beside the input.** The output's files of an event start at the output frame that the block records'
times place at the time of the input's first frame (`output_aligned_by` = `time stamps`), and hold as many frames as
the input's, scaled by the rates; Section 8's ways of lining up the two apply to them as to any pair of recordings.

**Reading the events in Python.**

```python
import glob, json
import numpy as np
for side_path in sorted(glob.glob("D:/takes/hits-*_input.json")):
    side = json.load(open(side_path))
    t = side["trigger"]
    x = np.fromfile(side_path[:-5] + ".f32", dtype="<f4").reshape(-1, side["channels"])
    k1 = int(np.floor(t["first_trigger"])) - side["first_index"]  # the first trigger's frame in the file
    print(t["event"], side["ended"], len(x), "frames, first trigger at frame", k1, "of the file")
```
