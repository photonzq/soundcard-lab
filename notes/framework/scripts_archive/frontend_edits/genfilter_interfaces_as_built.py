r"""interfaces.md, Sections 25.4 and 25.5: the details the contract left open, as the gateway and the pages build them.
Two paragraphs added after the last paragraph of each; nothing else is touched. Keeps line endings.
Usage: python edit_interfaces_25.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/interfaces.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")

old_4 = """engine, output stream or sample rate the gateway designs and loads every slot's filter again.

### 25.5 The pages
"""
new_4 = """engine, output stream or sample rate the gateway designs and loads every slot's filter again.

As built, the gateway settles what the table leaves open: a cookbook section's frequency lies from 0.1 Hz to
$0.45 f_s$, its $Q$ from 0.1 to 100 and its gain within $\\pm 30$ dB; a response has 1 to 256 points with levels
within $\\pm 60$ dB; a graphic block gives one gain per band. A view also carries `output` (false without an output
stream, when it is designed at the rate seen last, or 48 kHz), `ok`, `parallel` and `streaming_ok`; a refused design
has `ok` false and its reason first in `problems`, while a graphic band left out is a problem that does not refuse.
`phase_deg` is the phase less the FIR's constant delay $(L-1)/(2 f_s)$, which `gd_ms` includes. Each entry of
`generator.filters` also carries `parallel`, `fs`, `loaded` (the engine has it for the present output stream) and
`in_engine` (the slot's bit of code 43, null before the first status), and `generator.filter_messages` holds the last
reply of every slot, also of one whose filter was refused or switched off. Apply with no blocks is Off; with every
block bypassed the gateway sends code 96 and keeps the blocks. A design, or a code 95, that is refused leaves the
previous filter. Without an engine or an output stream an applied filter is kept and loaded when one appears. The
loads of all slots go one after the other, each under a new load number. A load again that the engine refuses with
`result_code` 3 waits for the next output stream or rate; one that met no output stream or a full queue (1, 4) is
tried again at the next check, a quarter of a second later.

### 25.5 The pages
"""
old_5 = """`frontend/web/genfilter.js`, shared by both pages; its explanations sit behind information icons (Section 9.3).

### 25.6 Checks
"""
new_5 = """`frontend/web/genfilter.js`, shared by both pages; its explanations sit behind information icons (Section 9.3).

As built, the editor also has Revert, which takes back the applied blocks. It keeps each slot's blocks being edited
while the page is open, and blocks not changed there follow a filter that another page applies. `genfilter.js` builds
the dialog when it loads, before the page's own script and `header.js`, so that `header.js` gives its icons their
behaviour and Escape shuts the editor before the page's own dialogs. For the slot `fra`, Apply and Off are disabled
while a measurement runs. A filter line reads "none", the summary, or the summary with "(not loaded)" as a warning.

### 25.6 Checks
"""
for old, new in ((old_4, new_4), (old_5, new_5)):
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
