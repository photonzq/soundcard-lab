"""interfaces.md: the generator page (Sections 1, 8, 9, 15.4, references) and the gateway's sending rule."""
import hashlib
import pathlib

P = pathlib.Path(r"notes\framework\interfaces.md")
raw = P.read_bytes()
print("before:", hashlib.sha256(raw).hexdigest()[:12], "CRLF" if b"\r\n" in raw else "LF")
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:90]
    s = s.replace(old, new)


# ---- Section 1: the files of the front end ------------------------------------------------------------------------
rep("""the render-time queue, the gateway (`frontend/gateway.py`), the client package (`frontend/scm_client/`), the page
(`frontend/web/index.html`, `app.js`, `style.css`) and the front end's checks.""",
    """the render-time queue, the gateway (`frontend/gateway.py`), the client package (`frontend/scm_client/`), the pages
(`frontend/web/index.html`, `app.js`, `style.css`, the generator page `generator.html` and `generator.js`, and
`plot.js`, the drawing both pages share) and the front end's checks.""")

# ---- Section 8: what the gateway serves -----------------------------------------------------------------------------
rep("""`frontend/web` at `/static/`, the page at `/`, the lock-in page at `/lockin` (Section 16.5), the accent colours at""",
    """`frontend/web` at `/static/`, the page at `/`, the generator page at `/generator` (Section 8.1), the lock-in page at
`/lockin` (Section 16.5), the accent colours at""")

# Page to gateway: the views, the preview message, and what Run and Hold hold.
rep("""| `views` | `scope`, `spectrum`, `spectrogram`, `lockin` (true or false): the traces this page shows; the gateway sends a page only these. A new page starts with the first three; `lockin` is sent only to a page that asks for it, and a `views` message without the field leaves it off |
| `run` | `running` (false: the gateway stops sending traces) |""",
    """| `views` | `scope`, `spectrum`, `spectrogram`, `out_scope`, `out_spectrum`, `lockin` (true or false): the traces this page shows; the gateway sends a page only these. A new page starts with the first three; `out_scope`, `out_spectrum` and `lockin` are sent only to a page that asks for them, and a `views` message without such a field leaves it off. A view newly asked for gets its newest trace at once |
| `run` | `running` (false: the gateway stops sending the scope, spectrum and spectrogram; the generator page's preview and the lock-in go on) |
| `preview` | the generator page's preview of the output (Section 8.1): `span` (s, 0.0001 to 1), `trigger` (`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without one; `free`: the newest span), `channel` (output channel from 0), `level` (FS, −1 to 1), `nfft` (a power of two from 256 to 65536), `window` (as for the spectrum, and `blackmanharris7`), `average` (0: the latest FFT frame; N from 1 to 1000: an exponential average with a time constant of N frames), `pixels` (width of the time plot in device pixels). FFT frames overlap by half |""")

# Gateway to page: the output readout and the preview's settings in the state.
rep("""| `readout` | five times a second | `peaks`""",
    """| `out_readout` | five times a second, to pages that show `out_scope` or `out_spectrum` | `channels` (per output channel: the waveform measurements of Section 18 over the newest `seconds` of output, `mean`, `rms`, `ac_rms`, `max`, `min`, `pp`, `crest`, `rms_dbfs`, `freq_hz`, with `peak`, the largest magnitude; and from the preview's spectrum `tone_hz` and `tone_dbfs`, the strongest line above 10 Hz as for `peaks` below), `seconds` (0.5 once that much output has been read), `triggered`, `segments` (FFT frames in the average), `missed_frames` (output frames the gateway's reader lost), `bin_hz`, `enbw_bins`. The preview's settings travel in `state`, field `preview`: the fields of the `preview` message, with `open` (true while the gateway reads the output ring for a page), `rate` and `bin_hz` while it is open |
| `readout` | five times a second | `peaks`""")

# The binary kinds.
rep("""| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows, 4 lock-in stream frames |""",
    """| 0 | `kind` | 32-bit unsigned | 1 scope, 2 spectrum, 3 spectrogram rows, 4 lock-in stream frames, 5 the output's trace and 6 the output's spectrum (the generator page's preview, Section 8.1) |""")
rep("""channel after channel, in FS rms. Consecutive messages join without a gap unless the reader lost frames; a smaller
`x0` than the last one received means a new lock-in stream (a new output rate).
""", """channel after channel, in FS rms. Consecutive messages join without a gap unless the reader lost frames; a smaller
`x0` than the last one received means a new lock-in stream (a new output rate).

Kinds 5 and 6 have the layout of kinds 1 and 2, with one row per output channel and no cross-spectrum row: the trace
of the preview (time relative to its trigger, or to the start of the span when free-running) and its spectrum, from
0 Hz to half the output's sample rate. They are computed by the gateway (`frontend/scm_client/monitor.py`) from the
engine's output ring, which holds every block after the sources are summed and held within the level limit, as the
block goes to the device (`engine/src/output.cpp`, `output_render`); the ring is read without the engine waiting, as
in Section 2. As in the spectrum of the input, the mean of each FFT frame is removed before the transform, so a DC
source shows in the trace and in `mean` of `out_readout`, not in the spectrum. The gateway opens the output ring only
while a page shows `out_scope` or `out_spectrum`, and sends a trace only when new frames have arrived.
""")

