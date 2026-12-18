# Recording the input and the output: where the recorder should run

The page needs a Record control for the input waveform and for the output, the frames that the engine hands to the
interface. A recording is only useful for measurements if it holds every frame of the span it claims, or marks each
missing frame with its index, and if the index of its first frame is known exactly: then a replay through the same
processing gives what the live processing gave, and the input can be related frame by frame to the output. This note
asks which process copies the frames out of shared memory and writes the files: the engine, a client such as the
gateway or a recorder of its own, or the page. It gives the data rates and stall budgets that decide the question,
one flow diagram for each design, and the parts each design needs.

Safety is not a criterion here, as the user set: any path the page names may be written, files may be overwritten,
and the disk may fill until the recording is stopped. Losing frames is not a question of safety but a wrong
recording, so it stays the main criterion. Section 5 gives the suggestion, the recorder process of Section 3.3, and
Section 6 describes that recorder as it has been built and checked.

## 1. What the engine already offers a recorder

A recorder can reuse the shared memory that the engine already fills, so its design follows from what the rings
guarantee.

- **Rings with an index.** Every capture and render stream has a stream mapping with a ring of interleaved 32-bit
  float frames, a 64-bit write count that is the index of the next frame, and one 32-byte block record per packet
  with the index, the device position, the time and the flags (`framework_plan.md`, Section 5, the tables of the block record and its flags). A
  reader that the engine does not wait for receives every frame it copies in time and knows exactly which frames it
  missed (`framework_plan.md`, Section 5, the plan's equation 7; `../../engine/src/stream_reader.h`; `../../frontend/scm_client/reader.py`).
- **The output's ring holds what was played.** The render path publishes into its ring exactly the frames it hands
  to the device, after the level limit, and a skip after a late render thread appears there as a gap of zeros with
  its block record (`../../engine/src/output.h`). Recording the output therefore means recording that ring, in the
  same way as an input.
- **The ring's length.** The engine executable takes `--ring-seconds`, 10 s by default
  (`../../engine/apps/engine_main.cpp`, line 79), for both streams (lines 201 and 228), and the engine rounds the
  length up to a power of two of frames (`../../engine/src/engine_host.cpp`, line 56), Eq. (3) below.
- **One reader may hold the writer back.** Each ring has a single slot for a reader that the writer must not overtake:
  its count `read_count` and the flag `hold` (`../../engine/src/ring.h`, lines 26 and 27), set by the writer between
  packets (`ring_hold_from`, line 109). While the flag is set, the capture refuses a packet that does not fit
  (`../../engine/src/ingest.cpp`, line 182), and the refused frames come back as a gap marked `AFTER_REFUSAL`.
- **The render path does not honour the hold.** `output_render` appends its block record and then calls `ring_write`
  without looking at its result (`../../engine/src/output.cpp`, line 69). If a reader held the output ring and the
  ring filled, the frames would still go to the device but not into the ring, and the ring's write count, which is
  also the output index, would stop; the generator would then render the same indices again. A hold on the output
  ring needs a change in the engine first.
- **The plan's recorder.** `framework_plan.md` puts the recorder in the engine: a thread of above-normal priority that
  reads the ring with its own count and writes in large chunks (Section 3, the table of the engine's threads), the
  commands `record_start`, with a first index that may lie in the past, and `record_stop` (Section 7, the table of
  commands), and three plain files or one RF64 file (Section 6, the table of recording formats), a decision still
  open.

## 2. How much data, and how long a recorder may stall

The data rate sets the formats and the memory a recorder needs, and the stall budget decides where losses come from
when the computer is busy or the disk is slow.

**The rate.** A recording of $N_\mathrm{ch}$ channels at the sample rate $f_s$, with $b$ bytes per sample, grows at

$$
R = f_s\, N_\mathrm{ch}\, b. \tag{1}
$$

The ring holds 32-bit floats, $b = 4$ bytes. For 48 kHz stereo,
$R = 48\,000\ \mathrm{s^{-1}} \times 2 \times 4\ \mathrm{B} = 384\,000$ B/s $= 0.384$ MB/s, or 1.38 GB per hour; for
192 kHz with 8 channels, $R = 192\,000 \times 8 \times 4\ \mathrm{B/s} = 6.144$ MB/s, or 22.1 GB per hour, so that a
terabyte holds $10^{12}\ \mathrm{B}/(6.144 \times 10^{6}\ \mathrm{B/s}) = 1.63 \times 10^{5}$ s $= 45.2$ hours. Table 1
gives four stream sizes.

**The limit of a plain WAV file.** Its sizes are 32-bit numbers, so it holds at most $2^{32}$ bytes, which lasts

$$
T_\mathrm{WAV} = \frac{2^{32}\ \mathrm{B}}{R}: \tag{2}
$$

$4\,294\,967\,296\ \mathrm{B} / 384\,000\ \mathrm{B/s} = 11\,185$ s $= 3.11$ hours at 48 kHz stereo, and
$4\,294\,967\,296 / 6\,144\,000$ s $= 699$ s $= 11.7$ minutes at 192 kHz with 8 channels. Longer recordings need RF64,
the WAV format with 64-bit sizes [R1], or files split at a fixed length.

*Table 1. Data rate, data per hour and the limit of a plain WAV file for four stream sizes, 32-bit samples. Numbers:
`scripts_archive/recording_numbers.py`.*

| Stream | Rate $R$ | Per hour | Hours per terabyte | Plain WAV limit $T_\mathrm{WAV}$ |
|---|---|---|---|---|
| 48 kHz, 2 channels | 0.384 MB/s | 1.38 GB | 723.4 | 3.11 h |
| 96 kHz, 2 channels | 0.768 MB/s | 2.76 GB | 361.7 | 1.55 h |
| 192 kHz, 2 channels | 1.536 MB/s | 5.53 GB | 180.8 | 46.6 min |
| 192 kHz, 8 channels | 6.144 MB/s | 22.1 GB | 45.2 | 11.7 min |

**The ring.** For a ring time $T_\mathrm{ring}$ the engine allocates

$$
C = \mathrm{next\_pow2}(T_\mathrm{ring}\, f_s) \tag{3}
$$

frames, the smallest power of two not below $T_\mathrm{ring} f_s$. With the default 10 s at 48 kHz,
$C = \mathrm{next\_pow2}(480\,000) = 524\,288$ frames $= 10.92$ s, 4.2 MB for two channels; with 60 s,
$C = \mathrm{next\_pow2}(2\,880\,000) = 4\,194\,304$ frames $= 87.38$ s, 33.6 MB. At 192 kHz with 8 channels the same
times take 67.1 MB and 536.9 MB.

**How far a reader may fall behind.** A reader that the engine does not wait for still receives a frame if it copies
it before the writer comes round again. With $K$ the most frames the writer publishes at once (the stream's buffer),
the plan's equation 7 keeps frames from $w + K - C$ on, $w$ being the write count, so the reader may fall behind by

$$
T_\mathrm{copy} = \frac{C - K}{f_s}. \tag{4}
$$

In the shared, timer-driven runs of the end-to-end check the input's buffer was $K = 9600$ frames (200 ms). With the
default ring, $T_\mathrm{copy} = (524\,288 - 9600)/48\,000\ \mathrm{s} = 10.72$ s; with a 60 s ring,
$T_\mathrm{copy} = (4\,194\,304 - 9600)/48\,000\ \mathrm{s} = 87.18$ s. A recorder that holds the ring may fall behind
until the ring is full before the capture refuses packets, about $C/f_s$ less one packet, which is the same 10.7 s at
the default length.

**A queue in RAM.** A recorder that copies the frames into a queue in its own memory and writes the queue from a
second thread keeps copying while the disk stalls. A queue for $T_q$ seconds takes

$$
M = R\, T_q: \tag{5}
$$

$384\,000\ \mathrm{B/s} \times 60\ \mathrm{s} = 23.0$ MB for 60 s at 48 kHz stereo, and
$6\,144\,000 \times 60$ B $= 368.6$ MB at 192 kHz with 8 channels.

**Where losses come from.** Two different stalls matter. If the copying itself does not run (the process is starved
of processor time or paused), the ring alone bridges the gap, $T_\mathrm{copy}$ of Eq. (4). If the disk does not accept
writes (a slow or busy drive, a scan of the growing file), a queue between the copying and the writing bridges $T_q$
first and the ring then adds $T_\mathrm{copy}$; without a queue, as in the plan's description of the recorder, the ring
bridges both. Figure 1 compares the three cases. A hold on the ring does not change how much is lost when a recorder
falls behind by more than the ring: it only moves the loss from the recorder, whose oldest unread frames would be
overwritten, to the capture, whose newest packets are refused, where every reader sees it. What bridges a slow disk is
the queue, wherever the recorder runs.

![Figure 1](figures/recording_stall_budget.png)

*Figure 1. How long the copying (blue) or the disk (red) may stall before a recorder loses frames, for 48 kHz stereo
with $K = 9600$ frames: a recorder that holds the default ring and writes without a queue, as the plan describes it,
and any recorder with a 60 s queue in RAM and a ring of 10 s or 60 s (Eqs. (3) to (5); numbers from
`scripts_archive/recording_numbers.py`). Drawing: `scripts_archive/fig_recording.py`.*

## 3. Six ways to record

Each design below was considered; each has its flow diagram, with the part that limits it drawn dashed in red and a
verdict in its top line.

### 3.1 A recorder thread in the engine

This is the plan's design (Figure 2). The page asks the gateway, which sends `record_start` with the stream, the first
index, the path and the format through the command ring; the engine's recorder thread takes the hold from the first
index, copies the frames in large chunks into a queue, and a writer thread writes the files until `record_stop`. Its
status (files, frames written, refusals) appears in the state record or the event ring.

![Figure 2](figures/recording_engine_thread.png)

*Figure 2. A recorder thread in the engine: the plan's design, with the commands through the command ring and a queue
in RAM before the files. Drawing: `scripts_archive/fig_recording.py`.*

The engine is the longest-lived process, so a recording continues when the page closes or the gateway is restarted,
and scripts and the page use one implementation. The thread runs at the priority the engine chooses, and the hold
guarantees a start up to a full ring in the past. The costs are all in the engine: the recorder thread and its queue,
the file formats (raw files and the RF64 or WAV header are simple; FLAC would need a library), the status fields, and
the commands, which fall to the engine core and the command path (`interfaces.md`, Section 1). The format decisions
of the plan's Section 6, on the sample format and the recording format, come first, and recording the output needs the engine change of Section 1 or a recorder
that reads the output ring without the hold. Exports to other formats would still be written in Python. The design
works; it is the most engine work, and it is the one to choose if recordings must be made without any Python process.

### 3.2 A recorder thread in the gateway

The gateway's reader already copies every input frame for the scope, the spectrum and the spectrogram (Figure 3). A
recorder can take the same frames and hand them to a writer thread with a queue in RAM; for the output, the gateway
opens the output's stream mapping and reads it the same way.

![Figure 3](figures/recording_gateway_thread.png)

*Figure 3. A recorder thread in the gateway: the gateway's reader, which already copies every frame, also feeds a
writer thread. Drawing: `scripts_archive/fig_recording.py`.*

It is the least code: no engine change, no new process, and the frames are copied only once. Every format that Python
can write is available: raw files, WAV and RF64 with a small header writer of our own, HDF5 through `h5py`, which is
installed; FLAC would need a library that is not (`soundfile` is missing). The weakness is the gateway itself: a
recording ends whenever the gateway stops, fails or is restarted, which happens often while the page is being
developed, and the recorder shares its process with the gateway's transforms of up to 262 144 points. The design is
limited by that.

### 3.3 A recorder process of its own

A recorder of its own (Figure 4) is a Python process built on the client package, `frontend/scm_client`. Its copy
thread reads each chosen ring every few tens of milliseconds, with the reader of the plan's equation 7 and the block records, as the
gateway's reader does, into a queue in RAM, and never waits for the disk. Its writer thread writes the queue in large
chunks into one set of files per stream. The process registers in the engine's client table (`interfaces.md`,
Section 4) under the name `recorder`, so that a restarted gateway finds it, and writes its status (frames written,
frames missed, the queue's fill, the files) to a small status file once a second. The gateway starts it on the page's
request in a process group of its own and without a console window, so that stopping the gateway does not stop it,
and stops it through a named event; a script or a terminal can start it as well.

![Figure 4](figures/recording_recorder_process.png)

*Figure 4. A recorder process of its own: a copy thread reads the rings every poll into a queue in RAM, a writer thread
writes one set of files per stream, and the engine's state and events go into the sidecar; the gateway starts and stops
the process and shows its status. Drawing: `scripts_archive/fig_recording.py`.*

The recording outlives the page and the gateway, and the engine does not change. The stall budgets are those of
Section 2: $T_\mathrm{copy}$ for the copying and $T_q + T_\mathrm{copy}$ for the disk. Several recordings can run at
once, each an independent reader, where the hold allows one per ring, and one process can record the input and the
output with a common start. Every format Python can write is available, and results such as spectra can be logged by
the same process. The costs are that Python must run for the recording, that the process needs managing, and that it
runs at normal priority unless it raises its own (`psutil`, installed, can do so); formats beyond the raw files need
their writing code. This is the suggested design.

### 3.4 A client that holds the ring

A recorder client could ask the engine, through a new command, to set the hold from an index, and then advance
`read_count` itself as the ring's lossless reader (Figure 5). It is the only writer of that count, so plain stores
suffice (`interfaces.md`, Section 7.1).

![Figure 5](figures/recording_client_holds_ring.png)

*Figure 5. A client that holds the ring: the client becomes the ring's lossless reader through a command that sets the
hold. Drawing: `scripts_archive/fig_recording.py`.*

If the client stalls, or hangs while its heartbeat thread keeps beating, the capture refuses packets and every reader
sees the gap: the scope, the spectrum and any other recorder. Only one such reader fits a ring, the output ring cannot
be held until the engine change of Section 1 is made, and the only gain over Section 3.3 is that the ring cannot be
overwritten while the client is starved, which a longer ring gives every reader. The design is bad.

### 3.5 Recording in the page

The gateway could send the raw samples over the WebSocket and the page save them through a download or a file handle
(Figure 6).

![Figure 6](figures/recording_browser_page.png)

*Figure 6. Recording in the page: every sample crosses the WebSocket and is held in a browser tab before it is saved;
saving the view the page shows is the part that fits a page. Drawing: `scripts_archive/fig_recording.py`.*

Every sample then crosses the WebSocket, 0.384 MB/s at 48 kHz stereo and 6.1 MB/s at 192 kHz with 8 channels, and must
be held in the tab. Browsers freeze or discard hidden tabs at their discretion: in a frozen tab timers and callbacks do
not run, in a discarded one no code runs at all [B1], and Chrome checks the timers of a background tab once per second,
and once per minute after five minutes hidden [B2]. Writing to a chosen file needs `showSaveFilePicker`, which works
only in a secure context [B3], which `http://127.0.0.1` is and a LAN address over plain HTTP is not [B4], and which is
not available in all of the widely used browsers [B3]. Saving what the page shows, a scope trace, a spectrum or the
spectrogram's history, as a table or an image is a different feature and fits the page well. The design is bad for
waveforms and good for saving the view.

### 3.6 Rebuilding the output from the generator's settings

Every output frame is a function of its index and of the generator's settings (`framework_plan.md`, Section 18;
`../../engine/src/generator.h`), so the output could be computed afterwards from the settings and the indices of their
changes instead of being recorded (Figure 7).

![Figure 7](figures/recording_rebuild_output.png)

*Figure 7. Rebuilding the output: the generator's changes, with their output indices, go into the sidecar, from which
the frames can be computed again and compared with a recording of the output ring. Drawing:
`scripts_archive/fig_recording.py`.*

The rebuild is exact only for what the generator alone produced. Samples held at the level limit are counted, not
reproduced; a skip after a late render thread and the signals a client will play through the planned playback ring
exist only in the output ring; and the generator's changes are not yet written as events (Section 5). Recording the
settings costs almost nothing and describes the stimulus in the sidecar, and the rebuild checks a recording of the
output ring, so the design is limited to that role.

## 4. The designs side by side

Table 2 collects the comparison; the stall budgets are those of Section 2 at the default ring and with a 60 s queue
where the design has one.

*Table 2. The six designs. $T_\mathrm{copy} = 10.7$ s at the default ring (Eq. (4)), $T_q$ the queue's length.*

| Design | Every frame or a marked gap | Copying may stall | Disk may stall | Outlives the page and gateway | At once per ring | Other readers when it falls behind | Output | Engine work |
|---|---|---|---|---|---|---|---|---|
| 3.1 Engine thread | Yes | $T_\mathrm{copy}$ | $T_q + T_\mathrm{copy}$ | Yes | One | They see the refused packets | After an engine change, or without the hold | Recorder, formats, commands, status |
| 3.2 Gateway thread | Yes | $T_\mathrm{copy}$ | $T_q + T_\mathrm{copy}$ | No | Any | Unaffected | Yes | None |
| 3.3 Recorder process | Yes | $T_\mathrm{copy}$ | $T_q + T_\mathrm{copy}$ | Yes | Any | Unaffected | Yes | None; events and the offset requested |
| 3.4 Client holds ring | Yes | $T_\mathrm{copy}$ | $T_q + T_\mathrm{copy}$ | Yes | One | They see the refused packets | After an engine change | A hold command, release on the client's death |
| 3.5 Page | Only while the tab runs | Throttled or frozen tab | Tab memory | No | Any | Unaffected | Yes | None |
| 3.6 Rebuild | Generator's part only | — | — | — | — | — | As a check | Generator changes as events |

## 5. Suggestion and what it needs

**The suggestion** is the recorder process of Section 3.3, with saving the view (Section 3.5) as a small feature of
the page. The engine's hold stays available for a recorder inside the engine if one is ever wanted without Python.
The process would offer:

1. **Streams.** The input, the output, or both, each with all its channels.
2. **Start and stop.** Start now; from an index in the past, up to the ring's slack $T_\mathrm{copy}$ (10.7 s at the
   defaults); at the index of a scope trigger less a pre-trigger time; or at a set time. Stop by the user, after a
   duration or a number of frames, or at an index.
3. **Input and output together.** Each file's sidecar holds its first index and the performance-counter time of that
   frame from the block records. With the offset $\Delta$ between the streams,
   $n_\mathrm{in} = n_\mathrm{out} + \Delta$ as the loopback probe measures it, the output's first index is
   $n_\mathrm{in,0} - \Delta$, so both files start at the same moment; without $\Delta$ the time stamps align them to
   the accuracy of the packets' times.
4. **Files per stream.** The raw interleaved 32-bit samples, the block log of the span (the same 32-byte records), and
   a JSON sidecar: device, format, rate, channels, stream slot, generation and sessions, first index and its time,
   start in UTC, $\Delta$ if known, the events and generator changes of the span, and when the recording stops, the
   last index, the frames written and missed, and the gaps. WAV for short recordings, RF64 for long ones or HDF5 can
   be exported on request or written directly, as the format decision below sets.
5. **Control and status.** The gateway starts a new `frontend/record.py` with the settings, detached as described in
   Section 3.3; the recorder registers as the client `recorder` and writes its status file once a second in a known
   folder; a named event stops it; the page lists the running and the finished recordings.
6. **Folder.** A local folder; a folder that a cloud client synchronises, such as the one this repository lives in,
   would be uploaded while the files grow. No limit on the size or the path is enforced.

**What the engine is asked for**, whichever design is chosen, is written in `interfaces.md`, Section 15: the
generator's changes as events with their output index and parameters, the offset $\Delta$ in the state record once it
is set, and either a refused `ring_write` handled in the render path or a rule that the output ring is never held.

**The decisions that are open**, each with its consequence:

- **Format** (`framework_plan.md`, Section 6, the table of recording formats). Three plain files keep everything written so far usable after a crash and
  let NumPy map the samples directly, but audio editors need a raw import; one RF64 file opens in audio software, but
  its header sizes are written at the stop and must be repaired after a crash; plain files converted on request give
  both at the cost of a conversion step and twice the disk space during it.
- **Ring length at the engine's start.** 10 s takes 4.2 MB at 48 kHz stereo (67.1 MB at 192 kHz with 8 channels) and
  bridges a copying stall of 10.7 s; 60 s takes 33.6 MB (536.9 MB) and bridges 87.2 s.
- **Queue in RAM.** 60 s takes 23.0 MB at 48 kHz stereo (368.6 MB at 192 kHz with 8 channels); 600 s takes 230 MB
  (3.7 GB); either bridges a disk stall of its length plus $T_\mathrm{copy}$.
- **File splitting.** One file per stream keeps a recording in one piece; files of a fixed length (`framework_plan.md`,
  Section 15) bound the loss from a damaged file and stay below the WAV limit of Eq. (2).
- **A new session or a new stream generation during a recording.** Continuing the same files keeps one recording with a
  marked break in the block log; new files keep each file within one session, so that every file's index starts on a
  continuous time line.

## 6. The recorder as built

The recorder process of Section 3.3 now exists in `frontend/recorder/`, outside the gateway and the client package so
that it changes no file another part of the front end owns. It runs from a terminal or a script, and from the page's
Record panel, through which the gateway starts it and shows its status as `interfaces.md`, Section 15.5, describes.
Where Section 5 leaves a decision open, the recorder takes the simplest case so that it can run, and each
such choice is named below as one case among those of Section 5, not as the decision.

### 6.1 What it is made of and how it is used

Four files make up the recorder:

- `core.py` holds `StreamRecorder`, the recorder of one stream. Its copy step reads the stream's ring with the client
  package's lossy reader (the plan's equation 7) and copies the block records of the span; a writer thread of its own
  takes the copied frames from a queue in RAM and writes them to disk.
