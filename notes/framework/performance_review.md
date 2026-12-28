# Performance of the pages, the gateway and the engine

The instrument is meant to be watched live, from the same computer or from another one on the network, so what decides
whether it feels right is how often each plot is redrawn, how steadily the data arrive, and what the pages, the gateway
and the engine cost in CPU, memory and network. This note gives those numbers for the ten pages, with the engine and the
gateway on the Windows laptop and on the Linux machine reached over a direct cable and over Wi-Fi, and a review of the
code behind them, with the wastes ranked by what they cost.

## How it was measured

The measurements come from `frontend/tools/perf_profile.py` (frontend/README.md, Profiling). It drives a headless
Microsoft Edge over the DevTools protocol and opens each page in turn. After a warm-up of 4 s it measures over 15 s:

- the WebSocket messages the page receives, per kind (text messages by their `type`, binary ones by the kind in their
  header), with their rate, their bytes per second and the intervals between arrivals;
- the drawn frames: the animation frames (60 per second in the browser) in which any canvas was drawn, counted by an
  animation-frame loop of the profiler's own, so that draws made outside an animation frame count too. This is the
  refresh rate one sees;
- the renderer's main-thread time in tasks, script, layout and style, as a share of wall time, and its JavaScript heap;
- the CPU of the browser's processes, in percent of one core, and their resident memory;
- the CPU and resident memory of the engine and the gateway, sampled on their own machine (`frontend/tools/perf_sampler.py`);
- the HTTP round trip of a small file, 50 times.

A last window opens all ten pages at once, each in a window of its own. The engine ran without an output stream, so
nothing was played; the input carried the room's noise, which is enough for every live view. The gateway ran at its
default of 30 passes per second (`--fps 30`). Edge ran with `--disable-gpu`, as in the checks, so its canvases were
drawn on the CPU; one run with the GPU allowed is given for comparison.

The three set-ups:

- Windows, local: the engine, the gateway and Edge on the Windows laptop (Windows 11, 802.11ax Wi-Fi adapter).
- Linux, cable: the engine and the gateway on the Linux machine (Ubuntu 24.04, 4 logical CPUs at up to 3.8 GHz), the
  gateway listening on its wired address only; Edge on the Windows laptop, connected by a direct Ethernet cable.
- Linux, Wi-Fi: the same, the gateway listening on its Wi-Fi address; both computers on the same home Wi-Fi network
  (5 GHz, channel 157; the Linux machine's signal -49 dBm with a 540 Mbit/s link rate, the laptop's 93 % at 1201 Mbit/s).

## What each page receives and draws

Every number in this section is measured. The main page carries the live traces; every other page carries mostly the
state and the readout, which each page receives whether it uses them or not (below).

| | Windows, local | Linux, cable | Linux, Wi-Fi |
|---|---|---|---|
| HTTP round trip: median, 95th percentile, largest (ms) | 4.6, 21.3, 46.1 | 4.4, 6.4, 7.3 | 11.6, 19.9, 43.2 |
| Main page: drawn frames per second, of 60 | 43.5 | 58.0 | 55.6 |
| Main page: data received (kB/s) | 966 | 973 | 989 |
| Spectrogram messages: interval mean, standard deviation, largest (ms) | 46.3, 2.7, 56 | 33.4, 4.2, 53 | 33.5, 8.5, 83 |
| Scope traces: interval mean, standard deviation, largest (ms) | 46.5, 3.4, 94 | 45.4, 33.5, 235 | 38.0, 16.1, 168 |
| Spectra: interval mean, standard deviation, largest (ms) | 85.5, 19.5, 140 | 87.9, 29.3, 282 | 85.8, 20.9, 170 |
| Main page: renderer main thread busy (%) | 26.6 | 25.6 | 24.4 |
| Main page: browser CPU (% of one core) | 114 | 100 | 95 |
| Main page: engine CPU (%), resident memory (MB) | 2.9, 39 | 3.8, 35 | 3.1, 36 |
| Main page: gateway CPU (%), resident memory (MB) | 3.0, 24 | 1.5, 33 | 1.5, 27 |
| Lock-in page: stream messages per second, drawn frames per second | 8.1, 8.5 | 29.4, 23.5 | 29.3, 22.2 |
| Meters page: meter messages per second, drawn frames per second | 8.3, 19.9 | 9.4, 25.4 | 10.0, 24.5 |
| All pages at once (11 windows): browser CPU (%), resident memory (MB) | 149, 2022 | 182, 2004 | 185, 2005 |
| All pages at once: gateway CPU (%) | 4.0 | 2.2 | 3.1 |

Per page, with the engine and the gateway on Linux over the cable (kB/s received; "own" is what the page itself asked
for):

| Page | State | Readout | Own | Total | Drawn frames/s | Main thread busy (%) | Browser CPU (%) |
|---|---|---|---|---|---|---|---|
| Scope and spectrum | 103 | 26 | 844 | 973 | 58.0 | 25.6 | 100 |
| Generator | 105 | 25 | 0 | 131 | 3.0 | 6.0 | 28 |
| Lock-in | 105 | 26 | 36 | 168 | 23.5 | 11.3 | 56 |
| FRA | 117 | 25 | 0 | 143 | 0.0 | 7.2 | 15 |
| Sweeps | 119 | 25 | 0 | 143 | 0.0 | 6.6 | 16 |
| Impedance | 108 | 26 | 0 | 133 | 0.0 | 7.3 | 21 |
| Meters | 114 | 25 | 18 | 157 | 25.4 | 10.6 | 41 |
| Files | 181 | 38 | 0 | 219 | 0.0 | 3.5 | 15 |
| Filters | 109 | 26 | 0 | 135 | 0.0 | 6.7 | 16 |
| Calibration | 117 | 25 | 0 | 142 | 0.1 | 4.6 | 13 |

The main page's own traffic, at the default settings (48 kHz, two inputs, a 10 ms scope span, a spectrum of 8192
points with 50 % overlap, a spectrogram of 2048 points with 75 % overlap): spectrogram rows 386 kB/s (about 13 kB per
message, 30 messages a second, the rows made since the last pass), spectra 374 kB/s (32.8 kB each, one per hop of
4096 frames, 11.7 a second), scope traces 85 kB/s (3.9 kB each). The Generator page drew almost nothing because no
output stream was open; with one it adds the output's trace and spectrum, about 440 kB/s by the code.

The JavaScript heap stayed between 2 and 4 MB on every page and did not grow over the windows; 15 s are too short to
rule out a slow leak, which a run of an hour would show. No page had a long task (over 50 ms).

With the GPU allowed (Windows, local), the main page's renderer main thread was busy 17.7 % instead of 26.6 % and the
browser used 77 % of a core instead of 114 %; the Lock-in page 29 % instead of 40 %, the Meters page 29 % instead of
32 %. The drawn frames and the data did not change. A desktop browser draws on the GPU, so the headless numbers above
are an upper bound for the drawing.

## The gateway runs at 21 passes a second on Windows instead of 30

Measured: on Windows the spectrogram messages and the scope traces arrive every 46.3 and 46.5 ms; on Linux the
spectrogram messages arrive every 33.4 ms. The gateway's loop ends each pass by sleeping for what is left of its period
of 1/30 s (`gateway/src/gw_core.cpp`, the end of the main loop: `sleep_for(period - elapsed)`). Windows wakes a sleeping
thread on its timer tick, 15.625 ms unless a program asks for a finer one, so a sleep of about 31 ms ends after three
ticks, 46.9 ms. Nothing in the gateway asks for a finer tick; the engine's WASAPI code does for its own thread. The main
page therefore draws 43.5 frames a second on Windows against 58 on Linux, and the Lock-in page receives its stream 8
times a second instead of 29.

The fix is to schedule against an absolute deadline (the next pass at the last deadline plus one period, with
`sleep_until`) and, on Windows, to ask for a 1 ms timer (`timeBeginPeriod(1)` while the gateway runs) or to wait on a
high-resolution waitable timer.

## Every page receives the whole state about three times a second, and the readout five

Measured: every page receives about 6 `state` messages a second (15 to 18 kB each) and 10 `readout` messages (2.6 kB
each), about 130 kB/s, and the Files page 220 kB/s. The code explains the doubling: each page opens two WebSockets, its
own and one in `header.js` that uses only `state`; the Files page opens a third in `record.js`. Per socket, the state
comes about three times a second and the readout five times. Ten open pages make 21 connections and about 1.4 MB/s of
state and readout, which only the main page and the Meters page use in part.

Verified in the code:

- The state is meant to go once a second and on a change (interfaces.md, Section 8). The folder scan of `record_tick`,
  every 0.5 s, sets `state_dirty` whether or not anything changed (`gateway/src/record.cpp`, the end of the scan task),
  and every page message sets it too, so it goes at least twice a second.
- Each state is rebuilt from nothing, under the gateway's lock. Its calibration part calls `list_cal_files`, which
  reads and parses every file in the data folder's `calibration` folder only to list their names
  (`gateway/src/calibration.cpp`); the 12 last events are stored as text and parsed again each time.
- The readout is built every 0.2 s while any connection is open, the header's included, and sent to every connection;
  ten of the twelve scripts that receive it parse it and drop it. Building it copies the whole scope span from the input
  ring and computes a power on every spectrum bin.

Suggested: set `state_dirty` from the scan only when the listing changed; keep the calibration file list and refresh it
on a save, load or delete, or when the folder changes; let the header use its page's socket; send the readout only to
the pages that show it (a `readout` view); later, send each page the parts of the state it uses, or the differences.

## Watching nothing costs more than watching

Measured with `notes/framework/scripts_archive/perf/gateway_idle_backlog.py`: with no page connected, the gateway uses
2.0 % of a core on Windows (0.5 % on Linux) for the first 20 s, then 10.9 % (6.7 % on Linux) from then on. The
spectrogram is fed on every pass, but its rows are taken away only while a page is open and Run is on; with no page, or
after "Hold plots", they pile up to 2000 rows (about 21 s), and from then on each new row erases the oldest from the
front of a `std::vector` and moves the whole backlog, 2000 rows of 1025 values, 93.75 times a second
(`gateway/src/processing.cpp`). A ring of rows, or not feeding the spectrogram while nobody views it, removes it.

## Wi-Fi

Measured: the ping round trip over Wi-Fi, one ping a second, averaged 69 ms with a largest of 303 ms (60 pings, none
lost), against 3 ms and 27 ms over the cable. While the pages streamed, the HTTP round trip over Wi-Fi was 11.6 ms
(median), 19.9 ms (95th percentile) and 43.2 ms (largest), against 4.4, 6.4 and 7.3 ms over the cable. The difference
between the two Wi-Fi figures fits the Wi-Fi power saving of the Linux machine (NetworkManager's default): with a packet
a second the radio sleeps between them and each ping waits for it to wake, while the pages' stream of about 1 MB/s keeps
it awake. Bandwidth is not the limit: 1 MB/s is 8 Mbit/s on a link of several hundred.

On the main page, Wi-Fi doubled the spread of the spectrogram messages' intervals (standard deviation 8.5 ms against 4.2
ms, largest 83 ms against 53 ms) and drew 55.6 frames a second against 58.0; the scope traces arrived as often. Every
page received a state message several times a second (before the fixes below), which also kept the radio awake, so a
click is answered within the streaming figures, about 10 to 40 ms; the ping figures are what a page would see if the
gateway sent nothing for a second or more. With power saving switched off on the Linux machine the Wi-Fi figures should
come closer to the cable's, and they did.

With power saving switched off on the Linux machine (NetworkManager, `wifi.powersave = 2`; the installation notes say
how), the idle ping over Wi-Fi averaged 7 ms with a largest of 71 ms (60 pings, none lost), against 69 ms and 303 ms
before; the cable gave 2 ms and 8 ms. Profiled again over Wi-Fi with the fixed gateway, the main page drew 58.7 frames a
second (55.6 before), the spectrogram messages' intervals had a standard deviation of 6.1 ms (8.5 ms) and a largest of
76 ms (83 ms), and the Lock-in stream came 29.5 times a second with a largest interval of 73 ms. The HTTP round trip,
timed before any page was open, was 10.8 ms (median), 114 ms (95th percentile) and 140 ms (largest), against 11.6, 19.9
and 43.2 ms before: with nothing streaming, the link's own delays remain, from the laptop's adapter or the shared air,
which a run of 50 requests cannot tell apart. Over Wi-Fi, a click on a page then waits about 10 ms in most cases and up
to a few tens of milliseconds, a tenth of a second at worst.

## Other findings of the review

These were found by reading the code (verified in the code unless marked inferred); none was measured here. They are
ranked by what they would cost.

1. Persistence pictures (when persistence is on): up to 10 a second, uncompressed, one byte per pixel and channel,
   about 770 kB each at 1100 x 350 pixels and two channels, so about 7.7 MB/s to the main page, and a new canvas and
   image per channel and picture in the page (`gateway/src/main_page.cpp`, `frontend/web/app.js`). Compressing them
   (they are mostly zeros), skipping unchanged pictures and reusing one canvas per channel would remove most of it.
2. The Generator page's output readout always falls back to a large FFT: `preview.cpp` passes no frequency hint, so
   five times a second each output channel gets a 131,072-point FFT (inferred 2 to 4 % of a core at 48 kHz stereo,
   much more at 192 kHz with eight outputs), under the gateway's lock. The preview's own spectrum peak can serve as the
   hint.
3. The sending queues: each connection has a queue of 64 messages, and when it is full the newest message is dropped,
   whatever it is (a state, a reply or an FRA result included) and the drop is counted but never reported. The main
   page receives about 80 messages a second, so a slow connection gets traces about 0.7 s old while the new ones are
   lost. A writer that stalls is not given up after 5 s as interfaces.md Section 8 says but blocks for CivetWeb's 30 s.
   Suggested: limit the queues by bytes, drop the oldest trace of the same kind, report the drops, give up after 5 s.
4. Nagle's algorithm is on (CivetWeb's `tcp_nodelay` is not set): a small WebSocket message may wait for the
   acknowledgement of its header segment, up to 40 ms on Linux and 200 ms on Windows with delayed acknowledgements
   (inferred). It concerns the small messages (lock-in chunks at low rates, FRA and sweep status, replies);
   `tcp_nodelay` set to 1 avoids it.
5. The engine's control loop sleeps 2 ms between rounds, which is about 15.6 ms on Windows; with a short scope span it
   publishes about 64 traces a second, of which the gateway reads at most one per pass, and it computes the spectrum
   whether anyone views it or not. The loop now keeps its 2 ms on Windows (Faster frame rates).
6. The Lock-in page's strip chart and X-Y plot draw every point in the window, without the per-pixel minimum and maximum
   that plot.js uses: harmless at 100 samples a second, about 480,000 line segments per draw at 1 kSa/s with eight
   demodulators showing X and Y (inferred).
7. The Meters page writes each panel's text, then reads its canvas size, on every meter message and readout, so each
   update forces a layout per panel, outside animation frames; the titles are rewritten whether changed or not.
8. Hidden tabs keep all their traffic: no page reacts to `visibilitychange`, and the gateway keeps sending every view.
   The main page now leaves out its scope, persistence and spectrum while hidden (The persistence after its fixes).
9. The lock-in history kept for the Files page is allocated at its full size when the rate is known: about 4 MB at 100
   Sa/s, 43 MB at 1 kSa/s, up to 288 MB at high rates, whether a page is open or not.
10. Each new connection receives the newest scope trace and spectrum at once, whatever it will ask for; the header's
    and the recorder's sockets and every page but the main one never use them.
11. Each message is copied once per connection; numbers stored as 32-bit floats are written with 17 digits; each
    background task starts a new thread (three to seven a second); the Generator page rebuilds its wiring on every
    state; the main page redraws its three plots on every state.

## Found on the way

On Linux the engine left its directory object `/dev/shm/scm-<uid>-engine` behind when it stopped, also after a clean
stop; on Windows the named mapping goes with the process. Its stale removal (`shm_remove_stale`) handles the other
objects only. The gateway's `recorder_check` then failed ("synthetic engine created (requires the directory to be
free)") after any engine had run, until the object was removed. The engine now withdraws its directory when it stops
(process number 0 written into it, and on Linux its name removed), and the gateway and the client package refuse a
directory whose process does not run, which covers a crash (interfaces.md, Sections 3 and 27.1).

## What to do first

Ranked by benefit for effort; each is small. The first five are done (below, After the first five fixes):

1. The gateway's timing on Windows (a 1 ms timer and an absolute deadline): 30 passes instead of 21, the main page at
   58 drawn frames instead of 43, the lock-in stream at 30 messages a second instead of 8.
2. The state: no `state_dirty` from an unchanged folder scan, the calibration list cached, the header on its page's
   socket: about 100 kB/s less per page and less work under the lock.
3. The readout as a view of its own: about 25 kB/s less per page and no readout built for pages that do not show it.
4. The spectrogram backlog as a ring: 5 to 9 % of a core saved whenever nobody watches.
5. The preview's frequency hint, and `tcp_nodelay`.

Then the queues (by bytes, reported drops, the 5 s give-up), the persistence pictures (done: The persistence after
its fixes), the Lock-in page's per-pixel drawing and the Meters page's layouts, and the engine's directory object on
Linux.

## After the first five fixes

The five fixes of the list above were made together: the gateway's loop paced by a deadline, with a high-resolution
waitable timer on Windows; the state sent again by the folder scan only when the recordings changed, the calibration
list kept in a cache, and the header listening on its page's connection instead of opening its own; the readout as a
view that only the main page and the Meters page ask for; the spectrogram's waiting rows trimmed 500 at a time; the
output preview's frequency hint and CivetWeb's `tcp_nodelay` (interfaces.md, Section 8). Measured again the same way,
with the same browser flags:

| | Windows, local: before | after | Linux, cable: before | after |
|---|---|---|---|---|
| Main page: drawn frames per second, of 60 | 43.5 | 59.9 | 58.0 | 58.0 |
| Spectrogram messages: interval mean, standard deviation (ms) | 46.3, 2.7 | 33.3, 1.3 | 33.4, 4.2 | 33.3, 3.0 (30 s) |
| Scope traces: interval mean (ms) | 46.5 | 33.6 | 45.4 | 38.3 (30 s) |
| Lock-in page: stream messages per second, drawn frames per second | 8.1, 8.5 | 29.9, 29.9 | 29.4, 23.5 | 29.6, 29.7 (30 s) |
| State messages per second, per page | 5.9 | 1.8 | 5.9 | 1.8 |
| A page without traces (FRA): data received (kB/s) | 120 | 26 | 143 | 31 |
| Files page: data received (kB/s) | 160 | 55 | 219 | 62 |
| HTTP round trip: median, 95th percentile, largest (ms) | 4.6, 21.3, 46.1 | 2.7, 3.7, 4.0 | 4.4, 6.4, 7.3 | 4.8, 6.2, 16.5 |
| Main page: browser CPU (% of one core) | 114 | 124 | 100 | 102 |
| All pages at once: browser CPU (% of one core) | 149 | 147 | 182 | 83 |
| Gateway with no page, after its backlog filled (% of one core) | 10.9 | 1.1 | 6.7 | not measured |

On Windows the gateway now makes its 30 passes: the main page draws every frame, the scope and the spectrogram arrive
every 33 ms with half the spread, and the Lock-in page receives and draws its stream 30 times a second instead of 8. The
main page's browser CPU rose with the frames it draws. On both systems a page that shows no traces receives a fifth of
what it did, and the readout goes to the two pages that show it. The state still comes about 1.8 times a second instead
of once: something else marks it changed about once a second, which is the next thing to find. The preview's output
readout now takes its frequency from the crossings with the spectrum's peak as the hint; it agreed with the reference's
FFT within 2e-5 relative in the reference's cases.

In the first Linux run after the fixes the main page and the Lock-in page each had one gap of about half a second. The
gateway's log shows the cause: twice the engine's heartbeat lapsed, the gateway let the engine go and connected again,
sending its settings anew. The run before the fixes had the same lapses (18 log lines), the Wi-Fi run and a later run of
30 s none; a second run of the two pages showed no gap (largest intervals 67 and 68 ms). This belongs to the engine on
Linux and is not changed by these fixes; why its heartbeat lapses is open.

## The scope's persistence (colour grading)

The scope's persistence draws the traces of the last 8 to 128 triggers, or 0.5 to 10 s, as a picture whose brightness
counts how often a pixel was crossed, in the channel's colour or in the spectrogram's colour map (interfaces.md, Section
24). The engine builds the picture, one byte per pixel and channel, the gateway sends it up to 10 times a second as a
binary message of kind 7, and the page colours it pixel by pixel into one new canvas per channel. It was measured on the
main page with frontend/tools/perf_profile.py and its option --set (main:persist=records:32, and with
main:persist-count=sample and main:persist-colour=map for the heaviest setting), with the fixed gateway, the window of
1600 x 1000 pixels and the input's noise (two channels):

| | Windows, local: off | on | Linux, cable: off | on | Linux, Wi-Fi: off | on |
|---|---|---|---|---|---|---|
| Data received (kB/s) | 891 | 5775 | 908 | 5818 | 900 | 5919 |
| Persistence pictures: per second, size | - | 9.5, 512 kB | - | 9.6, 512 kB | - | 9.8, 512 kB |
| Drawn frames per second, of 60 | 59.9 | 59.3 | 59.2 | 50.3 | 58.9 | 49.0 |
| Spectrogram messages: interval standard deviation, largest (ms) | 0.8, 38 | 5.2, 73 | 3.9, 67 | 12.5, 65 | 6.6, 98 | 19.5, 173 |
| Renderer main thread busy (%) | 13.5 | 21.4 | 13.0 | 24.1 | 12.9 | 23.4 |
| Browser CPU (% of one core) | 64 | 78 | 59 | 86 | 59 | 83 |
| Engine CPU (%) | 1.2 | 2.8 | 3.3 | 5.1 | 3.0 | 5.1 |
| Gateway CPU (%) | 1.4 | 2.4 | 1.3 | 1.8 | 1.4 | 2.3 |

The "on" columns are 32 traces in the channel colour; counting per sample with the colour map cost the same within the
spread of the runs (5769, 5885 and 5919 kB/s; 59.8, 50.3 and 49.4 drawn frames a second). The picture is the scope
plot's size in pixels, 1168 x 219 here, times two channels: 511,648 bytes, about 9.7 a second, so persistence adds about
5 MB/s (40 Mbit/s) to the main page's 0.9 MB/s. On the same computer the page keeps every frame; over the network it
draws about 50 frames a second instead of 59, its main thread is busy a quarter of the time instead of an eighth, and
the other messages arrive less evenly (over Wi-Fi the spectrogram's intervals spread three times as much, the largest
173 ms). The engine pays about 2 % of a core more, the gateway under 1 %.

The next section asks whether traces are lost, measures what each way of reducing the data would save and cost, and
measures the persistence again after the changes that were made.

## The persistence after its fixes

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

The gateway codes each picture once for every page and sends it with bit 16 (65536) of the frame's flags; a picture whose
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
(`live_poll`) and the commands, and the gateway counted the engine as gone after three intervals without a beat, 0.3 s
(`gateway/src/engine_link.cpp`, `engine_alive`). Any stall of that loop longer than 0.3 s, a slow command or a busy
computer, therefore restarted the persistence, the averages and the scope's settings from the gateway's side. It
happened once in about four minutes of running here; on Linux the same lapse showed in the earlier runs (After the first
five fixes). Why the loop stalls is still open.

Of the two remedies, a longer tolerance and keeping the settings for the same engine, the second was chosen and built
(interfaces.md, Section 2, rule 5). When the heartbeat lapses, the gateway now asks whether the engine process it
attached to still runs and whether the directory still names that engine; if both hold it keeps the link and every
setting, says "the engine is not answering; waiting for it, settings kept", and carries on when the beats come back;
only an engine that stopped or was replaced is let go. Testing it showed an older fault on the same path: on Linux a
killed engine leaves its mappings and the directory behind, and the gateway attached to them every second, sent its
settings into nothing and let them go again, so its status changed between "engine found" and "the engine stopped"
every second. The gateway now refuses an engine whose process does not run and says "no engine running (the engine
named in the directory has stopped)".

