"""Three live checks brought up to behaviour that changed on purpose since they were written (found by the live suite
on Windows, 2026-12-17; the reference data are kept, not frozen):
- frontend/checks/lockin_page_render_check.py: the lock-in history's field takes hours since 805396ac (default 10 h,
  up to 1000 h); the check typed 120, meaning seconds, and read back 432000 s. It now types 2 (h) and expects 7200 s.
- frontend/checks/histogram_live_check.py: since 1f1bf938 ("arbitrary caps removed") the gateway takes any number of
  bins of at least 1 and any time of 0 s or more (gateway/src/histogram.cpp); 100 and 8192 bins and 5 s are no longer
  refused. The refusals checked are now 0 bins, the two bad ranges, and -1 s, with the gateway's present replies.
- frontend/checks/files_live_check.py: every saved snapshot holds its own preset.json (interfaces.md, Presets, and
  Section 8's Files paragraph), which the expected listing lacked.
Usage: python edit_stale_live_checks.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("frontend/checks/lockin_page_render_check.py", [
    ("""        await cdp.js(f"{SET}('li-hist', '120')")""",
     """        await cdp.js(f"{SET}('li-hist', '2')")  # hours since 805396ac"""),
    ("""        check("history length set from the page: 120 s in the gateway's state", hist == 120, str(hist))""",
     """        check("history length set from the page: 2 h, 7200 s in the gateway's state", hist == 7200, str(hist))"""),
])

edit("frontend/checks/histogram_live_check.py", [
    ("""            for name, bad, reply in (
                    ("bins 100", {"bins": 100}, "bins refused: a power of two from 64 to 4096"),
                    ("bins 8192", {"bins": 8192}, "bins refused: a power of two from 64 to 4096"),
                    ("range 0.5 to 0.2", {"lo": 0.5, "hi": 0.2}, "range refused: from -1 to 1 FS, its low end below "
                                                                 "its high end"),
                    ("range -2 to 1", {"lo": -2.0}, "range refused: from -1 to 1 FS, its low end below its high end"),
                    ("time 5 s", {"window_s": 5}, "time refused: until cleared (0), the last second (1) or the last "
                                                  "ten seconds (10)")):""",
     """            # the refusals since 1f1bf938 ("arbitrary caps removed"): bins at least 1, a range within -1 to 1 FS, a
            # time of 0 s (until cleared) or more (gateway/src/histogram.cpp)
            for name, bad, reply in (
                    ("bins 0", {"bins": 0}, "bins refused: at least 1"),
                    ("range 0.5 to 0.2", {"lo": 0.5, "hi": 0.2}, "range refused: from -1 to 1 FS, its low end below "
                                                                 "its high end"),
                    ("range -2 to 1", {"lo": -2.0}, "range refused: from -1 to 1 FS, its low end below its high end"),
                    ("time -1 s", {"window_s": -1}, "time refused: until cleared (0) or the last seconds (above 0)")):"""),
])

edit("frontend/checks/files_live_check.py", [
    ("""        want = {"settings.json"} | ({f"{k}.csv" for k in traces} if "csv" in formats else set()) | \\
               ({"snapshot.h5"} if "hdf5" in formats and listing.get("hdf5") else set())
        check_text("listing: the snapshot's files (settings.json, a CSV per trace, snapshot.h5 with HDF5)",""",
     """        # every saved snapshot holds its own preset.json (interfaces.md, Presets)
        want = {"settings.json", "preset.json"} | ({f"{k}.csv" for k in traces} if "csv" in formats else set()) | \\
               ({"snapshot.h5"} if "hdf5" in formats and listing.get("hdf5") else set())
        check_text("listing: the snapshot's files (settings.json, preset.json, a CSV per trace, snapshot.h5 with HDF5)","""),
])
