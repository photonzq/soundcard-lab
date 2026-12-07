# Framework plan for the sound-card measurement program

This plan fixes the structure that the first code will follow: which process owns what, which threads run in the
native engine, how a packet travels from the driver into the ring buffer, how the shared memory is laid out, how
commands reach the engine, what happens on every kind of error, how each part is checked, and in which order the parts
are built. Where a choice is still open, the plan lists the cases and what each implies, so that the choice can be made
when the part is written. Section 14 collects these open decisions, and Section 15 the parameters that are set in
software and can change at any time.

The plan rests on four requirements: no dead time in the capture, an interface that stays responsive whatever the
processing does, a short path from the converter to the display, and a licence that may be GPLv3, which allows ASIO
later. It describes the first version, in which a native engine captures and records while all processing runs in
Python, and it keeps the formats such that processing can later move into the engine without changing the interface.

## 1. The scope of the first version

The first version has to prove the part that cannot be repaired afterwards, the gapless capture with an exact sample
index, before any measurement is built on it. Its scope is therefore narrow:

- **Windows 10 and 11, WASAPI in exclusive mode.** A USB interface is reached through its maker's driver or, if the
  maker provides none, through the USB Audio 2.0 class driver `usbaudio2.sys` that Windows ships since Windows 10
  version 1703 [W10]. ASIO follows as a build option under the ASIO SDK's GPLv3 option [L1].
- **Any channel count and rate the interface offers in exclusive mode**, tested first with two channels at 192 kHz.
- **Lossless recording** of the raw stream, with a record of every packet.
- **All processing in Python** in its own process: spectra and averaged spectra (Welch), lock-in, frequency response,
  and the pulse processing of the multichannel analyser (MCA).
- **One interface**, a PySide6 window or a web page; which one is open (Section 14).

Not in the first version: Linux (ALSA), ASIO, native processing, remote access over the LAN, and several devices at
once. The playback of a stimulus enters with the loopback probe of Section 13.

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
| Capture | MMCSS task "Pro Audio" [W8; W9] | The loop of Section 4: take a packet, check its position, write samples and a block record, apply commands between packets | The WASAPI event, or a short sleep in the timer-driven mode | Allocate memory, take a lock, write a file or the console, wait for a reader |
| Recorder | Above normal | Read the ring with its own count and write the recording files in large chunks | File writes | Hold the capture back for longer than the ring allows (Section 4) |
| Control | Normal | Serve the client connections, turn each command into a fixed-size record for the thread that applies it, send replies | Client I/O, with time-outs | Block on a client that does not read |

The playback of a stimulus adds a render thread with the same rules as the capture thread, and native processing later
adds processing threads that read the ring like the recorder. The MMCSS call needs `avrt.h` and `Avrt.lib` from the
Windows SDK [W8]; Microsoft's own exclusive-mode example uses the task name "Pro Audio" [W9].

The capture thread's rules follow from its deadline. Memory is allocated once, when a stream is opened; the thread
reports what happens only through the event ring of Section 5, which the main thread writes into the text log; and
every count it publishes is a 64-bit atomic store with release ordering, so that another thread or process that loads
the count with acquire ordering also sees every sample written before it [C4].

## 4. The capture loop

Every guarantee of the program depends on this loop: if it misses a packet without noticing, every later reference
phase is wrong, and if it waits for anything other than the driver, it misses packets. Figure 2 shows the loop.

![Figure 2](figures/framework_capture_loop.png)

*Figure 2. The capture loop: the thread waits for the driver's event or polls a long buffer, takes a packet with its
device position, time stamp and flags, compares the position with its own 64-bit write count, writes samples and a
block record (after zeros and a gap record if samples are missing), publishes the count, and releases the packet. A
lost device ends the loop through the error path. Drawing: `scripts_archive/fig_framework.py`.*

**Waiting for data.** WASAPI offers two ways for a capture stream in exclusive mode, and the engine supports both,
chosen when the stream is opened (Table 3). In the event-driven mode the buffer duration must equal the device period,
and `IAudioClient::Initialize` then allocates two buffers of that duration [W3], so the thread has about one period to
respond. Outside the event-driven mode the buffer length is not tied to the period; Microsoft gives upper limits of
2 s and 5 s for an exclusive-mode buffer, which it states for what it calls push mode and pull mode [W3]. Whether a
particular driver grants a long buffer is one of the things the device lister of Section 13 measures.

*Table 3. The two ways of waiting for capture data; the choice is a setting of the stream (Section 15).*