Live on the Linux computer, with the persistence on at infinite length and the engine paused for 1.5 s (`kill -STOP`,
then `kill -CONT`): the gateway said it waited, answered again 1.2 and 1.3 s after the lapse in two runs, the engine
received no command after the pause, and the count of traces went on (432 to 436 across the pause, 770 at the end of
the first run; 375 to 386 and 689 in the second) without starting again; the pause shows as a break in the input, as it
should. The engine paused and then killed: the gateway waited, let it go when the process ended, and from then on said
that no engine runs, without attaching to the leftovers. `engine_link_check` passes 15 checks on both systems, and the
other 18 gateway checks pass.

### What is left

The two-pass persistence encoding measured here was subsequently replaced (The engine on weak computers,
below). Deflate (above), the queues' byte limit, reported drops and the 5 s give-up (Other findings of the
review, item 3) remain open.

## Faster frame rates

A trace or a persistence picture can only move as often as every part of the chain allows: the engine's main loop
(one scope trace and at most one picture per round), the picture rate the gateway asks of the engine (code 39), the
gateway's passes (one trace and one picture per pass to a page) and the page, which draws at most once per display
frame. Before this section the picture rate was fixed at 10 a second in the gateway, the passes were 30 a second by
default, and on Windows the engine's loop waited 2 ms with a plain sleep, which ends on the system timer's 15.6 ms tick.

### What was changed

The gateway takes the picture rate as an option, `--persist-rate` (0.5 to 100, the engine's range; 10 by default), next
to `--fps`. On Windows the engine's loop now waits its 2 ms on a high-resolution waitable timer, as the gateway's loop
does since the first fixes; on Linux it already did. The engine keeps the pictures to their schedule: each is due one
interval after the last one was due, where before the next interval started at the round that published a picture, so
that every picture waited for a part of a round more (interfaces.md, Section 24.4). The engine's check programs (command,
core, DSP and meters checks) and the gateway's main and replies checks pass.

### The benchmark

`frontend/tools/perf_matrix.py` runs `perf_profile.py` on the main page for 15 cases of `--fps` (30, 60 and 120) and
`--persist-rate` (10 to 100), with the persistence off, at 32 traces and at infinite length, 15 s each, a fresh engine
and gateway per case, the input's noise, and the headless browser drawing its canvases on the CPU (`--disable-gpu`, as
in the checks), so that the main thread's share is higher than in a desktop browser drawing on the GPU. On Windows, with
the engine before and after the fix (the other columns after it):

| `--fps` | Persistence | `--persist-rate` | Pictures received, before → after | Scope traces received, before → after | Drawn frames | Received (kB/s) | Main thread (%) | Browser CPU (%) | Engine CPU (%), before → after | Gateway CPU (%) |
|---|---|---|---|---|---|---|---|---|---|---|
| 30 | off | - | - | 29.7 → 30.0 | 59.8 | 927 | 15.2 | 72 | 1.9 → 1.9 | 3.5 |
| 30 | 32 traces | 10 | 9.5 → 10.0 | 29.2 → 29.8 | 59.7 | 1009 | 15.8 | 64 | 2.6 → 3.9 | 1.2 |
| 30 | 32 traces | 20 | 17.7 → 19.9 | 28.8 → 29.5 | 60.0 | 1063 | 18.9 | 76 | 1.9 → 4.0 | 4.4 |
| 30 | 32 traces | 30 | 21.7 → 30.0 | 27.4 → 30.0 | 60.0 | 1130 | 18.6 | 74 | 3.6 → 4.9 | 3.5 |
| 30 | infinite | 10 | 9.6 → 10.0 | 29.1 → 29.7 | 59.8 | 1158 | 15.4 | 66 | 3.5 → 2.9 | 3.3 |
| 30 | infinite | 30 | 22.1 → 26.7 | 30.0 → 27.0 | 54.2 | 1472 | 22.9 | 86 | 4.0 → 5.0 | 3.3 |
| 60 | off | - | - | 39.1 → 39.1 | 60.0 | 965 | 27.7 | 114 | 1.8 → 2.0 | 2.1 |
| 60 | 32 traces | 10 | 9.7 → 10.0 | 55.0 → 54.1 | 60.0 | 1139 | 24.8 | 92 | 3.4 → 2.3 | 1.8 |
| 60 | 32 traces | 30 | 22.1 → 29.1 | 56.0 → 50.4 | 60.1 | 1264 | 36.7 | 134 | 4.8 → 7.4 | 6.1 |
| 60 | 32 traces | 60 | 36.3 → 42.7 | 54.4 → 49.8 | 60.0 | 1357 | 36.2 | 134 | 8.4 → 8.9 | 5.5 |
| 60 | infinite | 30 | 22.1 → 27.9 | 53.5 → 45.0 | 60.0 | 1229 | 32.7 | 122 | 5.5 → 7.2 | 5.0 |
| 60 | infinite | 60 | 36.4 → 53.6 | 56.9 → 57.0 | 59.9 | 1559 | 54.0 | 162 | 6.2 → 10.8 | 9.0 |
| 120 | off | - | - | 52.9 → 83.0 | 60.0 | 1136 | 43.9 | 142 | 2.0 → 3.3 | 8.6 |
| 120 | 32 traces | 60 | 36.6 → 59.6 | 61.9 → 94.1 | 60.0 | 1561 | 61.3 | 200 | 7.2 → 11.9 | 6.3 |
| 120 | 32 traces | 100 | 56.3 → 93.6 | 56.3 → 94.4 | 60.0 | 1775 | 65.3 | 219 | 9.4 → 20.6 | 9.8 |

![Figure 2](figures/frame_rate_benchmark.png)

Figure 2. The frame-rate benchmark on Windows, 32 traces. Left: the persistence pictures that reached the page against
those asked for, with the engine before its timing fix and after it at each pass rate. Right: how busy the page's
renderer main thread is against the pictures asked for (0: persistence off), after the fix. The values are those of
the table above.

The engine now delivers the picture rate asked for: 10.0, 19.9 and 30.0 pictures a second at 30 passes, where it gave
9.5, 17.7 and 21.7, and 59.6 and 93.6 at 120 passes for 60 and 100, where it gave 36.6 and 56.3. A picture rate equal to
the pass rate loses some to the beat of the two clocks: at 60 passes, 60 pictures a second arrived as 42.7 (32 traces)
and 53.6 (infinite). The scope's traces now reach 83 to 94 a second at 120 passes, where the engine's 64 rounds held
them to 53 to 62. The engine's own cost without persistence did not change (1.9 % of a core at 30 passes, before and
after), so the loop's shorter waits cost no measurable CPU; the pictures cost it about 0.1 to 0.2 % of a core per
picture a second, from 2 to 4 % at 10 to 21 % at 100. The page drew 60 frames a second in every case but one (30 passes,
infinite, 30 pictures: 54.2 drawn, with a spectrogram gap of 126 ms, a stall in that run). Its main thread was busy 15
to 19 % at 30 passes, 25 to 37 % at 60 (54 % with 60 pictures of infinite persistence) and 44 to 65 % at 120, and the
browser used 64 to 86 %, 92 to 162 % and 142 to 219 % of a core: at 120 passes the page draws no more frames than at 60
but receives and handles twice the messages. The data stayed between 0.93 and 1.8 MB/s here, with the input's noise;
with a tone or infinite persistence the pictures were 10 to 180 kB each (The persistence after its fixes), so 60 a
second could reach several MB/s.

The settings are the user's to choose; the defaults stay 30 passes and 10 pictures a second. What each choice costs on
this computer:

- 30 passes, 10 pictures a second (the defaults): scope traces 30 a second, main thread about 16 %, engine 2 to 4 %.
- 30 passes, 20 or 30 pictures a second: pictures two or three times as often, main thread about 19 %, engine about 4
  to 5 %, the gateway 3.5 to 4.4 %.
- 60 passes, 30 pictures a second: scope traces 45 to 50 a second, main thread 33 to 37 %, browser 122 to 134 %, engine
  about 7 %.
- 120 passes, 60 pictures a second: pictures at the display's rate, scope traces about 94 a second (more than a 60 Hz
  display shows), main thread about 61 %, browser about 200 %, engine about 12 %, gateway about 6 %.

### On the Linux computer

The same matrix with the engine and the gateway on the Linux computer and the page on the Windows one, each cell over
the cable, then over Wi-Fi. Two cable cases (30 passes, off and 32 traces at 10) were measured again, because another
program ran on the Windows computer during them; the table has the second measurement.

| `--fps` | Persistence | `--persist-rate` | Pictures received | Scope traces received | Drawn frames | Received (kB/s) | Spectrogram interval sd (ms) | Main thread (%) | Browser CPU (%) | Engine CPU (%) | Gateway CPU (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 | off | - | - | 23.7, 23.5 | 58.5, 56.3 | 905, 904 | 9.5, 15.4 | 12.6, 13.0 | 67, 67 | 3.3, 3.3 | 1.3, 1.3 |
| 30 | 32 traces | 10 | 9.9, 9.9 | 22.9, 22.4 | 59.0, 59.0 | 1157, 1160 | 5.2, 5.4 | 14.2, 14.5 | 64, 68 | 4.6, 4.7 | 1.7, 1.7 |
| 30 | 32 traces | 20 | 18.2, 17.6 | 23.5, 21.9 | 58.1, 57.5 | 1336, 1364 | 7.0, 4.4 | 23.6, 15.6 | 103, 66 | 5.5, 5.5 | 1.9, 2.0 |
| 30 | 32 traces | 30 | 24.9, 23.3 | 23.5, 23.2 | 53.6, 59.0 | 1487, 1455 | 5.1, 5.3 | 21.0, 17.0 | 81, 69 | 6.1, 6.3 | 2.1, 2.2 |
| 30 | infinite | 10 | 10.0, 9.9 | 23.3, 23.0 | 59.2, 58.3 | 1191, 1216 | 7.4, 4.5 | 20.9, 15.2 | 89, 62 | 4.7, 4.7 | 1.7, 1.7 |
| 30 | infinite | 30 | 26.1, 23.2 | 24.9, 22.0 | 57.9, 55.5 | 1729, 1614 | 9.9, 10.9 | 27.8, 16.6 | 104, 69 | 6.5, 6.3 | 2.2, 2.1 |
| 60 | off | - | - | 36.6, 37.3 | 59.3, 55.1 | 956, 959 | 5.9, 13.3 | 25.8, 17.9 | 119, 82 | 3.2, 3.4 | 1.7, 1.8 |
| 60 | 32 traces | 10 | 9.9, 10.0 | 36.0, 37.1 | 59.7, 59.7 | 1184, 1194 | 3.8, 4.8 | 25.9, 21.3 | 99, 81 | 4.6, 4.6 | 2.0, 2.1 |
| 60 | 32 traces | 30 | 25.8, 25.8 | 36.8, 37.5 | 59.8, 59.6 | 1570, 1587 | 3.5, 5.6 | 23.8, 24.2 | 94, 94 | 6.2, 6.5 | 2.3, 2.6 |
| 60 | 32 traces | 60 | 42.8, 39.8 | 41.3, 39.7 | 59.6, 59.8 | 1994, 2126 | 4.0, 4.7 | 29.8, 29.8 | 119, 106 | 8.3, 8.1 | 2.9, 3.2 |
| 60 | infinite | 30 | 26.3, 26.6 | 38.3, 41.2 | 58.7, 59.5 | 1778, 1735 | 7.0, 6.0 | 28.8, 29.0 | 111, 94 | 6.5, 6.5 | 2.5, 2.6 |
| 60 | infinite | 60 | 37.4, 39.9 | 37.3, 39.7 | 59.5, 51.1 | 2087, 3346 | 4.8, 17.3 | 33.3, 66.0 | 129, 173 | 7.6, 8.4 | 2.7, 3.9 |
| 120 | off | - | - | 46.5, 45.6 | 59.5, 60.0 | 1001, 996 | 5.6, 6.3 | 23.1, 31.1 | 100, 134 | 3.3, 3.4 | 2.1, 2.2 |
| 120 | 32 traces | 60 | 38.7, 44.4 | 43.6, 51.6 | 59.9, 59.9 | 1940, 2092 | 4.4, 6.6 | 28.9, 37.7 | 109, 143 | 7.5, 8.3 | 2.9, 3.3 |
| 120 | 32 traces | 100 | 45.5, 56.1 | 45.2, 55.4 | 59.9, 58.0 | 2104, 2330 | 5.5, 11.7 | 32.1, 55.0 | 115, 143 | 8.2, 9.4 | 3.2, 3.6 |

The page drew 53 to 60 frames a second (51 in the heaviest case), and the pictures came as asked at 10 a second and at
about 18 of 20. Above that, pictures and scope traces stopped at about 40 to 56 a second whatever was asked: 23 to 27
pictures at 30, 37 to 44 at 60, 45 to 56 at 100, and 22 to 25 scope traces at 30 passes. The limit lies before the
network: a client on the Linux computer itself received 47 scope traces and 48 pictures a second from the gateway at 120
passes, and the engine published 42 of each a second, while its input brought about 189 blocks of samples a second. With
the scope's auto trigger a trace waits for a trigger in the input, and a picture for a new trace; the headset
microphone's noise on that computer gives about 42 to 47 triggers a second, where the Windows computer's microphone
gave 83 to 94, so there the input's triggers set the ceiling, not the engine's loop, the gateway or the link. This is
inferred from these counts: a tone with the generator trigger, which would make the rate exact, was not played, since it
would have played into the headset. The page's main thread was 13 to 38 % busy, 55 and 66 % in the two heaviest cases
over Wi-Fi (in the second the infinite persistence's pictures had grown to 60 kB: 3.3 MB/s and 51 drawn frames), less
than on Windows since the page received fewer frames. The engine used about 3.3 % of a core without persistence and 7.5
to 9.4 % at 60 or 100 pictures a second, the gateway 1.3 to 3.9 %. The spectrogram's intervals spread 3.5 to 17 ms, more
than the 4 ms of the earlier cable runs; that is not explained yet.

The engine now keeps the channel peak during accumulation. The following measurements cover the replacement.

## The engine on weak computers

The changes are confined to the persistence picture and the lock-in and feedback mixers. The FFT and the
engine's floating-point validation keep their existing compiler settings. In particular, finite settings are still
checked with `std::isfinite`.

**Persistence.** Each channel keeps its largest hit and the range of rows touched since the last clear. A hit
can only increase until the whole channel is multiplied by one nonnegative factor, which preserves the order.
The encoder can therefore clear the untouched margins and read just the remaining rows once. It skips a group
of 16 empty pixels with a zero store. The x and y scratch arrays grow on demand and are reused across traces.

`vector_kernels.cpp` selects SSE2 on x86-64, AVX when the processor and OS support its registers, NEON on
AArch64, or scalar code elsewhere. The AVX path needs no AVX2. All normalize hits in double precision before
any narrowing, since the exponential weights can reach exp(600). AVX tries the square root in float and checks
the distance to a byte boundary. Within 2^-13 of a boundary it recomputes the group in double precision.
The final multiply and add in the reference path have separate rounding. The tests include all 255 boundaries,
large weights, both accumulation modes, both decay clocks, multiple rescalings, unaligned buffers and short tails.

**Lock-in.** The bank computes fixed phase increments once per packet. The mixer multiplies by a unit phasor
at each step and recomputes from the 64-bit phase at most 1024 frames apart (plan Section 22).
A phase jump or a change in step takes the exact path. The PLL keeps its sample-by-sample projection.
The largest absolute complex error over 1.2 million test phases was 1.64e-13. This bounds the observed
phasor error in that test only. A relative error for a demodulated sum near zero could be much larger.

**Reproduction.** Build the optional `simd_checks` target from the engine build directory and run
`simd_checks --time`. It is excluded from a normal build. Each time below is the median of seven batches
after warm-up, with the same deterministic data on both machines. The full picture is one 1024 by 512
channel with a dense middle band and sparse hits elsewhere. The other picture encodes a quarter-scale
sinusoid occupying 128 rows, including clearing the rest. Both time the encoding alone.

| Release build | Full picture SSE2 | Full picture AVX | 128 rows AVX | Rotation and mix, one frame | Eight two-pole demodulators, one input frame |
|---|---:|---:|---:|---:|---:|
| Windows, MSVC, i7-1185G7 | 0.216 ms | 0.162 ms | 0.024 ms | 3.02 ns | 44.5 ns |
| Linux, GCC 13.3, i7-7567U | 0.352 ms | 0.269 ms | 0.029 ms | 2.80 ns | 65.8 ns |

The final column times `lockin_feed` on 1024-frame packets, 10 ms time constant and 100 Sa/s requested,
including the minimum-rate adjustment. At 192 kHz that is about 0.85% and 1.26% of a core respectively.
The bank timings exclude device I/O, the gateway and drawing. They are synthetic processing times.
The ARM64 kernel passed the byte and phase checks under QEMU. There is no physical ARM timing here.

## The pages on weak computers

The Display dialog (interfaces, Section 9.7) controls how often the browser draws and how many pixels
it paints. Each page schedules the plots that changed together. Opaque canvases paint their panel
background, the spectrogram reuses its colour bar, and the generator, lock-in and meter readouts update
existing cells. The lock-in strip and the meter trend keep the extrema of dense columns for drawing.
The Sweeps page reuses plot geometry when only the cursor changes.

In a two-tab Edge check with software drawing and a device pixel ratio of two, changing low-power drawing
in Meters reduced the Scope canvas width from 1,888 pixels to 944 without sending a scope command.
At the 10 frames/s setting, continuous redraw requests produced 13 scope drawings in 1.3 seconds.
These checks cover resolution, frame pacing and shared settings. They do not measure CPU savings on
an embedded processor.

`node frontend/checks/display_check.js` checks the frame clock, requests arriving during a wait,
changes from another tab and missing or invalid local storage. The page checks cover the history
buffers, missing samples and numerical readouts.

### How the pages were measured on a slower processor

Everything ran on the Linux mini PC itself (Intel Core i7-7567U, two cores with four threads, up to 4.0 GHz): the
engine (input only, nothing played), the gateway and a headless Chrome drawing its canvases on the processor
(`--disable-gpu`, as in the checks), with `frontend/tools/perf_profile.py --local`. For a slower processor every core's
clock was capped at 2000, 1200 and 800 MHz for a run (`--clock`, the helper `frontend/tools/scm-cpu-cap.sh`, full
speed again after each run), which slows every part, the browser's threads, the engine and the gateway, as a slower
processor would, while the memory and the network keep their speed. A clock does not stand for a given board; what a
Raspberry Pi gives has to be measured on one. `--cpu-profile` gave each page's scripts by function and `--trace` the
browser's own work by thread and event. The runs are `scripts_archive/perf/weak_nuc_runs.sh` before the changes (the
pages of 839bb21) and `weak_nuc_runs_after.sh` after them (the pages of main with the resized plots drawn at once),
with `weak_results_tables.py` for the tables. Each number is one run of 15 s; between two runs of the same case the
browser's share moved by up to about 5 points of a core. Headless Chrome did not use the processor's graphics on this
computer even with `--gpu`, so a browser that composites on a GPU was not measured.

The profiler counts the page's frames with an animation-frame loop of its own, which keeps the browser producing a
frame for every display frame and adds work: on the main page after the changes the renderer's main thread was busy
17.3 % with the loop and 16.0 % without it (`--no-frames`), the browser 48 % against 41 % of a core. The tables keep the
loop, so that before and after compare like with like; the last rows of the main page's table are without it.

### Where a page's time went

Before the changes, at the full clock, the main page's renderer main thread was busy 18.8 %: its own scripts 45 ms a
second and the browser's work outside them 126 ms a second. The trace showed where the browser's work went: 75 ms a
second of `Commit` on the main thread, the handing over of every changed canvas to the compositor, and 140 ms a second of
`SoftwareRenderer::DoDrawQuad` on the compositor's thread, the page composited again in software for every frame in
which a plot changed. Both scale with how often a canvas changes and how large it is, not with the page's code. The main
page changed a canvas in all 60 of the display's frames a second, since its scope (about 26 a second), its spectrogram
(30) and its spectrum (11.7) arrive at different times and each was drawn in the frame after it came. Its scripts'
largest items were the readouts' parsing and comparing (`morphNodes`, `selectionIn`, `showIn`: 13 ms a second
together), the spectrogram's colour bar (6.2 ms a second) and the spectrogram's rows (3.7 ms a second); the grid's
lines and labels came to about 4 ms a second, too little for a cache of their own.

The other pages cost the main thread 1 to 7 % each with their default settings. A reading of their code found what
grows with their data: the Lock-in page's strip chart and X-Y plot drew every frame of their history (up to 100 000
frames for each of 16 lines), the Meters page laid the page out once for every panel at every message, the Sweeps and
FRA pages redrew all their plots at every pointer move (171.5 ms per pointer move for a gated FRA result of 1800 points
with 1/3-octave smoothing, timed with the checks' stand-ins in Node), and no page but the main one did anything about a
hidden tab. Two latent faults came to light: `lockin.js` declared a `fitText` of its own for canvas text that replaced
`plot.js`'s, so that `fnum` would have thrown on a value too long for its box; it is now `fitCanvasText`.

A resize empties a canvas, and the browser runs resize observers after the frame's drawing, so a plot whose redraw went
through the scheduler showed empty for a frame after every resize, and for as long as a window or a separator was
dragged (the Sweeps and FRA pages had drawn at once before). The resized plot is now drawn at once (interfaces.md,
Section 9.7).

### Measured after the changes

Every page at the full clock, before and after (the main thread in percent of the time; the page's scripts and the
browser's own work on the main thread from the CPU profile, in milliseconds a second; the browser's processes in
percent of one core):

| Page | Main thread (%), before → after | Page scripts (ms/s), before → after | Browser's own work on the main thread (ms/s), before → after | Browser, all processes (%), before → after |
|---|---|---|---|---|
| main (`/`) | 18.8 → 17.3 | 45.1 → 34.3 | 126 → 124 | 56 → 48 |
| Generator | 3.5 → 3.0 | 2.5 → 0.6 | 28 → 24 | 14 → 12 |
| Lock-in | 6.8 → 5.5 | 7.9 → 3.5 | 56 → 48 | 30 → 23 |
| FRA | 4.7 → 4.5 | 0.9 → 0.8 | 42 → 40 | 17 → 19 |
| Sweeps | 3.7 → 3.5 | 0.8 → 0.8 | 31 → 36 | 13 → 12 |
| Impedance | 3.9 → 3.7 | 2.3 → 1.9 | 34 → 29 | 14 → 13 |
| Meters | 6.2 → 5.4 | 13.6 → 3.9 | 37 → 45 | 22 → 18 |
| Files | 1.2 → 1.1 | 2.0 → 1.2 | 7 → 7 | 9 → 14 |
| Filters | 4.5 → 4.1 | 0.7 → 0.7 | 43 → 39 | 14 → 13 |
| Calibration | 2.8 → 2.5 | 0.9 → 0.9 | 20 → 21 | 12 → 11 |
| all ten pages open at once | | | | 90 → 68 |

With their default settings the pages that draw little changed little: what is left of them is the browser's own work,
which no script reduces, and their differences of a few points are within the runs' spread. The pages that draw all the
time saved most in the browser's processes (the main page 8, the Lock-in page 7 and the Meters page 4 points of a
core), and all ten pages open at once 22 points. The pages' scripts fell by a quarter on the main page
($45.1 \to 34.3$ ms/s), by more than half on the Lock-in page ($7.9 \to 3.5$) and by more than two thirds on the
Meters page ($13.6 \to 3.9$); the Sweeps and FRA pages' savings are in their pointer moves and results, which these
idle runs do not exercise.

The main page with the display settings, at the full clock:

