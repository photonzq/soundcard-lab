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
record with the flag `TIME_MISMATCH`. The session goes on: when the position ran ahead of the clock, the thread
subtracts the packet's $N$ frames from $o_s$ and from $p_\mathrm{last}$, because the device position counted them and the
clock did not. The next packet's $g$ of
Eq. (4) is then the number of frames the device really lost, and they are written as zeros with a gap record even when
$g \leq g_\mathrm{tol}$, so that the index stays on the device's clock. A packet whose time stamp the driver marks as
doubtful is not tested. The rule comes from the loopback tests, in which the built-in microphone delivered 9728 stale
frames 0.12 ms after the previous packet while its position had advanced by 576 frames. The difference was
$|576 - 48\,000\ \mathrm{s^{-1}} \times 0.12\ \mathrm{ms}| = |576 - 5.8| = 570$ frames, against
$\epsilon_\mathrm{tol} = 5\ \mathrm{ms} \times 48\,000\ \mathrm{s^{-1}} = 240$ frames in the tests (Section 18).

**A reference that is off.** The rule compares each packet with the last packet written, so a wrong reference would
fail every packet after it: a time stamp that is late, or a position that the device reports before its counting has
settled, makes the elapsed time and the position advance of every later packet disagree by a growing amount. Two
measures prevent this. The frames of a dropped packet are taken out of $o_s$ and $p_\mathrm{last}$ only when its position
ran ahead of the clock, $p - p_\mathrm{last} > f_s\,(t - t_\mathrm{last})$, which is the stale buffer above; a packet
whose clock ran ahead shifts nothing. And the thread keeps the packet it dropped last as a candidate: when the next
packet fails against the reference but agrees with the candidate within $\epsilon_\mathrm{tol}$, the reference is the
one that is off. The candidate then becomes the reference, the frames taken out for the dropped run are put back, the
packet is written, and the frames of the dropped packets become a gap of zeros; the session goes on, and the event
`EV_TIME_REBASE` (24) records the change. Consecutive stale packets never agree with each other, since their positions
advance and their time stamps hardly do, so a run of stale buffers is still dropped. The built-in microphone of the
computer used for Section 30 needed this in exclusive event-driven mode: its first packets advanced by 211 and 13 frames
in 485 and 475 frames of time, and with the reference shifted after the first of them the rule dropped every later
packet, by about 7 s and growing; with the candidate it drops two packets at the start, writes about 210 frames
of zeros in their place, and runs on (Section 30.7).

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
| 9 | `FILTER_BREAK` | Engine | Filtered input starts a new piece when a filter changes or settles |
| 10–12 | Channel map code | Engine | Stereo input and filtered blocks carry 1–4 for LR, LL, RR and RL. Zero means the record carries no map |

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

### 8.1 Browser drawing on slower computers

The browser collects data independently of drawing. Each page groups its pending plots into one animation
frame. The display settings in the header can limit those frames to 30, 20, 15 or 10 per second and limit
canvas resolution to one pixel per CSS pixel. Both limits are off by default. The gateway still receives the
scope width at native resolution, so switching display modes cannot reconfigure the trigger.

The lock-in and meter histories keep receiving data when another tab is in front. Only a view whose newest
frame suffices, such as the generator preview, can be suspended until its tab returns. The browser uses
extrema within pixel columns to draw dense strip charts and trends. The data used for export keep their
original resolution. See `interfaces.md` Section 9.7 and `performance_review.md` for the checks.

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
| Device lost | `AUDCLNT_E_DEVICE_INVALIDATED` from a WASAPI call (on Linux ALSA's `-ENODEV`) | Loop ends; the engine runs on with the stream's slot open and every result kept; the pages' Reopen opens the same endpoint again once it is back (Section 61; reopening by itself on its return [W6; W7] is left open there) | State "device lost", the device named in the pages' status; after the reopen a new session |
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
| `src/fft.cpp`, `.h` | Exists | Real FFT behind a C-style plan-and-execute interface, implemented with pocketfft |
| `src/spectrum.cpp`, `.h` | Exists | Streaming averaged spectrum (Welch) with the conventions of `scipy.signal.welch` |
| `src/stream_reader.h` | Exists | The reader of a stream mapping that the writer does not wait for: new frames, missed frames and continuous pieces |
| `src/engine_host.cpp`, `.h` | Exists | The control mapping with up to eight stream slots, a stream mapping per slot, the set-up of a capture ingest or a render output in a slot, heartbeat and state record |
| `src/wasapi_devices.cpp`, `.h` | Exists | Endpoints, mix format, device periods, formats accepted in exclusive mode |
| `src/wasapi_stream.cpp`, `.h` | Exists | Opening a capture or render stream in exclusive or shared mode, event- or timer-driven; the capture loop, and the render loop with the detection of a late render thread (Section 18) |
| `src/nco.h` | Exists | 64-bit integer oscillator, interpolated cosine table and periodically corrected lock-in rotator |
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
| [Engine diagnostics](../../engine/diagnostics/) | Optional | Native checks, synthetic packet source, endpoint and layout tools, FFT demo, loopback probe and SciPy spectrum comparison |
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

Section 20 proposes how the work continues after step 5: a common base and then two tracks, one that brings the analyser
to the features of the established programs and one for the MCA. Steps 6 to 9 above stand until that proposal is
accepted.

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
| The input filter | The decisions of Table 52 (Section 27.10) | Before the filter is built |
| The pass-through from the input to an output | Decided in Table 60 (Section 30.5) and built (Section 30.7) | Done |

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
| Output level limit | $-20$, $-6$ or 0 dBFS; 0 dBFS by default, the user's decision ("don't limit it") | Protection of loudspeakers, amplifiers and the device under test, against the largest stimulus available. At 0 dBFS nothing is held below full scale, and full scale itself is still held (a 32-bit float sample above 1 would wrap in an exclusive-mode integer format); a lower limit is chosen per run with the engine's `--limit-dbfs` (until the code was changed the default was −6 dBFS) |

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
lists the kinds. All but the playback ring exist, and each further kind is one more case in the function that computes a source's frame,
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
| Sweep | Exponential, synchronized exponential or linear sine sweep, once or repeated | Start and stop frequency, length, fades, period | Exists |
| Maximum-length sequence | A binary sequence of period $2^m - 1$, orders 2 to 20 | Order $m$, level | Exists |
| Sampled waveform | A table played frame by frame, or as one cycle at any frequency by synthesis of its harmonics below $0.45 f_s$ (linear and cubic interpolation for previews only) | Table, play mode, frequency | Exists |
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
`loopback_probe.cpp` in the diagnostics archive, opens a render and a capture stream on one device and plays a programme of three parts: a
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
without an audio device, in the archived `dsp_checks.cpp` (68 checks) and `core_checks.cpp` (115 checks, including a
run of the whole path from the capture ring through the live processor to a reader of the results mapping).

*Table 28. The engine's signal generation and processing after this step, and what their checks found.*

| Part | Content | Checked |
|---|---|---|
| Generator (`src/generator.cpp`) | Tones, stepped sine, white and pink noise, band-limited square, pulse, triangle and sawtooth, DC, exponential, synchronized and linear sweeps, tables played natively or interpolated, periodic noise, multitones on FFT bins, maximum-length sequences, bursts; every frame a function of its index | Harmonics of the square, triangle and sawtooth within $6 \times 10^{-5}$ dB of their Fourier series; the largest line between the harmonics of a 1234.5 Hz square at $-176.9$ dB of the fundamental, against $-27.8$ dB without the band-limiting corrections, measured with a 7-term Blackman-Harris window and a double-precision FFT (the 4-term window, whose sidelobes stop at $-92$ dB, had shown $-94.0$ dB); a tone within float32 rounding of the exact sine, its largest other line at $-176.2$ dB; a table played by harmonic synthesis within $5.6 \times 10^{-8}$ ($-139$ dB) of its waveform, aliases below $-175$ dB; the floor between the lines of a multitone at $-172$ dB of a tone; pink noise falling 3.16 dB per octave from 100 Hz to 10 kHz (3.01 expected), within 0.86 dB of the fitted line; periodic noise flat to $6 \times 10^{-7}$ in its band; multitone crest factors 4.10 with Schroeder phases, 4.13 with random and 7.75 with zero phases; maximum-length sequences of orders 2 to 20 with the full period and an exact autocorrelation |
| Spectrum averages (`src/spectrum.cpp`) | Linear up to a count, exponential, peak hold, latest segment; holding; the cross-spectrum of a channel pair; a 7-term Blackman-Harris window | Each mode against its formula; in double precision, the channels agree with `scipy.signal.welch` to about $10^{-10}$ and the cross-spectrum of a pair with `scipy.signal.csd` to $1.7 \times 10^{-13}$; holding, the hop rule and the equivalent count of the exponential average as their checks require |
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

## 20. Feature parity with the established programs

The program is meant to replace the established sound-card analysers, not only to add a pulse-height analyser. The
plan therefore needs three things: the list of what those programs measure, the state of each measurement here, and an
order in which to build the rest. The MCA is one track of that work, beside an analyser track that reaches the other
programs' features. This section gives the list in Figure 17 and Table 29, the common requirements behind most of its
rows, and the proposed tracks in Figure 18 and Table 30; Section 21 works out the distortion and noise measurements in
detail.

**The programs compared.** The comparison covers 16 programs in four groups. The first are the four analysers
that the survey read in full: Visual Analyser 27.06 [M1], ARTA, STEPS and LIMP 1.9.8 [M2; M3; M4], Daqarta 12.0.0 [M5]
and REW 5.31.3 with the 5.40 beta [M6; M7; M8]. Then come five commercial or freeware programs, SIGVIEW 9.1 [M9],
SpectraPLUS-SC 5.3.3.5 [M10], Multi-Instrument 3.9.17 [M11], Smaart 9.6 [M12] and RightMark Audio Analyzer 6.4.5
[M13]; two hobby programs and one application of dedicated analyser hardware, Spectrum Lab 3.1 [M14], Soundcard
Oscilloscope 1.47 [M15] and the QA40x application 1.224 [M16]; and four open-source programs, Open Sound Meter 1.5.2
[M17], Friture 0.54 [M18], HiFiScan 1.5.2 [M19] and MATAA [M20]. Each was read from its own documentation, or its
source code for the open programs, on 7 December 2026. A feature counts as offered when that documentation describes
it. A feature that a program offers only partly, indirectly (for example as a macro rather than a built-in
measurement) or only in a paid edition is marked as partly offered. A feature the documentation does not mention is
marked as absent, which may understate a program. The sound-card MCAs are left out of the matrix, because the MCA has
its own track.

![Figure 17](figures/framework_feature_parity.png)

*Figure 17. The 67 features of 16 established programs and of HP's dynamic signal analysers, by area, with the state
of each in this program as committed up to the calibration of Section 29, the persistence's frame-rate work, the
engine's directory withdrawal (performance_review.md), the histogram of the samples (Section 42), the harmonics from a
synchronised sweep (Section 46), room-acoustic parameters from an impulse response (Section 47), short arbitrary
waveforms, file playback from disk and the J-test (Section 48), loudspeaker Thiele–Small parameters (Section 49) and
the eight additions of Section 51 (two-input correlation, clipped-frame rejection, band power, spectrogram slices,
pulse measurements, Nyquist and Nichols plots, a stored FRA response with difference and ratio, and FRA limit lines):
built and offered to the user (a feature built in part counts
as built, with what is left named in Table 29), present in the engine as code but not yet offered, or still to build. The columns are grouped as in the text: the four programs surveyed in full,
five commercial or freeware programs, two hobby programs and one analyser application, four open-source programs,
and one column for HP's six analysers from the 3561A to the 35670A, each row taking the best of them (Section 25).
Eight rows came from the analysers: the histogram of the samples, demodulation, order tracking, the stepped sine
with automatic resolution, curve fitting, the gain and phase margin, math on traces and limit lines. The marks
follow the documentation cited in Table 29 [M1–M20] and, for the analysers, their manuals, data sheets and
catalogues [H1–H11]. Data: `scripts_archive/parity_data.py`; drawing: `scripts_archive/fig_parity_distortion.py`.*

**Where the program stands.** Figure 17 shows the result. Of the 67 features, 54 are built and offered to the user.
The main page gives the oscilloscope with its measurements on the trace (including IEEE 181 pulse parameters, Section 51.5),
the frequency from its crossings and its persistence, the averaged spectrum with fractional-octave bands, band power
(Section 51.3), clipped-frame rejection (Section 51.2) and two-input correlation against lag (Section 51.1), and the
spectrogram with spectrum and time slices at the cursor (Section 51.4). The generator page offers
waveforms and noise, sweeps, multitones and periodic noise, maximum-length sequences, short arbitrary waveforms from
files, recordings, text or presets (Section 48), long files and recordings played from disk with two or more files
kept sample-aligned (Section 48.2), the J-test in 16 and 24 bits (Section 48.3), bursts and a tone locked to an FFT
bin. The gateway's measurements give THD and harmonic levels, THD+N, SNR, SINAD and ENOB, the dynamic range with a
$-60$ dBFS tone, intermodulation by the modulation and difference-frequency methods, multitone distortion and noise,
and the crosstalk between channels (interface note, Section 18). The frequency-response page measures stepped-sine
responses with distortion against frequency, and impulse responses from sweeps, periodic noise and maximum-length
sequences, against a second channel with its coherence, with the harmonics' levels against frequency from a
synchronised sweep (Section 46) and ISO 3382 room-acoustic parameters and Schroeder decay curves from any complete
impulse response (Section 47); it gates the impulse response, shows the phase, smooths the
magnitude in fractional octaves, and exports CSV and WAV files; it also reads a loop's gain and phase margins and the
group delay off a response, draws Nyquist and Nichols loop plots (Section 51.6), stores a response for overlay,
difference or ratio and checks upper and lower CSV limit lines with pass or fail (Section 51.7), and sweeps the test tone's level for distortion against level (Section 28). The Impedance
page measures an impedance against a reference resistor, with the series and parallel component values and loudspeaker
Thiele–Small parameter extraction (Section 49), and the
Filters page sets a high-pass and a low-pass ahead of the measurements (Section 27). The Calibration page turns full
scale into volts per input and output, into pascals with a calibrator or a microphone's sensitivity and correction
file, and compensates the interface's loopback curve (Section 29). The recorder records the input and the output from
the page, from up to the ring's length in the past, and exports WAV or RF64 files (interface note, Section 15.5). The
Meters page gives the true-RMS voltmeter, the sound level meter, the harmonic readings (Sections 23 and 26) and the
histogram of the samples with their statistics (Section 42), and the lock-in's demodulators analyse the input at chosen frequencies and give the amplitude and phase against time, which
demodulates a carrier in amplitude and in phase (Section 22); the Lock-in page also measures the delay from the output
to the input with a noise burst. The capture's gap records report lost input buffers, and the test source simulates an
input. Another 1 exists in the engine as code but is not yet offered, because no command or page reaches it: the
automation interface that scripts could use. The remaining 12 are still to build.
Half of the 16 programs or more offer 38 of the features, at least in part; at least three of the four programs surveyed
in full offer 37. Those are the core of parity. Two features appear in none of the 16, the pulse-height spectrum and
the gain and phase margin of a loop, which is built here (Section 28), and one in a single program, the dynamic range
measured with a $-60$ dBFS tone in RightMark. HP's analysers, in the last column, offer 31 of the 67 features fully and
17 in part; Section 25 compares them with the program. Four of the 16 report lost input buffers (Multi-Instrument,
Spectrum Lab, the QA40x application and Friture) and two in part (REW and MATAA); none of them is documented to mark
the loss at its sample index, as this program's capture does.

**The next items.** Ranked by the number of the 16 programs that offer them, a partial offer counted as half, the
features still to build lead with long-term logging with alarms (9.5 of 16), the decay views of a response (6.5)
and automated test runs with reports (6.0). Of the features in the engine, the automation interface (10.0) needs
commands and pages; short arbitrary waveforms, file playback from disk and the J-test are built (Section 48), and
stored-response math and CSV limit lines on the FRA page are built in part (Section 51.7). Dither, the part of the
test signals' row still open, belongs to the output's conversion to the device's word length. The remaining parts of rows counted as built are a zoom FFT, AM and FM in the
generator, dither on the output, general trace arithmetic and spectrum limit lines, the minimum phase of a response, the analysis of a recording through the
measurements, and the import of FRD and ZMA files.

Table 29 cites the place in the documentation for the four programs surveyed in full. The marks of the other twelve
rest on their own documentation [M9–M20], cited at page or section in the research records
`../research_records/sigview_findings.md`, `commercial_analysers_findings.md`, `speclab_scope_qa40x_findings.md` and
`open_source_analysers_findings.md`, and are listed by program in `scripts_archive/parity_data.py`. The analysers'
column rests on their manuals, data sheets and catalogues [H1–H11], cited by page in
`research_records/hp_dsa_findings.md`, and the eight rows they added were marked for the 16 programs in
`research_records/dsa_rows_findings.md`.

*Table 29. The features of the established programs, the programs among the four surveyed in full that offer them
with the place in their documentation, and the state of each feature in this program. "Partly" means partly, indirectly or in a paid tier.
Pages of [M1] are named after `https://www.sillanumsoft.org/en/`, topics of [M5] by their file name under
`https://www.daqarta.com/`, and pages of [M6] by their file name under the help's `html/` folder.*

| Feature | Offered by | Here | Builds on |
|---|---|---|---|
| **Live instruments** | | | |
| Oscilloscope with trigger | VA [M1, oscilloscope]; Daqarta [M5, dw_trig, dw_0tdd]; REW [M6, scope.html] | Built | `src/trigger.cpp`, `src/live.cpp`, the page |
| Measurements on the trace (frequency, RMS, peak to peak, crest factor) | VA [M1, oscilloscope]; partly Daqarta, as cursor readouts and a macro [M5, dw_000r, dw_0o0h]; partly REW, as cursors and a math channel [M6, scope.html] | Built | `frontend/scm_client/measure.py` (interface note, Section 18) |
| Averaged FFT spectrum with a choice of windows | VA [M1, spectrum]; ARTA [M2, §2, pp. 26–33]; Daqarta [M5, dw_0sff]; REW [M6, spectrum.html] | Built | `src/spectrum.cpp` |
| Fractional-octave bands | VA, 1/1 to 1/24 octave [M1, spectrum]; ARTA [M2, §4.1, p. 66]; REW, 1/1 to 1/48 octave [M6, spectrum.html] | Built | The live spectrum's bands, `frontend/scm_client/processing.py` |
| Zoom FFT or analysis at chosen frequencies | VA, a zoom FFT and a Goertzel filter bank [M1, spectrum, custom-spectrum]; partly Daqarta, by decimation [M5, dw_0x0s] | Built, at chosen frequencies | The lock-in's demodulators (Section 22) and the meters' harmonic readings (Section 26); a zoom FFT to add |
| Spectrogram or waterfall | VA [M1, spectrum]; partly ARTA, of an impulse response [M2, §6]; Daqarta [M5, dw_00mm]; REW [M6, spectrum.html] | Built | The gateway's spectrogram rows, the page |
| Frequency counter | VA [M1, oscilloscope]; Daqarta, reciprocal with interpolated crossings [M5, dw_kk00, dw_kk0f]; REW, reciprocal [M7] | Built | Interpolated crossings in `frontend/scm_client/measure.py` (interface note, Section 18) |
| True-RMS voltmeter | VA [M1, calibration]; ARTA [M2, §§9.2–9.6]; Daqarta [M5, dw_ll0m]; partly REW, as level meters [M8, slide 12] | Built | `src/meters.cpp`, the Meters page (Section 23), in V, dBV or dBu with the calibration (Section 29) |
| Sound level meter with A, C and Z weighting | VA [M1, level-meter]; ARTA [M2, §9.2, p. 170]; Daqarta [M5, dw_ll11]; REW [M6, splmeter.html] | Built | `src/meters.cpp`, the Meters page (Section 23), in dB SPL with the microphone's calibration (Section 29) |
| Histogram of the samples | Daqarta [M5, dw_0vhh]; partly VA, histograms of readings [M1, uncertainty] | Built | The gateway's own reader of every sample, the Meters page (Section 42) |
| AM, FM and PM demodulation | Partly Daqarta, an envelope and a phase plotter [M5, dw_0xpp, dw_0o0p] | Built, AM and PM | The lock-in's amplitude and phase against time (Section 22); FM only as the PLL's frequency |
| Order tracking with a tachometer | Partly Daqarta, an RPM counter and a CPM axis [M5, dw_kkrr, dw_0xcc] | To build | A tachometer channel and resampling against it |
| **Generator** | | | |
| Standard waveforms and noise | VA [M1, generator]; ARTA [M2, §2, pp. 26–27]; Daqarta [M5, dw_0gii]; REW [M6, siggen.html] | Built | The generator page, `frontend/web/generator.html` |
| Sweeps | VA [M1, generator]; ARTA [M2, §5, p. 83]; Daqarta [M5, dw_0gii]; REW [M6, siggen.html] | Built | The generator page |
| Multitone and periodic noise | VA [M1, generator]; ARTA [M2, §2.7, p. 45]; partly Daqarta, as a stimulus of any spectrum [M5, dw_0akk]; REW [M6, siggen.html] | Built | The generator page |
| Maximum-length sequence | ARTA [M2, §5, p. 86] | Built | The generator page |
| Arbitrary waveform from a file or a table | VA [M1, generator]; Daqarta [M5, dw_0gii] | Built, short tables | Section 48: `CMD_TABLE_LOAD`, `SRK_TABLE` (harmonic cycle, native loop and one-shot, WAV/RF64/CSV/recordings); streaming playback ring for long files planned in Section 48.2 |
| Modulation and bursts | Partly VA, amplitude modulation [M1, generator]; Daqarta [M5, dw_0gii]; partly REW, tone bursts [M6, siggen.html] | Built, bursts | The generator page's bursts (interface note, `source` with `burst`); AM and FM to build |
| Tone locked to an FFT bin | Partly VA, in the impedance meter [M1, zrlc]; Daqarta [M5, dw_0d0t]; REW [M6, siggen.html] | Built | The tone's lock to the spectrum's bins, main and generator pages |
| Dither and test signals (J-test, jitter) | VA, dither [M1, generator]; ARTA, dither and a jitter signal [M2, §2, pp. 26–27]; partly Daqarta, fewer output bits [M5, dw_0gbb]; REW, J-test [M6, siggen.html] | Built in part: the J-test, 16 and 24 bit, exact at its word length (Section 48.3); dither on the output to build | `gateway/src/arb_table.cpp` (the presets), the short tables of Section 48.1 |
| **Distortion and noise** | | | |
| THD and harmonic levels | VA [M1, distortion]; ARTA [M2, §2, p. 32]; Daqarta [M5, dw_0d0t]; REW [M6, spectrum.html] | Built | `frontend/scm_client/measure.py` (interface note, Section 18) |
| THD+N | As for THD | Built | `frontend/scm_client/measure.py` (interface note, Section 18) |
| SNR, SINAD, ENOB and noise level | Partly ARTA, the noise floor [M2, §4.2, p. 68]; REW [M6, spectrum.html] | Built | `frontend/scm_client/measure.py` (interface note, Section 18), also A-weighted |
| Dynamic range with a $-60$ dBFS tone | None of the four | Built | `frontend/scm_client/measure.py` (interface note, Section 18), flat and A-weighted |
| Intermodulation: SMPTE and DIN | VA [M1, distortion]; ARTA [M2, pp. 48–50]; Daqarta [M5, dw_0d0d]; REW [M6, spectrum.html] | Built | `intermod` in `frontend/scm_client/measure.py` (interface note, Section 18) |
| Intermodulation: CCIF, DFD and MD | Partly VA, presets for viewing only [M1, distortion]; ARTA [M2, pp. 48–50]; Daqarta, CCIF [M5, dw_0d0d]; REW [M6, spectrum.html] | Built | `intermod` in `frontend/scm_client/measure.py` (interface note, Section 18) |
| Dynamic intermodulation (DIM) | ARTA [M2, p. 50]; REW, 5.40 beta [M6, spectrum.html] | To build | Section 21 |
| Multitone TD+N | ARTA [M2, pp. 50–53]; REW [M6, spectrum.html] | Built | `meas_multitone_tdn` in `gateway/src/measure.cpp` (interface note, Section 18) |
| Distortion against frequency, stepped | VA, THD sweeps [M1, distortion]; STEPS [M3, p. 6]; REW [M6, spectrum.html] | Built | The frequency-response page's distortion plot, with `fra_stepped_point` |
| Harmonic responses from a sweep | ARTA [M2, §6.1.8, pp. 104–107]; REW [M6, graph_distortion.html] | Built | The FRA page's synchronised sweep: the engine keeps the harmonics' responses, the gateway reads their levels and noise floors against frequency, the Distortion plot draws them (Section 46). The sweeper's harmonics are stepped (the rows on distortion against frequency and level) |
| Distortion against level | STEPS [M3, §3.4, pp. 44–45]; REW [M6, spectrum.html] | Built | The frequency-response page's level sweep, `frontend/scm_client/levelsweep.py` (Section 28) |
| Crosstalk between channels | None of the four | Built | `meas_crosstalk` in `gateway/src/measure.cpp` (interface note, Section 18) |
| **Frequency and impulse response** | | | |
| Impulse response from a logarithmic sweep | VA [M1, frequency-response]; ARTA [M2, §5, p. 83]; REW [M6, makingmeasurements.html] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp` |
| Transfer function against a reference channel, with coherence | Partly VA, a stored calibration of the card's own path [M1, frequency-response]; ARTA [M2, §3.1–3.2, pp. 59–60]; partly Daqarta, the loopback as a timing aid [M5, dw_0u0d]; REW, loopback timing reference and cross-correlation averaging [M6, makingmeasurements.html, spectrum.html] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp`, two channels |
| Stepped-sine response | STEPS [M3, §1.3, p. 5]; Daqarta [M5, dw_0akk]; REW [M6, spectrum.html] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp` |
| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | To build | `src/fra_run.cpp` |
| Response to noise or periodic noise | VA [M1, frequency-response]; ARTA [M2, §4.1, p. 64]; Daqarta [M5, dw_0aww]; REW [M6, spectrum.html] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp`, periodic white, pink or speech-shaped noise |
| Response to a maximum-length sequence | ARTA [M2, §5, p. 86] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp` |
| Windows, minimum phase, group delay | Partly VA, gating [M1, frequency-response]; ARTA [M2, §6, pp. 93–96]; REW [M6, analysis.html, minimumphase.html, graph_groupdelay.html] | Built | The frequency-response page, `frontend/web/fra.html`, with `src/fra_run.cpp`: gate, phase and group delay (Section 28); minimum phase to add |
| Fractional-octave smoothing | ARTA [M2, §4.1, p. 66]; REW [M6, analysis.html] | Built | The frequency-response page's smoothing, `frontend/web/fra.js` |
| Decay views (waterfall, spectral and burst decay) | Partly VA [M1, frequency-response]; ARTA [M2, §6]; REW [M6, graph_csd.html, graph_waterfall.html] | To build | Windowed responses |
| Clock-drift correction between two devices | Partly Daqarta, a fixed duplex delay [M5, dw_0udd]; REW [M6, analysis.html] | To build | The recorded reference of Figure 12 |
| Loopback calibration of the interface | VA, an ESS calibration through a cable [M1, frequency-response]; partly ARTA, which cancels it in the ratio [M2, §3.1]; partly Daqarta, gain steps and delay only [M5, dw_0uoo]; REW [M6, calfiles.html] | Built | Section 29: the loopback curve given to the input and compensated by its equaliser |
| Curve fit and pole-zero synthesis | Daqarta, a response from poles and zeros [M5, dw_0o0q]; REW, modal analysis and a pole-zero plot [M6, eqwindow.html]; partly VA, a proposal of parametric filters [M1, equalization] | To build | The frequency-response page |
| Gain and phase margin of a loop | None of the four | Built | The frequency-response page, `frontend/web/fra_math.js` (Section 28) |
| **Impedance** | | | |
| Impedance with a reference resistor and calibration | VA [M1, zrlc]; LIMP [M4, §2.1, p. 4; §4.7, pp. 27–28]; Daqarta [M5, dw_0o0z]; REW [M6, impedancemeasurement.html] | Built | The Impedance page, `frontend/scm_client/impedance.py`, on the stepped sine |
| Component values (L, C, Q, D) | VA [M1, zrlc]; partly LIMP [M4, §6, p. 44]; Daqarta [M5, dw_0o0z]; partly REW, model fits [M6, impedancemeasurement.html] | Built | The Impedance page's series and parallel values, `frontend/scm_client/impedance.py` |
| Loudspeaker Thiele–Small parameters | LIMP [M4, pp. 33–36]; REW [M6, thielesmall.html] | Built | Section 49: free-air, added-mass and closed-box T/S extraction (LR-2 complex model fit and 3-point) on `/impedance`, `gateway/src/ts_params.cpp` |
| **Acoustics** | | | |
| Microphone correction and SPL calibration | VA [M1, calibration]; ARTA [M2, pp. 21–22]; Daqarta [M5, dw_00uu]; REW [M6, calfiles.html] | Built | Section 29: the calibrator or the sensitivity, the correction file's equaliser |
| Room parameters (ISO 3382) | ARTA [M2, §7]; REW [M6, graph_rt60.html] | Built | Section 47: octave bands, Lundeby truncation, Schroeder decay, EDT, T20, T30, C50, C80, D50, Ts |
| Speech intelligibility (STI) | ARTA [M2, §8]; partly REW, Pro only [M6, sti.html] | To build | Impulse responses |
| Equaliser design | VA [M1, equalization]; REW [M6, eqwindow.html] | To build | Frequency responses |
| Directivity and polar plots | ARTA [M2, §9.1] | To build | Frequency responses |
| **Calibration, data and automation** | | | |
| Calibration in volts, per input and output | VA [M1, calibration]; ARTA [M2, §1.5, pp. 19–21]; Daqarta [M5, dw_00uu]; REW [M6, inputcal.html, calfiles.html] | Built | Section 29, the Calibration page |
| Recording and offline analysis | VA [M1, recorder]; partly ARTA, time records [M2, §4.6]; Daqarta [M5, dw_0fdd]; REW [M6, offlinemeasurements.html] | Built | The recorder and the Record panel (interface note, Section 15.5); the analysis of a recording to add |
| Export and import of results | VA [M1, frequency-response]; ARTA [M2, §4.6, pp. 76–79]; Daqarta [M5, dw_0ftt, dw_0foo]; REW [M6, file.html, dataimport.html] | Built | CSV and WAV export of responses; import to add |
| Automation interface | Daqarta, macros and remote control [M5, dw_oooo, dw_oo0k]; partly REW, sweeps need Pro [M6, api.html] | In the engine | The command ring and the Python package; few commands yet |
| Simulated input | VA [M1, uncertainty] | Built | The test source |
| Uncertainty estimates | VA [M1, uncertainty] | To build | |
| Pulse-height spectrum | None of the four | To build | The MCA track |
| **Robustness, processing and test runs** | | | |
| Reports lost input buffers | Partly REW, which takes a clock adjustment above 250 ppm as a sign of dropouts [M6, analysis.html] | Built | Gap records and events of the capture (Section 4) |
| Digital filters on the signal | VA [M1, filters] | Built | The input filter and the Filters page (Section 27) |
| Math on traces and user functions | VA, channel combinations [M1, uncertainty]; ARTA, arithmetic on overlays [M2, §6.1.5, p. 102]; Daqarta [M5, dw_0o0d, dw_0omm]; REW, trace arithmetic [M6, arithmetic.html] | Built in part: stored response overlay, difference (dB) and ratio on the FRA page (Section 51.7); general trace arithmetic and user functions to build | `frontend/web/fra.js` |
| Delay finder between two signals | Partly VA, a normalised cross-correlation [M1, spectrum]; ARTA [M2, §4.5, p. 75]; partly Daqarta, a calibrated duplex delay [M5, dw_0udd]; REW [M6, makingmeasurements.html, graph_allspl.html] | Built: output to input on the Lock-in page (`delta`, `src/xcorr.cpp`), and two-input correlation against lag (plain and phase-transformed) on the main page (Section 51.1) | `engine/src/spectrum.cpp`, `gateway/src/measure.cpp`, `frontend/web/app.js` |
| Long-term logging with alarms | VA [M1, recorder]; partly ARTA, SPL logging [M2, §9.2, p. 170]; Daqarta [M5, dw_oojj]; partly REW, the SPL logger [M6, splmeter.html] | To build | The recorder, the results mapping |
| Limit lines and pass/fail | Daqarta, spectrum limits [M5, dw_0sll]; partly VA, alarms on readings [M1, neural-analyser]; partly REW, through its API [M6, api.html] | Built in part: CSV upper and lower limit lines with failing points circled and pass/fail verdict on the FRA magnitude (Section 51.7); spectrum limits to build | `frontend/web/fra.js` |
| Automated test runs and reports | Partly Daqarta, macros [M5, dw_oooo]; partly REW, through its API [M6, api.html] | To build | The command ring; Section 21 for the interface test |

**What most rows need first.** Three requirements recur in every program and stand behind most rows of Table 29, so
they come before the measurements themselves.

1. **Calibration in volts.** Every one of the four programs maps digital full scale to volts for each input and output
   [M1, calibration; M2, §1.5, pp. 19–21; M5, dw_00uu; M6, inputcal.html]. ARTA's manual notes that its calibration
   holds only while the mixer controls stay untouched [M2, §1.5, pp. 19–21], so the calibration belongs to an
   interface, a channel, a sample rate and a gain setting together, and is stored with those.
2. **A measurement as a record.** A frequency response, an impedance curve or a distortion sweep is a stimulus
   programme, the response captured at known indices, the analysis and its result, kept so that it can be overlaid,
   compared, exported and analysed again. REW keeps such records in a list [M6, file.html] and ARTA in its `.pir`
   files [M2, §4.6.1, pp. 76–77]. Here the output ring already holds the exact stimulus (Section 18), so a measurement
   record needs only the two index ranges, the settings and the result; with the recorder it can also keep the raw
   frames.
3. **Exchange formats.** Frequency responses travel as FRD text, impedances as ZMA text and impulse responses as WAV
   files between all of these programs [M2, §4.6.2, p. 78; M6, file.html, dataimport.html]. Writing and reading them
   lets the program's results be checked in REW or ARTA, and lets the user carry old measurements over.

**The order of work, in tracks.** Steps 1 to 5 of Table 16 build the engine, its capture and output, and the reading
of its shared memory; most of that exists (Sections 16 to 19). From there the work splits into three tracks
(Figure 18, Table 30): a common base that every measurement needs, the analyser track that reaches parity, and the MCA
track. Within the analyser track the foundations of the list above come first. Distortion and noise follow, because
they are the standard test of an interface or an amplifier and need little more than the generator and the spectrum
that exist; the meters, the responses, the impedance and the acoustic tools come after. The two tracks touch different
files, so they can be worked on side by side once the common base and the foundations exist.

![Figure 18](figures/framework_tracks.png)

*Figure 18. The proposed tracks of work after step 5 of Table 16: a common base, then the analyser track and the MCA
track. Each block is a step of Table 30; an arrow means that a step builds on the one before it. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

*Table 30. The proposed steps of the three tracks, with what each builds on and when it is done.*

| Step | Track | Content | Builds on | Done when |
|---|---|---|---|---|
| C1. Recorder | Common | The recorder thread, the recording files with the block log and the sidecar, recordings that start in the past, and a replay that feeds a recording to the same processing as live data | `src/ring.h` (refusal and gap filling); the decisions of Table 17 on the sample and recording formats | The stalled-recorder check passes, and a recording replayed gives the live results |
| C2. Commands | Common | Listing and querying devices, opening, starting, stopping and closing streams, recording and marks (Table 9), and commands for every generator source | The command ring (`notes/framework/interfaces.md`) | Every command works from the Python package |
| C3. Robustness | Common | The watchdog, the capture margin, the stalled-capture test and reopening after a device is lost (Section 17) | C2 | The stalled-capture and device-lost checks of Table 15 pass |
| C4. USB interface | Common | A gapless run of hours and the loopback through a cable on a USB audio interface | C3; an interface and a cable | $\Delta$ stays constant over hours and across restarts (Section 18) |
| A1. Foundations | Analyser | Calibration in volts per input and output, measurement records, export and import of FRD, ZMA, WAV and CSV | C2 | A sine of known voltage reads its value; an exported response opens in REW and ARTA with the same values |
| A2. Meters | Analyser | Voltmeter, frequency counter, measurements on the trace, fractional-octave bands, sound level meter with A, C and Z weighting | A1; `src/spectrum.cpp`, `src/trigger.cpp` | Each meter reads a synthetic signal of known value within its stated tolerance |
| A3. Distortion and noise | Analyser | The measurements of Section 21 | A1; `src/generator.cpp`, `src/spectrum.cpp`, `src/fra.cpp` | The checks of Section 21 pass on synthetic signals and on the loopback |
| A4. Responses | Analyser | Sweep, reference channel, stepped sine, periodic noise and MLS responses; windows, smoothing, minimum phase, group delay and decay views; loopback calibration; drift correction for two devices | A1; `src/fra.cpp`, `src/xspectrum.cpp` | Each method returns the response of a known digital filter, and two methods agree on the loopback |
| A5. Impedance and acoustics | Analyser | Impedance with calibration, component values and Thiele–Small parameters; microphone correction, SPL calibration, room parameters, STI, equaliser design and directivity | A4 | Known resistor and capacitor networks read within their tolerance; reverberation times of synthetic decays are recovered |
| M1. Pulser source | MCA | A generator source of exponential-tail pulses with random arrival times and known heights, every frame a function of its index | C2; `src/generator.cpp` | The pulses' heights and arrival rate equal the programmed ones |
| M2. MCA in Python | MCA | Pole-zero correction, trapezoidal shaping, baseline, pile-up rejection, live time and the histogram, on recordings | C1, M1 | Replay equivalence holds; resolution and throughput match their models on the pulser |
| M3. MCA view | MCA | Histogram, regions, count rate and dead time, rejection counters and a pulse viewer in the page | M2 | The end-to-end check on the pulser passes |
| M4. Bench tests | MCA | Gapless capture, the step response, the noise at the chosen shaping, gain against temperature and time, and linearity, with a detector or a pulser | C4, M2 | Each test leaves its record |
| M5. Native port | MCA | The settled parts of M2 in the engine | M4 | Each port matches its Python reference on recordings |

**What this section leaves to the user.** Table 31 lists the choices that change what is built; none of them changes
the structure of Sections 2 to 19.

*Table 31. Decisions for the parity work.*

| Decision | Cases | Consequence |
|---|---|---|
| Scope of parity | Every row of Table 29; or the rows that at least three programs offer (32 rows) first and the rest later; or leave out the acoustic tools that only one or two programs offer (room parameters, STI, equaliser design, directivity) | The first is the full replacement; the second reaches the core sooner; the third keeps the program an electronics instrument |
| Where a measurement computes | In the engine, with the Python code as the reference for checks, as Section 19 decided for the scope and the spectrum; or in Python, as Section 1 first planned | The engine serves the page, recordings and scripts with one implementation; Python is faster to write and to change |
| Order of the tracks | The analyser and the MCA side by side after C2 and A1; or one before the other | Side by side needs two owners of separate files (interface note, Section 1) |
| Exchange formats first | FRD, ZMA, WAV and CSV; also ARTA's documented `.pir` [M2, §4.6.1, pp. 76–77]; REW's `.mdat` is undocumented [M6, file.html] | Which programs' files can be read and written |
| Interface for scripts | The Python package over the command ring only; or also a local HTTP interface, as REW offers on port 4735 [M6, api.html] | An HTTP interface serves any language, but must stay on 127.0.0.1 and needs its own access rule |

## 21. Distortion and noise measurements

Distortion and noise figures are how an audio interface, an amplifier or a converter is compared with another, and
every one of the four established programs offers them (Table 29). They are also where a sound-card program meets its
own limits: the figures of a good interface lie near $-110$ dB, so the analysis must add nothing above that, and the
interface's own distortion is part of every measurement. This program has an advantage the others lack in this
respect: the generator and the capture share the interface's clock, and every output and input frame has an exact
index (Sections 4 and 18), so the stimulus can be placed exactly on the analysis grid. This section defines the
figures, derives the floor that the analysis sets, compares the ways to estimate them, and lists what exists, what is
to build and what the user decides.

**The figures.** A tone of frequency $f_0$ through a device under test comes back as

$$
y(t) = A_1 \cos(2\pi f_0 t + \varphi_1) + \sum_{k=2}^{K} A_k \cos(2\pi k f_0 t + \varphi_k) + n(t), \tag{17}
$$

with $A_1$ the amplitude of the fundamental, $A_k$ that of harmonic $k$ up to the highest harmonic $K$ counted, and
$n(t)$ the noise and every other component. The total harmonic distortion is

$$
\mathrm{THD}_F = \frac{\sqrt{\sum_{k=2}^{K} A_k^2}}{A_1}, \tag{18}
$$

relative to the fundamental, or $\mathrm{THD}_R$ relative to the root-mean-square value of fundamental and harmonics
together, $\mathrm{THD}_R = \mathrm{THD}_F/\sqrt{1 + \mathrm{THD}_F^2}$; IEEE 1241 uses the first [A1, §8.8.1, p. 51], and ARTA offers both [M2, §2.2, pp. 32–33]. The two differ by a factor
$1/\sqrt{1 + 0.01^2} = 0.99995$ at 1 % and $1/\sqrt{1 + 0.1^2} = 0.995$ at 10 %, so the choice matters only for a
device driven into clipping. THD plus noise, THD+N, replaces the harmonics by everything except the fundamental within
a measurement band $[f_\mathrm{lo}, f_\mathrm{hi}]$:

$$
\mathrm{THD{+}N} = \sqrt{\frac{P_\mathrm{band} - P_1}{P_1}}, \tag{19}
$$

with $P_\mathrm{band}$ the power of $y$ in the band and $P_1 = A_1^2/2$ that of the fundamental [A1, §9.2, pp. 65–66; A2, p. 3]. The
signal-to-noise-and-distortion ratio is the same quantity inverted and in decibels,
$\mathrm{SINAD} = -20 \log_{10} \mathrm{THD{+}N}$, and the signal-to-noise ratio SNR leaves the harmonics out of the
denominator as well [A2, pp. 5–6; A3, p. 116]. An ideal converter of $B$ bits sets a floor to all of these: its quantisation step is
$q = 2 V_\mathrm{FS}/2^{B}$ for a full scale of $\pm V_\mathrm{FS}$, its quantisation noise has the power $q^2/12$, and a
full-scale sine has the power $V_\mathrm{FS}^2/2$, so

$$
\mathrm{SNR}_\mathrm{ideal} = 10 \log_{10} \frac{V_\mathrm{FS}^2/2}{q^2/12} = 10 \log_{10}\!\left(\tfrac{3}{2}\,2^{2B}\right) = 6.02\,B + 1.76\ \mathrm{dB}, \tag{20}
$$

98.09 dB for 16 bits and 146.26 dB for 24 bits. Turned around, a measured SINAD gives the effective number of bits,

$$
\mathrm{ENOB} = \frac{\mathrm{SINAD} - 1.76\ \mathrm{dB}}{6.02\ \mathrm{dB}}, \tag{21}
$$

so that an interface with a SINAD of 110 dB has $(110 - 1.76)/6.02 = 18.0$ effective bits [A2, equation 1, p. 5; A1, §9.4, equation 71, p. 67]. The script
`scripts_archive/distortion_floor.py` checks Eq. (20) against the quantisation noise $q/\sqrt{12}$.

**Tones on bin centres.** A record of $N$ frames analysed by an FFT sees a tone without leakage when the tone makes a
whole number $k_0$ of periods in the record, that is when it lies on a bin centre,

$$
f_0 = \frac{k_0 f_s}{N}, \tag{22}
$$

with $f_s$ the sample rate. The generator makes this exact. Its tone is a 64-bit phase accumulator advanced by
$D = f_0\,2^{64}/f_s$ per frame (Section 10), and with Eq. (22) that is $D = k_0\,2^{64}/N$, an integer whenever $N$ is
a power of two, so the generated tone has exactly $k_0$ periods in every $N$ consecutive frames. The capture runs from
the same clock, which the output tests confirmed to 0.05 ppm (Section 18), so the recorded tone lies on the same bin
centre, and any $N$ consecutive input frames hold exactly $k_0$ of its periods after the device has settled. The
standard test frequency of 997 Hz [A7, p. 21; A10, p. 18] becomes $k_0 = 1361$ at $f_s/N = 48\,000/65\,536$ Hz, a tone of 996.826 Hz,
and the same $k_0$ serves at 96 and 192 kHz with $N$ = 131 072 and 262 144; at 44.1 kHz and $N$ = 65 536 it is
$k_0 = 1481$, 996.584 Hz. Both numbers are prime, so the tone passes through $N$ different phases in a record and
exercises many converter codes, the reason a test frequency is chosen with no common factor with the record length [A1, §5.4.1, p. 29].
A tone command should therefore accept the bin number $k_0$ and the record length $N$ and set $D$ as an integer,
rather than a frequency in hertz that is rounded on the way. The tone of exactly 997 Hz is also on a bin centre, of a
record of $f_s$ frames: the 64-bit increment rounded once drifts by $9 \times 10^{-16}$ of a cycle over 48 000 frames,
and the THD+N floor of such a record lies at $-299$ dB (`scripts_archive/distortion_floor.py`). Figure 19 shows the chain.

![Figure 19](figures/framework_distortion_bin_locked.png)

*Figure 19. The chosen chain for the program's own stimuli: the generator places one or more tones on bin centres of
the analysis record (Eq. 22); output and input share the interface's clock, so the recorded tones stay on those
centres; after the device has settled, whole records are analysed by an FFT without a window. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

Two details follow from the bin centres. A harmonic $k$ of a tone on bin $k_0$ lies on bin $k k_0$, or, above half the
sample rate, on its alias $N - k k_0$; but the input converter's decimation filter, fixed digital hardware in the
converter chip, removes everything above its passband (about $0.45 f_s$) before the samples reach the program, so the
harmonics counted are those below that edge, harmonics 2 to 21 of a 1 kHz tone at 48 kHz. And successive records of the same tone are coherent, so their complex spectra can be averaged
with the phase taken from the index: the harmonics keep their value and the noise per bin falls by
$10 \log_{10} M$ for $M$ records, which lets a harmonic be measured below the noise floor of one record. REW offers
coherent averaging for the same purpose [M6, spectrum.html].

**The floor that the analysis sets.** When the tone is not on a bin centre, its power leaks into every bin, and the
window decides how much. Figure 20 shows the THD+N that the estimator of Eq. (19) returns for a pure tone, against the
tone's distance from a bin centre, for the usual windows, with each window's main lobe excluded together with the
fundamental. Table 32 gives the values and the floors set by the number formats.

![Figure 20](figures/framework_leakage_floor.png)

*Figure 20. The THD+N floor of the FFT estimator for a pure full-scale tone near 1 kHz ($f_s$ = 48 kHz,
$N$ = 65 536, band 20 Hz to 20 kHz), against the tone's distance from a bin centre, with the main lobe of each window
excluded; the band marks the distance that a clock difference of 100 ppm gives at 1 kHz (Eq. 23), and the dashed and
dotted lines the floors of ideal 16- and 24-bit converters (Eq. 20). On a bin centre every window lies below
$-250$ dB. Data: `scripts_archive/distortion_floor.py`; drawing: `scripts_archive/fig_parity_distortion.py`.*

A tone on another clock, from an external generator or from a second interface, drifts off the bin centre by

$$
\delta = \frac{\epsilon f_0 N}{f_s} \tag{23}
$$

bins, with $\epsilon$ the fractional difference of the two clocks: $\delta = 10^{-4} \times 1000\ \mathrm{Hz} \times
65\,536 / 48\,000\ \mathrm{Hz} = 0.137$ bins for 100 ppm at 1 kHz. At that distance the rectangular window leaves a
floor of $-16.3$ dB, the Hann window $-42.8$ dB, the 4-term Blackman–Harris window $-94.4$ dB and SciPy's flat-top
window $-87.3$ dB, all above the floor of a good interface. The windows' highest sidelobes, $-13.3$, $-31.5$ and
$-92.0$ dB for the rectangular, Hann and 4-term Blackman–Harris windows [A4, Table 2, p. 29], set these floors. Only the 7-term Blackman–Harris window, whose sidelobes lie
near $-180$ dB, keeps the floor at $-169.1$ dB. REW offers that window and a 9-term window for this reason
[M6, spectrum.html], and the engine's spectrum has used the 7-term window since commit 22c2bce.

*Table 32. The floors that the analysis sets, for a pure full-scale tone near 1 kHz at $f_s$ = 48 kHz and
$N$ = 65 536, band 20 Hz to 20 kHz. Computed by `scripts_archive/distortion_floor.py`; its output is in
`research_records/distortion_floor_output.txt`.*

| Case | Main lobe excluded | Floor on a bin centre | Floor 0.137 bins off (100 ppm) | Floor 0.5 bins off |
|---|---|---|---|---|
| Rectangular window | $\pm 1$ bin | Below $-250$ dB | $-16.3$ dB | $-7.7$ dB |
| Hann window | $\pm 2$ bins | Below $-250$ dB | $-42.8$ dB | $-33.0$ dB |
| 4-term Blackman–Harris window | $\pm 4$ bins | Below $-250$ dB | $-94.4$ dB | $-86.5$ dB |
| SciPy's flat-top window | $\pm 5$ bins | Below $-250$ dB | $-87.3$ dB | $-79.7$ dB |
| 7-term Blackman–Harris window | $\pm 7$ bins | Below $-250$ dB | $-169.1$ dB | $-161.5$ dB |
| Samples rounded to 32-bit float, transform in double precision | $\pm 1$ bin | $-154.5$ dB | | |
| Samples and transform in 32-bit float | $\pm 1$ bin | $-136.7$ dB | | |
| Ideal 24-bit converter (Eq. 20) | | $-146.3$ dB | | |

The last rows decide the arithmetic. The ring's 32-bit float samples cost nothing, since their rounding lies at
$-154.5$ dB, below an ideal 24-bit converter, and codes of up to 24 bits are exact in them anyway (Section 6). A
transform in 32-bit float, however, stops at $-136.7$ dB, which a harmonic measured with coherent averaging can
reach. The spectrum has computed its window, transform and averages in double precision since commit 22c2bce, and the
distortion analysis uses the same path.

**Four ways to estimate, one chosen.** Besides the bin-centred tone with an FFT without a window (Figure 19), three
estimators were considered. A tone on another clock needs a window (Figure 21): the 7-term Blackman–Harris window
reaches far enough (Table 32), but its main lobe of $\pm 7$ bins hides components closer than that to the
fundamental, and its equivalent noise bandwidth raises the noise per bin. A least-squares fit of the fundamental,
whose residual is noise and distortion together (Figure 22), needs no window and serves any tone; with the frequency
known it is a linear fit of three parameters (the cosine and sine amplitudes and the offset), otherwise an iterated
fit of four [A1, §5.3, p. 29; §9.2.1, p. 65]. Visual Analyser computes THD+N this way [M1, distortion]. For a bin-centred tone over whole records
the fit and the FFT bin are the same projection, so the fit adds nothing there; it serves an external tone, and its
residual still needs an FFT to give the harmonics one by one. A notch filter in software, the digital copy of the
analog notch in a hardware analyser (Figure 23), is rejected: in hardware the notch removes the fundamental before
the converter so that the converter's range serves the residual, but after the converter the residual is already
fixed, and a digital notch adds its own settling time and attenuates the components near the tone without lowering
any floor.

![Figure 21](figures/framework_distortion_windowed.png)

*Figure 21. A tone on another clock: an external generator or a second interface drives the device, and the record is
analysed with a 7-term Blackman–Harris window, whose main lobe is excluded with the fundamental (Table 32). Drawing:
`scripts_archive/fig_parity_distortion.py`.*

![Figure 22](figures/framework_distortion_sine_fit.png)

*Figure 22. THD+N from the residual of a sine fit: the fundamental is fitted by least squares and subtracted, and the
residual, limited to the measurement band, gives THD+N and SINAD; the harmonics need an FFT of the residual. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

![Figure 23](figures/framework_distortion_notch.png)

*Figure 23. A software notch filter at the tone followed by the band filter and an RMS value, the design rejected
here. Drawing: `scripts_archive/fig_parity_distortion.py`.*

**Noise, and why THD reads lower than THD+N.** White noise of total power $P_n$ in the band spreads over the
$M_\mathrm{band}$ bins of the band, so one bin holds about $P_n/M_\mathrm{band}$ without a window. THD sums only the
$K - 1$ harmonic bins, so noise alone gives a THD of

$$
\mathrm{THD}_\mathrm{noise} = \mathrm{THD{+}N}\,\sqrt{\frac{K - 1}{M_\mathrm{band}}}, \tag{24}
$$

far below THD+N when the record is long; the same spreading puts the noise floor of a spectrum
$10 \log_{10}(N/2)$ below the total noise [A2, p. 1]. Daqarta's documentation gives a check [M5, dw_0d0t]: a tone locked to bin 21
of a 1024-point record at 48 kHz (984.375 Hz) and measured digitally reads 0.0012 % THD+N and 0.0002 % THD. An ideal
16-bit full-scale tone gives $10^{-98.09/20} = 0.00125$ % by Eq. (20), and Eq. (24) with the 23 harmonics below
24 kHz and the 510 other bins gives $0.00125\ \% \times \sqrt{23/510} = 0.0003$ %, the right size for both published
values.

**Intermodulation and multitone.** Two or more tones expose nonlinearities that one tone hides, and each method in
Table 33 places its tones and reads its products at fixed frequencies. With the tones on bin centres every product
$m f_1 + n f_2$ lies on a bin centre too, so all of them are read without a window. Daqarta's documentation shows what
that is worth: with its tones locked to spectral lines the digital floor of the SMPTE reading falls from 0.1310 % to
0.0019 %, of the DIN reading from 0.1236 % to 0.0017 % and of the CCIF reading from 0.0462 % to 0.0003 % [M5,
dw_0d0d]. Figure 24 shows the tones and the products each method reads, for a test nonlinearity
$y = x + 10^{-3} x^2 + 10^{-3} x^3$. For SMPTE, the root-sum-square of the four sidebands over the upper tone reads
0.1318 % from the FFT and 0.1318 % from the analytic products, $10^{-3} A_1 A_2$ at $f_2 \pm f_1$ and
$\tfrac34\,10^{-3} A_1^2 A_2$ at $f_2 \pm 2 f_1$ (`scripts_archive/distortion_floor.py`).

*Table 33. The intermodulation and multitone methods, with the tones, the products read and the figure reported. The
standards themselves (SMPTE RP120, DIN 45403, IEC 60268-3, AES17) were not read; the definitions come from the
sources given.*

| Method | Tones | Products read | Figure | Sources |
|---|---|---|---|---|
| SMPTE | 60 Hz and 7 kHz, amplitudes 4:1 | $f_2 \pm f_1$, $f_2 \pm 2 f_1$ | Root-sum-square of the sidebands over the upper tone | [A3, pp. 36–38; A7, §5.3, p. 18] |
| DIN | 250 Hz and 8 kHz (also 70 Hz and 7 kHz), 4:1 | As SMPTE | As SMPTE; ARTA adds the upper and lower sideband amplitudes of each order before the root-sum-square [M2, §2.8.1, p. 49] | [A3, pp. 36–38] |
| AES17 modulation distortion | 41 Hz and 7993 Hz, 4:1, full scale | As SMPTE | As SMPTE | [A7, p. 18; A10, p. 21] |
| CCIF twin tone (difference-frequency distortion) | 19 and 20 kHz, 1:1 (13 and 14 kHz for systems limited to 15 kHz) | $d_2$ at $f_2 - f_1$; $d_3$ at $2f_1 - f_2$ and $2f_2 - f_1$ | $d_2$ over the sum of the two tones' amplitudes; $d_3$ adds the two third-order products | [A3, pp. 38–40; M2, p. 49; A7, §5.4, p. 19] |
| AES17 difference-frequency distortion | 18 and 20 kHz, 1:1, peak $-1$ dBFS | 2 kHz; 16 and 22 kHz | Root-sum-square of the second- and third-order products, in dBFS | [A10, p. 22; M6, spectrum.html] |
| Dynamic intermodulation (DIM 30, DIM 100) | 3.15 kHz square through a single pole at 30 or 100 kHz, plus a 15 kHz sine at a quarter of its amplitude | Nine products from 0.75 to 13.35 kHz ($5f_q - f_s$ to $9f_q - f_s$ and $f_s - 4f_q$ to $f_s - f_q$) | Root-sum-square of the nine over the 15 kHz sine | [A7, §5.5, pp. 20–21; A3, pp. 41–42; M11, §3.3.2.8.3.11] |
| Multitone TD+N | Fifteen or more tones on bin centres, with empty bins between them | Every bin that holds no tone | Root of the power in the empty bins over the power in the tones | [A3, pp. 74–75; M2, p. 51; M6, spectrum.html] |

The sources disagree on one convention: whether the sidebands of one order are added as amplitudes (ARTA, and the
analog demodulator) or as powers (REW, Multi-Instrument, Rohde & Schwarz). For two equal sidebands the amplitude sum
reads $\sqrt{2}$, or 3 dB, higher. The program should state which it reports, and can report both.

![Figure 24](figures/framework_imd_methods.png)

*Figure 24. The tones and the products that three intermodulation methods read, for tones on bin centres through the
test nonlinearity $y = x + 10^{-3} x^2 + 10^{-3} x^3$: (a) SMPTE, around the upper tone; (b) the CCIF twin tone;
(c) DIM 30 at 96 kHz. The nonlinearity acts on a signal oversampled four times, so that products above half the sample
rate do not fold back, as they would not after a real converter's filter. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

**Distortion against frequency and level.** Two designs exist in the engine already and are kept. The synchronised
exponential sweep gives, after deconvolution, the impulse response of each harmonic $k$ ahead of the linear response,
at the time $L \ln k$ before it, with $L$ the sweep's rate constant (`fra_harmonic_delay` in `src/fra.h`); windowing
each harmonic response and transforming it gives the harmonic's level against the excitation frequency in one run
(Figure 25) [A5, p. 6; A6, equations 10, 33 and 34]. ARTA and REW derive their distortion graphs from sweeps in the same way [M2, §6.1.8, pp. 104–107; M6,
graph_distortion.html]. The stepped sine (Figure 26) places each step on a bin centre, waits for the device to settle,
and reads the fundamental and the harmonics from one or more whole records per step; it is slower and more accurate,
as ARTA's STEPS claims at least 30 dB more dynamic range than its FFT methods [M3, pp. 3–5]. The engine's
`fra_stepped_point` already returns the harmonic levels 2 to 9 of each step against an exact reference phase (Table 28,
Section 19); THD+N per step and steps of level instead of frequency are to add.

![Figure 25](figures/framework_distortion_sweep.png)

*Figure 25. Harmonic responses from a synchronised exponential sweep: the deconvolution places each harmonic's impulse
response at its own delay ahead of the linear response, and each windowed harmonic response gives that harmonic's
level against frequency. Drawing: `scripts_archive/fig_parity_distortion.py`.*

![Figure 26](figures/framework_distortion_stepped.png)

*Figure 26. The stepped sine with each step on a bin centre: one record or more per step after the device has
settled, analysed without a window; the steps run over frequency or over level. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

**The interface's own distortion.** Every measurement includes the distortion of the interface's output and input,
which a cable from output to input measures alone. Visual Analyser once subtracted the loopback spectrum from the
device's spectrum and gave that up, because the two contributions add or cancel with their phases [M1, distortion];
it now shows the loopback curve beside the device's. The same holds here: the harmonics of the device and of the
interface add as vectors, $|A_k^\mathrm{total}| = |A_k^\mathrm{device} + A_k^\mathrm{interface}|$, so a difference of
powers can even turn negative. The chosen design measures the loopback with the same stimulus and estimator and shows
it beside the device's result (Figure 27); the rejected design subtracts it (Figure 28). REW's 5.40 beta goes further
and compensates the interface's distortion with a parallel Hammerstein model [M6, distcomp.html]; that remains a later
option.

![Figure 27](figures/framework_distortion_loopback_beside.png)

*Figure 27. The chosen treatment of the interface's own distortion: the same stimulus is measured through the device
and through a cable, with the same estimator, and both results are shown side by side. Drawing:
`scripts_archive/fig_parity_distortion.py`.*

![Figure 28](figures/framework_distortion_loopback_subtract.png)

*Figure 28. The rejected treatment: the loopback's harmonic powers are subtracted from the device's, which fails
because the two distortions add with their phases. Drawing: `scripts_archive/fig_parity_distortion.py`.*

**Noise in the standard tests.** AES17 measures THD+N at $-1$ dBFS and $-20$ dBFS [A7, p. 17], and its dynamic range
as the THD+N of a 997 Hz tone at $-60$ dBFS plus 60 dB, so that the converter keeps working and its quantisation noise
is measured under signal [A3, pp. 137–138; A9, p. 10]. The weighting is reported differently by the secondary
sources: unweighted and A-weighted with a 20 kHz low-pass [A10, p. 19], or the curve of ITU-R BS.468 normalised to
0 dB at 2 kHz and read with an RMS detector [A7, p. 23; A8, Table 1]. The program can compute all of them from one
record, since weighting is a gain per bin. The A-weighting reads white noise 2.05 dB lower than a flat band from 20 Hz
to 20 kHz, from its noise bandwidth of 12 467 Hz computed with the published pole frequencies of IEC 61672-1
[A11]; the standard itself was not read, so its table is the check still to make.

**Crosstalk and the interface test.** Crosstalk is the level that a tone in one channel leaves in another, relative to
the tone, at each test frequency; RightMark Audio Analyzer measures it at 100 Hz, 1 kHz and 10 kHz in both directions
[M13, p. 2]. With the tone on a bin centre and coherent averaging, the crosstalk bin can be read below the noise of a
single record. RightMark's test list, frequency response, noise level, dynamic range, THD and THD+N at $-3$ dBFS,
intermodulation, crosstalk and swept intermodulation, with the analysis limited to 20 Hz to 20 kHz [M13, pp. 2 and 7],
is also the natural content of a one-button interface test of this program, run through a cable from the outputs to
the inputs.

**What exists and what is to build.** Table 34 lists the measurements with the parts that exist and the check that
shows each one works. The checks run on synthetic signals first, then through the software loopback of the test
source, and last through a cable on a real interface.

*Table 34. The distortion and noise measurements: what exists in the engine, what is to build, and the check of each.*

| Measurement | Exists | To build | Check |
|---|---|---|---|
| THD and harmonic levels | Tone source and its lock to the spectrum's bins; double-precision spectrum with the 7-term window (commit 22c2bce); harmonic levels 2 to 9 of `fra_stepped_point`; THD and harmonics 2 to 10 in the gateway (`measure.spectrum`) | Harmonics up to the converter's passband; THD relative to the total as well | A bin-centred tone with a $-100$ dB second harmonic reads $-100$ dB (done in `distortion_floor.py`; to port to the C++ checks) |
| THD+N, SINAD, ENOB, SNR | THD+N, SINAD, ENOB and SNR in the gateway, relative to the fundamental | THD+N relative to the total as well | White noise of known level reads its THD+N within 0.1 dB (done in Python) |
| Noise and dynamic range | Noise flat and A-weighted, and the dynamic range of a tone within 1 dB of $-60$ dBFS, in the gateway | Idle-channel noise as its own reading; BS.468 as a gain per bin | A-weighting against the table of IEC 61672-1; the ideal 16-bit floor of Eq. (20) for a quantised tone |
| Intermodulation (Table 33) | Modulation, difference-frequency and power methods in the gateway (`measure.intermod`), the method chosen from the tones' frequency ratio | DIM; the amplitude-sum convention; presets on the generator page | The test nonlinearity reads the analytic sidebands: SMPTE, DIN and CCIF within $10^{-11}$ % (`frontend/checks/processing_checks.py`) |
| Multitone TD+N | Multitone on FFT bins with empty bins | Sum over the empty bins | A known nonlinearity against its products in the empty bins |
| Distortion against frequency, from a sweep | `fra_sweep_deconvolve`, `fra_harmonic_delay` | Harmonic responses $\lvert H_k(kf)\rvert / \lvert H_1(f)\rvert$ against $f$ [A6, equations 10 and 34] | The existing two-tap filter with a squared term (Table 28) |
| Distortion against frequency and level, stepped | `fra_stepped_point` | Steps on bin centres; THD+N per step; steps of level | Known nonlinearity at each step |
| Crosstalk | Spectrum per channel | Ratio per test frequency, both directions | Synthetic coupling between two channels |
| Interface test | All of the above | A programme and a report | A run through a cable, compared with REW or ARTA on the same interface |

**Decisions for the user.** Table 35 lists the choices that change what the program reports.

*Table 35. Decisions for the distortion and noise measurements.*

| Decision | Cases | Consequence |
|---|---|---|
| THD and THD+N reference | Relative to the fundamental (IEEE 1241 [A1, §8.8.1, p. 51], MT-003 [A2, p. 3], Daqarta, ARTA's default) or to the total signal (REW, Multi-Instrument, Audio Precision, IEC 60268 as reported by [A7, §5.1, p. 15]); or both | Equal within 0.5 % below 10 % distortion (Eq. 18); only a clipping device shows the difference |
| Harmonics counted | Up to the converter's passband; a fixed number (IEEE 1241: 2 to 10 [A1, p. 52]; STEPS 2 to 12 [M3, p. 6]; Visual Analyser 2 to 10; Daqarta 25; REW up to 50) | A fixed number makes results comparable with another program's |
| THD+N band | 20 Hz to 20 kHz (as in [A10, p. 18] and RightMark [M13, p. 7]); 22 Hz to 22 kHz [A3, p. 15]; up to half the sample rate [A7, p. 17] | Out-of-band converter noise above 20 kHz counts only in the wider bands |
| Test frequency | 997 Hz on a record of $f_s$ frames; or the nearest bin of a power-of-two record (996.826 Hz at 48 kHz) | The first matches AES17 exactly and needs a transform of $f_s$ points; the second keeps power-of-two transforms |
| Noise weighting | Unweighted; A-weighted; BS.468 at 2 kHz with an RMS detector; all three | Which figure compares with a datasheet |
| Sideband convention for intermodulation | Powers (root-sum-square) or amplitudes per order; or both | 3 dB between the two for equal sidebands |

## 22. The lock-in

A lock-in measures the amplitude and phase of one frequency component of a signal in a bandwidth that can be a small
fraction of a hertz, far below what a spectrum resolves, and it is the measurement most often asked of a sound card
used as an instrument. Three ways of giving it its reference were asked for: one input against another, one or several
oscillators at fixed frequencies, and oscillators locked to an external reference by a phase-locked loop (PLL). This
section designs the lock-in from the parts the engine already has (the 64-bit oscillator, the generator's phase, the
offset $\Delta$ between output and input, the stream mapping and the results mapping) and lists what the engine and the
user interface each need. The numbers come from `scripts_archive/lockin_numbers.py`, which checks each against an
independent computation (`research_records/lockin_numbers_output.txt`).

**A demodulator multiplies by the reference and filters.** With $x[n]$ the input at index $n$, $\varphi[n]$ the
reference phase, $h$ the harmonic and $\varphi_0$ a phase offset, the demodulator's output is

$$
Z = X + iY = \sqrt{2}\,\mathrm{LP}\left\{x[n]\,e^{-i(h\varphi[n] + \varphi_0)}\right\}, \tag{25}
$$

with LP the low-pass filter described below. For an input $x = A\cos(h\varphi + \theta)$ the product is
$(A/2)\,e^{i(\theta - \varphi_0)} + (A/2)\,e^{-i(2h\varphi + \theta + \varphi_0)}$; the filter removes the second term,
at twice the reference frequency, and the factor $\sqrt{2}$ makes $|Z| = A/\sqrt{2}$ the component's root-mean-square
amplitude, as commercial lock-ins report it. $R = |Z|$ and the phase $\arg Z$ follow. The reference phase is a 64-bit
integer. For oscillator and generator references the bank computes the phase and increment once per packet,
including the harmonic, fractional latency and offset. Between frames the phasor advances by a complex product
in double precision. A changed increment, a reset or 1024 frames since the last correction brings the phasor
back to the sine and cosine of the integer phase. The fast feedback mixers use the same recurrence. The PLL
reference still takes its sine and cosine directly for each frame. Section 19's stimulus generation is unchanged.

**The reference has four sources.** Table 36 lists them, and Figure 29 shows the demodulator with its inputs and
reference sources.

*Table 36. The sources of a demodulator's reference.*

| Source | Reference phase | Use | Limit |
|---|---|---|---|
| Generator tone | The tone's phase at the input index minus $\Delta$ (Eq. 15) | A stimulus played by the same interface: exact, one clock | $\Delta$ must be known for the pair of sessions; an underrun moved it by about 5 ms in the tests (Section 18) |
| Fixed oscillator | A 64-bit phase on the input index, at a set frequency | Signals at a frequency known on the interface's own clock; several at once | A source on another clock walks against it (below) |
| PLL | The phase of an oscillator locked to a reference on an input channel | An external reference, such as a chopper or a function generator | Needs a clean enough reference; settles in about the inverse of its bandwidth |
| Ratio to a second demodulator | Any of the above, the result divided by that of a demodulator on the reference channel | One input against another: amplitude ratio and phase difference of two channels | Twice the work; the reference channel's noise adds to the ratio's |

![Figure 29](figures/framework_lockin_bank.png)

*Figure 29. The demodulator bank: each demodulator takes one input channel or the difference of two, multiplies by
the phasor of its reference (a generator tone through the offset, a fixed oscillator or a PLL, at a harmonic and with a
phase offset), filters and decimates, and publishes into the lock-in stream and the snapshot; a demodulator's result
can be divided by another's. Drawing: `scripts_archive/fig_lockin.py`.*

A fixed oscillator runs on the interface's clock. A source driven by another clock differs from it in frequency by
$\delta f = f\epsilon$ for a relative offset $\epsilon$ between the clocks: at $f = 1$ kHz and $\epsilon = 50$ ppm,
$\delta f = 1000\ \mathrm{Hz} \times 50 \times 10^{-6} = 0.05$ Hz, so $X$ and $Y$ rotate once every 20 s, and a filter
with $\tau = 1$ s and four poles passes the offset frequency at only
$|H(0.05\ \mathrm{Hz})| = (1 + (2\pi \times 0.05 \times 1)^2)^{-2} = 0.83$, 1.6 dB low. Such a source needs the PLL or
the ratio.

**"One input against another" is two measurements, and both are offered.** With the ratio, one channel carries the
reference (for example the stimulus, brought to it by a cable) and the other the response; both are demodulated with
the same reference and filter, and the ratio $Z_1/Z_2$ gives the amplitude ratio and phase difference. The reference's
own amplitude and phase drift, the clock offset of a source on another clock and an index error after a gap all cancel
in it, because both channels share the converter's clock and the index (Figure 12). With the difference input, the
demodulator takes $x = x_1 - x_2$, which rejects interference common to both leads, such as hum picked up on a balanced
pair. The rejection is limited by how well the two channels' gains match: gains $g(1 + \epsilon/2)$ and
$g(1 - \epsilon/2)$ leave a common signal at $\epsilon$ of its size, a rejection of $20 \log_{10}(1/\epsilon)$, which is
38.7 dB for gains matched to 0.1 dB ($\epsilon = 0.0116$) and 58.8 dB for 0.01 dB, so using it includes calibrating
the gains.

**The filter sets the bandwidth, the noise and the time to settle.** The low-pass filter is a cascade of $n$
first-order sections of time constant $\tau$,

$$
H(f) = (1 + i\,2\pi f\tau)^{-n}, \tag{26}
$$

each implemented as $y \leftarrow y + \alpha\,(u - y)$ with $\alpha = 1 - e^{-1/(f_s\tau)}$, $f_s$ being the sample
rate. Its one-sided equivalent noise bandwidth is

$$
B_\mathrm{ENBW} = \int_0^\infty |H(f)|^2\,df = \frac{\Gamma(n - 1/2)}{4\sqrt{\pi}\,\Gamma(n)\,\tau}, \tag{27}
$$

which is $1/(4\tau)$, $1/(8\tau)$, $3/(32\tau)$ and $5/(64\tau)$ for one to four poles. For an input with a white noise
density $S$ (one-sided, FS²/Hz) near the reference frequency, each of $X$ and $Y$ then scatters by

$$
\sigma_X = \sqrt{S\,B_\mathrm{ENBW}}, \tag{28}
$$

which a simulated demodulator reproduced to 0.2 %. If, for example, the input's floor is $S = 10^{-15}$ FS²/Hz
($-150$ dB re FS²/Hz), $\tau = 1$ s and four poles give
$\sigma_X = \sqrt{10^{-15} \times 5/64} = 8.8 \times 10^{-9}$ FS, or $-161.1$ dBFS. The filter delays its output by
$n\tau$ at low frequency (Eq. 12 with $f_c = 1/(2\pi\tau)$) and settles to 99 % of a step in 4.61, 6.64, 8.41 and 10.05
time constants for one to four poles (Table 37 and Figure 30, panel a). The term at twice the reference frequency $f_r$ is
attenuated by

$$
|H(2f_r)| = \left(1 + (4\pi f_r \tau)^2\right)^{-n/2}, \tag{29}
$$

which is $-167.9$ dB at $f_r = 1$ kHz with $\tau = 10$ ms and four poles, but only $-88.0$ dB at $f_r = 10$ Hz with
$\tau = 0.1$ s and four poles, and $-44.0$ dB with two (Figure 30, panel b). At low reference frequencies the filter therefore
also offers a synchronous mean over a whole number $m$ of periods of $h f_r$, a moving average of length
$T = m/(h f_r)$ whose response has zeros at $2hf_r$ and all multiples of $1/T$, so the term vanishes whatever the
length.

*Table 37. The low-pass filters of a demodulator.*

| Filter | $B_\mathrm{ENBW}$ | Settling to 99 % | Settling to 99.9 % | Slope beyond the corner |
|---|---|---|---|---|
| 1 pole | $1/(4\tau)$ | $4.61\tau$ | $6.91\tau$ | 6 dB per octave |
| 2 poles | $1/(8\tau)$ | $6.64\tau$ | $9.23\tau$ | 12 dB per octave |
| 3 poles | $3/(32\tau)$ | $8.41\tau$ | $11.23\tau$ | 18 dB per octave |
| 4 poles | $5/(64\tau)$ | $10.05\tau$ | $13.06\tau$ | 24 dB per octave |
| Synchronous mean over $T = m/(hf_r)$ | $1/(2T)$ | $T$ | $T$ | Zeros at the multiples of $1/T$, among them $2hf_r$ |

![Figure 30](figures/framework_lockin_filters.png)

*Figure 30. The low-pass filters of one to four poles: (a) the response to a step, with 99 % dashed; (b) the
attenuation of the term at twice the reference frequency against $2f_r\tau$. Drawing: `scripts_archive/fig_lockin.py`.*

**The output rate follows from the filter.** After the filter the demodulator keeps every $D$-th value, an output rate
$f_\mathrm{out} = f_s/D$. Noise above $f_\mathrm{out}/2$ folds back; requiring the filter to be 40 dB down at
$f_\mathrm{out}/2$, $(1 + (\pi f_\mathrm{out}\tau)^2)^{-n/2} = 10^{-2}$, gives

$$
f_\mathrm{out} \geq \frac{\sqrt{100^{2/n} - 1}}{\pi\,\tau}, \tag{30}
$$

which is $31.8/\tau$, $3.17/\tau$, $1.44/\tau$ and $0.955/\tau$ for one to four poles: for $\tau = 0.1$ s and four poles,
$0.955/0.1\ \mathrm{s} = 9.6$ Hz is enough. The engine takes the rate the user sets, raises it to this bound if it is
lower, and reports the rate it uses.

**Several demodulators run at once.** A bank of up to 8 demodulators on one capture stream serves a multitone stimulus
(one demodulator per tone), harmonics of one reference ($h = 2, 3$ for distortion), several external sources at
different frequencies, and the pairs the ratio needs. The optional `simd_checks --time` diagnostic measures the whole bank
separately from the oscillator. With eight demodulators, a cost of $t$ ns per input frame for **one** oscillator
at 192 kHz uses $8 \times 192\,000 \times t \times 10^{-9}$ of a core. Thus 15.3 ns corresponds to 2.35 %
and 2.5 ns to 0.384 %. The filter sections, decimation, statistics and delivery have separate costs.
See `performance_review.md` for measurements of the processing loop.

**A phase-locked loop follows an external reference.** Figure 31 shows the loop. Its oscillator's phase advances
each frame by $\delta_0 + k_p e + k_i \sum e$ cycles, where $e$ is the phase error in radians, the angle of the
reference channel multiplied by the oscillator's phasor and filtered. In continuous time this reads
$d\theta/dt = \omega_0 + K_p e + K_i \int e\,dt$ with $K_p = 2\pi f_s k_p$ and $K_i = 2\pi f_s^2 k_i$, a second-order
loop with an integrator whose characteristic equation is $s^2 + K_p s + K_i = 0$, so a frequency offset leaves no phase
error once the loop has settled. For a damping $\zeta$ and a one-sided loop noise bandwidth $B_L$ in hertz,

$$
\omega_n = \frac{2B_L}{\zeta + 1/(4\zeta)}, \qquad k_p = \frac{2\zeta\,\omega_n}{2\pi f_s}, \qquad
k_i = \frac{\omega_n^2}{2\pi f_s^2}, \tag{31}
$$

which for $\zeta = 1/\sqrt{2}$, $B_L = 1$ Hz and $f_s = 48$ kHz gives $\omega_n = 2/(0.707 + 0.354) = 1.886$ rad/s,
$k_p = 8.84 \times 10^{-6}$ cycles per frame and radian, and $k_i = 2.46 \times 10^{-10}$. A simulation of this loop
pulled in a frequency step of 0.05 Hz with a largest phase error of 0.076 rad and left $6 \times 10^{-13}$ rad after
20 s. Noise of one-sided density $N_0$ on the reference channel makes the locked oscillator's phase scatter by

$$
\sigma_\theta^2 = \frac{N_0 B_L}{P_r}, \tag{32}
$$

with $P_r = A_r^2/2$ the power of a reference of amplitude $A_r$: the detector's quadrature noise has the one-sided
density $N_0/2$, which divided by $(A_r/2)^2$ becomes a phase-noise density $2N_0/A_r^2$, and the loop passes it in
$B_L$. A simulated loop on a noisy reference gave 6.5 % more than Eq. (32), within the scatter of the simulation and
the effect of the detector's own filter. For $N_0 = 10^{-15}$ FS²/Hz, $B_L = 1$ Hz and $A_r = 0.5$,
$\sigma_\theta = \sqrt{10^{-15} \times 1/0.125} = 8.9 \times 10^{-8}$ rad. A real reference, such as a mechanical
chopper, carries far more phase noise of its own, and the loop bandwidth trades following it against passing it on.
The loop pulls in only offsets of the order of its bandwidth, so it starts from a frequency measured from the
reference's zero crossings over a short window, and it reports itself locked while its phase error's rms stays below a
limit and the reference's amplitude above a minimum (Table 38). Demodulators that use the PLL take $h$ times its
phase, so their harmonics come from one clean phase.

![Figure 31](figures/framework_lockin_pll.png)

*Figure 31. The phase-locked loop: the phase detector multiplies the reference input by the oscillator's phasor,
filters and takes the angle; a proportional-plus-integral loop filter sets the oscillator's frequency; the
demodulators take the oscillator's phase times their harmonic. A lock detector watches the amplitude and the phase
error, and the first frequency comes from the input's zero crossings. Drawing: `scripts_archive/fig_lockin.py`.*

**Multiplying by the recorded reference is rejected.** Figure 32 shows the alternative of using the reference
channel's waveform itself: the signal times the reference and times a 90-degree copy made by a Hilbert filter. A
reference that is not a pure sine, such as the square wave of a chopper, then makes the lock-in respond at each of its
harmonics in proportion to their amplitudes (1/3, 1/5 and so on of the fundamental for a square wave), and the
90-degree copy needs a long filter with its own delay and ripple. The PLL gives a clean sine and cosine at any harmonic
of the reference's fundamental, and the ratio keeps the advantage of a recorded reference without multiplying by its
waveform.

![Figure 32](figures/framework_lockin_direct.png)

*Figure 32. The rejected design: the signal multiplied by the recorded reference waveform and by its 90-degree copy
from a Hilbert filter. Drawing: `scripts_archive/fig_lockin.py`.*

**Breaks, changes and latency.** At a break in the capture stream (a gap, a new session or missed frames) each
demodulator starts its filter again and clears its "settled" flag until its settling time has passed, and a
demodulator whose reference comes from the generator through $\Delta$ is marked as needing $\Delta$ again after an
underrun of the output. A retune of a generator tone keeps its phase continuous and does not restart the filter, but
the component moves and settles anew. The bank runs in the engine's processing thread, which polls the capture stream;
its delay is the capture latency of Eq. (11), the poll interval and the filter's $n\tau$. That serves a lock-in read by
eye or recorded. For a feedback loop, Eq. (13) and the output's own queue (35 to 100 ms beyond the request on the
built-in loudspeakers, Section 18) set the limit, and the bank can later run in the capture thread right after the
ingest, at a cost of a few microseconds per packet.

**What the engine needs.**

1. `src/lockin.cpp`, `.h`: the bank, with the input selection, the reference phase of each source, the mixing, the
   filters (1 to 4 poles and the synchronous mean), the decimation, the statistics over a window, the settled and
   overload flags, and the restart at breaks.
2. `src/pll.cpp`, `.h`: the loop of Eq. (31) with its detector, its first frequency and its lock detector.
3. The lock-in stream (a stream mapping per set of demodulators) and the snapshot slot in the results mapping, created
   by the host, with the live processor feeding the bank from the same pieces as the scope and the spectrum.
4. Commands 50 to 55 in the engine executable, the command path's part, with $\Delta$ from command 35.
5. Checks: a synthetic tone gives $X$ and $Y$ to the precision of the floats; the scatter of $X$ follows Eq. (28) for
   one to four poles; the term at $2f_r$ follows Eq. (29); settling follows Table 37; the PLL locks to a tone
   50 ppm off within its expected time, leaves no phase error and reads its frequency; the ratio cancels a drifting
   reference amplitude; a gap restarts the filters; and on the hardware, a cable from the output to an input with the
   generator's tone.

**What is built.** The engine core's part is built and checked (`src/lockin.h`, `src/pll.h` and the live
processor). With a generator reference through an offset of 123.25 frames, $X$ and $Y$ agree with the true component
to $7 \times 10^{-9}$ FS; an oscillator reference at the second harmonic gives the phase to $10^{-8}$ rad; for noise
alone the scatter of $X$ is 0.976 of Eq. (28); the synchronous mean leaves no ripple at $2f_r$ for $f_r = 10$ Hz,
where two poles of 0.1 s leave $-44.0$ dB, as Eq. (29) says; the difference input removes a common hum to
$2 \times 10^{-10}$ FS; a ratio stays within $5 \times 10^{-8}$ while both channels drift by 30 %; and a PLL locks to
a reference 50 ppm above 1 kHz, reads its frequency within $10^{-6}$ Hz and lets a demodulator on it measure a phase
within $2 \times 10^{-6}$ rad. In live processing a 1 kHz tone gives 100 outputs per second in the lock-in stream with
the expected $X$, $Y$ and phase, and the snapshot carries them. The commands of the engine executable and the front
end's panel are still to do.

**What the user interface needs.** Per demodulator, controls for its input (one channel or a difference), reference
(generator tone, fixed oscillator or PLL), harmonic, phase offset with an auto-phase button, filter and output rate,
with the noise bandwidth and the settling time shown beside the time constant; readouts of $X$, $Y$, $R$ and the phase
in FS rms, dBFS or, after a calibration of the interface, volts, with the mean and standard deviation over a window;
per PLL, its state (locked or not, in the status colours), frequency and phase error; a strip chart of the lock-in
stream ($X$ and $Y$, or $R$ and the phase, against time) and optionally a polar plot of $X$ against $Y$; and recording
of the lock-in stream. The gateway forwards the snapshot at the readout rate and the lock-in stream in binary chunks.
The interfaces between these parts are proposed in Section 16 of `notes/framework/interfaces.md`.

**Settings left to the user.** The lock-in has the software parameters of Table 38; as for the other parameters
(Section 15), the plan states their cases and leaves the values to the time of building and testing.

*Table 38. Parameters of the lock-in, their cases and their consequences.*

| Parameter | Cases | Consequence |
|---|---|---|
| Number of demodulators | 4, 8, 16 | About 1.9, 3.8 or 7.6 % of one core at 192 kHz by estimate, and the size of the snapshot |
| Filters offered | 1 to 4 poles and the synchronous mean; or up to 8 poles | Steeper filters reject the $2f_r$ term and neighbouring tones better but settle more slowly (Table 37) |
| Output rate | 10 Hz, 100 Hz, 1 kHz, never below Eq. (30) | Time resolution of the lock-in stream against the load on disk and display |
| Statistics window | 1 s, 10 s, 100 s | How steady the mean and standard deviation are against how fast they follow a change |
| PLL loop bandwidth $B_L$ | 0.1, 1, 10 Hz | Following a drifting reference against passing on its phase noise (Eq. 32); pull-in of the order of $1/B_L$ |
| PLL lock limits | Phase error rms 0.01 or 0.1 rad; amplitude $-60$ or $-40$ dBFS | A false "locked" against a late one |
| Where the bank runs | The processing thread; also the capture thread, for feedback | Latency against work in the capture thread |
| Units | FS only, or volts after a calibration per interface | Readouts in volts need the level at the connector (Section 18, rule 6) |

Section 24 plans the two extensions asked for after the lock-in was built: a fast demodulator in the capture thread for
feedback (the case "also the capture thread" of Table 38), and the offset $\Delta$ shown, measured and set on the
lock-in page.

## 23. The meters

**Input monitoring.** The optional Monitor inputs 1 + 2 preset replaces the current panels after confirmation.
Each channel has RMS and peak in dBFS and DC in FS. The live peak label flags clipping in the current meter
interval. The shared header holds short clip events for five seconds and shows acquisition counters and recording
status across pages (interfaces, Section 8.3). The default panel layout stays available.


A meter tells how large a signal is over time: the true rms value of every sample, the sound level with a frequency
and a time weighting, the equivalent level over a measurement, and the largest values since a reset. The established
programs offer this as a true-RMS voltmeter (9 of the 16 programs of Section 20, a partial offer counted as half) and
as a sound level meter (7.5 of 16). The user asked for a page of such basic measurements (true rms, weighted sound
level, peak to peak and peak frequency), each shown in a small panel that can be closed, set and moved on its own, as
the numerical panels of laboratory instrument software are. The gateway already computed the true rms value of the
trace on view; this section explains why that is not a meter, where the meters run, how the engine computes them,
how the page shows them and how they were checked. Calibration in volts and pascals is left for later; the meters
are built so that it adds one factor or offset per channel and changes nothing in the engine. The figures and the
filter numbers come from `scripts_archive/fig_meters.py`, which designs the weighting filters as the engine does.

**Three places for the meters were compared.** Table 39 lists them. The engine sees every frame of every channel in
its processing thread, where the scope, the spectrum and the lock-in already run, and publishes into the results
mapping, which the gateway, the recorder and scripts can all read (Figure 33). The gateway could compute the same
quantities from the input ring with array operations on each block it reads (Figure 34), but frames it misses while
it is busy, which its reader counts, would leave gaps in the equivalent level, and only the gateway's pages would see
the values. The figures of the trace (Figure 35) are the third place, and the one that existed. The engine was chosen,
as Section 19 decided for the scope and the spectrum: one implementation in the engine, with Python as its reference
in the checks.

*Table 39. Where the meters could run.*

| Place | Frames measured | Who sees the values | Verdict |
|---|---|---|---|
| The engine, on every frame (Figure 33) | All, also while the gateway is busy | Every client of the results mapping | Chosen |
| The gateway, from the input ring (Figure 34) | Those the gateway reads in time | The gateway's pages | Limited |
| The figures of the trace on view (Figure 35) | The span of each trace, a share $T_s/T_r$ of them (Eq. 33) | The gateway's pages | Rejected as a meter |

![Figure 33](figures/framework_meters_engine.png)

*Figure 33. The meters as built: per channel the engine sums each update interval (rms, mean, ac rms, peak, maximum,
minimum, peak to peak, crest factor), weights the signal with the A and C filters, smooths the squares with the Fast
and Slow time weightings, sums them since the reset for the equivalent levels and keeps the largest values, and
publishes one row per channel at the end of each interval; the gateway forwards the rows, and the page shows them
beside the gateway's own spectrum and waveform figures. Drawing: `scripts_archive/fig_meters.py`.*

![Figure 34](figures/framework_meters_gateway.png)

*Figure 34. The limited alternative: the gateway computes the meters in Python from the input ring. Drawing:
`scripts_archive/fig_meters.py`.*

![Figure 35](figures/framework_meters_trace.png)

*Figure 35. The rejected alternative: the figures of the trace on view, read as a meter. Drawing:
`scripts_archive/fig_meters.py`.*

**The figures of the trace measure a share of the frames.** The gateway computes the true rms value, the mean, the
peak-to-peak value and the crest factor of each input channel over the frames of the newest trace, once per readout
(interface note, Section 18). With a trace span $T_s$ shorter than the readout period $T_r = 0.2$ s, the share of the
frames measured is

$$
\eta = \frac{T_s}{T_r}, \tag{33}
$$

so a span of 10 ms measures $\eta = 0.01\ \mathrm{s}/0.2\ \mathrm{s} = 5$ % of the frames. A triggered trace also
chooses its frames around trigger events, so an intermittent signal reads high, and no time weighting or equivalent
level can be formed over frames that were never seen. These figures stay as the readout of the trace.

**The engine sums each interval.** For the $N = \mathrm{round}(f_s T)$ frames $x_i$ (in full-scale units, FS) of an
update interval $T$, set from the page between 50 ms and 1 s (0.1 s at start-up), with $f_s$ the sample rate, the
engine forms

$$
x_\mathrm{rms} = \sqrt{\frac{1}{N}\sum_i x_i^2}, \qquad \bar{x} = \frac{1}{N}\sum_i x_i, \qquad
x_\mathrm{ac} = \sqrt{x_\mathrm{rms}^2 - \bar{x}^2}, \tag{34}
$$

the true rms value, the mean and the rms value without the mean, with the peak $\max_i |x_i|$, the largest and the
smallest sample, their difference (peak to peak) and the crest factor $\max_i |x_i| / x_\mathrm{rms}$. At 48 kHz and
$T = 0.1$ s, $N = \mathrm{round}(48\,000 \times 0.1) = 4800$ frames. The rms value is that of the samples, whatever the
waveform; nothing assumes a sine.

**The sound level weights the signal in frequency and in time.** The signal $x$ passes through a frequency weighting
(Z: none; A or C: the filters below) to give $x_w$, and its square is smoothed by the exponential time weighting

$$
\overline{x_w^2}[n] = \overline{x_w^2}[n-1] + k\left(x_w[n]^2 - \overline{x_w^2}[n-1]\right), \qquad
k = 1 - e^{-1/(f_s \tau)}, \tag{35}
$$

the discrete form of a first-order low-pass filter of time constant $\tau$, with $\tau = 0.125$ s for the time
weighting Fast and 1 s for Slow, as sound level meters define them [A11]. At 48 kHz, Fast has
$k = 1 - e^{-1/(48\,000 \times 0.125)} = 1 - e^{-1/6000} = 1.6665 \times 10^{-4}$, and Slow
$k = 1 - e^{-1/48\,000} = 2.0833 \times 10^{-5}$. The level is

$$
L = 10 \log_{10}\left(2\,\overline{x_w^2}\right)\ \mathrm{dB}, \tag{36}
$$

relative to a full-scale sine, whose mean square is $1/2$, so that it reads 0 dB, as the rms level of the interface
note's Section 18 does (the dBFS of AES17). After a signal stops, the mean square decays as $e^{-t/\tau}$ and the level
falls at $10 \log_{10}(e)/\tau$ dB per second: $4.343/0.125 = 34.7$ dB/s for Fast and $4.343/1 = 4.34$ dB/s for Slow.
The equivalent continuous level since the last reset is

$$
L_\mathrm{eq} = 10 \log_{10}\left(\frac{2}{M}\sum_{n=1}^{M} x_w[n]^2\right)\ \mathrm{dB} \tag{37}
$$

over the $M$ frames since the reset, and the largest Fast level is the level of the largest Fast mean square reached
since the reset. The page names the levels by the symbols that sound level meters show: $L_\mathrm{AF}$ is the
A-weighted level with the time weighting Fast, $L_\mathrm{Ceq}$ the C-weighted equivalent level and $L_\mathrm{AFmax}$
the largest A-weighted Fast level.

**The weighting filters follow the analytic curves.** The A and C weightings are

$$
A(f) = 20 \log_{10} \frac{f_4^2 f^4}{(f^2 + f_1^2)\sqrt{(f^2 + f_2^2)(f^2 + f_3^2)}\,(f^2 + f_4^2)} - A_{1000},
\qquad
C(f) = 20 \log_{10} \frac{f_4^2 f^2}{(f^2 + f_1^2)(f^2 + f_4^2)} - C_{1000}, \tag{38}
$$

with the published pole frequencies $f_1 = 20.598997$ Hz, $f_2 = 107.65265$ Hz, $f_3 = 737.86223$ Hz and
$f_4 = 12\,194.217$ Hz of IEC 61672-1, Annex E [A11], and $A_{1000} = -2.000$ dB and $C_{1000} = -0.062$ dB the values
of the two fractions at 1 kHz, which set both curves to 0 dB there. The A curve has four zeros at 0 Hz and six poles,
double at $f_1$ and $f_4$ and single at $f_2$ and $f_3$; the C curve has two zeros at 0 Hz and four poles, double at
$f_1$ and $f_4$. The engine maps each real pole $s = -2\pi f_k$ by the bilinear transform $s = c\,(z - 1)/(z + 1)$ to

$$
z_k = \frac{c - 2\pi f_k}{c + 2\pi f_k}, \tag{39}
$$

with $c = 2 f_s$ for $f_1$, $f_2$ and $f_3$, and $c = 2\pi f_4 / \tan(\pi f_4 / f_s)$ for the double pole at $f_4$, which
puts that pole's corner at its own frequency in spite of the transform's compression of the frequency axis. At
48 kHz, $\pi f_4/f_s = \pi \times 12\,194.217/48\,000 = 0.79811$, so
$c = 2\pi \times 12\,194.217/\tan(0.79811)\ \mathrm{s^{-1}} = 76\,618.5/1.02575\ \mathrm{s^{-1}} = 74\,695\ \mathrm{s^{-1}}$
and $z_4 = (74\,695 - 76\,618.5)/(74\,695 + 76\,618.5) = -0.01271$; without the prewarping, $c = 96\,000\ \mathrm{s^{-1}}$
would give $z_4 = 0.1123$. The zeros at 0 Hz go to $z = 1$, and the two zeros that each curve has at infinite
frequency (six poles less four zeros for A, four less two for C) go to $z = -1$. The filters are cascades of biquad
sections in transposed direct form II, three for A and two for C, in double precision, normalised to a gain of 1 at
1 kHz.

**The filters deviate from the curves only in the top octaves.** Table 40 and Figure 36 compare the filters with
Eq. (38). The A and C filters deviate alike, within 0.003 dB of each other from 1 to 20 kHz, because the deviation
comes from the double pole at $f_4$ and the zeros at $z = -1$, which both share. At 48 kHz the deviation grows from
+0.17 dB at 3 kHz to +0.70 dB near 8.3 kHz, where the prewarped pole lifts the response, and then falls steeply
towards half the sample rate, where the zeros at $z = -1$ pull the response to nothing: $-3.04$ dB at 16 kHz and
$-11.75$ dB at 20 kHz. At 96 kHz it stays within 0.16 dB up to 12.5 kHz and is $-1.36$ dB at 20 kHz. Whether these
deviations lie within the tolerance limits of a class 1 or class 2 sound level meter is not checked here, because
the standard's table of limits was not read [A11]. If that check asks for more, a sample rate of 96 kHz, where the
interface offers it, brings the filters close to the curves across the audio band, and a correcting section for
44.1 and 48 kHz is the alternative.

*Table 40. The weighting filters' deviation from Eq. (38), the same for A and C within 0.003 dB.*

| Sample rate | Largest deviation up to 12.5 kHz | At 10 kHz | At 12.5 kHz | At 16 kHz | At 20 kHz |
|---|---|---|---|---|---|
| 44.1 kHz | +0.85 dB, near 8.4 kHz | +0.73 dB | $-0.20$ dB | $-4.17$ dB | $-19.33$ dB |
| 48 kHz | +0.70 dB, near 8.3 kHz | +0.59 dB | $-0.16$ dB | $-3.04$ dB | $-11.75$ dB |
| 96 kHz | +0.16 dB, near 8.0 kHz | +0.12 dB | $-0.03$ dB | $-0.48$ dB | $-1.36$ dB |

![Figure 36](figures/framework_meters_weighting.png)

*Figure 36. (a) The A and C weightings of Eq. (38) and the engine's filters at 48 kHz; (b) the filters' deviation from
the curves between 1 and 20 kHz at three sample rates. Drawing and numbers: `scripts_archive/fig_meters.py`.*

**Calibration adds one offset per channel.** The meters stay in full-scale units. A calibration maps them to physical
units later without touching the engine. With an acoustic calibrator of 94 dB SPL (1 Pa rms,
$20 \log_{10}(1\ \mathrm{Pa}/20\ \mu\mathrm{Pa}) = 93.98$ dB) on the microphone and the meter reading $L_\mathrm{cal}$ on
its channel,

$$
L_\mathrm{SPL} = L + \left(94\ \mathrm{dB} - L_\mathrm{cal}\right) \tag{40}
$$

for every level of that channel, and with a sine of known rms voltage $V_\mathrm{cal}$ reading $x_\mathrm{cal}$ FS rms,
every amplitude of that channel scales by $V_\mathrm{cal}/x_\mathrm{cal}$ volts per FS. This assumes the microphone's
response is flat over the band of interest; a correction curve for the microphone is a separate feature (Table 29).

**The page shows each reading as a panel.** The Meters page at `/meters` (Figure 37) shows a grid of panels, each with
one reading of one channel in a large number, its unit, a gear button for its settings (channel, unit, the weighting
and time weighting of a sound level, digits, a line of the recent history), and a close button; dragging a panel
moves it, and the browser keeps the layout. The readings of the engine's meters are the rms and ac rms values (in
dBFS or FS), the mean, maximum, minimum, peak to peak, peak and peak hold, the crest factor, and the sound level with
A, C or Z weighting and Fast, Slow, the equivalent level or the largest Fast level. The peak frequency, THD, THD+N,
SNR and the frequency from crossings come from the gateway's measurements of the spectrum and the trace, so they
follow the main page's settings. At the bottom of the page, a trend plot draws chosen readings against time: up to
six traces, added from its own controls or with a panel's "Add to trend" button and removed with a cross, on at
most two vertical axes, one per unit, over the last 30 s to 1 h; it keeps an hour of values per trace in the browser
and saves them as CSV on request. The interface note's Section 19 gives the result's columns, the commands 80
(interval) and 81 (reset) and the messages.

![Figure 37](figures/framework_meters_page.png)

*Figure 37. The Meters page in a headless Edge against the engine, with this computer's microphone on its input: the
four default panels ($L_\mathrm{AF}$ titled "LAF" as on a sound level meter) with the history line on the first two,
a fifth panel with its settings open, and the trend plot with the rms value and $L_\mathrm{AF}$ of channel 1 on the
left axis (dBFS) and the peak frequency on the right (Hz), over the last minute. Screenshot from
`frontend/checks/meters_page_render_check.py`.*

**The cost is small.** Per frame and channel the engine runs five biquad sections (five multiplications and four
additions each), six exponential averages (two operations each), three sums and the comparisons of the holds, about
70 floating-point operations; at 48 kHz on two channels that is $48\,000 \times 2 \times 70 = 6.7 \times 10^{6}$
operations per second, and at 192 kHz on 16 channels $2.15 \times 10^{8}$. These are counts, not timings; the
processing thread's load was not measured with the meters on.

**The checks.** Three levels of checks pass. The engine's `meters_checks` (in the engine diagnostics, 32 checks)
compares the filters with Eq. (38) (the largest deviation up to 12.5 kHz within 0.75 dB at 48 kHz and 0.25 dB at
96 kHz, and $-3.04 \pm 0.1$ dB at 16 kHz), feeds a 1 kHz tone of amplitude 0.5 (rms $0.5/\sqrt{2}$ within $10^{-4}$,
every level $20\log_{10}0.5 = -6.02$ dB within 0.02 dB, and $L_\mathrm{ZS}$ after 2 s lower by
$10 \log_{10}(1 - e^{-2}) = -0.63$ dB, as Eq. (35) gives for a step), a 100 Hz tone (the A and C levels below the Z
level by $A(100\ \mathrm{Hz}) = -19.14$ dB and $C(100\ \mathrm{Hz}) = -0.30$ dB within 0.05 dB), the decay after a tone
stops (34.7 and 4.34 dB/s within 0.05 dB over 0.5 s), a tone on for half the time ($L_\mathrm{eq}$ 3.01 dB below the
tone's level) with the holds and a reset, white noise ($L_\mathrm{Aeq} - L_\mathrm{Zeq}$ against the A filter's noise
bandwidth within 0.1 dB) and a break in the data. The page's script runs in Node against a stand-in document in
`frontend/checks/meters_page_check.js` (78 checks: the default panels, the messages sent, each reading and unit, adding,
setting, closing and moving panels, the history line, the trend plot's traces, axes, limits, CSV and the hour it
keeps, with the page's clock set by the check, and the layout after a reload). The live check
`frontend/checks/meters_page_render_check.py` runs the page in a headless Edge against the engine and the gateway with
this computer's two-channel microphone input and no output. The meters arrived at the 0.1 s interval with frames
spanning exactly 0.1 s, the capture time and the equivalent level's integration time both advanced 3.00 s in 3.00 s
of wall time, each channel's ac rms value, peak to peak, peak and crest factor agreed with its rms value, mean,
maximum and minimum within the rounding of 32-bit floats, the first panel showed the newest rms value as the page
formats it, a 500 ms interval and a reset reached the engine, the trend plot's two default traces filled (their newest value
equal to the newest meters message's) and a panel's button added a third, drawn on the canvas, and no JavaScript
error occurred. The room read about
$-49$ dBFS rms and $L_\mathrm{AF}$ about $-64$ dB on channel 1, the A weighting taking some 15 dB off a noise whose
strongest line lay near 60 Hz.

**What this section leaves open.** Table 41 lists what is not built, and Table 42 the settings fixed in the code.

*Table 41. What the meters do not do yet.*

| Item | What it needs | Consequence until then |
|---|---|---|
| Calibration in volts and pascals | A factor per channel for amplitudes and an offset for levels (Eq. 40), entered or measured with a known sine or a 94 dB calibrator; the step A1 of Table 30 | Readings are in FS and dB relative to full scale |
| The tolerance check of the weightings | The table of limits of IEC 61672-1 [A11] against Table 40 | No class can be claimed for the sound level |
| The C-weighted peak level, $L_\mathrm{Cpeak}$ | The largest magnitude of the C-weighted signal, one more comparison per frame | Not offered; the peak hold is unweighted |
| Meters of the output | The same bank on the output ring, as the generator page's preview reads it | The output's levels are read from the generator page's table |
| Logging of the meters to disk | The rows written to a file by the gateway over hours, and the long-term logging with alarms of Table 29 | The trend plot keeps the last hour in the browser and saves it as CSV on request; nothing is kept while no Meters page is open |
| The peak frequency in the engine | The strongest line from the engine's spectrum, independent of the main page's measurement band | The peak frequency, THD, THD+N and SNR follow the main page's spectrum settings |

*Table 42. Settings of the meters fixed in the code.*

| Setting | Cases | Consequence |
|---|---|---|
| Length of a panel's history line (`HISTORY` in `meters.js`, 300 values now) | 300 values; or more, such as 3000 | 300 values span 15 s at a 50 ms interval and 5 min at 1 s; more values show a longer stretch but draw more points at every update |
| Values kept per trace of the trend plot (`TREND_KEEP_S` in `meters.js`, 3600 s now) | 1 h; or longer | At a 50 ms interval an hour is 72 000 values per trace; longer spans need more memory in the browser and a coarser drawing |
| Traces in the trend plot (`TREND_COLORS`, six now) | Six, one per colour of the palette; or more, with dashed lines | More than six would repeat colours or need line styles to tell traces apart |

## 24. Feedback from the lock-in, and the offset on the lock-in page

Two extensions of the lock-in were asked for: a lock-in fast enough to close a feedback loop through the program's own
output, and a way to see, measure and set the offset $\Delta$ of Eq. (14) on the lock-in page. The offset on the lock-in page is
built (Section 24.5); the feedback path is built in a first form (Section 24.2) and not yet run on the hardware. The first is decided by a number that the program cannot change, the delay of the
loop through the audio interface, so the section starts there. The second matters wherever a demodulator takes its
reference from the generator, because $\Delta$ fixes what zero phase means.

### 24.1 The loop through the interface sets the bandwidth of any feedback

A feedback loop through the program runs from a change of the generator to the moment the lock-in reports its effect.
Its delay is the sum of five parts:

$$
T_\mathrm{loop} = T_q + T_x + T_c + T_p + T_f, \tag{41}
$$

where $T_q$ is the time from the frame the generator writes to the frame playing (the queue measured in Table 27,
which holds the render queue and the driver's own reserve), $T_x$ the latency outside the time stamps (converters, the
path from the output to the input, and the capture driver; Table 27), $T_c$ the wait of the capture thread for the next
poll (at most its interval, 2 ms by default, `--poll-ms`), $T_p$ the wait of the processing loop, which sleeps 2 ms
between passes while the live processing runs (`engine_main.cpp`), and $T_f$ the delay of the demodulator's filter,
$n\tau$ at low frequency for $n$ equal poles of time constant $\tau$. A demodulator in the capture thread removes $T_p$
and nothing else; the bank in the processing thread already sees each packet within one pass.

For the filter, an example that rejects the $2f_r$ term of a reference at $f_r = 1$ kHz: two poles of $\tau = 0.5$ ms
give $T_f = 2 \times 0.5\ \mathrm{ms} = 1.0$ ms and attenuate $2f_r = 2$ kHz by
$2 \times 10 \log_{10}[1 + (2\pi \times 2000\ \mathrm{Hz} \times 0.5\ \mathrm{ms})^2] = 32.1$ dB.

With the measured rows of Table 27 the loop is long. In exclusive event-driven mode with a 10 ms buffer,
$T_q + T_x = 103.5 + 26.0 = 129.5$ ms, and Eq. (41) gives $T_\mathrm{loop} = 129.5 + 2 + 2 + 1.0 = 134.5$ ms with the bank
in the processing thread and 132.5 ms with it in the capture thread. In shared timer-driven mode
$T_q + T_x = 104.0 + 57.8 = 161.8$ ms and $T_\mathrm{loop} = 166.8$ or 164.8 ms; in exclusive timer-driven mode with a
20 ms queue, $59.1 + 87.5 = 146.6$ ms and 151.6 or 149.6 ms. Moving the demodulator saves 2.0 ms, which is
$2.0/134.5 = 1.5$ %, $2.0/166.8 = 1.2$ % and $2.0/151.6 = 1.3$ % of these loops (Figure 38). In shared mode a
capture packet's fill adds up to one device period that $T_x$ does not hold, at least 4.6 ms on this computer
(Section 30.7); in exclusive mode, event- or timer-driven, it adds none.

The delay limits how fast a loop can follow. A controller with an integrator in a loop with a pure delay $T_\mathrm{loop}$
has the phase $-90^\circ - 360^\circ f\, T_\mathrm{loop}$, so for a phase margin $\varphi_m$ its crossover frequency is
at most

$$
f_c = \frac{90^\circ - \varphi_m}{360^\circ\, T_\mathrm{loop}}. \tag{42}
$$

For $\varphi_m = 45^\circ$, $f_c = 1/(8\, T_\mathrm{loop})$: $1/(8 \times 0.1345\ \mathrm{s}) = 0.93$ Hz on the best measured
row, 0.94 Hz with the demodulator in the capture thread, and 0.75 Hz in shared mode. Feedback through this laptop's
built-in loudspeakers and microphone can therefore follow changes of about 1 Hz at most, wherever the demodulator runs.
The deciding part is $T_q$: the exclusive driver keeps a reserve of its own (Section 18), so even a 10 ms buffer gave a
queue of 103.5 ms.

On an interface whose measured $T_q + T_x$ is short the picture changes. For 10 ms, a condition and not a measurement
on this computer, Eq. (41) gives 15.0 ms in the processing thread and 13.0 ms in the capture thread, and Eq. (42)
8.3 Hz against 9.6 Hz; for 5 ms, 10.0 against 8.0 ms and 12.5 against 15.6 Hz. The saving is then 13 to 20 % of the
loop. The fast demodulator is worth its risk only together with a short loop, which means an interface and driver
that measure so, and an actuator path that does not wait for a long output queue. The records are in
`research_records/feedback_delta_numbers_output.txt`.

![Figure 38](figures/framework_feedback_loop_delay.png)

*Figure 38. The loop delay of Eq. (41) on the three measured rows of Table 27 (left) and for two interfaces with short
loops, whose $T_q + T_x$ is a condition (right). The share that a demodulator in the capture thread removes is the
processing loop's poll $T_p$. Drawing: `scripts_archive/fig_feedback_delta.py`.*

### 24.2 Where the fast demodulator and the controller run

Four places were considered, besides the bank as built (Figure 29), which stays for measurement and display.

The chosen design (Figure 39) runs one or two fast demodulators in the capture thread, on each packet right after it
has been ingested, reading the float frames that `ingest_packet` has just written to the input ring, so that no format
is converted twice. A fast demodulator is the bank's demodulator with one pole, or a mean over one period of its
frequency and one pole (Section 26), no statistics and no ratio;
its newest output is published with its input index through one atomic record, and every output also goes to a
results ring with one writer and one reader, from which the processing thread fills the lock-in stream and the
snapshot. The controller runs in the render thread when it fills the output: it reads the newest fast output, computes
the actuator value (a tone's amplitude, phase or frequency), and applies it from the first frame it writes. The
actuator thus waits for no command and no poll, and the controller sees data as fresh as $T_c$ allows. The work in the
capture thread stays small: one demodulator is a few operations per frame, about one eighth of the estimate of 3.8 %
of a core at 192 kHz for eight demodulators in Table 38; what has to be guarded is not the arithmetic but that the
capture thread never waits, allocates or takes a lock.

The limited design (Figure 40) runs the fast demodulator in the capture thread and only displays its results. It saves
$T_p$ of a loop that nothing closes, so it buys nothing until a controller acts on it.

The rejected design (Figure 41) closes the loop in the gateway: it reads the lock-in stream, runs the controller in
Python and sets the generator by commands. The gateway's own polling, the Python interpreter's pauses and the engine's
command poll join the loop. It is adequate only for slow corrections, such as following a drift over minutes, and that
needs no new code in the engine.

The open design (Figure 42) puts the fast demodulator and the controller in one callback that receives the input
buffer and fills the output buffer of the same period, as ASIO drivers offer. It is the shortest path and needs no
cross-thread record, but WASAPI has no such callback; it waits for ASIO support (the engine's build has an option for it,
`ENGINE_WITH_ASIO`, under the ASIO SDK's GPLv3 licence; Section 1).

![Figure 39](figures/framework_feedback_render.png)

*Figure 39. The chosen design for feedback: the fast demodulator in the capture thread, on every packet, and the
controller in the render thread, which applies its value from the next frame written; the processing thread forwards
the fast results to the lock-in stream and the page. Drawing: `scripts_archive/fig_feedback_delta.py`.*

![Figure 40](figures/framework_feedback_capture.png)

*Figure 40. The limited design: the fast demodulator in the capture thread, its results only displayed. Drawing:
`scripts_archive/fig_feedback_delta.py`.*

![Figure 41](figures/framework_feedback_gateway.png)

*Figure 41. The rejected design for feedback: the controller in the gateway, acting through commands. Drawing:
`scripts_archive/fig_feedback_delta.py`.*

![Figure 42](figures/framework_feedback_duplex.png)

*Figure 42. The open design: the fast demodulator and the controller in one callback for input and output, as ASIO
offers. Drawing: `scripts_archive/fig_feedback_delta.py`.*

The work for the chosen design, in order:

1. **Measure the loop first.** Built in a first form: every offset measurement (Section 24.5) also reports
   $T_q + T_x$ plus the two polls and the crossover of Eq. (42), with $T_q$ the median output queue from the output
   ring's block records and $T_x$ the fine minus the coarse offset. An open-loop step of the generator's amplitude,
   applied by the render thread at a known output index and seen by a fast demodulator at a known input index, would
   measure $T_\mathrm{loop}$ of Eq. (41) directly, filter included, on each interface and mode. The plan proceeds only on an interface whose measured loop is short enough for the bandwidth
   wanted (Eq. 42).
2. **The fast demodulators.** Built (`engine/src/feedback.h`, `.cpp`; `interfaces.md` Section 16.6): two fast
   demodulators of their own (not a second bank), fed from a hook that the ingest calls after each packet written,
   publishing their newest output through a sequence lock; the snapshot carries them, so no separate results ring
   was needed. A generator reference reads the tone's phase at $n_\mathrm{in} - \Delta$ from a history of reference
   points that the render thread keeps, so that it stays right when the tone is retuned. Commands in the free range of codes 56 to 59: set and stop a fast demodulator, set and stop the
   controller.
3. **The controller.** Built, with the checks of `dsp_checks.cpp` holding $R$ in a simulated loop of 50 ms, and run
   on the hardware through the room (laptop speakers to its microphones) by `frontend/checks/feedback_end_to_end_check.py`.
   With a pure integral law the loop gain is $G k_i / s$, so it crosses unity at $f_c = G k_i / (2\pi)$ and a step
   settles to within 10 % in $t_{10} = \ln 10 / (2\pi f_c)$ plus the loop time. The run measured the path gain
   $G = 4.08 \times 10^{-2}$ FS rms per FS peak ($-27.8$ dB, a tone at $-30$ dBFS arriving at
   $R = 1.29 \times 10^{-3}$ FS rms, spread 11 %) and the loop time 127 ms (Eq. 42 limit 0.98 Hz); for $f_c = 0.3$ Hz
   it set $k_i = 2\pi \cdot 0.3 / 0.0408 = 46.2\ \mathrm{s^{-1}}$, so $t_{10} = 2.303 / (2\pi \cdot 0.3) = 1.22$ s
   plus 0.13 s. A step of the setpoint up by 6 dB settled within 10 % in 1.11 s; over the last second $R$ was 6 % above
   the setpoint and the amplitude $6.03 \times 10^{-2}$ FS peak against $2R_0/G = 6.32 \times 10^{-2}$. The step back
   down settled in 0.34 s, $R$ 2 % below the setpoint and the amplitude $2.72 \times 10^{-2}$ against
   $3.16 \times 10^{-2}$. With the fast demodulator switched off the controller held, the amplitude kept within 1 %;
   switched off, the tone kept its last amplitude. The room's noise moves both levels by about 10 %, which bounds these
   agreements. A proportional-integral controller on $X$, $Y$, $R$ or the phase, in the render thread, with an
   actuator of a tone's amplitude, phase or frequency; limits on the level (the output's level limit, Section 18) and
   on the rate of change; a hold when the fast demodulator reports an overload or a missing reference.
4. **The page.** Built: a folded Feedback panel on the lock-in page with the fast demodulators' and the controller's
   settings, readouts and the loop estimate of the last offset measurement; messages in `interfaces.md` Section 8.

Table 43 lists the choices this path leaves open; they are settings of the program, to be chosen when it is built.

*Table 43. Parameters of the feedback path, the alternatives considered and their consequences.*

| Parameter | Cases | Consequence |
|---|---|---|
| Fast demodulators | 1, 2 | Work and risk in the capture thread against two quantities controlled at once |
| Fast filter | 1 or 2 poles, $\tau$ from 0.1 to 10 ms | Rejection of $2f_r$ against $T_f = n\tau$ in Eq. (41) |
| Fast output | The newest value only; or every packet into the results ring | What the controller needs against what the page can show |
| Controller | None (fast readout only); PI on $X$; PI on $R$; PI on the phase | The quantity held, and whether the loop needs the reference's phase |
| Actuator | A tone's amplitude, phase or frequency; a DC output | What the device under test is driven with |
| Safety | Level limit only; level and slew limits; hold on overload | Protection of the device and the loudspeakers against a loop that runs away |
| Crossover target | Set from the measured $T_\mathrm{loop}$ by Eq. (42), or by hand | A stable loop against a fast one |

### 24.3 What the offset is

The engine numbers the frames of its two streams independently. The generator computes every output frame as a
function of its index $n_\mathrm{out}$, which the render stream counts from 0 when it starts (Section 18); the capture
stream counts the frames it records from 0 when it starts, and the input ring keeps each frame under its index
$n_\mathrm{in}$. Nothing links the two counters by itself. The offset $\Delta$ of Eq. (14),
$n_\mathrm{in} = n_\mathrm{out} + \Delta$, is that link: with the output wired back to the input, a signal that the
generator produced at output frame $n_\mathrm{out}$ appears at input frame $n_\mathrm{out} + \Delta$. It is counted in
frames, with a fraction of a frame.

Its parts follow from the two time bases. Output frame $n_\mathrm{out}$ leaves the converter at
$t^\mathrm{out}_0 + n_\mathrm{out}/f_s$, where $t^\mathrm{out}_0$ is the time at which output frame 0 played. After a
delay $\tau$ it is sampled as input frame $n_\mathrm{in}$ at $t^\mathrm{in}_0 + n_\mathrm{in}/f_s$, where
$t^\mathrm{in}_0$ is the time at which input frame 0 was captured. Setting the two times equal and using Eq. (14) gives

$$
\Delta = f_s\,(t^\mathrm{out}_0 - t^\mathrm{in}_0) + f_s\,\tau, \tag{43}
$$

with $\tau$ the delay of the converters' digital filters, of the cable or the acoustic path, and of any part of the
drivers that the stream positions do not show. The first term is the offset of the two counters' starts; it is
arbitrary, because it depends on when each stream began. The block records' time stamps estimate it, since they give
the input index and the output index of the same instant of the performance counter: the coarse $\Delta$ of Section
18. The second term is invisible to the time stamps, and only a measurement through the signal path finds it: the fine
$\Delta$. On this laptop it was 26.0 to 98.6 ms in Table 27, that is
$0.0260\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 1248$ to $0.0986\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 4733$
frames.

Three properties follow from Eq. (43).

1. **It belongs to one pair of sessions.** A reopen of either stream (another mode, another device, a restart) starts
   its counter again and so changes $t^\mathrm{out}_0$ or $t^\mathrm{in}_0$. A measured $\Delta$ is stale after every
   reopen.
2. **On one clock it is constant.** With input and output on one crystal, $\tau$ and the two counters' rates stay the
   same; the output tests found $\Delta$ moving by at most 0.02 frames over 9.2 s, or 0.05 ppm (Table 27). With two
   devices on separate clocks it drifts with the clocks' difference, as Section 24.4 works out.
3. **It is not the latency in the everyday sense.** Its value contains the arbitrary offset of the counters, so
   $\Delta/f_s$ is no delay that could be timed with a stopwatch. And it does not contain the render queue, the frames
   written but not yet played ($T_q$ of Eq. 41): the queue changes when a frame is computed, not which output index
   plays when. The queue limits feedback (Section 24.1); $\Delta$ decides phase (Section 24.4).

$\Delta$ describes the measuring system, the two counters with the converters and the cable or path between them, so
it is measured through a loopback and not through the device under test. Measured through the device, the device's
own group delay becomes part of $\Delta$ and is then removed as if it were the system's, so the device's phase reads
nearly flat. That is right only when the device's delay is meant to be removed.

### 24.4 The offset decides what zero phase means

The offset lets the program compare what it sent with what came back, sample by sample, across two
independent streams. Four parts of the program rest on it, the lock-in first. A demodulator with the generator as
reference multiplies the input at index $n_\mathrm{in}$ by the tone's phase at
$n_\mathrm{in} - \Delta$ (Eq. 15). An error $\delta$ in $\Delta$ turns the measured phase by

$$
\delta\theta = \frac{2\pi h f\, \delta}{f_s}, \tag{44}
$$

with $h$ the harmonic and $f$ the tone's frequency. Rounding $\Delta$ to whole frames, $\delta = 0.5$, gives
$2\pi \times 1000\ \mathrm{Hz} \times 0.5 / 48\,000\ \mathrm{Hz} = 0.065$ rad $= 3.75^\circ$ at 1 kHz, $37.5^\circ$ at
10 kHz and $75^\circ$ at 20 kHz, so the fraction of a frame matters. The largest change of $\Delta$ over 9.2 s in 14 of
the 15 output tests, 0.02 frames (Table 27), gives $0.15^\circ$ at 1 kHz and $1.5^\circ$ at 10 kHz; an accuracy of
$0.1^\circ$ at 20 kHz would need $\delta \le 0.1^\circ/360^\circ \times 48\,000/20\,000 = 6.7 \times 10^{-4}$ frames.

Auto-phase hides an error at one frequency only. After it, at $f_1$, a demodulator retuned to $f_2$ shows

$$
\delta\theta = \frac{2\pi h (f_2 - f_1)\, \delta}{f_s}. \tag{45}
$$

A $\Delta$ taken from the time stamps alone misses the latency outside them, at least 26.0 ms in Table 27, or
$0.026\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 1248$ frames; retuning by 1 Hz then turns the phase by
$2\pi \times 1\ \mathrm{Hz} \times 1248/48\,000\ \mathrm{Hz} = 0.163$ rad $= 9.4^\circ$, and by 10 Hz by $93.6^\circ$.

The amplitude does not depend on $\Delta$: $R$ is the same for any offset. That is why a lock-in with
$\Delta = 0$ seems to work as long as only $R$ is read, or the phase is set once by auto-phase and the tone is never
retuned.

Three other parts of the program rest on the same offset. The scope's generator trigger maps the generator's output
frames onto input frames with $\Delta$ to find the input sample at a chosen phase of the tone; a wrong $\Delta$ still
gives a steady trace, since it is constant, but at the wrong phase, which is why the engine keeps one offset for the
trigger and the lock-in (code 35). A frequency response computed from output and input frames carries the factor
$e^{-j 2\pi f \Delta / f_s}$ unless $\Delta$ is removed, which shows as a steep ramp of the phase and adds $\Delta/f_s$
to the group delay; conversely, the peak of an impulse response measured through a loopback lies at $\Delta$, which
is one of the ways of measuring it in Section 24.5. And wherever the stimulus in the output ring and the response in
the input ring are recorded or analysed side by side, $\Delta$ lines them up.

Two clocks make $\Delta$ drift. With input and output on different devices whose clocks differ by the fraction
$\epsilon$, $\Delta$ moves by $\epsilon f_s$ frames per second and the phase walks at

$$
\frac{d\theta}{dt} = 2\pi h f \epsilon. \tag{46}
$$

On one device the output tests found at most 0.05 ppm (Table 27), which gives
$2\pi \times 1000\ \mathrm{Hz} \times 5 \times 10^{-8} = 3.1 \times 10^{-4}$ rad/s, or $0.018^\circ$/s, at 1 kHz.
For two devices, 10 ppm and 100 ppm are cases, not measurements: $3.6^\circ$/s and $36^\circ$/s at 1 kHz.
With two clocks a generator reference cannot hold a phase; the PLL on a recorded reference (Table 36) or the ratio to a
second input does.

A constant offset removes a pure delay and nothing else. The hardware also shifts the phase in ways that are no
delay: an AC-coupling high-pass of corner $f_\mathrm{hp}$ leads by $\arctan(f_\mathrm{hp}/f)$, and minimum-phase
converter filters bend the phase near the band edge. The corners of this laptop's inputs are not known here; for
corners of 2 Hz and 20 Hz, cases, the lead is $5.7^\circ$ and $45^\circ$ at 20 Hz and $0.11^\circ$ and $1.1^\circ$ at
1 kHz. So a single-channel phase against the generator is absolute only up to the measuring system's own phase,
for the session pair, channel and sample rate of the offset. This matters little in practice: the amplitude does
not depend on it, a change of phase over time or with a parameter is unaffected because the system's phase is
constant, and an absolute phase comes from the ratio to a reference channel (below) or from a loopback
calibration of the system's response at the frequencies used.

The ratio to a reference channel removes $\Delta$ altogether. If the output feeds both the device under test and,
by a cable, a second input, a demodulator on the device's channel divided by one on the cable's channel shares the
same $\Delta$ in numerator and denominator, and their phase difference is the device's alone, with any delay or phase
common to both channels cancelled, that of the converters included; what remains is the two channels' own difference
(component tolerances), which one signal fed to both inputs measures. This needs a second input but no measurement of $\Delta$; Section 24.5 is for
the single-channel case.

### 24.5 Measuring the offset from the page

The lock-in page measures or sets the offset $\Delta$ in frames for both the generator trigger and the
lock-in. The gateway sends it to the engine by code 35. A reopen of either stream makes the previous value
stale. Measure again before using it for a phase reference. The frame difference includes the relative
start times of capture and playback. Its value in milliseconds can therefore change across sessions even
with identical cables. The time beyond the timestamps estimates the part the drivers do not account for.
To isolate the excess delay of an analog loop over a digital return, subtract their offsets in the same
session, then divide by the sample rate.

The chosen method (Figure 43) is the loopback probe's, run by the gateway. On the user's command it starts a short
noise burst on the chosen outputs with the generator's noise source, reads the output ring and the input ring, takes a
coarse $\Delta$ from the block records' time stamps of the two rings (the input index and the output index of the same
instant), cross-correlates output and input by FFT in a window round the coarse value, and takes the fraction of a
frame from the slope of the cross-spectrum's phase once the integer lag is removed. The probe's parabola through the
highest peak and its neighbours is biased for broadband noise, whose correlation peak is about one frame wide: on
synthetic signals it missed a delay of 1234.3 frames by 0.12 frames, where the phase slope missed it by 0.004. Table 27
validates the method: the fine value
differed from the coarse one by 26.0 to 98.6 ms and, in 14 of the 15 runs without a stall, stayed within
0.02 frames over 9.2 s. The result goes to the engine
by code 35 and into the gateway's state with the two sessions it belongs to and the ratio of the highest peak to the
next, as a measure of trust. Reading the output ring makes the result independent of where the burst starts, since
both rings carry their own indices.

Three other methods were weighed. The impulse response of an FRA sweep through a loopback (Figure 44) gives the same
offset from its peak and costs no extra sound when a sweep is run anyway, but it needs that sweep. The phase slope of
two generator-referenced demodulators at two frequencies (Figure 45) refines the fraction by Eq. (45) read backwards,
$\delta = \delta\theta\, f_s / [2\pi h (f_2 - f_1)]$, with an ambiguity of $f_s/(f_2 - f_1)$ frames, so it can only
refine a known offset; measured through a device, the device's own group delay adds in, which is wrong for an offset
meant to describe the measuring system and right only if the device's delay is to be removed. The time stamps alone
(Figure 46) miss the latency outside them, 26.0 to 98.6 ms in Table 27, and are rejected except as the centre of the
correlation's window.

![Figure 43](figures/framework_delta_correlation.png)

*Figure 43. The chosen way to measure the offset: the gateway plays a short noise burst through a loopback (a cable, or
the room), reads both rings, and finds the offset by correlation in a window round the coarse value from the time
stamps, with a parabola for the fraction of a frame; the result goes to the engine and into the state with its
sessions. Drawing: `scripts_archive/fig_feedback_delta.py`.*

![Figure 44](figures/framework_delta_fra.png)

*Figure 44. The limited alternative: the peak of the impulse response of an FRA sweep through a loopback. Drawing:
`scripts_archive/fig_feedback_delta.py`.*

![Figure 45](figures/framework_delta_slope.png)

*Figure 45. The limited refinement: the fraction of a frame from the phase slope of two generator-referenced
demodulators. Drawing: `scripts_archive/fig_feedback_delta.py`.*

![Figure 46](figures/framework_delta_stamps.png)

*Figure 46. The rejected method: the offset from the time stamps alone, kept only to centre the correlation's window.
Drawing: `scripts_archive/fig_feedback_delta.py`.*

The work, in order. Items 1 to 4 are built (`frontend/scm_client/delta.py`, the gateway's `delta` record and
message, the lock-in page's folded section, and `interfaces.md` Section 8), with the cases of Table 44 marked
below as the first version's; `frontend/checks/delta_check.py` checks the estimator on synthetic signals and
`delta_end_to_end_check.py` the whole path through the engine and the gateway.

The first runs through the room, on this laptop's loudspeakers and microphone with the input opened raw in shared
mode, showed three things. The offset repeats: six measurements in one session lay within 617.87 to 618.01
frames, a spread of 0.13 frames, and two in another session 0.31 frames apart. The same sound arrives again
0.54 or 0.98 ms after the main peak (the loudspeaker's ringing, or a reflection some 20 to 35 cm longer), so with
a guard of 0.5 ms round the peak the ratio to the next peak was only 2.5 to 3.3 and most measurements were
refused; a guard of 2 ms, which counts those arrivals as part of the peak, gave a ratio of 7.0. And the fine offset
lay $-0.7$ to 10.2 ms beyond the coarse one from session to session, less than the 26.0 to 98.6 ms of Table 27,
whose runs opened the streams differently; the coarse value from one block record jitters by several
milliseconds here, which is enough to centre the window. The loop estimate came to 128.5 and 133.8 ms, a
crossover of 0.93 Hz, in line with Section 24.1.

1. **One offset in the gateway.** A record `delta` in the gateway's state, replacing the `delta` field of the scope's
   settings: the value in frames with its fraction, its source (measured, set by hand, or not set), the input and
   output sessions it belongs to, when it was measured and the peak ratio. It is stale when either session differs
   from the streams' present ones; the scope's generator trigger and the lock-in use the same value, as the engine
   does.
2. **The measurement in the gateway.** The C++ gateway selects a new noise seed for each burst so a repeat
   cannot lock onto an earlier burst. To reduce USB packet jitter, the gateway projects the newest 64
   block positions per stream to one instant and subtracts the median playback position from the median
   capture position. It skips gap and timestamp-error records, clips the search to the
   beginning of a new capture and rejects a silent return. A changed stream or a newer manual setting
   invalidates a measurement in progress. The engine also checks the stream pair when it executes code 35.
   The stepped FRA independently measures its alignment pilot and fits the same phase slope on the aligned
   pilot samples, correcting for reversed polarity. Both estimators fall back to a parabola if the fit fails.
3. **The lock-in page.** A folded section for the offset: the value in frames and in milliseconds, its source and
   whether it belongs to the present streams (in the status colours), a field to set it by hand, and a Measure button
   with the level and the outputs of the burst. A demodulator with the generator as reference shows "offset not set"
   or "offset stale" in its row, as the page now flags other disagreements.
4. **The messages.** A page message `delta` with an action `measure` or `set` and the state record, in `interfaces.md`
   Section 8. The stream keys and the measurement quality accompany the accepted value.

The implemented search starts at ±0.25 s and widens to ±1 s if needed. The peak must exceed or equal
twice the strongest competitor more than 2 ms away. Measurement starts only on request.

For a USB interface such as the E2x2, choose its exclusive rate on either side of an ALSA card. A common
clock requires reopening both directions, which stops the generator and invalidates the offset. The rate
selector and failure recovery are specified in `interfaces.md` Section 17.6. The browser loopback check
compares the gateway's estimate with an independent whole-burst correlation and with the stepped FRA pilot
in one session. The test uses output 1 wired to the two analog inputs. It also checks digital returns when
present. At high sample rates, increase FFT length to keep the lowest frequencies of interest above the
window's DC lobe, excluded from spectrum measurements.

*Table 44. Parameters of the offset's measurement, their cases and their consequences; none is chosen yet.*

| Parameter | Cases | Consequence |
|---|---|---|
| Burst | White noise; a maximum-length sequence | Noise needs no period; a sequence gives a cleaner correlation with an ambiguity of its period |
| Length | 0.25, 0.5, 1 s | Processing gain and robustness against room noise, against sound played |
| Level | $-30$, $-20$ dBFS | Signal over the room's noise, against loudness and the device's level limit |
| Search window | $\pm 0.25$ s round the coarse value, widened to $\pm 1$ s when the peak lies at its edge (as the probe does) | Time to compute against the chance of missing the peak |
| Acceptance | Peak over the next peak at least 2, 3 or 5 | A wrong offset against a refused measurement in a reverberant room |
| When to measure | On the user's command only; or offered after each reopen | No unexpected sound against an offset that is always current |
| Refinement | None; the phase slope of Eq. (45) through a loopback | A fraction to about 0.02 frames (Table 27) against a finer one at high frequencies |

## 25. HP's dynamic signal analysers compared

From the early 1980s until 2018 the bench instrument for spectra, frequency responses and noise up to about 100 kHz
was the dynamic signal analyser, and HP's line (later Agilent's and Keysight's) set what one did: an FFT analyser with
a built-in source, two or four inputs from dc, frequency responses from swept sines and from noise, and programs that
ran on the instrument. Many are still in laboratories, and a measurement program on a sound card is weighed against
one as often as against the programs of Section 20. This section compares the program with the six models, the
3561A, 3562A, 3563A, 35660A, 35665A and 35670A: their features, in the last column of Figure 17, and their hardware
against a current audio interface. The documents behind every mark and number are listed with their pages in
`research_records/hp_dsa_findings.md`; the eight rows that the analysers added to the matrix were marked for the 16
programs in `research_records/dsa_rows_findings.md`. The numbers below come from `scripts_archive/fig_dsa.py`.

**Six models in two generations.** Table 45 lists them. The first generation sampled at 256 kHz with a 13-bit
converter built from two passes of an 8-bit one [H8, pp. 13–15; H9, p. 9]; the second at 262 144 samples per second
with a 16-bit converter, again of two 8-bit passes [H2, pp. 1-9, 8-18]. Both specify their distortion, spurious and
alias products at least 80 dB below full scale. The 35670A was the last: Keysight discontinued it on 1 December 2018
[H11] and points audio measurements to its U8903B audio analyser [H1, p. 1].

*Table 45. HP's dynamic signal analysers. The prices are list prices from HP's catalogues.*

| Model | Introduced | Inputs and frequency range | Converter | Distortion, spurs and aliases below full scale | List price |
|---|---|---|---|---|---|
| 3561A | October 1983 [H5, p. 3] | 1 channel, to 100 kHz [H7, p. 1-7] | 13 bits in two passes, 256 kHz [H8, pp. 13–15] | ≥ 80 dB [H7, p. 1-7] | \$14 000 in 1993 [H10] |
| 3562A | 1984 [H5, p. 3] | 2 channels, to 100 kHz [H4, p. 1-7] | the 3561A's design [H9, p. 9] | ≥ 80 dB [H3, p. 17] | \$21 600 in 1993 [H10] |
| 3563A | 1989, "new" in 1990 [H6; H10] | 2 analog channels and two 16-bit digital inputs, to 100 kHz [H6, pp. 2-1, 2-3] | 13 bits internally [H6, p. 2-3] | ≥ 80 dB [H6, p. 2-2] | \$26 900 in 1993 [H10] |
| 35660A | 1988, "new" in 1989 [H10] | 2 channels; 102.4 kHz on one, 51.2 kHz on two [H10] | not stated | ≥ 70 dB [H10] | \$12 500 in 1989 [H10] |
| 35665A | 1991 [H10] | as the 35660A [H10] | not stated | ≥ 72 dB [H10] | \$13 250 in 1993 [H10] |
| 35670A | 1993, discontinued 1 December 2018 [H10; H11] | 2 or 4 channels; 102.4 kHz on one, 51.2 kHz on two, 25.6 kHz on four [H1, p. 4] | 16 bits in two 8-bit passes, 262 144 per second [H2, pp. 1-9, 8-18] | ≥ 80 dB, 90 dB typical [H2, p. 1-5] | \$16 900, and \$5 000 more for four channels, in 1993 [H10] |

**The analysers lead in network analysis, the program in audio tests.** Of the 67 features of Figure 17, the
analysers offer 31 fully and 17 in part. Of the 47 that the program offers, they offer 37 at least in part. The other
10 are audio tests that came after them or lay outside their purpose: THD+N, the dynamic range with a $-60$ dBFS tone,
the difference-frequency and multitone distortion figures, distortion against frequency and against level,
maximum-length sequences and
their responses, impulse responses from logarithmic sweeps, and fractional-octave smoothing. For those tests HP sold
a different instrument, the 8903B audio analyser [H10]. In turn, the analysers fully offer 8 features that the
program does not offer yet: order tracking with a tachometer, arbitrary waveforms, the stepped sine with automatic
resolution and level, curve fitting with pole-zero synthesis, the automation interface, math on traces, limit lines
with pass/fail, and programmed test runs. The zoom FFT is also still to add, the program analysing chosen frequencies
with the lock-in's demodulators and the harmonic meters instead (Section 20). Two of the 8, the arbitrary waveforms and
the automation interface, exist in the engine already. Of the 8, math on traces is offered by the most of the 16
programs (Section 20). The gain and phase margin of a loop, which the analysers offer and none
of the 16 programs does, is built here (Section 28).

**Noise relative to full scale needs converting before it can be compared.** The analysers state their noise as a
density on the most sensitive range or as a floor in each FFT bin; the interface states a dynamic range over 20 Hz to
20 kHz. The 35670A's typical floor is $L_\mathrm{bin} = -83$ dB below full scale in each bin, at the 51.2 kHz span
with the flat-top window and 64 averages, on ranges above about $-35$ dBV [H2, p. 1-5]. In a band $B$ the noise below
full scale is

$$
N_B = L_\mathrm{bin} - 10 \log_{10}\frac{\Delta f_\mathrm{bin}}{1\ \mathrm{Hz}} + 10 \log_{10}\frac{B}{1\ \mathrm{Hz}}, \tag{47}
$$

with $\Delta f_\mathrm{bin}$ the noise bandwidth of a bin. The flat-top window's is 0.4775 % of the span at 800 lines
and twice that at 400 [H2, p. 1-6], and the specifications assume 400 lines unless they say otherwise [H2, p. 1-2],
so $\Delta f_\mathrm{bin} = 2 \times 0.004775 \times 51\,200\ \mathrm{Hz} = 489.0$ Hz and, for $B = 20$ kHz,
$N_B = -83 - 26.89 + 43.01 = -66.9$ dB. On the $-51$ dBV range the floor is $-70$ dB in each bin, and
$N_B = -70 - 26.89 + 43.01 = -53.9$ dB. The 3562A states its noise only on the $-51$ dBV range, as at most
$-134$ dBV/√Hz from 20 Hz to 1 kHz and $-144$ dBV/√Hz from 1 kHz to 100 kHz [H3, p. 17]; from 20 Hz to 20 kHz that
is $10 \log_{10}(980 \times 10^{-13.4} + 19\,000 \times 10^{-14.4}) = -99.4$ dBV, 48.4 dB below that range's full
scale of $-51$ dBV.

For the interface, the Focusrite Scarlett 2i2 of the fourth generation, the line input at its lowest gain takes
+22 dBu, that is $V_\mathrm{FS} = 22 - 2.22 = 19.78$ dBV (0 dBu is 0.775 V) [S1, p. 43], and its noise was measured
in a loopback from its own output at 192 kHz as 110.4 dB below full scale, unweighted, from 20 Hz to 20 kHz [S2].
As a density over the band,

$$
e_\mathrm{n} = V_\mathrm{FS} - 110.4 - 10 \log_{10}\frac{B}{1\ \mathrm{Hz}} = 19.78 - 110.4 - 43.01
= -133.6\ \mathrm{dBV}/\sqrt{\mathrm{Hz}}, \tag{48}
$$

or 208 nV/√Hz. Its microphone input states an equivalent input noise of $-127$ dBu A-weighted [S1, p. 43]. Taken as
white noise over the A-weighting's noise bandwidth $B_\mathrm{A} = 12\,467$ Hz (Section 21),

$$
e_\mathrm{n} = -127 - 2.22 - 10 \log_{10} 12\,467 = -170.2\ \mathrm{dBV}/\sqrt{\mathrm{Hz}}, \tag{49}
$$

or 3.1 nV/√Hz. Eq. (49) holds only as far as the noise is white: a preamplifier's noise rises at low frequencies,
where the A-weighting hides it, and the guide does not state the source impedance of its measurement.

**The interface is quieter relative to full scale; the analysers reach dc and come calibrated.** Table 46 compares the
3562A of 1984 and the 35670A of 1993 with the Scarlett 2i2, from its maker's specifications [S1] and two independent
measurements [S2, S3], and Figure 47 shows the distortion and noise.

*Table 46. Two of HP's analysers against a current two-channel USB audio interface.*

| Quantity | HP 3562A (1984) | HP 35670A (1993) | Scarlett 2i2, 4th generation | What it means here |
|---|---|---|---|---|
| Frequency range | to 100 kHz on two channels [H4, p. 1-7] | 102.4 kHz on one channel, 51.2 kHz on two, 25.6 kHz on four [H1, p. 4] | 20 Hz–20 kHz within ±0.05 dB [S1, p. 43]; at 192 kHz, 0.45 dB down at 50 kHz and more than 5 dB down near 78 kHz, read from a measured response [S3] | Ultrasound to about 50 kHz, and only at 192 kHz |
| Coupling, lowest frequency | dc, or ac less than 3 dB down at 1 Hz [H3, p. 17] | dc, or ac less than 3 dB down at 1 Hz [H2, p. 1-8] | ac only; an equivalent corner of about 3 Hz, from the measured response [S3] | Vibration, control loops and drifts below a few hertz need a dc-coupled front end |
| Input ranges | +27 to −51 dBV in 1 dB steps, with autorange [H3, p. 17] | +27 to −51 dBV in 2 dB steps [H2, p. 1-8] | line input +22 dBu (+19.8 dBV) at the lowest gain; 69 dB of gain in 1 dB steps [S1, p. 43] | A similar span of ranges, set in the interface's own software rather than by the program |
| Input impedance, largest input | 1 MΩ, < 100 pF; ±42 V peak on the ranges above −12 dBV, ±18 V peak below [H3, p. 17] | 1 MΩ, 90 pF; 42 V peak [H2, p. 1-8] | line 60 kΩ, instrument 1 MΩ; 13.8 V peak on the line input [S1, p. 43] | High-impedance sources need the instrument input or a buffer |
| Distortion and spurs below full scale | ≥ 80 dB [H3, p. 17] | ≥ 80 dB, 90 dB typical [H2, p. 1-5] | THD+N −100 dB at −1 dBFS [S1, p. 43]; THD 0.00053 % (−105.5 dB) in loopback at 48 kHz [S2] | 20 to 25 dB lower |
| Noise from 20 Hz to 20 kHz below full scale | 48.4 dB on the −51 dBV range, from its density limits; not stated on the higher ranges | 66.9 dB typical on the ranges above −35 dBV, 53.9 dB on the −51 dBV range (Eq. 47) | 110.4 dB unweighted, in loopback at 192 kHz [S2] | About 43 dB lower |
| Input noise density at the most sensitive setting | 63 nV/√Hz (−144 dBV/√Hz) from 1 to 100 kHz, at most [H3, p. 17] | 100 nV/√Hz (−140 dBV/√Hz) above 1.28 kHz, at most [H2, p. 1-6] | microphone input 3.1 nV/√Hz (Eq. 49); line input at the lowest gain 208 nV/√Hz (Eq. 48) | The microphone preamplifier is 26 to 30 dB quieter, behind a 3 kΩ input |
| Absolute accuracy | ±0.15 dB ±0.015 % of the range [H3, p. 17] | ±2.92 % (0.25 dB) of the reading ±0.025 % of full scale; ±0.15 dB at 1 kHz [H1, p. 4] | not stated | Readings in volts need the calibration of Table 29 (Eq. 40) |
| Channel match | ±0.1 dB, ±0.5° [H3, p. 17] | ±0.04 dB, ±0.5° [H2, p. 1-7] | not stated | Two-channel ratios need the loopback calibration of Table 29 |
| Crosstalk | −140 dB [H3, p. 17] | not found | −95.2 dB in loopback at 48 kHz [S2] | |
| Source distortion | −60 dB to 10 kHz, −40 dB to 100 kHz [H3, back cover] | −60 dBc below 30 kHz, −40 dBc above [H2, p. 1-11] | line output THD+N −109 dB [S1, p. 43] | The output is about 45 dB cleaner |
| Transducer supply, tachometer | none on the 3562A; an ICP supply on the 3561A [H7, p. 1-7] | ICP supply, 4.25 mA at 26 to 32 V; tachometer to 491 519 RPM [H2, p. 1-8; H1, p. 7] | none | Accelerometers with ICP electronics and a tachometer need an external supply and a channel |
| Frequency reference | ±0.004 % [H4, p. 1-7], or an external 1 to 10 MHz reference [H3, p. 17] | ±30 ppm [H1, p. 4] | not stated | Frequencies are on the interface's own clock |

![Figure 47](figures/framework_dsa_comparison.png)

*Figure 47. (a) Distortion and spurs, and noise from 20 Hz to 20 kHz, below full scale: the analysers' spurious-free
range (specification), the 35670A's noise from its typical floor (Eq. 47), and the Scarlett 2i2's THD+N at
$-1$ dBFS (maker) and noise measured in loopback, unweighted. (b) Input noise density at the most sensitive setting:
the analysers' specified maximum on the $-51$ dBV range, the interface's line input at its lowest gain (Eq. 48) and
microphone input from its equivalent input noise (Eq. 49). Drawing and numbers: `scripts_archive/fig_dsa.py`.*

**What an interface cannot give, and what software can.** The interface's distortion is 20 to 25 dB and its noise
about 43 dB lower relative to full scale than the analysers', and its microphone input is 26 to 30 dB quieter in
density than their most sensitive range. The analysers keep five advantages in hardware: dc coupling, 1 MΩ inputs that
take 42 V peak, a range to 100 kHz on two channels, a transducer supply with a tachometer input, and a factory
calibration of ±0.15 to ±0.25 dB absolute and ±0.04 to ±0.1 dB between channels. The calibration of Table 29
(Eq. 40) and the loopback calibration can bring the interface's absolute level and channel match as close as its
stability allows, which has not been measured here; the other four need an analog front end ahead of the interface,
or an interface that has one. The features in which the analysers lead are all software and can be built here: math
on traces and limit lines are small pieces of work, and curve fitting, order tracking and the stepped sine's
automatic resolution larger ones.

## 26. Aliasing when the program decimates

Whenever a stage filters a signal and then keeps only every $D$-th value, whatever the filter left above half the new
rate folds into the band that remains. The lock-in does this today, and a zoom spectrum (the row "zoom FFT" of Table
29) would. The question is whether folding can make the program report something that is not there, in a spectrum and
in the lock-in alike. This section lists where the program filters before it keeps fewer values, derives what folding
does and what it cannot do, bounds what keeping the filter's value at every $D$-th frame (picking) would cost the
lock-in, states what a zoom spectrum needs, derives the decimation that the lock-in uses instead, $K$ means over the
$D$ frames before each output, with its delay, does the same for the value that the feedback controller reads, and
lists the choices. `scripts_archive/lockin_alias_checks.py` checks every number: it copies the lock-in's filter and decimation
from `engine/src/lockin.cpp` and runs 56 checks, whose output is in
`research_records/lockin_alias_checks_output.txt`. Figure 48 comes from `scripts_archive/fig_alias.py`.

**Four stages filter before fewer values are kept.** Table 47 lists them with the kind of filter each one is.

*Table 47. Where the signal is filtered before fewer values are kept.*

| Stage | Kind of filter | What it protects | Its protection |
|---|---|---|---|
| The interface's converter | The analog input stage, then the converter's decimation filter, fixed digital hardware in the chip | Every result at the full rate: scope, spectrum, spectrogram, meters, recorder, and the lock-in's input | In the Scarlett 2i2's CS5381 at 48 kHz: within 0.1 dB up to 0.47 $f_s$, at least 95 dB down from 0.58 $f_s$ [S4, p. 7] |
| The lock-in's output | One to four first-order sections, or a mean over whole periods of the reference (software; the user sets the sections, $\tau$ and the periods), then $K = 1$ or 2 means over the $D$ frames before each output (software; the user sets $K$, 2 by default) | $X$, $Y$, $R$, $\theta$, the strip chart and the statistics | The rate rule, at least 40 dB down at half the output rate (interface note, Section 16.1), and the means' zeros of order $K$ at every multiple of the output rate (Eq. 55) |
| The feedback controller's read | The fast demodulator's one first-order section, or a mean over one period of $f_d$ and one section (software; the user sets them), then the newest value taken each time the render thread fills a block (software, fixed by the block length) | The actuator value that the controller computes (Section 24.2) | With the one-period mean, its zeros at $2 f_d$ and at every harmonic of $f_d$; with one section, none beyond it |
| A zoom spectrum, proposed | A decimation filter fixed in the program (software) | Every bin of the zoomed span | To be designed to Eq. (54) |

The scope, the spectrum, the meters and the frequency-response measurement work on every sample at the full rate, so
the program adds no folding to them. What reaches them from above half the sample rate is set by the converter: an
input between 0.5 $f_s$ and 0.58 $f_s$ is not yet 95 dB down in the CS5381 and folds to between 0.42 $f_s$ and 0.5
$f_s$, 20.2 to 24 kHz at 48 kHz. The top of every full-rate spectrum, above 0.42 $f_s$, can therefore hold folded
components attenuated by less than 95 dB. The program cannot remove them, only mark that band.

**Folding moves what the filter left; it does not make it larger.** Let the filter $H$, running at $f_s$, leave a
residue $c\,H(g)\,e^{i 2\pi g n/f_s}$ at an offset $g$ from the reference. Keeping the values at $n = mD$, at the
output rate $f_\mathrm{out} = f_s/D$, gives

$$
c\,H(g)\,e^{i 2\pi g m D/f_s} = c\,H(g)\,e^{i 2\pi g' m/f_\mathrm{out}}, \qquad
g' = g - k f_\mathrm{out}, \quad k = \mathrm{round}(g/f_\mathrm{out}). \tag{50}
$$

The kept values cannot be told from a component at $g'$, between $-f_\mathrm{out}/2$ and $f_\mathrm{out}/2$, with the
amplitude that the filter left. Decimation never enlarges a residue; it changes its frequency, and a residue whose
offset is a whole multiple of $f_\mathrm{out}$ lands at $g' = 0$. An input line $x = a\cos(2\pi f t + \psi)$ gives the
mixer of Eq. (25), at harmonic $h$ of the reference frequency $f_r$, two residues:

$$
\sqrt{2}\,x\,e^{-i 2\pi h f_r t} = \frac{a}{\sqrt{2}} \left( e^{i(2\pi (f - h f_r) t + \psi)}
+ e^{-i(2\pi (f + h f_r) t + \psi)} \right), \tag{51}
$$

at $g_1 = f - h f_r$ and $g_2 = -(f + h f_r)$. For the component being measured, $f = h f_r$, the first is the
measurement at $g_1 = 0$ and the second is the $2f_r$ term of Eq. (29), at $g_2 = -2 h f_r$.

**For the lock-in, only lines that land on or near 0 Hz matter.** Up to the zoom spectrum, this section takes picking,
the simplest decimation, which keeps the filter's value at every $D$-th frame; the means that the lock-in takes
instead are derived after it. The lock-in reports the mean of its outputs over the
statistics window $T_w$. A residue at $g' \neq 0$ is a ripple in the outputs, which the mean over whole periods of it
removes and a mean over $T_w$ reduces to at most about $1/(\pi |g'| T_w)$. A residue at $g' = 0$ is a constant: it
adds $(a/\sqrt{2})\,H(g)$ to $Z$, and no averaging removes it. One within about $1/T_w$ of 0 Hz is a slow wobble that
looks like drift. Without decimation the same residue would have stayed a ripple at $g$ and averaged away. The lock-in
is therefore exposed to lines at $f = h f_r \pm k f_\mathrm{out}$ and at $f = k f_\mathrm{out} - h f_r$,
$k = 1, 2, \ldots$, and the error that such a line causes in $Z$, relative to its own rms amplitude $a/\sqrt{2}$, is
$|H(k f_\mathrm{out})|$, at most $|H(f_\mathrm{out})|$, since the filters' response falls with frequency. The rate
rule bounds it. For $n$ sections, $|H(f)| = (1 + (2\pi f \tau)^2)^{-n/2}$; at the rule's limit
$|H(f_\mathrm{out}/2)| = 0.01$, so $2\pi (f_\mathrm{out}/2)\,\tau = (100^{2/n} - 1)^{1/2}$, and at $f_\mathrm{out}$
the argument doubles:

$$
|H(f_\mathrm{out})| = \left(1 + 4\,(100^{2/n} - 1)\right)^{-n/2}. \tag{52}
$$

Table 48 gives the values (check 4). A line as large as the signal, exactly at such a frequency, thus shifts $X$ and
$Y$ by up to 0.50 % with one section and 0.073 % with four; a line 40 dB below the signal, by a hundred times less.

*Table 48. The largest error from a line that lands on 0 Hz, relative to the line's rms amplitude, at the limit of the
rate rule (Eq. 52).*

| Sections $n$ | $\lvert H(f_\mathrm{out}) \rvert$ | As a fraction |
|---|---|---|
| 1 | $-46.0$ dB | 0.50 % |
| 2 | $-52.0$ dB | 0.25 % |
| 3 | $-57.6$ dB | 0.13 % |
| 4 | $-62.7$ dB | 0.073 % |

The $2f_r$ term is the common case. It lands on 0 Hz whenever $2 h f_r$ is a whole multiple of $f_\mathrm{out}$, which
round numbers make frequent: $f_r = 1$ kHz with $f_\mathrm{out} = 100$ Hz, or $f_r = 50$ Hz with
$f_\mathrm{out} = 100$ Hz. Its relative error is $|H(2 h f_r)|$, Eq. (29). With $f_r = 50$ Hz, $f_\mathrm{out} = 100$
Hz and one section of $\tau = 1$ s, which the rule allows since it asks only 31.8 Hz,
$|H(100\ \mathrm{Hz})| = 1/\sqrt{1 + (2\pi \times 100 \times 1)^2} = 1/628.3 = 1.59 \times 10^{-3}$, or $-56.0$ dB:
$X$ and $Y$ carry a constant error of 0.16 % of the signal, at a phase set by the signal's own. The check reproduces
it to $6 \times 10^{-14}$, and the same filter without decimation, or with the $D$ values averaged, leaves less than
$10^{-12}$ (check 1). At $f_r = 50.3$ Hz the same term lands at 0.6 Hz instead, and the outputs wobble by
$1.58 \times 10^{-3}$ (check 2). With four sections at the same $\tau$ the term is
$(1 + 628.3^2)^{-2} = 6 \times 10^{-12}$ and does not matter.

Folded noise does not matter. Broadband noise folds as well, but it raises the noise density at 0 Hz only by the
fraction

$$
\frac{\Delta S(0)}{S(0)} = 2 \sum_{k \geq 1} |H(k f_\mathrm{out})|^2, \tag{53}
$$

which at the rule's limit is $8.2 \times 10^{-5}$ ($-40.9$ dB) for one section and $1.1 \times 10^{-6}$ ($-59.7$ dB)
for four (check 5). The noise of the mean, and the noise bandwidth that command 50 reports, change by less than 0.0004
dB, and keeping one value in $D$ leaves each output's variance as it was.

The synchronous mean is the weak case. Its response $|\sin(\pi g T)/(\pi g T)|$, with $T$ the length of the mean, has
a zero at every multiple of $1/T$; when $T$ holds whole periods of $h f_r$, the zeros include $2 h f_r$ and every
harmonic of $h f_r$, so these never fold (check 7: $|H(2 f_r)|$ below $10^{-15}$). But the sidelobes fall only as
$1/(\pi g T)$. The rule asks $f_\mathrm{out} \geq 2/T$, and unless $f_\mathrm{out}$ is a whole multiple of $1/T$, a
non-harmonic line one output rate from the reference lands on 0 Hz attenuated only by about
$1/(\pi f_\mathrm{out} T)$. With a mean over 10 periods of 100 Hz, $T = 0.1$ s, and $f_\mathrm{out} = 25$ Hz,
$|H(25\ \mathrm{Hz})| = |\sin(2.5\pi)|/(2.5\pi) = 0.127$, or $-17.9$ dB; with the line's second residue the check
measures an error of 11.3 % of the line's rms amplitude (check 7). For the mean, the rule's 40 dB at half the rate
holds only at that one frequency. The means over the $D$ frames before each output put a zero at exactly that
offset (Eq. 55).

The engine makes the mean a whole number of frames, $L = \mathrm{round}(m f_s/f_d)$ for $m$ periods of the
demodulation frequency $f_d = h f_r$ (`engine/src/lockin.cpp`, line 151), so its zero falls exactly on $2 f_d$ only
when $m f_s/f_d$ is a whole number. Otherwise $L f_d/f_s = m + \epsilon$ with $|\epsilon| \leq f_d/(2 f_s)$. The mean
of $L$ frames has the response $|\sin(\pi g L/f_s)|/(L\,|\sin(\pi g/f_s)|)$ at an offset $g$; at $g = 2 f_d$ its
numerator is $|\sin(2\pi(m + \epsilon))| = |\sin 2\pi\epsilon|$, so it leaves the fraction
$|\sin 2\pi\epsilon|/(L\,|\sin(2\pi f_d/f_s)|)$ of the $2f$ term. At the largest $\epsilon$ the numerator is
$\sin(\pi f_d/f_s)$ and the denominator $2L \sin(\pi f_d/f_s) \cos(\pi f_d/f_s)$, so the fraction is at most
$1/(2L\cos(\pi f_d/f_s)) \approx 1/(2L)$. A mean over 0.1 s at 48 kHz, $L \approx 4800$, leaves at most
$1/(2 \times 4800) = 1.04 \times 10^{-4}$, or $-79.6$ dB; the short means of the feedback path below are where the
rounding matters (check 12).

**A spectrum needs its whole span protected.** A zoom spectrum shows every offset $g'$ in its span, and any residue
with $|g| > f_\mathrm{out}/2$ folds to some $g'$ and appears there as a false line or a raised floor. If the display
shows $|g'| \leq B$, the residues that fold into it come from $|g| \geq f_\mathrm{out} - B$, so the filter must be
flat over the span shown and far down beyond it:

$$
\bigl|\,|H(g)| - 1\,\bigr| \leq \epsilon \quad \text{for } |g| \leq B, \qquad
|H(g)| \leq 10^{-R/20} \quad \text{for } |g| \geq f_\mathrm{out} - B, \tag{54}
$$

with $\epsilon$ the flatness and $R$ the rejection wanted: 80 dB, as the 35670A specifies for alias responses within
its displayed span [H1, p. 5], or 100 dB, to match a current interface's noise floor (Section 25). With
$B = 0.4 f_\mathrm{out}$, a span of 80 % of the output rate, the response must fall from flat to $R$ between 0.4 and
0.6 $f_\mathrm{out}$. The lock-in's filters cannot do that: four sections stay within 0.1 dB only up to 0.076 of their
corner frequency $f_c$ and reach $-80$ dB only at $9.95 f_c$ (check 6). A flat, protected half-span must then satisfy
$B \leq 0.076 f_c$ and $f_\mathrm{out} - B \geq 9.95 f_c$, which leaves
$2B \leq 2 \times 0.076/(9.95 + 0.076) \times f_\mathrm{out} = 1.5$ % of the output rate. An FFT of the lock-in's
output stream is therefore a picture of what the demodulator passes, not a calibrated spectrum. A
finite-impulse-response filter meets Eq. (54) cheaply. Done in halving stages, the last stage runs at
$2 f_\mathrm{out}$ and needs the transition from 0.4 to 0.6 $f_\mathrm{out}$; a Kaiser-window design for $R = 100$ dB
takes 67 taps and is flat within $10^{-4}$ dB (check 8). The earlier halving stages have wide transitions and need
fewer taps, and half-band filters set every other coefficient to zero. Figure 48 shows both cases.

![Figure 48](figures/framework_alias.png)

*Figure 48. (a) The lock-in's filters at the limit of its rate rule: one and four first-order sections, a mean over
$T = 2.5/f_\mathrm{out}$, and one section followed by one and by two means over the $D$ frames before each output
($K = 1$ and 2 in Eq. 55). Dotted: the offsets that land on 0 Hz after decimation; the dot marks the rule, 40 dB down
at half the output rate. (b) What a zoom spectrum
needs (Eq. 54 with $B = 0.4 f_\mathrm{out}$ and $R = 100$ dB): four first-order sections made flat to
$0.4 f_\mathrm{out}$, and a 67-tap Kaiser-window filter at $2 f_\mathrm{out}$. Drawing:
`scripts_archive/fig_alias.py`; numbers: `scripts_archive/lockin_alias_checks.py`.*

**A proper decimation costs little and removes what lands on 0 Hz.** Picking keeps, at full size, whatever the filter
left at the offsets $k f_\mathrm{out}$, and these are exactly the offsets that land on 0 Hz (Eq. 50). A decimating
filter puts zeros there instead. The simplest is the mean over the $D$ frames before each output: a running sum per
demodulator, read and cleared at each output, an integrate-and-dump stage. $K$ such means in cascade form a cascaded
integrator-comb (CIC) decimator of order $K$. Summing the geometric series of one mean and raising it to the power
$K$ gives the response at an offset $g$:

$$
H_K(g) = \left[\frac{1}{D} \sum_{j=0}^{D-1} e^{-i 2\pi g j/f_s}\right]^K
= e^{-i 2\pi g \tau_K} \left[\frac{\sin(\pi g/f_\mathrm{out})}{D \sin(\pi g/(D f_\mathrm{out}))}\right]^K, \tag{55}
$$

where $D/f_s = 1/f_\mathrm{out}$ was used and $\tau_K$ is the delay of Eq. (56). It has zeros of order $K$ at every
$g = k f_\mathrm{out}$, $k = \pm 1, \pm 2, \ldots$, and a gain of exactly 1 at $g = 0$. Near a zero, at
$g = k f_\mathrm{out} + \delta$ and for $D \gg 1$, the denominator is about $\pi (k + \delta/f_\mathrm{out})$, so
$|H_K| \approx |\sin(\pi \delta/f_\mathrm{out})/(\pi (k + \delta/f_\mathrm{out}))|^K \approx (|\delta|/(k f_\mathrm{out}))^K$.
A residue that picking would leave as a wobble at $\delta$ is reduced by that factor, on top of the filter's own
$|H(g)|$. The wobbles that matter are those slower than the statistics window, $|\delta| \lesssim 1/T_w$, and each
order of means multiplies them by at most about $1/(f_\mathrm{out} T_w)$: 40 dB per order at $f_\mathrm{out} = 100$
Hz and $T_w = 1$ s. Check 9 shows it with one section at the rule's limit for $f_\mathrm{out} = 100$ Hz and a line at
$f_r + 1.01 f_\mathrm{out}$, whose residue folds to 1 Hz: picking leaves $-46.1$ dB of the line, one mean $-86.2$ dB
and two means $-126.3$ dB, each as Eq. (55) times the section's response predicts, to within $2 \times 10^{-6}$ dB.
Figure 48 (a) draws both cascades.

**The delay of the means is small against the sections' own, and changes no reading.** Each mean weighs its frames
equally and symmetrically about its centre, so the phase of Eq. (55) is linear in $g$ and every frequency is delayed
alike, by

$$
\tau_K = \frac{K (D - 1)}{2 f_s} \approx \frac{K}{2 f_\mathrm{out}}. \tag{56}
$$

The $n$ sections delay a slow change by $n\tau$ (Section 24.1). At the rule's limit
$f_\mathrm{out} = (100^{2/n} - 1)^{1/2}/(\pi\tau)$, so one order of means adds the share
$\tau_1/(n\tau) \approx \pi/(2n\,(100^{2/n} - 1)^{1/2})$ of it: 1.5 % for one section, 7.8 % for two, 11 % for three
and 13 % for four (check 11, with $D = 48$; the factor $(D - 1)/D$ and the digital sections' delay, half a frame
shorter per section, make the small differences from the formula). Two orders add twice that, and an output rate
above the rule's limit adds less, since $\tau_K$ falls as $1/f_\mathrm{out}$. For the outputs that are measured ($X$,
$Y$, $R$, $\theta$, the strip chart, the statistics and the history) a delay changes no value, only how late each
value follows a change at the input. What the means change is the response to a change, and command 50 must report
it: the settling time grows by at most $K(D - 1)/f_s$, the length of the cascade, after which the means span only
settled values; and the noise bandwidth falls a little, since the means also cut the tail of the sections' response:
by 1.0 % with one mean and 1.4 % with two for one section at the rule's limit, and by 1.8 % and 3.4 % for four
sections (check 11). The droop of Eq. (55), $-0.40$ dB per order at $f_\mathrm{out}/6$, the corner of four sections
at the rule's limit, affects only those changes, never a steady reading, since the means pass 0 Hz with a gain of
exactly 1.

A finite-impulse-response filter like the one a zoom spectrum needs (Eq. 54) is not needed here and would cost more
delay. By the rate rule the lock-in's band, from 0 Hz to the sections' corner, lies well inside $f_\mathrm{out}/2$;
what folds elsewhere in that band is a ripple that the mean over $T_w$ removes, and only what lands on or near 0 Hz
biases a reading, which is where the means put their zeros. The 67-tap filter of check 8 alone delays by
$(67 - 1)/2 = 33$ samples at $2 f_\mathrm{out}$, that is $16.5/f_\mathrm{out}$, before its earlier halving stages are
counted, against $1/(2 f_\mathrm{out})$ per order of means.

**The value that the feedback controller reads is picked as well.** In the feedback design of Section 24.2 the
controller reads the fast demodulator's newest output each time the render thread fills a block of the output, every
$N_b$ frames: $N_b = 480$ for the 10 ms buffer of Section 24.1, a read rate $f_b = f_s/N_b = 100$ Hz at 48 kHz. The
read keeps one value in $N_b$, a decimation by picking, and the fast demodulator's filter is chosen for a short
delay, not for rejection. In the example of Section 24.1, two sections of $\tau = 0.5$ ms at $f_r = 1$ kHz
attenuate the $2 f_r$ term by only 32.1 dB, and $2 f_r = 2\ \mathrm{kHz} = 20 f_b$ lands on 0 Hz. The controller then
reads $Z$ with a constant error of $|H(2 f_r)| = 0.0248$ of the signal (check 10, which reproduces the digital
response to $4 \times 10^{-14}$): up to 2.5 % in amplitude, or $\arcsin 0.0248$, 1.42°, in phase, at an angle set by
the signal's own phase. A loop that holds $Y$ at zero or $R$ at a set value then holds a shifted point, and no loop
gain removes the shift. When $2 f_r$ is not a multiple of $f_b$, the error becomes a wobble at the folded offset,
which the loop follows wherever it is slower than the loop's bandwidth: about 1 Hz for the loops measured on this
computer and about 10 Hz for the short loops of Section 24.1.

Two decimations remove it, at very different costs in delay. The mean over the block before each read, Eq. (55) with
$D = N_b$ and $K = 1$, nulls every multiple of $f_b$ (check 10: below $10^{-13}$), but by Eq. (56) it delays by
$(480 - 1)/(2 \times 48\,000\ \mathrm{Hz}) = 4.99$ ms: 3.7 % of the 134.5 ms loop measured in exclusive event-driven
mode, 38 % of the 13.0 ms loop of an interface whose $T_q + T_x$ is 10 ms (Section 24.1), and more than twice the
2.0 ms that running the demodulator in the capture thread saves. A mean over one period of the demodulation
frequency, $L = f_s/f_d$ frames, puts its zeros at every multiple of $f_d$ instead, so it removes the $2f$ term and
every harmonic of the reference before the read, wherever the reads fall; its delay is
$(48 - 1)/(2 \times 48\,000\ \mathrm{Hz}) = 0.49$ ms at 1 kHz. Followed by one section of 0.5 ms, it removes the $2f$
term entirely (check 10: below $10^{-13}$) with a delay of $0.49 + 0.5 = 0.99$ ms, where two sections delay by 1.0 ms
and leave the term 32.1 dB down. Like the synchronous mean above, the one-period mean is exact only when $f_s/f_d$ is
a whole number: at 1003 Hz, with $L = 48$ and $\epsilon = 0.003$, it leaves $-50.5$ dB, and at worst, near 1010.5 Hz,
where a period of 47.5 frames rounds to 48, $-39.6$ dB (check 12), still 7.5 dB below what two sections leave. After
the one-period mean, lines that are not harmonics of the reference still fold at the read rate, with the attenuation
of the one section that remains. The fast demodulators' second setting (poles 2) is this mean followed by one
section (interface note, Section 16.7).

**What can be chosen.** Table 49 lists the choices with their consequences. The user decided two of them: the lock-in's
outputs take $K$ means over the $D$ frames before each output, with $K = 1$ or 2 as a setting of the bank and 2 by
default, and the fast demodulator's two sections become a mean over one period of $f_d$ followed by one section. The
interface note specifies both and the engine's checks of them (Section 16.7); both are built, and the lock-in's code
belongs to its own line of work (interface note, Section 1). The other choices are open.

*Table 49. Choices about folding; the two decided and built cases are marked.*

| Choice | Cases | Consequence |
|---|---|---|
| How the lock-in keeps one value in $D$ | Pick the filter's value at every $D$-th frame | A line at the frequencies above leaves a constant or slowly wobbling error of up to $\lvert H(f_\mathrm{out}) \rvert$ (Table 48), and up to about $1/(\pi f_\mathrm{out} T)$ with the synchronous mean |
| | Means over the $D$ frames before each output, $K = 1$ or 2 in cascade (Eq. 55): one running sum per demodulator and order. Decided and built, with $K$ a setting of the bank and 2 by default | Every residue at a whole multiple of $f_\mathrm{out}$ is nulled (check 1: below $10^{-12}$), and one at $\delta$ from it is reduced by about $(\lvert \delta \rvert/f_\mathrm{out})^K$ more: 40 dB per order for a 1 Hz wobble at 100 Hz (check 9). The delay grows by Eq. (56), per order 1.5 % of the sections' own for one section and 13 % for four at the rule's limit; the noise bandwidth falls by 1.0 to 3.4 % and the settling time grows by at most $K(D - 1)/f_s$, which command 50 must include; a steady reading has no droop |
| | Keep picking, with a larger margin in the rule, such as 60 or 80 dB at half the rate | Smaller errors, at the cost of higher output rates: more data in the stream and the history |
| The output rate of the synchronous mean | Any rate at or above $2/T$ (as built) | With picking, a non-harmonic line one output rate away can pass at about $-18$ dB; the means before each output null it |
| | A whole multiple of $1/T$ | Every multiple of $f_\mathrm{out}$ lands on a zero of the mean |
| What the feedback controller reads | The fast demodulator's newest value at each render block, after sections only | The $2f$ term lands on 0 Hz whenever $2 f_d$ is a multiple of the read rate: an error of 2.5 % of the signal, up to 1.42° in phase, with two sections of 0.5 ms at 1 kHz and blocks of 10 ms (check 10); the one-section setting leaves more |
| | The mean over the block before each read | Every multiple of the read rate is nulled; 4.99 ms more delay with blocks of 10 ms at 48 kHz, 3.7 % of a 134.5 ms loop and 38 % of a 13.0 ms loop |
| | A mean over one period of $f_d$ in the fast demodulator, with one section after it. Decided and built, in place of the second section (poles 2) | The $2f$ term and the reference's harmonics are removed wherever the reads fall, at 0.99 ms in all, as with two sections of 0.5 ms; exact when $f_s/f_d$ is a whole number, otherwise at least 39.6 dB down (check 12); other lines still fold at the read rate |
| A zoom spectrum | An FFT of the lock-in's output stream | About 1.5 % of the output rate is flat and protected; a view of what the demodulator passes |
| | An engine stage with halving FIR filters to Eq. (54) | Flat to 0.4 $f_\mathrm{out}$ and 100 dB down from 0.6 $f_\mathrm{out}$, with tens of taps per stage |

## 27. A digital filter ahead of the measurements

The frames an interface delivers carry more than the band one wants to measure: a dc offset and drifts below it, hum and
handling noise at its low end, and the converter's noise and any ultrasonic content above it. A measurement analyser
therefore limits the band of its input before it measures: the Audio Precision APx515 offers high-pass and low-pass
"bandwidth limiting filters" ahead of its level and THD+N readings, with the weighting filters cascaded after them [D1,
pp. 49–50]. The user asked for the same in this program: a digital filter in the engine, applied before the
measurements; a page of its own, opened by one button on the main page and laid out like the filter wizards of
commercial instruments; a low-pass and a high-pass; a plot of the response with the magnitude on log-log axes, the phase
and the impulse response; and the lock-in left out of the filter, since it is narrow-band and must respond quickly. This
section gives the design as it was built and the checks it passed; the user's decisions are in Section 27.10.

Three kinds of filter act on an input, and the page names them apart. The interface's analog circuits are hardware:
the Scarlett 2i2's input, for example, is ac-coupled with an equivalent corner of about 3 Hz (Table 46). The
converter's decimation filter is fixed digital hardware inside the chip; it sets the response near $f_s/2$ and cannot
be changed. The filter planned here is software that the user sets, and it acts on the frames after both. The
figures, and every number below, come from `scripts_archive/fig_input_filter.py`, whose printed output is kept in
`research_records/input_filter_numbers_output.txt`.

### 27.1 Analysers and programs offer high- and low-pass filters, set on a response plot

Table 50 lists four filter designers that were read for this plan: a digital filter instrument with a full design
wizard, a bench audio analyser, and two of the programs of Section 20.

*Table 50. Filters in an instrument, an audio analyser and two programs.*

| Program or instrument | Shapes | Types | Orders | How a corner is set | Response shown | Other |
|---|---|---|---|---|---|---|
| Moku:Pro Digital Filter Box [D2] | low-pass, high-pass, band-pass, band-stop, custom (p. 11) | Butterworth, Chebyshev I and II, elliptic, cascaded first-order, Bessel, Gaussian, Legendre (p. 13) | 2, 4, 6 or 8 for one corner; 2 or 4 for two corners (p. 13) | a cursor dragged on the plot, or the value typed (p. 11) | gain in dB against log frequency, switched to phase; a pole-zero plot (p. 11) | passband ripple 0.1–10 dB, stopband 10–100 dB; when the coefficients cannot be represented exactly, a warning and the achievable response in red beside the ideal one in green (p. 13) |
| Audio Precision APx515 B Series [D1] | high-pass and low-pass band limits, both at once (p. 49) | dc or ac coupling; Butterworth; elliptic; AES17 low-pass at 20 and 40 kHz (p. 49) | Butterworth: high-pass 4 poles, low-pass 8; elliptic: high-pass 5 poles, low-pass 8 (p. 49) | Butterworth at its −3 dB point, elliptic at its −0.01 dB point, from 10 Hz to 90 kHz (p. 49) | not part of the specifications | noise bandwidth $\approx 1.006\,F_\mathrm{LP}$ for the Butterworth low-pass; ac coupling typically −3 dB at 4.1 Hz with 2 poles; weighting cascaded with both filters; an arbitrary 30-pole input equaliser (pp. 49–50) |
| SIGVIEW 9.1 [M9] | low-pass, high-pass, band-pass, band-stop (p. 91) | Bessel, Butterworth, Chebyshev (p. 91) | set by the user, with the passband ripple (p. 91) | the band's edges typed in Hz (p. 91) | none in the dialog (p. 91) | a tool from the Signal tools menu, applied to a signal; an option to reset the filter after each processed block (p. 91) |
| Soundcard Oscilloscope 1.47 [M15] | low-pass, high-pass, band-pass, band-stop (p. 7) | Butterworth (p. 7) | 10 (p. 7) | sliders for each channel, which a Sync box links (p. 7, the manual's Figure 9) | none; the effect is seen on the scope (p. 7) | its controls open in a separate window from a button; closing the window restores the original settings (p. 7) |

The plan takes from each what fits a measurement program. From the analyser: corners defined at −3 dB, a high-pass
and a low-pass that act together, orders of 4 and 8 for the audio band, and a readout of the noise bandwidth, which an
rms noise reading needs. From the instrument's wizard: a plot of the realised response with the corners as cursors
that are dragged or typed, the type's description next to its selector, and a warning when the realised filter
differs from the design. From the oscilloscope program: the filter's controls in a window of their own while its
effect shows on the scope. SIGVIEW's option to reset the filter at every block is not taken: a filter on a continuous
input must run on across blocks, and it starts again only where the input itself breaks (Section 27.5).

### 27.2 The filtered frames go into a ring of their own

Three places for the filter were weighed. In the chosen design, Figure 49, the capture thread filters each packet
right after ingest has written it to the raw ring, as it already feeds the fast demodulators there (`fast_feed` in
`engine/src/ingest.cpp`), and writes the result to a second stream mapping, the filtered ring. That ring has the
layout of every stream mapping (Section 5), the raw ring's sample rate, channels and capacity, and the same indices:
filtered frame $n$ is raw frame $n$ after the filter. Its block records repeat the raw ring's breaks and add one at
each change of the filter. A reader takes either ring, through the same reader code, and the raw frames stay
available. The lock-in stream (Section 22) is already such a derived mapping, so nothing in the readers is new.

![Figure 50](figures/framework_filter_stream.png)

*Figure 49. Chosen: the capture thread filters each packet after ingest and writes a filtered ring beside the raw
ring, with the same indices and breaks. The scope, the spectrum and the meters read the filtered ring; the lock-in and
the feedback always read the raw ring, and the recorder and the FRA do unless the user chooses otherwise (Section 27.6).
The gateway designs the filters and loads their sections into the engine; the Filters page plots the designs. Drawing:
`scripts_archive/fig_input_filter.py`.*

The other two places are worse. Filtering inside ingest, before the ring is written (Figure 50), saves the second ring,
but every reader then loses the raw frames: a recording carries the filter for good, and the FRA and the lock-in
measure the filter's response along with the device's. A filter inside each reader (Figure 51) keeps the raw ring
alone, but each copy has its own state and starts again at its own breaks, so the scope, the spectrum and the meters
would each show the transient of a change at a different time, and the cost grows with the number of readers.

![Figure 51](figures/framework_filter_ingest.png)

*Figure 50. Limited: the filter inside ingest, so that the only ring holds filtered frames.*

![Figure 52](figures/framework_filter_reader.png)

*Figure 51. Rejected: a filter inside each reader, each with its own state and restarts.*

**The capture thread, not the processing thread.** The filter could also run in the processing thread, which reads the
raw ring every few milliseconds (Sections 22 and 23). A reader there can fall behind and miss frames, which would put
breaks into the filtered ring that the raw ring does not have, and the FRA and the recorder would then depend on the
live processing's schedule. In the capture thread the filter sees every frame exactly once. Its cost is small. With both
filters at order 8 there are $n_\mathrm{sec} = 8$ second-order sections per channel, and with $C = 2$ channels at
$f_s = 192$ kHz the thread updates $n_\mathrm{sec} C f_s = 8 \times 2 \times 192\,000 = 3.07 \times 10^6$ sections a
second. SciPy's compiled cascade in 64-bit float, `sosfilt` [D6], took 5.1 to 8.1 ms for one second of such data in
three runs on this computer (1.7 to 2.6 ns per section update), that is 0.5 to 0.8 % of one core; for a 10 ms packet it
adds about 80 µs. The engine's loop will be measured in the checks (Section 27.9). The filtered ring of the default
length of 10 s (`--ring-seconds`) holds $10 \times 192\,000 \times 2 \times 4$ bytes = 15.4 MB.

### 27.3 Two families of filter, orders 1 to 8, with every corner at −3 dB

**Families.** Butterworth, with the flattest passband for its order and a monotonic response [D2, p. 13], is the
default, and the one an analyser uses for its band limits [D1, p. 49]. Bessel keeps the group delay nearly constant in
the passband, so a waveform keeps its shape [D2, p. 13] and a step overshoots little, which suits the scope; in the
sampled filter this holds only for corners well below $f_s/4$ (the time responses below). Its slope beyond the corner
is gentler. Chebyshev and elliptic filters are steeper for the same order but have ripple; they are
needed only for a brick-wall low-pass like the AES17 filter, and are left for later (Section 27.10). Both families are
designed with their corner $f_c$ at the −3 dB point, as the analyser defines its Butterworth corners [D1, p. 49]. For a
Bessel filter this is SciPy's normalisation `mag` [D4], not the default, which places the midpoint of the phase at
$f_c$.

**Orders.** One to eight for each side. A first-order high-pass is what a coupling capacitor gives; HP's 35670A
specifies its ac coupling as less than 3 dB down at 1 Hz (Table 46). The instrument of Table 50 offers only even orders
[D2, p. 13], but an odd order costs only one first-order section more.

**From the analog prototype to the sections.** The gateway designs each filter with SciPy
(`frontend/scm_client/input_filter.py`) and loads its sections into the engine, which checks that they are finite and
stable and runs them, so that a new type needs no code in the engine. After a change of the sample rate the engine
passes the input through unfiltered until the gateway has designed and loaded the filter again.
The analog low-pass prototype with its corner at 1 rad/s has, for a Butterworth filter of order $n$, the poles

$$
p_k = \exp\!\left(j\pi\,\frac{2k + n - 1}{2n}\right), \qquad k = 1, \dots, n, \tag{57}
$$

on the left half of the unit circle; a Bessel prototype has the roots of the reverse Bessel polynomial, scaled so that
its gain is −3 dB at 1 rad/s [D4]. The high-pass prototype is the low-pass one with $s$ replaced by $1/s$. Both are
mapped to the sampled filter by the bilinear transform with its frequency prewarped to the corner [D3]:

$$
s = \frac{1}{K}\,\frac{1 - z^{-1}}{1 + z^{-1}}, \qquad K = \tan\frac{\pi f_c}{f_s}, \tag{58}
$$

with $s$ the prototype's normalised frequency and $z^{-1}$ the delay of one frame. The transform maps the whole
frequency axis of the prototype onto $0$ to $f_s/2$, and the prewarping makes the prototype's 1 rad/s land exactly on
$f_c$, so the realised filter is −3 dB at $f_c$ at any sample rate. For the second-order Butterworth high-pass, the
prototype $s^2/(s^2 + \sqrt{2}\,s + 1)$ becomes, after Eq. (58) and multiplying out,

$$
H(z) = b_0\,\frac{(1 - z^{-1})^2}{1 + a_1 z^{-1} + a_2 z^{-2}}, \qquad
b_0 = \frac{1}{1 + \sqrt{2}K + K^2}, \quad a_1 = \frac{2(K^2 - 1)}{1 + \sqrt{2}K + K^2}, \quad
a_2 = \frac{1 - \sqrt{2}K + K^2}{1 + \sqrt{2}K + K^2}. \tag{59}
$$

Higher orders are cascades of such sections, one per pair of complex poles and one first-order section for an odd order;
this is what SciPy's `butter` and `bessel` return with `output="sos"`, which the gateway loads into the engine. Each
section runs in the transposed direct form II [D6],

$$
y = b_0 x + s_1, \qquad s_1 \leftarrow b_1 x - a_1 y + s_2, \qquad s_2 \leftarrow b_2 x - a_2 y, \tag{60}
$$

with $x$ the input frame, $y$ the output and $s_1$, $s_2$ the section's two states, as the meters' weighting filters
already run (`engine/src/meters.h`).

**What the page will plot.** Figure 52 shows the audio band of the analyser's Butterworth filters, a fourth-order
high-pass at 20 Hz and an eighth-order low-pass at 20 kHz [D1, p. 49], at 96 kHz, beside the same corners and orders
in the Bessel family. The magnitude is in dB against log frequency, the log-log view the user asked for; the phase is
unwrapped and referred to the passband (within ±180° at 1 kHz), so it starts at +360° below the high-pass corner,
where four poles have each turned it by 90°, and falls through 0° in the passband. The Bessel filters are gentler
beyond their corners. The low-pass alone delays the passband by 21.6 µs as a Bessel filter and by 34.8 µs as a
Butterworth filter; the Butterworth delay rises to 99 µs at the corner, the Bessel delay to 71 µs only above it, at
32 kHz. Panels (d) and (e) are the time responses that the page plots as well: the impulse response,
which the low-pass dominates, and the step response, which on a logarithmic time axis shows the low-pass's rise and
overshoot near 40 µs and the high-pass's decay, with its undershoot near 10 ms, on one axis.

**The time responses, and what the bilinear transform does to a Bessel filter.** The impulse response is the output
for an input of a single frame of value 1; the step response, its running sum, is the output for an input that steps
from 0 to 1. In the example the Butterworth low-pass rises from 10 to 90 % in 31.2 µs and overshoots by 19.9 %; the
high-pass then pulls the step back to zero, undershooting by 35.0 % at 10.5 ms (Figure 52 (e)). The high-pass's part
of the impulse response is a slow tail of at most $2.9 \times 10^{-3}$ per frame after 1 ms, against a peak of 0.391,
so the impulse response shows the low-pass and the step response shows the high-pass. The Bessel low-pass of the
example overshoots by 11.7 %, where the analog eighth-order Bessel filter overshoots by 0.34 %. SciPy warns that a
Bessel filter made by the bilinear transform keeps its phase only approximately, below about $f_s/4$ [D4], and the step
shows how far below: at 96 kHz the eighth-order Bessel low-pass overshoots by 0.45 % with its corner at 2 kHz, by
1.1 % at 5 kHz and by 11.7 % at 20 kHz, and at 192 kHz by 3.8 % at 20 kHz. The Butterworth low-pass of the same order
overshoots by 16.4 %, 16.6 %, 19.9 % and 17.4 % in the same cases (analog: 16.3 %). A Bessel low-pass therefore keeps
its advantage for corners below about $f_s/20$, and near the band edge of a 48 or 96 kHz stream it loses most of it.
The page's step plot and its overshoot readout show the sampled filter, not the prototype, and the page offers a
Bessel low-pass designed for the sampled filter itself.

**A Bessel low-pass for the sampled filter, and a Gaussian FIR.** The step-invariant Bessel low-pass has the step
response of the analog Bessel at every sample: with $p_i$ the analog poles, $r_i$ the residues of the analog response
at them and $T$ the sample interval, it is the sum
$H(z) = \sum_i (r_i/p_i)\,\mathrm{expm1}(p_i T)\,z^{-1}/(1 - e^{p_i T} z^{-1})$, whose step response is the analog step
$1 + \sum_i (r_i/p_i) e^{p_i t}$ at $t = nT$. Its analog corner is chosen so that the sampled filter is −3 dB at the
corner asked for. The gateway does not compute its zeros: for a corner far below the sample rate the numerator is a
near-total cancellation, and zeros found as generalised eigenvalues came out wrong (at a 5 Hz corner of order 6 at
48 kHz, positive real and complex values instead of the negative sampling zeros). It loads the terms instead, each pair
of complex poles as one second-order section, and the engine sums their outputs (a parallel group after the chained
sections). Against the analog step computed from the poles and residues, the sampled step agrees within
$3.9 \times 10^{-8}$ at every sample, for orders 1 to 8, corners from 5 Hz to $0.45 f_s$ and sample rates of 48, 96
and 192 kHz. At order 8 it overshoots by 0.22 % at 20 kHz and 96 kHz and by 0.34 % at 100 Hz, the analog filter's
figure. Its stopband is the analog filter's: 14 dB down at twice the corner, against 65 dB for the bilinear Bessel.
The Gaussian low-pass is a linear-phase FIR with taps $e^{-k^2/2\sigma^2}$ for $|k| \le \lceil 4\sigma \rceil$,
normalised to a sum of 1, which the engine makes from the width $\sigma$ in samples; the gateway finds $\sigma$ on the
taps themselves, for −3 dB at the corner, since near half the sample rate the few taps of a narrow Gaussian attenuate
less than a continuous Gaussian. It has no overshoot and a delay of $\lceil 4\sigma \rceil$ samples: at 20 kHz and
96 kHz, 7 taps and 3 samples, 10 dB down at twice the corner. With at most 255 taps its lowest corner is about
$f_s/240$, 200.3 Hz at 48 kHz.

![Figure 53](figures/framework_filter_bode.png)

*Figure 52. An example of the Filters page's plot: a fourth-order high-pass at 20 Hz and an eighth-order low-pass at
20 kHz, Butterworth and Bessel, sampled at 96 kHz. (a) Gain against log frequency, with a line at −3 dB. (b) Phase,
unwrapped and referred to the passband. (c) Group delay. The dotted lines mark the corners. (d) Impulse response h[n]
multiplied by the sample rate, in 1/ms, one point per sample. (e) Step response on a logarithmic time axis. In (d) and
(e) time runs along the bottom and the same instants in samples along the top. Drawing and numbers:
`scripts_archive/fig_input_filter.py`.*

**The delay and the phase a reader sees.** Three numbers follow from the poles and go into the page's readouts. The
first is the group delay in the passband. The phase of an all-pole low-pass $\prod_k 1/(s - p_k)$ at $s = j\omega$ is
$-\sum_k \arg(j\omega - p_k)$; with $p_k = -\sigma_k + j\omega_k$ on the unit circle its slope at $\omega = 0$ is
$-\sum_k \sigma_k$, and for the Butterworth poles of Eq. (57)
$\sum_k \sigma_k = \sum_k \sin\frac{(2k-1)\pi}{2n} = 1/\sin\frac{\pi}{2n}$. Scaled to the corner $\omega_c = 2\pi f_c$,
and multiplied by the slope of the bilinear transform's frequency map at dc, $(\pi f_c/f_s)/K$ from Eq. (58), the group
delay at low frequencies is

$$
\tau_\mathrm{d} = \frac{1}{2\pi f_c \sin(\pi/2n)} \cdot \frac{\pi f_c / f_s}{\tan(\pi f_c / f_s)}. \tag{61}
$$

For the eighth-order low-pass at $f_c = 20$ kHz the first factor is $1/(2\pi \times 20\,000 \times 0.19509) = 40.79$ µs,
the analog filter's delay; the second is $0.6545/0.7673 = 0.853$ at 96 kHz and $1.309/3.732 = 0.351$ at 48 kHz, so
$\tau_\mathrm{d} = 34.79$ µs and 14.31 µs, the values of the realised filters. A frequency $f$ well inside the passband
is therefore delayed by the phase $-2\pi f \tau_\mathrm{d}$: at 1 kHz,
$-2\pi \times 1000 \times 34.79\ \mu\mathrm{s} = -0.2186$ rad $= -12.52°$ (realised: $-12.53°$). The second number is
the phase lead of a high-pass well above its corner. Its response is the low-pass prototype's at $\omega_c/\omega$,
conjugated, so

$$
\varphi_\mathrm{HP}(f) \approx \frac{f_c / f}{\sin(\pi/2n)}\ \mathrm{rad} \quad (f \gg f_c). \tag{62}
$$

A second-order high-pass at 1 Hz leads at 100 Hz by $0.01/0.7071 = 0.01414$ rad $= 0.81°$; a fourth-order one at
20 Hz leads at 1 kHz by $0.02/0.3827 = 0.05226$ rad $= 2.99°$, both equal to the realised filters. Together, the
audio band of Figure 52 turns a 1 kHz tone by $2.99° - 12.53° = -9.5°$ and delays it by 43 µs. The third number is the
noise bandwidth $B$, the width of the rectangle with the passband gain that passes the same white-noise power. For
the Butterworth low-pass, with $\int_0^\infty \mathrm{d}x/(1 + x^{2n}) = (\pi/2n)/\sin(\pi/2n)$,

$$
B = f_c\,\frac{\pi/2n}{\sin(\pi/2n)}, \tag{63}
$$

which is $1.5708 f_c$, $1.1107 f_c$, $1.0262 f_c$ and $1.0065 f_c$ for $n$ = 1, 2, 4 and 8. The last equals the
analyser's specification for its 8-pole Butterworth low-pass, $\approx 1.006\,F_\mathrm{LP}$ [D1, p. 49]. The
realised eighth-order filter at 20 kHz and 96 kHz has $B = 20\,024$ Hz, $1.0012 f_c$, slightly narrower because the
bilinear transform steepens it near $f_s/2$; the page computes $B$ from the realised response, as the integral of
$|H|^2$ from 0 to $f_s/2$.

### 27.4 The coefficients and the states must be 64-bit

The ring holds 32-bit floats (Section 6), but the filter cannot compute in 32 bits when a corner is low. At $z = 1$,
the denominator of Eq. (59) is

$$
A(1) = 1 + a_1 + a_2 = \frac{4K^2}{1 + \sqrt{2}K + K^2} \approx \left(\frac{2\pi f_c}{f_s}\right)^2, \tag{64}
$$

a small number made of coefficients near $-2$ and $+1$. Rounding each coefficient to a float with unit roundoff $u$
changes $a_1$ by up to $2u$ and $a_2$ by up to $u$, so $A(1)$ changes by up to $3u$, a relative error of
$3u/(2\pi f_c/f_s)^2$. The poles' distance from $z = 1$, which sets the corner, goes as $\sqrt{A(1)}$, so its relative
error is about half of that, $1.5u/(2\pi f_c/f_s)^2$. At $f_s = 192$ kHz and $f_c = 1$ Hz,
$(2\pi f_c/f_s)^2 = (3.272 \times 10^{-5})^2 = 1.071 \times 10^{-9}$. With 32-bit coefficients,
$u = 5.96 \times 10^{-8}$ and the bound is $1.5 \times 5.96 \times 10^{-8}/1.071 \times 10^{-9} = 83$: the poles can
be anywhere, and the filter may be unstable. With 64-bit coefficients, $u = 1.11 \times 10^{-16}$ and the bound is
$1.6 \times 10^{-7}$.

Figure 53 (a) computes the error exactly, with the coefficients of Eq. (59) and their poles in 60-digit arithmetic, so
that only the rounding is measured. With 32-bit coefficients the second-order high-pass at 192 kHz is unstable below
2.5 Hz, wrong by 47 % at 10 Hz and by 0.5 % at 100 Hz. With 64-bit coefficients the pole is off by $1.3 \times 10^{-8}$
at 1 Hz, $2.0 \times 10^{-6}$ at 0.1 Hz and $2.9 \times 10^{-4}$ at 0.01 Hz, each below its bound. Panel (b) shows what
the 32-bit filter does at a 3 Hz corner: a peak of 5.3 dB at 8.2 Hz and its −3 dB point at 5.1 Hz. This is the
coefficient quantisation that the instrument of Table 50 warns about [D2, p. 13]. Here, 64-bit coefficients remove it
down to 0.1 Hz at every common sample rate.

![Figure 54](figures/framework_filter_precision.png)

*Figure 53. (a) Relative error of the realised pole of a second-order Butterworth high-pass at 192 kHz against its
corner, with the coefficients rounded to 32-bit and to 64-bit float; crosses mark corners where the 32-bit filter is
unstable. (b) The response of the filter at a 3 Hz corner, as designed and with 32-bit coefficients. Computed in
60-digit arithmetic: `scripts_archive/fig_input_filter.py`.*

**The states as well.** Each operation of Eq. (60) rounds, and the error stays in the states and passes through the
recursion $1/A(z)$. Its power gain $G$ is that of a second-order autoregression: solving the Yule–Walker equations of
$y[n] = e[n] - a_1 y[n-1] - a_2 y[n-2]$ for the variance of $y$ with $e$ of unit variance gives

$$
G = \frac{1 + a_2}{(1 - a_2)\left[(1 + a_2)^2 - a_1^2\right]}. \tag{65}
$$

With nine rounded operations per section and frame, each with an rms error of $u|s|/\sqrt{3}$ for states of size $|s|$,
the rms error at the output is at most $\sigma = (u|s|/\sqrt{3})\sqrt{9G}$. For the high-pass at 0.1 Hz and 192 kHz,
$G = 1.01 \times 10^{16}$ and, in 64 bits with $|s| = 1$,
$\sigma \le 1.11 \times 10^{-16} \times \sqrt{3} \times 1.005 \times 10^{8} = 1.9 \times 10^{-8}$, that is −154 dB below
full scale; at 1 Hz it is −184 dB. Writing the output to the 32-bit ring rounds it by
$2^{-24}/\sqrt{3} = 3.4 \times 10^{-8}$ of each sample, −149 dB. So in 64 bits the filter adds less error than the
ring's own format, for corners from 0.1 Hz up, and the engine computes coefficients and states in 64 bits.

**Limits on the corners.** The high-pass corner has a lower limit from Figure 53 (a), and the low-pass corner an
upper one below $f_s/2$, where the bilinear transform compresses the response and the converter's own filter acts
too. The user set them at 0.1 Hz and $0.45 f_s$. The gateway refuses a setting outside them, or a low-pass corner not
above the high-pass corner, and says why; the page shows the reason among its readouts.

### 27.5 A change of the filter is a break

The states of a running filter belong to its coefficients. When the user applies new settings, the capture thread
takes the new sections at the next packet boundary, from a double buffer that the command's thread fills without a
lock, and the filtered ring gets a break at that frame. Every reader of the filtered ring already starts its averages
and phase-sensitive processing again at a break (Section 10), which the block records mark (Tables 5 and 6), so a
change is handled like a gap. The same happens at
every break of the raw ring: after a gap or a new session the filter starts again, since filtering the zeros that fill
a gap would only add a transient.

**Starting without a step.** A filter started from zero states turns a dc offset of the input into a step: a
high-pass then rings out from the full offset. The filter therefore starts from the states that its steady response
to the first frame would have, the initial condition that SciPy's `sosfilt_zi` computes [D5]: a high-pass then starts
at zero output for a constant input, and a low-pass at the input's value. What remains is the transient of the
signal's alternating part, which decays as the slowest pole does. With $p_\mathrm{max}$ the largest pole modulus of
the realised filter, the time to decay by 80 dB is

$$
t_\mathrm{s} = \frac{\ln 10^4}{-f_s \ln |p_\mathrm{max}|} \approx \frac{\ln 10^4}{2\pi f_c \sin(\pi/2n)}, \tag{66}
$$

the second form for a Butterworth high-pass, whose slowest poles have the real part $-2\pi f_c \sin(\pi/2n)$. A
fourth-order high-pass at 20 Hz settles in $9.21/(125.7 \times 0.3827) = 0.19$ s, a second-order one at 1 Hz in
$9.21/(6.283 \times 0.7071) = 2.07$ s and a first-order one at 1 Hz in 1.47 s; the eighth-order low-pass at 20 kHz and
96 kHz settles in 0.50 ms. The engine publishes the index at which the new filter has settled, $t_\mathrm{s} f_s$ frames
after the break. The filtered ring carries a second break at the first packet at or after that index, as the user chose,
so that the averaging readers (the spectrum, the meters' Leq) start again once more after the transient; the scope shows
the transient.

### 27.6 Which readers take the filtered ring

The filter serves the readers that show or measure the signal itself. The readers that measure at one known
frequency gain nothing from it, since their own filters are narrower, and would have to undo its phase. Table 51
gives the ring each reader takes. For the lock-in this is decided: it bypasses the filter. The other rows are
proposals, open to the user's choice. A reader of the filtered ring is
marked as one wherever its result is shown.

*Table 51. The ring each reader takes: decided for the lock-in, proposed for the others.*

| Reader | Ring | Why | What the filter does to its result |
|---|---|---|---|
| Scope, and the gateway's waveform measurements (interfaces, Section 18) | filtered | shows the band the user chose | a frequency in the passband is delayed by $\tau_\mathrm{d}$ (Eq. 61); the gateway reads the trace's frames from the ring the trace came from |
| Spectrum and spectrogram | filtered | the floor outside the band falls away | the spectrum is shaped by $\lvert H\rvert^2$; a level read outside the passband is the level after the filter |
| Meters (Section 23) | filtered | a level over a known band, as from an analyser's band limits [D1, p. 49] | the noise bandwidth of Eq. (63) sets the band of an rms noise reading; the A and C weightings follow the filter, as on the analyser [D1, p. 50] |
| Lock-in and its PLL | raw, always (decided) | narrow-band, and must respond quickly (below) | none |
| Fast demodulators and the controller (Section 24) | raw | the filter's delay would add to the loop's | none |
| FRA | raw; filtered on request, divided by the filter's response | its correlation at the stimulus frequency already rejects the rest | the gateway divides the result by $H_\mathrm{response}/H_\mathrm{reference}$ ($H_\mathrm{reference} = 1$ against the generator), so that with the same filter on two inputs it cancels; a result normalised at 1 kHz by $H(f)/H(1\ \mathrm{kHz})$; the second to fourth harmonics by $\lvert H(f)\rvert/\lvert H(kf)\rvert$, the THD row with them; an impulse's gated spectrum likewise, the impulse itself as measured (interfaces, Section 20.4) |
| Offset between output and input (Section 24.5) | raw | the correlation of the two rings would otherwise include the group delay | none |
| Recorder | raw; filtered on request | a recording keeps what the converter gave | none; each change of the filter goes into the event ring, so the same filter can be applied to the recording later |

**The lock-in bypasses the filter.** The lock-in measures at one frequency through its own low-pass filters, whose
noise bandwidth is $5/(64\tau)$ for four poles (Eq. 27), 7.8 Hz at $\tau = 10$ ms, about 2500 times narrower than the
20 kHz band of Figure 52. The input filter cannot lower the noise within that bandwidth, since it scales the signal
and the noise at $f_\mathrm{ref}$ alike, and it cannot extend the dynamic reserve, which the converter's full scale
sets before any software filter acts. Rejection of a strong signal away from $f_\mathrm{ref}$ is better added in the
lock-in's own filter, with up to four poles, than ahead of it. What the input filter would add is phase and delay near
its corners, and a pause at each of its changes. The fourth-order 20 Hz high-pass of Figure 52 turns a 30 Hz
reference by $+108°$, attenuates it by 0.17 dB and delays it by 12.0 ms (19.3 ms at 25 Hz); it turns a 100 Hz
reference by $+30°$ with 0.85 ms of delay, and a 1 kHz one by $+3.0°$. A PLL that follows a moving reference would see
this phase change with the frequency, and a feedback loop through the lock-in (Section 24) would carry the delay. A
change of the filter would also break the filtered ring, restart the lock-in and leave it to wait for the settling
time of Eq. (66): 0.19 s for this high-pass, 2.07 s for a second-order one at 1 Hz. The lock-in, its PLL, the fast
demodulators and the controller therefore read the raw ring, and the lock-in page states that its input is not
filtered. The FRA also measures at one frequency at a time when it steps a sine; Table 51 keeps it on the raw ring
with the filtered ring on request, as the user chose: the FRA page offers it, and the gateway then divides the result
by the filter's known response.

### 27.7 The Filters page

Figure 54 sketches the page. A button "Filters…" in the main page's Input panel opens it, in the window named
`scm-filters`, the way the header's links open the other pages in their own windows (`frontend/web/index.html`). The
Input panel then states the filter in force, for example "Input filter: high-pass 20 Hz (Butterworth, order 4); low-pass
20 kHz (Butterworth, order 8)", and the heads of the scope, the spectrum and the spectrogram say "filtered" while a
filter is set. The header's links include the page as well.

![Figure 54](figures/framework_filter_page.png)

*Figure 54. A sketch of the Filters page: the high-pass and the low-pass on the left, each with its type, order and
corner; the channels, a preset and the buttons below them; the response on the right, the applied filter solid and the
edited one dashed, with the corners as cursors that are dragged; the readouts at the bottom. The numbers in the
readout line are those of the applied filter, computed in `scripts_archive/fig_input_filter.py`.*

**The settings.** Each side, high-pass and low-pass, has a box to switch it on, its type with a one-line description
behind an information icon (interfaces, Section 9.3), its order from 1 to 8 and its corner in Hz. A corner is typed or
set by dragging its cursor on the plot, as in the instrument's wizard [D2, p. 11]. A box "The same filter on every
channel" is ticked by default, which keeps the two inputs of a ratio matched; without it, a channel selector edits one
channel at a time. Presets fill the settings in; three are proposed: ac coupling at 1 Hz, first order, at the corner of
HP's analysers (Table 46); ac coupling at 4.1 Hz, second order, like the APx515's [D1, p. 49]; and the audio band of
Figure 52.

**The plot.** The magnitude in dB against log frequency, with the phase below it on the same frequency axis, both
always visible (the instrument switches between them [D2, p. 11]); the group delay as a third plot on request; the
phase unwrapped and referred to the passband, or wrapped to ±180° on request. The frequency axis runs from 1 Hz, or a
tenth of the high-pass corner if that is lower, to $f_s/2$. The gateway computes the response from the sections it
designed, at 600 log-spaced frequencies, so the plot is the sampled filter that the engine runs, not its prototype. A
hover readout gives the frequency, gain, phase and group delay under the pointer. The impulse response and the step
response are further plots on request (Figure 52 (d) and (e)). The gateway computes them by running the sections on a
single frame of value 1, in 64-bit floats, for the settling time of Eq. (66): at most 14.7 s, for a
first-order high-pass at 0.1 Hz, that is 2.8 million frames at 192 kHz. The impulse response is drawn against linear
time over the low-pass's ringing, multiplied by the sample rate so that its scale does not depend on the rate, with the
same instants in samples along a second axis on top; the
step response against logarithmic time from one frame to the settling time, so that the low-pass's rise and the
high-pass's decay appear on one axis. With only the high-pass on, both span the settling time.

**Preview and Apply.** Editing a setting or dragging a cursor asks the gateway for a preview, at once and then at
most ten times a second while a cursor moves; the gateway designs it without the engine, and a newer request replaces
one still waiting, so that the plots follow a drag. The
preview is drawn dashed over the applied filter. Apply makes it the running filter (a break, Section 27.5), Revert
returns the settings to the applied ones, and All off switches both sides off. The line under the plot says when the
preview differs from the applied filter, and that Apply starts every average again.

**The readouts.** For the applied filter: the gain, phase and group delay at the cursor; the noise bandwidth (Eq. 63,
computed from the realised response); the settling time of Eq. (66); and the step response's overshoot and its 10 to
90 % rise time. A setting outside the limits of Section 27.4
shows the gateway's reason in their place.

### 27.8 The commands, the slot and the page's messages

`interfaces.md`, Section 20, gives the formats; in short:

- **Codes 90 to 92.** `FILTER_LOAD` stages one section under a load number, `FILTER_APPLY` makes the staged sections
  (and a Gaussian FIR of a given width) the filter of the channels named, with the last ones as a parallel group if
  asked, and `FILTER_OFF` takes it off. The engine checks the rate the sections were designed for, their stability and
  that every one was staged, and answers with the index at which the change started and its settling time.
- **The filtered stream mapping**, named like the capture stream's with `-flt-` for `-str-`; its block records copy the
  capture stream's and add `BLK_FILTER_BREAK` at each change and once it has settled.
- **Result slot 6, `filter`**, with 64-bit rows: per channel whether a filter is set, has settled or was set for
  another rate, its sections and the parallel group's size, the FIR's width and taps, the change's indices, and the
  filtered stream's name in the header.
- **`RESF_FILTERED`** on the scope's, spectrum's, meters' and FRA's results computed from the filtered input, and the
  event `EV_FILTER_CHANGE` for recordings.
- **In the gateway:** the page's `filter` message (preview, apply, off), the `filter_view` answer with the plots, and
  the state's `filter` field; the FRA's `filtered` start flag (bit 16 of `iargs[1]`) and the division of its result by
  the filter's response; the recorder's streams `filtered`, `filtered,output` and `input,filtered`.

### 27.9 The checks, and what they found

Each is a plain check that prints the value, the reference, the error and the tolerance (Section 12).

1. **The engine against SciPy** (`engine/diagnostics/input_filter_check.py`, which feeds packets with a
   dc offset, a tone, noise, filter changes and a gap through the engine's own ingest and filter in
   `filter_feed_tool`): before any filter the filtered ring is the input bit for bit; the audio band of Figure 52 agrees
   with SciPy's `sosfilt`, started from `sosfilt_zi` times the first frame, within $2.9 \times 10^{-8}$, the rounding
   of the 32-bit output, before and after a gap; the gap's zeros are copied; the breaks fall on the change, the first
   packet after the settling frames and the off; a constant 0.5 through the 0.1 Hz high-pass at 192 kHz gives exactly
   zero; the Gaussian FIR agrees with a direct convolution within $2.9 \times 10^{-8}$; the gateway's design of a
   Butterworth high-pass chained with a step-invariant Bessel low-pass (a parallel group) agrees with SciPy within
   $1.5 \times 10^{-8}$. 19 of 19 checks pass, and the engine's core, command, DSP and meters checks still pass.
2. **The designs** (`frontend/checks/input_filter_design_check.py`): every type is −3.01 dB at its corner within
   0.01 dB at 48, 96 and 192 kHz; the step-invariant Bessel's step agrees with the analog step within
   $3.9 \times 10^{-8}$; the Gaussian taps are the engine's; settings outside the limits are refused with a reason;
   the settling frames are the engine's. 12 of 12 pass.
3. **End to end** (`frontend/checks/input_filter_end_to_end_check.py`, the engine on this computer's input at 48 kHz,
   two channels, with no output, and the Filters page in a headless browser): an apply from the page reaches the
   engine, which reports the filter set and settled 0.192 s later; over 41 760 frames the filtered ring agrees with
   SciPy run on the raw ring within $1.2 \times 10^{-10}$; the scope's result carries `RESF_FILTERED`; after the off the
   filtered ring equals the raw ring frame for frame; the page shows the impulse and step responses from the start,
   and a drag of the high-pass cursor from 20 to 80 Hz brought 10 plot updates within 1.1 s, the last one that of the
   final corner. The silent end-to-end, results, lock-in and header checks of the other pages pass as well.

### 27.10 The decisions, as the user made them

*Table 52. The decisions of the input filter.*

| Decision | Cases | Decided |
|---|---|---|
| Where the filter runs | A filtered ring beside the raw ring (Figure 49); inside ingest, with no raw ring (Figure 50) | The filtered ring |
| Where the filters are designed | In the engine, in C++; in the gateway, with SciPy, the engine running the sections | In the gateway |
| Which readers take the filtered ring | Table 51 | Scope, spectrum, spectrogram, meters and the gateway's measurements; the lock-in, its PLL, the feedback and the offset always the raw ring; the FRA and the recorder the raw ring, the filtered ring on request |
| Types | Butterworth; Bessel by the bilinear transform; a Bessel designed for the sampled filter; a Gaussian FIR; Chebyshev and elliptic | Butterworth and the bilinear Bessel on both sides; the step-invariant Bessel and the Gaussian FIR for the low-pass; Chebyshev and elliptic not yet |
| Orders | 1 to 8; or even orders only | 1 to 8 |
| Channels | One filter for all channels; or each channel its own | One for all by default, each its own on request |
| When a change takes effect | On Apply, with a preview while editing; or at once while a cursor moves | On Apply |
| The averaging readers after a change | Start at the break, transient included; or a second break once settled (Eq. 66) | A second break once settled |
| Lowest high-pass corner | 0.01 Hz (pole error $2.9 \times 10^{-4}$ at 192 kHz); 0.1 Hz ($2.0 \times 10^{-6}$) | 0.1 Hz |
| Highest low-pass corner | $0.40 f_s$, $0.45 f_s$ or $0.49 f_s$ | $0.45 f_s$ |
| How the page is reached | The button in the Input panel only; or also a link in the header | Both |
| Presets | The three of Section 27.7, others, or none | The three |
| Time responses on the page | Impulse and step; impulse only | Impulse and step, shown from the start, time along the bottom and samples along the top |

## 28. Loop margins, group delay and distortion against level

A measured response is often the open-loop response of a servo loop, and what matters about it then is how far the
loop is from oscillating: its gain and phase margins, which none of the 16 programs of Table 29 computes. The group
delay says how late each frequency arrives, which the phase shows only through its slope. Distortion against level
is the usual curve of an amplifier or a converter: THD+N falls while the level rises out of the noise and rises
again where the device distorts, and its minimum marks the level at which the device is best used. The first two are
calculations on a response that the frequency-response page already holds; the third steps the test tone through a
list of levels and measures each level as the main page measures a spectrum. This section derives the margins and
the delay with their errors on the page's points, describes the sweep and what its curve shows, and lists the checks
(Table 53). The messages and the page's controls are in the interface note, Section 21. Figure 55 comes from
`scripts_archive/fig_margins_level.py`.

### 28.1 The margins are read where the magnitude crosses 0 dB and where the phase reaches the unstable phase

A loop whose loop gain is $T(f)$, the factor by which a signal comes back after one turn with the loop's sign
inversion left outside $T$, oscillates where $T = -1$: where $|T| = 1$ and $\angle T = -180^\circ$. The phase margin
is how far the phase stays from $-180^\circ$ at the frequency $f_c$ where the magnitude is 1, and the gain margin how
far the magnitude stays below 1 at the frequency $f_{180}$ where the phase reaches $-180^\circ$:

$$
\mathrm{PM} = 180^\circ + \angle T(f_c), \qquad |T(f_c)| = 1, \tag{67}
$$

$$
\mathrm{GM} = -20 \log_{10} |T(f_{180})|, \qquad \angle T(f_{180}) = -180^\circ + k \cdot 360^\circ. \tag{68}
$$

A loop in use is usually measured closed, with a small source added in series with the loop at one point: the
response is the ratio of the signal that comes back to that point, $V_r$, over the signal that leaves it into the
loop, $V_s$. With $V_s = V_r + V_\mathrm{inj}$ and $V_r = -T V_s$,

$$
H = \frac{V_r}{V_s} = -T, \qquad \angle H = \angle T + 180^\circ, \tag{69}
$$

so the unstable phase of an injection ratio is $0^\circ$. The page's Loop margins list offers both cases: unstable at
$-180^\circ$ when the response is the loop gain, measured with the loop opened, and at $0^\circ$ when it is an
injection ratio. With two inputs the page measures the ratio directly, with the reference input on the side that goes
into the loop and the response input on the side that comes back, and the stimulus output as the injected source.

The page finds each crossing between two neighbouring points by linear interpolation against $\log f$: $f_c$ from the
magnitude in dB, $f_{180}$ from the phase, each step of the phase taken modulo $360^\circ$, so that a wrapped and an
unwrapped phase give the same crossings as long as the response moves by less than $180^\circ$ from one point to the
next. The other quantity is interpolated at the crossing, the least margin of each kind is written above the plots,
and every crossing is marked on them, as Figure 55 (a) marks them. The interpolation errs where the phase bends
against $\log f$. Between two points a factor $r$ apart, linear interpolation in $u = \ln f$ errs by at most
$(\ln r)^2/8$ times the largest $|d^2\varphi/du^2|$, and a pure delay $\tau$, with $\varphi = -360^\circ f \tau$, has
$d^2\varphi/du^2 = -360^\circ f \tau$, so

$$
|\delta\varphi| \leq \frac{(\ln r)^2}{8} \, 360^\circ f \tau. \tag{70}
$$

With 60 points from 100 Hz to 20 kHz, $\ln r = \ln 200 / 59 = 0.0898$, and a delay of 125 µs, the phase at 1 kHz errs
by at most $0.0898^2/8 \times 360^\circ \times 1000 \times 125 \times 10^{-6} = 0.045^\circ$. The same error shifts a
phase crossing at $f$ by $f (\ln r)^2/8$, 2.0 Hz at 2 kHz, and the gain margin there by
$20 \log_{10}(1 + 0.0898^2/8) = 0.0087$ dB. The page's default of 20 points from 100 Hz to 10 kHz has
$\ln r = \ln 100 / 19 = 0.242$ and errs by up to $0.33^\circ$ at 1 kHz for the same delay, so a loop measurement wants
more points near its crossings.

The group delay is the phase's slope,

$$
\tau_g = -\frac{1}{360^\circ} \frac{d\varphi}{df}, \tag{71}
$$

taken as the difference across each point's two neighbours, each step of the phase modulo $360^\circ$ as above. It is
exact for a phase linear in $f$, a pure delay, and for a first-order low-pass at 100 points a decade it errs by at most
$1.8 \times 10^{-4}$ of the delay (Table 53). The magnitude's smoothing selection smooths the delay too, as a
fractional-octave mean. The delay has its own plot below the phase, in ms or µs.

### 28.2 Distortion against level: the test tone stepped, each level measured as the main page measures a spectrum

The gateway runs the sweep. For each level from the start level to the stop level in the step given, it sets tone 0,
the main page's test tone, at that peak level on the outputs chosen (code 20, which ramps the amplitude), waits the
settling time from the capture index at which the command returned, takes the next block of the dwell's length from
the raw input, and measures the response channel as the main page measures a spectrum (`measure.spectrum`, interface
note, Section 18). The spectrum uses the engine's 7-term Blackman–Harris window, whose sidelobes lie below
$-180$ dB. THD+N is the power in the band outside the fundamental's main lobe over the fundamental's, and THD the
power of harmonics 2 to 10 over the fundamental's, in the main page's measurement band (20 Hz to 20 kHz by default).
The gain is the input's level minus the generator's. A level where the largest line in the band is not the tone, as
below the noise, is kept without values. The sweep stops after the first level where the input reaches 0.999 FS,
since beyond it the input's own clipping would be measured, and it puts the tone back as it was before the sweep,
unless Stop output ended it.

The gateway runs it, not the engine's stepped sine, for two reasons. The engine's stepped sine plays every step at one
amplitude (its step schedule holds frequencies only, `engine/src/generator.h`) and measures the harmonics but not the
noise; a level sweep there needs an amplitude per step in the generator and THD+N in `engine/src/fra_run.cpp`. The
gateway already has the tone and the measurement, needs no new engine code, and its THD+N is the main page's by
construction. Its timing is coarser: the settling time must cover the loop through the interface, 132 to 167 ms as
measured on this computer (Section 24.1), which the default of 300 ms does. With the default dwell of 500 ms at
48 kHz the bins are 2 Hz apart; the live check took 0.84 s per level (Table 53), so the default 31 levels from
$-60$ to 0 dBFS take about 26 s.

What the curve shows follows from a device $y = g x - c x^3$ driven at a peak amplitude $A$. With
$x^3 = A^3 (3 \sin \omega t - \sin 3 \omega t)/4$, the output's fundamental is $gA - 3cA^3/4$ and its third harmonic
$cA^3/4$, so

$$
\mathrm{THD} = \frac{c A^2 / 4}{g - 3 c A^2 / 4}, \tag{72}
$$

which rises by 2 dB for every dB of level. White noise of variance $\sigma^2$ on the measured channel puts the power
$P_N$ into the band, and THD+N adds it to the harmonics' power $P_H$ over the fundamental's $P_1$:

$$
\mathrm{THD{+}N} = 10 \log_{10} \frac{P_H + P_N}{P_1}, \qquad
P_N = \sigma^2 \, \frac{f_\mathrm{hi} - f_\mathrm{lo}}{f_s / 2}. \tag{73}
$$

The noise's share falls by 1 dB for every dB of level, and the curve's minimum lies near where the two shares meet.
Figure 55 (b) shows the curve for $g = 1$, $c = 0.05$ and $\sigma = 3 \times 10^{-6}$ FS, each level measured by
`frontend/scm_client/levelsweep.py` itself on 0.5 s at 48 kHz. THD+N follows the noise's share up to $-40$ dBFS
($-68.27$ dB against $-68.24$ dB from Eq. 73) and Eq. (72) from $-20$ dBFS up ($-37.73$ dB at 0 dBFS, as the
equation gives), with its least value, $-82.2$ dB, at $-24$ dBFS.

THD read from a spectrum includes the noise inside the harmonics' lobes. With $n_h$ harmonics, lobes of $2h + 1$ bins
and $N_b$ bins in the band, its noise floor lies below that of THD+N by

$$
\Delta = 10 \log_{10} \frac{n_h (2h + 1)}{N_b} = 10 \log_{10} \frac{9 \times 15}{9991} = -18.7\ \mathrm{dB} \tag{74}
$$

for the window's $h = 7$ and 0.5 s at 48 kHz, where the band from 20 Hz to 20 kHz holds 9991 bins of 2 Hz. The
figure's points from $-80$ to $-40$ dBFS lie $18.9 \pm 0.13$ dB below THD+N. A THD read at a level where THD+N follows
the noise is therefore a reading of the noise, not of the device's harmonics; THD measures the device only near and
above the level where the two curves meet.

Through the computer's own loudspeaker and microphone (shared mode, raw), the live check swept from $-50$ to
$-10$ dBFS in 11 levels. The tone lay below the room's noise at $-50$ and $-46$ dBFS, and THD+N fell from $+1.3$ dB at
$-42$ dBFS to $-32.8$ dB at $-10$ dBFS, the noise-limited side of the curve; the test tone was off again at the end.

![Figure 55](figures/framework_margins_level.png)

*Figure 55. (a) Magnitude and phase of an integrator with a pure delay ($f_c = 1$ kHz, $\tau = 125$ µs) at the page
check's 60 points from 100 Hz to 20 kHz, with the phase margin at the 0 dB crossing (Eq. 67) and the gain margin where
the phase reaches $-180^\circ$ (Eq. 68). (b) THD+N and THD against the generator's level for $y = x - 0.05 x^3$ with
white noise of $3 \times 10^{-6}$ FS rms at its input, each level measured by `frontend/scm_client/levelsweep.py` on
0.5 s at 48 kHz, beside THD from Eq. (72) and the noise's share from Eq. (73). Drawing:
`scripts_archive/fig_margins_level.py`.*

*Table 53. The checks of the loop margins, the group delay and distortion against level.*

| Check | What it runs | Result |
|---|---|---|
| `frontend/checks/fra_math_check.js` (Node) | `web/fra_math.js` on an integrator with a delay of 125 µs ($f_c = 1$ kHz, 50 points a decade from 10 Hz to 40 kHz) | Phase margin $45^\circ$ exactly; gain margin 6.0202 dB at 1999.9 Hz against 6.0206 dB at 2 kHz, within Eq. (70); the five phase crossings below 40 kHz; the same margins from the wrapped phase and from $H = -T$ unstable at $0^\circ$; the group delay exact to $3 \times 10^{-17}$ s |
| | The same functions on a first-order low-pass and on an integrator with a resonance ($f_c = 100$ Hz, $f_n = 1$ kHz, damping 0.04) | The low-pass's delay within $1.8 \times 10^{-4}$ of $(2\pi f_p)^{-1}/(1 + (f/f_p)^2)$; three gain crossings within 0.004 Hz of the roots found by bisection and their phase margins within $0.015^\circ$, the least $-32.6^\circ$; one phase crossing at 1 kHz with a gain margin of $-1.94$ dB, an unstable loop |
| `frontend/checks/level_sweep_check.py` | `levelsweep.py` and the gateway's sweep through stand-ins for the engine and the input | One block: the fundamental within $6 \times 10^{-6}$ dB, THD $-60.004$ dB against $-60$ dB, THD+N within 0.005 dB of Eq. (73); a device $y = 0.5x - 0.2x^3$ at 10 levels: THD within 0.0011 dB of Eq. (72), the gain within $10^{-7}$ dB; the stop at the first clipped level; Cancel and Stop output; the tone set back; the refusals |
| `frontend/checks/fra_level_render_check.py` (Edge, engine and gateway; plays sound) | The page given the delayed integrator at 60 points from 100 Hz to 20 kHz, then a level sweep from $-50$ to $-10$ dBFS through the loudspeaker and the microphone | Phase margin $44.96^\circ$ and gain margin 6.013 dB at 1998 Hz, within Eq. (70); the group delay 125 µs; 11 levels in 9.2 s, the tone found at 9; the tone off again; no script errors |

**What is not built.** The page's CSV holds one row per frequency and leaves the margins out; they are on the page
only. The level sweep measures the raw input, not the filtered input of Section 27, at one frequency per sweep.
Minimum phase from the magnitude, the other part of the row "Windows, minimum phase, group delay" of Table 29, is still
to build.

## 29. Calibration in physical units

Every reading so far is in full-scale units: a sample of 1 is the converter's full scale, and a sine of peak amplitude
1 reads 0 dBFS. A level in volts, a sound pressure, or a device's response free of the interface's and the
microphone's own responses needs a calibration, the leading item that Section 20 left. This section plans it as the
user decided. The engine keeps full-scale units, compensates the response curves (the interface's and a
microphone's), and reports Windows' volume settings and their changes; the gateway turns full-scale readings into
volts, dBu, dBV and dB SPL with one factor or one offset per channel. A calibration holds for one state of the
interface, one setting of its gains, knobs and modes, which the user keeps; the program does not read the interface's
own controls, and nothing here depends on a particular interface. Every calibration is made by a procedure on a
Calibration page or imported from CSV, and exported as CSV. The designs are drawn in Figures 56 to 61
(`scripts_archive/fig_calibration.py`), the numbers come from `scripts_archive/calibration_numbers.py` (output in
`research_records/calibration_numbers_output.txt`), and the decisions left are in Section 29.7.

### 29.1 Full scale stays in the engine; the gateway converts and the engine compensates

The chosen design (Figure 56) keeps every ring, result and recording in full-scale units, as now, so that clipping,
the input filter of Section 27, the recordings and every check keep their meaning. The gateway multiplies what it
shows and exports by the channel's factor, or adds its offset, and every export carries both units and the
calibration's name and date. The response curves go into the engine instead, because they shape the signal at every
frequency and every reader in the engine, the meters, the spectra, the FRA and the lock-in, must see the same
correction; a correction in the gateway would reach only what the gateway shows (Figure 61).

The engine also watches Windows' volume settings, which scale the samples without the interface's knowledge. It reads
each open endpoint's volume (in dB) and mute through Windows' endpoint-volume interface once a second, as it lists
Windows' effects (Section 17), and reports both in the stream's state and as an event. The calibration file records the settings it
was made at, and the gateway marks readings in physical units with a warning when they differ. Whether Windows
applies the endpoint volume to an exclusive-mode stream, or to a raw shared-mode capture, is not assumed: a check
measures the scale at two volume settings in each mode when this is built.

The limited design (Figure 57) types a factor into each page; it needs no engine work but has no procedure, no record
of what the factor depends on, and no common value between pages. The rejected design (Figure 58) scales the samples to
volts before the rings: full scale, against which clipping is judged, would be lost, and a new calibration would change
what had been recorded.

![Figure 56](figures/framework_cal_sets.png)

*Figure 56. The chosen design: full-scale units and the response compensation in the engine, which also watches
Windows' volume settings; volts, dBu, dBV and dB SPL from the gateway, with the factors and offsets of one calibration
file. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 57](figures/framework_cal_typed.png)

*Figure 57. The limited design: a factor typed into each page. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 58](figures/framework_cal_engine.png)

*Figure 58. The rejected design: the engine scales the samples to volts before its rings. Drawing:
`scripts_archive/fig_calibration.py`.*

### 29.2 One factor per channel turns full scale into volts

A channel's factor $K$, in volts per full-scale unit, relates a sample $s$ to the voltage $v$ at the connector, and so
the rms value $x_\mathrm{rms}$ of a reading in full-scale units to its rms voltage:

$$
v = K s, \qquad V_\mathrm{rms} = K x_\mathrm{rms}. \tag{75}
$$

A full-scale sine has the rms value $1/\sqrt{2}$ FS, so it reads $K/\sqrt{2}$ V rms, and a level $L_\mathrm{dBFS}$,
taken relative to a full-scale sine, converts to

$$
L_\mathrm{dBV} = L_\mathrm{dBFS} + 20 \log_{10} \frac{K}{\sqrt{2}\ \mathrm{V}}, \qquad
L_\mathrm{dBu} = L_\mathrm{dBV} - 20 \log_{10} \sqrt{0.6} = L_\mathrm{dBV} + 2.2185\ \mathrm{dB}, \tag{76}
$$

since 0 dBu is $\sqrt{0.6} = 0.7746$ V. With $K = 1$ V/FS a full-scale sine is 0.7071 V rms, $-3.010$ dBV and
$-0.792$ dBu.

The factor must be measured rather than taken from a datasheet. Beguš, Policardi and Drnovšek compared two USB sound
cards with an Agilent 3458A multimeter and found the makers' nominal levels off by $-0.36$ dB on one card and by
$+2.2$ dB on the other, 4 % and 29 % in volts [G1, Table 1, p. 271]. With a true-rms voltmeter (DMM) and a sine at the
calibration frequency $f_\mathrm{cal}$, a setting of each calibration that is 1 kHz unless changed, an output's factor follows from the peak amplitude $a$ in full-scale units
that the program plays and the voltage the DMM reads at the connector, and an input's from the DMM's reading across
the input connector and the program's reading $x_\mathrm{rms}$ of the same tone at the same time:

$$
K_\mathrm{out} = \frac{\sqrt{2}\, V_\mathrm{DMM}}{a}, \qquad K_\mathrm{in} = \frac{V_\mathrm{DMM}}{x_\mathrm{rms}}. \tag{77}
$$

The input's source may be a calibrated output looped back to the input, as REW calibrates an interface through a
loopback [M6, calsoundcard.html], or any sine source. Reading the DMM and the input together removes the source's own
drift from the ratio, as in the comparison of [G1, p. 270]. The gateway reads $x_\mathrm{rms}$ from a block of the raw
input with the 7-term Blackman–Harris window, as the level sweep measures its levels (Section 28.2); the
window's narrow main lobe keeps hum and noise out of the reading. The DMM reads the voltage at the point where it is connected, so it is connected where the input, or the device
the output will drive, sees the signal; an output's factor measured with the DMM alone holds for a load as light as the
DMM's.

The factor's standard uncertainty combines the DMM's, the program's reading and the interface's drift since the
calibration:

$$
\frac{u(K)}{K} = \sqrt{u_\mathrm{DMM}^2 + u_x^2 + u_\mathrm{drift}^2}. \tag{78}
$$

$u_\mathrm{DMM}$ is the DMM's specified accuracy at $f_\mathrm{cal}$ on the range used, a percentage of the reading
plus a percentage of the range, taken as the limit of a rectangular distribution and divided by $\sqrt{3}$. $u_x$, the lock-in's reading of a tone of some hundreds of millivolts, lies far below
it. $u_\mathrm{drift}$ comes from how far the interface moves: the E-MU 0404 of [G1] stayed within $3 \times 10^{-4}$
(0.0026 dB) over 24 h at 22.2 to 22.6 °C and changed by $+3 \times 10^{-4}$ per °C, 0.013 dB over 5 °C, while the
UGM96 moved by up to $2 \times 10^{-3}$ (0.017 dB) in 12 h [G1, Figs. 5, 6 and 8, p. 271]; turning the E-MU's gain
knob to maximum and back moved it by up to $1.7 \times 10^{-4}$ [G1, Fig. 7, p. 271]. For one state of an interface in
a room at a steady temperature, the DMM sets the uncertainty and the factor needs repeating only after the room's
temperature has changed by several degrees, or the state has changed. The program leaves the uncertainty out for
now, as the user decided: it computes no $u(K)$ and carries none into the results, since carrying it through every
reading would complicate them; Eq. (78) stays as the guide to how good a calibration is, and the Calibration page
records the instruments used by name.

The factor is measured at $f_\mathrm{cal}$. At other frequencies the interface's response applies, either as the
datasheet's flatness taken as a tolerance, $\pm 0.05$ dB being $\pm 0.58$ % in volts or a standard uncertainty of
$0.05/\sqrt{3} = 0.029$ dB, or as a curve that the engine compensates (Section 29.4).

### 29.3 Sound pressure: one offset per microphone channel

A microphone channel's levels convert to dB SPL by one offset, the sound pressure level $L_\mathrm{FS}$ of a
full-scale sine on that channel:

$$
L_\mathrm{SPL} = L_\mathrm{dBFS} + L_\mathrm{FS}, \qquad
L_\mathrm{FS} = L_\mathrm{cal} - L_\mathrm{dBFS,cal} = 20 \log_{10} \frac{K / \sqrt{2}}{S\, p_0}. \tag{79}
$$

The middle form is Eq. (40): the acoustic calibrator's stated level $L_\mathrm{cal}$ (94 dB for 1 Pa,
$20 \log_{10}(1/(20\ \mu\mathrm{Pa})) = 93.98$ dB) less the level the channel reads in it. The right form is the same
offset from the microphone's sensitivity $S$ in V/Pa and the input's factor $K$, with $p_0 = 20$ µPa: with
$S = 10$ mV/Pa and $K = 1$ V/FS, both conditions chosen to show the arithmetic, a full-scale sine is
$20 \log_{10}(0.7071/(0.01 \times 20 \times 10^{-6})) = 130.97$ dB SPL, and 1 Pa reads $-36.99$ dBFS. A microphone
file may carry its sensitivity as REW reads it: a line "Sensitivity $-12.34$ dBFS" giving the reading at 94 dB SPL,
so that $L_\mathrm{FS} = 93.98 + 12.34$ dB, or a USB microphone's "Sens Factor", its reading at 94 dB with its own
input volume at maximum; either holds only at the gain at which it was found [M6, calfiles.html], which a calibration
for one state respects. The calibrator's reading is taken with the compensation of Section 29.4 on and the curve
normalised to 0 dB at the calibrator's frequency (Eq. 80), so that $L_\mathrm{FS}$ holds wherever the compensation
reaches.

### 29.4 The engine compensates the response curves ahead of the filtered ring

Each input channel has one curve $C(f)$, the product of the interface's response and, on a microphone channel, the
microphone's. The interface's comes from a loopback measurement with the FRA, an output looped to the input as REW
does it [M6, calsoundcard.html], the latest single-channel FRA result being taken as the curve, from a CSV, or from the datasheet's flatness, taken as no correction. A loopback
measures the output and the input together; as the user decided, the curve is given to the input, with the output
taken as flat to its datasheet, so that it corrects every reading of that input. A
microphone's comes from its correction file, which lists the microphone's own response to be removed, frequency in
Hz, gain in dB and optionally phase in degrees, usually 0 dB at 1 kHz [M6, calfiles.html]. The compensation divides
the signal by the curve normalised at the calibration frequency,

$$
C_n(f) = \frac{C(f)}{|C(f_\mathrm{cal})|}, \tag{80}
$$

so that the factors of Section 29.2 and the offsets of Section 29.3, measured at $f_\mathrm{cal}$, stay valid.

The placement (Figure 59) puts the compensation ahead of the filtered ring of Section 27, before the input filter,
which follows from the IIR equaliser chosen below running in the input filter's own stage, so that the scope, the spectrum, the spectrogram and the meters read compensated frames. The FRA and the
lock-in read the raw ring and divide their results by $C_n$ at their own frequencies, as the lock-in on the filtered
ring divides $X + iY$ by the filter's response (Table 51). The recorder keeps the raw frames, so a curve found later
can still be applied to a recording. The limited placement (Figure 60) corrects only the spectra and the FRA after
their transforms and leaves the scope, the meters and the recordings uncorrected. The rejected placement (Figure 61)
corrects in the gateway, which the user ruled out.

The stage can be built in two ways (Section 29.7). A minimum-phase FIR filter, computed by the gateway from $|C_n|$ through
the cepstrum of the log magnitude and run by the engine as a uniformly partitioned overlap-save convolution, follows
any curve within its frequency resolution $f_s/N$ for $N$ taps. Per block of $B$ frames it takes two real FFTs of
$2B$ points, about $2.5 \times 2B \log_2(2B)$ operations each, and $N/B$ products of $B + 1$ complex bins at 8
operations each, so per frame and channel about

$$
n_\mathrm{op} = 10 \log_2(2B) + \frac{8N}{B}. \tag{81}
$$

At 48 kHz with $N = 8192$ and $B = 512$ that is $10 \times 10 + 8 \times 16 = 228$ operations, 22 million per second
for two channels, with a resolution of 5.86 Hz; at 192 kHz with $N = 32768$ and $B = 1024$, 366 operations and 141
million per second at the same resolution. The filtered ring then lags the raw ring by one block, 10.7 ms and 5.3 ms in
these cases.

The other way needs no FIR at all: an IIR equaliser filter, a cascade of second-order IIR sections (biquads, two poles
and two zeros each) of the kinds a parametric equaliser uses, peaking sections and low and high shelves. The gateway
chooses each one's centre frequency, gain and width by least squares, so that the equaliser's digital response matches
the target $-20 \log_{10} |C_n(f)|$ on a log-frequency grid, and loads the result into the input filter's existing
64-bit sections of Section 27, which the engine already runs. Each biquad costs nine operations per frame, the five
multiplications and four additions of Eq. (60), so ten cost 90, with no block's lag, since every frame is filtered as
it arrives. Its resolution does not depend on a length: a shelf at 20 Hz costs as much at 192 kHz as one at 2 kHz,
where the FIR needs 32768 taps for 5.86 Hz, and the 64-bit coefficients keep such low corners exact (Section 27.4).
Peaking and shelving biquads have their zeros inside the unit circle as well as their poles, so the equaliser is
minimum phase, as the FIR is. What it cannot promise is accuracy for every curve: a smooth curve, such as a
microphone's or an interface's roll-off, needs a handful of biquads, a curve with fine ripple needs many, and the
least squares may stop short of the tolerance, so the gateway shows the equaliser's remaining error against the target
before it loads the biquads. The biquads have the forms of the Audio EQ Cookbook [D7]; the gateway adds
peaking sections one at a time while the largest error exceeds a tolerance, a setting of 0.1 dB by default, and
sections remain of the 16 the engine holds (interface note, Section 22.2). Minimum phase, in either way, corrects the phase of a minimum-phase response along with
its magnitude. A curve whose file gives a phase can instead be used as measured, which only the FIR can do, since such
a phase is in general not minimum phase. The user chose the IIR equaliser, so the compensation is minimum phase
and a file's phase is not used. Beyond a curve's own range the
user chooses, for each curve, between tapering the correction to 0 dB, which leaves the band without data
uncorrected, and holding its band-edge value, which keeps the correction continuous but can boost noise where nothing
was measured. A limit on the boost is optional: off unless the user sets it, it caps the gain the equaliser may add
where the interface or the microphone has rolled off, since the noise there rises by the same amount.

![Figure 59](figures/framework_comp_stage.png)

*Figure 59. The proposed placement of the compensation: ahead of the filtered ring, the raw readers corrected at
their own frequencies, the recorder raw. Drawing: `scripts_archive/fig_calibration.py`.*

![Figure 60](figures/framework_comp_results.png)

*Figure 60. The limited placement: spectra and responses corrected after their transforms only. Drawing:
`scripts_archive/fig_calibration.py`.*

![Figure 61](figures/framework_comp_gateway.png)

*Figure 61. The rejected placement: the gateway corrects what it shows. Drawing: `scripts_archive/fig_calibration.py`.*

### 29.5 Every calibration reads and writes CSV

Table 54 lists the files. The calibration file in the data folder, one per state, holds all of them together with the
Windows volume settings it was made at, the date, the reference instruments with their stated accuracy, and a note;
each part also imports and exports alone as CSV. Curves are read as REW reads them, so that a microphone's own file
loads unchanged.

*Table 54. The calibration's files.*

| Part | Columns | Rules |
|---|---|---|
| Factors | `kind` (`input` or `output`), `channel`, `k_v_per_fs`, `f_cal_hz`, `reference`, `date`, `note` | One row per channel; $K$ as in Eq. (75); the rms voltage of a full-scale sine, $K/\sqrt{2}$, is accepted in place of $K$ under the heading `fs_sine_vrms`, REW's quantity [M6, calfiles.html] |
| Sound pressure | `channel`, `fs_spl_db`, `l_cal_db`, `f_cal_hz`, `reference`, `date`, `note` | $L_\mathrm{FS}$ of Eq. (79) |
| Curves | `frequency_hz`, `gain_db`, optional `phase_deg` | Separated by commas, semicolons, tabs or spaces; only lines that begin with a number are read; frequencies rising, at least two points; a line "Sensitivity $x$ dBFS" or "Sens Factor $=x$ dB" read as the microphone's sensitivity [M6, calfiles.html] |

### 29.6 Where the units appear

Spectrum and Spectrogram provide independent FFT length and upper and lower display limits in their headings
(interfaces, Section 9.2). FFT length changes use the same settings as the FFT dialog. Display limits are local
to the page and leave the acquisition, averaging and recorded samples unchanged.

The shared formatter in `frontend/web/units.js` selects engineering prefixes from femto through tera.
Linear frequency and time axes use a common unit across ticks. Log frequency axes use compact labels.
Cursor precision follows the spacing of nearby frequencies where available. The display rules in
`interfaces.md`, Sections 9.2 and 22.6, preserve the units of editable settings, commands and exports.
For a squared voltage or pressure density the display scale is the square of the amplitude prefix.

Table 55 lists what each page shows once a calibration exists. On the frequency-response page, a single-channel
response $H_\mathrm{FS}$, input over generator in full-scale units, becomes the device's gain in V/V with the two
factors, and a two-channel one with the factors of the response and reference inputs:

$$
H_\mathrm{V} = \frac{K_\mathrm{in}}{K_\mathrm{out}}\, H_\mathrm{FS}, \qquad
H_\mathrm{V} = \frac{K_\mathrm{resp}}{K_\mathrm{ref}}\, H_\mathrm{FS}, \tag{82}
$$

since the input reads $K_\mathrm{in} y$ volts for $y$ FS and the output plays $K_\mathrm{out} x$ volts for $x$ FS.
Two inputs on one interface usually differ by a fraction of a dB, so the second form matters even for a ratio.

*Table 55. Readings in physical units, by page.*

| Page | Readings | Units | Needs |
|---|---|---|---|
| Scope and spectrum | Trace, measurements on the trace, spectrum, spectrogram, noise density | V, dBV, dBu, V/√Hz; dB SPL on a microphone channel | $K_\mathrm{in}$; $L_\mathrm{FS}$ |
| Meters | rms, peak, peak to peak, sound levels | V, dBV, dBu; dB SPL (Eq. 79) | $K_\mathrm{in}$; $L_\mathrm{FS}$ |
| Lock-in | $X$, $Y$, $R$ | V rms | $K_\mathrm{in}$ |
| Generator | Levels set and shown | V rms, dBV, dBu at the connector | $K_\mathrm{out}$ |
| Frequency response | Gain; the level sweep's axes | V/V (Eq. 82); dBu of the output and the input | $K_\mathrm{in}$, $K_\mathrm{out}$ |
| Impedance | Impedance | Unchanged: its own calibration | None |
| Exports and the Files page | Every trace | Full-scale units and physical units, with the calibration's name and date | As above |

### 29.7 Checks and decisions

The checks, written when this is built, follow the earlier sections' form: the conversions of Eqs. (75) to (79)
against hand values; the CSV readers on REW's example file and on files with each separator and comment style; the
compensation's realised response against $1/C_n$ within a tolerance over its band at 44.1 to 192 kHz, and 0 dB at
$f_\mathrm{cal}$; a loopback after compensation flat within that tolerance; the scale at two Windows volume settings
in each mode (Section 29.1); and the chain of Eq. (77), an output calibrated with the DMM and read back through the
input, consistent within the DMM's stated accuracy. Table 56 is settled; the interface note gets the engine's additions
(the volume fields and event, the equaliser's sections in the input filter's slot) and the gateway's messages next.

*Table 56. The decisions of the calibration, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| How the engine realises the compensation | A minimum-phase FIR by partitioned convolution | Follows any curve within $f_s/N$, and can use a file's own phase; new engine code; the filtered ring lags by one block (Eq. 81) |
| | An IIR equaliser filter: peaking and shelving biquads whose settings the gateway chooses by least squares, run in the input filter's 64-bit stage. Decided | No new engine code, no lag, nine operations per biquad and frame at any resolution; minimum phase; its remaining error shown, since a curve with fine ripple needs many biquads or misses the tolerance |
| Where it acts | Ahead of the filtered ring, raw readers corrected at their frequencies (Figure 59). Follows from the IIR equaliser in the input filter's stage | Scope, meters, spectra, FRA and lock-in agree; the recorder stays raw |
| | Spectra and FRA results only (Figure 60) | Not available with the IIR equaliser, which filters the samples |
| Phase | Minimum phase from the magnitude. Decided, with the IIR equaliser | Corrects minimum-phase responses in phase too |
| | The file's phase when it has one | Needs the FIR; not available with the IIR equaliser |
| Outside the curve's range and above a boost limit | Decided: both rules offered for each curve, taper to 0 dB or hold the band-edge value; a boost limit optional, off unless set, its value in dB | Taper leaves the band without data uncorrected; hold keeps the correction continuous but can boost noise where nothing was measured; a limit bounds the noise raised where the response has rolled off |
| A loopback curve | Given to the input, the output taken as flat to its datasheet. Decided | Corrects every reading of that input |
| | Kept for the output and input pair | Applied to single-channel FRA results only, as REW does |
| The calibration frequency and level | Decided: a setting of each calibration, 1 kHz by default; the level chosen for the DMM's best range | Sets where the factors and offsets hold and where the curves are normalised (Eq. 80) |
| Where the procedures live | A Calibration page, a ninth link in every header. Decided | One place for the DMM, calibrator, loopback and CSV steps |
| | Panels on the existing pages | No new page; the steps spread over several pages |
| Units shown by default | Physical units wherever a calibration exists | Readings change units when a calibration is loaded |
| | Full-scale units until a page asks for physical ones. Decided | Nothing changes until asked |
| A Windows volume setting differs from the calibration's | Warn and keep showing physical units. Decided | The reading may be off by the difference |
| | Fall back to full-scale units until the volume is set back | Never a wrong volt, but readings switch units |
| The uncertainty | Left out of the program for now. Decided | No $u(K)$ computed or carried into results; Eq. (78) stays as a guide; the page records the instruments by name |

### 29.8 The calibration as built

The calibration was built as Table 56 decided. The engine reads each stream's Windows volume settings once a second
(layout version 6) and runs the equalisers in the input filter's stage; the gateway's `scm_client/calibrationweb.py`
keeps the files, runs the procedures, designs the equalisers with `scm_client/calibration.py` and loads them with the
input filter; the Calibration page holds the procedures, its explanations behind information icons; `units.js` gives
every other page its choice of units; and `scm_client/calexport.py` adds physical units and the calibration to the
exports (interfaces.md, Section 22.6).

Two choices made while building it. A reading of the tone takes the third of an octave round the calibration
frequency rather than the whole audio band, because through a speaker and a microphone the hum or a fan can be louder
than the tone, and the whole-band rule of the level sweep then finds no tone. And the equaliser's error that the page
shows, and that stops the adding of biquads, is counted over the curve's range only: outside it the target is a rule,
not a measurement, so it is fitted with a lower weight and not counted.

The live check (`frontend/checks/calibration_end_to_end_check.py`) ran on this computer with the built-in speaker and
microphone. A 1 kHz tone at -20 dBFS on output 1 read back at about -43 dBFS on input 1. Stand-in DMM readings of
0.1 V at the output and 0.05 V at the input gave $K_\mathrm{out} = \sqrt{2} \cdot 0.1/0.1 = 1.414$ V/FS and
$K_\mathrm{in} = 0.05/x_\mathrm{rms}$, about 10 V/FS, as Eq. (77) states, and the spectrum's CSV gained dBV columns
offset by $20 \log_{10}(K_\mathrm{in}/\sqrt{2})$, about 17 dB. A curve of a 6 dB shelf above 3 kHz gave an equaliser
of 2 biquads within 0.023 dB over the curve's range, the engine loaded it on input 1 alone, and the engine's filtered
ring matched SciPy's `sosfilt` on the raw ring within $4 \times 10^{-9}$ for an input peak of 0.1, once the starting
state had decayed: the engine keeps one start index for the whole filter, and the gateway switches the other inputs'
filters after loading input 1, so input 1's filter was already running at that index (the check skips the frames in
which the largest pole radius, 0.9988, leaves a difference above $10^{-9}$ of it). Two checks wait for the user: the
scale at two Windows volume settings, which changes a setting of the system, and the chain with a real DMM.

Building the pages raised three points. The loop margins are found on the gain in V/V once both factors are known,
because a loop gain is a ratio of voltages and the FS/FS ratio is off by
$20 \log_{10}(K_\mathrm{response}/K_\mathrm{other})$ where the factors differ. Two more readers of the raw input
take the equaliser: the gated response of the swept measurement's impulse, by the same ratio as the stepped sine's
results, and the level sweep, whose blocks pass through the input's equaliser before they are measured. And two
display conventions came up, in Table 57: the user decided the Meters page's peaks (a meter shows the rms, another the
peak or the peak to peak, each in its own unit, rather than a peak in dB that needs a convention), and the Generator
page's volts of non-sine waves show both, the peak and the rms (the user: "show its rms as well"). The engine's pulse of duty $d$ runs from $-2ad$ to $2a(1-d)$, so $K a$ is half its peak to peak and its true peak depends on the duty; a square or pulse therefore shows its peak to peak, $2 K a$ (the user: "show p-p").

*Table 57. Display conventions of the units on the pages, with their cases.*

| Convention | Cases | Consequence |
|---|---|---|
| A peak on the Meters page in physical units | As its value in V or Pa; dB kept for the rms levels and in full scale. Decided | No convention to read: a peak reads as a voltage, as the peak to peak, the maximum and the minimum do |
| | As the level of a sine with that peak, so 1 V peak reads $-3.01$ dBV (as first built) | Set aside: a peak in dBV needs the convention of a sine with that peak, which confused |
| | As $20 \log_{10} V_\mathrm{peak}$, so 1 V peak reads 0 dBV | Set aside for the same reason: a dB value that is not an rms level |
| The volts of a square, triangle, sawtooth or sequence on the Generator page | The peak $K a$ and the rms beside it: $2 K a \sqrt{d(1-d)}$ for a square or pulse of duty $d$, $K a/\sqrt{3}$ for a triangle or a sawtooth, $K a$ for the sequence. Decided | Exact peak for any shape and a figure to compare with a true-rms DMM; the rms is the ideal waveform's, the band-limited one lower by about 1 % at 1 kHz for a square |
| A pulse's level on the Generator page | Its peak to peak, $2 K a$, in the field and the block's line. Decided | Says what the pulse swings whatever its duty; what is played does not change |
| | $K a$ called its peak (as first built) | Set aside: half its peak to peak; the true peak, $2 K a \max(d, 1-d)$, is 360 mV for a 10 % pulse shown as 200 mV |

**Curves are previewed before they apply.** From FRA and a curve file now show the curve first (`interfaces.md`,
Section 22.5), because a curve changes every reading of its input once it is loaded. The gateway answers
`curve_preview` with the candidate curve and the equaliser it would load, computed as applying computes it but stored
nowhere. The page draws them, with the curves in force faintly beside them, until Apply sends the curve with the
preview's rule, limit and FRA run, or Discard drops it. The plot now shows the curve itself and the result (the curve
with its equaliser applied) besides the target and the equaliser, in gain and in phase, and each row of the curves table
shows a small curve. The result made one property of the equaliser visible: its largest error is counted at the 160
frequencies of its fit, so between them, near a corner of a curve given at few points, the residual is larger. For
REW's example file at 48 kHz it reaches 0.18 dB against a largest error of 0.071 dB.

## 30. Playing the processed input on an output

The engine cannot yet play what it records. Every source of the generator (Table 25) is a function of the output
index and its settings, and the planned playback ring is filled by a client ahead of time, so no path takes input
frames, processes them and writes them to an output while the program runs. Such a pass-through serves several uses:
listening to an input through the input filter of Section 27, for example a microphone with the hum notched or a
lock-in's band picked out; sending a filtered or demodulated signal to an oscilloscope, a recorder or another
instrument that has only an analogue input; a software device under test of known delay and response, which checks
the frequency response and the loop margins of Section 28 against a known answer; and an analogue feedback loop with a
digital filter in it. These uses differ by orders of magnitude in the latency they tolerate, and the latency through
a Windows audio interface is long, so this section first derives the latency of a pass-through from the measured
numbers of Table 27, then compares four designs, and leaves the settings as cases for the user. The figures come from
`scripts_archive/fig_passthrough.py`.

### 30.1 The latency from input jack to output jack

A sample that reaches the input jack at time $t$ is played at the output jack at $t + T_\mathrm{pass}$. It first
waits in the capture path: the packet that holds it fills for one device period, and the capture thread then wakes and
ingests it, the capture latency $L_c$ of Eq. (11). The render thread can use the sample only at its next pass after
that, which comes within one render period; the frames it then writes wait in the output queue for $T_q$ before they
play; and the converters and the drivers add the latency that the time stamps do not show. The loopback tests measured
$T_q$ and that last part, $T_x$, together (Table 27, Section 24.1), but $T_x$ there also holds the path from the output
jack back to the input jack, which a pass-through does not have. The latency of a pass-through is therefore

$$
T_\mathrm{pass} = T_q + T_x - T_\mathrm{path} + L_c + T_r + T_m, \tag{83}
$$

where $T_q$ is the time from the frame written to the frame playing (Table 27), $T_x$ the latency outside the time
stamps measured in the loopback (Table 27), $T_\mathrm{path}$ the delay of that loopback's path from output to input,
$L_c$ the capture latency of Eq. (11), one device period of the input plus the capture thread's wait of up to one poll
interval (2 ms by default, `--poll-ms`), $T_r$ the wait for the render thread's next pass, up to one device period of
the output, and $T_m$ a margin that absorbs the jitter of the capture thread's wake-up and of the render passes, so that
the frame is always there when the render thread asks for it. With a cable the path is a few nanoseconds; through the
built-in loudspeaker and microphone a few centimetres apart it is $0.05\ \mathrm{m} / 343\ \mathrm{m\,s^{-1}} =
0.15$ ms, so $T_\mathrm{path}$ is left out below.

The capture latency is not part of Eq. (41), the feedback loop of Section 24.1, which counts only the poll $T_c$ of
the capture thread. The capture packet's time stamp gives the time at which its first frame was recorded, as
WASAPI's `IAudioCaptureClient::GetBuffer` defines it, so the coarse $\Delta$ of Table 27, and with it $T_x$, does not
contain the time that the packet takes to fill. If this holds for the engine's own stamps, the loops of Eq. (41) are
one capture device period longer than stated there, 10 ms on the measured rows. The live runs of Section 30.7
settle it by mode: in shared mode at least 4.6 ms of the fill lies outside $T_x$, in exclusive mode none.

On the best measured row of Table 27, exclusive event-driven mode with a 10 ms buffer, $T_q + T_x = 103.5 + 26.0 =
129.5$ ms, the device period is 10 ms on both sides, and with a margin of 2 ms Eq. (83) gives

$$
T_\mathrm{pass} = 129.5 + (10 + 2) + 10 + 2 = 153.5\ \mathrm{ms}.
$$

In shared timer-driven mode with a 100 ms queue, $T_q + T_x = 104.0 + 57.8 = 161.8$ ms, and with the shared engine's
period of 10 ms the same terms give $161.8 + 12 + 10 + 2 = 185.8$ ms. An interface whose $T_q + T_x$ is 10 ms, with
device periods of 2 ms, a poll of 1 ms and a margin of 1 ms, would give $10 + 3 + 2 + 1 = 16.0$ ms; one with 5 ms,
1 ms periods and a 0.5 ms margin $5 + 2 + 1 + 0.5 = 8.5$ ms. These two rows are conditions, not measurements, as in
Section 24.1. Table 58 lists the terms and Figure 62 draws them: on this computer the output queue decides the
latency, and the terms that the pass-through itself adds, $L_c + T_r + T_m$, are 24 ms of the 153.5 ms.

*Table 58. The terms of Eq. (83) in milliseconds, on two measured rows of Table 27 and for two interfaces with short
loops, whose figures are conditions.*

| Output and input | $T_q + T_x$ | $L_c$: device period | $L_c$: capture thread's wait | $T_r$ | $T_m$ | $T_\mathrm{pass}$ |
|---|---|---|---|---|---|---|
| Exclusive, event-driven, buffer 10 ms (measured) | 129.5 | 10 | 2 | 10 | 2 | 153.5 |
| Shared, timer-driven, queue 100 ms (measured) | 161.8 | 10 | 2 | 10 | 2 | 185.8 |
| $T_q + T_x$ = 10 ms, device periods 2 ms (condition) | 10 | 2 | 1 | 2 | 1 | 16.0 |
| $T_q + T_x$ = 5 ms, device periods 1 ms (condition) | 5 | 1 | 1 | 1 | 0.5 | 8.5 |

![Figure 62](figures/framework_passthrough_budget.png)

*Figure 62. The latency of a pass-through from input jack to output jack, Eq. (83), on two measured rows of Table 27
(top) and for two interfaces with short loops, whose $T_q + T_x$ is a condition (bottom). Drawing:
`scripts_archive/fig_passthrough.py`.*

**The render thread reads the input at a fixed index offset.** On one interface the input and the output share a clock
(Section 18), so a constant offset between the output frame written and the input frame read gives a constant latency.
The output frame $n_\mathrm{out}$ carries the input frame

$$
n_\mathrm{in} = n_\mathrm{out} - L, \qquad D = L + \Delta, \qquad T_\mathrm{pass} = D / f_s, \tag{84}
$$

where $L$ is the offset in frames that the render thread uses, $\Delta$ the loopback offset of Eq. (14), and $D$ the
latency in frames: by Eq. (14) the output frame $n_\mathrm{out}$ and the input frame $n_\mathrm{out} + \Delta$ are at
their jacks at the same moment, so the input frame $n_\mathrm{out} - L$ is played $L + \Delta$ frames after it arrived.
$\Delta$ also contains the difference between the two streams' starts, so $L$ alone has no physical meaning; only $D$
has. The engine chooses $L$ itself when the pass-through starts: at every render pass it compares the last output
index of the block it is writing with the newest input index the capture thread has published, takes the largest gap
over the first second, and adds $T_m f_s$. The frames are then always there, and the latency is the least the
interface allows. It reports $D$ with the loopback offset that the lock-in page measures (Section 24.5) or, without
one, with the coarse offset from the time stamps, which leaves out $T_x$, 26 ms on the best measured row. At 48 kHz,
$D = 0.1535 \times 48\,000 = 7368$ frames on that row, well within the input ring's default length of 10 s
(`--ring-seconds`), so the render thread never reads a frame that the ring has already overwritten.

### 30.2 What each use tolerates

Table 59 sets the uses against these latencies. For a feedback loop through the pass-through, the plant's own delay
adds to $T_\mathrm{pass}$, and Eq. (42) with $T_\mathrm{loop} = T_\mathrm{pass}$ and a phase margin of $45^\circ$
gives the highest crossover, $f_c = 1/(8\, T_\mathrm{pass})$: $1/(8 \times 0.1535\ \mathrm{s}) = 0.81$ Hz on the best
measured row, $1/(8 \times 0.1858\ \mathrm{s}) = 0.67$ Hz in shared mode, $1/(8 \times 0.016\ \mathrm{s}) = 7.8$ Hz
and $1/(8 \times 0.0085\ \mathrm{s}) = 14.7$ Hz on the two short interfaces. A pure delay $T_\mathrm{pass}$ turns the
phase by $360^\circ f T_\mathrm{pass}$, which is $55^\circ$ at 1 Hz on the best measured row and $5.5 \times 10^4$
degrees, 153.5 turns, at 1 kHz.

*Table 59. The uses of a pass-through against its latency.*

| Use | Latency it tolerates | With 153.5 ms (this computer) | With 8.5 to 16 ms (condition) |
|---|---|---|---|
| A filtered or demodulated signal to a scope, a recorder or another instrument | Any constant latency | Serves | Serves |
| A software device under test: a known delay $D$ and the input filter's known response, to check the FRA and the loop margins | Any constant latency, known to a frame | Serves | Serves |
| Listening to a filtered input | Tens of milliseconds for monitoring; under about 10 ms for a performer | Monitoring only: the delay is heard as an echo | Monitoring; a performer at the lower figure |
| An analogue feedback loop with a digital filter | $f_c \le 1/(8\, T_\mathrm{pass})$ at $45^\circ$ margin (Eq. 42) | Slow loops, $f_c$ below 0.8 Hz, such as a thermal or a slow drift control | $f_c$ of 8 to 15 Hz |
| Active cancellation of sound or vibration | Well under a millisecond for broadband cancellation | Not served | Not served |

### 30.3 Four designs

The proposed design (Figure 63) adds a pass-through source to the generator. It runs in the render thread like every
other source: at each render pass it reads the input frames $n_\mathrm{out} - L$ of Eq. (84) with the lossy reader of
Eq. (7), which never waits, from the raw ring or from the filtered ring of Section 27, as a setting chooses, multiplies
them by a gain, and adds them to the other sources' frames ahead of the ramps and the level limit (Section 18). The
input filter thus does the filtering, with its families, orders and 64-bit stage, and nothing is filtered twice; the
ramps and the level limit keep their meaning; and a tone can be added to the processed input, as a test signal or a
disturbance. A setting maps each output channel to an input channel. The render thread does one read and one
multiply-add per frame and channel, which is less than a tone costs. The gateway sends the settings, and the Generator
page shows the pass-through as a row like a source's.

The design with a processed ring (Figure 64) filters in the capture thread into a ring of its own, which the render
thread copies at the same offset. It is limited: the filtered ring of Section 27 already is such a ring, so a second
one adds memory, a second set of indices and breaks, and a copy for the same result; it would earn its place only for
a filter that differs from the input filter, and the input filter can run a different filter per channel.

The design with control outputs (Figure 65) writes values instead of samples: the lock-in's X, Y, R or $\theta$, or the
value of the controller planned in Section 24.2, held for a render block and scaled, as an output voltage. It is
limited, because almost every audio interface couples its outputs through a capacitor, so a value that changes slowly
reaches the jack as its changes only, with a high-pass corner typically of a few hertz or below; it serves only an
interface with DC-coupled outputs, or a value carried on a tone whose amplitude the controller sets (which Section 24.2
already plans). It shares the render-thread source of the proposed design and can come later as a second source kind.

The rejected design (Figure 66) processes in the gateway, which reads the input ring, filters in Python and writes the
samples back through the playback ring, or drives the render thread from each capture packet. The gateway's polling
and the interpreter's pauses add tens of milliseconds of varying delay, so the latency is neither short nor constant.
Rendering at each capture packet does not shorten the path either: the output device takes its blocks at its own
period and keeps its own queue, so the queue $T_q$ that dominates Eq. (83) stays. The one path shorter than the
proposed design is the full-duplex callback of ASIO drivers, which receives the input buffer and fills the output
buffer of the same period; as in Section 24.2 it waits for ASIO support, and the pass-through source would move into
that callback unchanged.

![Figure 63](figures/framework_passthrough_render.png)

*Figure 63. The proposed design: a pass-through source in the render thread reads the raw or the filtered input ring
at the fixed offset of Eq. (84), sets the gain, and adds to the generator's sources ahead of the level limit. Drawing:
`scripts_archive/fig_passthrough.py`.*

![Figure 64](figures/framework_passthrough_ring.png)

*Figure 64. The limited design: a processed ring written in the capture thread, which the render thread copies.
Drawing: `scripts_archive/fig_passthrough.py`.*

![Figure 65](figures/framework_passthrough_control.png)

*Figure 65. The limited design: values of the lock-in or the controller written as output samples, which need an
output coupled down to DC. Drawing: `scripts_archive/fig_passthrough.py`.*

![Figure 66](figures/framework_passthrough_gateway.png)

*Figure 66. The rejected design: processing in the gateway, or a render driven by each capture packet. Drawing:
`scripts_archive/fig_passthrough.py`.*

### 30.4 One clock, missing frames and the protection of the output

**The input and the output must share a clock.** The fixed offset of Eq. (84) holds only when the input and the output
run from one clock, which on one interface the loopback tests confirmed to 0.05 ppm (Section 18). Between two
interfaces the clocks differ by tens of ppm; at 20 ppm the offset drifts by $20 \times 10^{-6} \times 48\,000 =
0.96$ frames per second at 48 kHz, and the render thread would in time read frames that have not arrived or have been overwritten. The proposed design
therefore pairs a render stream only with a capture stream of the same interface; a pass-through between two
interfaces needs a resampler that follows the drift, which is a design of its own and is left out here.

**Frames that are missing are replaced by silence.** A frame can be missing because the capture marked a gap or a
break (Section 4: a gap, a new session or missed frames), because the input filter changed, which is a break in the filtered ring (Section 27.5), or because
the capture thread fell behind by more than the margin. The render thread then plays silence for those frames, with
the generator's ramps at both ends so that the gap makes no click, and writes an event with the output index and the
number of frames. Holding the last value or re-choosing $L$ are the other cases (Table 60); a new $L$ changes the
latency, so it is announced by an event too.

**A loop through the air can howl.** When the output drives a loudspeaker that the input's microphone hears, the
pass-through closes a loop, and it oscillates at every frequency where

$$
|G\, H_\mathrm{room}(f)| \ge 1 \quad \text{and} \quad \arg\left[G\, H_\mathrm{room}(f)\right] - 360^\circ f\,
T_\mathrm{pass} = 0 \pmod{360^\circ}, \tag{85}
$$

where $G$ is the pass-through's gain, including the input filter's response, and $H_\mathrm{room}(f)$ the response
from the output's samples through the loudspeaker, the room and the microphone to the input's samples. With
$T_\mathrm{pass} = 153.5$ ms the phase condition is met every $1/T_\mathrm{pass} = 6.5$ Hz, so in practice the loop
howls wherever the magnitude reaches 1. On this computer a tone at $-20$ dBFS on the built-in loudspeaker read back at
about $-43$ dBFS on the built-in microphone at 1 kHz (Section 29.8), a coupling of about $-23$ dB; a gain above
about +23 dB would howl at 1 kHz, and less at the room's and the loudspeaker's resonances. The level limit then caps
the howl at its level but does not stop it. The protections are cases in Table 60.

### 30.5 Settings left to the user

The pass-through's settings are set in software, so they are stated as cases with their consequences, as in
Section 15. Table 60 lists them, with the cases the user decided.

*Table 60. The settings and decisions of the pass-through, with their cases.*

| Setting or decision | Cases | Consequence |
|---|---|---|
| Design | A source in the render thread (Figure 63). Decided | One read and one multiply-add per frame; the input filter does the filtering; ramps, level limit and the other sources apply |
| | A processed ring in the capture thread (Figure 64) | A second ring and copy; only for a filter other than the input filter |
| Which ring it reads | Decided: a setting of each pass-through source, the filtered ring by default | The filtered ring puts the input filter's response in the path, and a filter change is a break, heard as a short silence; the raw ring is a plain delay line or monitor |
| The offset $L$ | Decided: chosen by the engine at start, the least the interface allows plus $T_m$, unless the user sets a latency in milliseconds, refused if below the least plus $T_m$ | The shortest latency by default, reported, differing between runs and settings; the same delay in every run when set, for a software device under test |
| The margin $T_m$ | Decided: a setting of 0.5, 1, 2 or 5 ms, 2 ms at start | A shorter margin lowers the latency by the difference but makes missing frames more likely when the capture thread wakes late |
| Missing frames | Silence with ramps and an event. Decided | No wrong samples; a short drop-out |
| | Hold the last frame | No drop-out, but a step and a flat stretch that a measurement may take for signal |
| | Re-choose $L$ after the gap | The latency changes, announced by an event |
| Protection against howling | A gain limit, 0 dB unless the user raises it. Decided, with the warning below | Cannot howl where the coupling is below 0 dB; limits the uses that need gain |
| | A detector that mutes when a narrow peak grows steadily over a few hundred milliseconds | Allows gain; can mute a wanted steady tone that grows, so its threshold is a setting |
| | A warning when the input is a microphone and the output a loudspeaker. Decided, with the gain limit | The user's responsibility above the limit; the level limit still caps the howl |
| The gain range | −60 to 0 dB | No howling through a coupling below 0 dB, but no amplification of a weak input |
| | −60 to +40 dB. Decided | Amplifies a weak input once the gain limit is raised |
| Interfaces | Input and output on one interface only | Fixed latency (Eq. 84) |
| | Two interfaces with a resampler that follows the drift | A design of its own, not planned here |
| Control outputs (Figure 65) | Now, as a second source kind sharing the render-thread code. Decided | Values of the lock-in or the controller as a voltage, on an output coupled down to DC |
| | Later, or not built | Values reach instruments through the gateway's files or streams only |

### 30.6 The checks when it is built

The checks follow the earlier sections' form, printing the value, the reference, the error and the tolerance. Offline,
a software loopback feeds a known input ring to the render thread's source and compares the output ring with the input
shifted by $L$ frames and scaled by the gain, exactly, and checks that a gap, a break and a late capture give silence
with ramps and an event at the right output index. On the interface, the generator plays a noise burst on output 1, cabled to input 1;
the pass-through plays input 1 on output 2, cabled to input 2. Input 1's frame $n$ is played on output 2 as frame
$n - \Delta + D$ by Eq. (84) and recorded on input 2 as frame $n + D$ by Eq. (14), so the cross-correlation of the two
inputs, computed as the loopback probe computes $\Delta$ (Section 18), gives $D$ and so $T_\mathrm{pass}$ directly. The
check compares it with the $D$ the engine reports and with Eq. (83); the difference shows whether the capture packet's fill is in $T_x$ or not
(Section 30.1).

### 30.7 The pass-through as built

The pass-through was built as Table 60 decided, with the control outputs; the interface note gives its contract
(interfaces.md, Section 23). Two choices were made while building it. The ramps at missing frames last
$R = \min(T_m f_s, \text{the generator's ramp})$, because the render thread can see a gap ahead only as far as the
frames beyond its block have arrived, which on average is the margin; a gap marked in the ring is then ramped on both
sides, and only a late capture thread, whose frames cannot be seen before they come, gives a step at its start. And the
drift that shows two clocks is taken from the smallest headroom of each second against that of the first second, not
from single blocks: with timer-driven streams the headroom jumps by a packet from block to block (2 to 13 ms in the
exclusive timer-driven runs below), which a comparison of single blocks took for a drift of 6 ms in the first live run.

The offline checks (`engine/diagnostics/pass_checks.cpp`) passed: the output equals the gain times the input $L$ frames
earlier to the bit, gaps and breaks are silent with raised-cosine ramps and one event at the right index, a late capture
counts the frames not written, a drift of 208 ppm gives one event, and jitter on one clock (packets of half and one
and a half blocks in turn) gives none.

The live check (`frontend/checks/passthrough_live_check.py`) ran on this computer's built-in microphone and loudspeaker
at 48 kHz, playing input 1 at $-20$ dB on both outputs, with the margin of 2 ms. In every run the state reached
"playing" 1.0 s after the source started, no frame was missing, the drift stayed 0, and over 1.8 s the output ring
equalled the gain times the input ring $L$ frames earlier with no frame different. Table 61 gives the latencies, with
$\Delta$ from a noise burst of 0.6 s at $-20$ dBFS and $T_q$ and $T_x$ measured in the same run.

*Table 61. The pass-through on the built-in microphone and loudspeaker: the offset, the latency $D/f_s$ from input jack
to output jack (Eq. 84; through the room, so $\Delta$ includes the 0.15 ms of air), the queue and the latency beyond the
time stamps measured in the same run, and the rest, $D/f_s - (T_q + T_x)$.*

| Streams | Run | $L$ (frames) | $D/f_s$ (ms) | $T_q$ (ms) | $T_x$ (ms) | Rest (ms) |
|---|---|---|---|---|---|---|
| Shared, the engine's period 10 ms | 1 | 5856 | 149.9 | 124.5 | 5.8 | 19.5 |
| Shared | 2 | 6336 | 146.9 | 124.3 | $-0.7$ | 23.3 |
| Shared | 3 | 5856 | 148.8 | 124.4 | 5.9 | 18.6 |
| Exclusive, timer-driven, buffer 53.3 ms | 1 | 7984 | 192.9 | 154.7 | 31.9 | 6.4 |
| Exclusive, timer-driven, buffer 53.3 ms | 2 | 8032 | 193.0 | 154.6 | 32.5 | 5.9 |
| Exclusive, event-driven, buffer 10 ms | 1 | 6171 | 134.6 | 103.7 | 25.0 | 5.9 |
| Exclusive, event-driven, buffer 10 ms | 2 | 5646 | 137.6 | 103.7 | 26.0 | 7.9 |

The rest is what Eq. (83) adds to $T_q + T_x$: the capture latency $L_c$, the wait for the render pass $T_r$ and the
margin $T_m$, at their largest over the measuring second. In shared mode it is 18.6 to 23.3 ms, so $L_c + T_r$ is 16.6
to 21.3 ms; the capture thread's poll (at most 2 ms) and the wait for a render pass (at most one period, 10 ms) give at
most 12 ms, so at least 4.6 ms of the 10 ms in which a capture packet fills lies outside $T_x$ there, as Section 30.1
supposed. In exclusive mode the rest is 5.9 to 6.4 ms timer-driven and 5.9 to 7.9 ms event-driven, so $L_c + T_r$ is
3.9 to 5.9 ms, less than one device period; the packet's fill lies inside $T_x$ there, and Eq. (83) with a whole device
period for $L_c$ is an upper bound. Which part of the fill the time stamps leave out therefore depends on the mode, and
$D/f_s$, which the engine reports once $\Delta$ is measured, is the latency to rely on. On the best measured row of
Table 27, exclusive event-driven with a 10 ms buffer, $T_q + T_x$ came out at 128.7 and 129.7 ms against the 129.5 ms of
Table 27, and the pass-through's latency at 134.6 and 137.6 ms, 16 to 19 ms below the 153.5 ms that Eq. (83) gave in
Table 58 with a whole period for the packet's fill and for the render pass.

Exclusive event-driven mode first failed on this computer for a reason outside the pass-through: the input's first
packets advanced their positions by 211 and 13 frames in 485 and 475 frames of time, the time rule of Section 4 dropped
them, and with its reference shifted after the first of them it dropped every later packet as well, with the two apart
by about 7 s and growing; the pass-through counted every frame as missing and reported the drift, as designed. With the
rule's reference corrected (Section 4, a reference that is off) the input runs at 48 000 frames a second after two
packets dropped and about 210 frames of zeros at its start, and the two rows above were measured. In this mode the
microphone also delivers about 43 copies of a packet a second, 0.2 ms after it, which the repeat rule of Section 4
drops without a gap. The timer-driven exclusive input with a buffer of 10.7 ms lost about 20 packets a second as gaps;
with 53.3 ms it ran clean. The cable check of Section 30.6, which gives $D$ without the room, waits for the user's
cabling.

On the Generator page the pass-through has its own rows, as the user asked: Input 1 and Input 2, fed from input buses
drawn at the diagram's left as the outputs' buses are drawn at its right, each with its gain, its filter box from
Section 31, which acts on the input after the input filter, and its crossings with the outputs, and summed with the
other rows ahead of the level limit. They are the last two source slots, which the gateway keeps for them, so six
source slots remain for the other rows (interfaces.md, Sections 25.4 and 25.5).

## 31. A filter on each generator source

The generator plays each source with the spectrum of its kind: a tone is one line, a white noise is flat, a sweep
covers its band at the rate its law sets. Several measurements need a stimulus of another shape. A noise for a
loudspeaker's tweeter is high-passed so that the driver is not driven below its band. A phono preamplifier is measured
through the inverse of its equalisation curve, so that its output is flat when it is right. A band of noise with a deep
notch measures the distortion that fills the notch, the noise-power ratio. And with a cable from the output to the
input, a stimulus of known response gives the FRA a device whose answer is known. Tonebench, an open-source audio
analyser, puts a chain of filter blocks on its generator for such uses [GF1]. This section takes that idea into the
engine as the user decided (Section 31.8): every generator slot carries its own filter, built from blocks; periodic sources
are filtered exactly when they are built, so that they start in the filter's steady state; sweeps and continuous noise,
which have no period, pass through a streaming filter in the render thread; and measurement runs play through the
filter, which nothing divides out. Section 31.1 states what Tonebench does. Sections 31.2 to 31.6 derive the exact
filtering of each kind, the transient that it avoids, the cost of the streaming filter, the graphic equaliser and the
FIR made from a wanted response. Section 31.7 compares four designs, and Section 31.8 lists the decisions and the
limits. The interface contract is `interfaces.md`, Section 25; the figures and the numbers come from
`scripts_archive/fig_gen_filter.py`.

### 31.1 Tonebench's generator filter

Tonebench builds a filter as a patch of blocks and wires, and a patch can sit at six places: on each of the
generator's two channels, on each channel of the pass-through from input to output, and on each channel of the
analysis between the converter and the FFT [GF1, `README.md`, "Filters in the signal path"]. Its generator patch costs
nothing per sample in the output path, because it is applied to the stimulus when the stimulus is made [GF1,
`StimulusFilter.cs`, lines 1–40]. Each tone and DC is filtered in closed form, scaled by the magnitude of the filter's
response and turned by its phase. Every periodic stimulus (its chirp, the switched waveforms, bursts and periodic
noise) is filtered circularly over one period, and an arbitrary waveform's table in pieces. Continuous white and pink
noise are not filtered at all: Tonebench refuses them while a generator patch is set. The filter's loss is not
normalised away, so the level the user sets still means the level before the filter. Its measurement runners compose
their own stimuli, so a generator patch never reaches a stored measurement [GF1, `README.md`]. The repository states
no licence, so only the method is taken here, and none of its code.

Two of these choices are kept: periodic stimuli are filtered exactly, so they start in steady state (Section 31.3), and
the level set is the level before the filter. Three are changed by the user's decisions (Section 31.8): sweeps and
continuous noise pass through a streaming filter instead of being refused; the filter belongs to each source rather
than to an output channel; and measurement runs play through it.

### 31.2 Filtering a periodic source exactly

A filter here is a cascade of $S - P$ second-order sections, followed by a group of $P$ sections in parallel (the form
the input filter uses for its step-invariant Bessel low-pass, Section 27) and a FIR of $L$ taps. Section $j$ has the
transfer function

$$
B_j(z) = \frac{b_{0,j} + b_{1,j} z^{-1} + b_{2,j} z^{-2}}{1 + a_{1,j} z^{-1} + a_{2,j} z^{-2}},
$$

and the whole filter has, at the frequency $f$, the response

$$
H(f) = \prod_{j=0}^{S-P-1} B_j(z) \cdot \sum_{j=S-P}^{S-1} B_j(z) \cdot \sum_{m=0}^{L-1} h_m z^{-m}, \tag{86}
$$

where $z = e^{i 2\pi f/f_s}$, $f_s$ is the output's sample rate, $b_{0,j}$ to $a_{2,j}$ are the coefficients of section $j$ ($a_{0,j} = 1$),
$h_m$ are the FIR's taps, and a sum without terms ($P = 0$ or $L = 0$) counts as 1.

A stable linear filter that has been fed the complex exponential $e^{i 2\pi f n/f_s}$ since $n = -\infty$ puts out
$H(f)\,e^{i 2\pi f n/f_s}$. Started from rest at $n = 0$, it puts out the same plus a transient that dies away with its
poles (Section 31.3). The first part is the filter's steady state. The engine plays the steady state for every periodic
source, so that a filtered source sounds from its first frame as it does after any length of time.

For a tone of amplitude $A$ whose phase is $\varphi[n]$ (rad, from the tone's 64-bit accumulator), the steady state is

$$
y[n] = e[n]\, A\, \lvert H(f) \rvert \sin\!\big(\varphi[n] + \arg H(f)\big), \tag{87}
$$

where $e[n]$ is the source's envelope (its ramps and bursts, from 0 to 1). The envelope multiplies the filtered tone
rather than passing through the filter, so a ramp keeps its length and shape. The tone's own phase $\varphi[n]$ is not
changed: it stays the reference of the lock-in, the FRA, the feedback controller and the scope's generator trigger,
which therefore measure the filter times the device. At a change of frequency, $\lvert H \rvert$ and $\arg H$ move to
their new values over the ramp of a level change (10 ms by default, `--ramp-ms`), so that the output stays continuous.
The controller's frequency actuator, which retunes the tone at every render block, therefore sees the filter's phase,
smoothed over that ramp, as part of the plant it controls. The stepped sine plays each step $k$ by Eq. (87) with
$H(f_k)$; each step ramps in and out, so the new response of each step starts from zero amplitude.

A periodic source of fundamental $f$ whose phase is $\theta[n]$ and whose complex harmonic amplitudes are $C_k$,
$x[n] = C_0 + \mathrm{Re} \sum_{k \ge 1} C_k e^{i k \theta[n]}$, has the steady state

$$
y[n] = e[n] \Big[ H(0)\, C_0 + \mathrm{Re} \sum_{k=1}^{K} w_k\, C_k\, H(kf)\, e^{i k \theta[n]} \Big], \tag{88}
$$

where $K$ is the last harmonic below $0.45 f_s$ and $w_k$ is the fade of the table's harmonic mode, 1 up to $0.40 f_s$
and falling to 0 at $0.45 f_s$, which keeps the synthesis free of aliases. The engine already plays arbitrary
waveforms this way, as the harmonic mode of a table; a filtered source of another kind is moved onto it.

A filtered wave (square or pulse, triangle, sawtooth) is therefore played by Eq. (88) instead of by its band-limited
edges, and it needs the harmonics of the waveform the engine plays. With $\phi$ the phase as a fraction of the period,
the complex Fourier coefficient is $c_k = \int_0^1 x(\phi)\, e^{-i 2\pi k \phi}\, d\phi$, and since the harmonics of a
real signal at $+k$ and $-k$ combine, $C_k = 2 c_k$ for $k \ge 1$. The engine plays a square or pulse of duty $d$
($0 < d < 1$) and peak-to-peak amplitude $2A$ as $2A(1 - d)$ for the first fraction $d$ of the period and $-2Ad$ for
the rest, with zero mean. The constant $-2Ad$ adds only to $c_0$, so

$$
c_k^\mathrm{square} = 2A \int_0^d e^{-i 2\pi k \phi}\, d\phi = \frac{2A\,\big(1 - e^{-i 2\pi k d}\big)}{i 2\pi k}.
$$

The triangle rises from $-A$ at $\phi = 0$ to $+A$ at $\phi = d$ and falls back to $-A$ at $\phi = 1$, so its slope is
$2A/d$ and then $-2A/(1-d)$. It is continuous, so integration by parts gives
$c_k = \frac{1}{i 2\pi k} \int_0^1 x'(\phi)\, e^{-i 2\pi k \phi}\, d\phi$, and the two pieces of the slope give

$$
\begin{aligned}
c_k^\mathrm{triangle} &= \frac{1}{i 2\pi k} \cdot \frac{2A\,\big(1 - e^{-i 2\pi k d}\big)}{i 2\pi k} \Big(\frac{1}{d} + \frac{1}{1-d}\Big) \\
&= -\frac{A\,\big(1 - e^{-i 2\pi k d}\big)}{2\pi^2 k^2 d\,(1-d)}.
\end{aligned}
$$

The sawtooth $x(\phi) = A(2\phi - 1)$ gives $c_k^\mathrm{saw} = 2A \int_0^1 \phi\, e^{-i 2\pi k \phi}\, d\phi = iA/(\pi k)$.
With $C_k = 2 c_k$,

$$
\begin{gathered}
C_k^\mathrm{square} = \frac{2A\,\big(1 - e^{-i 2\pi k d}\big)}{i \pi k}, \qquad C_k^\mathrm{saw} = \frac{2iA}{\pi k}, \\
C_k^\mathrm{triangle} = -\frac{A\,\big(1 - e^{-i 2\pi k d}\big)}{\pi^2 k^2 d\,(1-d)}.
\end{gathered} \tag{89}
$$

At $d = 1/2$ the factor $1 - e^{-i \pi k}$ is 2 for odd $k$ and zero for even $k$. The square then has the terms
$\big(4A/(\pi k)\big) \sin(2\pi k \phi)$ of odd $k$, the series of a square wave between $-A$ and $+A$. The triangle has
the terms $-\big(8A/(\pi^2 k^2)\big) \cos(2\pi k \phi)$ of odd $k$, which add to $-A$ at $\phi = 0$ because the sum of
$1/k^2$ over odd $k$ is $\pi^2/8$. The sawtooth's terms $-\big(2A/(\pi k)\big) \sin(2\pi k \phi)$ are the series of
$A(2\phi - 1)$. A wave's start phase
shifts each $C_k$ by $k$ times that phase, in the sense in which the engine applies it to the unfiltered wave; DC plays
its value times $H(0)$.

A table of $L$ frames played frame by frame (periodic noise, a multitone, a maximum-length sequence) is periodic with
the period $L$. Its steady state through the filter is the circular convolution of one period with the filter's
impulse response folded onto the period, $h_\mathrm{p}[r] = \sum_q h[r + qL]$, whose DFT is the response sampled at
the table's bins, $H(k f_s/L)$. The DFT therefore gives it exactly:

$$
\begin{gathered}
t_H[m] = \frac{1}{L} \sum_{k=0}^{L-1} T[k]\, H\!\Big(\frac{k f_s}{L}\Big)\, e^{i 2\pi k m/L}, \\
T[k] = \sum_{m=0}^{L-1} t[m]\, e^{-i 2\pi k m/L},
\end{gathered} \tag{90}
$$

where $t[m]$ is the table and $T[k]$ its DFT. The response at the bins above $L/2$ is the complex conjugate of that
below, so $t_H$ is real. The engine computes it in 64-bit with its FFT, which takes any length, the odd lengths of the
maximum-length sequence included. A table played by phase (the harmonic, linear and cubic modes) has the harmonics
$C_0 = T[0]/L$ and $C_k = 2T[k]/L$ for $1 \le k < L/2$ and is played by Eq. (88). Table 62 lists the path of each kind.

*Table 62. How each source kind is filtered, where the work is done, and what makes the engine do it again.*

| Kind | Path | Equation | Computed in | Computed again at |
|---|---|---|---|---|
| Tone, the level sweep's tone, the controller's tone | Exact | (87) | The render thread: $H$ at the tone's frequency | A change of frequency or of filter, moved over the ramp |
| Stepped sine (the FRA) | Exact | (87) per step | The command thread, when the source is built | A new run |
| Wave (square or pulse, triangle, sawtooth) | Exact, by harmonic synthesis | (88), (89) | The command thread | A change of frequency or filter: built again and cross-faded |
| DC | Exact | $H(0)$ | The render thread | A change of filter, over the ramp |
| Table played frame by frame (periodic noise, multitone, maximum-length sequence) | Exact, circular; the FRA's periodic noise and MLS stream (Section 31.4) | (90) | The command thread | A change of filter: built again and cross-faded |
| Table played by phase | Exact, by harmonic synthesis | (88) | The command thread | A change of frequency or filter |
| White and pink noise, sweep, the pass-through of Section 30 | Streaming | (86) per sample | The render thread, 64-bit state | Runs on; a change of filter cross-fades from the old filter to the new |

### 31.3 The transient that exact filtering avoids

A filter that starts from rest when its source starts at $n = 0$ puts out the steady state plus a sum of terms
$R_p\,p^n$, one for each pole $p$ of $H(z)$, with residues $R_p$ set by how the source starts (for distinct poles, by
partial fractions). The slowest term decays as $r_\mathrm{max}^n$, with $r_\mathrm{max}$ the largest modulus of the
poles, so the transient has fallen by the factor $\varepsilon$ after

$$
n_\varepsilon = \frac{\ln \varepsilon}{\ln r_\mathrm{max}} \tag{91}
$$

frames. A Butterworth high-pass of order $N = 4$ at $f_c = 20$ Hz shows the size of it at $f_s = 48$ kHz. Its
analogue poles lie on the circle of radius $2\pi f_c$ at the angles $\pi/2 + (2k-1)\pi/(2N)$, $k = 1, \dots, N$, as
the low-pass prototype's do, because the transformation from low-pass to high-pass maps that circle onto itself. The
pair nearest the imaginary axis decays at the rate
$\sigma = 2\pi f_c \sin\!\big(\pi/(2N)\big) = 2\pi \times 20\ \mathrm{Hz} \times \sin 22.5^\circ = 48.09\ \mathrm{s^{-1}}$,
and the bilinear transform puts that pair at the modulus $r_\mathrm{max} \approx e^{-\sigma/f_s} = 0.998999$; the
designed filter's largest pole modulus is 0.998998640. A fall of 120 dB, $\varepsilon = 10^{-6}$, takes
$n_\varepsilon = \ln(10^{-6}) / \ln(0.998998640) = 13\,790$ frames, or 0.287 s.

Figure 67 shows it for a 50 Hz tone of half the full scale, started with the engine's 10 ms ramp. The difference
between the streaming filter's output and the exact start of Eq. (87) falls at the slope that Eq. (91) predicts, and it
is 120 dB below its first value after 0.29 s. A tone measured within that time, an FRA step settled for the device alone,
or a periodic noise whose first periods are averaged would carry the transient; the exact start carries none. The slower
the slowest pole, the longer the transient: a low-frequency high-pass, a narrow notch and a high-$Q$ peaking section are
the slow cases.

![Figure 67](figures/framework_genfilter_transient.png)

*Figure 67. A 50 Hz tone of half the full scale, started with a 10 ms raised-cosine ramp through a fourth-order
Butterworth high-pass at 20 Hz ($f_s = 48$ kHz): the streaming filter's output minus the exact start of Eq. (87), as
the peak in each period of the tone. It falls at the rate of the slowest pole, Eq. (91), and the dotted line marks the
frames for a fall of 120 dB. The exact start is the zero of this difference. Drawing: `scripts_archive/fig_gen_filter.py`.*

### 31.4 What the streaming filter costs

Sweeps and continuous noise have no period, so no table can hold them; they pass through the filter in the render
thread, frame by frame, in 64-bit. A section in the transposed direct form II computes $y = b_0 x + s_1$, then
$s_1 \leftarrow b_1 x - a_1 y + s_2$ and $s_2 \leftarrow b_2 x - a_2 y$: five multiply-adds per frame. A FIR of $L$ taps
takes $L$ multiply-adds per frame. One source with $S$ sections and $L$ taps therefore costs

$$
P = (5S + L)\, f_s \tag{92}
$$

multiply-adds per second. For the largest filter, $S = 48$ and $L = 1023$, at 192 kHz,
$P = (5 \times 48 + 1023) \times 192\,000\ \mathrm{s^{-1}} = 2.42 \times 10^{8}\ \mathrm{s^{-1}}$, and at 48 kHz
$6.06 \times 10^{7}\ \mathrm{s^{-1}}$. A FIR of 4095 taps would raise the first to $8.32 \times 10^{8}\ \mathrm{s^{-1}}$,
3.4 times as much, for each streaming source, and all of it falls in the render thread, whose pass must finish within
the output's period. The streaming kinds are therefore held to 1023 taps, while the exact kinds pay for any length once,
when they are built. A partitioned FFT convolution would make long FIRs cheap in the render thread, at the price of a
block of delay and more code; it is not needed at 1023 taps. The sections alone cost little: eight sections at 48 kHz
take $5 \times 8 \times 48\,000\ \mathrm{s^{-1}} = 1.92 \times 10^{6}\ \mathrm{s^{-1}}$.

The streaming filter starts from zero state with its source, so a sweep or a noise carries the start transient of
Section 31.3. A sweep starts with its fade-in, and a noise has no steady waveform to start in, only a steady spectrum,
which it reaches within $n_\varepsilon$ frames. The FIR's delay (Section 31.6) shifts a filtered sweep against its own
reference, so the impulse response deconvolved from it shows that delay as part of the filter's response, as an
uncorrected run should.

The FRA's runs measure the filter times the device in every method, as the user decided (Table 63). The stepped sine
does so by itself: it demodulates against the tone's own, unfiltered phase. The swept and periodic methods deconvolve
the recorded response by a reference, which without a recorded reference input used to be the output ring. With a
filter on the FRA's slot, the ring holds the filtered excitation, so that reference divided the filter out. In a
loopback with a filter whose $\lvert H \rvert$ is 1.995 near 1 kHz, the old reference measured 1.000006 (synchronized
sweep), 1.045744 (periodic noise) and 1.038173 (maximum-length sequence). The reference is therefore the unfiltered
excitation, which the FRA renders itself from the source it is about to play, because every source is a function of
the output index. The deconvolution is linear over the whole record, so it holds only if the excitation that plays is
filtered linearly as well: from zero state at its start, and with the filter's free response after its end. The
exact circular path starts in steady state and leaves no tail. It left errors of 4.52 and 3.92 relative for the
periodic noise and the maximum-length sequence. So, with a filter on the FRA's slot, its periodic excitations take
the streaming filter like its sweeps, held to 1023 taps. The filter's free response is kept exact for as long as the
run records after the excitation. With these changes the loopback measures $H$ within $2 \times 10^{-4}$ in all four
swept and periodic methods. Other sources that share the excitation's outputs are then no longer in the reference.
They reach the response as interference, which the deconvolution does not explain.

### 31.5 The graphic equaliser

A graphic equaliser sets a gain in each of a fixed set of bands. The bands' centres are the base-10 series of
IEC 61260-1, $f_m = 1000\ \mathrm{Hz} \times 10^{3x/(10b)}$ for an odd number $b$ of bands per octave [GF2]: $b = 1$
gives ten octave bands, $x = -5, \dots, 4$, from 31.6 Hz to 15 849 Hz (nominally 31.5 Hz to 16 kHz), and $b = 3$ gives
31 third-octave bands, $x = -17, \dots, 13$, from 19.95 Hz to 19 953 Hz (nominally 20 Hz to 20 kHz). Each band is a
peaking section of the Audio EQ Cookbook, whose analogue prototype, with $s$ normalised to the centre, is
$H(s) = (s^2 + sA/Q + 1)/(s^2 + s/(AQ) + 1)$ with $A = 10^{G/40}$ for a gain $G$ in dB; the cookbook measures its
bandwidth between the frequencies where the gain in dB is half the peak's [D7]. At those frequencies
$\lvert H \rvert^2 = A^2$, which with $s = i\Omega$ reduces to $(1 - \Omega^2)^2 = \Omega^2/Q^2$, so the band edges
$\Omega_\mathrm{lo}$ and $\Omega_\mathrm{hi}$ satisfy $\Omega_\mathrm{hi} - \Omega_\mathrm{lo} = 1/Q$ and
$\Omega_\mathrm{hi}\,\Omega_\mathrm{lo} = 1$, whatever the gain. Neighbouring bands whose centres differ by the ratio
$r$ meet at their geometric midpoint when each band's edges lie at $1/\sqrt{r}$ and $\sqrt{r}$ of its centre, so that
$\Omega_\mathrm{hi} - \Omega_\mathrm{lo} = \sqrt{r} - 1/\sqrt{r} = (r - 1)/\sqrt{r}$, and

$$
Q = \frac{\sqrt{r}}{r - 1}. \tag{93}
$$

For octave bands, $r = 10^{0.3} = 1.9953$ gives $Q = 1.4125/0.9953 = 1.419$; for third-octave bands,
$r = 10^{0.1} = 1.2589$ gives $Q = 1.1220/0.2589 = 4.333$. Two neighbours then cross where each is at half its gain in dB, so two
adjacent bands set to the same gain $G$ add to about $G$ between their centres and to more than $G$ at the centres,
where each takes its neighbour's skirt as well. The bands are not corrected for this; the combined response is shown
before it is applied. A band at 0 dB adds no section, a band whose centre lies at or above $0.45 f_s$ is left out and
named in the design's problems, and the gains are held within $\pm 18$ dB. The bilinear transform narrows a band near
the Nyquist frequency (the cookbook's relation between bandwidth and $Q$ carries the factor $\omega_0/\sin\omega_0$,
with $\omega_0 = 2\pi f_m/f_s$ [D7]); the shown response includes it.

### 31.6 A FIR from a wanted response

The block `response` takes a wanted level in dB at a list of frequencies and makes a linear-phase FIR of an odd number
$L$ of taps that follows it, as SciPy's `firwin2` does [GF3]. The wanted level is interpolated linearly in dB against
the logarithm of the frequency, held at the first and the last point beyond them, and sampled as the linear magnitude
$D_k$ at the frequencies $k f_s/M$, $k = 0, \dots, M/2$, with $M$ the smallest power of two not below $4L$ and
$D_{M-k} = D_k$. The kernel is

$$
\begin{gathered}
h_j = w_j\, g\big[j - \tfrac{L-1}{2}\big], \qquad w_j = \tfrac{1}{2} - \tfrac{1}{2} \cos\frac{2\pi j}{L - 1}, \\
g[m] = \frac{1}{M} \sum_{k=0}^{M-1} D_k\, e^{i 2\pi k m/M},
\end{gathered} \tag{94}
$$

for $j = 0, \dots, L-1$, with the negative indices of $g$ taken modulo $M$: the zero-phase kernel $g$ of the sampled
response, moved by half the length and weighted by the symmetric Hann window $w_j$. The kernel is symmetric,
$h_j = h_{L-1-j}$, so its phase is linear and its delay is

$$
\tau = \frac{L - 1}{2 f_s}. \tag{95}
$$

For 255 taps at 48 kHz, $\tau = 254 / (2 \times 48\,000\ \mathrm{Hz}) = 2.65$ ms; for 4095 taps it is 42.6 ms. The
window blurs the wanted response over its main lobe, $4 f_s/L$ wide for the Hann window, so features narrower than about
half of that, $2 f_s/L$, are lost: 376 Hz for 255 taps at 48 kHz, 23 Hz for 4095 taps. The FIR therefore suits broad
shapes, such as a tilt or a broad correction, and the sections suit low corners and narrow features. For an exact source
the delay becomes the linear phase $-2\pi f \tau$ of $H(f)$ in Eqs. (87) and (88), which every run sees as a group delay
$\tau$; a streaming source is delayed by $\tau$.

### 31.7 Four designs

The chosen design (Figure 68) gives each of the generator's 13 slots (four tones, eight sources, the FRA's) a filter
that the gateway designs and loads. The command thread keeps each slot's filter, so that a source built later in that
slot (by the Generator page, the FRA or the level sweep) is built with it: a wave, a table and a stepped sine are made
with $H$ by Eqs. (88) to (90), as tables and steps are made today, and handed to the render thread through the command
queue. The render thread evaluates $\lvert H \rvert$ and $\arg H$ for a tone and DC (Eq. 87), which takes at most
$48 + 4095$ terms of Eq. (86) at each change of frequency, and runs the streaming filter for a sweep and a noise. The phase references
stay those of the unfiltered sources. The pass-through of Section 30, when it is built, is a source without a period and
takes the streaming filter of its slot like a noise; a filter on its slot then filters the input on its way to the
output, which Tonebench also offers.

The design that filters every source exactly (Figure 69) is Tonebench's. It costs nothing per sample, but it cannot
filter a sweep or a continuous noise, and a periodic noise is not a substitute for those, since its spectrum is a set
of lines and its period limits the frequency resolution. It was set aside.

The design that streams every source through the filter (Figure 70) has one code path for every kind. But every start,
step and retune then carries the transient of Section 31.3, an FRA step must settle for the filter as well as the device,
and every source pays the cost of Eq. (92), so long FIRs are excluded everywhere. It was set aside.

The design with one filter per output channel (Figure 71) filters the sum of the sources. A test tone added to a noise
is then shaped with it, and the transients are those of the streaming design. The user chose one filter per source.

![Figure 68](figures/framework_genfilter_chosen.png)

*Figure 68. The chosen design: the gateway designs each slot's filter; the command thread builds periodic sources with
it, exactly, and the render thread applies it to tones by their response and to sweeps and noise by a streaming filter.
The phase references stay unfiltered. Drawing: `scripts_archive/fig_gen_filter.py`.*

![Figure 69](figures/framework_genfilter_exact_only.png)

*Figure 69. A design set aside: every source filtered exactly when it is built, as Tonebench does; sweeps and
continuous noise are refused. Drawing: `scripts_archive/fig_gen_filter.py`.*

![Figure 70](figures/framework_genfilter_streaming.png)

*Figure 70. A design set aside: every source streamed through the filter in the render thread. Drawing:
`scripts_archive/fig_gen_filter.py`.*

![Figure 71](figures/framework_genfilter_channel.png)

*Figure 71. A design set aside: one filter per output channel, on the sum of the sources. Drawing:
`scripts_archive/fig_gen_filter.py`.*

### 31.8 Decisions and limits

Table 63 lists the decisions with their cases. The user decided the design, the placement, the runs and the kinds. The
other rows are software settings built with the value marked "built"; they can be changed when the user wishes.

*Table 63. The decisions and the limits of the filter on each generator source, with their cases.*

| Decision or setting | Cases | Consequence |
|---|---|---|
| Design | Exact for periodic kinds, streaming for the rest (Figure 68), decided | Every kind can be filtered; periodic kinds start in steady state; one more code path |
| | Exact only (Figure 69) | No per-sample cost; sweeps and continuous noise refused |
| | Streaming for every kind (Figure 70) | One code path; transients at every start and retune |
| Placement | Each source slot, 13 slots, decided | A tone and a noise can be shaped differently; the FRA and the level sweep use their slots' filters |
| | Each output channel (Figure 71) | One shape for everything on a channel |
| Measurement runs | Filtered and not corrected, decided | The FRA, the lock-in and the level sweep measure the filter times the device; a cable from output to input measures the filter |
| | Filtered and divided out by the gateway | The device's response alone, as for the input filter; runs need the filter's response at every point |
| | Not filtered (Tonebench) | Runs ignore the filter; the filter serves only listening and free-running sources |
| The FRA's reference | The unfiltered excitation in every method, decided | Swept, periodic and stepped-sine runs all measure the filter times the device; the FRA's periodic excitations stream, held to 1023 taps |
| | The filtered excitation in every method | Every FRA method measures the device alone; the lock-in and the level sweep stay uncorrected |
| | As first built: the output ring for swept and periodic runs | Swept and periodic runs measure the device alone, the stepped sine the filter times the device |
| Kinds | High- and low-pass of the input filter's families; peaking, notch, shelves; graphic equaliser; FIR from a response; decided | As Sections 31.5 and 31.6 |
| The level set | Before the filter, as Tonebench, built | The filter's gain shows in the output level; a level the user sets is not the level played |
| | After the filter, at a reference frequency | The level set is played at that frequency; another frequency differs by the response |
| Sections per filter | Up to 48, built | The graphic equaliser's 31 bands plus high- and low-pass and peaking sections fit |
| FIR taps, exact kinds | Up to 4095, built | Resolution 23 Hz at 48 kHz; built once per source |
| FIR taps, streaming kinds | Up to 1023, built | Eq. (92) stays below $2.5 \times 10^{8}$ multiply-adds per second per source at 192 kHz |
| | Up to 4095 | 3.4 times the cost in the render thread |
| | A partitioned FFT convolution | Long FIRs at little cost, a block of delay, more code |
| Graphic equaliser | Bands not corrected for their overlap, built | Adjacent bands at the same gain add to more than that gain at their centres |
| | Band gains solved so that the combined response meets the settings at the centres | The response follows the sliders; a solve at each change |
| A change while a source plays | Continuous: response moved over the ramp, rebuilt sources cross-faded, streaming filters run side by side for the ramp, built | No click; the change takes one ramp |
| | At the next render block | A click at a large change |

## 32. More kinds of filter on the input

The input filter of Section 27 offers a high-pass and a low-pass ahead of the scope, the spectrum, the spectrogram and
the meters. The generator's filter of Section 31 offers eight kinds of block: the same high-pass and low-pass, peaking,
notch, low and high shelves, a graphic equaliser, and a FIR made from a wanted response. On the input these kinds
would take the mains hum or a strong fundamental out of what the spectrum and the meters see (a notch), undo a known
response of a sensor or a preamplifier before the scope draws it (peaking and shelving sections, or a response FIR),
and shape what the pass-through of Section 30 plays when it takes the filtered input. The user asked how the input
filter works, whether it can take the generator's kinds, whether the generator's editor can serve it, and for a map
of the filter's poles and zeros like Tonebench's. Section 32.1 states how the input filter works, Section 32.2 what the
generator's filter has that it lacks, Section 32.3 what the engine would need, Section 32.4 what a filter that cuts and
boosts changes for the readers, Section 32.5 how the generator's editor could serve the Filters page, and Section 32.6
the map of poles and zeros; Section 32.7 lists the decisions, which are the user's. Nothing of it is built. The figures
and the numbers come from `scripts_archive/fig_input_filter_kinds.py`.

### 32.1 The input filter runs a cascade of sections in the capture thread

The gateway designs the input filter with SciPy from the Filters page's settings (`frontend/scm_client/input_filter.py`):
a high-pass and a low-pass, each in one of four families (Butterworth, Bessel by the bilinear transform, the
step-invariant Bessel for the low-pass, a Gaussian FIR for the low-pass), with an order from 1 to 8 and a corner. It
loads the design into the engine as second-order sections in 64-bit floating point, one per code 90, and applies them
to the channels named with code 91 (`interfaces.md`, Section 20). The engine (`engine/src/input_filter.h`) runs at most
16 sections per channel in the transposed direct form II: a cascade, then a parallel group whose outputs are summed
(the step-invariant Bessel, Section 27.3), then the Gaussian FIR, whose taps the engine makes itself from the width
that code 91 gives, at most 255, and checks that they sum to 1. It runs in the capture thread as each packet arrives
and writes the filtered frames into a ring beside the raw ring, with the same indices (Section 27.2). A change starts at
the next packet from the steady state of the first frame, with a break in the filtered ring, and a second break comes
once the slowest pole has decayed by 80 dB, so that the averaging readers start again settled (Section 27.5).

The scope, the spectrum, the spectrogram and the meters read the filtered ring. The lock-in, its PLL, the feedback and
the offset measurement always read the raw ring, and the FRA and the recorder read the filtered ring on request. The
gateway divides an FRA result on the filtered input by the filter's known response, so that it gives the device's
response (`interfaces.md`, Section 20.4). The calibration's equaliser (Section 29; `interfaces.md`, Section 22.2) is
loaded after the high-pass and the low-pass as part of the same filter, within the same 16 sections.

### 32.2 The generator's filter already designs the other kinds

Table 64 sets the two filters side by side. The largest part of the extension exists: `genfilter.design(blocks, fs)`
turns a list of blocks into chained sections, a parallel group and one symmetric FIR, and designs its high-pass and
low-pass blocks with the input filter's own `input_filter.design_side`. Only its limits (48 sections, 8 of them
parallel, 4095 taps) are the generator's.

*Table 64. The input filter and the generator's filter as built.*

| | Input filter (Section 27) | Generator's filter (Section 31) |
|---|---|---|
| Kinds | High-pass and low-pass | High-pass and low-pass (the input filter's designs), peaking, notch, low shelf, high shelf, graphic equaliser, FIR from a response |
| Sections | 16, shared with the calibration's equaliser | 48 |
| Parallel group | The step-invariant Bessel's | At most 8 sections |
| FIR | The Gaussian only, its taps made in the engine from its width, at most 255, summing to 1 | Any taps, loaded eight at a time by code 94, odd, at most 4095 (1023 for the kinds without a period) |
| Where it runs | The capture thread, frame by frame | The command thread (exactly, for periodic kinds) and the render thread (frame by frame, for the others) |
| Design | `input_filter.py`: two sides | `genfilter.py`: a list of blocks |
| Page | The Filters page: two sides, three presets, a corner dragged on the magnitude plot; magnitude, phase, group delay, impulse and step responses; noise bandwidth, settling time, overshoot and rise time | A non-modal editor dialog (`genfilter.js`): the block list; magnitude, phase and group delay |
| Measurements | Divided out of FRA results on the filtered input | Not divided out (Table 63) |

### 32.3 The engine would need more sections, loaded taps and a cost rule

Three changes in `engine/src/input_filter.h`, `input_filter.cpp` and `engine_main.cpp` would let the input take the
generator's kinds:

- **More sections.** 48 per channel, as the generator's filter has, so that a third-octave graphic equaliser
  (31 sections), an eighth-order high-pass and low-pass (8 sections) and the calibration's equaliser fit together. The
  filter slot's row (`interfaces.md`, Section 20.3) then has $9 + 5 \times 48 = 249$ columns instead of 89, which the
  layout check follows.
- **Loaded taps.** A code like 94 that stages taps under a load number, so that a response FIR reaches the engine (the
  gateway could then make the Gaussian's taps as well). The check that the taps sum to 1, which only a low-pass meets,
  gives way to the check that they are finite.
- **A cost rule.** The capture thread must finish each packet within the packet's own time. A section in the
  transposed direct form II costs five multiply-adds per frame and a tap one (Eq. 92), so with $C$ channels, $S$
  sections and $L$ taps at the sample rate $f_s$ the capture thread computes

$$
P = C\,(5S + L)\,f_s \tag{96}
$$

multiply-adds per second. As built, the largest filter ($S = 16$, $L = 255$) costs
$2 \times (80 + 255) \times 48\,000\ \mathrm{s^{-1}} = 3.2 \times 10^{7}\ \mathrm{s^{-1}}$ on two channels at 48 kHz and
$8 \times 335 \times 192\,000\ \mathrm{s^{-1}} = 5.1 \times 10^{8}\ \mathrm{s^{-1}}$ on eight channels at 192 kHz. With
$S = 48$ and $L = 255$ the second becomes $8 \times 495 \times 192\,000\ \mathrm{s^{-1}} = 7.6 \times 10^{8}\ \mathrm{s^{-1}}$;
with $L = 1023$ it becomes $8 \times 1263 \times 192\,000\ \mathrm{s^{-1}} = 1.9 \times 10^{9}\ \mathrm{s^{-1}}$, nearly four
times the cost as built, while two channels at 48 kHz stay at
$2 \times 1263 \times 48\,000\ \mathrm{s^{-1}} = 1.2 \times 10^{8}\ \mathrm{s^{-1}}$. A limit on $P$ rather than on $L$ alone
would give a two-channel input at 48 kHz the long FIR and hold an eight-channel input at 192 kHz to the short one. A
partitioned FFT convolution would make long FIRs cheap at any rate, at the price of a packet of delay and more code,
as Section 31.4 says of the render thread.

The length matters because a response FIR resolves about $2 f_s / L$ (Section 31.6): 376 Hz with 255 taps at 48 kHz
and 94 Hz with 1023. A drawn response therefore shapes the input only above a few hundred hertz unless the FIR is long;
below that, the cookbook sections do the shaping with a handful of sections.

### 32.4 A filter that cuts and boosts changes what the readers get

**The FRA's division.** On the filtered input the gateway divides the measured response $H_\mathrm{meas}$ by the
filter's response $H$ to give the device's (Section 32.1). A measurement noise $\sigma_\mathrm{meas}$ on $H_\mathrm{meas}$
then becomes

$$
\hat H_\mathrm{dev}(f) = \frac{H_\mathrm{meas}(f)}{H(f)}, \qquad
\sigma_\mathrm{dev}(f) = \frac{\sigma_\mathrm{meas}(f)}{\lvert H(f) \rvert}, \tag{97}
$$

so the noise grows wherever $\lvert H \rvert$ is small. A high-pass and a low-pass have $\lvert H \rvert$ near 1 in their
passband, and the division matters only near and beyond their corners. A notch has $\lvert H \rvert = 0$ at its centre:
the cookbook notch at 50 Hz with $Q = 30$ at 48 kHz has $\lvert H \rvert$ = −5.8 dB at 50.5 Hz (noise times 1.95) and
−2.3 dB at 51 Hz (times 1.31), and at 50 Hz itself the computed $\lvert H \rvert$ is $7.8 \times 10^{-11}$ (−202 dB), a
zero in all but rounding, where the division gives nothing usable. The correction then needs a floor: points where
$\lvert H \rvert$ lies below a threshold, for example −20 dB, where the noise grows tenfold, would be marked rather than
divided; or a filter with blocks beyond a high-pass and a low-pass would not be divided out at all, as on the generator.

**Settling.** The second break comes when the slowest pole has decayed by 80 dB (Section 27.5). A cookbook section's
poles have the damping of the analog section $s^2 + (\omega_0/Q_p)\,s + \omega_0^2$, whose free response falls as
$e^{-t/\tau}$ with $\tau = 2Q_p/\omega_0 = Q_p/(\pi f_0)$, $f_0$ being its frequency. For a notch $Q_p = Q$; for a
peaking section $Q_p = Q A$ with $A = 10^{G/40}$ and $G$ its gain in dB, so a boost settles more slowly than a cut.
Falling by 80 dB means $e^{-t/\tau} = 10^{-4}$, so

$$
T_{80} = 4 \ln 10\; \tau = \frac{4 \ln 10\; Q_p}{\pi f_0} \approx 2.93\,\frac{Q_p}{f_0}. \tag{98}
$$

For a notch at 50 Hz with $Q = 30$, $T_{80} = 2.93 \times 30 / (50\ \mathrm{Hz}) = 1.76$ s, the 84 435 frames at 48 kHz
that the engine's rule gives from the pole itself; with $Q = 100$ it is 5.86 s, and at 1 kHz with $Q = 30$ 0.088 s. A
peaking section at 100 Hz with $Q = 4$ and +6 dB has $A = 1.41$ and $T_{80} = 2.93 \times 4 \times 1.41 / (100\ \mathrm{Hz})
= 0.166$ s, as the engine's rule gives. After every Apply the averaging readers wait that long, so a sharp notch at a
low frequency holds them for seconds.

**Delay and level.** A linear-phase FIR delays every reader of the filtered ring by $(L - 1)/(2 f_s)$: 2.6 ms with
255 taps at 48 kHz and 10.6 ms with 1023. The scope and the spectrum do not mind, the FRA's division contains it, and
the pass-through of Section 30 adds it to its delay. The filtered ring holds 32-bit floating-point samples, so a boost
that lifts a signal above full scale is kept, not clipped, and the meters then read above 0 dBFS.

### 32.5 The generator's editor could serve the Filters page

`frontend/web/genfilter.js` holds the blocks being edited for each slot, draws the block list (add a block of any kind,
set its fields, bypass it, move it up or down, remove it), asks the gateway for a preview at most ten times a second and
draws the magnitude, the phase and the group delay. It is bound to the Generator page: its state comes from
`state.generator.filters`, its messages are `genfilter` and `genfilter_view`, and it lives in a dialog. The Filters page
has its own form of two sides, the presets, the corner dragged on the magnitude plot, the impulse and step responses and
the readouts.

Sharing would split `genfilter.js` into a block list, which takes a target (its kinds, defaults and limits, where its
applied blocks come from and how it asks for a preview), and the Generator page's dialog around it. In the gateway, one
design function would take the limits as a parameter (the input's sections, taps and the $P$ of Eq. 96; the generator's
of Table 63), and the input's analysis (impulse and step responses, noise bandwidth, settling) would be made from any
design rather than from two sides. Two ways for the Filters page follow:

- **One block list (Figure 72).** The high-pass and the low-pass become blocks like the others; the presets become
  lists of blocks; the plots, the time responses and the readouts stay; dragging moves the frequency of the block
  selected. The input's and the output's filters then have one model and one editor, and the Filters page's checks are
  rewritten.
- **The sides kept, more blocks below (Figure 73).** The two sides, the presets and their checks stay as built, and a
  block list below them adds the other kinds; the gateway designs the sides, then the blocks. It is the smaller step,
  with two ways of editing on one page.

In both the FRA's correction follows Section 32.4, and the calibration's equaliser is loaded after the user's blocks.

As built, the block list is shared: `frontend/web/filterblocks.js` holds the kinds, their defaults and short texts,
and a list that any editor makes in a container of its own, given the blocks being edited and what to do after a
change. The generator's editor (`genfilter.js`) uses it; the Filters page does not yet, since its form (Figures 72 and
73) is a decision of Table 65.

![Figure 72](figures/framework_infilt_blocks.png)

*Figure 72. Suggested: the Filters page becomes one block list, taken out of the generator's editor, and the gateway
designs it with the generator's design function and the input's limits; the engine takes up to 48 sections and loaded
taps, and the FRA divides by the response only where it is not too small. Drawing:
`scripts_archive/fig_input_filter_kinds.py`.*

![Figure 73](figures/framework_infilt_sides.png)

*Figure 73. The alternative: the high-pass and low-pass sides stay as built, and the generator's block list below them
adds the other kinds; the engine and the FRA change as in Figure 72. Drawing:
`scripts_archive/fig_input_filter_kinds.py`.*

### 32.6 A map of the poles and zeros, which a designed filter gives exactly

The user asked for a map of the poles and zeros in the filter design tool, like Tonebench's. Tonebench's map belongs to
its frequency-response and stepped-sine screens, not to its filter editor: it fits a rational model
$H(s) = N(s)/D(s)$ to the measured response, by Levy's linear least squares with Sanathanan–Koerner reweighting and the
frequency normalised by the band's geometric mean, and draws the model's poles (×) and zeros (○) in the s-plane with
both axes in hertz, $\sigma/2\pi$ across and $\omega/2\pi$ up, on one scale, with the right half-plane tinted as
unstable and a setting for the radius shown, beside a surface of $\lvert H(s) \rvert$ [GF4]. A designed filter needs no
fit: the gateway knows every section, and its poles and zeros are the roots of each section's denominator and
numerator, exactly. The one exception is the step-invariant Bessel's parallel group: its poles are its sections' poles,
but the zeros of their sum are what the design avoids computing (Section 27.3), so the map would show its poles alone,
or compute the zeros of the sum in extended precision.

A digital filter's roots lie in the z-plane, where the unit circle marks both stability and the frequency axis. A mode
that decays at the rate $-\sigma$ and rings at the angular frequency $\omega$ has its root at

$$
z = e^{s/f_s}, \qquad s = \sigma + j\omega = f_s \ln z. \tag{99}
$$

The roots that shape the audio band therefore crowd at $z = 1$. The fourth-order Butterworth high-pass at 20 Hz at
48 kHz has its poles $1.0 \times 10^{-3}$ and $2.4 \times 10^{-3}$ inside the unit circle at angles of a few
milliradians, less than a marker's width on a plot of the whole circle (Figure 74, left). Mapped back by
$s = f_s \ln z$ and divided by $2\pi$, the same poles lie at $-7.7 \pm 18.5j$ Hz and $-18.5 \pm 7.7j$ Hz, on the circle
of radius 20 Hz, the high-pass's four zeros at the origin, and the notch's zeros on the frequency axis at ±50 Hz with its
poles 0.83 Hz to their left, $\sigma/2\pi = -f_0/(2Q)$ (Figure 74, right). The map in hertz shows the digital filter's
own modes: a pole at $s$ rings at $\omega/2\pi$ and decays as $e^{\sigma t}$, so its settling is read off it,
$T_{80} = 4 \ln 10 / \lvert \sigma \rvert$, Eq. (98) for $\sigma = -\pi f_0/Q_p$. It is not the place of the analog
prototype: for a design made by the bilinear transform the prototype's pole $s_a$ maps to
$z = (1 + s_a/2f_s)/(1 - s_a/2f_s)$, not to $e^{s_a/f_s}$, and the two agree only well below $f_s/2$; near $f_s/2$ the
map shows the digital filter as it is. A low-pass's zeros at $z = -1$ map to the frequency $f_s/2$ with $\sigma = 0$,
and a FIR's zeros at $z = 0$ to $\sigma \to -\infty$, off the map. A symmetric FIR's zeros come in pairs $z$ and
$1/z^*$, half of them outside the unit circle, so they appear in the right half-plane without any instability: only
poles decide stability, and only the sections have poles. A FIR of $L$ taps has $L - 1$ zeros, 1022 for 1023 taps, too
many to read among the sections' roots.

Both editors would show the map, since they share the editor (Section 32.5): the gateway adds to each preview the poles
and zeros of the blocks being edited, each with its block, and the page draws them in the s-plane in hertz with a radius
setting and equal axes, or in the z-plane, the FIR's zeros left out or drawn apart. A pole outside the unit circle is
already refused (the design is not stable), so the map serves to read the filter: where each block's roots lie, how
close a notch's poles sit to its zeros, and how slowly a pole near the frequency axis settles. A map of a measured
response, as Tonebench draws it, needs the fit and belongs to the FRA page; Section 34 plans it.

As built in the generator's editor: `genfilter.roots` in the gateway gives the poles and zeros of each preview, and
`frontend/web/polezero.js` draws them under the response plots, in the s-plane with a logarithmic radius from 0.1 Hz to
$f_s/2$ (first), with a linear radius of 100 Hz, 1 kHz or 10 kHz, or in the z-plane, and lists each block's roots as
natural frequency and $Q$ under the map (`interfaces.md`, Sections 25.4 and 25.5). For the fourth-order Butterworth
high-pass at 20 Hz at 48 kHz the gateway's check finds the pole pairs at 20 Hz with $Q$ = 1.3066 and 0.5412, against
$1/(2\sin(\pi/8)) = 1.3066$ and $1/(2\sin(3\pi/8)) = 0.5412$ of the analog prototype, and for the step-invariant
Bessel of order 4 the analog Bessel's $Q$ of 0.5219 and 0.8055 to within $4 \times 10^{-10}$, since its poles are
$e^{pT}$ of the analog poles $p$ and Eq. (99) gives $p$ back exactly. An eighth-order Butterworth low-pass at 20 kHz
shows what Eq. (99) means near $f_s/2$: its prototype's pairs have $Q$ from 0.51 to 2.56, while the digital filter's
poles map to 20.1 to 23.5 kHz with $Q$ from 2.87 to 13.4, the modes its impulse response actually rings with after
the bilinear transform has compressed the band above the corner into the last 4 kHz.

![Figure 74](figures/framework_infilt_polezero.png)

*Figure 74. The poles and zeros of one input filter at 48 kHz (a fourth-order Butterworth high-pass at 20 Hz, an
eighth-order Butterworth low-pass at 20 kHz and a notch at 50 Hz with $Q = 30$). Left, the z-plane: the high-pass's and
the notch's roots lie on top of each other at $z = 1$, the low-pass's zeros at $z = -1$. Right, the same roots mapped by
$s = f_s \ln z$ (Eq. 99) within 70 Hz: the high-pass's poles on a circle of 20 Hz, its zeros at the origin, the notch's
zeros on the frequency axis at ±50 Hz with its poles 0.83 Hz to their left. Drawing:
`scripts_archive/fig_input_filter_kinds.py`.*

### 32.7 The decisions

Table 65 lists the decisions with their cases and consequences. Those of the input filter are open: the user decides which kinds the input takes, the limits, the FRA's correction and the page's form. The map of poles and zeros was built in the generator's editor with the cases marked "built", which the user can change.

*Table 65. The decisions of more kinds of filter on the input, with their cases; the map's cases as built.*

| Decision | Cases | Consequence |
|---|---|---|
| Kinds on the input | All eight of the generator's | The response FIR needs loaded taps and the cost rule of Eq. (96) |
| | The cookbook sections only (peaking, notch, shelves) | Only more sections are needed in the engine |
| | The cookbook sections and the graphic equaliser | As the previous, with up to 31 sections more |
| Sections per channel | 48, as the generator's | A third-octave graphic equaliser, an eighth-order high- and low-pass and the calibration's equaliser fit |
| | 32 | A third-octave graphic equaliser alone does not fit beside the sides |
| FIR taps on the input | 255, as the Gaussian now | Resolution 376 Hz at 48 kHz; the cost as built |
| | 1023 | Resolution 94 Hz at 48 kHz; up to $1.9 \times 10^{9}$ multiply-adds per second on eight channels at 192 kHz |
| | A limit on $P$ of Eq. (96) | Long FIRs where the rate and the channels allow them |
| | A partitioned FFT convolution | Long FIRs at any rate; a packet of delay and more code |
| The FRA's correction on the filtered input | Divided out where $\lvert H \rvert$ lies above a floor, the rest marked | Noise grows as $1/\lvert H \rvert$ (Eq. 97) only up to the floor |
| | Divided out everywhere | A notch's centre cannot be divided |
| | Not divided out once the filter has other kinds than a high- and low-pass | As on the generator: the result is the filter times the device |
| The Filters page | One block list (Figure 72) | One model for the input's and the output's filters; the page's checks rewritten |
| | The sides kept, more blocks below (Figure 73) | The smaller step; two ways of editing on one page |
| The second break after a change | At the 80 dB settling, as now | A sharp notch at a low frequency holds the averaging readers for seconds (Eq. 98) |
| | Capped at a time | The readers start before a slow block has settled |
| The map of poles and zeros | The s-plane in hertz with a radius setting, as Tonebench | Audio-band roots apart from each other; the low-pass's near $f_s/2$ beyond the radius |
| | The z-plane | Every root in view; the audio band's crowded at $z = 1$ |
| | Both, switchable, built: the s-plane with a log radius first, linear radii of 100 Hz, 1 kHz and 10 kHz, the z-plane | Each view at hand; the log radius shows 0.1 Hz to $f_s/2$ at once, at the roots' true angles |
| The FIR's zeros on the map | Left out, built (counted under the map) | The sections' roots readable |
| | Drawn apart or on request | Up to 1022 zeros for 1023 taps |
| The parallel group's zeros | Its poles only, built (said under the map) | No computation of the sum's zeros |
| | The sum's zeros in extended precision | The complete map of the step-invariant Bessel |

## 33. Level sweeps of more quantities

A device behaves differently at different levels. At low levels its noise decides what is read, at high levels its
nonlinearity does, and between them lies the range in which it is used. The level sweep of Section 28.2 steps the test
tone and reads THD+N, THD, the second and third harmonics and the gain at one frequency. Other programs sweep more
against level: Tonebench sweeps THD against the output voltage, the power into a load or the input voltage, and
intermodulation against level [GF1, `README.md`], and ARTA's STEPS sweeps distortion against level [M3, §3.4,
pp. 44–45]. A sweep can also draw the received level itself, whose bend shows compression and clipping, and give
figures read off its curves: the level at a given THD+N, the compression point, the largest level before clipping, the
dynamic range. This section states what the
present sweep lacks (Section 33.1), works out what the wider sweeps measure from one model of a device (Section 33.2),
the axes they can be drawn against (Section 33.3), four designs and the time each takes (Section 33.4), the readings
and the rules that end a sweep (Section 33.5), and the decisions (Section 33.6). The figures and the
numbers come from `scripts_archive/fig_level_sweeps.py`.

### 33.1 What the present sweep measures, and what it lacks

The sweep of Section 28.2 (interface note, Section 21.2) plays tone 0 at one frequency, from a start level to a stop
level in a fixed step, at most 121 levels. For each level it waits a fixed settling time from the moment the command
returns, takes one block of the dwell's length from one raw input, and measures it as the main page measures a
spectrum. Each level's record holds the received level, the gain, THD+N, THD, the second to fifth harmonics and the
SNR. The page plots THD+N, THD, the second and third harmonics and the gain against the generator's level, and the
sweep stops at the first level at which the input clips. With calibration (Section 29) the levels can be read in dBu.

Measured against the sweeps described above, it lacks eight things:

1. the received level drawn as its own curve, with the compression that bends it;
2. a stimulus of two tones, and with it intermodulation against level;
3. an axis other than the generator's level: the received level, the input voltage on a second input, or the power
   into a load;
4. more than one frequency in a run;
5. the filtered input of Section 27;
6. readings taken off the curves;
7. rules other than clipping that end a sweep;
8. the phase of the fundamental against level.

Table 66 lists the quantities a wider sweep can give at each level and which of them the program measures today.

*Table 66. Quantities a level sweep can give at each level, and which of them are measured today.*

| Quantity | Definition | Stimulus | Today |
|---|---|---|---|
| Received level | The fundamental's level on the response input (dBFS, V or dBu) | Tone | In the record, not plotted |
| Gain | Received level minus the generator's level | Tone | Plotted |
| Gain deviation | Gain minus the small-signal gain; $-1$ dB at the compression point (Eq. 101) | Tone | None |
| Phase of the fundamental | Its phase against the tone's own, counted from output frame 0, less $2\pi f \Delta / f_s$ | Tone | None |
| THD+N, THD, harmonics | As Section 28.2: the band less the fundamental's lobe; harmonics 2 to 10 | Tone | THD+N, THD, the 2nd and 3rd plotted; to the 5th in the record |
| SNR | The fundamental over the noise in the band | Tone | In the record |
| Modulation distortion | SMPTE, DIN or AES17: the sidebands of the upper tone over it (Section 21) | Two tones, 4:1 | None |
| Difference-frequency distortion | CCIF $d_2$ and $d_3$ over the two tones (Section 21) | Two tones, 1:1 | None |
| Crosstalk | Another output's line on a second input | Tone on one output | None |

### 33.2 One model gives every curve

The device $y = g x - c x^3 + n$ of Section 28.2, with small-signal gain $g$, cubic coefficient $c$ and white noise
$n$ at its output, shows what each curve is for. Driven by one tone of peak amplitude $A$, its output's fundamental
follows from $x^3 = A^3 (3 \sin \omega t - \sin 3 \omega t)/4$:

$$
B_1 = g A - \tfrac{3}{4} c A^3. \tag{100}
$$

The gain $B_1/A$ falls from $g$ as the level rises. It has fallen by 1 dB, the compression point, when
$B_1/(gA) = 10^{-1/20}$, that is at

$$
A_\mathrm{1dB} = \sqrt{\frac{4g}{3c}\,\big(1 - 10^{-1/20}\big)}. \tag{101}
$$

For $g = 0.5$ and $c = 0.2$, $A_\mathrm{1dB} = \sqrt{3.333 \times 0.10875} = 0.602$ FS, or $-4.41$ dBFS, where the
device puts out 0.268 FS, $-11.43$ dBFS. Figure 75 (a) shows the received level against the generator's level for this
device: a line of slope 1 that bends below its extension near the compression point.

Driven by two tones, each of peak amplitude $a$, at the phases $\alpha = \omega_1 t$ and $\beta = \omega_2 t$, the
cube $(\sin\alpha + \sin\beta)^3$ holds the term
$3 \sin^2\!\alpha \sin\beta = \tfrac{3}{2}\sin\beta - \tfrac{3}{4}\sin(2\alpha + \beta) + \tfrac{3}{4}\sin(2\alpha - \beta)$
and its mirror with $\alpha$ and $\beta$ exchanged. Each tone therefore comes out at $g a - \tfrac{9}{4} c a^3$, and each
third-order product, at $2f_1 - f_2$ and $2f_2 - f_1$, at $\tfrac{3}{4} c a^3$. The difference-frequency distortion
$d_3$ of the CCIF method, the sum of the two products' amplitudes over the sum of the two tones' (Section 21), is then

$$
d_3 = \frac{\tfrac{3}{4} c a^2}{g - \tfrac{9}{4} c a^2}. \tag{102}
$$

At small levels $d_3 = 3 c a^2 / (4g)$ and the third harmonic of one tone of the same amplitude is $c a^2/(4g)$
(Eq. 72), so $d_3$ lies $20 \log_{10} 3 = 9.54$ dB above it; the script's numbers give 9.543 dB at $a = 0.01$ FS. Drawn
against the peak of the two tones together, $A = 2a$, the difference becomes $9.54 - 12.04 = -2.50$ dB, as Figure 75
(b) shows from $-30$ dBFS up. Extended at its slope of 2 dB per dB, the small-signal $d_3$ reaches 1 at the
intercept

$$
a_\mathrm{IP3} = \sqrt{\frac{4g}{3c}}, \qquad
\frac{A_\mathrm{1dB}}{a_\mathrm{IP3}} = \sqrt{1 - 10^{-1/20}} = 0.330. \tag{103}
$$

The ratio is $20 \log_{10} 0.330 = -9.64$ dB. For the example, $a_\mathrm{IP3} = 1.826$ FS per tone, $+5.23$ dBFS. It lies beyond full scale, so it is only an
extrapolation, but it and the compression point are 9.64 dB apart for any cubic device, the rule radio engineers use
to check one against the other.

The noise sets the other end. Below the level where the harmonics and the noise contribute equally, THD+N follows the
noise's share of Eq. (73) and falls by 1 dB per dB; above it, the harmonics rise by 2 dB per dB. In Figure 75 (b) the
least THD+N is $-72.0$ dB at $-28$ dBFS. The dynamic range measured with a $-60$ dBFS tone (Section 21) is

$$
\mathrm{DR} = 60\ \mathrm{dB} - \mathrm{THD{+}N}(-60\ \mathrm{dBFS}) = 10 \log_{10} \frac{g^2}{2 P_N}, \tag{104}
$$

where the second form holds when the harmonics at $-60$ dBFS lie far below the noise, with $P_N$ the noise power in
the band of Eq. (73). For $\sigma = 3 \times 10^{-6}$ FS rms in 20 Hz to 20 kHz at 48 kHz,
$P_N = 9 \times 10^{-12} \times 19\,980 / 24\,000 = 7.49 \times 10^{-12}$ FS², and
$\mathrm{DR} = 10 \log_{10} \big(0.25 / (2 \times 7.49 \times 10^{-12})\big) = 102.2$ dB for $g = 0.5$ (108.2 dB for
$g = 1$). The sweep's own reading at $-60$ dBFS gives 102.3 dB. A sweep that includes $-60$ dBFS thus gives the
dynamic range as one of its readings.

![Figure 75](figures/framework_levels_curves.png)

*Figure 75. One modelled device, $y = 0.5\,x - 0.2\,x^3$ with white noise of $3 \times 10^{-6}$ FS rms at its output,
swept from $-60$ to 0 dBFS in 2 dB steps, each level measured on 0.5 s at 48 kHz by the program's own functions
(`levelsweep.measure_point`, `measure.intermod`). (a) The received level of a 1 kHz tone against the generator's
level, with the small-signal gain extended and the compression point of Eq. (101). (b) THD+N and the third harmonic of
the 1 kHz tone, and the CCIF $d_3$ of two equal tones at 13 and 14 kHz drawn against their combined peak (Eq. 102).
Drawing: `scripts_archive/fig_level_sweeps.py`.*

### 33.3 What the level is drawn against

A sweep sets the generator's level and measures the response, so the generator's level is the natural axis. It reads
in dBFS, or in volts or dBu at the output with the output's calibration $K_\mathrm{out}$ (Section 29). Three other
axes are common, and each needs a measured quantity:

- **The received level** (the device's output voltage), from the response input itself. An amplifier is rated against
  it ("THD+N at 1 W", "at 2 V out").
- **The device's input voltage**, measured on a second input wired to the device's input. This axis holds even when
  the device loads the output, so that the generator's setting is not what reaches the device.
- **The power into a load** $R$, from the received level $L$ (dBFS peak) and the input's calibration $K_\mathrm{in}$
  (V per FS peak, an attenuator included):

$$
P = \frac{\big(K_\mathrm{in}\,10^{L/20}\big)^2}{2R}. \tag{105}
$$

For $K_\mathrm{in} = 1$ V/FS into 8 Ω, 0 dBFS is 62.5 mW; with an attenuator that makes $K_\mathrm{in} = 2$ V/FS,
250 mW. These are conditions of the example, not measured values. A measured axis is drawn only where it rises with
the generator's level, so a level at which the device has folded back is kept in the record but marked.

### 33.4 Four designs, and the time a sweep takes

The chosen design (Figure 76) widens the present sweep in the gateway. The gateway still steps the level and
measures each block with `measure.spectrum`, and with `measure.intermod` for two tones. It plays the two tones as a
multitone source locked to the FFT's bins, so that the products fall on bins and the digital floor stays low (Section
21). As the user decided, each level waits a settling time the user sets, as the present sweep does, so the offset is
paid inside that time. Finding each block from the output index at which the change begins plus the measured offset
$\Delta$ between output and input (Eq. 14) would shorten the sweep (Eq. 106) and stays a later option. The sweep can
read the raw or the filtered input, and a second input for the device's input voltage. No engine code changes.

The design with a schedule (Figure 77) puts the levels into the engine. The stepped sine gets an amplitude for each
step (its schedule holds frequencies only, `engine/src/generator.h`), the gateway sends the schedule once and measures
each block as it arrives, and a stop rule ends the schedule early. The input ring holds 10 s by default
(`--ring-seconds`), so a longer sweep must be measured while it runs. It pays the offset once per sweep instead of once
per level, at the price of engine code and a stepped source of two tones.

The time of a sweep of $N$ levels follows, for each design, from the command's round trip $T_c$, the offset
$\Delta / f_s$, the level's ramp $T_r$, the device's own settling $T_\mathrm{dev}$ and the dwell $T_d$, with the
present sweep's fixed settling time $T_s$:

$$
\begin{aligned}
T_\mathrm{now} &= N\,(T_c + T_s + T_d), \qquad
T_\mathrm{gateway} = N\,(T_c + \Delta/f_s + T_r + T_\mathrm{dev} + T_d), \\
T_\mathrm{schedule} &= \Delta/f_s + N\,(T_r + T_\mathrm{dev} + T_d).
\end{aligned} \tag{106}
$$

With $N = 31$, $T_c = 0.04$ s (the live check's 0.84 s per level, less its 0.3 s settle and 0.5 s dwell, Table 53),
$T_s = 0.3$ s, $\Delta/f_s = 0.15$ s (within the measured 132 to 167 ms, Section 24.1), $T_r = 10$ ms and, as a
condition, $T_\mathrm{dev} = 20$ ms: with a dwell of 0.5 s the three take 26.0 s, 22.3 s and 16.6 s; with a dwell of
0.1 s, whose bins are 10 Hz apart, 13.6 s, 9.9 s and 4.2 s. The offset is the gateway design's main cost once the
dwell is short.

The design with the lock-in (Figure 78) reads each level with demodulators at $f$, $2f$ and $3f$. It is fast and gives
the fundamental's phase, which the spectrum gives only through the offset, but it measures no noise, so it gives no
THD+N, and no intermodulation unless demodulators sit on the products. It is limited to the harmonics and the phase.

The rejected design (Figure 79) steps the generator from the page and reads the meters. The page's timing and the
meters' averaging blur one level into the next.

![Figure 76](figures/framework_levels_gateway.png)

*Figure 76. The chosen design: the gateway steps the level, waits the settling time the user sets, and measures each
level's block from the raw or the filtered input. Drawing: `scripts_archive/fig_level_sweeps.py`.*

![Figure 77](figures/framework_levels_schedule.png)

*Figure 77. An open design: the engine plays a schedule of levels, the gateway measures each block as it arrives, and
a stop rule cuts the schedule. Drawing: `scripts_archive/fig_level_sweeps.py`.*

![Figure 78](figures/framework_levels_lockin.png)

*Figure 78. A limited design: the lock-in's demodulators read the fundamental, its phase and the harmonics at each
level, but no noise. Drawing: `scripts_archive/fig_level_sweeps.py`.*

![Figure 79](figures/framework_levels_page.png)

*Figure 79. The rejected design: the page steps the generator and reads the meters. Drawing:
`scripts_archive/fig_level_sweeps.py`.*

### 33.5 Readings off a sweep, and the rules that end one

A sweep's curves give these readings:

- **The level at a given THD+N**, for example 1 % or $-40$ dB, interpolated linearly in dB between the two levels that
  bracket it. Above the THD+N minimum the curve rises by 2 dB per dB (Eq. 72), so with 1 dB steps the interpolation
  errs little.
- **The compression point**: the level at which the gain has fallen 1 dB below its small-signal value, taken from the
  levels at which the tone stands clear of the noise (Eq. 101).
- **The largest level before the input clips**, as the present sweep stops there.
- **The least THD+N** and the level at which it occurs.
- **The dynamic range** of Eq. (104), when the sweep includes $-60$ dBFS.
- **The intercept point** of Eq. (103), from lines of slope 1 and 3 fitted to the received tone and product levels,
  for a twin-tone sweep.

A sweep ends at the first of these:

- the input clips, as now;
- THD+N passes a limit;
- the gain has fallen by more than a limit;
- a level would exceed an output voltage or power limit set to protect the device, checked before the sweep starts;
- the user cancels.

A sweep can also halve its step near a reading it is looking for, so that the compression point or the level at 1 %
is found to a fraction of a dB without a fine step over the whole range.

### 33.6 Decisions

Table 67 lists each decision with its cases. The user decided the design, the page and the scope of the first build:
the gateway steps the level and waits a settling time the user sets; every level sweep leaves the frequency-response
page for a page of its own, so that the frequency-response page keeps the sweeps of frequency only; and the first
build adds the received level with the readings, two tones and intermodulation, the other axes, the stop rules, the
filtered input and several frequencies per run. The rows marked open remain to be decided.

*Table 67. The decisions of the wider level sweep, with their cases.*

| Decision or setting | Cases | Consequence |
|---|---|---|
| Design | The gateway steps the level (Figure 76), decided | No engine change; the offset paid at each level (Eq. 106) |
| | The engine plays a schedule (Figure 77) | One offset per sweep; a level per step in the stepped sine and a two-tone step |
| | The lock-in reads each level (Figure 78) | Fast, with the phase; no THD+N or IMD |
| Where it lives | A page of its own, with every level sweep, decided | Room for the axes, the readings and several curves; the frequency-response page keeps frequency sweeps only |
| | The frequency-response page's Level sweep, widened | One page for sweeps of frequency and of level |
| Stimuli | A tone, as now, decided | THD+N, harmonics, gain, phase |
| | Two tones: SMPTE, DIN, AES17 modulation distortion, CCIF, decided | Intermodulation against level |
| | A multitone (open) | Total distortion and noise against level |
| Quantities drawn | A chosen set of the rows of Table 66, each in its own plot or overlaid (open) | What the page shows at once |
| The axis | The generator's level (dBFS, V, dBu), decided | No measured axis needed |
| | The received level, the device's input voltage on a second input, or the power into a load (Eq. 105), decided | Ratings as amplifiers are rated; needs the input's calibration or a second input |
| Frequencies | Several per run, decided | A family of curves; the run time times the number of frequencies |
| | One per run, as now | A single curve per quantity |
| Input | Raw or filtered (Section 27), decided | THD+N in the filter's band, for example with the hum removed |
| | Raw, as now | THD+N over the measurement band |
| How a level settles | A fixed time that the user sets, as now, decided | Simple; pays the offset inside the settle |
| | The offset $\Delta$ plus a device settle (Eq. 106) | Shorter sweeps; needs $\Delta$ measured (Section 18) |
| | Repeated until two blocks agree | Follows a slow device; the time per level varies |
| Rules that end a sweep | Clipping, a THD+N limit, a compression limit, an output voltage or power limit, decided | Protects the device and stops where the curve is read |
| | Clipping only, as now | As now |
| Readings | Those of Section 33.5, decided | Shown beside the plots and kept in the CSV |
| Direction | Upwards only (open) | As now |
| | Up and then down (open) | Shows heating and other memory in the device as a gap between the two curves |
| Results | The CSV, as now (open) | Compared outside the program |
| | Kept, with earlier runs drawn over the newest (open) | The comparison the Tonebench analysis ranks first among the gaps |

### 33.7 The checks when it is built

The checks follow the earlier sections' form, printing the value, the reference, the error and the tolerance. Offline,
the stand-ins of `level_sweep_check.py` play the modelled device:

- the received level against Eq. (100) and the compression point against Eq. (101);
- $d_3$ against Eq. (102) and its slope of 2 dB per dB;
- the dynamic range against Eq. (104);
- each axis against Eq. (105);
- each stop rule at the level it should act.

Live, a cable from output to input gives the converters' own curves. A resistive divider into a diode pair, which
compresses, gives a measured compression point to set against one read from a slow stepped sine.

## 34. A map of poles and zeros for measured responses

The map of Section 32.6 shows a designed filter's poles and zeros, which its sections give exactly. A measured
response has no sections: the FRA gives the device's complex response $H_m$ at the frequencies $f_m$, and its poles
and zeros must be found by fitting a model to those values. The map then tells what a Bode plot only hints at: the
natural frequency and $Q$ of a resonance, a corner hidden under a slope, whether a device has more poles than its
slope suggests, and how far a loop's poles sit from the frequency axis. Tonebench draws such a map on its
frequency-response and stepped-sine screens [GF4]. The user asked for one on the FRA page. This section states what
Tonebench does (Section 34.1), the model and its fit (Section 34.2), why a delay must be fitted with it (Section 34.3),
what the data determine and what they do not (Section 34.4), where the fit could run and what the page would show
(Section 34.5), and the decisions, which are the user's (Section 34.6); Section 34.7 lists the checks. Nothing of it is
built. The figures and the numbers come from `scripts_archive/fig_measured_polezero.py`.

### 34.1 Tonebench fits a rational model in s to the measured response

Tonebench fits $H(s) = N(s)/D(s)$, a ratio of polynomials in the Laplace variable $s$, to the measured response by
Levy's linear least squares [MP1] with Sanathanan–Koerner reweighting [MP2], with the frequency normalised by the
geometric mean of the band, and draws the model's roots on the map of [GF4]. Its code chooses this over vector fitting
[MP3] because the filters it measures are of order 2 to 8, where the reweighted linear problem is well conditioned once
the frequency is normalised; and it notes that a pure delay, which no ratio of polynomials represents, comes back as
spurious pairs of poles and zeros unless the delay is restored before the fit [GF5]. The method's papers were not read
here; Sections 34.2 and 34.3 derive what the plan needs and check it on a synthetic response.

### 34.2 The model and its fit

The model is a ratio of polynomials in the normalised variable $s/\omega_0$ behind a delay $T$:

$$
H(s) = e^{-sT}\,\frac{N(s)}{D(s)}, \qquad
N(s) = \sum_{k=0}^{n_b} b_k \left(\frac{s}{\omega_0}\right)^{k}, \qquad
D(s) = 1 + \sum_{k=1}^{n_a} a_k \left(\frac{s}{\omega_0}\right)^{k}, \qquad
\omega_0 = 2\pi\sqrt{f_\mathrm{min} f_\mathrm{max}}, \tag{107}
$$

with $n_b$ and $n_a$ the orders of the numerator and the denominator, the constant term of $D$ fixed at 1 so that the
model is not scaled twice, and $f_\mathrm{min}$ and $f_\mathrm{max}$ the ends of the band fitted. Fitting
$\sum_m w_m \lvert H_m - H(j\omega_m) \rvert^2$ directly is a nonlinear problem in the $a_k$. Levy's step multiplies each
error by $D(j\omega_m)$, which makes it linear in all coefficients:

$$
\min_{b,\,a} \sum_m w_m \left\lvert N(j\omega_m) - H_m\, e^{j\omega_m T} D(j\omega_m) \right\rvert^2, \tag{108}
$$

a real least-squares problem in the $n_b + 1 + n_a$ coefficients once real and imaginary parts are stacked. Its error
is the true error times $\lvert D \rvert$, which weights the band where $\lvert D \rvert$ is large, usually the top. The
Sanathanan–Koerner iteration removes that weight: iteration $i$ solves Eq. (108) with

$$
w_m^{(i)} = \frac{w_m}{\left\lvert D^{(i-1)}(j\omega_m) \right\rvert^2}, \tag{109}
$$

$D^{(i-1)}$ being the previous iteration's denominator ($D^{(0)} = 1$, Levy's problem), so that once the coefficients
settle the error minimised is $\sum_m w_m \lvert H_m e^{j\omega_m T} - N/D \rvert^2$, the true one. The script below runs 12
iterations.

The normalisation is what keeps the problem solvable. Without it the column of $s^k$ holds $(2\pi f_m)^k$, which over
20 Hz to 20 kHz spans from about $10^{2k}$ to $(2\pi \times 20\,000)^k$; with it the columns span
$(f_m/f_0)^k$, at most $(f_\mathrm{max}/f_0)^k = (1000)^{k/2}$ for a band of three decades, $f_0 = \omega_0/2\pi$. The
condition number of the design matrix of Eq. (108) on the synthetic response below, measured by the script, is

$$
\kappa = 3.6 \times 10^{14}\ \text{unnormalised and}\ 5.8 \times 10^{3}\ \text{normalised for } n_b = n_a = 3; \qquad
\kappa = 5.7 \times 10^{24}\ \text{and}\ 4.9 \times 10^{6}\ \text{for } n_b = n_a = 5. \tag{110}
$$

A condition number above $1/\epsilon \approx 4.5 \times 10^{15}$, $\epsilon$ being the 64-bit rounding, leaves no
significant digit in the solution, so the unnormalised fit of order 5 is noise, while the normalised one keeps about
nine digits.

The weights $w_m$ can come from the measurement. For an FRA result with two inputs the coherence $\gamma_m^2$ of each
point is known (`interfaces.md`, Section 13). With an output noise of power $N_m$ beside a signal of power $S_m$,
$\gamma_m^2 = S_m/(S_m + N_m)$, so $(1 - \gamma_m^2)/\gamma_m^2 = N_m/S_m$; the variance of the estimated $H_m$ relative to
$\lvert H_m \rvert^2$ is proportional to that noise-to-signal ratio, and the least-squares weight of each point is its
inverse:

$$
w_m \propto \frac{\gamma_m^2}{\left(1 - \gamma_m^2\right) \lvert H_m \rvert^2}, \tag{111}
$$

the factor $1/\lvert H_m \rvert^2$ making the error relative, so that the response's deep parts count as much as its
peaks. A single-input result has no coherence; there the weights are $1/\lvert H_m \rvert^2$ alone.

### 34.3 A delay must be fitted with the model

What reaches the FRA is the device behind the path's delays. With two inputs the reference and the response pass the
same converters, whose delays cancel in $H_1 = G_{xy}/G_{xx}$; with one input the FRA removes the delay its pilot
estimates (`interfaces.md`, Section 13). Either way a residual delay remains: the device's own, any error of the pilot's estimate, and
a converter's delay that does not cancel. A delay $e^{-sT}$ is not a ratio of polynomials, and a fit that must take it
as part of $N/D$ approximates it as an all-pass, poles on the left and zeros mirrored on the right; the first-order
Padé form $e^{-sT} \approx (1 - sT/2)/(1 + sT/2)$ already puts a zero at $s = +2/T$, at
$2/(2\pi \times 0.25\ \mathrm{ms}) = 1.27$ kHz for $T = 0.25$ ms. The fit therefore takes $T$ as a parameter: Eq. (108) is
solved for each $T$ of a scan, and the $T$ kept is the one of least residual,

$$
T^{*} = \arg\min_{T} r(T), \qquad
r(T) = \sqrt{\frac{1}{M} \sum_{m=1}^{M} \frac{\left\lvert H_m - e^{-j\omega_m T} N_T(j\omega_m)/D_T(j\omega_m) \right\rvert^2}{\lvert H_m \rvert^2}}, \tag{112}
$$

$N_T/D_T$ being the fit for that $T$ and $M$ the number of points; the script scans $T$ over ±1 ms in 81 steps and
refines the best by golden section, about 160 fits in all.

Figure 80 shows a synthetic FRA result: a first-order high-pass at 20 Hz times a resonance at 1 kHz with $Q = 5$, behind
a residual delay of 0.25 ms (12 frames at 48 kHz), at 128 points from 20 Hz to 20 kHz (then the FRA's largest
stepped sine; Section 57 removed that limit), with a complex noise of 1 % of $\lvert H \rvert$ at each point. Taking the delay as part of the device, a fit of
order 3/3 misses the response above 2 kHz by up to 30 dB ($r = 7.7$), puts three zeros in the right half-plane
(a real one at 4.6 kHz and a pair at 1.8 kHz), loses the high-pass's pole for one at −2.0 kHz, and finds the resonance at
995 Hz with $Q = 5.3$. With the delay fitted and the device's own orders, 1/3, the fit finds $T = 0.2500$ ms,
$r = 0.0100$ (the noise put in), the resonance at 999.7 Hz with $Q = 5.005$, and the high-pass's pole at 20.3 Hz with its
zero at −0.23 Hz instead of 0 Hz.

![Figure 80](figures/framework_mpz_fit.png)

*Figure 80. A synthetic FRA result (grey points: a high-pass at 20 Hz times a resonance at 1 kHz with $Q = 5$, behind
0.25 ms, with 1 % noise) fitted by a rational model in $s$. Dashed, the delay taken as part of the device (order 3/3):
the response above 2 kHz is missed and zeros appear in the right half-plane. Solid, the delay fitted with the model
(Eq. 112, order 1/3): the fit follows the points within the noise, and its roots, on the map in the s-plane with a
logarithmic radius as in the filter editor (Section 32.6), lie on the device's poles (squares). Drawing:
`scripts_archive/fig_measured_polezero.py`.*

### 34.4 What the data determine

**The orders.** A fit of higher orders than the device's spends its extra roots where the data do not constrain
them. With the delay fitted, order 3/3 on the same data gives the right poles (999.8 Hz with $Q = 5.004$, 20.3 Hz) but
two extra zeros at −170 kHz and +32 kHz, far beyond the band, and a delay of 0.2462 ms, the zero at +32 kHz taking most
of the rest of the delay ($1/(2\pi \times 32\ \mathrm{kHz}) = 5\ \mu\mathrm{s}$ of lag); its residual, $r = 0.041$, is four times the
noise. The orders are therefore a setting: chosen by the user, or found as the smallest whose residual reaches the
noise, which the coherence of Eq. (111) estimates.

**The band.** A root far outside $f_\mathrm{min}$ to $f_\mathrm{max}$ shapes the response inside it only through a
constant slope, so its place is not determined; the map should show the band and mark the roots outside it. Near the
band's lower edge the same holds in part: the high-pass's pole at 20 Hz and its zero at 0 Hz came out at 20.3 Hz and
−0.23 Hz, because above 20 Hz $(s + 2\pi \times 0.23)/(s + 2\pi \times 20.3)$ differs from $s/(s + 2\pi \times 20)$ by
less than the noise. A converter's roll-off above about $0.4 f_s$ belongs to the path and not to the device; the band
should stop below it.

**The right half-plane.** A stable device has its poles on the left, so a pole on the right is a fault of the fit (too
high an order, an unfitted delay, a band that includes a converter's roll-off) and is flagged. A zero on the right may
be real, a device that is not minimum-phase, or what is left of a delay, as in the dashed fit of Figure 80.

### 34.5 Where the fit runs, and what the page shows

Two places fit: the gateway (Figure 81) and the page (Figure 82). In the gateway, NumPy fits the FRA result as it arrives, or again when the page's
settings change, and sends the model in a message of its own: the roots, the delay, the residual and the fitted curve.
One fit then serves the page, the files and the exports, and the checks run it in Python. In the page, as Tonebench
does, a script beside `fra_math.js` fits the response the page already has, with no message and no gateway code, but
with a second implementation of the fit beside the Python one the checks need.

Either way the FRA page would gain a Model box: the orders, the band, the delay (fitted, or fixed), the weights, and the
readout of the residual and the delay; the fitted curve over the measured one on the Bode plot; and the map of
`polezero.js`, shared with the filter editor (Section 32.6), in the s-plane with a logarithmic radius, the band drawn
as an annulus and the roots outside it dimmed, with each root's natural frequency and $Q$ listed under it. The model
would also be kept with the result in its files, as its coefficients and roots.

![Figure 81](figures/framework_mpz_gateway.png)

*Figure 81. Suggested: the gateway fits the FRA result with NumPy (Eqs. 107 to 112) and sends the model; the FRA page
draws the fit on the Bode plot and the roots with the filter editor's map. Drawing:
`scripts_archive/fig_measured_polezero.py`.*

![Figure 82](figures/framework_mpz_page.png)

*Figure 82. The alternative: the page's script fits the response it holds, as Tonebench does; no new message, but a
second implementation of the fit. Drawing: `scripts_archive/fig_measured_polezero.py`.*

### 34.6 Decisions left to the user

Table 68 lists the decisions with their cases and consequences; none is made.

*Table 68. The decisions of a map of poles and zeros for measured responses, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| Where the fit runs | In the gateway (Figure 81) | One fit for the page, the files and the checks; a message more |
| | In the page (Figure 82) | No gateway code; two implementations |
| Orders | Chosen by the user, each 0 to 8 | The user's model; extra roots where the data are silent when too high |
| | Found: the smallest orders whose residual reaches the noise | Needs a noise estimate; the coherence gives it with two inputs |
| | Found as a start, then the user's | |
| Delay | Fitted with the model (Eq. 112) | Right roots with a residual delay; a scan of about 160 fits |
| | Fixed by the user | One fit; right only if the delay is known |
| | None | Spurious roots on the right with any residual delay (Figure 80) |
| Weights | From the coherence and relative (Eq. 111) | Noisy points count less; needs two inputs |
| | Relative only, $1/\lvert H_m \rvert^2$ | Every point alike |
| Band | The whole result | A converter's roll-off may enter the fit |
| | Chosen by the user, by default up to $0.4 f_s$ | The device's band alone |
| The model's variable | $s$, as the device is analog | Roots in hertz and $Q$ directly |
| | $z$ at the capture rate | Roots as a digital filter's; mapped by Eq. (99) for the map |
| Roots outside the band | Dimmed on the map and listed apart | Undetermined roots seen as such |
| | Not shown | A cleaner map; the model's own roots hidden |
| Which results | Stepped sine (any number of points since Section 57) and swept (the gated response resampled on a log grid) | Every method's result can be fitted |
| | Stepped sine only | The fewest points, the fastest fit |
| The model in the files | Coefficients, roots, delay and residual kept with the result | The model travels with the data |
| | Not kept | Fitted again when a result is opened |

### 34.7 The checks when it is built

The fit against synthetic responses of known roots: the case of Figure 80 (the resonance within 0.1 % in frequency and
$Q$, the delay within a frame, the residual at the noise), higher orders and a band that includes a converter's
roll-off, each with the roots it gives printed beside the device's. Then a loopback through the generator's filter
(Section 31): a peaking section at 1 kHz with $Q = 5$ and +12 dB on the FRA's slot, measured through a cable, whose
poles and zeros are known from the section and Eq. (99) and should come back within the bilinear transform's warping
at 1 kHz, about $(\pi f_0/f_s)^2 = 0.4$ %. Then a real device, a filter or an amplifier, against its own model.

## 35. One distortion measurement for the sweeps of level and of frequency

Distortion is read today by two pieces of code that do not agree. The engine's stepped sine (`engine/src/fra.cpp`,
`fra_stepped_point`) demodulates the response at the fundamental and at harmonics 2 to 5, and the frequency-response
page draws THD and the second to fourth harmonics against frequency from it. The gateway's level sweep and the main
page measure a spectrum (`frontend/scm_client/measure.py`), with harmonics 2 to 10, THD+N and intermodulation. The
user decided that the frequency-response page keeps the sweeps of frequency and that every level sweep moves to a page
of its own (Section 33.6). This section asks whether distortion should leave the engine's response run as well and be
measured once, by code shared by a sweep of level and a sweep of distortion against frequency. Section 35.1 compares
the two measurements, Section 35.2 four places for a shared one, and Section 35.3 lists what moves and the decisions.
The figures and numbers come from `scripts_archive/fig_shared_distortion.py`.

### 35.1 The two measurements differ in the harmonics, the noise and the floor

**The harmonics counted.** The stepped sine takes harmonics 2 to 5, fewer where the fifth lies above $0.49 f_s$
(`engine/src/fra_run.cpp`), and its THD is their root-sum-square. The spectrum takes harmonics 2 to 10 in the
measurement band. For a gently curved device, such as the cubic one of Section 33.2, both give the same THD, since all
its distortion lies in the third harmonic. For a square wave, whose odd harmonics fall as $1/k$, harmonics 7 and 9
hold 17.8 % of the THD's power, so THD to the fifth harmonic reads $-8.21$ dB against $-7.36$ dB to the tenth, 0.85 dB
low. A device that clips reads low in the same way on the frequency-response page.

**The noise.** The stepped sine measures no noise, so it gives no THD+N. Only the spectrum gives THD+N and the SNR.

**The floor of one harmonic.** The spectrum reads a harmonic as the power in its main lobe, $2h + 1$ bins with the
7-term Blackman–Harris window's $h = 7$ (Section 28.2). The stepped sine reads it coherently: it demodulates at the
harmonic's exact frequency, with a Hann window whose noise bandwidth is $B_\mathrm{coh} = 1.5$ bins. Without a
harmonic, each reading is the noise in its bandwidth, so the coherent reading's floor lies lower by

$$
\Delta_\mathrm{floor} = 10 \log_{10} \frac{2h + 1}{B_\mathrm{coh}} = 10 \log_{10} \frac{15}{1.5} = 10.0\ \mathrm{dB}, \tag{113}
$$

or 11.8 dB with a rectangular window over a whole number of periods ($B_\mathrm{coh} = 1$ bin). A check on 200
blocks of 0.5 s at 48 kHz, each a 1 kHz tone of 0.1 FS peak with white noise of $10^{-4}$ FS rms and no distortion,
read the absent third harmonic at $-86.08$ dBc as a lobe sum ($-86.02$ dBc expected from 15 bins of noise) and at
$-96.56$ dBc coherently ($-96.02$ dBc expected from 1.5 bins), 10.5 dB apart
(`scripts_archive/harmonic_floor_check.py`). The difference lies in the method, not in where the code runs. The main
page sums lobes because it finds the tone's frequency in the spectrum and does not know it exactly; the stepped sine
knows the frequency and the phase it plays. The level sweep also knows its tone's frequency, so today it reads
harmonics and THD 10 dB above the floor it could reach. THD+N does not change, since it sums the noise of the whole
band either way. For a harmonic near the noise the coherent method is the better reader; for THD+N the spectrum is the
only one. Both sweeps set the frequency themselves, so a shared measurement can keep the best of each: the harmonics
by coherent demodulation at $k f$, and THD+N, the noise and intermodulation from the spectrum.

**The time.** Moving distortion against frequency out of the engine's stepped sine into a gateway runner costs time,
because the gateway pays a command and a settling time at each frequency. For $N$ frequencies, with the stepped sine's
settle $T_\mathrm{set}$ and dwell $T_\mathrm{dw}$, the offset $\Delta/f_s$, the command's round trip $T_c$ and the
gateway's settle $T_s$ and dwell $T_d$,

$$
T_\mathrm{engine} = \Delta/f_s + N\,(T_\mathrm{set} + T_\mathrm{dw}), \qquad
T_\mathrm{gateway} = N\,(T_c + T_s + T_d). \tag{114}
$$

With $N = 30$, the stepped sine's defaults of 70 ms and 240 ms and $\Delta/f_s = 0.15$ s, $T_\mathrm{engine} =
9.45$ s. The gateway takes 25.2 s with the level sweep's defaults of 300 ms and 500 ms, 17.4 s with a dwell of
240 ms, and 14.4 s with a settle of 200 ms as well, which still covers the measured offset of 132 to 167 ms (Section
24.1). The response itself stays in the engine and stays fast; only distortion against frequency becomes slower. The
engine schedule of Section 33.4, if built later, would step both sweeps in the engine while the measurement stays
shared in the gateway.

### 35.2 Four places for a shared measurement

The first design (Figure 83) puts the whole measurement in the gateway. One function in `measure.py` measures a block
whose frequency is known: the fundamental and harmonics 2 to 10 by coherent demodulation, as `fra_stepped_point` does,
and THD from them; THD+N, the noise and the SNR from the spectrum; intermodulation from `measure.intermod` for two
tones. One runner on the sweep page steps the level, the frequency, or both, and the engine's stepped sine keeps the
response ($H_1$, $H_2$ and the coherence) without its harmonics. The 10 dB of Eq. (113) needs no engine for this: a
coherent reading of a magnitude needs the exact frequency, which the gateway sets, not the phase. But the coherent
demodulation would then be written twice, in C++ for the response and in Python for the harmonics, and the gateway
knows the tone's phase only through the measured offset $\Delta$, so the harmonics' phases would carry its error. It is
limited.

The design with the whole measurement in the engine (Figure 84) shares one C++ function between the stepped sine and
an engine-run schedule of levels and frequencies. It is the fastest, but the level sweep was decided in the gateway
and the main page measures in the gateway, so THD+N and intermodulation would live twice unless `measure.py` moved into
the engine as well. It is limited.

Keeping both, as now (Figure 85), is rejected: the curves of distortion against frequency and against level would
disagree by the harmonics they count and by the noise they include.

The proposed design (Figure 86) splits the work by method rather than by sweep: the engine reads the harmonics, the
gateway reads the noise. The engine already holds a harmonic demodulator twice, in the loop of `fra_stepped_point`
and in the lock-in, whose demodulators each take a generator tone's 64-bit phase at the output index $n - \Delta$ and
demodulate at a harmonic $h$ (`engine/src/lockin.h`). One function, taken out of `fra_stepped_point`, demodulates a
range of input frames of the raw or the filtered input at $k f$ against a generator tone's phase, for $k = 1$ to 10,
with a Hann window or with a mean over a whole number of periods ($B_\mathrm{coh} = 1$ bin, the 11.8 dB of Eq. 113).
The stepped sine calls it as it does now. A new command lets the sweep runner in the gateway ask for it on each
level's or frequency's block, and the main page on its tone while it plays; the engine publishes the fundamental, the
harmonics' levels and phases and THD in one more slot of the results mapping. THD+N, the noise, the SNR and
intermodulation stay in the gateway's spectrum measurement, so each quantity is still computed in one place. The
mapping's directory takes this without moving anything: it lies in a header of 4096 bytes, 64 bytes of header and 64
bytes for each slot, so it has room for $(4096 - 64)/64 = 63$ slots, of which 8 are declared
(`kMaxResultSlots`, `engine/src/results_layout.h`, and `MAX_RESULT_SLOTS`, `frontend/scm_client/layout.py`). A ninth
slot placed after the eighth leaves the others' offsets as they are. It needs the constants that count the slots
raised (`kMaxResultSlots`, `kLiveSlots` in `engine/src/live.h`, `MAX_RESULT_SLOTS`, and what `layout_dump` prints),
the header table of the interface note's Section 10 changed from 8 to 9 entries of 64 bytes, a new result kind (9, the
next free one), a new layout version and the layout check. The lock-in bank itself could read harmonics 1 to 8 without new code, with its
demodulators referenced to the tone, but it would take the bank from the lock-in page, read the raw input only, and
stop at the eighth harmonic.

![Figure 83](figures/framework_dist_gateway.png)

*Figure 83. A limited design: one distortion measurement in the gateway, coherent harmonics with THD+N and
intermodulation from the spectrum, used by one runner that steps the level, the frequency or both; the stepped sine
of the frequency-response run keeps the response only. Drawing: `scripts_archive/fig_shared_distortion.py`.*

![Figure 84](figures/framework_dist_engine.png)

*Figure 84. A limited design: one distortion measurement in the engine, shared by the stepped sine and an
engine-run schedule; the main page keeps its own definitions in the gateway. Drawing:
`scripts_archive/fig_shared_distortion.py`.*

![Figure 85](figures/framework_dist_split.png)

*Figure 85. The rejected design: the stepped sine's harmonics in the engine and the level sweep's in the gateway, two
definitions that disagree. Drawing: `scripts_archive/fig_shared_distortion.py`.*

![Figure 86](figures/framework_dist_method.png)

*Figure 86. The proposed design: the harmonics by one demodulator in the engine, against the tone's exact phase,
shared by the stepped sine and, through a command and one more results slot, by the sweeps; THD+N, the noise and
intermodulation by the gateway's spectrum. Drawing: `scripts_archive/fig_shared_distortion.py`.*

### 35.3 What moves, and the decisions

Table 69 lists each part of the distortion measurement, where it is today and where the proposed design puts it.

*Table 69. The parts of the distortion measurement, today and in the proposed design.*

| Part | Today | Proposed |
|---|---|---|
| Harmonics of the stepped sine | `fra_stepped_point`'s loop over harmonics 2 to 5 (`engine/src/fra.cpp`); rows 6 to 9 of the response result (THD and harmonics 2 to 4) | The loop becomes the engine's shared harmonic demodulator, harmonics 2 to 10; the response run keeps rows 6 to 9, now from it |
| Distortion against frequency | A plot on the frequency-response page; CSV columns `thd_dbc` and `hd2_dbc` to `hd4_dbc` | Kept on the frequency-response page, from the shared demodulator; also a sweep of frequency, with THD+N, on the sweep page |
| Harmonics of a known tone | None for the sweeps; lobes of the spectrum in the gateway | The shared demodulator, asked for by a new command on a range of input frames, published in a ninth results slot |
| THD+N, noise, SNR | `measure.spectrum` | Unchanged, shared by both sweeps |
| Intermodulation | `measure.intermod` | Unchanged, shared by both sweeps |
| Correction for the input filter | The gateway corrects the response result's harmonics by $\lvert H(f) \rvert / \lvert H(kf) \rvert$ (interface note, Section 20.4) | Applied by the sweep page to its harmonics on the filtered input |
| The response result's layout | 10 rows (`kFraRows`, `engine/src/results_layout.h`) | Unchanged |

Table 70 lists the decisions with their cases. The user decided the split by method; that the response result keeps its harmonic rows, which the shared demodulator fills almost for free; a sweeper that steps the level, the frequency or both as a grid, which can in principle also work as a stepped-sine response measurement; a window that the user selects, whole periods by default; and the main page's harmonics from the demodulator later, not in the first build.

*Table 70. The decisions on a shared distortion measurement, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| Where the measurement lives | Split by method: harmonics by the engine's demodulator, THD+N and intermodulation by the gateway's spectrum (Figure 86), decided | Each quantity in one place; one demodulator for the stepped sine and the sweeps; the tone's exact phase; a new command and a ninth results slot; distortion against frequency slower than in the stepped sine (Eq. 114) |
| | All in the gateway (Figure 83) | No engine change; the demodulation written twice; the harmonics' phases through $\Delta$ |
| | All in the engine (Figure 84) | Fastest; THD+N and intermodulation live twice unless the main page's move too |
| | The lock-in bank at harmonics 1 to 8 | No new code; takes the lock-in page's bank, reads the raw input only, stops at the eighth harmonic |
| | Both, as now (Figure 85) | Two curves that disagree |
| The response result's harmonic rows | Kept and filled by the shared demodulator, decided | No change to the response result; the stepped sine's distortion comes almost for free |
| | Removed, with a new layout version | A smaller result; every reader of the layout changes once |
| | Kept and left empty | No layout change; four unused rows |
| How harmonics are read | Coherently where the frequency is known, as lobes otherwise, decided | The lower floor of Eq. (113) in both sweeps; the main page's free-running reading unchanged |
| The demodulator's window | Selectable, a mean over whole periods by default, decided | 1 bin of noise (Eq. 113); Hann (1.5 bins) for any block length |
| | Hann only | As the stepped sine has used |
| The main page's harmonics | From the demodulator while the generator's tone plays, later (decided) | The 10 dB lower floor on the main page too |
| | Lobes, as now | Unchanged |
| | As lobes everywhere | One method; a floor 10 dB higher per harmonic |
| The sweep page's steps | Level, frequency, or both as a grid, in one runner, decided | One runner for every distortion sweep, which can in principle also measure as the stepped sine does; a grid's time is the product of the two counts |
| | Level and frequency as separate modes | Simpler pages; no grid |

## 36. A compiled gateway for small machines without Python

The program runs today as a compiled engine and a Python gateway. That suits a desktop computer, but a small
embedded machine (a single-board computer with a little flash and no Python, or a device where an interpreter and
numerical libraries are not wanted) can run the engine and could serve the pages, yet not the gateway as it stands.
This section measures what the gateway is made of and how much of it depends on Python's libraries. It then names what
replaces each library in a compiled language, and what the engine itself still ties to Windows. It compares three
designs, estimates the size of the work, and leaves the choices to the user. The figures come from
`scripts_archive/fig_gateway_port.py`. Sections 36.1 to 36.6 are the analysis made before the port, kept as written;
every size in them is either measured on the code of that time (stated so) or a condition. Section 36.7 records the
compiled gateway as it was built.

### 36.1 What the gateway is made of

The gateway is 10 419 lines of Python (`wc -l` of `frontend/gateway.py` and `frontend/scm_client/*.py` on main), and
the recorder, a process of its own, adds 472 lines (`frontend/recorder/core.py`, `record.py` and `export.py`).
`gateway.py` alone handles 36 kinds of message from the pages, serves 23 routes (pages, CSV and JSON downloads, the
WebSocket), and polls the engine. Table 71 and Figure 87 group the lines by what they do. Two groups need not be
written again. The engine access (layout, shared memory, readers, results, 889 lines) re-declares in Python what the
engine's headers `shm_layout.h` and `results_layout.h` already define, so a compiled gateway includes those headers.
`scm_client/processing.py` (641 lines) must be written again although the engine computes the main page's scope and
spectrum (interfaces.md, Sections 10 and 11): its scope and spectrum compute the Generator page's preview of the
output, and its spectrogram the main page's. That leaves 9 999 lines to write again.

*Table 71. The gateway's Python by part, in lines (`wc -l` on main), and the part a compiled gateway drops.*

| Part | Modules | Lines | Dropped by a port |
|---|---|---|---|
| Server, state and the pages' services | `gateway.py`, `calibrationweb`, `impedanceweb`, `filesweb`, `datafiles`, `recordings`, `accent` | 5 855 | None |
| Engine access | `layout`, `engine`, `reader`, `results`, `shm`, `atomics` | 889 | All: the engine's headers |
| Measurements and decoding | `measure`, `monitor`, `fra`, `lockin`, `delta`, `levelsweep`, `meters`, `impedance`, `calexport`, `processing` | 2 498 | None: `processing` serves the preview and the spectrogram |
| Filter and calibration designs | `genfilter`, `input_filter`, `calibration` | 1 174 | None |
| Recorder | `recorder/core`, `record`, `export` | 472 | None |
| Total | | 10 888 | 889 |

![Figure 87](figures/framework_port_lines.png)

*Figure 87. The gateway's Python by part (Table 71): the lines a compiled gateway writes again, and those it drops
because the engine's headers already define them. Drawing: `scripts_archive/fig_gateway_port.py`.*

The pages themselves (`frontend/web`, 982 kB, about 13 400 lines of HTML and JavaScript) are not part of the port: they
run in a browser on any other computer or telephone, and a compiled gateway serves the same files and speaks the
same messages (Sections 8, 9 and the later sections of the interface note).

**The gateway's footprint today.** The gateway imports three libraries from outside Python's own: aiohttp (the HTTP
and WebSocket server), numpy (in 22 of its 27 modules) and scipy (in `calibration.py` and `input_filter.py` only). On
this computer the installed packages measure 44 MB for numpy, 121 MB for scipy and about 10 MB for aiohttp with its
helpers (`du -sm` of each package folder). Anaconda's numpy also loads Intel's MKL, 406 MB of libraries here. A
numpy built against OpenBLAS for a small Linux machine is smaller, but that size has not been measured; the point is
that the interpreter and these packages come to tens of megabytes at least, against 1.36 MB for the engine itself
(`engine.exe`, an MSVC Debug build).

### 36.2 What replaces each library

Most of the numerical code is array arithmetic that loops replace one for one: `np.asarray`, `np.abs`, `np.zeros`,
`np.where` and their like account for most of the 781 uses of numpy. The functions that need real code are
few, and Table 72 lists them with what replaces them. The two largest are scipy's bounded least squares, which fits the
calibration's equaliser (Section 29), and the Bessel and Butterworth designs with their corners at $-3$ dB (Section 27),
which need polynomial roots.

*Table 72. The gateway's dependencies and what replaces them in a compiled gateway (C++ named; Rust and Go have their
equivalents).*

| Dependency | Where it is used | Replacement | Size of the work |
|---|---|---|---|
| aiohttp: HTTP, WebSocket, static files, routes | `gateway.py` and the `*web` services | A server library: CivetWeb (MIT licence), Boost.Beast (Boost licence) or uWebSockets (Apache-2.0) | Library; the routes and the dispatch are written again |
| `json` | Every message | nlohmann/json or yyjson (both MIT) | Library |
| `asyncio` tasks and timers | The polls of the engine, the broadcasts | One event loop, or a few threads with timers | Small |
| `np.fft.rfft`, `irfft` | FRA gating, measurements | The engine's `fft.cpp` | None |
| `np.roots` | Pole-zero maps (`genfilter`), the Bessel design, pole radii | Eigenvalues of the companion matrix, or Aberth iterations | About 150 lines |
| `scipy.signal.butter`, `bessel` (`norm="mag"`), `sosfreqz`, `freqz`, `sosfilt`, `lfilter` | `input_filter`, `calibrationweb` | Analog prototypes, the bilinear transform, pairing into sections; responses and filtering are a few loops | About 400 lines |
| `scipy.optimize.brentq` | The corners at $-3$ dB | Brent's method | About 40 lines |
| `scipy.optimize.least_squares` with bounds | The calibration's equaliser fit | A bounded Levenberg-Marquardt method | About 300 lines, checked against scipy's fits |
| `scipy.signal.welch` | `processing` only | Dropped: the engine's spectrum | None |
| `zipfile` | The Files page's exports | miniz (MIT) | Library |
| `subprocess` | Starting the recorder; the accent colours | The recorder as a thread or a compiled process; a fixed palette away from Windows | Small |
| `ctypes` with `kernel32` | Opening the engine's mappings | The engine's own `shm_*` code | None |

### 36.3 What still ties the engine to Windows

The engine is 15 951 lines of C++. The plan kept everything Windows-specific in its own files (Section 11, rule 6), and
a search for compiler-specific code (`__declspec`, MSVC intrinsics, the `_s` functions) outside them finds none. The
files that use Windows come to 1 354 lines: the WASAPI streams and devices (`wasapi_stream`, `wasapi_devices`,
`device_list`, 745 lines), the system effects switch (`wasapi_sysfx`, 137), the shared memory and the engine's folder
(`shm_win`, `shm_access`, `engine_dir`, 161) and the host (`engine_host`, 311). `engine_main.cpp` (2 311 lines) calls
Windows in six places: COM's start three times, one wait, one sleep and the console's stop handler. The portable
files have not yet been compiled on Linux: the ThreadSanitizer build in WSL2 that Section 12 planned has not run
(Section 16), so that compile is the first check of any port. Table 73 lists what Linux needs.

*Table 73. The engine's Windows parts and their Linux counterparts.*

| Windows part | Linux counterpart | Note |
|---|---|---|
| WASAPI capture and render streams, device positions and performance-counter times | ALSA (`snd_pcm` with its hardware time stamps), or a portable layer such as miniaudio or PortAudio | The ingest's rules for times, gaps and repeats (Section 4) were tuned on WASAPI's positions and must be checked again on ALSA's |
| Named file mappings | `shm_open` and `mmap` | Small |
| The performance counter | `clock_gettime(CLOCK_MONOTONIC)` | Small |
| MMCSS thread priority | `SCHED_FIFO` priority | Needs the right to raise priority |
| COM, the console's stop handler | Signal handlers | Small |
| The system effects switch (Section 17), Windows' endpoint volume (Section 29.1), the accent colours | None needed: ALSA has no system effects; the mixer's controls differ per device | Off on Linux |

A small machine also has little memory, and the rings take most of the engine's. A ring of $T$ seconds at the rate
$f_s$ with $C$ channels of $b$ bytes holds

$$
M = T f_s C b, \tag{115}
$$

where $T$ is the ring's length (10 s by default, `--ring-seconds`), $f_s$ the sample rate, $C$ the channels and $b$ the
bytes per sample (4, 32-bit floats). At 48 kHz with two channels, $M = 10 \times 48\,000 \times 2 \times 4 = 3.84$ MB
per ring, and the input, the filtered input and the output make three such rings, 11.5 MB; at 192 kHz one ring is
15.4 MB. On a machine with tens of megabytes to spare, a ring of 2 s at 48 kHz, 0.77 MB, keeps what the pages and the
recorder's pre-roll need.

### 36.4 Three designs

The proposed design (Figure 88) writes the gateway again in a compiled language as a process of its own, beside the
engine as now. It reads the engine's shared memory through the engine's own headers and serves the same pages with
the same messages through a server library. It keeps the engine's real-time threads apart from the network and from
the pages' work, so that a slow page or a crash of the gateway cannot stall the capture, and the Python gateway keeps
working against the same engine while the port proceeds.

The limited design (Figure 89) puts the gateway's work into the engine's process as threads of its own: one program to
install and no second process to start. But the network and the designs then share the process with the capture and
render threads, so a fault in the server takes the measurement down with it, and the engine's rule of no lock and no allocation in
the capture and render threads (Section 11, rule 4) has to hold against much more code.

The rejected design (Figure 90) packs the present Python gateway with its interpreter, numpy, scipy and aiohttp into
one program. It needs no new code, but it carries the tens of megabytes of Section 36.1 and an interpreter that the
target was to do without.

![Figure 88](figures/framework_port_process.png)

*Figure 88. The proposed design: a compiled gateway as its own process beside the engine, reading the shared memory
through the engine's headers and serving the unchanged pages. Drawing: `scripts_archive/fig_gateway_port.py`.*

![Figure 89](figures/framework_port_inside.png)

*Figure 89. The limited design: the gateway's work in the engine's own process. Drawing:
`scripts_archive/fig_gateway_port.py`.*

![Figure 90](figures/framework_port_frozen.png)

*Figure 90. The rejected design: the Python gateway packed with its interpreter and libraries. Drawing:
`scripts_archive/fig_gateway_port.py`.*

**The language.** C++ shares the engine's headers, its FFT and its filters directly, builds with the same tool chain
and gives the smallest program. Rust gives memory safety where the program faces the network and builds easily for
other processors, but the shared-memory layouts must be declared again (or generated from the C headers) and checked
against them. Go writes the server and the state fastest, but its numerical code is the most verbose of the three, the
layouts are declared again, and its programs are larger. The choice is the user's (Table 74).

### 36.5 The size of the work and where the risk lies

The port writes again 9 999 lines of Python (Table 71) and adds the replacements of Table 72, about 900 lines. Python
with numpy is denser than C++: an expression over whole arrays becomes a loop, and an aiohttp handler becomes a
handler of a server library with its own parsing of the message. If the rewritten lines grow by a factor between 1.2
and 1.8, an assumption and not a measurement, the compiled gateway comes to between
$1.2 \times 9\,999 + 900 \approx 12\,900$ and $1.8 \times 9\,999 + 900 \approx 18\,900$ lines, the size of the engine
itself (15 951 lines). The Linux side of the engine (Table 73) adds an ALSA stream layer of roughly the size of the
WASAPI files it replaces (745 lines) and small changes elsewhere.

The risk lies less in the amount than in three places.

1. **The gateway's behaviour.** The pages rely on 36 kinds of message and on the fields of the state message, and most of
   the gateway's checks (`frontend/checks`, 10 214 lines of Python) call the Python gateway's methods directly rather
   than speaking to it over the WebSocket, so they cannot check a compiled gateway as they stand. The end-to-end and
   live checks (`end_to_end_check.py`, `lockin_end_to_end_check.py` and the others) do speak to a running gateway, and
   the page checks (`frontend/checks/*.js`, 4 999 lines) test the pages with stand-ins, so they stay valid. Turning the
   direct checks into checks over the WebSocket, run against both gateways, is the safeguard.
2. **The numerical designs.** The equaliser fit and the Bessel corners must agree with scipy's within a stated
   tolerance. Reference files that the Python code writes on a desktop computer let the compiled code be checked
   against them.
3. **The ALSA streams.** The rules for time stamps, gaps and repeats (Section 4) were found on WASAPI and a few
   devices. On ALSA they must be checked again on the target's interfaces, with the live checks the plan already has.

**An order of work.** First, the contract: a catalogue of every message and state field in the interface note, and the
direct checks turned into checks over the WebSocket. Second, the engine compiled and checked on Linux with POSIX
shared memory and ALSA. Third, the compiled gateway with the scope, the spectrum, the generator and the state, enough
for the main page and the Generator page. Then the other pages one at a time (lock-in, meters, filters, FRA,
impedance, calibration, files, the recorder), each finished when its checks pass against both gateways. Last, the
Python gateway kept for desktop work or retired, as the user decides.

### 36.6 Decisions left to the user

*Table 74. The decisions of a compiled gateway, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| The target | A small Linux machine with ALSA, the pages opened from another device | The design of this section |
| | Windows only, on a small computer | No ALSA work; the port saves only the interpreter's space |
| | A microcontroller without an operating system | Out of this design's reach: the engine needs threads, shared memory and megabytes for its rings (Eq. 115) |
| The design | A compiled gateway as its own process (Figure 88), proposed | The engine stays isolated; the Python gateway works alongside during the port |
| | The gateway inside the engine's process (Figure 89) | One program; the network shares the real-time process |
| The language | C++ | Shares the engine's headers and code; the smallest program |
| | Rust | Memory safety at the network; layouts declared again or generated |
| | Go | The server is quickest to write; numerical code verbose; a larger program |
| The server library (C++) | CivetWeb (MIT), Boost.Beast (Boost licence), uWebSockets (Apache-2.0) | All permissive; they differ in size and in how much the program writes itself |
| The recorder | A thread of the compiled gateway | One process fewer |
| | Its own compiled process, as now in Python | The recording survives a restart of the gateway |
| The Python gateway | Kept for desktop work | Two gateways to keep in step; every change goes into both |
| | Retired once the compiled one passes every check | One gateway; the Python checks become WebSocket checks or are retired with it |
| Windows-only features away from Windows | Off: the system effects switch, the endpoint volume, the accent colours | The pages hide what does not apply |
| How much to port first | Every page | The longest path to a first use |
| | The main page, the generator and the lock-in first | A usable instrument early; the other pages follow |

The user chose the following. The compiled gateway runs as its own process (Figure 88). It is written in C++ in the
engine's plain style, with modern features only where they remove real work. The server library is CivetWeb, and
other libraries are chosen by weight, features and speed rather than by their code style. The checks are a Python
harness on the desktop computer. The goal is to retire the Python gateway entirely. The work is tested on Windows
first; the Linux port of the engine (Table 73) comes later. Every page is ported, and the recorder becomes a compiled
process of its own, as the Python recorder is.

### 36.7 The compiled gateway as built

The compiled gateway lives in `gateway/` on the branch `cpp-gateway`. On the development computer the branch is
checked out in its own work tree, beside the main checkout, so that the main checkout stays usable while the port
proceeds. The port's note (`gateway/PORTING.md`, archived as `scripts_archive/gateway_port/PORTING.md`; the gateway's
current description is `gateway/README.md`) states the rules each part follows; this section records what was built, how it was
checked, and what remains.

**The structure.** The gateway is one process, `gateway.exe`, with the recorder beside it as `recorder.exe`. It
includes the engine's own headers (`shm_layout.h`, `results_layout.h`, `command_ring.h`, `stream_reader.h`), so the
889 lines of engine access in Table 71 were indeed dropped. Two libraries are vendored with their licences under
`gateway/third_party`: CivetWeb 1.16 for HTTP and the WebSocket, and yyjson 0.13.0 for JSON, chosen over nlohmann/json
for its speed and its small size. A stored (uncompressed) ZIP64 writer of 130 lines (`record_zip.cpp`) replaces miniz,
because the Files page's archives hold float32 data that compresses poorly. One lock, `G->mu`, plays the part of Python's
event loop. A command to the engine and a sleep release it, as an `await` does in Python. A spawned task runs on a
thread of its own, holding the lock while it works. The settings are kept as JSON objects in a store whose defaults
come from the gateway's default state (`gateway/src/state_defaults.inc`, first written from the Python gateway's
state message by `make_state_defaults.py`, now maintained by hand as one string literal per line). Each part is declared once in `gateway/src/modules.h` and connected in
`wiring.cpp`. The numerical replacements of Table 72 sit in files of their own: the filter designs with Brent's method
and polynomial roots in `filter_design.cpp`, and the calibration's fit in `calibration_calc.cpp` with
`lsq_trf.cpp`, a port of the path scipy's `least_squares` takes for that fit (the trust-region reflective method with
bounds, the two-point Jacobian, the exact trust-region solver on a thin SVD; BSD-3-Clause, the SciPy developers). The
FFT is the engine's pocketfft.

**The sizes.** The gateway's sources are 28 955 lines of C++ in 70 files (`gateway/src`), and the recorder's own
sources add 992. The gateway's lines are about 3.0 times the 9 527 lines of Python they replace (Table 71 without the
engine access and the recorder), and the recorder's about 2.1 times its 472. Both lie beyond the factor of 1.2 to 1.8
assumed in Section 36.5: Python's array expressions and dictionaries became explicit loops and settings code. The Release build is 2.35 MB for `gateway.exe` and 0.41 MB for `recorder.exe` (MSVC, x64,
without HDF5), against the tens of megabytes of the interpreter and its libraries (Section 36.1). The checks are 8 641
lines of C++ in 15 programs, 4 404 lines of Python in `gateway/tools` that write their reference values, and 11 MB of
reference data under `gateway/checks/data`.

**The checks.** Each part has a check program (`gateway/checks/<part>_check.cpp`) that prints, for every check, the
value, the reference written by the Python code, the error and the tolerance. Table 75 gives the counts on the
combined build. They call the gateway's message handler with a stand-in for the engine and compare the state fields,
the commands sent and the numerical results with the Python gateway's. The live checks of `frontend/checks` start the
gateway through `frontend/checks/gateway_cmd.py`. With the variable `SCM_GATEWAY_BIN` set to `gateway.exe`, the same
live checks run against the compiled gateway, and `SCM_ENGINE_BIN` chooses the engine. `gateway/tools/live_suite.py`
runs thirteen of them in turn against one gateway or the other.

*Table 75. The compiled gateway's check programs and the number of checks each passes on the combined build.*

| Check program | What it compares with the Python gateway | Checks passed |
|---|---|---|
| `main_check` | The main page: scope, spectrum, spectrogram, measurements, state message | 848 |
| `gen_check` | The generator, its sources and the output preview's settings | 1 773 |
| `preview_check` | The Generator page's preview of the output | 462 |
| `filter_check` | The input filter's designs, responses and pole-zero maps | 2 716 |
| `meters_check` | The meters | 87 |
| `lockin_check` | The lock-in and the delta method | 603 |
| `impedance_check` | The impedance page | 1 835 |
| `fra_check` | The FRA page: gating, impulse, margins, group delay | 84 |
| `sweep_check` | The level sweep and the general sweeper | 178 |
| `calibration_check` | Calibration, its files (unknown keys kept) and exports | 152 |
| `eqfit_check` | The equaliser fit and its solver against scipy (17 designs, 3 solver problems) | 119 |
| `files_check` | The Files page: traces, snapshots, lists, archives | 314 |
| `recorder_check` | The recorder against a synthetic engine | all (0 failed) |
| `stop_check` | The Stop route and the shutdown | all |
| `text_check` | Python's float text and the UTF-8 cutting of strings | 27 |

On the live checks, the two gateways give the same results in this session for `counters_reset`,
`input_filter_e2e`, `input_processing` and `sweeper_live`. Both fail the checks that need the room to carry a tone
from the speaker to the microphone (the tone checks of `end_to_end`, `tone_bin_lock`, the lock-in's generator
reference and its PLL, feedback, the delta method, the calibration's tone). Because both gateways fail them in the
same way, the cause is the acoustic path (volume, placement), not the code. `end_to_end` passed in full on the compiled
gateway in an earlier run. The render checks report a refused WebSocket connection on both gateways. The calibration
check's step 4 is treated in the next paragraphs.

**Why the calibration check's sample difference is acceptable.** Step 4 of `calibration_end_to_end_check.py` gives
input 1 a curve (a shelf of 6 dB above 3 kHz, 40 points from 20 Hz to 20 kHz), turns the compensation on, filters the
raw ring with an equaliser it designs itself with Python's `design_equaliser`, and compares the result with the
engine's filtered ring sample by sample, within $10^{-6}$. Against the Python gateway, which designs the same
equaliser, the largest difference is $2.3\times10^{-10}$. Against the compiled gateway it is $4.6\times10^{-5}$ at an
input peak of 0.0214 FS ($3.4\times10^{-5}$ at 0.013 FS in an earlier run). That difference is the difference between
two equalisers that both meet the contract, and it lies where the contract asks nothing, as the following four points
show (the numbers come from `scripts_archive/fig_gateway_eq.py`, at 48 kHz, the rate of the live runs).

1. Both designs meet the same tolerance. Each has two sections (a low shelf and a high shelf), and their largest error
   against the target over the curve's range is 0.0228 dB for Python's and 0.0224 dB for the compiled one, against
   the tolerance $T = 0.1$ dB (interfaces.md, Section 22.2).
2. They differ below the curve's range (Figure 91). Between 20 Hz and 20 kHz, the magnitude of the compiled
   equaliser over Python's lies between $-0.0031$ and $+0.0024$ dB. Below 20 Hz the curve has no points, the target
   tapers to 0 dB by rule, and the design's error is not counted (Section 29); there the two solvers' paths, which
   part at the rounding level (open item 1), leave the low shelf in different places, and the ratio reaches
   $+0.25$ dB at 9 Hz. The compiled low shelf's pole radius is 0.999867, against 0.998812 for Python's.
3. The difference of the impulse responses bounds the difference of the rings. For any input $x$, the two filtered
   signals differ by the convolution of $x$ with the difference of the impulse responses, so

   $$
   |y_\mathrm{c}[n] - y_\mathrm{p}[n]| = \Bigl|\sum_k \bigl(h_\mathrm{c}[k] - h_\mathrm{p}[k]\bigr)\,x[n-k]\Bigr|
   \le \lVert h_\mathrm{c} - h_\mathrm{p} \rVert_1 \max_n |x[n]|, \tag{116}
   $$

   where $h_\mathrm{c}$ and $h_\mathrm{p}$ are the compiled and the Python equaliser's impulse responses and
   $\lVert\cdot\rVert_1$ is the sum of absolute values. Summed over $2^{17}$ samples (the tail of the last 1000
   contributes $8\times10^{-11}$), $\lVert h_\mathrm{c} - h_\mathrm{p} \rVert_1 = 0.0524$. With the run's input peak
   of 0.0214 FS the bound is $0.0524 \times 0.0214 = 1.1\times10^{-3}$, 24 times the observed $4.6\times10^{-5}$.
   The observed value sits well under the bound because the room's input is mostly low-frequency, where the designs
   differ, but not concentrated at 9 Hz: a simulated noise of the same kind (power falling as $1/f$, peak 0.013 FS)
   gives a largest difference of $9.8\times10^{-5}$, and white noise of that peak only $5.5\times10^{-6}$.
4. The compiled filter's starting state decays more slowly than the check assumes. The check skips the frames in
   which a different starting state still shows, choosing $k$ from Python's largest pole radius $r_\mathrm{p}$ so that
   $r_\mathrm{p}^k \le 10^{-9}$, and caps $k$ at half the block: $k = 16\,320$ frames in the run. For the compiled
   design's radius $r_\mathrm{c} = 0.999867$, $r_\mathrm{c}^{16\,320} = 0.115$, so up to 11.5 % of the starting-state
   difference (0.00127 FS before the skip in that run) may remain in the compared frames. It too lies near 1 Hz.

**How the check judges the compiled gateway.** Against the compiled gateway the sample comparison is therefore printed
as information, and a check that holds for any two equalisers meeting the contract judges the engine instead: in
each third-octave band $b$ that lies wholly inside the curve's range, the engine's band gain, measured from the two
rings, against the band gain of the equaliser designed in the check. Each design is within $T$ of one target at
every point of its grid inside the range, so at those points the two magnitudes differ by at most $2T$, and a band's
power gain, a mean of $|H|^2$ weighted by the input's power spectrum $S_x$, keeps that bound:

$$
\left| 10 \log_{10} \frac{\sum_{f \in b} |H_\mathrm{c}(f)|^2\, S_x(f)}{\sum_{f \in b} |H_\mathrm{p}(f)|^2\, S_x(f)} \right|
\le 2T, \tag{117}
$$

where $H_\mathrm{c}$ is the engine's equaliser, whose band gain the check measures as $\sum_{f \in b} S_y(f) /
\sum_{f \in b} S_x(f)$ from the filtered ring's and the raw ring's power spectra (Welch, 16 384 points), and
$H_\mathrm{p}$ the equaliser designed in the check. The bound holds because the left side's ratio is a weighted mean
of $|H_\mathrm{c}|^2 / |H_\mathrm{p}|^2$ with the non-negative weights $|H_\mathrm{p}|^2 S_x$, and a weighted mean lies
between the least and the largest of what it averages. With $T = 0.1$ dB the bound is 0.2 dB, and the check adds
0.01 dB for the measurement, 0.21 dB in all. The measurement itself errs by 0.0005 dB on a simulated run and by
0.0075 dB (in the lowest band, at 25 Hz) on the live run against the Python gateway, where the two equalisers are the
same and the whole difference is measurement. Against the compiled gateway the 29 bands from 25 Hz to 16 kHz differ
by at most 0.0033 dB, and the check passes. The same check runs against the Python gateway, where it passes beside
the sample comparison.

![Figure 91](figures/framework_port_eq.png)

*Figure 91. The compiled gateway's equaliser over the Python gateway's, in dB, for the calibration check's curve at
48 kHz; shaded, the curve's range, inside which Eq. (117) bounds the ratio by twice the tolerance (dashed). Below
20 Hz the target is a rule, not data, and the two designs differ. Drawing: `scripts_archive/fig_gateway_eq.py`.*

**What differs on purpose.** A few behaviours differ from the Python gateway, each because the Python behaviour was
an accident of the language rather than a rule of the contract.

1. A NaN in a message is written as `null`, since JSON has no NaN; the pages already treat both as no value.
2. A page message with a malformed field skips that field instead of setting the page's `request_message` to
   Python's error text.
3. The keys of the state message come in a different order; the pages read them by name.
4. The Stop route marks the stop before it takes the lock, so a stop is never delayed behind a long command.
5. A result of the engine is accepted only when its sequence number is even (the record complete, Section 10 of the
   interface note).

The correction of the delta method's fractional delay on an inverted loopback was found during the port and made in
both gateways.

**Faults of the Python gateway found during the port, now fixed.** Porting the code line by line exposed seven
faults of the Python gateway. Three of them had been ported as is into the compiled gateway. The first six are now
fixed in the Python gateway, and the three shared ones in the compiled gateway too, so both behave alike;
`frontend/checks/gateway_faults_check.py` checks the Python fixes (it fails on the earlier code), and the compiled
gateway's `gen_check` its reference data written again from the fixed Python.

1. The Filters page's plots of the applied design were cached under `id()` of the design object, and Python reuses
   the identity of a freed object, so a new design could be shown with the old design's plots (in one check step an
   order-8 design came with the order-2 plots). Each stored design now carries a serial number, and the cache key uses
   it, as the compiled gateway's did from the start.
2. `filt_seen`, the number of the last filter result read, was not reset when the results mapping closed, so a new
   engine's filter slot was ignored until its count passed the old engine's. Both gateways now reset it there.
3. A channel whose only filter is the Gaussian FIR, applied beside an equaliser on another channel, was switched off:
   the per-channel load switched off any channel without sections, and the Gaussian has none, only a width. Both
   gateways now switch a channel off only when it has neither sections nor a Gaussian width.
4. The generator filter's preview of an odd-order low-pass, and of some odd-order high-passes, was refused. SciPy pairs
   an odd-order filter's roots so that one section has two zeros and one pole and another one zero and two poles, and
   each then carries a root at $z = 0$ that the other cancels; the pole-zero list trimmed such roots only within one
   section, so a pole at $z = 0$ remained, whose natural frequency $|f_s \ln z| / 2\pi$ is infinite and which JSON
   refuses. In both gateways a block's roots at the origin now cancel in pairs, and a root left at the origin, which
   has no image in the $s$-plane, is left out of the natural frequencies. All 408 previews of the high-pass and
   low-pass kinds tried (orders 1 to 8, three corners, 44.1, 48 and 96 kHz) are now answered.
5. `_resolve_tone_freq` read the engine's state record by attribute and by fields that do not exist, so the bin lock
   raised an AttributeError when no input stream was attached. It now takes the rate of the engine's input stream,
   or else of its output stream, from `_input_slot` and `_output_slot`, as the compiled gateway did.
6. The FRA phase stayed as it was after the results mapping closed, so a run that was measuring when the engine went
   away kept the pages' FRA row playing. Both gateways now return it to idle and tell the pages.
7. The held average of `end_to_end` steps now and then; this happens on both gateways, so it lies in the engine or
   the check, not in either gateway. It is not yet traced.

**What remains.** The port is complete page by page, but these items are open.

1. The calibration's equaliser fit agrees with Python's only within Python's own spread. The first compiled solver,
   a bounded Levenberg-Marquardt method, fell into poor local minima (9 biquads where scipy's fit used 2 on a shelf
   of 6 dB above 3 kHz) and was replaced by the port of scipy's method. On three solver problems that both sides
   round alike, the port takes the same number of evaluations and ends at the same point. On the equaliser itself
   the paths part: the fits are ill-conditioned, and at a "taper" start the shelves' frequency and Q have no effect,
   so their gradient entries are rounding noise whose signs set the path. Python's own result moves just as much
   when its residuals are perturbed by 2 units in the last place or its start by $10^{-12}$. `eqfit_check` therefore
   accepts a design whose number of biquads is the reference's or that of one of two perturbed Python runs, and whose
   coefficients lie within ten times the perturbed runs' spread. Of 17 designs, 14 have Python's number of biquads
   and 3 that of a perturbed run. The user accepted the difference this leaves in the calibration live check's
   step 4; the check judges the compiled gateway by Eq. (117) instead (Figure 91).
2. Two message texts of the calibration page differ from Python's. The file's other differences found in review
   (unknown keys dropped on saving, `null` sensitivity fields on a loopback curve, a missing rate written as 0) are
   fixed and checked in `calibration_check`.
3. HDF5 export. The recorder exports HDF5 only when CMake finds the HDF5 C library; it was not installed on the
   development computer, so the build has none. Raw, WAV and RF64 exports work without it.
4. The Files page serves the data folder's recordings and snapshots, but not other files placed there (no page links
   them).
5. The live checks that need a tone heard should be run again on both gateways with a loopback cable or the speaker
   loud enough, and several pages have no live check through a gateway yet. Section 36.8 plans that test.
6. The Linux port: the engine's ALSA streams and POSIX shared memory (Table 73), and the gateway's own Windows code,
   which sits in `#ifdef _WIN32` blocks of eight files (opening the engine's mappings, folders, starting and stopping
   the recorder, the console).
7. Retiring the Python gateway, once these items are closed: removing `frontend/gateway.py` and `scm_client` and
   turning the direct Python checks that call its methods into WebSocket checks or retiring them.

### 36.8 The end-to-end test before the switch

The check programs of Section 36.7 compare the compiled gateway with the Python code on stand-ins and reference
values; only the live checks run it with the real engine, the real interface and the pages. Before the compiled
gateway replaces the Python one, both should pass one end-to-end test on the same engine build, the same interface and
the same setup, run back to back, so that any difference between them is the gateway's. The test runs once the Python
gateway's faults of Section 36.7 are fixed and merged, so that the Python side is the corrected reference.

**The setup.** This session's runs failed every check that needs a tone heard, on both gateways, because the tone
reached the microphone only 3 to 9 dB above the room (Section 36.7). Two setups are possible, and the choice is the
user's:

1. A loopback cable from an output to an input of the interface. The tone then arrives tens of dB above the noise, the
   FRA and impedance checks see a known path, and the room does not enter. It needs an interface with a line input,
   or a cable suited to a combined headset jack.
2. The built-in speaker and microphone, with the volume raised and the microphone close to the speaker. Nothing to
   connect, but the room's noise and reflections stay in the results, and the levels must be set so that the tone
   rises at least 12 dB, the threshold of `end_to_end_check.py`.

**The steps.**

1. Merge the Python fixes into main and the compiled gateway's branch; rebuild the engine and both configurations of
   the compiled gateway from that commit; run all 15 check programs of Table 75.
2. Run the engine's own live checks once (`engine_results_check`, `fra_parallel_check`, `genfilter_live_check`,
   `phase_coherence_check`, `passthrough_live_check`, `volume_live_check`). They talk to the engine directly, so they
   test the build and the setup, not a gateway.
3. Run the 13 live checks through a gateway (`gateway/tools/live_suite.py`) against the Python gateway, then against
   the compiled one, with the same setup, and compare them check by check.
4. Write the missing live checks of Table 76, each starting its gateway through `gateway_cmd.gateway_command()`, and
   run them against both gateways in the same way.
5. Render every page against each gateway in a headless Microsoft Edge with a fresh profile, operate its main
   controls, and compare the screenshots side by side.

The test passes when every check gives the same result on both gateways, and the only differences are those Section
36.7 lists as deliberate. A difference found here is either fixed in the compiled gateway or recorded there with its
reason.

*Table 76. The live checks of the end-to-end test: those that existed and run through a gateway, and those written
for it. "Tone" means the check needs a tone heard (setup 1 or 2 above).*

| Check | What it covers through the gateway | Needs | Result on both gateways |
|---|---|---|---|
| `end_to_end_check` | Scope, spectrum, tone on, moved and off, averaging and hold | Tone | Exists |
| `tone_bin_lock_check` | The tone locked to an FFT bin, its re-snap | Tone | Exists |
| `counters_reset_check` | The streams' counters reset (command 66) | None | Exists |
| `input_processing_check` | Windows' processing of a shared-mode input | None | Exists |
| `input_filter_end_to_end_check` | The input filter in the engine and the filtered ring | None | Exists |
| `delta_end_to_end_check` | The offset Delta measured through the gateway | Tone | Exists |
| `lockin_end_to_end_check` | Lock-in: generator reference, auto-phase, PLL | Tone | Exists |
| `feedback_end_to_end_check` | The feedback controller holding a setpoint | Tone | Exists |
| `calibration_end_to_end_check` | Calibration chain, exports, the equaliser in the engine | Tone | Exists |
| `sweeper_live_check` | The general sweeper, harmonic demodulator and meters' harmonics | Tone | Exists |
| `page_render_check` | The main page drawn and operated in a browser | None | Exists |
| `lockin_page_render_check` | The lock-in page drawn and operated | None | Exists |
| `persistence_render_check` | The scope's persistence picture | None | Exists |
| `fra_live_check` | Stepped and swept sine on the path, the response, `/fra/impulse` and its WAV, two gates, the three FRA CSV exports, the replay to a second page, the sweep's harmonics and their noise floors against the stepped sine's (Section 46) | Tone | 117 checks pass |
| Impedance through the gateway | A run on a known resistor, the result, its CSV and ZMA | A resistor and its wiring | Not written: no resistor in this setup |
| `files_live_check` | Record a few seconds, list it, download raw, zip, WAV and HDF5 (501 without it); a snapshot, its files and zip; every trace CSV; the data folder left as it was | None | Pass |
| `meters_live_check` | Every level against the room and the tone's coherent fundamental, holds and Leq across resets, the interval and the harmonic window, the CSV | Tone | Pass |
| `histogram_live_check` | The histogram of the samples (Section 42): samples counted per second, the sums, the RMS against the meters', the kurtosis against a sine with the room's noise, a range of half the amplitude, Hold, Clear, 4096 bins, refusals, the view off, the gateway's processor time | Tone | 68 checks pass |
| `generator_live_check` | Rows added, converted and removed, a sine and a multitone and a generator filter read back from the output ring, the inputs' rows | None | 82 checks pass |
| `all_pages_render_check` | Every page against each gateway: loads, state filled, header, no script errors; screenshots compared side by side | None | 101 checks pass |

**The test as run.** The engine, the compiled gateway and the Python gateway were built from one commit, with the
Python gateway's faults of Section 36.7 fixed, and the setup was the built-in speaker and microphone. Windows' output
volume stood at 28 %, at which the checks' default tones (from $-36$ to $-20$ dBFS) reached the microphone only 3 to
9 dB above the room. A tone at $-16$ dBFS rose 36 dB above it, so the checks took their tone level as an option
(`--dbfs`; the engine check `--gain-db`) and `gateway/tools/live_suite.py` passed $-16$ dBFS to every check, $-22$ dBFS
to the feedback check, whose $+6$ dB step must stay under its controller's limit of $-14$ dBFS. No threshold was
lowered, and no Windows setting was changed.

All 15 check programs of Table 75 pass. Of the engine's own live checks, five pass; the engine check
(`engine_results_check`) fails its pink-noise and maximum-length-sequence rises and the generator trigger's
correlation, as Windows' noise suppression on the shared microphone input takes out steady noise; this concerns
neither gateway. Through the gateways, the ten functional live checks of Table 76 that existed pass on both, and the
five written for the test pass on both, with the same verdict on every check line. The three render checks that
existed fail on both alike, on "WebSocket connection refused" entries in the browser's log; the new render check,
which opens a page only once the gateway answers, sees none.

**Faults the test found.** A trace's CSV quoted no text, so the meters table's quantity "harmonics: the fundamental,
coherent" made its row one field wider than the header, in both gateways; text fields are now quoted as Python's
`csv` module does (`datafiles.trace_csv`, `files_data.cpp`). The compiled gateway reported a stream's `wav_done` as 1
or null, where the Python gateway reports the fraction written while a WAV export runs; it now does the same. Both
are fixed in both gateways and checked live.

**Remaining differences and open items.**

1. The compiled build here has no HDF5 (Section 36.7, open item 3): `/api/h5` answers 501, a snapshot has no
   `snapshot.h5`, and the Files page says "as CSV" only.
2. The impedance check through a gateway needs a known resistor wired to the interface.

**Settled after the test.** The user decided that a time mismatch at a stream's start is no break in the input: both
gateways now count time mismatches, as discontinuities, only beyond one per stream session (interfaces.md, Section
8.4), and with one mismatch at start-up every page reads "running". WAV downloads are `audio/wav` from both gateways
(the Python gateway's file response had guessed `audio/x-wav`), the type most programs recognise. The Files page's list
of traces names the swept impulse response and the gated response when they exist, as `/api/trace` serves them, in
both gateways. The contract's text now matches both gateways where the checks found it behind: the page's `fra`
message and the five FRA messages to pages (Section 8), the status rule (8.4), the WAV type (8.2), the ten rows of an
FRA result, a run ending in `complete`, `cancelled` or `failed`, and `sweep_s` as the length played (13), a
recording's name (15.5), the Meters page's peak frequency following the main page's band (19.4), and the rows'
refusal texts with the inputs' rows set up but not playing (25.4).

### 36.9 The Python gateway retired

Once both gateways had passed the end-to-end test of Section 36.8, the user retired the Python gateway, so that one
gateway is kept in step with the contract instead of two. The user chose to keep a Python library for the checks, to
build the compiled gateway with presets as the engine is built, and to start both programs with one script.

**What was removed.** `frontend/gateway.py`; its services in `frontend/scm_client` (`calibrationweb`, `filesweb`,
`impedanceweb`, `lockin`, `sweeper`, `recordings`, `datafiles`, `calexport`); the Python recorder, `frontend/recorder`;
and the 16 checks that tested those directly (the 13 that loaded `gateway.py`, the export, recordings and sweep
stand-in checks). Their behaviour is checked by the compiled gateway's check programs (Table 75) and the live checks of
Table 76. In all 33 files and 12 540 lines went; the repository's history keeps them up to commit `eed46f5`, and
The port's note, archived as `scripts_archive/gateway_port/PORTING.md`, names the C++ file that ports each module.

**What stays in Python.** `frontend/scm_client` keeps 17 modules, 4 133 lines: the engine access (`layout`,
`atomics`, `shm`, `engine`, `reader`, `results`) and the reference computations the checks judge results by
(`processing`, `measure`, `monitor`, `input_filter`, `genfilter`, `calibration`, `delta`, `meters`, `fra`,
`impedance`, `accent`). The live checks, the reference checks and the page checks' stand-ins use them; the program
itself does not.

**The reference data maintained.** The scripts that wrote the compiled gateway's reference data by running the
Python gateway (ten in `gateway/tools`) moved to `scripts_archive/gateway_port/reference_tools/`, and the data they
wrote stays in `gateway/checks/data`, maintained with the gateway: a deliberate change of its behaviour updates its
reference data in the same change, by hand or with a script archived with it, and says why. The data is never kept
unchanged at the cost of a wanted change (the user's decision). The two scripts that use only the check library
(`calibration_reference.py`, `eqfit_reference.py`) moved there as well later, with the port's note; the gateway's
current description is `gateway/README.md`.

**Building and starting.** `gateway/CMakePresets.json` builds into `%LOCALAPPDATA%\soundcard-gateway-build\<preset>`
(`msvc-release`, `msvc-debug`), beside the engine's `soundcard-engine-build`. The checks find `gateway.exe` there, or
where `SCM_GATEWAY_BIN` points, and serve the pages of their own checkout (`--web`). `start.ps1` in the repository's
root starts the engine and the gateway in one window, the pages from its own checkout, opens the page once the
gateway answers, and stops both on Ctrl+C or when the window closes; an engine already running is used as it is.

**The contract and the notes.** `interfaces.md` names the compiled gateway as the gateway (Sections 1 and 8) and
`recorder.exe` as the recorder (Section 15.5); later sections that name a Python module of the gateway are left as
written, with Section 8 pointing to the port's note (now archived) for the C++ file. The recording guide moved to
`gateway/recorder/recording_guide.md`. `frontend/README.md` describes the pages, the check library, building and
starting, and the checks that remain.

**Checks after the retirement.** The 15 check programs, the 13 page checks in Node and the Python checks without an
engine pass, and so do the live checks, run on `main` against the presets built from it with the tones at $-16$ dBFS
(the 18 of `live_suite.py`, `passthrough_live_check`, `pages_header_check`, `meters_page_render_check`,
`usability_interactions_check`). `sweeper_live_check` first stopped because it found the engine only through
`SCM_ENGINE_BIN`; it now searches the engine's preset builds as the other checks do. `start.ps1` started both
programs, served the pages of its checkout, and stopped the engine when the gateway ended.

**The render checks' refused connections, explained.** The "WebSocket connection refused" entries that every render
check reported on both gateways (Section 36.8) came from the checks themselves. Edge's launcher hands over to a
browser process of its own, so ending the process a check started left the browser running with its debugging port
(43 such headless browsers had piled up). A later check asking for the same port reached an old browser, read its
log, whose page still called a gateway long gone, and in `generator_render_check` worked on a page that the old browser
had loaded, so the diagram was never drawn. The checks that start Edge now take a free debugging port
(`page_render_check.free_port`) and end every Edge process of their own temporary profile (`stop_edge`); the old
browsers were ended. `generator_render_check` then passes as it stands. `usability_interactions_check` opened the
dialog of source 1, a row that exists only once added since the Generator page's Add and remove buttons (interfaces.md,
Section 25.4); it now adds a row, converts it to a source, checks the dialog and removes the row again.

## 37. The engine and the gateway on Linux

Section 36 set the target of the compiled gateway as a small Linux machine with ALSA, its pages opened from another
device, and left the Linux side of the engine for later (Table 73). A Linux computer is now available for the work: an
x86-64 machine with Ubuntu 24.04, an Intel HDA codec (ALC283) whose jack holds a headset, and PipeWire running as the
desktop's sound server. It has no cable from an output to an input, so the checks that need a tone heard fail there
for want of a loopback, not of the code. This section plans the port as the user decided it (Table 77).

The first check that Section 36 asked for has run. The portable core of the engine (`engine_core`, everything but the
WASAPI streams, the named mappings and the host) and its five check programs were built with gcc 13.3 on that machine
without a change, and all five pass: `core_checks`, `command_checks`, `dsp_checks`, `meters_checks` and `pass_checks`.
The port is therefore the platform layer alone: the audio streams and devices, the shared memory, the clock, the
threads' priority, the console's stop, and the gateway's own Windows code.

### 37.1 One ALSA layer for both modes

The engine opens a stream in one of two modes (Section 17): exclusive, where it owns the device and its format, and
shared, where the operating system mixes it with other programs. ALSA's PCM interface gives both with the same calls.
Opened by the card's own name, `hw:CARD=<card>,DEV=<device>`, a PCM is the card itself, as WASAPI's exclusive mode is.
Opened as `default`, the PCM is PipeWire's ALSA plugin, which hands the samples to PipeWire, as WASAPI's shared mode
hands them to the Windows audio engine. One library, `libasound`, therefore serves both modes, and the layer it needs
is the counterpart of the WASAPI files it replaces (Figure 92).

![Figure 92](figures/framework_linux_alsa.png)

*Figure 92. The chosen design: one ALSA layer, which opens the card itself for exclusive use and PipeWire's ALSA plugin
for shared use. Drawing: `scripts_archive/fig_linux_port.py`.*

A native PipeWire stream (`pw_stream`) fits the desktop best: it can target any of PipeWire's nodes by name, shows in
the desktop's sound settings, and takes PipeWire's own latency settings. It is also a second interface, larger than
ALSA's, whose data arrive in callbacks on PipeWire's own thread, so the engine's capture loop, which waits and reads
in a thread of its own, would be turned inside out (Figure 93). A portable library such as PortAudio or miniaudio
would cover both and other systems as well, but it hands over buffers without the device positions and the
discontinuity flags that the ingest's rules for gaps, repeats and times (Section 4) rely on (Figure 94).

![Figure 93](figures/framework_linux_pipewire.png)

*Figure 93. The limited design: a native PipeWire stream for both modes. Drawing: `scripts_archive/fig_linux_port.py`.*

![Figure 94](figures/framework_linux_portable.png)

*Figure 94. The rejected design: a portable audio library, which hides the positions and discontinuities the ingest
uses. Drawing: `scripts_archive/fig_linux_port.py`.*

While PipeWire uses a card, the card's own PCM is busy and opening it fails. PipeWire suspends a node it has not used
for a few seconds (5 s by default), so a card the desktop is not playing to can be opened exclusively; a card the
desktop holds must be released first, which PipeWire allows through the device reservation protocol on D-Bus
(`org.freedesktop.ReserveDevice1`), as JACK uses it. The first version reports the busy device and leaves the
reservation for later.

### 37.2 Positions and times on ALSA

For every packet the ingest needs the device position of its first frame, the time that frame was captured, in units of
100 ns, and flags for a discontinuity, a silent packet and a doubtful time stamp (Section 4, `ingest_packet`). WASAPI
gives all three with the packet. ALSA gives them as follows.

The position is the count of frames since the stream started, kept by the layer, and it counts the frames that were
lost as well as those read. The ingest does not start a new session at a discontinuity: it takes the frames missing
from the jump of the position and fills them with zeros (Section 4, Eq. (4)), as after a WASAPI discontinuity, whose
device position counts the lost frames too. The layer therefore lets the stream run free: its stop threshold is
ALSA's boundary, so an input read too late is not stopped but overwrites its oldest frames, and the frames available
then exceed the buffer. The layer skips those frames and one period more (`snd_pcm_forward`; the hardware may be
writing the next ones), adds them to the position, and marks the next packet as a discontinuity. A stream that stops
after all (an xrun on a plugin that ignores the stop threshold, a suspend) is prepared and started again, and the
frames lost meanwhile are counted from the time stamps: the gap between the expected time of the next frame and the
first frame after the restart, times the rate.

The time comes from the stream's time stamp. Set to the monotonic clock (`snd_pcm_sw_params_set_tstamp_type` with
`SND_PCM_TSTAMP_TYPE_MONOTONIC`), the PCM's status (`snd_pcm_status`, which reads the hardware pointer anew) gives the
number $a$ of frames available to read and the time $t$ at which the pointer was read, when the newest of those frames
had just been captured. The first of the
$a$ frames was captured $a$ frame periods earlier:

$$
t_0 = t - \frac{a}{f_s}, \tag{118}
$$

where $t_0$ is the capture time of the packet's first frame, $t$ the time stamp, $a$ the frames available at that time
and $f_s$ the sample rate. With $a = 480$ frames at $f_s = 48$ kHz, $t_0 = t - 480/48\,000 = t - 10$ ms.

For an output, the engine needs the play position, the frame the speaker is playing now (Section 18). ALSA's
`snd_pcm_delay` gives the frames $d$ written but not yet played, so

$$
p_\mathrm{play} = w - d, \tag{119}
$$

where $w$ is the count of frames written since the stream started and $d$ the delay, both from the same status. A
render loop that keeps $q$ frames queued writes whenever $d < q$. The output runs free as well, and ALSA silences
each part of the buffer once it has played (the silence size is the boundary): an output that runs dry plays zeros,
not old frames, and its delay falls below zero. The play position of Eq. (119) then runs ahead of $w$, and the loop
records the frames played as silence in the generator's time line (`output_skip`) and moves the write position on by
as many, as on WASAPI. A stream that stops after all is filled and started again, the frames it would have played
meanwhile skipped by time.

The buffer and period follow the engine's settings. Event-driven, the period is `--buffer-ms` (10 ms by default) and
the buffer four periods for an input and three for an output; the render loop keeps the output's buffer full and
wakes when a period has played. Timer-driven, the buffer is `--buffer-ms` (200 ms by default), the period a quarter of
it and at most 10 ms, and the loops sleep the poll interval (2 ms by default); the output keeps `--queue-ms` queued.
The shared PCM is opened in 32-bit float at 48 kHz, PipeWire's default clock rate, with two channels, unless the
stream asks for others; PipeWire converts to its own.

Both times are taken on `CLOCK_MONOTONIC`, converted to 100 ns, so the time rule's tolerances keep their meaning. The
tolerances were tuned on WASAPI's positions (Table 73) and are checked again on ALSA's.

The first runs on the Linux machine opened both streams in all four modes, exclusive and shared, event-driven and
timer-driven, for 4 to 6 s each; both threads ran at real-time priority 80, the engine logged no gap, repeated packet
or time mismatch, and `SIGINT` stopped it with every mapping but the directory removed. The card's PCM offers
`S32_LE`, and ALSA reports 32 significant bits for it under both the standard subformat and `MSBITS_MAX`, refusing
`MSBITS_24`, although its codec lists 16, 20 and 24 bits (`/proc/asound/card0/codec#0`;
`scripts_archive/linux_port/alsa_subformat_probe.c`). The engine labels the stream int32 as ALSA reports it; the
samples convert to the same values either way.

### 37.3 The platform layer

The other Windows parts of the engine have small counterparts (Table 73):

1. **Shared memory.** A named file mapping becomes a POSIX shared-memory object, created with `shm_open` and mapped with
   `mmap`. Windows' names are private to a login session (`Local\scm-…`); `/dev/shm`, where Linux keeps the objects, is
   shared by the machine's users, so the Linux names carry the user's id, `/scm-<uid>-…`, and each user has an engine
   of their own (interfaces.md, Section 27.1). The objects are created for the owner alone (mode 0600) and removed with
   `shm_unlink` when the engine stops. Since an object outlives every process that maps it, the directory's name is
   kept when the engine stops, as a client's handle keeps it on Windows, and the objects of an engine that ended
   without stopping are removed by the next one at its start.
2. **The clock.** The performance counter becomes `CLOCK_MONOTONIC`; the start time in UTC comes from `CLOCK_REALTIME`,
   counted from 1601 as on Windows.
3. **Priority.** MMCSS's "Pro Audio" task becomes `SCHED_FIFO` for the capture and render threads. The user chose to
   allow it through the `audio` group's limit (engine/README.md): members may raise threads to priority 95 and lock
   their memory. The threads take a priority below that limit, so that the kernel's own threads for the sound card's
   interrupts keep theirs; the value is a setting (`--rt-priority`), and its cases are in Table 77. Without the right
   to raise priority, the threads run at normal priority and the engine says so at start.
4. **The console.** `SetConsoleCtrlHandler` becomes handlers for `SIGINT` and `SIGTERM`, which set the same stop flag;
   COM's three start calls fall away.
5. **Devices.** The device list (Section 17.6) lists each card's PCM devices from ALSA's control interface for
   exclusive use, and PipeWire's default once per direction for shared use, with the formats each card's hardware
   accepts.
6. **Windows' processing.** Linux applies no system effects to a PCM, so the raw mode and the effects switch (Section
   17) have nothing to do: their fields stay zero and their commands are refused with a note.
7. **The volume.** The user chose to watch the volume on Linux as on Windows (Section 29.1): ALSA's mixer gives the
   card's own volume for an exclusive stream, and PipeWire's control plugin gives the desktop's volume for a shared
   one, read once a second into the same fields. A card's mixer gives its level in dB; PipeWire's control plugin
   gives none, and its value is the cube root of the linear gain under the plugin's default volume method
   (`ctl_pipewire.c`, `volume_from_linear` and `volume_to_linear` with `VOLUME_METHOD_CUBIC`, PipeWire 1.0.5 [LX1]),
   so the linear gain is $g = v^3$ and the level $L = 20 \log_{10} g = 60 \log_{10} v$ dB, where $v$ is the control's
   value over its range: the slider at $v = 0.40$ is $60 \log_{10} 0.40 = -23.9$ dB.

The engine reaches these through four headers, each with a Windows and a Linux file behind it: `platform.h` (the
names' prefix, the process id, the clocks, sleeping, the console's stop, a stream thread's set-up, UTF-8 for the
endpoints' identifiers; `platform_win.cpp`, `platform_posix.cpp`), `shm.h` (the mappings; `shm_win.cpp`,
`shm_posix.cpp`), `sysfx.h` (the enhancements switch; `wasapi_sysfx.cpp`, and `sysfx_none.cpp`, which refuses every
change) and `audio.h` (the streams and devices under one set of names, `audio_open`, `audio_capture_loop` and so on;
WASAPI, or ALSA in `alsa_stream.cpp`). The settings, readings and device records both audio layers share are in
`stream_types.h`. With these the engine's own files, the host, the directory and the device list, have no
operating-system call left. A check program, `platform_checks` (`engine/diagnostics`), checks the
layer on both systems: the prefix, the clocks against the C library's, a process that runs and one that cannot,
UTF-8 round trips with non-Latin text, identifiers too long for their buffer refused, the shared memory (a new mapping
zero-filled, a name that exists refused, a client's write seen by the creator, the name gone after close), and on
Linux the directory's name kept, a stale object removed while a running process's stays, and the stop signals. All
its checks pass on Windows and on the Linux machine.

### 37.4 The gateway and the recorder

The compiled gateway keeps its Windows code in `#ifdef _WIN32` blocks of eight files (Section 36.7): opening the
engine's mappings, the data folders, starting and stopping the recorder, and the console. Their Linux counterparts are
`shm_open` and `mmap`, the folders under the user's home, `fork` and `exec` for the recorder with `SIGTERM` as its stop,
and signal handlers. CivetWeb and yyjson build on Linux as they are.

Most of those blocks had their POSIX branch from the start, and the gateway, the recorder and the gateway's check
programs built on the Linux machine with gcc 13.3 and HDF5 1.10 without an error. What Linux still lacked was the
recorder's process and its stop, now built as follows (interfaces.md, Section 27.5). The gateway starts the recorder
beside its own program (`/proc/self/exe`) with `posix_spawn`, in a session of its own (`POSIX_SPAWN_SETSID`, so that
the gateway's Ctrl+C does not reach it), with its output in `NAME.log`, no input, and the default signal mask; a
recorder that outlives the gateway's four-second wait for its registration is waited for by a thread, so that it
leaves no zombie. The recorder's stop is `SIGTERM`, which it catches and treats as the named event; the gateway and
`recorder --stop PID` send it only to a process whose status file is in the status folder and whose program is the
recorder (`/proc/PID/comm`), since `SIGTERM` to any other process of the user's would end that one. The status folder
is `soundcard-recorder` in the user's runtime folder (`$XDG_RUNTIME_DIR`, `/run/user/<uid>`), whose contents end with
the user's last session, as the status files name processes that run. The gateway itself blocks `SIGINT` and
`SIGTERM` in all its threads and takes them in one thread of its own, which stops it as Ctrl+C does on Windows, and it
ignores `SIGPIPE`, which a page that went away mid-write would otherwise raise.

The pages are opened from another device. The gateway listens on every network interface by default, as the user
decided, and `--local-only`, a command-line option kept for no later run, keeps it to the machine itself; at start it
prints the addresses where the page is opened (interfaces.md, Section 8.9). The gateway asks for no password, so every
device on the network can open the pages and control the instrument; on a network that is not trusted it is started with
`--local-only` and reached through an SSH tunnel.

### 37.5 Checks on Linux

The engine's five check programs run on Linux already (above). The Python harness that drives the live checks attaches
to the engine's mappings through the check library (`frontend/scm_client`), which opens POSIX objects in `/dev/shm` on
Linux. The render checks start a headless browser: Microsoft Edge on Windows, Google Chrome on the Linux machine.

The check library opens a mapping by name on both systems (`shm.py`; Python's `SharedMemory` adds the leading slash
itself on Linux), takes the directory's name from the user's id (`engine.py`), and loads `libshm_access.so` from the
Linux presets' build trees (`atomics.py`).

The gateway's 15 check programs (`gateway/checks`) were run on both systems. On Windows all pass. On Linux 12 pass in
full, the recorder's among them, which was Windows-only before and now starts a recorder process, stops it with
`SIGTERM` and checks its files (27 checks). Three fail where they compare with the reference data that the Python
gateway wrote on Windows (Section 36.9), not where the gateway's behaviour differs:

- `files_check`, 73 of 316: paths written with `/` where the references have `\`, files written with LF where
  Python wrote CRLF (and file sizes that differ by one byte a line for that reason), and one number in an FRA file,
  24.00907468880581 where the reference has 24.009074688805814, one unit in the last place apart.
- `impedance_check`, 11 of 1835: the same line ends in the saved sets, and Linux's text of a missing file, "[Errno 2]
  No such file or directory", where the references have Windows' "[WinError 2] The system cannot find the file
  specified".
- `eqfit_check`, 1 of 121: a two-shelf fit at 96 kHz ends at a cost of 4.94 where Python's spread allows 18.3 ± 5.24;
  the fit found a better minimum by a different path, as the last-place differences of the system's mathematical
  library lead it.

The check library was then run against the Linux engine with `capture_records_probe.py`
(`engine/diagnostics`, now on both systems), which prints the input's first block records. In all
three modes tried, exclusive event-driven (10 ms and 5 ms periods), exclusive timer-driven and shared event-driven,
the index follows the position with no gap, and the position's advance from record to record agrees with the time
stamps' elapsed time within 3.3 frames event-driven and 28 frames (0.6 ms) timer-driven, against the time rule's
tolerance of 5 ms, 240 frames. Shared through PipeWire the packets are 512 frames, PipeWire's quantum. One thing is
open: exclusive event-driven capture on the HDA card often hands over two periods at once (packets of 960 frames at a
10 ms period, about 460 at 5 ms), so that it wakes about every second period, although the card interrupts every
period (1203 interrupts in about 3 s for the two streams at 5 ms), and waking at half a period changed nothing. No
frame is lost, and the times agree; the latency of event-driven capture is what it costs.

Making these three compare as the system writes (the separator, the line end and the error text taken from the
system, numbers compared within a unit in the last place) is the open step of the checks on Linux.

The Python checks find their programs and folders through one module, `scm_client/programs.py`: the engine, its
tools and the gateway in the preset build folders of each system, the recorder's status folder, and the headless
browser, Edge on Windows and Chrome or Chromium on Linux (`scripts_archive/linux_port/edit_checks_posix.py`).
`input_processing_check.py`, which checks Windows' processing of the input, says on Linux that there is nothing to
check. `layout_dump` builds on both systems, and `layout_check.py` finds the Python layouts equal to the ones gcc
compiles on the Linux machine, 237 comparisons and no difference, as to MSVC's.

The first run of all 35 Python checks on the Linux machine (`run_checks_linux.sh`, both streams shared through
PipeWire, the headset on the jack) ended with 15 passing and 20 failing:

- Passing: the processing, calibration, delta, impedance and input-filter design checks, which need no engine; the
  counters' reset, the FRA run in parallel, the generator and its filters, the input filter end to end, the
  pass-through, the phase coherence and the volume, live; the layout; and the input processing, with nothing to
  check.
- Ten fail where they look for the tone at the input, which needs the loopback this machine lacks: calibration, delta
  and feedback end to end, the engine's results, the FRA, the lock-in end to end, the meters, the sweeper, the tone's
  bin lock, and the end-to-end check. The headset's microphone picks the tone up from its earpiece, at a gain of
  +16.8 dB at 1 kHz in the sweep, which then stopped because the input clipped; the end-to-end check stopped where a
  trigger at 0.99 of full scale, meant never to be reached, did not report itself armed within 3 s, most likely
  because the clipping input reached it. Both are to be run again with a quiet input or a loopback cable.
- Nine render checks timed out on their first navigation. Chrome on Linux asks the desktop's keyring over D-Bus for
  the key of its cookie store before its first request; in an SSH session the keyring is locked, so every request
  waited, while a `data:` page, which needs no cookies, loaded at once. With `--password-store=basic` the page loads
  at once; the checks now start Chrome with it on Linux (`programs.BROWSER_FLAGS`). Run again one at a time, seven of
  the nine pass in full. `page_render_check.py` fails only where it looks for the tone at the input.
  `generator_render_check.py` finds 4 of the diagram's 24 blocks with text wider than the block: Linux has no Segoe
  UI, and Chrome draws the pages in Noto Sans, the font `fc-match "Segoe UI"` names, which is wider. A browser on
  Windows that opens the pages from the Linux machine still draws them in Segoe UI. A fallback font of Segoe UI's
  widths for the pages is open.
- `files_live_check.py` counted the data folder and its `snapshots` folder as left by the run: they did not exist
  before on this machine, the gateway made them, and Delete rightly leaves them. They are still removed when empty,
  but only the run's own files count now, and the check passes.

With these fixes 23 of the 35 Python checks pass on the Linux machine; of the other 12, eleven need the tone at the
input and one is the font.

### 37.6 Setting up a Linux machine

`engine/README.md` lists the steps: the packages to install, the `audio` group and its limit for real-time priority, a
build folder on a larger drive, and the build and check commands.

### 37.7 Decisions

*Table 77. The decisions of the Linux port, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| The audio layer | ALSA for both modes: the card itself for exclusive use, PipeWire's ALSA plugin for shared use. Decided | One library, the counterpart of the WASAPI layer; positions and discontinuities as the ingest needs them |
| | A native PipeWire stream for both modes | The best desktop fit; a second, larger interface whose callbacks turn the capture loop inside out |
| | ALSA first, PipeWire later | ALSA now, a native PipeWire layer planned beside it |
| | A portable library (PortAudio, miniaudio) | Hides positions and discontinuities; rejected |
| Real-time priority | The `audio` group's limit (rtprio 95, memory locked), the engine setting `SCHED_FIFO` itself. Decided | An administrator's step once (engine/README.md); no service involved |
| | RealtimeKit over D-Bus | No administrator's step; a moderate priority under a time budget |
| | Normal priority | Nothing to set up; larger buffers cover the scheduling jitter |
| The threads' priority | 80, below the limit of 95 and above the sound card's interrupt threads (50). As built first | Audio before the rest of the system, interrupts still first |
| | 50, equal to the interrupt threads | Round-robin with them; less jitter for them, more for audio |
| | 95, the limit | The most for audio; any other real-time thread of the user's comes second |
| Opening the pages | Every network interface by default, `--local-only` (a command-line option) for the machine itself; the addresses printed at start. Decided | No password: unless started with `--local-only`, every device on the network can control the instrument |
| | `--host`, listening on the machine itself by default and on the network when asked. As built first | Safe by default; another computer needs the option or a tunnel |
| | An SSH tunnel only | Nothing exposed; each page opened through the tunnel |
| The volume | ALSA's mixer: the card's volume for exclusive streams, PipeWire's for shared ones. Decided | The calibration's warning works on Linux as on Windows |
| | Off on Linux | The volume fields stay unknown |
| Shared mode's device | PipeWire's default sink and source only. As built first | The desktop's sound settings choose the device |
| | Any PipeWire node, by name | Needs PipeWire's node names, from its own interface or the device reservation of Section 37.1 |
| The event-driven buffer | A period of `--buffer-ms` (10 ms by default), four periods for an input and three for an output, kept full. As built first | 30 ms of output queued at the default; a late wake-up of up to two periods is absorbed |
| | Two periods | The least latency; one late wake-up is an underrun or an overrun |
| | Eight periods | More slack for a busy machine; 80 ms of output queued at the default |
| The timer-driven buffer | `--buffer-ms` (200 ms by default), a period of a quarter of it and at most 10 ms, polled every `--poll-ms` (2 ms). As built first, as on WASAPI | The same settings mean the same on both systems |
| | A period of the whole buffer | Fewer interrupts; the position moves in coarser steps on some cards |
| The rate when none is asked for | 48 kHz, PipeWire's default clock rate, for a card and for the shared PCM. As built first | A card opened exclusively runs at 48 kHz unless the stream asks for another rate |
| | The card's highest rate | The most bandwidth by default; more data and other filters |
| The recorder's status folder | `$XDG_RUNTIME_DIR/soundcard-recorder`, else `~/.local/state/soundcard-recorder`. As built first | Emptied at the user's last logout, as the status files name processes that run |
| | `~/soundcard-recorder` | Visible in the home folder; status files of ended recorders stay until removed |

### 37.8 The test machine's input and its gains at +66 dB

On the Linux test machine the input clipped at ordinary levels with a headset in the jack, which looked like a gain
far too high. The engine's conversion is not the cause: a card's 32-bit samples with 24 valid bits are scaled by
$2^{-31}$ (`sample.cpp`), so full scale is reported as it is. The card's mixer was read, without changing it.

**Two gains at their maximum.** `Mic Boost` stood at 3 of 3 steps, $+36$ dB, and `Capture` at 63 of 63, $+30$ dB: $+66$
dB in all. PipeWire held the input's route at 100 %, which on this card puts both controls at their top; the engine
only reads `Capture` (for the volume fields of Section 37.7) and sets neither.

**Neither gain is analog on this path.** The codec (Realtek ALC283, read from `/proc/asound/card*/codec#0`) feeds the
capture stream from converter node 0x11 alone, whose only input is pin 0x12. The BIOS describes that pin as a fixed
internal microphone with a digital connection (`Pin Default 0x90a60120: [Fixed] Mic at Int`, `Conn = Digital`), a
digital microphone, which delivers samples rather than a voltage. `Mic Boost` is that pin's input amplifier and
`Capture` the converter's, so on this path both multiply numbers: they raise the microphone's signal and its own noise
alike and gain no signal-to-noise ratio, while they spend the headroom. Their right setting here is 0 dB (`Mic Boost`
0, `Capture` at its 0 dB step, 23 of 63).

**The headset's microphone is not recorded.** The jack's analog pins (0x18, 0x19, 0x1a) are marked not connected
(`[N/A]`, `Pin Default 0x411111f0`), and the analog converter (0x08) and its mixer (0x23) are muted. Probed again with
the headset reseated, the plug is detected (`Front Headphone Jack` on), so the contact is sound. The machine is an
Intel NUC7i7BNH (codec subsystem 0x8086:0x2068), whose product briefs list a front headphone and microphone jack and
front dual-array microphones [LX2]. Its BIOS declares only the jack's headphone output (pin 0x21, `[Jack] HP Out at Ext
Front`) and the front digital microphones (pin 0x12), and the driver's own setup lists one input, `Mic=0x12`. So with
the headset in, the engine records the front microphones. The kernel declares the headset pin and switches the combo
jack's mode for later NUCs that have the same omission, the NUC 8 Rugged and the NUC 10 [LX3], but has no entry for this
board; the HD-Audio driver's `alc283-headset` model declares a headset microphone pin on this codec [LX4], set by the
module option `snd-hda-intel model=alc283-headset` and a restart. That is a change of the system, the user's to make.

**After the driver option.** With `model=alc283-headset` set and the machine restarted, the driver's own pin table
(`/sys/class/sound/hwC0D0/driver_pin_configs`) declares pin 0x19 as `0x04a110f0`, an external microphone jack; the
codec's description in `/proc` still prints the BIOS value for the pin, because the driver does not write its
declaration back into the codec. The driver's setup now lists two inputs, `Internal Mic=0x12` and `Mic=0x19`, and the
controls are named after them:

| Control | Node | What it is | Kind | Read |
|---|---|---|---|---|
| `Internal Mic Boost` | 0x12, the front digital microphones' pin | the pin's input amplifier on a digital stream | digital | 0 of 3, 0 dB |
| `Mic Boost` | 0x19, the headset microphone's pin | the pin's input amplifier, ahead of the converter | analog | 3 of 3, $+36$ dB |
| `Capture` | 0x11, the converter of the digital microphones | the converter's input amplifier | digital on this path | 63 of 63, $+30$ dB |

The headset's path runs from pin 0x19 through the mixer 0x23 (its input from 0x19 unmuted) to the converter 0x08,
whose input amplifier holds the same value as 0x11's, 0x3f: the driver moves the recording to the converter of the
microphone in use and carries `Capture` across. Whether a converter's input amplifier acts before or after the
conversion the HD-Audio specification leaves to the codec, so on the headset's path the kind of `Capture` is not known.
With the headset plugged in, `Mic Jack` is on, and PipeWire's input routes are `analog-input-mic` ("Microphone",
available, in use) and `analog-input-internal-mic` ("Internal Microphone", not available): the driver and PipeWire
switch between the microphones by the jack's detection. The route in use reports `volumeBase` 0.000501, which is
$20 \log_{10}(0.000501) = -66.0$ dB: PipeWire's 100 % is again $+66$ dB in all, $+36$ dB of it analog, and its volume
0.000501 puts both controls at 0 dB. Whether the headset's microphone gives a signal with this headset's wiring (CTIA or
OMTP), and at what level, has not been measured yet.

**What it means for a control in the program.** A gain worth using is an analog one ahead of the converter, such as the
boost of an analog microphone pin; a gain after it, or any gain on a digital microphone, only scales the samples and
belongs at 0 dB. A card's mixer does not say which kind a control is in general; on an HD-Audio codec the pin's default
configuration (its connection, `Digital` or not) and the node a control sits on tell it. Section 37.9 describes
how the engine uses this information to show and set the input's gain.

### 37.9 The input's gains and the choice of microphone

Every level the program reports is the signal after the input's gains. On the test machine $+66$ dB of input gain
went unreported (Section 37.8). The Input panel now shows those gains and lets the user set eligible controls,
select the input, and map the channels from the browser.

**Design decisions and current behavior.**

1. A digital gain stays at 0 dB: it scales the samples and their noise alike and spends the headroom. An analog gain
   ahead of the converter is real gain, and the program uses it and offers it.
2. In Linux shared mode PipeWire owns the route's gain. Its base volume (`volumeBase`) provides the reference
   for 0 dB. In exclusive mode the engine writes the card's mixer directly.
3. When the program closes the input it leaves the gains as it set them.
4. The Input fold has a **Gain and microphone…** button that opens a non-modal dialog. The fold shows the
   microphone and known total gain on a line inside the panel. Its collapsed summary adds the known gain.
5. Declaring a missing microphone pin is a step of setting up the machine, once (`engine/README.md`, Linux setup step
   4), not a control of the program: it needs root and a restart.
6. The program is written for machines whose firmware describes their inputs correctly. A machine's own fault, such
   as the test machine's undeclared pin (Section 37.8), is fixed on that machine and shapes nothing in the program:
   no workaround, no special case, no default chosen for it.
7. The engine uses separate processes to reach PipeWire. It reads the source and routes with `pw-dump`, selects
   a route with `pw-cli`, and sets volume with WirePlumber's `wpctl`.
8. The engine displays controls of unknown kind with their readback. It leaves them as found when it controls
   the mixer directly and offers them alongside the analog controls wherever they are independently writable.
9. On Windows the endpoint's level (interfaces, Section 22.1) is shown in the same dialog. If Windows reports a
   software-only level, shared capture sets it to 0 dB. Hardware-backed levels can add gain ($+16.25$ dB on the
   Windows test computer). Their position relative to the ADC is unspecified, so they are offered as unknown and
   changed only on request.
10. The channel mapping applies to everything that reads the input: the scope, the meters, the recorder, the lock-in
    and the frequency response's reference and measured channels.

**What the engine reads.** For a card opened directly, the engine lists the mixer's elements that act on capture (a
capture volume, or a volume with capture channels, as the boosts have), with each one's range in steps and in dB, its
step size and its value. On an HD-Audio card it reads each control's kind from the codec's description
(`/proc/asound/card<n>/codec#<m>`), where each control is listed under the node it acts on:

| Node of the control | Kind |
|---|---|
| a pin whose default configuration says `Conn = Digital` | digital |
| a pin with an analog connection (`1/8`, `Other Analog`, and the like) | analog |
| a mixer or selector whose inputs are analog pins only | analog |
| a mixer or selector whose inputs are digital pins only | digital |
| a converter (`Audio Input`) whose every input leads to digital pins | digital |
| a converter with an analog input | unknown: the HD-Audio specification leaves it to the codec whether the converter's input amplifier acts before or after the conversion |
| any control of a card that is not HD-Audio (a USB device, for instance) | unknown |

The microphone in use comes from the card's jack controls (`Mic Jack` and the like) in exclusive mode and from
the route of the source linked to the engine's capture stream in PipeWire shared mode. On the test machine this
gives `Internal Mic Boost` digital, `Mic Boost` analog, and `Capture` digital with the front microphones and
unknown with the headset (Section 37.8). On Windows the engine reads the selected endpoint's level and uses
its reported hardware support to identify the software-only case.

**What the engine sets.** In Linux exclusive mode, opening the input, detecting a card or microphone change,
or pressing **Refresh** sets known digital controls to their nearest available step to 0 dB. The engine reads
back every capture channel. The analog and unknown controls with dB information can be set independently.
On Windows, opening or refreshing a shared input applies the same unity policy to software-only endpoint
gain. Exclusive capture bypasses that gain. Periodic readback reports digital gains whose unity setting
cannot be confirmed.

In Linux shared mode, opening the input, changing the source or route, or pressing **Refresh** targets the
linear route volume $v = \min(1, v_0 \cdot 10^{G/20})$, with base volume $v_0$ and $G$ the sum in dB of the
measured non-digital mixer gains on the active path, including controls of unknown kind. `wpctl` takes
the cube root of $v$ on its user scale. PipeWire distributes the requested gain among the card's controls.
The dialog separates the combined PipeWire route gain from the mixer readbacks. The route is active but
excluded from the mixer sum. Digital verification covers only identified active stages. The Gain and microphone information box reports digital verification and unknown active stages.
The Scope input panel shows peak, sine-referenced RMS and peak headroom from the latest 250 ms of
mapped capture before filtering, independently of the trigger and hold. The capture writer counts selected
samples at either int16 rail or at absolute amplitude ≥ 0.99999 FS for other formats, until a counter reset
or stream reopen. These counts indicate digital overload risk and cannot detect upstream analog compression.
The generator suppresses frequency and spectral peak estimates on constant output. Floating dialogs stay
within the viewport when their contents or the window change size. The engine reports known digital gains on the active path and
reported PipeWire software gains when their unity setting cannot be confirmed. A manual route-gain request must read back as requested and keep the
known digital and reported software gains at unity. If either check fails, the engine rejects the request
and attempts to restore the previous volume of the same route (Figure 95).

![Figure 95](figures/framework_input_gains.png)

*Figure 95. The Linux gain-control design. Exclusive mode offers individual analog and unknown mixer controls. Shared mode offers the combined PipeWire route gain and shows the individual mixer readbacks. The engine checks the digital gain in both modes. Drawing: `scripts_archive/fig_input_controls.py`.*

Writing the card's mixer in shared mode as well would be simpler, but PipeWire puts its own route volume back at its
next volume change, route change or restart (Figure 96). Setting the gains in exclusive mode only, with a warning in
shared mode, avoids the conflict and leaves the shared input at PipeWire's 100 %, $+66$ dB on the test machine
(Figure 97). PipeWire's library linked into the engine would reach the base volume and the routes exactly, but it is
a second audio interface beside ALSA and a new package to build against (Figure 98). Working the base volume out from
the mixer's ranges needs no PipeWire interface, but it guesses how PipeWire splits a volume among its controls and
gives no choice of route (Figure 99).

![Figure 96](figures/framework_input_behind.png)

*Figure 96. Set aside: the card's mixer written behind PipeWire, which puts its own route volume back. Drawing: `scripts_archive/fig_input_controls.py`.*

![Figure 97](figures/framework_input_exclusive.png)

*Figure 97. The limited design: the gains set in exclusive mode only, the shared input left at PipeWire's volume with a warning. Drawing: `scripts_archive/fig_input_controls.py`.*

![Figure 98](figures/framework_input_pwlib.png)

*Figure 98. The limited design: PipeWire's library in the engine, exact but a second audio interface. Drawing: `scripts_archive/fig_input_controls.py`.*

![Figure 99](figures/framework_input_guess.png)

*Figure 99. Set aside: PipeWire's base volume worked out from the card's mixer, which guesses PipeWire's rule and offers no choice of route. Drawing: `scripts_archive/fig_input_controls.py`.*

**The choice of microphone.** In Linux shared mode the dialog lists the routes of the source linked to the
engine. It allows selection among the available routes and reads back which one is active. Linux exclusive
mode opens the selected ALSA capture device and follows the driver's jack selection. On Windows the Input
panel selects the capture endpoint, and the dialog shows that endpoint's name and gain.

**The choice of channels.** A headset's microphone is one channel on a two-channel stream, and the front microphones
are two. The engine maps the stream's channels to In 1 and In 2 before anything else reads them: left and right as
now, left on both, right on both, or swapped. Everything after it, the scope, the meters, the recorder, the lock-in
and the frequency response, sees In 1 and In 2 as mapped (Figure 100). The mapping is kept across input reopens
during the engine run. The first packet after a mapping change starts a new analysis piece. Streams with a
channel count other than two keep their device order. The capture thread stores the map it applied in each
stereo block record, and the filtered stream copies that metadata. The recording sidecar reports the map at
its first frame in `channel_map` and lists the known spans in `channel_map_segments` when it finishes.
This covers pre-roll and changes during recording. The recorder leaves spans with unavailable block metadata
unlabelled. See [the recording sidecar contract](interfaces.md#155-the-recorder-process-and-what-it-offers-the-gateway-and-the-page).
Figure 101 illustrates the separate display-only proposal.

![Figure 100](figures/framework_input_map.png)

*Figure 100. The chosen design: the channels mapped once, at the input, for every reader. Drawing: `scripts_archive/fig_input_controls.py`.*

![Figure 101](figures/framework_input_mapview.png)

*Figure 101. Set aside: the channels mapped for the display only. Drawing: `scripts_archive/fig_input_controls.py`.*

**The commands and the contract.** Code 67 refreshes the controls and reapplies the digital gain policy.
Code 68 sets and reads back gain. Code 69 selects the PipeWire microphone route. Code 75 maps the stereo
channels. The engine publishes the controls in a separate mapping, and the gateway exposes them in
`input_controls`. See [interfaces, Section 28](interfaces.md#28-the-inputs-controls).

**Verification.** On the Ubuntu test machine, exclusive capture reset `Internal Mic Boost` from +12 dB to
0 dB and read back a changed analog `Mic Boost` step. In shared mode, a combined gain change from about
+54 to +42 dB moved `Mic Boost` from +24 to +12 dB at unity software gain. A +49 dB request introduced
software gain and was rejected. The previous +54 dB route gain was read back after rollback. The headset
route was available and was selected. PipeWire reported the internal microphone unavailable, and the engine
refused that request.

On Windows, the Surface microphone was reopened by endpoint identifier in exclusive mode. Its +16.25 dB
hardware-backed endpoint level was read back as unknown kind. A software-only Windows endpoint remains a
hardware check.

**Choosing the microphone by software on the test machine.** Its two microphones are never available together:
the HD-Audio driver switches between them by the jack (its automatic microphone switching, which gives the mixer no
input selector), and PipeWire's route for the internal microphone is marked not available while the jack's microphone
is plugged in. With the engine running shared and the headset plugged in, the internal microphone's route was forced
with `pw-cli set-param <device> Route '{ index: 0, device: 0, save: false }'`. PipeWire accepted it and applied that
route's gains (`Internal Mic Boost` $+36$ dB, `Mic Boost` 0 dB), but the converter that recorded stayed the
headset's, 0x08 (stream tag 1; 0x11 stayed at 0): the sound still came from the headset, now without its analog
boost, under the label "Internal Microphone". WirePlumber also moved the engine's capture stream from the
microphone source to the output's monitor (`alsa_output…analog-stereo`), so that the engine recorded its own
playback. The engine first reported its PipeWire source as unreadable and took the microphone from the card's jacks;
it now tells this state as its own (source status 7, interfaces Section 28.3). Run again with that change, the
dialog showed, within one five-second rereading of PipeWire, the microphone as "the monitor of Built-in Audio Analog
Stereo, not a microphone", no card gains and no total, and the message that PipeWire records the output's playback for
the program. Setting the headset's route back restored its gains and the stream's link to the microphone source, and
the controls followed at the next rereading, about 2 s later, without **Refresh**: "Microphone", $+66$ dB. Until that
rereading, the dialog shows the mixer's new values under the route read last. So on this machine a route alone cannot
choose the
microphone, and the engine is right to refuse a route that PipeWire marks not available. Choosing either microphone
whatever the jack says would need the driver's automatic switching off (the hint `auto_mic=no`, a setting of the
machine made once with root), which gives the card an input selector, and engine support for that selector; neither
is built. The engine regression checks cover all four
stereo mappings against published samples. The recorder checks verify sidecar maps for pre-roll, changes
within a recording, and filtered capture. The frontend check verifies the dialog and its messages against
a stand-in gateway state.

## 38. A package to redistribute

The program has so far been built and started from its source tree: the engine and the gateway from their own build
folders, and `start.ps1` to start them. Someone who only wants to use it should be able to download one archive,
unpack it anywhere and start it, with nothing to build and nothing else to install. This section describes that
package for Windows and Linux: what it holds, how a small launcher starts and stops the two programs, what had to
change so that the programs run outside the source tree, what keeps every path and name of the build computer out of
them, and how the package is checked. The work is on the branch `packaging`; the decisions were the user's: a native
launcher that passes the programs' messages and every way of stopping on to both of them, and HDF5 linked in
statically.

### 38.1 What the package holds

The package is one folder, packed as a zip archive on Windows and a gzipped tar archive on Linux, named
`soundcardlab-<version>-<system>`. The version is the project's (0.1.0) followed by the commit it was built from, as
`git describe` gives it, so that a report can be traced to its source. Table 78 lists the folder.

*Table 78. The package's folder, with the sizes of the build of the commit 45992cb (Windows: MSVC 14.52; Linux: GCC
13.3 on Ubuntu 24.04, stripped).*

| Path | What it is | Windows | Linux |
|---|---|---|---|
| `soundcardlab` (`.exe`) | The launcher (Section 38.2) | 0.21 MB | 0.23 MB |
| `bin/engine` | The engine | 0.78 MB | 1.09 MB |
| `bin/gateway` | The gateway, with HDF5 and zlib linked in | 5.44 MB | 8.39 MB |
| `bin/recorder` | The recorder, which the gateway starts | 0.64 MB | 2.02 MB |
| `web/` | The pages, their fonts and icons (`frontend/web`) | 1.4 MB | 1.4 MB |
| `licenses/` | The licences (Section 38.4) | | |
| `README.txt`, `VERSION` | How to start and stop it, where data goes; the version | | |
| The archive | | 3.6 MB | 5.5 MB |

The root `CMakeLists.txt` builds the engine, the gateway and the launcher as one project and installs this folder;
CMake's packager (CPack) packs it. The engine and the gateway keep their own builds for development, unchanged.

### 38.2 Starting and stopping

The engine and the gateway are two processes on purpose (Section 36.4), so a package needs something that starts both,
opens the page, and stops both together. Three designs were weighed. The chosen design (Figure 102) is a small
launcher program, `soundcardlab`, that does what `start.ps1` does. The limited design (Figure 103) keeps scripts only: a
command file calling `start.ps1` on Windows and a shell script on Linux; it needs no new code, but PowerShell's
execution policy can refuse the script on a managed computer, and a script cannot pass the console's events on as
reliably. The rejected design (Figure 104) lets the gateway start the engine as its child; it gives one program to
run, but couples the two processes that the design keeps apart, so that the gateway's failure would stop the
measurement.

![Figure 102](figures/framework_package_launcher.png)

*Figure 102. The chosen design: the launcher starts the engine and the gateway in its console, opens the page, and
stops both together. Drawing: `scripts_archive/fig_package.py`.*

![Figure 103](figures/framework_package_scripts.png)

*Figure 103. The limited design: start scripts only. Drawing: `scripts_archive/fig_package.py`.*

![Figure 104](figures/framework_package_gateway.png)

*Figure 104. The rejected design: the gateway starts the engine as its child. Drawing:
`scripts_archive/fig_package.py`.*

**The launcher** (`launcher/launcher.cpp`) finds the engine and the gateway in `bin/` beside it, starts the engine
(unless one already runs, which it finds through the engine's own directory mapping and then uses and leaves running,
as `start.ps1` does), starts the gateway with the pages in `web/`, waits until the page answers and opens it in the
default browser. Its options are those of `start.ps1`: `--port`, `--local-only`, `--host`, `--shared`, `--no-browser`, and
`--engine-arg` for any option of the engine. The user asked for two things, and the launcher is built around them.

1. **The programs' messages are passed on.** The engine and the gateway write to the launcher's own console or
   terminal: they are started with its standard handles, so their lines show as when each is started by hand, and a
   redirection of the launcher's output takes theirs as well.
2. **Every way of stopping reaches both programs**, and each then stops as on its own Ctrl+C: the engine ramps its
   output down and puts back the audio settings it changed, and the gateway closes its pages. A program still running
   10 s later is ended outright.
   - Windows: the three programs share one console, so Ctrl+C and the closing of the window reach each of them; the
     launcher only waits. When one program ends by itself, the launcher sends Ctrl+C to the console's programs. A job
     object ends both programs outright if the launcher itself is ended without stopping them (from Task Manager), so
     that none is left behind.
   - Linux: the engine and the gateway run in process groups of their own, so that the terminal's signals (Ctrl+C's
     SIGINT, SIGHUP when the terminal closes, SIGQUIT) reach the launcher alone, which sends each program SIGINT,
     the signal both stop on. The kernel sends each SIGTERM if the launcher ends without stopping them.

**Closing a console window on Windows.** Windows ends a process as soon as its console handler returns from the close
event, so until now closing the window of `start.ps1`, or of the engine, ended the engine before it had ramped its
output down and put back the enhancements setting. The engine's and the gateway's handlers (`engine/src/platform_win.cpp`,
`gateway/src/main.cpp`) now wait in that case, and the process ends when the program has stopped by itself (Windows
still ends it after its time-out of about 5 s). Windows gives the close event to the console's programs one after
another, so the gateway may stop before the launcher's turn; the launcher then says that the gateway has stopped and
stops the engine too, which ends the same way.

### 38.3 Runtimes, libraries and the build computer's traces

**The runtimes are linked in.** On Windows the package's programs use the static C and C++ runtime (`/MT`), so that
they need no Visual C++ Redistributable: they depend only on libraries that come with Windows (kernel32, advapi32,
shell32, ole32, avrt and ws2_32, as `dumpbin /dependents` lists them). On Linux the C++ runtime is linked in (`-static-libstdc++
-static-libgcc`), and glibc and ALSA's `libasound.so.2` stay shared, as every distribution has them. A Linux package
then runs on distributions whose glibc is at least that of its build: the build on Ubuntu 24.04 asks for glibc 2.38
(the newest symbol version its programs use), so it does not run on Ubuntu 22.04 (glibc 2.35).

**HDF5 is linked in statically**, as the user decided. Neither system had a static HDF5 built with the package's
runtime, so `packaging/build_deps_windows.cmd` and `packaging/build_deps_linux.sh` build zlib 1.3.1 and HDF5 1.14.6
from their source releases (checked against their SHA-256 sums), as static libraries with only what the gateway uses:
HDF5's C library and its deflate filter, without the high-level, C++, Fortran and Java libraries, the tools, the tests
and the examples. On Windows they use the static runtime; on Linux they are position-independent, so that they link
into the distribution's position-independent programs.

**No path or name of the build computer goes into the programs.** A package carries its programs to other people,
and a path compiled into them, such as the build folder under the builder's user folder, gives away the builder's
user name and folders. Four sources of such text were found and closed.

1. The gateway took the source tree's `frontend/web` as its default folder for the pages. It now looks for `web/`
   beside its executable and one folder up (the package's `bin/gateway` beside `web/`), and compiles in the source
   tree's folder only in a developer's build (`GATEWAY_SOURCE_WEB`, off in a package).
2. HDF5 names its source files in its error messages (`__FILE__`). The dependency scripts trim these to paths relative
   to the source tree (MSVC's `/d1trimfile`, GCC's `-ffile-prefix-map`).
3. HDF5 compiles its build settings into the library (`H5build_settings.c`): the installation folder, the build
   folder, the compiler flags, and on Linux the host's name. The scripts leave out HDF5's embedded library information
   and scrub this file after configuring and before compiling (`packaging/scrub_build_settings.cmake`): the folders
   become `<deps>`, and the user and host fields are emptied.
4. The check programs, which are not part of the package, keep the source tree's folder for the pages.

Before the third step the Windows gateway held 53 strings with the builder's user folder and the Linux gateway 20;
after it, a search of every file in both unpacked archives for the build folders, the user's name and the computer's
name finds none.

### 38.4 Licences

The package's `licenses/` folder holds the licence of every component the programs contain, with an index
(`licenses/README.txt`): CivetWeb and yyjson (MIT), pocketfft (3-clause BSD), the code ported from SciPy and NumPy
(3-clause BSD: the filter designs, the bounded least-squares fit and other numerical routines), the Selawik font (SIL
Open Font License 1.1, the release's unmodified files) and the icon font (MIT), HDF5 (its BSD-style licence, in two
files) and zlib. The static Microsoft runtime and GCC's runtime under its Runtime Library Exception ask for no notice.

The program itself is under the MIT licence, as the user chose, with the copyright line "2026 soundcardlab
project": the `LICENSE` file at the repository's root, which the build puts into the package as
`licenses/soundcardlab-LICENSE.txt`. MIT fits every component above, since each of their licences lets a program that
contains them be licensed as its authors choose, on condition that the components' notices go with it, which the
`licenses/` folder does; none of them asks for the program's sources or for a licence like its own. The parts that
need no notice are named in the index for the record: the MD5 code of L. Peter Deutsch (a zlib-style licence that only
appreciates an acknowledgement) and the SHA-1 code of Steve Reid (public domain) that CivetWeb compiles in for the
WebSocket handshake, and the spectrogram's colour maps, which their authors released under CC0. The ASIO build of the
engine stays off in a package: with the Steinberg SDK under its GPLv3 option that build would have to be distributed
under GPLv3, which the MIT code allows but the package as a whole would then carry.

### 38.5 Building a package

On Windows, with Visual Studio's C++ tools, CMake and Ninja, `packaging\build_deps_windows.cmd` once (zlib and HDF5
into `%USERPROFILE%\soundcard-deps`), then `packaging\build_package_windows.cmd`, which builds with the root preset
`package-windows` into `%USERPROFILE%\soundcard-package-build\windows` and writes the zip there. On Linux, with a C++
compiler, CMake, Ninja, pkg-config and ALSA's headers, `packaging/build_deps_linux.sh` once, then
`packaging/build_package_linux.sh` (preset `package-linux`, into `~/soundcard-package-build/linux`). The new build and
dependency folders are in the user's folder, not in `%LOCALAPPDATA%`, where folders a program of this desktop app
creates are visible to that app alone. `BUILDING.md` at the repository's root gives these steps with the development
builds and the checks that need no sound card; it and this section name the same scripts and folders, and a change to
the scripts changes both.

### 38.6 How the package is checked

`packaging/package_check_windows.py` and `packaging/package_check_linux.py` take an archive, unpack it into a folder
whose path holds spaces and letters beyond ASCII (`Paket prüfung ü`), check its layout, its licences, the version the
launcher reports and, on Linux, that the programs need no C++ runtime, HDF5 or zlib of the system. Then they start the
launcher three times, each time with the engine in shared mode and the page on its own port, check that the page
answers with the package's `index.html` and that one engine and one gateway run from the package's `bin/`, and stop it
in one of three ways: by Ctrl+C (on Linux SIGINT to the launcher's process group, as a terminal sends it), by closing
the console window (on Linux SIGHUP, as a closing terminal sends it), and by ending the gateway outright. Each way must
end the launcher within 20 s, leave no program of the package running, and let the engine stop as on its own Ctrl+C
(it prints `stopped`) and, but for the third way, the gateway too (it logs `gateway stopped`).

Both checks pass in full on both systems, the program's licence included (Section 38.4). On Windows the three ways
took 3.5 to 5.9 s from the start of the launcher to its end; on Linux 1.2 to 2.2 s. All 17 check programs of the
gateway pass on the package build of each system, with its static runtime and static HDF5.

**The Linux pipeline from a clean start.** The Linux steps of `BUILDING.md` were run as written on the test machine
(Ubuntu 24.04, GCC 13.3), from a fresh clone of the commit b45d814, with the sources, the dependencies, the builds and
the logs all on a USB drive (`~/soundcard-deps` a link to an empty folder there, so that nothing was reused).
`packaging/build_deps_linux.sh` downloaded zlib and HDF5, matched both SHA-256 sums and built them in 65 s;
`packaging/build_package_linux.sh` built the programs and wrote `soundcardlab-0.1.0-b45d814-linux-x86_64.tar.gz`
(5.5 MB) in 109 s, with the version clean of uncommitted changes and no warning. None of the archive's 64 files holds
a folder of the build machine, the drive's mount point or the host's name: HDF5's source names read
`hdf5-1.14.6/src/H5A.c`, so the trimming holds through the linked folder. `packaging/package_check_linux.py` then
passed in full, and so did the 17 check programs of the gateway. One detail of running on a shared test machine: the
package check and `recorder_check` refuse to run while another engine runs there, as they must, and waited for an
engine left by another program.

### 38.7 What remains

1. **The licence in the sources.** The program is under MIT (Section 38.4); the source files carry no licence line
   of their own, which MIT does not require, the `LICENSE` file at the root covering them.
2. **Builds in CI.** A workflow on GitHub can build both archives on every tagged commit, run the check programs
   (the live checks need a sound card and stay a manual step) and attach the archives to a release. A Linux build in
   an older distribution (Ubuntu 22.04, glibc 2.35) would widen the systems the package runs on.
3. **Code signing on Windows.** Unsigned programs from the internet meet SmartScreen's warning on their first start;
   the README says how to pass it. An Authenticode signature removes it.
4. **Installers.** A `.deb` package from the same install rules, an installer for Windows, and an arm64 build for
   small boards, as the user needs them.
5. **The name.** The user named the program soundcardlab: the launcher, the archives and the licence file carry it.
   The folders the programs keep their data and status in (`soundcard-recordings`, `soundcard-recorder`,
   `soundcard-engine`) keep their names, so that users' data stays where it is.

## 39. Radio reception below about 100 kHz, an idea for later

The user has set this idea aside for later: nothing in this section is planned for building now. It records what an
audio interface can receive as a radio, what others do with one, and what the program would need, so that the idea can
be taken up again without searching anew.

An audio interface that samples at 96 or 192 kHz digitises whatever reaches its input up to nearly half that rate.
With a wire or a loop on the input it is therefore a direct-sampling receiver for the very-low-frequency band (VLF,
3 to 30 kHz) and the lower part of the low-frequency band (LF, 30 to 300 kHz). Listeners use it so: to follow the
ionosphere's response to solar flares through the navy's VLF transmitters [R4, R5], to hear the alternator station SAQ
[R2, R6, R7], and to decode the time signals on 60 and 77.5 kHz [R1]. The computer's side of such a receiver is
mostly built in the program, as Figure 105 shows; what is missing is the antenna's front end, which is hardware, and
a few readers.

![Figure 105](figures/framework_radio_direct.png)

*Figure 105. Direct sampling, the route that fits the program: an antenna with its protection and preselector outside
the program, the interface's input and converter, whose decimation filter is fixed digital hardware in the chip, then
the input filter (software the user controls) and the spectrum, the spectrogram and the recorder; the lock-in reads the
unfiltered samples. The zoom spectrum and a log of band power over hours are not built. Drawing:
`scripts_archive/fig_radio_routes.py`.*

### 39.1 How high an interface reaches on its own

The highest frequency the interface passes unchanged is set by the decimation filter in its converter, fixed digital
hardware in the chip (Table 47). If that filter is flat up to a fraction $\alpha$ of the sample rate $f_s$, the highest
station received directly lies at

$$
f_\mathrm{max} = \alpha\, f_s , \tag{120}
$$

and a station at the frequency $f$ needs $f_s \ge f/\alpha$. For the Scarlett 2i2's CS5381 at 48 kHz, $\alpha = 0.47$
within 0.1 dB [S4, p. 7] (Section 26). With that value Eq. (120) gives
$f_\mathrm{max} = 0.47 \times 48\ \mathrm{kHz} = 22.6$ kHz at 48 kHz, $0.47 \times 96\ \mathrm{kHz} = 45.1$ kHz at
96 kHz and $0.47 \times 192\ \mathrm{kHz} = 90.2$ kHz at 192 kHz. The rates that the sources chose agree with it. SAQ
on 17.2 kHz needs $f_s \ge 17.2\ \mathrm{kHz}/0.47 = 36.6$ kHz, and DL4YHF received it at 44.1 kHz [R2]. NAA on
24.0 kHz needs $f_s \ge 24.0\ \mathrm{kHz}/0.47 = 51.1$ kHz, and Schneider bought a 96 kHz interface because a 44 kHz
card could not reach the station [R5]. DCF77 on 77.5 kHz needs $f_s \ge 77.5\ \mathrm{kHz}/0.47 = 164.9$ kHz, and
Spectrum Lab decodes it with the antenna on the sound card's input at 192 kS/s [R1].

The value of $\alpha$ is one chip's figure at 48 kHz, and the top rate need not keep it. The Scarlett 2i2 at 192 kHz
was measured 0.45 dB down at 50 kHz and more than 5 dB down near 78 kHz (Table 46), well below the 90.2 kHz of
Eq. (120), so at the top rate the measured response, not Eq. (120), sets the limit. A loss of a few decibels does not
by itself stop a station: it lowers the station and the antenna's noise alike, and it costs signal-to-noise ratio only
where the interface's own noise, added after the loss, is the larger.

Table 79 lists the stations that the sources receive, with the rate that Eq. (120) asks for. Which of them are strong
enough depends on where the receiver is and on the time of day.

*Table 79. Stations received with a sound card, and the sample rate each needs by Eq. (120) with $\alpha = 0.47$.*

| Station | Frequency | What it serves | $f/\alpha$; lowest common rate | Received by |
|---|---|---|---|---|
| SAQ, the alternator station in Sweden | 17.2 kHz [R7] | Morse from an Alexanderson alternator, on occasional transmissions such as the one in [R7] | 36.6 kHz; 44.1 kHz | A wire into the microphone input at 44.1 kHz, with Spectrum Lab [R2]; 5 m of wire into the line input, with SM6LKM's program [R6] |
| NPM, NAA, NLK and NML, transmitters of the US Navy | 21.4, 24.0, 24.8 and 25.2 kHz [R4] | Sudden ionospheric disturbances from solar flares, seen in the power received [R4, R5] | 45.5 to 53.6 kHz; 48 kHz for NPM, 96 kHz for the others | Two loops into a sound card, with the band 23.6 to 24.4 kHz for NAA [R4]; one loop at 96 kHz [R5] |
| MSF (United Kingdom) and WWVB (United States) | 60.0 kHz [R1; R10, §2] | Time code; WWVB also keys its carrier's phase [R10, §2.1] | 127.7 kHz; 192 kHz | MSF decoded with the antenna on the input at 192 kS/s; Spectrum Lab has no WWVB decoder [R1] |
| DCF77 (Germany) | 77.5 kHz [R1] | Time code | 164.9 kHz; 192 kHz | Decoded with the antenna on the input at 192 kS/s [R1]; the Scarlett 2i2 is more than 5 dB down there at 192 kHz (Table 46) |
| Beacons near 137 kHz; long-wave broadcasting, such as 198 kHz | 137 to 198 kHz [R3; R8] | Beacons [R8], the slow coherent mode EbNaut [R3, §2], and broadcast carriers as frequency references [R3, §4] | above 192 kHz | Downconversion ahead of the interface (Section 39.3) [R8] |

### 39.2 What a station looks like to the program

The readers that are built show a station in three ways. The spectrum and the spectrogram show it as a line or a band;
the input filter of Section 27, software the user controls, can remove the mains hum and the audio band below the
stations with a high-pass, so that the display's range is spent on them. The recorder keeps the samples at the full
rate for later analysis. The lock-in, with its own reference set to the station's frequency, follows a carrier's
amplitude and phase against time on its strip chart (Section 22), from the unfiltered samples.

Few of these stations offer the steady carrier that the lock-in needs. The time stations key their carriers every
second [R1], and WWVB also inverts its carrier's phase by $180^\circ$ to send a binary one [R10, §2.1, p. 2], so the
lock-in's amplitude drops and its phase jumps with the code. The monitors of sudden ionospheric disturbances therefore
read the power in a band around each station, 800 Hz wide for NAA in [R4], and follow it against time. The program has
no such reading over a day: the Meters page's trend plot keeps an hour in the browser, and nothing is logged to disk
over hours (Table 41). A zoom spectrum, which would resolve one station finely without a long transform of the whole
band, is not built either (Table 29).

### 39.3 Stations above the converter's band

A station above the converter's band has to be moved down before the interface sees it (Figure 106). A mixer
multiplies the antenna's signal by a local oscillator at $f_\mathrm{LO}$, and a station at $f_\mathrm{RF}$ appears at
the intermediate frequency

$$
f_\mathrm{IF} = f_\mathrm{RF} - f_\mathrm{LO} . \tag{121}
$$

Koehler's receiver takes its oscillator from a 10 MHz crystal divided by 64, $f_\mathrm{LO} = 156.25$ kHz, and puts a
beacon on 137.781 kHz at $f_\mathrm{IF} = 137.781\ \mathrm{kHz} - 156.250\ \mathrm{kHz} = -18.469$ kHz, within the band
of any interface [R8]. The sign matters. A single mixer gives a real signal at 18.469 kHz, and a station on the other
side of the oscillator, at $156.250\ \mathrm{kHz} + 18.469\ \mathrm{kHz} = 174.719$ kHz, lands on the same frequency.
A quadrature mixer, as in the SoftRock receivers, gives the in-phase and quadrature parts I and Q on two channels, and
the complex spectrum of the pair tells the two sides apart over $\pm f_s/2$ around the oscillator [R9]. The program
treats its channels separately and has no complex spectrum of a pair; that reader would be the program's part of this
route.

![Figure 106](figures/framework_radio_downconvert.png)

*Figure 106. Downconversion, for stations above the converter's band: a quadrature mixer and a local oscillator outside
the program put the station into the audio band as I and Q on two inputs (Eq. 121), and the converter's decimation
filter, fixed digital hardware in the chip, follows as before; the complex spectrum of the pair is not built. Drawing:
`scripts_archive/fig_radio_routes.py`.*

### 39.4 The antenna and the clock

The front ends in the sources are simple. DL4YHF put some metres of wire on the microphone input, with an LC
preselector across it and two diodes to protect it [R2]. GM3YEH used 5 m of wire on the line input and saw the input
overloaded with a longer one [R6]. The monitors of the ionosphere use loops: two, for both polarisations, in [R4], and
an AM loop retuned near 25 kHz in [R5]. A short wire acts as a small capacitance $C_\mathrm{a}$ in series with the
voltage that the field induces in it, so the interface's input resistance $R_\mathrm{in}$ makes with it a high-pass
whose corner lies at

$$
f_\mathrm{c} = \frac{1}{2\pi R_\mathrm{in} C_\mathrm{a}} . \tag{122}
$$

For a station at 24 kHz to lie above the corner, the line input's $R_\mathrm{in} = 60$ kΩ (Table 46) needs
$C_\mathrm{a} > 1/(2\pi \times 60\ \mathrm{k\Omega} \times 24\ \mathrm{kHz}) = 110.5$ pF, and the instrument input's
1 MΩ needs $C_\mathrm{a} > 1/(2\pi \times 1\ \mathrm{M\Omega} \times 24\ \mathrm{kHz}) = 6.6$ pF. The capacitance of
the input and of the cable divides the voltage further. A short wire therefore wants the instrument input or a
high-impedance buffer at the antenna, while a loop, whose impedance is low at these frequencies, suits the line or the
microphone input.

The frequencies the program reads are on the interface's clock, whose accuracy its maker does not state (Table 46).
That does not matter for band power, but it does for coherent work over long times. A frequency error $\Delta f$ turns
into a phase error $\Delta\phi = 360^\circ\, \Delta f\, T$ over a time $T$, so a budget for the phase sets

$$
\Delta f = \frac{\Delta\phi}{360^\circ\, T} . \tag{123}
$$

For the slow coherent mode EbNaut on 8822 Hz, read over $T = 24\,320$ s with at most $\Delta\phi = 15^\circ$, Eq. (123)
gives $\Delta f = 15^\circ/(360^\circ \times 24\,320\ \mathrm{s}) = 1.71\ \mu\mathrm{Hz}$, or
$1.71\ \mu\mathrm{Hz}/8822\ \mathrm{Hz} = 1.94 \times 10^{-10}$ of the frequency, the values its source states; Spectrum
Lab meets them by measuring the sound card's rate against a GPS receiver's pulse per second [R3, §2]. The program has
no such reference.

### 39.5 What taking the idea up would need

Taking the idea up would need these parts, the first three for the direct route of Figure 105:

1. **An antenna and its front end**, outside the program: a loop, or a wire with protection, a preselector and a
   buffer (Section 39.4).
2. **A log of the power in chosen bands over hours**, written to disk, for the ionosphere (Table 41).
3. **A zoom spectrum** around one station (Table 29).
4. **For stations above the converter's band only:** a quadrature mixer outside the program and a complex spectrum of
   a channel pair in it (Section 39.3).
5. **For long coherent work only:** a reference for the interface's clock, such as a GPS receiver's pulse per second
   (Eq. 123).

Which stations, which route and which of these parts, if any, are the user's to decide when the idea comes up again.

## 40. Averaged periods for the impulse method's periodic stimuli

The impulse method's periodic stimuli, periodic white, pink and speech-shaped noise and the maximum-length sequence
(MLS), are worth playing only because a periodic stimulus can be averaged: every period drives the device with the same
samples, so the response repeats while noise that is not locked to the stimulus does not, and the mean of $P$ periods
keeps the response and lowers that noise. The first version did not use this. It divided the whole recorded train at
once, as a sweep is divided (Section 13), and its noise did not fall as more periods were played (Section 40.3). This
section describes the averaged method that replaces it, the noise it leaves, the stimulus level set as the peak or as
the rms, and what was checked.

### 40.1 One lead-in period, then the periods averaged on their own bins

A periodic run plays $P + 1$ periods of $N$ frames each, $N = 2^m$ for the noises and $N = 2^m - 1$ for the MLS, with
$m$ the sequence order (10 to 17) and $P$ the periods averaged (1 to 65535, the command's 16 bits; first 1 to 64,
raised at the user's request, since the run reads one period at a time and the count costs time, not memory). The first period, the lead-in, lets the device
and a filter on the measurement's generator slot (Section 25) reach their steady state, and the run does not use it.
The stimulus ramps in over 5 ms at the start of the lead-in and ramps out after the last period, so every period
averaged is whole. The run reads periods 1 to $P$ one at a time as they arrive (`run_periodic`,
`engine/src/fra_run.cpp`), so the rings need to hold one period and one stretch of the alignment search, not the whole
train, and it sums them frame by frame (Figure 107):

$$
\bar x[n] = \frac{1}{P} \sum_{p=1}^{P} x[n_0 + pN + n], \qquad
\bar y[n] = \frac{1}{P} \sum_{p=1}^{P} y[n_0 + pN + n], \qquad n = 0, \dots, N - 1 . \tag{124}
$$

Here $y$ is the response input, $x$ the reference (the recorded second input, or the stimulus as the output rendered
it), and $n_0$ the input index at which the stimulus's first frame arrives, found from the streams' time stamps as for
the sweeps (`capture_origin`). With a filter on the measurement's slot and no reference input, $\bar x$ is one period of
the stimulus as the generator plays it before the filter, so that the run measures the filter times the device, as the
sweeps do (Section 25.3). The response follows from the means' discrete Fourier transforms $\bar X_k$ and $\bar Y_k$ over
the $N$ frames, on the period's own bins $f_k = k f_s / N$, by the regularised division of the sweeps
(`fra_periodic_deconvolve`, `engine/src/fra.cpp`):

$$
H_k = \frac{\bar Y_k\, \bar X_k^*}{|\bar X_k|^2 + \varepsilon_k}, \qquad
\varepsilon_k = \begin{cases} 10^{-8} \max_j |\bar X_j|^2 & f_{\mathrm{lo}} \le f_k \le f_{\mathrm{hi}} \\
\max_j |\bar X_j|^2 & \text{otherwise} , \end{cases} \tag{125}
$$

with $f_\mathrm{lo}$ and $f_\mathrm{hi}$ the band asked for. Its inverse transform is the circular impulse response, one
period long: the response $j$ frames after the stimulus lies at frame $j$ modulo $N$. The page shows the whole period
from $b = \min(0.1\ \mathrm{s} \cdot f_s,\, N/4)$ frames before the origin, so a delay $j$ is drawn at $j$, or at $j - N$
for the last $b$ frames of the period. The decay tail of the sweeps is not used. A response that lasts longer than the
period less the path's delay folds onto the start of the period (time aliasing), so the order must satisfy

$$
\tau_d + T_h \le \frac{N}{f_s} , \tag{126}
$$

with $\tau_d$ the delay of the path and $T_h$ the time in which the device's response decays below the noise. At
48 kHz the orders 10, 14 and 17 give $N/f_s = 1024/48000 = 21.3$ ms, $16384/48000 = 341$ ms and
$131072/48000 = 2.73$ s. Figure 108 shows the first version's whole-record division, which the averaged method
replaces.

![Figure 107](figures/framework_periodic_average.png)

*Figure 107. The chosen design: one lead-in period lets the device settle; the periods that follow are read one at a
time, averaged frame by frame with the reference, and divided on the period's own bins (Eqs. 124 and 125). Drawing:
`scripts_archive/fig_periodic.py`.*

![Figure 108](figures/framework_periodic_whole.png)

*Figure 108. The replaced design: the whole recorded train, zero-padded, divided at once as a sweep is. Its noise does
not fall with the periods played (Figure 109). Drawing: `scripts_archive/fig_periodic.py`.*

### 40.2 The noise left falls as one over the square root of the periods averaged

Noise on the response input of variance $\sigma^2$ per frame, white and not locked to the stimulus, adds to each bin
of an $N$-frame transform a term of expected power $N\sigma^2$. The mean of $P$ independent periods has $1/P$ of that,
and the division of Eq. (125), where $|\bar X_k|^2 \gg \varepsilon_k$, passes it on divided by $|\bar X_k|^2$:

$$
\mathrm{E}\,|\Delta H_k|^2 = \frac{N \sigma^2}{P\, |\bar X_k|^2} . \tag{127}
$$

For periodic white noise of rms $r$ (FS) spread evenly over $K$ bins of the band, Parseval's theorem gives
$\sum_k |\bar X_k|^2 = N^2 r^2$ over the $2K$ bins of the two-sided spectrum that it occupies, so $|\bar X_k|^2 =
N^2 r^2 / (2K)$ on each, and Eq. (127) becomes

$$
\mathrm{E}\,|\Delta H_k|^2 = \frac{2K \sigma^2}{P N r^2} . \tag{128}
$$

The check of Section 40.6 uses $N = 16384$ at 48 kHz, the band 100 Hz to 10 kHz, which holds $K = 3379$ bins of
$f_s/N = 2.93$ Hz, an rms of $-20$ dBFS re a full-scale sine, $r = 0.1/\sqrt{2} = 0.0707$ FS (Eq. 129), and
$\sigma = 10^{-3}$ FS. Eq. (128) gives
$\sqrt{2 \times 3379 \times (10^{-3})^2 / (1 \times 16384 \times 0.0707^2)} = 9.08 \times 10^{-3}$ for one period and
$9.08 \times 10^{-3}/\sqrt{P}$ for $P$ periods. The rms error measured over the 2662 bins from 200 Hz to 8 kHz is within
1.7 % of Eq. (127) for every $P$ checked, from 1 to 32 for the white noise and 1, 4 and 16 for the MLS (Table 80).

### 40.3 The averaged periods against the whole record and against a sweep

Table 80 and Figure 109 compare, for the same device and the same noise, the rms error that each method leaves on
the response over the bins from 200 Hz to 8 kHz. The whole-record division of the first version and a synchronized
sweep of 100 Hz to 10 kHz of the same length and the same rms are both cut to their first $N$ frames, so the
comparison counts their noise alone: the noisy result less the noiseless one through the same cut.

*Table 80. The rms error of the response for periodic white noise of order 14 at an rms of $-20$ dBFS re a full-scale
sine with $\sigma = 10^{-3}$ FS of white noise on the response, from `fra_periodic_checks` (Section 40.6). The
measuring time counts the lead-in period.*

| Periods averaged $P$ | Measuring time | Averaged periods | Eq. (127) | Whole record at once | Synchronized sweep, same length and rms |
|---|---|---|---|---|---|
| 1 | 0.68 s | $9.09 \times 10^{-3}$ | $9.08 \times 10^{-3}$ | $9.31 \times 10^{-2}$ | $8.92 \times 10^{-3}$ |
| 2 | 1.02 s | $6.46 \times 10^{-3}$ | $6.42 \times 10^{-3}$ | $2.03 \times 10^{-2}$ | $7.24 \times 10^{-3}$ |
| 4 | 1.71 s | $4.57 \times 10^{-3}$ | $4.54 \times 10^{-3}$ | $2.64 \times 10^{-2}$ | $5.69 \times 10^{-3}$ |
| 8 | 3.07 s | $3.21 \times 10^{-3}$ | $3.21 \times 10^{-3}$ | $2.50 \times 10^{-2}$ | $4.14 \times 10^{-3}$ |
| 16 | 5.80 s | $2.28 \times 10^{-3}$ | $2.27 \times 10^{-3}$ | $3.26 \times 10^{-2}$ | $3.10 \times 10^{-3}$ |
| 32 | 11.26 s | $1.58 \times 10^{-3}$ | $1.61 \times 10^{-3}$ | $3.18 \times 10^{-2}$ | $2.20 \times 10^{-3}$ |

The whole-record division leaves 3 to 20 times the noise of the averaged periods, and its noise does not fall as more
periods are played. Its transform, zero-padded to at least twice the record, also divides on the bins between the
period's lines, where the train's spectrum is much smaller than on the lines; the noise divided there is the likely
reason, which this check does not separate. The averaged periods follow Eq. (127). The
synchronized sweep of the same length and rms leaves less noise below 1 kHz, where its logarithmic rate spends more of
its time (at $P = 16$, $1.12 \times 10^{-3}$ against $2.16 \times 10^{-3}$), about the same from 1 to 4 kHz, and more
from 4 to 8 kHz ($3.76 \times 10^{-3}$ against $2.28 \times 10^{-3}$). Over the whole band the two leave about the
same at $P = 1$ (the averaged periods 2 % more), and the averaged periods leave 11 % less at $P = 2$ and 20 to 28 %
less from $P = 4$ to 32. The periodic noise spends its power evenly over its bins, the sweep in proportion to
$1/f$, so which leaves less noise in a given band follows from where the device's band of interest lies.

![Figure 109](figures/framework_periodic_noise.png)

*Figure 109. The rms error of the response against the measuring time, from Table 80: the averaged periods with
Eq. (127), the whole record of the same train divided at once, and a synchronized sweep of the same length and rms.
Drawing: `scripts_archive/fig_periodic.py`, from
`engine/diagnostics/data/fra_periodic_checks_output.txt`.*

### 40.4 The stimulus level, set as the peak or as the rms

The level of a periodic stimulus can be set as its peak, the largest sample it plays, or as its rms. The rms level is
counted relative to the rms of a full-scale sine (AES17), as the meters count it (Section 19) and as the generator
page sets its noise sources,

$$
L_\mathrm{rms} = 20 \log_{10}\!\left(\sqrt{2}\, x_\mathrm{rms}\right) \ \mathrm{dBFS} , \tag{129}
$$

with $x_\mathrm{rms}$ in FS, so that a sine's rms level and its peak level are the same number. A sweep is a sine, so
the choice changes nothing for it, and the page offers it for the periodic stimuli only. For a stimulus of crest factor
$C = x_\mathrm{peak}/x_\mathrm{rms}$ the peak lies at $L_\mathrm{peak} = L_\mathrm{rms} - 3.01\ \mathrm{dB} +
20\log_{10} C$. An MLS has $C = 1$, so its peak lies 3.01 dB below its rms level. The periodic noises of order 14 have
$20\log_{10} C$ = 11.55 dB (white), 11.93 dB (pink) and 11.98 dB (speech-shaped), measured on their tables by
`fra_periodic_checks`; at an rms of $-20$ dBFS the white noise's peak lies at
$-20 - 3.01 + 11.55 = -11.46$ dBFS. The engine computes $C$ from the stimulus's own table
(`fra_excitation_amplitude`, `engine/src/fra_run.cpp`), refuses a start whose peak would pass the level limit ("Peak
above the level limit."), and reports both the peak and the rms as played with the result. With units other than FS
chosen, a level set as the rms converts to dBV or dBu as a sine's does, since Eq. (129) makes them the same number.

### 40.5 The interface and the page

Command 73 takes the periods averaged in bits 0 to 15 of `iargs[0]` and sets bit 16 when the level is the rms. The
gateway's `fra` message carries `repeats`, the periods averaged, and `level`, `"peak"` or `"rms"`. `ImpulseResultInfo`
gains `rms_dbfs`, `periods` and `level_rms`, and `fra_impulse` gains `rms_dbfs`, `periods` and `level`
(interfaces.md, Section 13). The FRA page shows "Level set as" (Peak or RMS) and "Periods averaged" for the periodic
stimuli, each with an information icon that says what it does, and hides the decay tail, which they do not use. While a
run measures, the message line counts the periods averaged ("Averaged 5 of 16 periods."). The result line gives the
rms and the peak as played and the periods averaged.

### 40.6 What was checked

- `fra_periodic_checks` (`engine/diagnostics`, no sound card): the level set as the peak and as the rms
  against one period of what is played, for the three noises and the MLS (to $10^{-4}$ dB); the response measured on a
  known device, a delay of 100 frames and a resonant low-pass at 2 kHz, against its exact response (largest relative
  error at most $1.6 \times 10^{-6}$ for every stimulus, one and four periods); and the noise left against Eq. (127) for
  $P$ = 1 to 32 (white noise) and 1, 4 and 16 (MLS), with the comparison of Table 80. 45 checks, none failed.
- `dsp_checks`: the periodic runs through a filter on the measurement's slot now average as the run does (largest
  relative error $1.9 \times 10^{-4}$ for the noise and $7.9 \times 10^{-5}$ for the MLS, tolerance $2 \times 10^{-4}$),
  and the refusals "Periods averaged: 1 to 65535." (first "1 to 64."), "Period too long for buffers." and "Peak above the level limit.". 478
  checks, none failed.
- The gateway's `fra_check` (the level bit, the refusal of an unknown level and of more periods than 16 bits hold, the
  new result fields; 103 checks) and the page's `fra_page_check.js` (the fields shown for each stimulus, the message
  sent, the period count while measuring).
- The engine, the gateway and these checks build without new warnings with MSVC on Windows and GCC 13 on Linux, and the
  check programs pass on both.

- `fra_periodic_live_check.py` (`frontend/checks`), the run itself through a sound card: the engine and the gateway
  built from this branch on Windows, a laptop's built-in speaker to its microphone at 48 kHz in shared mode, order 15
  ($N = 32768$, 0.683 s), $-22$ dBFS rms. Periodic white noise averaged over 1 and over 8 periods and an MLS over 4
  periods ran to completion with the period count rising while they measured; the rms as played was $-22.000$ dBFS,
  the white noise's peak $-12.32$ dBFS ($20\log_{10} C = 12.69$ dB at order 15) and the MLS's $-25.01$ dBFS; each
  impulse was one period long with its peak 5.7 ms after the origin (16 ms in an earlier run) and stood 45 to 54 dB
  over its floor, the floor being the rms over the quarter period that lies half a period after the peak. Averaging 8
  periods lowered that floor by 8.5 dB, against $10\log_{10} 8 = 9.0$ dB for noise alone (10.2 dB in an earlier run).
  The page's gate round the peak gave, for the 8-period noise run and for a synchronized sweep at the same rms,
  gains whose difference from 300 Hz to 5 kHz has a median of $-0.02$ dB, with 80 % of the bins within $\pm 1.2$ dB.
  On Linux the test machine has no loopback path (Section 37.5), so this check was run on Windows only.

### 40.7 Choices made, which the user may change

| Choice | Value | What follows from it |
|---|---|---|
| The lead-in | One period | A device or filter that settles within one period is in steady state for every period averaged; a slower one needs a longer period (a higher order) |
| Periods averaged | 1 to 65535 | A run lasts $(P + 1) N / f_s$: 64 periods of order 17 at 48 kHz take $65 \times 2.73 = 177$ s, and 1000 periods of order 10 take $1001 \times 1024 / 48\,000 = 21.4$ s; the noise falls by $10\log_{10} P$ dB in power, 18 dB for 64 periods and 30 dB for 1000. The page gives the run's length in the field's tooltip and the time left while it runs, and Cancel keeps the average so far. The engine publishes the average so far after every period, and the gateway reads it at most every 0.25 s, so many short periods do not flood the page |
| The impulse shown | The whole period, from $b = \min(0.1\ \mathrm{s},\, N/4)$ before the origin | A delay within the last $b$ frames of the period is drawn as a negative time |
| The level choice | For the periodic stimuli only | A sweep's rms level and peak level are the same number (Eq. 129) |

## 41. A recording of three hours on Linux

The recorder (interfaces.md, Section 15.5) has run in checks of a few seconds only. A measurement that is left running,
a night of a detector's pulses or an afternoon of a drifting oscillator, depends on what a short check cannot show: that
no frame is lost or repeated over hours, that the files grow to their full size without the recorder's memory or the
programs' memory growing with them, that the queue to the disk stays empty, and that a file of nearly 4 GiB exports. This
section plans one recording of three hours of the input and the output together on the Linux test machine, through the
same path the Record panel takes, and records its result.

### 41.1 The set-up

The machine is the Linux test machine of Section 37 (one Intel HDA card, a headset in its jack, no loopback cable).
Nothing else runs on it during the test.

- **The engine** as it starts by default: the card opened exclusively through ALSA (`hw:`), at the rate it opens with,
  with real-time priority for its audio threads. The rate $f_s$ is read from the sidecars; the numbers below take
  $f_s = 48$ kHz.
- **The gateway** as it starts by default, listening on the network (interfaces.md, Section 8.9), so that the page can
  be looked at during the run. No page is kept open.
- **The output** plays the tone generator's sine at $f_0 = 997$ Hz and $-60$ dBFS on output 1 only (the `tone` message:
  `on`, `freq_hz` 997, `dbfs` −60, `channels` 1), so that output 2 stays exactly zero. The level is too low to be heard
  from the headset; the output stream records what the engine renders, whatever the headset makes of it. 997 Hz is
  prime and no divisor of the rate, so the tone's period is no whole number of frames, and every frame's phase is new.
- **The input** records what the headset's microphone hears: room noise, an unknown signal.
- **The recording** is started with the Record panel's `record` message (`streams` `input,output`, `seconds` 10 800,
  `pre` 0, the default folder `~/soundcard-recordings`, `export` `none`, `action` `start`, `name`
  `marathon-<date>-<time>`), so that the gateway starts the recorder as the page does, detached from the gateway.

The recording's size follows from Section 15.5. Each stream holds

$$N = T f_s = 10\,800\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 518\,400\,000\ \text{frames}, \tag{130}$$

and its sample file

$$B = 4\,n\,N = 4 \times 2 \times 518\,400\,000 = 4\,147\,200\,000\ \mathrm{B} \approx 3.86\ \mathrm{GiB}, \tag{131}$$

with $n = 2$ channels of 4-byte samples, so the two streams write about 8.3 GB with their block records. The WAV
export holds up to $2^{32} = 4\,294\,967\,296$ bytes of samples (Section 15.5), so a stream of three hours fills

$$\frac{B}{2^{32}\ \mathrm{B}} = \frac{4\,147\,200\,000}{4\,294\,967\,296} = 0.966 \tag{132}$$

of it: `--format auto` still writes a WAV, 3.4 % below the size at which it changes to RF64. The test exports both
streams and so checks a WAV close to its limit.

### 41.2 What is watched during the run

A watcher on the machine records every 30 s, into a CSV file: the recorder's status (`frames`, `next_index`,
`frames_missed` and `queue_seconds` of each stream, Section 15.5), the resident memory and the processor time of the
engine, the gateway and the recorder (from `/proc`), the free space of the recording's disk and the machine's load. It
ends three minutes after the recording should have ended, switches the tone off, stops the gateway and the engine as
Ctrl+C does, and starts the analysis of Section 41.3.

### 41.3 What is checked afterwards, and when it passes

**A lost or repeated frame in the output.** The output stream is what the engine rendered, so the tone in it has a
known frequency and a phase that advances by exactly

$$\Delta\varphi = 2\pi\,\frac{f_0}{f_s} = 2\pi \times \frac{997}{48\,000} = 0.1305\ \mathrm{rad} = 7.48^\circ \tag{133}$$

per frame, with $f_0$ the tone's frequency and $f_s$ the rate. The analysis cuts output 1 into blocks of one second and
finds each block's amplitude $\hat A_m$ and phase $\hat\varphi_m$ at $f_0$, the projection

$$\hat A_m e^{\,i\hat\varphi_m} = \frac{2}{L} \sum_{k=0}^{L-1} x[mL + k]\, e^{-i\,2\pi f_0 (mL+k)/f_s}, \tag{134}$$

with $L = f_s$ frames in a block and $x$ the samples of output 1. With every frame in its place, consecutive blocks'
phases differ by the same amount $\delta$, zero when the engine plays exactly $f_0$ and otherwise $2\pi\,\delta f$
times one second for a small error $\delta f$ in the frequency it plays (the projection already removes the advance of
Eq. (133)); a frame lost or repeated anywhere in block $m$ changes $\hat\varphi_{m+1} - \hat\varphi_m$ by
$\Delta\varphi$, 0.13 rad, against the median difference. Since $L f_0 / f_s =
997$ whole cycles fit in one block, the projection is free of the tone's own leakage, and with no noise in a rendered
signal the phases agree to the float32 rounding of the samples, about $10^{-7}$ rad. The threshold of 0.01 rad is
$13\times$ below a frame's step and $10^5\times$ above the rounding.

*Table 81. The checks after the recording, their pass criteria and the three-hour run's results (Section 41.5).*

| What | Where it is read | Passes when | Result |
|---|---|---|---|
| The recording's end | Each sidecar's `ended`, `error` | `complete`, no error, for both streams | Both `complete`, no error |
| Frames | `frames`, `last_index - first_index` (`last_index` is the index after the last frame) | Both equal $N$ of Eq. (130) | 518 400 000 for each stream |
| Frames lost | `frames_missed`, `missed`, `block_records_lost` | 0, empty, 0 | 0, empty, 0 for each stream |
| The block records | `.blocks` | Contiguous: each record's `first_index` is the last one's plus its `frames`; their sum is $N$; no record carries `BLK_GAP`, `BLK_DISCONTINUITY`, `BLK_SILENT` or `BLK_SESSION_START` after the first | 5 153 510 records of the input and 5 123 467 of the output, contiguous, none flagged |
| The output's tone | Output 1, Eq. (134) | Every difference of consecutive blocks' phases within 0.01 rad of their median, every amplitude within $10^{-5}$ of $10^{-3}$ relative; the median difference reported as the frequency's error | Largest departure $8.1 \times 10^{-12}$ rad (Figure 110), largest amplitude error $4.3 \times 10^{-10}$; median difference $-4.9 \times 10^{-15}$ rad, a frequency error of $-7.8 \times 10^{-16}$ Hz |
| The silent output | Output 2 | Every sample exactly zero | No sample other than zero |
| The input | Input 1 and 2 | No run of 480 or more exact zeros (10 ms), which the recorder writes only for missed frames; the rms of each minute listed | Longest run of exact zeros 1 frame; the minutes' rms from $-30.9$ to $-27.2$ dBFS, median $-30.2$ dBFS |
| The clock | The input's block records: `qpc_100ns` against `first_index` | The card's rate against the machine's clock in parts per million, and the spread of the packets' arrival about that line (information, no criterion) | $-19.06$ ppm; spread 1.13 ms rms, 2.24 ms at most, from the time service's corrections |
| Memory | The watcher's resident memory | No program's memory grows by more than 5 MB from the tenth minute to the end | 0.01 MB (engine), 0.00 MB (gateway), 0.01 MB (recorder) |
| The queue to the disk | `queue_seconds` | Below 1 s throughout | 0.034 s at most |
| The exports | `recorder --export … --format auto` | A WAV of each stream, whose header gives the rate, the channels and $B$ bytes of data, and whose samples at 10 000 positions drawn at random equal the raw file's | Two WAVs of 4 147 200 000 bytes of data, 48 kHz, 2 channels; no sample differs |
| The listing | The gateway's `GET /api/files` | The recording listed with its files and their sizes | Listed, with its eight files |

### 41.4 Choices made, which the user may change

| Choice | Value | What follows from it |
|---|---|---|
| The length | 3 h | The WAV export at 96.6 % of its limit (Eq. 132); at 48 kHz stereo a WAV becomes RF64 after 3.1 h |
| The streams | Input and output | The output's deterministic tone finds a lost frame (Eq. 133); the input tests the capture path, which has the card's clock |
| The tone | 997 Hz, −60 dBFS, output 1 | Inaudible in the headset; output 2 silent, which tests a channel that must stay zero |
| The engine's mode | Exclusive, the default | The card's own clock and ALSA's `hw:` path; shared mode through PipeWire is not tested here |
| The folder | `~/soundcard-recordings`, on the machine's SSD | The default; about 8.3 GB, deleted after the analysis |

### 41.5 What the three-hour run showed

The run recorded from 02:43 to 05:43 on the machine's clock, with nothing else running on the machine, from the build
of `main` at 888c3bc. All 52 checks of Table 81 passed; the report, the watcher's log and the numbers behind the
figures are in `scripts_archive/marathon/data/`. Five findings follow.

**No frame was lost or repeated.** Both streams hold exactly the $N = 518\,400\,000$ frames of Eq. (130), their block
records join without a gap, and none is flagged. The output's tone shows it most directly (Figure 110): over 10 799
pairs of consecutive seconds, the largest departure of a phase difference from the median was $8.1 \times 10^{-12}$
rad, $1.6 \times 10^{10}$ times below the 0.13 rad that one frame lost or repeated would add (Eq. 133). What remains is
the rounding of the double-precision sums of Eq. (134), not the signal.

![Figure 110](figures/framework_marathon_phase.png)

*Figure 110. The output's tone over the three hours: for each pair of consecutive one-second blocks, the departure of
their phase difference from the median of all such differences (Eq. 134), on a logarithmic axis, against the step one
lost or repeated frame would cause (Eq. 133) and the pass threshold of Table 81. The 137 differences that were exactly
zero are drawn at $10^{-16}$ rad.*

**Nothing grew.** From the tenth minute to the end, the engine's resident memory changed by 0.01 MB (at 37.5 MB), the
gateway's by 0.00 MB (at 33.7 MB) and the recorder's by 0.01 MB (at 13.6 MB) (Figure 111), as Section 15.5 expects of
a recorder that writes what it copies. The queue to the disk held at most 0.034 s, about one 30 ms copy, so the disk
never fell behind. The programs used 5.4 % (engine), 0.60 % (gateway) and 0.64 % (recorder) of one processor core.

![Figure 111](figures/framework_marathon_memory.png)

*Figure 111. The resident memory of the engine, the gateway and the recorder, sampled every 30 s, less each one's
value at the tenth minute (dashed line). The rise while the programs start lies below the axis.*

**The exports at 96.6 % of the WAV's limit worked.** `--format auto` wrote a WAV for each stream, as Eq. (132) has it,
each with 4 147 200 000 bytes of data, and their samples equal the raw files'. The WAVs were removed after the check,
and the raw recording (two sample files of 4.15 GB and two block files of 0.16 GB) after the analysis, at the user's
request; the numbers behind the figures are in `scripts_archive/marathon/data/`.

**The card and the machine's timer run from one crystal, which the time service corrects for the timer only.** Against
the machine's clock the card ran $-19.06$ ppm slow, and the packets' arrival times scatter about the straight line by
1.13 ms rms (Figure 112). The scatter is no jitter of the card: it is made of curved segments whose kinks lie
2048 s apart, the polling interval of the machine's time service (systemd-timesyncd, `PollIntervalUSec=34min 8s`);
its last poll at 05:33:26 puts the earlier ones at 03:16, 03:51, 04:25 and 04:59, on the kinks at 0.55, 1.12, 1.70
and 2.27 h into the recording. At each poll the service steers the clock that the engine's packet times use
(`CLOCK_MONOTONIC`, `engine/src/alsa_stream.cpp`). The kernel's frequency correction, read after the run, is
$1\,248\,618$ in units of $2^{-16}$ ppm, that is

$$\frac{1\,248\,618}{65\,536} = 19.05\ \mathrm{ppm},$$

the size of the card's offset.

The measurement is a ratio: the card's frames counted against the seconds of `CLOCK_MONOTONIC`, and by itself it
cannot say which of the two runs off. What decides it is that `CLOCK_MONOTONIC` is not the machine's crystal as it is:
the kernel runs it from the uncorrected clock, `CLOCK_MONOTONIC_RAW`, sped up by the frequency correction $f$ that the
time service sets so that it keeps UTC. Over the run the service held it to UTC within a few milliseconds (its last
poll reported a jitter of 2.9 ms), so the mean rate over the $T = 10\,800$ s is known to about

$$\frac{2 \times 2.9\ \mathrm{ms}}{10\,800\ \mathrm{s}} = 0.5\ \mathrm{ppm},$$

taking an offset error of 2.9 ms at each end, and the card ran $-19.1 \pm 0.5$ ppm against UTC: it is slow, not the
machine's clock. Against the uncorrected clock, $\mathrm{MONOTONIC} = \mathrm{RAW} \times (1 + f)$ with $f = 19.05$
ppm, the card would read

$$-19.06\ \mathrm{ppm} + 19.05\ \mathrm{ppm} = -0.01\ \mathrm{ppm},$$

the same rate as the machine's own crystal. That points to one crystal, about 19 ppm slow, driving both the card's
sample clock and the machine's timer. It is an inference: $f$ was read once, after the run, and the card was not timed
against `CLOCK_MONOTONIC_RAW` directly. For a recording, the sample index is the card's time; converting it to the
machine's clock takes the rate fitted over the span in question, which here moved by a few parts per million between
the service's polls, and converting it to true time takes the card's own offset, here 19 ppm, 1.6 s a day.

![Figure 112](figures/framework_marathon_clock.png)

*Figure 112. The input's packets against the card's clock: each packet's arrival time on the machine's clock less the
straight line fitted through all 5 153 510 of them, whose slope gives $-19.06$ ppm; every 257th packet drawn. The
kinks lie 2048 s apart, at the polls of the machine's time service.*

**The input's level is the analog path's slow wander.** The headset's microphone gave $-30.2$ dBFS rms in the median
minute. In ten-second spectra at the 5th, 90th and 170th minute, 76 to 95 % of the power lies below 100 Hz, with the
largest lines between 0 and 3 Hz and at the 60 Hz mains, and the two channels carry the same microphone (correlation
0.992). The longest run of exact zeros was one frame. The level comes from the microphone and the codec, not from the
recorder.

**What this run does not cover.** Shared mode through PipeWire, Windows, an HDF5 export, a disk that stalls, and a page
kept open during the recording were not part of it.

### 41.6 A file that reaches its file system's limit

The three hours fit on the test machine's disks, which set no limit to a file's size. A FAT32 drive does: it refuses to
grow a file past $2^{32} - 1 = 4\,294\,967\,295$ bytes, and the write fails with the error `EFBIG`, "File too large".
At the rate of one stereo stream at 48 kHz, $4 \times 2 \times 48\,000 = 384\,000$ B/s, a sample file reaches it after

$$\frac{4\,294\,967\,295\ \mathrm{B}}{384\,000\ \mathrm{B/s}} = 11\,185\ \mathrm{s} = 3.1\ \mathrm{h},$$

and a recording of the input and the output reaches it in both files at the same moment. A full disk fails the same
way, with `ENOSPC`.

The check (`scripts_archive/recorder_limit/limit_check.py`, on the Linux test machine) gives one recorder the same
refusal at 8 000 003 bytes, a size that is no whole number of 8-byte frames, as FAT32's is not: the kernel's file-size
limit (`RLIMIT_FSIZE`) with its signal ignored, so that a write past it fails with `EFBIG` as on FAT32. That recorder
records the input and the output without a length; a second recorder records the input for 40 s without a limit; the
engine plays the 997 Hz tone of Section 41.1 and the gateway runs. All 33 of its checks passed:

- **The limited recorder stopped cleanly.** Both its streams ended with `write error` and `OSError: [Errno 27] File
  too large`, after 20.8 s, and the process exited by itself. Each sample file holds 8 000 000 bytes, the 1 000 000
  whole frames below the limit; the sidecar's `frames` and `last_index - first_index` are 1 000 000; no frame is missing
  in between; the export to WAV wrote those 1 000 000 frames.
- **Everything else went on.** The second recorder completed its 40 s, 1 920 000 frames, none missed; the engine and
  the gateway kept running; the gateway listed both recordings, and its Record panel showed the limited recorder's
  two streams as `write error` and the other as `complete`.

The first run of the check found that the sidecar counted fewer frames than the file held (999 484 against 1 000 000):
the write that failed had put part of its 30 ms of frames into the file before the limit, and on FAT32 the file would
also have ended inside a frame. The recorder now cuts the sample file back to its last whole frame after a failed
write and counts exactly the frames it holds (`gateway/recorder/recorder_core.cpp`, `write_loop`), and the second run
above is of that version. The behaviour is the contract's (interfaces.md, Section 15.5, "A write that fails").

The Record panel now says so before a recording starts (interfaces.md, Section 15.5, "The file-size limit, before a
recording"; the user's choices: a warning on a third estimate line, a recording with a length past the limit refused,
Google Drive's drive treated as the FAT32 it reports, and a note when the WAV export becomes RF64). Its live check
(`scripts_archive/recorder_limit/file_limit_live_check.py`) passed 11 of 11 on each system: on Windows against a folder on
Google Drive (reported FAT32) and one on C: (NTFS), on Linux against `/boot/efi` (vfat) and the home folder (ZFS); in each,
the limit and each stream's time to it, 11 185 s for a stereo stream at 48 kHz, and a recording of 3.5 h on the FAT
folder refused with no folder made.

### 41.7 The absolute time of a recording

A recording said when it began only by `started_utc`, the recorder's wall clock to the second, taken when it opened
its files: its first frame can lie hundreds of milliseconds from it (the device's buffer, up to 200 ms here, and the
30 ms copy), and up to 10.6 s before it with a start in the past. The packets' times in the block records are precise,
but on a clock that counts from the machine's start. The sidecar now pairs that clock with UTC and gives the first
frame's UTC (interfaces.md, Section 15.5, "Its absolute time"; the recording guide, Section 11), at the user's
condition that the cost be low: an anchor costs 0.26 µs on the Linux test machine and 0.4 to 1.8 µs on the Windows
test computer, one a minute, and about 60 bytes of the sidecar; nothing changes in the engine.

`recorder_check` checks the fields against its synthetic engine, whose packets carry exactly 10 000 times their first
index, and finds the first frame's time exactly. `scripts_archive/recorder_limit/time_live_check.py` records the input
and the output for 130 s with the engine and passed 14 of 14 on each system: four anchors, each read within 0.1 µs;
UTC and the packet clock advancing alike between them to 0.01 ppm; the first frame's time against a straight line
through every packet of the block file within 54 µs (input) and 151 µs (output) on Linux, whose packets scatter by 606
µs and 67 µs rms, and within 0.3 µs and 2.4 µs on Windows, whose input packets scatter by 7.3 µs rms; and its UTC 0.27
to 0.93 s after `started_utc`'s whole second. What it leaves open is the delay inside the device, between the sound at
the converter and the packet's time.

## 42. A histogram of the samples

A histogram of the samples shows how a signal's values are distributed: a sine's two peaks at its extremes, noise's
bell, a converter's missing codes, an offset, a clipped edge piled into the end bins. It is a row of the feature
comparison that the program still lacked (Table 29, "Histogram of the samples"), and the user chose it as the next
piece of work, on the Meters page, taking the suggestions of this section as they stand. Daqarta sorts every input
sample into 512 bins over full scale, accumulated over a set number of frames (`../research_records/daqarta_findings.md`,
item 15, from its page dw_0vhh); HP's 35670A shows the histogram, the probability density and the cumulative
distribution of its samples with 4 to 1024 bins (`research_records/hp_dsa_findings.md`, row 54); SIGVIEW shows a
probability distribution and a histogram (`research_records/dsa_rows_findings.md`).

**Where it is computed.** Two designs were weighed (Figure 113 and Figure 114). The gateway already reads every frame of the
input from the ring for the spectrogram, with the reader of Section 5 that loses no frame it can still copy; a second
reader of its own on the same stream (the filtered one when an input filter is on, as for the meters and the scope)
sees every sample, at the cost of a few operations per sample. The page, on the other hand, receives only the scope's
traces: at most one per pass of the gateway, each a span of the signal chosen by the trigger, so that it would count a
part of the signal that depends on the span and the trigger (with a span of 10 ms and 30 traces a second, under a third
of the samples, and those around the trigger's level). The engine could compute it too, but it would need a command and
a results slot of its own and gains nothing over the gateway's reader for a measurement that needs no real-time work.
The gateway computes it, and only while a page shows it.

![Figure 113](figures/framework_histogram_gateway.png)

*Figure 113. The chosen design: the gateway's own reader takes every sample of the input from the ring while the
panel is open, sorts it into the bins and adds it to the moments in blocks of a tenth of a second, keeps the blocks
until cleared or over the last seconds, and sends the counts and the statistics to the Meters page. Drawing:
`scripts_archive/fig_histogram.py`.*

![Figure 114](figures/framework_histogram_traces.png)

*Figure 114. The design not taken: the page would count only the frames of the scope's traces it receives, a part of
the signal that the span and the trigger select. Drawing: `scripts_archive/fig_histogram.py`.*

**What it counts.** For a range from $a$ to $b$ in full scale divided into $B$ bins of width $\Delta = (b - a)/B$, a
sample $x$ goes into bin

$$
k = \left\lfloor \frac{x - a}{\Delta} \right\rfloor, \qquad a \le x < b, \tag{135}
$$

and the last bin also takes $x = b$, so that a full-scale sample of $+1$ falls inside the full-scale range. Samples
below $a$ and above $b$ are counted apart, and so are the samples at or beyond full scale, $|x| \ge 1$, which a float
input can carry. With $c_k$ the count of bin $k$ and $N$ all the samples counted, in the range or not, the page shows
the counts, the probability density and the cumulative distribution at the bin's upper edge,

$$
p_k = \frac{c_k}{N \Delta}, \qquad F_k = \frac{n_\mathrm{below} + \sum_{j \le k} c_j}{N}, \tag{136}
$$

so that the density's area over the range is the share of the samples inside it. In physical units $\Delta$, $a$ and
$b$ take the channel's factor (Section 29), and the density is per volt or per pascal.

**The statistics.** The mean $\mu$, the standard deviation $\sigma$, the skewness $\gamma_1$ and the excess kurtosis
$\gamma_2$ are those of the samples themselves, not of the bins, so that they do not depend on the range or the bins:

$$
\mu = \frac{1}{N}\sum_n x_n, \qquad M_r = \sum_n (x_n - \mu)^r, \qquad \sigma = \sqrt{M_2/N}, \qquad
\gamma_1 = \frac{\sqrt{N}\, M_3}{M_2^{3/2}}, \qquad \gamma_2 = \frac{N M_4}{M_2^2} - 3, \tag{137}
$$

with the RMS $\sqrt{\mu^2 + \sigma^2}$, the smallest and the largest sample. Each block keeps $N$, $\mu$ and $M_2$ to $M_4$,
updated sample by sample in one pass; two blocks $A$ and $B$ combine exactly, with $\delta = \mu_B - \mu_A$ and
$N = N_A + N_B$ (P. Pébay, "Formulas for robust, one-pass parallel computation of covariances and arbitrary-order
statistical moments", Sandia report SAND2008-6212, 2008):

$$
\begin{aligned}
\mu &= \mu_A + \delta \frac{N_B}{N}, \qquad M_2 = M_{2,A} + M_{2,B} + \delta^2 \frac{N_A N_B}{N},\\
M_3 &= M_{3,A} + M_{3,B} + \delta^3 \frac{N_A N_B (N_A - N_B)}{N^2} + 3\delta \frac{N_A M_{2,B} - N_B M_{2,A}}{N},
\end{aligned} \tag{138}
$$

$$
M_4 = M_{4,A} + M_{4,B} + \delta^4 \frac{N_A N_B (N_A^2 - N_A N_B + N_B^2)}{N^3}
+ 6\delta^2 \frac{N_A^2 M_{2,B} + N_B^2 M_{2,A}}{N^2} + 4\delta \frac{N_A M_{3,B} - N_B M_{3,A}}{N}. \tag{139}
$$

The normal curve drawn over the histogram has the same mean, deviation and number of samples, in counts
$N \Delta\, \varphi(x)$ and in density $\varphi(x)$, with

$$
\varphi(x) = \frac{1}{\sigma \sqrt{2\pi}} \exp\!\left(-\frac{(x - \mu)^2}{2\sigma^2}\right). \tag{140}
$$

Three signals of known distribution serve as checks: a sine of amplitude $A$ over whole periods has $\mu = 0$,
$\sigma = A/\sqrt{2}$, $\gamma_1 = 0$ and $\gamma_2 = -1.5$ and piles up at $\pm A$; a square wave of $\pm A$ has
$\sigma = A$ and $\gamma_2 = -2$; samples spread evenly over a range of width $w$ fill every bin alike and have
$\sigma = w/\sqrt{12}$ and $\gamma_2 = -1.2$.

**The settings.** Table 82 lists the choices and the one taken; the user took them all as suggested and will ask for
changes later.

*Table 82. The histogram's settings, the cases weighed and the one taken.*

| Setting | Cases | Taken |
|---|---|---|
| Where it is computed | The gateway, from every sample; the page, from the scope's traces; the engine, with a command and a results slot | The gateway (Figures 113 and 114) |
| Bins | 64 to 4096, powers of two (Daqarta 512, HP 4 to 1024) | 256 at first |
| Range | Full scale, $\pm 1$ FS; symmetric spans down to $\pm 10^{-5}$ FS in steps of 1, 2 and 5; fitted to the signal, the smallest span that holds $\lvert\mu\rvert + 6\sigma$ of every channel shown | Full scale at first, with a Fit button |
| Time | Until cleared; the last second; the last ten seconds | Until cleared at first |
| Display | Counts, probability density or cumulative distribution (Eq. 136); a linear or a logarithmic vertical axis; the normal curve (Eq. 140) on or off | Counts, linear, with the normal curve |
| Channels | Every input channel in its colour, or one | Every channel |
| When it counts | While the panel is open; always | While the panel is open, so that a closed panel costs nothing |
| Updates | Four a second; with every block | Four a second |

Fit's rule, $\lvert\mu\rvert + 6\sigma$, suits noise, whose rare large samples a span from the largest sample would
follow. For a sine, whose largest value is only $\sqrt{2}\,\sigma$, it gives a span of $6/\sqrt{2} = 4.2$ times the
amplitude, rounded up to the next span of 1, 2 or 5 (Figure 115). A span from the largest sample was weighed against it,
and the user kept $\lvert\mu\rvert + 6\sigma$.

A setting that changes the bins, the range or the time clears the histogram; Hold stops the counting and keeps what was counted;
Clear starts again. The statistics go into a table under the plot, laid out as the measurements tables are (interface
note, Section 9.4), and Save CSV writes the bins, the counts, the density and the cumulative distribution with the
statistics and the calibration.

**Cost.** A sample costs a comparison, a division and some twenty multiplications and additions for the moments,
besides the reader's copy from the ring. The cost was measured on the Windows test computer with
`frontend/checks/histogram_live_check.py`, two input channels at 48 kHz, that is $9.6 \times 10^4$ samples a second,
with a tone playing and the meters on. The share of one core that the gateway takes is its processor time (user and
system) $t_\mathrm{cpu}$ over a window of wall time $T$,

$$
u = \frac{t_\mathrm{cpu}(T)}{T}. \tag{141}
$$

Over $T = 20$ s it was 0.86 % with the panel closed, and 1.02 % with it open, both with 256 bins counted until cleared
and with 4096 bins over the last ten seconds, the largest sum per update. Windows counts processor time in ticks of
15.6 ms, so that over 20 s a step of $u$ is $15.6\ \mathrm{ms} / 20\ \mathrm{s} = 0.08$ %; a first run with $T = 10$ s
gave 0.47 % and 0.94 %. The histogram thus takes between $1.02 - 0.86 = 0.16$ % and $0.94 - 0.47 = 0.47$ % of a core
for $9.6 \times 10^4$ samples a second. In proportion, eight channels at 192 kHz, $1.5 \times 10^6$ samples a second or
16 times as many, would take 16 times as much, 2.6 to 7.5 % of a core. The page reads an update and draws
the plot and the table in 1.2 ms at 256 bins and 2.7 ms at 4096 bins (headless Edge on the same computer,
`scripts_archive/histogram_shots.py`), so that at 3.7 updates a second it spends $1.2 \times 3.7 = 4.4$ ms and
$2.7 \times 3.7 = 10$ ms of each second, 0.4 % and 1.0 % of its main thread. Each update carries 80 bytes of header and
$12 + B$ numbers of 8 bytes per channel: two channels of 256 bins are $80 + 2 \times 8 \times (12 + 256) = 4368$ bytes,
17 kB/s at four updates a second, and two channels of 4096 bins 65 808 bytes, as the live check read them; eight
channels of 4096 bins, the most, would be 263 kB, about 1 MB/s.

**Checks.** `gateway/checks/histogram_check.cpp` sorts the three signals above and Gaussian noise into bins and compares
the counts and the statistics with their exact values and their sampling tolerances; it checks the bins' edges, the
counts below and above the range and at full scale, the combination of blocks against one pass, the last seconds
against the blocks they hold, and the layout of the message (60 checks pass). `frontend/checks/meters_page_check.js`,
in its section on the histogram, checks the page: the message read, the density and the cumulative distribution
against Eq. (136), the normal curve, the table, the status line within its 34 characters, the vertical axis ending on a
labelled step and, for the cumulative distribution, at 1, the Fit button's span, Clear, Hold, the settings' numbers,
the gateway's refusal, and the views asked for while the panel is open (29 checks pass).
`frontend/checks/histogram_live_check.py` runs it through the gateway with the built-in speaker and microphone. The
contract is in the interface note, Section 29.

**Live results.** On the Windows test computer, with two input channels at 48 kHz and tone 0 at 1 kHz and $-16$ dBFS
from the built-in speaker to the built-in microphone, the live check's 68 checks pass. The gateway counted 0.9992 s of
samples per second of wall time over 4 s, missed no frame and sent 3.75 updates a second; every channel's bins and its
samples below and above the range added up to its samples exactly, and the mean from the bins' centres lay within
$10^{-3}$ of a bin of the mean counted. Over the last second, channel 1's RMS was $-25.53$ dB relative to full scale,
and the meters over the same second read $-25.53$ dB as well (0.002 dB apart); the room alone read $-36.3$ dB. The
excess kurtosis was $-1.266$. For a sine of power $P_s$ with the room's noise of power $P_n$ added, taken as Gaussian,
the odd cross terms vanish and the fourth central moment is $\tfrac{3}{2}P_s^2 + 6P_sP_n + 3P_n^2$, so that

$$
\gamma_2 = \frac{\tfrac{3}{2}P_s^2 + 6P_sP_n + 3P_n^2}{(P_s + P_n)^2} - 3 = -\frac{3}{2}\,\frac{P_s^2}{(P_s + P_n)^2}. \tag{142}
$$

With $P_n = (10^{-36.3/20})^2 = 2.344 \times 10^{-4}$ and $P_s + P_n = (10^{-25.53/20})^2 = 2.799 \times 10^{-3}$ (in
$\mathrm{FS}^2$), so that $P_s = 2.564 \times 10^{-3}$, Eq. (142) gives $-1.5 \times (2.564/2.799)^2 = -1.26$. With the range set
to half the tone's amplitude, $\pm A/2$ with $A = \sqrt{2P_s}$, 0.327 of the samples lay above it and 0.326 below,
against $\arccos(1/2)/\pi = 1/3$ for a sine, the room's noise moving samples across the edges. Hold kept the count
still for 1.5 s with the held flag set and no update sent, Clear started it again, the five settings out of range were
refused with the reply in the state, and with the panel closed no update came. Figure 115 shows the panel.

![Figure 115](figures/framework_histogram_page.png)

*Figure 115. The histogram panel on the Windows test computer: tone 0 at 1 kHz and $-16$ dBFS from the built-in speaker
to the built-in microphone, both input channels, 256 bins counted until cleared (2.4 s), after Fit. Each channel shows
the sine's two peaks at its extremes, widened by the room's noise, and its normal curve (dashed) with the same mean,
deviation and number of samples; the table gives the statistics of the samples. Fit chose $\pm 0.5$ FS, the smallest
span holding $\lvert\mu\rvert + 6\sigma = 0.44$ FS of channel 2, while its largest sample was 0.16 FS: a sine's largest
value is only $\sqrt{2}\,\sigma$. Screenshot: `scripts_archive/histogram_shots.py`.*

## 43. Optimising the release package

A release goes to computers the program has not been built on, often over a slower link than the developer's, so it
is worth asking whether the package should be made smaller or faster when it is packed: whether the pages' scripts
should be minified, as web sites minify theirs, and what else the build could do. The answer found here is that
minifying would save little where it counts and add a tool to the pipeline, while three other changes would save more:
pages that the browser keeps and asks for again only when they change, a compressed download of the pages over the
network, and a better-compressed archive. Section 43.1 states what the package and the pages weigh and how they are
served now, Section 43.2 what minifying would save and cost, Section 43.3 what would help more, and Section 43.4 lists
the decisions, which are the user's. Nothing of it is built. The numbers come from
`scripts_archive/web_release_numbers.py`, `web_parse_time.js` and `fig_release_web.py`.

### 43.1 What the package and the pages weigh

The binaries make up most of the archive (Table 83). The pages' scripts are 8 % of it and the rest of the pages 4 %:
whatever is done to the scripts, the archive can shrink by at most that 8 %.

*Table 83. The Windows package built with the preset `package-windows` from the commit 43f1b85 with changes not yet
committed (its name ends in `dirty`), by part: the size unpacked and the compressed size of the part's entries in the
zip.*

| Part | Unpacked | In the zip | Share of the zip |
|---|---|---|---|
| `bin/`: the engine, the gateway (with HDF5 and zlib), the recorder | 6696.5 KiB | 2947.1 KiB | 85 % |
| `web/*.js`: the pages' scripts | 890.8 KiB | 268.4 KiB | 8 % |
| The rest of `web/`: HTML, style sheets, fonts | 399.5 KiB | 125.6 KiB | 4 % |
| The launcher, `README.txt`, `VERSION` | 203.5 KiB | 100.8 KiB | 3 % |
| `licenses/` | 34.4 KiB | 13.8 KiB | 0.4 % |
| All | 8224.7 KiB | 3455.7 KiB | |

A page loads its HTML, its scripts and its style sheets, and the fonts once (Figure 116): the main page 14 files and
403.8 KiB, the Generator page 335.7 KiB, the smallest, the Files page, 125.4 KiB, on main d86fdab. The scripts, 999.3 KiB
in all, are 35 % comments and indentation. The gateway serves every page file as it is on disk, read at each request, uncompressed, and with `Cache-Control: no-store`
(`gateway/src/server.cpp`, `static_handler`), so that an edited page is never shown from a cache; only the fonts, 50.9 KiB
in six WOFF2 files, are cached for a day. Every page load and every switch between pages therefore fetches the page's
files again.

![Figure 116](figures/framework_release_web.png)

*Figure 116. The bytes each page loads (its HTML, its scripts and its style sheets; the fonts come once and are cached
a day), as they are, compressed by gzip at level 6, with the scripts' comments and indentation taken out, and both.
Data: `scripts_archive/web_release_numbers.py` on main d86fdab; drawing: `scripts_archive/fig_release_web.py`.*

### 43.2 Minifying would save little where it counts

A minifier takes out comments and indentation, renames local variables to short names and rewrites the code more
compactly. Its safe first part, comments and indentation out with every name kept, was measured: a small tokenizer
that knows strings, template literals and regular expressions took them out of the 27 scripts, and every result still
parses (`node --check`).

**The download.** Stripping takes 36 % off the scripts' compressed size, so the archive would lose

$$
\Delta A = f\,S_\mathrm{js} = 0.36 \times 268.4\ \mathrm{KiB} = 96.6\ \mathrm{KiB}, \qquad
\frac{\Delta A}{A} = \frac{96.6}{3455.7} = 2.8\ \%, \tag{143}
$$

with $f$ the share stripping takes off the compressed scripts, $S_\mathrm{js}$ their compressed size in the archive
and $A$ the archive's (Table 83). A full minifier, renaming and rewriting as well, would take off more of the scripts,
but never more than their 8 % of the archive.

**Loading a page.** A page of $B$ bytes takes

$$
t = \frac{8B}{R} \tag{144}
$$

to transfer over a link of $R$ bits per second: the main page, $B = 403.8$ KiB $= 413\,491$ bytes, takes
$8 \times 413\,491 / (100 \times 10^{6}\ \mathrm{s^{-1}}) = 33$ ms over 100 Mbit/s and 0.33 s over 10 Mbit/s; on the computer
the gateway runs on, it does not cross a network at all. Once loaded, the main page receives its live data at about
1 MB/s (the performance review, `performance_review.md`), so its whole load is less than half a second of what it then
receives every second. Stripping would bring the main page to 297.3 KiB, 24 ms over 100 Mbit/s.

**Compiling the scripts.** V8, the engine of Chrome and Edge, run in Node, compiled all 27 scripts in 18.3 ms as they
are and in 17.7 ms stripped (median of 20 compilations each; in a second run, with other programs busy, 28.0 and 23.5
ms). The main page loads 291.3 KiB of the 999.3 KiB of scripts, so stripping saves at most a few milliseconds of
its start.

**What it costs.** The pipeline is CMake and C++ with Python and Node for the checks; minifying adds a JavaScript
toolchain (a minifier from npm, with its own dependencies) to every release build. The package would then ship
scripts other than those the checks run, which load `frontend/web` as it is, so the page checks would have to run on
the minified files as well. An error a user reports would point into a line of minified code, unless source maps are
built and kept. And the package's scripts are readable now: a user of an MIT program can read and change what runs
in their browser. Minifying is therefore not worth its cost while the pages are served from the user's own computer
or network.

### 43.3 What would help more

1. **Pages that the browser keeps until they change.** In a package the pages change only with a release, so the
   gateway could send `Cache-Control: no-cache` with an `ETag` made from the release's version and the file's size and
   time in place of `no-store`. The browser then asks again at every load, as now, and receives a short
   `304 Not Modified` with no body while the file is unchanged: a page switch or a reload after the first load costs
   about one round trip per file instead of the whole page (Figure 116), and a page is never shown stale. A developer's
   build, which serves the source tree, keeps `no-store`.
2. **Compressed pages over the network.** The gateway already links zlib, statically, for HDF5's deflate filter. It
   could deflate each page file once, keep the result in memory against the file's size and time, and send it with
   `Content-Encoding: gzip` to a browser that asks for it: the main page would cross the network as 120.7 KiB instead
   of 403.8 KiB (Figure 116), 70 % less, which matters on Wi-Fi and slower links and not on the same computer.
3. **A better-compressed archive.** The same files packed as a tar compressed by xz at its highest level take 2.39 MB
   against the zip's 3.56 MB, a third less, for the Windows package, measured by repacking its contents; most of the
   saving is in the binaries, which zip's deflate compresses less well. A `.tar.xz` suits Linux, where tar and xz are
   at hand; on Windows the zip opens without any other program, and an archive of another kind asks some users for
   one.
4. **The binaries, 85 % of the archive.** The package builds with CMake's Release flags: `/O2 /Ob2` and
   `/INCREMENTAL:NO` with MSVC, `-O3` with GCC, and no link-time optimisation. MSVC's `/O2` already compiles each
   function into a section of its own (`/Gy`), and its linker drops unreferenced ones (`/OPT:REF`) and merges equal
   ones (`/OPT:ICF`), on by default when no debug information is linked; GCC does neither unless asked, so on Linux
   `-ffunction-sections -fdata-sections` with `-Wl,--gc-sections` could drop the unused parts of HDF5 and CivetWeb from
   the 8.4 MB gateway. Link-time optimisation (`/GL` with `/LTCG`, `-flto`) can make the code smaller and faster across
   files at the price of a longer build; what it gains in the engine's processing should be measured with the
   existing profilers (`perf_profile.py`) before it is adopted.
5. **Symbols kept, not shipped.** The package carries no debug information. Building it with `/Zi` and `/DEBUG` (with
   `/OPT:REF` and `/OPT:ICF` then given explicitly, since `/DEBUG` turns them off) or with `-g`, and keeping the PDB
   files or the separated debug files beside each release outside the archive, would let a crash dump that a user sends
   be read, at no cost to the package's size.

Two optimisations are not advised. Instructions of newer processors (`/arch:AVX2`, `-march=native`) would make the
programs stop at once on computers without them, for gains only in loops the compiler can vectorise. Fast
floating-point modes (`/fp:fast`, `-ffast-math`) let the compiler reorder arithmetic and drop the tests for NaN and
infinity, so results change in the last digits that the checks compare to $10^{-9}$ to $10^{-12}$, and guards against
NaN can silently vanish.

### 43.4 Decisions left to the user

Table 84 lists the decisions with their cases and consequences; none is made.

*Table 84. The decisions of optimising the release package, with their cases.*

| Decision | Cases | Consequence |
|---|---|---|
| Minifying the scripts | Not done | Readable scripts in the package, the same files the checks run; 2.8 % more archive (Eq. 143) |
| | Comments and indentation out | 96.6 KiB less archive; the page checks run on the stripped files too |
| | A full minifier with source maps | Up to 8 % less archive; a JavaScript toolchain in the release build; errors read through the maps |
| Caching of the page files | `no-store`, as now | Every load and page switch fetches the page again |
| | `no-cache` with an `ETag` in a package, `no-store` in a developer's build | One round trip per file after the first load; never stale |
| Compression of the page files | None, as now | No cost on the same computer; 3.3 times the bytes on a network |
| | gzip on request, deflated once per file and kept | 70 % fewer bytes on a network; a little memory in the gateway |
| The archive | zip on Windows, gzipped tar on Linux, as now | Opens anywhere without another program |
| | xz-compressed tar on Linux, zip on Windows | A third less on Linux (as measured for the Windows files); Windows unchanged |
| | xz or 7-Zip on both | A third less on both; some Windows users need another program |
| Linking | As now | |
| | Unused sections dropped on Linux | A smaller Linux gateway, by an amount to measure |
| | Link-time optimisation on both | Smaller and possibly faster programs, a longer build; gains to measure |
| Debug symbols | None, as now | A crash dump cannot be read |
| | Built, kept beside each release, not shipped | A crash dump can be read; the package unchanged |

## 44. A time channel: a GPS pulse recorded beside the signal (planned)

A recording now gives each sample's UTC through the computer's clock (Section 41.7), to about a millisecond. Some
measurements need more: lining up recordings made on different computers to within a sample, timing an event against a
GPS-timed instrument, or following the card's rate second by second. This section notes how far the computer's clock
can go, and the design that goes below a sample, for later; nothing of it is built.

The unit of the comparison is one sample period,

$$T_s = \frac{1}{f_s} = \frac{1}{48\,000\ \mathrm{s^{-1}}} = 20.8\ \mathrm{\mu s}, \tag{145}$$

at the rate $f_s$ of 48 kHz (5.2 µs at 192 kHz).

### 44.1 How precisely the computer's clock gives a sample's time

A sample's UTC goes through three links (Figure 117): from the sound at the converter to the packet's time on the
engine's packet clock, from that clock to the computer's clock, and from the computer's clock to UTC.

**The computer's clock against UTC** is as good as the way it is kept (Table 85). The Linux test machine runs Ubuntu's
default, `systemd-timesyncd`, a simple time client that does no filtering, against public servers: a few milliseconds,
2.9 ms of jitter at its last poll (Section 41.5).

*Table 85. How closely the computer's clock follows UTC, by how it is kept; typical values.*

| How the clock is kept | Typical accuracy | What limits it |
|---|---|---|
| `systemd-timesyncd` to public servers (the test machine) | a few ms (2.9 ms of jitter, Section 41.5) | no filtering; network paths of unequal delay, which no time client can see |
| chrony to public servers | a few ms; 2 to 3 ms most of the time, with excursions to about 8 ms, in chrony's test [TS1, Section 1] | the same paths |
| chrony to a stratum-1 server on the local network, software timestamps | stable to about 2 µs, with a constant error of about 5 µs, in chrony's example [TS1, Section 2] | software timestamps of unequal delay |
| the same with hardware timestamps in the network cards (`hwtimestamp`) | stable to a few tens of ns; about 250 ns against the server's reference if the PCIe latency's error stays below 100 ns [TS1, Section 3]; sub-microsecond "might be possible" [TS2, Section 2.7] | the PCIe bus between the CPU and the network card |
| PTP (IEEE 1588) with hardware timestamps throughout | tens to hundreds of ns | the hardware |
| a GPS PPS wired to the computer (kernel PPS and chrony) | about a microsecond | interrupt latency |

**The sample against the packet's time** is the harder link, and no time service improves it. The packets' times scatter
about a straight line by 7.3 µs rms for the input on the Windows test computer and by 606 µs (input) and 67 µs (output)
on the Linux test machine, where the engine takes them in software when its thread wakes (Section 41.7); a fit over many
packets averages that down. Two fixed offsets do not average: the instant a driver's time refers to (the transfer, or
the buffer's edge), which belongs to the driver, and the converter's own delay, the group delay of a delta-sigma
converter's digital filter and of its analog filters, which audio converters' datasheets give as tens of sample periods
and which is not known for the test machines' cards. Both are the same in every recording of a device at a rate, so a
loopback measurement against a reference calibrates them once.

So the computer's clock itself can be held to a few microseconds of a stratum-1 server on the local network, and well
below with hardware timestamps; with the time service of today it is a few milliseconds. A sample's UTC through that
clock is then limited by the other link: the packets' scatter, averaged, and the driver's time and the converter's
delay, which only a calibration against a reference removes. Even with a perfect clock it does not go reliably below a
sample without that calibration, and the calibration holds only for that device at that rate.

![Figure 117](figures/framework_time_clock.png)

*Figure 117. A sample's UTC through the computer's clock, as built (Section 41.7): the converter, the driver's packet
time, the recorder's anchors and the computer's clock kept by NTP. Limited: the converter's delay and the driver's time
stay unknown.*

### 44.2 The time channel

The reference goes into the audio itself (Figure 118): a GPS receiver's pulse per second (PPS), attenuated to an input's
level, on a spare input channel beside the signal. Both channels pass through the same converter on the same clock, so
the converter's delay, the driver's time, the operating system and the time service all drop out of the signal's time
against the pulse. What is left is the delay between the two channels, nothing for a converter that samples both at
once, and measurable by feeding one signal to both inputs; and the GPS receiver's own accuracy against UTC, tens of
nanoseconds in a timing receiver's specification.

Each pulse's edge is found finer than a sample by fitting the channel's known response to an edge (its step response,
differentiated by the input's AC coupling, which the template includes) to the recorded samples. For a known waveform in
white noise, the delay's standard deviation is about

$$\sigma_t \approx \frac{1}{2\pi\,\beta\,\mathrm{SNR}}, \tag{146}$$

with $\beta$ the edge's rms bandwidth, below the band's upper limit, and SNR the ratio of its amplitude to the noise's rms.
With $\beta = 10$ kHz and an SNR of $10^3$ (60 dB),

$$\sigma_t \approx \frac{1}{2\pi \times 10^4\ \mathrm{s^{-1}} \times 10^3} = 16\ \mathrm{ns},$$

$1/1300$ of a sample at 48 kHz. Mismatch between the template and the real edge will set the real limit, likely 0.1 to
1 µs, still 20 to 200 times finer than a sample. The edges also give the card's rate each second, from the fractional
sample indices $n_k$ and $n_{k+1}$ of two consecutive edges one second apart:

$$f_\mathrm{card} = \frac{n_{k+1} - n_k}{1\ \mathrm{s}}, \qquad \frac{\sigma_f}{f_\mathrm{card}} \approx \frac{\sqrt{2}\,\sigma_t}{1\ \mathrm{s}} = \sqrt{2} \times 16\ \mathrm{ns} / 1\ \mathrm{s} = 0.023\ \mathrm{ppm}, \tag{147}$$

against the 19 ppm offset and its drift that Section 41.5 found. A pulse marks where a second begins, not which one: the
computer's clock, within milliseconds, names it, or a time code does (the GPS receiver's NMEA sentences on a serial
port, or IRIG-B recorded as audio).

The sidecar would carry a list of the edges: each edge's fractional index in the recording and the UTC second it begins,
with the channel and the fit's residual. Any sample's UTC then follows by interpolating between the edges around it, and
the card's drift between them is in the data.

![Figure 118](figures/framework_time_pps.png)

*Figure 118. The time channel, planned: a GPS receiver's PPS, attenuated, on a spare input beside the signal, through the
same converter on the same clock; each pulse's edge fitted in the recording, the second named by the computer's clock,
the edges with their UTC seconds in the sidecar. The converter's delay cancels between the two channels.*

A third design locks the card's sample clock itself to a GPS-disciplined reference through a word-clock input
(Figure 119). The rate is then exact, but the start of the recording still needs a pulse or a time code, and only interfaces
with a word-clock input can take it; it complements the time channel rather than replacing it.

![Figure 119](figures/framework_time_wordclock.png)

*Figure 119. The sample clock locked to a GPS-disciplined word clock. Limited: it needs an interface with a word-clock
input, and a pulse or a time code for the epoch.*

### 44.3 Choices to make when it is built

*Table 86. The time channel's open choices.*

| Choice | Cases | What follows from them |
|---|---|---|
| The channel | One input of a stereo pair; a channel of a multichannel interface | A stereo card keeps one channel for the signal |
| The pulse's level | A resistive attenuator from the receiver's 3.3 V or 5 V logic to a line input at about −20 dBFS | A margin below clipping; a microphone input, with its bias, does not suit |
| Finding the edge | A template of the channel's response, fitted; or a threshold crossing, interpolated | The template reaches the bound of Eq. (146); the crossing is simpler and coarser |
| Where it is found | The recorder, as the recording runs; an export step afterwards | Live, the sidecar carries the edges at once; afterwards, the fit can be changed and run again |
| Naming the second | The computer's clock; the receiver's NMEA sentences; IRIG-B as audio | The computer's clock needs only to be within half a second; NMEA and IRIG-B need no network |

## 45. The signal-to-noise ratio of a measured frequency response

A frequency response is only as good as its weakest points: where the device attenuates, where the stimulus has little
energy, or where hum and room noise sit, a measured gain and phase can be mostly noise while looking like any other
point of the curve. Until now the FRA page gave one guide to this, the coherence of interfaces.md, Section 13, and only for the stepped
sine with two inputs, from four segments, so that it is coarse and biased upwards (two unrelated signals give
$\gamma^2 \approx 0.25$). The user asked for a signal-to-noise ratio during the frequency-response measurement, for
every method: the stepped sine with one or two inputs, the sweeps, the periodic noises and the maximum-length sequence,
and the external trigger. The user chose the noise that falls on the measured response at each frequency, not the
device's broadband noise, and a panel of its own on the FRA page, like the Coherence panel. This section defines the
number, gives the estimator of each method, and lists the choices made.

### 45.1 The ratio of the response to the noise of its own estimate

Each method estimates the complex response $H(f)$ at its frequencies, a stepped sine at its test frequencies and an
impulse method on the bins of the gated impulse response. Noise that is not locked to the stimulus adds an error
$\Delta H(f)$ to that estimate. The signal-to-noise ratio shown is

$$
\mathrm{SNR}(f) = \frac{|H(f)|^2}{\mathrm{E}\,|\Delta H(f)|^2} , \tag{148}
$$

the power of the response over the expected power of its error, both at the same frequency and after everything the
method does to lower the noise (the dwell of a stepped sine, the periods averaged, the sweep's length, the gate). It is
a property of the measurement, and it rises with a longer dwell or more periods, whereas the device's own
signal-to-noise ratio, which the main page measures from the spectrum (Section 21), does not. For a circular complex
error, half of $\mathrm{E}\,|\Delta H|^2$ lies along $H$ and half across it, so for $\mathrm{SNR} \gg 1$ the standard
deviations of the gain $G = 20 \log_{10} |H|$ and of the phase $\varphi = \arg H$ are

$$
\sigma_G = \frac{20}{\ln 10} \frac{1}{\sqrt{2\,\mathrm{SNR}}}\ \mathrm{dB}, \qquad
\sigma_\varphi = \frac{180^\circ}{\pi} \frac{1}{\sqrt{2\,\mathrm{SNR}}} . \tag{149}
$$

An SNR of 20 dB ($10^2$) gives $\sigma_G = 8.686/\sqrt{200} = 0.61$ dB and $\sigma_\varphi = 57.3^\circ/\sqrt{200} =
4.1^\circ$; 40 dB gives 0.061 dB and $0.41^\circ$; 60 dB gives 0.0061 dB and $0.041^\circ$. The page's information
bubble gives these three cases so that the user can read the panel as error bars.

### 45.2 The stepped sine: the scatter of the response between segments of the window

At each test frequency $f$ the stepped sine fits the response input $y$, and with two inputs the reference input $x$,
over its measuring window of $W$ frames with Hann weights (interfaces.md, Section 13, `fra_stepped_point` and `fra_stepped_pair` in
`engine/src/fra.cpp`). The new estimator cuts the same window into $M$ equal segments and fits each segment in the same
way, with the same exact reference phase, giving the complex amplitudes $Y_m$ and $X_m$ ($m = 1, \dots, M$). With one
input $X_m$ is the stimulus's amplitude at the generator's phase, the same for every segment. The response of segment
$m$ is $H_m = Y_m / X_m$, so that with two inputs the noise on both inputs counts. From their mean and scatter,

$$
\bar H = \frac{1}{M} \sum_{m=1}^{M} H_m , \qquad
\hat v = \frac{1}{M (M - 1)} \sum_{m=1}^{M} |H_m - \bar H|^2 , \tag{150}
$$

$\hat v$ estimates the variance of $\bar H$ without bias. For Gaussian noise $\hat v / \mathrm{E}\,\hat v$ is
distributed as $\chi^2_{2(M-1)} / (2(M - 1))$, so that $\mathrm{E}\,(1/\hat v) = (M-1) / ((M-2)\,\mathrm{E}\,\hat v)$,
while $\mathrm{E}\,|\bar H|^2 = |H|^2 + \mathrm{E}\,\hat v$ and $\bar H$ is independent of $\hat v$. The SNR shown is the
estimate whose expected value is Eq. (148):

$$
\widehat{\mathrm{SNR}} = \frac{M - 2}{M - 1} \cdot \frac{|\bar H|^2}{\hat v} - 1 . \tag{151}
$$

The segments' mean has the same white-noise variance as the whole window's fit, which the page plots as the gain and
phase: a Hann window of $W$ frames has an equivalent noise bandwidth of $1.5 f_s / W$, each segment's fit
$1.5 f_s M / W$, and the mean of $M$ independent segments divides that by $M$:

$$
B_\mathrm{whole} = \frac{1.5 f_s}{W} = \frac{1}{M} \cdot \frac{1.5 f_s}{W / M} . \tag{152}
$$

So Eq. (151) is the SNR of the plotted point, under the assumption that the noise is flat over the segments' bandwidth
$1.5 f_s M / W$. A narrow interference that the whole window rejects but a segment does not, such as mains hum a few
hertz from a low test frequency, lowers the SNR shown below the point's true one; the panel errs on the safe side. The
segment count is $M = \min(16, \max(4, \lfloor c/4 \rfloor))$ with $c = W f / f_s$ the cycles of the test frequency in
the window, so that every segment holds at least four cycles where it can (the window holds at least 16 cycles at the
lowest frequency, `prepare_steps` in `engine/src/fra_run.cpp`). The fit already removes the tone's own image at $-f$ exactly (`demod_result`, a
two-term least-squares fit), so the tone does not leak into the scatter; an offset and the harmonics leak through the
Hann window's sidelobes at four cycles or more by less than $-45$ dB of their own level. The estimate of Eq. (151) has
$2(M - 1)$ degrees of freedom, so it scatters by about $+2.0/-3.7$ dB (one standard deviation of $\hat v$) for $M = 4$
and $+1.0/-1.3$ dB for $M = 16$. A point with no response above the noise has an estimate at or below zero; the
engine stores it as $-30$ dB, which the panel's bubble names as "no response above the noise". Figure 120 shows the
design.

![Figure 120](figures/framework_snr_stepped.png)

*Figure 120. The chosen design for the stepped sine: the measuring window gives the plotted point by one fit, and the
same fit on each of $M$ segments gives the scatter from which the SNR row follows (Eqs. 150 and 151). Drawing:
`scripts_archive/fig_fra_snr.py`.*

### 45.3 The periodic excitations: the alternating sum of the periods

The periodic noises and the MLS average $P$ periods (Section 40, Eq. 124). Their noise follows from the same periods
with alternating signs: the responses of consecutive periods are equal and cancel in pairs, while the noise does not.
With $P' = 2 \lfloor P/2 \rfloor$, the even number of periods used,

$$
d_y[n] = \sqrt{\frac{P'}{P}} \cdot \frac{1}{P'} \sum_{p=1}^{P'} (-1)^p\, y[n_0 + pN + n] , \qquad n = 0, \dots, N-1 ,
\tag{153}
$$

holds only noise, of the same variance as the noise in the mean $\bar y$ of Eq. (124): $\sigma^2/P'$ times $P'/P$.
The reference gives $d_x$ in the same way; a reference taken from the output is periodic and gives $d_x = 0$. To first
order in the noise, Eq. (125) changes by

$$
\Delta H_k = \frac{(D_{y,k} - H_k D_{x,k})\, \bar X_k^*}{|\bar X_k|^2 + \varepsilon_k} , \tag{154}
$$

with $D_{y,k}$ and $D_{x,k}$ the transforms of $d_y$ and $d_x$ over the $N$ frames. Its inverse transform is the noise
impulse response: an impulse response of the noise alone, with the same statistics as the noise in the measured one,
which the run stores beside it on the same frames. A run of one period ($P = 1$) has no second period to compare and no
SNR. A response that changes from period to period, a device still warming up, shows as noise, which is what it is to
the averaged result. Figure 121 shows the design.

![Figure 121](figures/framework_snr_periodic.png)

*Figure 121. The chosen design for the periodic excitations: beside the mean of the periods and its division, the
periods summed with alternating signs and divided to first order (Eqs. 153 and 154) give the noise impulse, which the
gateway gates as it gates the impulse. Drawing: `scripts_archive/fig_fra_snr.py`.*

### 45.4 The sweeps: the noise after the impulse, from a longer record

A synchronised or linear sweep is divided as a whole record (interfaces.md, Section 13, `fra_sweep_deconvolve`). Noise on the response
input at record frame $u$ and frequency $f$ lands in the impulse response at frame

$$
t = u - u_0 - \tau(f) , \tag{155}
$$

with $u_0$ the record frame at which the sweep arrives and $\tau(f)$ the frames from the sweep's start to the moment it
passes $f$ (the division by the sweep's spectrum undoes that delay). The impulse response is kept over the frames
$[-b, a)$, with $b = 0.1\ \mathrm{s} \cdot f_s$ before the origin (for the synchronised sweep, enough for its
harmonics' responses, $b' = \max(0.1\ \mathrm{s},\, L\ln(K + 1))$ of Section 46, Eq. 165, and the record goes on
$b' - b$ frames longer, since Eq. 156 below cancels the record's lead $b$ against the frames kept) and $a$ the alignment search plus the decay tail
after it, $L = a + b$ frames in all. The frames $[a, a + L)$ right after it hold no response: the linear response has
decayed by the end of the tail, and a synchronised sweep's harmonics lie before the origin (Section 21). They hold the
noise of every frequency, as the window $[-b, a)$ does, only if the record covers $u \le u_0 + T_s + a + L$ for the
sweep's last frequency, with $T_s$ the sweep's frames. The record of $R = b + s + T_s + T_t$ frames (alignment search
$s$, tail $T_t$) ends at frame $R$, so the run records

$$
E = a + L - (R - u_0 - T_s) \tag{156}
$$

more frames after it, during which the output is silent. The origin $u_0$ comes from the streams' time stamps, as for
the single-input sweep; where they give none, the run takes the latest origin the record allows, $u_0 = R - T_s$. The
noise impulse is the impulse response's frames $[a, a + L)$, stored on the frames $[-b, a)$, from the same division of
the longer record. With $u_0 = b + \ell$, $\ell$ the path's latency, Eq. (156) gives $E = L + \ell$: at the page's
default settings, a 2 s sweep with a 1 s tail and a search of about 0.53 s at 48 kHz, $L = 0.1 + 0.53 + 1 = 1.63$ s and
the run takes about 1.7 s longer, 3.6 s becoming 5.3 s. A record that would then pass the engine's limit for a sweep
(`kMaxSweepRecord`, $2^{20}$ frames) gives no SNR rather than a refusal. Two designs were rejected. The noise in the
impulse response's own tail, past the frames kept, without a longer record, lacks the noise of the sweep's last
frequencies there (Eq. 155), so it would make the end of the band look cleaner than it is (Figure 123; Section 45.8
measures it at 0.14 of the true noise from 2 to 9 kHz). The input of the moments before the run, which the ring still
holds, costs no time but holds whatever the user played before pressing Start. Figure 122 shows the chosen design.

![Figure 122](figures/framework_snr_sweep.png)

*Figure 122. The chosen design for the sweeps: the record goes on in silence for $E$ frames (Eq. 156), the longer
record is divided as a whole, and the frames right after the impulse are the noise impulse. Drawing:
`scripts_archive/fig_fra_snr.py`.*

![Figure 123](figures/framework_snr_sweep_tail.png)

*Figure 123. The rejected design: the same frames from the record as it was lack the noise of the sweep's last
frequencies, so the top of the band would look cleaner than it is. Drawing: `scripts_archive/fig_fra_snr.py`.*

### 45.5 The external trigger: the frames before the trigger

The external trigger records $b$ frames before the trigger and the tail after it, $L = b + T_t$ frames. Its noise
impulse is the $L$ frames before those, still in the ring: as recorded with one input, and divided by the triggered
reference's spectrum, as the impulse is, with two. A ring that no longer holds them gives no SNR.

### 45.6 The SNR of a gated response

The gateway gates the noise impulse with the same gate as the impulse (`fra_impulse_gate`, interfaces.md, Section 13), giving $N(f)$
on the same bins as $H(f)$. One bin's $|N(f)|^2$ scatters as an exponential variable, by $\pm 100$ % of its mean, so
the gateway averages the noise power over the bins within $\pm 1/12$ octave of each frequency, at least the bin and its
two neighbours:

$$
\widehat{\mathrm{SNR}}(f) = \frac{|H(f)|^2}{\langle |N|^2 \rangle_{f/2^{1/12} \le f' \le 2^{1/12} f}} . \tag{157}
$$

The gain plotted is not averaged that way; the page's smoothing, when chosen, applies to the gain alone as before.

### 45.7 Interface

The stepped result's slot gains an eleventh row (`kFraRows` = 11): the SNR of Eq. (151) in dB, missing where the point
is missing. The impulse slot holds two channels where it held one: the impulse response, then the noise impulse on the
same frames; `channels` = 1 where the run has no noise estimate. Both slots grow, so the results mapping's layout
version becomes 4. The gateway passes row 10 on in `fra_result`, adds `snr_db` to `fra_gate`, and adds an `snr_db`
column to both CSV files. The FRA page shows an SNR panel, against frequency in dB, with an information bubble, for
every method that has an estimate; its information bubble gives the definition, Eq. (149) with its three cases, and
each method's estimator with its equations. The bubble is long, so every information bubble now stops at 400 px high
and scrolls inside (the user's choice; interfaces.md, Section 9.3). The panel's y axis starts at 0 dB, where the
response equals its noise, and goes up in 10 dB steps to the next multiple of 10 dB above the highest point (at least
40 dB), so that runs compare; points below 0 dB, such as the $-30$ dB of a point without a response, extend it
downwards. The Coherence, SNR and Distortion panels fold to their heading with a minimize button, as the main page's
plots do, and the browser remembers each panel's state (the user's choices). Table 87 lists the estimators.

*Table 87. The noise estimate of each method, its cost and when it is missing.*

| Method | Noise from | Extra measuring time | Missing when |
|---|---|---|---|
| Stepped sine, one or two inputs | Scatter of $H_m$ between $M$ segments of the window (Eqs. 150, 151) | None | The point is missing |
| Periodic noise, MLS | Alternating sum of the periods (Eqs. 153, 154) | None | One period averaged |
| Synchronised and linear sweeps | Frames $[a, a+L)$ of the division of a longer record (Eqs. 155, 156) | $E$ frames, about $L$ plus the latency | Longer record passes $2^{20}$ frames |
| External trigger | The $L$ frames before the trigger | None | Ring no longer holds them |

### 45.8 What was checked

The check program `engine/diagnostics/fra_snr_checks.cpp` compares each estimator with the error that Gaussian white
noise of known level actually leaves on the response, over many trials with fixed seeds, through the engine's own
functions; Table 88 gives its results. For the stepped sine the reference is $|H|^2$ over the mean of
$|\hat H - H|^2$ of the whole window's fit over 4000 trials, at an SNR near 30 dB; the error itself agrees with the
Hann window's $6\sigma^2/(W A^2)$ within 2 %. For the periodic excitation (white, order 13, a delay and a two-tap filter)
the reference is the response's error power over the bins of 200 Hz to 8 kHz in 20 trials. For the synchronised sweep
(1 s, 100 Hz to 10 kHz, the record of Eq. 156 with $b = 0.1$ s, a search of 0.2 s, a tail of 0.2 s and a latency of
0.05 s) the reference is the error of the impulse on $[-b, a)$ against a noiseless run, in three bands, over 4 trials.
The gateway's `fra_check` adds a unit impulse with a noise impulse of $\sigma = 10^{-3}$ on 4096 frames: the noise power
read back from the SNR of Eq. (157) is 1.006 times $\sigma^2 n$, the expected power of every bin, and the gain is the
same with and without the noise impulse. The page's `fra_page_check.js` checks that the panel shows for a result with an
SNR and hides without one, for the stepped and the gated results, the value at the cursor, the axis labels (0 to 70 dB
in steps of 10 dB for a highest point of 61.25 dB, and no label between the steps), and that each of the three panels
folds and unfolds with its button and the state is stored. Not yet checked: a run on the sound card, which the user
chose to leave until a loopback cable is fitted, since the built-in speaker and microphone would measure mostly the
room, and the external trigger's noise, which needs an outside pulse.

*Table 88. Each estimator's mean against the error that the noise actually leaves (ratio; 1 is exact).*

| Case | Ratio | Tolerance |
|---|---|---|
| Stepped sine, one input, 1 kHz, window 0.24 s, $M = 16$ | 1.020 | 0.06 |
| Stepped sine, one input, 100 Hz, window 0.24 s, $M = 6$ | 1.010 | 0.06 |
| Stepped sine, one input, 100 Hz, window 0.16 s, $M = 4$ | 1.014 | 0.08 |
| Stepped sine, two inputs, noise on both, 1 kHz | 0.992 | 0.06 |
| Periodic white noise, 4 periods, reference from the output | 1.012 | 0.05 |
| Periodic white noise, 5 periods (4 used for the noise) | 0.999 | 0.05 |
| Periodic white noise, 4 periods, recorded reference with noise | 0.994 | 0.05 |
| Sweep, longer record, 150 to 500 Hz | 1.076 | 0.15 |
| Sweep, longer record, 500 Hz to 2 kHz | 1.012 | 0.15 |
| Sweep, longer record, 2 to 9 kHz | 1.018 | 0.15 |
| Sweep, rejected design (no longer record), 150 to 500 Hz / 0.5 to 2 kHz / 2 to 9 kHz | 0.939 / 0.771 / 0.139 | under 0.5 at the top |

### 45.9 Choices made, which the user may change

- The segment count of the stepped sine, $M = \min(16, \max(4, \lfloor c/4 \rfloor))$: more segments give a steadier
  estimate but fewer cycles per segment.
- The floor of $-30$ dB for a point with no response above the noise.
- The noise power averaged over $\pm 1/12$ octave for the gated response.
- The sweeps always record the extra $E$ frames, about 1.7 s at the page's defaults; a setting could make it optional.
- A periodic run of one period has no SNR.

## 46. Harmonics from a synchronised sweep

A device's harmonic distortion against frequency is the measurement that audio programs draw most often after the
frequency response, and one exponential sweep of a few seconds gives it for every harmonic at once. ARTA and REW draw
their distortion graphs this way [M2, §6.1.8, pp. 104–107; M6, graph_distortion.html], and the feature comparison
counts it as "Harmonic responses from a sweep" (Table 29). The program already measures the same quantity by steps:
the frequency-response page's stepped sine and the Sweeps page read the harmonics of a tone held at each frequency
(Sections 33 and 35), more slowly and more accurately [M3, pp. 3–5]. The engine's swept sine deconvolves the whole
recording, and the harmonics' responses are in that deconvolution, but the run keeps only the window around the linear
response (Section 20). This section adds what is missing: the engine keeps the part of the response that holds the
harmonics, the gateway turns each harmonic's response into its level against frequency, and the page draws it.

**Where each harmonic lies.** The engine's synchronised sweep (excitation 0, `gen_sweep_phase`) has the phase

$$
\varphi(t) = 2\pi f_1 L \left(e^{t/L} - 1\right), \qquad L = \frac{n}{f_1}, \tag{158}
$$

for the band $f_1$ to $f_2$, with $L$ the rate constant and $n$ a whole number of cycles chosen so that the sweep lasts
about the length asked for (interface note, Section 13). Its frequency is $f(t) = f_1 e^{t/L}$. A device that distorts
turns the sweep into the sum of its harmonics, the $k$-th carrying the phase $k\varphi(t)$. Shifted by $L \ln k$, the
sweep's phase is

$$
\varphi(t + L\ln k) = k\varphi(t) + 2\pi f_1 L\,(k - 1), \tag{159}
$$

so that the $k$-th harmonic at the time $t$ is the sweep itself $L \ln k$ later, less $n(k - 1)$ whole cycles. After
the deconvolution by the sweep, the response is therefore the sum $h(t) = \sum_k h_k(t + L\ln k)$: the linear response
$h_1$ at its place, and the response of the $k$-th harmonic $h_k$ at $L \ln k$ ahead of it, each in phase because $n$
is whole [A5, p. 6; A6, equations 10 and 33].

**The level of a harmonic.** A sine of amplitude $A$ at the frequency $f$ through the device gives harmonics of the
amplitudes $A_k(f)$, and the harmonic distortion of order $k$ is $A_k/A_1$, as the stepped sine reads it. The $k$-th
harmonic of the sweep is itself a sweep of amplitude $A_k$ with the same rate constant: its frequency $k f(t)$ grows
by the factor $e$ in the time $L$, as the sweep's does. By the principle of stationary phase, the spectrum of such a
sweep at the frequency $\nu$ has the magnitude $\tfrac{1}{2} A_k \sqrt{L/\nu}$, that of the sweep itself
$\tfrac{1}{2} A \sqrt{L/\nu}$, and their ratio leaves $A_k/A$ at every $\nu$. The transform $H_k$ of the windowed
$h_k$ thus holds at $\nu = kf$ the harmonic that the input made at $f$, and

$$
\mathrm{HD}_k(f) = \frac{A_k(f)}{A_1(f)} = \frac{\lvert H_k(kf)\rvert}{\lvert H_1(f)\rvert}. \tag{160}
$$

This is the ratio of the harmonic responses that Section 21 takes from the same sweep [A6, equations 10 and 34].

The level holds at the sweep's amplitude, as a stepped sine's holds at its level, and like it includes the
interface's own distortion.

**The windows.** The gateway cuts each response out of the impulse result with a window around

$$
t_k = t_1 - L\ln k, \qquad w = \min\!\left(0.8\,L\ln\frac{K}{K - 1},\; 0.1\ \mathrm{s}\right), \qquad p = \frac{w}{5}, \tag{161}
$$

from $t_k - p$ to $t_k + w$, with half-Hann tapers of $p$ at both ends, for $k = 1$ to $K$: $t_1$ is the linear
response's peak, $w$ the part after $t_k$, four fifths of the smallest gap between two harmonics' places (that between
$K$ and $K - 1$) but at most 0.1 s, for the noise's sake (Eq. 167), and $p$ the part before it. Every response, the linear one included, has the same window, so that
their spectra are smoothed alike. The harmonics read are 2 to $K = \min(5, \lfloor f_2/f_1 \rfloor)$, as many as the
band allows up to the 5th, the harmonics that the Sweeps page and the Meters page read. Each window is transformed
with zero padding to a power of two of at least twice its length and half the sample rate, as the gate is.

**The frequencies read.** The levels are read on a grid of 24 frequencies per octave from $f_1$, each from the mean
power over its band of a 24th of an octave,

$$
P_k(\nu) = \left\langle \lvert H_k \rvert^2 \right\rangle_{\nu\,2^{-1/48}}^{\,\nu\,2^{1/48}}, \qquad
\mathrm{HD}_k(f) = \sqrt{\frac{P_k(kf)}{P_1(f)}}, \tag{162}
$$

or from the power interpolated at $\nu$ where the band holds fewer than two bins of the transform. Every point thus
stands for its own band, and the grid leaves no frequency out. Three things limit the range. The sweep starts and
ends with raised-cosine fades of $\tau = 20$ ms (`prepare_sweep`), over which the reference is weaker than the
device's output assumes; a harmonic read where its fundamental or the harmonic itself lies in a fade reads too high
or too low. The window's short length smooths the response's edge at $f_1$ over a few multiples of its resolution
$1/(w + p)$. A level is therefore read only where

$$
f \ge \max\!\left(f_1\,e^{\tau/L},\; f_1 + \frac{5}{w + p}\right), \qquad f \le \frac{f_2\,e^{-\tau/L}}{k}. \tag{163}
$$

The total harmonic distortion is that of the harmonics read at $f$,

$$
\mathrm{THD}(f) = \sqrt{\sum_{k} \mathrm{HD}_k(f)^2}, \tag{164}
$$

over every $k$ from 2 to $K$ with a level at $f$, as the stepped sine sums the harmonics in band; it holds no noise.
With the input filter on, each level is corrected by the filter at both frequencies,
$\mathrm{HD}_k \lvert F(f)\rvert / \lvert F(kf)\rvert$, with $F$ the filter's response ratio of the response input to the
reference (interface note, Section 20.4), as the stepped sine's harmonics are.

**What the engine keeps.** The run keeps the deconvolved response from

$$
b = \max\!\left(0.1\ \mathrm{s},\; L\ln(K + 1)\right) \tag{165}
$$

ahead of the reference origin for the synchronised sweep, instead of 0.1 s, so that the window of the $K$-th
harmonic and the place of the next one are in the impulse result; the other excitations keep 0.1 s. The capture is
unchanged: the response ahead of the origin comes from the circular deconvolution, whose length of at least twice
the record leaves the harmonics clear of the causal part. The impulse result holds at most 524 288 frames
(`kImpulseMaxFrames`); where $b$ with the search and the tail would pass it, $b$ is shortened to fit, and the
harmonics whose windows no longer fit are reported as cut, with the remedy (a shorter tail or sweep).

**The noise floor.** Each level comes with the floor that the measurement's noise sets on its reading: the same
reading, Eq. (162), of a window of the same length $w + p$ at the end of the decay tail, from $T_\mathrm{tail} - (w + p)$
to $T_\mathrm{tail}$ after the origin, with $T_\mathrm{tail}$ the decay tail asked for, where neither the response nor
a harmonic lies,

$$
N_k(f) = \sqrt{\frac{P_n(kf)}{P_1(f)}}, \tag{166}
$$

with $P_n$ the noise window's band power. Noise at the frequency $\nu$ reaches the deconvolved response at the time
$\tau$ from the capture at $\tau + L\ln(\nu/f_1)$ after the origin, the moment the sweep passed $\nu$ shifted by
$\tau$. The capture covers the sweep's length $L\ln(f_2/f_1)$ and the tail after the origin for certain, so that a
window ending at $T_\mathrm{tail}$ holds the noise of every frequency of the band, while the impulse result's last
part, the slack of the alignment's search, may not: a first version that took the result's last frames read a floor
that fell away at the top of the range. A level within about 10 dB of its floor is as much the floor's reading as the
harmonic's, and an upper bound on the harmonic. The floor is the noise after the sweep; noise that comes only while
the sweep plays is not in it. How far it lies below the fundamental follows from the energy each holds in a band
around $f$. The windowed linear response holds $\lvert G(f)\rvert^2 = P_\mathrm{rx}/(A^2/2)$, with $G$ the path's
gain and $P_\mathrm{rx}$ the mean square of the fundamental as received. The sweep's spectrum has the energy density
$\lvert X(\nu)\rvert^2 = (A^2/2)\,L/\nu$, the power $A^2/2$ for the time $L\,d\nu/\nu$ that it spends in
$d\nu$, so that the deconvolved noise of density $N_0$ holds $N_0\,\nu\,T_w / ((A^2/2)\,L)$ in a window of the
length $T_w = w + p$. At $\nu = kf$ their ratio is

$$
\frac{1}{N_k(f)^2} \approx \frac{P_\mathrm{rx}\,L}{k f\,N_0(kf)\,T_w}. \tag{167}
$$

With $T_w$ growing as $L$, a longer sweep would buy resolution and no lower floor; the cap of Eq. (161) lets a sweep
longer than the one that reaches it lower the floor by $10\log_{10}$ of the ratio of its $L$ to that sweep's, less
that of the windows' lengths.

**Where it is computed.** Three designs were weighed (Figure 124, Figure 125 and Figure 126). The gateway already
transforms windows of the impulse result for the page's gate, off its event loop, and corrects them for the input
filter; cutting out the harmonics' responses is the same work at $K + 1$ places, once per run (Figure 124). The page
fetches the impulse's samples and could do it too, but the levels would then live in that page alone, without the
input filter's correction and out of the Files page's reach (Figure 125). The engine could do it after the
deconvolution, but that would need rows of its own in a results slot, in the program that keeps the real-time
streams, for work that needs no real time (Figure 126).

![Figure 124](figures/framework_sweepharm_gateway.png)

*Figure 124. The chosen design: the engine keeps the deconvolved response from ahead of the last harmonic; the
gateway cuts out each harmonic's response with a window, transforms it and divides its level by band by the linear
response's; the FRA page draws the harmonics and the THD against frequency. Drawing:
`scripts_archive/fig_sweep_harmonics.py`.*

![Figure 125](figures/framework_sweepharm_page.png)

*Figure 125. A limited design: the page computes the levels from the impulse samples it fetches, so that they live in
that page only, without the gateway's input-filter correction. Drawing: `scripts_archive/fig_sweep_harmonics.py`.*

![Figure 126](figures/framework_sweepharm_engine.png)

*Figure 126. The design not taken: the engine computes the levels after the deconvolution and publishes them in a
results slot of a new layout. Drawing: `scripts_archive/fig_sweep_harmonics.py`.*

**The method checked in a prototype.** `scripts_archive/sweep_harmonics_prototype.py` plays the engine's synchronised
sweep, with its fades, at $A = 0.5$ FS through the polynomial $x + 0.02x^2 + 0.04x^3 + 0.01x^4 + 0.02x^5$, each
harmonic synthesised at the sweep's amplitude and faded out between 0.40 and 0.45 of the sample rate as a converter
passes it, deconvolves the response by the engine's regularised division and reads the levels by Eqs. (161) to (163).
The exact levels follow from the polynomial: $-45.07$, $-50.85$, $-76.20$ and $-82.22$ dBc for the 2nd to the 5th
harmonic. Over each harmonic's range of Eq. (163), from 20 Hz to 20 kHz at 48 kHz, the levels read lie within
0.16 dB of these for sweeps of 0.5, 2 and 8 s, and within 0.28 dB for 1 s, the largest errors at the ends of
the ranges. Without the limits of Eq. (163), the fades put errors of 0.4 dB at the top of a 2 s sweep's range and of
25 dB at that of a 0.5 s sweep, whose last 20 ms cover everything above 13 kHz. Figure 127 shows the deconvolved
response with the windows.

![Figure 127](figures/framework_sweepharm_response.png)

*Figure 127. The deconvolved response of the simulated device for a sweep of 2 s from 20 Hz to 20 kHz at 48 kHz
($L = 0.3$ s), its magnitude against time from the linear response's peak, with the window of every response shaded:
the 2nd to the 5th harmonics' responses lie at $-L\ln k$, and the floor near $-90$ dB is the ringing of the
deconvolution's band edges at $f_1$ and $f_2$, outside the bands read. Drawing:
`scripts_archive/fig_sweep_harmonics.py`, from the prototype's data.*

For the page's default sweep, 2 s from 100 Hz to 10 kHz, Eq. (158) gives
$n = \mathrm{round}(100 \times 2 / \ln 100) = 43$ cycles and $L = 0.43$ s; Eq. (161) gives $w = 0.8 \times 0.43 \times \ln 1.25 = 76.8$ ms and $p = 15.4$ ms, a
resolution of $1/(92.1\ \mathrm{ms}) = 10.9$ Hz; and Eq. (163) reads the levels from
$\max(100\,e^{0.02/0.43},\, 100 + 5 \times 10.9) = 154$ Hz up to $10\,000\,e^{-0.02/0.43}/k = 9550/k$ Hz: 4.8 kHz
for the 2nd harmonic and 1.9 kHz for the 5th. The engine keeps $b = 0.43 \ln 6 = 0.77$ s ahead of the origin.

**The settings.** Table 89 lists the choices with their cases and the one taken; the user asked for the feature and
may change any of them.

*Table 89. The harmonics from a synchronised sweep: the choices, their cases and the one taken.*

| Setting | Cases | Taken |
|---|---|---|
| Where the levels are computed | The gateway, from the impulse result; the page, from the samples it fetches; the engine, in a results slot | The gateway (Figure 124) |
| Harmonics | 2 to 5, as the Sweeps and Meters pages read them; 2 to 9 | 2 to $K = \min(5, \lfloor f_2/f_1 \rfloor)$ |
| Windows | One length for all, from the smallest gap (Eq. 161); a length per harmonic from its own gap; at most 0.1 s, or as long as the gap allows | One length for all, the linear response's included, at most 0.1 s (after the live run) |
| Noise floor | A window of the same length at the end of the decay tail (Eq. 166); none | Each harmonic's floor and the THD's in the message, the 2nd's drawn dashed (after the live run) |
| Frequencies | 24 per octave, each the mean power of its band (Eq. 162); the transform's bins | 24 per octave |
| Range | Limited by the fades and the window's resolution (Eq. 163); the whole band | Limited by Eq. (163) |
| THD | The harmonics read at each frequency (Eq. 164); only where all are read | Those read at each frequency |
| When | Once per run, when a synchronised sweep's impulse arrives; on the page's request | Once per run |
| Where shown | The FRA page's distortion plot, with the impulse plot marking the harmonics' places | The distortion plot, and the marks in the impulse plot |
| Corrections | The input filter at $f$ and $kf$, as for the stepped sine; the loopback compensation | The input filter only, as for the stepped sine |

The levels come to the pages in a message of their own, `fra_harmonics`, with the run, the frequencies, the levels in
dBc and the THD with their noise floors, the harmonics read and those cut, and the windows; the Distortion plot's own
Save CSV writes them, since their frequencies are not the gated response's. The contract is in the interface note,
Section 13.3.

**Checks.** `gateway/checks/sweep_harmonics_check.cpp` plays the synchronised sweep through the same polynomial with
band-limited harmonics, deconvolves it by the engine's regularised division and checks the levels against the exact
ones (within 0.16 dB, as the prototype read them), the range of Eq. (163), the THD of Eq. (164), the harmonics cut
when the response kept is short, the input filter's correction with a real high-pass on the response, the noise
floor (at $-94$ dBc without noise; with white noise over the whole record, the 2nd harmonic reading the power sum of
its level and its floor within 0.11 dB and the 5th, far under its floor, reading the floor), the window's cap for an
8 s sweep, the message and the poll's order (81 checks pass). `frontend/checks/fra_page_check.js`, in its section on
the sweep's harmonics, checks the plot, the readout with the noise floor, the message line, the marks in the impulse
plot and the CSV (14 checks pass). `frontend/checks/fra_live_check.py`, in its part 6, runs a sweep through the
gateway with the built-in speaker and microphone and checks the impulse kept, the message, the levels over each range
with their floors and the THD, and compares the 2nd and 3rd harmonics with the stepped sine's at the same level by
their floors (117 checks pass).

**Live results.** On the Windows test computer, through the built-in speaker and the built-in microphone, with the
page's default sweep (2 s from 100 Hz to 10 kHz at $-16$ dBFS, a tail of 1 s), the impulse result
starts $L\ln 6 = 0.77$ s ahead of the origin, and `fra_harmonics` holds the four harmonics over their ranges of
Eq. (163), from 154 Hz up to 4.8 kHz for the 2nd and 1.9 kHz for the 5th, with no harmonic cut (Figure 128 and
Figure 129). Through this path every level read lies within 10 dB of its noise floor, and the stepped sine at the same
level reads the 2nd and 3rd harmonics 12 to 18 dB lower (the median over three runs): the sweep's levels here are its
floor, $-20$ to $-40$ dBc, and the device's harmonics, $-35$ to $-60$ dBc by the stepped sine, lie under it. Eq. (167)
with the room's noise as the live check measured it with nothing playing ($-72$ dBFS per bin of 5.9 Hz at 1 kHz,
falling to $-87$ dBFS at 5 kHz) and $P_\mathrm{rx}$ at $-25.5$ dB relative to full scale, as the Meters page read the
1 kHz tone at this level, puts the 2nd harmonic's floor near $-39$ dBc at 1 kHz; the floor read there is near
$-25$ dBc. The noise in the response is thus some 14 dB above that of the quiet room, and the floor is flatter with
frequency than the room's noise; what adds it, whether the room's noise moving between the measurements, the device's
or the converter's processing in shared mode, or the streams' timing, was not settled. Windows' input processing
switched off ("raw") changed the floor by less than its scatter. The floor scales with the sweep's length as Eq. (167)
says: an 8 s sweep, its window at the cap ($w + p = 120$ ms), lowered it by 4 to 6 dB against the 2 s sweep (from
$-26.6$ to $-32.0$ dBc at 1.17 kHz and from $-34.6$ to $-40.3$ dBc at 2.9 kHz), where Eq. (167) gives
$10\log_{10}(1.74/0.43) - 10\log_{10}(120/92) = 4.9$ dB; before the cap, an 8 s sweep did not lower it. Below about
300 Hz some levels stand up to 15 dB above the floor while the stepped sine reads lower still, noise that the tail
does not hold. In this room, then, the stepped sine and the Sweeps page are the tools for harmonics below about
$-30$ dBc; the sweep's harmonics need a quieter path, such as an interface's output cabled to its input, a higher
level, or a longer sweep.

![Figure 128](figures/framework_sweepharm_page_distortion.png)

*Figure 128. The FRA page's Distortion plot for the page's default sweep through the built-in speaker and microphone:
the THD and the 2nd to the 4th harmonic, and the 2nd harmonic's noise floor (dashed, grey), with the readout at
259 Hz. The levels follow the floor: here they are the measurement's noise, not the speaker's distortion, which the
stepped sine reads 12 to 18 dB lower. Screenshot: `scripts_archive/sweepharm_shots.py`.*

![Figure 129](figures/framework_sweepharm_page_impulse.png)

*Figure 129. The impulse plot of the same run over the whole record kept, from $-0.77$ s to 2 s, with the places of
the 2nd to the 5th harmonic marked at $-L\ln k$ ahead of the linear response's peak, the gate shaded around it.
Screenshot: `scripts_archive/sweepharm_shots.py`.*

## 47. Room-acoustic parameters from an impulse response

The frequency-response page already measures impulse responses by sweeps, periodic noise, maximum-length sequences and
external triggers, and ARTA and REW turn those responses directly into the room-acoustic parameters of ISO 3382
[M2, §7; M6, graph_rt60.html; AC1; AC2]: the reverberation times $\mathrm{EDT}$, $T_{20}$ and $T_{30}$, the speech and
music clarities $C_{50}$ and $C_{80}$, the definition $D_{50}$, the centre time $T_s$ and the Schroeder decay curve per
octave band. In Table 29 this is the row "Room parameters (ISO 3382)". As with the sweep harmonics of Section 46, the
engine needs no change: the gateway computes the parameters once when a complete impulse response arrives, broadcasts
them in a `fra_room` message, and the FRA page displays the band table, the Schroeder decay plot and a CSV download.

**Start and end of the response.** ISO 3382-1 defines the arrival time $t_0$ of the impulse response $h(t)$ as the first
sample that reaches 20 dB below the response's peak magnitude [AC1]: the gateway searches backwards at most 0.1 s from
`peak_frame` and takes the first frame $f$ with $\lvert h[f]\rvert \ge 0.1\,\lvert h[f_\mathrm{peak}]\rvert$. For
swept-sine excitations (`excitation` 0 or 1), the impulse response is covered at every frequency of the sweep up to the
end of the decay tail $T_\mathrm{tail}$ after the origin (Section 46), so the analysed record stops at
$\min(\text{end\_frame},\, \mathrm{round}(T_\mathrm{tail}\,f_s))$; for periodic noise, MLS and external triggers it
runs to `end_frame`. An all-zero impulse or a record shorter than 50 ms after $t_0$ returns no bands and a message
explaining why.

**Octave bands and time-reversed filtering.** The gateway analyses the broadband response first, then every base-10
octave band [GF2] from nominal 63 Hz to 8 kHz whose band edges lie inside the measured band $[f_\mathrm{lo},\,
\min(f_\mathrm{hi},\, 0.45\,f_s)]$:

$$
f_m = 1000 \times 10^{0.3 m}, \qquad f_1 = f_m\,10^{-0.15}, \qquad f_2 = f_m\,10^{0.15}, \qquad m \in \{-4,\dots,3\}. \tag{168}
$$

Each band-pass filter is a 3rd-order Butterworth prototype transformed to a six-pole band-pass (`lp2bp`) with bilinear
prewarping of $f_1$ and $f_2$ and applied as second-order sections (`sosfilt`). As recommended by ISO 3382-2 [AC2], the
gateway filters the time-reversed impulse response $x[n - 1 - i]$ and reverses the output back before squaring, so that
the filter's own ringing falls ahead of $t_0$ rather than lengthening the measured decay. When a band's bandwidth-time
product satisfies $(f_2 - f_1)\,T < 4$ (using $T_{20}$ or, if unavailable, $\mathrm{EDT}$), the filter still limits the
shortest measurable decay and the band's `note` flags `"bandwidth times T under 4: the filter shortens the decay"`.

**Lundeby truncation and tail compensation.** Integrating a noisy squared response $e[i] = y[i]^2$ backwards to the end
of the record adds the noise floor's integral to the whole curve and bends the late decay upward. The gateway follows
Lundeby's iterative truncation and compensation [AC4]:

1. Average $e[i]$ in 10 ms blocks (`envelope`), find the peak level $L_\mathrm{start}$, estimate the initial noise floor
   $L_n$ from the mean of $e[i]$ over the last tenth of the record, fit a straight line $a + b t$ in dB from the peak
   down to $L_n + 10$ dB, and take their intersection $t_c = (L_n - a)/b$ as the initial crossing.
2. Iterate up to five times: choose block length $\Delta t = (10 / (-b)) / 5$ (five blocks per 10 dB of decay),
   re-estimate $L_n$ from the time where the line drops to $L_n - 10$ dB (clamped to at least the last tenth), fit the
   late decay between $L_n + 25$ dB and $L_n + 5$ dB, and update $t_c = (L_n - a)/b$ until $t_c$ moves by less than one
   block.
3. Check whether the record actually reached the noise floor by comparing the first and second halves of the last tenth:
   if the mean square drops by more than $\max\!\left(1\ \mathrm{dB},\; 3\sqrt{2}\cdot 4.34 / \sqrt{B T_h}\right)$, where
   $B = \min(\Delta f,\, f_s/2)$ and $T_h$ is half the last tenth, the tail is still decaying and the band's `note`
   reports `"the decay does not reach the noise inside the record"`.
4. Replace the energy past the crossing $n_c = \lfloor t_c f_s \rfloor$ with the analytical integral and first moment of
   the late-decay exponential $e(t) = 10^{(a + b t)/10}$, decay constant $k = -b\ln 10 / 10$:

$$
C = f_s \frac{e(t_c)}{k}, \qquad M_C = C\left(t_c + \frac{1}{k}\right). \tag{169}
$$

**Schroeder integration and reverberation times.** With the tail compensation $C$, Schroeder's backward-integrated decay
curve [AC3] is

$$
E[i] = C + \sum_{j=i}^{n_c - 1} e[j], \qquad D[i] = 10\log_{10}\frac{E[i]}{E[0]}, \qquad 0 \le i < n_c. \tag{170}
$$

Least-squares lines are fitted to $D(t)$ over the ISO 3382-1 ranges [AC1]: $0$ to $-10$ dB for $\mathrm{EDT}$, $-5$ to
$-25$ dB for $T_{20}$ and $-5$ to $-35$ dB for $T_{30}$, yielding $T = -60 / b$ and the Pearson correlation coefficient
$r$. The impulse-to-noise ratio $\mathrm{INR} = L_\mathrm{start} - L_n$ gates each estimate so that the bottom of its
evaluation range lies at least 10 dB above the noise floor: $\mathrm{INR} \ge 20$ dB for $\mathrm{EDT}$, $\ge 35$ dB
for $T_{20}$ and $\ge 45$ dB for $T_{30}$; bands below a threshold omit the affected parameter (`null`) and record the
reason in `note`. When both $T_{20}$ and $T_{30}$ are finite, the curvature $100\,(T_{30}/T_{20} - 1)$ (%) quantifies
two-slope decay.

**Clarity, definition and centre time.** Including the compensated tail energy $C$ and moment $M_C$, with $n_{50} =
\min(n_c, \mathrm{round}(0.050\,f_s))$ and $n_{80} = \min(n_c, \mathrm{round}(0.080\,f_s))$:

$$
C_{50} = 10\log_{10}\frac{E_{50}}{E_\mathrm{tot} - E_{50}}, \qquad
C_{80} = 10\log_{10}\frac{E_{80}}{E_\mathrm{tot} - E_{80}}, \qquad
D_{50} = \frac{E_{50}}{E_\mathrm{tot}}, \qquad
T_s = 1000\,\frac{M_C + \sum_{i=0}^{n_c - 1} t_i\,e[i]}{E_\mathrm{tot}}\ \mathrm{ms}, \tag{171}
$$

where $E_\mathrm{tot} = C + \sum_{i=0}^{n_c - 1} e[i]$ and $E_\tau = \sum_{i=0}^{n_\tau - 1} e[i]$. $C_{50}$ and $C_{80}$
are left `null` if the early or late energy is zero.

**Design choices.** Table 90 lists the choices taken; the message contract is in the interface note, Section 13.4.

*Table 90. Room-acoustic parameters from an impulse response: the choices, their cases and the one taken.*

| Setting | Cases | Taken |
|---|---|---|
| Where computed | The gateway, from the saved impulse; the page, from fetched samples; the engine | The gateway (`gateway/src/room_acoustics.cpp`), off the event loop, replayed to joining clients |
| Excitations | All complete impulse responses (sweeps, periodic noise, MLS, external trigger); sweeps only | All complete impulse responses |
| Bands | Broadband plus base-10 octaves 63 Hz to 8 kHz inside the measured band; third-octaves | Broadband plus base-10 octaves 63 Hz to 8 kHz inside $[f_\mathrm{lo}, \min(f_\mathrm{hi}, 0.45 f_s)]$ |
| Octave filter | Time-reversed 3rd-order Butterworth (six-pole band-pass); forward IIR; FFT window | Time-reversed 3rd-order Butterworth (`lp2bp` + bilinear + `sosfilt`), with $BT < 4$ warning |
| Noise truncation | Lundeby iterative crossing with exponential tail compensation; fixed threshold; none | Lundeby with analytical tail compensation $C$ and moment $M_C$ |
| Dynamic-range gates | Require INR $\ge 20$ / $35$ / $45$ dB for EDT / $T_{20}$ / $T_{30}$; always report | Gated by INR, missing values `null` with `note` |
| Decay curve transport | Downsampled every 5 ms, rounded to 0.01 dB, up to Lundeby crossing; full rate | Every 5 ms (`decay_step_ms = 5.0`), up to the crossing |
| Where shown | Collapsible **Room acoustics** panel on the FRA page (table, Schroeder decay plot, CSV); separate page | Collapsible panel on the FRA page, hidden in stepped mode, with **Save CSV** (`fra-run-<run>-room.csv`) |

**Checks.** `gateway/checks/room_acoustics_check.cpp` tests synthetic exponential decays of Gaussian noise ($T = 0.8$ s,
and 0.08 s for the short-decay guard) in the broadband and the octave bands against the closed-form $\mathrm{EDT}$,
$T_{20}$, $T_{30}$, $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$. It verifies Lundeby's truncation and compensation over noise
floors 60 dB and 30 dB under the start, with the INR gates and the note of a record that ends before the noise. It also
checks the start-time detection, the octave bands' edges, the curvature of a straight decay, the all-zero, partial and
too-narrow guards, the means of 32 independent rooms, and the `fra_room` message and its replay (71 checks pass, and
all 28 gateway check programs pass). Its noise is the same on every compiler, and its statistical tolerances come from
1000 rooms; the next paragraphs say why.
`frontend/checks/fra_page_check.js` checks the Room acoustics panel: table rows, band selection,
row click syncing, Schroeder decay canvas rendering, hover readout, note display, empty/message states, folding state,
stepped-mode hiding and CSV export (18 new checks pass, all 21 frontend Node checks pass).
`frontend/checks/fra_live_check.py` runs a live sweep through the engine and gateway and checks `fra_room` delivery,
expected octave bands, monotonic non-increasing decay curves starting at 0 dB, INR gates, physical parameter bounds and
replay to a second joining page (9 new checks, 126 live checks total pass).

**Why the check failed with gcc: rooms that differed between compilers, and tolerances under two standard
deviations.** On the Linux computer, built with gcc, `room_acoustics_check` failed, while the same source passed all
its checks when built with MSVC on Windows. The synthetic rooms are Gaussian noise. Its uniform source is `std::mt19937`,
whose output for a given seed the C++ standard fixes. The noise itself came from `std::normal_distribution`, whose
algorithm the standard leaves to the library: libstdc++ (gcc's library) uses Marsaglia's polar method on
`generate_canonical`, and MSVC's library uses its own. The same seed therefore gave different rooms on the two
compilers. Reproducing libstdc++'s generator inside the old check and building it with MSVC fails exactly one of its
54 checks: the mean $T_{30}$ of eight rooms in the octaves from 125 Hz to 8 kHz, whose largest relative error was
0.0549 (the 250 Hz octave, mean 0.844 s) against a tolerance of 0.04. Over the same 1000 seeds, libstdc++'s generator,
MSVC's and the check's new one give the same statistics within their standard errors. At 250 Hz, for example, the bias
of $T_{30}$ is $+0.62$, $+0.54$ and $+0.43$ %, each with a standard error of $0.13$ %. Neither compiler computes anything
wrong. The tolerances had been set on the one set of rooms that MSVC produced, and several of them lay within two
standard deviations of the scatter that any set of rooms has.

**The noise is now the same on every compiler.** The check draws its normal values by the Box–Muller transform from the
raw 32-bit outputs $m_1, m_2$ of `std::mt19937`, which every standard library computes alike:

$$
u_j = \frac{m_j + 1/2}{2^{32}} \in (0, 1), \qquad
z_1 = \sqrt{-2 \ln u_1}\,\cos 2\pi u_2, \qquad
z_2 = \sqrt{-2 \ln u_1}\,\sin 2\pi u_2. \tag{226}
$$

Only `std::log`, `std::cos` and `std::sin` remain library-dependent, and only in the last bit, so both compilers now
compute the same rooms to rounding.

**One room's scatter falls as $1/\sqrt{BT}$.** To set the tolerances from statistics rather than from one draw,
`scripts_archive/room_acoustics_stats.cpp` analyses 1000 independent rooms of the kind the check's full impulse builds.
Each room is a direct sound at 10 ms, 20 dB above the reverberation's start, then the reverberation from 12 ms with
$T = 0.8$ s, a floor 70 dB under it, 20 Hz to 20 kHz at 48 kHz, periodic-noise excitation. Table 109 and Figure 153 give
the results. Over all nine bands, one room's standard deviation of each decay time relative to $T$ follows

$$
\frac{\sigma_X}{T} \approx \frac{k_X}{\sqrt{B\,T}}, \qquad
k_\mathrm{EDT} = 1.58, \quad k_{T_{20}} = 0.80, \quad k_{T_{30}} = 0.50, \tag{227}
$$

where $B = f_2 - f_1$ is the band's width. For an octave of Eq. (168), $B = (10^{0.15} - 10^{-0.15})\,f_m = 0.7046\,f_m$;
for the broadband from 20 Hz to 20 kHz, $B = 19\,980$ Hz. Each $k$ is the mean over the nine bands, which spread from
1.51 to 1.65, 0.78 to 0.81 and 0.49 to 0.52. The decay of a band of noise of width $B$ that lasts about $T$ carries of
the order of $BT$ independent samples, so its relative fluctuations go as $1/\sqrt{BT}$. For the 63 Hz octave,
$B = 0.7046 \times 63.10\ \mathrm{Hz} = 44.46$ Hz and $BT = 35.57$, so $\sigma_{T_{30}}/T = 0.50/\sqrt{35.57} = 0.084$
(measured 0.0836). A longer evaluation range averages more of the decay: $T_{30}$ scatters three times less than
$\mathrm{EDT}$.

**The low octaves read long by about $1/(BT)$.** The mean of $T_{30}$ over the 1000 rooms is longer than $T$, by
$+2.54$ % at 63 Hz, $+1.43$ % at 125 Hz and $+0.43$ % at 250 Hz. These are 10, 7.5 and 3 standard errors, so the bias
is real; in the bands from 2 kHz up it is under 0.1 %. Part of it is Jensen's inequality. The fit returns a slope
$\hat b = b\,(1 + \varepsilon)$ with $\mathrm{E}[\varepsilon] = 0$, and $T = -60/b$ is a convex function of it. To second
order, with $\sigma_T/T \approx \sigma_b/\lvert b\rvert$:

$$
\mathrm{E}[\hat T] = \mathrm{E}\!\left[\frac{-60}{b\,(1 + \varepsilon)}\right]
= T\,\mathrm{E}\!\left[1 - \varepsilon + \varepsilon^2 - \dots\right]
\approx T\left(1 + \frac{\sigma_T^2}{T^2}\right). \tag{228}
$$

With Eq. (227), the relative bias is $\sigma_T^2/T^2 \approx k_{T_{30}}^2/(BT) = 0.25/(BT)$. For the 63 Hz octave it is
$0.0836^2 = 0.70$ %, less than a third of the $2.54$ % measured. The rest comes mostly from
the evaluation range. ISO 3382-1 places the range where the measured curve itself crosses $-5$ and $-35$ dB [AC1], so
the range's ends depend on the same fluctuations that the fit measures. A second estimate, fitted over the fixed window
where the true decay lies between $-5$ and $-35$ dB (70 ms to 470 ms after the start), halves the bias. Least-squares
fits of

$$
\frac{\mathrm{E}[\hat T_{30}] - T}{T} \approx \frac{c}{B\,T}, \tag{229}
$$

weighted by the inverse squared standard errors, give $c = 0.92$ for ISO's range found on the curve itself and
$c = 0.42$ for the fixed window. At 63 Hz, $0.92/35.57 = 2.6$ %, against $2.54 \pm 0.26$ % measured.
The fixed window's $0.42/(BT)$ is still above
Jensen's $0.25/(BT)$ by about $0.2/(BT)$. That excess is $+0.56 \pm 0.26$ % at 63 Hz and $+0.31 \pm 0.18$ % at 125 Hz,
about two standard errors each, and its cause has not been traced. $\mathrm{EDT}$ and $T_{20}$ read longer still at low
$BT$: $+6.6$ % and $+4.4$ % at 63 Hz, $+3.1$ % and $+2.5$ % at 125 Hz. The clarity values have small biases of their
own: $+0.014$ dB for $C_{50}$, $+0.009$ dB for $C_{80}$ and $-0.11$ ms for $T_s$. These come from the direct sound,
which carries 3.6 % of the energy 2 ms before the reverberation; the exact values are those of the exponential alone.
For a real room measured once, the 63 Hz octave's $T_{30}$ at $T = 0.8$ s thus reads about 2.5 % long, which is small
beside one room's scatter of 8 %. Averaging $N$ positions shrinks the scatter by $\sqrt{N}$ but leaves this bias, which
the gateway does not correct. Choosing the range on the curve is what ISO 3382-1 prescribes, so it stays.

*Table 109. One room's scatter and the bias of the mean over 1000 synthetic rooms ($T = 0.8$ s), per band. $\sigma/T$
is one room's standard deviation relative to $T$. The bias of the mean of $T_{30}$ is given over ISO 3382's range on
the curve itself and over the fixed window, each with one standard error, beside Jensen's term
$(\sigma_{T_{30}}/T)^2$ of Eq. (228). Program: `scripts_archive/room_acoustics_stats.cpp`; numbers:
`scripts_archive/room_tolerance_numbers.py`.*

| Band | $B$ (Hz) | $BT$ | $\sigma_\mathrm{EDT}/T$ (%) | $\sigma_{T_{20}}/T$ (%) | $\sigma_{T_{30}}/T$ (%) | Bias of $T_{30}$, ISO range (%) | Bias of $T_{30}$, fixed window (%) | $(\sigma_{T_{30}}/T)^2$ (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Broadband | 19 980 | 15 984 | 1.26 | 0.62 | 0.41 | $+0.02 \pm 0.01$ | $+0.02 \pm 0.01$ | 0.00 |
| 63 Hz | 44.5 | 35.6 | 26.5 | 13.1 | 8.36 | $+2.54 \pm 0.26$ | $+1.26 \pm 0.26$ | 0.70 |
| 125 Hz | 88.7 | 71.0 | 19.6 | 9.39 | 5.94 | $+1.43 \pm 0.19$ | $+0.66 \pm 0.18$ | 0.35 |
| 250 Hz | 177.0 | 141.6 | 13.6 | 6.74 | 4.29 | $+0.43 \pm 0.14$ | $+0.07 \pm 0.13$ | 0.18 |
| 500 Hz | 353.1 | 282.5 | 9.40 | 4.77 | 3.01 | $+0.33 \pm 0.10$ | $+0.11 \pm 0.09$ | 0.09 |
| 1 kHz | 704.6 | 563.7 | 6.34 | 3.39 | 2.10 | $+0.26 \pm 0.07$ | $+0.15 \pm 0.07$ | 0.04 |
| 2 kHz | 1405.8 | 1124.7 | 4.76 | 2.37 | 1.45 | $+0.05 \pm 0.05$ | $+0.01 \pm 0.04$ | 0.02 |
| 4 kHz | 2805.0 | 2244.0 | 3.26 | 1.69 | 1.06 | $+0.05 \pm 0.03$ | $+0.03 \pm 0.03$ | 0.01 |
| 8 kHz | 5596.8 | 4477.4 | 2.39 | 1.20 | 0.76 | $+0.04 \pm 0.02$ | $+0.03 \pm 0.02$ | 0.01 |

![Figure 153](figures/framework_room_stats.png)

*Figure 153. The scatter and the bias of the decay times over 1000 synthetic rooms ($T = 0.8$ s, the check's full
impulse: a direct sound, a floor 70 dB down, 20 Hz to 20 kHz), against the band's bandwidth-time product $BT$. The
broadband is the point at the right and the octaves from 63 Hz the others. (a) One room's standard deviation of
$\mathrm{EDT}$, $T_{20}$ and $T_{30}$ relative to $T$, with the lines of Eq. (227). (b) The bias of the mean of $T_{30}$,
over ISO 3382's range found on the curve itself and over the fixed window where the true decay lies between $-5$ and
$-35$ dB, with the fits of Eq. (229) and Jensen's term of Eq. (228); the error bars are one standard error. Script:
`scripts_archive/fig_room_stats.py`.*

**The tolerances now come from these statistics.** A statistical check now compares a value from $N$ rooms (one, or the
mean of 32) with the exact one, with the tolerance

$$
\epsilon_\mathrm{tol} = \lvert\beta\rvert + 4\,\frac{\sigma}{\sqrt{N}}, \tag{230}
$$

where $\beta$ is the bias and $\sigma$ one room's standard deviation, both from Table 109 or, for the clarity values,
from the broadband's statistics. A correct analysis then fails any one such check with a probability of at most
$2\,P(Z > 4) = 6.3 \times 10^{-5}$ for any set of rooms. For all 28 such checks together the probability is at most
0.18 %. For the 250 Hz octave and $N = 32$, $\epsilon_\mathrm{tol} = 0.0043 + 4 \times 0.0429/\sqrt{32} = 0.0346$,
which is 0.0277 s at $T = 0.8$ s. Each band is now checked on its own, for one room and as the mean of 32 rooms (eight
before), and the broadband's mean $C_{50}$, $C_{80}$, $D_{50}$ and $T_s$ over the 32 rooms are new checks. Without
noise, $T_{20}$'s tolerance becomes 0.02 s instead of 0.016 s. By Eq. (227) with the unfiltered noise's $B = 24$ kHz,
$\sigma_{T_{20}}/T = 0.80/\sqrt{24\,000 \times 0.8} = 0.58$ %. The old 2 % bound was therefore 3.5 standard deviations,
and the new 2.5 % is 4.3. The $\mathrm{EDT}$ (5 %, 4.4 standard deviations) and $T_{30}$ (2 %, 5.5) bounds stay.
Table 110 sets the old tolerances beside the new ones: about one fresh set of rooms in two (49 %) would have failed at
least one old check. MSVC's set passed; gcc's set lay 3.3 standard errors out at 250 Hz.

*Table 110. The statistical checks of `room_acoustics_check`, before and after. The margin is the tolerance minus
$\lvert\beta\rvert$, in standard deviations of the checked value, at the narrowest band. The chance is that of a fresh,
correct set of rooms failing the check, for Gaussian scatter and independent bands. Numbers:
`scripts_archive/room_tolerance_numbers.py`.*

| Check | Old tolerance | Old margin (sd) | Old chance of failing | New tolerance, Eq. (230) |
|---|---|---:|---:|---|
| One room, $T_{30}$ of the octaves from 250 Hz to 8 kHz | Largest error 5 % | 1.07 (250 Hz) | 33 % | Per band: 17.6 % at 250 Hz to 3.1 % at 8 kHz |
| One room, $T_{30}$ of the 125 Hz octave | 15 % | 2.28 | 1.4 % | 25.2 % |
| One room, $T_{30}$ of the 63 Hz octave | None | — | — | 36.0 % |
| One room, $T_{30}$ of the broadband | 0.04 s (5 %) | 12.2 | 0.00 % | 0.0133 s (1.66 %) |
| Mean of eight (now 32) rooms, $T_{30}$ of the octaves from 125 Hz to 8 kHz | Largest error 4 % | 1.22 (125 Hz) | 12.5 % | Per band: 5.63 % at 125 Hz to 0.58 % at 8 kHz |
| Mean of eight (now 32) rooms, $T_{30}$ of the 63 Hz octave | 8 % | 1.85 | 3.3 % | 8.45 % |
| One room, $C_{50}$ | 0.3 dB | 1.89 | 4.9 % | 0.62 dB; mean of 32: 0.121 dB |
| One room, $C_{80}$ | 0.3 dB | 2.27 | 2.0 % | 0.52 dB; mean of 32: 0.100 dB |
| One room, $D_{50}$ | 0.02 | 2.26 | 1.9 % | 0.035; mean of 32: 0.0068 |
| One room, $T_s$ | 2.0 ms | 2.59 | 0.7 % | 3.03 ms; mean of 32: 0.62 ms |
| All of them | | | 49 % | At most 0.18 % (28 checks) |

**Live results.** On the Windows test computer (Surface Omnisonic Speakers to Surface Stereo Microphones at 48 kHz) with
the FRA page's default 2 s sweep from 100 Hz to 10 kHz at $-16$ dBFS and a 1 s tail, `fra_room` reports broadband and
the five octave bands 250 Hz to 4 kHz (63 Hz, 125 Hz and 8 kHz have edges outside $[100, 10\,000]$ Hz):

- Broadband: $\mathrm{EDT} = 0.039$ s, $T_{20} = 0.264$ s, $C_{80} = 26.2$ dB, $D_{50} = 0.99$, $T_s = 2.9$ ms,
  $\mathrm{INR} = 35.9$ dB, Lundeby crossing 107 ms ($T_{30}$ omitted: $\mathrm{INR} < 45$ dB).
- 250 Hz to 4 kHz octaves: $\mathrm{EDT}$ drops from 0.240 s at 250 Hz to 0.131 s (500 Hz), 0.119 s (1 kHz), 0.110 s
  (2 kHz) and 0.049 s (4 kHz); $C_{80}$ lies between 19.2 and 29.7 dB, $D_{50}$ between 0.95 and 0.99 and $T_s$ between
  12.8 and 2.9 ms (close-mic direct sound dominates the laptop speaker-to-microphone path). Octave-band INRs lie between
  30.3 and 34.5 dB (crossings 80–138 ms), so $T_{20}$ and $T_{30}$ are withheld with the INR note; a louder sweep, a
  longer sweep or a dedicated microphone raises the INR above 35–45 dB for full $T_{20}$ and $T_{30}$ estimates.

## 48. Arbitrary waveforms: short tables and file playback from disk

Arbitrary playback in an audio measurement program covers two distinct jobs with different real-time requirements:

1. **Short arbitrary stimuli (`SRC_TABLE`, built).** Single-cycle wavetables played at any pitch without aliasing,
   custom test pulses, CSV/text waveforms, and short clips up to a few seconds. These are small enough to live in RAM,
   deterministic as functions of the output index, and integrate directly with the Generator page's source slots,
   generator filters (Section 31), bursts and phase-triggered output preview.
2. **Long WAV / streaming playback (`SRC_STREAM` + playback ring, built).** Multi-minute or multi-gigabyte mono and
   stereo WAV/RF64 files and recordings played from disk like an audio player (with play/pause, seek, loop, elapsed
   time and each channel on its own outputs), two or more files kept sample-aligned, and a ring a client could fill. Holding an entire 10-minute stereo 48 kHz WAV in RAM would take ~230 MB (~920 MB at 192 kHz) and still
   provide no seek, pause or stereo channel mapping.

Both are built: the short tables in Section 48.1, the file playback in Section 48.2, which leaves the short-table
contract unchanged. The J-test, a short table of exact samples, is Section 48.3.

### 48.1 Short arbitrary tables (`CMD_TABLE_LOAD` and `SRK_TABLE`)

**Engine transfer and playback.** Because command records in `command_ring.h` are fixed 256-byte slots, chunking a
262 144-sample table across command records would take thousands of round trips. Instead, the client writes a
`ArbTableShmHeader` (magic `"SCMTBL01"`, version 1, sample count) followed by `length` float32 samples into a temporary
named shared-memory mapping (`shm_create`), and sends `CMD_TABLE_LOAD = 46` naming that mapping in `CommandRecord::text`
with `iargs[0] = length` ($2 \le L \le 262\,144$, ~5.46 s at 48 kHz) and `iargs[1] = load_id`. The engine's command
thread opens the mapping, verifies the header and finiteness of every sample, copies the samples into per-slot staging
storage, closes the mapping (without bumping `kLayoutVersion`), and replies `"table loaded"`.

`CMD_SOURCE_SET` (`40`) then accepts `SRK_TABLE = 13` with `iargs[2] = load_id` and three playback modes (`sub`):

- `sub = 0` (**Cycle, alias-free harmonic**, `TABLE_HARMONIC`, $3 \le L \le 4096$): synthesises one cycle at `freq` Hz
  and starting `phase_rad` (counted from output frame 0) in double precision using harmonics below $0.45\,f_s$, and
  publishes its phase reference (`publish_source`) so the Generator preview can phase-trigger on it. The cap of 4096
  samples bounds worst-case render-thread harmonic count while keeping alias rejection near $-175$ dB.
- `sub = 1` (**Native rate, loop**, `TABLE_NATIVE`, $2 \le L \le 262\,144$): plays sample-for-sample at the output
  stream's rate starting from sample 0 (`from_start = 1`) and repeating modulo $L$.
- `sub = 2` (**Native rate, once**, `TABLE_NATIVE`, $2 \le L \le 262\,144$): plays once from sample 0 with effective
  ramp $\min(\text{ramp}, \lfloor L/2 \rfloor)$ and `stop_index = L - eff_ramp`, then ends cleanly and clears
  `slot_playing` (which the gateway's poll reports as `on = false`, `message = "ended"`).

`GfBank` keeps an owned copy of each started `SRK_TABLE` (`arb_table[f]`) so live generator filter changes
(`gf_bank_apply` / `gf_bank_off`) rebuild filtered tables cleanly on the command thread without dangling references.

**Gateway loader, resampling and UI.** `gateway/src/arb_table.cpp` decodes:

- **WAV and RF64** (PCM 8/16/24/32-bit, IEEE float 32/64-bit, `WAVE_FORMAT_EXTENSIBLE`), extracting a chosen channel
  `0 .. N-1` or mono mix (`-1`),
- **CSV / plain text** (single-column, inline space/comma-separated, or two-column monotonic `time, value` such as
  exported scope or impulse CSVs),
- **Recorded streams** (`.json` sidecar + `.f32` directly from `record_folder()` without needing a prior WAV export),
- **Built-in presets** (`half_sine`, `harm13`, `sinc`, `damped_sine`, `chirp_burst`).

When a file's sample rate differs from the output stream's rate, the user chooses among three `rate_mode` options:
**Resample** (Kaiser-windowed sinc resampler, $\beta = 9$, half-width 24 input taps scaled when downsampling, > 80 dB
alias rejection), **Play natively** (sample-for-sample at the output rate with a status note), or **Refuse** (HTTP 400
naming both rates). An optional **Normalise peak** tick scales the table to peak 1.0 so `Peak level (dBFS)` sets the
exact output peak; unticked, raw amplitudes are preserved and scaled by the level.

Three HTTP routes (`GET /api/generator/files`, `POST /api/generator/table`, `GET /api/generator/table/preview`) serve
both browser file uploads and zero-copy selection from the data folder, plus live `reprepare` when rate mode or
normalisation changes. On the Generator page, choosing **Arbitrary waveform** in a source dialog exposes all four input
methods, playback mode, channel, rate-mismatch policy, peak normalisation, a miniature waveform canvas and a metadata
line.

**Checks and live results.** `command_checks.cpp` (`check_arb_table`) verifies cycle phase, phase reference, live filter
rebuild, native loop, native one-shot completion and refusals; `gateway/checks/arb_table_check.cpp` runs 59 checks
covering all WAV/RF64 bit depths, CSV formats, recording sidecars, Kaiser-sinc upsampling (44.1 → 48 kHz interior error
$< 10^{-4}$) and anti-aliased downsampling (96 → 48 kHz 35 kHz tone rejected $> 80$ dB), all three rate modes,
normalisation, presets and code 40 arguments; `frontend/checks/generator_page_check.js` adds 19 UI/interaction checks;
and `frontend/checks/arb_live_check.py` runs 27 live end-to-end checks through the engine and gateway on 48 kHz
speakers: a 44.1 kHz stereo WAV resampled from the data folder measures 500.000 Hz and $-20.0002$ dBFS (AES17), a
recorded `.f32` sidecar measures 800.000 Hz, a raw binary upload of ch 2 measures 1500.000 Hz, `harm13` cycle harmonic
measures 1000.000 Hz, `rate_mode = "refuse"` returns HTTP 400, `reprepare` switches to native length cleanly, and a
0.1 s one-shot ends automatically with `"ended"`.

### 48.2 File playback from disk: a playback ring filled ahead by the gateway (`SRC_STREAM`)

A measurement program has to play recorded material as well as signals it computes: a test file of many minutes (a
programme excerpt for a loudspeaker's long-term test, a voice file for a speech-transmission measurement, a stimulus
made in another program), a stereo file whose two channels go to two outputs, or two one-channel files, one for each
output, that must stay sample-aligned. A short table cannot hold these: ten minutes of a stereo file at 48 kHz are
about 230 MB in memory, and a table has no pause, no seek and one channel. The user asked for long WAV files from disk,
for a two-channel file to appear as two sources on the Generator page that route like any other, and for two separate
files to play one on each channel. This section describes the design as built; Table 91 weighs it against the
alternatives, and Figures 135 to 137 draw them.

*Table 91. Playback of long audio files and client signals: architectures weighed.*

| Option | How it works | Trade-offs | Verdict |
|---|---|---|---|
| **A. Client-fed playback ring (`SRC_STREAM`)** | The gateway makes a lock-free single-producer, single-consumer ring in shared memory (`engine/src/playback.h`, on `ring.h`) of up to 8 channels and fills it ahead from a feeder thread that reads the files, picks their channels and resamples them; the render thread plays one ring frame per output frame. | The render thread stays free of input and output, file formats and allocation; the level limit, the preview and the recording see the stream as any other source; a Python client could fill the same ring. | **Built** (Figure 135) |
| B. Engine-side disk reader thread | The engine opens a file path on a worker thread and fills a private ring. | Puts file formats and resampling into the real-time program, cannot take a file sent from the browser without the gateway spooling it, and gives other clients no way in. | Not taken (Figure 137) |
| C. Raise the table's limit | Long files decoded whole into `SRC_TABLE`. | 230 MB for 10 min of stereo at 48 kHz (920 MB at 192 kHz), one channel, no seek or pause, a stall while the whole file is resampled. | Not taken (Figure 136) |

![Figure 135](figures/framework_stream_ring.png)

*Figure 135. The chosen design: the gateway's feeder thread reads one or several files, picks the channels each row
plays and resamples them into a playback ring in shared memory, written ahead; the engine's render thread plays one
frame of the ring per output frame, each channel on its own outputs with its own gain, and ramps at a pause, a seek
and an underrun. Drawing: `scripts_archive/fig_stream_playback.py`.*

![Figure 136](figures/framework_stream_table.png)

*Figure 136. A limited design: the whole file decoded into a table in memory and played natively, which holds a few
seconds at most and has no pause or seek. Drawing: `scripts_archive/fig_stream_playback.py`.*

![Figure 137](figures/framework_stream_engine.png)

*Figure 137. A rejected design: a reader thread in the engine decodes and resamples the file, which puts file formats
and resampling into the real-time program and leaves uploads and other clients out. Drawing:
`scripts_archive/fig_stream_playback.py`.*

**The playback ring.** For each start the gateway makes a fresh mapping `scm-play-<pid>-<n>` holding a header (Table
96) and a ring of `float32` frames of $N_c$ channels, $1 \le N_c \le 8$. Its capacity $C$, in frames, is the smallest
power of two that holds $T_r = 4$ s at the output's rate $f_s$, within $2^{12} \le C \le 2^{22}$:

$$
C = 2^{\lceil \log_2 (T_r f_s) \rceil}, \qquad M = 4\,\mathrm{B} \times C N_c, \tag{174}
$$

with $M$ the memory of the ring. At $f_s = 48$ kHz, $T_r f_s = 192\,000$ frames, so $C = 2^{18} = 262\,144$ frames,
5.46 s, and for a stereo file $M = 4\,\mathrm{B} \times 262\,144 \times 2 = 2$ MiB (8 MiB for 8 channels). The ring is
the lossless kind of `ring.h`: the gateway alone moves the write count and the render thread alone the read count, and
the gateway writes only into the room the render thread has freed, so that no frame is ever overwritten before it is
played.

*Table 96. The playback ring's header (`PlaybackHeader`, `engine/src/playback.h`); the frames follow at a 64-byte
boundary.*

| Field | Written by | Meaning |
|---|---|---|
| `magic`, `version` | gateway, once | `"SCMPLY01"`, 1 |
| `channels`, `capacity`, `sample_rate`, `data_offset` | gateway, once | $N_c$, $C$, the rate the frames were made for, where the frames start |
| `command` | gateway | 0 play, 1 pause |
| `eof` | gateway | 1 once every frame of every file has been written (no loop) |
| `flush_request` | gateway | raised by one for each seek |
| `gain_bits[8]`, `out_mask[8]` | gateway | each channel's gain (`float` bits, linear) and outputs (bit $c$: output $c + 1$; 0 none), read at every block |
| `state` | render thread | 0 waiting, 1 playing, 2 paused, 3 starved (ramped out for lack of frames, or waiting after a seek), 4 ended |
| `flush_done` | render thread | equals `flush_request` once the ring was emptied for it |
| `underruns`, `starved_frames` | render thread | times the ring ran low while playing; output frames played as zeros for want of a frame |
| `start_index` | render thread | the output index of the first frame played |
| `counts` | both | `write_count` (gateway), `read_count` (render thread), `hold` set |

**The engine's side.** Code 47 (`STREAM_OPEN`) names the mapping and the gateway's number for it; the engine's command
thread opens it, checks the header and keeps its own view, staged for the source slot. Code 40 with kind 14
(`SRK_STREAM`) then starts a source on the staged view: the source counts as the view's user until its memory goes
back to the command thread (`gen_commands.cpp`, `drop_play`), and the engine closes a view only once no source uses it
and no slot stages it, so that the render thread never reads an unmapped ring. At each block of $B$ frames the source
takes $A$, the frames the ring holds, and plays at most one ring frame per output frame. While the gateway asks it to
play and the files have not ended, it holds back as soon as the ring runs low, and starts again once it has refilled:

$$
\text{ramp out when } A < B + R, \qquad \text{play again when } A \ge B + R + W, \qquad W = 0.05\,f_s, \tag{175}
$$

with $R$ the source's ramp in frames (10 ms, 480 frames at 48 kHz, when the row's ramp is 0, which starts the file at
its first frame without a fade) and $W$ a low-water margin of 50 ms. The first condition leaves the $R$ frames that a
ramp out needs, so that running low never cuts the output: with $B = R = 480$, the ramp starts while $A \ge 480$
frames remain. Running low while playing counts one underrun; waiting for the first frames after a seek does not. A
pause, a seek and running low all fade with a raised cosine over $R$ frames,

$$
g_p = \tfrac{1}{2} - \tfrac{1}{2}\cos\!\left(\frac{\pi p}{R}\right), \qquad p = 0, 1, \ldots, R, \tag{176}
$$

where $p$ counts the frames into the fade and moves by one for each frame played, so that a paused stream has read
exactly the $R$ frames of its fade and its position holds. Each channel $c$ plays on the outputs and with the gain its
header entries give; a change made between blocks moves over the next block of $B$ frames,

$$
\begin{aligned}
g_c(i) &= g_{c,0} + \left(g_{c,1} - g_{c,0}\right) w_i, \qquad w_i = \frac{i + 1}{B}, \\
y_{\text{left}}(i) &= v(i)\,(1 - w_i), \qquad y_{\text{reached}}(i) = v(i)\,w_i,
\end{aligned} \tag{177}
$$

where $g_{c,0}$ and $g_{c,1}$ are the gains before and after the change, $i$ the frame within the block, $v(i)$ the
channel's frame with its gain, and $y_{\text{left}}$ and $y_{\text{reached}}$ what the outputs it leaves and those it
reaches receive; an output kept in both masks receives $v(i)$ itself. A seek is a handshake: the gateway raises
`flush_request` and stops writing; the source fades out, then sets the read count to the write count (the ring is
empty), answers in `flush_done` and waits, silent, for the new position's frames, which it fades in once
Eq. (175) lets it. Once `eof` is set and the ring is empty, the source sets its own stop index and the generator
removes it, so the row reports "ended". A ring of one channel passes through the slot's streaming filter
(Section 31); a ring of more channels plays unfiltered.

**The gateway's side.** A file is probed from its headers (`gateway/src/arb_stream.cpp`): WAV and RF64 files with
PCM samples of 8, 16, 24 or 32 bits or IEEE floats of 32 or 64 bits, `WAVE_FORMAT_EXTENSIBLE` included, chunks such as
`LIST` passed over, and a data size a writer never filled in (0 or the largest value) taken to the file's end; and the
recordings' sidecar `.json` with their raw `float32` frames. A reader then reads the frames at any position with
64-bit offsets. The player (`stream_play.cpp`) groups the ring's channels by file, reads each file in chunks of 8192
frames, picks the channels its rows play (a channel, or the mean of all), and resamples each file to the output's rate
with a resampler that keeps its state from one chunk to the next. Output frame $m$ lies at the input position $x_m$,

$$
\begin{aligned}
x_m &= \lambda + m\,\frac{f_{\text{in}}}{f_{\text{out}}}, \qquad
y_m = \frac{\sum_i k(x_m - i)\,s_i}{\sum_i k(x_m - i)}, \\
k(x) &= \rho\,\mathrm{sinc}(\rho x)\,\frac{I_0\!\left(\beta\sqrt{1 - (x/h)^2}\right)}{I_0(\beta)},
\end{aligned} \tag{178}
$$

with $s_i$ the file's samples (zero before the file's start and after its end), $\lambda$ the zeros put before the
first sample, $i$ running from $\lceil x_m - h\rceil$ to $\lfloor x_m + h\rfloor$, $\beta = 9$, the cutoff
$\rho = 0.96\min(1, f_{\text{out}}/f_{\text{in}})$ in units of the input's Nyquist frequency,
$h = 24/\min(1, f_{\text{out}}/f_{\text{in}})$ input samples, $\mathrm{sinc}(u) = \sin(\pi u)/(\pi u)$, and $I_0$ the
modified Bessel function. Dividing by the sum of the weights is what the short tables' resampler does
(Section 48.1), so the two agree. The kernel is tabulated at 512 points per input sample and interpolated linearly,
and the output frames depend only on the file, not on how it was cut into chunks. For 44.1 to 48 kHz, $h = 24$ and each
output frame takes 48 or 49 taps per channel. A file whose rate differs from the output's is resampled, played
natively at the output's rate (faster or slower, with a note), or refused, as the leading row's setting says.

The feeder thread wakes every $T_w = 20$ ms and writes whenever the ring has room for an eighth of it, up to 16 384
frames a write. A file that ends while another of the group still plays gives silence on its channels; with Loop, each file
starts again from its first frame without a gap and without resetting its resampler. While the feeder keeps up, the
frames read ahead $T_a$ and the stall it survives $T_s$ follow from the eighth:

$$
\frac{7C/8}{f_s} - T_w \le T_a \le \frac{C}{f_s}, \qquad T_s \approx \frac{7C/8 - B - R}{f_s}, \tag{179}
$$

which at 48 kHz, with $B = R = 480$ frames, gives $T_a$ between $229\,376/48\,000 - 0.020 = 4.76$ s and 5.46 s and
$T_s \approx (229\,376 - 960)/48\,000 = 4.76$ s: the disk or the network drive behind the data folder may pause for
nearly five seconds without a gap. The position shown is $t = t_0 + (r - r_0)/f_s$, with $r$ the read count and $t_0$, $r_0$ the
position and read count at the start or the last seek, taken modulo the first file's length while looping.

**Rows that play together.** On the Generator page a row of kind "File playback" plays one channel of one file and is
wired on the diagram like any other source. Rows that play together form a group led by one of them (`stream_with`);
the gateway plays the group as one engine source in the leading row's slot, its ring channels in the order of the
rows, so they start in the same output frame and share the pause, the seek and Loop. Started from its first channel, a
file of two or more channels gives its second channel a row of its own that plays with it, on the next output; a
second file for another output is a row of its own set to play with the first. A row's outputs and gain change while it
plays (the header's entries); another file, channel or partner restarts the group where it was. Switching the leading
row off stops the group; switching another row off mutes it. Files on this computer reach the gateway through an upload
route that writes them as they arrive to the system's temporary folder, so that a file of any length is never held in
memory; they are removed when the gateway stops.

**Checks.** `command_checks.cpp` (`check_stream`, 45 checks) renders a stream against a ring in process memory written
between blocks as the feeder writes it: every frame of 48 000, through three ring lengths, equals the client's; a pause
reads exactly the $R$ frames of its fade and then none, without a step larger than the signal's own; running low counts
one underrun, plays no frame as a gap and resumes when written again; a flush empties the ring and the new frames play;
a gain of 0.5 is reached over one block; the end of the file ends the source and frees its view; two channels play on
their own outputs exactly, and moving one to another output fades it over one block within $1.5 \times 10^{-8}$.
`gateway/checks/arb_stream_check.cpp` (94 checks) reads every sample format and a recording in chunks of odd sizes and
compares them with the short tables' whole-file decoder (identical); resamples 44.1 to 48 kHz in chunks of 1 to 8191
frames with the same frames as in one chunk, an interior error of $9.6 \times 10^{-6}$ on a 1 kHz sine of 0.5 and an
agreement of $1.4 \times 10^{-6}$ with `arb_resample`; leaves a 35 kHz tone at $-114$ dB when resampling 96 to 48 kHz;
and runs the feeder against a stand-in render thread: two one-channel files on two channels, frame for frame with
silence after the shorter one, a two-channel file's channels swapped and looped two and a half times frame for frame,
and a seek. `frontend/checks/generator_page_check.js` checks the dialog, the second row's tick box, "Plays with", the
transport and the upload. `frontend/checks/stream_live_check.py` plays files through its own engine and gateway and
compares the engine's output ring with them frame by frame: on Windows (shared output at 48 kHz) all 26 of its checks
pass, a two-channel file with its second row frame for frame on both outputs, silence and a held position while
paused, the frames continuing in order after play, a seek to 20 s, a gain of $-6.02$ dB (exactly half), the end ending
both rows, two one-channel files on the same frame on every output frame, a loop wrapping from the file's last frame to
its first, a 44.1 kHz file at 997.02 Hz and $-15.00$ dBFS after resampling, and an uploaded file frame for frame.

**The minimarathon.** A file played without a break for ten minutes, as the user asked: `stream_live_check.py --pure
--minutes 10 --level-dbfs -15` writes a float32 two-channel file of tones at 997 Hz and 1499 Hz, each at $-15$ dBFS
peak, plays it with its second channel on a new row (outputs 1 and 2) through the engine and gateway it starts, and
compares every frame the engine rendered with the file's, reading the output ring every 20 ms. Each second it records
the position, the frames read ahead, the underruns and the frames compared, differing and missed, and the engine's and
the gateway's processor use (`psutil`, in % of one core). Table 97 gives the results, Figure 138 the
Windows run's record.

*Table 97. The minimarathon: ten minutes of a two-channel file at $-15$ dBFS, every frame compared with the file.
Read ahead: least and mean in the steady state (from 3 s to 7 s before the end, outside the prefill and the final
drain); processor and memory: over the same seconds.*

| Computer | $f_s$ (Hz) | Frames in the file | Frames compared | Differing | Missed by the reader | Underruns | Gap frames | Read ahead (s) | Engine (% of a core) | Gateway (% of a core) | Gateway memory (MB) | Ended by itself |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Windows | 48000 | 28,800,000 | 28,800,000 | 0 | 0 | 0 | 0 | 4.75 / 5.11 | 3.98 | 1.36 | 26 to 31 | yes |
| Linux | 48000 | 28,800,000 | 28,800,000 | 0 | 0 | 0 | 0 | 4.78 / 5.12 | 4.28 | 0.76 | 28 to 32 | yes |

![Figure 138](figures/framework_stream_minimarathon.png)

*Figure 138. The minimarathon on Windows: the frames read ahead in the ring (top) and the engine's and the
gateway's processor use (bottom) against the position in the file. Drawing: `scripts_archive/fig_stream_playback.py`
from the run's record.*

On Windows (shared output, 48 kHz, the computer's speakers) every one of the 28 800 000 frames of both outputs was the file's, the reader missed none, and the ring never ran low: in the steady state it held 4.75 s to 5.46 s, where Eq. (179) gives 4.76 s to 5.46 s (the 10 ms below is a wake of the feeder later than its 20 ms). In the last 5 s the ring drained, as it must once the file's last frame was written, and the rows ended by themselves. The engine used 4.0 % of a core on average and the gateway 1.4 % (both measured once a second; the peaks of 15 % and 9 % are single seconds), and the gateway's memory stayed between 26 MB and 31 MB for the whole run.

On the Linux mini PC (Ubuntu 24.04, PipeWire's default output at 48 kHz, a headset in the jack, the engine and the gateway built from the same commit by `scripts_archive/stream_nuc_run.sh`) the result was the same: all 28 800 000 frames of both outputs were the file's, none was missed, there was no underrun and no gap, and the rows ended by themselves. The ring held 4.78 s to 5.46 s, Eq. (179)'s range itself; the engine used 4.3 % of a core (at most 6.0 % in a second), the gateway 0.8 % (at most 2.0 %), and the gateway's memory stayed between 28 MB and 32 MB. The same build passed `command_checks`, `arb_stream_check` and the 26 checks of `stream_live_check.py` there.

### 48.3 The J-test: Dunn's exact samples as a preset

A digital audio interface carries a converter's clock with its data, and a receiver that recovers the clock from the
data transitions takes on jitter that depends on the data itself: on a long cable the transitions after runs of zeros
move later than those after ones. The J-test is the signal that provokes this data jitter as strongly as a simple
signal can, so that a receiver's or a DAC's sensitivity to it shows as lines in the spectrum of its analog output
[J1, Sections 2.5 and 2.6, printed pages 3 and 4]. REW and several of the programs of Table 29 offer it, and the bench
analysers generate it with "no amplitude control, since the signal definition specifies exact data values" and with
dither switched off [J2, p. 9-14]. It therefore belongs among the short tables of Section 48.1, played sample for
sample, not among the generator's computed sources.

**The definition.** Dunn and Dennis define it in 24-bit words at 48 kHz as a square wave of period 4 samples,
`C00000 C00000 400000 400000`, added to a square wave of one LSB with values 0 and $-1$ that repeats every 192
samples, giving the 192-sample cycle `C00000 C00000 400000 400000` ($\times 24$) `BFFFFF BFFFFF 3FFFFF 3FFFFF`
($\times 24$) [J1, Section 2.6, printed page 4]. For a word length of $b$ bits, in full-scale units (full scale 1),

$$
\begin{aligned}
x[n] &= \frac{s[n]\,2^{b-2} - \ell[n]}{2^{b-1}}, \\
s[n] &= \begin{cases} -1, & n \bmod 4 \in \{0, 1\} \\ +1, & n \bmod 4 \in \{2, 3\} \end{cases}, \qquad
\ell[n] = \begin{cases} 0, & n \bmod 192 < 96 \\ 1, & n \bmod 192 \ge 96 \end{cases},
\end{aligned} \tag{180}
$$

so that the high-level square wave takes half of full scale, $\pm 2^{b-2}$ LSB, and the second half of the cycle reads
$-2^{b-2} - 1$ and $2^{b-2} - 1$ LSB: in 24 bits $-4\,194\,305$ and $4\,194\,303$, which in two's complement turns
`C00000` into `BFFFFF` and `400000` into `3FFFFF`, so that the 22 low bits of every word change together at $f_s/192$.
That coherent change of the ones' density is what moves the interface's transitions [J1, Section 2.6]. The 16-bit
form follows from the same construction, `C000 C000 4000 4000` ($\times 24$) `BFFF BFFF 3FFF 3FFF` ($\times 24$);
the paper prints the 24-bit form only.

**Its spectrum.** A square wave of period 4 sampled at the instants above has the samples of a sine at $f_s/4$ at the
phases $\pm 45°$ and $\pm 135°$, so its peak is $\sqrt{2}$ times the samples' magnitude; the square wave of period
$P = 192$ has odd harmonics only. With $a = 2^{-b}$, half an LSB in full-scale units,

$$
\begin{aligned}
L_{f_s/4} &= 20\log_{10}\!\left(\sqrt{2}\,\frac{2^{b-2}}{2^{b-1}}\right) = 20\log_{10}\frac{\sqrt{2}}{2} = -3.01\ \mathrm{dBFS}, \\
L_k &= 20\log_{10}\frac{4a}{P\sin(\pi k/P)}\ \mathrm{dBFS}, \quad k \text{ odd},
\end{aligned} \tag{181}
$$

where $L_k$ is the level of the line at $k f_s/192$ as a sine's peak, and the mean is $-\tfrac12$ LSB. For $k = 1$ in
24 bits, $4a/(P\sin(\pi/P)) = 4 \times 2^{-24}/(192 \times 0.016\,362) = 7.59 \times 10^{-8}$, $-142.40$ dBFS; in 16
bits $-94.23$ dBFS. Table 98 gives the lines nearest the high-level tone and the lowest. A jitter of the converter's
clock with peak-to-peak amplitude $J$ at the angular frequency $\omega_j$ puts sidebands at $\omega_i \pm \omega_j$
around a tone at $\omega_i$, each at the ratio

$$
R_j = 20\log_{10}\frac{J\,\omega_i}{4}\ \mathrm{dB} \tag{182}
$$

to the tone [J1, Section 3.1, printed page 5, Model 1]; at $f_i = f_s/4 = 12$ kHz, a pair of sidebands at $-120$ dBc
means $J = 4 \times 10^{-6}/(2\pi \times 12\,000) = 53$ ps. The data jitter the J-test provokes lies at $f_s/192$ and
its odd multiples, so its sidebands fall at $(48 \pm k)\,f_s/192$, the very frequencies of the LSB square wave's own
harmonics: Stereophile marks their levels and reads the components that stand above them as jitter [J3, J4]; since a
sideband adds to a line as a vector, a line can also read below its level. Stereophile reads 16-bit data at 44.1 kHz
in a window of $\pm 3.5$ kHz about 11.025 kHz and labels the tone "at $-6$ dBFS" [J4], which matches the samples'
magnitude, half of full scale ($-6.02$ dB), rather than the sine's peak.

*Table 98. The J-test's lines (Eq. 181): the high-level tone, the first harmonic of the LSB square wave, and the
harmonics beside the tone ($k = 47$ and $49$ are $f_s/4 \mp f_s/192$); dBFS as a sine's peak. The check
`arb_table_check.cpp` computes the levels of $k = 1$, 33 and 63 from the preset's samples within 0.01 dB.*

| Line | Frequency | 16 bit (dBFS) | 24 bit (dBFS) |
|---|---|---|---|
| high-level tone | $f_s/4$ | $-3.01$ | $-3.01$ |
| $k = 1$ | $f_s/192$ | $-94.23$ | $-142.40$ |
| $k = 3$ | $3 f_s/192$ | $-103.77$ | $-151.94$ |
| $k = 33$ | $33 f_s/192$ | $-124.18$ | $-172.34$ |
| $k = 47$ | $f_s/4 - f_s/192$ | $-126.80$ | $-174.96$ |
| $k = 49$ | $f_s/4 + f_s/192$ | $-127.08$ | $-175.25$ |
| $k = 63$ | $63 f_s/192$ | $-128.62$ | $-176.79$ |

**In this program.** The Generator page's arbitrary-waveform presets "J-test, 24 bit" and "J-test, 16 bit" load the
192-sample cycle of Eq. (180) at the output's rate (`arb_preset`, `jtest24` and `jtest16`) and play it as a native loop
at a level of 0 dB, without normalisation, which would scale the LSB; the reply sets the dialog's level, playback and
Normalise box to match. Every value is exact in float32 ($0.5 - 2^{-23}$ needs 24 significant bits), so the engine's
output ring holds Dunn's words exactly, and a device of that word length receives them bit for bit when the output is
opened in exclusive mode at that length (WASAPI exclusive, or ALSA `hw:`); a shared output passes through the
system's mixer, and the engine converts to an integer format without dither (interfaces, Section 12). A level other
than 0 dB, or a level limit below 0 dBFS, changes the words and so the test. At rates other than 44.1 and 48 kHz the
192-sample definition puts the components at $f_s/4$ and $f_s/192$ (500 Hz at 96 kHz), which no source read here
measures. A new output rate makes the preset again at that rate, as for the DIM presets. To read a converter's
jitter, play the J-test into it and look at its analog output in the main page's spectrum, beside Table 98.

**Checks.** `gateway/checks/arb_table_check.cpp` checks both presets: 192 samples at the output's rate, every sample
Dunn's word exactly (16 and 24 bits), the $f_s/4$ line at $-3.0103$ dBFS, the lines $k = 1$, 33 and 63 at Eq. (181)'s
levels, no even line besides $f_s/4$, a mean of $-\tfrac12$ LSB, and the samples unchanged when prepared without
normalisation. `frontend/checks/generator_page_check.js` checks the presets offered and the reply's level, playback
and Normalise box. `frontend/checks/arb_live_check.py` (part 6) loads `jtest24` through the gateway's route and finds,
over one second of the engine's output ring, every frame equal to Dunn's 24-bit word in order (Windows, 48 kHz).

*References.* [J1] J. Dunn and I. Dennis, "The Diagnosis and Solution of Jitter-Related Problems in Digital Audio
Systems", AES 96th Convention, Amsterdam, February 1994, preprint 3868. [J2] Audio Precision, *System Two User's
Manual for APWIN version 2*, 1999, Chapter 9, "Special J-Test", p. 9-14 (the 2700 Series manual, 2004, pp. 114-115,
reads the same). [J3] J. Atkinson, "A Case of the Jitters", *Stereophile*, 1 January 2009, and its Figures 1 and 2.
[J4] J. Atkinson, "Jitterbuggin' 2020 Measurements", *Stereophile*, 2020, Figures 1 to 6.

## 49. Loudspeaker Thiele–Small parameters

Loudspeaker Thiele–Small (T/S) parameter extraction is implemented as pure gateway post-processing on calibrated complex
impedance sweeps $Z(f)$ from the Impedance page (`/impedance`), requiring zero engine changes (`gateway/src/ts_params.h`,
`gateway/src/ts_params.cpp`).

**Single-sweep extraction (Tier 1: free-air sweep).** Valid non-`NO_SIGNAL` points are filtered and sorted by frequency.
Mechanical resonance $f_s$ is located among interior local maxima of $|Z(f)|$ whose phase falls across the peak
(preventing a high-frequency voice-coil inductive rise $|Z(20\,\mathrm{kHz})| > Z_\mathrm{max}(f_s)$ from being mistaken
for $f_s$), with log-frequency quadratic peak refinement and crossings $f_1 < f_s < f_2$ at $R_0 = \sqrt{R_e Z_\mathrm{max}}$.
Two extraction modes are offered:

- **Complex model fit (default).** Reuses the gateway's bounded Trust-Region Reflective solver (`lsq_trf`,
  `gateway/src/lsq_trf.h`) to minimise relative complex residuals $|Z_\mathrm{mod}(j\omega) - Z_\mathrm{meas}(j\omega)|/|Z_\mathrm{meas}(j\omega)|$
  against the standard LR-2 voice-coil impedance model:
  $$Z(j\omega) = R_e + j\omega L_e + \frac{j\omega L_2 R_2}{R_2 + j\omega L_2} + \frac{R_{es}}{1 + j Q_{ms}\left(\frac{f}{f_s} - \frac{f_s}{f}\right)},$$
  where $Q_{es} = Q_{ms} R_e / R_{es}$ and $Q_{ts} = Q_{ms} Q_{es}/(Q_{ms} + Q_{es})$. A two-stage fit first solves the
  pure-$L_e$ model and then warm-starts the LR-2 eddy-current branch ($R_2 \parallel L_2$) when high-frequency coverage
  extends past $5 f_s$ ($\ge 10$ points), accepting LR-2 only when it reduces cost and contributes $L_2 > 1\,\mu\mathrm{H}$.
  Entering a DC multimeter $R_e$ holds $R_e$ fixed; leaving $R_e$ blank fits $R_e$ directly from the sweep. This removes
  the high-frequency $L_e$ skew and coarse log-grid peak bias of the 3-point method.
- **3-point algebraic.** Computes $r_0 = Z_\mathrm{max}/R_e$, $Q_{ms} = f_s\sqrt{r_0}/(f_2 - f_1)$,
  $Q_{es} = Q_{ms}/(r_0 - 1)$, $Q_{ts}$, and $L_e(1\,\mathrm{kHz}), L_e(10\,\mathrm{kHz}) = \operatorname{Im}(Z)/(2\pi f)$.

Both modes also report EBP $= f_s / Q_{es}$, the relative complex RMS fit residual (%), and a dense fitted curve for
optional overlay on the $|Z|$ and Phase plots.

**Two-sweep mechanical and motor extraction (Tier 2).** When a second loaded sweep is captured (holding $R_e$ locked to
the free-air value), either of the two classic methods computes the remaining mechanical, motor and acoustic parameters
(dry air at 20 °C: $\rho_0 = 1.204\,\mathrm{kg/m}^3$, $c_0 = 343.2\,\mathrm{m/s}$, $p_\mathrm{ref} = 20\,\mu\mathrm{Pa}$):

- **Added mass ($M_\mathrm{add}$ in g, $f_s' < f_s$):**
  $$M_{ms} = \frac{M_\mathrm{add}}{(f_s/f_s')^2 - 1}, \quad C_{ms} = \frac{1}{(2\pi f_s)^2 M_{ms}}, \quad R_{ms} = \frac{2\pi f_s M_{ms}}{Q_{ms}}, \quad Bl = \sqrt{\frac{2\pi f_s M_{ms} R_e}{Q_{es}}},$$
  with a suspension compliance-shift diagnostic $\Delta C_{ms} = 100\,(f_s' Q_{es}' / (f_s Q_{es}) - 1)$% warning when
  $|\Delta C_{ms}| > 15\%$. Given cone diameter $D_d$ or effective area $S_d$, $V_{as} = \rho_0 c_0^2 S_d^2 C_{ms}$,
  $\eta_0 = 4\pi^2 f_s^3 V_{as}/(c_0^3 Q_{es})$, $\mathrm{SPL}_{1\mathrm{W},1\mathrm{m}} = 10\log_{10}(\rho_0 c_0 \eta_0 / (2\pi p_\mathrm{ref}^2))$,
  and $\mathrm{SPL}_{2.83\mathrm{V},1\mathrm{m}} = \mathrm{SPL}_{1\mathrm{W},1\mathrm{m}} + 10\log_{10}(8 / R_e)$.
- **Closed box ($V_b$ in L, $f_c > f_s$):**
  $$V_{as} = V_b\left(\frac{f_c Q_{ec}}{f_s Q_{es}} - 1\right),$$
  which cancels the unknown air-load mass shift in the test enclosure, immediately giving $V_{as}$, $\eta_0$ and
  sensitivity even before $S_d$ is entered, and yielding $C_{ms}, M_{ms}, R_{ms}, Bl$ once $D_d$ or $S_d$ is given.

**Protocol, UI and checks.** The gateway exposes view-scoped `impedance_ts` WebSocket messages (`capture_free`,
`capture_loaded`, `clear_free`, `clear_loaded`, `settings`) and `GET /impedance/ts.csv` (`gateway/src/impedance.cpp`),
leaving `state.impedance` unchanged. On `/impedance`, a collapsible **Loudspeaker Thiele–Small** `<details>` panel
(state persisted in `localStorage`) provides method/fit selection, optional $R_e$/$D_d$/$S_d$/$M_\mathrm{add}$/$V_b$
entries, sweep capture/clear controls, fitted-curve overlay on $|Z|$ and Phase, a fixed-width readout table, and CSV
export. `gateway/checks/ts_params_check.cpp` runs 78 checks covering pure-$L_e$ free-air (including $|Z(20\,\mathrm{kHz})| > Z_\mathrm{max}$),
auto-$R_e$, 3-point, added-mass, closed-box with air-load mass, LR-2 eddy-current recovery, coarse 31-point noisy sweeps,
edge-case refusals, and gateway WebSocket/CSV integration; `frontend/checks/impedance_page_check.js` adds 13 UI checks.

## 50. Control by programs, as an instrument is controlled (planned)

A bench instrument is driven by programs as often as by hand: a production test steps through settings and reads
results, a long characterisation runs overnight, and a laboratory's Python, MATLAB or LabVIEW code expects either SCPI
commands over a network socket or, in the newer audio analysers, an HTTP interface such as the QA40x's or REW's. This
section reads the gateway's code for what such control would build on, weighs the ways to offer it, and recommends one;
nothing of it is built.

### 50.1 The gateway is already the instrument's firmware

Everything a page can do passes through one function. The gateway keeps one lock for all its work (`gateway/src/gw.h`);
a page's message, a JSON object whose `type` names it, is handed to `handle` in `gw_core.cpp`, which offers it to the
fifteen parts in turn (the main page, the preview, the generator, the lock-in, the meters, the filters, the input's
controls, the generator filters, the FRA, the sweeps, the impedance, the calibration, the histogram, the files and the
recorder) until one takes it. A part that needs the engine calls `gw_cmd`, which releases the lock while the engine
answers. The parts' results reach the pages as the state message, sent once a second and at once after a change, and as
binary messages with the traces. Each reply a part stores is tagged with the page connection that asked (`reply.h`),
and an HTTP route already has a tag of its own, `kGwRouteOrigin`, so that a request without a page has a place for its
answer.

Three findings decide the design. First, the measurements live in the gateway, not in the engine: the FRA's analysis,
the filters' design, the calibration, the recorder's management and every page's settings are the parts' code, so a
program that drives the engine's command ring directly would bypass all of them. Second, some of the gateway's work runs
only while a page asks for it: the readout and the histogram are built only while a page shows them, the meters'
window only while a page shows the meters, and the output preview only while a page shows it (`gw_core.cpp`,
`meters.cpp`, `preview.cpp`), so a program must be able to ask for views as a page does. Third, every engine result
carries the span of input it was computed from, `first_index` and `end_index` (`main_page.cpp`), so "a result measured
after my last setting" can be stated exactly. Table 92 lists the ways in that exist today.

*Table 92. The ways into the program that exist today.*

| Way in | What it carries | Who uses it |
|---|---|---|
| The WebSocket `/ws` | Page messages in; the state message, replies and binary traces out (interfaces.md, Section 8) | The pages, and the live checks, which drive the gateway as a page does |
| HTTP routes | `/api/files`, `/api/download/...`, `/api/wav/...`, `/api/h5/...`, `/api/zip/...`, `/api/trace/KEY.csv`, `/api/snapshot`, `/impedance/result.csv`, `/fra/impulse/...` | The Files page and downloads |
| The engine's command ring and results, in shared memory | Command codes and raw results | The gateway, and the check library `scm_client` |

The gateway listens on the network by default and asks no password (interfaces.md, Section 8.9), so whatever a program
can do over the network, a page on the same network can already do.

### 50.2 One remote layer, under a REST and an SCPI front end

The recommended design (Figure 130) adds one layer to the gateway, the remote layer, and puts two front ends on it: a
REST interface on the HTTP server the gateway already runs, and an SCPI interface on a TCP socket. A program's session
is a page to the gateway, so its commands go through the same handlers, with the same refusals and replies, and the
pages show what the program set. Four other designs were weighed. Publishing the pages' own WebSocket protocol as the
interface (Figure 131) needs no code, since the live checks already work this way, but it ties programs to messages
made for the pages, which change with them, and gives a program results only as they are pushed, not when it asks.
Driving the engine's command ring (Figure 132) is rejected, because the measurements live in the gateway. HiSLIP with
network discovery (Figure 133) is for later, on the same layer, for users of VISA who need its service requests and
locks. VXI-11 (Figure 134) is rejected: its remote procedure calls go through a port mapper, a system service the
program does not own (Section 50.6).

![Figure 130](figures/framework_remote_layer.png)

*Figure 130. The chosen design: a REST client and an SCPI client reach the gateway through its HTTP routes and a TCP
listener; the remote layer makes each session a page, waits for completion and for fresh results, and hands the
commands to the same handlers as the pages'; the pages see the same state, and that a program rules.*

![Figure 131](figures/framework_remote_pages.png)

*Figure 131. The pages' WebSocket protocol published as it is. Limited: it works today, as the live checks show, but it
is tied to the pages, and a program reads completion from the state it is sent.*

![Figure 132](figures/framework_remote_engine.png)

*Figure 132. A program on the engine's command ring. Rejected: the analysis, the settings and the pages' view of them
are in the gateway.*

![Figure 133](figures/framework_remote_hislip.png)

*Figure 133. HiSLIP and network discovery on the same remote layer. For later: for users of VISA who need device
clear, service requests and locks.*

![Figure 134](figures/framework_remote_vxi11.png)

*Figure 134. VXI-11. Rejected: remote procedure calls through a system port mapper.*

### 50.3 The remote layer turns commands into page messages and waits for their results

**A session is a page.** Each REST client or SCPI connection gets a number from the same counter as the page
connections. It asks for views as a page does, so that the parts that work only for a shown view work for it; its
replies are tagged with its number (`reply.h`), so it reads its own answers and no page shows them; and it has no
WebSocket queue, since a program asks for results rather than being sent them.

**A command is a page message.** The remote layer builds the same message a page would send and hands it to `handle`.
Nothing in the parts changes for that, and a refusal reads the same to a program as to a page.

**Completion is what instruments call operation complete.** A command is complete when every engine command it caused
has been answered, and, for the parts that run something (an FRA run, a sweep, an impedance sweep, a recording, a
calibration step), when that run has reached an end state (`complete`, `cancelled` or `failed` for the FRA, interfaces.md
Section 8, `fra_status`). The remote layer needs from each such part one question, whether a run of this session is still going; the
REST front end answers a request when it is complete if asked to wait, and the SCPI front end answers `*OPC?` then.

**A fresh result is one measured after the command.** After a setting changes at time $t_c$, the first spectrum that
contains only signal from after the change ends no earlier than

$$t_\mathrm{fresh} = t_c + d + \frac{N}{f_s}, \tag{172}$$

with $d$ the delay from the output to the input of the setup (the offset the state record carries, interfaces.md,
Section 15.2), $N$ the spectrum's FFT length and $f_s$ the rate. For $N = 65\,536$ at $f_s = 48$ kHz the frame alone
lasts $65\,536 / 48\,000 = 1.365$ s, before the delay is added. Since each engine result carries `first_index` and
`end_index`, the remote layer can wait for the first result whose `first_index` lies after the engine index at which
the setting took effect, rather than for a time; this is what SCPI's `INITiate` and `FETCh?` mean, and `READ?` is the
two together.

**Data goes as numbers and as arrays of 32-bit floats.** A single value is a JSON number or an SCPI number. An array (a
trace, a spectrum, a response) goes as raw little-endian 32-bit floats, over REST as `application/octet-stream` or, in
JSON, as base64 text, as REW sends 32-bit floats and the QA40x sends doubles [RC1], [RC2]; over SCPI as a definite-length
block of IEEE 754 numbers of 32 bits, SCPI's `FORMat:DATA REAL,32` [RC4]. Such a block begins with `#`, one digit $n$,
then $n$ digits that give the byte count, then the bytes (the IEEE 488.2 convention that PyVISA reads by default [RC10];
the IEEE 488.2 text itself was not read here). A spectrum of $N/2 + 1$ points of 4 bytes, for $N = 65\,536$, is

$$B = 4\left(\frac{N}{2} + 1\right) = 4 \times 32\,769 = 131\,076\ \mathrm{bytes}, \tag{173}$$

six digits, so its block begins `#6131076` and adds 8 bytes to the data.

**A program can take the instrument.** An instrument under remote control shows it and can lock its front panel. Here
every page's header would show that a program holds the instrument, and from where, and a session may take an
exclusive lock that makes the pages read-only until it ends (HiSLIP's exclusive lock maps onto the same lock,
Section 50.6). Whether a lock is offered, and whether pages may break it, are choices (Section 50.8).

### 50.4 The REST front end follows REW's design more than the QA40x's

Two audio analysers offer an HTTP interface. The QA40x application serves its REST interface at port 9402 on the
computer it runs on; its commands carry their values in the path, such as `PUT /Settings/AudioGen/Gen1/On/1000/-10`,
a `POST /Acquisition` starts a capture and, in the timing log the page shows,
answers when the capture is done, and data come back as base64 text of doubles; its documentation names no OpenAPI
description and no SCPI interface [RC1]. REW serves its interface at port 4735, "accessible over http at localhost",
and it "cannot be accessed outside the machine REW is running on"; it describes itself to Swagger UI, with the
description at `/doc.json` and `/doc.yaml`, takes JSON bodies on resources such as `/measurements/:id/frequency-response`,
has a blocking mode in which "the API will not respond until the requested action is completed", offers subscriptions
and a result address for asynchronous results, and sends arrays as base64 of 32-bit floats; automated sweep
measurements need its Pro licence [RC2].

The REST front end here takes REW's shape: resources with JSON bodies under `/api/v1/` on the gateway's own port (the
`/api/files` routes stay as they are), a description in OpenAPI at `/api/v1/openapi.json`, a choice per request to wait
for completion, and subscriptions through the WebSocket the pages already use. Table 93 drafts the resources.

*Table 93. A draft of the REST front end's resources.*

| Resource | Methods | What it does |
|---|---|---|
| `/api/v1/identity` | GET | The program, its version, the engine and its devices |
| `/api/v1/sessions` | POST, DELETE | Opens a session (its number, the views it asks for) and closes it; takes or releases the lock |
| `/api/v1/state` | GET | The state message, as the pages get it |
| `/api/v1/generator/tones/{n}`, `/api/v1/generator/sources/{n}` | GET, PUT | A tone's or a source's settings, as the Generator page sets them |
| `/api/v1/spectrum/settings`, `/api/v1/scope/settings` | GET, PUT | The FFT length, window and averaging; the scope's span and trigger |
| `/api/v1/traces/{view}` | GET | The newest trace of a view, or with `after=INDEX` the first whose `first_index` is later; JSON or 32-bit floats |
| `/api/v1/measurements` | GET | The measurements of the main page (levels, THD, THD+N, SINAD, intermodulation) on the newest spectrum |
| `/api/v1/fra/runs` | POST, GET | Starts an FRA run with its settings (`wait=true` answers when it ends); its status and result |
| `/api/v1/recordings` | POST, GET, DELETE | Starts, lists and stops recordings; the files stay at `/api/files` and `/api/download/...` |

### 50.5 The SCPI front end speaks on a raw socket

The SCPI front end listens on TCP port 5025, the port the LXI Consortium lists for "scpi-raw" [RC6]; a VISA library
opens it as `TCPIP::host::5025::SOCKET` [RC10], and any language can open it as a plain socket. Each command ends with a
newline. An SCPI instrument must implement the thirteen common commands of IEEE 488.2 that SCPI-99 lists as mandated:
`*CLS`, `*ESE`, `*ESE?`, `*ESR?`, `*IDN?`, `*OPC`, `*OPC?`, `*RST`, `*SRE`, `*SRE?`, `*STB?`, `*TST?` and `*WAI`
[RC3]. Here `*IDN?` names the program and its version, `*RST` returns the settings to their defaults, `*OPC?` waits for
the remote layer's completion, and `SYSTem:ERRor?` reads a queue of the refusals. The commands themselves would follow
SCPI's tree; Table 94 drafts its first branches.

*Table 94. A draft of the SCPI command tree's first branches.*

| Command | What it does |
|---|---|
| `SOURce:TONE<n>:FREQuency <Hz>`, `:LEVel <dBFS>`, `:STATe ON\|OFF`, `:CHANnel <mask>` | A tone, as the Generator page sets it |
| `SENSe:SPECtrum:POINts <N>`, `:WINDow <name>`, `:AVERage:COUNt <n>` | The spectrum's FFT length, window and averaging |
| `INITiate`, `FETCh:SPECtrum?`, `READ:SPECtrum?` | Wait for a fresh spectrum (Eq. 172); the newest; both |
| `MEASure:THD?`, `MEASure:THDN?`, `MEASure:SINAD?`, `MEASure:LEVel?` | One measurement of the main page, on a fresh spectrum |
| `SENSe:FRA:STARt <Hz>`, `:STOP <Hz>`, `:POINts <n>`, `INITiate:FRA`, `FETCh:FRA?` | An FRA run and its response |
| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] |
| `SYSTem:ERRor?`, `SYSTem:LOCK ON\|OFF` | The error queue; the lock of Section 50.3 |

A parser can be taken or written. The C library `scpi-parser` parses SCPI on the instrument's side, is published under
the BSD 2-Clause licence, aims at SCPI-99 "as much as possible", handles short and long forms, compound commands,
numeric suffixes and arbitrary blocks, and calls its own examples "not production ready" [RC9]; a parser of the subset
in Table 94 is also small. Over a raw socket there is no second channel: device clear, service requests and locks have
no out-of-band path, which is what HiSLIP's second connection carries (Section 50.6).

### 50.6 HiSLIP and discovery can follow; VXI-11 and LXI certification are not pursued

HiSLIP (IVI-6.1, revision 2.0 of 23 April 2020) uses port 4880 by default [RC5, §2.2, p. 8]. A HiSLIP connection is
two TCP connections, a synchronous one for commands and an asynchronous one for device clear and service requests,
with overlapped and synchronized modes and shared and exclusive locks [RC8]; VISA names a HiSLIP device with a name that
begins with "hislip", by default `hislip0`, and the two-character vendor identification it carries is assigned free of
charge by the IVI Foundation [RC5, p. 33]. It would sit on the same remote layer as the raw socket, so it is for later,
when a user of VISA needs service requests or locks. Discovery by multicast DNS (port 5353, which the LXI Consortium
lists for service discovery [RC6]) would let VISA find the program on the network; the service names to announce were
not confirmed in this reading.

VXI-11 "builds upon Sun-RPC and port-mapper" and uses port 111 [RC6], where the port mapper is a system service of the
computer rather than the program's, so it is not pursued. LXI itself is a certification: conformance starts with
membership of the LXI Consortium, whose yearly dues are 2500, 5000 or 7500 US dollars by membership class (500 for a
university), and testing at a PlugFest or a test house; "all LXI devices include an IVI driver", and the letters "LXI" may not be used on an
instrument that has not passed [RC7]. The Consortium's pages do not say whether a program on a PC can be an LXI device.
The program can speak the protocols VISA uses, a raw socket and later HiSLIP, without the name.

### 50.7 The recommended order

1. **The remote layer and the REST front end.** It serves every language with an HTTP client, needs no new server,
   since the gateway already runs one, and makes the remote layer's sessions, completion and fresh results concrete.
2. **The SCPI front end on port 5025**, on the same layer: a TCP listener, a parser and the command tree's mapping onto
   page messages, for users of VISA, LabVIEW and MATLAB's instrument tools.
3. **HiSLIP and discovery**, when a user needs service requests or locks over VISA.

The parts change in one way only: each part that runs something answers whether a run of a given session is still
going. The pages gain the header's note that a program holds the instrument.

### 50.8 Choices to make when it is built

*Table 95. The open choices of remote control.*

| Choice | Cases | What follows from them |
|---|---|---|
| Who may control | As the pages (the network, no password, Section 8.9); the program interfaces on this computer only; a token for programs | The first adds nothing a page cannot already do; the second matches REW; the third lets programs on the network in and keeps strangers out |
| The lock | None; a session may lock the pages; the pages may break a lock | Without one, a page and a program can change the same setting; with one, a test run is safe from a hand at the pages |
| Arrays over REST | 32-bit floats as `application/octet-stream`; base64 in JSON, as REW; both, chosen per request | Raw is the smallest and fastest; base64 fits clients that read JSON only |
| The REST shape | Resources with JSON bodies, as REW; values in the path, as the QA40x | JSON bodies version and describe well in OpenAPI; path values are quick to type in a browser |
| The SCPI parser | `scpi-parser`, vendored; one written for the subset needed | The library covers SCPI's syntax; an own parser covers exactly the command tree, with no outside code |
| Ports | 5025 and 4880, the conventions; others set by option | The conventions are what VISA tools expect |
| Versions | `/api/v1/` frozen once published, changes as `/api/v2/`; SCPI commands only added | Programs written once keep working |

## 51. Eight additions on what the program already computes

The comparison with HP's dynamic signal analysers (`hp_dsa_comparison.md`, Section 6) found eight gaps whose
computation is mostly there already: the delay and correlation between two inputs, the rejection of clipped frames
from the spectrum's average, a band's power on the spectrum, slices of the spectrogram, the rise time and the other
pulse measurements of the scope's trace, the Nyquist and Nichols plots of a response, a stored response with its
difference and ratio, and limit lines with a pass or fail verdict. The user asked for all eight. This section gives
what each computes, where, and how it was checked; the contract is in interfaces.md, Section 30.

### 51.1 The delay between two inputs: the correlation from the averaged cross-spectrum

The engine already averages the complex products of the two channels' transforms for the cross-spectrum (Section 14
of interfaces.md). With $X_{a,k}^{(j)}$ and $X_{b,k}^{(j)}$ the transforms of the windowed segment $j$ of channels
$a$ and $b$, $j = 1, \ldots, m$, the averaged products are

$$
\bar G_k = \frac{1}{m} \sum_{j=1}^{m} X_{a,k}^{(j)*}\, X_{b,k}^{(j)} , \qquad
\bar P_{a,k} = \frac{1}{m} \sum_{j=1}^{m} \lvert X_{a,k}^{(j)} \rvert^2 , \tag{183}
$$

and $\bar P_{b,k}$ alike, with the weights of the average chosen in the Averaging box. Two new forms of the cross row
transform them back to lag. The plain form is a correlation coefficient:

$$
\rho(\tau) = \frac{\dfrac{1}{N} \displaystyle\sum_{k=0}^{N-1} \bar G_k\, e^{\,i 2\pi k \tau / N}}
{c_w(\tau)\, \sqrt{\bar P_a\, \bar P_b}} , \tag{184}
$$

with $N$ the FFT length, the sum over the whole two-sided spectrum ($\bar G_{N-k} = \bar G_k^{*}$), and

$$
\bar P_a = \frac{1}{N} \sum_{k=0}^{N-1} \bar P_{a,k} , \qquad
c_w(\tau) = \frac{\sum_{n} w_n\, w_{(n + \tau) \bmod N}}{\sum_{n} w_n^2} , \tag{185}
$$

$w_n$ being the window. Why each factor is there follows from what the sums are. By the convolution theorem the
numerator of Eq. (184) is the circular correlation of the two windowed segments,
$\sum_n w_n x_a[n]\, w_{n+\tau} x_b[n + \tau]$, averaged over the segments. For stationary signals its expected value
is $R_{ab}(\tau) \sum_n w_n w_{n+\tau}$, the signals' correlation $R_{ab}(\tau) = \mathrm{E}\,x_a[n]\,x_b[n + \tau]$
times the window's own correlation: the window lowers the peak at large lags and pulls a broad peak towards lag 0.
By Parseval's theorem $\bar P_a = \sum_n w_n^2 x_a[n]^2$ averaged, of expected value $\sigma_a^2 \sum_n w_n^2$. Dividing
by $c_w(\tau)$ and by the square root of the two powers therefore leaves

$$
\mathrm{E}\,\rho(\tau) \approx \frac{R_{ab}(\tau)}{\sigma_a \sigma_b} ,
$$

the correlation coefficient of the two inputs at lag $\tau$ (the approximation is the ratio of expectations). A
positive lag means that channel $b$ is later. The lags run from $-N/4$ to $N/4$ frames, $N/2 + 1$ values, the size
of the spectrum's row; with $N = 8192$ at 48 kHz that is $\pm 2048/48000 = \pm 42.7$ ms. When channel $b$ carries
channel $a$'s signal $c$ delayed by $\tau_0$ plus noise $e$ of its own,

$$
\rho(\tau_0) = \frac{\sigma_c^2}{\sigma_c \sqrt{\sigma_c^2 + \sigma_e^2}} = \frac{1}{\sqrt{1 + \sigma_e^2/\sigma_c^2}} ,
\tag{186}
$$

so the height of the peak is the share of the power the channels have in common: 1 for one signal delayed, and
$1/\sqrt{1 + 1} = 0.7071$ with noise of equal power on one channel.

The second form, the phase transform, keeps only the phase of each bin:

$$
\rho_\mathrm{PHAT}(\tau) = \frac{1}{c_w(\tau)} \cdot \frac{1}{N} \sum_{k=0}^{N-1}
\frac{\bar G_k}{\lvert \bar G_k \rvert}\, e^{\,i 2\pi k \tau / N} , \tag{187}
$$

with bins below $10^{-12}$ of the largest $\lvert \bar G_k \rvert$ set to zero. Every frequency counts alike, so a delay
gives a sharp peak whatever the signal's colour, where the plain form's peak is as broad as the signal's own
correlation. Figure 141 shows both on low-passed noise.

The cross row then holds $\rho(\tau)$, linear, not in dB (Table 99). The gateway finds the peak's lag to a fraction of
a frame with a parabola through the largest value $\rho_0$ at index $i$ and its neighbours $\rho_{-1}$ and
$\rho_{+1}$. A parabola $r(x) = \alpha x^2 + \beta x + \gamma$ through $x = -1, 0, 1$ has
$\gamma = \rho_0$, $\beta = (\rho_{+1} - \rho_{-1})/2$ and $\alpha = (\rho_{-1} - 2\rho_0 + \rho_{+1})/2$, so its vertex
lies at $x = -\beta/(2\alpha)$:

$$
\delta = \frac{\rho_{-1} - \rho_{+1}}{2\,(\rho_{-1} - 2\rho_0 + \rho_{+1})} , \qquad
\hat\rho = \rho_0 - \frac{(\rho_{-1} - \rho_{+1})\,\delta}{4} , \qquad
\tau_d = \frac{i - N/4 + \delta}{f_s} , \tag{188}
$$

used only where $\alpha < 0$ (a maximum). The readout's `correlation` gives $\tau_d$ in seconds, the lag
$i - N/4 + \delta$ in frames and the height $\hat\rho$. For a sampled parabola the vertex is exact: the gateway's check
places it at 37.3 and $-12.75$ frames to within $6 \times 10^{-7}$ frames, the error of the 32-bit values.

*Table 99. What the spectrum's cross row holds in each form (`cross_form` of the result, command 37's `iargs[0]`).*

| Form | Name in the state | The row |
|---|---|---|
| 0 | `off` | No cross row |
| 1 | `magnitude` | $10 \log_{10}(2\lvert G_{ab} \rvert)$ in the result's scaling, $-300$ where not positive |
| 2 | `real` | $10 \log_{10}(2 \max(\mathrm{Re}\,G_{ab}, 0^+))$, $-300$ where not positive |
| 3 | `correlation` | $\rho(\tau)$ of Eq. (184), linear, lags $-N/4$ to $N/4$ |
| 4 | `correlation_phat` | $\rho_\mathrm{PHAT}(\tau)$ of Eq. (187), linear, the same lags |

The design runs in the engine, on the average the spectrum already keeps (Figure 139): the correlation costs one
inverse transform per published spectrum, and it inherits the averaging, so its noise falls as the frames add up. The
alternative, the correlation of one scope trace worked out in the page (Figure 140), was rejected: a trace is reduced
to pixels for drawing, one trace has no average, and the page would repeat a transform the engine has already done.

![Figure 139](figures/framework_corr_engine.png)

*Figure 139. The chosen design: the segments of the spectrum, their averaged cross products and powers, one inverse
transform (plain or of the phase only), the window's own correlation divided out, and the peak found by the gateway
for the cross box. Drawing: `scripts_archive/low_hanging/fig_low_hanging.py`.*

![Figure 140](figures/framework_corr_page.png)

*Figure 140. The rejected design: the correlation of one scope trace in the page, without the spectrum's average.*

![Figure 141](figures/framework_corr_example.png)

*Figure 141. The plain correlation, Eq. (184), and the phase transform, Eq. (187), of low-passed noise (a first-order
low-pass, pole at 0.95) with channel $b$ later by 37 frames, $N = 4096$, Hann window, 119 frames averaged, computed
with the engine's definitions in numpy. Both peak at lag 37 with heights 1.000 and 1.001; the plain peak is 28 frames
wide at half height, the phase transform's 2 frames. The engine's check on the same kind of signal gives the same
widths.*

On the main page the cross box offers "Correlation (delay)" and "Correlation, phase transform". While one is chosen
the spectrum leaves the cross row out, the box draws $\rho$ against lag in ms with the peak's lag dashed, a list sets
the lag range (the whole range, $\pm 10$, $\pm 1$ or $\pm 0.1$ ms), and a line under it gives the delay in ms and in
frames and the peak's height. The phase transform's scale follows its largest value, since its height depends on the
band the channels share. The Files page offers the trace `correlation`, the row against lag in seconds. In the active
check through the air, with the computer's two microphones, the phase transform peaked at $-0.11$ ms ($-5.3$ frames),
the plain form beside the room's 57 Hz hum at $-0.08$ ms with a height of 0.94.

### 51.2 Clipped frames left out of the spectrum's average

A frame that clipped carries the clipping's harmonics across the whole band, and a linear average keeps them. With the
power of bin $k$ averaged over $m$ frames, $\bar P_k = \frac{1}{m}\sum_j P_k^{(j)}$, one frame that adds $P_c$ above a
floor $P_0$ raises the average at that bin by

$$
\Delta L = 10 \log_{10}\!\left(1 + \frac{P_c}{m P_0}\right) \mathrm{dB} . \tag{189}
$$

Clipping products 60 dB above the floor ($P_c/P_0 = 10^6$) in an average of $m = 100$ frames give
$10 \log_{10}(1 + 10^6/100) = 10 \log_{10}(10\,001) = 40.0$ dB, so a single clipped frame spoils a long average. With
"Skip clipped frames" on, the engine tests each segment as it completes, before the window and the removal of the
mean, and leaves it out of the average when

$$
\max_{c,\,n} \lvert x_c[n] \rvert \ge 0.999\ \mathrm{FS} \tag{190}
$$

over every channel of the stream, $0.999$ FS being $20 \log_{10} 0.999 = -0.0087$ dBFS (Figure 142). The segments
keep their places on the hop grid, so the segments that are added are the same as without the test. The count of
segments left out since the average started is published in the spectrum's own info at byte 152 of its result, as
every result kind keeps its own info there (interfaces.md, Section 30.2), and the Averaging box shows it on a line of
its own. The flag is bit 17 of code 33's `iargs[2]`; a change starts the average again.

![Figure 142](figures/framework_clip_skip.png)

*Figure 142. The chosen design: each complete segment is tested for a sample at full scale before it is added; the
ones that clipped are counted instead, and the count reaches the page with the spectrum.*

### 51.3 A band's power on the spectrum

Each bin's level $L_k$ of the spectrum is the power of a sine centred on that bin, a full-scale sine reading 0 dBFS. A
sine's power $P$ spreads over the bins through the window's transform $W$: in the spectrum's scaling the bins hold
$P\,\lvert W(k - k_0) \rvert^2 / \lvert W(0) \rvert^2$, and by Parseval's theorem

$$
\sum_k \frac{\lvert W(k - k_0) \rvert^2}{\lvert W(0) \rvert^2} = \frac{N \sum_n w_n^2}{(\sum_n w_n)^2} = B ,
$$

the window's equivalent noise bandwidth in bins. Noise spreads the same way. The power in a band from $f_1$ to $f_2$ is
therefore

$$
L_\mathrm{band} = 10 \log_{10}\!\left( \frac{1}{B} \sum_{f_1 \le k\,\Delta f \le f_2} 10^{L_k/10} \right) \mathrm{dBFS} ,
\tag{191}
$$

over the bins whose centres lie in the band, and its rms

$$
x_\mathrm{rms} = \frac{10^{L_\mathrm{band}/20}}{\sqrt 2}\ \mathrm{FS} \tag{192}
$$

(a full-scale sine, 0 dBFS, has an rms of $1/\sqrt 2$ FS), times the channel's volts or pascals per full scale where
the calibration converts it. The Band power box shows a line per input channel, the level in the units chosen and the
rms to four significant figures, and the band is shaded on the spectrum. The page's check gives five bins at
$-10$ dBFS in a band of 900 Hz to 1.1 kHz with the flat-top window, $B = 3.7703$:
$10 \log_{10}(5 \times 0.1 / 3.7703) = -8.774$ dBFS, the page's value to $10^{-9}$. A tone within a few bins of an
edge counts only in part, and the cross row is not counted.

### 51.4 Slices of the spectrogram

With "Slices at the cursor" on, two plots under the spectrogram show the row under the pointer, its level against
frequency on the spectrogram's frequency axis, and the bin under the pointer, its level against time over the history
shown, the newest row at the right. Both take the colour scale's top and bottom as their range, in the channel's
units. A click on the spectrogram holds the point, marked with a cross, and another click lets the slices follow the
pointer again. A held point keeps its place on the plot, a fixed age and frequency, so while the rows move on it shows
the row that many seconds old; Hold plots stops them. The slices and the spectrogram share the panel's height
equally. Nothing new is computed: the page reads the rows it already keeps.

### 51.5 Rise time, overshoot, pulse width and duty cycle

The gateway adds pulse measurements to each channel's waveform measurements (interfaces.md, Section 18), from the same
frames $x_n$ of the scope's trace, following IEEE 181. The state levels are the modes of the two halves of a histogram
of 100 bins from the trace's minimum to its maximum, $\Delta = (x_\mathrm{max} - x_\mathrm{min})/100$ wide: with $b_L$
the fullest bin below the middle and $b_H$ the fullest above,

$$
L = x_\mathrm{min} + \left(b_L + \tfrac12\right) \Delta , \qquad H = x_\mathrm{min} + \left(b_H + \tfrac12\right)\Delta ,
\qquad A = H - L . \tag{193}
$$

A level $v$ is crossed between frames $n$ and $n + 1$ at the interpolated frame

$$
t = n + \frac{v - x_n}{x_{n+1} - x_n} . \tag{194}
$$

The rise time runs from the first upward crossing of $L + 0.1A$ to the next upward crossing of $L + 0.9A$, the fall
time from the first downward crossing of $L + 0.9A$ to the next downward crossing of $L + 0.1A$, and the pulse width
from the first upward crossing of $L + 0.5A$ to the next downward one, each divided by $f_s$; then

$$
\text{overshoot} = \frac{x_\mathrm{max} - H}{A} \cdot 100\ \% , \qquad
\text{duty cycle} = t_\mathrm{width}\, f \cdot 100\ \% , \tag{195}
$$

with $f$ the trace's frequency of Section 18. A duty cycle above 100 % means that the first pulse's width and the
frequency do not belong to one pulse train, and none is given.

A trace counts as a pulse train only when its two levels are more than a tenth of its peak to peak apart and

$$
\frac{1}{n_\mathrm{frames}} \,\Big\lvert \big\{ n : \lvert x_n - L \rvert \le 0.1 A \ \text{or}\ \lvert x_n - H \rvert \le 0.1A \big\} \Big\rvert
\ \ge\ \frac12 , \tag{196}
$$

that is, when at least half of its samples sit within a tenth of the step of one of the levels; otherwise every pulse
value, the levels included, is none and the table shows "-". A sine fails this on purpose: its levels lie near $\pm A_s$,
so the condition asks for $\lvert \sin\theta \rvert \ge 0.8$, and with $\theta$ uniform over a period that holds for
$1 - \frac{2}{\pi}\arcsin 0.8 = 1 - 0.5903 = 0.41$ of the samples, under one half. Noise fails it by more. The
trapezoid of the gateway's check (Figure 143) passes with 95 %.

![Figure 143](figures/framework_pulse_levels.png)

*Figure 143. The pulse measurements on the trapezoid train of the gateway's check: low $-0.4$ FS, high $0.6$ FS, a
rise over 20 frames with a one-frame spike to 0.7 FS at its top, a fall over 10 frames, a period of 480 frames at
48 kHz. The histogram's levels are the centres of bins 0 and 90, $L = -0.3945$ and $H = 0.5955$ FS, so $A = 0.99$ FS;
the crossings of 10, 50 and 90 % of the step are marked.*

For that trapezoid the closed forms are: a rise of $20 \times 0.8 \times 0.99 = 15.84$ frames, $15.84/48000 = 330.0\ \mu$s;
a fall of $10 \times 0.8 \times 0.99 = 7.92$ frames, $165.0\ \mu$s; the 50 % level $L + 0.495 = 0.1005$ FS crossed upwards
at $50 + 20 \times 0.5005 = 60.01$ and downwards at $220 + 10 \times 0.4995 = 224.995$, a width of 164.985 frames or
3.4372 ms; an overshoot of $(0.7 - 0.5955)/0.99 = 10.56$ %; and a duty cycle of $164.985/480 = 34.37$ %. The gateway's
check reads each of these to within $10^{-6}$ of a frame. The measurements table shows the rows Low level, High level,
Rise time, Fall time, Overshoot, Pulse width and Duty cycle, the times with the prefix of the row's largest value
(µs or ms), and the measurements CSV gains the same seven rows.

### 51.6 Nyquist and Nichols plots of a response

The FRA page's "Loop plot" list beside the phase plot's controls shows a panel with one of two plots of the response
shown, from its gain $G_k$ in dB and its unwrapped phase $\varphi_k$, in the ratio the loop margins use (V/V where the
calibration converts both channels, FS/FS otherwise; Section 28). The Nyquist plot draws

$$
\mathrm{Re}\,H_k = 10^{G_k/20} \cos\varphi_k , \qquad \mathrm{Im}\,H_k = 10^{G_k/20} \sin\varphi_k \tag{197}
$$

on equal scales, with the unit circle dashed and the critical point $-1$, or $+1$ when Loop margins says the loop is
unstable at 0° (the response is then the ratio across an injection point, minus the loop gain). The Nichols plot draws
$G_k$ against $\varphi_k$, with critical points at 0 dB and at the unstable phase plus every multiple of 360° in view.
Above the plot the page gives the curve's nearest approach to the critical point $c$ and the sensitivity's peak it
implies:

$$
d_\mathrm{min} = \min_k \lvert H_k - c \rvert , \qquad
\lvert S \rvert_\mathrm{max} = \frac{1}{d_\mathrm{min}} , \qquad
20 \log_{10} \lvert S \rvert_\mathrm{max} = -20 \log_{10} d_\mathrm{min}\ \mathrm{dB} , \tag{198}
$$

since for a loop gain $L$ the sensitivity is $S = 1/(1 + L)$ and $\lvert 1 + L \rvert$ is the distance from $-1$. For a
point $-0.5$ at 1 kHz the page's check reads $d_\mathrm{min} = 0.500$ and a peak of $-20 \log_{10} 0.5 = 6.02$ dB. The
pointer on either plot moves the frequency cursor of every plot of the page to the nearest point, and the panel's line
gives that point's real and imaginary parts, or its gain and phase. A Range list limits the Nyquist plot to a square
of $\pm 2$, $\pm 5$ or $\pm 20$ around the origin, for a loop with a large gain at low frequencies.

### 51.7 A stored response, its difference and ratio, and limit lines

**Store and Compare.** Store keeps the gain $G_s$ and the unwrapped phase $\varphi_s$ of the response shown (its H1 with
a reference input), with its frequencies, in this browser for the FRA page, until Clear or another Store. The
results after it are drawn with it. The stored response is read at the new result's frequencies $f$ by straight lines
against the logarithm of the frequency between its two neighbouring frequencies $f_i \le f \le f_{i+1}$,

$$
G_s(f) = G_{s,i} + \frac{\log_{10} f - \log_{10} f_i}{\log_{10} f_{i+1} - \log_{10} f_i}\,\bigl(G_{s,i+1} - G_{s,i}\bigr) ,
\tag{199}
$$

and alike for $\varphi_s$, with none beyond its first and last frequency or next to a point without a value. Overlay
draws it dotted under the response, its phase moved by the multiple of 360° that brings it nearest the response's.
Difference draws

$$
\Delta G = G - G_s = 20 \log_{10} \frac{\lvert H \rvert}{\lvert H_s \rvert}\ \mathrm{dB} , \qquad
\Delta\varphi = \bigl((\varphi - \varphi_s + 180^\circ) \bmod 360^\circ\bigr) - 180^\circ , \tag{200}
$$

and Ratio draws $\lvert H \rvert / \lvert H_s \rvert = 10^{\Delta G / 20}$ with the same $\Delta\varphi$. The page's check
stores a flat response, takes the next one 1 dB higher and 5° later, and reads 1.00 dB, $-5.00°$ and
$10^{1/20} = 1.12$.

**Limit lines.** "Limits…" reads a CSV file of the frequency in Hz, an upper and a lower limit in dB of the
magnitude's unit as shown; an empty field or a dash is no limit there, a first line of names is skipped, and the
frequencies must rise. Between two lines a limit runs straight against $\log_{10} f$ as in Eq. (199). The magnitude
checked is the result's own, H1 unsmoothed, in the units chosen, at each measured frequency $f_k$; with $U(f)$ and
$D(f)$ the upper and lower limits where defined,

$$
\text{point } k \text{ fails} \iff G_k > U(f_k)\ \text{or}\ G_k < D(f_k) , \qquad
\text{the run passes} \iff \text{no point fails} . \tag{201}
$$

The limits are drawn on the magnitude plot in the error colour, the points that fail are circled, and a line names the
file, the verdict, the points checked and the worst excess with its frequency, in the success or the error colour. For
the page's check, limits of 1, 2 and 3 dB up and $-1$, none and $-3$ dB down at 100 Hz, 1 kHz and 10 kHz, and a result of
0, 0, 2.5, 0 and $-4$ dB at five frequencies from 100 Hz to 10 kHz: 2.5 dB at 1 kHz is 0.5 dB above, $-4$ dB at 10 kHz
1.00 dB below the $-3$ dB limit, the worst, so the run fails at 2 of 5 points.

### 51.8 What was checked

*Table 100. The checks of the eight additions. All passed on the merged code; the time checks of `core_checks` failed
once under load and passed when run again, as before.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Correlation of white noise delayed by +37 and $-120$ frames | `spectrum_extras_checks` | Both forms peak at the delay with height 1 | Lags exact; heights 0.999998 (plain), 1.0005 to 1.006 (phase transform), tolerance 0.03 |
| The same with independent noise of equal power | `spectrum_extras_checks` | Eq. (186): $1/\sqrt 2$ | 0.7077 against 0.7071 |
| Low-passed noise delayed by 37 frames | `spectrum_extras_checks`, Figure 141 | The phase transform's peak is narrower | Half-height widths 2 and 28 frames |
| Clipped segments, 5 of 20 at 0.9995 FS | `spectrum_extras_checks` | Left out and counted; all 20 with the test off; the count restarts | 15 averaged, 5 counted; 20 and 0; 0 |
| The parabola's vertex at 37.3, $-12.75$ and 0 frames; a row without a positive value; a peak at the first lag | `main_check` | Eq. (188) and its limits | Within $6 \times 10^{-7}$ frames; none; $-100$ exactly |
| The trapezoid of Figure 143; a constant; a sine | `main_check` | Eqs. (193) to (196) in closed form | Levels within $10^{-8}$ FS, times within $10^{-11}$ s; none for the constant and the sine |
| The waveform cases of the reference data | `main_check` against `reference_pulse_reject.py` | The pulse values computed separately in numpy | 1 of 30 channels a pulse train; all agree |
| The readout's `rejected`, the state's `reject_overload`, the CSV rows and settings, the trace `correlation` | `main_check`, `preview_check`, `files_check` | The reference data, updated for the new keys | All 26 gateway check programs pass |
| The result header's layout | `layout_check.py` | Each kind's own info starts at byte 152; `SpectrumResultInfo` | 241 comparisons, no problem |
| The cross box, the clipped frames, the band power, the slices, the pulse rows | `page_logic_check.js` | Sent messages, readouts and drawing | All pass |
| Store, Difference, Ratio, Overlay; the limits' file and verdict; Nyquist and Nichols | `fra_page_check.js` | Readouts at the cursor, the verdict's text and colour, Eq. (198) | All pass |
| Every page with the tone through the air, at 1536 × 864 and 1100 × 760 | `render_low_hanging.py`, by eye | Layout and readings while measuring | Read; the FRA result's line, the slices' height, the Nyquist plot's height and the pulse rows for noise were corrected from it |

### 51.9 Choices made, which the user may change

*Table 101. The choices made in building the eight additions.*

| Choice | Made | Other cases |
|---|---|---|
| The clip threshold of Eq. (190) | 0.999 FS on any channel of the stream | Only the pair or channel shown; a threshold the user sets |
| The lag range | $\pm N/4$ frames, the spectrum row's size | $\pm N/2$ in a row of its own, at twice the values |
| The phase transform's floor | Bins under $10^{-12}$ of the largest set to zero | A floor relative to the noise, or a weighting between the two forms |
| What counts as a pulse train, Eq. (196) | Half of the samples within $0.1A$ of a level | Pulse values for every trace, as many oscilloscopes give them; another share |
| The duty cycle | None above 100 % | The width over the mean period between rising crossings |
| The band's bins | Those whose centres lie in the band | The edge bins weighted by the part inside |
| Where the stored response and the limits live | This browser, for the FRA page | A file on the gateway, shared by every browser |
| Limit lines | On the FRA magnitude only | On the phase, on the spectrum |
| The slices' held point | A fixed place on the plot (age and frequency) | A fixed row, moving with the data |

## 52. Triggered averaging of the scope and the spectrum

A signal that repeats with a trigger, a pulse, a tone burst or the response to the generator's own tone, can be
recovered from noise much larger than itself by averaging the records that the trigger starts, sample by sample: the
part locked to the trigger is the same in every record, and noise that is not averages away. HP's analysers called
this time averaging (`hp_dsa_comparison.md`, Table 1). The user asked for it with a careful choice of how it is
switched on, and chose, of the designs offered: each panel its own switch, next to what it changes; the waveform
measurements of the averaged trace; every record aligned to its trigger to a fraction of a sample; and the averaging
kinds of the spectrum's Averaging box. This section gives the definitions, the design and the checks; the contract is
in interfaces.md, Section 31.

### 52.1 The scope's average of triggered records

Let the scope's span be $S$ frames with $P$ of them before the trigger, and let trigger $j$ fall at the fractional input
index $t_j$ (Section 11 of interfaces.md: the edge trigger interpolates its crossing between frames; the generator
trigger computes it from the tone's phase). The record of trigger $j$ is the signal at the times

$$
x_j[i] = x(t_j - P + i) , \qquad i = 0, \ldots, S - 1 , \tag{202}
$$

so that sample $P$ of every record lies on its trigger. The linear average of $m$ records and the exponential one with
the time constant $N$ records are, with the weights of the spectrum's averages (Section 11.2 of interfaces.md),

$$
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{m} \quad (m \le N \text{ or linear}) , \qquad
\bar x_m = \bar x_{m-1} + \frac{x_m - \bar x_{m-1}}{N} \quad (m > N,\ \text{exponential}) , \tag{203}
$$

the first being the plain mean $\frac{1}{m}\sum_{j=1}^m x_j$. If each record is the locked waveform $s[i]$ plus noise
$n_j[i]$ of rms $\sigma$, independent between records, the mean holds $s[i]$ and noise of variance $\sigma^2/m$:

$$
\bar x_m[i] = s[i] + \frac{1}{m}\sum_{j=1}^{m} n_j[i] , \qquad
\sigma_{\bar x} = \frac{\sigma}{\sqrt m} , \tag{204}
$$

64 records lowering the noise by $20\log_{10}\sqrt{64} = 18.1$ dB and 1024 by 30.1 dB. The exponential average settles
at the variance of $2N - 1$ records (interfaces.md, Section 14.5). Only triggered traces are added: in Auto mode the
traces taken without a trigger are left out, and free running adds nothing. While the average runs the scope takes every
trigger whose trace does not overlap the one before, as for the persistence (interfaces.md, Section 24.1), rather than
one at a time.

### 52.2 Aligning each record to its trigger

The input is read at whole frames, while $t_j - P$ is fractional. Each record is therefore resampled: with
$t_0 = t_j - P$, $\mu = t_0 - \lfloor t_0 \rfloor$ and $H = 16$,

$$
x_j[i] = \sum_{k=-H+1}^{H} x\bigl[\lfloor t_0 \rfloor + i + k\bigr]\, h(k - \mu) , \qquad
h(u) = \frac{\sin \pi u}{\pi u} \cdot \frac{I_0\!\bigl(\beta\sqrt{1 - (u/H)^2}\bigr)}{I_0(\beta)} , \tag{205}
$$

a windowed sinc of 32 taps with Kaiser's window, $\beta = 7$, $I_0$ the modified Bessel function of order zero. For a
component $e^{i 2\pi f n}$ ($f$ in cycles per frame) the result is the wanted $e^{i 2\pi f (t_0 + i)}$ times

$$
G(f, \mu) = \sum_{k=-H+1}^{H} h(k - \mu)\, e^{\,i 2\pi f (k - \mu)} , \tag{206}
$$

whose magnitude lies within 0.003 dB of 1 up to $f = 0.40$ at every shift $\mu$, and is at worst $-0.39$ dB at
$0.45$ (the gateway's and the engine's checks, Figure 146). Aligning to the nearest frame instead leaves each record
shifted by $u_j$, spread evenly over $\pm\tfrac12$ frame, and the average keeps of each component the mean
$\mathrm{E}\,e^{i 2\pi f u}$:

$$
\int_{-1/2}^{1/2} e^{\,i 2\pi f u}\, du = \frac{\sin \pi f}{\pi f} , \tag{207}
$$

$\sin(\pi/4)/(\pi/4) = 0.900$, $-0.91$ dB, at a quarter of the sample rate and $-3.1$ dB at $0.45$, however many records
are averaged: an error the resampling removes, at the cost of $2H = 32$ multiplications per sample of each record. The
records need $H$ frames beyond the trace, so their triggers wait in a queue of 64 until those frames have arrived; a
record whose frames contain a break or were overwritten is left out and counted (`skipped`).

The trigger's own jitter is not removed. An edge trigger on a signal with noise of rms $\sigma_n$ crosses its level
with the slope $\dot x$ at a time off by about $\sigma_t = \sigma_n/\dot x$, and a component at frequency $f$ (Hz) then
keeps, for Gaussian jitter, $\mathrm{E}\,e^{i 2\pi f \delta} = e^{-(2\pi f \sigma_t)^2/2}$:

$$
g_\mathrm{jitter}(f) = e^{-(2\pi f \sigma_t)^2 / 2} , \qquad \sigma_t = \frac{\sigma_n}{\dot x} . \tag{208}
$$

For a tone of amplitude $A$ at $f_0$, $\dot x = 2\pi f_0 A$ at its zero crossing; 0.5 FS at 1 kHz with 0.02 FS of noise
gives $\sigma_t = 0.02/(2\pi \times 1000 \times 0.5) = 6.4\ \mu$s and at 1 kHz $e^{-(2\pi \times 1000 \times 6.4 \times
10^{-6})^2/2} = 0.9992$, $-0.007$ dB, but at 10 kHz $-0.70$ dB. The generator trigger follows the tone's phase and has
none of this jitter, so the bubble recommends it for a signal buried in noise.

![Figure 144](figures/framework_tavg_engine.png)

*Figure 144. The chosen design: the engine takes every trigger, copies its record with the margin from the input ring,
resamples it to its trigger's time and adds it; the scope's slot shows the average reduced to pixels, and slot 9 holds
it at full rate for the gateway's measurements. Drawing: `scripts_archive/triggered_average/fig_triggered_average.py`.*

![Figure 145](figures/framework_tavg_page.png)

*Figure 145. The rejected design: averaging in the page the traces it receives. They are the newest of each poll, not
every trigger, and reduced to pairs of minimum and maximum for drawing, so that neither the noise nor the alignment
could be right.*

![Figure 146](figures/framework_tavg_alignment.png)

*Figure 146. The gain the alignment leaves on the average, Eq. (206) at its worst shift and Eq. (207) for alignment to
the nearest frame.*

### 52.3 The spectrum's vector average

With "Trigger with scope" ticked the spectrum already takes one FFT frame of $N$ samples per trigger, starting at the
first whole frame at or after the trigger, $\lceil t_j \rceil$, a fraction $d_j = \lceil t_j \rceil - t_j$ of a frame
late. The vector averages average the frames' complex spectra, each rotated back by that fraction:

$$
\bar X_k = \frac{1}{m} \sum_{j=1}^{m} X_k^{(j)}\, e^{-i 2\pi k d_j / N} , \tag{209}
$$

with the weights of Eq. (203) for the exponential one, and the row shows $|\bar X_k|^2$ in the spectrum's scaling. The
rotation follows from the shift theorem: frame $j$ holds $s(n + d_j)$, whose transform is $S_k\, e^{+i 2\pi k d_j / N}$
for the component at bin $k$, so that the factor in Eq. (209) brings every frame to the trigger. Since the transform is
linear, $\bar X_k$ is the transform of the time-averaged frame. With noise of power $\sigma_X^2$ per bin and frame,

$$
\mathrm{E}\,|\bar X_k|^2 = |S_k|^2 + \frac{\sigma_X^2}{m} , \tag{210}
$$

so the floor of noise not locked to the trigger falls by $10\log_{10} m$ dB, 18.1 dB for 64 frames, while a locked tone
keeps its level; the power average only steadies the floor at $\sigma_X^2$. Without the rotation the frames would
disagree by up to a frame in time, which lowers a tone at frequency $f$ as in Eq. (207). The engine's check shows both
(Table 103). The cross row keeps the average of each frame's products. Peak hold has no vector form, and a vector
average needs the triggered frames; the gateway and the engine refuse it otherwise. The averaging line states the fall,
$10 \log_{10} m_\mathrm{eq}$ dB with $m_\mathrm{eq}$ the equivalent count.

### 52.4 How it is switched on and shown

*Table 102. The controls and what they send (interfaces.md, Section 31).*

| Panel | Control | Sends | Shows |
|---|---|---|---|
| Scope | Averaging: Off; Linear, triggers; Linear, until stopped; Exponential, triggers; with Triggers (the count) | `scope_average`: `mode`, `length_by`, `count`, then code 48 action 0 | The count in the Scope's heading, in a slot of 22 em: "averaged 37 of 64 traces", "averaging: waiting for a trigger", "averaging: no trigger in free running" |
| Scope | Restart averaging, Stop/Continue averaging | `action`: `restart`, `stop`, `continue`; code 48 actions 3, 1, 2 | ", stopped" or ", complete" after the count |
| Scope | Single trace | With a linear count: armed again until the average is complete | The scope then stops |
| Spectrum | Averaging, Mode: Vector, FFT frames; Vector, until stopped; Vector, exponential (listed only with Trigger with scope) | `spectrum`: `average` linear or exponential, `vector` true; code 33 bit 18 | "Vector: 64 of 64 FFT frames; noise not locked to the trigger about 18.1 dB down" |

The Scope's list follows the gateway's state, not the page's own memory, so that every page shows the average that
runs. Unticking "Trigger with scope" turns a vector mode into its power counterpart. While the average is shown the
waveform measurements and the scope's CSV are of it (the gateway reads slot 9), and the measurements' source line says
so; the persistence still draws every trace. The average starts again when the trigger, the span or the trigger
position change, but not when only the plot's width does.

### 52.5 What was checked

*Table 103. The checks of the triggered averages. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The interpolation's gain, Eq. (206), at 20 shifts | `triggered_average_checks` | Flat to 0.40 fs; at 0.45 fs | Within 0.0024 dB; loss at most 0.39 dB |
| A tone at 0.4 cycles per frame, 64 records at random fractional trigger times | `triggered_average_checks` | The average keeps the tone | Largest error $4.5 \times 10^{-5}$ FS of 0.5 FS |
| Noise only, 16 and 256 records | `triggered_average_checks` | Eq. (204), times the interpolation's noise gain $\sqrt{\sum h^2} = 0.985$ | Ratios 1.02 and 1.04 against 0.985, within 0.15 |
| Linear count, exponential weights, hold | `triggered_average_checks` | Eq. (203) | 10 of 15 taken; 2.000 exactly; none taken while held |
| A tone off the bin grid, 64 frames at random fractions, vector | `triggered_average_checks` | Eq. (209): the level kept; without the rotation lower | 0.00 dB; 1.32 dB lower without |
| Noise floor, vector against power average, 64 frames | `triggered_average_checks` | Eq. (210), $-10\log_{10}64 = -18.06$ dB | $-18.14$ dB |
| Live: a tone with noise through ingest and the live processor, 16 records | `triggered_average_checks` | `RESF_AVERAGED`, `ScopeResultInfo`, slot 9 equal to slot 0, residual $0.2/\sqrt{16} \times 0.985$ | All; residual 0.0476 against 0.0493 FS |
| Live: the triggered vector spectrum, 16 frames | `triggered_average_checks` | 16 frames, the tone at its level | 16; $-6.024$ against $-6.02$ dBFS |
| The results mapping of ten slots, slot 9 after slot 8 | `command_checks`, `layout_check.py` | Layout version 5, `ScopeResultInfo` | All; 249 comparisons, no problem |
| Code 48's arguments; bit 18 only for triggered vector averages without peak hold | `main_check` | The gateway's commands | All |
| The page's list, buttons, heading count, vector modes and averaging line | `page_logic_check.js` | Messages sent and text shown | All |

### 52.6 Choices made, which the user may change

*Table 104. The choices made in building the triggered averages.*

| Choice | Made | Other cases |
|---|---|---|
| The interpolation | 32 taps, Kaiser $\beta = 7$: flat to 0.40 fs | Longer for a flat band nearer 0.5 fs, at more cost per sample |
| Auto mode | Only triggered traces added | Untriggered traces too (they do not line up) |
| Persistence while averaging | Every raw trace, as before | The averages, one picture per update |
| When the average starts again | Trigger, span or position changed | Also at any scope setting |
| Single with averaging | A linear count completes, then the scope stops; other modes take one trace | Single disabled while averaging |
| The vector average's cross row | The average of each frame's products, as before | From the averaged spectra, $\bar X_a^* \bar X_b$ |
| The triggered spectrum's frames | One per scope trace published, as before | One per trigger, as the scope's average takes |

## 53. The gain stability of a loopback through a Topping E2x2, measured with the lock-in

How steady an interface's gain is decides how long a calibration or a reference reading stays valid, and how small a
change in a device the program can see by comparing two readings. The lock-in measures a level to well below a part per
million in a fraction of a second, so it can answer this for the interface itself. The user recorded such a test on a
Topping E2x2: the interface's headphone output wired straight back to its two instrument inputs, a 1 kHz tone, ten
minutes of the lock-in's output. This section analyses that record: the drift over the ten minutes, the short
excursions that look like pepper noise on the Lock-in page's strip chart, and the Allan deviation of the level and of
the phase. The record is `research_records/lockin_stability/lockin_stream-20261212-231246.csv`, the analysis
`scripts_archive/lockin_gain_stability.py`, and its output `research_records/lockin_gain_stability_output.txt`.

### 53.1 The test and what was recorded

The headphone output's left channel was wired to instrument input 1 and its right channel to instrument input 2, with
nothing in between, and the generator's 1 kHz tone reached both channels. Demodulators 1 and 2 read inputs 1 and 2
with a reference at 1000 Hz, a low-pass filter of four first-order sections with $\tau = 0.1$ s each, and the bank's two
means before each output (Section 26), at an output rate of 10 Sa/s. Their noise bandwidth, as the engine reported
it, is 0.757 Hz: 3.1 % below the 0.781 Hz that Eq. (27) gives for the four sections alone, which is the reduction that
Section 26 gives for the two means. The Lock-in page's history was saved as CSV: 6000 frames, 600 s without a gap,
beginning 3009 s after the lock-in stream started. Not recorded with it are the sample rate, the generator's level,
the setting of the headphone volume, the inputs' gain, the room's temperature and how long the interface had been on.

From each demodulator's in-phase and quadrature outputs $X$ and $Y$ (Eq. 25, in FS rms), the level, the phase and the
level relative to its mean are

$$
R = \sqrt{X^2 + Y^2} , \qquad \theta = \operatorname{atan2}(Y, X) , \qquad y(t) = \frac{R(t)}{\langle R \rangle} - 1 ,
\tag{211}
$$

with $\langle R \rangle$ the mean over the record. $y$ is the fractional deviation of the gain from the output's digital
value to the input's, and plays the part that the fractional frequency plays in the analysis of clocks [N1, Section
5.2]. The levels were $R_1 = 0.590191$ and $R_2 = 0.593029$ FS rms, $-1.57$ and $-1.53$ dBFS with a full-scale sine at
0 dBFS (the sine's peak at 0.835 and 0.839 of full scale), so that the left channel's path has 0.48 % ($-0.042$ dB)
less gain than the right one's. The phases were $-1.7$ and $-4.8$ µrad from the reference, set near zero by the page's
auto-phase; $Y$ is about $10^{-6}$ of $X$, so that $R$ and $X$ differ by less than $10^{-11}$ FS.

The lock-in stream holds $X$ and $Y$ as 32-bit floating-point numbers (interfaces.md, Section 16.2). At 0.59 FS a step
of the last bit is $q = 2^{-24} = 5.96 \times 10^{-8}$ FS, 0.10 ppm of the level, and rounding to it adds noise of

$$
\sigma_q = \frac{q}{\sqrt{12}} = \frac{5.96 \times 10^{-8}\ \text{FS}}{3.46} = 1.72 \times 10^{-8}\ \text{FS} ,
\tag{212}
$$

0.029 ppm of the level, fifteen times below the smallest scatter found in Section 53.3. The storage does not limit this
record; it would limit a reading steadier than about 0.03 ppm per frame.

### 53.2 A drift common to both channels, slowing as the interface warms

Figure 147 shows the whole record. Both levels fall by about 120 ppm over the ten minutes: a straight line fitted to
each gives $-687$ ppm/h for input 1 and $-713$ ppm/h for input 2, and the fall slows from about $-1080$ ppm/h over the
first 100 s to about $-460$ ppm/h over the last 100 s, a warm-up that had not ended when the record began, 50 minutes
after the lock-in stream started.

The ratio of the two channels cancels what they share. With $\rho = R_1/R_2$, its relative deviation is

$$
y_\rho = \frac{\rho}{\langle \rho \rangle} - 1 \approx y_1 - y_2
\tag{213}
$$

to first order in $y$. Its drift is $+26$ ppm/h, 3.7 % of the common drift of $-700$ ppm/h, and its change over the
record 38 ppm peak to peak against 116 and 126 ppm for the channels. The drift therefore belongs to what both channels
share, the interface's converters, references, supply and temperature, and not to the parts of the left or the right
channel alone.

![Figure 147](figures/framework_lockin_stab_record.png)

*Figure 147. The ten-minute record: each input's level relative to its mean, and the ratio of the two levels, from the
lock-in's frames at 10 Sa/s. Topping E2x2, headphone output to the instrument inputs, 1 kHz, four filter sections of
0.1 s. The shaded minute is drawn in Figure 148. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.3 The short excursions that look like pepper noise are changes of one channel's gain

On the Lock-in page's strip chart the level shows sharp, sparse spikes up and down. Figure 148 shows one minute of both
levels with a straight line fitted over the minute removed from each, and the two phases on the same scale, a
microradian of phase drawn as high as a part per million of level. Over that minute the level varies by 2.1 and
2.2 ppm rms, the phase by 36 and 47 nrad rms.

To find the excursions in the whole record, each level's residual from its running median over 21 frames (2 s) was
compared with the residual's robust standard deviation, 1.4826 times its median absolute deviation, which is 0.45 ppm
for both inputs. The residuals have heavier tails than Gaussian noise: their kurtosis is 4.6 for input 1 and 7.0 for
input 2, against 3 for Gaussian noise, and 120 and 225 frames lie beyond four robust standard deviations. Beyond six
lie 2 excursions in input 1 and 14 in input 2 (45 frames), each a single excursion of 2.7 to 4.9 ppm, 7 of the 16 up
and 9 down. Three observations place them.

- **They are shorter than the filter can show.** Their width at half height is 0.4 to 0.7 s, counted in frames of
  0.1 s. A pulse of area $a$ much shorter than $\tau$ comes out of the filter as $a$ times the impulse response of the
  four sections, $h(t) = t^3 e^{-t/\tau}/(6\tau^4)$, whose peak at $t = 3\tau$ is

  $$
  h(3\tau) = \frac{27\tau^3 e^{-3}}{6\tau^4} = \frac{4.5\,e^{-3}}{\tau} = \frac{0.224}{0.1\ \text{s}} = 2.24\ \text{s}^{-1} ,
  \tag{214}
  $$

  2.18 s⁻¹ with the two means, at a width of 0.42 s at half height. A pulse of 0.3 s comes out 0.47 s wide and one of
  0.5 s 0.58 s wide. The excursions therefore last less than about half a second, most as short as the filter can
  resolve, and what the lock-in measures of each is its area, 1.2 to 3.2 ppm s here (the sum of its residual times
  0.1 s): an event of 1.3 ppm s reads 2.8 ppm at its peak whether it lasted 10 ms at 130 ppm or 100 ms at 13 ppm.
- **They change the gain; they add no signal.** If a disturbance added to the signal a phasor of relative size
  $\varepsilon$ at an angle $\psi$ from it, the level and the phase would change by

  $$
  \frac{\delta R}{R} = \varepsilon \cos\psi , \qquad \delta\theta = \varepsilon \sin\psi ,
  \tag{215}
  $$

  both of rms $\varepsilon/\sqrt{2}$ over random angles. At the excursions the phase moved by a median 0.016, and at most
  0.029, of the level's relative change, which for an added signal would need $\psi$ within 1.7° of 0° or 180° at every
  one of the sixteen. They are changes of the path's gain.
- **They belong to one channel.** No excursion of one input lies within 1 s of an excursion of the other, and the two
  inputs' residuals correlate by 0.06. Input 2's fourteen fall between 193 and 440 s of the record, none in its first
  193 s or its last 160 s, and input 2 also stepped down by 14.3 ppm within half a second at 359 s and stayed there
  (Figure 147). Input 1 shows no such step.

The pepper noise is thus an intermittent process in the gain of one channel's own parts, with short excursions in both
directions and an occasional lasting step, as a burst ("popcorn") process in a gain-setting part would produce; this
record cannot confirm that. Whether it lies on the output side, in the headphone amplifier's right channel, or on the
input side, in input 2, would be settled by swapping the two cables: excursions that move with the cable come from the
output. Their true length and shape would show in a recording at the full sample rate, demodulated afterwards, or in
the lock-in with a time constant of a few milliseconds and an output rate to match.

![Figure 148](figures/framework_lockin_stab_minute.png)

*Figure 148. One minute of the record, from 391 s, each trace with its own straight-line fit over the minute removed:
the level of input 1 and of input 2, and the phase of both, on one scale (ppm for the level, µrad for the phase). The
markers show the excursions beyond six robust standard deviations of the residual from a 2 s running median. The level
varies by 2.1 and 2.2 ppm rms, the phase by 36 and 47 nrad rms. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.4 The level is repeatable to about 1 ppm over seconds, and the drift takes over beyond 10 s

The Allan deviation $\sigma_y(\tau)$ measures how much the average of a quantity over an interval $\tau$ changes from
one interval to the next, as a function of $\tau$: two neighbouring averages differ by $\sqrt{2}\,\sigma_y(\tau)$ rms.
With the level's samples $y_i$ at intervals $\tau_0 = 0.1$ s, their running sum $x_j = \tau_0 \sum_{i<j} y_i$ over
$N = 6001$ values and $\tau = m\tau_0$, the overlapping estimate is

$$
\sigma_y^2(\tau) = \frac{1}{2\,(N - 2m)\,\tau^2} \sum_{j=1}^{N-2m} \left(x_{j+2m} - 2x_{j+m} + x_j\right)^2
\tag{216}
$$

[N1, Section 5.2.4, Eq. (11), p. 16]. On logarithmic axes a slope of $\tau^{-1/2}$ is white noise of the level,
$\tau^{0}$ flicker ($1/f$) noise, $\tau^{+1/2}$ a random walk and $\tau^{+1}$ a linear drift [N1, Figure 3(a), p. 10;
p. 12]. The script checks its code on synthetic white noise, which gives $\sigma_0/\sqrt{m}$ within its statistical
error, and on a linear drift, which gives Eq. (217) to $10^{-14}$. The error bars of Figure 149 are 68 % intervals from
the chi-square distribution [N1, Eq. (12), p. 17] with the degrees of freedom of flicker noise [N1, Table 5, p. 40]:
$\pm 1$ % at 0.1 s, $-6$ to $+7$ % at 6 s, and 0.76 to 1.94 times the value at 150 s, where the record holds only four
intervals.

A linear drift $y = a + Dt$ makes the means over neighbouring intervals differ by exactly $D\tau$, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2}\left\langle(\bar y_{k+1} - \bar y_k)^2\right\rangle = \tfrac{1}{2}D^2\tau^2 , \qquad
\sigma_y(\tau) = \frac{|D|\,\tau}{\sqrt{2}} .
\tag{217}
$$

With the common drift $D = -0.1945$ ppm/s ($-700$ ppm/h) this is 0.14 ppm at 1 s, 1.38 ppm at 10 s and 13.8 ppm at
100 s, the dotted line of Figure 149.

The level's deviation (Figure 149, left) reads in three parts.

- **Below 1 s the curve is the filter's.** The four sections' impulse response peaks at 0.30 s and is 0.41 s wide at
  half height, and their step response reaches 99 % at 1.0 s, so frames closer than about a second average overlapping
  stretches of the signal. The deviation rises there because the filter smooths; the values below 1 s say nothing
  about the interface.
- **From 1 to 5 s it is nearly flat, a flicker floor.** $\sigma_y$ rises only from 0.97 to 1.36 ppm for input 1 and
  from 1.32 to 2.00 ppm for input 2 between 1.1 and 4.4 s, and the Hadamard deviation, which a linear drift does not
  affect [N1, p. 12], stays at 0.97 to 1.00 ppm for input 1 from 2.0 to 4.4 s. A longer average does not make a reading
  more repeatable than about 1 ppm for input 1 and 1.5 ppm for input 2. For flicker noise of the level, with the
  one-sided spectrum $S_a(f) = h_{-1}/f$, $\sigma_y^2 = 2\ln 2\,h_{-1}$ [N1, Eq. (67), p. 73]. As the single-sideband
  phase noise is half the phase spectrum, $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$ [N1, Section 6.2,
  p. 69], so the AM noise in one sideband relative to the carrier is half the spectrum of the level: an amplitude
  modulation of depth $\mu$ has the mean square $\mu^2/2$ and puts $\mu/2$ of the carrier into each sideband, a power
  of $\mu^2/4$. Hence

  $$
  h_{-1} = \frac{\sigma_y^2}{2\ln 2} , \qquad
  \mathcal{L}_\mathrm{AM}(f) = 10\log_{10}\frac{S_a(f)}{2} = 10\log_{10}\frac{h_{-1}}{2f} .
  \tag{218}
  $$

  With the linear drift removed, $\sigma_y(2\ \text{s}) = 1.10$ ppm for input 1 gives
  $h_{-1} = (1.10 \times 10^{-6})^2/1.386 = 8.8 \times 10^{-13}$ and $\mathcal{L}_\mathrm{AM} = -113.6$ dBc/Hz at
  0.1 Hz from the carrier; input 2's 1.58 ppm gives $1.8 \times 10^{-12}$ and $-110.4$ dBc/Hz. The spectrum of the level
  itself (Welch's method, segments of 100 s) agrees: $f\,S_a(f)$ has the medians $8.2 \times 10^{-13}$ and
  $1.7 \times 10^{-12}$ from 0.02 to 0.3 Hz, though its slope, $-1.3$ and $-1.6$, is steeper than flicker's $-1$, a
  share of random walk or of the drift's curvature. Above about 0.5 Hz the filter hides the spectrum.
- **Beyond 10 s the common drift dominates.** As measured, both inputs approach Eq. (217) from about 20 s on: 4.6 and
  5.3 ppm at 30 s against its 4.1 ppm, and 17.0 and 16.8 ppm at 114 s against its 15.7 ppm. With a straight line removed from each, input 1 has 1.5 ppm at 10 s and 7.0 ppm at 114 s, input 2
  2.3 and 5.2 ppm; what remains there is the drift's curvature and a slower wander, from only four or five intervals.

The ratio of the two inputs (green) is noisier than either input below 10 s, since their short-term fluctuations are
largely independent, and much steadier beyond, since their drift is common. For $y_\rho \approx y_1 - y_2$ (Eq. 213),
with a correlation $c$ between the two inputs' fluctuations at the averaging time $\tau$,

$$
\sigma_\rho^2(\tau) = \sigma_1^2 + \sigma_2^2 - 2\,c\,\sigma_1\sigma_2 ,
\tag{219}
$$

and the measured deviations give $c = 0.15$ at 1.1 s ($\sigma_\rho = 1.52$ ppm, against 1.64 ppm for independent
inputs), 0.48 at 10 s and 0.92 at 114 s, where the ratio has 6.9 ppm against 17 ppm for each input. A measurement that
divides one input by the other, as the impedance page's ratio of input 2 to input 1 does, therefore gains steadiness
over minutes and loses some over seconds.

The excursions of Section 53.3 add little to these numbers. Events of area $a$ at the rate $\lambda$, far apart and
shorter than $\tau$, raise the mean of an interval that holds one by $a/\tau$. For $\lambda\tau \ll 1$ two
neighbouring means then differ by $\pm a/\tau$ with the probability $2\lambda\tau$, and otherwise not at all, so that

$$
\sigma_y^2(\tau) = \tfrac{1}{2} \cdot 2\lambda\tau \cdot \left(\frac{a}{\tau}\right)^2 = \frac{\lambda\,a^2}{\tau} .
\tag{220}
$$

Input 2's fourteen in 600 s, $\lambda = 0.0233$ s⁻¹ with an rms area of 1.99 ppm s, give 0.30 ppm at 1 s and 0.10 ppm
at 10 s. Cutting them out of the record, each replaced by a straight line from 0.5 s before it to 0.5 s after it,
lowers input 2's deviation from 1.28 to 1.19 ppm at 1 s and from 1.81 to 1.75 ppm at 3 s, and leaves 2.71 ppm at 10 s:
input 2 is less steady than input 1 mainly through its twice larger flicker level, not through the excursions.

![Figure 149](figures/framework_lockin_stab_adev.png)

*Figure 149. Overlapping Allan deviation (Eq. 216) of the level (left) and of the phase (right) of input 1 (left
channel) and input 2 (right channel), of the ratio of the two levels and of the difference of the two phases; dashed,
each input's level with its straight-line drift removed; dotted, the common drift as Eq. (217). Below 1 s (shaded) the
lock-in's filter shapes the curves. Error bars: 68 % intervals with the degrees of freedom of flicker noise [N1, Table
5]. Script: `scripts_archive/lockin_gain_stability.py`.*

### 53.5 The phase holds to a few picoseconds, as one clock for output and inputs allows

Over the 600 s the phase of input 1 stays within 0.32 µrad and that of input 2 within 0.58 µrad, peak to peak (Figure
149, right); their Allan deviations are 24 and 29 nrad at 1 s, and 15 and 23 nrad at 10 s. A change of the phase at
the frequency $f$ is a change of the path's delay by

$$
\delta t = \frac{\delta\theta}{2\pi f} = \frac{24 \times 10^{-9}\ \text{rad}}{2\pi \times 1000\ \text{Hz}} = 3.8\ \text{ps}
\tag{221}
$$

for input 1 at 1 s, and 2.3 ps at 10 s; input 2 has 4.6 and 3.7 ps. Input 2's phase drifts by $+38.6$ nrad/min
($+6.2$ ps/min) against $+4.8$ nrad/min ($+0.8$ ps/min) for input 1, so that the Allan deviation of the two phases'
difference grows to 50 to 80 nrad at 90 to 150 s; the two phases correlate by 0.38. An output and an input on separate clocks would
instead turn the phase at $2\pi f$ times their fractional frequency difference: 6.3 mrad/s for 1 ppm at 1 kHz.

### 53.6 What the record says about measurements with this interface

Table 105 collects the numbers.

- **Over seconds,** a level read with the lock-in at $\tau = 0.1$ s is repeatable to about 1 ppm on input 1 and 1.5 ppm
  on input 2: averages over 1 s differ from the next by $\sqrt{2}\,\sigma_y = 1.4$ and 1.9 ppm rms. Averaging longer
  does not help, because the level's own flicker noise sets this floor.
- **Over minutes,** the warm-up drift dominates: averages over 10 s differ from the next by 2.8 and 3.8 ppm rms, over
  100 s by about 20 ppm. The ratio of the two channels cuts the drift by a factor of 27, to $+26$ ppm/h.
- **The short excursions** are changes of one channel's gain lasting under half a second, of 2.7 to 4.9 ppm, at times
  and mostly on input 2; they add about 0.3 ppm to its deviation at 1 s.
- **The phase** holds to 15 to 30 nrad, 2 to 5 ps of delay at 1 kHz, from seconds to minutes; input 2's path delay
  drifts by 6 ps/min.
- **The stream's 32-bit values** (Eq. 212) are fifteen times finer than the smallest scatter.

Still open: a record over hours from a cold start would show when the drift ends; the cable swap and a recording at the
full rate would locate the excursions and show their shape.

*Table 105. The loopback's numbers: each input's level relative to its mean, the ratio of the levels and the difference
of the phases, from the record of Section 53.1.*

| Quantity | Input 1 (left channel) | Input 2 (right channel) | Ratio or difference |
|---|---|---|---|
| Level, FS rms (dBFS, a full-scale sine at 0 dBFS) | 0.590191 ($-1.57$) | 0.593029 ($-1.53$) | 0.995216 ($-0.042$ dB) |
| Drift over the 600 s (ppm/h) | $-687$ | $-713$ | $+26$ |
| Drift over the first and the last 100 s (ppm/h) | $-1031$, $-444$ | $-1122$, $-468$ | $+91$, $+24$ |
| Allan deviation at 1.1 s (ppm) | 0.97 | 1.32 | 1.52 |
| Allan deviation at 10 s, as measured and with the drift removed (ppm) | 2.01, 1.54 | 2.71, 2.29 | 2.48, 2.48 |
| Allan deviation at 114 s, as measured and with the drift removed (ppm) | 17.0, 7.0 | 16.8, 5.2 | 6.9, 6.9 |
| Flicker level $h_{-1}$ from the deviation at 2 s, and from the spectrum | $8.8 \times 10^{-13}$, $8.2 \times 10^{-13}$ | $1.8 \times 10^{-12}$, $1.7 \times 10^{-12}$ | |
| AM noise in one sideband at 0.1 Hz from the carrier (dBc/Hz) | $-113.6$ | $-110.4$ | |
| Residual from a 2 s running median: robust standard deviation (ppm), kurtosis | 0.45, 4.6 | 0.45, 7.0 | correlation 0.06 |
| Excursions beyond six robust standard deviations in 600 s | 2 | 14, and a step of $-14.3$ ppm | none within 1 s of each other |
| Phase: standard deviation and peak to peak (nrad) | 44.5, 322 | 127, 580 | correlation 0.38 |
| Phase drift (nrad/min) | $+4.8$ | $+38.6$ | $-33.9$ |
| Allan deviation of the phase at 1 s and 10 s (nrad) | 24, 15 | 29, 23 | 33, 17 |

### 53.7 A second record at a lower headphone volume: less drift, but not a steadier level

The same wiring and settings were recorded again with the headphone output's volume turned down a little (the record
is `research_records/lockin_stability/lockin_stream-20261213-013543.csv`; its output is
`research_records/lockin_gain_stability_lowgain_output.txt`). It has 9018 frames, 902 s without a gap, beginning 1210 s
after the lock-in stream started, and was analysed by the same script with the suffix `lowgain`
(`python lockin_gain_stability.py <csv> lowgain`; the length of the record and the place of the minute of Figure 149c are
taken from the data, and the figures take the suffix). The demodulators are as in Section 53.1, with the same noise
bandwidth of 0.757 Hz. The levels are $R_1 = 0.335466$ and $R_2 = 0.334415$ FS rms, $-6.48$ and $-6.50$ dBFS (the sine's
peak at 0.474 and 0.473 of full scale), 5 dB below the first record, and the ratio is now $1.003144$ ($+0.027$ dB): input
1 has 0.31 % *more* gain than input 2, where it had 0.48 % less. The phases are $+0.25$ and $+0.17$ µrad. A step of the last bit
is $q = 2^{-25} = 2.98 \times 10^{-8}$ FS at this level, 0.089 ppm of it, and Eq. (212) gives 0.026 ppm, still far below the
smallest scatter.

**What changed.** Table 105a puts the two records side by side.

- **The warm-up trend is gone, and with it the shared drift.** The straight-line drift is $-134$ ppm/h on input 1 and
  $+0.4$ ppm/h on input 2, against $-687$ and $-713$ ppm/h. Both channels fell together before; now they move
  separately, so the ratio no longer cancels anything: its drift is $-134$ ppm/h, 201 % of the common drift of $-67$ ppm/h
  (it was 3.7 %), and its change over the record, 71 ppm peak to peak, is larger than either channel's (53 and 56 ppm).
  The two inputs' level deviations are uncorrelated at long times: $c = -0.25$ at 127 s from Eq. (219), where it was 0.92
  at 114 s. A drift that two channels share is the interface's (converters, references, supply); what they do not share
  here is at the level of each channel's own path. The first 100 s fall by $-488$ ppm/h on input 1 and the last 100 s by
  $-1151$ ppm/h on input 2, so the trends are slow wanders over a few minutes (Figure 149a), not one steady drift.
- **The short-term scatter did not improve; it is about 1.3 to 1.5 times larger.** The Allan deviation at 1 s is 1.43,
  1.62 and 1.96 ppm for input 1, input 2 and the ratio (0.97, 1.32 and 1.52 before); at 10 s it is 2.0, 3.0 and 3.1 ppm (2.0,
  2.7 and 2.5). The level's spectrum between 0.02 and 0.3 Hz slopes as $-1.32$ and $-1.57$ (flicker is $-1$), the flicker
  level read from the deviation at 2 s is $h_{-1} = 2.0 \times 10^{-12}$ and $2.6 \times 10^{-12}$ (the spectrum gives
  $2.1 \times 10^{-12}$ and $2.3 \times 10^{-12}$), twice and 1.4 times the first record's, and the AM noise in one
  sideband at 0.1 Hz from the carrier is $-110.1$ and $-108.8$ dBc/Hz ($-113.6$ and $-110.4$). Noise
  that does not scale with the signal (the converter's own) weighs more against a carrier 5 dB lower: the deviation would
  rise by 1.8 times and the flicker level by 3.2 times. The deviation at 1 s rose by 1.5 and 1.2 times, less than that,
  so the level noise is at most partly additive; the volume setting's own contribution cannot be told from two records.
- **Beyond 100 s the curve flattens instead of rising.** The first record's deviation climbed to 17 ppm at 114 s with the
  warm-up drift; here it reaches 5.1, 5.7 and 8.6 ppm at 127 s and then falls (5.6, 5.1 and 6.7 ppm at 225 s), the mark of
  a wander with a time scale of minutes rather than a drift. With the straight line removed the values are 3.8, 5.7 and 7.4
  ppm at 127 s. The drift as an Allan deviation, Eq. (217), would give only 1.3 ppm at 100 s: it explains little of
  this record.
- **The excursions are fewer and, but for the first minute, similar in size.** Beyond six robust standard deviations
  there are 6 on input 1 and 8 on input 2 in 902 s, against 2 and 14 in 600 s (input 2's rate is 0.009 per second, from
  0.023). Most lie within the first 50 s (1241 to 1248 s) and include the largest,
  $-21.7$ ppm (area $-9.8$ ppm s) on input 2 at 1246 s, over 4 times the first record's largest; the rest are 4.3 to 4.9 ppm.
  Two of them lie within 1 s of one on the other input (none did before) and the residuals' correlation is 0.20 (0.06): the
  start-up transient is shared, the others are not. The phase residual is 2 % of the level's at the median and 6 % at
  most (3 % and 3 %), so they are still changes of gain. Input 2's kurtosis is 48.8 (7.0), from the start-up events;
  cutting the excursions out changes its deviation by 0.04 ppm at 1 s (1.62 to 1.58 ppm) and not at 10 s. No lasting
  step beyond 5 robust standard deviations (14 and 15 ppm) occurred (the first had one, $-14.3$ ppm).
- **The phase is five to ten times less steady.** Its Allan deviation at 1 s is 39 and 60 nrad (24 and 29 before; 6.1 and
  9.5 ps at 1 kHz) and at 10 s 25 and 48 nrad (15 and 23); the peak to peak over the record is 1.37 and 1.83 µrad (0.32
  and 0.58). The two phases correlate by 0.96 (0.38) and both wander at $+68$ and $+83$ nrad/min, so that their
  difference drifts by only $-15$ nrad/min (35 nrad at 10 s, 60 nrad at 1 s): a common phase wander of the interface's
  clock or of the reference of the demodulators, not of one channel's path. The phase difference's deviation is the
  first record's order at 10 s (35 against 17 nrad) and grows beyond.

![Figure 149a](figures/framework_lockin_stab_record_lowgain.png)

*Figure 149a. The 902 s record at the lower volume: each input's level relative to its mean and the ratio of the two,
as Figure 147. Script: `scripts_archive/lockin_gain_stability.py`.*

![Figure 149b](figures/framework_lockin_stab_adev_lowgain.png)

*Figure 149b. The Allan deviations of the level and of the phase of the second record, as Figure 149.*

![Figure 149c](figures/framework_lockin_stab_minute_lowgain.png)

*Figure 149c. A minute of the second record (t = 586 to 646 s of the record), each trace with its straight line
removed, as Figure 148: the level's rms is 3.2 and 3.8 ppm, the phase's 49 and 81 nrad.*

*Table 105a. The second record's numbers against the first's (Table 105), input 1 / input 2 / ratio or difference.*

| Quantity | First record (600 s) | Second record (902 s) |
|---|---|---|
| Level, dBFS | $-1.57$ / $-1.53$ / $-0.042$ dB | $-6.48$ / $-6.50$ / $+0.027$ dB |
| Drift (ppm/h) | $-687$ / $-713$ / $+26$ | $-134$ / $+0.4$ / $-134$ |
| Allan deviation at 1 s (ppm) | 0.97 / 1.32 / 1.52 | 1.43 / 1.62 / 1.96 |
| Allan deviation at 10 s (ppm) | 2.01 / 2.71 / 2.48 | 1.99 / 3.01 / 3.13 |
| Allan deviation at 114 s and 127 s (ppm) | 17.0 / 16.8 / 6.9 | 5.1 / 5.7 / 8.6 |
| Flicker level $h_{-1}$ from the deviation at 2 s | $8.8 \times 10^{-13}$ / $1.8 \times 10^{-12}$ | $2.0 \times 10^{-12}$ / $2.6 \times 10^{-12}$ |
| Excursions beyond six robust standard deviations | 2 / 14 | 6 / 8 |
| Phase Allan deviation at 1 s and 10 s (nrad) | 24, 15 / 29, 23 / 33, 17 | 39, 25 / 60, 48 / 60, 35 |
| Phase correlation of the two inputs | 0.38 | 0.96 |

**What it says.** Turning the volume down removed the warm-up drift that dominated the first record, and with it the
use of the ratio as a drift canceller; it did not make the level steadier over seconds, which stayed at 1.4 to 2 ppm
at 1 s, nor the phase, which got worse. The two records differ in more than the volume, though: the interface had been
on longer, or shorter, the lock-in stream had run 20 instead of 50 minutes, and the room is not recorded. The drift
of the first record was therefore the interface's warm-up at the first record's time, and the volume
setting (a level in the analog stage after the converter) cannot be named as its cause or as the cause of the larger
flicker. A test that separates them needs the same record repeated at one volume, from a cold start and after hours on,
and again at the other volume, each with the room's temperature noted.

## 54. The lock-in history behind Save CSV, kept on disk

A lock-in measurement is often left running for hours or days, a drift or an aging test, and its record is then
taken with Save CSV. Until now the gateway kept that record in memory for at most an hour (Section 8.2 of
interfaces.md). The user asked for a history of 10 hours by default and up to 1000 hours, and for a way to clear it:
a Clear CSV button next to Save CSV, guarded by a question. The user chose to keep the history in files on disk, and
chose that Clear CSV clears only this history, not the strip chart of the Lock-in page, with the hover texts saying
plainly that the two are separate buffers. This section explains why memory could not hold the history, then gives
the files, the rules of what is kept, the download, the page and the checks. The contract is in interfaces.md,
Section 8.2 (the lock-in history on disk, and the `lockin` message and state).

### 54.1 Why the history moved to disk

The memory history keeps every frame of the lock-in stream with all 16 channels (X and Y of eight demodulators) as
32-bit floats and the frame's 64-bit index, 72 bytes a frame. For a length $T$ at the output rate $f_{\mathrm{out}}$ it
takes

$$
B_{\mathrm{mem}} = 72\ \mathrm{B} \times T f_{\mathrm{out}} . \tag{222}
$$

At the default output rate $f_{\mathrm{out}} = 100$ Sa/s, 10 h ($T = 36\,000$ s) give
$B_{\mathrm{mem}} = 72 \times 36\,000 \times 100 = 2.59 \times 10^{8}$ B, 259 MB, and 1000 h
($T = 3.6 \times 10^{6}$ s) give $2.59 \times 10^{10}$ B, 26 GB. The memory history also stops at 4 000 000 frames
(`kLockinHistoryMaxFrames`), 11.1 h at 100 Sa/s, so a history of 1000 h could not be held in memory at all. The
files on disk keep only the demodulators that have values, $n_{\mathrm{d}}$ of them, 8 bytes a frame each, with a
48-byte header for each block of frames (Section 54.2):

$$
B_{\mathrm{disk}} = 8\ \mathrm{B} \times n_{\mathrm{d}}\, T f_{\mathrm{out}} + 48\ \mathrm{B} \times N_{\mathrm{b}} ,
\qquad N_{\mathrm{b}} \approx \frac{T}{10\ \mathrm{s}} , \tag{223}
$$

where $N_{\mathrm{b}}$ is the number of blocks, one for every 10 s of the stream while the batches are short. With one
demodulator, 10 h take $8 \times 1 \times 36\,000 \times 100 + 48 \times 3600 = 2.90 \times 10^{7}$ B, 29 MB, and
1000 h take $2.88 \times 10^{9} + 1.7 \times 10^{7} = 2.90 \times 10^{9}$ B, 2.9 GB; all eight demodulators for
1000 h take $2.30 \times 10^{10}$ B, 23 GB. The CSV that Save CSV writes from them is larger again, at
$\bar L$ bytes a row:

$$
B_{\mathrm{csv}} = \bar L \times T f_{\mathrm{out}} , \qquad \bar L = 35.9\ \mathrm{B} \ \text{for one demodulator} , \tag{224}
$$

where $\bar L$ was measured by formatting 200 000 rows of a lock-in output of about 1 mFS with noise exactly as the
gateway formats them (the time, then X and Y in the shortest digits that read back to each 32-bit value, Section
54.4; written in full, as the 64-bit number each value widens to, a row would take 53.5 B). A history of 10 h of one
demodulator is a CSV of $35.9 \times 3.6 \times 10^{6} = 1.29 \times 10^{8}$ B, 129 MB, and one of 1000 h is 12.9 GB.
Figure 152 shows the four sizes against $T$. The files
fit on any disk the data folder is on; the CSV of a very long history is large enough that downloading it takes
minutes.

![Figure 150](figures/framework_lkh_disk.png)

*Figure 150. The chosen design: the gateway's reader gathers the lock-in stream's frames into blocks, writes each
block to the newest segment file in the data folder, and deletes whole segments older than the length kept; Save CSV
streams the header and the rows from the files. The memory ring keeps the last ten minutes for snapshots and serves
Save CSV only when the files cannot be written.*

![Figure 151](figures/framework_lkh_memory.png)

*Figure 151. The rejected design: the memory ring stretched to the whole length. It needs every channel of every frame
in memory, Eq. (222), and Save CSV would build the whole file in memory before sending it.*

![Figure 152](figures/framework_lkh_storage.png)

*Figure 152. The size of a history of length $T$ at 100 Sa/s: the memory ring, Eq. (222); the files with eight and
with one demodulator, Eq. (223); and the CSV of one demodulator, Eq. (224), with its measured row length.*

### 54.2 The files and their blocks

Once the page has started saving (Section 56; off when the gateway starts), the gateway program writes the history
to segment files `seg-N.lkh` in a folder `lockin_history` of the data folder
(`gateway/src/lockin_disk.h` and `.cpp`). The frames arrive as the memory history takes them since the capture time
(interfaces.md, Section 16.2): at indices $k_0, k_0 + s, k_0 + 2s, \ldots$ of a time base of $r_{\mathrm{idx}}$
indices per second, where by capture index the step $s$ is the decimation $D$ and $r_{\mathrm{idx}}$ the capture rate,
and without capture time $s = 1$ and the index counts frames at the output rate. The time of a frame is its index over
$r_{\mathrm{idx}}$. Frames are gathered in memory into a block and written when the block spans 10 s of the time base
(or a tenth of the length kept, when that is shorter, at least 1 s), or holds 4 MB of values. A batch that the reader
takes is never split between blocks. A batch with another step or rate, a gap in the indices (frames that the reader
missed), or a demodulator with values that the block does not hold begins a new block. Each block is written as the
header of Table 106 and then, frame by frame, X and Y of each demodulator in its mask as 32-bit floats, NaN where a
demodulator had no value. A segment spans at most an hour of the time base, or a tenth of the length kept when that
is shorter, so that the history is trimmed by deleting whole files.

*Table 106. The header of a block, 48 bytes, little-endian.*

| Bytes | Field | Meaning |
|---|---|---|
| 0–3 | magic | "LKH1" |
| 4–7 | frames | the frames in the block |
| 8–15 | first | the index of the first frame |
| 16–23 | step | the indices between frames, $s$ |
| 24–31 | rate | the output rate, Sa/s |
| 32–39 | index rate | $r_{\mathrm{idx}}$, indices per second; 0 when the index counts frames at the output rate |
| 40–43 | mask | the demodulators with values in the block, bit $j$ for demodulator $j + 1$ |
| 44–47 | values per frame | 2 for each demodulator in the mask |

### 54.3 What is kept, and what starts it again

The history holds the frames within $T$ of the newest, both ends included, as the memory history's download takes
them: with $k_{\mathrm{last}}$ the newest frame's index, a frame at index $k$ is kept when

$$
k \ge k_{\mathrm{last}} - \operatorname{round}(T\, r_{\mathrm{idx}}) , \tag{225}
$$

with the output rate in place of $r_{\mathrm{idx}}$ when the index counts frames. At a steady output rate this is
$T f_{\mathrm{out}} + 1$ frames, which is the `history_frames` the state reports. As in the memory history, a change
of the output rate by capture index keeps the history, and the times of the frames before and after stay on one time
base. The history starts again, its files deleted, when the capture starts again (an index below the end of the frames
before, or another capture rate), when frames without capture time change rate, when the data folder changes, and at
Clear CSV. The files left in the folder by an earlier run of the gateway are deleted when the history is first used,
because their indices belong to a capture that is gone; the history therefore does not survive a restart of the
gateway. If a file cannot be created or written, for example on a full disk, the gateway stops writing, the state's
`history_error` says why, and Save CSV gives the last ten minutes from the memory ring. Writing resumes after Clear
CSV, a new capture or another data folder.

### 54.4 Save CSV from the files

Save CSV on the Lock-in page, and the History link of the lock-in on the Files page, both ask for
`/api/trace/lockin_stream.csv`. With the history on disk, the gateway writes the block being gathered, takes the list
of files and their lengths under its lock, and begins the response at once. It then reads the files twice without the
lock. The first pass finds the frames within the length kept, their first and last index, and for each demodulator its
first and last value, for a header that is the memory trace's (the time basis, the index rate, and for each
demodulator shown whether it is on, its settings when it is on, and `first_s` and `last_s`), with `history_s` and
`kept_in` in place of `kept_at_most`, and the calibration as files_traces adds it to the memory trace: its info, and
for each demodulator with a factor the columns `X1_V`, `Y1_V`, … of $(X + jY)\,h$ in V rms. The values are written in
the shortest digits that read back to each 32-bit value (0.1 rather than 0.10000000149011612), from the files as from
the memory trace, the user's choice; a history with calibrated columns is written in full digits, as calexport.cpp
marks such a trace 64-bit. The second pass writes the rows in pieces of about 1 MB, so that the gateway
holds no more than that of the CSV at a time. Files that are trimmed or cleared while a download reads them are
deleted when it ends. A snapshot takes the lock-in history from the memory ring, the last ten minutes, so that a
snapshot never grows to gigabytes. The Files page does not list the segment files: they are the gateway's binary
blocks, not a recording.

### 54.5 The Lock-in page

The field that sets the length is now "Kept by the gateway (h)", from 0.01 h to 1000 h, 10 h at the start; the
state carries the length in seconds. The line under it gives the room for frames, the frames kept so far and the
megabytes on disk, and a line of its own gives the gateway's reason when the history cannot be written. Next to Save
CSV, the button Clear CSV asks "Delete the gateway's history behind Save CSV (N frames)? This cannot be undone." and
adds that the strip chart is a separate buffer and keeps its points; only Yes sends `history_clear`. The hover texts
of Save CSV and Clear CSV both say that the gateway's history behind Save CSV and the strip chart's points in the page
are separate buffers, each keeping its own points, and that clearing one leaves the other.

### 54.6 What was checked

*Table 107. The checks of the history on disk. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Nothing written while the history is off | `lockin_disk_check` | No file, no frame, no view | As expected |
| Rows from the files, a demodulator without values | `lockin_disk_check` | The rows, empty cells, the bytes of Table 106 and Eq. (223), the first pass's indices | All equal |
| A new demodulator with values | `lockin_disk_check` | A block of its own | Bytes $48 + 80 \times 16 + 48 + 20 \times 16$ |
| Clear while a download reads | `lockin_disk_check` | The file deleted at the end of the download | As expected |
| 10 s kept at 100 Sa/s | `lockin_disk_check` | Eq. (225): 1001 frames, the oldest at index 1999; whole segments deleted | 1001 frames, 7 files, as worked out in the check |
| The output rate rising and falling by capture index | `lockin_disk_check` | The history kept across both changes, the times on one base | 310 frames, rows at 2.0 s and 2.5 s |
| What starts it again | `lockin_disk_check` | Index going back, another index rate, another rate by the frame's index, another folder, an earlier run's files | Each as expected; a file that is not a segment stays |
| A folder that cannot be written | `lockin_disk_check` | An error said, no view | As expected |
| Rows from disk against the memory trace's, through calexport_annotate and trace_csv | `lockin_disk_check` | Equal without a calibration (shortest 32-bit digits) and with demodulator 1's factor (full digits and X1_V, Y1_V) | 100 rows equal in both |
| The length at the start | `files_check` | The state's `history_s` before any page set it | 36 000 s, 10 h |
| Save CSV from disk over HTTP | `files_check` | The response, its file name and header, 200 rows, then Clear CSV and nothing left | As expected |
| Save CSV from disk after the rate fell from 100 to 10 Sa/s | `files_check` | The rows equal the memory trace's for the same frames; the state's frames and bytes | 560 rows equal; bytes $48 + 2000 \times 8 + 48 + 50 \times 16$ |
| The Lock-in page | `lockin_units_check` | Hours shown and sent, the clamp at 1000 h, the megabytes, the error line, the question, No sending nothing, Yes sending `history_clear`, the hover texts | As expected |
| Every other gateway and page check | all | Nothing else changed | All passed |

Not checked: the history written by the running gateway from a live engine, and the time a download of a very long
history takes.

### 54.7 Choices made, which the user may change

*Table 108. The choices made in building the history on disk.*

| Choice | Made | Other cases |
|---|---|---|
| A block's span | 10 s, or a tenth of the length kept | Shorter loses less at a crash and costs more headers |
| A segment's span | 1 h, or a tenth of the length kept | Shorter trims more finely, with more files |
| The memory ring | 10 minutes, for snapshots and the fallback | Snapshots from the files too, as large as the history |
| The ends of the length | Both included, as the memory trace's download | The older end left out, exactly $T f_{\mathrm{out}}$ frames |
| A restart of the gateway | The earlier run's files deleted | Kept and offered while the capture index continues |
| The values in the CSV | The shortest digits that read back to each 32-bit value (the user's choice): rows of 35.9 B for one demodulator, a third shorter; full digits with calibrated columns | The 64-bit decimal of each value, 53.5 B a row |
| Clear CSV | The history behind Save CSV only (the user's choice) | The strip chart too |

## 55. The Meters trend's log, kept by the gateway on disk

The Meters page's trend plot draws chosen readings against time, and its Save CSV used to write the values the
browser tab held: the last hour, lost when the tab was reloaded or closed, and built as one file in the tab. Once the
lock-in history moved to disk (Section 54), the user asked for the same lesson here. Of the designs offered, the user
chose: the gateway logs only the trend's traces as the pages name them; the meter bank keeps following the pages, so
that the log has values only while a Meters page is open; the log keeps 10 hours by default and up to 1000 hours; and
the buttons work as on the Lock-in page, Save CSV taking the gateway's log, a Clear CSV button next to it clearing only
the log after a question, the trend's own Clear clearing only the plot, and the hover texts saying that the two are
separate buffers. This section explains why the values left the tab, then gives what is logged, the files, the
download, the page, the checks and the choices. The contract is in interfaces.md, Section 19.5.

### 55.1 Why the trend's values left the browser tab

The page keeps each trace in two arrays of 64-bit numbers, the times and the values, 16 bytes a value, which double
their room as they grow. A trace of a meters reading takes a value each meters interval $\Delta t$, 100 ms by default,
so $n_{\mathrm{tr}}$ traces kept for a length $T$ hold $n_{\mathrm{tr}}\, T/\Delta t$ values. For two traces over 1000 h
($T = 3.6 \times 10^{6}$ s) that is $2 \times 3.6 \times 10^{6} / 0.1 = 7.2 \times 10^{7}$ values, 1.15 GB in the tab,
and the CSV built from them would be a string of several gigabytes: a browser tab cannot hold that, and a reload loses
it. The gateway writes each value as a record of 24 bytes (Section 55.3), so the files take

$$
B_{\mathrm{files}} = 24\ \mathrm{B} \times n_{\mathrm{tr}}\, \frac{T}{\Delta t} , \tag{231}
$$

where $n_{\mathrm{tr}}$ is the number of traces logged and $\Delta t$ the interval between values. For two traces at
$\Delta t = 0.1$ s, 10 h ($T = 36\,000$ s) take $24 \times 2 \times 36\,000 / 0.1 = 1.73 \times 10^{7}$ B, 17 MB, and
1000 h take $1.73 \times 10^{9}$ B, 1.7 GB. The CSV that Save CSV streams from them writes a row per value:

$$
B_{\mathrm{csv}} = \bar L \times n_{\mathrm{tr}}\, \frac{T}{\Delta t} , \qquad \bar L = 98.6\ \mathrm{B} , \tag{232}
$$

where $\bar L$ was measured by formatting 100 000 rows as the gateway writes them, for the RMS level and the A-weighted
Fast level of channel 1 (the time in UTC with milliseconds, the seconds from the first value, the trace's title in
quotes, 58 characters for the sound level, the value as JavaScript writes a 64-bit number, and the unit). Two traces
make a CSV of $98.6 \times 7.2 \times 10^{5} = 7.1 \times 10^{7}$ B, 71 MB, for 10 h, and 7.1 GB for 1000 h. Figure 156
shows both against $T$, with the hour the page kept before shaded.

![Figure 154](figures/framework_mlog_disk.png)

*Figure 154. The chosen design: the Meters pages name their trend traces; the gateway takes each trace's value from the
meters and readout messages it sends to the pages, by the page's own rules, gathers the records and writes them to
segment files in the data folder, deleting whole segments older than the length kept; Save CSV streams them, converted
as the page shows the values. The trend plot keeps its own hour in the tab.*

![Figure 155](figures/framework_mlog_page.png)

*Figure 155. The rejected design, as the page worked before: every value of the length held in arrays in the browser
tab, lost on a reload or a close, and the CSV built whole in the tab.*

![Figure 156](figures/framework_mlog_storage.png)

*Figure 156. The size of a log of length $T$ for two traces at the default interval of 100 ms: the files, Eq. (231),
and the CSV, Eq. (232), with its measured row length. The shaded hour is what the page kept before.*

### 55.2 What the gateway logs

Each Meters page sends its trend's traces when it connects and whenever they change, each with a key, the reading, the
channel, the unit, a sound level's weighting and time, and the title its CSV gives the trace. The gateway logs the union
of the traces of the pages open, a trace that two pages show once, and a page that closes takes its traces out of the
union; the values already logged stay until the length passes them or Clear CSV deletes them. Each meters interval and
each readout that the gateway builds for the pages gives every trace it feeds one value, taken from the same message
the page reads, by the page's rules: a reading of the meters slot or a sound level from a meters message, a
measurement of the spectrum or the waveform from a readout; an rms in dBFS as $20\log_{10}(\sqrt 2\, x)$, a peak as
$20\log_{10} x$, the crest factor in dB as $20\log_{10} x$, and no value (an empty cell) where the message has none. A
value is stamped with the gateway's clock when it builds the message, where the page stamped it with the browser's
clock when it arrived; the two differ by the time the message takes to reach the page. As before, the meter bank runs
only while a page shows the meters (interfaces.md, Section 19.3), and the readout is built only while a page asks for
it, so the log has values only while a Meters page is open.

### 55.3 The files

Once the page has started saving (Section 56; off when the gateway starts), the gateway writes the log to segment
files `seg-N.mlg` in a folder `meters_log` of the data folder
(`gateway/src/meters_log.h` and `.cpp`), as records of Table 111. Records are gathered in memory and written when they
span 10 s, or a tenth of the length kept when that is shorter, or reach 4 MB. A segment spans at most an hour, or a
tenth of the length kept, so that the log is trimmed by deleting whole files. The log holds the records within $T$ of
the newest, both ends included. The state's count of the values kept counts the oldest segment, part of which may be
older than $T$, in proportion to its span, so it can be off by a few values; the CSV itself takes exactly the records
within $T$. A new data folder and Clear CSV start the log again; the files left by an earlier run of the gateway are
deleted when the log is first used, so the log does not survive a restart of the gateway. If a file cannot be created
or written, the gateway stops writing, the state's `error` says why, and Save CSV writes the hour the page holds.

*Table 111. A record of the meters log, 24 bytes, little-endian.*

| Bytes | Field | Meaning |
|---|---|---|
| 0–7 | time | seconds since 1970, UTC, as a 64-bit float |
| 8–15 | value | the value in full-scale terms (dBFS, FS, ratio, dB, Hz, %), a 64-bit float; NaN for none |
| 16–19 | trace | the trace's number in the gateway's table of traces |
| 20–23 | padding | zero |

### 55.4 Save CSV from the log

The trend's Save CSV asks for `/api/trace/meters_log.csv`, which the gateway streams from the files in the columns the
page wrote before: `time_utc` (ISO 8601 with milliseconds), `seconds` from the first value with three decimals, the
trace's title in quotes, `value` and `unit`, the value written as JavaScript writes a number. Under physical units the
page adds, for each trace, the conversion it shows (a level plus the channel's offset, a value times its factor, or a
peak kept in dBFS shown as $10^{v/20}$ times the factor, with the unit shown) and the calibration in force, and the
gateway then writes the converted value and unit and three more columns, `value_fs`, `unit_fs` and `calibration`,
as the page's own file had them. The Files page's link to the log has no conversions, so its values stay in full-scale
terms. A trace that left the union keeps its rows, in full-scale terms if the page no longer names its conversion. A
gateway without the log, or one that cannot write it, leaves Save CSV to the hour the page holds, and the box says so.

### 55.5 The Meters page

Under the trend's tools a folding box, "Log for Save CSV", sets the length as "Kept by the gateway (h)", from 0.01 h to
1000 h, 10 h at the start, and gives the values kept, the traces logged now and the megabytes on disk, with a line of
its own for the gateway's reason when it cannot write. Next to Save CSV, Clear CSV asks "Delete the gateway's log behind
the trend's Save CSV (N values)? This cannot be undone." and adds that the trend plot is a separate buffer and keeps
its values; only Yes sends `log_clear`. The trend's Clear asks whether to clear the values of the trend plot and adds
that the gateway's log behind the trend's Save CSV is a separate buffer. The hover texts of Save CSV, Clear and Clear
CSV all say that the trend plot and the gateway's log are separate buffers, each keeping its own values.

### 55.6 What was checked

*Table 112. The checks of the meters log. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Numbers as JavaScript writes them | `meters_log_check` | String(x) for 12 values, from 0 and $-0$ to $10^{21}$ and $10^{-7}$ | All equal |
| A trace's value from its message | `meters_log_check` | RMS and peak in dBFS, crest in dB, the levels, a channel the message lacks, no level, a readout's measurements, which source feeds which reading | All as the page's rules give |
| The pages' traces | `meters_log_check` | Their union, a shared trace once, a closed page's traces leaving | As expected |
| The CSV | `meters_log_check` | Header and rows in full-scale terms; converted for dBV and dB SPL with the full-scale columns; a peak shown as a value | All equal to the page's format |
| Clear, the length, folders, errors | `meters_log_check` | Clear deferred while a download reads; 10 s kept of 30 s; another folder and an earlier run's files; a folder that cannot be written | As expected |
| The whole path in the gateway | `files_check` | The page's messages, the state's record (10 h at the start), the CSV over HTTP in full scale and converted, a closed page, Clear CSV, `log_s` | As expected |
| The Meters page | `meters_page_check` | The traces sent on connecting and on a change, the box with and without the log, Save CSV from the log, nothing kept, the error and the page's own hour, Clear CSV's question, No and Yes, the hours' clamp, the hover texts, the conversions under dBV | All 22 as expected |
| Every other gateway and page check | all | Nothing else changed | All passed, except two that need the engine's shared directory free while another engine held it |

Not checked: the log written by the running gateway from a live engine.

### 55.7 Choices made, which the user may change

*Table 113. The choices made in building the meters log.*

| Choice | Made | Other cases |
|---|---|---|
| What is logged | The trend's traces as the pages name them (the user's choice) | Every reading of the meter bank, independent of the pages |
| While no Meters page is open | No values: the bank follows the pages (the user's choice) | The bank kept running while logging |
| The time of a value | The gateway's clock when it builds the message | The engine's capture index of the interval |
| How often records are written | Every 10 s, or a tenth of the length | Shorter loses less at a crash |
| A restart of the gateway | The earlier run's files deleted | Kept, with the table of traces saved beside them |
| The count of values kept | The oldest segment counted by its span | Counted exactly, with a table of each segment's records |

## 56. Saving to disk as the user's choice: Start saving and Stop saving

Sections 54 and 55 made the gateway write the lock-in history and the Meters trend's log to disk as soon as it had
them. A disk filling with hundreds of megabytes that nobody asked for is a cost the user should choose, so the user
asked that both be opt-in, off by default, with Start saving and Stop saving on the pages. Of the behaviours offered,
the user chose: Stop saving keeps what was recorded for Save CSV; Start saving again continues the same recording, with
a gap in its times; and while nothing is recorded, Save CSV gives the recent buffer as before. This section gives the
states, what the buttons send, and the checks. The contract is in interfaces.md, Sections 8.2 and 19.5.

### 56.1 The states and what Save CSV gives in each

Saving is off when the gateway starts, and nothing is written to the data folder until a page's Start saving
(Figure 157). While saving, every frame of the lock-in stream, or every value of the trend's traces, goes to disk as
Sections 54 and 55 describe. Stop saving writes what was gathered in memory and keeps the files; Save CSV then gives
that recording, and the length kept is still counted back from its newest frame, so nothing ages out while saving is
stopped. Start saving again appends to the same files, and the CSV shows the time the stream ran unsaved as a gap,
unless the rules of Sections 54.3 and 55.3 start the history again in the meantime (a new capture, another data
folder). Clear CSV deletes the recording whatever the state, and leaves saving on or off as it was. While nothing is
recorded, Save CSV gives the recent buffer: the lock-in's last 10 minutes from the gateway's memory, and the Meters
trend's last hour from the page. Saving is a setting of the gateway, the same for every page; it is not kept when the
gateway stops.

![Figure 157](figures/framework_rec_states.png)

*Figure 157. Saving to disk as the user's choice: off when the gateway starts; Start saving writes to the data folder;
Stop saving keeps the recording for Save CSV; Start saving again continues it, with a gap; Clear CSV deletes it.*

### 56.2 The buttons

On the Lock-in page the strip chart's head holds Start saving, Save CSV and Clear CSV; on the Meters page the trend's
tools hold Start saving, Save CSV and Clear CSV. The button reads Start saving or Stop saving as the gateway's state
says, keeps one width so that its label's change moves nothing, and is disabled where the gateway keeps nothing on
disk. It sends `{type: "lockin", history_record}` or `{type: "meters", log_record}`, true or false. The summary of the
box below says whether the gateway is saving, and while nothing is recorded its line says what Save CSV gives. The
hover text says that saving is off when the gateway starts, that Stop saving keeps what was written, and that Start
saving again continues it with a gap.

### 56.3 What was checked

*Table 114. The checks of saving as the user's choice. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Off at the start | `lockin_disk_check`, `meters_log_check`, `files_check` | Nothing written before Start saving; the state's `history_recording` and the log's `recording` false | As expected |
| Stop keeps, Start continues | `lockin_disk_check`, `meters_log_check` | Stop saving writes what was gathered and keeps it; frames or values meanwhile not written; Start saving appends, the gap in the rows | As expected |
| The message | `files_check` | `log_record` true starts the Meters log | As expected |
| The Lock-in page | `lockin_units_check` | The button disabled without the state, its labels, the summary, the line while nothing is recorded, what each click sends, the hover text | As expected |
| The Meters page | `meters_page_check` | The same, and Save CSV writing the page's hour while nothing is recorded | As expected |
| Every other gateway and page check | all | Nothing else changed | All passed |

Not checked: the buttons with the running gateway and a live engine.

## 57. The stepped sine with any number of points, and the other limits a user can hit

The user found that the FRA page's stepped sine stopped at 127 points, said that the number should have no limit, and
asked for an overview of other limits of that kind so that they could be removed. The overview is in
`limits_review.md`: about 150 limits, each with its value, where the code sets it and what forces it, grouped as
arbitrary (nothing needs the value), held by a fixed buffer (an array, a results slot or a field of the command record
that could grow), and genuine (Nyquist, full scale, file-format fields, memory guards). This section removes the first
one; the user decides which of the others go.

**Why 127.** Nothing in the measurement needed it. The engine kept the run's table in fixed arrays of 128 columns and
copied the whole table, after every point, into the FRA's results slot, which was sized once for 128 columns
(`kFraMaxPoints`); one column was kept for the 1 kHz point added inside the range, so the pages offered 127. Under
that, the generator's step schedule held at most 1024 steps in fixed arrays (`kMaxSteps`). A larger slot would only
have moved the limit, and copying the whole table after each point grows as the square of the points.

**The design taken.** The run's table lives in the engine in growing vectors, one column of eleven values per point,
limited only by memory, and each result carries a window of it:

1. After each point the worker publishes the newest `kFraWindowColumns` = 128 columns, with `first_column`, the
   window's first column, and `columns`, the table's columns so far, in `FraResultInfo` (results layout version 6).
2. A column never changes once published: $H_1$ travels un-normalized, and `norm_db` and `norm_deg` carry the
   measured value at 1 kHz, which the reader subtracts when `normalized` is 1. Before, the whole table was divided
   again whenever the 1 kHz point arrived.
3. The gateway appends each window's columns to its own table of the run. A window that starts beyond the columns it
   holds leaves a gap: it gave up reading for a while, or it started after the run had begun. It then asks for the
   first column it lacks with the status command it already sends every 0.25 s (code 72, `iargs[0]` = 1 + that
   column), and asks again at its next tick until it holds them all.
4. During the run the worker's next window starts at the column asked for; the request is served once and stays until
   then, so that two gateways on one engine do not clear each other's request. After the run the command thread
   publishes the window at once: complete for a complete run, partial for a cancelled or failed one.
5. The step schedule is allocated with the source, at the run's length, in one block that is freed with it; the run
   keeps its own copies of the frequencies and phase steps, since the source may be freed while the run still reads.

The window of 128 columns spans at least 11 s of measuring, since the shortest step (10 ms settle, 50 ms dwell, ramps
and gap) lasts about 90 ms and the gateway reads every 0.25 s; a gateway falls behind only when it attaches late or
stalls. The gateway sends a large table's partial results less often, at most about 4000 columns a second, since each
message carries the whole table; the complete result always goes out. The only refusals left are "Points: at least 2.",
"Too many points for the range." (the frequencies must stay distinct as float32, and the step count fits 32 bits) and
"No memory for that many points.". The Impedance page's points (its gateway clamp and its field) lose the cap too.

**Checks.** `gateway/checks/fra_check.cpp` (123 checks) feeds the gateway three windows: the first held, one beyond the
columns held left out and asked for (`iargs[0]` = 4), then the missing columns with the complete result, normalized:
all 7 columns, $H_1$ less the 1 kHz value and the phase wrapped (170° + 20° = 190° read as −170°), nothing asked for
once complete. The Impedance service's reference data now keeps the 500 points its settings message asks for.
`dsp_checks.cpp` refuses one point ("Points: at least 2.") and $2^{32} - 1$ points ("Too many points for the range.").
All 29 gateway check programs, the engine's diagnostic checks and the FRA, Impedance and page-logic page checks pass.

**Live.** `frontend/checks/fra_points_live_check.py` measures 300 points from 200 Hz to 10 kHz on the Windows test
computer, normalized at 1 kHz, with gateway A from the start, gateway B started while the run measured (after A held
more than 140 columns) and gateway C started after the run. A received 127 partial results, which grew past 128
columns and never shrank, and a complete table of 301 columns (the 300 points and the 1 kHz point added between them)
with the frequencies rising from 200 Hz to 10 kHz and the 1 kHz column at $3.6 \times 10^{-7}$ dB and
$-3.3 \times 10^{-6}$°. B, which first saw only the newest window, and C both ended with tables identical to A's
(largest difference 0). All checks passed.

**The limits the user picked.** From the overview the user chose to remove the FRA's and the Impedance page's step
timing, frequency and level ranges and sweep and sequence lengths; the main page's setting caps; the generator's; the
Sweeps page's; and, of the fixed buffers, to enlarge the scope's span ten times (to 10 s), its points sixteen times
(to 131072) and the spectrum's FFT two times (to 524288), the other buffers staying. Table 117 lists what changed and
the bound each keeps. Two of the old caps turned out to guard something real, and the guard was kept where the cost
arises rather than in the setting: the cycle-mode table now keeps any number of harmonics, and each frame still sums
at most 2047 of them (the 4096-sample table of before allowed as many; one complex multiply per harmonic and frame in
the render thread); the histogram's time may be any length, kept in at most 100 blocks of
$\max(0.1\ \mathrm{s}, T/100)$, so that an hour costs 100 blocks instead of 36000, with blocks over 512 MB refused. Where an old cap was the
only check against a frame count overflowing 64 bits, a bound of $10^9$ s stays.

*Table 117. The limits the user picked, removed: the old range, the bound kept and why. Scripts:
`scripts_archive/limits/`.*

| Where | Setting | Was | Now | Bound kept |
|---|---|---|---|---|
| FRA, Impedance | Stepped-sine settle | 10 to 2000 ms | 5 ms or more | the 5 ms ramp a step's settle holds |
| FRA, Impedance | Minimum dwell | 50 to 2000 ms | above 0 | the input ring (16 periods of the start frequency included) |
| FRA | Start frequency | 10 Hz or more | above 0 Hz | Nyquist for the stop |
| FRA | Stop above start | 10 Hz above (sweeps, external) | above | — |
| FRA, Impedance | Stimulus | −75 dBFS or more | any finite level | the level limit, full scale |
| FRA | Sweep length | 0.25 to 8 s | above 0 | the input ring |
| FRA | Decay tail | 0.05 to 5 s | above 0 | the impulse result (524288 frames), the ring |
| FRA | Sequence order | 10 to 17 | 4 to 20 | the noise table's 16 samples, the MLS taps; the period inside the impulse result |
| FRA | Trigger timeout | 0.25 to 60 s | above 0 | — |
| FRA | Swept record | $2^{20}$ frames | any | the input ring |
| Impedance | Frequencies | 1 Hz to 1 MHz | above 0 | Nyquist (the engine's) |
| Main page | Scope holdoff | 0 to 1 s | 0 or more | — |
| Main page | Measurement harmonics | 1 to 50 | 1 or more | the band's top and Nyquist |
| Main page | Spectrum overlap | 0 to 0.875 | 0 to below 1 | the hop at least one frame |
| Main page | Average count / time | 1 to $10^7$ / 1 ms to 86400 s | up to $2^{32} - 1$ / above 0 | the engine's 32-bit count |
| Main page | Scope average count | 0 to $10^6$ | up to $2^{32} - 1$ | the engine's 32-bit count |
| Main page | Spectrogram FFT | 256 to 16384 | 16 to $2^{24}$ | a row's bytes times the rows a second stay the same at any length |
| Meters page | Histogram bins / time | 64 to 4096, powers of two / 0, 1 or 10 s | any / any | blocks within 512 MB |
| All pages | Display rate | 0 to 120 frames a second | 0 or more | — |
| Main page | Scope span | 1 s | 10 s | the input ring less 0.1 s (`live_max_trace_frames`) |
| Main page | Scope points | 8192 a channel | 131072 | the scope slot |
| Main page | Spectrum FFT | 262144 | 524288 | the spectrum slot (`kMaxNfft`) |
| Generator | File playback gain | +20 dB | any finite gain | the output's level limit |
| Generator | Pass-through gain | −60 dB floor | none | its gain limit |
| Generator | Pass-through gain limit / margin | −60 to 40 dB / 0 to 50 ms | any finite / up to half the ring | the input ring, as the latency |
| Generator | Native table | 262144 samples | 32-bit length | memory |
| Generator | Cycle table | 3 to 4096 samples | 3 or more | at most 2047 harmonics a frame |
| Generator | Noise and multitone period offered | 4096 to 262144 | 16 to 4194304 | a power of two from 16 (the engine) |
| Generator | Duty | 1 to 99 % | 0 to 100 % (the engine takes the open interval) | — |
| Sweeps page | Steps | 2000 | $10^7$ | a memory guard |
| Sweeps page | Settle / dwell | 10 ms to 10 s / 20 ms to 5 s | 0 s or more / above 0 | the input ring for the dwell, refused when the run opens it |
| Sweeps page | Levels | −140 to 0 dBFS | at or below 0 dBFS | full scale |
| Sweeps page | Field ranges | level step, points per decade, THD+N target and stops | open | — |

The checks that tested the old refusals now test values the new rules still refuse (a case the rules accept would start
a run inside `dsp_checks`), and the reference data of the Impedance service, the main page and the Sweeps page keeps
the values that used to be cut (a settle of 1 ms becomes 5 ms, a dwell of $10^9$ ms stays, an overlap of 0.9, a time of
$10^9$ s, 70 harmonics, 27000000 averages, 524288 points, 10000 scope points for 5000 pixels). The checks added cover
the histogram's blocks (50 of 0.1 s for 5 s; 100 of 36 s for an hour), a cycle table of 5000 samples (2499 harmonics
kept) and the memory guards. All 29 gateway check programs, the engine's diagnostic checks and all 23 page checks pass.
Kept as they were: the periods averaged (1 to 65535, 16 bits of the start command), the names, files and histories,
the other fixed buffers (tones, sources, filters, harmonics, lock-in, meters above 16 channels, the command record's
fields) and the page-only histories but the Impedance strip.

**The Impedance spot's readings behind Save spot CSV.** The Impedance page kept its spot readings of the last hour
for its strip chart and its Save spot CSV. The user chose to take the CSV from the lock-in's recording instead, driven
by the lock-in's own Start saving / Stop saving, and to leave the strip chart drawing from the page's readings over its
span (up to an hour). The spot mode reads demodulator 7, set to the ratio of U2 to U1 (`ratio_to`), and the engine
forms that ratio before it writes the lock-in stream (`engine/src/lockin.cpp`), so the recording already holds, frame
by frame, the value the live reading corrects. The gateway's route `/impedance/spot.csv` takes a view of the
recording and copies the correction's inputs under its lock (the steps in use, the mode, $R$, the standard, the input
type, the interpolation and the spot frequency), then reads demodulator 7's frames without the lock
(`lkd_each_frame`), corrects them 8192 at a time with `imp_correct` and writes $Z$ and Eq. (27)'s quantities as it
reads, so that a recording of any length goes out without holding the gateway. Two things the recording does not keep
follow from that: each row uses the spot frequency and the calibration set at the download, and the rows have no
settled, overload, mean or flags columns. A HEAD request answers whether the recording holds frames of demodulator 7;
when it holds none, the page saves its own readings of the last hour, as before. The Spot panel's new button drives
the lock-in's recording (message `lockin`, `history_record`) and follows the state's `lockin.history_recording`.
`gateway/checks/files_check.cpp` checks the route: 404 without frames of demodulator 7 (HEAD and GET); with 50 frames
at 100 Sa/s, ten of them without a value, a header and 40 rows, the time as the index over the rate (20 s, and 20.3 s
after the gap), the frequency 1000 Hz, and $Z = 92.425 + 38.580\,j\ \Omega$ for the ratio $0.5 + 0.1\,j$, as
`imp_correct` gives it with the defaults (series, $R = 100\ \Omega$, line input, no steps; Eq. 1 alone gives
$92.3 + 38.5\,j\ \Omega$, the input's loading the rest). `frontend/checks/impedance_page_check.js` checks the button.

## 58. Auto phase from the newest 10 time constants of settled outputs

Auto phase sets a demodulator's phase offset so that its phase reads 0, after which $X$ carries the whole component
and $Y$ only noise. A phase taken from a noisy estimate leaves a fixed error in every later $X$ and $Y$, so the estimate
should be averaged. The user found that Auto phase seemed to take the immediate value and asked that it take the phase
averaged over several time constants instead.

**What it did.** Command 52 took the mean of $X + iY$ over the outputs in the statistics window, which is the strip
chart's time span (30 s at first; interfaces.md, Section 16.5), and turned the offset by its argument. That window's
history starts again at a Set of the demodulator, at Restart, at Clear and when the output rate changes, and nothing
asked for a least length. Pressed a moment after a Set, Auto phase therefore averaged a fraction of a time constant
while the output still rose from the filter's start, which is the immediate value. The window also follows the strip
chart and not the filter, so a span shorter than a few time constants gave much the same.

**The user's choices.** The average covers 10 time constants $\tau$ of outputs taken after the filter has settled (10
lengths of a synchronous mean). When fewer are in hand, Auto phase waits for them and applies on its own; meanwhile the
demodulator's reply line says the time left, and a Set, Off or Restart of the demodulator cancels the wait. Only the
newest $10\tau$ are averaged, also when the statistics window holds more, so that the phase follows a device whose
phase drifts.

**How much 10 time constants gain.** A demodulator's output is its input's component near the reference, filtered by
$n$ first-order sections of time constant $\tau$, whose power response is
$\lvert H_n(f) \rvert^2 = [1 + (2\pi f \tau)^2]^{-n}$. Noise of flat one-sided density $S$ near 0 Hz gives the
immediate output's $Y$ a variance $S B_n$, where $B_n = \int_0^\infty \lvert H_n(f) \rvert^2\, df$ is the equivalent
noise bandwidth. The mean over a time $T$ multiplies the response by $\mathrm{sinc}(fT) = \sin(\pi f T) / (\pi f T)$.
For a component of amplitude $R$ well above the noise the phase error is $\sigma_\theta \approx \sigma_Y / R$, so the
ratio of the mean's phase error to the immediate output's is

$$
\rho_n(T) = \frac{\sigma_{\theta,T}}{\sigma_{\theta,0}}
= \left[ \frac{\int_0^\infty \lvert H_n(f) \rvert^2\, \mathrm{sinc}^2(fT)\, df}{\int_0^\infty \lvert H_n(f) \rvert^2\, df}
\right]^{1/2} . \tag{233}
$$

For $T$ long against the filter's memory, the sinc lets through only frequencies near 0, where $\lvert H_n \rvert = 1$,
and $\int_0^\infty \mathrm{sinc}^2(fT)\, df = 1/(2T)$, so that

$$
\rho_n(T) \to \frac{1}{\sqrt{2 T B_n}} , \qquad
B_n = \frac{\Gamma(n - \tfrac{1}{2})}{4 \sqrt{\pi}\, \Gamma(n)\, \tau} . \tag{234}
$$

For $n$ = 1 to 4 sections, Eq. (234) gives $B_n = 1/(4\tau)$, $1/(8\tau)$, $3/(32\tau)$ and $5/(64\tau)$. With one
section and $T = 10\tau$ the limit is $1/\sqrt{2 \times 10\tau \times 1/(4\tau)} = 1/\sqrt{5} = 0.447$, and the full
integral of Eq. (233), evaluated numerically, gives 0.424. With the default four sections the limit is
$1/\sqrt{2 \times 10 \times 5/64} = 0.800$ and the integral gives 0.707: four sections already average over about
$1/(2 B_4) = 6.4\tau$, so 10 time constants gain less than they do after one section. For a synchronous mean of length
$L$, $B = 1/(2L)$, and 10 lengths give 0.311. Table 115 gives Eq. (233) for averages of 5 to 50 time constants.

**Table 115.** The phase error of Auto phase's mean over $T$ relative to the immediate output's, $\rho_n(T)$ of
Eq. (233), evaluated numerically (`scripts_archive/engine_edits/autophase_gain_numbers.py`); for the synchronous mean,
$T$ in its lengths.

| Filter | $T = 5\tau$ | $10\tau$ (the user's choice) | $20\tau$ | $50\tau$ |
|---|---|---|---|---|
| 1 section | 0.57 | 0.42 | 0.31 | 0.20 |
| 2 sections | 0.75 | 0.58 | 0.43 | 0.28 |
| 3 sections | 0.83 | 0.66 | 0.49 | 0.32 |
| 4 sections (the default) | 0.87 | 0.71 | 0.53 | 0.35 |
| Synchronous mean | 0.43 | 0.31 | 0.22 | 0.14 |

**The engine's sums.** Each demodulator keeps sums of $X$ and $Y$ of its settled outputs for Auto phase alone, apart
from the statistics window, so that neither the window's length nor its Clear limits them. An output counts as settled
as the settled flag does (the chain's settling to 99 % since the filter started, and $K + 1$ blocks of the means since
the last change of $D$), and for a ratio the divisor's output must be settled too. Each output enters weighted by the
$D$ frames it stands for, so that a change of the output rate leaves the sums a mean over time. The sums are kept in 40
blocks of $10\tau / 40 = \tau/4$ and one that fills, in a ring that drops the oldest; Auto phase adds the newest blocks
until they cover $10\tau$, which takes $10\tau$ to $10.25\tau$, and turns the offset by the argument of the sum. The
turn rotates everything that holds the output (the filter's states, the synchronous mean's buffer, the means before
each output, the latest output, the statistics window's history and these sums), so that the output goes on in the new
phase without settling again. A Set, Off or Restart of the demodulator, a restart of every filter and a change of the
means empty the sums and cancel a wait. A retune empties them, since they hold the old frequency's outputs, and a wait
goes on.

**Applied at once, or at the end of a packet.** With $10\tau$ of settled outputs in hand, command 52 applies Auto phase
at once. Otherwise the engine marks it waiting and `lockin_feed` applies it at the end of the packet whose outputs
complete the sums. The end of the packet matters: `lockin_feed` takes the oscillator's and the generator's phase once
per packet as it starts, so a new offset within a packet would leave the rest of that packet demodulated at the old
phase while the filter's states had already turned. The first build applied it at once within the packet, and
`dsp_checks` measured a kick of $4.2 \times 10^{-4}$ FS on an output of 0.14 FS, still there 0.2 s ($4\tau$) later;
applied at the packet's end, the error is $1.7 \times 10^{-7}$ FS, the size the 10 time constants' own error leaves.
While it waits, the time still needed is

$$
t_{\mathrm{left}} = \frac{\max\!\left(0,\ N_s - (n - n_0)\right) + \max\!\left(0,\ N_{10} - N_{\mathrm{have}}\right)}{f_s} ,
\tag{235}
$$

with $N_s$ the chain's settling time in frames (the divisor's too for a ratio, whichever is longer), $n$ the next
capture index, $n_0$ the capture index at which the filter started, $N_{10} = 10 \tau f_s$ the frames to average and
$N_{\mathrm{have}}$ the frames the sums cover. Command 52 with `iargs[0]` = 1 reads the state, the offset and
$t_{\mathrm{left}}$ without changing anything.

**The gateway and the page.** When the engine's reply says it waits, the gateway follows it: every half second, on a
thread of its own, it reads Auto phase's state; it says the time left in the demodulator's reply line when the whole
seconds change; and when Auto phase applies it stores the new offset, which the Lock-in page's phase field takes up, and
says "phase offset set". These replies go to the page that asked. A Set, Off or Restart of the demodulator drops the
wait in the gateway as in the engine, and so does the end of the engine's results. The Auto phase button's tooltip and
the strip chart's information bubble say the new rule.

**Checks.** `check_autophase` in `dsp_checks.cpp` uses a fixed oscillator at 1 kHz, four sections of 50 ms and 100
outputs a second, at which the chain settles in 0.512 s. Asked 0.25 s after the Set, Auto phase waits and needs
$0.512 - 0.25 + 0.5 = 0.762$ s by Eq. (235). Fed until 50 ms short, it still waits with 0.05 s left; 100 ms later it
has applied on its own, at the tone's phase of 0.4 rad within $1.2 \times 10^{-6}$ rad. That residue is the start-up
transient of the $2f$ term, which the first section passes at about $1/(4\pi f \tau) = 1/628$ of its size and which has
not quite died when the filter counts as settled. With the tone's phase stepped from 0.4 to −1.1 rad 1.5 s before the
request, Auto phase gives −1.09999952 rad, the phase after the step, while the 3 s statistics window's mean phase, the
rule before, reads −0.2176 rad. With a statistics window of 0.1 s, a fifth of $10\tau$, it still applies at once. A
Restart, a restart of every filter and a Set each cancel a wait. A retune keeps it waiting, with the settling from the
retune and $10\tau$ to go. The generator check's Auto phase now applies at once from its 3 s of tone. In
`gateway/checks/lockin_check.cpp`, `check_autophase_wait` uses a stand-in engine that waits twice and then applies.
The first reply line says 13 s left (12.3 s rounded up), the first tick asks nothing, half a second later the gateway
asks with `iargs[0]` = 1 and says 12 s, and then it stores 0.6 rad as 34.377°. It says "phase offset set" and asks
nothing more. A Restart while it waits stops the questions. `dsp_checks` (563 checks), `command_checks` (294),
`core_checks`, `fra_periodic_checks` (45), all 29 gateway check programs, `lockin_check` included (645), and the page
checks pass. It has not been tried live.

## 59. The lock-in's phase offsets on the knob, turned live

The user asked that the Lock-in page's phase offsets get the same entry panel as the frequencies and the levels, the
knob dialog of interfaces.md, Section 8.8, built on the existing code. A knob steps a value many times a second, and a
Set builds a demodulator anew, its filter zeroed and its settling started again (0.5 s for four sections of 50 ms), so
a phase stepped through Set would leave the output settling after every step. Each step therefore turns the phase of a
demodulator that runs, as a bench lock-in does, and otherwise waits for the panel's Set as typing does.

**The design.** The knob dialog (`knob.js`) gains a target option `wrap`: the phase goes round at −180° and 180° instead
of stopping at a bound, and the step's text writes the degree sign without a space. The Lock-in page's Phase offset
fields of the demodulator and of the fast demodulator get the knob's button, and their targets send the page messages
`phase` and `fast_phase`, throttled to one per 50 ms as the frequency's are. The gateway sends command 78,
`LOCKIN_PHASE`, stores the phase taken to −180° to 180° and drops a waiting Auto phase. The engine turns the bank's
demodulator with the turn that Auto phase uses (Section 58): the filter's states, the synchronous mean's buffer, the
means before each output, the latest output, the statistics' history and Auto phase's sums. A fast demodulator takes the
new phase at its next packet with a flag beside the retune's, turning its section's states and its one-period mean's
history and sum; a retune and a new phase before the same packet are both taken live. The contract is
interfaces.md, Section 16.9.

**Checks.** `check_lockin_phase` (dsp_checks), `check_phase` (lockin_check, 660 checks with it) and the phase knob in
`lockin_units_check.js`, as interfaces.md, Section 16.9 lists them; on a tone whose $\theta$ is 0.7 rad, the bank's
demodulator turned to 0.7 rad reads $Y = 5 \times 10^{-10}$ FS at once and one time constant later, still settled, and
a fast demodulator stays valid with the same $Y$ at its next packet. `scripts_archive/knob/phase_knob_shot.py` renders
the field with its button and the dialog going round from 201° to −159°. All engine and page checks pass; of the
gateway's check programs, `engine_link_check` and `recorder_check` could not run their stand-in engine while another
engine ran on the computer and are not touched by this change. It has not been tried live.

## 60. The spectrum in density units

A noise measurement is read as a spectral density, in volts per root hertz, and a spectrum in power per bin does not
give one directly: its noise floor falls by 3 dB for every doubling of the FFT length and moves with the window's
noise bandwidth, while a tone stays where it is. The user asked for a choice of dBFS/√Hz on the main page,
particularly with the two-channel cross-spectrum, whose purpose is to average away the noise the two channels do not
share and read the noise of a device under test below one channel's own floor (Section 14.1): that floor is only
comparable across settings in density units. The engine's Welch estimator could already give a density
(`welch_density`, scaling 1 of command 33), but nothing asked for it; the page showed dBFS per bin, and the
measurements table's noise density used dB relative to 1 FS²/Hz. The user chose a full-scale sine's power in 1 Hz as
0 dB, with the measurements table following it; the spectrogram, the spectrum's Save CSV and the cursor and peak
readouts following the choice; the conversion in the page; and building it at once.

### 60.1 From the power per bin to the density

The engine's spectrum (scaling 0) gives each bin $m$ as $L_\mathrm{p} = 10\log_{10}(2P_m)$ dBFS, with $P_m$ the bin's
one-sided power in FS², the power spectrum of [A4], Section 9, Eq. (23), p. 15, so that a sine of peak amplitude $A$
centred on a bin reads $20\log_{10}A$. The power spectral density is that power divided by the window's equivalent
noise bandwidth $B_N = \mathrm{NENBW}\,\Delta f$, where NENBW is the window's noise bandwidth in bins and $\Delta f$ the
bin width ([A4], Eqs. (21) and (22), p. 14, and Eq. (24), p. 16). With a full-scale sine's power, 0.5 FS², in 1 Hz as
0 dB, the density view reads

$$
L_\mathrm{d} = 10\log_{10}\frac{P_m / B_N}{0.5\ \mathrm{FS^2/Hz}} = L_\mathrm{p} - 10\log_{10}\frac{B_N}{1\ \mathrm{Hz}} ,
\qquad B_N = \mathrm{NENBW}\,\Delta f , \tag{236}
$$

in dBFS/√Hz: ten times the logarithm of a power density is twenty times that of the amplitude density, which is its
square root ([A4], Eq. (25), p. 16), so the number is the same in dBFS/Hz and in dBFS/√Hz, and the calibrated units read
as V/√Hz does. For the default spectrum, HFT144D (NENBW = 4.5386 bins, Section 63) with 8192 points at 48 kHz
($\Delta f = 48\,000/8192 = 5.859375$ Hz), $B_N = 4.5386 \times 5.859375 = 26.59$ Hz and every value moves by
$-10\log_{10}26.59 = -14.25$ dB; with SciPy's flat top (NENBW = 3.7703 bins), the default before Section 63,
$B_N = 22.09$ Hz and the shift is $-13.44$ dB. Relative to 1 FS²/Hz the same density reads $10\log_{10}2 = 3.01$ dB
lower. Broadband noise then reads the same whatever the FFT length and window; a tone reads lower by $10\log_{10}B_N$
and rises by 3 dB for each doubling of the FFT length.

The cross-spectrum's row, $10\log_{10}(2\lvert G_{ab}\rvert)$ or $10\log_{10}(2\,\mathrm{Re}\,G_{ab})$ (Section 10),
scales as a power and takes the same shift, giving the cross-spectral density in dBFS/√Hz. Its part that the two
channels do not share falls as $1/\sqrt{m}$ with the $m$ frames averaged (Section 14.1), now against a floor that
stays put when the FFT length changes. The correlation forms are against lag, not frequency, and stay as they are.
An octave band's level is its band power $L_\mathrm{band}$ in dBFS; in the density view it reads the band's mean
density:

$$
L_\mathrm{band,d} = L_\mathrm{band} - 10\log_{10}\frac{f_\mathrm{hi} - f_\mathrm{lo}}{1\ \mathrm{Hz}} , \tag{237}
$$

where $f_\mathrm{lo}$ and $f_\mathrm{hi}$ are the band's edges: the 1/3-octave band at 1 kHz runs from
$1000/10^{0.05} = 891.25$ Hz to $1000 \times 10^{0.05} = 1122.02$ Hz, 230.77 Hz wide, and reads 23.63 dB below its band
power. With a calibration the level offsets of Eqs. (76) and (79) apply as they do to a level, giving dBV/√Hz (dB
relative to 1 V/√Hz), dBu/√Hz and dB SPL/√Hz, and the voltage noise density is

$$
e_n = K\,\frac{10^{L_\mathrm{d}/20}}{\sqrt{2}}\ \mathrm{V/\sqrt{Hz}} , \tag{238}
$$

with $K$ the input's V/FS (Eq. 75), the $\sqrt 2$ being a full-scale sine's rms of $1/\sqrt2$ FS. For $K = 2$ V/FS and
$L_\mathrm{d} = -138$ dBFS/√Hz, $e_n = 2 \times 10^{-6.9} / \sqrt{2} = 1.78 \times 10^{-7}$ V/√Hz, 178 nV/√Hz. The
measurements' noise density takes the same reference: $10\log_{10}(2 P_N/\Delta f_\mathrm{band})$ dBFS/√Hz, with
$P_N$ the noise power over the band and $\Delta f_\mathrm{band}$ its width, 3.01 dB above the former dB re FS²/Hz; in
V/√Hz it is unchanged.

### 60.2 What follows the choice

The Units list beside the spectrum's scale (dBFS per bin or dBFS/√Hz) is the page's own, kept by the browser as the
scale's lists are, and its bubble gives the rule. Table 116 lists what follows it.

*Table 116. What the main page's Units list changes.*

| Item | In the density view (dBFS/√Hz) |
|---|---|
| The spectrum's channel rows | Shifted by $-10\log_{10} B_N$ (Eq. 236), $B_N$ from the window in force and the bin width |
| The cross-spectrum row (magnitude, real part) | The same shift; the correlation forms unchanged |
| The octave bands (RTA) | Each band's mean density (Eq. 237) |
| The spectrogram and its slices | Shifted by its own $-10\log_{10}(\mathrm{NENBW}\,\Delta f)$, from its own window and bin width |
| The scale's top and the lists' texts | The top moves by the shift rounded up to 10 dB; the lists name dBFS/√Hz |
| The cursors and the peak list | The shifted value, per √Hz |
| The spectrum's Save CSV | `?units=density`: the values shifted, −300 kept, the unit dBFS/sqrt(Hz), `units` and `enbw_hz` in the info |
| The measurements table's noise density | Not affected: always in dBFS/√Hz |
| The measurements, the band power box, the peak finding | Not affected: in power, as the engine computes them |

The page converts what it draws, with the noise bandwidth of the window in force from the state (`enbw_bins`) and the
bin width of the frame; the engine and the gateway keep the power scaling, so the measurements, the band power and the
peak finding are untouched. The gateway converts only the spectrum's Save CSV, when the link asks with
`?units=density`; a snapshot of the Files page keeps dBFS per bin, with `enbw_bins` and the bin width in its info, from
which Eq. (236) gives the density. The engine's own density scaling stays unused.

### 60.3 What was checked

`frontend/checks/page_logic_check.js` switches the Units list to dBFS/√Hz and back: the spectrum's shift is
$-10\log_{10}(3.7703 \times 5.859375) = -13.4423$ dB to $10^{-12}$, the scale's top $-10$, the axis and the list's
texts in dBFS/√Hz ($-170$ dBFS/√Hz at the bottom), the Save CSV link with `?units=density`, the spectrogram's offset
$-10\log_{10}(1.5 \times 23.4375) = -15.4600$ dB more, the peak list's $-20$ dBFS tone at $-33.44$ dBFS/√Hz, and every
one as before back at dBFS per bin; its measurements table reads the noise density in dBFS/√Hz, dBV/√Hz, dBu/√Hz and
dB SPL/√Hz and, by Eq. (238), 178.0 nV/√Hz. `gateway/checks/files_check.cpp` fetches the spectrum's Save CSV with and
without `?units=density` from the stand-in mappings: `enbw_hz` equals NENBW times the bin width, the unit line reads
dBFS/sqrt(Hz), every value is the power file's less $10\log_{10}$ `enbw_hz` (largest error 0), and the two −300 values
stay. `frontend/checks/processing_checks.py` gives white noise's density as $-120.774$ dBFS/√Hz against
$10\log_{10}(\sigma^2/(f_s/2)/0.5) = -120.792$ (tolerance 0.1 dB). The reference data of `main_check`, `sweep_check` and
`files_check` were brought to the new reference (every computed noise density 3.0103 dB higher, the rows' labels, and
the calibrated rows per √Hz). On the Linux mini PC `frontend/checks/page_render_check.py` turns the view on with the
cross-spectrum running (Figure 158): the axis, the cross row and the spectrogram read dBFS/√Hz, the shift is
$-13.44$ dB and the top $-10$, and the gateway's Save CSV comes in dBFS/sqrt(Hz). All 29 gateway check programs, the
22 Node page checks, `all_pages_render_check.py` and `usability_interactions_check.py` pass.

![Figure 158](figures/framework_spectrum_density.png)

*Figure 158. The main page in the density view with the cross-spectrum of the two inputs (real part, green), room
noise at the input of the Linux mini PC: the spectrum (8192 points, flat-top window, ENBW 22.09 Hz) from −10 to
−170 dBFS/√Hz, the spectrogram's colour scale (2048 points, Hann window, ENBW 35.16 Hz) from −10 to −150 dBFS/√Hz.*

## 61. A lost audio device: the engine runs on, the results stay, Reopen brings the device back

Unplugging the sound card while the program runs used to end the engine. The engine noticed the lost device (WASAPI's
`AUDCLNT_E_DEVICE_INVALIDATED`, ALSA's `-ENODEV`) and stopped in order, but it said only "a stream ended (input -1,
output 1)", the gateway saw only a heartbeat that stopped and a directory that went, and the pages showed "no engine
running". Every result on the pages' plots went with the engine's results mapping, and the launchers that stop both
programs when one ends (`start.sh`, the package's `soundcardlab`) took the gateway and the pages down too. The user
asked for a graceful end with a message to the pages, then for the saved data to stay exportable, and chose, of the
designs offered, to keep the engine running: a lost device closes nothing but its own stream's thread, the pages say
which device and what to do, every result stays where it was, and the stream comes back when the device is chosen
again. This section gives the behaviour, how it is shown, how it is checked without unplugging anything, and the
choices left open. The contract is in interfaces.md, Section 8.12.

### 61.1 What the engine does with a lost stream

When a stream's loop ends while the engine runs, with a lost device (`LOOP_DEVICE_LOST`) or another failure
(`LOOP_ERROR`), the engine no longer leaves its main loop. It joins the stream's thread and leaves the stream's slot
open in the state `ST_DEVICE_LOST` or `ST_ERROR` (which the shared layout always had and nothing set), so that the
stream's mapping, the results mapping and the live processing stay as they were: the scope, the spectrum, the
measurements, the lock-in, the meters and an FRA table hold their last values, and every download, snapshot and log
keeps answering (Figure 159). A running FRA is cancelled, since it can measure neither without its input nor without
its output; after a lost output the tones and sources are let go. The commands that play something (the tone, the
sources, the generator filters, the controller, the FRA) ask whether the output is running, not only open, and are
refused with "output device disconnected" (a command's reply holds 31 characters); the FRA is also refused
while the input is lost. The engine prints
which device was lost and what to do: "the input device was disconnected (<device>, code 0x…): the engine keeps
running with the results it has; reconnect the device and reopen the input, or choose another". The platform's loop
writes the event `EV_DEVICE_LOST` with the code as before.

Code 60 (`INPUT_REOPEN`) and code 64 (`OUTPUT_REOPEN`) reopen a lost stream as they reopen a running one: they close
the slot and open the endpoint again, the lost one when no other is named. A reopened input creates a new results
mapping, so the results kept since the loss are replaced; a reopened output makes the generator again.

![Figure 159](figures/framework_lost_states.png)

*Figure 159. A stream and its device: a lost device leaves the stream's slot open in "device lost" with every result
kept and the engine running; Reopen (codes 60 and 64) opens the device again, and only a reopened input replaces the
results kept. An engine without a device (started without one, Section 62) opens one from the Device list or with
Open.*

### 61.2 How the pages show it

The gateway reads each stream's state from the engine's state record. While the input or the output is "device lost"
or "error", its status, shown in every page's header at the level "error", names the device: "the input device was
disconnected (<device>)", "the output device was disconnected (<device>)", or both; its detail, the status's tooltip,
says that the engine keeps running with the results it had, so that every result, log and snapshot can still be saved,
and that the device comes back with Reopen in the main page's Input or Output panel, or with another device chosen
there. This status comes before the input's other conditions (a silent input, breaks in the input). The main page's
Input and Output panels and the Generator page's output have a Reopen button beside "Refresh the device list",
enabled only while that stream is lost or failed. It sends the device selected in the Device list, the lost one
unless another is chosen, in the mode shown (the list alone cannot reopen it: the lost device is still the one
selected, so choosing it again changes nothing). The input's Reopen first asks, since the results kept since the loss
are replaced: "save what you need first". Section 62 extends the button to a stream that is not open at all.

### 61.3 Checked without unplugging anything

The environment variable `SCM_TEST_DEVICE_LOSS=input:S` or `output:S` makes the engine end that stream S seconds
after its start exactly as a lost device ends it: the stream's thread is stopped, the event `EV_DEVICE_LOST` written
and the loop's end set to `LOOP_DEVICE_LOST`, so that everything after the platform's own detection runs as for a
real unplug. The platform's detection itself (the codes above) is unchanged and is checked by unplugging the device.

*Table 118. The checks of a lost device. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The input lost | `device_loss_live_check.py` | The input turns "device lost" while the engine keeps beating; the status names the device as an error and its detail says Reopen; the scope's, the spectrum's and the measurements' CSV still download; Reopen brings the input back to "running" and the status off "error" | As expected |
| The output lost | `device_loss_live_check.py` | The output turns "device lost"; the status names it; a tone is refused with "output device disconnected"; Reopen brings the output back | As expected |
| The engine's own words | `device_loss_live_check.py` | The engine's log names the lost device, says it keeps running, and stops only at the check's own shutdown | As expected |
| The main page | `page_logic_check.js` | Reopen disabled while both streams run, enabled for the lost one only, asking first for the input, sending the stream in its mode on the same device, disabled again once both run | As expected |
| The Generator page | `generator_page_check.js` | The output's Reopen, disabled while the output runs, enabled once it is lost, sending the output in its mode on the same device | As expected |
| Every other check | all | The engine's diagnostics, every gateway check program and every page check | All passed |

Not checked by a program: the platform's detection of a real unplug, which the user checks by unplugging the device.

### 61.4 Choices made, which the user may change

*Table 119. The choices made for a lost device.*

| Choice | Made | Other cases |
|---|---|---|
| What a lost device ends | Its stream's thread only; the engine runs on (the user's choice) | The engine stops, the gateway runs on and keeps a snapshot of the last results |
| Bringing the device back | Reopen on the pages, or another device chosen there | The engine tries the same device again every few seconds and reopens it by itself |
| A running FRA | Cancelled; the points it had published stay in its result | Paused and resumed after a reopen |
| The results after a reopen of the input | Replaced by new ones, after the page's question | Kept beside the new ones until the next snapshot |

## 62. An engine without an audio device, and a device opened from the pages

Section 61 kept the engine running when a device is lost, and brought the device back with Reopen. Two cases were
left: an engine started while the interface is unplugged, which still stopped at once ("capture stream: …"), and an
engine with no stream at all, for which codes 60 and 64 answered only "no input stream" or "no output stream", so
that a page could not pick up an interface plugged in later. The user asked that the engine pick up a new interface,
or rescan for the old one, by hand; this section gives what was built for that. Picking a device up by itself, as it
arrives, was not asked for and is left open (Table 119).

### 62.1 The engine

At the start, an endpoint that cannot be found (an index that names none, or no default endpoint) or cannot be opened
no longer ends the engine. It says which and what to do, for example "capture endpoint: no capture endpoint 99 (found
3); the engine runs without an input; plug the device in, refresh the device list and choose it on the main page", and
runs on without that stream: the command ring, the device list, the heartbeat and every page's controls work. Code 60
(`INPUT_REOPEN`) and code 64 (`OUTPUT_REOPEN`) now also open a stream when none is open: on the endpoint the command
names, or on the system's default when it names none, with everything a reopen sets up (the live processing and the
results mapping, the pass-through, the device list's marks and the input's controls for an input; the generator for an
output). They answer as a reopen does ("input shared, raw", "output shared", …), or "open failed; no input" and "open
failed; no output"; an open that fails does not fall back to another endpoint, since none was open before. The input's
stream structure starts cleared, so that an engine without an input holds no stale endpoint.

### 62.2 The pages

With no input open, the gateway's status reads "no input device open", at the level "warning", its detail saying to
plug the device in, press Refresh the device list in the main page's Input panel and choose it in its Device list.
Choosing a device in the Device list opens it, as it always reopened one. Because a list whose only device is already
the selected one changes nothing when it is chosen again, the button of Section 61 also opens the device selected when
no stream is open: it reads "Open" then and "Reopen" after a loss, keeps one width so that the label's change moves
nothing, and is enabled only in those two cases. It sends the device selected with its mode, as choosing it does, and
asks nothing then; after a loss the input's still asks first, since the results kept are replaced. The output's no
longer goes through the question about the tone and the sources, which nothing plays when the output is lost or absent.
Figure 159 shows the two cases beside the lost device.

### 62.3 What was checked

*Table 120. The checks of an engine without a device. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| Endpoints missing at the start | `device_loss_live_check.py`, third run (`--capture-device 99 --render-device 99`) | The engine runs; the status reads "no input device open" with how to choose one; no input or output in the state; the device list offers both; the engine's log says it runs without an input and an output | As expected |
| An input opened from the list | the same run | Choosing the input opens it ("running") and results arrive (the spectrum's CSV answers) | As expected |
| An output opened from the list | the same run | Choosing the output opens it ("running") | As expected |
| The main page | `page_logic_check.js` | "Open" enabled with no input and a device in the list, opening the device selected without a question; disabled with an empty list; "Reopen" after a loss, sending the device selected | As expected |
| The Generator page | `generator_page_check.js` | The output's button sends the device selected with its mode | As expected |
| Every other check | all | The engine's diagnostics, every gateway check program, every page check, and the first two runs of the live check | All passed |

Not checked by a program: an interface plugged in while the engine runs, which the user checks by plugging it in,
refreshing the device list and choosing it.

## 63. The floor's flicker beside a tone, and flat-top windows whose ends do not step

The user saw the main page's noise floor flicker while a single tone played, and in loopbacks more phase noise around
the tone than expected, and asked whether that is expected, to check it with generated data, to consider sampling
artifacts and to check the implementation. A floor that moves from frame to frame and a skirt that looks like phase
noise both misreport a converter or a device under test, and the window that decides both is the main page's default,
from which every spectrum starts. This section shows, on generated data run through the engine's own code, that both
came from that default, SciPy's flat-top window: its value at a frame's ends is not zero, so the step that a tone
between bins makes there leaks into the whole band and changes with the tone's phase from frame to frame. It then gives
what sampling faults and jitter would look like instead, the flat-top windows of Heinzel et al. [A4] that the user chose
in its place, with HFT144D the default, and the source of every number in the windows' tables.

### 63.1 A window whose ends step leaks the tone's phase into the whole band

Every window of the engine is a periodic cosine sum, $w_n = \sum_{k=0}^{K-1} (-1)^k a_k \cos(2\pi k n / N)$ for
$n = 0, \dots, N-1$, with every $a_k \ge 0$ ([A4], Section C.7, Eqs. (84) and (85), p. 33, whose $c_k$ is $(-1)^k a_k$).
Its value at the frame's ends, $n = 0$ and, continued periodically, $n = N$, is

$$
w(0) = \sum_{k=0}^{K-1} (-1)^k a_k . \tag{239}
$$

For SciPy's flat top ($K = 5$),
$w(0) = 0.21557895 - 0.41663158 + 0.277263158 - 0.083578947 + 0.006947368 = -4.21051 \times 10^{-4}$; for the 4-term
Blackman-Harris window $0.35875 - 0.48829 + 0.14128 - 0.01168 = 6.0 \times 10^{-5}$; for the 7-term window
$5.91 \times 10^{-8}$. For Hann and for Heinzel's HFT90D, HFT116D and HFT144D it is zero, which is the condition
$1 + \sum_k c_k = 0$ of [A4], Eq. (161), p. 45, with $c_0 = 1$.

The transform of such a window at an angle $\theta$ is a sum of shifted transforms of the rectangular window,
$W(\theta) = \sum_k (c_k/2)\,[D(\theta - 2\pi k/N) + D(\theta + 2\pi k/N)]$ with
$D(\theta) = \sum_{n=0}^{N-1} e^{-i\theta n}$. Far from the main lobe, $\lvert\theta\rvert \gg 2\pi K/N$, every shifted
$D$ is close to $D(\theta)$, so that $W(\theta) \approx D(\theta)\sum_k c_k = w(0)\,D(\theta)$: far from a tone, a
cosine-sum window leaks as the rectangular window does, scaled by its value at the ends. The spectrum divides the power
by $(\sum_n w_n)^2 = (a_0 N)^2$, and the rectangular window's by $N^2$, so in each FFT frame

$$
L_w(m) \approx L_\mathrm{rect}(m) + 20\log_{10}\left\lvert \frac{w(0)}{a_0} \right\rvert , \tag{240}
$$

where $L(m) = 10\log_{10}(2P_m)$ dBFS is bin $m$'s level as the page shows it (Section 60.1). For SciPy's flat top the
last term is $20\log_{10}(4.21051 \times 10^{-4}/0.21557895) = -54.19$ dB.

The rectangular window's leakage far above a tone comes from the step that the frame's ends make in the periodically
continued signal. A tone $x(t) = A\sin(2\pi f_0 t + \varphi)$ sampled at $f_s$, in a frame that starts at sample $s$,
where its phase is $\varphi_s$, steps by $x(s) - x(s+N)$ across the ends, and a step $J$ there puts
$\lvert J\rvert / (2\sin(\pi m/N))$ into bin $m$ (the transform of a sawtooth). The window multiplies the step by
$w(0)$, so that far above the tone, $m \gg \kappa$ with $\kappa = f_0 N/f_s$ the tone's position in bins,

$$
L(m) \approx 20\log_{10}\frac{\lvert w(0)\rvert\,\lvert x(s) - x(s+N)\rvert}{a_0 N \sin(\pi m/N)} , \qquad
\lvert x(s) - x(s+N)\rvert = 2A\,\lvert\sin(\pi\kappa)\rvert\,\lvert\cos(\varphi_s + \pi\kappa)\rvert . \tag{241}
$$

The step, and with it the leakage, is zero only for a tone on a bin, $\kappa$ whole. Otherwise it depends on the tone's
phase at the frame's start, which moves from frame to frame by $2\pi f_0 H/f_s$ for a hop of $H$ samples: that is the
flicker.

For the main page's default analysis ($N = 8192$, $f_s = 48$ kHz, 50 % overlap so that $H = 4096$, no averaging) and a
tone of 1000 Hz at $-20$ dBFS ($A = 0.1$): $\kappa = 1000 \times 8192/48\,000 = 170.667$,
$\lvert\sin(\pi\kappa)\rvert = \sin(0.667\pi) = 0.866$, and at 11 kHz ($m = 1877.3$) $\sin(\pi m/N) = 0.6593$. The
largest step gives
$20\log_{10}[4.21051 \times 10^{-4} \times 2 \times 0.1 \times 0.866/(0.21557895 \times 8192 \times 0.6593)] = 20\log_{10}(7.293 \times 10^{-5}/1164.4) = -144.06$
dBFS. The phase advances by $1000 \times 4096/48\,000 = 85\tfrac{1}{3}$ cycles per hop, so that
$\lvert\cos(\varphi_s + \pi\kappa)\rvert$ takes the values 1, 0.5 and 0.5 in turn, and the band from 10 to 12 kHz should
read $-144.06$, $-150.08$ and $-150.08$ dBFS in a cycle of three frames. The engine reads $-144.0$, $-149.0$ and
$-151.0$ dBFS; the $\pm 1$ dB is the step in the slope across the ends, which Eq. (241) leaves out and Eq. (240) keeps.
A tone of 997 Hz has $\kappa = 170.155$ and $\lvert\sin(\pi\kappa)\rvert = 0.4741$; its phase advances by 0.0773 cycles
per hop, so that the cosine sweeps from 1 to 0 and back every 6.5 frames (0.55 s), and the band swings between $-149.30$
dBFS, which Eq. (241) gives for the largest step, and $-171.7$ dBFS (Figure 161); the engine's highest frame reads
$-149.3$ dBFS.

Eq. (241) also gives the skirt's shape: $1/\sin(\pi m/N)$, a fall of 6 dB per octave away from the tone, which beside a
tone looks like the pedestal of phase noise (Figure 160). A window whose value at the ends is zero also has a zero slope
there, since every cosine's derivative vanishes at $n = 0$, so that its first step is in the second derivative and its
sidelobes fall as $f^{-3}$, 18 dB per octave ([A4], Section D.3, p. 45, the text after Eq. (161)).

### 63.2 Measured on generated data with the engine's code

`engine/diagnostics/floor_flicker_tool.cpp` renders the tone with the engine's generator (`gen_render`, in packets of
480 frames as the render thread renders them), feeds it in packets to the engine's spectrum (`welch_feed` and
`welch_power`, averaging `AVG_NONE` as the page's default), and reads the mean level of four bands in each of the 139
frames of 12 s. `scripts_archive/floor_flicker/flicker_reference.py` computes the same frames with NumPy and SciPy's own
windows: the engine agrees to $5 \times 10^{-5}$ dB in every frame and band above $-180$ dBFS and in every bin of three
frames' spectra above $-180$ dBFS, and its flat-top and 4-term Blackman-Harris coefficients give SciPy's windows exactly
(largest difference 0). Eq. (240), with the rectangular window's level in the same frame, reproduces the flat top's
level to a median difference of 0.00 dB from 3 kHz above the tone on, and of 0.28 dB at 300 to 500 Hz above it.
Table 121 gives two of the bands.

*Table 121. The mean level in two bands of each FFT frame, without averaging, for a tone at $-20$ dBFS ($N$ = 8192,
$f_s$ = 48 kHz, hop 4096, 139 frames in 12 s): the median over the frames in dBFS, and in brackets the spread from the
lowest frame to the highest in dB. Computed by `engine/diagnostics/floor_flicker_tool.cpp`; its output is in
`research_records/floor_flicker/floor_flicker_tool_output.txt`.*

| Window | $w(0)$ (Eq. 239) | 1000 Hz: 300 to 500 Hz above it | 1000 Hz: 10 to 12 kHz | 997 Hz: 300 to 500 Hz above it | 997 Hz: 10 to 12 kHz |
|---|---|---|---|---|---|
| Rectangular | 1 | $-68.0$ (2.1) | $-94.8$ (7.0) | $-72.8$ (2.8) | $-98.1$ (22.4) |
| Hann | 0 | $-139.3$ (0.0) | $-209.1$ (0.2) | $-144.7$ (0.1) | $-206.4$ (1.0) |
| Blackman-Harris, 4 terms | $6.0 \times 10^{-5}$ | $-144.7$ (2.3) | $-170.4$ (7.0) | $-149.4$ (3.2) | $-173.6$ (22.1) |
| SciPy's flat top | $-4.21 \times 10^{-4}$ | $-122.5$ (2.2) | $-149.0$ (7.0) | $-127.3$ (2.9) | $-152.2$ (22.4) |
| Blackman-Harris, 7 terms | $5.9 \times 10^{-8}$ | $-203.8$ (2.7) | $-206.7$ (0.1) | $-202.6$ (4.4) | $-204.0$ (1.5) |
| HFT90D | 0 | $-156.4$ (0.0) | $-205.0$ (0.0) | $-161.9$ (0.1) | $-202.3$ (1.6) |
| HFT116D | 0 | $-172.0$ (0.0) | $-204.7$ (0.0) | $-177.5$ (0.1) | $-202.0$ (1.6) |
| HFT144D | 0 | $-190.2$ (0.0) | $-204.3$ (0.0) | $-194.7$ (1.4) | $-201.7$ (1.7) |

Levels near $-200$ dBFS are the tone's own rounding to float32, not leakage: every window that leaks less reads the same
there, and its spread is the rounding's. Averaging steadies the flicker but keeps the skirt: the linear mean of the 139
frames reads $-147.0$ dBFS from 10 to 12 kHz for SciPy's flat top and the 1000 Hz tone, between the frames' $-151.0$ and
$-144.0$ dBFS.

![Figure 160](figures/framework_floor_flicker_spectra.png)

*Figure 160. Three successive FFT frames of a $-20$ dBFS 1000 Hz tone through SciPy's flat top, and one through HFT144D,
without averaging ($N$ = 8192, $f_s$ = 48 kHz, hop 4096). The flat top's skirt falls 6 dB per octave away from the tone
and moves by 7 dB between frames (Eq. 241). HFT144D's highest sidelobe reads $-164.1$ dBFS, 144.1 dB below the tone and
8.3 bins from it, and its sidelobes fall 18 dB per octave. The lines at the odd harmonics of 1 kHz, from $-178.8$ to
$-194.1$ dBFS, are the tone's own rounding to float32, periodic with its 48 samples, which the flat top's skirt hid.
Below 50 Hz, not drawn, both windows' main lobes at 0 Hz carry the mean each frame removes. Drawn by
`scripts_archive/fig_floor_flicker.py` from `research_records/floor_flicker`.*

![Figure 161](figures/framework_floor_flicker_frames.png)

*Figure 161. The mean level from 10 to 12 kHz in each FFT frame of a $-20$ dBFS 997 Hz tone, without averaging. SciPy's
flat top swings between $-149.3$ and $-171.7$ dBFS with the tone's phase at the frames' ends, and Eq. (240) gives every
frame; the 4-term Blackman-Harris window's smaller step swings 21 dB lower; HFT144D stays at the tone's float32
rounding, near $-202$ dBFS. Drawn by `scripts_archive/fig_floor_flicker.py`.*

### 63.3 What the samples and the clock would add

The generator is not the cause. Over $2^{21}$ samples of a 997 Hz tone at $-20$ dBFS, 915 differ from the exact sine
rounded to float32, each by one float32 step of $7.45 \times 10^{-9}$, as a double-precision sine rounded once can; the
error against the exact sine is $1.71 \times 10^{-9}$ FS rms, 152.3 dB below the tone, and through the 7-term window
with 65 536 points both read $-213.1$ dBFS per bin from 5 to 10 kHz.

A fault in the samples shows differently from the window's step. A slip that the capture path is not told of, one sample
lost or repeated or a packet of 480 frames, puts a step inside the data; the two frames that hold it read $-122.5$ dBFS
(one sample) and $-119.4$ dBFS (480 frames) from 10 to 12 kHz with HFT144D, against $-201.3$ dBFS in every other frame:
a flash in two frames each time it happens, not a steady skirt. Faults that the capture path records do not reach a
frame. With the synthetic source of Section 13 run through the ingest and the reader, the repeated packet is dropped,
and a gap of 2000 frames and a stale buffer become breaks at which the spectrum starts a new frame; the highest level of
any frame stays at $-203.7$ dBFS, as without a fault.

Sampling jitter adds a floor, not a skirt. A tone of amplitude $A$ sampled with white timing error of rms $\sigma$
carries an error $A\,2\pi f_0\,\delta t\cos(2\pi f_0 t + \varphi)$, whose variance
$V = \tfrac{1}{2}A^2(2\pi f_0\sigma)^2$ is spread evenly from 0 to $f_s/2$; one bin of the one-sided power then holds
$2V\,\mathrm{NENBW}/N$, and the level is

$$
L_\mathrm{jitter} = 10\log_{10}\frac{4V\,\mathrm{NENBW}}{N} , \qquad V = \frac{A^2}{2}\,(2\pi f_0\sigma)^2 . \tag{242}
$$

For $A = 0.1$, $f_0 = 997$ Hz, the 7-term window (NENBW = 2.6319 bins, Table 122) and $N = 8192$, $\sigma = 1$ ns gives
$V = 0.005 \times (6.264 \times 10^{-6})^2 = 1.962 \times 10^{-13}$ and
$L_\mathrm{jitter} = 10\log_{10}(4 \times 1.962 \times 10^{-13} \times 2.6319/8192) = -156.0$ dBFS; the engine reads
$-156.0$ dBFS from 10 to 12 kHz and $-156.1$ dBFS beside the tone, and $-136.0$ and $-116.0$ dBFS for 10 and 100 ns, as
Eq. (242) gives. White jitter is flat across the band, and averaged it is steady.

In a loopback the output and the input normally run from one clock. A time error $\tau_c(t)$ of that clock moves the
output converted at $t$, and the input samples it a path delay $\tau_a$ later at $t + \tau_a$, so that the input sees
the difference $\tau_c(t) - \tau_c(t + \tau_a)$, whose spectrum is the clock's times $4\sin^2(\pi f \tau_a)$: small at
every offset $f$ well below $1/(\pi\tau_a)$, which for an analog path of a few microseconds is a hundred kilohertz or
more. Section 53.5 measured such a loopback through a Topping E2x2: its phase held to 24 nrad, 3.8 ps, at 1 s. The skirt
seen in loopbacks is therefore the window's. For a tone at $-1$ dBFS, 19 dB above Table 121's, SciPy's flat top leaves
$-103.5$ dBFS per bin 300 to 500 Hz above a 1 kHz tone and $-130.0$ dBFS from 10 to 12 kHz, flickering, where HFT144D
leaves $-171.2$ dBFS beside the tone and the float32 floor beyond. The test on any spectrum is to switch the window to
HFT144D or to the 7-term window: a skirt that falls by tens of dB was the window's, and one that stays is in the signal.
When the output and the input run on separate clocks, or something resamples between them, their phase noise does add,
and that test then shows it.

### 63.4 The windows and the source of every number

The user chose, on 13 December 2026, Heinzel's HFT144D as the spectrum's default, HFT90D, HFT116D and HFT144D in every
window list, and SciPy's flat top kept as "Flat top, SciPy". The code stores every window as $a_k \ge 0$ and applies the
alternating signs, $w_n = \sum_k (-1)^k a_k \cos(2\pi k n/N)$; a source that prints $w_j = \sum_k c_k \cos(k z)$,
$z = 2\pi j/N$, with signed $c_k$ ([A4], Eqs. (84), (85) and (159), (160)), gives $a_k = (-1)^k c_k$, its digits without
the signs. The scale is free, since the spectrum divides by $\sum w$ and $\sum w^2$ ([A4], Eqs. (23) and (24), pp. 15
and 16), so Heinzel's windows keep their $c_0 = 1$.

The noise bandwidth of a periodic cosine sum follows from [A4], Eq. (21), p. 14,
$\mathrm{NENBW} = N\sum_n w_n^2/(\sum_n w_n)^2$: since $\sum_n \cos^2(2\pi k n/N) = N/2$ for $0 < k < N/2$ and the cross
terms sum to zero,

$$
\mathrm{NENBW} = \frac{a_0^2 + \tfrac{1}{2}\sum_{k=1}^{K-1} a_k^2}{a_0^2} , \tag{243}
$$

the same at every length $N > 2(K - 1)$. For HFT144D,
$1 + \tfrac{1}{2}(1.96760033^2 + 1.57983607^2 + 0.81123644^2 + 0.22583558^2 + 0.02773848^2 + 0.00090360^2) = 1 + \tfrac{1}{2}(3.871451 + 2.495882 + 0.658105 + 0.051002 + 0.000769 + 0.000001) = 4.538605$
bins, against the 4.5386 that [A4] prints (Eq. (179), p. 47).

The window's response over one period, the limit of a long transform, relative to its value at 0 Hz, is

$$
W(f) = \frac{\sin \pi f}{\pi} \sum_{k=0}^{K-1} c_k \frac{f}{f^2 - k^2} , \qquad c_k = (-1)^k \frac{a_k}{a_0} , \tag{244}
$$

with $f$ in bins, each term being the transform of one cosine over the period. It vanishes at every whole $f \ge K$,
where $\sin \pi f = 0$ and no denominator does, and for these windows nowhere between 0 and $K$, which
`frontend/checks/processing_checks.py` checks; so the main lobe's half width, the $h$ that the measurements exclude
around a line, is $K$ bins for SciPy's flat top ($K = 5$) and the 7-term window ($K = 7$), and [A4] prints the others.
Eq. (244) also gives the highest sidelobes that `flicker_reference.py` compares with [A4]'s printed values.

*Table 122. The windows: their code and name, the coefficients as the code stores them ($a_k$, Eq. 243's), and the
source of each number. Pages of [A4] are its printed page numbers. "Computed" values come from Eqs. (243) and (244) with
the stored coefficients (`flicker_reference.py`; its output is in
`research_records/floor_flicker/flicker_reference_output.txt`).*

| Code, name | $a_k$ as stored | Source of the coefficients | NENBW (bins): Eq. (243); printed | First zero (bins) | Highest sidelobe | Ends, fall-off |
|---|---|---|---|---|---|---|
| 0, `rect` | 1 | [A4], Section C.1, p. 30, Eq. (55) | 1; 1.0000 (Eq. 56) | 1.00 ([A4], p. 30) | $-13.3$ dB at 1.43 bins ([A4], p. 30) | step 1; $f^{-1}$ ([A4], p. 30) |
| 1, `hann` | 0.5, 0.5 | [A4], Section C.4, p. 31, Eq. (70); [D8], `hann`, line 876 | 1.5; 1.5000 (Eq. 71) | 2.00 ([A4], p. 31) | $-31.5$ dB at 2.36 bins ([A4], p. 31) | continuous; $f^{-3}$ ([A4], p. 31) |
| 2, `blackmanharris` | 0.35875, 0.48829, 0.14128, 0.01168 | [A4], Section C.6, p. 32, Eq. (80), from [A12]; [D8], `blackmanharris`, line 613 | 2.0043529; 2.0044 (Eq. 81) | 4.00 ([A4], p. 33) | $-92.0$ dB at 4.52 bins ([A4], p. 33) | step $6.0 \times 10^{-5}$; $f^{-1}$ ([A4], p. 33) |
| 3, `flattop` ("Flat top, SciPy") | 0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368 | [D8], `flattop`, line 682, which cites [A15], p. 70 (not read) | 3.7702464; none printed | 5 (Eq. 244) | $-93.0$ dB at 18.5 bins (computed) | step $-4.21051 \times 10^{-4}$; $f^{-1}$ (Eq. 241) |
| 4, `blackmanharris7` | 0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837, 0.00077658482522, 0.00001388721735 | [D9], lines 45 to 51; usually credited to [A13] (not read) | 2.6319050; none printed | 7 (Eq. 244) | $-180.0$ dB at 7.29 bins (computed); [D9]: "up to 180 dB" | step $5.91 \times 10^{-8}$ |
| 5, `hft90d` | 1, 1.942604, 1.340318, 0.440811, 0.043097 | [A4], Section D.3.3, p. 46, Eq. (170) | 3.8831672; 3.8832 (Eq. 171) | 5.00 ([A4], p. 46) | $-90.2$ dB at 5.58 bins ([A4], p. 46) | continuous (Eq. 161); $f^{-3}$ ([A4], p. 46) |
| 6, `hft116d` | 1, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288 | [A4], Section D.3.4, p. 47, Eq. (174) | 4.2186103; 4.2186 (Eq. 175) | 6.00 ([A4], p. 47) | $-116.8$ dB at 7.52 bins ([A4], p. 47) | continuous; $f^{-3}$ ([A4], p. 47) |
| 7, `hft144d` (the default) | 1, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360 | [A4], Section D.3.5, p. 47, Eq. (178) | 4.5386048; 4.5386 (Eq. 179) | 7.00 ([A4], p. 47) | $-144.1$ dB at 7.07 bins ([A4], p. 47) | continuous; $f^{-3}$ ([A4], p. 47) |

The flat tops read a tone between two bins within a few thousandths of a dB: the largest deviation within half a bin is
0.0039, 0.0028 and 0.0021 dB for HFT90D, HFT116D and HFT144D ([A4], Eqs. (173), (177) and (181)), equiripple, $+e$ near
0.32 bins and $-e$ at half a bin, and 0.0098 dB for SciPy's flat top (computed); the 7-term window loses 0.48 dB at half
a bin (computed), which is why it is no flat top. Table 122's last three rows add 0.13, 0.49 and 0.81 dB to the noise
per bin against SciPy's flat top, $10\log_{10}$ of the ratio of their NENBW to 3.7702464, and widen the main lobe from 5
bins to 5, 6 and 7.

Three of the sources could not be checked against their primary text. SciPy is the source of its flat top's numbers; its
docstring cites [A15], p. 70, which was not read. The 7-term coefficients are those of [D9], an FPGA project's README,
which prints them with their signs ($a_1 = -0.43329793923448$, ...) and gives "up to 180 dB side lobe level" without
naming a source; they are usually credited to Albrecht's 2001 paper [A13], whose table was not read (no copy at hand).
Albrecht's later catalog [A14] lists a different 7-term set with sidelobes at 180.46 dB, window w-06-00-18046 on its
p. 161 ($a_0 = 0.2712203605850387605610$), which is the one pyfda uses. Eq. (244) gives the engine's set $-180.05$ dB at
7.288 bins, as [D9] says.

Heinzel's HFT169D was not added: its printed coefficients ([A4], Eq. (182), p. 47, eight decimals) sum to
$1 + \sum_k c_k = 2 \times 10^{-8}$ rather than 0 (Eq. (161)) and reach $-167.9$ dB at 10.42 bins rather than the
printed $-169.5$ dB at 10.41 bins. That is within what eight decimals allow: $\pm 5 \times 10^{-9}$ on each of seven
coefficients changes $W$ near 10.41 bins by up to $5 \times 10^{-9} \times 0.858/\pi = 1.37 \times 10^{-9}$, against the
printed sidelobe's $10^{-169.5/20} = 3.35 \times 10^{-9}$, from $+3.0$ to $-4.6$ dB; with $c_7 = -0.00010601$, which
meets Eq. (161), the sidelobe is $-170.6$ dB. HFT196D, HFT223D and HFT248D ([A4], Eqs. (186), (190) and (194), p. 48)
were not added either: with float32 samples their sidelobes lie below the samples' own rounding, about $-201$ dBFS per
bin for a $-20$ dBFS tone at 8192 points (Table 121).

The page's table of noise bandwidths (`FftDialog.ENBW_BINS`) held 2.004352935723232, 3.770290104008657 and
2.631905310326395 bins for the 4-term, the flat-top and the 7-term windows, values that no length of these windows
gives, periodic or symmetric. Eq. (243) gives 2.0043529382170475, 3.7702464474434287 and 2.6319050184450474, which the
gateway and the client already used; the page now holds those, and `processing_checks.py` recomputes every entry from
the coefficients. What the page shows, 3.77 bins and 22.09 Hz for the flat top at 8192 points, does not change.

### 63.5 What changed

- **Engine.** Window codes 5, 6 and 7 (`WIN_HFT90D`, `WIN_HFT116D`, `WIN_HFT144D`, `kWindowKinds` = 8 in
  `engine/src/spectrum.h`), their coefficients with their sources in `window_fill_d` (`engine/src/spectrum.cpp`), and
  command 33 taking codes 0 to 7.
- **Gateway.** The windows' names, coefficients, noise bandwidths and lobe half widths (`gateway/src/processing.cpp`),
  the spectrum CSV's window names (`files.cpp`), the spectrum's default window `hft144d` wherever a message or the
  state names none (`main_page.cpp`, `kSpectrumDefaultWindow`) and in the state at start-up (`state_defaults.inc`).
- **Client.** `WINDOWS`, `LOBE_HALF_WIDTH` and the default in `frontend/scm_client/processing.py`, `WINDOW_CODES` in
  `layout.py`, `LOBE_BY_CODE` in `measure.py`.
- **Pages.** The main page's spectrum list reads "Flat top, HFT144D" (selected), "Flat top, HFT116D", "Flat top,
  HFT90D", "Flat top, SciPy", then the Blackman-Harris windows, Hann and rectangular; the spectrogram's list and the
  Generator page's preview list gain the three after the 4-term and the 7-term window, their defaults (Hann, 7-term
  Blackman-Harris) unchanged; the FFT dialog's bubble says what the flat tops differ in; `FftDialog.ENBW_BINS` holds
  Eq. (243)'s values. The Sweeps page's Window (whole periods or Hann) is the stepped sine's measuring taper, not an
  FFT window, and is unchanged.
- **Reference data.** `gateway/checks/data`: `main_gateway.json` (23 states and 4 spectrum commands that take the
  default window, and 20 noise bandwidths), `main_processing.json` (the three windows' noise bandwidths, lobe half
  widths and 16-point values), `files_traces.json` and `files_snapshots.json` (2 and 4 spectrum CSVs whose settings
  name the default window).

### 63.6 What was checked

*Table 123. The checks of the windows. All passed.*

| Check | Program | What it shows | Result |
|---|---|---|---|
| The windows against their sources | `engine/diagnostics/dsp_checks.cpp`, "the windows against their sources" | Each window's NENBW against [A4]'s printed values to half a unit of the last digit, or Eq. (243)'s for SciPy's flat top and the 7-term window; Heinzel's ends at zero; a tone between bins leaking $-150.95$ dBFS from 10 to 12 kHz through SciPy's flat top ($-151.0$ in Table 121) and below $-190$ dBFS through HFT144D | 13 of 13 |
| The tables agree with their sources and each other | `frontend/checks/processing_checks.py`, "window tables against their sources" | NENBW against [A4]; the HFT ends; the response of Eq. (244) positive up to the lobe half width and changing sign there for all eight windows; the page's ENBW table against Eq. (243) to $10^{-15}$; the coefficients equal in the engine, the gateway, the sweep's copy and the client; the codes, names and lobe half widths equal in the engine, the gateway, the client and the measurements | All passed |
| Heinzel's windows as transcribed | `scripts_archive/floor_flicker/flicker_reference.py` | For HFT95 and HFT90D to HFT248D: NENBW, the largest deviation within half a bin, the sidelobe at the printed offset and no higher one, and Eq. (161), each against [A4]'s printed value; HFT169D within the bounds its eight decimals allow | 0 failed |
| The engine against SciPy | the same | Every frame and band, and three frames' spectra bin by bin, $5 \times 10^{-5}$ dB above $-180$ dBFS | 0 failed |
| The pages | `frontend/checks/page_logic_check.js` | The spectrum's and the spectrogram's lists, HFT144D selected in `index.html`, the spectrum's line with HFT144D, "bin 5.859 Hz · ENBW 26.59 Hz" | All passed |
| Every other check | all | The engine's diagnostics, every gateway check program (`main_check` with the new reference data, 937 checks), the client's checks and the 23 page checks | All passed |

`engine_link_check` and `recorder_check` create the engine's shared directory and need it free. They passed on this
branch before main was merged; after the merge another session's engine held the directory on the Windows machine, and
the Linux test machine was kept free for another project's loopback, so they were not run on the merged code.

### 63.7 Choices made, which the user may change

The user chose HFT144D as the default, kept SciPy's flat top, and added HFT90D, HFT116D and HFT144D to every window
list. Left as they were: the main page's averaging default, None (the latest FFT frame), under which noise also scatters
from frame to frame, as one periodogram's bins do, whatever the window; and the tone's "Lock to a spectrum bin", which
already plays the centre of the main page's bin nearest the frequency asked for, so that $\kappa$ is whole and
Eq. (241)'s step is zero for every window. Left open: the same comparison on a real loopback, SciPy's flat top against
HFT144D on the Topping E2x2's analog loop and its digital loopback channels; the user held it back while another project
uses that loopback.

## 64. Filter coefficients from other tools, and an FIR of any shape

Until now the generator filter (Section 31) and the input filter (Section 27) made every filter from their own blocks,
so a filter designed in pyfda, SciPy, MATLAB or Octave had to be rebuilt by hand from high-passes, peaks and shelves,
which is rarely possible exactly. The user asked to generalise the engine's FIR first and then to import coefficients,
and to consider what a general FIR costs and how that cost is kept low. Table 124 gives the user's choices. This
section describes what was symmetric before and is general now (64.1), what a general FIR costs and the measures
against that cost (64.2), the coefficients in the gateway (64.3), the pages (64.4), the checks (64.5), and what is
left for later (64.6). The contract is interfaces.md, Section 32.

| Question | The user's choice |
|---|---|
| Where coefficients can be imported | Both: a block of the generator filter's editor (Generator page) and a part of the input filter (Filters page) |
| The forms taken | Second-order sections; zeros, poles and gain; FIR taps. Not numerator and denominator polynomials ($b$, $a$) |
| The ways in | Pasted text, and a CSV or text file read into the same box. Not NumPy `.npz` or MATLAB `.mat` files |
| The FIR | Generalised first: any length and shape, with the performance impact considered and mitigated |

*Table 124. The user's choices for the coefficient import.*

### 64.1 What was symmetric, and what is general now

Four places assumed the FIR's shape. The engine's generator filter could hold any taps, and its streaming convolution
and its response at the tones' and tables' bins were already general sums, but `gf_bank_apply` refused an even length
("taps: 0 or odd, at most 4095"); it now takes 0 to 4095 taps of any shape ("taps: 0 to 4095"). The engine's input
filter made its only FIR itself, the Gaussian of Section 27, from a width, and `filter_check` demanded taps that sum
to 1; the gateway can now load any taps with code 98, and `filter_check` asks only that they be finite. The gateway's
generator filter drew every FIR as a real amplitude times a pure delay and gave every FIR the delay
$(L-1)/(2 f_s)$; and the gateway's input filter computed its response and its time responses from the Gaussian's taps
alone. Both now take any taps, as follows.

Write the FIR's response about the centre $c = (L-1)/2$ of its $L$ taps $h[n]$, with $\omega = 2\pi f / f_s$ in
radians per sample:

$$
H(\omega) = \sum_{n=0}^{L-1} h[n]\, e^{-i\omega n} = e^{-i\omega c}\, S(\omega), \qquad
S(\omega) = \sum_{n=0}^{L-1} h[n]\, e^{-i\omega (n-c)} .
$$

For a symmetric FIR, $h[n] = h[L-1-n]$, the taps $n$ and $L-1-n$ carry the same value at opposite offsets $\pm(n-c)$,
so the imaginary parts of $S$ cancel in pairs and $S$ is real; for an antisymmetric FIR, $h[n] = -h[L-1-n]$, the real
parts cancel and $S$ is imaginary:

$$
H(\omega) = e^{-i\omega c} \sum_{n=0}^{L-1} h[n] \cos\big(\omega (n-c)\big) \quad \text{(symmetric)}, \tag{245}
$$

$$
H(\omega) = -i\, e^{-i\omega c} \sum_{n=0}^{L-1} h[n] \sin\big(\omega (n-c)\big) \quad \text{(antisymmetric)}. \tag{246}
$$

Both have the constant group delay of $c$ samples, $(L-1)/(2 f_s)$ seconds, and the gateway calls both linear phase.
The test is the taps' own symmetry within $10^{-9}$ of the largest tap's size, so that coefficients printed with fewer
digits still count as symmetric. For any other FIR (a minimum-phase design, for example) there is no constant delay:
`delay_ms` is null, the plotted phase keeps the FIR's own delay, and the group delay comes from its definition. With
$\varphi = \arg H = \mathrm{Im} \ln H$ and $dH/d\omega = -i \sum_n n\, h[n]\, e^{-i\omega n}$,

$$
\tau(\omega) = -\frac{d\varphi}{d\omega} = -\mathrm{Im}\,\frac{dH/d\omega}{H}
= \mathrm{Re}\, \frac{\sum_{n} n\, h[n]\, e^{-i\omega n}}{\sum_{n} h[n]\, e^{-i\omega n}} \ \text{samples}, \tag{247}
$$

which the gateway evaluates about the centre, so that the two sums do not grow with $n$:

$$
\tau(\omega) = c + \mathrm{Re}\, \frac{\sum_{n} (n-c)\, h[n]\, e^{-i\omega (n-c)}}{S(\omega)} .
$$

Where $\lvert S \rvert$ falls within $10^{-9}$ of $\sum_n \lvert h[n] \rvert$ (a zero of the FIR on the plot's grid), the point counts as a null, as a section's zero
does: the level is the floor and the phase and the group delay are not defined there.

The `response` block keeps its odd number of taps. It is a design of its own (Eq. 94) whose symmetric taps make
$H(\pi) = 0$ for an even length: Eq. (245) at $\omega = \pi$ gives $\cos(\pi(n-c))$ with $n - c$ a half-integer,
whose terms cancel in pairs, so an even-length response block could not reach a level at $f_s/2$.

### 64.2 What a general FIR costs, and how the cost is kept low

Neither filter used the symmetry before: a symmetric FIR can fold its taps,
$h[n]\,(x[k-n] + x[k-L+1+n])$, and halve the multiplications, but both filters ran the plain sum. So allowing any shape
costs nothing by itself. What does cost is the direct convolution, $L$ multiply-adds per output frame and channel. With
$t_\mathrm{frame}(L)$ the time of one output frame, the share of one core taken at the rate $f_s$ is

$$
\eta = t_\mathrm{frame}(L)\, f_s . \tag{248}
$$

For 1023 taps, the streaming kinds' limit, the plain loop took $t_\mathrm{frame} = 1012$ ns, so
$\eta = 1012 \times 10^{-9}\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}} = 0.0486$, or 4.86 % of a core per channel at
48 kHz and 19.4 % at 192 kHz. The first measure was therefore a vector kernel for the sum: `vk_dot` in
`engine/src/vector_kernels.cpp`, chosen at run time as the other kernels there are (SSE2 with two 128-bit accumulators,
AVX with two 256-bit accumulators, NEON on Arm, and the plain loop otherwise), now used by the generator filter's
streaming FIR (`gf_stream_run`) and the input filter's FIR. It uses no fused multiply-add, so that its result depends
only on the order of the sum. The same 1023 taps take 253 ns with SSE2 and 126 ns with AVX: $\eta = 0.60\ \%$ at 48 kHz
and 2.42 % at 192 kHz with AVX, 8.0 times less than before. Table 125 and Figure 162 give the times measured by
`engine/diagnostics/simd_checks --time` (the median of seven runs of $64 \times 4096$ frames each, after one warm-up
run; one channel, 64-bit floats, on an x86-64 laptop with AVX).

| Taps $L$ | Plain loop (ns) | SSE2 (ns) | AVX (ns) | $\eta$ plain, 48 / 192 kHz | $\eta$ AVX, 48 / 192 kHz | Gain AVX over plain |
|---|---|---|---|---|---|---|
| 31 | 16.3 | 10.2 | 11.3 | 0.08 / 0.31 % | 0.05 / 0.22 % | 1.4 |
| 255 (input filter's limit) | 212 | 58 | 38 | 1.02 / 4.07 % | 0.18 / 0.73 % | 5.6 |
| 1023 (streaming kinds' limit) | 1012 | 253 | 126 | 4.86 / 19.4 % | 0.60 / 2.42 % | 8.0 |
| 4095 (generator filter's limit) | 4187 | 1095 | 826 | 20.1 / 80.4 % | 3.96 / 15.9 % | 5.1 |

*Table 125. The time of one FIR output frame and the share of a core it takes by Eq. (248), per channel. At 31 taps
the loop's overhead dominates; at 4095 taps the 64 KiB of taps and history no longer fit the first-level cache, and
AVX gains less.*

![Figure 162](figures/framework_fir_cost.png)

*Figure 162. The time of one FIR output frame against the FIR's length for the plain loop and the two x86 kernels, with
1 % of a core at 48 kHz and at 192 kHz (dashed), from Table 125.*

The vector sum adds its terms in another order than the plain loop, so its result differs by rounding. For the sum
$s = \sum_{k=1}^{n} a_k b_k$ in any order, the computed $\hat{s}$ obeys the standard bound

$$
\lvert \hat{s} - s \rvert \le \gamma_n \sum_{k=1}^{n} \lvert a_k b_k \rvert, \qquad
\gamma_n = \frac{n u}{1 - n u}, \quad u = 2^{-53}, \tag{249}
$$

so for $n = 4095$, $\gamma_n = 4095 \times 1.11 \times 10^{-16} = 4.5 \times 10^{-13}$ at most. `simd_checks` compares
each kernel with the plain loop at 54 lengths from 0 to 4100 and allows $\gamma_n$; the largest difference found was
$1.11 \times 10^{-15}$ of $\sum \lvert a_k b_k \rvert$, and the plain loop's own result is bit-identical to the old code.

The second measure is the limits, which stay: the input filter holds at most 255 taps, the streaming kinds at most
1023, and the tones and tables never run the FIR per frame (they apply $H$ at their bins, Section 31), so a 4095-tap
FIR costs them one evaluation of $H$ per bin when the source is built. Table 125 shows that the AVX kernel keeps every
case the limits allow under 2.5 % of a core per channel at 192 kHz.

Two further measures were weighed and not built. An FFT convolution by overlap-save would cost, with an FFT of
$N = 2^{\lceil \log_2 2L \rceil}$ points giving $B = N - L + 1$ outputs per block, about $\frac{5}{2} N \log_2 N$
operations for each of the forward and inverse real FFTs and $3N$ for the product of the spectra:

$$
F_\mathrm{os} \approx \frac{5 N \log_2 N + 3N}{N - L + 1} \ \text{operations per output}, \qquad
F_\mathrm{direct} = 2L . \tag{250}
$$

For $L = 1023$, $N = 2048$: $F_\mathrm{os} = (5 \times 2048 \times 11 + 3 \times 2048)/1026 = 116$ against 2046, about
18 times fewer; for $L = 4095$, $N = 8192$: $F_\mathrm{os} = (5 \times 8192 \times 13 + 3 \times 8192)/4098 = 136$
against 8190, about 60 times fewer. But each block waits for $B$ frames, 1026 frames (21.4 ms) at 1023 taps and 4098
frames (85 ms) at 4095 taps at 48 kHz, which a pass-through (Section 30) and a feedback controller cannot take, and at
the 1023 taps the streaming kinds allow the AVX kernel already takes 0.60 % of a core at 48 kHz. A uniformly
partitioned convolution would cut the wait to one partition at the cost of more FFTs; it is the way forward if longer
streaming FIRs are ever wanted. The second measure not built is trimming an imported FIR's trailing zero taps, which
change neither the response nor the delay (leading zeros are a delay and would have to stay); whether to do it is the
user's decision.

### 64.3 The coefficients in the gateway

Both filters read coefficients with `gateway/src/coeff_import.h` and `.cpp`. A set holds `form` (`sos`, `zpk` or
`fir`), `fs_hz` (the rate it was designed at), `gain`, `label` (for example the file's name) and the form's own list:
`sos` as rows $b_0\, b_1\, b_2\, a_0\, a_1\, a_2$ as SciPy and MATLAB write them, `zeros` and `poles` as
$[\mathrm{Re}, \mathrm{Im}]$, or `fir`. The gateway uses a set only at the rate it was designed for (within $10^{-9}$ of it), since
the same coefficients at another rate move every frequency by the ratio of the rates; the refusal says so ("designed for
44100 Hz, but the stream runs at 48000 Hz; design it again at that rate"). A row of sections is divided by its $a_0$
(refused if 0) and the gain multiplies the first row's numerator; the taps are multiplied by the gain.

Zeros and poles must describe a filter with real coefficients, so a complex root needs its conjugate: a root within
$100\,u$ of its size of the real axis counts as real, as `scipy.signal`'s `_cplxreal` takes it, each root above the
axis is matched with the nearest unmatched one below it, which must lie within $10^{-9}$ of its size of the conjugate,
and the pair is replaced by its mean and that mean's conjugate. A pole on or outside the unit circle is refused. The
roots are paired into sections as `scipy.signal.zpk2sos` pairs them (`pairing="nearest"`, by the port the gateway
already had for its own Butterworth and Bessel designs): more zeros than poles give poles at $z = 0$, a causal filter,
and more poles than zeros give zeros at $z = 0$. The polynomial form $b, a$ is not offered, as the user decided; it is
also the fragile one, since the roots of a high-order polynomial move far for a small change of its coefficients,
which the sections avoid.

In the generator filter a block of kind `coefficients` adds its sections to the cascade in the blocks' order and its
taps to the FIR, convolved with the other FIR blocks', within the limits of interfaces.md, Section 25.1 (48 sections,
4095 taps, 1023 for the streaming kinds). In the input filter the settings gain `imported`, with `on` and the set's
fields: its sections follow the high-pass's and the low-pass's in the chain (before the step-invariant Bessel's
parallel group), and it shares the 16 sections with them and with the calibration's equaliser, which counts them when
it works out its share (`sections_left`). Its taps run with the Gaussian low-pass's when both are on, convolved:

$$
L = L_g + L_i - 1 \le 255, \qquad L_g = 2\lceil 4\sigma \rceil + 1 , \tag{251}
$$

with $L_i$ the imported taps and $\sigma$ the Gaussian's width in frames; a sum above 255 is refused with both named.
With imported taps the gateway sends every tap of the result with code 98 (eight at a time under the load number) and
their count in `args[2]` of code 91, with no width in `args[1]`; without them nothing changes, and the engine still
makes the Gaussian from its width. The settling time is the slowest pole's decay by 80 dB plus $L$ frames, in the
engine and in the gateway alike. The FRA's correction for a measurement on the filtered input uses the input filter's
response, which now includes the imported part. The Filters page's passband reference, at which the phase is referred
to zero, is for an imported part alone the frequency of its largest gain on the plot's grid.

### 64.4 The pages

`frontend/web/coeffparse.js` turns text into numbers for both pages and makes the fields that edit a set. It reads
the forms other tools print: NumPy's `array([...])` with or without `dtype`, Python lists of lists, MATLAB's matrices
(`[1 2 3; 4 5 6]`, also over several lines and after `sos = `), CSV files with commas, or with semicolons between
columns (when every one of several lines holds a semicolon), MATLAB's exported files with their `%` comments and the
headings `SOS Matrix:`, `Numerator:` and `Scale Values:` (the scale values' product becomes the gain), and complex
numbers as Python and MATLAB write them (`0.5+0.2j`, `(0.5-0.2j)`, `0.5000 - 0.2000i`). A file that holds a
denominator is refused as taps. The fields are the form, the rate it was designed at (a new set starts at the rate of
the output, or of the input on the Filters page), the gain (one number, or several that are multiplied), a box per
list with a Load file button (`.csv`, `.txt`, `.tsv`, `.dat`, `.fcf`), and a reserved line that says what was read
("6 sections from ellip.csv") or, in the caution colour, what could not be ("Not read: line 3 has 5 numbers; a section
has six: b0 b1 b2 a0 a1 a2; the coefficients read last stay in use"). Text that cannot be read changes nothing sent.
The formats and the limits sit behind the information icon on the form's label.

On the Generator page the block list offers "Coefficients (imported)" after the other kinds; the design line and the
filter box read "64 taps, not linear phase" for an FIR without a constant delay, and the phase's information icon says
that such an FIR keeps its delay in the phase. On the Filters page the panel "Imported coefficients", with its tick box
in the heading as the two sides have, follows the low-pass's; its settings go with the sides' in every preview and
Apply, its fields are disabled while it is off, a preset leaves it as it is, and Revert takes back the applied one.

### 64.5 What was checked

| Check | What it shows | Result |
|---|---|---|
| `engine/diagnostics/simd_checks` | The dot product of every kernel against the plain loop at 54 lengths, within $\gamma_n$ of Eq. (249); the timings of Table 125 | Passed; largest difference $1.11 \times 10^{-15}$ of $\sum \lvert a_k b_k \rvert$ |
| `engine/diagnostics/dsp_checks` | An FIR of 256 taps that is neither symmetric nor of odd length: its response at the bins against its impulse response's DFT, and the streaming filter against a direct convolution | Passed (597 checks); $1.35 \times 10^{-15}$; streaming $1.86 \times 10^{-9}$ in 32-bit and $2.01 \times 10^{-13}$ in 64-bit |
| `engine/diagnostics/command_checks` | An even FIR no longer refused for its length, 4097 taps refused ("taps: 0 to 4095") | Passed |
| `engine/diagnostics/input_filter_check.py` | Six raw taps that sum to 0 and are not symmetric (a high-pass FIR), through the engine's input filter, against a convolution with the first frame held | 21 of 21 pass; $7.45 \times 10^{-9}$ against $2 \times 10^{-7}$ |
| `gateway/checks/coeff_import_check` | Against SciPy (`coeff_reference.py`): elliptic sections with an $a_0$ of 2 and a gain; Chebyshev and odd-order elliptic zeros and poles, shuffled; a minimum-phase, an even symmetric and an antisymmetric FIR; three blocks together; ten refusals; the plots' level, phase and group delay by Eqs. (245) to (247); the input filter's design, response, settling, signal and settings; the commands 90, 98 and 91 | 184 checks, 0 failed; sections and responses within $10^{-9}$ |
| `frontend/checks/coeffparse_check.js` | The parser on the forms of Section 64.4, what it refuses, its limits, and the editor's text read back to the same numbers | All passed |
| `genfilter_page_check.js`, `filters_page_check.js` | The coefficients block (taps, zeros and poles in MATLAB's form, a line that cannot be read, sections with scale values, a view without a delay) and the panel Imported coefficients (off, on, typed taps, gain, form, Apply, Revert) | All passed |
| Every check program of the engine, the gateway and the pages | Nothing else changed | All passed |

*Table 126. The checks of the coefficient import and the general FIR.*

### 64.6 What is left for later

An FFT convolution for streaming FIRs longer than 1023 taps (Eq. 250) is not built, for the latency it adds; the
polynomial form $b, a$ and NumPy or MATLAB binary files are not offered, as the user decided; trimming an imported
FIR's trailing zeros waits for the user's decision; and the import has been checked without sound, against SciPy and
through stand-ins for the engine, not yet with a device playing an imported filter.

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
- [M1] SillanumSoft (A. Accattatis), Visual Analyser 27 documentation, the pages oscilloscope, spectrum,
  custom-spectrum, generator, distortion, frequency-response, zrlc, calibration, level-meter, recorder, equalization,
  uncertainty and neural-analyser, each at https://www.sillanumsoft.org/en/<page>.html (read 7 December 2026).
- [M2] I. Mateljan, ARTA User Manual, version 1.9.8, ARTALABS, December 2024.
  https://www.artalabs.hr/download/ARTA-user-manual.pdf
- [M3] I. Mateljan, STEPS User Manual, version 1.9.8, ARTALABS, December 2024.
  https://www.artalabs.hr/download/STEPS-user-manual.pdf
- [M4] I. Mateljan, LIMP User Manual, version 1.9.8, ARTALABS, December 2024.
  https://www.artalabs.hr/download/LIMP-user-manual.pdf
- [M5] Interstellar Research, Daqarta 12 help, the topics named in Table 29, each at
  https://www.daqarta.com/<topic>.htm (read 7 December 2026).
- [M6] J. Mulcahy, REW 5.40 beta help, the pages named in Table 29, each at
  https://www.roomeqwizard.com/betahelp/help/html/<page> (read 7 December 2026).
- [M7] J. Mulcahy, "V5.20.10 Early Access", developer's post on AV Nirvana, 30 July 2022 (the frequency meter's
  reciprocal counting). https://www.avnirvana.com/threads/v5-20-10-early-access.10787/
- [M8] J. Mulcahy, "Room EQ Wizard: What is it, how did it come to be and where is it going?", AES Melbourne,
  8 August 2022, slide 12. https://www.aesmelbourne.org.au/wp-content/media/AESMelb_REW_August2022.pdf
- [M9] SignalLab e.K., SIGVIEW User Manual, version 9.1.0, September 2026. https://sigview.com/SigviewUserManual.pdf
- [M10] Pioneer Hill Software, SpectraPLUS-SC 5.3.3.5 help and product pages. https://www.spectraplus.com/
- [M11] Virtins Technology, Multi-Instrument 3.9.17 Manual, 2026. https://www.virtins.com/Multi-Instrument-Manual.pdf
- [M12] Rational Acoustics, Smaart LE v9.1 User Guide, Smaart v8 User Guide (release 8.5) and the Smaart v9 support
  articles. https://www.rationalacoustics.com/
- [M13] A. Lukin, M. Liadov, M. Gilyazetdinov, RightMark Audio Analyzer 6.0 User's Guide, 2007, and the program's news
  pages (version 6.4.5, 21 July 2018). https://audio.rightmark.org/
- [M14] W. Büscher (DL4YHF), Spectrum Lab help, version 3.1. https://www.qsl.net/dl4yhf/speclab/
- [M15] C. Zeitnitz, Soundcard Oscilloscope 1.47 manual, November 2019, read from the Internet Archive capture of
  25 November 2024. https://www.zeitnitz.eu/getfile?name=scope%2Fmanual_scope_v147.pdf
- [M16] QuantAsylum, QA40x User's Manual, Rev 1.20, February 2022, with the QA40x wiki and release notes.
  https://github.com/QuantAsylum/QA40x
- [M17] P. Smokotnin, Open Sound Meter 1.5.2, source code and "Overview v1.5". https://github.com/psmokotnin/osm
- [M18] T. Lecomte, Friture 0.54, source code. https://github.com/tlecomte/friture
- [M19] E. de Wit, HiFiScan 1.5.2, source code. https://github.com/erdewit/HiFiScan
- [M20] M. S. Brennwald, MATAA, source code at commit e3450217 and manual. https://github.com/mbrennwa/mataa
- [H1] Keysight Technologies, 35670A Dynamic Signal Analyzer, data sheet 5966-3064E, 21 May 2015.
  http://web.archive.org/web/20150824114127id_/http://literature.cdn.keysight.com:80/litweb/pdf/5966-3064E.pdf
- [H2] Agilent Technologies, Agilent 35670A Service Guide, 35670-90066, March 2010, chapter 1, Specifications, and
  chapter 8, circuit descriptions. https://xdevs.com/doc/HP/35670A.pdf
- [H3] Hewlett-Packard, HP 3562A Dynamic Signal Analyzer: A Complete Solution for Network, Spectrum and Waveform
  Analysis, brochure with specifications, 5954-7958. https://hparchive.com/Brochures/HP-3562A-Brochure.pdf
- [H4] Hewlett-Packard, Service Manual Model 3562A Dynamic Signal Analyzer, 03562-90010, September 1985,
  specifications, pp. 1-7 to 1-8. https://archive.org/download/hp_3562A/3562A.pdf
- [H5] Hewlett-Packard, 3562A Dynamic Signal Analyzer Field Training Manual, Lake Stevens Instrument Division,
  December 1984. https://hparchive.com/Brochures/HP-3562A-Field-Training
- [H6] Hewlett-Packard, HP 3563A Control Systems Analyzer Installation Guide, 03563-90007, October 1989, chapter 2,
  Specifications. https://archive.org/download/manualzilla-id-7029552/7029552.pdf
- [H7] Hewlett-Packard, Service Manual Model HP 3561A, Volume I, 03561-90010, March 1990, specifications,
  pp. 1-7 to 1-9. https://archive.org/download/hp_3561A/3561A.pdf
- [H8] Hewlett-Packard Journal, vol. 35, no. 12, December 1984, the articles on the HP 3561A, pp. 4–20.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1984-12.pdf
- [H9] Hewlett-Packard Journal, vol. 38, no. 1, January 1987, the articles on the HP 3562A, pp. 4–37.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1987-01.pdf
- [H10] Hewlett-Packard, catalogues of 1989, 1991 and 1993, the pages of the 35660A, 35665A, 35670A, 3561A, 3562A
  and 3563A, and Agilent Technologies, catalogue of 2000 (the 8903B). https://hparchive.com/Catalogs/
- [H11] Keysight Technologies, 35670A FFT Dynamic Signal Analyzer, DC-102.4 kHz, product page (discontinued
  1 December 2018), read 8 December 2026.
  https://www.keysight.com/us/en/product/35670A/fft-dynamic-signal-analyzer-dc1024-khz.html
- [S1] Focusrite, Scarlett 2i2 4th Gen User Guide, version 4.0, 13 June 2024, Specifications, p. 43.
  https://fael-downloads-prod.focusrite.com/customer/prod/downloads/scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf
- [S2] AV Watch (K. Fujimoto), the Scarlett 2i2 4th Gen measured with RightMark Audio Analyzer 6.4.5 Pro in an
  external loopback from line output to line input, 24 March 2025: the summary at 48 kHz and the noise level at
  192 kHz. https://av.watch.impress.co.jp/docs/series/dal/1672230.html
- [S3] Audio Science Review, Focusrite Scarlett 2i2 4th Gen interface review, 26 November 2024: the converter's
  frequency response at 192 kHz.
  https://www.audiosciencereview.com/forum/index.php?threads/focusrite-scarlett-2i2-4th-gen-interface-review.58790/
- [S4] Cirrus Logic, CS5381 data sheet DS563F3, October 2021, the decimation filter, p. 7.
  https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf
- [A1] IEEE Std 1241-2010, IEEE Standard for Terminology and Test Methods for Analog-to-Digital Converters, 2011.
  doi:10.1109/IEEESTD.2011.5692956
- [A2] W. Kester, "Understand SINAD, ENOB, SNR, THD, THD + N, and SFDR so You Don't Get Lost in the Noise Floor",
  Analog Devices tutorial MT-003, Rev. A, October 2008.
  https://www.analog.com/media/en/training-seminars/tutorials/MT-003.pdf
- [A3] B. Metzler, Audio Measurement Handbook, 2nd edition, Audio Precision, January 2005 (document 0058.0003 r1).
  https://www.ap.com/download/the-audio-measurement-handbook-2
- [A4] G. Heinzel, A. Rüdiger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier
  transform (DFT), including a comprehensive list of window functions and some new flat-top windows",
  Max-Planck-Institut für Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002. No
  DOI; handle hdl:11858/00-001M-0000-0013-557A-5 (the Max Planck Society's repository). Read from
  https://holometer.fnal.gov/GH_FFT.pdf; page numbers are the report's printed ones.
- [A5] A. Farina, "Simultaneous measurement of impulse response and distortion with a swept-sine technique", 108th AES
  Convention, Paris, February 2000, preprint 5093. http://www.angelofarina.it/Public/Papers/134-AES00.PDF
- [A6] A. Novak, L. Simon, P. Lotton, "Synchronized Swept-Sine: Theory, Application, and Implementation", J. Audio
  Eng. Soc. 63(10), 786–798 (2015). doi:10.17743/jaes.2015.0071
- [A7] K. Schiffner, "Collection of Setups for Measurements with the R&S UPV and R&S UPP Audio Analyzers", Rohde &
  Schwarz application note 1GA64_1E, 2014.
  https://scdn.rohde-schwarz.com/ur/pws/dl_downloads/dl_application/application_notes/1ga64/1GA64_1E.pdf
- [A8] ITU-R Recommendation BS.468-4, Measurement of audio-frequency noise voltage level in sound broadcasting, 1986.
  https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.468-4-198607-I!!PDF-E.pdf
- [A9] C. Neesgaard, "Digital Audio Measurements", Texas Instruments application report SLAA114, January 2001.
  https://www.ti.com/lit/pdf/slaa114
- [A10] Federal Agencies Digitization Guidelines Initiative, "ADC Performance Testing Report on Project Development
  During 2015", 16 February 2016. https://www.digitizationguidelines.gov/audio-visual/documents/ADC-report_20160216.pdf
- [A11] IEC 61672-1:2013, Electroacoustics — Sound level meters — Part 1: Specifications, Table 3 and Annex E (the
  standard's text was not read).
- [A12] F. J. Harris, "On the use of windows for harmonic analysis with the discrete Fourier transform", Proc. IEEE
  66(1), 51–83 (1978). doi:10.1109/PROC.1978.10837 (the source [A4] gives for the 4-term Blackman-Harris window; the
  paper itself was not read).
- [A13] H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001,
  vol. 5, pp. 3081–3084. doi:10.1109/ICASSP.2001.940309 (not read; no copy at hand).
- [A14] H.-H. Albrecht, "Tailoring of Minimum Sidelobe Cosine-Sum Windows for High-Resolution Measurements", The Open
  Signal Processing Journal 3, 20–29 (2010), https://benthamopen.com/DOWNLOAD-PDF/TOSIGPJ-3-20; and H.-H. Albrecht,
  "Tailored Minimum Sidelobe and Minimum Sidelobe Cosine-Sum Windows. A Catalog", Version 1.0, Physikalisch-Technische
  Bundesanstalt, 1 November 2012, doi:10.7795/110.20121022AA (window w-06-00-18046 on p. 161).
- [A15] G. D'Antona, A. Ferrero, Digital Signal Processing for Measurement Systems: Theory and Applications, Springer,
  2006. doi:10.1007/0-387-28666-7 (cited by [D8] for its flat top, p. 70; not read).
- [D1] Audio Precision, APx515 B Series Audio Analyzer, Installation and Specifications (PDF of 1 April 2025),
  Analog I/O Specifications, pp. 49–50: bandwidth limiting filters, weighting, input equalisation. Read from the
  Internet Archive capture of 6 April 2026.
  https://www.ap.com/fileadmin-ap/technical-library/APx515_B_Series_Installation_and_Specifications.pdf
- [D2] Liquid Instruments, Moku:Pro Digital Filter Box User Manual, 2023, pp. 11 (the detailed filter interface) and
  13 (filter types, orders, ripple and coefficient quantisation). Distributor's copy:
  https://photonics.laser2000.co.uk/wp-content/uploads/2022/10/Digital-Filter-Box-Usermanual-MokuPro.pdf
- [D3] R. Bristow-Johnson, Audio EQ Cookbook, ed. R. Toy, W3C Working Group Note, 8 June 2021: the bilinear
  transform with compensation for frequency warping. https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/
- [D4] SciPy 1.18, scipy.signal.bessel: the normalisation `mag` (gain −3 dB at the critical frequency), and the note
  that the bilinear transform keeps the phase only approximately below about $f_s/4$.
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.bessel.html
- [D5] SciPy 1.18, scipy.signal.sosfilt_zi: initial conditions for the steady state of the step response.
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt_zi.html
- [D6] SciPy 1.18, scipy.signal.sosfilt: a series of second-order sections in the transposed direct form II.
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html
- [D7] R. Bristow-Johnson, Audio EQ Cookbook, W3C Working Group Note, 8 June 2021: the peaking and shelving
  biquads. https://www.w3.org/TR/audio-eq-cookbook/
- [D8] SciPy 1.18.1, `scipy/signal/windows/_windows.py`: `blackmanharris` (its coefficients on line 613), `flattop`
  (line 682) and `hann` (`general_hamming(M, 0.5)`, line 876). BSD-3-Clause licence.
- [D9] A. Kapitanov, blackman_harris_win, README.md at commit c40ce8078ebe962a15b3f82b6f933950a98685b7 (14 August
  2020), lines 45 to 51, "Example: 7-term Blackman-Harris window coefficients". GPL-3.0 licence.
  https://github.com/hukenovs/blackman_harris_win/blob/c40ce8078ebe962a15b3f82b6f933950a98685b7/README.md
- [G1] S. Beguš, F. Policardi, J. Drnovšek, "Časovna stabilnost občutljivosti zvočne kartice v akustičnih merilnih
  sistemih" (Time stability of sound card sensitivity in acoustic measurement systems), Zbornik ERK 2014,
  Portorož, Vol. A, pp. 269–272: Table 1 and Figs. 5 to 9.
- [GF1] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit
  `299c2cc5bec9f83b17dea873c3d4487e9863b36f` (8 December 2026, version 0.12.1), read on 9 December 2026: `README.md`,
  "Filters in the signal path", and `src/Tonebench.App/Services/StimulusFilter.cs`, lines 1–40. The repository states
  no licence. https://github.com/breedj/tonebench-audio-equipment-analyzer/tree/299c2cc5bec9f83b17dea873c3d4487e9863b36f
- [GF2] IEC 61260-1:2014, Electroacoustics — Octave-band and fractional-octave-band filters — Part 1: Specifications,
  the base-10 mid-band frequencies (the standard's text was not read).
- [GF3] SciPy 1.18, scipy.signal.firwin2: the wanted gain on a mesh of `nfreqs` points, the inverse FFT, the first
  `numtaps` coefficients times a symmetric window; an odd `numtaps` gives a type I linear-phase filter.
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin2.html
- [GF4] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit
  `299c2cc5bec9f83b17dea873c3d4487e9863b36f`, read on 9 December 2026: `web/src/manual/pages/views/PoleZeroViewPage.vue`,
  lines 59–160 (the pole–zero map of the frequency-response and stepped-sine screens: axes in hertz on one scale, the
  radius setting, the half-planes), and `web/src/response/rationalFit.ts`, lines 4–24 (the fit: Levy's linear least
  squares with Sanathanan–Koerner reweighting, the frequency normalised by the band's geometric mean, a
  continuous-time model). The repository states no licence.
- [GF5] breedj, Tonebench - Audio Equipment Analyzer, GitHub repository, commit
  `299c2cc5bec9f83b17dea873c3d4487e9863b36f`, read on 10 December 2026: `web/src/response/rationalFit.ts`, lines 20–34
  (a pure delay is not rational and comes back as spurious pole-zero pairs; the delay restored before the fit). The
  repository states no licence.
- [MP1] E. C. Levy, "Complex-curve fitting", IRE Transactions on Automatic Control AC-4(1), 37–43 (1959).
  https://doi.org/10.1109/TAC.1959.6429401 (the paper's text was not read).
- [MP2] C. K. Sanathanan, J. Koerner, "Transfer function synthesis as a ratio of two complex polynomials", IEEE
  Transactions on Automatic Control 8(1), 56–58 (1963). https://doi.org/10.1109/TAC.1963.1105517 (the paper's text
  was not read).
- [MP3] B. Gustavsen, A. Semlyen, "Rational approximation of frequency domain responses by vector fitting", IEEE
  Transactions on Power Delivery 14(3), 1052–1061 (1999). https://doi.org/10.1109/61.772353 (the paper's text was
  not read).
- [LX1] PipeWire, tag 1.0.5, `pipewire-alsa/alsa-plugins/ctl_pipewire.c`: `DEFAULT_VOLUME_METHOD` "cubic",
  `volume_from_linear` (`cbrtf`, then scaled to 0 to `VOLUME_MAX` = 0x10000) and `volume_to_linear` (cubed); no dB
  or TLV callback. https://github.com/PipeWire/pipewire/blob/1.0.5/pipewire-alsa/alsa-plugins/ctl_pipewire.c
- [LX2] Intel NUC7i7BNH product briefs, front-panel audio: https://colfax-intl.com/downloads/nuc7i7bnh-brief.pdf and
  https://simplynuc.com/wp-content/uploads/2018/02/SimplyNUCProductBrief-NUC7i7BNH.pdf; the board's specification:
  https://www.intel.com/content/dam/support/us/en/documents/boardsandkits/NUC7i5BN_NUC7i7BN_TechProdSpec.pdf
- [LX3] ALSA: hda/realtek, the pin default of the Intel NUC 8 Rugged and the NUC 10's headset jack:
  https://lore.kernel.org/lkml/s5hpn82anah.wl-tiwai@suse.de/T/ and
  https://lore.kernel.org/lkml/20200807080514.15293-1-kai.heng.feng@canonical.com/
- [LX4] HD-Audio codec-specific models, ALC283 (`alc283-headset`, `alc283-sense-combo`):
  https://docs.kernel.org/5.10/sound/hd-audio/models.html
- [R1] DL4YHF, Spectrum Lab, "Time Signal Decoder" (page modified 2020-10-23): decoders for MSF on 60.0 kHz, HBG on
  75.0 kHz (off the air) and DCF77 on 77.5 kHz, none for WWVB on MSF's frequency; a receiver in CW mode, or the antenna
  directly on the sound card's input at 192 kS/s with the centre frequency at 60 000 or 77 500 Hz.
  https://qsl.net/dl4yhf/speclab/timesigs.htm
- [R2] DL4YHF, "Using a PC with soundcard as a VLF receiver" (24 May 2001), sections "Basic principle", "Required
  'hardware'" and "Operation of Spectrum Lab": 44 100 Hz; some metres of wire on the microphone input with an LC
  preselector and two protection diodes; SAQ on 17.2 kHz with the oscillator at 16 550 Hz.
  https://www.qsl.net/dl4yhf/vlf_rcvr.html
- [R3] DL4YHF, Spectrum Lab, "Audio File Recorder for EbNaut" (page modified 2015-12-14), §2: 8822 Hz over 24 320 s
  with at most 15° of phase error needs a relative stability of 194 × 10⁻¹² and 1.7 µHz, and a GPS receiver's pulse
  per second removes the sound card's drift of rate; §4: an LF time signal or a long-wave carrier such as BBC Radio 4
  on 198 kHz as a reference. https://qsl.net/d/dl4yhf/speclab/EbNaut_Rcvr.htm
- [R4] N. Towne, sidmon5.net, wiki page Home: two polarisations from loop antennas through a sound card (Features); the
  lowest sample rate the card supports that puts the Nyquist frequency above the highest frequency observed
  (Utilities, audio.py); NPM 21 400, NAA 24 000, NLK 24 800 and NML 25 200 Hz, and the band 23 600 to 24 400 Hz for NAA
  (Configuration files). https://sourceforge.net/p/sidmon5-net/wiki/Home/
- [R5] D. Schneider, "Detect Solar Flares and Gamma-Ray Bursts for Less Than \$100", IEEE Spectrum, online
  19 January 2022: a USB audio interface at 96 kHz, since a 44 kHz card cannot take NAA on 24 kHz; an AM loop antenna
  retuned near 25 kHz; Spectrum Lab. https://spectrum.ieee.org/detect-solar-flares-and-gamma-ray-bursts-for-less-than-100
- [R6] GM3YEH, "Receiving SAQ transmissions": SM6LKM's VLF program for the sound card, 5 m of wire on the line input; a
  longer antenna overloaded the input (Conclusions). https://sites.google.com/site/gm3yeh/receiving-saq-transmissions
- [R7] ARRL News, "SAQ Reports 'an Incredible Number' of Listeners for July 4 Transmissions", 19 August 2021: the
  Alexanderson alternator station SAQ in Sweden transmits on 17.2 kHz; 524 listener reports.
  https://www.arrl.org/news/saq-reports-an-incredible-number-of-listeners-for-july-4-transmissions
- [R8] L. Koehler (K0LR), "A LowFER Receiver Using a 'Software' IF": a downconverter ahead of the sound card; for
  137 kHz an oscillator near 150 kHz, with 10 MHz / 64 = 156.25 kHz putting the beacon on 137.781 kHz at
  −18.469 kHz. https://www.qsl.net/k0lr/SW-RX/sw-rx.htm
- [R9] Northern Utah WebSDR, "Narrowband 'SoftRock' receivers", section "SoftRock receivers": quadrature sampling
  detectors whose I and Q outputs go to a sound card, digitised up to half the sample rate on both sides of the
  oscillator; modified SoftRocks for the 2200 m and 630 m bands on a page of their own.
  https://sdrutah.org/info/rx_softrock.html
- [R10] J. Lowe, "Enhanced WWVB Broadcast Format", NIST, revision 1.01, 6 November 2013: §1, p. 1, the amplitude and
  pulse-width code kept and phase modulation added; §2, p. 2, legacy receivers with a crystal filter at 60 kHz and an
  envelope detector; §2.1, p. 2, antipodal binary phase-shift keying, a binary one as a 180° reversal of the
  carrier's phase. https://www.nist.gov/document/nist-enhanced-wwvb-broadcast-format-101-2013-11-06pdf
- [TS1] chrony, Examples, last updated 2026-08-27: Section 1, "Client using public servers" (the system clock
  usually within a few milliseconds, significantly worse on asymmetric routes; 2 to 3 ms most of the time in the test,
  excursions to about 8 ms); Section 2, "Client using local server and software timestamping" (stable to about 2 µs, a
  constant error of about 5 µs from asymmetric software timestamps); Section 3, "Client using local server and hardware
  timestamping" (stable to a few tens of nanoseconds; about 250 ns against the server's reference clock if the error of
  asymmetric PCIe latency is not larger than 100 ns). https://chrony-project.org/examples.html
- [TS2] chrony, Frequently Asked Questions, last updated 2026-08-27: Section 2.7, "How can I improve the accuracy of
  the system clock with NTP sources?" (the `hwtimestamp` directive; with hardware timestamping, good switches and short
  polling, sub-microsecond accuracy and stability of a few tens of nanoseconds might be possible).
  https://chrony-project.org/faq.html
- [AC1] ISO 3382-1:2009, Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces (impulse
  response start at −20 dB, EDT, $T_{20}$, $T_{30}$, $C_{50}$, $C_{80}$, $D_{50}$, $T_s$, curvature and dynamic-range
  requirements; the standard's text was not read).
- [AC2] ISO 3382-2:2008, Acoustics — Measurement of room acoustic parameters — Part 2: Reverberation time in ordinary
  rooms (time-reversed octave-band filtering and $BT \ge 4$; the standard's text was not read).
- [AC3] M. R. Schroeder, "New Method of Measuring Reverberation Time", J. Acoust. Soc. Am. 37(3), 409–412 (1965).
  doi:10.1121/1.1909343
- [AC4] A. Lundeby, T. E. Vigran, H. Bietz, M. Vorländer, "Uncertainties of Measurements in Room Acoustics", Acustica
  81(4), 344–355 (1995).
- [RC1] QuantAsylum, "QA40x API", GitHub wiki of the QA402 repository, last edited 3 September 2021 (port 9402 on
  localhost; `/Status/Version`, `/Settings/...`, `POST /Acquisition`, `/Data/Time/Input` with base64 doubles; the timing
  log). https://github.com/QuantAsylum/QA402/wiki/QA40x-API (read 12 December 2026)
- [RC2] J. Mulcahy, REW help, "API" (port 4735 at localhost, not reachable from other machines; Swagger UI and
  `/doc.json`, `/doc.yaml`; blocking mode; subscriptions and result addresses; base64 of 32-bit floats; the Pro licence
  for automated sweeps). https://www.roomeqwizard.com/help/help_en-GB/html/api.html (read 12 December 2026)
- [RC3] SCPI Consortium, Standard Commands for Programmable Instruments, Volume 1: Syntax and Style, version 1999.0,
  May 1999, §4.1.1 "IEEE Mandated Commands", p. 4-1. https://www.ivifoundation.org/downloads/SCPI/scpi-99.pdf
- [RC4] The same, Volume 2: Command Reference, §9.2 `FORMat[:DATA]`, p. 9-2 (REAL: IEEE 754 numbers of 32 or 64 bits
  in a definite length block).
- [RC5] IVI Foundation, IVI-6.1: IVI High-Speed LAN Instrument Protocol (HiSLIP), revision 2.0, 23 April 2020: §2.2
  "HiSLIP Port Assignment", p. 8 (port 4880); p. 33 (the VISA device name beginning with "hislip", default "hislip0";
  vendor identifications assigned free of charge).
  https://www.ivifoundation.org/downloads/Protocol%20Specifications/IVI-6.1_HiSLIP-2.0-2020-04-23.pdf
- [RC6] LXI Consortium, "LXI Protocols" (the table of ports: mDNS 5353, HiSLIP 4880, VXI-11 111 "Builds upon Sun-RPC
  and port-mapper", scpi-raw 5025). https://lxistandard.org/lxi-protocols/ (read 12 December 2026)
- [RC7] LXI Consortium, "LXI Core Features" (every LXI device includes an IVI driver), "LXI Conformance" (membership
  first, PlugFests and test houses, the use of the name) and "How to Join" (yearly dues by class).
  https://lxistandard.org/lxi-core-features/, https://lxistandard.org/lxi-conformance/,
  https://lxistandard.org/about-lxi/how-to-join/ (read 12 December 2026)
- [RC8] Wikipedia, "High Speed LAN Instrument Protocol", sections "Features" and "Benefits" (two connections to port
  4880, overlapped and synchronized modes, device clear and service requests on the asynchronous channel, shared and
  exclusive locks); a secondary source. https://en.wikipedia.org/wiki/High_Speed_LAN_Instrument_Protocol
- [RC9] J. Breuer, scpi-parser, README (instrument-side SCPI parser, BSD 2-Clause licence, SCPI-99 "as much as
  possible", examples "not production ready"). https://github.com/j123b567/scpi-parser (read 12 December 2026)
- [RC10] PyVISA documentation, "VISA resource names" (`TCPIP::host::port::SOCKET`) and "Reading and writing values"
  (binary blocks in the IEEE convention by default). https://pyvisa.readthedocs.io/en/latest/introduction/names.html,
  https://pyvisa.readthedocs.io/en/latest/introduction/rvalues.html
- [N1] W. J. Riley, Handbook of Frequency Stability Analysis, NIST Special Publication 1065 (July 2008):
  Figure 3(a), p. 10 (the slopes of the Allan deviation for each kind of noise and for a drift); p. 12 (a $+\tau$
  slope at long $\tau$ as the sign of a linear frequency drift; the Hadamard deviation rejects it); Section 5.2.4,
  Eqs. (10) and (11), p. 16 (the overlapping Allan variance); Eq. (12), p. 17 (its chi-square distribution); Table 5,
  p. 40 (its degrees of freedom for each kind of noise); Section 6.2, p. 69 (single-sideband phase noise,
  $\mathcal{L}(f) = 10\log_{10}[\tfrac{1}{2}S_\varphi(f)]$); Section 7.1, Eq. (67), p. 73 (the Allan variance of
  power-law noise, $2\ln 2\,h_{-1}$ for flicker). https://tf.nist.gov/general/pdf/2220.pdf
