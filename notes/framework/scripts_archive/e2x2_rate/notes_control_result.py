"""Adds the control run's results to the plan: Section 74.8 (the control's openings added to the decay of Section 74.7
and to the lattice of Section 74.2, Table 166), the control's row in Table 154, Figure 177's caption for the redrawn
figure, the results in Section 75.12, the corrections in Section 75.11 (the early slips were not the flag's doing; the
control confirms the flag for the later slips), and the archive rows of this script, slip_control_compare.py and the
control's record folder, with the rows of fig_slip_decay.py, fig_slip_playback_first.py and slip_lattice.py brought up
to date.

    python notes_control_result.py REPO_ROOT

Each anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

PLAN_EDITS = []  # (what, old, new), each old exactly once

# Table 154: the control's events placed on the lattice
OLD = r"""| Windows (Section 72), including one step that ends a recording cut short | 4 | 3 | 3 | 0.008 (0.75 s); 0.16 (2.19 s) |
"""
PLAN_EDITS.append(("Table 154's last row", OLD, OLD + r"""| Linux, the control's 8 openings of 500 s, evening of 14 December (Section 74.8) | 11 | 8 | 11 | $1 \times 10^{-5}$ (0.75 s); $2 \times 10^{-5}$ (2.19 s) |
"""))

# Figure 177's caption: the figure now also draws the control and the new fit
PLAN_EDITS.append(("Figure 177's caption", r"""*Figure 177. Slips per second of the slip test on the E2x2 at 192 kHz under Linux, in spans after the streams started,
for the 64 openings of 500 s and the 19 of 1200 s (Section 74.7), each with Garwood's 95 % interval, and the decaying
rate of Eq. (274) fitted to both. A span is drawn for a run only where its openings recorded nearly all of it. Script:
`scripts_archive/e2x2_rate/fig_slip_decay.py`; data: `research_records/e2x2_link/slip_test/`.*
""", r"""*Figure 177. Slips per second of the slip test on the E2x2 at 192 kHz under Linux, in spans after the streams started,
for the 64 openings of 500 s and the 19 of 1200 s (Section 74.7) and the control's 8 openings of 500 s (Section 74.8),
each with Garwood's 95 % interval; dashed, the decaying rate of Eq. (274) fitted to the first two runs; solid, the same
rate fitted to every opening without the playback-first flag, the control's included (Table 166). A span is drawn for a
run only where its openings recorded nearly all of it; two of the control's bars reach beyond the axis, to the values
the side panel gives. Script: `scripts_archive/e2x2_rate/fig_slip_decay.py`; data:
`research_records/e2x2_link/slip_test/`.*
"""))

# Section 74.8 after the end of Section 74.7
END_747 = r"""3.40 \times 10^{-3} \times e^{-900/415} \times 3600 = 1.4$ slips in the following hour, and fewer later if the decay
continues.
"""
SECTION_748 = r"""
### 74.8 The control's openings added: the decay and the lattice hold, and the first seconds changed

The control run of Section 75.12, 8 openings of 500 s on the evening of 14 December with the playback-first flag
cleared, gives the decay of Section 74.7 and the lattice of Section 74.2 openings they were not fitted to.
`scripts_archive/e2x2_rate/slip_control_compare.py` and `slip_lattice.py` read them (outputs and data in
`research_records/e2x2_link/slip_test/linux_control/`).

**The decay holds.** From 20 s on the control had 10 events in 3844 opening-seconds. Eq. (275), applied to each opening
from 20 s to its end with Section 74.7's $\lambda_0 = 3.40 \times 10^{-3}$ per s and $\tau = 415$ s, gives 7.37 events,
and 10 or more come with the chance 0.21. Fitted again by maximum likelihood as in Section 74.7 (`slip_runs_compare.py`,
`decay`, unchanged), the openings without the flag give Table 166: with the control added, $\tau = 373$ s, and with the
20th opening of 1200 s as well, $\tau = 366$ s (95 % interval 260 to 581 s), inside Section 74.7's interval, while the
case against a constant rate grows from $p = 3.3 \times 10^{-7}$ to $p = 4 \times 10^{-9}$. Figure 177 shows the
control's rates and the new fit beside the old one. The shorter time constant comes from the start of the control's
openings: from 20 to 100 s it had 6 events where Section 74.7's rate gives 1.88 (a chance of 0.013 for 6 or more), and
from 100 s on 4 against 5.49.

*Table 166. The decaying rate $\lambda_0 e^{-t/\tau}$ of Eq. (274) fitted from 20 s on to the openings without the
playback-first flag by maximum likelihood, with $\tau$'s 95 % interval from the profile likelihood; the last column
applies Eq. (275) to Section 67's record, 237.6 to 7972.1 s of its stream.*