- `record.py` is the process: it registers with the engine as a client named `recorder` followed by the recording's
  name, opens the chosen streams, polls every 30 ms, and collects the engine's events once a second.
- `export.py` turns a recording's raw frames into a WAV file of 32-bit float samples or, past the WAV limit of Eq. (2),
  into an RF64 file with its `ds64` chunk as EBU Tech 3306 defines it [R1]; the sample rate and the channels come from
  the sidecar.
- `recorder_checks.py`, `recorder_live_check.py` and `guide_check.py` are the checks of Section 6.3.
- `recording_guide.md` is the users' guide: making a recording from the page or a terminal, the settings, the files,
  reading them in Python and MATLAB, missing frames, lining up the input with the output, and exporting.

A recording of the input and the output for 10 s, starting 2 s in the past, is made by

```
python frontend/recorder/record.py --streams input,output --seconds 10 --pre 2
```

and without `--seconds` it runs until it is stopped. The files go to `--dir`, by default the folder
`soundcard-recordings` in the user's home folder, which is local, so that a synchronising client does not upload the
files while they grow (Section 5, item 6). Each stream gets three files, `NAME_input.f32`, `NAME_input.blocks` and
`NAME_input.json`, where `NAME` is `--name` or `rec-` followed by the local date and time. This is the case "three plain
files, converted on request" of the format decision; `export.py` does the conversion.

