"""Adds "The server end and slow links" to performance_review.md, before "Repeating the measurements": the engine's and
the gateway's processor time with no page and with the main page, before and after the server-end changes
(server_perf_record.sh), the main page over a throttled link (perf_profile.py --link-kbps), the spectrogram rows' lag
on a slow reader (slow_link_lag.py, Figure 5) and the decisions left open; and one sentence with the measured lag in
interfaces.md Section 8.11. Refuses when the section is present. Run from the repository root:

    python notes/framework/scripts_archive/perf/slow_link_section.py"""
from pathlib import Path

ROOT = Path.cwd()

SECTION = r"""## The server end and slow links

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
- **The state and the readout ahead of the frames.** They are small text messages that now wait behind a spectrum of
  33 kB in the line; sending them first would make the readout current on a slow link at the cost of the frames' turn.
- **A slow page's frame rate set by the gateway.** The gateway knows how fast each page drains its queue and could
  lower that page's rate for the newest-only frames and the gathered rows, as the page's own Display setting does by
  hand now (Section 9.7).

"""

p = ROOT / "notes/framework/performance_review.md"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
if "## The server end and slow links" in s:
    raise SystemExit("the section is present")
anchor = "## Repeating the measurements\n"
assert s.count(anchor) == 1
s = s.replace(anchor, SECTION + anchor)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", p.relative_to(ROOT))

q = ROOT / "notes/framework/interfaces.md"
raw = q.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = """On a slow link the time series reach the page as late as the budget takes to
drain: 2 MiB at half of 3 Mbit/s (the lanes' turns) is 11 s, and the rows beyond that are dropped."""
b = """On a slow link the time series reach the page as late as the budget takes to
drain: 2 MiB at half of 3 Mbit/s (the lanes' turns) is 11 s, and the rows beyond that are dropped. Measured with a
page that reads at a fixed rate (performance_review.md, The server end and slow links): the spectrogram's rows 14 to
15 s late at 2 Mbit/s, and 48 s late and still rising after a minute at 0.5 Mbit/s."""
assert s.count(a) == 1, s.count(a)
s = s.replace(a, b)
q.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", q.relative_to(ROOT))