| Main page | Main thread (%) | Page scripts (ms/s) | Browser, all processes (%) | Received (kB/s) |
|---|---|---|---|---|
| before, as the data come | 18.8 | 45.1 | 56 | 916 |
| after, as the data come | 17.3 | 34.3 | 48 | 912 |
| after, at most 30 a second | 17.0 | 33.8 | 48 | 907 |
| after, at most 15 a second | 14.1 | 26.2 | 41 | 909 |
| after, display of density 2 | 39.6 | 35.8 | 73 | 905 |
| after, density 2, low-power drawing | 16.6 | 33.4 | 48 | 913 |
| after, without the profiler's frame loop | 16.0 | - | 41 | 911 |
| after, at most 15, without the profiler's frame loop | 12.4 | - | 34 | 910 |

A limit of 30 changes little, since no plot's data come faster than 30 times a second; 15 a second takes the main
thread from 17.3 to 14.1 % and the browser from 48 to 41 % of a core. A display of density 2 has four times the canvas
pixels and more than doubled the main thread ($39.6 / 17.3 = 2.3$); low-power drawing brings it back to the density-1
figure (16.6 %). The trace shows the same in the browser's own work:

| Thread: event (ms/s of own time) | Before | After | After, at most 15 a second | After, without the frame loop | After, at most 15, without the frame loop |
|---|---|---|---|---|---|
| main thread: `Commit` | 75 | 69 | 59 | 59 | 48 |
| compositor: `SoftwareRenderer::DoDrawQuad` | 140 | 66 | 44 | 52 | 38 |
| main thread: `FunctionCall` (the scripts) | 56 | 40 | 34 | 42 | 31 |
| main thread, busy | 237 | 215 | 179 | 199 | 159 |
| compositor's thread, busy | 169 | 92 | 63 | 77 | 53 |

The opaque canvases halved the compositor's software drawing ($140 \to 66$ ms/s) at the same redraw rate; the limit of
15 takes it to 38 to 44. The renderer's `Commit` changed least: 59 ms a second as the data come and 48 at most 15 a
second, without the loop. If each of the 15 redraws a second carries a commit of the three plots, one commit costs about
$48 / 15 = 3.2$ ms, the copying of the three canvases' pixels; it is the part that a board's slower memory would make
dearer, and the part that only smaller or fewer canvas changes reduce. Figure 3 and the table under it show the main
page as the processor's clock was lowered.

![Figure 3](figures/performance_weak_clocks.png)

Figure 3. The main page (30 passes a second, persistence off) on the Linux mini PC with every processor's clock capped
at 4000, 2000, 1200 and 800 MHz, headless Chrome drawing on the processor: left, the renderer's main thread; right, the
browser's processes in percent of one core; before the changes, after them with the plots drawn as the data come, and
after them with at most 15 redraws a second. One run per point. Drawing: `scripts_archive/perf/fig_weak_clocks.py`.

| Clock (MHz) | Main thread (%), before → after → after at most 15 | Browser (%), before → after → after at most 15 | Frames drawn (/s), before → after | Engine (%), before → after |
|---|---|---|---|---|
| 4000 | 18.8 → 17.1 → 13.7 | 55 → 48 → 41 | 60.1 → 60.2 | 3.1 → 3.1 |
| 2000 | 30.3 → 27.7 → 23.4 | 78 → 65 → 68 | 60.1 → 60.1 | 5.2 → 5.0 |
| 1200 | 53.0 → 44.7 → 37.5 | 131 → 105 → 91 | 58.9 → 60.1 | 8.5 → 8.2 |
| 800 | 76.2 → 72.0 → 59.4 | 184 → 163 → 138 | 43.6 → 57.1 | 13.2 → 12.9 |