# The sending rule, after the spectrogram's binary layout (before Section 8.1).
rep("""## 9. Colours and fonts of the page""",
    """**Sending to pages.** The gateway never waits for a page. Each page has a queue of up to 64 messages and a task of
its own that writes them to the page's WebSocket (`PageSender` in `frontend/gateway.py`); a broadcast only puts the
message in the queues. A page whose queue is full misses the newest messages, and only that page: the next `state`
carries every setting again within a second and the next trace replaces a missed one, while missed spectrogram rows
leave a gap in that page's history. A page that takes more than 5 s to take one message is given up and its connection
closed (aborted if the close is not taken within a second), so a frozen tab or a stalled connection holds up neither
the gateway's loop nor the other pages. Check: `frontend/checks/gateway_send_check.py`.

### 8.1 The generator page

The generator page, `frontend/web/generator.html` with `generator.js`, shows a block diagram of the generator beside a
preview of what the engine gives the output device, in time and in frequency. It uses only the messages above: the
diagram is drawn from `state` (`tone`, `sources`, `output`), and every change goes out as a `tone` or `source` message,
so pages open side by side agree.

- **Blocks.** The gateway's tone and sources 1 to 8 stand in a column, each with an On box (a `tone` or `source`
  message with `on`), a Settings button and a line that states what the block plays. The settings open in a dialog
  that is not modal, beside the diagram and level with its block, so the diagram and the preview stay in use; Close or
  Escape shuts it, and one dialog is open at a time. A changed setting is sent at once: a block that plays changes
  (the engine cross-fades, Section 6), and one that does not keeps it for its next start, which the diagram shows.
  The dialog's fields are those of the main page's source panel, shown only where they apply (Section 9.1).
- **Routing.** One bus per output channel runs down to the right of the blocks, with a check box where each block's
  wire crosses it: ticked, the block plays on that output (the `channels` mask; a mask of 0, every output, shows
  every box ticked). A block keeps at least one output: unticking the last one is refused with a note, and its On box
  switches it off.
- **Sum and output.** The buses pass through a block for the sum and the level limit, which shows the output stream's
  `clipped_samples`, to the output device with its name and format. The wires of every block that plays, and of the
  buses it reaches, are drawn in the accent colour.
- **Preview.** The time plot and the spectrum of kinds 5 and 6, a folded box with the `preview` settings whose summary
  states them, and a table of `out_readout` with a column per output.

The engine does not report its level limit yet (Section 15.4), so the sum block says only that it is set when the
engine starts. Checks: `frontend/checks/generator_page_check.js` (the page in Node with stand-ins),
`generator_render_check.py` (headless Edge against a stand-in gateway, no engine), the output monitor in
`processing_checks.py`, and `end_to_end_check.py --quiet-output` (the output stream open, nothing played).

## 9. Colours and fonts of the page""")

# ---- Section 9: the generator page's colours, and links ----------------------------------------------------------------
rep("""| Window controls of the plot panels |""",
    """| Links between the pages | the user's accent, dark shade 2 (`--accent-dark2`) | WinUI's `HyperlinkButtonForeground` is `AccentTextFillColorPrimaryBrush` in the light theme [U10], the accent text colour above |
| Generator page: blocks of the diagram | background `#FFFFFF`, outline `#29000000` | As the plot background and the plot frame above [U1] |
| Generator page: wires and buses that carry nothing | `#29000000`, 1 px | WinUI light theme, `ControlStrokeColorSecondary` [U1], as the plot frame |
| Generator page: wires and buses of what plays | the user's accent, dark shade 1 (`--accent-dark1`), 2 px | The accent fill colour above [U1], [U2] |
| Window controls of the plot panels |""")

# ---- Section 15.4: the level limit ----------------------------------------------------------------------------------------
rep("""## 16. The lock-in""", """### 15.4 The level limit in the state record

The engine holds every output sample within a level limit that is set when it starts (`--limit-dbfs`, −6 dBFS by
default; `engine/apps/engine_main.cpp`) and holds a tone's or a source's amplitude at it, but no client can read the
limit: the generator page's sum block can only say that it exists, and a level held at the limit shows only in the
applied level of a reply. Requested of the engine executable (the command path) and of the state record (the engine
core): the limit in dBFS as a 64-bit float in the state record, or in the reply of code 43 if the layout should not
change. Check: `layout_check.py` with the new field, and the gateway's `state` carrying it as `output_limit_dbfs`.

## 16. The lock-in""")

# ---- References ----------------------------------------------------------------------------------------------------------------
rep("""  https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font
""", """  https://learn.microsoft.com/en-us/windows/apps/design/style/segoe-fluent-icons-font
- [U10] Microsoft, WinUI (microsoft-ui-xaml), `controls/dev/CommonStyles/HyperlinkButton_themeresources.xaml`, at
  commit `43873f24f230a3825ce324b708fd7f32acdfd5ea` (MIT licence): in the `Light` dictionary, `HyperlinkButtonForeground`
  is `AccentTextFillColorPrimaryBrush` (line 20).
  https://github.com/microsoft/microsoft-ui-xaml/blob/43873f24f230a3825ce324b708fd7f32acdfd5ea/controls/dev/CommonStyles/HyperlinkButton_themeresources.xaml
""")

out = s.replace("\n", "\r\n") if crlf else s
P.write_bytes(out.encode("utf-8"))
print("after: ", hashlib.sha256(out.encode("utf-8")).hexdigest()[:12])
