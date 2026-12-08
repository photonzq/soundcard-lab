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
recording, so it stays the main criterion. The choice between the designs is open; Section 5 gives the suggestion.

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
