## 132. The analysis shares the command thread with no limit on its load (C25): the cases for a limit

The performance review's claim C25 holds: the engine transforms its channels one after another on the thread that also
serves the commands, and nothing limits that load (performance_review.md, C25). The review left a limit on the load as a
setting for the user and called a worker thread for the analysis a redesign. The user asked to fix C25. This section
states the load, what happens when it exceeds the thread, and the cases for a limit and for a worker, for the user to
choose; nothing in it is built yet.

### 132.1 One thread serves the commands and the analysis

Each pass of the engine's main loop (`engine/apps/engine_main.cpp`) handles a stop, the generator's queued starts and
the FRA, then every command waiting, then `live_poll`, and sleeps 2 ms. `live_poll` (`engine/src/live.cpp`) feeds the
scope, the persistence, the X-Y picture, the meters, the recorder's trigger, the scope average, the lock-in and the zoom
spectrum's input, and transforms the spectrum's segments, from all the input that came since the pass before. Its
reader may take the whole input ring at once, 10 s by default. The gateway waits 2 s for a command's reply and then
reports the command as failed (`gateway/src/gw.h`).

When a pass takes longer than the input it reads, the next pass reads more, so the passes grow until the ring's length.
From then on the input is lost and the analysis sees only breaks; the engine's reader counts the frames it loses, but
nothing publishes that count (the `missed_frames` of the readout is the gateway's own reader's). Every command waits for
the pass in progress, and once a pass lasts more than 2 s every command fails, the one that would undo the setting
included.

### 132.2 The spectrum's load grows as the hop shrinks

A segment of $N$ points costs each channel the time $c(N)$: the copy into the segment, the mean removed, the window, the
transform and the average. With $C$ channels at the rate $f_s$ and the hop $h$ frames, the spectrum takes the share of
one core

$$
\eta = \frac{C\, f_s\, c(N)}{h} ,
\tag{509}
$$

in the averaging modes, where every segment is transformed. The performance review measured one segment of two channels,
$s_2(N)$, with its two transforms by pocketfft, $t_2(N)$, and one transform by FFTW, $t_F(N)$, on the Linux test
computer. With FFTW the cost of one channel's segment is therefore

$$
c(N) = \frac{s_2(N) - t_2(N)}{2} + t_F(N) .
\tag{510}
$$

At 8192 points, $c = (123.4 - 83.8)/2 + 12.4 = 32.2\ \mu\mathrm{s}$; at 1024 points 2.86 µs and at 524 288 points
3.247 ms. Each segment also moves the overlap, $N - h$ samples a channel, to the front of the segment buffer, which
costs every segment, transformed or not:

$$
B = \frac{4\, C\, f_s\, (N - h)}{h}\ \mathrm{B/s} .
\tag{511}
$$

The pages offer overlaps up to 96.875 %, a hop of $N/32$. The gateway, though, takes any overlap below 1
(`main_page.cpp`) and the engine any from 0 to below 1 (`engine_main.cpp`), so a program through the REST interface or
a preset can set a hop of one frame. Table 330 and Figure 396 give the load for eight channels at 192 kHz, by Eqs. 509
to 511 (`scripts_archive/analysis_load/load_cases.py`).

- At the pages' highest overlap the spectrum takes 13.7 %, 19.3 % and 30.4 % of a core at 1024, 8192 and 524 288 points
  with FFTW, and 25 % to 65 % with pocketfft, which a build without FFTW uses. The copy moves 190.5 MB/s at any $N$.
- A hop of one frame asks for $8 \times 192\,000 = 1\,536\,000$ transforms a second: 4.4 cores at 1024 points and
  49 at 8192. In the latest-frame mode the transforms that would not be published are skipped (Section 104), but the
  copy is not: 50.3 GB/s at 8192 points by Eq. 511, computed and not timed.
- With overload rejection on, the latest-frame mode transforms every segment that could be kept, by reading about
  1281 a publication at a hop of one frame and 192 kHz. The equivalent count follows at most 256 earlier segments
  (`kOverlapLagsMax`, `spectrum.h`), exact only for $h \ge N/256$.

*Table 330. The share of one core the spectrum takes (Eq. 509) and the bytes a second its overlap's copy moves
(Eq. 511), for eight channels at 192 kHz, at the hop each case allows.*

