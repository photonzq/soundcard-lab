"""frontend/README.md: the generator page, the output monitor, plot.js, the sending rule and the new checks."""
import pathlib

P = pathlib.Path(r"frontend\README.md")
raw = P.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:90]
    s = s.replace(old, new)


rep("""commands, forwards them, and computes the spectrogram and the measurements. The interfaces between the engine, the gateway and
the page are specified""", """commands, forwards them, and computes the spectrogram and the measurements. A second page, the generator page, shows
the generator as a block diagram, with the routing of the tone and the sources to the outputs, beside a preview of
what the engine gives the output device in time and in frequency. The interfaces between the engine, the gateway and
the pages are specified""")
rep("""`processing` (the reference scope, spectrum and spectrogram rows), `measure` (the measurements), `accent` (the Windows accent colour) |""",
    """`processing` (the reference scope, spectrum and spectrogram rows), `measure` (the measurements), `monitor` (the generator page's preview of the output ring), `accent` (the Windows accent colour) |""")
rep("""| Page | `frontend/web/` | `index.html`, `style.css` (every colour with its source), `colormaps.js` (the spectrogram's colour maps), `app.js` (drawing and controls) |""",
    """| Pages | `frontend/web/` | `index.html`, `style.css` (every colour with its source), `colormaps.js` (the spectrogram's colour maps), `app.js` (drawing and controls), `plot.js` (the plot area and axes both pages use), and the generator page `generator.html` with `generator.js` |""")
rep("""`engine_results_check.py`, `end_to_end_check.py`, `input_processing_check.py` |""",
    """`engine_results_check.py`, `end_to_end_check.py`, `input_processing_check.py`, `generator_page_check.js`, `generator_render_check.py`, `gateway_send_check.py` |""")
rep("""## Checks
""", """## The generator page

`http://127.0.0.1:8765/generator`, linked from the main page's header, shows the block diagram at the left and the
preview at the right (`notes/framework/interfaces.md`, Section 8.1).

- **Blocks**: the tone and sources 1 to 8, each with an On box, a Settings button and a line that says what it plays.
  Settings opens the block's settings beside the diagram, in a dialog that is not modal, so the diagram and the preview
  stay in use while it is open; Close or Escape shuts it. A changed setting is sent at once: a playing block changes
  with a cross-fade, a stopped one keeps it for its next start.
- **Routing**: a bus per output channel with a check box where each block's wire crosses it; ticked, the block plays
  on that output. A block keeps at least one output (its On box switches it off). The wires of what plays are drawn in
  the accent colour, through the sum and level limit (with the count of clipped samples) to the output device.
- **Preview**: the trace and the spectrum of the frames the engine hands the device, after the sum and the limit,
  read from the engine's output ring only while a generator page is open; a folded box sets the span, the trigger (a
  rising edge on an output, or free running), the vertical range, the FFT length, the window, the averaging and the
  axes; a table gives per output the rms, peak, crest factor, DC, frequency and the strongest tone.

Settings are shared by every page of one gateway, so a generator page beside the main page shows the same sources.
The gateway gives every page its own queue of messages and never waits for one: a page that stops reading misses
only its own messages and is closed after 5 s.

## Checks
""")
rep("""```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\end_to_end_check.py --silent
```
""", """```powershell
node frontend\\checks\\generator_page_check.js
```

runs `plot.js` and `generator.js` in Node against stand-ins for the document and the WebSocket, feeds them the
gateway's messages and checks the diagram (boxes, routing, wires), the messages the controls send, the dialogs (not
modal, placed beside the diagram, Escape), the preview's drawing and readout, and a gateway without an output stream.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\generator_render_check.py
```

renders the generator page in a headless Microsoft Edge with a fresh temporary profile against a stand-in gateway that
sends synthetic messages (no engine, nothing played), checks that every routing box sits on its crossing and that no
block's text overflows, opens a dialog, and saves screenshots.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\gateway_send_check.py
```

checks the gateway's sending with stand-in pages: a page that stops reading holds up neither the broadcasts nor the
other pages, misses only its own messages, and is given up after the send timeout.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\end_to_end_check.py --silent
```
""")
rep("""off, and after a change of frequency. With `--exclusive-input` the input is opened in exclusive mode, which""",
    """off, and after a change of frequency. With `--quiet-output` the engine opens the output but nothing is played, and
the check reads the generator page's preview of that silence (kinds 5 and 6, the readout, and that the main page gets
none of it). With `--exclusive-input` the input is opened in exclusive mode, which""")
out = s.replace("\n", "\r\n") if crlf else s
P.write_bytes(out.encode("utf-8"))
print("README written", "CRLF" if crlf else "LF")
