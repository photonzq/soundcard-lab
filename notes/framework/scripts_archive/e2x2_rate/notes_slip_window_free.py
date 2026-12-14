"""Adds plan Section 74.6 (how probable an opening without a slip from 3 or 7 s to 60 s is, under Linux and under
Windows) after Section 74.5, and the archive rows of it and of slip_window_free.py.

    python notes_slip_window_free.py REPO_ROOT

The anchors must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

ANCHOR = """  playback opened through command 64, repeated over many openings, would show whether the lattice and the rate change
  with the opening path alone, without the lock-in's load.
"""

SECTION = r"""
### 74.6 An opening stays free of slips from 3 to 60 s in about seven cases of ten, from 7 to 60 s in about eight

A measurement that waits a few seconds after the streams open and then needs a fixed alignment for a minute asks how
probable a minute without a slip is. The Linux openings of 500 s (Section 74.1) and of 100 s (Section 70.4) all
recorded from before 1 s to at least 100 s, so each says whether a slip came in a given window; Table 154 counts the
openings with none, with Clopper and Pearson's 95 % interval, and `scripts_archive/e2x2_rate/slip_window_free.py`
produces it (output in `research_records/e2x2_link/slip_test/linux_500s/slip_free_windows.txt`).

*Table 154. Openings of the slip test on the E2x2 at 192 kHz without a slip in a window after the streams started;
Linux in exclusive mode, Windows in shared mode on the analog loop (Section 72); slips merged across inputs as in
Section 74.1.*

| Openings | Window (s) | Without a slip | Share (95 % interval) | Slips in the window | $e^{-\mu}$ |
|---|---|---|---|---|---|
| Linux, 500 s | 3 to 60 | 43 of 58 | 74 % (61 to 85 %) | 17 | 75 % |
| Linux, 100 s | 3 to 60 | 15 of 23 | 65 % (43 to 84 %) | 9 | 68 % |
| Linux, both | 3 to 60 | 58 of 81 | 72 % (60 to 81 %) | 26 | 73 % |
| Linux, both | 7 to 60 | 67 of 81 | 83 % (73 to 90 %) | 14 | 84 % |
| Windows | 3 to 60 | 43 of 46 | 93 % (82 to 99 %) | 3 | 94 % |

The last column checks the counts against slips that come independently of each other: with $n_\mathrm{s}$ slips in
the window among $n_\mathrm{o}$ openings, the mean per opening is $\mu = n_\mathrm{s} / n_\mathrm{o}$, and the chance
of an opening without one is

$$
P_0 = e^{-\mu} , \tag{267}
$$

for both Linux sets from 3 s, $\mu = 26 / 81 = 0.321$ and $P_0 = e^{-0.321} = 0.73$, against the 72 % counted.

The start-up slip happens at most once. Forty-three of the 81 Linux openings had one slip before 10 s and none had
two, all between 0.59 and 6.92 s. A window from 3 s therefore still holds the later part of that cluster: openings that
had slipped before 3 s were free from 3 to 60 s in 28 of 31 cases (90 %), those that had not in 30 of 50 (60 %), a
difference Fisher's exact test puts at $p = 0.005$, because the second group's start-up slips came between 3 and 7 s.
From 7 s on the two groups do not differ (37 of 43 against 30 of 38, $p = 0.56$), and from 3 s to the end of the
recordings they slipped at the same rate, 0.00254 and 0.00259 per s ($p = 1$): an early slip does not protect the rest
of the opening. Of the 14 slips between 7 and 60 s, 13 lay within 0.95 s of the lattice points of Eq. (264) at 14.7,
26.2, 37.7 and 49.2 s (one, 4, one and 7 of them), and one, at 10.10 s, lay between two points.

Under Windows in shared mode, 43 of 46 openings were free from 3 to 60 s; the three exceptions were steps of $+2$ and
$-2$ frames at 9.62, 15.33 and 26.85 s, none of a packet's size.
"""

ROWS = (
    "| `e2x2_rate/slip_window_free.py` | How probable an opening of the slip test without a slip in a window after the "
    "streams started is (plan Section 74.6): per results file and pooled, the openings recorded over the whole window "
    "and those with no slip in it, with Clopper and Pearson's interval and the Poisson check of Eq. 267, split by "
    "whether the opening slipped before the window (Fisher), and the rate from the window's start to the end split the "
    "same way (conditional binomial). Arguments: `NAME=FILE` (repeatable, files of one name pooled), `--from`, `--to`, "
    "`--pool NAME,NAME`. | `../research_records/e2x2_link/slip_test/linux_500s/slip_free_windows.txt` (plan "
    "Table 154) |\n"
    "| `e2x2_rate/notes_slip_window_free.py` | Adds plan Section 74.6 and these rows. Argument: the repository's root. "
    "| Historical |\n")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    if "### 74.6 " in p:
        sys.exit("Section 74.6 is already there")
    if p.count(ANCHOR) != 1:
        sys.exit(f"anchor found {p.count(ANCHOR)} times")
    row_anchor = "| `e2x2_rate/notes_slip_2h_path.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    i = p.index(ANCHOR) + len(ANCHOR)
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p[:i] + SECTION + p[i:], encoding="utf-8", newline="\n")
    archive.write_text(a[:j] + ROWS + a[j:], encoding="utf-8", newline="\n")
    print("Section 74.6 added; archive rows added")


if __name__ == "__main__":
    main()
