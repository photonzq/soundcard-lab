# Framework plan for the sound-card measurement program

This plan fixes the structure that the first code will follow: which process owns what, which threads run in the
native engine, how a packet travels from the driver into the ring buffer, how the shared memory is laid out, how
commands reach the engine, what happens on every kind of error, how each part is checked, and in which order the parts
are built. Where a choice is still open, the plan lists the cases and what each implies, so that the choice can be made
when the part is written. Section 14 collects these open decisions, Section 15 the parameters that are set in
software and can change at any time, and Section 16 the first build and what its tests showed.

The plan rests on four requirements: no dead time in the capture, an interface that stays responsive whatever the
processing does, a short path from the converter to the display, and a licence that may be GPLv3, which allows ASIO
later. It describes the first version, in which a native engine captures and records while all processing runs in
Python, and it keeps the formats such that processing can later move into the engine without changing the interface.

## 1. The scope of the first version

The first version has to prove the part that cannot be repaired afterwards, the gapless capture with an exact sample
index, before any measurement is built on it. Its scope is therefore narrow:

- **Windows 10 and 11, WASAPI in exclusive mode and in shared mode.** Exclusive mode delivers the converter's codes
  unchanged and is the mode for measurements. Shared mode is supported natively as well, so that the program also
  runs on a device that another program is using or whose exclusive mode is switched off; it delivers the Windows mix
  format, normally 32-bit floats, after the Windows audio engine. A USB interface is reached through its maker's
  driver or, if the maker provides none, through the USB Audio 2.0 class driver `usbaudio2.sys` that Windows ships
  since Windows 10 version 1703 [W10]. ASIO follows as a build option under the ASIO SDK's GPLv3 option [L1].
- **Any channel count and rate the interface offers**, tested first with two channels at 192 kHz.
- **Lossless recording** of the raw stream, with a record of every packet.
- **All processing in Python** in its own process: spectra and averaged spectra (Welch), lock-in, frequency response,
  and the pulse processing of the multichannel analyser (MCA).
- **One interface**, a PySide6 window or a web page; which one is open (Section 14).

Not in the first version: Linux (ALSA), ASIO, native processing apart from the averaged spectrum of the first demo
(Section 16), remote access over the LAN, and several devices at once. The playback of a stimulus enters with the
loopback probe of Section 13.

Two numbers size most of what follows. The data rate of the raw stream is

$$
R = N_\mathrm{ch}\,f_s\,b, \tag{1}
$$

with $N_\mathrm{ch}$ the number of channels, $f_s$ the sample rate and $b$ the bytes per sample. Two channels at
192 kHz, each sample in a 4-byte word, give $R = 2 \times 192\,000\ \mathrm{s^{-1}} \times 4\ \mathrm{B} = 1.536$ MB/s,
which is 5.53 GB per hour; a terabyte of disk holds
$10^{12}\ \mathrm{B} / (1.536 \times 10^{6}\ \mathrm{B/s} \times 3600\ \mathrm{s/h}) = 180.8$ hours of recording. A ring
buffer that holds the stream for a time $T_\mathrm{ring}$ needs the memory

$$
M = R\,T_\mathrm{ring}, \tag{2}
$$

so $M = 1.536\ \mathrm{MB/s} \times 10\ \mathrm{s} = 15.36$ MB for ten seconds, 3.07 MB for two and 92.16 MB for a
minute. Memory is therefore no reason to keep the ring short. The script `scripts_archive/framework_numbers.py` checks
these numbers.

## 2. Three processes and what each owns

The split into processes is what keeps the capture free of dead time: a process that draws a window or runs Python can
pause for tens or hundreds of milliseconds, and such a pause must never reach the thread that empties the driver's
buffer. Each process therefore owns one kind of work, and the engine never waits for another process. Figure 1 shows
the path of the samples, and Table 1 lists what each process owns.

![Figure 1](figures/framework_data_path.png)

*Figure 1. The path of the samples in the first version: the engine's capture thread takes each packet from the
driver and writes it, with its device position and flags, into a sample ring in shared memory; the recorder writes the
ring to disk; the processing process reads the ring and publishes its results in shared memory, where the interface
reads them. Drawing: `scripts_archive/fig_framework.py`.*

*Table 1. The processes of the first version.*

| Process | Written in | Owns | Reads | If it stops |
|---|---|---|---|---|
| Engine | C++ in a C-like style | The device, the capture, the sample ring, the recording, the control server, the state record | Commands | The measurement stops; the clients see the heartbeat stop (Section 9) |
| Processing | Python | The streaming state of every measurement and its results | The sample ring, as a reader the engine does not wait for | Results stop; capture and recording continue, and on restart the reader knows exactly how many samples it missed |
| Interface | Python (window) or a browser (page) | Nothing that the measurement needs | Results, state, events; sends commands | Nothing else stops; on restart it attaches again |

Scripts that automate a measurement are clients of the same kind as the interface: they send commands and read
results or the ring. When processing moves into the engine, the processing process disappears for the moved
algorithms and the engine writes the same results format.

## 3. The engine's threads

A thread that must meet a deadline cannot share its time with work that may block. The engine therefore gives each
kind of work its own thread, and only the capture thread has a deadline set by the hardware. Table 2 lists the threads
and the rules each follows.

*Table 2. The threads of the engine in the first version.*

| Thread | Priority | Work | May block on | Must never |
|---|---|---|---|---|
| Main | Normal | Start-up, configuration, creating the shared memory, starting and stopping the other threads, the heartbeat, refreshing the state record from the other threads' counts at each heartbeat, writing the text log from the event ring | Anything | Touch the device while the capture runs |
| Capture | MMCSS task "Pro Audio" [W8; W9] | The loop of Section 4: take a packet, check its position, write samples and a block record, apply commands between packets | Its timer, every few milliseconds in the default timer-driven mode, or the WASAPI event | Allocate memory, take a lock, write a file or the console, wait for a reader |
| Recorder | Above normal | Read the ring with its own count and write the recording files in large chunks | File writes | Hold the capture back for longer than the ring allows (Section 4) |
| Control | Normal | Serve the client connections, turn each command into a fixed-size record for the thread that applies it, send replies | Client I/O, with time-outs | Block on a client that does not read |

The playback of a stimulus adds a render thread with the same rules as the capture thread (Section 18), and native
processing later adds processing threads that read the ring like the recorder. The MMCSS call needs `avrt.h` and
`Avrt.lib` from the Windows SDK [W8]; Microsoft's own exclusive-mode example uses the task name "Pro Audio" [W9].

The capture thread's rules follow from its deadline. Memory is allocated once, when a stream is opened; the thread
reports what happens only through the event ring of Section 5, which the main thread writes into the text log; and
every count it publishes is a 64-bit atomic store with release ordering, so that another thread or process that loads
the count with acquire ordering also sees every sample written before it [C4].

## 4. The capture loop

Every guarantee of the program depends on this loop: if it misses a packet without noticing, every later reference
phase is wrong, and if it waits for anything other than the driver, it misses packets. Figure 2 shows the loop.

![Figure 2](figures/framework_capture_loop.png)

*Figure 2. The capture loop: the thread polls a long buffer every few milliseconds (the default, timer-driven) or
waits for the driver's event, takes a packet with its device position, time stamp and flags, compares the position
with its own 64-bit write count, writes samples and a block record (after zeros and a gap record if samples are
missing), publishes the count, and releases the packet. A lost device ends the loop through the error path. Drawing:
`scripts_archive/fig_framework.py`.*

**Waiting for data.** A capture stream is opened in exclusive or in shared mode, and in either mode it is
event-driven or timer-driven, so the engine supports four ways, chosen when the stream is opened (Table 3). In the
event-driven exclusive mode the buffer duration must equal the device period, and `IAudioClient::Initialize` then
allocates two buffers of that duration [W3], so the thread has about one period to respond. Outside the event-driven
exclusive mode the buffer length is not tied to the period; Microsoft gives upper limits of 2 s and 5 s for an
exclusive-mode buffer, which it states for what it calls push mode and pull mode [W3], and in shared mode the period
argument must be 0 [W3]. Whether a particular driver grants a long buffer is one of the things the device lister of
Section 13 measures.

*Table 3. The four ways of capturing; the choice is a setting of the stream (Section 15), and timer-driven waiting
is the default.*

| Mode | Samples delivered | Buffer | Time the thread may be late | Latency added |
|---|---|---|---|---|
| Exclusive, event-driven | The converter's codes, in a format the device accepts | One device period, allocated twice [W3] | About one device period, a few milliseconds | One period |
| Exclusive, timer-driven | As above | Up to the limit the driver grants [W3] | The buffer length minus the poll interval | Up to one poll interval |
| Shared, event-driven | The Windows mix format, normally 32-bit float, after the audio engine | The requested duration | The buffer length minus one period | One period |
| Shared, timer-driven | As above | The requested duration | The buffer length minus the poll interval | Up to one poll interval |

**Timer-driven waiting is the default.** The engine opens a stream timer-driven unless it is asked otherwise, in
exclusive and in shared mode alike. Three reasons decide it.

1. **The deadline.** In timer-driven mode the thread may be late by the buffer length minus the poll interval,
   $200\ \mathrm{ms} - 2\ \mathrm{ms} = 198$ ms with the buffer of the first tests and nearly 2 s with the longest
   buffer the built-in microphone granted (Section 16). In event-driven exclusive mode it has about one period, 10 ms
   by default and 2 ms at the minimum. A pause of the capture thread longer than that loses frames, and the first
   rule of the program is to lose none.
2. **The drivers seen so far.** On the built-in microphone, timer-driven capture gave exact positions and no repeated
   packets in both modes, while event-driven exclusive capture repeated packets and jittered positions (Section 16).
   In the later loopback tests, timer-driven exclusive capture now and then delivered a whole buffer of stale frames,
   which the time rule below removes (Section 18).
3. **The costs are small.** The latency added is at most one poll interval, 2 ms, far below the tens to hundreds of
   milliseconds of data that one spectrum or one lock-in value needs. The thread wakes 500 times per second at a
   2 ms poll interval, against 100 times at a 10 ms event period, and does little at each wake-up. The packets
   stay one device period long, as in the tests, because the hardware's rhythm does not change; the long buffer is
   only a reservoir.

One cost has to be handled: the time stamps of timer-driven packets carry the poll interval's jitter, so a sample
rate measured from them needs a long baseline or a fit over many packets (Section 16). Event-driven waiting stays
available for two cases: a use that needs the last milliseconds of latency, such as a lock-in inside a feedback loop
(Section 17), and a driver that refuses a long buffer in exclusive mode, which the device lister shows (step 2 of
Section 13). The rules for repeated packets and
jittering positions below apply in every mode, so a driver that misbehaves in either way is handled whichever mode
it is used in. The decision is for WASAPI; ASIO, when it comes, hands over its buffers in a scheme of its own. It is
to be checked again on the first USB audio interface.

**Taking a packet.** `IAudioCaptureClient::GetBuffer` returns the number of frames in the packet, flags, the device
position of the first frame, "expressed as the number of audio frames from the start of the stream" in a 64-bit
integer, and the performance-counter time of that frame converted to 100-ns units [W1]. Three flags can be set:
`AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY` reports that the packet does not follow on from the previous packet's device
position, `AUDCLNT_BUFFERFLAGS_SILENT` asks the program to treat the packet as silence and ignore its data, and
`AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR` marks a doubtful time stamp [W2]. A silent packet is written as zeros, with its
flag kept in the block record.

**One index for every sample.** The engine numbers every frame with a 64-bit index $n$ that runs on across stream
restarts. Within one session, which is the time from starting a stream to stopping it or losing the device, the index
of the first frame of a packet is

$$
n = p + o_s, \tag{3}
$$

with $p$ the packet's device position [W1] and $o_s$ the session's offset, set when the session's first packet arrives
so that its index equals the engine's write count $w$ at that moment. The thread compares every packet's index with
$w$; the number of frames missing before the packet is

$$
g = p + o_s - w. \tag{4}
$$

- If $g = 0$, the packet follows the previous one and is written.
- If $0 < |g| \leq g_\mathrm{tol}$, a tolerance that is a setting (Section 15) and can be 0 for a driver whose
  positions are exact, the difference is taken as jitter of the reported position: the packet is written at $w$, so
  that it follows on from the previous one, $o_s$ is re-based to $w - p$ so that the jitter does not accumulate, and
  the block record carries the flag `POSITION_CORRECTED` (Section 5).
- If $g_\mathrm{tol} < g \leq g_\mathrm{max}$, $g$ frames were lost in the driver. The thread writes $g$ zero
  frames and a block record marked as a gap, so that $w$ again equals the device's index, and then writes the
  packet. The limit
  $g_\mathrm{max}$ is a setting of at most $C - K$ frames (Section 15), since more zeros would only overwrite the whole
  ring.
- If $g > g_\mathrm{max}$, the thread records the gap's length in an event and starts a new session, as in the next
  case, instead of writing the zeros.
- If $g < -g_\mathrm{tol}$, the device position went backwards, which should not happen. The thread records a fault
  and starts a new session with a new offset $o_s$, such that the packet's index equals the current $w$; the index
  never goes back.

**Repeated packets.** A packet whose frames are bit-identical to those of the previous packet, and whose time stamp
advanced by less than half of that packet's duration, cannot hold new frames. The thread drops it, counts it, and
leaves a zero-length block record with the flag `REPEAT_DROPPED`, so that the block log still shows it. The rule and
the tolerance above both come from the first tests, in which a built-in microphone delivered such repeats and
jittering positions in exclusive event-driven mode (Section 16).

