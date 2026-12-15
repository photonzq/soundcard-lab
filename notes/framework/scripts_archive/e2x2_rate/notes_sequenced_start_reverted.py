"""Rewrites plan Section 75.13 after the slip test of the engine's sequenced start: the change (commit 8fb416a7) told in
the past tense, the run's first three openings against the evening's flag and control (Table 167, the tests of
slip_sequenced_compare.py, Eq. 275 at Table 166's last fit, the lattice of Eq. 270), the kernel's lines of each
opening, and the revert (commit 31a03d97); adds the archive rows of slip_sequenced_compare.py, of this script and of
the run's records.

    python notes_sequenced_start_reverted.py REPO_ROOT

Section 75.13 must be as notes_sequenced_start.py wrote it and every anchor must occur exactly once; the script stops
without writing anything otherwise. The plan and the archive index keep their own line endings (CRLF in a Windows
checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

OLD = r"""
### 75.13 The engine starts the capture first and opens the output once the capture delivers frames, by default

The playback-first flag of Section 75.11 removes the later slips, as the control of Section 75.12 confirms, but it is a
kernel option to set on every computer. The pages' path starts the capture before it opens the playback (Section 74.5),
and its two-hour record did not slip, though at the openings' rate it had a chance of 0.49 of none (Table 166). At the
user's request the engine now starts in that order itself, by default and on every platform, and opens the output once
the capture's data flow, as the user chose.

What changed, in `engine/apps/engine_main.cpp` and the slip test:

- With both streams, the engine opens and configures the capture, starts it, waits until the capture thread has written
  its first frames (the capture's frame counter, at most 1 s, `kCaptureFlowTimeoutS`, the user's choice), and only then
  opens, configures and starts the output (`input_wait_flowing`). It prints how long it waited. Before, it opened and
  configured both streams, which sets up both of the E2x2's USB interfaces, and then started the capture's thread and
  the output's right after it (Section 74.5).
- A page's rate change (`reopen_pair`), which already reopened the capture before the output, waits the same way
  between the two.
- `--start-together` gives the old start and `--start-sequenced` names the default (`engine/README.md`). The slip test
  passes `--start-together` with its own option of that name and records the start in every opening, `engine_start`
  being `sequenced` or `together`.

This is not the kernel's flag. Under implicit feedback Linux still holds the playback's first transfers until the
capture's packets come back ("No URB submission due to implicit fb sync", `endpoint.c`, line 1598 [U20]); the sequenced
start only makes sure that the capture already streams when the playback's interface is set up and its stream starts,
as on the pages. Whether that is enough is what the slip test will show.

The engine and the gateway built without a warning on Windows (preset msvc-release) and on the Linux computer (preset
linux-release), and both start. On the Linux computer three sequenced starts on the E2x2 at 192 kHz in exclusive mode
each printed "the capture delivered its first frames after 3 ms; the output opens now" between the input's line and the
output's, and a start with `--start-together` printed both streams' lines and then "both streams opened; they start
together". Each ran for 5 s and stopped cleanly, leaving no engine and no shared memory behind.

The test that tells is the user's to run: the slip test with the default start and the kernel's flag cleared, 8 or more
openings of 500 s, against the control of Section 75.12, with a run with `--start-together` on the same evening as its
own control. Its results go to `research_records/e2x2_link/slip_test/linux_sequenced/`.
"""

NEW = r"""
### 75.13 Starting the capture first from the engine did not stop the slips, and the change was reverted

The playback-first flag of Section 75.11 removes the later slips, as the control of Section 75.12 confirms, but it is a
kernel option to set on every computer. The pages' path starts the capture before it opens the playback (Section 74.5),
and its two-hour record did not slip, though at the openings' rate it had a chance of 0.49 of none (Table 166). At the
user's request the engine was therefore made to start in that order itself, by default and on every platform, opening
the output once the capture's data flowed, as the user chose (commit 8fb416a7). The slip test showed that this does not
stop the slips (Table 167), and at the user's request the change was reverted (commit 31a03d97): the engine again opens
and configures both streams and then starts them together, as Section 74.5 describes.

What the change did, in `engine/apps/engine_main.cpp` and the slip test:

- With both streams, the engine opened and configured the capture, started it, waited until the capture thread had
  written its first frames (the capture's frame counter, at most 1 s, `kCaptureFlowTimeoutS`, the user's choice), and
  only then opened, configured and started the output (`input_wait_flowing`), printing how long it waited. Before the
  change, and again since the revert, the engine opens and configures both streams, which sets up both of the E2x2's
  USB interfaces, and then starts the capture's thread and the output's right after it (Section 74.5).
- A page's rate change (`reopen_pair`), which already reopened the capture before the output, waited the same way
  between the two.
