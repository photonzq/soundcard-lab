"""Records how the fixes of usability review Sections 5 to 9 were tested: a section of usability_review.md before
"What was found fine", and the new browser check in interfaces.md Section 8.3's list of checks.

Every replacement must match exactly once. Run once: python edit_docs_review_tests.py <path to notes/framework>
"""
import sys
from pathlib import Path

REVIEW = [
    ("## What was found fine\n",
     "## How the fixes were tested\n"
     "\n"
     "The fixes of Sections 5 to 9 were tested in three steps, all passing, with the engine built from the same commit.\n"
     "\n"
     "1. **The offline checks.** The eight page checks that run the pages' scripts in Node with stand-in elements "
     "(`page_logic_check.js`, `generator_page_check.js`, `meters_page_check.js`, `record_page_check.js`, "
     "`header_check.js`, `scale_controls_check.js`, `info_icons_check.js`, `lockin_history_check.js`) and the seven "
     "gateway checks without the engine (`files_check.py`, `recordings_check.py`, `gateway_actions_check.py`, "
     "`gateway_send_check.py`, `fra_outputs_check.py`, `delta_check.py`, `processing_checks.py`). They cover the "
     "confirmations of the Meters page and the input reopening, the decimals of the trigger level on each range, the "
     "harmonic rows, the page-wide Escape and the folder listing's complete WAV.\n"
     "2. **The browser checks with the engine and the gateway.** `generator_render_check.py`, `page_render_check.py` "
     "(with a 1 kHz tone at -20 dBFS through the room), `lockin_page_render_check.py`, `meters_page_render_check.py` and "
     "`pages_header_check.py`, each in a headless Edge with a fresh profile and with no JavaScript error. Their "
     "screenshots were looked at: each lock-in demodulator keeps its colour in the table, the strip chart, the X-Y plot "
     "and the phasors, with Y dashed, and the meters show the caption glyphs.\n"
     "3. **The interactions in a browser.** `usability_interactions_check.py`, written for these fixes, runs with the "
     "input only (nothing played). It checks, with 22 checks:\n"
     "   - on the main page, that Hold names its state and the gateway takes it, and that a value selected in a readout "
     "stays selected, with its text, through two seconds of readouts, the readout going on in the same elements once "
     "the selection goes;\n"
     "   - that the trigger level's step is 0.001, 0.00001 and 0.000001 on ±1, ±0.01 and ±0.001 FS;\n"
     "   - that a new input mode during an average of 32 FFT frames asks first, naming them, and that a No leaves the "
     "input as it was;\n"
     "   - that a scope closed with its Close button and a linear frequency axis stay across a reload;\n"
     "   - on the generator page, the level label of each kind and Escape on the page;\n"
     "   - on the Lock-in page, that Hold freezes the statistics for two seconds and Resume lets them go on, the colour "
     "key, and the controller's labels and bounds in degrees;\n"
     "   - on the Meters page, that Reset asks first, the caption glyph font and the head-only dragging.\n"
     "\n"
     "The \"held\" mark was looked at in its screenshot on the three plots of the main page. Not tested in a browser: "
     "Discard on the Files page, the WAV export's progress (only the listing's flag, offline), the FRA gate kept "
     "across runs, and the WAV's per cent written during a long export.\n"
     "\n"
     "## What was found fine\n"),
]

IFACE = [
    ("three readouts against known frames) and `page_render_check.py` (the header, the readouts and a reload in a\n"
     "browser). The gate's dragging",
     "three readouts against known frames), `page_render_check.py` (the header, the readouts and a reload in a\n"
     "browser) and `usability_interactions_check.py` (the interactions of usability review Sections 5 to 9 in a "
     "browser, with the input only: Hold, a kept selection, the trigger level's step, the confirmation before an input "
     "reopening, Close and a view setting across a reload, the level labels, Escape, the lock-in's Hold of its "
     "statistics and the controller in degrees, the meters' Reset). The gate's dragging"),
]


def apply(path, pairs):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:80]!r}")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


if __name__ == "__main__":
    notes = Path(sys.argv[1])
    apply(notes / "usability_review.md", REVIEW)
    apply(notes / "interfaces.md", IFACE)