**Stale buffers.** A packet can also claim more frames than the time allows. The thread compares the advance of the
device position since the last packet written, $p - p_\mathrm{last}$, with the frames that the time stamps allow,
$f_s\,(t - t_\mathrm{last})$, where $t$ is a packet's performance-counter time in seconds. When the two differ by more
than a tolerance $\epsilon_\mathrm{tol}$, a setting (Section 15) that must exceed the jitter of the time stamps, the
packet cannot hold the frames it claims. The thread drops it, counts it, and leaves an event and a zero-length block
record with the flag `TIME_MISMATCH`. The session goes on: the thread subtracts the packet's $N$ frames from $o_s$ and
from $p_\mathrm{last}$, because the device position counted them and the clock did not. The next packet's $g$ of
Eq. (4) is then the number of frames the device really lost, and they are written as zeros with a gap record even when
$g \leq g_\mathrm{tol}$, so that the index stays on the device's clock. A packet whose time stamp the driver marks as
doubtful is not tested. The rule comes from the loopback tests, in which the built-in microphone delivered 9728 stale
frames 0.12 ms after the previous packet while its position had advanced by 576 frames. The difference was
$|576 - 48\,000\ \mathrm{s^{-1}} \times 0.12\ \mathrm{ms}| = |576 - 5.8| = 570$ frames, against
$\epsilon_\mathrm{tol} = 5\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} = 240$ frames in the tests (Section 18).

A packet whose discontinuity flag is set is recorded with the flag even when $g = 0$, because the flag may report a
glitch that the position does not show. Every count is 64-bit: a $B$-bit count of frames wraps after

$$
T_\mathrm{wrap} = \frac{2^{B}}{f_s}, \tag{5}
$$

which is $2^{32} / 192\,000\ \mathrm{s^{-1}} = 22\,370$ s, or 6.2 hours, for $B = 32$, and $3.0 \times 10^{6}$ years
for $B = 64$.

**Writing and publishing.** The thread converts the packet's samples into the ring's format (Section 6), writes them
into the slots $n \bmod C$ of a ring of $C$ frames, where $C$ is a power of two so that the modulo is a bit mask, writes
the block record, publishes the new count of block records and then the new write count, both with release ordering,
and releases the packet. A reader that loads the write count therefore also finds the block records of all samples
below it. Zeros for a long gap are written in pieces of at most $K$ frames, the largest single write, each piece
published before the next; $K$ is the stream's buffer size in frames, which `IAudioClient::GetBufferSize` reports
after the stream is initialised [W11], and it is stored in the stream header so that readers can use it (Eq. 7).

**The recorder can hold the capture back, but never make it wait.** While a recording runs, the capture thread does not
overwrite samples that the recorder has not yet written. If a packet does not fit, the thread refuses it: it releases
the packet without writing it, records the refusal, and carries on. The next packet's position then shows the missing
range as a gap, which is filled with zeros as soon as the recorder has made room. With a ring of ten seconds this
happens only if the disk stalls for that long. While no recording runs, the capture thread moves the recorder's count
along with its own, so the ring simply overwrites its oldest samples. The prototype `../../engine/src/ring.h` implements
the refusal and the gap filling.

**Commands between packets.** Commands that act on the running stream, such as starting a recording at a given index,
are applied by the capture thread between two packets, from a queue that the control thread fills (Section 7). A
recording can thus start at an exact index, including an index in the past as long as it is still in the ring: a
recording started after an event can include the seconds before it.

**Time.** Each block record keeps the packet's performance-counter time [W1]. At the start of each session the engine
also reads the UTC time with `GetSystemTimePreciseAsFileTime`, which Microsoft gives with a precision better than
1 µs [W12], together with the performance counter, so that every index can be given an absolute time. The ratio of
frames to performance-counter seconds over a long window gives the device's actual sample rate, which the state record
shows as a diagnostic.

## 5. The shared memory

Shared memory is how the processing process and the interface see the samples without copying them through a pipe,
and its layout is the contract between the C++ engine and the Python clients. It therefore has to be fixed, versioned
and checked from both sides before anything is built on it. Figure 3 shows the three kinds of mapping, and Table 4
their contents.

![Figure 3](figures/framework_shm_layout.png)

*Figure 3. The shared memory: a control mapping for the engine's lifetime, a stream mapping for each opened stream, and
a results mapping for each process that computes results. Drawing: `scripts_archive/fig_framework.py`.*

*Table 4. The regions of the three mappings. All regions start on a 64-byte boundary, and every count is a 64-bit
integer.*