A fifth of the clock made the main thread $76.2 / 18.8 = 4.1$ times as busy before the changes, a little less than the
five times of a clock five times slower, since the memory kept its speed. At 800 MHz the page drew 43.6 frames a second
before the changes (the main thread was late for more than a quarter of the display's frames) and 57.1 after them; the
browser needed 1.84 cores before, 1.63 after and 1.38 with at most 15 redraws a second, on a computer of two cores and
four threads, beside the engine's 13 % and the gateway's 6 %. (The frames counted as drawn include those in which the
spectrogram painted a row into its picture off the page.) On a board whose cores are slower still, the limit of 15 and
low-power drawing are the settings that keep the page within its processor; they are the user's to set in the Display
dialog, and the defaults stay Automatic and full density.

### What was not done, and why

- **The spectra reduced to the plot's columns in the gateway**, as it does the scope's trace: the spectrum's frame has
  evenly spaced bins that the page uses whole (the octave bands, the cursor's readings, the saved spectrum), so a
  reduced frame would need a new format and a full spectrum on request, and the page already paints the spectrogram's
  rows at its pixel columns (`sgColumns`, `sgPaintRow`). On the mini PC the whole path costs the page about 6 ms a
  second of script (`spectrumPath` 2.5, `sgPaintRow` 3.7); the saving would be mostly the link's 0.77 MB a second, for
  which the rate limit below does more.
- **A cached layer for the grid and the labels**: measured at about 4 ms a second, and copying a cached full-size layer
  costs a software compositor about as much as drawing the lines.
- **Drawing the plots in a worker** (`OffscreenCanvas` with `transferControlToOffscreen`), which would take the
  scripts' drawing and the commits off the main thread: the largest change of all, and a help only where a core is to
  spare beside the engine.

## The frame-rate benchmark again on the Linux computer

The user asked for the full benchmark on the Linux computer again once the engine's persistence and lock-in had been
sped up (The engine on weak computers) and the pages had taken their display pacing (The pages on weak computers), so
that the table of "On the Linux computer" says what the program does now. The matrix is the same: `perf_matrix.py`'s
15 cases, 15 s each, the engine and the gateway on the Linux computer built from main at e0b8d3f (the engine in shared
mode on PipeWire's default devices, the input the headset microphone's noise), the gateway started again for each
case, the main page in a headless Edge on the Windows laptop drawing on the CPU (`scripts_archive/perf_matrix_remote.sh`).
Only the wireless half was run: the direct cable's adapter had come off the laptop, and its first case had already run
over a link that went down, so the cable half was abandoned. The wireless network had its power saving off, as since
"Wi-Fi". The earlier values in the table are the wireless ones of "On the Linux computer".

| `--fps` | Persistence | `--persist-rate` | Pictures received, earlier → now | Scope traces received, earlier → now | Drawn frames | Received (kB/s) | Spectrogram interval sd (ms) | Main thread (%), earlier → now | Browser CPU (%) | Engine CPU (%), earlier → now | Gateway CPU (%), earlier → now |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 30 | off | - | - | 23.5 → 27.3 | 54.8 | 922 | 8.6 | 13.0 → 23.6 | 88 | 3.3 → 4.3 | 1.3 → 1.6 |
| 30 | 32 traces | 10 | 9.9 → 10.0 | 22.4 → 27.9 | 53.9 | 970 | 8.9 | 14.5 → 25.1 | 80 | 4.7 → 4.5 | 1.7 → 1.9 |
| 30 | 32 traces | 20 | 17.6 → 19.3 | 21.9 → 27.3 | 51.5 | 1012 | 9.9 | 15.6 → 28.6 | 92 | 5.5 → 5.4 | 2.0 → 2.0 |
| 30 | 32 traces | 30 | 23.3 → 26.9 | 23.2 → 27.3 | 53.0 | 1049 | 12.2 | 17.0 → 29.1 | 90 | 6.3 → 5.5 | 2.2 → 2.3 |
| 30 | infinite | 10 | 9.9 → 9.5 | 23.0 → 24.8 | 55.4 | 939 | 7.6 | 15.2 → 20.3 | 73 | 4.7 → 5.5 | 1.7 → 1.9 |
| 30 | infinite | 30 | 23.2 → 26.3 | 22.0 → 26.4 | 47.7 | 1042 | 26.7 | 16.6 → 39.3 | 110 | 6.3 → 4.7 | 2.1 → 2.3 |
| 60 | off | - | - | 37.3 → 48.8 | 54.3 | 1009 | 15.7 | 17.9 → 37.0 | 137 | 3.4 → 4.1 | 1.8 → 1.9 |
| 60 | 32 traces | 10 | 10.0 → 10.0 | 37.1 → 48.1 | 58.6 | 1051 | 9.7 | 21.3 → 44.1 | 130 | 4.6 → 4.7 | 2.1 → 2.2 |
| 60 | 32 traces | 30 | 25.8 → 28.3 | 37.5 → 45.7 | 58.8 | 1129 | 8.1 | 24.2 → 53.6 | 154 | 6.5 → 4.7 | 2.6 → 2.6 |
| 60 | 32 traces | 60 | 39.8 → 47.1 | 39.7 → 47.1 | 58.2 | 1224 | 9.1 | 29.8 → 62.2 | 171 | 8.1 → 4.7 | 3.2 → 3.2 |
| 60 | infinite | 30 | 26.6 → 29.1 | 41.2 → 47.7 | 56.7 | 1142 | 11.5 | 29.0 → 64.6 | 172 | 6.5 → 4.6 | 2.6 → 2.7 |
| 60 | infinite | 60 | 39.9 → 47.5 | 39.7 → 47.0 | 56.5 | 1227 | 13.0 | 66.0 → 69.7 | 176 | 8.4 → 4.7 | 3.9 → 3.1 |
| 120 | off | - | - | 45.6 → 55.0 | 59.6 | 1032 | 8.3 | 31.1 → 65.3 | 152 | 3.4 → 4.2 | 2.2 → 2.3 |
| 120 | 32 traces | 60 | 44.4 → 48.4 | 51.6 → 55.3 | 58.7 | 1267 | 9.5 | 37.7 → 66.7 | 189 | 8.3 → 4.5 | 3.3 → 3.5 |
| 120 | 32 traces | 100 | 56.1 → 56.3 | 55.4 → 55.7 | 57.9 | 1304 | 9.7 | 55.0 → 71.9 | 203 | 9.4 → 4.5 | 3.6 → 3.6 |

![Figure 4](figures/performance_linux_again.png)

Figure 4. The benchmark on the Linux computer over the wireless network, earlier (grey, dashed) and with main e0b8d3f (blue), persistence off (0) and at 32 traces. Left: the engine's share of a core against the persistence pictures asked for a second. Right: how busy the page's renderer main thread was. The values are those of the table above (`scripts_archive/fig_perf_linux_again.py`).

**The engine.** Its share of a core no longer grows with the pictures asked for: 4.1 % to 5.5 % in every case, where
the earlier run went from 3.3 % without persistence to 8.1 % to 9.4 % at 60 and 100 pictures a second. That is what
the persistence encoder's change predicts, since it now reads only the rows a trace touched and encodes them with
vector instructions (0.27 ms a full picture with AVX on this computer, The engine on weak computers). Without
persistence the engine used 4.1 % to 4.3 %, against 3.3 % to 3.4 % before.

**What reaches the page.** The scope's traces came 25 to 28 a second at 30 passes (22 to 24 before), 46 to 49 at 60
(37 to 41) and 55 to 56 at 120 (46 to 55), and the pictures as asked up to 20 a second, then 26 to 29 of 30, 47 to 48 of 60
and 56 of 100 (23 to 27, 40 to 44 and 56 before). The earlier text traced the ceiling to the triggers that the
headset microphone's noise gives the scope, about 42 to 47 a second; the ceiling is now near 55. Either the noise gave
more triggers on this day or the engine's shorter work per trace leaves fewer of them unanswered; this run does not
separate the two. The data stayed between 0.92 MB/s and 1.30 MB/s.

**The page.** The page's main thread was busier than before: 20 % to 39 % at 30 passes (13 % to 17 % before), 37 % to
70 % at 60 (18 % to 66 %) and 65 % to 72 % at 120 (31 % to 55 %), with 48 to 60 frames drawn a second (51 to 60
before) and the spectrogram's intervals spread 7.6 ms to 26.7 ms (4.4 ms to 17.3 ms). The pages' new display code is an
unlikely cause: the section above measured the main page's own work before and after it on the Linux computer, at the
full clock and with the same animation-frame loop, and found the main thread busy 18.8 % before and 17.3 % after. That
leaves the 15 % to 30 % more traces the page handled here and the laptop's other load, since other sessions of work
were running builds and checks on it during the run; a profile of the main page alone on an otherwise idle laptop
(`perf_profile.py --pages main --cpu-profile`) would separate the two. The gateway
used 1.6 % to 3.6 % of a core, as before (1.3 % to 3.9 %).

## The server end and slow links

A small board such as a Raspberry Pi can run the engine and the gateway while the page runs on a better computer of
the LAN, or across a WAN or a VPN. Whether that works then depends on the processor time the two programs take on
their own and on what a slow link does to the page. Both were measured on the Linux mini PC (i7-7567U, two cores, four
threads), with the engine and the gateway there and the room's noise at the input.

### The server's processor time

`server_perf_record.sh` (in `scripts_archive/perf/`) runs the engine (capture shared, no output) and the gateway for
20 s with no page connected, then for 20 s with the main page open in a headless browser on the same computer, whose
own time is not counted. The percentages are of one core, from `/proc` over the 20 s (`perf_sampler.py`); the shares of
the functions come from Linux's `perf` sampling at 2 kHz. Each case was run once. "Before" is the code before the
server-end changes of the review (the input controls read on demand, the meter bank stopped while no page shows the
meters, the spectrogram computed only while a page shows it, the readout's medians by selection instead of sorting);
"after" is branch commit 5972b3b with main merged.

| | Engine, no page | Gateway, no page | Engine, main page open | Gateway, main page open |
|---|---:|---:|---:|---:|
| Before | 4.30 % | 0.75 % | 4.25 % | 1.65 % |
| After | 3.55 % | 0.30 % | 3.20 % | 1.45 % |

The engine with no page saved 0.75 points. In the profile before, two entries in the address range of the kernel's
loadable modules held 13.0 % of its samples; the review's earlier call-graph profile traced that time to the engine
reading the sound card's codec description in `/proc` (`read_file`), which it now does only when the input controls
are opened, refreshed or changed. `meters_feed` held 4.5 %. After, neither is among the 25 largest entries. Together
they predict $(0.130 + 0.045) \times 4.30\,\% = 0.75$ points, the saving measured.

The gateway with no page saved 0.45 points. Before, the spectrogram was computed though no page showed it:
`spectrogram_feed` 18.1 %, `log10` 11.7 %, the FFT 15.4 %. After, nothing of it runs; what is left (0.30 % of a core)
is the gateway's pass itself, its largest entries the parsing of a JSON text (7.1 %), `results_slot` (4.3 %, a slot's
name compared at every call) and `main_read` (3.6 %).

With the main page open the gateway saved 0.20 points. Before, the readout's medians sorted every value
(`std::sort`, 16.5 % of its samples); after, `median_of` selects the middle value (`std::nth_element`, 3.5 %). The
difference predicts $0.165 \times 1.65\,\% - 0.035 \times 1.45\,\% = 0.22$ points. The engine with the page open saved
1.05 points, 0.30 more than with no page, though the page received about the same (909 kB/s before, 925 after, the
scope 25.0 and 27.9 traces a second); with one run of each case that difference was not looked into.

### A page on a slow link

**The main page through a throttled link.** `perf_profile.py --link-kbps K --link-latency-ms L` throttles what the
page receives with the browser's own network emulation, which covers the WebSocket. With the open link (loopback) the
page received 925 kB/s:

| Link | Received | Spectrogram | Spectrum | Scope | State | Readout |
|---|---:|---:|---:|---:|---:|---:|
| Open (loopback) | 925 kB/s | 30.0/s | 11.7/s | 27.9/s | 1.8/s | 4.6/s |
| 2 Mbit/s, 50 ms | 166 kB/s | 6.8/s | 1.7/s | 3.7/s | 0.4/s | 0.7/s |
| 0.5 Mbit/s, 100 ms | 33 kB/s | 1.0/s | 0.4/s | 0.8/s | 0.1/s | 0.2/s |

The scope and the spectrum are newest-only (interfaces.md, Section 8.11): they come less often, and each is the newest
when it comes. The state (17.7 kB a message) and the readout wait in the same line as the frames, so at 2 Mbit/s the
page saw a new readout every 1.4 s and a new state every 2.6 s, and at 0.5 Mbit/s every 4.7 s and about every 10 s.
The page took 166 kB/s of the 250 kB/s that 2 Mbit/s carries (66 %) and 33 of 62.5 kB/s at 0.5 Mbit/s (53 %); why not
more was not looked into.

**How late the spectrogram's rows come.** The rows are a time series: every row is kept until the page's backlog
passes its 2 MiB budget, and only then are the oldest dropped. `slow_link_lag.py` connects to the gateway as a page
with the main page's views, with a receive buffer of 64 kB so that the kernel holds little, reads at full speed for
4 s and then at a fixed rate for 60 s, and compares each spectrogram message's arrival with its newest row's capture
time (Figure 5).

![Figure 5](figures/performance_slow_link_lag.png)

Figure 5. The lag of the spectrogram's rows at a page that reads at 2 Mbit/s (blue) and at 0.5 Mbit/s (red), largest
in each window of about 5 s, the band from the smallest: without a limit (dashed), and with the time series' age
limit of 2 s and a page's socket holding at most 131072 bytes unsent (solid).

Without a limit the lag rose at 2 Mbit/s for 25 s and then held at 14.1 to 15.4 s, and at 0.5 Mbit/s it rose
throughout to 48 s at the end of the minute. The rows waited in two places. The first is the operating system's send
buffer of the page's socket, which the gateway's writer counts as sent: Linux grew it to 2.6 MB (`ss -tnm` gave
`tb2626560`), and while a page read at 0.5 Mbit/s it held 2 514 882 bytes unsent, which take
$8 \times 2\,514\,882\ \mathrm{bit} / (0.5 \times 10^{6}\ \mathrm{bit/s}) = 40$ s to cross the link. The second is the
gateway's own queue, where the time series wait until the page's backlog passes the 2 MiB budget: the writer takes the
line and the time series' lane in turn, so the time series get about half of the link's rate $r$, and a budget of
$B = 2$ MiB drains in

$$T = \frac{8B}{r/2} = \frac{8\ \mathrm{bit/B} \times 2\,097\,152\ \mathrm{B}}{0.5 \times 2 \times 10^{6}\ \mathrm{bit/s}} = 16.8\ \mathrm{s}$$

at 2 Mbit/s, and in 67 s at 0.5 Mbit/s. The queue held time series only once the kernel's buffer was full: its first
reports of dropped rows came 20 to 25 s into the read at 2 Mbit/s, and 51 to 56 s into it at 0.5 Mbit/s. Only the
newest-only frames stayed current. The lock-in stream and the meters are time series as well; they are small (the
lock-in's 6.4 kB/s at 100 Sa/s), and they lag as long as the spectrogram's rows ahead of them.

### The age limit and the socket's cap

Two changes followed, both with values the user chose. A time-series message that has waited longer than 2 s goes
(`--series-age`, interfaces.md, Section 8.11), and a page's socket may hold at most 131072 bytes unsent in the kernel
(`--tcp-unsent`, TCP_NOTSENT_LOWAT, set by a local option of the vendored CivetWeb; gateway/README.md, "CivetWeb"), so
that the backlog stays in the gateway's queue where the age limit acts. The same reader, at the same two rates, the
lag over the last 10 s of the minute (the reader's last line):

| Link | No limit | Age limit alone | Age limit and cap |
|---|---:|---:|---:|
| 2 Mbit/s | 14.1 to 15.3 s | 10.6 to 11.7 s | 2.7 to 3.2 s (median 3.0) |
| 0.5 Mbit/s | 46.2 to 48.2 s, still rising | 42.0 to 44.0 s | 5.0 to 6.7 s (median 5.6) |

The age limit alone bounded the queue's share, but the kernel still held megabytes. With the cap the socket held about
180 kB (`ss -tnm`: 131072 bytes unsent and what was in flight within the reader's 64 kB window), and the lag stayed
level from the first 10 s on. What is left is the sum of the waits: the age limit $A = 2$ s, the cap $L = 131\,072$
bytes and the reader's receive buffer $R = 65\,536$ bytes crossing the link, and the message being written, at most a
spectrum of $M \approx 32\,800$ bytes:

$$\tau \approx A + \frac{8\,(L + R + M)}{r} = 2\ \mathrm{s} + \frac{8 \times 229\,408\ \mathrm{bit}}{0.5 \times 10^{6}\ \mathrm{bit/s}} = 5.7\ \mathrm{s}$$

at 0.5 Mbit/s against the measured median of 5.6 s, and $2 + 0.9 = 2.9$ s at 2 Mbit/s against 3.0 s. The receive
buffer is this reader's; a browser's socket has the size its system gives it. The rows that do not fit go: the
gateway's reports counted 1009 spectrogram messages dropped in the minute at 2 Mbit/s and 1415 at 0.5 Mbit/s, as
the spectrogram alone needs 3.1 Mbit/s; the page shows the gaps. On the open link (loopback) the main page received
919 kB/s with the cap, the spectrogram's 30 rows a second, against 925 kB/s before, so a fast link is not slowed: bytes
in flight do not count toward the cap. On Windows the cap sets the socket's send buffer instead; it was not measured
there.

### What is left for a decision

- **The state and the readout ahead of the frames.** They are small text messages that now wait behind a spectrum of
  33 kB in the line; sending them first would make the readout current on a slow link at the cost of the frames' turn.
- **A slow page's frame rate set by the gateway.** The gateway knows how fast each page drains its queue and could
  lower that page's rate for the newest-only frames and the gathered rows, as the page's own Display setting does by
  hand now (Section 9.7).

## The FIR filters' arithmetic, and further ways to speed it up

The engine runs an FIR for every output frame of a streaming generator source (noise, sweeps, the pass-through) and
for every frame and channel of the input filter, so its cost is paid continuously on the render and capture threads.
Plan Section 64.2 gave the vector kernel that both filters use since the coefficient import. The user then asked
whether fused multiply-add (FMA) would help, also for short FIRs, and which published techniques would make the FIR
faster still. This section measures the candidates that change only the arithmetic, on the development laptop, and
gives the others with their sources and estimated gains. Nothing in the engine was changed by it; the choices are
listed at the end.

### The measurement

`scripts_archive/fir_speed/bench_fir.cpp` is a stand-alone program with each variant written out. It was compiled with
MSVC 19.52 (`/O2`) and run under Windows on an Intel Core i7-1185G7 (11th generation, four cores, with AVX2, FMA and
AVX-512), with no engine or gateway running. It times as `engine/diagnostics/simd_checks --time` does: one tap set, a
window sliding over a history of random values, 4096 output frames per run, and the median of seven repetitions after
a warm-up; one channel, 64-bit floats. The laptop was in use while it ran (about 20 % of its processor taken by other
programs), and single runs of the same variant differed by up to a factor of three, so the program was run nine times
(`research_records/fir_speed/bench_run_1.txt` to `_9.txt`). Two summaries follow from them
(`scripts_archive/fir_speed/bench_medians.py`, `research_records/fir_speed/medians.txt`). The absolute times are the
minimum over the nine runs, the estimate of the time undisturbed by other programs, since those can only add time; the
median follows it. The comparisons are taken within each run, where every variant is timed one after the other within
seconds, so that a slow spell of the computer affects them alike, and summarised by the median of the nine ratios.
Each variant's error was taken against an exact sum (a compensated sum that adds each product's rounding error,
computed with `std::fma`), relative to $\sum_k \lvert h_k x_{n-k} \rvert$: it was at most $2.2 \times 10^{-16}$ for every
variant and length, so every variant is as exact as the plain loop and the choice between them is one of speed alone.

| Variant | 31 taps (ns) | 255 taps (ns) | 1023 taps (ns) | 4095 taps (ns) |
|---|---|---|---|---|
| Plain loop (the filters before plan Section 64) | 16.6 / 18.6 | 225.8 / 262.2 | 985 / 1084 | 4212 / 4741 |
| AVX, two accumulators, multiply and add (the engine's kernel) | 7.55 / 9.3 | 34.7 / 38.8 | 122.1 / 138.0 | 927 / 1117 |
| The same, ending as the FMA variants end | 9.47 / 10.9 | 36.3 / 42.7 | 128.7 / 150.8 | 930 / 1051 |
| AVX, four accumulators | 11.6 / 14.4 | 36.4 / 43.4 | 107.1 / 120.8 | 894 / 1010 |
| AVX, eight accumulators | 16.5 / 20.1 | 45.0 / 54.5 | 117.5 / 133.0 | 796 / 951 |
| AVX with FMA, two accumulators | 8.48 / 10.3 | 36.2 / 43.0 | 134.5 / 143.9 | 946 / 1047 |
| AVX with FMA, four accumulators | 11.2 / 13.1 | 35.8 / 43.1 | 112.4 / 120.4 | 842 / 927 |
| AVX with FMA, eight accumulators | 15.8 / 21.4 | 42.8 / 49.7 | 117.9 / 126.2 | 757 / 1118 |
| AVX-512 with FMA, four accumulators | 7.54 / 9.1 | 24.0 / 31.5 | 78.5 / 82.6 | 690 / 985 |
| Linear-phase fold, FMA, four accumulators (a symmetric FIR) | 11.8 / 13.7 | 33.9 / 41.6 | 105.4 / 111.5 | 420 / 555 |
| 32 outputs per pass, without FMA | 2.54 / 2.9 | 18.1 / 22.5 | 77.6 / 80.1 | 305 / 376 |
| 32 outputs per pass, FMA | 2.10 / 2.5 | 13.3 / 16.6 | 55.5 / 58.3 | 226 / 279 |

The time of one output frame, the minimum and the median of the nine runs.

| Variant | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| The engine's kernel, ending as the FMA variants end | 0.85 | 0.95 | 0.95 | 1.00 |
| AVX with FMA, two accumulators | 0.89 | 0.96 | 0.95 | 0.99 |
| AVX with FMA, four accumulators | 0.70 | 0.96 | 1.15 | 1.11 |
| AVX with FMA, eight accumulators | 0.47 | 0.82 | 1.08 | 1.18 |
| AVX-512 with FMA, four accumulators | 1.00 | 1.41 | 1.64 | 1.21 |
| Linear-phase fold, FMA, four accumulators | 0.64 | 0.98 | 1.21 | 2.45 |
| 32 outputs per pass, without FMA | 3.00 | 1.85 | 1.64 | 3.37 |
| 32 outputs per pass, FMA | 3.81 | 2.51 | 2.25 | 4.55 |

The speed relative to the engine's kernel, the median over the nine runs of the ratio taken within each run (above 1:
faster). The smallest and largest ratio of each cell are in `medians.txt`.

| The same loop without and with FMA | 31 taps | 255 taps | 1023 taps | 4095 taps |
|---|---|---|---|---|
| Dot product, two accumulators | 1.06 [0.66, 1.12] | 0.98 [0.59, 1.17] | 1.01 [0.83, 1.33] | 1.01 [0.88, 1.40] |
| Dot product, four accumulators | 1.05 [0.70, 1.47] | 1.02 [0.83, 1.21] | 1.00 [0.95, 1.36] | 1.04 [0.78, 1.45] |
| Dot product, eight accumulators | 1.02 [0.77, 1.71] | 1.08 [0.95, 1.55] | 1.05 [0.96, 1.28] | 1.02 [0.78, 1.42] |
| 32 outputs per pass | 1.25 [0.59, 1.47] | 1.35 [1.21, 1.99] | 1.36 [0.98, 1.41] | 1.38 [1.05, 1.56] |

The speed FMA gives within each kernel: the median over the nine runs of the ratio taken within each run, the smallest
and largest in brackets.

![Figure 6](figures/performance_fir_kernels.png)

Figure 6. The time of one FIR output frame against the FIR's length for the main variants of the first table above, the
minimum of the nine runs.

![Figure 7](figures/performance_fir_fma.png)

Figure 7. The speed FMA gives within each kernel, from the third table above: in the dot product it stays within a few
per cent of none at every length, in the 32-output kernel it is 1.25 to 1.38 times at every length, the shortest
included.

### FMA helps short and long FIRs alike, but only where the loop waits on its arithmetic

FMA does a 4-wide multiply and add in one instruction instead of two. In the dot product, which the engine's kernel
computes for each output, it gave 1.06, 0.98, 1.01 and 1.01 times at 31, 255, 1023 and 4095 taps with two
accumulators, and no more with four or eight (at most 1.08). The dot product is limited by two other things. Every
4-wide multiply-add needs two vectors loaded from memory, a tap vector and a history vector, and FMA does not reduce
the loads. And each addition into an accumulator must wait for the previous one: an AVX addition and an AVX FMA both
take 4 cycles from input to result on this core family [Abel and Reineke, uops.info: characterizing latency,
throughput, and port usage of instructions on Intel microarchitectures, ASPLOS 2019, doi:10.1145/3297858.3304062, and
the instruction tables at uops.info for Ice Lake], so FMA does not shorten that chain either. At 31 taps the dot
product's time goes mostly to what is not multiply-adds at all: the seven vector steps, the last taps, the final sum
of the vector's four lanes and the call. Even the way the loop ends counts for more there than FMA: the engine's loop
ends its last 7 taps one by one, the FMA variants' loop takes 4 of them as one more vector step, and the engine's loop
was 1.18 times faster for it ($1/0.85$) with no FMA in either.

In a kernel that is not limited by its loads, FMA pays at every length. Computing 32 consecutive outputs at once, each
tap loaded once and broadcast into eight accumulators of four outputs (an outer product rather than a dot product),
loads one broadcast value and eight history vectors per tap for eight 4-wide multiply-adds, $9/8 = 1.125$ loads per
multiply-add where the dot product needs 2, and its eight accumulators are independent. There the arithmetic is the
limit, and FMA, which halves it, gave 1.25, 1.35, 1.36 and 1.38 times at 31, 255, 1023 and 4095 taps (Figure 7). At
31 taps the kernel does $31 \times 8 = 248$ vector multiply-adds per 32 outputs and little else, so FMA's gain shows
there as it does at 4095.

### Many outputs per pass is the largest gain

With FMA, the 32-output kernel took 2.10, 13.3, 55.5 and 226 ns per frame, 3.81, 2.51, 2.25 and 4.55 times the engine's
kernel at 31, 255, 1023 and 4095 taps. Each output's terms are still added in tap order, as in the plain loop. At 1023
taps the share of a core per channel, $\eta = t_\mathrm{frame}\, f_s$ (plan, Eq. 254), falls from
$122.1\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.59\ \%$ to $55.5\ \mathrm{ns} \times 48\,000\ \mathrm{s^{-1}} = 0.27\ \%$
at 48 kHz, and from 2.34 % to 1.07 % at 192 kHz. It needs a block of frames: the generator's streaming sources are
filtered frame by frame inside the render loop (`gf_stream_value`), and the input filter frame by frame and channel by
channel (`write_range`). Both would filter a block instead, the render block and the capture packet, which they
already hold; the latency stays the same, since no output waits for a later input. A block shorter than 32 frames would
take a 4-output or the dot-product form for its rest.

### The linear-phase fold halves the taps a symmetric FIR reads

A symmetric FIR, $h_k = h_{L-1-k}$, gives $y_n = \sum_{k < L/2} h_k\,(x_{n-k} + x_{n-L+1+k})$ plus the middle tap for an
odd $L$, half the multiplications and half the taps read [Oppenheim and Schafer, Discrete-Time Signal Processing, 3rd
ed., 2010, Section 6.5.3, the structures for linear-phase FIR systems]. With FMA and four accumulators it was 1.21 times
the engine's kernel at 1023 taps and 2.45 times at 4095 taps, and 1.81 times the same symmetric FIR without the fold at
4095 taps. The gain at 4095 taps exceeds what halving the multiplications gives, because the taps and the history
together hold $2 \times 4095 \times 8\ \mathrm{B} = 64\ \mathrm{KiB}$, more than the 48 KiB first-level data cache of
this core, and the fold reads only half of the taps. It applies to every symmetric or antisymmetric FIR: the Gaussian
low-pass, the response blocks, and most imported designs (window and equiripple designs are linear phase). Its
combination with 32 outputs per pass was not measured.

### More accumulators and AVX-512 help only at some lengths

Four accumulators sped up 1023 taps by 1.15 (with FMA) and eight accumulators 4095 taps by 1.18, by giving the
additions more independent chains; at 31 taps they only add work at the end (0.47 to 0.70 times). Eight doubles per
instruction (AVX-512) gave 1.41, 1.64 and 1.21 times the engine's kernel at 255, 1023 and 4095 taps. This laptop's
processor has AVX-512; Intel's client processors from the 12th generation on do not, and AMD's Zen 4 and Zen 5 do. It
would be one more kernel chosen at run time, as SSE2, AVX and NEON are now, and its gain on top of 32 outputs per pass
was not measured.

### Published methods for the other parts

**The gateway's previews.** They are not real-time, but they decide how quickly the plots follow a corner being dragged
(up to ten previews a second). From the code, the Filters page's analysis evaluates the filter's response at about
11,800 frequencies (600 for the plots, 3000 for the group delay, 8191 for the noise bandwidth), each tap with a cosine
and a sine, so about $11\,800 \times 255 = 3.0 \times 10^{6}$ pairs at 255 taps; and its time responses run the FIR as a
plain loop over up to $2^{20}$ frames, $2^{20} \times 255 = 2.7 \times 10^{8}$ multiply-adds per run. At the plain loop's
measured $225.8\ \mathrm{ns} / 255 = 0.89$ ns per multiply-add (its minimum), one run takes about
$2.7 \times 10^{8} \times 0.89\ \mathrm{ns} = 0.24$ s, and a preview with a low-pass makes two (the impulse response,
and the low-pass alone's step), so a worst case (a corner near 0.1 Hz with 255 taps) approaches half a second. This is
an estimate from the operation count; the previews' times were not measured. The generator editor's plots evaluate at
least 600 points with one or two trigonometric functions per tap, up to 4095 taps. Three published remedies apply. The
engine's vector kernel, or the 32-output form, would speed up the time responses' FIR $1/0.15 = 6.7$ times at 255 taps
by the second table. These responses have no latency limit, so an FFT convolution by overlap-save [Stockham,
High-speed convolution and correlation, AFIPS Spring Joint Computer Conference, 1966, doi:10.1145/1464182.1464209]
fits them: with an FFT of $N$ points giving $N - L + 1$ outputs, it costs about $(5 N \log_2 N + 3N)/(N - L + 1)$
operations per output (plan, Eq. 256), for $L = 255$ and $N = 2048$
$(5 \times 2048 \times 11 + 3 \times 2048)/1794 = 66$ against $2L = 510$ for the direct sum, about 7.7 times fewer.
And the responses need no cosine per tap: on the logarithmic grids, and on the noise bandwidth's linear grid,
$k f_s / 16\,382$ for $k = 1 \ldots 8191$, the recurrence the engine already uses (one complex multiply-add per tap,
the exact angle taken again every 32 taps, `gen_filter.cpp`, `fir_at`) replaces the cosine and the sine. That linear
grid is not an FFT's (8191 is prime); an FFT of the taps padded to 16384 points would serve only a grid of
$k f_s / 16\,384$, which moves the noise bandwidth's last digits (C24 below).

**The engine's builds.** A periodic table already takes the FIR's response at its bins with one FFT of the taps folded
onto the period, and a tone takes its response by the recurrence. A filtered wave takes the response at each of up to
2047 harmonics by the recurrence, $2047 \times 4095 = 8.4 \times 10^{6}$ complex multiply-adds at 4095 taps per build;
the chirp-z transform computes the response at equally spaced frequencies $kf$ with three FFTs [Rabiner, Schafer and
Rader, The chirp z-transform algorithm, IEEE Trans. Audio Electroacoust. 17(2), 86–92, 1969,
doi:10.1109/TAU.1969.1162034], here of $N = 8192 \ge 2047 + 4095 - 1$ points, about
$3 \times 5 \times 8192 \times 13 = 1.6 \times 10^{6}$ operations against about ten per multiply-add of the recurrence,
some fifty times fewer. It matters only for a filtered wave retuned often; its build time was not measured.

**The second-order sections.** A recursion cannot be vectorised along time without changing the arithmetic: scattered
look-ahead [Parhi and Messerschmitt, IEEE Trans. Acoust. Speech Signal Process. 37(7), 1099–1117, 1989,
doi:10.1109/29.32286] adds poles and zeros that cancel only in exact arithmetic. The sections can be vectorised across
channels when every channel has the same filter, the Filters page's default: two channels per SSE2 vector, four per AVX
vector. Their cost per frame was not measured here.

**Longer FIRs.** Only if the limits are raised (255 taps on the input filter, 1023 for the streaming kinds) does a
partitioned FFT convolution pay: uniformly partitioned overlap-save with a direct-form head keeps the delay at zero
[Gardner, Efficient convolution without input-output delay, J. Audio Eng. Soc. 43(3), 127–136, 1995], an optimal
non-uniform partition minimises the work for a given delay [Garcia, Optimal filter partition for efficient
convolution with short input/output delay, AES 113th Convention, paper 5660, 2002], and Wefers compares the classes
[Partitioned convolution algorithms for real-time auralization, Logos, Berlin, 2015, doi:10.18154/RWTH-2015-02185].
For $L = 4095$ with a 256-tap direct head and partitions of 256 frames (FFTs of 512 points, 15 partitions), the
estimate is $2 \times 256 = 512$ operations for the head, $2 \times \frac{5}{2} \times 512 \times 9 / 256 = 90$ for the
two FFTs and $8 \times 15 = 120$ for the spectral products per output, about 720 in all against 8190 for the direct sum,
eleven times fewer. The measured 32-output kernel already brings 4095 taps to 226 ns, 4.55 times faster than now,
without any new structure, so a partitioned convolution is the step for filters well beyond 4095 taps or many
channels.

**Our own designs.** For the filters the gateway designs, not the taps the user imports, a narrow filter can run at a
lower rate (decimate, filter, interpolate [Crochiere and Rabiner, Multirate Digital Signal Processing, Prentice-Hall,
1983]), a sharp one can be built from a sparse prototype and a short image suppressor [Neuvo, Dong and Mitra,
Interpolated finite impulse response filters, IEEE Trans. Acoust. Speech Signal Process. 32(3), 563–570, 1984,
doi:10.1109/TASSP.1984.1164348] or by frequency-response masking [Lim, IEEE Trans. Circuits Syst. 33(4), 357–364, 1986,
doi:10.1109/TCS.1986.1085930], and a cascade of moving averages approaches a Gaussian at a cost that does not grow with
its width [Wells, Efficient synthesis of Gaussian filters by cascaded uniform filters, IEEE Trans. Pattern Anal. Mach.
Intell. 8(2), 234–239, 1986, doi:10.1109/TPAMI.1986.4767776], which would lift the Gaussian low-pass's lowest corner,
about $f_s/240$ today. Each changes the design, not only its speed.

**Not worth it here.** 32-bit floats would double the vector width, but by Higham's bound
$\lvert \hat{s} - s \rvert \le \gamma_n \sum_k \lvert a_k b_k \rvert$ with $\gamma_n \approx n u$ and $u = 2^{-24}$
[Higham, The accuracy of floating point summation, SIAM J. Sci. Comput. 14(4), 783–799, 1993, doi:10.1137/0914050], a
1023-tap sum may be off by $1023 \times 5.96 \times 10^{-8} = 6.1 \times 10^{-5}$ of the terms' magnitudes, $-84$ dB, where
the digital loopback reads a THD+N of $-152.6$ dB (plan Section 65). The fast FIR algorithms [Mou and Duhamel,
Short-length FIR filters and their use in fast nonrecursive filtering, IEEE Trans. Signal Process. 39(6), 1322–1332,
1991, doi:10.1109/78.136539] and the minimal filtering algorithms after Winograd [Lavin and Gray, Fast algorithms for
convolutional neural networks, CVPR 2016, 4013–4021, doi:10.1109/CVPR.2016.435] trade multiplications for additions: a
two-parallel fast FIR computes two outputs with three sub-filters of $L/2$ taps, $3/4$ of the multiplications. In the
dot product the multiplications are not what limits the kernel (FMA, which halves the arithmetic instructions, gave at
most 8 % there), and the 32-output kernel already brings the arithmetic down by its own means, so these would gain
little for their complexity.

### The choices left to the user

1. Block processing with 32 outputs per pass, FMA chosen at run time, in both filters: 2.3 to 4.6 times the present
   kernel, measured; the render and capture loops filter blocks; no added latency; rounding as the plain loop.
   Built in both filters (plan Section 71).
2. The linear-phase fold for symmetric FIRs on top of it: 2.45 times at 4095 taps in the dot-product form, the
   combination not measured.
3. The gateway's previews: the vector kernel, an FFT convolution for the time responses, and an FFT or the
   recurrence for the responses; their time should be measured first.
4. An AVX-512 kernel as one more choice at run time: 1.2 to 1.6 times on processors that have it, to be measured
   again after the first.
5. A partitioned convolution or multirate designs, only for longer filters or changed designs.

FMA also changes results in the last bits between processors with and without it (one rounding per term instead of
two). Every x86-64 processor since Intel's Haswell (2013) and AMD's Piledriver (2012) has it, as does every 64-bit Arm
processor, so a processor without it would be an old one, and the checks compare within the bound $\gamma_n$ either
way. In the present dot-product kernel FMA alone would gain nothing measurable; it belongs with the 32-output kernel.

## Plot areas that stay put, and painting only the plot area

The user saw the lock-in's plots "dither" and asked whether making the axes stay would also save drawing. The cause of
the dithering, and its fix, are in interfaces.md, Section 9.9: a plot's margin followed its widest tick label at
every draw, and the plot area moved whenever an automatic range changed the labels' width. This section answers the
question of drawing, with a benchmark, and lists what an audit of every page's plots found besides.

### A fixed layout saves little drawing by itself

Every frame of a plot that streams paints its whole canvas: the background, the grid, the labels and the traces. A
margin that no longer moves does not change that, and the browser's costliest share, the commit of a changed canvas
and its compositing (Section "Where a page's time went"), depends on how often and how large a canvas changes, not on
what is drawn in it. What a moving margin did cost besides were the jobs keyed on the plot area's width, which now run
only after a deliberate change: the Meters trend reduced every trace's values to its pixel columns again at each
change of width (`meters.js`, `drawTrend`, the strokes redone when `P.pw` changes), and the main page's scope sent its
persistence settings again and dropped the picture, since the picture's width is the plot area's (`app.js`,
`sendPersist`).

### Painting only the plot area

With the plot area fixed, the axes need not be painted at every frame. A `Plot` made with `keepAxes` (interfaces.md,
Section 9.9) paints only its plot area at each frame and paints its margins, with the tick labels and the units,
only when what they hold changed. `scripts_archive/perf/keep_axes_bench.py` measured it in a headless Edge with no GPU,
the canvases drawn on the processor as in the checks, with the repository's `plot.js` and no engine or gateway: a plot
of 1200 by 400 pixels with eleven x labels, nine y labels, two units and two traces of 2000 points that move from
frame to frame; after each frame `getImageData` of one pixel makes the browser draw the frame at once, so that the
time holds the drawing and not only the recording of the commands; each time is the median of five rounds of 300
frames.

| Measured | Full repaint | Plot area only (`keepAxes`) |
|---|---|---|
| Pixels differing from a full repaint, of 480 000: after 60 frames with the same axes; after the y labels changed; after a stale line wider than the plot area | | 0, 0, 0 |
| Time per frame with the traces (ms) | 2.30 | 2.20 |
| Time per frame of the axes alone, no traces (ms) | 0.60 | 0.45 |

The first version left 2 pixels in 480 000 different by 3 of 255 grey levels, and a whole column for the one frame in
which the margins were painted again: the grid's last lines lie one pixel outside the plot area, at its right and
bottom edges, and painting the margins erased them for that frame. The plot area's repaint now takes in that band.

The saving is the tick labels' and units' text, $\Delta t = 0.60 - 0.45 = 0.15$ ms a frame of the axes alone, and
$2.30 - 2.20 = 0.10$ ms a frame with the traces. A page saves its plots' draws a second times that:

$$S = n\,\Delta t,$$

where $n$ is the frames a second drawn by the plots made with `keepAxes`. On the main page the scope comes about 26
times a second and the spectrum 11.7 times (Section "What each page receives and draws"), $n \approx 38$, so
$S \approx 38 \times (0.10 \text{ to } 0.15) = 3.8$ to $5.7$ ms a second, the same order as the 4 ms a second the
grid's lines and labels took in the profile of Section "Where a page's time went"; the lock-in's strip chart, drawn
about 23.5 times a second, saves $23.5 \times (0.10 \text{ to } 0.15) = 2.4$ to $3.5$ ms a second, and the Meters trend
at about 25 a second $2.5$ to $3.8$ ms a second. Against a main thread busy about 215 ms a second on the main page
these are 2 to 3 %. The compositor's share should not change, since each frame still changes the canvas. The pages
themselves were not profiled with `frontend/tools/perf_profile.py`: an engine and a gateway were running on this
computer when it was built, and the profiler starts its own.

### What the audit of the plots found besides

An audit of every plot on every page (`app.js`, `generator.js`, `lockin.js`, `fra.js`, `sweeps.js`, `impedance.js`,
`meters.js`, `histogram.js`, `calibration.js`, `filters.js`, `genfilter.js`, `polezero.js`) looked for anything else
that moves a plot or makes it repaint without need. Its findings, checked at their code, are open for the user's
decision; the line numbers are those of main when it was read.

| What moves or repaints | When | Where | Why |
|---|---|---|---|
| Both spectrogram slices change height by a line, and are reallocated and drawn again | The pointer enters or leaves the spectrogram with the slices on | `index.html`, `#sg-slice-info`; `app.js`, `showIn($("sg-slice-info"), ...)` | The line is empty or one line tall, with no room reserved, above the slices that take the rest of the box |
| The x axis, its grid and the y axis rescale at each step | A sweep runs | `sweeps.js`, the home range from the points measured so far (lines 447 to 475) | The planned levels and frequencies are known but not used for the axis |
| The strip chart's y grid, labels and SI prefix change and can flip back | Spot readings stream | `impedance.js`, `linearHome` at each draw (line 1056) | No hysteresis |
| The y axes of the magnitude, phase, delay, SNR and distortion plots rescale at each step | A stepped FRA run | `fra.js`, the ranges from each partial result (lines 1602 to 1652) | The x axis is fixed to the band during a run, the y axes are not |
| The phase-transform correlation's scale flips between two 1-2-5 values | Its peak lies near a step | `app.js`, `ymax = niceAbove(big)` at each frame (line 3428) | No hysteresis |
| The lock-in's strip chart and phasor change height by a line | A PLL locks or unlocks, at a plots width of about 600 to 700 px | `lockin.html`, `#li-pll-read`; `lockin.js`, "locked for … s" or "not locked" (line 1747) | The line wraps only with the longer text; no room reserved |
| The histogram's logarithmic axis jumps by a decade | The largest or smallest count lies near a power of ten | `histogram.js`, `top` and `bottom` at each message (lines 225 to 226) | The linear axis has hysteresis, the logarithmic one has not |
| An automatic range shrinks and grows again at each frame | Frames whose span changes more than threefold (bursts, gaps; the Generator page's silence gives ±FS) | `niceRange` in `plot.js` and `lockin.js`, and its callers | Its rule for shrinking has no delay; with the scope's persistence each flip sends the settings again and drops the picture |
| Every response plot resizes, and a scroll bar may appear | The first partial result of an FRA run shows the coherence, SNR and distortion panels | `fra.js`, the panels shown with their first values (lines 609 to 612) | Panels appear with their data |
| The impulse plot's area moves sideways | A gate is applied or released, Full record, a zoom, a new result | `fra.js`, `fraLabelMargin` without a key (line 958) | The margin follows the labels |
| A canvas is reallocated and drawn again whole with no change of size | Any layout change of a fraction of a pixel | `plot.js` and `lockin.js`, `Plot.resize()` from the ResizeObserver | No check that the canvas's pixel size changed (the Meters page's sparklines have one) |
| A plot shows empty for a frame | Every resize | `impedance.js`, `calibration.js`, `filters.js`, `genfilter.js`: redrawn in the next frame | Not drawn at once, as the other pages do (Section "Where a page's time went") |
| The spectrogram's heading line is laid out again | Every spectrogram draw and pointer move | `app.js`, `#sgram-info` written without checking for a change (line 1064) | Its size does not change, so the cost is the layout alone |
| A neighbouring plot resizes once | The lock-in's statistics table shows, the Impedance spot panel appears, the histogram's statistics table empties, the Generator page's stale note wraps | `lockin.js`, `impedance.js`, `histogram.js`, `generator.html` | Content shown or emptied without room reserved |
| A scroll bar, or a second heading row | Narrow windows | `fra.html`, `#fra-polar-info`; the main page's scope heading in its narrow mode | A heading that does not shrink |

The first four and the PLL line are the ones a user meets most: the slices jump under the pointer, a sweep's and an FRA
run's axes rescale at each step, and the impedance strip chart's axis changes as readings come. The fixes are of the
kinds already used elsewhere: room reserved for a line, the planned range for a run's axis, hysteresis for a range,
and a check of the pixel size before reallocating a canvas.

## The FFT engines and zlib on the Linux computer

With the Linux computer free, the user asked whether the FFT library limits the program's performance and whether a
faster zlib exists. The deflate libraries were to be measured against the gateway's own coding of the persistence
pictures, the zero-run coding of "What compressing the pictures saves and costs" above. This section times five FFT
libraries and eight compression libraries on that computer, on the code the engine and the gateway run and on the
pictures saved for that section. Nothing in the program was changed; the choices are listed at the end.

### How the libraries were built and timed

Everything ran on the Linux computer: an Intel Core i7-7567U (Kaby Lake, two cores and four threads, up to 4.0 GHz, with
AVX2 and FMA) under Ubuntu 24.04.5, with the processor's governor as installed (`powersave`), reached over the wireless
network. No engine or gateway was running, which was checked before each run, and nothing else ran beside the
benchmarks. Every program was compiled with GCC 13.3 at `-O3`, the optimisation of the engine's Release build. The
libraries not already on the computer were downloaded with the user's approval and built outside the repository, in a
folder deleted afterwards:

- FFTW 3.3.10, the release archive of fftw.org (SHA-256
  `56c932549852cddcfafdab3820b0200c7742675be92179e59e6215b340e26467`), configured with `--enable-sse2 --enable-avx --enable-avx2 --enable-fma` and built as a static library; its version
  string reports the codelets it holds, `fftw-3.3.10-sse2-avx-avx2-avx2_128`.
- PFFFT, the double-precision fork at github.com/marton78/pffft (commit `4d219e1fa29609b74b6026aa41b902b91d67db1c`),
  built with double precision only. It picks its SIMD variant at run time and took `AVX/x86_64_v3` here.
- KissFFT, github.com/mborgerding/kissfft (commit `de93ec32a1bed6360d6c37a71bea4d984394bb42`), compiled with double as
  its scalar.
- MKL 2025.0, the run-time library that the computer's Anaconda installation already holds (`libmkl_rt`), with the
  headers of the matching package `mkl-include` 2025.0.0, used single-threaded.
- zlib-ng 2.2.4, github.com/zlib-ng/zlib-ng at tag 2.2.4 (commit `860e4cff7917d93f54f5d7f0bc1d0e8b1a3cb988`), built
  as a static library with its own interface (`zng_` functions) and its default choice of SIMD routines at run time.

pocketfft was the engine's own: `engine/src/fft.cpp` with the vendored header, called as the engine calls it. The
computer already had the other compression libraries: Ubuntu's zlib 1.3, linked statically, and Anaconda's zlib 1.3.2,
zlib-ng 2.0.7, libdeflate 1.22, brotli 1.2.0, zstd 1.5.7 and LZ4 1.9.4.

The FFT benchmark (`scripts_archive/fft_zlib_bench/fftbench.cpp`) times the forward real transform of $N$ doubles into
$N/2 + 1$ complex values on one thread, for $N = 2^4$ to $2^{22}$. Each library transforms out of place where it can;
pocketfft, as `fft_reald_forward` calls it, copies the input into a work array, transforms it in place and reorders the
result into (re, im) pairs, and a second row times the copy and the transform without the reordering. Planning is not
counted (FFTW plans with `FFTW_MEASURE`). Each time is the median of seven repetitions, each repeated until it lasted at
least 50 ms; the whole program ran three times, and the tables give the median of the three runs
(`research_records/fft_zlib_bench/fft_run_*.txt`, `fft_small_*.txt` and `summary.txt`). Every library's output was
compared with pocketfft's: the largest $\lvert X_k - X_k^\mathrm{ref} \rvert$ over the largest
$\lvert X_k^\mathrm{ref} \rvert$ was at most $9.4 \times 10^{-16}$ for every library and length, so all of them are
equally exact and the choice between them is one of speed and licence.

The compression benchmark (`compbench.cpp`) takes the 48 pictures that `persist_measure.py --save-pictures` kept for
"What compressing the pictures saves and costs": twelve of each of its four cases, each 511 584 bytes ($1168 \times 219$
pixels for each of two channels), as the gateway codes them. It is built once for each library, so that two zlibs never
share a program. Every coder codes each picture, decodes it and compares the result with the picture before it is timed.
The deflate and inflate streams are made once for each level and reset for each picture, as a gateway would keep them;
brotli's one-shot functions set up their state on every call. Each time is the median of five runs over the twelve
pictures, each run repeated until it lasted at least 0.1 s, divided by twelve; each build ran three times, and the
tables give the median (`comp_run_*.txt`, `comp_summary.txt`).

### pocketfft takes about three times as long as the libraries that use SIMD within one transform

| $N$ | pocketfft, as the engine calls it | pocketfft without the reordering | FFTW 3.3.10 | PFFFT | MKL 2025.0 | KissFFT |
|---|---|---|---|---|---|---|
| 16 | 0.0739 | 0.0690 (1.07) | 0.0211 (3.50) | no plan | 0.0299 (2.47) | 0.0548 (1.35) |
| 256 | 0.717 | 0.646 (1.11) | 0.234 (3.07) | 0.197 (3.63) | 0.242 (2.96) | 1.18 (0.61) |
| 1024 | 3.44 | 3.23 (1.07) | 0.977 (3.52) | 0.872 (3.95) | 1.06 (3.24) | 5.38 (0.64) |
| 2048 | 7.76 | 7.02 (1.11) | 2.11 (3.67) | 2.44 (3.18) | 2.48 (3.13) | 10.1 (0.77) |
| 8192 | 42.4 | 38.3 (1.11) | 12.4 (3.41) | 13.4 (3.17) | 14.4 (2.95) | 46.1 (0.92) |
| 32 768 | 202 | 193 (1.05) | 67.2 (3.01) | 75.2 (2.69) | 75.3 (2.68) | 232 (0.87) |
| 131 072 | 1035 | 955 (1.08) | 337 (3.07) | 392 (2.64) | 368 (2.82) | 1228 (0.84) |
| 524 288 | 5475 | 5081 (1.08) | 2002 (2.73) | 2282 (2.40) | 2390 (2.29) | 8954 (0.61) |
| 1 048 576 | 11 994 | 11 375 (1.05) | 4835 (2.48) | 5034 (2.38) | 4959 (2.42) | 27 302 (0.44) |
| 4 194 304 | 72 435 | 56 954 (1.27) | 28 798 (2.52) | 25 716 (2.82) | 23 046 (3.14) | 164 169 (0.44) |

The time of one real forward transform of $N$ doubles in microseconds, the median of three runs, and in brackets the
speed against pocketfft as the engine calls it (above 1: faster). PFFFT has no plan for $N = 16$ (below). Every length
from $2^4$ to $2^{22}$ is in `summary.txt` with the smallest and largest run. The three runs of a cell differed by at
most 6 % of its median in 91 of the 113 cells and by more than 10 % in 11, the most (33 and 35 %) for MKL and FFTW at
$N = 4096$.

![Figure 8](figures/performance_fft_engines.png)

Figure 8. The time of one real transform over $N \log_2 N$ against its length for each library, the median of three runs
on the Linux computer (`scripts_archive/fft_zlib_bench/fig_fft_zlib.py`). A flat line would be a cost exactly
proportional to $N \log_2 N$; every library's line rises above about $2^{17}$ points.

FFTW, PFFFT and MKL took 2.2 to 4.5 times less time than pocketfft at every length from 16 to 4 194 304 points, and no
one of them is fastest everywhere: FFTW at 16 points, PFFFT from 32 to 1024, FFTW from 2048 to 1 048 576, PFFFT at 2 097
152 and MKL at 4 194 304. KissFFT was slower than pocketfft from 64 points on. The reordering into (re, im) pairs is 2
to 10 % of pocketfft's time (21 % at the largest length, where pocketfft's runs also differed by 21 %), so the
difference lies in pocketfft's transform itself. The engine calls it with `double` as its type (`fft.cpp`), and
pocketfft's passes then work on one value at a time: its vector types serve only its multi-dimensional interface, which
transforms several arrays side by side in vector registers when it has several to do (`pocketfft_hdronly.h`,
`general_r2c` and the `VLEN` sizes from line 159). FFTW, PFFFT and MKL vectorise within a single transform. pocketfft
also allocates a work array of $N$ values inside every call (`pocketfft_hdronly.h`, line 2435); what that costs was not
separated here.

### The FFT takes at most a few per cent of a core per channel

A view that transforms segments of $N$ values every $h$ frames at the sample rate $f_s$ runs $f_s / h$ transforms a
second for each channel, so the transforms take the share of a core

$$\eta = \frac{t(N)\, f_s}{h}, \qquad h = \mathrm{round}\big(N (1 - o)\big),$$

with $t(N)$ the time of one transform and $o$ the overlap (the engine's and the page's rule for the hop,
`welch_hop_from_overlap`). The spectrum runs in the engine, on every channel one after the other (`spectrum.cpp`,
`process_segment`), with $N$ from 1024 to 524 288 and overlaps up to 96.875 %; the spectrogram runs in the gateway on
one channel (`main_page.cpp`, `spectrogram_feed`), with $N$ from 16 to 1 048 576 and overlaps up to 87.5 % (the choices
of `frontend/web/index.html`). At the spectrum's default of 8192 points and 50 % overlap at 48 kHz,
$t = 42.38\ \mu\mathrm{s}$ and $h = \mathrm{round}(8192 \times 0.5) = 4096$:

$$\eta = \frac{42.38 \times 10^{-6}\ \mathrm{s} \times 48\,000\ \mathrm{s^{-1}}}{4096} = 4.97 \times 10^{-4} = 0.050\ \%.$$

At the longest spectrum with the most overlap, 524 288 points at 96.875 % and 192 kHz, $t = 5.475\ \mathrm{ms}$ and
$h = \mathrm{round}(524\,288 \times 0.03125) = 16\,384$:

$$\eta = \frac{5.475 \times 10^{-3}\ \mathrm{s} \times 192\,000\ \mathrm{s^{-1}}}{16\,384} = 0.0642 = 6.4\ \%.$$

| View | Setting | $N$ | Overlap | $f_s$ (kHz) | Transforms per second | pocketfft (%) | FFTW 3.3.10 (%) | PFFFT (%) | MKL 2025.0 (%) |
|---|---|---|---|---|---|---|---|---|---|
| Spectrum | default | 8192 | 50 % | 48 | 11.7 | 0.050 | 0.015 | 0.016 | 0.017 |
| Spectrum | default | 8192 | 50 % | 192 | 46.9 | 0.199 | 0.058 | 0.063 | 0.067 |
| Spectrum | shortest, most overlap | 1024 | 96.875 % | 192 | 6000 | 2.06 | 0.59 | 0.52 | 0.64 |
| Spectrum | longest, most overlap | 524 288 | 96.875 % | 192 | 11.7 | 6.42 | 2.35 | 2.67 | 2.80 |
| Spectrogram | default | 2048 | 75 % | 48 | 93.8 | 0.073 | 0.020 | 0.023 | 0.023 |
| Spectrogram | default | 2048 | 75 % | 192 | 375 | 0.291 | 0.079 | 0.091 | 0.093 |
| Spectrogram | shortest, most overlap | 16 | 87.5 % | 192 | 96 000 | 0.71 | 0.20 | no plan | 0.29 |
| Spectrogram | longest, most overlap | 1 048 576 | 87.5 % | 192 | 1.46 | 1.76 | 0.71 | 0.74 | 0.73 |

The share of one core that the transforms take for each channel of the spectrum and for the spectrogram's channel, from
the median times above (`summary.txt`).

At the defaults the transforms are a small part of what the program costs. The spectrum's take 0.050 % of a core for
each channel at 48 kHz, and the whole engine took 4.3 % of a core on this computer at the main page's defaults (The
frame-rate benchmark again on the Linux computer, 30 passes a second, persistence off), so with one or two inputs the
transforms are 1.2 to 2.3 % of the engine's time. The spectrogram's take 0.073 % of a core, about 5 % of the gateway's
1.6 %. The FFT's share grows only with the settings: the longest spectrum with the most overlap at 192 kHz takes 6.4 %
of a core for each channel, 13 % for two channels and 51 % for eight, the channels one after the other on one thread.
With FFTW, PFFFT or MKL these would be 2.3 to 2.8 %, 4.7 to 5.6 % and 19 to 22 %.

The transforms are also most of what a spectrum segment costs. `welchbench.cpp` times one segment of the engine's own
spectrum (`welch_feed`: the copy into the segment, the mean removed, the window, the transform and the average of each
channel) against its transforms alone, for two channels with the main page's window (HFT144D) and averaging (the latest
segment only), three runs (`welch_run_*.txt`):

| $N$ | Overlap | Vector average | One segment of two channels ($\mu$s) | Its two transforms ($\mu$s) | Transforms' share |
|---|---|---|---|---|---|
| 1024 | 96.875 % | off | 10.6 | 6.83 | 64 % |
| 8192 | 50 % | off | 123 | 83.8 | 68 % |
| 8192 | 50 % | on | 175 | 83.9 | 48 % |
| 65 536 | 75 % | off | 1200 | 889 | 74 % |
| 524 288 | 96.875 % | off | 13 812 | 11 322 | 82 % |
| 524 288 | 96.875 % | on | 16 923 | 11 365 | 67 % |

The time of one spectrum segment of two channels and of its two transforms, the median of three runs, with and without
the vector average (Trigger with scope).

Without the vector average the transforms are 64 to 82 % of a segment's time, the more the longer the segment. The
vector average rotates every bin by a cosine and a sine (`process_segment`), which adds 52 $\mu$s to a segment of 8192
points and 3.1 ms to one of 524 288; the transforms are then 48 to 67 %. At the longest setting the whole segment of two
channels takes 13.8 ms, so at 192 kHz, with $f_s / h = 192\,000 / 16\,384 = 11.72$ segments a second, the spectrum takes
$13.81\ \mathrm{ms} \times 11.72\ \mathrm{s^{-1}} = 162\ \mathrm{ms/s}$, 16.2 % of a core. With FFTW, 2.73 times faster
at that length, the segment would take $13.81 - 11.32 + 11.32 / 2.73 = 6.64$ ms, about half; at 8192 points, with FFTW
3.41 times faster, $123.4 - 83.8 + 83.8 / 3.41 = 64.2\ \mu$s instead of 123.4 $\mu$s. These two are computed from the
measured times, not measured with FFTW in the spectrum.

### The zero-run coding stays the cheapest step, and deflate belongs after it

| Library | Level | Raw picture: size (kB) | Code (ms) | Decode (ms) | After the zero-run coding: size (kB) | Code, both (ms) | Decode, both (ms) |
|---|---|---|---|---|---|---|---|
| The gateway's zero-run coding alone | - | 45.9 | 0.118 | 0.018 | - | - | - |
| zlib 1.3 (Ubuntu) | 1 | 22.4 | 1.327 | 0.384 | 18.9 | 0.643 | 0.215 |
| zlib 1.3 (Ubuntu) | 4 | 18.9 | 2.524 | 0.829 | 17.6 | 0.893 | 0.208 |
| zlib 1.3 (Ubuntu) | 6 | 17.9 | 3.364 | 0.809 | 16.7 | 1.727 | 0.200 |
| zlib 1.3 (Ubuntu) | 9 | 17.5 | 9.404 | 0.793 | 16.5 | 4.775 | 0.196 |
| zlib-ng 2.2.4 | 1 | 27.5 | 0.331 | 0.145 | 22.6 | 0.325 | 0.121 |
| zlib-ng 2.2.4 | 4 | 19.3 | 1.264 | 0.131 | 17.9 | 0.751 | 0.110 |
| zlib-ng 2.2.4 | 6 | 18.6 | 1.685 | 0.126 | 17.4 | 1.092 | 0.106 |
| zlib-ng 2.2.4 | 9 | 17.4 | 4.524 | 0.127 | 16.4 | 2.308 | 0.108 |
| libdeflate 1.22 | 1 | 19.9 | 1.183 | 0.164 | 18.8 | 0.389 | 0.097 |
| libdeflate 1.22 | 4 | 18.5 | 1.280 | 0.149 | 17.4 | 0.579 | 0.091 |
| libdeflate 1.22 | 6 | 17.5 | 1.737 | 0.149 | 16.6 | 0.785 | 0.093 |
| libdeflate 1.22 | 9 | 17.3 | 3.261 | 0.146 | 16.5 | 2.298 | 0.091 |
| libdeflate 1.22 | 12 | 15.6 | 50.634 | 0.157 | 15.3 | 9.608 | 0.104 |
| brotli 1.2.0 | 1 | 21.4 | 0.364 | 0.701 | 21.4 | 0.338 | 0.228 |
| brotli 1.2.0 | 4 | 18.6 | 1.476 | 0.788 | 18.5 | 1.031 | 0.223 |
| brotli 1.2.0 | 6 | 16.3 | 2.313 | 0.778 | 16.4 | 1.758 | 0.236 |
| zstd 1.5.7 | 1 | 21.5 | 0.287 | 0.114 | 20.7 | 0.274 | 0.082 |
| zstd 1.5.7 | 3 | 19.5 | 0.337 | 0.144 | 19.2 | 0.327 | 0.081 |
| LZ4 1.9.4 | default | 28.0 | 0.191 | 0.064 | 25.6 | 0.221 | 0.052 |

The codings of the default persistence picture (32 traces, a 2 ms span; 8.7 % of the bytes lit), the means over its
twelve pictures and the median of three runs. After the zero-run coding, the time to code is the zero-run coding's and
the library's together, and the time to decode is the library's and the zero-run decoding's together, which is what the
gateway and a page would pay. Every case, level and run is in `comp_summary.txt`.

| Coding | 32 traces, 2 ms | 32 traces per sample, colour map | 32 traces, 1 ms | Infinite, 2 ms |
|---|---|---|---|---|
| The gateway's zero-run coding alone | 45.9 kB in 0.118 ms | 41.4 kB in 0.105 ms | 19.9 kB in 0.074 ms | 54.8 kB in 0.097 ms |
| Zero-run, then zlib 1.3, level 1 | 18.9 kB in 0.643 ms | 20.6 kB in 0.632 ms | 7.5 kB in 0.305 ms | 38.1 kB in 1.068 ms |
| Zero-run, then zlib-ng 2.2.4, level 1 | 22.6 kB in 0.325 ms | 23.5 kB in 0.306 ms | 8.8 kB in 0.158 ms | 48.6 kB in 0.475 ms |
| Zero-run, then libdeflate 1.22, level 1 | 18.8 kB in 0.389 ms | 20.5 kB in 0.372 ms | 7.7 kB in 0.188 ms | 41.2 kB in 0.560 ms |
| Zero-run, then libdeflate 1.22, level 6 | 16.6 kB in 0.785 ms | 18.7 kB in 0.724 ms | 6.5 kB in 0.319 ms | 37.7 kB in 0.965 ms |
| Zero-run, then brotli 1.2.0, quality 1 | 21.4 kB in 0.338 ms | 22.8 kB in 0.299 ms | 8.2 kB in 0.179 ms | 47.6 kB in 0.310 ms |

The zero-run coding alone and five libraries after it on the four cases of "What compressing the pictures saves and
costs": the mean coded size and the time to code a picture, both steps together, the median of three runs.

![Figure 9](figures/performance_picture_coding.png)

Figure 9. The mean coded size of a default persistence picture against the time to code it: each library after the
zero-run coding, the time including the zero-run coding's (solid lines and filled markers; zstd and LZ4 dashed, since a
browser has no decoder for them), and zlib on the raw picture as "What compressing the pictures saves and costs"
compared it (open markers). The zero-run coding alone lies above the plot at 45.9 kB and 0.118 ms (arrow). The labels
give the first and last level of each line. The median of three runs on the Linux computer
(`scripts_archive/fft_zlib_bench/fig_fft_zlib.py`).

The gateway's zero-run coding is the cheapest of the codings measured: 0.118 ms to code a default picture and 0.018 ms
to decode it, against 0.19 to 51 ms for the libraries on the same pictures, and it is the only one that lets the page
skip the zeros when it colours a picture. Its pictures are the largest, 45.9 kB on the default case.

Every deflate library coded the pictures smaller after the zero-run coding than on the raw picture, and in less time,
the zero-run coding's included (at zlib-ng's level 1 in the same time), because the library then reads about 46 kB
instead of 512 kB. brotli gave about the same sizes in less time; zstd and LZ4 changed little, and LZ4 took longer. zlib
at level 1 after the zero-run coding, the combination that "What compressing the pictures saves and costs" measured
through Python's zlib on the Windows laptop, gives 18.9 kB in 0.643 ms here, against 22.4 kB in 1.33 ms on the raw
picture.

