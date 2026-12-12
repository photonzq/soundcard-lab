"""Leftovers of the renames (ui_audit.md, names section), by exact text replacement in each file's own line endings:

- the input controls write a missing value as "-" (interfaces.md, Section 9) instead of an em dash;
- the Impedance page's set confirmations and its saved table's title say "fixture calibration set" (IMP-34), in the
  gateway, the frozen reference data impedance_service.json (14 confirmations, 8 titles) and the page's check;
- the filter presets' old labels in the gateway's start-up state (state_defaults.inc, which no code reads for the
  filter any more) and in the check library's input_filter.py (not read by any check) take the gateway's labels;
- the source kind "Square, triangle or sawtooth" (about 129 px of text in a list with 128 px of room on the main
  page) becomes "Square, triangle, sawtooth" on the main page and the Generator page (MAIN-17b).

A replacement whose new text is already there is skipped, so that the script can run again.
Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/small_leftovers.py
"""
import sys

PRESETS = [
    ("ac coupling at 1 Hz, first order (the corner of HP's analysers)", "AC coupling, 1 Hz"),
    ("ac coupling at 4.1 Hz, second order (like the APx515's)", "AC coupling, 4.1 Hz"),
    ("audio band, 20 Hz to 20 kHz (fourth- and eighth-order Butterworth)", "Audio band, 20 Hz to 20 kHz"),
]

# (path, old, new, how many times old must occur)
EDITS = [
    ("frontend/web/inputcontrols.js", 'isFinite(v)) return "—";', 'isFinite(v)) return "-";', 1),
    ("frontend/web/inputcontrols.js", '"set by PipeWire" : "—";', '"set by PipeWire" : "-";', 1),
    ("frontend/web/inputcontrols.js", "selected disabled>—</option>", "selected disabled>-</option>", 1),
    ("frontend/web/inputcontrols.js", 'ic.microphone : "—";', 'ic.microphone : "-";', 1),
    ("frontend/checks/input_controls_page_check.js", 'setting "—", value "—" (1 yes)', 'setting "-", value "-" (1 yes)', 1),
    ("frontend/checks/input_controls_page_check.js", 'yes(R[4][3].text === "—" && R[4][2].text === "—")',
     'yes(R[4][3].text === "-" && R[4][2].text === "-")', 1),
    ("frontend/checks/input_controls_page_check.js", 'E["ic-mic"].textContent === "—"', 'E["ic-mic"].textContent === "-"', 1),
    ("gateway/src/impedance.cpp", '"Saved the calibration set "', '"Saved the fixture calibration set "', 1),
    ("gateway/src/impedance.cpp", '"Loaded the calibration set "', '"Loaded the fixture calibration set "', 1),
    ("gateway/src/impedance.cpp", '"Deleted the calibration set "', '"Deleted the fixture calibration set "', 1),
    ("gateway/src/impedance.cpp", '"Imported the calibration set as "', '"Imported the fixture calibration set as "', 1),
    ("gateway/src/impedance.cpp", '", calibration set " + set_name', '", fixture calibration set " + set_name', 1),
    ("gateway/checks/data/impedance_service.json", "the calibration set ", "the fixture calibration set ", 14),
    ("gateway/checks/data/impedance_service.json", ", calibration set ", ", fixture calibration set ", 8),
    ("frontend/checks/impedance_page_check.js", '"Saved the calibration set bench."', '"Saved the fixture calibration set bench."', 1),
    ("frontend/web/impedance.js", '"Saved the calibration set X.")', '"Saved the fixture calibration set X.")', 1),
    ("frontend/web/index.html", ">Square, triangle or sawtooth</option>", ">Square, triangle, sawtooth</option>", 1),
    ("frontend/web/generator.html", ">Square, triangle or sawtooth</option>", ">Square, triangle, sawtooth</option>", 2),
] + [("gateway/src/state_defaults.inc", f'"{o}"', f'"{n}"', 1) for o, n in PRESETS] \
  + [("frontend/scm_client/input_filter.py", f'"label": "{o}"', f'"label": "{n}"', 1) for o, n in PRESETS]


def main():
    texts = {}
    for path, old, new, count in EDITS:
        text = texts.get(path) or open(path, encoding="utf-8", newline="").read()
        if text.count(old) == 0 and new in text:
            print(f"{path}: already done: {new[:60]}")
            texts[path] = text
            continue
        if text.count(old) != count:
            sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}, {count} expected; nothing written")
        texts[path] = text.replace(old, new)
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
    print(f"{len(texts)} files written")


if __name__ == "__main__":
    main()