- `--start-together` gave the old start and `--start-sequenced` named the default. The slip test passed
  `--start-together` with its own option of that name and recorded the start in every opening, `engine_start` being
  `sequenced` or `together`. The revert removed both options, the slip test's option and its field, and the paragraph
  of `engine/README.md` that described them.

This was not the kernel's flag. Under implicit feedback Linux still holds the playback's first transfers until the
capture's packets come back ("No URB submission due to implicit fb sync", `endpoint.c`, line 1598 [U20]); the sequenced
start only made sure that the capture already streamed when the playback's interface was set up and its stream
started, as on the pages.

The engine and the gateway built without a warning on Windows (preset msvc-release) and on the Linux computer (preset
linux-release), and both started. On the Linux computer three sequenced starts on the E2x2 at 192 kHz in exclusive mode
each printed "the capture delivered its first frames after 3 ms; the output opens now" between the input's line and the
output's, and a start with `--start-together` printed both streams' lines and then "both streams opened; they start
together". Each ran for 5 s and stopped cleanly, leaving no engine and no shared memory behind.

The user ran the slip test with the sequenced start and the kernel's flag cleared, openings of 500 s at 192 kHz as in
the control, starting at 00:38, 79 minutes after the control ended, and decided on its first two openings. Table 167
gives the first three, copied while the run went on, beside the evening's two runs, as
`scripts_archive/e2x2_rate/slip_sequenced_compare.py` reads them (outputs and data in
`research_records/e2x2_link/slip_test/linux_sequenced/`).

*Table 167. The slip test on the E2x2 at 192 kHz under Linux, openings of 500 s on the evening of 14 December and in the
night that followed, with the kernel's playback-first flag set or cleared and the engine starting both streams together
or the capture first. Events are merged across inputs; those from 20 s on are counted with the opening-seconds they
came in. The times are the openings' starts.*

| Run | Kernel's flag | Engine's start | Openings that slipped | Events | Events from 20 s on, in opening-seconds |
|---|---|---|---|---|---|
| The flag's (Section 75.11), 20:17 to 21:18 | Set | Together | 0 of 8 | 0 | 0 in 3844 |
| The control (Section 75.12), 22:08 to 23:11 | Cleared | Together | 8 of 8 | 11 | 10 in 3844 |
| The sequenced start, 00:38 to 00:56 | Cleared | Capture first | 3 of 3 | 6 | 5 in 1442 |

**The sequenced start slipped as the control did.** All three openings slipped: the first at 118.81 s by 2 packets and
at 463.89 s by 4, the second at 339.96 s by 2, and the third at 1.85 s and 301.16 s by 2 and at 347.24 s by 3, each
step with a run of zeros as long as the step on all three inputs, and none with an event of the engine's own, as in
the control. Against the flag's run the difference is clear in both counts. Of the 11 openings of the two runs, the 3
that slipped all fall among the sequenced start's 3 with the hypergeometric chance (Fisher's exact test; every other
table with these margins is more likely, so the two-sided value is the same)

$$
p = \frac{\binom{3}{3}\binom{8}{0}}{\binom{11}{3}} = \frac{1}{165} = 0.0061 .
$$

Counted by events from 20 s on, with one rate for both runs each event falls in the sequenced start's share of the
opening-seconds, $1442 / (1442 + 3844) = 0.273$, so that all 5 fall there with the chance $0.273^5 = 0.0015$. Against
the control the sequenced start does not differ, 3 of 3 openings against 8 of 8 ($p = 1$). At the decaying rate of
Eq. (274) as Table 166's last row fits it, $\lambda_0 = 3.773 \times 10^{-3}$ per s and $\tau = 366.4$ s, Eq. (275)
gives for one opening from $t_a = 20$ s to its end at $t_b = 500.6$ s

$$
\mu = 3.773 \times 10^{-3} \times 366.4 \times \left( e^{-20/366.4} - e^{-500.6/366.4} \right)
    = 1.3824 \times (0.9469 - 0.2551) = 0.956 ,
$$

and $3 \times 0.956 = 2.87$ for the three. Five events or more come with the Poisson chance 0.16, so the sequenced
start slipped at the rate of the openings without the flag. Its third opening slipped at 1.85 s, which none of the
evening's 16 openings had done within 10 s (Section 74.8). If one of the 19 openings slips so early, it is one of the
sequenced start's 3 with the chance $3/19 = 0.16$, too likely to say that the start brought the slips of the first
seconds back.

