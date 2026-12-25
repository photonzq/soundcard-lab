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
