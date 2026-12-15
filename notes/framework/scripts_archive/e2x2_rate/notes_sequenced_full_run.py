"""Brings in all 8 openings of the sequenced start's run: rewrites the results of plan Section 75.13 (Table 167 with the
first events, the tests against the flag and the control, Eq. 275 at Table 166's last fit, the slips of the first
seconds, the lattice in brief, the kernel's lines of every opening), adds Section 74.9 (the openings added to the decay,
a new last row of Table 166, and to the lattice, a new row of Table 154, with the run's own scan; the slips of the first
seconds through the two days) and a pointer to it at the end of Section 74.8, writes Figure 185's caption for the
control and the sequenced start, and updates the archive rows of slip_sequenced_compare.py, fig_slip_playback_first.py
and the run's records, adding this script's row.

    python notes_sequenced_full_run.py REPO_ROOT

Section 75.13 must be as notes_sequenced_start_reverted.py wrote it and every anchor must occur exactly once; the script
stops without writing anything otherwise. The plan and the archive index keep their own line endings (CRLF in a Windows
checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_sequenced_start_reverted as prev  # noqa: E402  the texts it wrote, as the anchors here

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

OLD_RESULTS = prev.NEW[prev.NEW.index("The user ran the slip test with the sequenced start"):]

NEW_RESULTS = r"""The user ran the slip test with the sequenced start and the kernel's flag cleared, 8 openings of 500 s at 192 kHz as in
the control, from 00:38 to 01:48, starting 79 minutes after the control ended. The user decided to revert the change
after the first two openings; the run went on to its end, and Table 167 gives all 8 beside the evening's two runs, as
`scripts_archive/e2x2_rate/slip_sequenced_compare.py` reads them (outputs and data in
`research_records/e2x2_link/slip_test/linux_sequenced/`). Figure 185 shows them beside the other runs, and Section 74.9
adds them to the decay and the lattice.

*Table 167. The slip test on the E2x2 at 192 kHz under Linux, openings of 500 s on the evening of 14 December and in the
night that followed, with the kernel's playback-first flag set or cleared and the engine starting both streams together
or the capture first. Events are merged across inputs; those from 20 s on are counted with the opening-seconds they
came in. The times are those at which the first and the last opening started.*

| Run | Kernel's flag | Engine's start | Openings that slipped | Events | Events from 20 s on, in opening-seconds | First event before 2 s | First event before 10 s |
|---|---|---|---|---|---|---|---|
| The flag's (Section 75.11), 20:17 to 21:18 | Set | Together | 0 of 8 | 0 | 0 in 3844 | 0 | 0 |
| The control (Section 75.12), 22:08 to 23:11 | Cleared | Together | 8 of 8 | 11 | 10 in 3844 | 0 | 0 |
| The sequenced start, 00:38 to 01:40 | Cleared | Capture first | 8 of 8 | 15 | 9 in 3845 | 2 | 5 |

