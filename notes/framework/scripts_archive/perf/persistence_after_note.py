"""performance_review.md: the section "The persistence after its fixes" (whether traces are lost, what compressing the
pictures saves and costs, what was changed, the measurements again with Figure 1, where the page's time goes, five
pictures a second, a hidden tab, the engine's heartbeat lapse on Windows, what is left), the persistence section's
last paragraph pointing to it, the review's list and "What to do first" brought up to date, and the measuring commands.
Idempotent: it skips when the new section is there.

    python persistence_after_note.py notes/framework/performance_review.md"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "## The persistence after its fixes" in s:
    print("already there")
    sys.exit(0)


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:90]
    s = s.replace(old, new)


rep('''What would reduce it: the picture is mostly zeros (in the persistence check about a fifth of its bytes are lit), so a
run-length coding of the zeros, or the browser's own compression of the WebSocket (permessage-deflate, not built into
the gateway's CivetWeb), would shrink it several times; sending a picture only when it changed, or at most 5 times a
second, halves it at once; the page could keep one canvas and one ImageData per channel instead of making new ones for
every picture (two images of 1 MB each per picture here, and their canvases) and colour through a look-up table of 256 entries.
None of these is built.''',
    '''The next section asks whether traces are lost, measures what each way of reducing the data would save and cost, and
measures the persistence again after the changes that were made.''')

rep('''8. Hidden tabs keep all their traffic: no page reacts to `visibilitychange`, and the gateway keeps sending every view.''',
    '''8. Hidden tabs keep all their traffic: no page reacts to `visibilitychange`, and the gateway keeps sending every view.
   The main page now leaves out its scope, persistence and spectrum while hidden (The persistence after its fixes).''')

rep('''Then the queues (by bytes, reported drops, the 5 s give-up), the persistence pictures, the Lock-in page's per-pixel
drawing and the Meters page's layouts, and the engine's directory object on Linux.''',
    '''Then the queues (by bytes, reported drops, the 5 s give-up), the persistence pictures (done: The persistence after
its fixes), the Lock-in page's per-pixel drawing and the Meters page's layouts, and the engine's directory object on
Linux.''')

section = r'''## The persistence after its fixes

The persistence added about 5 MB/s to the main page and cost it about ten frames a second over the network (the
section before). This section first settles whether traces are lost on the way, since that decides what the picture
can be trusted for, then measures what compressing the pictures would save and cost, and measures the persistence
again after the changes.

### No trace is lost in the engine

The engine counts the traces into the picture on its processing thread (interfaces.md, Section 24.1), and the page
receives only pictures of the accumulated buffer, each holding every trace counted until then. A picture that the
gateway's queue replaces, the network delays or the page does not draw therefore loses no count: the next picture holds
it. The engine's own losses are counted in every picture: `skipped`, the traces that overlapped the one before, were
overwritten in the ring before they were copied or contain a break, and `dropped`, the triggers lost to the scope's
full queue of 1024. The tool `frontend/tools/persist_measure.py` plays a tone, sets the generator trigger and compares
the traces counted per second of capture time, from each picture's `records` and the capture index after its latest
trace (`end_index`), with what the trigger allows.

With the generator trigger the scope triggers once per period $P$ of the tone, counted in frames. Traces do not
overlap, so a span of $S$ frames takes every $\lceil S/P \rceil$-th trigger, and the engine should count

$$R = \frac{f_s}{P\,\lceil S/P \rceil}$$

traces per second, with $f_s$ the sample rate. For a 1 kHz tone at $f_s = 48\,000$ Hz the period is $P = 48$ frames; a
span of 2 ms is $S = 96$ frames, $\lceil 96/48 \rceil = 2$ and $R = 48\,000/(48 \times 2) = 500$ per second; a span of
1 ms gives $\lceil 48/48 \rceil = 1$ and $R = 1000$ per second. Measured on Windows with the changed gateway, 10 s per
case:

| Persistence, span | Traces expected per second | Counted per second of capture | Skipped | Dropped | Pictures published, received |
|---|---|---|---|---|---|
| 32 traces, 2 ms | 500 | 500.00 (5070 in 10.14 s) | 0 | 0 | 97, 97 |
| 32 traces per sample, colour map, 2 ms | 500 | 500.00 (5040 in 10.08 s) | 0 | 0 | 95, 96 |
| 32 traces, 1 ms | 1000 | 1000.00 (10 190 in 10.19 s) | 0 | 0 | 96, 96 |
| Infinite, 2 ms | 500 | 500.00 (5070 in 10.14 s) | 0 | 0 | 96, 96 |

The published and received counts are read a few milliseconds apart, so they may differ by one at either end. With the
gateway before the changes the first three cases gave the same counts (500.00, 500.00 and 1000.00 per second, none
skipped or dropped), and every picture published reached the page. The triggers that the rule leaves out are left out
by design: with a span longer than the tone's period the scope takes only every $\lceil S/P \rceil$-th trigger (every
second one at 2 ms), because a trace never overlaps the one before; those triggers never become traces and do not count as
skipped. In one run the gateway lost the engine's heartbeat and sent its settings again, which starts the picture
anew (The engine's heartbeat lapsed once on Windows, below); the counts then restart from zero, but no trace is skipped.

Counting every trace does not mean that every trace can be seen. Trace $n$ weighs $e^{\lambda n}$ with
$\lambda = \ln 255 / L$ for a length of $L$ traces (interfaces.md, Section 24.2). The brightest pixel, which every trace
crosses, holds $h_\mathrm{max} = \sum_{k \le N} e^{\lambda k} \approx e^{\lambda N}/(1 - e^{-\lambda})$ after trace
$N$, and a pixel that only the trace $a$ traces earlier crossed holds $e^{\lambda (N - a)}$. Its share is
$F = e^{-\lambda a}(1 - e^{-\lambda})$, and its byte $b = \mathrm{round}(255\sqrt{F})$ stays at 1 or more while
$255\sqrt{F} \ge 1/2$, that is while

$$a \le \frac{\ln\!\big(510^2\,(1 - e^{-\lambda})\big)}{\lambda}.$$

For $L = 8$: $\lambda = 0.6927$, $1 - e^{-\lambda} = 0.4998$ and
$a \le \ln(129\,986)/0.6927 = 11.775/0.6927 = 17.0$ traces. For $L = 32$: $\lambda = 0.1732$,
$1 - e^{-\lambda} = 0.1590$ and $a \le \ln(41\,356)/0.1732 = 10.630/0.1732 = 61.4$ traces. For $L = 128$:
$\lambda = 0.04329$, $1 - e^{-\lambda} = 0.04237$ and $a \le \ln(11\,020)/0.04329 = 9.307/0.04329 = 215$ traces. At 500 traces a second a single trace that differs from the rest, as a glitch does,
therefore stays visible for 34 ms with 8 traces, 123 ms with 32 and 430 ms with 128. The engine publishes a picture
every 0.1 s, so with 8 traces such a trace shows in a picture only if it falls in the last 34 ms before one, about one
time in three; with 32 traces it always shows at 500 traces a second and about six times in ten at 1000 a second (a
span of 1 ms, 61 ms visible); with 128 traces it shows in about four pictures. For rare events the longer lengths, or
the lengths in seconds, are the ones to use.

### What compressing the pictures saves and costs

Twelve pictures of each case of the table above were kept (`persist_measure.py --save-pictures`) and coded in four
ways: the zero-run coding (here a token per stretch of zeros and of lit bytes), deflate (zlib) at levels 1 and 6, and
deflate at level 1 after the zero-run coding. Python's zlib module is the C library, so its times are the library's
own, on the Windows computer. Each picture has 511.6 kB; the means per picture:

| Pictures | Lit bytes | Zero-run coding | Deflate, level 1 | Deflate, level 6 | Zero-run, then deflate level 1 |
|---|---|---|---|---|---|
| 32 traces, 2 ms | 8.7 % | 46.0 kB | 22.4 kB in 2.10 ms | 17.9 kB in 5.91 ms | 18.9 kB in 0.91 ms |
| 32 traces per sample, colour map | 7.9 % | 41.4 kB | 24.1 kB in 2.28 ms | 20.3 kB in 5.94 ms | 20.6 kB in 0.97 ms |
| 32 traces, 1 ms | 3.8 % | 19.9 kB | 10.5 kB in 1.25 ms | 7.6 kB in 3.07 ms | 7.5 kB in 0.30 ms |
| Infinite, 2 ms | 10.6 % | 54.8 kB | 42.6 kB in 2.14 ms | 41.1 kB in 4.58 ms | 38.1 kB in 1.23 ms |

The lit bytes lie in long stretches, so the zero-run coding alone shrinks a picture 9 to 26 times. It is built: the
gateway's coder (`gateway/src/zero_runs.cpp`, which also keeps gaps of up to two zeros in a literal) takes 0.11 ms per
picture on the Windows computer and 0.14 ms on the Linux one (`zero_runs_check`), about 0.1 % of a core at 10 pictures
a second; it needs no library, and it lets the page skip the zeros when it colours a picture. Deflate after it would
shrink the pictures a further 1.4 to 2.7 times, from 0.20 to 0.55 MB/s to 0.08 to 0.38 MB/s at 10 pictures a second,
for 0.3 to 1.2 ms of the gateway per picture (0.3 to 1.2 % of a core) and an inflation in the page, which a browser does
only asynchronously (`DecompressionStream`) or for a whole connection (permessage-deflate). Deflate is not built: the
gateway would need zlib on both systems, and the Windows build has none (zlib comes only with HDF5 in the packaged
build); CivetWeb's own permessage-deflate is an experimental interface that deflates each message once per connection,
and only messages over 100 kB, which the coded pictures no longer are. Deflating the raw pictures, without the zero-run
coding, would cost 1.3 to 2.3 % of a core at level 1 and 3 to 6 % at level 6 for pictures about as large as the
coded and deflated ones.

### What was changed

The gateway codes each picture once for every page and sends it with bit 8 (256) of the frame's flags; a picture whose
coding would be longer goes uncoded (interfaces.md, Section 24.5). A frame of a view of which a page shows only the
newest (the scope, the spectrum, the persistence, the output's trace and spectrum) now takes the place of a frame of
the same view still waiting in that page's queue (Section 8), so that a slow connection gets the newest picture next
rather than a backlog of old ones. The page colours a picture when it first draws it, straight from the coding so that
the runs of zeros are never visited, through a table of each byte's 256 colours, onto one canvas for all channels that
it keeps while the picture's size stays; where two channels light the same pixel, the later channel's colour goes over
the earlier one's as one layer drawn over the other did. While a picture is shown, a scope frame alone no longer
redraws the scope, since its trace is not drawn; only the pictures do. While its tab is hidden, the main page asks for
no scope, persistence or spectrum frames.

Three things were not changed, after checking. The engine already publishes a picture only when it counted a trace
since the last one or, with a length in seconds, while the picture still fades (`engine/src/live.cpp`, `live_poll`),
so pictures are already sent only when they changed. The main page shows every channel of the scope and has no switch
per channel, so there is no hidden channel to leave out. The rate of 10 pictures a second stays (Five pictures a second,
below).

### Measured again

The same measurement as in the section before, with the changed gateway and page (Figure 1):

| | Windows, local: off | on | Linux, cable: off | on | Linux, Wi-Fi: off | on |
|---|---|---|---|---|---|---|
| Data received (kB/s) | 933 | 1024 | 905 | 1137 | 899 | 1142 |
| Persistence pictures: per second, size | - | 9.5, 9.8 kB | - | 9.3, 25.2 kB | - | 9.5, 24.7 kB |
| Drawn frames per second, of 60 | 57.4 | 60.0 | 59.9 | 59.6 | 57.9 | 59.1 |
| Spectrogram messages: interval standard deviation, largest (ms) | 1.0, 41 | 0.8, 39 | 3.8, 67 | 2.7, 53 | 6.3, 76 | 5.9, 67 |
| Renderer main thread busy (%) | 14.3 | 14.5 | 13.4 | 14.9 | 13.0 | 14.5 |
| Browser CPU (% of one core) | 72.5 | 56.5 | 61.3 | 58.6 | 61.7 | 63.0 |
| Engine CPU (%) | 2.2 | 2.8 | 3.3 | 4.9 | 3.3 | 4.9 |
| Gateway CPU (%) | 2.5 | 3.5 | 1.4 | 1.7 | 1.5 | 1.7 |

![Figure 1](figures/performance_persistence.png)

Figure 1. The main page with the scope's persistence off and on (32 traces, channel colour), before and after the
changes, on Windows locally, over the cable to the Linux computer and over Wi-Fi: the data it receives, the frames it
draws of 60 a second (the axis starts at 40) and how busy its renderer's main thread is. The values are those of the
tables in this section and the section before.

Persistence now adds 0.09 to 0.24 MB/s to the main page instead of about 5 MB/s. Over the network the page draws every
frame with persistence on as well (59.6 and 59.1 frames a second instead of 50.3 and 49.0), its main thread is busy 0.2
to 1.5 points more than with persistence off instead of 8 to 11 points more, and the spectrogram arrives as evenly as
with persistence off. Counting per sample with the colour map gave 1045, 1134 and 1139 kB/s, 57.0, 59.9 and 57.9 drawn
frames a second and 15.2, 15.3 and 14.1 % of the main thread. The pictures on the Linux computer are larger because its
input, the headset's microphone, is noisier than the Windows computer's. Between runs of one case the browser's CPU
varied by up to 16 points, the gateway's by about 1 point and the frames drawn between 57 and 60, so differences of that
size are not effects of the persistence. The engine still pays 0.6 to 1.6 % of a core for the persistence, which these
changes did not touch (What is left, below).

### Where the page's time goes

`persist_measure.py --page-timing` times functions of the page with a tone playing, in milliseconds of the main
thread per second: `drawScope`, the scope's whole drawing with the picture, and `persistCanvas`, the colouring of a new
picture (for a picture already coloured it returns the kept canvas). The page's steps as they were built, with 32 traces
and a span of 2 ms on Windows:

| Page | Scope drawn per second | `drawScope` (ms per second) | Colouring (ms per second) |
|---|---|---|---|
| Colour table, a kept canvas per channel | 34.5 | 27.9 | 14.6 |
| and no redraw for a scope frame alone | 10.9 | 14.6 | 10.5 |
| and coloured from the coding, one canvas for the channels | 11.1 | 8.2 | 4.1 |

A new picture now takes about 0.4 ms to colour (0.9 ms with infinite persistence, where the two channels share many
pixels). The raster of the drawn image happens after the script and is not in these times; it is in the main thread's
busy share of the table before, and it fell with the redraws and the second canvas.

### Five pictures a second

With the coded pictures, a temporary gateway at 5 pictures a second gave 114 kB/s of pictures and 13.8 % of the main
thread, against 93 kB/s and 14.5 % at 10 a second. The pictures' size depends on how much the input moves during the
run, so these agree within the spread: halving the rate no longer saves anything worth a slower picture, and it stays
at 10 a second.

### A hidden tab

`persist_measure.py --hidden` makes the page report itself hidden (a headless browser cannot hide a tab) and fires the
`visibilitychange` event that a browser fires. The main page then received 433 kB/s (the spectrogram, the state and the
readout) instead of 2001 kB/s, and no picture while 75 were published, and the engine went on counting (3995 traces in
8 s). Shown again, the page had the newest picture 1 ms after the event, from the gateway's copy of each view's newest
frame.

### The engine's heartbeat lapsed once on Windows

During one of the counting runs on Windows the gateway logged "the engine stopped (its heartbeat stopped)", found the
engine again at once and sent its settings anew, which started the persistence picture again in the middle of a
measurement. The engine adds one to its heartbeat every 100 ms from its main loop, which also runs the processing
(`live_poll`) and the commands, and the gateway gives the engine up after three intervals without a beat, 0.3 s
(`gateway/src/engine_link.cpp`, `engine_alive`). Any stall of that loop longer than 0.3 s, a slow command or a busy
computer, therefore restarts the persistence, the averages and the scope's settings from the gateway's side. It
happened once in about four minutes of running here; on Linux the same lapse showed in the earlier runs (After the first
five fixes). Why the loop stalls is open; a longer tolerance in the gateway, or keeping the settings when the gateway
finds the same engine process again, would stop the restart.

### What is left

The engine's part: for each picture it reads each channel's buffer of hits twice (8 bytes per pixel, 4 MB for this
picture's size), once for the brightest pixel and once to encode the bytes. The brightest pixel only grows between two
rescalings of the weights, so it could be kept up to date as traces are added, saving one of the two passes. Deflate
(above), and the queues' limit by bytes, their reported drops and the 5 s give-up (Other findings of the review, item 3)
are not built either.

'''
rep('''## Repeating the measurements
''', section + '''## Repeating the measurements
''')

rep(r'''The second needs the engine and the gateway running on the other computer, the gateway started with `--host ADDRESS`
on a network you trust (frontend/README.md, Profiling). `--pages main lockin` measures some pages only, and a longer
`--seconds` shows the rare stalls of a wireless link.''',
    r'''The second needs the engine and the gateway running on the other computer, the gateway started with `--host ADDRESS`
on a network you trust (frontend/README.md, Profiling). `--pages main lockin` measures some pages only, and a longer
`--seconds` shows the rare stalls of a wireless link. The persistence's counts, its pictures and the page's time for
them:

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\persist_measure.py --page-timing --hidden --json persist.json
```

It plays a 1 kHz tone at -20 dBFS through the default output.''')

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print("written", "crlf" if crlf else "lf")
