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
   whether anyone views it or not.
6. The Lock-in page's strip chart and X-Y plot draw every point in the window, without the per-pixel minimum and maximum
   that plot.js uses: harmless at 100 samples a second, about 480,000 line segments per draw at 1 kSa/s with eight
   demodulators showing X and Y (inferred).
7. The Meters page writes each panel's text, then reads its canvas size, on every meter message and readout, so each
   update forces a layout per panel, outside animation frames; the titles are rewritten whether changed or not.
8. Hidden tabs keep all their traffic: no page reacts to `visibilitychange`, and the gateway keeps sending every view.
9. The lock-in history kept for the Files page is allocated at its full size when the rate is known: about 4 MB at 100
   Sa/s, 43 MB at 1 kSa/s, up to 288 MB at high rates, whether a page is open or not.
10. Each new connection receives the newest scope trace and spectrum at once, whatever it will ask for; the header's
    and the recorder's sockets and every page but the main one never use them.
11. Each message is copied once per connection; numbers stored as 32-bit floats are written with 17 digits; each
    background task starts a new thread (three to seven a second); the Generator page rebuilds its wiring on every
    state; the main page redraws its three plots on every state.

## Found on the way

On Linux the engine leaves its directory object `/dev/shm/scm-<uid>-engine` behind when it stops, also after a clean
stop; on Windows the named mapping goes with the process. Its stale removal (`shm_remove_stale`) handles the other
objects only. The gateway's `recorder_check` then fails ("synthetic engine created (requires the directory to be
free)") after any engine has run, until the object is removed.

## What to do first

Ranked by benefit for effort; each is small. The first five are done (below, After the first five fixes):

1. The gateway's timing on Windows (a 1 ms timer and an absolute deadline): 30 passes instead of 21, the main page at
   58 drawn frames instead of 43, the lock-in stream at 30 messages a second instead of 8.
2. The state: no `state_dirty` from an unchanged folder scan, the calibration list cached, the header on its page's
   socket: about 100 kB/s less per page and less work under the lock.
3. The readout as a view of its own: about 25 kB/s less per page and no readout built for pages that do not show it.
4. The spectrogram backlog as a ring: 5 to 9 % of a core saved whenever nobody watches.
5. The preview's frequency hint, and `tcp_nodelay`.

Then the queues (by bytes, reported drops, the 5 s give-up), the persistence pictures, the Lock-in page's per-pixel
drawing and the Meters page's layouts, and the engine's directory object on Linux.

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

What would reduce it: the picture is mostly zeros (in the persistence check about a fifth of its bytes are lit), so a
run-length coding of the zeros, or the browser's own compression of the WebSocket (permessage-deflate, not built into
the gateway's CivetWeb), would shrink it several times; sending a picture only when it changed, or at most 5 times a
second, halves it at once; the page could keep one canvas and one ImageData per channel instead of making new ones for
every picture (two images of 1 MB each per picture here, and their canvases) and colour through a look-up table of 256 entries.
None of these is built.

## Repeating the measurements

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --local --json perf-local.json
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --url http://ADDRESS:8765 --remote-cmd "ssh USER@ADDRESS python3 -" --json perf-remote.json
```

The second needs the engine and the gateway running on the other computer, the gateway started with `--host ADDRESS`
on a network you trust (frontend/README.md, Profiling). `--pages main lockin` measures some pages only, and a longer
`--seconds` shows the rare stalls of a wireless link.