**The sequenced start slipped as the control did.** All 8 openings slipped, with 15 events: 13 steps of about two
packets (46 to 51 frames), one of three and one of four, each with a run of zeros as long as the step on all three
inputs, and none with an event of the engine's own, as in the control. Against the flag's run, 8 of 8 openings against
0 of 8 would come from equal shares with the chance (Fisher's exact test, one-sided as for the control in Section 75.12)

$$
p = \frac{\binom{8}{8}\binom{8}{0}}{\binom{16}{8}} = \frac{1}{12\,870} = 7.8 \times 10^{-5} ,
$$

and from 20 s on the two runs recorded the same opening-seconds, 3845 and 3844, with 9 events against none, which equal
rates would give with the chance $0.5^9 = 0.0020$. Against the control the sequenced start does not differ, 8 of 8
openings against 8 of 8 ($p = 1$). At the decaying rate of Eq. (274) as Table 166's last row fits it,
$\lambda_0 = 3.773 \times 10^{-3}$ per s and $\tau = 366.4$ s, Eq. (275) gives for one opening from $t_a = 20$ s to its
end at $t_b = 500.6$ s

$$
\mu = 3.773 \times 10^{-3} \times 366.4 \times \left( e^{-20/366.4} - e^{-500.6/366.4} \right)
    = 1.3824 \times (0.9469 - 0.2551) = 0.956 ,
$$

and $8 \times 0.956 = 7.65$ for the eight. Nine events or more come with the Poisson chance 0.36; from 20 to 100 s the
run had 1 event against 2.05, and from 100 s on 8 against 5.60. The sequenced start slipped at the rate of the openings
without the flag.

**Its first seconds slipped as in the night before.** Five of the 8 openings slipped within 10 s, at 0.96, 1.85, 2.85,
3.93 and 7.91 s, two of them within 2 s, where none of the evening's 16 openings had, with the flag or without it. That
the 5 openings of the 24 whose first event came so early all lie among the sequenced start's 8 has the chance

$$
p = \frac{\binom{8}{5}\binom{16}{0}}{\binom{24}{5}} = \frac{56}{42\,504} = 0.0013 ,
$$

the two-sided value too, since every other table with these margins is more likely; within 2 s, 2 of 8 against none of
16 give $p = 0.10$. Against the night of 13 to 14 December, when 31 of 64 openings slipped within 10 s and 19 within
2 s (Table 163), the sequenced start does not differ ($p = 0.71$ and $p = 1$). The run came at night like that one, and
no run with both streams started together was made in the same night, so these openings cannot tell whether the
capture-first start or the hour brought the slips of the first seconds back (Section 74.9).

The later events lie on the lattice of Section 74.2: placed on Eq. (270), fitted a day earlier, 6 of the 10 after 10 s
lie within its rms residual of 0.75 s and 9 within its largest residual of 2.19 s, which times at random would do with
the chances $6 \times 10^{-4}$ and $1 \times 10^{-3}$ (Table 154, Section 74.9).

**What the kernel's lines show.** In each of the 8 openings the capture's endpoint 0x81 was opened, its interface 2:1
set, its 12 transfers submitted and its PCM started ("2:1 Start Capture PCM") before the playback's endpoint 0x1 was
opened and its interface 1:1 set, so the start went as designed. The playback's start then submitted no transfer ("No
URB submission due to implicit fb sync"), as in the control, where with the flag "12 URBs submitted for EP 0x1" follows
(Section 75.11). Starting the capture first therefore changed when the playback's interface was set, but not that the
playback's first transfers wait for the capture's packets, which is what the flag changes. Of the three runs, the two
whose playback waited slipped in every opening, whichever stream started first, and the one whose playback transfers
were submitted at once did not slip at all: the runs point to the flag's immediate submission, not to the order in
which the two streams start, as what stops the later slips.
"""

END_748 = """and ran with the driver's debug messages on (Section 75.12).

## 75. How the E2x2's samples cross USB"""

NEW_END_748 = r"""and ran with the driver's debug messages on (Section 75.12). In the next night, with the engine's sequenced start,
the slips of the first seconds came back (Section 74.9).

### 74.9 The sequenced start's openings added: the decay and the lattice hold, and the first seconds slipped again

The sequenced start's run of Section 75.13, 8 openings of 500 s in the night of 14 to 15 December from 00:38, with the
playback-first flag cleared and the engine starting the capture first, gives the decay of Section 74.7 and the lattice
of Section 74.2 eight more openings they were not fitted to; Section 75.13 shows that they slipped as the control's did.
`scripts_archive/e2x2_rate/slip_sequenced_compare.py` and `slip_lattice.py` read them (outputs and data in
`research_records/e2x2_link/slip_test/linux_sequenced/`).

**The decay holds.** From 20 s on the run had 9 events in 3845 opening-seconds, where Eq. (275) at Table 166's fit
with every opening without the flag gives 7.65, and 9 or more come with the chance 0.36 (Section 75.13). Fitted again by
maximum likelihood with these openings added (`slip_runs_compare.py`, `decay`, unchanged), the rate gives
$\tau = 374$ s (95 % interval 267 to 589 s) and $\lambda_0 = 3.77 \times 10^{-3}$ per s, against 366 s before, and the
case against a constant rate grows slightly, to $p = 3 \times 10^{-9}$ (Table 166, last row). Section 67's record would
then have held 0.75 slips, with the chance 0.47 of none, nearly as before.

**The lattice holds.** Placed on the lattice of Eq. (270), fitted to the openings of 500 s a day earlier, the run's 10
events after 10 s lie, in the order of the openings, $+0.58$, $+0.44$, $+3.09$, $-1.20$, $-1.15$, $+0.41$, $+2.04$,
$+0.09$, $-0.26$ and $+0.27$ s from their nearest lattice points: 6 within the fit's rms residual of 0.75 s and 9
within its largest residual of 2.19 s (Table 154). A time at random lies so near with the chances
$2 \times 0.75 / 11.5074 = 0.130$ and $2 \times 2.19 / 11.5074 = 0.381$, and 6 or more of 10, or 9 or more of 10, come
with the binomial chances $6 \times 10^{-4}$ and $1 \times 10^{-3}$. Three events, at 117.97, 118.50 and 118.81 s in
three openings, fall on the same lattice point $k = 10$, where the control's second opening slipped at 118.29 s. Fitted
alone, the run's events are too few for the scan over periods of Section 74.2: the Rayleigh statistic (Eq. 269) peaks
at 7.670 s with $R = 0.803$ and at 11.490 s with $R = 0.801$, and 287 of 2000 sets of random times reached 0.803, so
the run alone picks out no period ($p = 0.14$). The peak at 7.670 s is two thirds of the lattice's period,
$2 \times 11.5074 / 3 = 7.672$ s: 8 of the 10 events lie at even indices $k$ of Eq. (270), and at even $k$ the times
$t_0 + kT = t_0 + (3k/2)(2T/3)$ lie whole multiples of $2T/3$ from $t_0$.

**The first seconds slipped again.** Five of the run's 8 openings slipped within 10 s and two within 2 s, at 0.96 to
7.91 s, within the range of the start-up slips of Sections 74.2 and 74.6, 0.59 to 6.92 s, but for the last. Through
the two days without the flag, the openings whose first event came within 10 s went from 31 of 64 in the night of 13
to 14 December (01:41 to 10:53) and 6 of 20 in the afternoon (11:43 to 18:31, Table 163) to none of the evening's 16
and then 5 of 8 in the next night, which differs from the evening ($p = 0.0013$, Section 75.13) but not from the first
night ($p = 0.71$) or the afternoon ($p = 0.20$); within 2 s they went from 19 of 64 to 2 of 20, none of 16 and
2 of 8. The slips of the first seconds thus came and went with the hour, or with something that changed with it,
unless the capture-first start brought them back in the one night it ran; a run with both streams started together
in a night would tell the two apart.

## 75. How the E2x2's samples cross USB"""

ROW_166_LAST = ("| All without the flag: 500 s (64), 1200 s (20), control (8) | 94 | 58 212 | 366, 260 to 581 | "
                "$3.77 \\times 10^{-3}$ | Likelihood ratio 34.6, $p = 4 \\times 10^{-9}$ | 0.72, 0.49 |\n")
ROW_166_NEW = ("| The same and the sequenced start (8), night of 14 to 15 December (Section 74.9) | 103 | 62 056 | 374, 267 "
               "to 589 | $3.77 \\times 10^{-3}$ | Likelihood ratio 35.3, $p = 3 \\times 10^{-9}$ | 0.75, 0.47 |\n")

ROW_154_CONTROL = ("| Linux, the control's 8 openings of 500 s, evening of 14 December (Section 74.8) | 11 | 8 | 11 | "
                   "$1 \\times 10^{-5}$ (0.75 s); $2 \\times 10^{-5}$ (2.19 s) |\n")
ROW_154_NEW = ("| Linux, the sequenced start's 8 openings of 500 s, night of 14 to 15 December (Section 74.9) | 10 | 6 | 9 | "
               "$6 \\times 10^{-4}$ (0.75 s); $1 \\times 10^{-3}$ (2.19 s) |\n")

OLD_CAPTION = """playback-first flag (the latter over their first 500 s) and for the 8 openings with it (Table 163). Script:
`scripts_archive/e2x2_rate/fig_slip_playback_first.py`; data: `research_records/e2x2_link/slip_test/`.*"""
NEW_CAPTION = """playback-first flag (the latter over their first 500 s), for the 8 openings with it (Table 163), for the control of
Section 75.12, the same evening without the flag, and for the 8 openings of Section 75.13, the night after without the
flag, with the engine starting the capture first (Table 167). Script:
`scripts_archive/e2x2_rate/fig_slip_playback_first.py`; data: `research_records/e2x2_link/slip_test/`.*"""

OLD_COMPARE_ROW = prev.ROWS_AFTER_SEQUENCED.split("\n")[0] + "\n"
NEW_COMPARE_ROW = (
    "| `e2x2_rate/slip_sequenced_compare.py` | The sequenced start's run of plan Sections 75.13 and 74.9 read "
    "statically: each opening with its recorded start and the order of its kernel lines (the capture's PCM started "
    "before the playback's interface was set; the playback's first transfers held for the capture or submitted at "
    "once); the openings that slipped against the flag's run (two- and one-sided) and the control (Fisher's exact "
    "test); the events from 20 s on against the flag's (conditional binomial test) and against the decaying rate of "
    "Eq. 274 as Table 166's last row fits it (Eq. 275, Poisson), in all, from 20 to 100 s and from 100 s on; the "
    "openings whose first event came before 2 and 10 s against the evening's runs, the night's and the day's; the "
    "events on the lattice of Eq. 270 with the chance of so many so near; and the decaying rate fitted again by "
    "`slip_runs_compare.decay` with the run added. Uses `slip_runs_compare` and `slip_control_compare.summary`, "
    "unchanged. Arguments: `SEQUENCED=FILE FLAG=FILE CONTROL=FILE BASE500=FILE BASE1200=FILE`, `--json OUT`. | "
    "`../research_records/e2x2_link/slip_test/linux_sequenced/analysis.txt` and `analysis.json` (plan Tables 154, 166 "
    "and 167) |\n")

ANCHOR_REVERTED_ROW = "| `e2x2_rate/notes_sequenced_start_reverted.py` |"
NEW_SCRIPT_ROW = (
    "| `e2x2_rate/notes_sequenced_full_run.py` | Brings in all 8 openings of the sequenced start: rewrites the results "
    "of plan Section 75.13 (Table 167 with the first events, the tests, the slips of the first seconds, the kernel's "
    "lines), adds Section 74.9 (the openings added to the decay, Table 166's new last row, and to the lattice, Table "
    "154's new row, with the run's own scan; the first seconds through the two days) and a pointer to it at the end of "
    "Section 74.8, writes Figure 185's caption for the control and the sequenced start, and updates the archive rows "
    "of `slip_sequenced_compare.py`, `fig_slip_playback_first.py` and the run's records; adds this row. Argument: the "
    "repository's root. | Historical |\n")

OLD_FIG_TAIL = "also the control run of the same evening (plan Section 75.12). |"
NEW_FIG_TAIL = ("also the control run of the same evening (plan Section 75.12), and with `--sequenced FILE --sequenced-json "
                "JSON` the sequenced start's run of the night after (plan Section 75.13). |")

OLD_RECORDS_ROW = prev.ROW_RECORDS
NEW_RECORDS_ROW = (
    "| `../research_records/e2x2_link/slip_test/linux_sequenced/` | The sequenced start's run as recorded, 8 openings "
    "of 500 s with the kernel's debug lines (no access-point address in them), the output of "
    "`slip_sequenced_compare.py`, and that of `slip_lattice.py` for the run alone (`lattice.txt`, `lattice.json`). | "
    "Plan Sections 75.13 and 74.9 |\n")


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def once(text, old, what):
    if text.count(old) != 1:
        sys.exit(f"{what}: found {text.count(old)} times")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    for old, what in ((OLD_RESULTS, "Section 75.13's results as notes_sequenced_start_reverted.py wrote them"),
                      (END_748, "the end of Section 74.8"), (ROW_166_LAST, "Table 166's last row"),
                      (ROW_154_CONTROL, "Table 154's control row"), (OLD_CAPTION, "Figure 185's caption")):
        once(p, old, what)
    if "### 74.9 " in p:
        sys.exit("Section 74.9 is already there")
    for old, what in ((OLD_COMPARE_ROW, "the row of slip_sequenced_compare.py"),
                      (ANCHOR_REVERTED_ROW, "the row of notes_sequenced_start_reverted.py"),
                      (OLD_FIG_TAIL, "the row of fig_slip_playback_first.py"), (OLD_RECORDS_ROW, "the records' row")):
        once(a, old, what)
    texts = (NEW_RESULTS, NEW_END_748, NEW_CAPTION)
    longest = max(len(line) for t in texts for line in t.splitlines() if not line.startswith("|"))
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(OLD_RESULTS, NEW_RESULTS).replace(END_748, NEW_END_748).replace(OLD_CAPTION, NEW_CAPTION)
    p = p.replace(ROW_166_LAST, ROW_166_LAST + ROW_166_NEW).replace(ROW_154_CONTROL, ROW_154_CONTROL + ROW_154_NEW)
    a = a.replace(OLD_COMPARE_ROW, NEW_COMPARE_ROW).replace(OLD_FIG_TAIL, NEW_FIG_TAIL)
    a = a.replace(OLD_RECORDS_ROW, NEW_RECORDS_ROW)
    j = a.index("\n", a.index(ANCHOR_REVERTED_ROW)) + 1
    a = a[:j] + NEW_SCRIPT_ROW + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 75.13's results rewritten, Section 74.9 added, Tables 166 and 154 and Figure 185's caption updated "
          f"(longest prose line {longest}); four archive rows updated or added")


if __name__ == "__main__":
    main()
