"""frontend/README.md: the filter on each generator source (interfaces.md, Section 25): the module, the shared
editor, the message, the pages and the checks. Keeps line endings. Usage: python edit_readme.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/README.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("`input_filter` (the input filter's designs with SciPy, its limits, presets and the response, impulse and step the "
 "Filters page plots), ",
 "`input_filter` (the input filter's designs with SciPy, its limits, presets and the response, impulse and step the "
 "Filters page plots), `genfilter` (the filter on each generator source: its blocks, their design as sections and a "
 "linear-phase FIR, its limits and the response the editor plots), "),
("the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20), ",
 "the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20), "
 "`genfilter.js` (the filter editor of a generator slot, shared by the generator page and the FRA page, Section 25), "),
("`calibration_end_to_end_check.py` |",
 "`calibration_end_to_end_check.py`, `genfilter_check.py`, `genfilter_page_check.js` |"),
("""  axes; a table gives per output the rms, peak, crest factor, DC, frequency and the strongest tone.

Settings are shared by every page of one gateway, so a generator page beside the main page shows the same sources.
""", """  axes; a table gives per output the rms, peak, crest factor, DC, frequency and the strongest tone.
- **Filters** (`notes/framework/interfaces.md`, Section 25): the tone and source dialogs have a line with the slot's
  filter and an Edit button that opens the filter editor (`genfilter.js`), a dialog of its own that is not modal: the
  blocks in order (high-pass and low-pass of the input filter's families, peaking, notch, low and high shelf, a graphic
  equaliser of octave or third-octave bands, a linear-phase FIR from a wanted response), each with its fields, Bypass,
  Up, Down and Remove; the magnitude, phase (less the FIR's constant delay) and group delay of the blocks being edited;
  and Apply, Revert, Off and Close (or Escape). The gateway designs the filter at the output's rate
  (`scm_client/genfilter.py`) and loads it into the engine (codes 93 to 95: the sections, the taps eight at a time,
  then apply; code 96 removes it). What plays in the slot plays through it, measurement runs included, and nothing
  divides it out; a level set is the level before the filter. After a new engine, output stream or sample rate the
  gateway loads every slot's filter again, designed for the new rate.

The editor sends `{type: "genfilter", slot, action, blocks}` with `slot` one of `tone0` to `tone3`, `source0` to
`source7` and `fra`, and `action` `preview`, `apply` or `off`. A preview is answered to that page alone as
`{type: "genfilter_view", slot, fs, output, ok, summary, sections, parallel, taps, delay_ms, streaming_ok, problems,
f, mag_db, phase_deg, gd_ms}` (the plots on 600 points from 10 Hz to 0.45 fs; `output` false when there is no output
stream and the design is made at the rate seen last, or 48 kHz); a refused design has `ok` false and its reason, naming
the block, first in `problems`. The state's field `generator` holds `filters`, per slot with a filter its `blocks`,
`summary`, `sections`, `parallel`, `taps`, `delay_ms`, `streaming_ok` (false above 1023 taps: noise and sweeps refuse
it), `message`, `loaded` (the engine has it for the present output), `fs` and `in_engine` (the slot's bit of code 43),
and `filter_messages`, the last reply per slot.

Settings are shared by every page of one gateway, so a generator page beside the main page shows the same sources.
"""),
("""Section 21.

A cancelled or failed run leaves the last completed result available.""",
 """Section 21. **Excitation filter** below the setup shows the filter of the excitation's generator slot (`fra`), and
Edit opens the same filter editor as the generator page's dialogs; the stepped sine and the impulse method's
excitation play through it, and the result contains it. It cannot change while a run is in progress.

A cancelled or failed run leaves the last completed result available."""),
("""runs `plot.js` and `generator.js` in Node against stand-ins for the document and the WebSocket, feeds them the
gateway's messages and checks the diagram (boxes, routing, wires), the messages the controls send, the dialogs (not
modal, placed beside the diagram, Escape), the preview's drawing and readout, and a gateway without an output stream.
""", r"""runs `plot.js`, `genfilter.js` and `generator.js` in Node against stand-ins for the document and the WebSocket,
feeds them the gateway's messages and checks the diagram (boxes, routing, wires), the messages the controls send, the
dialogs (not modal, placed beside the diagram, Escape), the dialogs' filter lines and their Edit buttons, the
preview's drawing and readout, and a gateway without an output stream.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\genfilter_check.py
node frontend\checks\genfilter_page_check.js
```

check the filter on each generator source without the engine and without sound. The first checks the designs against
SciPy (the cookbook sections against the bilinear transform of their analog prototypes, the high-pass and low-pass
against the input filter's, the graphic equaliser's base-10 centres and Q, the FIR from a response against `firwin2`
with its symmetry, delay and magnitude, a whole design against `sosfreqz`, the plots), the limits and refusals, and
the gateway's messages through a stand-in for the engine (codes 93 to 96 with their arguments, the state field
`generator.filters`, previews to one page, refusals keeping the previous filter, the load again after a new output
stream or rate, a gateway without an engine). The second runs `genfilter.js` in Node and checks the editor: its
dialog and information icons, opened without being modal and shut by Close and Escape, blocks of every kind added,
edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view drawn, the
summary line, Revert, the FRA's slot held during a run, and the pages' markup.
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
