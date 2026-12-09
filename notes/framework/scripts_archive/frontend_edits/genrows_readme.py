r"""frontend/README.md: the Generator page's rows and filter boxes (interfaces.md, Section 25.5): the Blocks and Filters
items, the rows' message and state fields, the FRA page without its excitation filter line, and the checks' entries.
Keeps line endings. Usage: python genrows_readme.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/README.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""- **Blocks**: the tone and sources 1 to 8, each with an On box, a Settings button and a line that says what it plays.
  Settings opens the block's settings beside the diagram, in a dialog that is not modal, so the diagram and the preview
  stay in use while it is open; Close or Escape shuts it. A changed setting is sent at once: a playing block changes
  with a cross-fade, a stopped one keeps it for its next start.
""", """- **Rows** (`notes/framework/interfaces.md`, Section 25.5): at first only the tone generator, and the FRA excitation
  at the bottom; **Add** below the last row adds a sine on a free tone slot (Tone 2 to 4), or else a free source slot
  (Source 1 to 8) with its kept settings, and opens its settings; it is disabled, with the reason behind an
  information icon, when every slot has a row. An added row's × stops it, switches its filter off and hides it. A slot
  that plays or has a filter is always shown. Each row has an On box, a Settings button and a line that says what it
  plays. Settings opens the block's settings beside the diagram, in a dialog that is not modal, so the diagram and the
  preview stay in use while it is open; Close or Escape shuts it. A changed setting is sent at once: a playing block
  changes with a cross-fade, a stopped one keeps it for its next start. The Kind list of an added row offers Sine and
  the source kinds: choosing Sine for a source, or another kind for a tone, moves the row to a free slot of the other
  sort with its frequency, level, phase, outputs and filter, and the row takes that slot's name.
"""),
("""- **Filters** (`notes/framework/interfaces.md`, Section 25): the tone and source dialogs have a line with the slot's
  filter and an Edit button that opens the filter editor (`genfilter.js`), a dialog of its own that is not modal: the
  blocks in order""", """- **Filters** (`notes/framework/interfaces.md`, Section 25): each row's filter box, between its block and the buses,
  reads "No filter" or the active blocks in short with their sections, taps and delay, and "(not loaded)" when the
  engine does not have the filter. A click on it opens the filter editor (`genfilter.js`) beside it, a dialog of its
  own that is not modal: the blocks in order"""),
("""it), `message`, `loaded` (the engine has it for the present output), `fs` and `in_engine` (the slot's bit of code 43),
and `filter_messages`, the last reply per slot.
""", """it), `message`, `loaded` (the engine has it for the present output), `fs` and `in_engine` (the slot's bit of code 43),
and `filter_messages`, the last reply per slot.

The rows go to the gateway as `{type: "generator_rows", action, slot, kind}`: `add`, `remove` with the row's `slot`, or
`convert` with the row's `slot` and the `kind` chosen (`sine` or a source kind). The gateway answers the asking page
with `{type: "generator_rows_reply", action, ok, slot, from, message}` (`slot` the row's slot afterwards, whose settings
the page opens), and its state's field `generator` holds `rows` (the slots shown, in order), `added` (the rows added)
and `engine_slots` (the slots whose bit of code 43 is set).
"""),
("""Section 21. **Excitation filter** below the setup shows the filter of the excitation's generator slot (`fra`), and
Edit opens the same filter editor as the generator page's dialogs; the stepped sine and the impulse method's
excitation play through it, and the result contains it. It cannot change while a run is in progress.
""", """Section 21. The excitation's filter is set from its row's filter box on the generator page; the stepped sine and the
impulse method's excitation play through it, and the result contains it. It cannot change while a run is in progress.
"""),
("""dialogs (not modal, placed beside the diagram, Escape), the dialogs' filter lines and their Edit buttons, the
preview's drawing and readout, and a gateway without an output stream.
""", """dialogs (not modal, placed beside the diagram, Escape), the rows (one at first, Add, remove, a change of kind both ways
and its refusal, Add disabled when every slot has a row), the filter boxes and the editor they open, the preview's
drawing and readout, and a gateway without an output stream.
"""),
("""stream or rate, a gateway without an engine). The second runs `genfilter.js` in Node and checks the editor: its
dialog and information icons, opened without being modal and shut by Close and Escape, blocks of every kind added,
edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view drawn, the
summary line, Revert, the FRA's slot held during a run, and the pages' markup.
""", """stream or rate, a gateway without an engine), and the rows (add, remove with codes 21, 41 and 96, convert both ways
with the settings and the filter, refusals, the state's rows). The second runs `genfilter.js` in Node and checks the
editor: its dialog and information icons, opened without being modal and shut by Close and Escape, blocks of every
kind added, edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view
drawn, the filter boxes' text, Revert, the FRA's slot held during a run, and the pages' markup (no filter lines in
the dialogs or on the FRA page).
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
