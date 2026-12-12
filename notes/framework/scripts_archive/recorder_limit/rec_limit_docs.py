"""interfaces.md Section 15.5 and framework_plan.md Section 41.6: what a recording does when a write fails (a full disk,
or a file at its file system's size limit such as FAT32's 4 GiB - 1 byte), and the check of it on Linux. Run from the
repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/interfaces.md", [(
"""stream is reopened.

**Length, buffers and space.**""",
"""stream is reopened.

**A write that fails.** A full disk, or a file at its file system's size limit (FAT32 stops a file at $2^{32} - 1$
bytes, 3.1 h of a stereo stream at 48 kHz; exFAT, NTFS, ext4, btrfs and ZFS have no such limit for a recording), ends
that stream's recording: its writer stops, `ended` becomes `write error` and `error` the system's text (on Linux
`OSError: [Errno 27] File too large` at a size limit, `[Errno 28] No space left on device` on a full disk). The sample
file keeps the whole frames that reached it, cut back to the last whole frame, and the sidecar's `frames` and
`last_index` count exactly those, so that the file, the sidecar and an export agree; the export of such a recording
works as of any other. A stream of the same recorder that has not failed goes on, the process exits when its last
stream has ended, and the engine, the gateway and other recorders are not affected (plan Section 41.6). A WAV is not
written during a recording, only by an export afterwards, which chooses RF64 past the WAV's limit.

**Length, buffers and space.**""")])

patch("notes/framework/framework_plan.md", [(
"""**What this run does not cover.** Shared mode through PipeWire, Windows, an HDF5 export, a disk that stalls, and a page
kept open during the recording were not part of it.
""",
"""**What this run does not cover.** Shared mode through PipeWire, Windows, an HDF5 export, a disk that stalls, and a page
kept open during the recording were not part of it.

### 41.6 A file that reaches its file system's limit

The three hours fit on the test machine's disks, which set no limit to a file's size. A FAT32 drive does: it refuses to
grow a file past $2^{32} - 1 = 4\\,294\\,967\\,295$ bytes, and the write fails with the error `EFBIG`, "File too large".
At the rate of one stereo stream at 48 kHz, $4 \\times 2 \\times 48\\,000 = 384\\,000$ B/s, a sample file reaches it after

$$\\frac{4\\,294\\,967\\,295\\ \\mathrm{B}}{384\\,000\\ \\mathrm{B/s}} = 11\\,185\\ \\mathrm{s} = 3.1\\ \\mathrm{h},$$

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
""")])
