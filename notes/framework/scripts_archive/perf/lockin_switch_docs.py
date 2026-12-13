"""interfaces.md Section 16.2: what the Lock-in page's plots and the gateway's Save CSV show when a demodulator is
switched on or off within the history they hold (read from lockin.cpp, lockin.js and files.cpp as they are). Keeps
line ends; skips when present.

    python lockin_switch_docs.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = ("The first record after a capture break carries `SESSION_START`. If a lossless hold leaves too little room for the\n"
          "batch, the writer drops it and the next record starts a session. Readers and the recorder treat this like a capture stream.\n")
text = """
**A demodulator switched on or off within a history.** The bank writes a frame at every output whether or not a
demodulator is on, and a demodulator that is off contributes 0 to it (`lockin_feed`). The output rate is the larger of
the rate asked for and each demodulator's least rate (`min_rate`), so switching one on can raise it; the engine then
creates a new stream, and the Lock-in page's plot history and the gateway's history for Save CSV both start again on
the new rate, keeping nothing from before the switch. Otherwise both go on. The strip chart draws the demodulators that
are on now over the whole span: a demodulator switched on draws its frames from before the switch at 0 (θ at 0°),
then its filter settling from zero over its settling time (`settle_s`, the readout's "settling"), and the automatic
range includes those zeros; the X-Y plot shows them at the origin. A demodulator switched off disappears from both
plots, its earlier frames with it. With no demodulator on the plots show their empty-plot text. Save CSV gives the
demodulators that are on when it is downloaded, over every frame the gateway holds: zeros before a demodulator was
switched on, and no column for one switched off before the download, though its frames are held; the settings in its
header (`ref_hz`, `tau`, `poles`, `enbw`) are those of the moment of the download. With no demodulator on it gives the
times alone. Hold plots stops the page's history only, Clear clears the page's history only.
"""
if "**A demodulator switched on or off within a history.**" in s:
    print("present")
else:
    assert s.count(anchor) == 1
    s = s.replace(anchor, anchor + text)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("added")
