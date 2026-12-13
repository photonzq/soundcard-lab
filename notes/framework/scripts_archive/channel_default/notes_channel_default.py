"""Inserts plan Section 68 (section68.md beside this script) before the References; interfaces.md Section 8.3's account
of the header's rows and the default masks of the `tone` and `source` messages; frontend/README.md's Display entry;
and this folder's rows in the archive's README. Each anchor must occur exactly once; the files' line endings are kept.
Argument: the repository root.

    python notes_channel_default.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


ROWS = """

## Channels 1 and 2 by default, and the header's summary (`channel_default/`)

Scripts of plan Section 68. The edit scripts replace exact pieces of text and refuse to write if a piece does not occur
as counted; they are the record of those edits, and the files in the repository are the current state. Run them with
the repository root as their argument unless a row says otherwise.

| Script | What it did | Status |
|---|---|---|
| `channel_default/edit_channel_default.py` | The Scope's and the Spectrum's channels 1 and 2 until a box is ticked (`channelTicks`), the Measurements tables' columns and units from the channels either plot shows, the largest-tones line from the spectrum's, a redraw on a tick; the tone, tones 2 to 4 and sources 1 to 6 on outputs 1 and 2 (`state_defaults.inc`, `kDefaultOutputs`). | Historical |
| `channel_default/regen_gen_messages_outputs.py` | `gen_messages.json` maintained for the new mask: the masks of 0 that came from the default moved to 3 in the steps' states and engine commands, those a message set to 0 kept (maintained, not frozen). | `gateway/checks/data/gen_messages.json` |
| `channel_default/edit_header_summary.py` | The acquisition summary and its Clear moved to the header's first row, left of the Display settings button, in a slot of fixed width that shrinks in a narrow window; the Clear's room kept while hidden; `header_check.js` and `pages_header_check.py` follow. | Historical |
| `channel_default/header_layout_shot.py` | Screenshots and positions of the header with the pages served statically (no gateway): the main page and the Generator page at 1600 and 1100 px, three summaries, the Clear shown and hidden. Arguments: the repository root and the output folder. | Plan Section 68.2 |
| `channel_default/fig_channel_default.py` | Figure 168 of plan Section 68: what decides the channels a plot shows (flow diagram, layout check). No argument. | `framework_channel_default` |
| `channel_default/notes_channel_default.py` | Inserts plan Section 68 from `section68.md`, interfaces Section 8.3's rows of the header and the default masks of the `tone` and `source` messages, the README's Display entry and these rows. | Historical |
| `channel_default/section68.md` | The text of plan Section 68, as inserted. | Plan |
| `channel_default/renumber_section_68.py` | Renumbered this work from Section 67 to 68 (Table 132 to 133, Figure 164 to 168) after main took Section 67, in the files this work changed or wrote; `section67.md` became `section68.md`. | Historical |
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    sec = (HERE / "section68.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    edit("notes/framework/framework_plan.md", [("\n## References\n", "\n" + sec + "\n## References\n")])
    edit("notes/framework/interfaces.md", [
        ("The second row shows the input rate and mode, input gaps and output underruns, alongside status and clipping.",
         "The first row shows, left of the Display settings button, the acquisition summary: the input rate and mode, "
         "input gaps and output\nunderruns, with a Clear that resets the streams' counters, in a slot of fixed width that "
         "shrinks with an ellipsis in a narrow\nwindow (framework_plan.md, Section 68.2). The second row shows the "
         "recording, the status and the clipping badges."),
        ("`channels` (mask of output channels, bit 0 = first; 0 = all)",
         "`channels` (mask of output channels, bit 0 = first; 0 = all; 3, outputs 1 and 2, by default for the tone and "
         "tones 2 to 4, framework_plan.md, Section 68)"),
        ("`channels` (output mask)",
         "`channels` (output mask; 0 = all; by default 3, outputs 1 and 2, for sources 0 to 5, and outputs 1 and 2 "
         "alone for sources 6 and 7)"),
    ])
    edit("frontend/README.md", [
        ("""- **Display**: which of the three plots are shown (a hidden plot is not sent by the gateway), with a tickbox per input
  channel beside Scope, in the trace's colour, that hides the channel's scope trace (it then also leaves Auto's
  vertical range and the persistence picture; its trigger and measurements stay; kept in the browser; the scope names""",
         """- **Display**: which of the three plots are shown (a hidden plot is not sent by the gateway), with a tickbox per input
  channel beside Scope, in the trace's colour, that hides the channel's scope trace (it then also leaves Auto's
  vertical range and the persistence picture; its trigger stays; kept in the browser; until a box is ticked, a stream
  with more than two channels shows channels 1 and 2, framework_plan.md, Section 68; the scope names"""),
        ("""  Cross; the cursor's readout and the measurements keep every channel; kept in the browser; the spectrum names the""",
         """  Cross; the cursor's readout keeps every channel, the largest-tones line lists the channels shown, and the
  Measurements tables show the channels either plot shows; kept in the browser; the spectrum names the"""),
    ])
    readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
    raw = readme.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n").rstrip("\n") + ROWS
    readme.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("scripts_archive/README.md: the channel_default rows appended")


if __name__ == "__main__":
    main()
