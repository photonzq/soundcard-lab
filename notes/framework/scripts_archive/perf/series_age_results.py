r"""performance_review.md and interfaces.md after the time series' age limit (--series-age 2) and the socket's cap on
unsent bytes (--tcp-unsent 131072): the review's slow-link part explains the lag by both buffers it was measured in
(the kernel's send buffer and the gateway's queue), gets the subsection "The age limit and the socket's cap" with
the measurements of the three cases and the lag left, Figure 5's new caption, and the decisions left; Section 8.11 of
interfaces.md gets the socket's cap. Run once from the repository's root:

    python notes/framework/scripts_archive/perf/series_age_results.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: {s.count(a)} matches for:\n{a[:200]}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/performance_review.md", [
    (r"""time (Figure 5).

![Figure 5](figures/performance_slow_link_lag.png)

Figure 5. The lag of the spectrogram's rows at a page that reads at 2 Mbit/s (blue) and at 0.5 Mbit/s (red), largest
in each window of about 5 s, the band from the smallest; dashed, the time the 2 MiB budget takes to drain at half the
link's rate.

A time series waits as long as its share of the link takes to carry the budget. The writer takes the line and the
time series' lane in turn, so the time series get about half of the link's rate $r$, and a budget of $B = 2$ MiB
drains in

$$T = \frac{8B}{r/2} = \frac{8\ \mathrm{bit/B} \times 2\,097\,152\ \mathrm{B}}{0.5 \times 2 \times 10^{6}\ \mathrm{bit/s}} = 16.8\ \mathrm{s}$$

at 2 Mbit/s, and in 67 s at 0.5 Mbit/s. At 2 Mbit/s the lag rose for 25 s and then held at 14.1 to 15.4 s, with the
gateway dropping rows (its queue reports counted 454 spectrogram messages dropped in the minute). At 0.5 Mbit/s it rose
throughout and reached 48 s at the end of the minute; the budget had just filled (the first report came at 55 s), so
it would have gone on towards about 67 s. The queue thus bounds what a slow page costs the gateway in memory and
drops what it cannot carry, but on a slow link the time series reach the page as late as the budget takes to drain;
only the newest-only frames stay current. The lock-in stream and the meters are time series as well; they are small
(the lock-in's 6.4 kB/s at 100 Sa/s), and they lag only while the spectrogram's rows fill the budget.

### What is left for a decision

- **An age limit for the time series.** A time-series message that has waited longer than $A$ seconds could be
  dropped as well, so that a slow page sees gaps instead of a growing delay. With $A = 1$ s, a LAN connection that
  pauses for more than a second (a resent packet, a Wi-Fi radio) loses rows, and a slow page's rows are at most about
  a second late. With $A = 2$ s, the same as what the budget holds at the main page's full rate on a LAN. With $A = 5$
  s, a pause of the Wi-Fi of a few seconds loses nothing, and the rows on a slow link are up to 5 s late. Without a
  limit, as now, 15 s at 2 Mbit/s and about a minute at 0.5 Mbit/s.
- **The state and the readout ahead of the frames.**""",
     r"""time (Figure 5).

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

- **The state and the readout ahead of the frames.**"""),
])

edit("notes/framework/interfaces.md", [
    ("""next message, and when the queue's service runs; such drops are reported and marked as those beyond the budget (the
report, below; the break flag of the next rows). A page on a slow link then sees gaps instead of a growing delay, while
on a LAN a pause of the link shorter than the limit loses nothing. Newest-only and must-deliver messages are never
dropped for their age.
""", """next message, and when the queue's service runs; such drops are reported and marked as those beyond the budget (the
report, below; the break flag of the next rows). A page on a slow link then sees gaps instead of a growing delay, while
on a LAN a pause of the link shorter than the limit loses nothing. Newest-only and must-deliver messages are never
dropped for their age.

**The socket's cap.** The writer counts a message as sent once the operating system has taken it, and Linux takes
megabytes for a slow page (2.5 MB unsent for a page reading at 0.5 Mbit/s, 40 s of delay that no limit in the gateway
reached). A page's socket therefore holds at most 131072 bytes unsent, the gateway's option `--tcp-unsent` (bytes, 0
for the system's own, at most 16777216; the user's choice), passed to CivetWeb's local option `tcp_notsent_lowat`
(gateway/README.md, "CivetWeb"): TCP_NOTSENT_LOWAT on Linux and macOS, which leaves the bytes in flight free, so that
a fast link is not slowed; the send buffer's size on Windows. The backlog of a slow page then stays in its queue, where
the age limit and the budget act. Measured with both (performance_review.md, The server end and slow links): the
spectrogram's rows 2.7 to 3.2 s late at 2 Mbit/s and 5.0 to 6.7 s at 0.5 Mbit/s, level, instead of 14 to 15 s and
48 s and rising.
"""),
])