**The sidecar** is written when the recording starts, with the phase `recording`, and again when it ends, with the
phase `ended`. Both versions hold the stream's slot, direction, device, share and wait modes, generation and session,
the sample rate, the channels, the sample format, the first index, the stop index if one was set, and the start in
UTC. The final version adds how the recording ended, the frames written, the last index, the frames missed with the
index range of each gap, the block records lost, the engine's events of the span, and a write error if one occurred.
It is written to a temporary file and then renamed, so a reader never sees half a sidecar.

**How the start is chosen.** `--pre` moves the first index back from the write count $w$ read at the start, by at most
what the ring still holds with a tenth of a second to spare for the time before the first copy:

$$
n_\mathrm{pre} \le C - K - \frac{f_s}{10}, \tag{6}
$$

with $C$ the ring's capacity of Eq. (3) and $K$ the most frames the writer publishes at once, as in Eq. (4). With the
default ring at 48 kHz and the input's $K = 9600$ frames of Section 2,
$n_\mathrm{pre} \le 524\,288 - 9600 - 4800 = 509\,888$ frames, which is 10.62 s. The input and the output are started
one after the other, each from its own write count read at that moment; their files are aligned through the
performance-counter times in their block records, since the offset $\Delta$ of Section 5, item 3, is not yet published
by the engine.