On the lattice of Eq. (270), $t_0 = 3.16$ s and $T = 11.5074$ s, the five events after 10 s lie $+0.58$, $+0.44$,
$+3.09$, $-1.20$ and $-1.15$ s from their nearest lattice points: 2 within the fit's rms residual of 0.75 s and 4 within
its largest residual of 2.19 s. Times at random lie within these with the chances $2 \times 0.75 / 11.5074 = 0.130$
and $2 \times 2.19 / 11.5074 = 0.381$ each, and 2 or more of 5, or 4 or more of 5, come with the binomial chances 0.13
and 0.073. The control's 11 events lay 8 within 0.75 s and all within 2.19 s (Section 74.8); five events are too few to
tell whether the sequenced start moved the lattice or loosened it.

**What the kernel's lines show.** In each of the three openings the capture's endpoint 0x81 was opened, its interface
2:1 set, its 12 transfers submitted and its PCM started ("2:1 Start Capture PCM") before the playback's endpoint 0x1 was
opened and its interface 1:1 set, so the start went as designed. The playback's start then submitted no transfer ("No
URB submission due to implicit fb sync"), as in the control, where with the flag "12 URBs submitted for EP 0x1" follows
(Section 75.11). Starting the capture first therefore changed when the playback's interface was set, but not that the
playback's first transfers wait for the capture's packets, which is what the flag changes. Of the three runs, the two
whose playback waited slipped in every opening, whichever stream started first, and the one whose playback transfers
were submitted at once did not slip at all: the runs point to the flag's immediate submission, not to the order in
which the two streams start, as what stops the later slips.
"""

ROWS_AFTER_SEQUENCED = (
    "| `e2x2_rate/slip_sequenced_compare.py` | The sequenced start's run of plan Section 75.13 read statically: each "
    "opening with its recorded start and the order of its kernel lines (the capture's PCM started before the playback's "
    "interface was set; the playback's first transfers held for the capture or submitted at once); the openings that "
    "slipped against the flag's run and the control (Fisher's exact test); the events from 20 s on against the flag's "
    "(conditional binomial test) and against the decaying rate of Eq. 274 as Table 166's last row fits it (Eq. 275, "
    "Poisson); the events on the lattice of Eq. 270 with the chance of so many so near. Uses `slip_runs_compare.load` and "
    "`slip_control_compare.summary`, unchanged. Arguments: `SEQUENCED=FILE FLAG=FILE CONTROL=FILE`, `--json OUT`. | "
    "`../research_records/e2x2_link/slip_test/linux_sequenced/analysis.txt` and `analysis.json` (plan Table 167) |\n"
    "| `e2x2_rate/notes_sequenced_start_reverted.py` | Rewrites plan Section 75.13 after the slip test of the sequenced "
    "start: the change told in the past tense, its first three openings against the flag and the control (Table 167, "
    "Eq. 275 at Table 166's last fit, the lattice of Eq. 270), the kernel's lines, and the revert of the engine and the "
    "slip test (commit 31a03d97); adds this row, that of `slip_sequenced_compare.py` and that of the run's records. "
    "Argument: the repository's root. | Historical |\n")

ROW_RECORDS = (
    "| `../research_records/e2x2_link/slip_test/linux_sequenced/` | The sequenced start's run as recorded, its first three "
    "openings of 500 s with the kernel's debug lines, copied while the run went on (no access-point address in them), "
    "and the output of `slip_sequenced_compare.py`. | Plan Section 75.13 |\n")

ANCHOR_SEQUENCED = "| `e2x2_rate/notes_sequenced_start.py` |"
ANCHOR_CONTROL_RECORDS = "| `../research_records/e2x2_link/slip_test/linux_control/` |"


def eol(path):
    """The file's own line ending, kept on writing."""
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def insert_after_line(text, anchor, rows):
    j = text.index("\n", text.index(anchor)) + 1
    return text[:j] + rows + text[j:]


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if p.count(OLD) != 1:
        sys.exit(f"Section 75.13 as notes_sequenced_start.py wrote it: found {p.count(OLD)} times")
    if not p[p.index(OLD) + len(OLD):].lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.13 is followed by something other than Section 76")
    for anchor in (ANCHOR_SEQUENCED, ANCHOR_CONTROL_RECORDS):
        if a.count(anchor) != 1:
            sys.exit(f"archive anchor {anchor!r} found {a.count(anchor)} times")
    if "slip_sequenced_compare.py" in a:
        sys.exit("the archive already has the rows")
    longest = max(len(line) for line in NEW.splitlines())
    if longest > 120:
        sys.exit(f"a line of the new section has {longest} characters")
    p = p.replace(OLD, NEW)
    a = insert_after_line(a, ANCHOR_SEQUENCED, ROWS_AFTER_SEQUENCED)
    a = insert_after_line(a, ANCHOR_CONTROL_RECORDS, ROW_RECORDS)
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 75.13 rewritten (longest line {longest}); three archive rows added")


if __name__ == "__main__":
    main()
