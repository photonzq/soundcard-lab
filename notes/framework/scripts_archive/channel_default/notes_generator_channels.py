"""Plan Section 68 for the Generator page's outputs 1 and 2 by default: Table 133 gains the preview's plots and table, a
new subsection 68.3 says what the page does and that both pages share the tickboxes (plot.js), the checks become 68.4
and name the Generator's; frontend/README.md's Preview entry; the archive's rows. Each anchor must occur exactly once;
the files' line endings are kept. Argument: the repository root.

    python notes_generator_channels.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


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


PLAN = [
    ("""| Sources 7 and 8 | Output 1, output 2 | Unchanged | A mask a page or a message sets |
""", """| Sources 7 and 8 | Output 1, output 2 | Unchanged | A mask a page or a message sets |
| Generator: Output in time, Output spectrum | Every output shown | Outputs 1 and 2 shown, the others' boxes unticked (Section 68.3) | A box ticked in Preview settings; the choice kept in the browser |
| Generator: the readout table | A column per output | A column per output either preview plot shows | The preview's boxes |
"""),
    ("""### 68.3 Checks

`frontend/checks/page_logic_check.js` checks""", """### 68.3 The Generator's preview shows outputs 1 and 2 as well

The Generator page's output preview drew every output in its time plot and its spectrum and gave every output a column
of its readout table. Its Preview settings now have a row of tickboxes per plot, "Output in time shows" and "Output
spectrum shows", one box per output in the trace's colour, with the same rule as the main page's: outputs 1 and 2
until a box is ticked, a choice kept in the browser for this page and kept when the count of outputs changes. An output
unticked is not drawn and leaves the time plot's Auto range; with none ticked a plot says so. The readout table shows
the outputs either plot shows, its Peak and DC rows' prefix taken from those columns, and a tick redraws it at once.
With one output there is nothing to choose and the two rows are hidden. The routing in the block diagram keeps a bus
per output, since a block must be able to play on any of them; its default is the gateway's (Table 133). Both pages
use one implementation of the tickboxes, `channelTicks` in `frontend/web/plot.js`, which each page gives its own
store in the browser.

### 68.4 Checks

`frontend/checks/page_logic_check.js` checks"""),
    ("""The outline of `frontend/checks/pages_header_check.py`, a live check, follows the new rows.
""", """The outline of `frontend/checks/pages_header_check.py`, a live check, follows the new rows.
`frontend/checks/generator_page_check.js` checks the preview's default on six outputs (the boxes, the time plot's and
the spectrum's traces, the table's columns), a box ticked (the table at once, the trace drawn), a choice kept when the
count changes, the plot's note with no output ticked, and the rows hidden with one output.
`scripts_archive/channel_default/generator_ticks_shot.py` showed the two rows inside Preview settings at 1600 and
1280 px.
"""),
]

README = [
    ("""  20 Hz), highest frequency (10 or 20 kHz) or bottom is chosen); a table gives per output the rms, peak, crest factor, DC, frequency and the strongest tone.""",
     """  20 Hz), highest frequency (10 or 20 kHz) or bottom is chosen), and which outputs each plot shows ("Output in time
  shows", "Output spectrum shows": a box per output, outputs 1 and 2 until a box is ticked, kept in the browser;
  `notes/framework/framework_plan.md`, Section 68.3); a table gives, per output either plot shows, the rms, peak, crest
  factor, DC, frequency and the strongest tone."""),
]

ROWS_OLD = """| `channel_default/renumber_section_68.py` |"""
ROWS_NEW = """| `channel_default/edit_generator_channels.py` | The Generator page's preview: outputs 1 and 2 until a box is ticked in Preview settings (two rows of tickboxes), the plots and the readout table following them; `channelTicks` moved from `app.js` to `plot.js` with the store passed in, shared by both pages; `.plot-chs` into `style.css` (plan Section 68.3). | Historical |
| `channel_default/generator_ticks_shot.py` | Screenshots of the Generator's Preview settings with the tickboxes built for six outputs, the pages served statically, and the rows' right edges against the form's. Arguments: the repository root and the output folder. | Plan Section 68.4 |
| `channel_default/notes_generator_channels.py` | Plan Section 68.3, Table 133's two rows, 68.4's Generator checks, the README's Preview entry and these rows. | Historical |
| `channel_default/renumber_section_68.py` |"""


def main():
    edit("notes/framework/framework_plan.md", PLAN)
    edit("frontend/README.md", README)
    edit("notes/framework/scripts_archive/README.md", [(ROWS_OLD, ROWS_NEW)])


if __name__ == "__main__":
    main()