**How it stops.** A recording ends with one of five reasons, which the sidecar records:

- `complete`: the length set by `--seconds` has been written;
- `stopped`: by Ctrl+C in its terminal, by a file `NAME.stop` placed in the recording's folder, or by
  `record.py --stop PID`, which sets the named event `Local\scm-rec-stop-PID` that the recorder created;
- `engine stopped`: the engine's heartbeat has not moved for three heartbeat intervals;
- `stream reopened`: the stream's slot shows a new generation or is no longer in use, as after the command
  `INPUT_REOPEN`, so the mapping the recorder reads is no longer written;
- `write error`: the disk refused a write.

The fourth reason is the case "new files for each stream generation" of Section 5, carried out by ending the recording
rather than by starting new files; a new session within the same generation, as after a glitch of the device, does not
end it, and the session-start record in the block log marks the break.

**Its status.** Once a second the recorder writes `NAME.status.json` in the recording's folder and `PID.json` in the
folder `soundcard-recorder` under the local application-data folder (`%LOCALAPPDATA%`). Both hold, for each stream,
the frames written, the next index, the frames missed, the seconds of audio waiting in the queue, and how the stream
ended if it has. The second file is removed when the recorder exits, so the folder lists the recorders that are
running; the first stays with the recording as its last status.

### 6.2 What it does when it falls behind

The copy step never waits for the disk. When the queue holds more than `--queue-seconds` of audio (60 s by default,
the first case of the queue decision in Section 5), the copy step copies nothing until the writer has caught up, and
the frames wait in the engine's ring meanwhile. A disk stall is therefore bridged for $T_q + T_\mathrm{copy}$ in total,
70.7 s at the defaults (Eqs. (4) and (5)), and a stall of the copying itself for $T_\mathrm{copy}$, 10.7 s. Frames
that the ring overwrote before the copy reached them are written as zeros, so that frame $k$ of the file is always
engine index $\text{first} + k$, and each such run is listed in the sidecar as its first index and its length. Block
records that the block ring overwrote before they were copied are counted, not replaced.

### 6.3 How it was checked

**Offline**, `recorder_checks.py` runs the recorder against a stand-in for a stream mapping in the same process: a
ring of 1024 frames with $K = 64$, written in packets of 50 frames in which every frame holds its own index. It checks
that a recording which starts 500 frames in the past across two wraps of the ring and stops after 1500 frames holds
exactly those frames, with block records that cover the span without a hole; that a reader which falls 2000 frames
behind writes zeros for exactly the 1040 frames that the plan's equation 7 says are lost, as one gap starting at index
600, and the true frames on both sides; that a full queue stops the copy and that a stall longer than the ring's slack
then loses exactly the frames the ring overwrote; and that the WAV export reads back identically with SciPy and the
RF64 export carries the right `ds64` sizes, format, channels, rate and samples. All 30 checks pass.

**With sound**, `recorder_live_check.py` starts the engine with shared input and output on the built-in microphones and
speakers at 48 kHz, plays a 1 kHz tone at $-20$ dBFS (peak amplitude 0.1 of full scale), and runs `record.py` as a
process of its own three times. Table 3 gives the results; all 23 checks pass.

*Table 3. The recorder with sound: 3 s of input and output starting 0.5 s in the past, a recording of the output
stopped through the named event after about 2 s, and a recording of the input during which the input was reopened.*

| Check | Result |
|---|---|
| Frames written, input and output | 144 000 each, 3 s at 48 kHz |
| Frames missed, every recording | 0 |
| Time before the start (`--pre 0.5`) | 0.5 s, 24 000 frames, in both streams |
| Output tone, least-squares fit over the file | peak 0.1000 FS (error $6\times10^{-10}$), 1000.000 Hz (error $2\times10^{-5}$ Hz) |
| Input tone over the median bin of a Hann-windowed spectrum | 104.4 dB and 94.8 dB in the two microphone channels |
| WAV export against the raw frames | identical (largest difference 0) |
| Recording stopped with `record.py --stop` | ended `stopped`, 2.06 s, registry file removed |
| Recording during `INPUT_REOPEN` | ended `stream reopened` after 1.75 s, nothing missed |

**How well the time stamps line up the two streams.** `guide_check.py` records the input and the output while white
noise of rms 0.05 of full scale plays for 2 s, measures the offset $\Delta$ between the streams by cross-correlating
them frame by frame, and compares it with the offset that the block records' performance-counter times alone give.
In three starts of the engine, on the built-in speakers and microphones in shared mode at 48 kHz, the offset from the
time stamps moved by at most 4.1 frames (85 µs) over 4 to 5 s within each recording, with no drift beyond 1.4 ppm,
but the delay it leaves out, the part of the path the device positions do not report, was 6.0 ms, 9.3 ms and 15.8 ms.
The time stamps therefore line up the streams to within some 10 to 20 ms in shared mode, and frame-exact alignment
needs $\Delta$ measured in the same session. `frontend/recorder/recording_guide.md`, the users' guide to recording,
gives the equations, the code and these numbers.

### 6.4 What is not built yet

Three parts of Section 5 are still missing. The recorder starts only now or from a time in the past; a start at the
index of a scope trigger or at a set time, and a stop at an index, need an option for a first or stop index that the
gateway, which knows those indices, has not yet asked for. Section 7 plans the start on a trigger.
The generator's changes and the offset $\Delta$ are not in
the sidecar, since the engine does not yet publish them (`interfaces.md`, Section 15). The process runs at normal
priority.