libdeflate is the faster deflate at the same size. After the zero-run coding its level 1 gives 18.8 kB in 0.389 ms,
against zlib's 18.9 kB in 0.643 ms, and its level 6 gives 16.6 kB in 0.785 ms, against zlib's 16.7 kB in 1.727 ms; it
decodes in 0.14 to 0.54 of zlib's time. zlib-ng 2.2.4 is the fastest deflate at level 1, 0.325 ms, but its level 1
searches less and leaves the pictures 20 % larger than zlib's (22.6 kB), and with infinite persistence it shrinks the
zero-run coding only from 54.8 to 48.6 kB; at levels 4 to 9 it lies between zlib and libdeflate. The two other builds
give no reason to prefer them. Anaconda's zlib 1.3.2 codes the same bytes as Ubuntu's zlib 1.3 in 1 to 19 % more time.
Anaconda's zlib-ng 2.0.7 inflates its own level 4 to 9 codings of the raw pictures in 1.7 to 1.8 ms, 2.0 to 2.4 times
zlib's time and 8 to 22 times zlib-ng 2.2.4's, which no longer does so.

Of the formats a browser inflates by itself, brotli at quality 1 after the zero-run coding gives 21.4 kB in 0.338 ms,
between zlib-ng's level 1 and libdeflate's level 1 in size and close to both in time; its qualities 4 and 6 take more
time than libdeflate's levels for about the same size. The Compression Standard defines four formats for
`DecompressionStream`: `brotli`, `deflate`, `deflate-raw` and `gzip` [WHATWG, Compression Standard, Living Standard,
section 3, last updated 19 October 2026, https://compression.spec.whatwg.org/]. zstd and LZ4, which were faster still,
are not among them, so a page would need a decoder of its own for them, and they are in the tables only for comparison.
Whether every browser the pages run in already inflates `brotli` was not checked.

What deflate would buy is a smaller picture on the link. At 10 pictures a second, the zero-run coding alone takes 0.12 %
of a core and sends 459 kB/s on the default case; libdeflate's level 1 after it takes 0.39 % and sends 188 kB/s. Over
the four cases libdeflate's level 1 shrinks the zero-run coding 1.3 to 2.6 times, for 0.11 to 0.46 ms more per picture.
In one of the three runs its level 4 on the raw pictures took 2.2 times as long as in the other two, in all four cases;
these four are the only cells whose runs differ by more than 5 % of their median (216 of 220 within it), and the median
is not moved by one slow run. The page would inflate each picture before its zero-run decoding, with
`DecompressionStream`, which works asynchronously; the time a browser takes for that was not measured, and in compiled
code zlib and libdeflate took 0.04 to 0.30 ms per picture for both decoding steps.

### The choices left to the user

1. The FFT library. At the defaults the transforms take about 0.1 % of a core, so pocketfft does not limit the program
   there; a faster library would matter for long spectra with much overlap at high sample rates on many channels, up
   to 51 % of a core for the transforms with eight channels at the longest setting. The transforms are 64 to 82 % of a
   spectrum segment's time (48 to 67 % with the vector average), so such a library would make a segment about twice as
   fast. The candidates, each 2.2 to 4.5 times faster than pocketfft as measured, differ in licence and reach:
   - PFFFT: a licence in the BSD style (FFTPACK's notice from UCAR with its authors' notices, `LICENSE.txt`), a small
     C library with SSE, AVX and NEON chosen at run time. It transforms only lengths $2^a 3^b 5^c$ with $a \ge 5$ (its
     header), which covers the spectrum's and the spectrogram's lengths from 32 on; pocketfft would stay for 16 and
     for the other callers' lengths.
   - FFTW: the GNU General Public License, version 2 or later (its `COPYRIGHT`), which would extend to the engine as
     distributed.
   - MKL: the Intel Simplified Software License (October 2022, as Anaconda's package records it), x86 processors only,
     with run-time libraries of about 70 MB (41 MB for `libmkl_core`, 23 MB for its AVX2 kernels and 6 MB for
     `libmkl_rt`).
   - pocketfft as it is, which handles every length, under the 3-clause BSD licence that already accompanies the
     engine.
2. The persistence pictures' coding. The zero-run coding alone is the cheapest and needs no library. libdeflate's level
   1 after it would make the pictures 1.3 to 2.6 times smaller for 0.11 to 0.46 ms more per picture, 0.1 to 0.5 % of a
   core at 10 pictures a second. libdeflate is a C library under the MIT licence (as Anaconda's package records it); it
   would have to be in both builds, since the Windows build has no zlib ("What compressing the pictures saves and
   costs"), and the page would inflate with `DecompressionStream("deflate")` before its zero-run decoding. zlib-ng
   2.2.4 (zlib licence) is the faster choice at level 1 for larger pictures; zlib is slower than both at every level.
3. The snapshots' deflate. HDF5's deflate filter calls zlib's interface (`H5Pset_deflate` at level 4 in
   `gateway/src/files_data.cpp`; the recorder writes its files without compression). zlib-ng built with its
   zlib-compatible interface could stand in for zlib there; libdeflate, which codes whole buffers through its own
   interface only (`libdeflate.h`), could not. Neither was measured on snapshot data, and a snapshot is written once,
   not continuously.

The user decided: FFTW in the engine and the gateway, its GPL being no problem for the releases, with measured plans
kept in a wisdom file and its SSE2 and AVX2 code; zlib-ng 2.2.4 at level 1 after the zero-run coding, slightly larger
pictures than libdeflate's being fine; the snapshots left as they are for now. Both are built (framework_plan.md,
Section 73): the engine's spectrum segment takes 1.8 to 2.0 times less time, and a default persistence picture is
sent in about half the bytes.

## Suggested optimizations, each claim checked against the code

The user passed on a static review of the program's processing (no benchmark behind it) with suggestions for making it
faster or its timing steadier, and asked for each to be triaged: the small ones fixed at once where they make sense,
each reported as taken, not making sense, or not helping by a benchmark on the Linux computer (never on the Windows
one); the larger ones, which would need a redesign, marked here with a read of them. Each claim is checked against the
code first, since a suggestion built on a wrong premise is not worth measuring. The claims below are the review's,
in its order, numbered here; "Verdict" is whether the claim holds in the code, "Outcome" what was done.

| ID | Review | The claim | Verdict | Outcome |
|---|---|---|---|---|
| C1 | 3.1 | The engine's spectrum transforms every segment as soon as it is complete, while the results are published at most 30 times a second, so at high rates and overlaps most transforms are never seen in the latest-frame mode (`welch_feed`, `live.cpp`) | holds; the review's 36 % and 84 % are 50 % and 85.7 % by the code's rule | taken on the user's word (3bbf1945, plan Section 104): 5 s of eight channels at 192 kHz, 1024 points and 96.875 % fed in 748.5 ms before and 18.7 ms after |
| C2 | 3.1 | At 192 kHz, 1024 points and 96.875 % overlap that is 6000 transforms a second a channel for 30 published, 99.5 % of them unseen | holds exactly | taken with C1 (3bbf1945), 6000 segments transformed a second to 25 |
| C3 | 3.3 | A finite linear average that completes less than the publication interval after the last publication stays unpublished, since the completed average no longer advances `acc_end_index` (`live.cpp`, `spectrum.cpp`) | holds | taken (a349cfcd) |
| C4 | 4.1 | Each segment's overlap is moved with `memmove` in the engine's spectrum and the gateway's spectrogram, $f_s\,o/(1 - o)$ samples a second a channel, 190 MB/s for eight channels at 192 kHz and 96.875 %; a circular buffer would avoid it | holds | not worth a redesign; the clip test and the preview's history found beside it taken on the user's word (f5910970, 8f085bf3, plan Section 104) |
| C5 | 4.2 | A change of the averaging, its count, the cross pair, its polarity or the overload rejection rebuilds the whole spectrum: the window (seven cosines a sample for HFT144D, 3.67 million at 524 288 points), the FFT plan and the buffers | holds, and for every spectrum setting | not helping, 42 ms once per change at the largest size |
| C6 | 4.3 | Every configuration allocates the cross-spectrum and vector-average buffers and an FFT work buffer, whether used or not: 32 MiB for the vector average at 524 288 points and eight channels, about 12 MiB for the cross spectrum, 4 MiB of work the FFTW forward path does not need | holds | not helping, 22 ms once per restart at the largest size |
| C7 | 5.1 | The gateway's readout, up to five a second, converts the whole spectrum from dB back to power and repeats every spectral measurement although the spectrum has not changed (a 524 288-point spectrum at 48 kHz and 50 % comes every 5.46 s, a held one never); caching them by the spectrum's result number and the measurement settings saves that | holds, the J-test included | taken on the user's word (c13906a7, plan Section 104), 115 ms a second to 4.2 ms at 524 288 points |
| C8 | 5.2 | The A-weighting gain is evaluated for every bin of every channel at every measurement; it depends only on the rate and the length | holds | taken with C7 (c13906a7): the gains are computed once per spectrum; since plan Section 137 once per bin spacing, shared by the rows |
| C9 | 5.3 | `meas_peak_frequency` falls back, without a frequency hint, to an FFT of $4 \times 2^{\lceil \log_2 n \rceil}$ points even on a silent trace: 8 388 608 points and 224 MiB of temporary arrays for 10 s at 192 kHz; a constant trace could be recognised first | holds | taken (48b8caf1), 278 ms to 2.6 ms |
| C10 | 5.3 | Its peak search could use squared magnitudes and the three bins around the peak for the logarithmic interpolation, which gives the same result without a magnitude array | holds | taken (241a3482), 308 ms to 267 ms |
| C11 | 6.1-6.2 | The harmonic fit updates the whole lower triangle of its Gram matrix for every sample, 231 elements for ten harmonics; by the product-to-sum identities the matrix follows from $4K + 1$ weighted trigonometric sums, 41 for ten harmonics | holds | larger, not now; read below; built in plan Section 137 at the user's request |
| C12 | 6.3 | For a constant frequency and a Hann or rectangular window the Gram matrix has a closed form (geometric sums) | holds | larger, not now; read below |
| C13 | 7 | A filtered periodic waveform's preparation evaluates the filter at every harmonic below $0.45 f_s$, while playback uses at most 2047: at 1 Hz and 192 kHz, 86 400 harmonics times up to 4095 taps, about 354 million tap evaluations, 97.6 % of them unused | holds, and the count's conversion could overflow | taken (ffda6853), 1.09 s to 26 ms |
| C14 | 7 | The render loop evaluates the raised-cosine weights of the harmonics near half the rate for every output sample, although at a fixed frequency they are the same every sample | holds | taken (75ecc619), 26 % less |
| C15 | 8.1 | The periodic FRA's impulse response and its noise transform the same mean reference and response again: five forward transforms a result could be three for one channel, six could be four for two | holds | not helping, 0.4 ms a result |
| C16 | 8.2 | The FFTW inverse transform allocates a temporary array and copies the spectrum at every call; a variant that may overwrite its input would avoid both | holds | not helping, 0.17 ms of a 5.1 ms inverse |
| C17 | 8.3 | The two-channel stepped sine demodulates reference and response separately and computes its segments twice; the window, the reference quadratures and the 2 x 2 normal matrix could be shared | holds | not helping, milliseconds against a dwell |
| C18 | 9.1 | The lock-in's statistics scan the whole history twice per snapshot, ten a second: up to 32 MiB a demodulator per snapshot, 2.5 GB/s for eight at the largest history; blockwise running statistics (Chan's update) would not | holds | taken on the user's word (5ac243fe, plan Section 103), 21.9 ms to 0.076 ms a snapshot |
| C19 | 9.2 | The synchronous mean rescans its whole buffer once per window to bound rounding, a burst of $O(L)$; a second, fresh sum swapped in at each wrap would spread it | holds | not helping |
| C20 | 9.3 | `lockin_piece` allocates a new `std::vector<float>` for every published batch | holds | not helping |
| C21 | 10 | The vector average evaluates a sine and a cosine per bin and channel for each triggered segment, although the rotation is the same for every channel; a recursive rotation with exact re-evaluation would do | holds | taken (d99e229a), 18 to 29 % less |
| C22 | 10 | The correlation computes the largest cross-spectrum magnitude also without the phase transform, which does not use it, and two `hypot` per bin with it | holds | taken (2896eb64), 22 to 39 % less |
| C23 | 10 | `sweep_power_spectrum` builds its 7-term Blackman-Harris window and its normalization at every call | holds | taken (96f90e14), 6.7 times faster |
| C24 | 10 | The gateway's FIR response previews evaluate a sine and a cosine per frequency and tap; the engine's recurrence with exact re-evaluation every 32 taps would be cheaper; the uniform grid spans 8192 points including half the rate, spacing $f_s/16382$ | holds, and corrects this note's grid | larger, read below; built in plan Section 137 at the user's request, the time response by FFT convolution and the responses by rotations |
| C25 | 11 | The channels' transforms run one after another on the engine's command thread, so a long transform delays commands; independent channels could be transformed in parallel, and the analysis moved to a worker of its own | holds | larger, read below; the user chose a least hop of $N/32$, built (plan Section 132) |
| C26 | 12 | On the zoom spectrum (plan Section 99): transform only when a new decimated sample arrives; a complex-to-complex FFT that keeps the complex DC bin; the half-band's zero taps lie at even, not odd, distances from the centre (a wording error in 99.4); no sliding DFT at first | holds: the half-band's wording, and a transform the zoom repeats | wording corrected (da960084); the repeat left to the user (plan Section 99.13) |
| C27 | 13 | Leave alone: single-precision transforms, the GPU, hand-written FFTs, global fast-math flags, FFT convolution in place of the streaming FIRs | agreed | left alone |

### How each claim was checked and measured

Each claim was read against the code of main at ebed497a, the functions it names and their callers, and its arithmetic
was done again from the code's own rules. Where a claim holds and has a small, local fix, the fix was made at once, one
commit per claim, each with a check of its own. The fixed tree, an export of ebed497a with the changed files copied over
it, was built on the Linux computer with the release options (FFTW, zlib-ng, HDF5 static) and passed all thirteen of the
engine's diagnostic programs and the gateway's main, generator, sweep and calibration checks, with no compiler warning.
The time each fix saves was measured there by two benchmark programs, `opt_bench_engine.cpp` and `opt_bench_gateway.cpp`
(`scripts_archive/opt_triage`), each built twice, once against the libraries of main and once against the same libraries
with the fixes, and run alternately twice, before, after, before, after, with no engine, gateway or build running. Every
case also prints a hash of what it computed, so that the two builds can be compared for identical output as well as for
time. The times are the means of the two rounds' medians; all are in the tables of the subsection "Measured before and
after" below. The larger claims, which would need a redesign, are marked with a read instead of a fix.

### Most latest-frame transforms at high rates and overlaps are never published (C1, C2)

The engine transforms every segment as soon as it is complete, whatever the average: `welch_feed` (`spectrum.cpp`) calls
`process_segment` for each segment, and `live.cpp` publishes the spectrum only when the newest segment ends at least $P$
frames after the end last published, with $P$ = `min_publish_frames`, the gateway's 1/30 s (`kSpectrumPublishS`),
$\mathrm{round}(f_s/30)$ frames, so that the page gets at most 30 spectra a second. In the latest-frame mode
(`AVG_NONE`) each segment replaces the one before. With $N$ points, the overlap $o$ and the hop
$h = \mathrm{round}\big(N(1-o)\big)$, a spectrum is therefore published every $\lceil P/h \rceil$ segments, and the
share of transforms never published is

$$u = 1 - \frac{1}{\lceil P/h \rceil} \quad \text{for } h < P, \qquad u = 0 \quad \text{for } h \ge P.$$

| $f_s$ | $N$ | $o$ | $h$ | $P$ | $\lceil P/h \rceil$ | $u$ | the review |
|---|---|---|---|---|---|---|---|
| 48 kHz | 8192 | 50 % | 4096 | 1600 | 1 | 0 | |
| 192 kHz | 8192 | 50 % | 4096 | 6400 | 2 | 50 % | 36 % |
| 192 kHz | 8192 | 87.5 % | 1024 | 6400 | 7 | 85.7 % | 84 % |
| 192 kHz | 8192 | 96.875 % | 256 | 6400 | 25 | 96 % | |
| 192 kHz | 1024 | 96.875 % | 32 | 6400 | 200 | 99.5 % | 99.5 % |
| 192 kHz | 524 288 | 96.875 % | 16 384 | 6400 | 1 | 0 | |

Both claims hold. The review's 36 % and 84 % are the continuous share $1 - h/P$, $1 - 4096/6400$ and $1 - 1024/6400$,
where the code publishes whole segments, which gives 50 % and 85.7 %; C2's 99.5 % is exact, since $6400/32 = 200$ is
whole. There is one more case of the same waste: after a stall of the engine's command thread, `live_poll` feeds
everything the input ring gathered meanwhile, up to its 10 s, and transforms all of it in one burst, although only the
newest segment can be shown.

The cost is that of the transforms themselves. At 1024 points a forward transform took 1.3 µs on the Linux computer, so
the 6000 transforms a second of C2 take $6000\ \mathrm{s^{-1}} \times 1.3\ \mu\mathrm{s} = 7.8\ \mathrm{ms/s}$, 0.8 % of
a core per channel before the window and the powers, 6 % for eight channels, and 99.5 % of that is never shown. At the
default settings nothing is lost.

**Read.** This is a change of the feed, not a local fix. Its cheapest form leaves everything as it is except the
transform: after each publication `live.cpp` would tell the Welch the earliest end it can publish next, the last one
plus $P$; in the latest-frame mode, with no trigger and $P > 0$, `welch_feed` would still check every segment for
clipping, so that the count of rejected segments stays the same, keep the hop grid and the indices, and leave out only
the transform of a segment that ends before that end. The segment that reaches it is transformed as now, so the
published spectra and their cross rows stay bit for bit the same, and the transforms fall by the factor
$\lceil P/h \rceil$. The one difference the page could show is Hold, which would keep the spectrum last published
instead of one up to a thirtieth of a second newer. The review's form, a transform at publication time of the newest
segment read back from the input ring, as the triggered path does it, saves the same but has to reproduce the hop grid,
the breaks, the rejected count, the indices, Hold, $P = 0$, the cross row and the input filter's output, which the ring
does not hold. Either matters only for short segments at high overlaps and rates, settings whose extra spectra the page
cannot show anyway. My read: the first form, if such settings are in use; otherwise leave it. **Built** on the
user's word (plan Section 104, commit 3bbf1945), in the first form with one addition: without overload rejection only
the last segment of each feed that can be published is transformed, since the publication is decided after the feed.
Feeding 5 s of eight channels at 192 kHz and 96.875 % took 748.5 ms before and 18.7 ms after at 1024 points, and 1054
ms and 59 ms at 8192 points, with the same published spectra; Hold now keeps the spectrum last published.

### A completed linear average was not published when it completed within the publication interval (C3)

A linear average of $M$ segments stops adding segments once it is complete: `welch_feed` skips `process_segment` while
`welch_complete` holds, so `acc_end_index` no longer moves. `live.cpp` published only when `acc_end_index` lay at least
$P$ frames past the end last published, so an average whose last segment ended less than $P$ frames after the last
publication stayed on the page at its last-but-one state for good, without its Complete flag. That happens whenever
$h < P$ and the average's last segment is not the $\lceil P/h \rceil$-th since the last publication. At 192 kHz, 8192
points and 50 % overlap, for example, $h = 4096 < P = 6400$: the first segment is published, then every second one, so
any even count of segments ended one short of its last. The claim holds. The fix publishes a completed average at once:
the publication test in `live.cpp` also passes when `welch_complete` holds. `core_checks` gains
`check_complete_average_published`: at 48 kHz, 4096 points, a hop of 2048 frames, an average of two and $P = 3200$
frames, the first segment is published, the second ends 2048 frames later and is now published with its Complete flag,
and later data publish nothing more. Taken, commit a349cfcd.

### Moving each segment's overlap costs a few per cent of the transforms that come with it (C4)

After every segment `welch_feed` moves the last $N - h$ samples of each channel to the start of the segment with
`memmove`, so for $C$ channels of 4-byte samples it moves

$$B = 4 f_s C\,\frac{N - h}{h} \approx 4 f_s C\,\frac{o}{1 - o}$$

bytes a second, $4 \times 192\,000 \times 8 \times 31 = 190$ MB/s for eight channels at 192 kHz and 96.875 %, as the
review says. The same setting at 8192 points transforms $8 \times 192\,000 / 256 = 6000$ segments a second at 20 µs
each, $6000\ \mathrm{s^{-1}} \times 20\ \mu\mathrm{s} = 12\ \%$ of a core, while moving 190 MB/s within the processor's
caches (31 KiB a channel per segment) takes about 1 %; the gateway's spectrogram moves at most 10.8 MB/s. The claim
holds, but the move is a few per cent of the work it comes with, and a circular segment buffer would change every reader
of the segment. Two things found beside it cost more. With overload rejection on, the clip scan in `welch_feed` reads
the whole segment again for every segment, each sample $N/h$ times (32 at 96.875 %); the index of the newest clipped
sample, kept while the segment fills, would make it one comparison per sample. And the Generator page's preview moves
its 2.2 s scope history with `memmove` at every pump pass, under the gateway's lock: 25 MB/s at 48 kHz in stereo, up to
400 MB/s at 192 kHz and eight channels. **Read:** leave the segment buffer; the clip scan's one-comparison form and a
circular history for the Generator preview are the parts worth doing, both small, if the user wants them. **Built**
on the user's word (plan Section 104). The clip test compares the newest clipped sample's index with the segment's
first frame (f5910970): 5 s of a linear average with rejection, 8192 points and eight channels at 192 kHz, took 1289 ms
before and 1116 ms after, with the same segments rejected. The preview's history has a slack of a quarter of its length
instead of a ring (8f085bf3), since its readers need the newest frames in one piece: 10 s of eight channels at 192 kHz
took 247 ms before and 16 ms after at the gateway's 30 passes a second. The segment buffer is left as it was.

### Every spectrum setting rebuilds the whole spectrum, but once per change (C5)

The page sends its spectrum settings to the gateway in one message (`spectrum_message`, `main_page.cpp`). A change of
any of them, the length, the window, the overlap, the averaging, its count or time, the cross form, the pair, the
polarity, the trigger, the overload rejection or the vector average, sends `CMD_SPECTRUM_SET` (`spectrum_set`) and, with
a cross form, `CMD_SPECTRUM_CROSS` after it. The engine's `live_set_spectrum` then frees the Welch and builds it again:
the window (one cosine per term and sample, $7 \times 524\,288 = 3.67$ million for HFT144D at the largest length), the
FFT plan (from the wisdom file) and its ten buffers. The claim holds and is broader than stated: the pair and the
polarity, which `welch_set_cross` alone would serve with a restart of the average, rebuild everything too. The rebuild
took 41.7 ms at 524 288 points and eight channels with HFT144D, and 0.65 ms at 8192 points and two channels. Not
helping: the rebuild happens once per change of a setting, and the average it restarts needs its first segment before
anything shows, 524 288 frames, 10.9 s at 48 kHz and 2.7 s at 192 kHz, beside which 42 ms is under 2 %; the engine's
input ring holds 10 s, so the thread's pause loses nothing. Keeping the plan, the window and the buffers when the
length, the window and the channels stay would save it if it ever matters.

### Buffers the configuration does not use are allocated and zeroed anyway, once per restart (C6)

`welch_init` allocates the two cross-spectrum copies, the cross average, the vector average and the FFT's work buffer
whatever the configuration: at 524 288 points and eight channels $4 + 4 + 4 + 32 + 4 = 48$ MiB. `welch_clear` zeroes the
cross and vector averages, 36 MiB of the 52 MiB it zeroes, at every restart, which also makes them resident when they
are not used. `live_init` allocates the triggered spectrum's frame buffer, $N_\mathrm{max} \times C \times 4$ bytes, 16
MiB for eight channels, once, used only by the triggered spectrum; it stays untouched, so it takes no memory until then.
The claim holds. The zeroing, the first touch of the pages included, took 22.4 ms at 524 288 points and eight channels
and 5 µs at 8192 and two. Not helping, for the reason of C5: it happens once per restart, before a segment of several
seconds; the 36 MiB it makes resident at the largest size are small beside the computer's memory. If the rebuild of C5
is ever avoided, allocating the cross and vector buffers only when they are used fits into that change.

### The readout repeats its spectral measurements on an unchanged spectrum (C7, C8)

`main_readout` (`main_page.cpp`) is built at most five times a second while a page shows the readout or the Meters log
saves it, under the gateway's lock. Each time it converts the published spectrum from float dB back to power
(`spectrum_power_rows`, a `pow` per bin and row), runs `meas_spectrum` per row and `meas_crosstalk` over the rows, and
with the J-test on `meas_jtest` per row, whether or not the spectrum has changed since. A 524 288-point spectrum at 48
kHz and 50 % overlap changes every $262\,144 / 48\,000 = 5.46$ s, so 26 of 27 readouts repeat the same work, and a held
or completed spectrum never changes. Inside `meas_spectrum` the A-weighting's power gain is evaluated for every bin of
the band and again for the fundamental's lobe (C8). Both claims hold; the review's list leaves out the J-test, and the
waveform measurements, which change with every scope trace, are not part of it. On the Linux computer, at 524 288 points
and two channels, the conversion took 8.9 ms, the two rows' measurements 13.6 ms and the crosstalk 0.47 ms, together 23
ms a readout: five a second are 12 % of a core, each holding the gateway's lock for 23 ms, all of it repeated while the
spectrum stays the same. **Read:** worth doing. A cache of the rows' measurements, the crosstalk and the frequency
hints, kept with the gateway's count of spectra taken from the engine (the result's own number starts again with each
engine) and with the measurement settings (the band, the harmonics, the J-test's word length and margin), would leave
only the JSON. It touches `main_page.cpp` only and is ready to be built if the user wants it. **Built** on the user's
word (plan Section 104, commit c13906a7): the rows' measurements, with the J-test's and the crosstalk, are kept with
the gateway's count of spectra taken and the measurement settings, and the frequency hints are taken from them as
before. A readout of an unchanged spectrum with unchanged settings writes the kept measurements out; the measurements'
time at 524 288 points and 48 kHz falls from 115 ms to 4.2 ms a second (plan Eq. 424).

Found beside it, by reading the code and not tested: the readout's spectrum and scope results are taken from the engine
only in `send_engine_traces`, which runs only while a page is open (`gw_core.cpp`), while the Meters log also builds
readouts without a page (plan Section 56.4). Without a page the log would therefore record the measurements of the last
results taken, again and again, as if they were new. Plan Section 131 fixed it: the log reads the engine's newest
results into copies of its own whenever the pages' copies are not taken, with no page and under Hold plots.

### A silent trace was transformed to find no line, through an array of magnitudes (C9, C10)

`meas_peak_frequency` (`measure.cpp`) gives the waveform's frequency when the spectrum gives no fundamental, with the
spectrum off or on a row without a line. It transforms the trace zero-padded to $4 \times 2^{\lceil \log_2 n \rceil}$
points: for 10 s at 192 kHz, $n = 1\,920\,000$ and $2^{\lceil \log_2 n \rceil} = 2\,097\,152$, so 8 388 608 points, in
three arrays of 64 MiB and one of 32 MiB for the magnitudes, 224 MiB, up to five times a second per channel under the
gateway's lock. On digital silence every bin is zero and the result is NaN after all that work. Both claims hold. The
fixes: the minimum and the maximum are tracked in the mean's loop and a constant trace returns NaN at once (C9); the
peak is sought by its squared magnitude, and only the parabola's three bins take a `hypot`, so no array of magnitudes is
kept (C10). For traces of float samples, which are all the gateway holds, C9 changes no result: $n$ equal floats sum
exactly below $2^{29}$ frames, a float carrying 24 significant bits and a double 53, so the old mean equalled every
sample and the old transform was all zeros. C10 finds the same bin unless two bins' magnitudes agree to within a few
parts in $10^{16}$; the main check's frequency cases against numpy still pass, and three constant traces were added to
it. Measured on 10 s at 192 kHz: silence 278 ms before and 2.6 ms after; a 1 kHz tone in noise 308 ms before and 267 ms
after, with the same result to the last digit. About half of the remaining time is the transform itself, 124 to 143 ms
at 8 388 608 points; the rest is the Hann window's cosine per sample and the zeroing of three 64 MiB arrays. Taken,
commits 48b8caf1 (C9) and 241a3482 (C10).

### The harmonic fit's Gram matrix could be formed from 4K + 1 sums (C11, C12)

The harmonic fit (`harmonics.cpp`), which the meters run frame by frame and the stepped measurements per block, adds
every frame the weighted products of its basis, the constant and a cosine and a sine of each of $K$ harmonics, to the
lower triangle of its Gram matrix: $(2K + 1)(2K + 2)/2 = 231$ elements for $K = 10$. Each product of two basis functions
is, by the product-to-sum identities, half the sum or difference of a cosine or sine of $(m \pm n)\varphi$, so the whole
matrix follows from the weighted sums of $\cos j\varphi$ for $j = 0 \ldots 2K$ and $\sin j\varphi$ for
$j = 1 \ldots 2K$, $4K + 1 = 41$ sums, as the review says (C11). For a constant frequency and a rectangular or Hann
window those sums are geometric series with closed forms (C12). Both claims hold. The payoff is smaller than the ratio
$231/41$ suggests: each frame also takes three trigonometric calls (the window's cosine and the cosine and sine of
$\varphi$) and the recurrence for the basis, which the sums need up to $2K$ instead of $K$, and the right-hand sides of
every channel stay. The fit costs the meters about 1 to 3 % of a core at 192 kHz, so the gain is at most a per cent or
so, against a different order of summation that changes the results' last digits, and closed forms that lose precision
for frequencies near zero and near half the rate. **Read:** not now; if the meters' load ever matters, C11 first, with
the checks' tolerances reviewed.

### Filtered periodic waves prepared harmonics never played, and the conversion could overflow (C13)

A filtered wave is prepared (`gen_filter.cpp`, `prepare_wave`) as a table played by harmonics: each of its harmonics
times the filter's response there, $C_k H(k f)$. It evaluated the response at every harmonic below $0.45 f_s$,
$K = \lfloor 0.45 / f \rfloor$ with $f$ in cycles per frame, while `harmonic_value` plays at most `kMaxCycleHarmonics` =
2047 of them. At 1 Hz and 192 kHz that is $K = 0.45 \times 192\,000 = 86\,400$ harmonics, 97.6 % of them never played,
each response taking up to 4095 taps and 48 sections: about $86\,400 \times 4095 = 354$ million tap evaluations on the
command thread. The claim holds and the case is worse than stated: the count was converted to 32 bits unchecked, which
is undefined below $0.45 f_s / 2^{32}$, $2.0 \times 10^{-5}$ Hz at 192 kHz, a frequency the engine accepts, and long
before that the coefficient array asks for gigabytes, 34.6 GB at $10^{-5}$ Hz and 48 kHz. The fix caps $K$ at 2047
before the conversion, and the phase-played table's preparation (`prepare_phase_table`) caps its count the same way.
Nothing played changes, since `harmonic_value` reads only the first $\min(K, 2047)$ coefficients and each is computed on
its own; the frames rendered after the benchmark's 1 Hz preparation are identical before and after. `dsp_checks` gains
`check_gen_filter_wave_cap` (21 Hz keeps all 1028 harmonics; 1 Hz, $10^{-5}$ Hz and $10^{-6}$ Hz keep 2047). The
preparation took 1.09 s before and 25.8 ms after at 1 Hz, 192 kHz, three sections and 4095 taps. Taken, commit ffda6853.
The section on the FIR filters' arithmetic above already counted "up to 2047 harmonics" for a filtered wave; that is now
true.

### The fade of the harmonics near half the rate was computed every frame (C14)

`harmonic_value` (`generator.cpp`) fades the harmonics between $0.40 f_s$ and $0.45 f_s$ with a raised cosine,
$w = \tfrac12 + \tfrac12 \cos\big(\pi (k f - 0.40)/0.05\big)$, evaluated at every frame for every such harmonic, about
$0.05/f$ of them: $0.05 \times 192\,000 / 100 = 96$ cosines a frame for 100 Hz at 192 kHz, beside 864 steps of Horner's
rule. At a fixed frequency they are the same every frame. The claim holds. The fix keeps the weights of the step last
seen per thread (the render thread renders one source's frames in a row, so a source fills them at most once per block
and step) and runs the faded harmonics with their weights and the rest without the multiplication by one, which changes
no bit; at most $0.05 \times 2047 / 0.45 + 3 = 230$ harmonics are ever faded, and a larger count, which cannot occur,
would fall back to the old loop. Rendering 10 s of a filtered square took 7.54 s before and 5.58 s after at 100 Hz and
192 kHz, 0.81 s and 0.60 s at 1 kHz and 192 kHz, and 0.48 s and 0.36 s at 100 Hz and 48 kHz, 26 % less in each case,
with identical frames. Taken, commit 75ecc619.

Found beside it, by the same measurement: even with the fix a harmonic costs about 3.4 ns a frame on the Linux computer,
$5.58\ \mathrm{s} / (1\,920\,000 \times 864) = 3.36$ ns (the frame's other work included), where plan Section 100.5
counts about two. A frame at 192 kHz lasts $1/192\,000\ \mathrm{s} = 5.21\ \mu\mathrm{s}$, so this computer's render
thread cannot keep up with more than $5.21\ \mu\mathrm{s} / 3.36\ \mathrm{ns} \approx 1550$ harmonics a frame, before
anything else it renders: a filtered wave, a modulated wave or a cycle table below $0.45 \times 192\,000 / 1550 = 56$ Hz
at 192 kHz. Before the fix, at $7.54\ \mathrm{s} / (1\,920\,000 \times 864) = 4.55$ ns a harmonic, the limit was 1145
harmonics, 75 Hz. The cap of 2047 allows more. At 96 kHz and below the cap stays within the frame. This limit is a
setting for the user, and its cases are these. Keeping 2047 leaves such sources underrunning at 192 kHz on a computer of
this speed. A cap on harmonics per second instead of per frame, $K f_s \le 2047 \times 96\,000$, would allow 1023 at 192
kHz: a 50 Hz wave's harmonics would then stop at 51 kHz instead of 86 kHz, all of it above the audio band, but the
waveform would no longer be band-limited at $0.45 f_s$. A cap from a measured cost per harmonic, taken when the engine
starts, would fit each computer but make the played waveform depend on the machine. The user chose four
interleaved chains with an AVX2 and FMA copy, a budget across the sources and a console line (plan
Section 133.4).

### The FRA's transforms, its inverse and its stepped sine repeat small amounts of work (C15, C16, C17)

The periodic FRA (`fra.cpp`) transforms the mean reference and response for the impulse response (`fra_periodic_ir`) and
again for the noise (`fra_periodic_noise`), each with a plan of its own: per result five forward and two inverse
transforms for one channel, six forward and two inverse for two. Sharing the means' transforms would make the forward
ones three and four, as the review says (C15). The FFTW inverse (`fft.cpp`) allocates a temporary of $N + 2$ doubles and
copies the spectrum into it at every call, because FFTW's complex-to-real transform overwrites its input (C16); its
callers are the correlation, the FRA and the gateway's impulse responses, and only `welch_correlation` keeps its plan.
The two-channel stepped sine demodulates reference and response separately and, with four segments for its noise
estimate, computes the pair's eight demodulations twice (C17). All three claims hold and none helps. A forward transform
of 65 536 points took 0.21 ms, so C15 would save about 0.4 ms a result, once per period of 1.37 s at 48 kHz. At 524 288
points the inverse's allocation and copy took 0.17 ms of the inverse's 5.1 ms, at most 30 times a second. C17's
duplicate work is a few milliseconds against a dwell of seconds. Found beside C16: the inverse plans are estimated, not
measured, 1.17 to 1.36 times slower than measured ones, and the `fft_wisdom` tool measures forward plans only; adding
the inverse to the wisdom would help the correlation more than avoiding the copy.

### The lock-in statistics rescan their whole history ten times a second (C18, C19, C20)

`lockin_stats` (`lockin.cpp`) computes each demodulator's mean and standard deviation by two passes over its whole
statistics history, at every snapshot, ten a second. The history holds the window's outputs at the output rate, at most
$2^{20}$ pairs of doubles, 16 MiB, so a snapshot reads up to 32 MiB per demodulator: 2.5 GB/s for eight demodulators. At
the defaults (100 outputs a second, 30 s) it is 3000 pairs and negligible; with a short time constant, a one-pole filter
of $\tau$ = 1 ms for example, the outputs come fast enough for a long window to reach the cap, and the scans then take
20 to 40 % of the processing thread (C18). The claim holds. The synchronous mean (C19) sums its whole buffer afresh once
per window to bound the rounding of its running sum, a burst of 3 to 5 ms every 10 s at worst; a second sum built while
the first is in use and swapped in at each wrap would spread it, with the same results. `lockin_piece` (`live.cpp`)
allocates a new `std::vector<float>` for every published batch (C20), about a hundred bytes a hundred times a second.
Both claims hold and neither helps: C19's burst is a fraction of a frame's processing budget spread over ten seconds,
C20's allocations cost microseconds a second. **C18 is built** on the user's word (plan Section 103, commit 5ac243fe):
the history's ring is cut into blocks of 1024 outputs, each kept by Welford's update on its outputs less its first
one, emptied before it is written again, and merged by Chan's rule at a snapshot, with the oldest outputs of the block
being written again summed directly. On the Linux test machine a snapshot of eight demodulators with windows of
$2^{20}$ outputs went from 21.9 ms to 0.076 ms, from 22 % of a core to 0.08 % at ten a second; the blocks' upkeep costs
2.8 ns an output. The results agree with two passes within $3 \times 10^{-15}$, and where the mean dwarfs the spread
the blocks are the more accurate of the two (Section 103.4).

### The vector average, the correlation and the sweep windows recomputed what did not change (C21, C22, C23)

The vector average (`spectrum.cpp`, `process_segment`) rotated each channel's spectrum to the trigger with a cosine and
a sine per bin, although the rotation depends only on the bin and the segment's shift (C21). It is now computed once per
segment into a table the channels share (`Welch::rot`, allocated only for the vector average), with the same
expressions, so every value is bit for bit the same. The correlation (`welch_correlation`) took the largest
cross-spectrum magnitude with a `hypot` per bin also for the plain correlation, which never uses it, and with the phase
transform took every bin's `hypot` twice (C22); the magnitudes are now taken only for the phase transform, once, and
kept in the scratch buffer the inverse transform overwrites afterwards, again with bit-identical results.
`sweep_power_spectrum` (`sweep_calc.cpp`) built its 7-term window, seven cosines a sample, and the window's sums at
every call (C23). For the sweeps the window is under 1 % of each point's dwell; the Calibration page's reading measures
up to ten blocks of one length in a row, 6.7 million cosines a block at 5 s and 192 kHz. The window of the last length
asked for is now kept with its sums, shared by the threads that measure under a mutex held only to look it up or replace
it, the sums taken in the same order as before; the calibration code is untouched. All three claims hold. A
vector-averaged segment of 524 288 points took 19.3 ms before and 15.9 ms after for two channels, 70.2 ms and 49.8 ms
for eight; the plain correlation 10.5 ms and 6.4 ms, the one with the phase transform 13.6 ms and 10.6 ms; ten 5 s
blocks at 192 kHz 786 ms and 117 ms; every output identical. Taken, commits d99e229a (C21), 2896eb64 (C22) and 96f90e14
(C23).

### The FIR previews' trigonometry is off the lock; their time response is the slow part (C24)

The input filter's previews (`input_filter.cpp`) evaluate the FIR's response with a cosine and a sine per frequency and
tap, on a logarithmic grid, a 3000-point grid for the group delay and a uniform grid for the noise bandwidth: at the
limits about 2.9 million trigonometric calls per view, computed off the gateway's lock, the newest request only, at most
ten a second. The uniform grid is `np_linspace(0, fs/2, 8192)` without its first point, so 8191 points spaced
$f_s/16\,382$ from $f_s/16\,382$ to $f_s/2$. The claim holds; it also corrects this note: the section on the FIR
filters' arithmetic above took that grid as $k f_s/16\,384$, an FFT's bins, which it is not, and 8191 is prime, so no
FFT of a convenient length lands on it. The engine's recurrence, with the exact angle taken again every 32 taps, would
remove the trigonometric calls but changes the last digits of `enbw_hz` and `gain_at_corner_db`. Found beside it: the
time response is a direct convolution of up to 267 million multiply-adds per view, by far the slower part. **Read:** the
time response first, by FFT convolution or the engine's vector kernel, if the previews feel slow at the largest filters;
the recurrence for the responses second.

### Commands and analysis share one thread, and nothing limits the load (C25)

The engine's main thread runs both the command loop and `live_poll`, which feeds the spectrum, the scope and the lock-in
(`engine_main.cpp`), sleeping 2 ms between passes; the gateway waits 2 s for a command's reply. A long transform delays
every command, and a long command delays the analysis, which then catches up in a burst (C1). Nothing limits the load:
an overlap of 0.9999 sent through the REST interface or a preset makes the hop one frame at 8192 points and saturates
the thread. The claim holds. **Read:** a worker thread for the analysis, which would own the Welch and the lock-in bank
and hand results to the publication, is a real redesign, and transforming channels in parallel on top of it only helps
computers whose other cores are idle. A limit on the load is the small part and a setting for the user. Its cases: a
least hop in frames (for example $N/64$, which caps the transforms at 64 per segment length of input), a least hop in
time (for example 1 ms, which caps them at 1000 a second per channel), or an estimate of the transforms' share of a core
from the length, the rate and the channels, refused above a share the user sets. The user chose the least
hop of $N/32$, refused with a reason (plan Section 132).

### The zoom spectrum's remarks: one correction, one repeated transform left to the user, two already met (C26)

The review's four remarks on the zoom spectrum (plan Section 99) are to transform only when a new decimated sample
arrives, to use a complex transform that keeps the complex DC bin, to correct the half-band's description, and to leave
the sliding DFT for later. They went to the session building the zoom, which set each against its build in plan Section
99.13 (commit da960084). The half-band remark holds: a half-band filter's taps are zero at even, nonzero distances from
the centre, and plan Section 99.4 and the description in `zoom_design_numbers.py` said odd; both are corrected, and the
code and its counts were right. The first remark holds for the record in progress only. Each completed record is
transformed once, under a window computed once when the zoom is set, but the record in progress gets its window and two
real transforms again at every update, also when no output has arrived. An output arrives every
$T_\mathrm{out} = 2^m/f_s$, so at the update rate $r$ the same work is repeated about $r\,T_\mathrm{out}$ times per
output: at $m = 20$ and 48 kHz, $T_\mathrm{out} = 2^{20}/48\,000\ \mathrm{Hz} = 21.8$ s, and at the default 3 Hz that
is $3\ \mathrm{Hz} \times 21.8\ \mathrm{s} = 66$ times. Keeping that record's line powers while its reset count, its
first output and its number of outputs stay the same would remove the repeats without changing anything shown; it is a
change to the engine, left to the user. The complex transform is met in substance: the record's real and imaginary
parts go through two real transforms, which is exact, uses the existing plans and wisdom, and costs about one complex
transform, and no mean is removed, so the centre line keeps the carrier. There is no sliding DFT.

### What the review would leave alone (C27)

Single-precision transforms, the GPU, hand-written FFTs, global fast-math flags and FFT convolution in place of the
streaming FIRs: agreed for each. Single precision would cost the spectrum's 144 dB floor, a GPU's transfers outweigh
transforms of this size, the libraries already use SIMD within each transform, fast-math would break the bit-identical
checks and the NaN handling, and the streaming FIRs need the latency of a direct sum.

### A table for the dB conversion would save little at the default settings, a few per cent of a core at the extreme

The page's background subtraction takes its levels from a table of code differences (framework_plan.md, Section
172.6), and the user asked whether the engine could convert its spectrum to dB through a table too, or whether the
spectrum needs more precision than a table gives. Precision would not stand in the way; the time saved would be small.

*Where the logarithm is taken.* The engine converts a spectrum when it publishes it: $10\log_{10}(2P)$ for every bin of
every channel in double precision, rounded to a 32-bit float (`publish_spectrum`, `engine/src/live.cpp`). It publishes
after each new segment, at most 30 times a second (`kSpectrumPublishS` in `gateway/src/main_page.cpp`, the command's
`args[1]`). The gateway converts each spectrogram row (`gateway/src/processing.cpp`) and codes it in 0.01 dB
(`bin_append_centi_db`).

*How many conversions.* With $C$ channels, $N$ points and a hop of $h$ frames at the rate $f_s$, the engine converts
$C\,(N/2 + 1)\min(f_s/h, 30)$ bins a second. At the defaults, 2 channels, 8192 points and 50 % overlap at 48 kHz, that
is $2 \times 4097 \times 11.72 = 9.6 \times 10^4$ a second. The most comes with the largest overlap the command allows,
$h = N/32$, wherever that stays below 30 spectra a second ($N \ge 32 f_s/30$):
$C \times (N/2) \times 32 f_s/N = 16\,C f_s$, whatever the length, $16 \times 2 \times 192\,000 = 6.1 \times 10^6$ a
second at 192 kHz.

*What they cost.* In Node a power and a logarithm took 28 ns a bin (Section 172.6's benchmark); a library's `log10` in
C++ takes in the order of 10 ns, not measured here. At the defaults that is about 1 ms a second, 0.1 % of a core; at
the most, about 60 ms a second, 6 % of a core. In the server's profile above, before the spectrogram stopped running
without a page, `log10` held 11.7 % of the gateway's samples against the FFT's 15.4 %, with the gateway at 0.75 % of
a core: 0.09 % of a core.

*Precision.* The page's table is exact because its input is already a 16-bit code: 65 536 entries enumerate every
case. The engine's input is a double over some 600 dB, so a table would split it into its exponent and mantissa,
$\log_{10} x = \log_{10}2\,(e + \log_2 m)$, and interpolate $\log_2 m$ over the mantissa. With 4096 entries, a step
$h_m = 2^{-12}$, and linear interpolation the error is at most
$h_m^2/8 \times \max|(\log_2 m)''| = (2^{-12})^2/8 \times 1/\ln 2 = 1.1 \times 10^{-8}$ in $\log_2$, that is
$3.2 \times 10^{-8}$ dB, two hundred times below the step of the 32-bit float that carries the level,
$2^{-17} = 7.6 \times 10^{-6}$ dB at −100 dB. The levels would still move in their last bits, which the checks that
compare them with references would have to allow.

So at the default settings a table would save about 0.05 % of a core, and it is left out. At 192 kHz with the largest
overlap the conversion becomes a few per cent of a core; a vectorised logarithm or a table could halve that there,
the user's to decide if such settings come into use.

*Vectorised logarithms.* The user asked next about a logarithm computed on several values at once, which has long
been optimised. Libraries offer it, and the compilers call one where fast-math allows it:

- SLEEF (Boost Software License 1.0) has a double log10 with an error bound of 1.0 ULP for AVX2, AVX-512 and the
  Advanced SIMD (NEON) of 64-bit ARM, with a dispatcher that picks the fastest at run time (sleef.org, its pages on
  x86 and AArch64).
- Google's Highway (Apache 2.0 or BSD 3-Clause) has Log10 among its contrib functions
  (`hwy/contrib/math/math-inl.h`), on targets from SSE2 to AVX-512, NEON and SVE, with dynamic dispatch; its stated
  error was not read here.
- Agner Fog's Vector Class Library (Apache 2.0) has log10 for 2, 4 and 8 doubles (`vectormath_exp.h`), for x86
  only.
- glibc's libmvec on the Linux box (Ubuntu 24.04, glibc 2.39) has log10 for 2 and 4 doubles, symbols of version
  2.35 (`_ZGVbN2v_log10`, `_ZGVdN4v_log10`), which `math.h` declares to the compiler only
  `#if defined __x86_64__ && defined __FAST_MATH__` (`bits/math-vector.h`). Compiled to assembly, the engine's loop
  calls `_ZGVdN4v_log10` from GCC 13.3 with `-ffast-math` and not without it; clang 18 calls the scalar `log10` even
  with `-fno-math-errno -fveclib=libmvec`.
- MSVC 19.52 with `/arch:AVX2` vectorises a plain log10 loop only under `/fp:fast`, calling `__vdecl_log104`, and the
  engine's loop, whose floor is a branch (or `fmax`), under neither `/fp:precise` nor `/fp:fast` (reasons 1100 and
  1102 of its vectoriser's report).

The probes (`scripts_archive/bg_subtract/vector_log_probe.sh` and `vector_log_probe.ps1`) compiled the loop and timed
nothing. The compilers' route needs fast-math, which the review keeps off for the whole program (C27): it would be
confined to one small file holding the conversion alone, its floor applied before the plain logarithm. The library
route adds a dependency to the three platforms' builds, SLEEF or Highway covering x86 and ARM. Either moves the levels
by about 1 ULP of a double, far below the float's step. The gain would be what a vector unit gives over the scalar
call, not measured here, on 0.1 % of a core at the defaults: left out there, and the way to take if the extreme
settings come into use, measured first.

### The dB conversion timed: the compilers' own vector logarithms make it 1.4 to 4.6 times faster, a portable one up to 5.3 times with clang

The user found the vectorised logarithm worth taking and asked for it to be timed. The benchmark,
`scripts_archive/vector_log/logbench.cpp`, times four forms of the engine's conversion (`publish_spectrum`) over a
spectrum of 2 × 4097 and of 2 × 32 769 bins (8192 and 65 536 points, two channels), the best of 15 trials, as ns a bin,
and compares each form's floats with the engine's:

- *ref*, the engine's loop as written: a branch for the floor and the library's scalar `log10`;
- *select*, the floor as a select rather than a branch;
- *vector*, the floor applied in an ordinary file, then a plain loop of `std::log10` in a file of its own built with
  fast-math (`-ffast-math`, `/fp:fast`), which GCC turns into glibc's vector log10 (`_ZGVbN2v_log10` with SSE2,
  `_ZGVdN4v_log10` with AVX2) and MSVC into its own (`__vdecl_log102`, `__vdecl_log104`);
- *portable*, the floor, then a branch-free natural logarithm in plain C++ that a compiler can vectorise without
  fast-math, after fdlibm's `e_log.c` (1.3 95/01/18): its reduction to $x = 2^k (1 + f)$ with
  $\sqrt{2}/2 < 1 + f < \sqrt{2}$, its constants `ln2_hi`, `ln2_lo` and `Lg1` to `Lg7`, and its final form
  $k\,\mathrm{ln2\_hi} - ((h - (s(h + R) + k\,\mathrm{ln2\_lo})) - f)$ with $h = f^2/2$ and $s = f/(2 + f)$. Two
  departures are this program's own: `e_log.c` picks between that form, which it marks "(better accuracy)", and
  $f - s(f - R)$ by the mantissa's range, where the code always takes the first, and it has special cases (zero,
  negative, subnormal, infinite and NaN inputs, a shortcut for $|f| < 2^{-20}$) that are left out, since every input is
  a positive normal number. The logarithm is then multiplied by `ivln10`, $1/\ln 10$ from `e_log10.c`, where
  `e_log10.c` itself first splits off the exponent's part so that $\log_{10} 10^n = n$ exactly. The constants were
  first written from memory, and the user asked whether fdlibm had been read: it had not. Compared afterwards with
  netlib's copies (netlib.org/fdlibm/e_log.c and e_log10.c), every decimal and hexadecimal value and every step of the
  reduction agree.

