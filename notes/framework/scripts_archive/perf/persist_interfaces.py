"""interfaces.md: the views row (hidden tab), Section 8 (a newer frame of a view replaces a waiting one), Section 24.5 (the zero-run coding, the page's colouring) and 24.6 (the checks), as first written; persist_inline_edits.py holds the corrections made after.

    python persist_interfaces.py notes/framework/interfaces.md"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:90]
    s = s.replace(old, new)

rep(''' `out_scope`, `out_spectrum`, `lockin`, `meters` and `impedance` are sent only to a page that asks for them, and a `views` message without such a field leaves it off. A view newly asked for gets its newest trace at once |''',
    ''' `out_scope`, `out_spectrum`, `lockin`, `meters` and `impedance` are sent only to a page that asks for them, and a `views` message without such a field leaves it off. A view newly asked for gets its newest trace at once. While its tab is hidden (`document.hidden`) the main page asks for no `scope`, `spectrum` or `persist`, whose newest frame is all it would draw, and for them again when the tab shows; the spectrogram's rows and the readout keep coming (Section 24.5) |''')

rep('''the gateway's loop nor the other pages. Check: `frontend/checks/gateway_send_check.py`.''',
    '''the gateway's loop nor the other pages. Check: `frontend/checks/gateway_send_check.py`. A frame of a view of which a
page shows only the newest (`scope`, `spectrum`, `persist`, `out_scope`, `out_spectrum`) takes the place of a frame of
the same view still waiting in that page's queue (`gateway/src/server.cpp`, `send_view_latest`), so that a slow
connection gets the newest trace or picture next instead of a backlog of old ones; spectrogram rows, lock-in frames and
text messages wait their turn.''')

rep('''32 bytes (width, height, generation and flags as 32-bit unsigned integers; the traces counted and the page's `seq` as
64-bit floats), then the bytes. The gateway forwards only pictures that carry its latest tag.''',
    '''32 bytes (width, height, generation and flags as 32-bit unsigned integers; the traces counted and the page's `seq` as
64-bit floats), then the bytes. When the header's `flags` has bit 8 (256) set, the bytes are zero-run coded
(`gateway/src/zero_runs.h`): tokens of the number of zero bytes and the number of literal bytes that follow, both
unsigned LEB128 (7 bits per byte, least significant first, the high bit set on every byte but the last), then the
literal bytes, until the $C\\,W\\,H$ bytes are filled; a literal may hold gaps of up to two zeros, which a token of their
own would make longer. The other bits of `flags` are the engine's result flags. The gateway codes each picture once for
every page, in one pass (0.11 ms for a picture of $1168 \\times 219$ pixels and two channels on the Windows computer,
0.14 ms on the Linux one), and sends it uncoded, without the bit, when the coding would be longer (a picture lit almost
everywhere). In the live measurements the pictures were 4 to 11 % lit and their coding 8 to 13 times smaller
(performance_review.md, The persistence after its fixes). The gateway forwards only pictures that carry its latest tag.''')

rep('''**Page.** The main page draws a picture only while it carries the page's latest `seq`, scaled to the plot from `x0` over
$W\\,dx$, in place of the newest trace. In the channel's colour a pixel's opacity is $b/255 = \\sqrt{F h /
h_\\mathrm{max}}$; with the colour map (the spectrogram's) the share $s = (b/255)^2$ picks the colour and the opacity is
$\\min(1, s/0.2)$, so that pixels below a fifth of the brightest fade into the background.''',
    '''**Page.** The main page draws a picture only while it carries the page's latest `seq`, scaled to the plot from `x0` over
$W\\,dx$, in place of the newest trace. In the channel's colour a pixel's opacity is $b/255 = \\sqrt{F h /
h_\\mathrm{max}}$; with the colour map (the spectrogram's) the share $s = (b/255)^2$ picks the colour and the opacity is
$\\min(1, s/0.2)$, so that pixels below a fifth of the brightest fade into the background. The page colours a picture
when it first draws it (of several pictures between two frames of the display only the newest), straight from the
zero-run coding so that the runs of zeros are never visited, each byte through a table of its 256 colours, onto one
canvas for all channels, which it keeps while the picture's size stays; where two channels light the same pixel, the
later channel's colour goes over the earlier one's (source-over without premultiplying: $\\alpha = \\alpha_t + \\alpha_b
(1 - \\alpha_t)$, each component $(c_t \\alpha_t + c_b \\alpha_b (1 - \\alpha_t))/\\alpha$, rounded), as one channel's
layer drawn over the other's. While a picture is shown, a scope frame alone does not redraw the scope, since its trace
is not drawn; the pictures redraw it, at most about 10 times a second.''')

rep('''`frontend/checks/persistence_render_check.py` plays a 1 kHz tone at −20 dBFS through the default output and drives the
page in a headless Edge: with the generator trigger and a span of 2 ms the page receives pictures of the plot's size,
498.5 traces are counted per second against the 500 of the rule, the per-sample and seconds settings are flagged, the
picture has faded to 0 two seconds after the scope stopped, and the page raises no JavaScript error.''',
    '''`frontend/checks/persistence_render_check.py` plays a 1 kHz tone at −20 dBFS through the default output and drives the
page in a headless Edge: with the generator trigger and a span of 2 ms the page receives pictures of the plot's size,
498.5 traces are counted per second against the 500 of the rule, the per-sample and seconds settings are flagged, the
picture has faded to 0 two seconds after the scope stopped, and the page raises no JavaScript error.
`gateway/checks/zero_runs_check.cpp`: codings worked out by hand byte by byte (3 zeros, 5 6 0 7, 3 zeros, 9 codes to
`03 04 05 06 00 07 03 01 09`; a run of 20 000 zeros takes the three-byte count `a0 9c 01`), round trips of pictures of
$1168 \\times 219$ pixels and two channels (a tone's band, noise lit everywhere, which codes to $N + 4$ bytes, and an
all-dark picture, 4 bytes), the decoder refusing a coding cut short, filling too few or too many bytes, or a count that
never ends, and the time to code a picture (at most 1 ms). `frontend/checks/page_logic_check.js` (persistence
pictures): the page's decoding of the same hand-worked codings, a coded and an uncoded picture fed through the
connection with every pixel against the formulas above (channel colour and colour map, channel 2 over channel 1), the
canvas kept for a second picture of the same size and replaced for another size, a scope frame drawing nothing while a
picture is shown, and the views asked for while the tab is hidden and shown again. Measured live,
`frontend/tools/persist_measure.py` compares the traces counted per second of capture with the trigger's rule and
reads the skipped and dropped counts and the pictures published and received (performance_review.md).''')

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print("ok, crlf" if crlf else "ok, lf")
