r"""The frame-rate benchmark and its changes in the notes: interfaces.md (the gateway's --persist-rate and the beat of
pictures against passes, the engine's 2 ms polls kept on Windows and the pictures' schedule in Section 24.4, the rate
in Section 24.5), performance_review.md (the section "Faster frame rates" with the Windows table and Figure 2, and the
review's item 5 brought up to date). The table is read from TABLE (generated from perf_matrix.py's two summaries).

    python frame_rate_notes.py REPOSITORY_ROOT TABLE"""
import sys
from pathlib import Path

root = Path(sys.argv[1])
table = Path(sys.argv[2]).read_text(encoding="utf-8").strip()


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/interfaces.md", [
("""`gateway.exe [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]`, with `recorder.exe` (Section 15.5) in the same""",
 """`gateway.exe [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]`, with `recorder.exe` (Section 15.5) in the same"""),
("""2000 once 500 more have come, in one move. CivetWeb runs with `tcp_nodelay`, so that a small message goes at once.""",
 """2000 once 500 more have come, in one move. CivetWeb runs with `tcp_nodelay`, so that a small message goes at once.
`--persist-rate` (0.5 to 100, 10 by default) is the number of persistence pictures a second the gateway asks of the
engine (Section 24.5). A page gets at most one scope trace, one spectrum and one picture per pass, so a picture rate
near the pass rate beats against it: on the Windows computer 60 pictures a second arrived as 43 to 54 a second at 60
passes and as 59.6 at 120 (performance_review.md, Faster frame rates). For $N$ pictures a second the passes should be
about $2N$."""),
("""(until its brightest pixel lies below half a step). The encoding costs a square root per pixel: $1600 \\times 800$
pixels of 8 channels at 10 pictures a second would be $10^8$ a second, so the gateway asks for the plot's size rather
than the largest.""",
 """(until its brightest pixel lies below half a step). The encoding costs a square root per pixel: $1600 \\times 800$
pixels of 8 channels at 10 pictures a second would be $10^8$ a second, so the gateway asks for the plot's size rather
than the largest. Each picture is due one interval $1/r$ after the last one was due, $r$ being the rate of code 39, not
one interval after the poll that published it, so that polls coarser than the interval do not stretch it; after a
setting, a clear or a pause in the traces the schedule starts again from the next poll. The engine's main loop polls
every 2 ms, kept to the millisecond on Windows by a high-resolution waitable timer (`plat_sleep_ms_precise`): a plain
sleep there ends on the system timer's 15.625 ms tick, which held the scope's traces to about 64 a second and, with the
schedule restarted at every picture, 30 pictures a second to 22. The encoding reads each channel's buffer of hits twice
(8 bytes per pixel); for $1168 \\times 219$ pixels and two channels it cost the engine about 4 to 5 % of a core at 30
pictures a second, 9 to 12 % at 60 and 21 % at 100 on the Windows computer."""),
("""**Gateway to engine.** One code 39 per distinct level range among the channels (usually one), the last with a new tag.""",
 """**Gateway to engine.** One code 39 per distinct level range among the channels (usually one), the last with a new tag,
at the gateway's `--persist-rate` (10 pictures a second by default)."""),
])

section = """## Faster frame rates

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

TABLE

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
after), so the loop's shorter waits cost no measurable CPU; the pictures cost it about 0.15 to 0.2 % of a core per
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
  to 5 %, the gateway 3 to 4 %.
- 60 passes, 30 pictures a second: scope traces 45 to 50 a second, main thread 33 to 37 %, browser 122 to 134 %, engine
  about 7 %.
- 120 passes, 60 pictures a second: pictures at the display's rate, scope traces about 94 a second (more than a 60 Hz
  display shows), main thread about 61 %, browser about 200 %, engine about 12 %, gateway about 6 %.

On the Linux computer the matrix is not measured yet: it was in use when this was run. What is left on the engine's
side is the same as for the persistence (What is left, above): keeping the brightest pixel up to date as traces are
added would save one of the two passes over the hits per picture, which matters more at high picture rates.

"""
section = section.replace("TABLE", table)

edit("notes/framework/performance_review.md", [
("""5. The engine's control loop sleeps 2 ms between rounds, which is about 15.6 ms on Windows; with a short scope span it
   publishes about 64 traces a second, of which the gateway reads at most one per pass, and it computes the spectrum
   whether anyone views it or not.""",
 """5. The engine's control loop sleeps 2 ms between rounds, which is about 15.6 ms on Windows; with a short scope span it
   publishes about 64 traces a second, of which the gateway reads at most one per pass, and it computes the spectrum
   whether anyone views it or not. The loop now keeps its 2 ms on Windows (Faster frame rates)."""),
("""## Repeating the measurements
""", section + """## Repeating the measurements
"""),
])