**The gateway's part and the page's Record panel**, made by their owner, exist since commits b2390c5 and ffb822e.
The panel sits on the Files page. The gateway starts, lists, stops and exports recordings, and before a start it
estimates the data rate of the streams chosen, samples and block records together ($4 n_s f_s + 3200$ B/s for a
stream of $n_s$ channels at the rate $f_s$, with one 32-byte record every 10 ms), the free space of the folder's disk
and how long it lasts. A size limit $S$ becomes the recorder's `--seconds` as $T = \min(T_\mathrm{set}, S/R)$, so the
recorder itself still knows only lengths, and a recording with a length or a limit that would not fit, counted twice
when an export is chosen, is not started. When a recording started from the page ends, the gateway exports it as WAV
(`recorder/export.py`) or as HDF5 (`scm_client/datafiles.py`, `export_hdf5`: the samples, the block records, the
spans missed and the sidecar in one file) if that was chosen at the start. With this change, made at the user's
request, the format decision of Section 5 is taken on its third case: the recorder writes the three plain files, and
WAV, RF64 or HDF5 is made from them on request. `interfaces.md`, Section 15.5, states the gateway's side, and `frontend/recorder/recording_guide.md` explains
it to the user.

## 7. Recording on a trigger: a plan

A recording started by hand misses an event that is short or rare, or has to run for hours to catch it. A recording
that starts on a trigger, keeps the seconds before the trigger from the engine's ring and stops a set time after the
last trigger holds each event with its lead-in and nothing of the quiet time between events, as a security camera
does. The user asked for this; Sections 7.1 to 7.9 plan it, and Section 7.10 records the build. The recorder now in use is the
compiled port of Section 6's process, `gateway/recorder` (`recorder.exe`), with the same options and files
(`interfaces.md`, Section 15.5); the plan extends it.

### 7.1 The user's requirements

1. A recording starts on a trigger, of the kinds the scope offers (edge, window, pulse width and the generator's
   phase; `engine/src/trigger.h`). The scope meant is the main page's: its trigger runs in the engine, where
   `engine/src/live.cpp` feeds each new piece of the input to `scope_feed`, and the gateway only sends its settings and
   reads its traces. The Generator page's preview has a scope of its own in the gateway (`gateway/src/processing.cpp`,
   ported from the retired Python gateway), on the output ring, whose trigger is a rising edge through a level on one
   output channel or the phase of a tone or source; it is not the one meant here.
2. It keeps a set time $T_\mathrm{pre}$ before the trigger, up to what the ring holds, and records the newer frames for
   a set time $T_\mathrm{post}$ after it. A new trigger during the recording starts the time $T_\mathrm{post}$ again,
   so that the recording ends $T_\mathrm{post}$ after its last trigger.
3. The Record panel offers: arm for one event, arm for many (each event recorded in files of its own), stop arming,
   and stop the recording now, the last with the panel's existing Stop.
4. A progress bar shows the time since the last trigger against $T_\mathrm{post}$ and goes back to 0 at each new
   trigger.

### 7.2 An event starts the time before its first trigger and ends the time after its last

The scope's detector gives each trigger as a fractional input index $t$ (`trig_scan` in `engine/src/trigger.h`): the
crossing interpolated between the two frames that straddle it. An event begins with a trigger $t_1$ that comes while
the recorder is armed and no event runs. A later trigger $t_k$ belongs to the same event while it comes before the
event's end at that moment, that is, while $t_k - t_{k-1} < n_\mathrm{post}$; the event's last trigger $t_m$ is the
first that no other follows within $n_\mathrm{post}$ frames. With $f_s$ the sample rate,
$n_\mathrm{pre} = \mathrm{round}(T_\mathrm{pre} f_s)$ and $n_\mathrm{post} = \mathrm{round}(T_\mathrm{post} f_s)$,
the event's files start at the frame

$$
i_0 = \lfloor t_1 \rfloor - n_\mathrm{pre} \tag{7}
$$

and end before the frame

$$
i_\mathrm{end} = \lfloor t_m \rfloor + n_\mathrm{post} , \tag{8}
$$

so that they hold

$$
L = i_\mathrm{end} - i_0 = n_\mathrm{pre} + \left( \lfloor t_m \rfloor - \lfloor t_1 \rfloor \right) + n_\mathrm{post}
\tag{9}
$$

frames. For example, with $T_\mathrm{pre} = 2$ s and $T_\mathrm{post} = 10$ s at $f_s = 48$ kHz,
$n_\mathrm{pre} = 96\,000$ and $n_\mathrm{post} = 480\,000$; three triggers at 0, 4 and 7 s after the first make one
event, since each comes within 10 s of the one before, and Eq. (9) gives
$L = 96\,000 + 336\,000 + 480\,000 = 912\,000$ frames, 19.0 s. For a stereo stream at 48 kHz, at the Record panel's
$387\,200$ B/s of samples and block records (Section 6.4), that is $387\,200 \times 19.0 = 7.36$ MB.

The progress bar shows, for the newest frame $n$ recorded and the newest trigger $t_\mathrm{last}$ so far,

$$
p(n) = \frac{n - \lfloor t_\mathrm{last} \rfloor}{n_\mathrm{post}} , \qquad 0 \le p \le 1 , \tag{10}
$$

which is 0 at each trigger and 1 when the event ends. In the example, 3 s after the trigger at 7 s,
$p = 144\,000/480\,000 = 0.3$; a trigger at that moment sets it back to 0 and moves the end 3 s later. Figure 8 shows
an event of three triggers and the bar under it.

![Figure 8](figures/recording_trigger_timeline.png)

*Figure 8. One event: the time $T_\mathrm{pre}$ kept from the ring before the first trigger $t_1$, the time
$T_\mathrm{post}$ from each trigger, cut short by the next one and running out after the last, the span the event's
files hold (shaded), and the progress bar's value $p$ of Eq. (10), back to 0 at each trigger. A sketch, without numbers.
Drawing: `scripts_archive/fig_recording_trigger.py`.*

**How far back an event can start.** The frames before $t_1$ must still be in the ring when the recorder learns of
the trigger. Eq. (6) bounds the time before a start by what the ring holds, $n_\mathrm{pre} \le C - K - f_s/10$, with
$C$ the ring's capacity, $K$ the most frames the writer publishes at once, and a tenth of a second kept in hand for the
time before the first copy. With the trigger in place of the start, the same bound holds as long as the recorder learns
of a trigger within that tenth of a second after the packet that holds it is published; the packet itself is already
counted in $K$. Designs A and B of Section 7.3 learn of it at the recorder's next poll, every 30 ms (`--poll-ms`),
within the 100 ms, so Eq. (6) and its numbers stand: at 48 kHz with the default ring, $T_\mathrm{pre}$ up to 10.62 s,
and with `--ring-seconds 60`, $C = 4\,194\,304$ frames and
$(4\,194\,304 - 9600 - 4800)/48\,000 = 87.08$ s.

### 7.3 The triggers can be found in the engine, in the recorder or in the gateway

The recorder has to know each trigger's frame. Three places can find the triggers; Figures 9 to 11 draw them and
Table 4 sets them side by side. The user chose design A (Section 7.9).

**A. The engine finds them.** The engine runs a second detector, the scope's `trig_scan` with a configuration of its
own, on the chosen channel in its processing thread, and writes each trigger's fractional index into a small trigger
ring in shared memory, which any reader follows by its count, as it follows the event ring. The armed recorder reads
that ring every poll, starts an event at Eq. (7) and moves its end by Eq. (8) at each new trigger. The scope's mode,
holdoff and trace length play no part, so no trigger is passed over, and every kind works, the generator's phase
included, since the engine follows the tone and the offset $\Delta$ between output and input itself. It needs a command
that sets and clears this trigger, the trigger ring's layout in `interfaces.md`, and a rule for triggers that come at
the signal's rate (Section 7.4).

