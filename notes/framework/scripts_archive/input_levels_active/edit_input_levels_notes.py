"""One-off edit of the notes for the user's report that the main page's Input panel lists the levels of every input
channel: interfaces.md Section 28.7 (the table lists the active inputs alone) and Section 41.9 (the table among the
places that offer the active inputs), a section at the end of ui_audit.md (the report, the cause, the fix in the code
commit given, the checks), and this work's rows at the end of the scripts archive's index.

Arguments: the repository root (the Drive checkout or a copy of it) and the code commit's short hash.
"""
import sys
from pathlib import Path

AUDIT = """
## The levels of inactive inputs in the main page's Input panel (the user's report)

The user reported that the levels table in the main page's Input panel (Ch, Peak, RMS, Headroom) showed every channel
of the input stream, where it should show only the channels selected in the global settings. Those are the active
inputs of the Settings dialog (interfaces.md, Section 41.9; framework_plan.md, Sections 145.11 to 145.13), which bound
the scope's and the spectrum's ticks and every list of an input. `showInputLevels` (`frontend/web/app.js`) built a row
for every entry of `state.input.levels`, one for each channel of the stream, and was never given the active list.

**Fixed** in {CODE}: the table lists the active inputs alone, each under its own channel number, and every channel
while the gateway holds no list; a list that names none of the stream's channels leaves every channel shown rather
than an empty table (the dialog keeps one input active, so it does not arise). interfaces.md Sections 28.7 and 41.9
say so. `page_logic_check.js` checks the table with input 1 active alone (channel 1 listed), input 2 alone (channel 2,
under its own number), both, and no list (both); all 32 page check programs pass.
"""

ROWS = """
## The levels of inactive inputs in the main page's Input panel (`input_levels_active/`, ui_audit.md, last section)

| Script | What it did | Status |
|---|---|---|
| `input_levels_active/edit_input_levels_code.py` | `app.js`: `showInputLevels` takes the state's active list and lists those inputs alone, each under its own number, every channel while the gateway holds no list; `page_logic_check.js`: four checks of the table. Argument: the repository root. | Historical |
| `input_levels_active/edit_input_levels_notes.py` | `interfaces.md` Sections 28.7 and 41.9, the section in `ui_audit.md` and these rows. Arguments: the repository root and the code commit's short hash. | Historical |
| `input_levels_active/commit_input_levels.py` | Commits the fix on main in two commits, code and notes, through a private index, each changed file built from HEAD's text by the edit scripts above and each changed block checked to stand in the working file; main moved only from the HEAD read at the start. Arguments: the repository root and the private index's path. | Historical |
"""

DOC_EDITS = [
    ("""largest absolute sample. The display converts RMS to sine-referenced dBFS and shows headroom as negative
peak dBFS. The cumulative clip counter uses both int16 rails or absolute amplitude ≥ 0.99999 FS for other formats.
""", """largest absolute sample. The display converts RMS to sine-referenced dBFS and shows headroom as negative
peak dBFS. It lists the active inputs alone, the channels the Settings dialog keeps for the device (Section 41.9),
each under its own number, and every channel while the gateway holds no list. The cumulative clip counter uses both
int16 rails or absolute amplitude ≥ 0.99999 FS for other formats.
"""),
    ("""channel, the calibration's reference input, and the generator's pass-through and modulation inputs;
`ScmSettings.activeInputs(n)` gives the active inputs of the last state.""",
     """channel, the calibration's reference input, and the generator's pass-through and modulation inputs; the main
page's Input panel lists the levels of the active inputs alone (Section 28.7). `ScmSettings.activeInputs(n)` gives the
active inputs of the last state."""),
]


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def main():
    root, code = Path(sys.argv[1]), sys.argv[2]

    def docs(text):
        for old, new in DOC_EDITS:
            if text.count(old) != 1:
                sys.exit(f"interfaces.md: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        return text

    def audit(text):
        if "## The levels of inactive inputs in the main page's Input panel" in text:
            sys.exit("ui_audit.md: the section is there already")
        return text.rstrip("\n") + "\n" + AUDIT.replace("{CODE}", code)

    def rows(text):
        if "(`input_levels_active/`," in text:
            sys.exit("README.md: the rows are there already")
        return text.rstrip("\n") + "\n" + ROWS

    edit(root / "notes/framework/interfaces.md", docs)
    edit(root / "notes/framework/ui_audit.md", audit)
    edit(root / "notes/framework/scripts_archive/README.md", rows)
    print("interfaces.md, ui_audit.md and README.md edited")


if __name__ == "__main__":
    main()
