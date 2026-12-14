"""Adds plan Section 74 (the slip test's openings of 500 s under Linux and the lattice of 11.5 s their later slips lie on)
after Section 73, which follows the plan's references, and the archive rows of its scripts.

    python notes_slip_lattice.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

SECTION = r"""## 74. Openings of 500 s: the later slips come on a lattice of 11.5 s after the streams start

Section 70.4 left open whether the E2x2's slips stop some minutes after the streams open, since the 2.15 h lock-in
record of Section 67 held none, and proposed openings much longer than 100 s to tell. The user started such a run on
the Linux computer: openings of 500 s, set for 3000 of them. This section reads its first 58 openings, which show that
the slips do not stop within 500 s and that every slip after the first 10 s comes at one of a fixed set of times after
the streams start, spaced 11.5 s apart.

### 74.1 Fifty-eight openings of 500 s: 54 slipped, and the rate does not fall toward zero

The test ran with its defaults (Section 70.1) except `--seconds 500` and `--openings 3000`: the E2x2 in exclusive mode
at 192 kHz, 1 kHz at $-10$ dBFS on outputs 1 and 3, inputs 1 to 3 recorded, each opening recorded from 0.52 to 0.58 s
after the streams started to 500.6 s. The results carry no label, so the power supply, the cable and the port are not
recorded with them. The 58 openings started between 01:41 and 10:01 on 14 December 2026. The results file as copied
while the run went on, the output of Section 70.4's analysis on it and that of the lattice analysis below are in
`research_records/e2x2_link/slip_test/linux_500s/`; `scripts_archive/e2x2_rate/slip_lattice.py` produces the numbers
of this section and `scripts_archive/e2x2_rate/fig_slip_lattice.py` draws Figure 175.