| Openings | Events from 20 s | Opening-seconds from 20 s | $\tau$ (s), 95 % interval | $\lambda_0$ (per s) | Against a constant rate | Section 67's record: expected, chance of none |
|---|---|---|---|---|---|---|
| 500 s (64) and the first 19 of 1200 s, Section 74.7 | 83 | 53 187 | 415, 283 to 713 | $3.40 \times 10^{-3}$ | Likelihood ratio 26.1, $p = 3.3 \times 10^{-7}$ | 0.80, 0.45 |
| The same and the control (8) | 93 | 57 031 | 373, 262 to 600 | $3.74 \times 10^{-3}$ | Likelihood ratio 32.7, $p = 1.1 \times 10^{-8}$ | 0.74, 0.48 |
| All without the flag: 500 s (64), 1200 s (20), control (8) | 94 | 58 212 | 366, 260 to 581 | $3.77 \times 10^{-3}$ | Likelihood ratio 34.6, $p = 4 \times 10^{-9}$ | 0.72, 0.49 |

**The lattice holds.** Placed on the lattice of Eq. (270), fitted about 20 h earlier, 8 of the control's 11 events lie
within its rms residual of 0.75 s and all 11 within its largest residual of 2.19 s (Table 154), which times at random
would do with the chances $1 \times 10^{-5}$ and $2 \times 10^{-5}$. Fitted alone, the control's events put the
Rayleigh statistic's peak (Eq. 269) at 11.530 s with $R = 0.956$, which none of 2000 sets of random times reached, and
give the least-squares lattice $t_0 = 3.52 \pm 0.27$ s and $T = 11.5298 \pm 0.0191$ s, one standard error, with
residuals of 0.55 s rms. Its period lies 1.3 standard errors from the night's 64 openings, $11.5022 \pm 0.0085$ s, and
2.2 from the afternoon's 19, $11.4844 \pm 0.0081$ s (Table 156), so over the day the period stayed within 0.045 s,
0.4 %. By Eq. (271), $\delta = 125\ \mu\mathrm{s} / T$ then ranged from
$125 \times 10^{-6} / 11.5298 = 1.0841 \times 10^{-5}$ to $125 \times 10^{-6} / 11.4844 = 1.0884 \times 10^{-5}$, within
0.04 ppm.

**The first seconds changed.** No control opening slipped within 10 s, against 31 of the night's 64 (one-sided
$p = 0.008$) and 6 of the afternoon's 20, and the flag's run of the same evening had none either. The slips of the first
seconds therefore thinned over the day: within 2 s, 19 of 64 openings slipped in the night, 2 of 20 in the afternoon
and none of the evening's 16, with the flag or without it. In the control the first slips came later instead, from 16
to 118 s. What changed through the day is not recorded; the evening's runs followed a fresh detection of the device
and ran with the driver's debug messages on (Section 75.12).
"""
PLAN_EDITS.append(("Section 74.7's end", END_747, END_747 + SECTION_748))

# Section 75.11: the early slips, and the control's confirmation
PLAN_EDITS.append(("Section 75.11's early slips", r"""openings without the flag slipped within 10 s and none of the 8 with it ($p = 0.008$); within 2 s, 19 of 64 against
none ($p = 0.074$).
""", r"""openings without the flag slipped within 10 s and none of the 8 with it ($p = 0.008$); within 2 s, 19 of 64 against
none ($p = 0.074$). The control of Section 75.12, run the same evening without the flag, had no slip within 10 s
either, so the flag did not remove these early slips; it removed the later ones.
"""))
PLAN_EDITS.append(("Section 75.11's lever", r"""For the E2x2 this is the first lever that works, pending the control. Which to use is the user's choice:
""", r"""For the E2x2 this is the first lever that works, and the control of Section 75.12 confirms it for the slips after the
first seconds. Which to use is the user's choice:
"""))
PLAN_EDITS.append(("Section 75.11's quirk entry", r"""- A quirk entry for 152a:8752 proposed for Linux, like the Behringer's (Section 75.8), once the control confirms the
  flag.
""", r"""- A quirk entry for 152a:8752 proposed for Linux, like the Behringer's (Section 75.8), now that the control has
  confirmed the flag (Section 75.12).
"""))

# Section 75.12: the results
PLAN_EDITS.append(("Section 75.12's end", r"""change of the evening explains Section 75.11's run, and the flag does not. The results go to
`research_records/e2x2_link/slip_test/linux_control/` when they are copied from the computer.
""", r"""change of the evening explains Section 75.11's run, and the flag does not. The results are in
`research_records/e2x2_link/slip_test/linux_control/`, with the output of
`scripts_archive/e2x2_rate/slip_control_compare.py`.

