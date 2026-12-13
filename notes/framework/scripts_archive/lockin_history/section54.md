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
B_{\mathrm{csv}} = \bar L \times T f_{\mathrm{out}} , \qquad \bar L = 53.5\ \mathrm{B} \ \text{for one demodulator} , \tag{224}
$$

where $\bar L$ was measured by formatting 200 000 rows of a lock-in output of about 1 mFS with noise exactly as the
gateway formats them (the time, then X and Y as the shortest decimal of each 32-bit value widened to a 64-bit number,
which takes up to 20 characters). A history of 10 h of one demodulator is a CSV of $53.5 \times 3.6 \times 10^{6} =
1.9 \times 10^{8}$ B, 193 MB, and one of 1000 h is 19 GB. Figure 152 shows the four sizes against $T$. The files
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

The gateway program writes the history to segment files `seg-N.lkh` in a folder `lockin_history` of the data folder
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
`kept_in` in place of `kept_at_most`. The second pass writes the rows in pieces of about 1 MB, so that the gateway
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
| The values in the CSV | The 64-bit decimal of each 32-bit value, as the memory trace writes | The shortest decimal of the 32-bit value, about half the size |
| Clear CSV | The history behind Save CSV only (the user's choice) | The strip chart too |
