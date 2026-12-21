"""Plan Section 78.4, the Settings dialog's two notes on the audio interface rewritten to be read at a glance (the user:
"the text note for the device open window shall be written, current too difficult for the user to read"), and the
archive README's rows. Each edit of a shared file is a function of its text, so that commit_settings_notes.py applies
the same edits to the committed versions; the working files get them right before the commit.

Run:  python notes_settings_notes.py              (writes the plan and the README)
      python notes_settings_notes.py --preview OUT.md
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import WIDTH, bullets, edited, wrap  # noqa: E402

FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"

HEAD = "### 78.4 The audio interface's two notes rewritten to be read at a glance"

S_A = (
    "The user found the note behind the information icon of the heading Audio interface too hard to read: \"the text "
    "note for the device open window shall be written, current too difficult for the user to read\". It was a single "
    "paragraph that ran the lists, the modes, Windows and Linux, both ways the engine waits for the device and the "
    "buttons together. It and the note beside the ASIO Compatible logo are rewritten with the same facts, in short "
    "sentences under heads, one line to each point:"
)

ITEMS = [
    "The note on the audio interface opens with what any choice does, that it reopens the stream, and the four lists. "
    "Three heads follow: Mode (Shared, Shared raw, Exclusive and Linux's cards, a line each), Buffer (what the list "
    "asks, what the number means in each way the engine waits, a line each, and the tooltip with the size in use) "
    "and Buttons (Open, Reopen and Refresh the device list, a line each).",
    "The ASIO note gives how the drivers appear in the lists, then a line each for choosing a driver, for leaving it "
    "and for what both stop, with the trademark line as before.",
    "Each point is a bulleted line whose wrapped lines hang under its first word. The notes sit inside the heading, "
    "which takes inline elements only, so `settings.js` builds them from spans (`nHead`, `nText`, `nItem`) that "
    "`style.css` lays out as blocks (`.info-head`, `.info-text`, `.info-item`).",
    "Both notes take the bubble class `info-wide`, 460 px wide and up to 640 px tall, so that the audio note, 486 px "
    "tall, reads without scrolling. Elsewhere a bubble stays 340 px wide and at most 400 px tall, which leaves the "
    "plots it explains in view; the Settings dialog has no plots behind it.",
]

S_B = (
    "Checks: `settings_check.js`, `info_icons_check.js`, `header_check.js` and `page_logic_check.js` pass. "
    "`scripts_archive/settings_dialog/render_settings_notes.py` renders the dialog in a headless Edge with each note "
    "open, looked at by eye: neither scrolls, and the page reports no error. The dialog was not used with a live "
    "engine."
)


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS), wrap(S_B)])


def edit_plan(text):
    assert "### 78.4" not in text
    start = text.index("\n### 78.3 Checks\n")
    nxt = text.index("\n## 79.", start)
    return text[:nxt].rstrip("\n") + "\n\n" + subsection() + "\n" + text[nxt:]


ROWS = [
    ("`settings_dialog/render_settings_notes.py`",
     "Plan Section 78.4: the Settings dialog with the note of the audio interface and the ASIO note open, in a "
     "headless "
     "Edge on free ports with `render_settings.py`'s helpers and an ASIO driver in the stand-in state; whether each "
     "note scrolls, and its picture. Arguments: the repository's root and the output folder.", "Check"),
    ("`settings_dialog/notes_settings_notes.py`",
     "Plan Section 78.4 and these rows; each edit a function of the text, which the commit applies to the committed "
     "versions.", "Historical"),
    ("`settings_dialog/commit_settings_notes.py`",
     "The commit of the two notes (`settings.js`, `style.css`) and Section 78.4 through a temporary index; the plan "
     "and this README as their committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `settings_dialog/rewrap_interfaces.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


EDITS = {PLAN: edit_plan, README: edit_readme}


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        over = [ln for ln in subsection().split("\n") if len(ln) > WIDTH]
        print(f"Section 78.4 previewed; lines over {WIDTH}: {len(over)}")
        return
    out = {path: edited(path, fn) for path, fn in EDITS.items()}
    for path, data in out.items():
        path.write_bytes(data)
    print("Section 78.4 placed and the README rows written")


if __name__ == "__main__":
    main()