![Figure 9](figures/recording_trigger_engine.png)

*Figure 9. Design A, as built (Section 7.10): a detector of its own in the engine writes the bursts of triggers into a
results slot with the frame up to which it has scanned; the armed recorder reads it and copies each event from the
input ring; the gateway sets the trigger and starts the recorder.
Drawing: `scripts_archive/fig_recording_trigger.py`.*

**B. The recorder finds them.** The recorder links the scope's trigger code and runs `trig_scan` itself on the trigger
channel, which it reads from the ring every poll while armed. The engine does not change, and the gateway passes the
trigger's settings on the recorder's command line. The generator's phase is the limit: the recorder would have to ask
the engine for the tone's phase reference and the offset at arming and follow every retune and every new offset
afterwards, which the engine already does for the scope.

![Figure 10](figures/recording_trigger_recorder.png)

*Figure 10. Design B: the recorder scans the trigger channel itself with the scope's code; the generator's phase and
the offset, which only the engine follows, would have to reach the scan from outside. Drawing:
`scripts_archive/fig_recording_trigger.py`.*

**C. The gateway starts a recorder from the scope's traces.** The gateway watches the scope's traces, each of which
carries its trigger's frame, starts a recorder at that frame and tells it to go on when a later trace comes. The scope
takes one trigger at a time, so the triggers that come while a trace collects its frames after the trigger are passed
over; its mode, holdoff and trace length decide which triggers count, and it runs only while the scope is set up. The
gateway reads the scope's results at its own tick and a recorder process starts in a time of its own, which together
can exceed the tenth of a second that Eq. (6) keeps in hand and so shorten the time before the trigger; and a
running recorder would need a new way to be told to go on.

![Figure 11](figures/recording_trigger_gateway.png)

*Figure 11. Design C: the gateway follows the scope's traces and starts a recorder for each event; the scope's one
trigger at a time and the gateway's start of a process limit it. Drawing: `scripts_archive/fig_recording_trigger.py`.*

*Table 4. Three places to find the triggers.*

| | A. Engine | B. Recorder | C. Gateway from the scope |
|---|---|---|---|
| Triggers seen | every one, by a detector of its own | every one, by a detector of its own | one per scope trace; those during a trace's frames are passed over |
| Trigger kinds | all four | edge, window, pulse width; the generator's phase only if the recorder follows the tone | as the scope's settings and mode allow |
| A trigger's frame | exact, fractional | exact, fractional | exact, but late |
| Depends on the scope | no | no | on its mode, holdoff, trace length and being set up |
| Time before the trigger | Eq. (6) | Eq. (6) | shortened by the gateway's tick and a process start |
| Changes | engine: a command and a trigger ring; recorder; gateway; page | recorder (links the trigger code); gateway; page | gateway; recorder (start at a frame, go on); page |
| Verdict | chosen | possible, limited for the generator's phase | not suitable |

### 7.4 The trigger's settings and its stream are choices still open

"Reuse the scope's triggering" can mean the scope's code, its settings, or both. Each case below has its consequence;
the user chooses.

- **Whose settings.** (1) The scope's own settings, live: one set for the scope and the recorder, so a change of the
  scope's trigger while armed changes what starts an event. (2) A copy of the scope's settings taken when the recorder
  is armed, shown in the Record panel's summary: the scope can change afterwards without effect. (3) Settings of the
  Record panel's own, in the scope's trigger form reused in a dialog: independent of the scope, at the cost of a second
  form to keep in step.
- **Which stream.** (1) The input, as the scope's trigger. (2) The filtered input, where the input filter is set: the
  trigger sees what the filter passes. (3) The output, to start on a burst the generator plays: the engine (design A)
  would scan the output ring as well.
- **Triggers at the signal's rate** (design A). An edge on a tone fires once per period, 1000 times a second on a
  1 kHz tone, and each would be a record in the trigger ring. (1) Every trigger is written: the ring has to be large
  enough for the recorder's poll interval. (2) At most one trigger per $n_\mathrm{min}$ frames is written: an event's
  first trigger stays exact, and its end, Eq. (8), comes up to $n_\mathrm{min}$ frames early. (3) The scope's holdoff
  is applied to the recorder's trigger as well: fewer triggers, and the holdoff then also sets how close two events can
  be.
- **The output recorded with an input trigger.** The output's index differs from the input's by the offset $\Delta$
  ($n_\mathrm{in} = n_\mathrm{out} + \Delta$). (1) The output's files start at
  $\lfloor t_1 - \Delta \rfloor - n_\mathrm{pre}$, with $\Delta$ measured: frame-exact. (2) They start at the output frame whose packet time is
  nearest the trigger's time, from the block records' time stamps: within the 10 to 20 ms of Section 6.3. (3) The same
  index numbers in both streams: off by $\Delta$.

### 7.5 Each event gets files of its own

Each event is a recording as Section 6 describes: three files per stream, with the sidecar. The sidecar adds the
event's number, its triggers (each as its fractional index and its time, from the sidecar's `time` of `interfaces.md`,
Section 15.5), the settings of the
trigger, $T_\mathrm{pre}$ and $T_\mathrm{post}$, and why it ended: `complete` when $T_\mathrm{post}$ ran out without a
new trigger. The streams, the folder, the size limit and the export after the end are the panel's existing settings.
Open choices:

- **Names.** (1) The base name and the event's number, `NAME-0001`, `NAME-0002`: in order, short. (2) The base name
  and the trigger's local time, `NAME-20261217-142305`: readable, and two events in one second need a further mark.
- **The longest event.** (1) No limit but the size limit, which then applies to each event: a trigger that never stops
  coming records until the limit. (2) A set longest event: at that length the event ends, and with arming for many,
  the next trigger starts the next event at once.
- **Overlap with the event before** (arming for many). A new event's time before its trigger may reach back into the
  previous event. (1) Both events hold those frames: each event is complete on its own. (2) The new event starts at
  $\max(i_0, i_\mathrm{end,previous})$: no frame is written twice, and the new event's lead-in is shorter.
- **How many events.** (1) Until disarmed. (2) A set number, after which the recorder ends.
- **Free space** (arming for many). Before arming, the gateway can check only one event's least size,
  $R\,(T_\mathrm{pre} + T_\mathrm{post})$, since the number and length of events are unknown. (1) That check, and a
  disk that fills ends the recording with `write error`, as now. (2) A check before each event as well, which refuses
  an event that would not fit.

### 7.6 Four controls arm, disarm and stop the recorder

Table 5 lists the controls. One recorder process stays armed and writes every event: a process per event would start
after the trigger, in a time of its own.

*Table 5. The Record panel's controls for a recording on a trigger, and the recorder's state after each.*

| Control | What it does | State shown |
|---|---|---|
| Arm once | starts the recorder armed for one event; it ends after that event | "Armed, waiting for a trigger", then the event with the bar, then ended |
| Arm repeatedly | the same, for events until disarmed | "Armed", the events with the bar, their count |
| Disarm | no new event starts | "Disarmed", finishing the event that runs, if one does |
| Stop (the existing button) | ends the recording now | ended `stopped` |

Disarm needs a signal of its own beside the existing stop event, such as the named event `Local\scm-rec-disarm-PID` or
a file `NAME.disarm`. Two choices are open:

