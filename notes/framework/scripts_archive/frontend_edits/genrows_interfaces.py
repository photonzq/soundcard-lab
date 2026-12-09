r"""notes/framework/interfaces.md: the Generator page's rows and filter boxes, as the user decided. Section 8.1 gains
one sentence pointing to Section 25.5; Section 25.4 gains a paragraph on the rows' message and state fields; in
Section 25.5 the first paragraph (filter lines in the dialogs and on the FRA page) gives way to the filter boxes, the
rows, Add, remove and the change of kind, and the as-built paragraph's last sentence follows. Small targeted edits;
nothing else in the file is touched. Keeps line endings. Usage: python genrows_interfaces.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
# Section 8.1
("""diagram is drawn from `state` (`tone`, `sources`, `output`), and every change goes out as a `tone` or `source` message,
so pages open side by side agree.
""", """diagram is drawn from `state` (`tone`, `sources`, `output`), and every change goes out as a `tone` or `source` message,
so pages open side by side agree. Which rows the diagram shows, each row's filter box, and adding, removing and
moving rows between a tone slot and a source slot are described in Section 25.5.
"""),
# Section 25.4
("""`result_code` 3 waits for the next output stream or rate; one that met no output stream or a full queue (1, 4) is
tried again at the next check, a quarter of a second later.

### 25.5 The pages
""", """`result_code` 3 waits for the next output stream or rate; one that met no output stream or a full queue (1, 4) is
tried again at the next check, a quarter of a second later.

**Rows** (Section 25.5). The gateway keeps the rows the user added, as it keeps its other generator settings. **Page to
gateway**: `{type: "generator_rows", action, slot, kind}` with `action` `add` (no `slot`), `remove` (the row's
`slot`) or `convert` (the row's `slot` and the `kind` chosen: `sine` or a source kind of code 40). Add takes the
first tone slot `tone1` to `tone3` that no row shows, as a sine, and otherwise the first such source slot with its
kept settings; it is refused when every tone and source slot has a row. Remove stops the slot if it plays (code 21 or
41), sends code 96 if it has a filter, and drops it from the rows added; the slot keeps its settings, and `tone0` and
`fra` cannot be removed. Convert of a source slot to `sine`, or of a tone slot to a source kind, takes the first free
slot of the other sort and, in one step: stops the old slot if it played; carries over the frequency, the level (a
sine's peak in dBFS and a source's level in dBFS, as each defines it), the phase and the outputs (a tone has no ramp
of its own to carry); gives a source its new kind, the kind's own sub-kind starting at its default when the kind
changes; applies the old slot's blocks to the new slot and sends code 96 to the old one; starts the new slot if the old
one played; and puts the new slot in the old one's place among the rows added. With no slot of that sort free it is
refused, and the row's message (the tone's or the source's `message`) says why. **Gateway to page**: the answer
`{type: "generator_rows_reply", action, ok, slot, from, message}` to the asking page alone, `slot` being the row's
slot after the action (the new one after a convert, the added one after an add), which the page then opens; and the
state's field `generator` gains `rows`, the slots shown in their order (`tone0`, the rows added, every other slot
that plays or has a filter, `fra`), `added`, the rows added, and `engine_slots`, the slots whose bit of code 43 is set
(null before the first status). A slot whose bit is set without a filter the gateway knows, such as one loaded before
the gateway started, counts as having a filter.

### 25.5 The pages
"""),
# Section 25.5, the first paragraph
("""The Generator page's tone and source dialogs carry a filter line: the filter's summary and an Edit button that opens
the filter editor, a non-modal dialog for that slot: the block list (add a block of any kind, its fields, bypass, move
up or down, remove), the response of the blocks being edited (magnitude, phase and group delay, from previews), and
Apply, Off and Close. The FRA page carries the same line for its excitation (slot `fra`). The editor is one script,
`frontend/web/genfilter.js`, shared by both pages; its explanations sit behind information icons (Section 9.3).
""", """The Generator page's block diagram shows the rows of `generator.rows` (Section 25.4): the tone generator (tone 0)
first, which stays a sine and cannot be removed, and the FRA excitation last, both always; between them the rows the
user added and every other slot that plays or has a filter, so that nothing plays unseen. Each row has a filter box
between its block and the output buses, on the row's wire, which is drawn through it in the accent colour while the
row plays. The box reads "No filter", dimmed, or a short summary of the active blocks ("High-pass 20 Hz, peaking 1 kHz
+6 dB") over a second line with the sections, the taps and the FIR's delay; it adds "(not loaded)" as a warning when
the engine does not have the filter, says so when every block is bypassed, and warns of a filter the engine reports
that the gateway does not know. A click on the box opens the filter editor for that slot beside it, a non-modal
dialog: the block list (add a block of any kind, its fields, bypass, move up or down, remove), the response of the
blocks being edited (magnitude, phase and group delay, from previews), and Apply, Off and Close. The editor is one
script, `frontend/web/genfilter.js`, which only the Generator page loads; its explanations sit behind information
icons (Section 9.3). The dialogs and the FRA page have no filter line: the excitation's filter is set from its box.

An Add button below the last row asks the gateway for a row: a free tone slot (Tone 2 to 4) as a sine if one is free,
otherwise a free source slot (Source 1 to 8) with its kept settings, and the new row's settings open at once. Add is
disabled, with the reason behind an information icon, when every tone and source slot has a row. Each row but the
tone generator and the excitation has a remove button (×) in its head, which stops its signal, switches its filter off
and hides it; the slot keeps its settings for its next use. One list of signals serves every added row: the tone
dialog of Tone 2 to 4 has a Kind list with Sine and the source kinds, and the source dialog's Kind list offers Sine.
Choosing Sine for a source, or another kind for a tone, moves the row to a free slot of the other sort, its settings
and its filter with it (Section 25.4), and the row takes that slot's name ("Tone 3", "Source 2"), so that the lock-in
page's tone numbers still match; its settings open in the other dialog. With no slot of that sort free the choice is
refused, the Kind list returns to what the row plays, and the row's message says why. The tone generator's dialog has
no Kind list.
"""),
("""while a measurement runs. A filter line reads "none", the summary, or the summary with "(not loaded)" as a warning.
""", """while a measurement runs. The Add button and its information icon are in the page's markup, so that `header.js` gives
the icon its behaviour, and `generator.js` moves them into the diagram at each build of it.
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
