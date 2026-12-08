"""Adds the Meters page and its checks to frontend/README.md. Hash-guarded; keeps CRLF."""
import hashlib
import pathlib

P = pathlib.Path(r"frontend\README.md")
EXPECT = "dae7d030a3f78840"

raw = P.read_bytes()
h = hashlib.sha256(raw).hexdigest()[:16]
assert h == EXPECT, f"README.md changed since it was read: {h}"
t = raw.decode("utf-8").replace("\r\n", "\n")

edits = [
    ("and the generator page `generator.html` with `generator.js` |",
     "the generator page `generator.html` with `generator.js`, and the Meters page `meters.html` with `meters.js` |"),
    ("`header_check.js`, `pages_header_check.py` |",
     "`header_check.js`, `pages_header_check.py`, `meters_page_check.js`, `meters_page_render_check.py` |"),
]
for old, new in edits:
    assert t.count(old) == 1, old
    t = t.replace(old, new)

SECTION = """## The Meters page

`http://127.0.0.1:8765/meters`, linked from every page's header, shows readings as small panels in a grid
(`notes/framework/interfaces.md`, Section 19). The engine computes the meters on every frame of every input channel
and publishes one row per channel at each update interval; the gateway forwards them.

- **Panels**: each shows one reading of one channel in a large number with its unit. The gear button opens its
  settings (channel, unit, the weighting and time weighting of a sound level, digits, a line of the recent history),
  the cross closes it, and dragging moves it. The layout and the interval are kept by the browser.
- **Readings**: RMS and AC RMS (dBFS, a full-scale sine reading 0 dBFS, or FS), DC, maximum, minimum, peak to peak,
  peak and peak hold, crest factor, and the sound level with A, C or Z weighting and Fast, Slow, Leq or the largest
  Fast level, all from the engine; the peak frequency, THD, THD+N, SNR and the frequency from crossings from the
  gateway's measurements, which follow the main page's spectrum and scope settings.
- **Toolbar**: Add meter (channel and reading), the update interval (50 ms to 1 s), Reset Leq and holds, Default
  panels (RMS, LAF, peak to peak and peak frequency of channel 1), and a line with the channels, the interval and the
  time Leq has integrated.

The levels are in dB relative to full scale until a calibration exists. The A and C filters follow the analytic
curves within 0.7 dB up to 12.5 kHz at 48 kHz and within 0.16 dB at 96 kHz; at 48 kHz they read 3 dB low at 16 kHz.

## Checks
"""
assert t.count("\n## Checks\n") == 1
t = t.replace("\n## Checks\n", "\n" + SECTION, 1)

CHECKS_ANCHOR = """```powershell
node frontend\\checks\\record_page_check.js
```

runs `record.js` in Node with stand-ins and checks the messages its controls send, the fields shown for each length,
the lists of running and finished recordings, and the error line.
"""
CHECKS_NEW = CHECKS_ANCHOR + """
```powershell
node frontend\\checks\\meters_page_check.js
```

runs `plot.js` and `meters.js` in Node against a stand-in document and checks the default panels, the messages the
page sends, each reading and unit against the meters and readout messages it is fed, adding, setting, closing and
moving panels, the history line, and the layout restored after a reload.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\meters_page_render_check.py --silent
```

starts the engine (input only) and the gateway, opens the Meters page in a headless Edge, and checks that the meters
arrive at the interval set and advance with the capture, that each channel's values agree with one another, that a
panel shows the newest value as the page formats it, that a new interval and a reset reach the engine, and that no
JavaScript error occurs; it saves screenshots. Nothing is played.
"""
assert t.count(CHECKS_ANCHOR) == 1
t = t.replace(CHECKS_ANCHOR, CHECKS_NEW)

out = t.replace("\n", "\r\n").encode("utf-8")
P.write_bytes(out)
print("written; sha", hashlib.sha256(out).hexdigest()[:16])