The slips came back. All 8 openings slipped, with 11 events from 16.06 s on, where the flag's run, on the same evening
after the same detection, had none: 0 of 8 against 8 of 8 has the chance $p = 7.8 \times 10^{-5}$ (Fisher's exact
test, one-sided), and from 20 s on the two runs recorded the same 3844 opening-seconds, with 0 events against 10, which
equal rates would give with the chance $0.5^{10} = 0.001$. The flag, not the fresh detection, removed these slips. They
are of the kind seen before: 8 of the 11 are steps of about two packets, the others of three, four and minus three
packets, each with a run of zeros on the inputs; they lie on the lattice of Section 74.2, and from 100 s on they come at
the rate of Section 74.7 (Section 74.8). Figure 185 shows the control beside the other runs.

Neither evening run slipped within the first 10 s, however, where 31 of the night's 64 openings had. The slips of the
first seconds had already thinned in the afternoon's run (Table 156), so their absence in the flag's run is not the
flag's doing (Section 75.11). The control's first slips came instead between 16 and 118 s, 6 of its events from 20 to
100 s where the rate of Section 74.7 gives 1.88 (Section 74.8).
"""))

ARCHIVE_EDITS = [
    ("fig_slip_decay row", "Arguments: the two results files and `decay_fit.json`. | `framework_e2x2_slip_decay` |",
     "Arguments: the two results files and `decay_fit.json`; with `--control FILE --refit ANALYSIS_JSON` also the "
     "control's openings and the rate fitted to all openings without the flag (plan Section 74.8). | "
     "`framework_e2x2_slip_decay` |"),
    ("fig_slip_playback_first row", "Arguments: the three results files and `analysis.json`. | "
     "`framework_e2x2_playback_first` |",
     "Arguments: the three results files and `analysis.json`; with `--control FILE --control-json JSON` also the "
     "control run of the same evening (plan Section 75.12). | `framework_e2x2_playback_first` |"),
    ("slip_lattice row", "(Section 74.7 reads the openings of 1200 s with it). |",
     "(Section 74.7 reads the openings of 1200 s with it; Section 74.8 the control's alone, which has no event in the "
     "first seconds). |"),
]
ROWS = (
    "| `e2x2_rate/slip_control_compare.py` | The control run of plan Sections 75.12 and 74.8 read statically: each "
    "opening; the openings that slipped and the events of each run, with Fisher's exact test of the flag against the "
    "control and of the control against the run of 500 s; the first events before 2 and 10 s; the events from 20 s on "
    "against the control's and against Section 74.7's decaying rate (Eq. 275, Poisson), in all, from 20 to 100 s and "
    "from 100 s on; the control's events on the lattice of Eq. 270 with the chance of so many so near; and the decaying "
    "rate fitted again by `slip_runs_compare.decay` with the control added. Arguments: `CONTROL=FILE FLAG=FILE "
    "BASE500=FILE BASE1200=FILE`, `--json OUT`. | `../research_records/e2x2_link/slip_test/linux_control/analysis.txt` "
    "and `analysis.json` (plan Tables 154 and 166) |\n"
    "| `e2x2_rate/notes_control_result.py` | Adds plan Section 74.8 (the control's openings added to the decay and the "
    "lattice, Table 166), the control's row in Table 154, Figure 177's caption for the redrawn figure, the control's "
    "results in Section 75.12, the corrections in Section 75.11 (the early slips were not the flag's doing; the control "
    "confirms the flag for the later ones), and these rows. Argument: the repository's root. | Historical |\n"
    "| `../research_records/e2x2_link/slip_test/linux_control/` | The control run as recorded, 8 openings of 500 s with "
    "the kernel's debug lines (one line's Wi-Fi access-point address replaced by `xx:xx:xx:xx:xx:xx`), the run's log, "
    "the output of `slip_control_compare.py`, and that of `slip_lattice.py` for the control alone (`lattice.txt`, "
    "`lattice.json`). | Plan Sections 74.8 and 75.12 |\n"
)


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 74.8 " in p or "*Table 166." in p:
        sys.exit("Section 74.8 or Table 166 is already there")
    for what, old, _ in PLAN_EDITS:
        if p.count(old) != 1:
            sys.exit(f"{what}: anchor found {p.count(old)} times")
    rest = p[p.index(END_747) + len(END_747):]
    if not rest.lstrip("\n").startswith("## 75."):
        sys.exit("Section 74.7 is followed by something other than Section 75")
    for what, old, _ in ARCHIVE_EDITS:
        if a.count(old) != 1:
            sys.exit(f"archive {what}: anchor found {a.count(old)} times")
    row_anchor = "| `e2x2_rate/notes_lockin_drift_temperature.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive row anchor not found once")
    for _, old, new in PLAN_EDITS:
        p = p.replace(old, new)
    for _, old, new in ARCHIVE_EDITS:
        a = a.replace(old, new)
    j = a.index("\n", a.index(row_anchor)) + 1
    a = a[:j] + ROWS + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print("Section 74.8, Table 154's row, Figure 177's caption, Sections 75.11 and 75.12 and the archive rows written")


if __name__ == "__main__":
    main()