Each was built at the engine's own level, `-O3` or `/O2` for baseline x86-64 with SSE2, which is what ships, and with
AVX2: g++ 13.3 and clang++ 18 on the Linux computer (i7-7567U, one core, `taskset -c 3`, `logbench.sh`), MSVC 19.52 on
the Windows computer (`logbench.ps1`), whose processor is another, so that its times compare among themselves only.
The table gives the times for 2 × 32 769 bins; those for 2 × 4097 bins lie within 0.1 ns of them on Linux and within
1.4 ns with MSVC. Every form gave floats identical to the engine's for every bin of both spectra, the floor's inputs
included (0, $10^{-35}$, $0.5 \times 10^{-30}$, NaN, −1).

| Build | ref (ns a bin) | vector | portable |
|---|---:|---:|---:|
| g++ -O3 (SSE2) | 10.57 | 4.25 | 8.99 |
| g++ -O3 -mavx2 -mfma | 10.43 | 2.28 | 7.27 |
| clang++ -O3 (SSE2) | 10.59 | 10.20, not vectorised | 4.63 |
| clang++ -O3 -mavx2 -mfma | 10.66 | 10.03, not vectorised | 1.99 |
| MSVC /O2 (SSE2) | 7.42 | 5.20 | 12.29 |
| MSVC /O2 /arch:AVX2 | 7.91 | 3.04 | 13.05 |

