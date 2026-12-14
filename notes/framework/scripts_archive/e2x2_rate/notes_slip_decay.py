"""Adds plan Section 74.7 (the openings of 1200 s: the lattice holds to 1100 s, and the slips thin out with a time
constant of about 7 minutes, which makes Section 67's record without a slip unsurprising) at the end of Section 74,
a sentence in Sections 74.1 and 74.5 that points to it, and the archive rows of its scripts.

    python notes_slip_decay.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END = """Under Windows in shared mode, 43 of 46 openings were free from 3 to 60 s; the three exceptions were steps of $+2$ and
$-2$ frames at 9.62, 15.33 and 26.85 s, none of a packet's size.
"""

P741_OLD = r"""that between 20 and 100 s, 12 in 4640 s (conditional binomial $p = 0.37$). The slips therefore do not stop after a few
minutes. At that rate Section 67's record of 7735 s would have held $0.0020 \times 7735 = 15.5$ slips (11.7 to 20.2 at
"""
P741_NEW = r"""that between 20 and 100 s, 12 in 4640 s (conditional binomial $p = 0.37$). The slips therefore do not stop after a few
minutes. (Openings of 1200 s later showed them thinning out beyond about 500 s, Section 74.7, which changes the
comparison with Section 67's record that follows.) At that rate Section 67's record of 7735 s would have held
$0.0020 \times 7735 = 15.5$ slips (11.7 to 20.2 at
"""

P745_OLD = """At the rate of Section 74.1 the 7735 s of Section 67's record would have held about 15 slips, and it held none, so
that run differed from the slip test's openings in something the device sees. What the record and the Linux computer
still show narrows it down.
"""
P745_NEW = P745_OLD + """(Section 74.7 finds that the slips thin out with a time constant of about 7 minutes, at which rate the record would
have held about one slip; the differences below are then not needed to explain the record, though they remain
differences between the two ways of opening the device.)
"""

SECTION = r"""
### 74.7 Openings of 1200 s: the lattice holds to 1100 s, and the slips thin out with a time constant of about 7 min

The user stopped the run of 500 s after 64 openings (01:41 to 10:53 on 14 December) and started one of 1200 s with the
same settings, whose first 19 openings (11:43 to 18:10) this section reads; that run continues. The six last openings of
500 s change nothing in Sections 74.1 to 74.6: 60 of the 64 slipped, with 94 events, 0.0020 per s from 20 s on, and the
lattice fitted to all 64 has $T = 11.5022 \pm 0.0085$ s ($R = 0.914$). The results files are in
`research_records/e2x2_link/slip_test/linux_500s/slip_results_all64.jsonl` and
`research_records/e2x2_link/slip_test/linux_1200s/`, with the outputs of `slip_lattice.py`,
`slip_records_analysis.py`, `slip_window_free.py` and `scripts_archive/e2x2_rate/slip_runs_compare.py`, which compares
the two runs and fits the decay below; `scripts_archive/e2x2_rate/fig_slip_decay.py` draws Figure 176.

*Table 155. The slip test on the E2x2 at 192 kHz under Linux, the openings of 500 s against those of 1200 s, both with
the test's defaults; intervals are Clopper and Pearson's for shares and Garwood's for rates.*

| Quantity | Openings of 500 s | Openings of 1200 s |
|---|---|---|
| Openings, times run | 64, 01:41 to 10:53 | 19, 11:43 to 18:10 |
| Openings that slipped | 60 | 19 (82 to 100 %) |
| Events, of two packets and of three or four | 94; 89 and 5 | 27; 26 and 1 |
| Openings that slipped before 2 s | 19 of 64 | 1 of 19 (Fisher's $p = 0.033$) |
| Openings that slipped before 10 s | 31 of 64 | 5 of 19 ($p = 0.12$) |
| Events per second, 20 to 500 s | 0.00202 (62 in 30 756 s) | 0.00175 (16 in 9120 s; $p = 0.69$) |
| Events per second, 500 s to the end | not recorded | 0.00038 (0.00012 to 0.00088; 5 in 13 311 s) |
| Lattice fitted to the run alone | $T = 11.5022 \pm 0.0085$ s, $t_0 = 3.25$ s | $T = 11.4844 \pm 0.0081$ s, $t_0 = 3.67$ s |

The lattice holds over the longer openings. Fitted to the 22 events after 10 s of the openings of 1200 s alone, the
scan of Eq. (263) peaks at $R = 0.879$, where 2000 sets of random times reached at most 0.790 (99th percentile 0.674),
and the least-squares lattice runs to $k = 96$, 1106 s, with residuals of 0.93 s rms. Its period differs from the
500 s run's by $0.018 \pm 0.012$ s, 1.5 standard errors, and all 63 later events of the 500 s run lie within 2.44 s of
its lattice points, which times at random would do with the chance $4 \times 10^{-24}$.

Where both runs recorded, they slipped at the same rate: from 20 to 500 s, 0.00202 and 0.00175 per s (conditional
binomial $p = 0.69$). Beyond 500 s the openings of 1200 s slipped much less often, 5 times in 13 311 s against 16 in
9120 s before ($p = 0.0013$), and the 500 s run already thinned from 0.0026 per s between 100 and 200 s to 0.0012
between 400 and 500 s (Table 152). A rate that decays with the time after the streams started,

$$
\lambda(t) = \lambda_0 \, e^{-t/\tau} , \tag{268}
$$

fitted by maximum likelihood to the 83 events after 20 s of both runs, each opening contributing its recorded span,
gives $\tau = 415$ s (95 % interval from the profile likelihood 283 to 713 s) and
$\lambda_0 = 3.40 \times 10^{-3}$ per s, and describes the events far better than a constant rate (likelihood ratio
26.1, $p = 3 \times 10^{-7}$; Figure 176).

![Figure 176](figures/framework_e2x2_slip_decay.png)

*Figure 176. Slips per second of the slip test on the E2x2 at 192 kHz under Linux, in spans after the streams started,
for the 64 openings of 500 s and the 19 of 1200 s (Section 74.7), each with Garwood's 95 % interval, and the decaying
rate of Eq. (268) fitted to both. A span is drawn for a run only where its openings recorded nearly all of it. Script:
`scripts_archive/e2x2_rate/fig_slip_decay.py`; data: `research_records/e2x2_link/slip_test/`.*

At this rate Section 67's record, from $t_a = 237.6$ s to $t_b = 7972.1$ s of its stream, would have held

$$
\mu = \int_{t_a}^{t_b} \lambda(t)\, dt = \lambda_0 \tau \left( e^{-t_a/\tau} - e^{-t_b/\tau} \right) , \tag{269}
$$

$\mu = 3.40 \times 10^{-3} \times 415 \times (e^{-237.6/415} - e^{-7972.1/415}) = 1.411 \times (0.564 - 0) = 0.80$
slips, and none with the chance $e^{-0.80} = 0.45$, between 0.27 and 0.58 over $\tau$'s interval. This assumes that
the decay continues past the 1200 s observed; the rate after 500 s alone, carried on unchanged, gives 3.3 slips and a
chance of none of 0.04, or 0.31 at the ends of its interval. Either way the record without a slip is no longer
surprising: it began about four minutes after the streams opened and ran almost entirely in the quiet part of an
opening. This replaces the conclusion of Section 74.1, drawn from openings of 500 s under a constant rate, that the
record differed from the openings in something other than its length. Section 74.5's differences between the two ways
of opening the device remain, but are not needed to explain the record.

The two runs differ at the start: one opening of 1200 s in 19 slipped before 2 s, against 19 of 64 in the night's run
($p = 0.033$), although they agree later. The results carry no label, so whether the conditions changed between the
runs, the night and the afternoon of the same day, is not recorded. From 7 s to the end of the recording no opening of
1200 s was free of slips (0 of 19, interval 0 to 18 %), and from 7 to 600 s one of 19 was; a measurement that needs a
fixed alignment for longer than a few minutes, soon after the streams open, therefore has to expect a slip, while one
that starts 15 minutes after the streams opened meets about $\lambda(900\ \mathrm{s}) \times 3600\ \mathrm{s} =
3.40 \times 10^{-3} \times e^{-900/415} \times 3600 = 1.4$ slips in the following hour, and fewer later if the decay
continues.
"""

ROWS = (
    "| `e2x2_rate/slip_runs_compare.py` | Two runs of the slip test compared (plan Section 74.7): the share that slipped "
    "before 2 and 10 s (Fisher), the rates in the spans both recorded and, in the longer run, before and after a split "
    "time (conditional binomial, Garwood's intervals), Section 67's record at those rates, and the decaying rate of "
    "Eq. 268 fitted by maximum likelihood to both runs with its profile interval, the test against a constant rate and "
    "Eq. 269 for the record. Arguments: `SHORT=FILE LONG=FILE`, `--split`, `--from`, `--json OUT`. | "
    "`../research_records/e2x2_link/slip_test/linux_1200s/compare_500s.txt` and `decay_fit.json` (plan Table 155) |\n"
    "| `e2x2_rate/fig_slip_decay.py` | Figure 176 of plan Section 74.7: slips per second in spans for the openings of "
    "500 s and of 1200 s with Garwood's intervals, and the fitted decay. Arguments: the two results files and "
    "`decay_fit.json`. | `framework_e2x2_slip_decay` |\n"
    "| `e2x2_rate/notes_slip_decay.py` | Adds plan Section 74.7, the sentences in Sections 74.1 and 74.5 that point to "
    "it, and these rows. Argument: the repository's root. | Historical |\n")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    if "### 74.7 " in p:
        sys.exit("Section 74.7 is already there")
    for what, old in (("Section 74.6's end", END), ("Section 74.1", P741_OLD), ("Section 74.5", P745_OLD)):
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    row_anchor = "| `e2x2_rate/notes_slip_window_free.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    p = p.replace(P741_OLD, P741_NEW).replace(P745_OLD, P745_NEW)
    i = p.index(END) + len(END)
    p = p[:i] + SECTION + p[i:]
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline="\n")
    archive.write_text(a[:j] + ROWS + a[j:], encoding="utf-8", newline="\n")
    print("Section 74.7 added, Sections 74.1 and 74.5 point to it; archive rows added")


if __name__ == "__main__":
    main()