| Mode | Buffer | Time the thread may be late | Latency added | Packet sizes |
|---|---|---|---|---|
| Event-driven | One device period, allocated twice [W3] | About one device period, a few milliseconds | One period | One period each |
| Timer-driven with a long buffer | Up to the limit the driver grants [W3] | The buffer length minus the poll interval | Up to one poll interval | Whatever has arrived since the last poll |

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
- If $0 < g \leq g_\mathrm{max}$, $g$ frames were lost in the driver. The thread writes $g$ zero frames and a block
  record marked as a gap, so that $w$ again equals the device's index, and then writes the packet. The limit
  $g_\mathrm{max}$ is a setting of at most $C - K$ frames (Section 15), since more zeros would only overwrite the whole
  ring.
- If $g > g_\mathrm{max}$, the thread records the gap's length in an event and starts a new session, as in the next
  case, instead of writing the zeros.
- If $g < 0$, the device position went backwards, which should not happen. The thread records a fault and starts a
  new session with a new offset $o_s$, such that the packet's index equals the current $w$; the index never goes back.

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
along with its own, so the ring simply overwrites its oldest samples. The prototype `../engine/src/ring.h` implements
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
| | State record | A sequence count (Eq. 8), the stream state, the stream generation and session numbers, the device and format, the counts of packets, gaps, gap frames, refused packets and flags, the recording's state and file name, the measured sample rate, the last error, the name of the current stream mapping, and the names of registered results mappings | Main thread only, at each heartbeat, from the counts that the other threads keep |
| | Event ring | Fixed 64-byte records with index, time, event code and arguments: gaps, refusals, faults, device loss and return, sessions, recording start and stop, marks, commands applied | Any engine thread; each record carries its own sequence number |
| Stream (one per opened stream) | Stream header | Generation number, channels, sample format, rate, ring capacity $C$, largest write $K$, block-ring capacity | Main thread, when the stream is opened |
| | Block records | One 32-byte record per packet (Table 5), with its own 64-bit count | Capture thread |
| | Sample ring | $C$ interleaved frames; the write count and the recorder's count, each on its own 64-byte line | Capture thread; the recorder's count by the recorder |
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

The transport and the message format are open (Table 10). In either case the engine accepts only clients on its own
computer; access over the LAN is a separate gateway later, with its own token. A Windows named pipe accepts remote
clients by default and rejects them only when created with `PIPE_REJECT_REMOTE_CLIENTS` [W13], so the engine sets
that flag if it uses a pipe.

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
| `src/ring.h` | Exists | Sample ring with 64-bit counts, refusal and gap filling; to gain a variant that works on memory supplied by the caller, so that it runs on the stream mapping |
| `src/nco.h` | Exists | 64-bit integer oscillator and the interpolated cosine table |
| `src/shm_layout.h` | Planned | The shared structures of Tables 4 to 6 with size and offset checks |
| `src/shm_win.cpp`, `.h` | Planned | Creating and opening named mappings on Windows |
| `src/seqlock.h` | Planned | The sequence-count update and read of Eq. (8) |
| `src/events.h` | Planned | The event ring |
| `src/wasapi_devices.cpp`, `.h` | Planned | Endpoints, formats in exclusive mode, device periods |
| `src/wasapi_stream.cpp`, `.h` | Planned | Opening, starting and stopping a stream, and the capture loop |
| `src/test_source.cpp`, `.h` | Planned | A source of synthetic packets with chosen gaps, flags and restarts, used in place of a device |
| `src/recorder.cpp`, `.h` | Planned | The recorder thread and the recording formats |
| `src/control.cpp`, `.h` | Planned | The control server and the command queue |
| `src/engine_main.cpp` | Planned | Start-up, threads, heartbeat, text log |
| `src/shm_access.cpp` | Planned | The helper library for Python: acquire load and release store of 64-bit counts |
| `tools/device_lister.cpp` | Planned | The device lister of step 2 (Section 13) |
| `checks/core_checks.cpp` | Exists | Ring and oscillator checks |
| `checks/layout_checks.cpp` | Planned | Prints and checks sizes and offsets of the shared structures |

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

Each engine thread that calls WASAPI initialises COM for itself. The native processing that comes later can use
pocketfft, a C++11 library under the 3-clause BSD licence [L2].

## 12. Checks

Each guarantee of Sections 4 and 5 needs a check that would fail if the guarantee broke, and most of them can run
without an audio interface thanks to the test source. Table 15 lists the checks, in the plain style of the existing
check runner: each prints its value, reference, error and tolerance.

