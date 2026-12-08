"""interfaces.md (Sections 1, 8, 8.2, 15.5) and frontend/README.md: the Files page, the data folder, snapshots,
the CSV downloads of the results, and the Record panel's move to the Files page."""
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


edit("notes/framework/interfaces.md", [
    ("""`plot.js`, the drawing both pages share, and the Record panel `record.js`) and the front end's checks.""",
     """`plot.js`, the drawing both pages share, the Files page `files.html` and `files.js`, the Record panel `record.js`
and the Snapshot buttons' `save.js`) and the front end's checks."""),
    ("""`frontend/web` at `/static/`, the page at `/`, the generator page at `/generator` (Section 8.1), the lock-in page at
`/lockin` (Section 16.5), the accent colours at""",
     """`frontend/web` at `/static/`, the page at `/`, the generator page at `/generator` (Section 8.1), the Files page at
`/files` and its downloads under `/api/` (Section 8.2), the lock-in page at `/lockin` (Section 16.5), the accent
colours at"""),
    ("""| `preview` | the generator page's preview of the output (Section 8.1):""",
     """| `files` | the Files page (Section 8.2), `action`: `snapshot` (take one now), `save` or `discard` with `id` (a snapshot of the history), `save_all`, `options` with `autosave` (true: each snapshot is saved to the data folder when taken) and `formats` (a list of `csv` and `hdf5`), `delete_recording` or `delete_snapshot` with `name`. The gateway answers in `state`, field `files`: `items` (the history, newest first: `id`, `name`, `time_utc`, `saved`, the folder or null, `traces` with `key`, `title`, `points`), `autosave`, `formats`, `hdf5` (true where the gateway has h5py), `available` (the traces that `/api/trace` can give now), `message`, `level` |
| `preview` | the generator page's preview of the output (Section 8.1):"""),
    ("""## 9. Colours and fonts of the page""",
     """### 8.2 The Files page and the data folder

The Files page, `frontend/web/files.html` with `files.js`, holds what is kept on disk, after Zurich Instruments'
LabOne: its plots' Save CSV icon, its tools' history lists with Save All and Save Selected, and its File Manager tab,
which downloads files of the data folder through the browser ([L1], [L2]). The gateway's side is
`frontend/scm_client/filesweb.py` with `datafiles.py`.

- **The data folder** is the recorder's folder (Section 15.5; `soundcard-recordings` in the user's home folder unless
  the Record panel names another). Recordings lie at its top level as the recorder writes them, snapshots in
  `snapshots/NAME/`. Nothing outside it is listed, read or deleted: every name a page sends is matched against these
  patterns (letters, digits, dots, hyphens and underscores) and resolved inside the folder.
- **Record** is the panel of Section 15.5, moved here from the main page; on this page it leaves the folder's list to
  the page.
- **Snapshots.** A snapshot keeps every result the gateway has at that moment, as traces: the scope's samples (the
  input frames of the trace shown, at full rate, with the time from the trigger), the spectrum (dBFS, with a cross
  row if on), the measurements, the generator page's preview (the output's trace and spectrum) while it is open, the
  frequency response, and the lock-in's snapshot; with the whole `state` message except the events as its settings.
  The newest 20 stay in a history in the gateway's memory; each is saved to the data folder when taken (by default)
  or later with Save, as `settings.json` (the time, the names of the traces, the formats and the settings), one CSV
  per trace and, where h5py is installed, `snapshot.h5`. The Snapshot buttons on the main page and the generator page
  (`save.js`) take one with `POST /api/snapshot`, which answers `message` and `level`.
- **A trace as CSV**: comment lines beginning with `#` (the trace's title, its unit, and an `info` line holding as JSON
  what it was made with), one header line, then one line per point: `time_s` or `frequency_hz` followed by a column
  per channel (`ch1`, `ch2`, … for the input, `out1`, … for the output, `cross`); a table (measurements, frequency
  response, lock-in) has its own columns. An empty field is a value that does not exist.
- **The HDF5 file** has the settings as JSON in the root's attribute `settings_json`, `name` and `time_utc`, and one
  group per trace with the datasets `x` (s or Hz, attribute `x_unit`) and `values` (rows × points, the rows named by
  the attribute `columns` as JSON), or for a table a text dataset `rows` (JSON); `title`, `unit` and `info_json` are
  attributes of the group. LabOne reads its own HDF5 files back into its history; loading ours back is not offered.

The HTTP routes, all answering 404 for a name that is not there:

| Route | Answer |
|---|---|
| `GET /api/files` | The data folder: `dir`, `recordings` (newest first: `name`, `files` with `file` and `bytes`, `bytes`, `running`, `streams` with `stream`, `sidecar`, `phase`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, `ended`, `device`, `started_utc`), `snapshots` (`name`, `time_utc`, `files`, `traces`), `hdf5` |
| `GET /api/trace/KEY.csv` | The current result KEY (`scope`, `spectrum`, `measurements`, `out_scope`, `out_spectrum`, `fra`, `lockin`) as CSV, as a download; the plots' Save CSV links |
| `GET /api/download/PATH` | A file of the data folder, `PATH` being its name or `snapshots/NAME/FILE` |
| `GET /api/zip/recording/NAME`, `GET /api/zip/snapshot/NAME` | A zip of a recording's files or of a snapshot's folder, stored without compression and written while it is sent, so a large recording is neither held in memory nor copied on disk |
| `GET /api/wav/NAME_STREAM.json` | A finished recording's stream as WAV (RF64 past 4 GB), exported beside the recording first if it has not been |
| `POST /api/snapshot` | Takes a snapshot, as the `files` message's `snapshot` |

Delete asks first in the page and removes the files from the disk; a recording that runs is not deleted. Checks:
`frontend/checks/files_check.py` (the routes with aiohttp's test server and a gateway whose loop is not started,
synthetic results and a stand-in recording: the CSVs against the signals, a snapshot's CSV and HDF5 files, the zips
read back, the WAV, names that would leave the folder, Delete).

## 9. Colours and fonts of the page"""),
    ("""**The gateway and the page** (their owner, Section 1). The Record panel on the main page (`frontend/web/record.js`)""",
     """**The gateway and the page** (their owner, Section 1). The Record panel on the Files page (`frontend/web/record.js`,
Section 8.2)"""),
    ("""- [U10] Microsoft, WinUI""",
     """- [L1] Zurich Instruments, MFLI User Manual, "Saving and Loading Data": the plots' Save CSV icon, the History
  sub-tab (the last 100 measurements, Save All, Save Sel, loading HDF5 back), autosave, the file formats.
  https://docs.zhinst.com/mfli_user_manual/functional_description/saving_data.html
- [L2] Zurich Instruments, MFIA User Manual, "File Manager Tab": a directory tree, the files of a folder and the
  content of one, with New Folder, Rename, Delete, Copy, Cut, Paste, Upload and Download.
  https://docs.zhinst.com/mfia_user_manual/functional_description/file_manager.html
- [U10] Microsoft, WinUI"""),
])

