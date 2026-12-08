"""The Meters toolbar's Snapshot button and Save CSV link in notes/framework/interfaces.md (Section 19.4) and
frontend/README.md. Hash-guarded; keeps CRLF. Run from the repository root."""
import hashlib
import pathlib


def edit(path, expect, edits):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    h = hashlib.sha256(raw).hexdigest()[:16]
    assert h == expect, f"{path} changed since it was read: {h}"
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        assert t.count(old) == 1, (path, old[:70])
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    out = t.encode("utf-8")
    p.write_bytes(out)
    print(path, "written; sha", hashlib.sha256(out).hexdigest()[:16])


edit(r"notes\framework\interfaces.md", "3a44c8c788add8f1", [
    ('peak to peak and peak frequency of channel 1), and "Reset Leq and holds" sends code 81.\n',
     'peak to peak and peak frequency of channel 1), and "Reset Leq and holds" sends code 81. The toolbar also holds the\n'
     'pages\' common Snapshot button (`save.js`, Section 8.2), which keeps every result the gateway has, the meters\n'
     'included, and a Save CSV link to `/api/trace/meters.csv`, the newest interval as a table with a row per quantity\n'
     'and a column per input channel.\n'),
])
edit(r"frontend\README.md", "7ee6a9a164ed5ec3", [
    ("  panels (RMS, LAF, peak to peak and peak frequency of channel 1), and a line with the channels, the interval and the\n"
     "  time Leq has integrated.\n",
     "  panels (RMS, LAF, peak to peak and peak frequency of channel 1), Snapshot (every result, listed on the Files page),\n"
     "  Save CSV (the meters' newest interval, a column per input channel), and a line with the channels, the interval and\n"
     "  the time Leq has integrated.\n"),
])