*Table 15. The checks.*

| Check | What it shows | Runs |
|---|---|---|
| Core checks (exist) | Ring wrap-around, counts above $2^{32}$, gap filling, two threads, oscillator frequency, table error | Debug and AddressSanitizer builds [T1]; ThreadSanitizer build in WSL2 [T2; T3] |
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

*Figure 7. The order of work: build and core checks, device lister, capture probe, loopback probe and, as an option,
an ASIO host probe; from the capture probe the Python reader of the shared memory together with the control
connection, the measurements and the MCA in Python, then the interface and, last, native code for the settled
algorithms. Drawing:
`scripts_archive/fig_framework.py`.*

*Table 16. The milestones and when each is done.*

| Step | Content | Done when |
|---|---|---|
| 1. Build | Toolchain installed; core checks built in the debug and AddressSanitizer presets | All core checks pass in both |
| 2. Device lister | Every capture and render endpoint with identifier and name, the formats accepted in exclusive mode [W5], default and minimum periods [W4], and the longest buffer each waiting mode is granted [W3] | It describes the interfaces at hand, and the waiting mode for each is chosen (Table 3) |
| 3. Capture probe | Control and stream mappings, the capture thread, the recorder, the test source, the event ring and the text log, run from the command line | With the test source, a reader inside the engine finds every sample equal to its index and every injected fault where it was injected; the gapless run, the stalled-capture and the stalled-recorder checks pass |
| 4. Loopback probe | A render thread playing a stimulus from the 64-bit oscillator, recorded on both inputs | The loopback check passes; the offsets are written into the sidecar of every recording |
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
| Sample format in the ring and the recording | 32-bit float or 32-bit integer (Table 7) | Step 3 |
| Recording format | Three plain files, one RF64 file, or plain files converted on request (Table 8) | Step 3 |
| Recording across a new session (a device's return, a long gap or a fault) | Continue the same files with a session record, or start new files | Step 3 |
| Control transport | Named pipe or TCP on 127.0.0.1 (Table 10) | Step 5 |
| Message format | Fixed binary records or JSON lines (Table 10) | Step 5 |
| Noticing new data | Polling, event objects or notification messages (Table 11) | Step 5 |
| Configuration | Command-line arguments only, or a configuration file as well | Step 3 |
| Starting the engine | By hand, or started by the interface as a child process | Step 8 |
| Interface | PySide6 window or one web page | Step 8 |
| Names | Python package, engine executable, prefix of mapping and connection names | Step 3 |

## 15. Parameters set in software

These values are settings of the engine or the clients. They can change at any time, so the plan states their cases
and leaves the values to the time of building and testing (Table 18).

*Table 18. Parameters, their cases and their consequences.*

| Parameter | Cases | Consequence |
|---|---|---|
| Ring length $T_\mathrm{ring}$ | 2 s, 10 s, 60 s | 3.07, 15.36 or 92.16 MB at 1.536 MB/s (Eq. 2); how long the recorder and the readers may stall, and how far back a recording can start |
| Waiting mode | Event-driven, or timer-driven with a long buffer (Table 3) | How late the capture thread may be, against the latency added |
| Poll interval (timer-driven mode) | 1, 2 or 5 ms | Latency added, against wake-ups per second |
| Longest gap filled with zeros $g_\mathrm{max}$ | $C - K$, or a few seconds of frames | Up to it the index stays equal to the device's, with zeros in the ring and the recording; beyond it a new session starts (Section 4) |
| Block-ring size $N_b$ | From Eq. (6) | 512 KiB for 10 s at packets of 1 ms |
| Recorder chunk | 0.1 s or 1 s of data | 154 kB or 1.54 MB per write at 1.536 MB/s; fewer calls against more data not yet on disk |
| Recording piece length | None, 1 h, 10 min | One file per recording, or bounded file sizes and bounded loss from a damaged file |
| Heartbeat interval and time-out | 100 ms and 1 s, or 1 s and 5 s | How fast clients notice a stopped engine and how old the state record may be, against false alarms during a long pause of the client itself |
| Client poll interval | 5, 10 or 20 ms | Latency added to each result (Table 11) |
| Reopen attempts after device loss | On device notification only, or also at a fixed interval | Recovery when notifications are missed, against repeated attempts on a device that stays away |
| Result slots | Number and size per results mapping | Memory of the results mapping |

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
