"""interfaces.md (Sections 8, 8.2 and 15.5) and frontend/README.md: a recording's length, buffers and space, the size
estimate and limit at the start, and the export formats (WAV, HDF5)."""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:80])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


LENGTH = r"""**Length, buffers and space.** A recording has no length limit of its own: without `--seconds` it runs until it is
stopped, and its memory does not grow with its length, because the recorder writes what it copies. Two buffers lie in
the path, and they decide only how long a stall may last before frames are lost:

1. The engine's ring holds the newest $T_\mathrm{ring}$ of the stream (10 s by default, the engine's `--ring-seconds`).
   The recorder copies the new frames every 30 ms (`--poll-ms`), so the ring has to bridge only the time between two
   copies. It takes $4\,n f_s T_\mathrm{ring}$ bytes for $n$ channels at the sample rate $f_s$, for a stereo stream at
   48 kHz $4 \times 2 \times 48\,000 \times 10 = 3.84$ MB, the same however long the recording.
2. The recorder's queue, between the copy and the thread that writes to disk, holds at most $T_q = 60$ s
   (`--queue-seconds`), $4 \times 2 \times 48\,000 \times 60 = 23$ MB for the same stream. It fills only while the disk
   does not keep up; the Record panel shows how much of it is in use.

A disk that stalls is bridged for about $T_q + T_\mathrm{ring} - K/f_s - 0.1$ s, with $K$ the largest write of the
stream (the recorder keeps a tenth of a second of margin in the ring): some 70 s with the defaults. A recorder that
stalls itself, such as a frozen process, is bridged only by the ring. Frames lost beyond that are written as zeros
and listed in the sidecar's `missed`, so the recording's time line never shifts. A recording also ends by itself when
the engine stops or the stream is reopened (`ended` in its sidecar).

What bounds a recording is the disk. The streams chosen write

$$R = \sum_s \left(4\,n_s f_s + 32 \times 100\right)\ \mathrm{B/s},$$

4-byte samples of the $n_s$ channels of stream $s$ at its rate $f_s$, and a 32-byte block record per packet, taken as
one every 10 ms. For one stereo stream at 48 kHz, $R = 4 \times 2 \times 48\,000 + 3200 = 387\,200$ B/s, 1.39 GB per
hour; the input and the output together write twice that. The WAV export holds at most $2^{32}$ bytes of samples, so
for longer recordings it writes RF64 instead, after

$$T_\mathrm{WAV} = \frac{2^{32}\ \mathrm{B}}{4\,n f_s} = \frac{4\,294\,967\,296}{4 \times 2 \times 48\,000}\ \mathrm{s} = 11\,185\ \mathrm{s}
\approx 3.1\ \mathrm{h}$$

for a stereo stream at 48 kHz (1.55 h at 96 kHz, 47 min at 192 kHz).

**Before a start.** The gateway (`frontend/scm_client/recordings.py`) estimates, for the streams chosen, $R$ from their
rates and channels in the engine's state, reads the free space $F$ of the folder's disk, and the Record panel shows
$R$, $F$ and $F/R$, how long the space lasts; with a length or a size limit, also the recording's size $R\,T$. A size
limit $S$ (in GB of $10^9$ bytes) becomes the length

$$T = \min\left(T_\mathrm{set},\ \frac{S}{R}\right),$$

passed to the recorder as `--seconds`, so that it stops by itself and ends `complete`; for example $S = 1$ GB at
$R = 387\,200$ B/s gives $T = 10^9 / 387\,200 = 2583$ s, 43 min. The limit counts the samples and the block records;
the sidecar, the log and the status file add a few kilobytes. A recording with a length or a limit whose size, twice
that when an export is chosen, exceeds $F$ is not started, and the panel says how much it would need. A recording
without either starts, and the estimate says how long the space lasts.

**Formats.** The recorder always writes the raw files: the 32-bit float samples as they came (`.f32`), the block
records and the sidecar. Nothing is converted while recording, so a recording that is cut off is still readable with
its exact indices. When a recording started from the page ends, the gateway exports it if that was chosen at its
start, while the gateway runs: as WAV, 32-bit float (`WAVE_FORMAT_IEEE_FLOAT`, RF64 past $2^{32}$ bytes;
`recorder/export.py`), or as HDF5 (`scm_client.datafiles.export_hdf5`): the dataset `samples` (frames × channels,
float32, full scale = 1, with the attributes `sample_rate`, `first_index` and `unit`), `blocks` (the block records,
with the fields `first_index`, `device_position`, `qpc_100ns`, `frames`, `flags`), `missed` (first index and frames of
each span filled with zeros), and the sidecar as the root's attribute `sidecar_json`. The HDF5 file is written under
`.h5.tmp` and renamed when complete. Without a running gateway, or for a recording started elsewhere, the Files page's
WAV and HDF5 links export when they are used. Either export needs as much space again as the samples.

**The gateway and the page** (their owner, Section 1)."""

edit("notes/framework/interfaces.md", [
    ("""**The gateway and the page** (their owner, Section 1).""", LENGTH),
    ("""| `record` | the recorder (Section 15.5): `streams` (`input`, `output` or `input,output`), `seconds` (the length; null: until stopped), `pre` (s before the start, 0 to 3600), `dir` (the folder), and then `action`:""",
     """| `record` | the recorder (Section 15.5): `streams` (`input`, `output` or `input,output`), `seconds` (the length; null: until stopped), `pre` (s before the start, 0 to 3600), `dir` (the folder), `limit_gb` (a size limit in GB of $10^9$ bytes, turned into the length; null: none), `export` (`none`, `wav` or `h5`: what the gateway also writes when the recording ends), and then `action`:"""),
    ("""`message` and `level` (`ok` or `error`), `default_dir` |""",
     """`message` and `level` (`ok` or `error`), `default_dir`, `estimate` (`bytes_per_s`, the data rate $R$ of the streams chosen or null while one is not open; `streams`, per stream `rate`, `channels`, `bytes_per_s`; `free_bytes` of the folder's disk; `free_seconds`; `seconds` and `bytes` of the recording when a length or a limit bounds it; `limit_seconds`), `hdf5` (true where the gateway has h5py), `exports` (per recorder process started here, the format it is exported in when it ends) |"""),
    ("""| `GET /api/wav/NAME_STREAM.json` |""",
     """| `GET /api/h5/NAME_STREAM.json` | A finished recording's stream as HDF5 (Section 15.5), exported beside the recording first if it has not been |
| `GET /api/wav/NAME_STREAM.json` |"""),
])

edit("frontend/README.md", [
    ("""  the input, the output or both, until stopped or for a set time, from up to the ring's length before the start, into
  the data folder;""",
     """  the input, the output or both, until stopped or for a set time, from up to the ring's length before the start, into
  the data folder, optionally up to a size; before the start it shows the data rate, the size, the free space and how
  long it lasts, and a recording that would not fit is not started; when a recording ends it can also be saved as WAV
  or HDF5;"""),
    ("""  a zip of the raw files, Delete)""",
     """  an HDF5 link that exports first if needed, a zip of the raw files, Delete)"""),
])
