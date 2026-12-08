"""interfaces.md (Sections 1, 8, 15.5) and frontend/README.md: the Record panel and the gateway's side of the recorder."""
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
    print(f"{rel}: {len(pairs)} edits", "CRLF" if crlf else "LF")


edit("notes/framework/interfaces.md", [
    ("""`plot.js`, the drawing both pages share) and the front end's checks.""",
     """`plot.js`, the drawing both pages share, and the Record panel `record.js`) and the front end's checks."""),
    ("""| `preview` | the generator page's preview of the output (Section 8.1):""",
     """| `record` | the recorder (Section 15.5): `streams` (`input`, `output` or `input,output`), `seconds` (the length; null: until stopped), `pre` (s before the start, 0 to 3600), `dir` (the folder), and then `action`: `start` with `name` (letters, digits, dots, hyphens and underscores; empty: `rec-` and the date and time), `stop` or `forget` with `pid`, `export` with `file` (a finished sidecar's file name in `dir`) and `format` (`auto`, `wav` or `rf64`); without `action` the settings are only stored. The gateway answers in `state`, field `record`: `settings` (the four above), `running` (per recorder in the status folder: `pid`, `name`, `dir`, `alive`, false for a status file left by a process that no longer runs, and `streams` with the status fields of Section 15.5 and `seconds`), `starting` (names not registered yet), `finished` (the newest 12 finished sidecars in `dir`: `file`, `name`, `stream`, `device`, `started_utc`, `sample_rate`, `channels`, `frames`, `seconds`, `frames_missed`, `ended`, `error`, `exported`, the WAV's name or null, `exporting`), `message` and `level` (`ok` or `error`), `default_dir` |
| `preview` | the generator page's preview of the output (Section 8.1):"""),
    ("""**Requested of the gateway and the page** (their owner, Section 1): a Record control on the page that starts
`record.py` with the streams, the length, the time before the start and the folder; a list of the running recordings
read from the status folder, with each one's frames, misses, queue and a Stop button that sets its event; and the
finished recordings' sidecars, with an Export button that runs `export.py`. A start at a scope trigger or at a set
time, and a stop at an index, need an option for a first index or a stop index per stream, which the recorder will
gain when the gateway asks for it here. Check: a recording started and stopped from the page has the same files and
sidecar as one started from a terminal, and `frontend/recorder/recorder_live_check.py` passes.""",
     """**The gateway and the page** (their owner, Section 1). The Record panel on the main page (`frontend/web/record.js`)
and the gateway's `frontend/scm_client/recordings.py` offer what this section asked for, with the `record` message of
Section 8:

- **Start.** Record starts `record.py` with the streams, the length (or until stopped), the time before the start, the
  folder and a name. The gateway starts it detached, in a process group of its own and without a console window, with
  the recorder's printed lines in `DIR/NAME.log`, so the recording outlives the gateway. Within 4 s it reports whether
  the recorder registered in the status folder or why it ended (the log's last line).
- **Running.** The list is read from the status folder, at most twice a second: each recording's length so far,
  missed frames and queue per stream, and a Stop button that sets its named event. A status file whose process no
  longer runs is shown with a Forget button, which removes that file.
- **Finished.** The newest 12 sidecars with phase `ended` in the folder, each with an Export button that runs the
  export of `export.py` in the gateway (format `auto`). The page names a sidecar by its file name only, which must
  lie in the folder listed and be finished.

The panel keeps its own WebSocket and reads only `state`, so any page can hold it. The gateway listens on 127.0.0.1
only (Section 8); the page's settings reach `record.py` as separate arguments, never through a shell. A start at a
scope trigger or at a set time, and a stop at an index, need an option for a first index or a stop index per stream,
which the recorder will gain when the gateway asks for it here. Checks: `frontend/checks/recordings_check.py` (the
gateway's side with stand-in recorder scripts and stand-in status files, no engine) and `record_page_check.js` (the
panel in Node). Still to run against an engine of layout version 5: a recording started and stopped from the page
compared with one started from a terminal (the same files and sidecar), and
`frontend/recorder/recorder_live_check.py`."""),
])

edit("frontend/README.md", [
    ("""- **Engine and events**:""",
     """- **Record**: starts the recorder (`frontend/recorder/record.py`, a process of its own that outlives the gateway)
  for the input, the output or both, until stopped or for a set time, from up to the ring's length before the start,
  into a folder; lists the recordings that run with their length so far, missed frames and queue and a Stop button
  each, and the newest finished recordings of the folder with an Export button (WAV or, past 4 GB, RF64). The settings
  sit in a folded box whose summary states them. The panel is `record.js`, with its own connection to the gateway.
- **Engine and events**:"""),
    ("""```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\gateway_send_check.py
```
""", """```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\gateway_send_check.py
```
"""),
    ("""checks the gateway's sending with stand-in pages:""",
     """checks the gateway's sending with stand-in pages:"""),
    ("""`generator_page_check.js`, `generator_render_check.py`, `gateway_send_check.py` |""",
     """`generator_page_check.js`, `generator_render_check.py`, `gateway_send_check.py`, `recordings_check.py`, `record_page_check.js` |"""),
    ("""other pages, misses only its own messages, and is given up after the send timeout.
""", """other pages, misses only its own messages, and is given up after the send timeout.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\recordings_check.py
```

checks the gateway's side of the recorder without the engine: the running list from stand-in status files (and one
left by a process that ended), Stop through the named event, Forget, the finished list and its export to WAV, the names
the page may send, and starting stand-in recorder scripts, one that registers and one that fails with its reason.

```powershell
node frontend\\checks\\record_page_check.js
```

runs `record.js` in Node with stand-ins and checks the messages its controls send, the fields shown for each length,
the lists of running and finished recordings, and the error line.
"""),
])