edit("frontend/README.md", [
    ("""- **Record**: starts the recorder (`frontend/recorder/record.py`, a process of its own that outlives the gateway)
  for the input, the output or both, until stopped or for a set time, from up to the ring's length before the start,
  into a folder; lists the recordings that run with their length so far, missed frames and queue and a Stop button
  each, and the newest finished recordings of the folder with an Export button (WAV or, past 4 GB, RF64). The settings
  sit in a folded box whose summary states them. The panel is `record.js`, with its own connection to the gateway.
""", """- **Save CSV and Snapshot**: each plot's Save CSV link downloads its current result with its settings (the scope as
  the input's samples of the trace shown, at full rate); Snapshot, in the Display panel, keeps every result with all
  settings, listed on the Files page.
"""),
    ("""## The generator page
""", """## The Files page

`http://127.0.0.1:8765/files`, linked from the main page's header, holds what is kept on disk, after Zurich
Instruments' LabOne (its plots' Save CSV, its history lists and its File Manager; `notes/framework/interfaces.md`,
Section 8.2).

- **Record**: starts the recorder (`frontend/recorder/record.py`, a process of its own that outlives the gateway) for
  the input, the output or both, until stopped or for a set time, from up to the ring's length before the start, into
  the data folder; lists the recordings that run with their length so far, missed frames and queue and a Stop button
  each. The settings sit in a folded box whose summary states them.
- **Snapshots**: Take a snapshot keeps every result with all settings; the newest 20 stay in a list with Save and
  Discard, and each is saved to the data folder at once unless that is switched off, as CSV files with the settings as
  JSON and one HDF5 file.
- **Current results as CSV**: a link for each result the gateway has now.
- **Data folder**: the recordings (per stream its length, rate and channels, a WAV link that exports first if needed,
  a zip of the raw files, Delete) and the saved snapshots (each file, a zip, Delete). Downloads go to the browser's
  download folder, so the page can be used from another computer of the network if the gateway listens there. Delete
  asks first and removes the files from the disk.

## The generator page
"""),
    ("""`gateway_send_check.py`, `recordings_check.py`, `record_page_check.js` |""",
     """`gateway_send_check.py`, `recordings_check.py`, `record_page_check.js`, `files_check.py` |"""),
    ("""```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\recordings_check.py
```
""", """```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\files_check.py
```

checks the Files page's gateway side without the engine: the CSV of each result against synthetic signals, snapshots
in CSV and HDF5 read back, the history's Save and Discard, the folder's listing, the zips of a recording and of a
snapshot read back, the WAV export on download, names that would leave the data folder, and Delete.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\recordings_check.py
```
"""),
])