| Mapping | Region | Contents | Written by |
|---|---|---|---|
| Control (engine's lifetime) | Header | 8-byte magic value, layout version, sizes and offsets of the regions, engine process ID and start time, a heartbeat count that the main thread increments at a fixed interval | Main thread |
| | State record | A sequence count (Eq. 8), the number of stream slots in use and the last error; for each of up to eight stream slots: in use or not, capture or render, the stream state, the generation and session numbers, the sharing and waiting modes, the device's identifier and name, the format, buffer and period, the counts of packets, gaps, gap frames, refused packets, discontinuities, time-stamp errors, silent packets, repeated packets, position corrections (with the largest), stale packets dropped (Section 4) and samples held at the level limit, the write count, the measured sample rate and the name of the slot's stream mapping; later the recording's state and file name and the names of registered results mappings | Main thread only, at each heartbeat, from the counts that the other threads keep |
| | Event ring | Fixed 64-byte records with the stream slot, index, time, event code and arguments: gaps, refusals, faults, stale packets, underruns of an output, samples held at the level limit, device loss and return, sessions, recording start and stop, marks, commands applied | Any engine thread; each record carries its own sequence number |
| Stream (one per opened stream) | Stream header | Generation number, channels, sample format, rate, ring capacity $C$, largest write $K$, block-ring capacity | Main thread, when the stream is opened |
| | Block records | One 32-byte record per packet (Table 5), with its own 64-bit count | Capture thread, or the render thread for an output |
| | Sample ring | $C$ interleaved frames; the write count and the recorder's count, each on its own 64-byte line | Capture thread, or the render thread for an output; the recorder's count by the recorder |
| Results (one per producer) | Header | Magic value, version, a directory of slots with name, kind and size | The producing process |
| | Result slots | One slot per result stream: a sequence count, the index range of the data it was computed from, and the values | The producing process |

**A mapping for each opened stream.** Channels, format and rate are fixed for the lifetime of an opened stream, and the
ring's frame size depends on them. Giving each opened stream its own mapping keeps that layout constant: when a stream
is opened with a new format, the engine creates a new stream mapping with a new generation number and writes its name
into the state record, and clients that see the generation change detach from the old mapping and attach to the new
one. On Windows a mapping disappears only when the last handle to it is closed [P2], so a client that still holds the
old mapping cannot be hurt by the change.

**Block records.** Table 5 gives the record that accompanies every packet, and Table 6 its flags. At one record per
10 ms packet the records add $32\ \mathrm{B} \times 100\ \mathrm{s^{-1}} = 3.2$ kB/s, which is 0.21 % of the
1.536 MB/s of Eq. (1). The block ring must hold the records of every packet that the sample ring holds:

$$
N_b \geq \frac{T_\mathrm{ring}}{T_\mathrm{pkt,min}}, \tag{6}
$$

with $N_b$ the number of records and $T_\mathrm{pkt,min}$ the shortest packet duration. For a ring of 10 s and packets
as short as 1 ms, $N_b \geq 10\ \mathrm{s} / 1\ \mathrm{ms} = 10\,000$, and the next power of two, $2^{14} = 16\,384$
records, takes $16\,384 \times 32\ \mathrm{B} = 512$ KiB.

*Table 5. The block record, 32 bytes, little-endian, the same in shared memory and in the recording's block log.*

| Offset | Field | Type | Content |
|---|---|---|---|
| 0 | `first_index` | 64-bit unsigned | Engine index $n$ of the packet's first frame (Eq. 3) |
| 8 | `device_position` | 64-bit unsigned | The device position $p$ returned with the packet [W1] |
| 16 | `qpc_100ns` | 64-bit unsigned | The packet's performance-counter time in 100-ns units [W1] |
| 24 | `frames` | 32-bit unsigned | Number of frames written for this record |
| 28 | `flags` | 32-bit unsigned | Bits of Table 6 |

*Table 6. The flags of a block record.*

| Bit | Name | Set by | Meaning |
|---|---|---|---|
| 0 | `DISCONTINUITY` | Driver | The packet carried `AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY` [W2] |
| 1 | `SILENT` | Driver | The packet carried `AUDCLNT_BUFFERFLAGS_SILENT` and was written as zeros [W2] |
| 2 | `TIMESTAMP_ERROR` | Driver | The packet carried `AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR` [W2] |
| 3 | `GAP` | Engine | The record covers zeros written for missing frames (Eq. 4) |
| 4 | `AFTER_REFUSAL` | Engine | The gap was caused by a packet the engine refused because the recorder was behind |
| 5 | `SESSION_START` | Engine | First record of a session; phase-sensitive readers start again here |
| 6 | `POSITION_CORRECTED` | Engine | The device position was off by no more than $g_\mathrm{tol}$ and was taken as jitter; the packet follows on |
| 7 | `REPEAT_DROPPED` | Engine | A repeat of the previous packet was dropped; the record covers no frames |
| 8 | `TIME_MISMATCH` | Engine | A packet whose position advance the time stamps cannot support was dropped as stale (Section 4); the record covers no frames, and the frames the device lost follow as a gap |

**Counts across processes.** The counts are `std::atomic<uint64_t>` objects placed in the mapping. The engine checks at
compile time that `std::atomic<uint64_t>::is_always_lock_free` holds [C2]. The C++ standard recommends that lock-free
atomic operations also be address-free, so that they work through memory mapped at two addresses or shared between two
processes, and names exactly this use in a note [C1]. Because this is a recommendation rather than a guarantee, a
two-process check (Section 12) tests it on the compilers used.

**Readers the engine does not wait for.** The processing process, and any other client of the ring, reads without the
engine knowing about it. A reader that wants the frames from $s$ onwards loads the write count $w_1$, copies the frames
from $s$ to $w_1$, and loads the write count again as $w_2$. During the copy the writer may have overwritten the oldest
frames: a frame of index $m$ is overwritten when the writer reaches $m + C$, and the writer may already be writing up
to $K$ frames beyond the count it has published. The copied frames are therefore valid from

$$
n_\mathrm{min} = \max(s,\ w_2 + K - C) \tag{7}
$$

up to $w_1$, and any frames from $s$ to $n_\mathrm{min}$ are counted as missed. With $C = 2^{21} = 2\,097\,152$ frames
(10.9 s at 192 kHz, 16.8 MB for two channels) and $K = 1920$ frames (a 10 ms buffer), a reader may fall about
$(2\,097\,152 - 1920)/192\,000\ \mathrm{s^{-1}} = 10.9$ s behind before it loses anything, and because every count is
absolute it then knows exactly how many frames it lost.

**Records that change as a whole.** The state record and each result slot change in several fields at once, so a
reader must not mix fields from two updates. Both use a sequence count, as in a seqlock: the writer increments the
count to an odd value, writes the fields, and increments it to the next even value with release ordering. A reader
loads the count $q_1$, copies the record, and loads the count again as $q_2$; the copy is consistent when

$$
q_1 = q_2 \quad \text{and} \quad q_1 \text{ is even}, \tag{8}
$$

and otherwise the reader copies again. The writer never waits, and a reader repeats a copy only in the rare case that
it overlaps an update. The scheme allows only one writer per record, which is why the main thread alone writes the
state record: the capture thread and the recorder keep their counts as atomics inside the engine, and the main thread
copies them into the state record at each heartbeat. The state record is therefore up to one heartbeat old, which is
enough for a display; exact indices come from the block records and the event ring.

**Events from several threads.** The event ring has several writers, the capture thread among them, so a writer
reserves its slot with one atomic fetch-and-add on the ring's event count, writes the record, and then stores the
record's own sequence number, its event count plus one, with release ordering. A reader accepts a record only when its
sequence number matches the slot it expects. No writer ever waits for another.

**Naming.** Each engine run creates its control mapping under a fresh name that includes its process ID and start
time, and gives that name to every client in the reply to its first command (Section 7). A restarted engine therefore
never meets a mapping that an old client still holds open.

**The Python side.** Two standard-library routes open a named mapping on Windows. The class
`multiprocessing.shared_memory.SharedMemory` with `create=False` attaches to an existing block by name [P2] and exists
on Linux as well. The `mmap` module accepts a `tagname` on Windows, but it opens the mapping of that name if one exists
and otherwise creates a new one [P1], so a wrong name silently gives an empty region. The client therefore uses
`SharedMemory` with `create=False`, and in either case checks the magic value and layout version in the header before
it reads anything else; whether `SharedMemory` accepts the engine's names unchanged is checked in step 5 of
Section 13. NumPy arrays view the regions without copying. The 64-bit counts are loaded and stored through a small
helper library built with the engine and loaded with `ctypes`, whose two functions perform the acquire load and the
release store; this costs one function call per count, nothing per sample, and gives the same ordering on any
processor.

**One layout, checked from both sides.** The layout is written once as C structures with fixed-width fields and
explicit padding in `shm_layout.h`, with `static_assert` checks of every size and offset, and once as NumPy structured
types in the Python package. The engine can print its sizes and offsets, and a check compares them with the Python
types (Section 12).

## 6. Sample format and recording

The sample format decides what the recording contains and what every reader receives, and the recording format
decides how the data are used later, in a replay, in Python or in an audio editor. Both are open decisions; this
section gives the cases.

**The format in the ring.** In exclusive mode the stream must use a format that the device itself accepts, which the
device lister finds with `IAudioClient::IsFormatSupported` [W5]. If the device delivers integer codes, the ring can
hold them in one of two ways (Table 7); codes in 3-byte words are unpacked into 4-byte words in either case, and a
device that delivers 32-bit floats needs no conversion at all. Converting codes of up to 24 bits to 32-bit floating
point loses nothing, because a 32-bit float carries a 24-bit significand (`std::numeric_limits<float>::digits` is
`FLT_MANT_DIG` [C3], 24 for IEEE single precision), so every integer up to $2^{24}$ in magnitude is exact; the script
`scripts_archive/framework_numbers.py` converts all $2^{24}$ codes from $-2^{23}$ to $2^{23} - 1$ to float and back and
finds none changed. Codes of more than 24 bits lose their lowest bits in a float: near full scale the spacing of
floats is $2^{-24}$ of full scale, so the rounding error is at most $2^{-25}$ of full scale, or
$20 \log_{10} 2^{-25} = -150.5$ dB.

*Table 7. The two cases for the sample format in the ring and the recording; both use 4 bytes per sample, so Eq. (1)
holds for either.*

| Case | Conversion | Recording | Readers | Consequence |
|---|---|---|---|---|
| 32-bit float, scaled to $\pm 1$ | In the capture thread | Exact for codes of up to 24 bits | Use the samples directly | One format for every device; the original codes are recovered by scaling back |
| 32-bit integer, as delivered | None | Bit for bit what the driver delivered | Convert when they read | No conversion in the capture thread; every reader must know the scaling and the valid bits |

**The recording.** The recorder writes the ring to disk in large chunks from its own thread. Two formats are
considered, three plain files (Figure 4) and a single RF64 file (Figure 5), and Table 8 compares them. Both hold the
same samples and the same block records; they differ only in how these are packaged.

![Figure 4](figures/framework_recording_raw.png)

*Figure 4. Recording as three plain files: the raw interleaved samples, the block log with one record per packet, and a
sidecar file with the device, rate, format, first index and times, to which the events of the recording's time span
are added when it stops. Drawing: `scripts_archive/fig_framework.py`.*

![Figure 5](figures/framework_recording_rf64.png)

*Figure 5. Recording as one RF64 file, the extension of the WAV format with 64-bit sizes, carrying the samples and the
block log as a chunk of its own. Drawing: `scripts_archive/fig_framework.py`.*

A plain WAV file cannot hold a long recording, because its sizes are 32-bit numbers, which can address at most
$2^{32} = 4\,294\,967\,296$ bytes [F1]. At the rate of Eq. (1) that limit is reached after

$$
T_\mathrm{WAV} = \frac{2^{32}\ \mathrm{B}}{R} = \frac{4\,294\,967\,296\ \mathrm{B}}{1.536 \times 10^{6}\ \mathrm{B/s}} = 2796\ \mathrm{s}, \tag{9}
$$

or 46.6 minutes. The RF64 format of EBU Tech 3306 removes the limit with 64-bit sizes [F1].

*Table 8. The cases for the recording format.*

| Case | Files | Length | After a crash | Reading |
|---|---|---|---|---|
| Three plain files (Figure 4) | Raw samples, block log, JSON sidecar | Any | All data written so far are usable; the sidecar is written at the start and completed at the end | NumPy maps the sample file directly (`numpy.memmap`); audio editors need a raw import with the format typed in |
| One RF64 file (Figure 5) | One | Any, with 64-bit sizes [F1] | The sizes in the header are written when the recording stops, so a crash leaves a file whose sizes must be repaired | Audio software that reads RF64 opens it; the block log is a chunk that such software skips |
| Plain files, converted on request | Three while recording, one RF64 after | Any | As the first case | Both kinds of reading, at the cost of a conversion step |

A recording can be split into files of fixed length in either case, which bounds the loss from a damaged file and the
size of each file; the length of the pieces is a setting (Section 15).

## 7. Commands and state

The engine must accept commands from the interface and from scripts without ever blocking its capture, and every
client must see the same state. Commands therefore travel through a connection and a queue, while the state comes back
through the shared memory, as Figure 6 shows.

![Figure 6](figures/framework_control_path.png)

*Figure 6. The control path: a client sends a command over its connection to the control server, which turns it into a
fixed-size record in a queue; the engine thread that owns the affected part applies it between two blocks, and the
result appears in the state record and the event ring, which every client reads. Drawing:
`scripts_archive/fig_framework.py`.*

Each client has its own connection. Every command carries an identifier, and the reply repeats it with a status code
and, where needed, data. Commands that change the device or the format are accepted only while the stream is stopped;
commands that act on a running stream are applied between packets by the capture thread, or by the recorder, as
Section 4 describes. The control server never blocks on a client: it writes replies without waiting, and a client that
stops reading is disconnected. Table 9 lists the commands of the first version.

*Table 9. The commands of the first version.*

| Command | Arguments | Accepted when | Effect |
|---|---|---|---|
| `hello` | Protocol version | Always | Reply: engine version, name and size of the control mapping, current state |
| `list_devices` | None | Always | Reply: capture and render endpoints with identifier, name and state |
| `query_device` | Endpoint identifier | Stream stopped | Reply: formats accepted in exclusive mode [W5], default and minimum device periods [W4] |
| `open` | Endpoint, rate, channels, sample word, waiting mode, period or buffer length | No stream open | Initialises the stream, creates its stream mapping and a new generation |
| `start`, `stop` | None | Stream open | Starts or stops the stream; a start begins a session |
| `record_start` | Path, format, first index or "next packet" | Stream running | The recording begins at that index if it is still in the ring |
| `record_stop` | Last index or "now" | Recording | The recording ends at that index and its files are closed |
| `mark` | Short text | Stream running | An event record at the current index, which a running recording also keeps with its other events |
| `register_results` | Name of a results mapping | Always | Adds the name to the state record, so that the interface finds the results of a processing process |
| `close` | None | Stream stopped | Releases the device |
| `shutdown` | None | Always | Stops everything and ends the engine |
| `debug_stall` | Milliseconds | Debug builds, stream running | The capture thread sleeps once, to test the gap path |

The transport and the message format were decided for the first front end: commands travel through a command ring in
the shared memory, as fixed binary records of 256 bytes, instead of through a connection. The engine already polls the
shared memory, every client already maps it, and a named mapping in the `Local\` namespace is visible only to
processes in the same Windows session, so no connection, server thread or parser is needed. A client registers in a
client table with a heartbeat; the engine executes each record in turn, writes the result into the same record and
switches off the tones of a client whose heartbeat stops. The records, the protocol and the command codes are
specified in `notes/framework/interfaces.md` (Sections 3 to 5); the commands built so far are `ping`, `tone_set`,
`tone_off` and `shutdown`, and the commands of Table 9 join the ring as their parts are built. Figure 6 and the
paragraph before Table 9 describe the first plan with a control server, and Table 10 keeps the cases that were
weighed. Either way the engine accepts only clients on its own computer; access over the LAN is a separate gateway
later, with its own token. A Windows named pipe, had it been chosen, accepts remote clients by default and rejects
them only when created with `PIPE_REJECT_REMOTE_CLIENTS` [W13].

*Table 10. The cases for the control connection.*

| Choice | Case | Consequence |
|---|---|---|
| Transport | Windows named pipe, created with `PIPE_REJECT_REMOTE_CLIENTS` [W13] | Windows only; on Linux it is replaced by a Unix-domain socket, so two code paths |
| | TCP bound to 127.0.0.1 | The same code on Windows and Linux and for a later LAN gateway; any local process can connect, so the `hello` exchange should carry a token |
| Message format | Fixed binary records | Matches the C-like engine and needs no parser; every client needs the record definitions |
| | One JSON object per line | Readable, easy from scripts and a web gateway; the engine needs a small JSON parser |

## 8. The ways a client notices new data

The processing process must notice new samples quickly, but the mechanism must not make the engine depend on its
clients. Table 11 gives the three cases; each changes only the client and a small part of the engine, so it can be
replaced later.

*Table 11. The cases for noticing new data.*

| Case | How | Engine's part | Latency added | Consequence |
|---|---|---|---|---|
| Polling | The client loads the write count at its own interval | None | Up to one poll interval | Simplest; the client wakes up even when nothing arrived |
| Event object | The engine signals a named event after each packet | One call per packet; one event per client, since one auto-reset event wakes only one waiter | Scheduling only | Windows only; Linux needs another mechanism |
| Notification message | The engine sends the new count over the client's connection | Writes without waiting, merges notifications for a slow client | Scheduling plus the message | Works with either transport, and over a gateway |

A single result already needs a stretch of data: a spectrum with a resolution $\Delta f$ needs $1/\Delta f$ of
samples, 100 ms for $\Delta f = 10$ Hz. Polling every few milliseconds therefore adds little to the latency, and the
other two cases remain for clients that need less.

## 9. Errors and recovery

A measurement program that runs for hours meets every rare error eventually, and the important property is that each
error leaves a record at the right index and that the rest of the program carries on. Table 12 lists the errors and the
engine's response.

*Table 12. Errors and the engine's response.*

| Error | Detected by | Engine's response | What readers see |
|---|---|---|---|
| Frames lost in the driver | Eq. (4) gives $0 < g \leq g_\mathrm{max}$ | Zeros, gap record, event | Gap flag over the exact range; lock-in outputs invalid until their filters have settled again |
| A gap longer than the limit | Eq. (4) gives $g > g_\mathrm{max}$ | Event with the gap's length, new session | `SESSION_START`; the event says how long the gap was |
| Discontinuity or time-stamp flag | Packet flags [W2] | Flag kept in the block record, counted | The flag on that packet |
| Device position going back | Eq. (4) gives $g < 0$ | Fault event, new session at the current write count | `SESSION_START`; phase-sensitive readers start again |
| Recorder behind (disk stall) | Packet does not fit | Packet refused, event; gap filled when room is made | Gap with `AFTER_REFUSAL` in the ring and the recording |
| Device lost | `AUDCLNT_E_DEVICE_INVALIDATED` from a WASAPI call | Loop ends; interfaces released; the same endpoint reopened when it returns [W6; W7] | State "device lost"; after the return a new session |
| Disk full or write error | The recorder's file write | Recording stopped, error in the state record | Capture and readers continue |
| Client disconnected | Its connection | Connection closed | Nothing |
| Engine stopped or crashed | The heartbeat in the header stops | None | Clients report the engine as gone and reattach when a new engine runs |
| Jittering device position | Eq. (4) gives $0 < \lvert g \rvert \leq g_\mathrm{tol}$ | Packet written at $w$, offset re-based, counted | `POSITION_CORRECTED`; the data are continuous |
| Repeated packet | Same frames as the previous packet, time stamp less than half a packet later | Packet dropped, counted, zero-length record | `REPEAT_DROPPED`; no frames |
| Stale buffer | Position advance and time stamps differ by more than $\epsilon_\mathrm{tol}$ (Section 4) | Packet dropped, counted, zero-length record and event; its frames taken out of the session offset; the frames lost then written as zeros | `TIME_MISMATCH`, then a gap record over the frames lost |
| Output ran dry (late render thread) | The play position passes the frames written | The generator skips the frames missed (Section 18); gap record and underrun event in the output ring | `GAP` in the output ring's block records; $\Delta$ to be measured again (Section 18) |
| Stale first packet after a start | The second packet steps back by more than $g_\mathrm{tol}$ | New session at the second packet | `SESSION_START` at the second packet |

Microsoft documents `AUDCLNT_E_DEVICE_INVALIDATED` as the error that WASAPI methods return when the endpoint device
has been unplugged, reconfigured, disabled or removed, and states that an application can often recover by releasing
its interfaces and activating them again [W6]; an engine bound to a specific endpoint learns of its return from the
device notifications of `IMMNotificationClient`, whose `OnDeviceStateChanged` reports a change of state [W7].
Whether a recording continues in the same files across such a return, with a session record, or starts new files is
open (Section 14). The same path will be tested with a change of format in the Windows sound settings and with sleep
and resume, which may also invalidate the stream.

## 10. The Python side

The Python code does all processing in the first version and remains the reference when algorithms move into the
engine, so it must be organised such that the same code runs on live data and on recordings. Table 13 lists the
modules of the client package.

*Table 13. The modules of the Python client package; the package name is open.*

| Module | Content |
|---|---|
| `layout` | NumPy structured types for every shared structure, mirroring `shm_layout.h` |
| `shm` | Attaching to the mappings by name, checking magic and version, NumPy views, the helper library for 64-bit counts |
| `connection` | The control connection and the commands of Table 9 |
| `ring_reader` | The reader of Eq. (7), returning samples, their first index, the block records of the range and the missed count |
| `results` | Writing and reading result slots with the sequence count of Eq. (8) |
| `recording` | Opening a recording (sample file, block log, sidecar; or RF64) |
| `replay` | Feeding a recording to the processors exactly like live data, as fast as the processors run |
| `processing.spectra`, `.lockin`, `.response`, `.mca` | The measurements, each a state structure and a function that takes the state, a block of samples, its first index and its block records |

The first version of the package is `frontend/scm_client`, written for the first front end: `layout` and `shm` as in
Table 13, with `atomics` for the helper library; `engine`, which finds the engine through the directory mapping,
reads the state record and the events, registers the client and sends commands through the command ring, in place of
`connection`; `reader`, the reader of Eq. (7) with the block records, in place of `ring_reader`; and `processing`,
the scope and the averaged spectrum that the page shows. `frontend/checks/layout_check.py` is the layout check of
step 5.

Every processor carries its state between blocks, takes its reference phase from the sample index through the 64-bit
oscillator, $A(n) = n\,D \bmod 2^{64}$ with $D = \mathrm{round}(f_r\,2^{64}/f_s)$ for a reference frequency $f_r$,
which unsigned 64-bit arithmetic gives directly, and starts again at a gap or a session start. A check compares the
NumPy computation of $A(n)$ with Python's exact integers. The processing process keeps a small heap and calls
`gc.freeze()` after start-up, so that the garbage collector has little to scan.

## 11. The code layout and the coding rules

The engine is written as C++ close to C, so the layout of the code and a few rules matter more than a class design.
Table 14 lists the files, those that exist and those planned.

*Table 14. The files of the engine.*

| File | Status | Content |
|---|---|---|
| `src/sample.h`, `.cpp` | Exists | The ring's sample type `sample_t` (32-bit float until the decision of Table 7) and the conversions from the device formats |
| `src/ring.h` | Exists | Sample ring on caller-supplied memory, with 64-bit counts, hold and refusal, gap filling and the lossy copy of Eq. (7) |
| `src/block_log.h` | Exists | Block records and flags (Tables 5 and 6), their ring, the lossy copy, and the split of a range into continuous pieces of data |
| `src/events.h` | Exists | The event ring with several writers |
| `src/seqlock.h` | Exists | The sequence-count update and read of Eq. (8) |
| `src/shm_layout.h` | Exists | The shared structures of Table 4, placed and checked in a block of memory |
| `src/shm_win.cpp`, `.h` | Exists | Creating and opening named mappings on Windows |
| `src/ingest.cpp`, `.h` | Exists | Everything done with a packet: Eqs. (3) and (4), tolerance, repeats, stale buffers, gaps, refusal, sessions, block records |
| `src/test_source.cpp`, `.h` | Exists | Synthetic packets with tones, noise, jittering positions and injected gaps, flags, steps back, repeats and stale buffers with lost frames |
| `src/fft.cpp`, `.h` | Exists | Real FFT behind a C-style plan-and-execute interface, implemented with pocketfft |
| `src/spectrum.cpp`, `.h` | Exists | Streaming averaged spectrum (Welch) with the conventions of `scipy.signal.welch` |
| `src/stream_reader.h` | Exists | The reader of a stream mapping that the writer does not wait for: new frames, missed frames and continuous pieces |
| `src/engine_host.cpp`, `.h` | Exists | The control mapping with up to eight stream slots, a stream mapping per slot, the set-up of a capture ingest or a render output in a slot, heartbeat and state record |
| `src/wasapi_devices.cpp`, `.h` | Exists | Endpoints, mix format, device periods, formats accepted in exclusive mode |
| `src/wasapi_stream.cpp`, `.h` | Exists | Opening a capture or render stream in exclusive or shared mode, event- or timer-driven; the capture loop, and the render loop with the detection of a late render thread (Section 18) |
| `src/nco.h` | Exists | 64-bit integer oscillator and the interpolated cosine table |
| `src/generator.cpp`, `.h` | Exists | Output signals as functions of the output index: tones by direct digital synthesis, stepped sine and noise, with ramps; the kinds still to come are reserved (Section 18) |
| `src/output.cpp`, `.h` | Exists | The output side of a stream: frames from the generator, the level limit, the output ring and its block records, and the skip after a late render thread |
| `src/demod.cpp`, `.h` | Exists | Demodulation of a stretch of input against an exact reference phase, with a Hann window |
| `src/xcorr.cpp`, `.h` | Exists | The delay between two signals by FFT cross-correlation, with a parabola through the peak for the fraction of a frame |
| `src/xspectrum.cpp`, `.h` | Exists | Cross-spectra of a stimulus and a response: $H_1$, $H_2$ and coherence (Section 19) |
| `src/trigger.cpp`, `.h` | Exists | The oscilloscope's trigger types and modes on the 64-bit index (Section 19) |
| `src/fra.cpp`, `.h` | Exists | Swept-sine deconvolution, windowed responses and stepped-sine points (Section 19) |
| `src/results_layout.h` | Exists | The results mapping in which the engine publishes traces and spectra (Section 19) |
| `src/live.cpp`, `.h` | Exists | Live processing of a capture stream into the results mapping (Section 19) |
| `src/gen_commands.cpp`, `.h` | Exists | Changes of the generator while the output plays, applied by the render thread at the first index of each block |
| `src/command_ring.h` | Exists | The command mapping: a table of clients and a ring of fixed command records |
| `src/engine_dir.cpp`, `.h` | Exists | The directory mapping with a fixed name, through which clients find the engine's current mappings |
| `src/shm_access.cpp` | Exists | The helper library for Python: atomic loads, stores, fetch-and-add and compare-and-swap on shared memory |
| `src/recorder.cpp`, `.h` | Planned | The recorder thread and the recording formats |
| `src/control.cpp`, `.h` | Planned | The control server and the command queue |
| `apps/engine_main.cpp` | Exists | The engine executable: start-up, one capture and one render stream, the command mapping |
| `tools/device_lister.cpp` | Exists | The device lister of step 2 (Section 13) |
| `tools/layout_dump.cpp` | Exists | Sizes and offsets of the shared structures, for clients in other languages |
| `apps/fft_demo.cpp` | Exists | The acquire-and-FFT console demo (Section 16) |
| `apps/loopback_probe.cpp` | Exists | The loopback probe: stimulus programme, offset by cross-correlation, response per step (Section 18) |
| `checks/core_checks.cpp` | Exists | The check runner of the portable core (Table 15) |
| `checks/command_checks.cpp` | Exists | The check runner of the command path |
| `checks/dsp_checks.cpp` | Exists | The check runner of signal generation and processing (Section 19) |
| `checks/welch_reference_check.py` | Exists | The demo's spectrum against `scipy.signal.welch` on the same frames |
| `third_party/pocketfft/` | Exists | pocketfft's header and licence, at a fixed upstream commit |

The rules:

1. Plain structures and free functions that take a pointer to the structure first; no inheritance, no virtual
   functions, no templates of our own.
2. From the standard library only what removes real work: `std::vector` for memory allocated at start-up,
   `std::atomic` for counts, `std::thread` for threads, and strings outside the capture path.
3. No exceptions: functions return an error code, and every `HRESULT` is checked by one macro that records an event and
   returns.
4. No allocation, no lock and no file or console output in the capture and render threads after a stream is opened.
5. Shared structures use fixed-width types only, with explicit padding and size checks.
6. The Windows-specific parts stay in the files named `wasapi_*` and `shm_win*`, so that Linux later replaces those
   files and not the rest.

Each engine thread that calls WASAPI initialises COM for itself. The FFT is pocketfft, a C++11 library under the
3-clause BSD licence [L2], kept at a fixed upstream commit behind the interface of `src/fft.h`, so that FFTW or
another library can replace it later without changes elsewhere. The NumPy installed here (2.3.5) computes `numpy.fft`
with pocketfft as well (its module `numpy.fft._pocketfft_umath`), which makes the comparison with a Python reference
direct.

## 12. Checks

Each guarantee of Sections 4 and 5 needs a check that would fail if the guarantee broke, and most of them can run
without an audio interface thanks to the test source. Table 15 lists the checks, in the plain style of the existing
check runner: each prints its value, reference, error and tolerance.

*Table 15. The checks.*

| Check | What it shows | Runs |
|---|---|---|
| Core checks (exist) | Layout sizes; ring wrap-around, hold and counts above $2^{32}$; every ingest path (gaps, steps back, long gaps, refusal, silent packets, jitter, repeats, stale buffers); the lossy reader of Eq. (7) against a writer that never waits; the event ring with four writers; the sequence count; FFT against a direct DFT; spectrum scaling; an end-to-end run of the test source through the reader and the spectrum; the generator, the level limit, the skip after an underrun and a software loopback with both references; oscillator and table | Debug and AddressSanitizer builds [T1]; ThreadSanitizer build in WSL2 [T2; T3] |
| DSP checks (exist) | The generator's sources against their formulas and spectra, the spectrum's averages, cross-spectra, the trigger and the scope modes, swept-sine and stepped-sine responses (Section 19) | Debug build, no audio device |
| Spectrum against SciPy (exists) | The demo's averaged spectrum equals `scipy.signal.welch` on the frames it analysed | After any change of `spectrum.cpp` or `fft.cpp`, on test-source and device runs |
| Layout check | C++ sizes and offsets equal the Python types | After every change of `shm_layout.h` |
| Two processes on the test source | Every sample read in Python has the value of its index; every injected gap, flag and restart is found at its index, and nothing else | Faster than real time, for hours of data |
| Slow reader | A Python reader stalled on purpose for longer than the ring reports the exact missed count from Eq. (7), while the recording stays complete | Test source and device |
| Gapless capture with the interface | Block records contiguous and no flags over a run of several hours | Real interface |
| Stalled capture | A `debug_stall` longer than the device buffer produces a gap record of the measured length, in the ring and the recording | Real interface |
| Stalled recorder | A recorder held back on purpose produces refusals and filled gaps, and the capture continues | Test source and device |
| Device lost and back | Unplugging and replugging, a format change in the sound settings, sleep and resume: each leaves the expected events and a new session | Real interface |
| Loopback | The offset from output to input and the delay between the input channels stay the same over repeated runs and restarts | Real interface with a cable |
| Replay equivalence | A recording processed live and replayed gives the same results; later, the native port gives the Python result within a stated tolerance | Recordings |

ThreadSanitizer is supported on Android, Darwin, FreeBSD, Linux and NetBSD [T2], not on Windows, so the threaded checks
also run under WSL2 [T3]; on Windows the MSVC AddressSanitizer covers memory errors [T1].

## 13. The order of work

The order puts the parts that everything else depends on first, and each step ends with a check that can fail.
Figure 7 shows the order, and Table 16 says when each step is done.

![Figure 7](figures/framework_milestones.png)

*Figure 7. The order of work: build and core checks, device lister, capture probe with the acquire-and-FFT demo,
loopback probe and, as an option,
an ASIO host probe; from the capture probe the Python reader of the shared memory together with the control
connection, the measurements and the MCA in Python, then the interface and, last, native code for the settled
algorithms. Drawing:
`scripts_archive/fig_framework.py`.*

*Table 16. The milestones and when each is done.*

| Step | Content | Done when |
|---|---|---|
| 1. Build | Toolchain installed; core checks built in the debug and AddressSanitizer presets | All core checks pass in both |
| 2. Device lister | Every capture and render endpoint with identifier and name, the formats accepted in exclusive mode [W5], default and minimum periods [W4], and the longest buffer each waiting mode is granted [W3] | It describes the interfaces at hand and shows whether each grants the long buffer of the default timer-driven mode (Section 4) |
| 3. Capture probe | Control and stream mappings, the capture thread, the test source, the event ring and the acquire-and-FFT demo (done, Section 16); then the recorder and the text log, run from the command line | With the test source, a reader inside the engine finds every sample equal to its index and every injected fault where it was injected; the gapless run, the stalled-capture and the stalled-recorder checks pass |
| 4. Loopback probe | The output of Section 18: the render thread with the generator, level limit, ramps and output ring; the detection of a late render thread; a stimulus recorded on both inputs through a cable | The loopback check passes; the offset $\Delta$ of Eq. (14) is constant over hours and written into the sidecar of every recording; a render thread held back on purpose is detected at the right output index |
| 4a. ASIO host probe (optional) | The same logging through ASIO, built with the ASIO option | The gapless run passes through ASIO |
| 5. Shared-memory reader and control | The engine's control server; the Python package's `layout`, `shm`, `connection` and `ring_reader` | Layout check, two-process check and slow-reader check pass; every command of Table 9 works from Python |
| 6. Measurements in Python | Spectra, averaged spectra, lock-in and frequency response; results mappings | Replay equivalence holds; results appear in shared memory |
| 7. MCA in Python | Pulse shaping and histograms | Replay equivalence holds on recorded pulses |
| 8. Interface | The window or the web page | Requires the decision of Section 14 |
| 9. Native code | Settled algorithms ported into the engine | Each port matches its Python reference on recordings |

## 14. Decisions still open

These choices change the code that is written, but none of them changes the structure above. Table 17 lists each with
its cases and the step before which it is needed.

*Table 17. The open decisions.*

| Decision | Cases | Needed before |
|---|---|---|
| Sample format in the ring and the recording | 32-bit float or 32-bit integer (Table 7); the code uses float through one typedef until this is decided | The recorder of step 3 |
| Recording format | Three plain files, one RF64 file, or plain files converted on request (Table 8) | Step 3 |
| Recording across a new session (a device's return, a long gap or a fault) | Continue the same files with a session record, or start new files | Step 3 |
| Control transport | Decided: a command ring in the shared memory (Section 7), instead of a named pipe or TCP (Table 10) | Step 5 |
| Message format | Decided: fixed binary records of 256 bytes (Section 7) | Step 5 |
| Noticing new data | Polling, event objects or notification messages (Table 11) | Step 5 |
| Configuration | Command-line arguments only, or a configuration file as well | Step 3 |
| Starting the engine | By hand, or started by the interface as a child process | Step 8 |
| Interface | Decided: one web page, served with the traces by a Python gateway on the engine's computer (`frontend/`, and `notes/framework/interfaces.md`, Sections 8 and 9), instead of a PySide6 window | Step 8 |
| Names | Python package, engine executable, prefix of mapping and connection names | Step 3 |

## 15. Parameters set in software

These values are settings of the engine or the clients. They can change at any time, so the plan states their cases
and leaves the values to the time of building and testing (Table 18).

*Table 18. Parameters, their cases and their consequences.*

| Parameter | Cases | Consequence |
|---|---|---|
| Ring length $T_\mathrm{ring}$ | 2 s, 10 s, 60 s | 3.07, 15.36 or 92.16 MB at 1.536 MB/s (Eq. 2); how long the recorder and the readers may stall, and how far back a recording can start |
| Waiting mode | Timer-driven, the default (Section 4), or event-driven (Table 3) | Timer-driven: the buffer length minus the poll interval of slack, 198 ms at 200 ms and 2 ms, and up to one poll interval of latency; event-driven: about one period of slack and one period of latency |
| Buffer length (timer-driven) | 200 ms, 1 s, 2 s (the most the built-in microphone grants) | How long the capture thread may stall without losing frames; the latency does not grow with it, since packets are read as they arrive |
| Poll interval (timer-driven mode) | 1, 2 or 5 ms | Latency added, against wake-ups per second |
| Position tolerance $g_\mathrm{tol}$ | 0, 1 ms, 2 ms of frames | 0 demands exact positions and cuts a jittering stream into gaps and sessions (Section 16); 1 ms (48 frames at 48 kHz) covers the jitter of up to 38 frames seen on the built-in microphone; a real loss shorter than the tolerance would go unnoticed, while losses in the driver come as whole packets of at least one period |
| Dropping repeated packets | On, off | On removes bit-identical repeats whose time stamps show they hold no new frames; off keeps every packet as the driver delivered it, for diagnosis |
| Time tolerance $\epsilon_\mathrm{tol}$ for stale packets | Off, 5 ms, 20 ms | Off lets a stale buffer into the ring as 9728 frames of old sound and moves every later index (Section 18); the tolerance must exceed the spread of the time stamps, about 130 frames (2.7 ms) from lowest to highest in timer-driven mode on the built-in microphone (Section 18), or real packets are dropped; 5 ms caught every stale buffer seen; 20 ms still catches a whole stale buffer but misses a stale packet shorter than 20 ms |
| Longest gap filled with zeros $g_\mathrm{max}$ | $C - K$, or a few seconds of frames | Up to it the index stays equal to the device's, with zeros in the ring and the recording; beyond it a new session starts (Section 4) |
| Block-ring size $N_b$ | From Eq. (6) | 512 KiB for 10 s at packets of 1 ms |
| Recorder chunk | 0.1 s or 1 s of data | 154 kB or 1.54 MB per write at 1.536 MB/s; fewer calls against more data not yet on disk |
| Recording piece length | None, 1 h, 10 min | One file per recording, or bounded file sizes and bounded loss from a damaged file |
| Heartbeat interval and time-out | 100 ms and 1 s, or 1 s and 5 s | How fast clients notice a stopped engine and how old the state record may be, against false alarms during a long pause of the client itself |
| Client poll interval | 5, 10 or 20 ms | Latency added to each result (Table 11) |
| Reopen attempts after device loss | On device notification only, or also at a fixed interval | Recovery when notifications are missed, against repeated attempts on a device that stays away |
| Result slots | Number and size per results mapping | Memory of the results mapping |
| Output queue (timer-driven render) | 20 ms, 100 ms, 200 ms | How long the render thread may be late before the output runs dry, against the output latency of Eq. (16), which matters only for a feedback output; the exclusive driver of the built-in loudspeakers added 35 to 100 ms to the queue requested (Section 18) |
| Output ramp | 2 ms, 10 ms, 50 ms | Shorter ramps follow parameter changes faster; longer ramps make smaller clicks at start, stop and steps |
| Output level limit | $-20$, $-6$ or 0 dBFS | Protection of loudspeakers, amplifiers and the device under test, against the largest stimulus available |

## 16. The first build and its tests

The first build had to test the plan's assumptions against a real driver before anything else is built on them. One
assumption failed: that every packet's device position advances by exactly the previous packet's frame count. This
section reports what was built, what the checks show, and what the laptop's built-in microphone did in the four ways of
capturing; the rules for jittering positions and repeated packets in Section 4 come from it.

**What was built.** The tools are Visual Studio Community 2026 (version 18.12) with MSVC 14.52, the CMake and Ninja
that come with it, and Windows SDK 10.0.28000. The engine's portable core and its Windows part (Table 14) build without
warnings at `/W4`. Two programs use them: the device lister of step 2, and an acquire-and-FFT console demo built only
from the engine's modules, so that its code carries over into the engine executable. In the demo the engine host
creates the control and stream mappings, a capture thread feeds the ingest from WASAPI or from the test source, and the
main thread reads the stream mapping through the same reader that the Python side will follow, averages spectra with
the Welch estimator, and prints the peak, level, noise floor and capture counters once per second. With `--out` it
writes the averaged spectrum, a summary with every event, the block log and the frames it analysed.

**Checks.** All 66 checks of the check runner pass in the debug build and under AddressSanitizer. Among them, the FFT
agrees with a direct DFT in double precision within $1.6 \times 10^{-7}$ of the largest component for $N$ = 64, 60, 97,
1000 and 4096; a bin-centred sine reads $A^2/2$ in the power spectrum within $1.2 \times 10^{-7}$; white noise of
standard deviation $\sigma$ reads the density $2\sigma^2/f_s$ within 0.19 %; and the reader of Eq. (7), copying behind a
writer that never waits and stalling now and then, returned received plus missed frames equal to the 4 000 000 frames
written, with no frame other than its index. The demo's spectrum equals `scipy.signal.welch` on the frames it analysed
within $2 \times 10^{-7}$ of the spectrum's maximum in all five runs reported below. ThreadSanitizer in WSL2 has not run
yet.

**The built-in microphone.** The device lister reports the facts of Table 19. The capture endpoint accepts only two
channels at 48 kHz in exclusive mode, so the runs use that format.

*Table 19. The laptop's built-in microphone ("Surface Stereo Microphones"), from the device lister.*

| Property | Value |
|---|---|
| Shared-mode mix format | 48 kHz, 2 channels, 32-bit float |
| Device period | default 10 ms, minimum 2 ms |
| Formats accepted in exclusive mode | 2 channels, int16 or int24-in-32, 48 kHz only |
| Event-driven exclusive at the minimum period | buffer of 96 frames (2 ms) |
| Timer-driven exclusive buffer granted | 2005 ms when 2000 ms is requested |

To see whether positions advance as Eq. (4) assumes, the block log gives for every written packet the position
residual

$$
r_k = p_k - (p_{k-1} + N_{k-1}), \tag{10}
$$

with $p_k$ the device position of packet $k$ and $N_{k-1}$ the frame count of the packet written before it; $r_k = 0$
when positions are exact. The script `scripts_archive/position_diagnostics.py` computes it, together with the engine
index minus the performance-counter time times $f_s$, which stays near 0 when no frame is lost or repeated.

**Exclusive event-driven mode repeats packets and jitters positions.** In timer-driven exclusive mode and in both shared
modes, $r_k = 0$ for every packet after the second. In exclusive event-driven mode, with a period of 10 ms, two things
happened (Figure 8). About a quarter to a third of the packets were bit-identical repeats of the packet before them,
delivered only 0.2 ms later but with a position 480 frames further on. And once the repeats are set aside, the positions
of the genuine packets scatter by up to $\pm 38$ frames around an exact count, while their time stamps show that they
deliver exactly the clock's number of frames: the index minus the clock stays between $-24$ and $+13$ frames and ends
0.6 frame from zero after 10 s. The frames that overlap after a step back are never identical, and the steps across
packet boundaries are no larger than those within packets, so the data are continuous and only the reported positions
jitter. Event-driven exclusive mode works with two buffers of one period [W3]; the repeats look like one of them
being handed over again before it has been refilled, an interpretation that the data support but that no driver
documentation confirms. Before the rules of Section 4 existed, the first 10-s run produced 1003 sessions and 666 240
frames for 10 s of sound, 1.39 times too many, because the repeats were kept and every step back started a session.
With the rules, the run of Table 20 dropped 387 repeats, corrected 1000 positions by at most 38 frames, and gave a
sample rate of 48 000.06 Hz over the session. These results, together with the deadlines of Table 3, are why
timer-driven waiting is the engine's default (Section 4).

![Figure 8](figures/framework_position_residuals.png)

*Figure 8. The position residual of Eq. (10) of every packet written in exclusive event-driven mode on the built-in
microphone, against time, with the packets dropped as repeats marked at the top, and the same residual in exclusive
timer-driven mode, which is 0 throughout. The dashed lines are the position tolerance of 1 ms (48 frames). Drawing:
`scripts_archive/fig_first_build.py`.*

**The first packet after a start can be stale.** In the exclusive event-driven and the shared timer-driven runs the
second packet's position was only 217 and 185 frames after the first, which had 480: the first packet held frames from
before the start. The engine treats the step back as a new session at the second packet, so a phase-sensitive reader
starts there.

**Time stamps in timer-driven mode carry the poll interval.** In timer-driven exclusive mode the engine index minus the
clock reached 94 frames, about 2 ms, the poll interval, so a sample rate measured from the first and last time stamps
of a 10-s run is off by up to $2\ \mathrm{ms}/10\ \mathrm{s} = 2 \times 10^{-4}$, here 4.6 Hz; the other modes stay
within $\pm 24$ frames. A rate measurement in timer-driven mode needs a long baseline or a fit over many packets.

*Table 20. The five runs of 10 s: the four ways of capturing on the built-in microphone and the test source with an
injected gap, discontinuity and step back. The rate is the index advance over the time-stamp interval of the last
session; the spectrum check is the largest difference from `scipy.signal.welch`, relative to the spectrum's maximum.*

| Run | Packets written | Repeats dropped | Positions corrected (largest) | Gaps | Sessions | Index minus clock at the end (frames) | Rate (Hz) | Spectrum against SciPy |
|---|---|---|---|---|---|---|---|---|
| Exclusive, event-driven | 1002 | 387 | 1000 (38 frames) | 0 | 2 | 0.6 | 48 000.06 | $6.2 \times 10^{-8}$ |
| Exclusive, timer-driven | 1000 | 0 | 0 | 0 | 1 | 46.2 | 48 004.63 | $7.2 \times 10^{-8}$ |
| Shared, event-driven | 1001 | 0 | 0 | 0 | 1 | 2.6 | 48 000.26 | $7.1 \times 10^{-8}$ |
| Shared, timer-driven | 1000 | 0 | 0 | 0 | 2 | 1.5 | 48 000.15 | $1.9 \times 10^{-7}$ |
| Test source | 1002 | 0 | 0 | 1 (2400 frames) | 2 | 0.0 | 48 000.00 | $8.0 \times 10^{-8}$ |

**Spectra in the four modes.** Figure 9 shows the averaged spectra of room sound in the four modes. The runs followed
each other, so the room was not the same in each, and shared mode delivers the stream after the Windows audio engine,
in which audio processing objects may apply effects [W14]; the figure shows that the whole chain works in every mode,
not a comparison of the modes. Measurements use exclusive mode, which delivers the converter's codes.

![Figure 9](figures/framework_first_spectra.png)

*Figure 9. Averaged power spectral density of channel 0 of the built-in microphone, recording room sound for 10 s in
each of the four ways of capturing (Hann window, $N = 16\,384$, 50 % overlap, 57 segments). Drawing:
`scripts_archive/fig_first_build.py`.*

**What remains for step 3.** The recorder and the text log, which wait for the decisions on the sample format and the
recording format (Table 17); the ThreadSanitizer build in WSL2; and a run on a USB audio interface, whose driver may
behave differently from the built-in one in all of the respects above. The records of these runs are in
`research_records/first_build/`, without the raw frames.

## 17. Overruns, latency and the lock-in

The lock-in is the measurement most exposed to both subjects of this section: a lost stretch of samples shifts its
reference phase, and when its output drives a feedback loop, its delay limits that loop. This section states what the
engine detects and handles now, what is still missing, and how much the waiting mode adds to a lock-in's latency.

**Overruns are detected at every level and handled without stopping anything.** Table 21 lists the places where
frames can be lost or overtaken, as the engine stands after the first build. In every case the capture continues, the
loss is marked at its index, and a reader starts its averaging or phase-sensitive processing again after it.

*Table 21. Overruns and losses at each level of the engine after the first build.*

| Where | Cause | Detected by | Handled by | Checked |
|---|---|---|---|---|
| Endpoint buffer in the driver | The capture thread was later than its deadline and the hardware overwrote frames | The next packet's position, Eq. (4), and the driver's discontinuity flag, which Microsoft describes as usable for glitch detection since Windows 7 [W1] | Zeros and a gap record, so that later samples keep their index, or a new session beyond $g_\mathrm{max}$; an event and counters; readers start again after the gap | With synthetic gaps of the test source; not yet with a real stall of the capture thread |
| Engine ring, recording running | The recorder fell behind | No room for the packet | Refusal, then the gap filled when room is made (`AFTER_REFUSAL`) | Core checks |
| Engine ring, any other reader | The reader fell behind | Eq. (7) | Missed frames counted; the next piece of data starts after a break | Core checks, with a reader that stalls |
| Block records | A reader fell behind the block ring | Its copy does not reach back to the frames it reads | Treated as a break | Built into the reader |
| Event ring | A reader fell behind the events | The records' sequence numbers | The overwritten events are skipped | Core checks |
| Device stops delivering | The driver or the device stalls | Not yet: the capture loop waits again after each time-out of 500 ms | None yet | No |
| Device removed or reconfigured | Unplugged, format changed, sleep | `AUDCLNT_E_DEVICE_INVALIDATED` [W6] | The loop ends with an event; reopening is not built yet | No |

Four pieces are missing and belong to step 3:

1. **The stalled-capture test** of Table 15: a debug command that holds the capture thread for longer than its
   deadline, on the real device in each mode, to see that the driver reports the loss and that the gap record has the
   length of the stall.
2. **A watchdog** that counts the wait's time-outs and records an event, and the state "no data", when no packet has
   arrived for a set time.
3. **The capture thread's margin**: at each packet, the time since its first frame was captured (the performance
   counter now minus the packet's time stamp), compared with the deadline, with its largest value per second in the
   state record. It shows how close the thread comes to an overrun before one happens, which matters most in
   event-driven mode.
4. **Reopening after a device loss**, as Section 9 plans.

**After a gap, the absolute index can be off by the position jitter.** With a driver whose positions are exact, a
gap is filled with exactly the number of frames lost. With the built-in microphone in exclusive event-driven mode,
the gap's length is known only to within the position jitter, $\pm 38$ frames, and every later index may be off by as
much. A lock-in whose reference phase comes from the index, $\delta\varphi = 2\pi f_r k / f_s$ for an index error of
$k$ frames, would then be off by $2\pi \times 1000\ \mathrm{Hz} \times 38 / 48\,000\ \mathrm{Hz} = 4.97$ rad at
$f_r = 1$ kHz, most of a cycle. Without gaps the jitter does no harm, because the frames themselves are counted
exactly. A lock-in therefore either starts its reference phase again at every break, or takes its phase from the
reference signal recorded on a second input, which shifts with the measured channel and cancels any index error.

**The waiting mode adds less to the latency than the device period does.** The time from the first frame of a packet
being captured to the capture thread holding it is

$$
L_c = T_p + T_w, \tag{11}
$$

with $T_p$ the device period, during which the packet fills, and $T_w$ the wait until the thread wakes after the
packet is complete: only the scheduling delay in event-driven mode, and between 0 and the poll interval
$T_\mathrm{poll}$ in timer-driven mode. Event-driven waiting therefore saves at most one poll interval. The larger term is the device
period, and in exclusive mode a stream can request a shorter period in timer-driven mode too: `IAudioClient::Initialize`
takes the requested period as a separate argument in exclusive mode, clamps it to the device's range, and requires it
to equal the buffer duration only in event-driven exclusive mode [W3]. Table 22 and Figure 10 compare the options. The
last timer-driven row, at the minimum period with a 1-ms poll interval, would give 2 to 3 ms of latency with 199 ms of
slack, if the driver honours the shorter period with a long buffer; it has not been tried yet, and the engine cannot
request a period in timer-driven mode yet.

*Table 22. Capture latency $L_c$ (Eq. 11) and slack (how late the capture thread may be) for the ways of capturing on
the built-in microphone; device period 10 ms by default and 2 ms at the minimum, buffer 200 ms where it is long.*

| Way of capturing | $T_p$ | $T_w$ | $L_c$ | Slack | On the built-in microphone |
|---|---|---|---|---|---|
| Exclusive, event-driven, default period | 10 ms | Scheduling only | About 10 ms | About 10 ms | Repeats and jitter, handled by the ingest |
| Exclusive, event-driven, minimum period | 2 ms | Scheduling only | About 2 ms | About 2 ms | Granted (96 frames); not run |
| Exclusive, timer-driven, default period, 2-ms poll | 10 ms | 0 to 2 ms | 10 to 12 ms | 198 ms | Exact |
| Exclusive, timer-driven, minimum period, 1-ms poll | 2 ms, if honoured | 0 to 1 ms | 2 to 3 ms | 199 ms | Not tried |
| Shared, event-driven | 10 ms | Scheduling only | About 10 ms | 12 ms (22-ms buffer) | Exact |
| Shared, timer-driven, 2-ms poll | 10 ms | 0 to 2 ms | 10 to 12 ms | 198 ms | Exact |

![Figure 10](figures/framework_latency_options.png)

*Figure 10. Capture latency and slack of the ways of capturing in Table 22, on a logarithmic scale; the row at the
minimum period in timer-driven mode is not tried yet. Drawing: `scripts_archive/fig_latency_options.py`.*

**Whether the capture's latency matters depends on the lock-in's bandwidth.** A lock-in's low-pass filter of $n$
poles at the corner frequency $f_c$ delays its output, at low frequency, by the group delay

$$
\tau_\mathrm{LP} = \frac{n}{2\pi f_c}, \tag{12}
$$

each pole contributing $1/(2\pi f_c)$. For four poles, $\tau_\mathrm{LP} = 4/(2\pi \times 10\ \mathrm{Hz}) = 63.7$ ms
at a 10 Hz bandwidth, 6.4 ms at 100 Hz and 0.64 ms at 1 kHz. At 10 Hz, the usual bandwidth of a lock-in read by eye or
recorded, the choice between 2 ms and 12 ms of capture latency hardly changes the total; at 100 Hz it is comparable to
the filter; at 1 kHz it dominates. In a feedback loop the delay $\tau$ of the whole path costs the phase
$360^\circ f \tau$ at the frequency $f$, so a loop that may spend $45^\circ$ on delay reaches at most

$$
f_{45} = \frac{1}{8\,\tau}, \tag{13}
$$

which is $1/(8 \times 12\ \mathrm{ms}) = 10.4$ Hz for 12 ms and 41.7 Hz for 3 ms of delay. A lock-in that closes a loop,
for example one that stabilises a laser or an interferometer through the sound card's output, gains a factor of four
in loop bandwidth from the shorter path, before the output side, whose buffer adds its own delay, is counted.

**The capture is not the largest delay in the first version.** In the first version the lock-in runs in Python,
which notices new data by polling every 5 to 20 ms (Table 11) and adds pauses of its own. That alone exceeds the
difference between the waiting modes. A low-latency lock-in therefore runs in the engine, woken for every packet; the
waiting mode is worth choosing only once it does.

**The cases for a lock-in.** A lock-in read by eye, recorded or averaged keeps the timer-driven default: its capture
latency of 10 to 12 ms is small against its filter and the display. A lock-in inside a feedback loop needs the short
path: either event-driven exclusive capture at the minimum period, with 2 ms of slack and the repeat and jitter
handling of Section 4, or timer-driven capture at the minimum period with a 1-ms poll interval, with nearly the same
latency and 199 ms of slack if the driver honours the period. The second is to be tried first, because it keeps the
slack; the first remains the way when a driver does not honour a short period with a long buffer. Either way the
lock-in has to run in the engine.

## 18. The output: stimuli and the render path

Several of the planned measurements need an output: a frequency response needs a stimulus, a lock-in can make its
own reference, a loopback test drives the converters, a signal generator is a tool in itself, and a feedback loop
drives an actuator. The output mirrors the capture with different rules. Its samples are known before they play, so
for most uses its latency does not matter; a late render thread is heard as a glitch and, unless it is noticed,
silently shifts the stimulus against the input; and it drives real loads, so its level needs limits. This section
plans the output as the capture was planned in Sections 3 to 9, records the decisions, and reports the first tests on
the built-in loudspeakers and microphone.

**The uses set the requirements.** Table 23 lists what each use needs. Only the feedback output needs low latency;
every other use can generate its samples well ahead.

*Table 23. The uses of the output and what each needs.*

| Use | Signal | What must hold | Latency |
|---|---|---|---|
| Frequency response | Stepped or swept sine, multitone, noise or maximum-length sequence | The stimulus is known for every output frame, and its relation to the input frames is known | Irrelevant: generated ahead |
| Lock-in with its own reference | Sine at the reference frequency | As above | Irrelevant, unless the lock-in closes a loop |
| Loopback and interface tests | Sine, two tones, silence | Output-to-input delay, delay between channels, distortion of the converters | Irrelevant |
| Signal generator | Sine, square, noise, a file | Level; no clicks when settings change | Short enough to follow a setting |
| Feedback output | Computed from a lock-in's or filter's output | The whole loop delay of Eq. (13) | Critical |

**On one interface, one offset links output and input.** The converters of one interface normally run from its
single sample clock. Output and input frames then keep a fixed relation: the input frame that records the output frame
of index $n_\mathrm{out}$ has the index

$$
n_\mathrm{in} = n_\mathrm{out} + \Delta, \tag{14}
$$

with $\Delta$ the loopback delay in frames: the time the frame spends in the output's buffers and converter, the
cable or the device under test, and the input's converter, plus the difference between the two streams' starts. The
loopback probe measures $\Delta$, to a fraction of a frame by cross-correlation, and checks that it stays constant
over hours; a drifting $\Delta$ would show that the two directions do not share a clock. $\Delta$ belongs to a pair of
sessions: it changes when either stream restarts, when the render thread is late (below), and after an input gap whose
length is known only to within the position jitter (Section 17).

**The reference comes from the output index or from a second input.** With $\Delta$ known, the reference phase of a
lock-in or of a frequency response at input frame $n_\mathrm{in}$ is the generator's phase at output frame
$n_\mathrm{in} - \Delta$,

$$
\varphi(n_\mathrm{in}) = \frac{2\pi f_r\,(n_\mathrm{in} - \Delta)}{f_s} + \varphi_0, \tag{15}
$$

computed from the 64-bit oscillator of `src/nco.h`, with $f_r$ the generator's frequency and $\varphi_0$ its phase at
output frame 0. This needs no extra input, but it is exact only while $\Delta$ is (Figure 11). The alternative records
the output itself on a second input, through a cable from the output to that input: the reference is then measured
with the same clock, converter and index as the signal, so $\Delta$, index errors and glitches of the output all
cancel (Figure 12). Outputs and inputs on two different devices run from two clocks, so $\Delta$ drifts, and the
reference must be recorded on an input of the capture device.

![Figure 11](figures/framework_reference_from_index.png)

*Figure 11. The reference from the output index: the lock-in computes the generator's phase at the output frame
$n_\mathrm{in} - \Delta$ (Eq. 15), with $\Delta$ measured by the loopback probe for each pair of sessions. Drawing:
`scripts_archive/fig_framework.py`.*

![Figure 12](figures/framework_reference_recorded.png)

*Figure 12. The reference recorded on a second input: a cable brings the output to input 2, and the lock-in or the
frequency response compares input 1 with input 2, so the offset, index errors and output glitches cancel. Drawing:
`scripts_archive/fig_framework.py`.*

**The render path writes a function of the output index.** Figure 13 shows the path. A generator gives each output
frame as a function of its index $n_\mathrm{out}$ and of its settings: a sine from the 64-bit oscillator, a sum of
sines for a multitone, a sequence of sines with a dwell and a settling time for a stepped sine, an exponential sweep,
noise from a seeded generator, or a maximum-length sequence. Because every signal is a function of the index, any
client can recompute the stimulus of any frame from the settings alone. The render thread, with the same rules as the
capture thread (Table 2), applies the level limit and the ramps, writes the frames into the endpoint buffer, and also
writes them into an output ring in shared memory. That ring has the layout of the stream mapping (Table 4) and the
same kind of block records, with the render position and time of each packet, so that clients can read the exact
stimulus and a recording can include it with no new code. Settings change at a given output index, applied by the
render thread between two packets, from the same kind of command queue as the capture's (Section 7). Arbitrary
waveforms, such as files or signals made by a client, come later through a playback ring that a client fills and the
render thread reads.

![Figure 13](figures/framework_output_path.png)

*Figure 13. The render path: settings arrive through the command queue, the generator computes each frame from its
output index, the render thread limits, ramps and writes ahead into the endpoint buffer, and a copy of every frame
goes to the output ring for clients and the recording. Drawing: `scripts_archive/fig_framework.py`.*

**The output waits like the capture, with the opposite deadline.** The render thread must write each frame before the
hardware reads it. In event-driven exclusive mode the stream again has two buffers of one period, and the first is
filled before the stream starts [W3]; each event asks for one period of frames. In timer-driven mode the thread keeps
the queue near a target: the padding that `IAudioClient::GetCurrentPadding` reports is the number of frames queued and
not yet read, and the free space is the buffer size minus the padding [W15; W16]. The output's latency is the time a
frame waits in that queue plus the converter's own delay,

$$
L_\mathrm{out} = \frac{N_\mathrm{queue}}{f_s} + \tau_\mathrm{DAC}, \tag{16}
$$

with $N_\mathrm{queue}$ the frames queued and $\tau_\mathrm{DAC}$ the delay of the converter's digital filter. For a
stimulus, $L_\mathrm{out}$ only adds to $\Delta$, which is measured, so the queue can be deep, 100 to 200 ms, and the
render thread gains the same slack as the timer-driven capture; that is the default. For a feedback output, the loop
delay of Eq. (13) is $L_c$ of Eq. (11) plus the processing time plus $L_\mathrm{out}$, so the queue must be short, and
event-driven exclusive output at the minimum period, or timer-driven output with a short queue and a short device
period, is the case to use.

**A late render thread shifts the stimulus.** If the render thread fails to write a frame before the hardware needs
it, the stream glitches [W9], and from then on the stimulus plays later than its index says, by the frames the device
had to play without new data. Two measurements reveal it. In timer-driven mode, a padding of 0 at a wake-up suggests
that the queue ran dry, but on the built-in loudspeakers the padding read 0 at the start of a run while the hardware
had already fetched frames, so the render loop counts an underrun only when the play position confirms it. In any
mode, `IAudioClock::GetPosition` reports the device position of the frame now playing, in
units given by `IAudioClock::GetFrequency`, so that the position divided by the frequency is the time from the start of
the stream [W17; W18]; when that time passes the time of the frames written, the output ran dry, and the difference
gives the frames missed. Table 24 gives the two ways to go on.

*Table 24. The two ways to continue after the render thread was late by $k$ frames.*

| Case | The generator's next frame | Offset $\Delta$ | The stimulus |
|---|---|---|---|
| Continue by index | The next index, as if nothing happened | Grows by $k$ from then on; an event records the change | Continuous in itself, but $k$ frames late against the input |
| Skip with the device | The index $k$ frames further on, so that the stimulus keeps the device's time line | Unchanged in principle; after the underruns of the tests it moved by about 5 ms (below) | A jump of $k$ frames at the glitch, as a sine generator's phase follows the index |

Skipping is meant to keep Eq. (15) valid without re-measuring $\Delta$, but on the built-in loudspeakers the offset
still moved by about 5 ms at an underrun (the tests below); continuing keeps the stimulus free of jumps. With the
reference recorded on a second input, either serves. Every late write leaves an event and a flag in the output ring's
block records, so a reader knows which stretch of the stimulus was not played as written. The stalled-render test,
like the stalled-capture test of Table 15, holds the render thread for longer than its slack and checks that the
event comes at the right output index and with the right length.

**The output drives real loads, so its level is limited.** Six rules protect loudspeakers, amplifiers and the device
under test:

1. A level limit in the render thread, after the generator, which no setting can exceed (Table 18).
2. Ramps at start, stop and every change of level or frequency, a raised cosine of a few milliseconds, so that no step
   makes a click (Table 18).
3. Silence when the output stops, on any error and whenever the generator has nothing to play; the render client's
   silent flag lets the engine send silence without writing zeros [W19].
4. No direct current unless a setting asks for it.
5. Exclusive mode for stimuli: in shared mode the Windows volume and the audio engine's processing objects act on the
   output [W14], so the program cannot know the level at the connector. Shared mode serves listening and the signal
   generator.
6. The level at the connector for a full-scale sine is measured once per interface, through the loopback or with a
   voltmeter, and stored with the device's settings, so that levels can be given in volts.

On the laptop used for the first tests, the output is the built-in loudspeakers, a few centimetres from the
microphone: a test there is audible and closes an acoustic loop, and audible tests there are allowed.

**Duplex streams and the parts that are reused.** Capture and render are opened on two endpoints of the same device;
their start order does not matter, because $\Delta$ is measured for each pair of sessions. The render path reuses the
engine's modules: the ring, the block records, the events and the readers carry the output ring unchanged, the
oscillator gives the sines, and the test source has a mirror for checks without hardware: a software loopback that
feeds the generator's frames, delayed by a chosen $\Delta$ and with chosen glitches, into the capture ingest, so that
the offset, the reference of Eq. (15) and both cases of Table 24 can be checked.

**Several streams run at once.** The engine host holds up to eight stream slots in its control mapping. Each slot is a
capture or a render stream with its own stream mapping, its own entry in the state record and its own block records,
and every event carries the number of its slot (Table 4). The loopback probe uses two slots, one render and one capture
stream. More interfaces are more slots, opened the same way, so a measurement can drive the output of one interface and
record on two others. The offset $\Delta$ of Eq. (14) holds only between streams of one interface; for streams on two
interfaces the reference is recorded (Figure 12).

**The generator is a set of sources, built to grow into a signal generator.** Each source computes the frame of
output index $n$ from its settings alone, is added to the output channels in its channel mask, and has its own start
and stop index with raised-cosine ramps; the output is the sum of the sources, held below the level limit. Table 25
lists the kinds. Three exist, and each further kind is one more case in the function that computes a source's frame,
so the render path, the output ring and the clients stay as they are when it is added. Signals that a client
computes, such as a Python function, a one-liner or a file, cannot be functions of the index inside the engine. They
come through a playback ring in shared memory that the client fills ahead of the play position, and the render thread
reads it like any other source. Changes while the output plays, such as a new frequency or level of a tone, go through
a queue that the render thread empties at the first index of each block, so that only the render thread touches the
generator and every change happens at a known output index.

*Table 25. The generator's sources.*

| Source | Signal | Settings | State |
|---|---|---|---|
| Tone | A sine from the 64-bit phase accumulator of `src/nco.h` (direct digital synthesis); a multitone is several tone sources | Frequency, amplitude, phase, channels, start, stop, ramp; a frequency change at a chosen index keeps the phase continuous | Exists |
| Stepped sine | A schedule of tones; each step has a settling time, a measuring window, ramps and a gap, and starts at phase 0 | Frequencies, amplitude, settling time, measuring window, ramp, gap, start | Exists |
| Noise | White noise, uniform or Gaussian, from a counter-based generator, so that any frame can be recomputed from its index | Level (root mean square), seed, channels | Exists |
| Sweep | Exponential sine sweep | Start and stop frequency, duration | To come |
| Maximum-length sequence | A binary sequence of period $2^m - 1$ | Order $m$, level | To come |
| Sampled waveform | A table uploaded by a client, played by a phase accumulator with linear or higher-order interpolation | Table, frequency or rate, interpolation | To come |
| Playback ring | Frames that a client writes ahead, from a Python function, a one-liner or a file | The ring's name and format | To come |

**The decisions for the output.** Table 26 records the decisions that this section left open, with the reason for
each.

*Table 26. The decisions for the output.*

| Decision | Decided | Reason |
|---|---|---|
| Uses in the first version | Stimuli for the frequency response and the lock-in, with the stepped sine for testing; the generator grows into the full signal generator of Table 25; the feedback output comes with the low-latency path of Section 17 | The stimuli need nothing that the later kinds would change |
| Devices | Any number of render and capture streams, on one or several interfaces, each in its own slot | Several interfaces are needed, and slots keep the code the same for one interface and for many |
| Reference | Both: from the output index with $\Delta$ (Figure 11) and recorded on a second input (Figure 12), chosen per measurement | The index needs no extra input; the recorded reference survives glitches and two clocks |
| After a late render thread | Skip with the device (Table 24) | It keeps the stimulus on the device's time line; because the offset still moved by about 5 ms in the tests (Table 27), a measurement with the reference from the index measures $\Delta$ again after an underrun event |
| The output ring | The frames themselves | A recording then holds the exact stimulus, and readers need no generator code |
| Generators first | Tone, stepped sine and noise (they exist); the sweep next | The loopback probe needs these three |

**The first output tests ran on the built-in loudspeakers and microphone.** The loopback probe,
`apps/loopback_probe.cpp`, opens a render and a capture stream on one device and plays a programme of three parts: a
noise burst of 2 s; a stepped sine of 24 logarithmic steps from 100 Hz to 16 kHz at $-20$ dBFS, with a settling time
of 50 ms, a measuring window of 200 ms, ramps of 5 ms and gaps of 20 ms; and a second noise burst of 2 s. The programme
lasts 12.1 s, with a level limit of $-6$ dBFS. The probe then estimates the offset in three stages. A coarse $\Delta$
comes from the time stamps: the input index and the output index of the same performance-counter time. The fine
$\Delta$ comes from the cross-correlation of output and input over the first noise burst, computed by FFT within
$\pm 0.25$ s of the coarse value (within $\pm 1$ s if the peak lies at the edge), with a parabola through the highest
peak for the fraction of a frame. The change of $\Delta$ between the two bursts, 9.2 s apart, comes from the shapes of
the two correlation curves: each curve is taken around its own highest peak, and the shift that lines the second up
with the first, added to the difference of the two peaks, gives the change. Each step of the stepped sine is then
demodulated in its measuring window against the reference phase of Eq. (15), with a Hann window. The microphone hears
the loudspeakers through the room, a few centimetres away, so the response is that of the room and the transducers;
these tests are about time. Table 27 lists the runs, and the records are in `research_records/output_tests/`.

*Table 27. The output tests at 48 kHz: the queue requested and the queue measured to the frame playing, the latency
that the time stamps do not show (fine minus coarse $\Delta$), the change of $\Delta$ between the noise bursts, and the
stale packets.*

| Output and input | Runs | Queue requested | Queue measured (median) | Latency outside the time stamps | Change of $\Delta$ over 9.2 s | Stale packets |
|---|---|---|---|---|---|---|
| Exclusive, timer-driven | 1 | 100 ms | 201.3 ms | 32.0 ms | 0.005 frames | None seen |
| Exclusive, timer-driven | 1 | 50 ms | 147.0 ms | 36.3 ms | $-0.002$ frames | None seen |
| Exclusive, timer-driven, device period 2 ms | 1 | 20 ms | 59.1 ms | 87.5 ms | 0.000 frames | None seen |
| Exclusive, event-driven, buffer 10 ms | 1 | 10 ms (the buffer) | 103.5 ms | 26.0 ms | 0.006 frames | None seen |
| Shared, timer-driven | 1 | 100 ms | 104.0 ms | 57.8 ms | $-0.005$ frames | None seen |
| Exclusive, timer-driven | 10 | 20 ms | 55.4 to 63.7 ms | 90.5 to 98.6 ms | $-0.011$ to 0.020 frames, and $-2.013$ in one run | 0 |
| Exclusive, timer-driven, render thread held 400 ms at 6 s | 2 | 100 ms | 196.5 and 196.9 ms | 32.0 and 31.9 ms | 261.0 and 238.0 frames | None seen |
| Exclusive, timer-driven, with stale buffers | 3 | 20 ms | 55.3 to 56.3 ms | Not valid | 16 747, $-1257$ and $-912$ frames | 2 (taken in), 26 and 13 (first form of the rule) |

**One clock serves both directions.** In 14 of the 15 runs without a stall or stale buffers, $\Delta$ changed by at most
0.02 frames over 9.2 s, a fraction of $0.02 / (9.2\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}}) = 4.5 \times 10^{-8}$,
or 0.05 ppm. The loudspeakers and the microphone run from one clock, and Eq. (14) holds with a constant $\Delta$ for a
pair of sessions. The one exception moved by $-2.0$ frames, for a reason that the correlation's peaks explain
(below).

**The exclusive driver keeps its own reserve.** Figure 14 compares the queue requested with the queue measured to the
frame playing, which is the output index minus the play position of `IAudioClock` at each write. In exclusive mode
the driver holds 35 to 100 ms beyond the request: 201 ms for 100 ms, 147 ms for 50 ms, 55 to 64 ms for 20 ms, and
104 ms for an event-driven buffer of 10 ms. In shared mode the queue was 104 ms for 100 ms requested. The built-in
loudspeakers therefore give no low-latency output in any mode. That matters only for a feedback output (Eq. 16), and
the queue setting of Table 18 sets a lower bound on the output latency, not its value.

![Figure 14](figures/framework_output_queue.png)

*Figure 14. The output queue requested and the queue measured to the frame playing (output index minus the play
position at each write, median over the run), for the ways of driving the built-in loudspeakers. In exclusive mode
the driver holds 35 to 100 ms of its own. Drawing: `scripts_archive/fig_output_tests.py`.*

**Through the room, the correlation has several near-equal peaks.** Figure 15(a) shows the correlation around its
peak for the two bursts of one run. Reflections give peaks of similar height a few frames apart, at the same offsets
in both curves but with different heights. The highest peak can therefore move from one reflection to another between
the bursts, which in the first runs read as a drift of 1 to 4 frames. Comparing the shapes of the whole curves removes
most of that; the run that still moved by $-2.0$ frames had the weakest shape match of its group, 0.67 against 0.74 to
0.98. The shape match alone is no test of validity, though: the run with a 100 ms queue matched only 0.45 and moved by
0.005 frames. With a cable instead of the room, the correlation should have the single peak of the converters'
filters, so this ambiguity belongs to acoustic tests.

![Figure 15](figures/framework_correlation_shapes.png)

*Figure 15. The cross-correlation of output and input around its highest peak, for the first noise burst and the
last, 9.2 s later: (a) a run without a stall, with several near-equal peaks at the same offsets in both curves; (b) a
run with the render thread held for 400 ms between the bursts, after which the curve has moved by 238 frames.
Drawing: `scripts_archive/fig_output_tests.py`.*

**The time stamps do not give the offset.** The fine $\Delta$ exceeded the coarse $\Delta$ from the time stamps by 26
to 99 ms, depending on the mode and the queue (Table 27). The time stamps tell when the device took or handed over a
packet, not when the sound left the loudspeaker or reached the microphone, and the difference changes with the mode and
the queue. $\Delta$ must therefore be measured, and the coarse value only centres the search.

**After an underrun the offset moved by about 5 ms.** With the render thread held for 400 ms at 6 s, the render loop
detected one underrun and skipped 10 247 and 10 155 frames in the two runs, 213 and 212 ms: the stall less the queue
of about 197 ms, within one period. The generator went on along the device's time line (Table 24), yet $\Delta$ moved
by 238.0 and 261.0 frames, 4.96 and 5.44 ms, with shape matches of 0.93 and 0.90 (Figure 15b). After the underrun the
play position that the driver reports is off from the sound by an amount that differs between runs. Skipping keeps the
stimulus on the device's time line only to within that amount, and the decision in Table 26 follows: after an underrun
event, $\Delta$ is measured again, or the reference is recorded.

**The input honours a short device period.** With a device period of 2 ms requested in timer-driven exclusive mode,
the input packets were 96 frames long, 2 ms at 48 kHz, so the short period that Section 17 needs for low-latency
capture is available on this device in timer-driven mode as well. The event-driven run repeated packets and jittered
positions as in Section 16, with 482 repeats dropped and 1229 positions corrected, and the ingest handled both.

**The microphone sometimes hands over a stale buffer.** In three runs at a 20 ms queue, made within a few minutes of
each other, the microphone now and then delivered a packet of 9728 frames, its whole buffer, 0.1 to 0.2 ms after the
previous packet. Its device position had advanced by the previous packet plus 42 to 102 frames (once by 6 frames). The
frames could not be new: 9728 frames are 203 ms of sound, and the time stamps allowed about 6 frames. In the first of
these runs the engine took the two such packets in. The stale frames entered the ring, every later index moved by
9728 frames, the cross-correlation at the first burst had a quality of 0.012 against 0.035 to 0.19 in the good runs,
and its best peak lay at the edge of the search. The probe now widens the search when the peak lies at its edge, and
warns when the quality falls below 0.02.

The time rule of Section 4 was built in two forms. The first form dropped the stale packet and started a new session
at the next packet; in the next two runs, with 26 and 13 stale buffers, the offset then moved by $-1257$ and $-912$
frames. Figure 16 shows why. Once the stale frames are taken out, the device position stays on the clock of the time
stamps, so the extra 42 to 102 frames at each event are time that passed without frames delivered, and the new session
dropped them from the index. Between the two noise bursts they add up to 1205 and 912 frames, against the measured
changes of 1257 and 912 frames; the first run also had events inside the bursts, which count in part. The extra frames
fall in two groups near 48 and 96, that is 1 and 2 ms, which suggests that the driver loses whole blocks of 1 ms.

The final form, now in the ingest, keeps the session and writes the frames lost as a gap of zeros, so that the index
stays on the device's clock. Its check uses a test source that delivers a stale buffer of 9728 frames and loses 48
frames; it finds the 48 zeros, and every other frame at the index of its device time to within $7 \times 10^{-9}$ of
full scale. On the hardware the final form has not met a stale buffer yet, since the nine runs made with it had none.
A second program that queried the endpoints, or tried 184 times to open the microphone during a run, did not bring
them back, so their cause is still unknown.

![Figure 16](figures/framework_stale_buffers.png)

*Figure 16. The run with 26 stale buffers, against the clock of the time stamps: the device position with the stale
frames taken out stays on the clock, within the spread of the time stamps, while the index written with a new session
at each stale buffer, the first form of the time rule, falls behind by the frames lost, 1873 in all. Shaded: the two
noise bursts. Drawing: `scripts_archive/fig_output_tests.py`.*

**What the tests leave open.** Three checks wait for an interface with a cable from an output to an input: $\Delta$
over hours and across restarts (step 4 of Table 16), the reference recorded on a second input (Figure 12), and the
final time rule against real stale buffers, if they come.

## 19. Signal generation, live processing and the interface to the front end

The front end is written in a separate part of the program, and more than one tool works on the code, so what the
engine offers the front end has to be complete in the engine and written down as a contract before both sides build on
it. Three decisions shaped this step. The engine itself holds the basic FFT and signal generation, and the generator is
built to grow into the full signal generator of Table 25, followed by the methods for frequency responses. The engine
computes the oscilloscope's traces and the spectrum and publishes them in shared memory, and the gateway only forwards
them to the page; one implementation then serves the page, the recordings and the measurements, and the gateway's
NumPy code remains as the reference for checks. The trigger has four types (edge with hysteresis, window, pulse width,
and a trigger locked to the generator's own tone) and four modes (auto, normal, single and free-running).

**What exists and how it was checked.** Table 28 lists the new parts with the result of each check; the checks run
without an audio device, in `checks/dsp_checks.cpp` (68 checks) and `checks/core_checks.cpp` (115 checks, including a
run of the whole path from the capture ring through the live processor to a reader of the results mapping).

*Table 28. The engine's signal generation and processing after this step, and what their checks found.*

| Part | Content | Checked |
|---|---|---|
| Generator (`src/generator.cpp`) | Tones, stepped sine, white and pink noise, band-limited square, pulse, triangle and sawtooth, DC, exponential, synchronized and linear sweeps, tables played natively or interpolated, periodic noise, multitones on FFT bins, maximum-length sequences, bursts; every frame a function of its index | Harmonics of the square, triangle and sawtooth within $6 \times 10^{-5}$ dB of their Fourier series; the largest line between the harmonics of a 1234.5 Hz square at $-94.0$ dB of the fundamental, against $-27.7$ dB without the band-limiting corrections; pink noise falling 3.16 dB per octave from 100 Hz to 10 kHz (3.01 expected), within 0.86 dB of the fitted line; periodic noise flat to $6 \times 10^{-7}$ in its band; multitone crest factors 4.10 with Schroeder phases, 4.13 with random and 7.75 with zero phases; maximum-length sequences of orders 2 to 20 with the full period and an exact autocorrelation |
| Spectrum averages (`src/spectrum.cpp`) | Linear up to a count, exponential, peak hold, latest segment | Each mode against its formula, to the float precision of the frames ($10^{-7}$ relative) |
| Cross-spectra (`src/xspectrum.cpp`) | $H_1 = G_{xy}/G_{xx}$, $H_2$, coherence, removal of a known delay | A two-tap filter with noise at a tenth of the signal: $H_1$ within 0.15 dB and 0.022 rad over 54 bins, coherence 0.984 against $S/(S + N) = 0.990$ |
| Trigger (`src/trigger.cpp`) | Edge, window, pulse width and generator triggers; auto, normal, single and free-running modes, holdoff, pre-trigger frames | One trigger per period on a noisy 1 kHz sine with hysteresis (1005 without); crossings within 0.0033 frames of the exact ones; pulse width, window and generator triggers at their exact times |
| Frequency responses (`src/fra.cpp`) | Swept-sine deconvolution and windowed responses, harmonic positions, stepped-sine points with harmonic levels | Through a two-tap filter with a squared term, the swept-sine $\lvert H \rvert$ within 0.009 dB from 200 Hz to 10 kHz and the second harmonic's response within 3.3 frames of $L \ln 2$; the stepped sine's $\lvert H \rvert$ and harmonic levels within $10^{-5}$ |
| Results mapping and live processing (`src/results_layout.h`, `src/live.cpp`) | Scope traces (reduced to minimum-maximum pairs when long) and spectra published for readers that the engine never waits for | A triggered trace at a rising zero crossing within 0.01 frames, its values equal to the ring's frames; a tone of amplitude 0.25 at $-12.041$ dBFS; pairs spanning the tone |

**The interface.** `notes/framework/interfaces.md` is the contract between the parts. Its Section 10 gives the
results mapping byte by byte with the reading protocol, Section 11 the trigger, the spectrum and their commands
(codes 30 to 36) with the steps the engine executable takes to run them, Section 12 the generator's sources and their
commands (codes 40 to 42), and Section 13 the frequency-response methods. The control mapping's layout version is now
4: the state record carries the results mapping's name.

**What is still to do.** The engine executable has to create the results mapping, run the live processor and execute
the new commands, and the gateway has to forward the engine's results instead of computing them; both are listed in
Section 1 of the interface note for the parts that own those files. The frequency-response measurements need their
commands and their result slot, the generator its playback ring for signals computed by a client, and the trigger and
the spectrum a test on the hardware.

## References

- [W1] Microsoft, IAudioCaptureClient::GetBuffer (device position as frames from the start of the stream in a 64-bit
  integer; performance-counter time converted to 100-ns units; buffer flags).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiocaptureclient-getbuffer
- [W2] Microsoft, _AUDCLNT_BUFFERFLAGS enumeration (data discontinuity, silent, time-stamp error).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/ne-audioclient-_audclnt_bufferflags
- [W3] Microsoft, IAudioClient::Initialize (event-driven exclusive mode: buffer duration equal to the period, two
  buffers allocated; buffer-duration limits of 2 s for push mode and 5000 ms for pull mode).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize
- [W4] Microsoft, IAudioClient::GetDevicePeriod (default and minimum device period).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getdeviceperiod
- [W5] Microsoft, IAudioClient::IsFormatSupported.
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-isformatsupported
- [W6] Microsoft, Recovering from an Invalid-Device Error.
  https://learn.microsoft.com/en-us/windows/win32/coreaudio/recovering-from-an-invalid-device-error
- [W7] Microsoft, IMMNotificationClient interface (OnDeviceAdded, OnDeviceRemoved, OnDeviceStateChanged).
  https://learn.microsoft.com/en-us/windows/win32/api/mmdeviceapi/nn-mmdeviceapi-immnotificationclient
- [W8] Microsoft, AvSetMmThreadCharacteristicsW function (header `avrt.h`, library `Avrt.lib`).
  https://learn.microsoft.com/en-us/windows/win32/api/avrt/nf-avrt-avsetmmthreadcharacteristicsw
- [W9] Microsoft, Exclusive-Mode Streams (example with the MMCSS task "Pro Audio").
  https://learn.microsoft.com/en-us/windows/win32/coreaudio/exclusive-mode-streams
- [W10] Microsoft, USB Audio 2.0 drivers (`usbaudio2.sys` since Windows 10 version 1703).
  https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/usb-2-0-audio-drivers
- [W11] Microsoft, IAudioClient::GetBufferSize (number of audio frames that the endpoint buffer can hold).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getbuffersize
- [W12] Microsoft, GetSystemTimePreciseAsFileTime function (UTC, precision below 1 µs).
  https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemtimepreciseasfiletime
- [W13] Microsoft, CreateNamedPipeA function (`PIPE_ACCEPT_REMOTE_CLIENTS` is the default value 0;
  `PIPE_REJECT_REMOTE_CLIENTS` rejects remote clients).
  https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createnamedpipea
- [W14] Microsoft, Audio Processing Object Architecture (effects processing in the Windows audio engine).
  https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-processing-object-architecture
- [W15] Microsoft, IAudioClient::GetCurrentPadding (frames of valid, unread data in the endpoint buffer).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getcurrentpadding
- [W16] Microsoft, Rendering a Stream (free space = buffer size minus padding; example of a render loop).
  https://learn.microsoft.com/en-us/windows/win32/coreaudio/rendering-a-stream
- [W17] Microsoft, IAudioClock::GetPosition (position of the frame now playing or being recorded, with its
  performance-counter time; units given by GetFrequency).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclock-getposition
- [W18] Microsoft, IAudioClock::GetFrequency (position divided by frequency is the time from the start of the
  stream). https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclock-getfrequency
- [W19] Microsoft, IAudioRenderClient::ReleaseBuffer (the silent flag makes the engine treat a packet as silence).
  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiorenderclient-releasebuffer
- [P1] Python documentation, mmap: memory-mapped file support (`tagname` on Windows).
  https://docs.python.org/3/library/mmap.html
- [P2] Python documentation, multiprocessing.shared_memory (attaching with `create=False`; on Windows a block is
  deleted when all handles are closed). https://docs.python.org/3/library/multiprocessing.shared_memory.html
- [C1] C++ working draft, [atomics.lockfree], paragraph 5 (lock-free operations should be address-free).
  https://eel.is/c++draft/atomics.lockfree
- [C2] cppreference, std::atomic<T>::is_always_lock_free.
  https://en.cppreference.com/w/cpp/atomic/atomic/is_always_lock_free
- [C3] cppreference, std::numeric_limits<T>::digits (`FLT_MANT_DIG` for `float`).
  https://en.cppreference.com/w/cpp/types/numeric_limits/digits
- [C4] cppreference, std::memory_order (release and acquire ordering).
  https://en.cppreference.com/w/cpp/atomic/memory_order
- [F1] EBU, Tech 3306, MBWF/RF64: an extended file format for audio (2009).
  https://tech.ebu.ch/docs/tech/tech3306v1_1.pdf
- [L1] Steinberg, ASIO SDK. https://www.steinberg.net/asiosdk
- [L2] M. Reinecke, pocketfft for C++ (C++11, 3-clause BSD licence). https://github.com/mreineck/pocketfft/tree/cpp
- [T1] Microsoft, AddressSanitizer for MSVC. https://learn.microsoft.com/en-us/cpp/sanitizers/asan
- [T2] LLVM, ThreadSanitizer (supported platforms). https://clang.llvm.org/docs/ThreadSanitizer.html
- [T3] Microsoft, Install WSL. https://learn.microsoft.com/en-us/windows/wsl/install