Fifty-four of the 58 openings slipped, 93 % (Clopper and Pearson's 95 % interval 83 to 98 %), with 85 events in all
(Table 151). The test lists 87 steps: at 140.90 s of opening 28 and at 394.83 s of opening 52 it lists a step of
$-97$ frames on one input and one of $+95$ frames on the other two. These are one event each, of 96 frames: at 1 kHz
and 192 kHz a step of half the tone's period, 96 frames, turns the phase by $\pi$, which reads with either sign
(Section 70.3), and the test merges steps across inputs only when their sizes are equal. The analysis here merges
steps within 0.1 s whose sizes agree modulo the period of 192 frames. The events had sizes of about two packets (46 to
50 frames, 80 events), three packets (71 or 72 frames, 3 events) and four packets (96 frames, 2 events), and every one
came with a run of exact zeros on the digital loop.

*Table 151. The slip test on the E2x2 at 192 kHz under Linux: the openings of 500 s against Section 70.4's openings of
100 s (both power settings pooled); intervals are Clopper and Pearson's 95 % intervals for shares and Garwood's for
rates.*

| Quantity | Openings of 500 s | Openings of 100 s (Section 70.4) |
|---|---|---|
| Openings | 58 | 23 |
| Openings that slipped | 54, 93 % (83 to 98 %) | 20, 87 % (66 to 97 %) |
| Events | 85 | 26 |
| Openings with 0, 1, 2, 3 events | 4, 27, 23, 4 | 3, 14, 6, 0 |
| Openings that slipped before 2 s | 18 of 58 | 8 of 23 (Fisher's $p = 0.80$) |
| Openings that slipped before 20 s | 29 of 58 | 15 of 23 (Fisher's $p = 0.32$) |
| Events per second from 20 to 100 s | 12 in 4640 s, 0.0026 | 10 in 1840 s, 0.0054 (conditional binomial $p = 0.096$) |
| Events per second from 20 s to the end | 56 in 27 873 s, 0.0020 (0.0015 to 0.0026) | 0.0054 (0.0026 to 0.0099) |

The early slips look as they did in the openings of 100 s: 29 of the 85 events came before 10 s, 18 of them before
2 s (Table 152). Between 10 and 20 s none came in 580 opening-seconds. From 20 s on the events came at
$56 / 27\,873\ \mathrm{s} = 0.0020$ per s, and the rate from 100 s to the end, 44 in 23 233 s, does not differ from
that between 20 and 100 s, 12 in 4640 s (conditional binomial $p = 0.37$). The slips therefore do not stop after a few
minutes. At that rate Section 67's record of 7735 s would have held $0.0020 \times 7735 = 15.5$ slips (11.7 to 20.2 at
the ends of the interval), and none came; the chance of none at the interval's lower end is
$e^{-11.7} = 8 \times 10^{-6}$. That record differed from these openings in something other than its length, as
Section 70.4 left as the second possibility: it was started from the program's pages, with the engine's settings and
the conditions on the USB link of that day.

*Table 152. The events of the 58 openings of 500 s per second of recording, in spans after the streams started.*

| Span after the streams started (s) | Events | Opening-seconds recorded | Events per second |
|---|---|---|---|
| 0.5 to 2 | 18 | 83.5 | 0.216 |
| 2 to 5 | 8 | 174 | 0.046 |
| 5 to 10 | 3 | 290 | 0.010 |
| 10 to 20 | 0 | 580 | 0 |
| 20 to 50 | 9 | 1740 | 0.0052 |
| 50 to 100 | 3 | 2900 | 0.0010 |
| 100 to 200 | 15 | 5800 | 0.0026 |
| 200 to 300 | 12 | 5800 | 0.0021 |
| 300 to 400 | 10 | 5800 | 0.0017 |
| 400 to 500.6 | 7 | 5832.5 | 0.0012 |

### 74.2 Every slip after the first 10 s lies within 2.2 s of a lattice point 11.5 s apart

The times of the later slips repeat from opening to opening: 49.4 s in openings 1 and 2, 186.5 to 186.8 s in openings
3, 9, 25 and 40, 232.6 to 233.0 s in openings 5, 20, 22 and 35. A test for such a pattern that assumes no period
in advance scans the period $T$ and measures, for the $N$ event times $t_j$ after 10 s, how well they line up:

$$
R(T) = \frac{1}{N} \left| \sum_{j=1}^{N} e^{\,2\pi i\, t_j / T} \right| , \tag{263}
$$

the Rayleigh statistic, which is 1 when every time lies on one lattice of period $T$ and about $1/\sqrt{N}$ for times
at random. Scanned from 5 to 80 s in steps of 5 ms, the 56 later events give their largest $R = 0.920$ at
$T = 11.510$ s, against $1/\sqrt{56} = 0.134$ for times at random; the next peaks, at 5.755 s ($R = 0.717$), 7.670 s
(0.593) and 23.025 s (0.545), are the harmonics and the subharmonic of the same period. Two thousand sets of 56 times
drawn uniformly over the openings' recorded spans after 10 s, each scanned the same way, reached at most
$R = 0.466$ (99th percentile 0.424), so the lattice is not a chance alignment of the scan.

Each event's nearest lattice point $k$ and a least-squares fit of the times then give

$$
t_k = t_0 + k\,T , \qquad t_0 = 3.16 \pm 0.20\ \mathrm{s} , \quad T = 11.5074 \pm 0.0086\ \mathrm{s} , \tag{264}
$$

with one standard error, $k$ from 2 to 42, residuals of 0.75 s rms and at most 2.19 s, and no trend of the residuals
with $k$. Folded on the lattice, all 56 later events lie within $\pm 0.2$ of a period of a lattice point, and 48 within
$\pm 0.1$ (Figure 175). The slip does not come at every lattice point: an opening of 500 s passes 43 of them and had at
most two later slips. The early slips, from 0.59 to 6.92 s, spread around $k = 0$ at 3.16 s rather than lying on it,
and the point $k = 1$, at 14.67 s, had no slip in 58 openings.

![Figure 175](figures/framework_e2x2_slip_lattice.png)

*Figure 175. The 58 openings of 500 s of the slip test on the E2x2 at 192 kHz under Linux (Section 74). Top, one row per
opening in the order run, a marker at each slip against the time after the streams started, with the lattice
$t_0 + k\,T$ of Eq. (264) as thin dashed lines; every opening was recorded from about 0.55 to 500.6 s, and the first
10 s (shaded) are not fitted. Bottom left, the 56 slips after 10 s folded on the lattice: their residual from the
nearest lattice point in fractions of the period, against the count per bin that times at random would give. Bottom
right, the fit. Script: `scripts_archive/e2x2_rate/fig_slip_lattice.py`; data:
`research_records/e2x2_link/slip_test/linux_500s/`.*

The lattice also holds for the openings that did not enter the fit (Table 153). Placed on Eq. (264), 11 of the 12 later
slips of Section 70.4's openings of 100 s, recorded the evening before, lie within 2.19 s of a lattice point, which a
time at random does with the chance $2 \times 2.19 / 11.5074 = 0.38$; 11 or more of 12 so near has the chance
$2 \times 10^{-4}$. The twelfth, at 10.10 s, is one of the early kind. Under Windows (Section 72), four steps came
after 10 s, and three of them lie within 0.75 s, the fit's rms residual, of a lattice point: $+24$ frames at 72.40 s
($k = 6$, $+0.20$ s), $-2$ frames at 15.33 s ($k = 1$, $+0.66$ s) and $-2$ frames at 26.85 s ($k = 2$, $+0.68$ s). A
time at random lies so near with the chance $2 \times 0.75 / 11.5074 = 0.13$, and three or more of four with the
chance 0.008. The fourth, $-47$ frames at 55.77 s, ends an opening whose recording stopped after 55 s, so it may mark
the end of the stream rather than a slip; a further step, $+2$ frames at 9.62 s, lies among the early times.

*Table 153. The slips of other openings placed on the lattice of Eq. (264), fitted to the openings of 500 s only.*

| Openings | Slips after 10 s | Within 0.75 s (rms) | Within 2.19 s (largest residual) | Chance of so many so near at random |
|---|---|---|---|---|
| Linux, openings of 100 s (Section 70.4) | 12 | 6 | 11 | $2 \times 10^{-3}$ (0.75 s); $2 \times 10^{-4}$ (2.19 s) |
| Windows (Section 72), including one step that ends a recording cut short | 4 | 3 | 3 | 0.008 (0.75 s); 0.16 (2.19 s) |

The lattice's origin is therefore the start of the streams, the same within about a second in every opening, in the
runs of the evening of 13 December and of the night after, and under both systems, while the Windows steps are smaller
and of either sign, unlike Linux's slips of two or more packets.

### 74.3 What could set a period of 11.5 s, and how to test it

None of the periods the notes list for the host's side is near 11.5 s: the engine's ALSA periods are 10 ms and its
playback queue 100 ms, the driver's transfers 1 ms (Section 72.5). A period that restarts with the streams and is the
same under both systems points at a relation of two clocks that the stream start sets to the same phase each time.
One candidate, which this section infers and has not measured, is the device's sample clock against the bus's
microframes of 125 µs. If the two differ by the fraction $\delta$, their relative position moves by one whole packet of
$N_\mathrm{packet}$ frames (Eq. 253) in

$$
T = \frac{N_\mathrm{packet}}{\delta\, f_s} = \frac{125\ \mu\mathrm{s}}{\delta} , \tag{265}
$$

since $N_\mathrm{packet} = f_s \times 125\ \mu\mathrm{s}$. With $T = 11.5074$ s from Eq. (264),
$\delta = 125 \times 10^{-6}\ \mathrm{s} / 11.5074\ \mathrm{s} = 1.09 \times 10^{-5}$, 10.9 ppm. If the device's
clock runs slow by $\delta$, it sends one packet of 23 frames instead of 24 each time it has fallen a frame behind,
so the capture of Section 69.5 measures $\delta$ independently:

$$
\delta = \frac{n_{23}}{24\, n_\mathrm{packets}} , \tag{266}
$$

with $n_{23}$ the packets of 23 frames among the $n_\mathrm{packets}$ packets captured. That capture, of 35.13 s on
13 December, held $n_{23} = 62$ among $n_\mathrm{packets} = 281\,056$ OUT packets, so
$\delta = 62 / (24 \times 281\,056) = 9.19 \times 10^{-6}$, 9.2 ppm, which by Eq. (265) gives
$T = 125 \times 10^{-6} / 9.19 \times 10^{-6} = 13.6$ s. The two differ by 18 %, about 1.7 ppm of clock offset,
which a crystal's change with temperature between two days can make but which this comparison does not settle. The
mechanism would be a window of the device's playback FIFO (Section 72.5): once per period the host's packet arrives at
the same place in the device's own packet cycle, where a late arrival can leave the FIFO empty.

The candidate makes predictions that can be checked, and which to check is the user's choice:

- By Eq. (265) the period does not depend on the rate: openings at 48 kHz would slip on a lattice of the same period,
  11.5 s, if the device's clock offset is unchanged, while a cause tied to frames rather than to time would scale it.
- A USB recording during an opening of 500 s (Section 69.5's tools) gives the packets of 23 frames per second, and
  with it $\delta$ and the period by Eqs. (265) and (266), on the same day as the slips; the moments of the slips
  against the phase of the 23-frame packets show whether a slip comes at a fixed point of that cycle.
- The lattice's origin, 3.16 s, and its sameness from opening to opening say that each stream start sets the phase;
  openings with the playback started at a delayed, random moment after the capture would move the lattice if the
  playback's start sets it.
- The test lists a step of half the tone's period as two steps of opposite sign; merging steps whose sizes agree modulo
  the period, as `slip_lattice.py` does, would count it once.

### 74.4 What the 58 openings cannot tell yet

- The run continues; the scripts above read the whole results file again when it is copied from the Linux computer.
- The conditions are not recorded with the results: if the power supply, the cable or the port changed during the
  run, a label per condition (Section 70.2) would keep them apart.
- Whether a slip at a lattice point is more likely early in the opening or late cannot be told from one or two later
  slips per opening; the 43 lattice points an opening passes give a probability of a slip per point of about
  $56 / (58 \times 43) = 0.022$ on average.

"""

ROWS = (
    "| `e2x2_rate/slip_lattice.py` | The slip test's openings of 500 s read statically (plan Section 74): events merged "
    "across inputs when their sizes agree modulo the tone's period, sizes, events per second in spans, the comparison "
    "with Section 70.4's openings of 100 s (Fisher, conditional binomial), the scan of the Rayleigh statistic over the "
    "period with its Monte Carlo significance, the least-squares lattice and every event's residual, and the events of "
    "other results files placed on the lattice with the chance of so many so near. Arguments: the results file, "
    "`--linux100 FILE`, `--windows FILE` (each repeatable), `--tmin`, `--trials`, `--json OUT`. | "
    "`../research_records/e2x2_link/slip_test/linux_500s/lattice.txt` and `lattice.json` (plan Tables 151 to 153, "
    "Eqs. 263 and 264) |\n"
    "| `e2x2_rate/fig_slip_lattice.py` | Figure 175 of plan Section 74: one row per opening of 500 s with its slips and "
    "the lattice of Eq. 264, and the later slips folded on the lattice. Arguments: the results file and `lattice.json`. "
    "| `framework_e2x2_slip_lattice` |\n"
    "| `e2x2_rate/notes_slip_lattice.py` | Adds plan Section 74 and these rows. Argument: the repository's root. | "
    "Historical |\n")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    if "\n## 74. " in p:
        sys.exit("Section 74 is already there")
    start = p.index("\n## 73. ")
    # Section 73 follows the references; Section 74 goes before any later section heading, else at the end.
    nxt = p.find("\n## ", start + 1)
    if nxt < 0:
        p = p.rstrip("\n") + "\n\n"
        ref = len(p)
    else:
        ref = nxt + 1
    anchor = "| `e2x2_rate/notes_slip_win_exclusive.py` |"
    if a.count(anchor) != 1:
        sys.exit("archive anchor not found once")
    i = a.index(anchor)
    j = a.index("\n", i) + 1
    body = SECTION if ref < len(p) else SECTION.rstrip("\n") + "\n"
    plan.write_text(p[:ref] + body + p[ref:], encoding="utf-8", newline="\n")
    archive.write_text(a[:j] + ROWS + a[j:], encoding="utf-8", newline="\n")
    print("Section 74 added before line", p[:ref].count("\n") + 1, "; archive rows added")


if __name__ == "__main__":
    main()
