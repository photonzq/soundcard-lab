"""The Meters page's trend plot in the notes: notes/framework/interfaces.md (Section 19.4),
notes/framework/framework_plan.md (Section 23: the page, Figure 37, the checks, Tables 41 and 42) and
frontend/README.md (the Meters page and its checks). Hash-guarded; keeps CRLF. Run from the repository root."""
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


edit(r"notes\framework\interfaces.md", "593f57a0831c1047", [
    ("runs the script in Node against a stand-in document; `meters_page_render_check.py` runs the page in a headless Edge\n"
     "against the engine and the gateway.\n",
     "runs the script in Node against a stand-in document; `meters_page_render_check.py` runs the page in a headless Edge\n"
     "against the engine and the gateway.\n"
     "\n"
     "The bottom of the page holds a trend plot in a folding box: chosen readings as traces against time. A trace is added\n"
     "from the box's own controls (channel, reading, the weighting and time weighting of a sound level, unit) or with a\n"
     "panel's \"Add to trend\" button, and removed with the cross beside its name. The plot takes at most six traces, in\n"
     "the six colours of Section 9 (`--ch1` to `--ch4`, `--cross` and `--marker`), on at most two vertical axes, one per\n"
     "unit, the first unit's on the left; it refuses a trace that would need a third unit, a seventh trace, or one already\n"
     "plotted, and says why. Each trace keeps the values of the last hour, stamped with the browser's clock when their\n"
     "message arrived: the engine's readings once per meters message, those from `readout` five times a second, whether\n"
     "or not the main page's traces have moved on. The plot shows the last 30 s, 1 min, 5 min, 15 min or 1 h; where\n"
     "several values fall in one pixel column it draws their lowest and highest, and a missing value leaves a gap. Clear\n"
     "empties the traces; Save CSV writes every value as a file from the browser, one row per value in time order\n"
     "(`time_utc`, `seconds` from the first value, the trace in words, `value`, `unit`). The traces and the span are kept\n"
     "with the panels in local storage, the values are not. With nothing stored, the plot shows the rms value and\n"
     "$L_\\mathrm{AF}$ of channel 1.\n"),
])

edit(r"notes\framework\framework_plan.md", "b7a27ef10c0c8bd1", [
    ("follow the main page's settings. The interface note's Section 19 gives",
     "follow the main page's settings. At the bottom of the page, a trend plot draws chosen readings against time: up to\n"
     "six traces, added from its own controls or with a panel's \"Add to trend\" button and removed with a cross, on at\n"
     "most two vertical axes, one per unit, over the last 30 s to 1 h; it keeps an hour of values per trace in the browser\n"
     "and saves them as CSV on request. The interface note's Section 19 gives"),
    ("*Figure 37. The Meters page in a headless Edge against the engine, with this computer's microphone on its input: the\n"
     "four default panels ($L_\\mathrm{AF}$ titled \"LAF\" as on a sound level meter) with the history line on the first two,\n"
     "and a fifth panel with its settings open. Screenshot from `frontend/checks/meters_page_render_check.py`.*",
     "*Figure 37. The Meters page in a headless Edge against the engine, with this computer's microphone on its input: the\n"
     "four default panels ($L_\\mathrm{AF}$ titled \"LAF\" as on a sound level meter) with the history line on the first two,\n"
     "a fifth panel with its settings open, and the trend plot with the rms value and $L_\\mathrm{AF}$ of channel 1 on the\n"
     "left axis (dBFS) and the peak frequency on the right (Hz), over the last minute. Screenshot from\n"
     "`frontend/checks/meters_page_render_check.py`.*"),
    ("`frontend/checks/meters_page_check.js` (47 checks: the default panels, the messages sent, each reading and unit, adding,\n"
     "setting, closing and moving panels, the history line and the layout after a reload).",
     "`frontend/checks/meters_page_check.js` (78 checks: the default panels, the messages sent, each reading and unit, adding,\n"
     "setting, closing and moving panels, the history line, the trend plot's traces, axes, limits, CSV and the hour it\n"
     "keeps, with the page's clock set by the check, and the layout after a reload)."),
    ("a 500 ms interval and a reset reached the engine, and no JavaScript error occurred.",
     "a 500 ms interval and a reset reached the engine, the trend plot's two default traces filled (their newest value\n"
     "equal to the newest meters message's) and a panel's button added a third, drawn on the canvas, and no JavaScript\n"
     "error occurred."),
    ("Table 41 lists what is not built, and Table 42 the one setting fixed in the code.",
     "Table 41 lists what is not built, and Table 42 the settings fixed in the code."),
    ("| Logging of the meters | A CSV of the rows over time, and the long-term logging with alarms of Table 29 | Only the "
     "history line of a panel (the newest 300 values) |",
     "| Logging of the meters to disk | The rows written to a file by the gateway over hours, and the long-term logging "
     "with alarms of Table 29 | The trend plot keeps the last hour in the browser and saves it as CSV on request; nothing "
     "is kept while no Meters page is open |"),
    ("*Table 42. A setting of the meters fixed in the code.*", "*Table 42. Settings of the meters fixed in the code.*"),
    ("draw more points at every update |\n",
     "draw more points at every update |\n"
     "| Values kept per trace of the trend plot (`TREND_KEEP_S` in `meters.js`, 3600 s now) | 1 h; or longer | At a 50 ms "
     "interval an hour is 72 000 values per trace; longer spans need more memory in the browser and a coarser drawing |\n"
     "| Traces in the trend plot (`TREND_COLORS`, six now) | Six, one per colour of the palette; or more, with dashed "
     "lines | More than six would repeat colours or need line styles to tell traces apart |\n"),
])

edit(r"frontend\README.md", "9bd4a4359a9965b4", [
    ("  time Leq has integrated.\n",
     "  time Leq has integrated.\n"
     "- **Trend plot** (bottom, folding): chosen readings against time. Add a trace with its own controls or a panel's\n"
     "  Add to trend button, remove it with the cross by its name; up to six traces on at most two axes (one per unit),\n"
     "  over the last 30 s to 1 h. The browser keeps an hour of values per trace; Clear empties them and Save CSV\n"
     "  downloads them.\n"),
    ("moving panels, the history line, and the layout restored after a reload.",
     "moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), and the layout\n"
     "restored after a reload."),
    ("panel shows the newest value as the page formats it, that a new interval and a reset reach the engine, and that no\n"
     "JavaScript error occurs; it saves screenshots.",
     "panel shows the newest value as the page formats it, that a new interval and a reset reach the engine, that the\n"
     "trend plot fills its traces, takes a panel's reading and draws it, and that no JavaScript error occurs; it saves\n"
     "screenshots."),
])