![Figure 12](figures/performance_logbench.png)

*Figure 12. The engine's dB conversion, ns a bin over 2 × 32 769 bins: as written (grey), through the compiler's own
vector log10 from a file built with fast-math (blue), and through a portable log10 in plain C++, fdlibm's (red), for
g++ and clang++ on the Linux computer and MSVC on the Windows computer, at the shipped level (SSE2) and with AVX2.
clang++ does not use the vector log10, and MSVC does not vectorise the portable one.*

- *The best form depends on the compiler.* GCC and MSVC are fastest through their own vector library with fast-math
  in one file: 2.5 and 1.4 times faster at the shipped level, 4.6 and 2.6 times with AVX2. clang is fastest through
  the portable function, 2.3 and 5.3 times, while MSVC runs that function slower than its scalar `log10`, 12.29 ns
  against 7.42 ns.
- *AVX2 roughly doubles the gain again*, but the engine is built for baseline x86-64, so AVX2 would need a second copy
  of the conversion built for it and chosen at run time, as the harmonic playback's sum already is
  (`harmonic_sum_avx2.cpp`, framework_plan.md, Section 133.4).
- *In time a second* on the Linux computer, at the defaults ($9.6 \times 10^4$ bins a second) the conversion takes
  $9.6 \times 10^4 \times 10.57\ \mathrm{ns} = 1.0$ ms a second as written, 0.41 ms with GCC's vector form and 0.22 ms
  with its AVX2 copy; at the most ($6.1 \times 10^6$ bins a second, 192 kHz and the largest overlap) 64 ms a second
  becomes 26 ms and 14 ms.