- **Disarm during an event.** (1) The event goes on, and new triggers still move its end: it ends $T_\mathrm{post}$
  after its last trigger. (2) The event goes on, but new triggers no longer move its end: it ends $T_\mathrm{post}$
  after the last trigger before Disarm.
- **Stop during an event, armed for many.** (1) The event ends now and the recorder ends, so Stop disarms as well. (2)
  Only the event ends; the recorder stays armed for the next trigger, and Disarm ends it.

### 7.7 The progress bar shows the time since the last trigger

The bar is the value $p$ of Eq. (10) in the running recorder's line of the Record panel, drawn as the page's own
`<progress>` element in a room of its own, so that it moves nothing when it appears or fills. While armed and waiting
it is empty and the line says so; during an event the line adds the event's length so far, from $i_0$ to the newest
frame, and the number of its triggers. The recorder writes its status once a second now (Section 6.1), and a bar that
moves only once a second steps by $1/T_\mathrm{post}$ of its length, a tenth for $T_\mathrm{post} = 10$ s. Open
choices:

- (1) The status stays once a second, and the page moves the bar by its own clock between two status files, starting
  again from each file: smooth, and a trigger shows within a second.
- (2) The recorder writes its status ten times a second while an event runs: the bar is exact to 0.1 s, at ten small
  file writes a second.
- (3) With design A, the gateway reads the trigger ring and the stream's write count itself and computes $p$, without
  the recorder's status: exact, at the gateway's own tick.

### 7.8 Each part's changes, and how they would be checked

*Table 6. What each part would need, with design A.*

