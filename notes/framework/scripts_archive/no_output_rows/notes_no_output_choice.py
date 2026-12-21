"""framework_plan.md Section 119.4: the user's choice (way (b): a mask of 0 is no output; no warning) and what it
changes, place by place, as found before the change. Appended after Section 119.3, which must be the plan's last
subsection; the file keeps its line endings.

Usage: python notes_no_output_choice.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = ("The questions for the user: which way (Table 301), and whether the page warns of a row on with no output that\n"
          "modulates no row.\n")
if s.count(anchor) != 1 or "### 119.4" in s:
    raise SystemExit("anchor missing or 119.4 there already")

ADD = """
### 119.4 The user's choice: a mask of 0 is no output, without a warning

The user chose way (b): a row's mask of 0 means that it plays on no output, and every output is the full mask. The
page does not warn of a row on with no output that modulates no row; the playing line names it. Every output is said
by a mask with the bit of every output set: a mask with bits above the stream's outputs, as `0xFFFFFFFF`, is cut to
the outputs there are, so that it means every output whatever the device, as 0 did.

What changes, found before the change:

1. **The engine.** Codes 20 and 40 take the mask as it is, cut to the stream's outputs (`engine_main.cpp`); 0 plays
   on no output. Rendering is unchanged (Section 119.1).
2. **The gateway.** `gen_outputs_mask` reads 0 as no output, and a new `gen_every_output` gives every output where
   the code meant it (the second channel of a file played as two rows, `generator.cpp`). Its own senders that meant
   every output by 0 send the full mask: the offset measurement's burst (`delta.cpp`, whose own setting keeps 0 for
   every output) and a sweep's saved tone when the record lacks its mask (`sweeper.cpp`, the default outputs 1 and 2
   as elsewhere). Presets write a row of no output as an empty list and read it so, for the generator's tones and
   sources only; `"all"` is the full mask (it was 0), so files saved before keep their meaning.
3. **The pages.** The Generator page reads a mask as it is, so a row of mask 0 shows no box ticked; unticking a row's
   last box sends mask 0 and the row stays on; the FRA stimulus and a sweep's row still keep at least one output; the
   playing line names a row on with no output, "Tone 2 (no output)". The main page's output boxes show mask 0 as none
   ticked; its Start tone and Start source still ask for a ticked output ("Tick at least one output."), since on that
   page a row is started to be heard. The Calibration page counts tone 1 as playing on an output only when its mask
   names it.
4. **The checks and the contract.** The Python checks that started a tone on every output with `channels=0` send the
   full mask, as do the engine commands of `engine_results_check.py` and `passthrough_live_check.py`; the page checks'
   states that meant every output by 0 say the full mask or the outputs they mean; interfaces.md (Sections 5, 8.1 and
   42.1) and preset_file_format.md say the new meaning.
"""
s = s.replace(anchor, anchor + ADD)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"framework_plan.md written ({'CRLF' if crlf else 'LF'})")