*How heavy the libraries are.* None of the portable ones is one file to include. SLEEF is built with CMake into a
library, its example linked with `-lsleef -ltlfloat`; an option, `SLEEF_BUILD_INLINE_HEADERS=TRUE`, builds header
files that inline its functions, which need `-ffp-contract=off` where they are included (sleef.org, "compile.xhtml").
Highway's math (`hwy/contrib/math/math-inl.h`) is header-only, but its choice of target and its run-time dispatch come
from the library's compiled sources (`hwy/targets.cc`, `per_target.cc`, `abort.cc`), unless the experimental
header-only mode of its CMake, `HWY_CMAKE_HEADER_ONLY`, is set (its `CMakeLists.txt`). Agner Fog's Vector Class Library
is mostly headers, for x86 only, with `instrset_detect.cpp` beside them. The compilers' own vector libraries add
nothing: glibc's libmvec is part of the C library on Linux and MSVC's part of its runtime; Android's C library has
neither.

*The choices left to the user.*

- *L1, the compilers' own.* A file of its own holding the plain loop, built with fast-math (a per-file option, as
  `-ffp-contract=off` already is for three of the engine's files), the floor applied before it; under clang, the LLVM
  build and Android's, the portable function in its place. No new dependency; 2.5 times on the Linux computer with
  GCC, 2.3 times with clang, 1.4 times with MSVC, at the shipped level.
- *L2, L1 and an AVX2 copy* chosen at run time, as the harmonic sum's: 4.6 times with GCC, 5.3 with clang and 2.6 with
  MSVC, on processors with AVX2, and as L1 on the others.
- *L3, the portable function everywhere.* One form and no fast-math, but MSVC runs it slower than now and GCC gains
  1.2 times.
- *L4, SLEEF or Highway.* One form for every compiler and processor, ARM's NEON included; a dependency built for each
  platform and listed with the licences the pages carry (framework_plan.md, Section 166); not timed here.

Either form could serve the gateway's spectrogram rows too (`gateway/src/processing.cpp`), which take a logarithm of
each bin as the engine's spectrum does.

*The user's choice, as built.* The user chose L1, for the engine's published spectrum and the gateway's spectrogram
rows alike. `engine/src/db_levels.h` declares the conversion, `db_levels(p, scale, n, out, q)`:
`out[i] = 10 log10(scale p[i])` as a float, $-300$ dB where `scale p[i]` is not above $10^{-30}$ or is NaN.
`db_levels.cpp`, built as the rest of the program is, applies that floor; `db_levels_log.cpp` takes the logarithm. GCC
and MSVC build that one file with fast-math (`-ffast-math`, `/fp:fast`), set for its compilation alone in
`engine/CMakeLists.txt` and `gateway/CMakeLists.txt` and never for the link, where GCC's `-ffast-math` would add
`crtfastmath.o`, which flushes subnormal numbers to zero in the whole program; they then call their vector log10.
Under clang the file holds the portable logarithm, and `licenses/README.txt` carries fdlibm's notice. The engine's
`publish_spectrum` converts each channel's row in place in its scratch row; the gateway's `spectrogram_feed`
(`processing.cpp`) converts each row through a scratch row of its own and puts NaN back where a bin's accumulated power
is NaN, as `std::max` let it through before. On Linux the call goes to glibc's `libmvec.so.1`, part of the C library
of x86-64 distributions; the package check, which flags libstdc++, HDF5 and zlib, lets it be.

*Its checks.* `dsp_checks.cpp` gained `check_db_levels`: 20 000 powers log-uniform over 30 decades, with 0, $10^{-35}$,
$0.5 \times 10^{-30}$, $10^{-30}$, NaN, $-1$ and 0.5 among them, at the engine's two scales (1 for the density, 2 for
the power), out of place and in place, each float against the scalar form the engine had,
`x > 1e-30 ? 10 log10 x : -300`. With MSVC 19.52 on Windows, and with g++ 13.3 and clang++ 18 on the Linux computer,
no float differed and every floored input read $-300$ dB exactly. All builds had no compiler warning, and every engine
diagnostic and every gateway check passed with each compiler, `layout_check.py` too on Linux (296 comparisons, no
problem). The objects show the calls: MSVC's `db_levels_log.cpp` calls `__vdecl_log102`, the engine and the gateway
built by GCC call `_ZGVbN2v_log10`, and clang's call neither (`scripts_archive/vector_log/linux_db_checks.sh`, from an
export of the working tree by `export_working.py`, in build folders of its own on the Linux computer).

*Why fast-math is not the program's default.* The user asked. `-ffast-math` and `/fp:fast` allow the compiler to assume
that no value is NaN or infinite, to reorder sums and products, to fuse multiplications with additions and, with GCC
at the link, to flush subnormal numbers to zero in the whole process. The program relies on each of these not
happening: the engine and the gateway test for NaN and infinity in 78 source files, 508 times (`std::isnan`,
`std::isfinite`, `quiet_NaN`), which `-ffinite-math-only` lets GCC fold to constants; the generator's streaming filter
adds with Knuth's error-free TwoSum (`gen_filter.cpp`), whose error term reordering can cancel to zero;
`vector_kernels.cpp`, `gen_filter.cpp` and `gen_mod.cpp` are built with `-ffp-contract=off`, so that a stream filtered a
block at a time gives the values it gives frame by frame and the picture's codes do not move at a half-code boundary;
and the checks compare with references to $10^{-10}$ and tighter (Section 11.2 of interfaces.md: Welch's method within
$10^{-10}$ of SciPy, the cross-spectrum within $10^{-13}$), which a different order of summation would move. The file
that takes the logarithm holds nothing of this kind: powers already floored, finite and positive, no sums, no tests.

### Measured before and after

The fixed cases (Figure 10), each the mean of the two rounds' medians on the Linux computer, main against main with the
fixes; "identical" means the outputs' hashes agreed in every run:

| Case | Main (ms) | With the fixes (ms) | Ratio | Output |
|---|---|---|---|---|
| C9: `meas_peak_frequency`, 10 s of silence at 192 kHz | 277.6 | 2.63 | 105 | identical |
| C10: `meas_peak_frequency`, 10 s of a 1 kHz tone at 192 kHz | 307.7 | 266.5 | 1.15 | identical |
| C13: preparing a filtered 1 Hz square at 192 kHz, 3 sections, 4095 taps | 1090 | 25.8 | 42 | identical frames |
| C14: rendering 10 s of a filtered 100 Hz square at 192 kHz | 7540 | 5580 | 1.35 | identical |
| C14: the same at 1 kHz and 192 kHz | 807.7 | 597.6 | 1.35 | identical |
| C14: the same at 100 Hz and 48 kHz | 478.9 | 356.0 | 1.35 | identical |
| C21: a vector-averaged segment of 524 288 points, 2 channels | 19.3 | 15.9 | 1.22 | identical |
| C21: the same, 8 channels | 70.2 | 49.8 | 1.41 | identical |
| C22: the plain correlation at 524 288 points | 10.5 | 6.40 | 1.64 | identical |
| C22: the correlation with the phase transform | 13.6 | 10.6 | 1.28 | identical |
| C23: ten 5 s blocks at 192 kHz through `sweep_power_spectrum` | 786 | 117 | 6.7 | identical |

![Figure 10](figures/performance_opt_bench.png)

*Figure 10. The fixed cases' times on the Linux computer, main (grey) and with the fixes (blue), on a logarithmic
axis; the means of two rounds' medians, the outputs identical in every case.*

The costs measured for the claims left as they are, the same in both builds:

| Case | Time (ms) |
|---|---|
| C5: `welch_init` and `welch_free`, 524 288 points, 8 channels, HFT144D | 41.7 |
| C5: the same at 8192 points and 2 channels | 0.65 |
| C6: `welch_clear` at 524 288 points and 8 channels, first touch included | 22.4 |
| C6: the same at 8192 points and 2 channels | 0.005 |
| C7: the readout's dB rows back to power, 2 × 262 145 bins | 8.9 |
| C7, C8: `meas_spectrum` of the two rows | 13.6 |
| C7: `meas_crosstalk` of the two rows | 0.47 |
| C1, C2: a forward transform of 1024 points | 0.0013 |
| C4: a forward transform of 8192 points | 0.020 |
| C15: a forward transform of 65 536 points | 0.21 |
| A forward transform of 524 288 points | 3.6 |
| C9, C10: a forward transform of 8 388 608 points | 124 to 143 |
| C16: an inverse transform of 524 288 points | 5.1 |
| C16: the inverse's allocation, copy and release of 524 290 doubles | 0.17 |

### What is left for a decision

Fourteen claims are taken: C3, C9, C10, C13, C14, C21, C22 and C23 as small fixes, and on the user's word after
their reads C18 (plan Section 103) and C1, C2, C4's clip test and Generator preview history, C7 and C8 (plan Section
104); C4's own claim, the move of each segment's overlap, stays as it was. These reads wait for the user: the FIR
previews' time response (C24); a limit on the analysis load (C25, since built as a least hop of $N/32$, plan
Section 132); and the harmonic playback's cap at 192 kHz and its cases (found with C14, since built: plan Section
133.4). One finding is a bug rather than a cost, found by reading and not yet tested:
the Meters log's readout without an open page (found with C7), since fixed in plan Section 131. The half-band's
wording (C26) is corrected in plan
Section 99.4 (da960084); the zoom's repeated
transform of the record in progress, 66 times per output at $m = 20$ and the default 3 Hz (plan Section 99.13), is an
engine change that also waits for the user.

## The program's memory stays flat over hours: a run under heaptrack

A program meant to run for days must not grow while it runs. A first look at a copy of the program that had run for
21.9 hours on the Linux computer (package 2b17f2d) found the engine's heap at 16 MiB and the gateway's at 68 MiB, the
rest of their resident memory being the engine's shared-memory rings (317 MiB, fixed in size) mapped by both. Five
minutes of samples left the engine's heap unchanged and the gateway's 0.15 MiB higher once, too short to rule out a slow
leak in the gateway. So both programs ran again, the gateway under heaptrack, which records every allocation and free
with its call stack. The sampler's figures come from `/proc`, whose kB are KiB, and are given here in MiB; heaptrack
prints decimal kB and MB, and its figures are given as it prints them.

**The run.** The engine and the gateway of main 0aad79fd, built with debug symbols (BUILDING.md, "A build with debug
symbols, and heaptrack to look for memory leaks"), ran on the Linux computer from 16:00 to 18:34 on 25 December 2026,
2.57 hours, started as the launcher starts them, the gateway under heaptrack 1.5.0 and the engine without it.
`linux_mem_sampler.sh` read both programs' memory from `/proc` once a minute. Pages were connected from 16:06 to
16:14, none from 16:15 to 18:24, and pages again from 18:25 to 18:32; in that second period the input's settings
changed, and the engine's shared memory grew from 83 to 317 MiB, its rings sized for the new input. The gateway was
then stopped with an interrupt, so that heaptrack completed its file, and the engine after it.

**Idle, nothing changed.** From 16:15 to 18:20 the gateway's heap stood at 12.59 MiB at the end of every five-minute
window (Figure 11). The sampler's 130 samples from 16:15 to 18:24 were identical for both programs: the heap, the
shared and private memory, the threads, the open descriptors and the memory mappings. The last change before them came
when the last page closed, at 16:15: the gateway's heap 16 KiB lower, with one thread, one descriptor and two mappings
fewer.

**In use, steps that level off.** The gateway's heap rose from 9.8 MiB after the start to 12.6 MiB with the first
pages, and to 37.4 MiB with the new input's larger buffers, where it stayed for five minutes; it fell to 19.7 MiB when
the pages closed. The temporary allocations of each pass took it up to 2 MiB higher for moments (the band in Figure 11).
The engine's heap stood at 6.3 MiB and rose to 19.3 MiB with the new input, then stayed there.

**At the end, only what is kept by design.** heaptrack counted 9 412 272 allocations in the run, 2 066 113 of them
temporary, and a peak heap of 41.83 MB (39.9 MiB). 117 allocations, 85.9 kB in all, were still held when the gateway
ended (another 23.1 kB in system libraries, which heaptrack suppresses). Each comes from a single call at the start or
from the one copy of the state that the gateway keeps:

- 52.0 kB: the state's defaults, parsed once at the start into a document kept for the whole run (`state_default` in
  `gateway/src/defaults.cpp`).
- About 31 kB: the current copy of the gateway's state document. `json_store_compact` (`gateway/src/json.cpp`) copies
  it once a minute and frees the old copy, $9269/60 \approx 154$ times in this run, so one copy remains at the end.
- About 2.7 kB: the D-Bus objects of the network announcement (`gateway/src/announce_linux.cpp`), made once at the
  start.
- About 1.4 kB: the thread-local storage of the web server's threads, started once (`gateway/src/server.cpp`).
- 0.5 kB: the console's output buffer.

None of them grows with the length of the run or with the pages opened.

**The most memory held.** The gateway's heap was largest, 41.83 MB, in the second period of use, after the input had
changed to six channels at 192 kHz and a page had opened the output monitor. The rate and the channels show in the
one-second buffer of a stream reader, $192\,000 \times 6 \times 4\ \mathrm{B} = 4.61$ MB, as heaptrack lists it.
heaptrack's list of what was held at that moment names the larger parts:

- 12.67 MB: the output monitor's scope history, at least 2.2 s of every output channel and more for a longer span
  (`scope_init` in `gateway/src/processing.cpp`, called from `gateway/src/preview.cpp`).
- 9.22 MB: the one-second buffers of two stream readers, the input's and the output monitor's, 4.61 MB each
  (`reader_init` in `engine/src/stream_reader.h`).
- 7.29 MB: the spectra's window coefficients (`window_values` in `gateway/src/processing.cpp`).
- 5.76 MB: the history of the lock-in's stream kept for its download (`stream_history_add_spaced` in
  `gateway/src/files_data.cpp`).

The resident memory was largest then too. The engine held 343.3 MiB, of which 317.3 MiB were its shared-memory rings
and 19.3 MiB its heap. The gateway held 219.3 MiB by the sampler (219.7 MiB by heaptrack, its own buffers included),
of which up to 148.1 MiB were the engine's rings mapped a second time. The rings take the computer's memory once, so
the two programs held about 0.40 GiB at the most (343 MiB for the engine with its rings, 63 MiB of the gateway's heap
and a few MiB of its code), of the computer's 15.5 GiB. With the built-in input, two channels at 48 kHz, the engine held
94.0 MiB and the gateway's heap was 12.6 MiB: the program's memory scales with the input's rate and channels.

**The shared memory.** Neither program ever held a deleted segment mapped, the number of segments in `/dev/shm` stayed
10, and both programs removed theirs when they stopped.

**The resident heap is not the measure.** The gateway's resident heap (RssAnon) stayed at 62 to 63 MiB after the pages
closed, while its heap was 19.7 MiB: glibc keeps freed memory for reuse in its arenas, of which a 64-bit program's
threads may have up to eight per processor (32 on this computer's four), and heaptrack's own buffers count there too.
A resident heap that stays at its highest level is therefore no sign of a leak by itself, and the 68 MiB of the
21.9-hour copy is of that kind; the heap that heaptrack records is the measure.

**Not covered.** The engine ran without heaptrack, so for it only the sampler's figures speak. The pages were used for
two periods of about eight minutes, so a leak in a path not used then (FRA runs, recordings, presets, the zoom window,
the curve fit and others) would not show; repeating such an action many times under heaptrack would show it. The pages'
memory in the browser is not part of this run.

![Figure 11](figures/performance_memory_run.png)

*Figure 11. The program's memory over the run of 25 December 2026 on the Linux computer: the gateway's heap from
heaptrack (the last value of each 10 s, and the range within each 10 s), and the heap each program holds resident
(RssAnon, once a minute), with the minutes in which pages were connected shaded. Flat for two hours without pages; in
use, steps that level off, and the heap falls when the pages close.*

The run is repeated with the scripts in `notes/framework/scripts_archive/memory_check/` (its README rows): the build
with symbols and the start under heaptrack on the Linux computer, the sampler, and the trends, the heap over time and
the figure from their records.

## Repeating the measurements

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --local --json perf-local.json
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --url http://ADDRESS:8765 --remote-cmd "ssh USER@ADDRESS python3 -" --json perf-remote.json
```

The second needs the engine and the gateway running on the other computer, the gateway started with `--host ADDRESS`
on a network you trust (frontend/README.md, Profiling). `--pages main lockin` measures some pages only, and a longer
`--seconds` shows the rare stalls of a wireless link. The persistence's counts, its pictures and the page's time for
them:

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\persist_measure.py --page-timing --hidden --json persist.json
```

It plays a 1 kHz tone at -20 dBFS through the default output.

The FIR kernels' benchmark ("The FIR filters' arithmetic"), built from a Developer PowerShell, run nine times and
summarised (the summaries go to `research_records/fir_speed/medians.txt`, the figures by `fig_fir_kernels.py`):

```powershell
cl /nologo /O2 /std:c++17 /EHsc notes\framework\scripts_archive\fir_speed\bench_fir.cpp /Fe:bench_fir.exe
```

```powershell
1..9 | ForEach-Object { .\bench_fir.exe | Out-File -Encoding utf8 "notes\framework\research_records\fir_speed\bench_run_$_.txt" }
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fir_speed\bench_medians.py
```

The FFT and compression benchmarks ("The FFT engines and zlib on the Linux computer") run on a Linux computer, in a
folder holding the downloaded sources (`src/`), their installed builds (`inst/`), the files of
`scripts_archive/fft_zlib_bench` and the pictures (`pictures/`, written by `pictures_to_raw.py` from what
`persist_measure.py --save-pictures` kept), with a clone of the repository in `$HOME/scm-linux`; the comments of
`build_fftbench.sh` and `build_compbench.sh` give the libraries' build options. Three runs of each:

```sh
sh build_fftbench.sh && for i in 1 2 3; do MKL_THREADING_LAYER=SEQUENTIAL MKL_NUM_THREADS=1 ./bin/fftbench 8 22 > fft_run_$i.txt; MKL_THREADING_LAYER=SEQUENTIAL MKL_NUM_THREADS=1 ./bin/fftbench 4 7 > fft_small_$i.txt; done
```

```sh
sh build_compbench.sh && for k in 1 2 3; do for b in zero_runs zlib_system zlib_conda zng207 zng224 libdeflate brotli zstd lz4; do ./bin/comp_$b pictures > comp_run_${k}_$b.txt; done; done
```

```sh
g++ -O3 -DNDEBUG -std=c++17 -I$HOME/scm-linux/engine/src -I$HOME/scm-linux/engine/third_party/pocketfft welchbench.cpp $HOME/scm-linux/engine/src/spectrum.cpp $HOME/scm-linux/engine/src/fft.cpp -o bin/welchbench && for i in 1 2 3; do ./bin/welchbench > welch_run_$i.txt; done
```

With the outputs in `research_records/fft_zlib_bench`, the summaries, the tables and Figures 8 and 9:

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\fft_summary.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\comp_summary.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\make_tables.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\fig_fft_zlib.py
```
