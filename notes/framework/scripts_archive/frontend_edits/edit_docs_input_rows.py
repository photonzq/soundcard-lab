"""The inputs' rows of the Generator page in the notes: interfaces.md Sections 23.6, 25.4, 25.5 and 25.6, and
framework_plan.md Section 30.7. Each edit replaces one anchor that must occur once; nothing is written if one is
missing, and a second run stops.
Run from the repository root:  python notes/framework/scripts_archive/frontend_edits/edit_docs_input_rows.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
IF = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

IF_EDITS = [
    # 23.6: where the pass-through sits on the page
    ("The source dialog has the kinds \"Pass-through of an input\" and \"Control output\". For a pass-through: Input, "
     "Signal\n(filtered or raw),",
     "The pass-through plays from the inputs' rows of the block diagram (Section 25.5); the source dialog of the other "
     "rows\nhas the kind \"Control output\", and \"Pass-through of an input\" only for a slot that already plays one. "
     "The dialog's\nfields of both kinds go to the gateway as they change, as the other kinds' do. For a pass-through: "
     "Input (hidden\non an input's row), Signal (filtered or raw),"),
    # 25.6: the checks of the inputs' rows
    ("`genfilter_page_check.js`: the editor. Live:",
     "`genfilter_page_check.js`: the editor. The inputs' rows: `genfilter_check.py` (their defaults, the state's "
     "`inputs`, Add,\nRemove and Convert, a `source` message that cannot change their kind or input), "
     "`generator_page_check.js`\n(their order, the input buses and the blocks moved right of them, the wires, the "
     "dialog without Kind and Input,\nthe gain sent at once, a row shown for a channel the input stream has or for "
     "playing, Add) and\n`generator_render_check.py` (the same in a headless Edge with a fresh profile). Live:"),
    # 25.4: the rows' rules at the gateway
    ("**Rows** (Section 25.5). The gateway keeps the rows the user added, as it keeps its other generator settings.",
     "**Rows** (Section 25.5). The gateway keeps the rows the user added, as it keeps its other generator settings. "
     "Two source slots are the inputs' rows: `source6` plays input 1 and `source7` input 2, each the pass-through of "
     "Section 23 (kind 11) from the start, from the filtered ring, at 0 dB, on the output of its number. A `source` "
     "message to them takes every setting but the kind and the input, which stay; Add never takes them, Remove and "
     "Convert are refused, and the offset measurement of Section 8 takes its free slot below them."),
    ("the slots shown in their order (`tone0`, the rows added, every other slot\nthat plays or has a filter, `fra`), "
     "`added`, the rows added,",
     "the slots shown in their order (the inputs' slots, `tone0`, the rows added,\nevery other slot that plays or has "
     "a filter, `fra`), `inputs`, the inputs' slots with input 1 first, `added`, the rows added,"),
    # 25.5: the page
    ("An Add button below the last row asks the gateway for a row: a free tone slot (Tone 2 to 4) as a sine if one is "
     "free,\notherwise a free source slot (Source 1 to 8) with its kept settings,",
     "**The inputs' rows.** The rows of `generator.inputs` come first, named Input 1 and Input 2, one for each channel "
     "the\ninput stream has and any other that plays, so that nothing plays unseen. Each input has a bus at the "
     "diagram's left,\nlabelled In 1 or In 2 at the top like the outputs' buses, which runs down to its row and turns "
     "into the row's block;\nthe blocks, filter boxes and output buses move right by the buses' width. The bus is drawn "
     "in the accent colour\nwhile the row plays. An input's row has an On box, Settings, a filter box and its crossings "
     "with the outputs like\nevery row, and no remove button. Its settings open the source dialog without Kind and "
     "Input: Signal (filtered or\nraw), Gain, Ramp and the pass-through's box (Section 23.6). The Kind list of the other "
     "source rows does not offer\nthe pass-through, unless the slot already plays one. An information icon by the "
     "diagram's heading says what the\ninputs' rows do.\n\n"
     "An Add button below the last row asks the gateway for a row: a free tone slot (Tone 2 to 4) as a sine if one is "
     "free,\notherwise a free source slot (Source 1 to 6) with its kept settings,"),
]

PLAN_EDITS = [
    ("## 31. A filter on each generator source",
     "On the Generator page the pass-through has its own rows, as the user asked: Input 1 and Input 2, fed from input "
     "buses\ndrawn at the diagram's left as the outputs' buses are drawn at its right, each with its gain, its filter "
     "box from\nSection 31, which acts on the input after the input filter, and its crossings with the outputs, and "
     "summed with the\nother rows ahead of the level limit. They are the last two source slots, which the gateway keeps "
     "for them, so six\nsource slots remain for the other rows (interfaces.md, Sections 25.4 and 25.5).\n\n"
     "## 31. A filter on each generator source"),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8")
    if "The inputs' rows" in text or "the pass-through has its own rows" in text:
        sys.exit(f"{path.name} is already edited")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"{path.name}: not found once: {old[:70]!r}")
        text = text.replace(old, new)
    return text


if_text = apply(IF, IF_EDITS)
plan_text = apply(PLAN, PLAN_EDITS)
IF.write_text(if_text, encoding="utf-8", newline="\n")
PLAN.write_text(plan_text, encoding="utf-8", newline="\n")
print("edited interfaces.md (Sections 23.6, 25.4, 25.5, 25.6) and framework_plan.md (Section 30.7)")
