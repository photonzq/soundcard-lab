"""framework_plan.md Section 119 (appended at the end): a tone or a source on with no output, to serve as another row's
modulating signal. What stops it at the page, the gateway and the engine, what the engine already does, the three
ways of saying "no output" (Table 301) and what the page would show, with the questions for the user. The file keeps
its line endings; the section must not be there yet.

Usage: python notes_no_output_question.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "\n## 119." in s:
    raise SystemExit("Section 119 is there already")

SECTION = """
## 119. A tone or a source on with no output, as a modulating signal

The user asked that the Generator page let a tone or a source be on while no output is wired to it, since such a row
can be another row's modulating signal (interfaces.md, Section 42.1: a part can take "another row", whose being heard
"is up to its own crossings"). Today a row that is on always plays on at least one output, so a row used only to
modulate is heard as well.

### 119.1 What stops it now

1. **The page.** A crossing's box routes a row to an output; unticking a row's last box is refused with the note
   "Tone 2 keeps at least one output; its On box switches it off" (`route` in `frontend/web/generator.js`;
   interfaces.md, Section 8.1, "Routing"). The page reads a mask of 0 as every output (`maskOf`).
2. **The contract.** A row's `channels` is a mask of outputs in which 0 means every output (`gen_outputs_mask` in
   `gateway/src/generator.cpp`); a row that names none takes outputs 1 and 2 (mask 3, Section 68's default).
3. **The engine.** Codes 20 (`TONE_SET`, `iargs[0]`) and 40 (`SOURCE_SET`, `iargs[1]`) read a mask of 0 as every
   output channel and any other mask as that mask within the stream's channels (`engine/apps/engine_main.cpp`). A row
   cannot be told to play nowhere, except by a mask whose bits all lie above the stream's channels, which the engine
   reduces to nothing; that is an accident of the code, not a use the contract names.
4. **Off is gone.** A row switched off is taken out of the engine, so as a modulating signal it gives 0.

**What the engine does already.** It renders each source of a row and adds each sample to the row's signal, the one a
modulated row reads (`record` in `render_source`, `engine/src/generator.cpp`; `gm->out` in `gen_mod.cpp`), before it
adds the sample to the outputs of its mask. A source whose mask names no output is rendered, feeds its row's signal and
reaches no output. So nothing in the rendering changes: only the way the page, the gateway and the engine say "no
output".

### 119.2 Three ways of saying "no output"

*Table 301. The ways a row could be on with no output, what each changes and what can happen.*

| Way | What changes | What can happen |
|---|---|---|
| (a) A value of its own, `channels: -1` | The page sends -1 when the last box is unticked; the gateway keeps it in its state and in presets as it is and sends the engine a mask with a flag bit above every output (bit 32 of the 64-bit argument), which the engine reads as no output; 0 stays every output | Nothing saved or sent before changes meaning; a client that does not know -1 sees a negative mask (the page's own code and the gateway's are changed together) |
| (b) 0 means no output, every output the full mask | The contract, the gateway, the engine's codes and the page | The plainest meaning, but everything that sends 0 for every output goes silent: the Python checks do (`end_to_end_check.py`, `lockin_end_to_end_check.py`, `histogram_live_check.py` and others send `channels=0`), and presets or scripts may |
| (c) A switch of its own beside the crossings, as `heard: false` | A field per row and a control on each row; the crossings keep their outputs while the row is not heard | The outputs come back as they were when the row is heard again, at the cost of one more control on every row; two controls that both silence a row |

The suggestion is (a): it adds the one meaning that was missing and changes none that exists.

### 119.3 What the page would show

- Unticking a row's last box is allowed; the row stays on with no box ticked, and ticking a box sends that output
  alone. The note of 119.1, item 1, goes.
- The playing line under the diagram names the row as playing on no output, "Tone 2 (no output)".
- A row that is on with no output and that no row takes as its modulating signal plays for nothing: the page could warn
  of it on the warnings line, in the caution colour, "Tone 2 plays on no output and modulates no row".
- The main page's tone generator is the Generator page's Tone 1: if Tone 1 has no output, Start tone on the main page
  starts it on none, and the main page would need to say so.

The questions for the user: which way (Table 301), and whether the page warns of a row on with no output that
modulates no row.
"""
s = s.rstrip("\n") + "\n" + SECTION
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"framework_plan.md written ({'CRLF' if crlf else 'LF'})")