| $N$ | Hop $h$ | Case | $\eta$, FFTW | $\eta$, pocketfft | Copy (MB/s) |
|---|---|---|---|---|---|
| 1024 | 32 | The pages' highest overlap, 96.875 % | 13.7 % | 25.4 % | 190.5 |
| 1024 | 16 | A least hop of $N/64$ | 27.5 % | 50.9 % | 387.1 |
| 1024 | 192 | A least hop of 1 ms | 2.3 % | 4.2 % | 26.6 |
| 1024 | 1 | The REST interface's extreme | 440 % | 814 % | 6285 |
| 8192 | 256 | The pages' highest overlap | 19.3 % | 37.0 % | 190.5 |
| 8192 | 128 | A least hop of $N/64$ | 38.6 % | 74.0 % | 387.1 |
| 8192 | 192 | A least hop of 1 ms | 25.8 % | 49.4 % | 256.0 |
| 8192 | 1 | The REST interface's extreme | 4946 % | 9477 % | 50 326 |
| 524 288 | 16 384 | The pages' highest overlap | 30.4 % | 64.7 % | 190.5 |
| 524 288 | 8192 | A least hop of $N/64$ | 60.9 % | 129.5 % | 387.1 |
| 524 288 | 192 | A least hop of 1 ms | 2598 % | 5525 % | 16 771 |

![Figure 396](figures/framework_analysis_load.png)

*Figure 396. The share of one core the spectrum takes for eight channels at 192 kHz against the hop, by Eq. 509 with
FFTW, for 1024, 8192 and 524 288 points; the dots mark the pages' highest overlap.*

### 132.3 The cases for a limit, and a worker thread

The cases below can be combined. A and C are limits on the settings, refused (or, if the user prefers, clamped) in the
engine for every client and in the gateway with the reason before the command; D and E keep the commands answered
whatever the settings.

- **A. A least hop in frames, $h \ge N/k$, an overlap of at most $1 - 1/k$.** With $k = 32$ it is the pages' highest
  overlap and no more: it takes nothing the pages offer, bounds the load at the pages' figures of Table 330, the copy at
  190.5 MB/s whatever $N$, and keeps the equivalent count exact. With $k = 64$ it allows twice the load, 60.9 % at
  524 288 points with FFTW and 129.5 % with pocketfft, more than a core. It does not adapt to the computer: a slower one
  near the pages' highest overlap with eight channels at 192 kHz is not protected.
- **B. A least hop in time, $h \ge \tau f_s$.** With $\tau = 1$ ms it caps the transforms at 1000 a second a channel,
  but it does not bound the longest segments (2598 % at 524 288 points) and refuses the pages' 96.875 % at short ones
  (a hop of 32 at 1024 points is below 192). It does not fit alone.
- **C. A refusal above a share $s$ of a core.** The engine knows its own cost $c(N)$, timed when the transform is
  planned, and refuses a setting whose Eq. 509 exceeds $s$, that is a hop below
  $$
  h_{\min} = \frac{C\, f_s\, c(N)}{s} .
  \tag{512}
  $$
  It bounds the load where it matters and adapts to the computer, but the same setting is then accepted on one computer
  and refused on another, or on the same one in a build without FFTW. At $s = 25$ % it refuses the pages' own 96.875 %
  at 524 288 points with eight channels at 192 kHz, since Eq. 512 gives $h \ge 19\,950$, an overlap of at most 96.2 %.
- **D. A time budget for each pass.** The analysis does at most $T$ ms of spectrum work in a pass and leaves the rest
  of its input as a break, counted, published and shown beside the spectrum. Commands are then answered within about
  $T + 2$ ms whatever the settings and the computer; under overload the average takes fewer segments than its overlap
  implies, as after a break, and says so. It changes no setting and protects every computer, at the cost of a count to
  publish and show.
- **E. The analysis on a worker thread of its own, the larger part of C25.** The worker would own the spectrum's state
  and publish its results, as the zoom spectrum's transforms already run on a worker (`zoom.cpp`); a settings change
  would be handed over to it rather than applied in the command. Commands never wait for a transform, but the load is
  not smaller: a setting beyond the computer still loses its input, now on the worker. It is a redesign of the
  spectrum's path, with races between the command and the worker to rule out, and much more work than A to D.

A suggestion, for the user's decision: A with $k = 32$ now, the smallest change, which refuses exactly what the pages
never offer and bounds every figure of Table 330 at the pages' own; D later if a slower computer near the pages'
highest overlap needs it; E only if commands must stay answered under any load.