| Part | Changes |
|---|---|
| Engine | a second trigger detector on the chosen stream (the scope's `trig_scan`); a command that sets and clears it; a trigger ring in shared memory with its layout version; its records written as the packets are processed |
| Recorder (`gateway/recorder`) | an armed mode: reading the trigger ring, events by Eqs. (7) to (9), files per event, the overlap and longest-event cases, the disarm signal, the status with the state, the event number, $t_\mathrm{last}$, $p$ and the triggers |
| Gateway | the `record` message with the start mode (now, once, repeatedly), $T_\mathrm{pre}$, $T_\mathrm{post}$ and the trigger's settings; setting the engine's trigger; Disarm; the state's recording line with the bar's value |
| Record panel | a start choice (Record now, Arm once, Arm repeatedly), $T_\mathrm{pre}$ and $T_\mathrm{post}$, the trigger's summary, Disarm, the bar |
| `interfaces.md` | the command, the trigger ring, the recorder's options and status, the `record` message |

With design B the engine's row goes away and the recorder links the trigger code instead.

**Checks.** Offline, a stand-in ring with triggers at known fractional indices, as in Section 6.3: an event's first and
last frames by Eqs. (7) and (8) to the frame; three triggers within $n_\mathrm{post}$ of each other making one event
and a fourth after a quiet span making a second; the overlap case chosen; Disarm and Stop in the cases chosen; $p$ of
Eq. (10) at chosen frames; and a time before the trigger that reaches the bound of Eq. (6). With sound, the generator's
burst source on a cable loop as the trigger: each burst an event, its files beginning $T_\mathrm{pre}$ before the
burst's first edge and ending $T_\mathrm{post}$ after its last, to the frame.

### 7.9 The user's choices

The user chose design A and settled the open cases of Sections 7.4 to 7.7 as follows; the build follows them.

- **Where the triggers are found.** In the engine (design A, Section 7.3), by a detector of its own beside the scope's.
- **Whose settings.** Since the engine runs this trigger apart from the scope's, the Record panel has trigger settings
  of its own (the third case of Section 7.4). Until they have been set once, the panel takes the scope's settings when
  it first loads, where those can be had easily from the engine or the gateway.
- **Which stream.** The filtered input: the trigger sees the input after the input filter set on the Filters page.
- **Triggers at the signal's rate.** Triggers may be dropped, and the recorder asks for new ones about every 100 ms;
  the feature is meant for long records rather than a scope's segmented memory. The engine therefore writes a trigger
  only when it comes at least $n_\mathrm{min}$ frames after the last one written, and keeps the newest of those for the
  recorder's query. The first trigger after a quiet time is always written, so an event's start, Eq. (7), stays exact;
  its end, Eq. (8), can come up to $n_\mathrm{min}$ frames before the last trigger's $T_\mathrm{post}$ would end it.
  $n_\mathrm{min}$ and the number of triggers kept are set when it is built, so that a query every 100 ms misses none of
  the triggers written.
- **The output with an input trigger.** Lined up by the block records' time stamps (the second case of Section 7.4).
- **Names.** Each event's files are named by a prefix the user sets, followed by the trigger's local date and time and
  the event's number, `PREFIX-YYYYMMDD-HHMMSS-N`, so that they sort by time and two events in the same second differ.
- **Folder.** The data folder by default, where the Files page lists the recordings.
- **How many events.** No limit set by the program. The event's number is a 32-bit unsigned integer, so a recorder
  armed repeatedly counts up to $2^{32} - 1 = 4\,294\,967\,295$ events.
- **Overlap.** Allowed. Each event takes from the ring whatever it holds of its time before the trigger. Where the
  ring does not yet hold $T_\mathrm{pre}$, as just after the stream has started, the event starts at the oldest frame
  the ring still holds, and its sidecar records how much time before the trigger it got.
- **Free space.** Checked before arming: at least one event's least size, $R\,(T_\mathrm{pre} + T_\mathrm{post})$ with
  $R$ the bytes per second of the streams chosen. A disk that fills later ends the recording with `write error`.
- **Disarm during an event.** Whatever is simplest to build: Disarm only keeps new events from starting, so an event
  that runs goes on, and its triggers still move its end (the first case of Section 7.6).
- **Stop.** Stop during an event ends it and disarms the recorder (the first case of Section 7.6).
- **The progress bar.** The recorder reports the bar's value $p$ of Eq. (10) in its routine status, and the page draws
  what the status says.

### 7.10 What was built, and how it was checked

The plan of Sections 7.1 to 7.9 is built as design A. This section records where each part sits, the numbers Section
7.9 left to the build, what the checks found, and what is still unchecked; `interfaces.md`, Section 15.6, holds the
interfaces in full, and `gateway/recorder/recording_guide.md`, Section 12, the use.

*Table 7. Where each part of recording on a trigger sits.*

| Part | Files | What it does |
|---|---|---|
| Engine | `engine/src/rec_trigger.h`, `.cpp`; `live.h`, `.cpp`; `apps/engine_main.cpp`; `results_layout.h`; `command_ring.h` | A detector of its own on the input the scope reads (the filtered input where a filter is set); codes 83 and 84; results slot 11, `rec_trigger`, layout version 10 |
| Recorder | `gateway/recorder/trigger_events.h`, `.cpp`; `recorder_main.cpp`; `recorder_core.h`, `.cpp` | `--trigger once` or `repeat`, `--post`, `--disarm`; the records joined into events; files per event; the status four times a second |
| Gateway | `gateway/src/record.cpp`, `main_page.cpp`, `record_files.cpp` | The panel's own trigger, the actions arm and disarm, one event's free space, code 83 before the recorder and code 84 after the last armed recorder |
| Record panel | `frontend/web/record.js` | Arm once, Arm repeatedly, the Trigger box, an armed recorder's state line and bar |

**The numbers Section 7.9 left to the build.** The engine keeps a trigger as a new record only when it comes at least
$n_\mathrm{min}$ = 10 ms after the first trigger of the record before, and keeps the newest 64 records. Since a record
starts at most once per $n_\mathrm{min}$, a window of length $T$ holds at most

$$
N(T) = \left\lfloor \frac{T}{n_\mathrm{min}} \right\rfloor + 1 \tag{11}
$$

record starts. A reader that looks every $T$ = 100 ms therefore finds at most $N = \lfloor 0.1 / 0.01 \rfloor + 1 = 11$
new records, and the 64 kept span at least $63 \times 10$ ms = 0.63 s, so a reader half a second late misses none. The
plan of Section 7.9 let the triggers between records go, which would have ended an event up to $n_\mathrm{min}$ early.
The build keeps them instead: a trigger sooner than $n_\mathrm{min}$ after the newest record's first is joined to that
record as its last trigger, so each record is a burst with a first and a last trigger time, and the gaps inside a
burst are shorter than $n_\mathrm{min}$. The recorder joins records into events by the rule of Section 7.2 written with
the bursts: a record continues the event while $\lfloor t_\mathrm{first} \rfloor < i_\mathrm{end}$, and moves the end to
$\lfloor t_\mathrm{last} \rfloor + n_\mathrm{post}$. This is exact for every trigger as long as $n_\mathrm{post} \ge
n_\mathrm{min}$, that is, for a time after the trigger of 10 ms or more; below that, triggers within 10 ms of each other
count as one burst. The engine publishes the slot at each new trigger and otherwise every 50 ms of capture, with the
frame up to which it has scanned, and an event's end is final when that reaches $i_\mathrm{end} + 1$. The recorder
reads the slot at every poll, 30 ms, which is sooner than the 100 ms the user allowed.

**The time before the trigger at the ring's bound.** The recorder learns of a trigger $t_1$ at a poll when the input's
write count is $w$, and the oldest frame it may still copy is $w - s$, with $s = C - K - f_s/10$ the bound of Eq. (6). The
event's first frame is therefore

$$
i_0 = \max\left(\lfloor t_1 \rfloor - n_\mathrm{pre},\ w - s,\ 0\right) , \tag{12}
$$

and with $n_\mathrm{pre} = s$, the most the panel allows, the event holds $s - (w - \lfloor t_1 \rfloor)$ frames before
the trigger: short by the delay $w - \lfloor t_1 \rfloor$. That delay is at most one packet (the trigger's frame shows
when its packet is published), the engine's live poll of 2 ms (`engine_main.cpp`, its main loop) and the recorder's
poll of 30 ms. With packets of 10 ms at 48 kHz it is at most $(10 + 2 + 30)$ ms $= 42$ ms, so of the 10.62 s of Section
7.2 an event at the bound gets at least $10.62 - 0.042 = 10.58$ s. The sidecar's `pre_seconds_got` gives what each
event got; below the bound the delay costs nothing.

**Details decided while building.** One recorder can be armed at a time, since the engine has one recording trigger;
Record still starts ordinary recordings beside it. The panel's trigger follows the scope's live until the user changes
one of its fields, which covers Section 7.9's "takes the scope's settings when it first loads". Disarm is a file,
NAME.disarm beside the recorder's files, which `recorder --disarm PID` and the gateway write from the recorder's status
file: it works alike on Windows and on Linux, where the stop is a signal. A length and a size limit apply to Record
only; before arming, the gateway checks the free space for one event, $R\,(T_\mathrm{pre} + T_\mathrm{post})$, twice that
with an export. The output of an event starts at the output frame the block records' times place at input frame $i_0$,
as Section 7.9 chose, and holds the input's length scaled by the two rates. The armed recorder writes its status four
times a second and the gateway reads it twice a second, so the panel's bar moves about twice a second.

**The user's choices during the build.** A crash report, written to find a fault (below), stays in the engine, the
gateway and the recorder for general use (`interfaces.md`, Section 38): the exception or signal, the faulting address
and each frame as module and offset. Release builds keep their options, without debug information, so the report is
best effort and names the program's own functions only where symbols happen to be available.

**What the checks found.** Three faults, each fixed and checked again:

1. When an armed recorder ends, the gateway switches the engine's trigger off; an arming at that moment sends its
   setting at the same time, and both commands leave the gateway with its lock released, so the off could reach the
   engine after the new setting and leave the new recorder without a trigger. Code 84 now names the generation of the
   setting it switches off, and the engine keeps a newer one.
2. The engine answers code 83 at once and publishes the slot at its next poll, so a recorder started right after the
   answer could read the slot as it was before and end with "no recording trigger is set". The recorder now waits up to
   2 s for the slot to show the trigger set.
3. The armed recorder's state had members without initialisers; the pointer to the trigger's input stream was set only
   when it was null, so in a release build, in about one run of the check in eight, it kept a value left on the stack
   and the recorder died at its start with an access violation (exit code 0xC0000005) and no output. A build with
   debug information and a temporary stack printer ran clean twelve times, since its stack held other values; reading
   the structure found the fault. Every member now has an initialiser, and the check passed twelve runs in a row.

*Table 8. The checks of recording on a trigger.*

| Check | What it covers | Result |
|---|---|---|
| `gateway/checks/rec_trigger_check.cpp` | The joining on its own; then the gateway, the recorder program and a stand-in engine at 1000 frames a second, whose input carries its own frame index and whose output plays 37 frames behind it: two events armed repeatedly, both streams checked to the frame by Eqs. (7) and (8), Disarm during the second, a later trigger not recorded, Arm once, Stop during an event, a second arming refused, the trigger following the scope's until set, code 84 naming its setting | 83 of 83, twelve runs in a row |
| `engine/diagnostics/dsp_checks.cpp`, `check_rec_trigger` | Bursts of a 1 kHz pulse train, the ring of 64, a break, the generator's phase, the slot through the live processing and its publications | 45 of 45 |
| `engine/diagnostics/command_checks.cpp` | Slot 11's kind, size and place after slot 10 | passed |
| `frontend/checks/record_page_check.js` | The panel: the trigger's fields and summary, the trigger sent only with a trigger field's change, the fields of each type, the arm buttons, an armed recorder's lines | 20 of 20 in its new part |
| `gateway/checks/crash_report_check.cpp` | A copy of the program writes through a null pointer; its report and exit code | 4 of 4 on Windows and on the Linux machine |
| The other checks | Every engine and gateway check program, the 23 page checks, the layout's 253 comparisons | passed |

The panel was rendered in a headless browser, waiting and during an event (`scripts_archive/rec_trigger/
record_trigger_shots.py`), and read by eye: the two lines of an armed recorder keep their room when an event starts,
and Disarm and Stop sit together at the row's right.

**Still unchecked.** The check with sound of Section 7.8, the generator's burst source on a cable loop as the trigger,
has not been run; it needs a free engine and the user's go-ahead. The trigger's parts have not been built on Linux; of
this build only the crash report was compiled and checked there.

## References

- [R1] EBU, Tech 3306, MBWF/RF64: an extended file format for audio (2009).
  https://tech.ebu.ch/docs/tech/tech3306v1_1.pdf
- [B1] Google, Chrome for Developers, "Page Lifecycle API" (frozen and discarded states of hidden pages).
  https://developer.chrome.com/docs/web-platform/page-lifecycle-api
- [B2] MDN, "Window: setTimeout() method", section "Timeouts in inactive tabs".
  https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout
- [B3] MDN, "Window: showSaveFilePicker() method" (secure contexts only; not Baseline).
  https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker
- [B4] MDN, "Secure contexts" (`127.0.0.0/8`, `::1` and `localhost` count as secure).
  https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts
