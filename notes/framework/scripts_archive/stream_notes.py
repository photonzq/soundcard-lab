"""Write file playback (SRC_STREAM) into the notes as built: framework_plan.md Section 48 (its opening and Section
48.2, which replaces the planned design) and interfaces.md Section 12 (the code-40 kind, code 47, and a new Section
12.1 with the playback ring, the page messages, the rows' fields and the routes). Each replaced text must occur once.
Run from the repository's root: python stream_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: expected one occurrence of:\n{a[:200]}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")


PLAN = "notes/framework/framework_plan.md"
plan = (ROOT / PLAN).read_text(encoding="utf-8")
start = plan.index("### 48.2 Planned design: streaming playback ring (`SRC_STREAM`) for long WAV files and clients")
end = plan.index("## 49. Loudspeaker Thiele")
old_482 = plan[start:end]

NEW_482 = r"""### 48.2 File playback from disk: a playback ring filled ahead by the gateway (`SRC_STREAM`)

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

"""

edit(PLAN, [
    ("## 48. Arbitrary waveforms: short tables and planned streaming playback",
     "## 48. Arbitrary waveforms: short tables and file playback from disk"),
    ("""2. **Long WAV / streaming playback (`SRC_STREAM` + playback ring, planned).** Multi-minute or multi-gigabyte mono and
   stereo WAV/RF64 files played from disk like an audio player (with play/pause, seek, loop, elapsed time and stereo
   routing), as well as real-time arbitrary streams generated by Python clients or replayed from the Files page's
   recordings.""",
     """2. **Long WAV / streaming playback (`SRC_STREAM` + playback ring, built).** Multi-minute or multi-gigabyte mono and
   stereo WAV/RF64 files and recordings played from disk like an audio player (with play/pause, seek, loop, elapsed
   time and each channel on its own outputs), two or more files kept sample-aligned, and a ring a client could fill."""),
    ("""Phase 1 (short tables) is built and verified below; Phase 2 (streaming playback ring) is designed in Section 48.2 so it
can be built cleanly without changing the short-table contract.""",
     """Both are built: the short tables in Section 48.1, the file playback in Section 48.2, which leaves the short-table
contract unchanged."""),
    (old_482, NEW_482),
])

IFACE = "notes/framework/interfaces.md"
edit(IFACE, [
    ("""| Maximum-length sequence | Period $2^m - 1$, values $\\pm$ amplitude, orders 2 to 20 | order, amplitude |

Still to come: a playback ring in shared memory that a client fills ahead of the play position, for Python functions,
one-liners and files.""",
     """| Maximum-length sequence | Period $2^m - 1$, values $\\pm$ amplitude, orders 2 to 20 | order, amplitude |
| Stream | Frames a client writes ahead into a playback ring (Section 12.1), one per output frame, up to 8 channels each on its own outputs; not a function of the index | the ring, each channel's outputs and gain, the ramp |"""),
    ("""11 pass-through and 12 control output with the arguments of Section 23.1, 13 arbitrary table `SRK_TABLE`)""",
     """11 pass-through and 12 control output with the arguments of Section 23.1, 13 arbitrary table `SRK_TABLE`, 14 file playback `SRK_STREAM` of Section 12.1: `args[1]` an overall gain (0 to 10), `args[5]` the ramp, `iargs[1]` the outputs the client means to use, `iargs[2]` the ring's number)"""),
    ("""Sources that own memory (periodic noise, multitone, maximum-length sequence, table, stepped sine) must be built
outside the render thread:""",
     """### 12.1 File playback from disk

A playback ring (framework plan, Section 48.2; `../../engine/src/playback.h`) carries frames that a client writes
ahead of the output, which the render thread plays one per output frame. The gateway uses it for files read from
disk; any client may make one.

| Code | Name | Arguments | Effect |
|---|---|---|---|
| 47 | `STREAM_OPEN` | target the source slot 0 to 7, `iargs[0]` the client's number for the ring ($> 0$), `text` the name of a mapping the client made | The engine opens the mapping, checks its header and stages it for the slot; results: the number, the capacity in frames, the channels. Refusals: "stream mapping not found", "not a playback mapping", "playback channels out of range", "playback capacity out of range", "playback mapping too small", "playback ring has no hold" |
| 40 | `SOURCE_SET`, kind 14 | `iargs[2]` the staged ring's number (0: whichever is staged), `args[1]` an overall gain up to 10 (+20 dB), `args[5]` the ramp (s; below 0 none), `iargs[1]` the outputs the client means to use | Starts a stream on the staged ring; refused with "no stream opened", "stream open mismatch" or "gain above +20 dB". A ring plays in one source only |

**The mapping.** A header of Table 96 of the plan (`PlaybackHeader`: magic `"SCMPLY01"`, version 1, `channels` 1 to
8, `capacity` a power of two from $2^{12}$ to $2^{22}$ frames, `sample_rate`, `data_offset`; the client's `command`,
`eof`, `flush_request`, `gain_bits[8]` and `out_mask[8]`; the render thread's `state`, `flush_done`, `underruns`,
`starved_frames` and `start_index`; and the ring's counts with its hold set), then `capacity` interleaved `float32`
frames. The client writes frames only into the room the render thread has freed (`ring_space` with the hold), sets each
channel's outputs and gain before code 47 and may change them at any block, writes 1 to `command` to pause and 0 to
play, raises `flush_request` for a seek and writes again only once `flush_done` equals it, and sets `eof` once every
frame has been written. The render thread fades a pause, a flush and a ring that runs low (fewer than a block and a ramp
of frames while `eof` is 0) with a raised cosine of the ramp's length (10 ms when the ramp is 0), resumes when the ring
holds a block, a ramp and 50 ms more, fades a changed gain or routing over one block, and ends the source once `eof` is
set and the ring is empty. A one-channel ring passes through the slot's streaming filter (Section 25); a ring of more
channels plays unfiltered.

**The Generator page's rows (`kind: "stream"`).** A row plays one channel of one file. Its fields in the `source`
message and in the state's `sources` are `stream_file` (a name in the data folder, or `"upload:<n>"`), `stream_channel`
(`"1"`, `"2"`, ... or `"mix"`), `stream_with` (the slot of the row it plays with, $-1$ to lead), `stream_rate_mode`
(`"resample"`, `"native"` or `"refuse"`, the leading row's counts), `stream_loop` (the leading row's), `gain_db` and
`ramp_ms`; `on: true` with `stream_pair: true` on a leading row playing the first channel of a file of two or more
channels gives the second channel a row of its own on the next output. The state adds `stream_label`, `stream_lead`,
`stream_state` (`"starting"`, `"playing"`, `"paused"`, `"buffering"`, `"seeking"`, `"ended"`, `"stopped"`),
`stream_position_s`, `stream_duration_s`, `stream_fill_s` (seconds read ahead), `stream_underruns`,
`stream_starved_frames`, `stream_paused`, `stream_error`, and for the row's file `stream_format`, `stream_file_rate`,
`stream_file_channels`, `stream_file_s` and `stream_note`. While a group plays the state is sent once a second, and
the page moves the position on between states. A row's `channels` and `gain_db` change while it plays; another
`stream_file`, `stream_channel` or `stream_with` restarts the group where it was; `on: false` stops the group on the
leading row and mutes another row. Bursts do not apply.

**The transport.** `{type: "stream", slot, action}` acts on the group of the row `slot`: `"pause"`, `"play"` (which
starts a stopped group at `position_s`), `"seek"` with `position_s` in seconds of the files, and `"loop"` with `loop`.
The answer is the leading row's message.

**Routes.** `GET /api/generator/files` gives each WAV/RF64 file's `rate`, `channels` and `duration_s` from its headers
(null if they cannot be read), and each recording's `duration_s`. `POST /api/generator/stream_upload?name=<file name>`
takes a WAV or RF64 file as the request's body, writes it to the system's temporary folder as it arrives, and answers
`{ok, file: "upload:<n>", label, format, channels, rate, duration_s}`, or `{ok: false, error}` with status 400; the
files are removed when the gateway stops.

Sources that own memory (periodic noise, multitone, maximum-length sequence, table, stepped sine) must be built
outside the render thread:"""),
])
print("framework_plan.md and interfaces.md edited")
