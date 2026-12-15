"""Adds plan Section 75.16 (the long run with the playback-first flag, 14 openings of 1200 s: no playback slip, the
slips of the first seconds gone at night as well, and one capture packet of zeros; Table 168 of every run's events
sorted by the path their zeros came from), corrects Section 75.11's statement that the flag did not remove the early
slips, adds a sentence to the end of Section 74.9 and one to Section 75.14's "What follows", and adds the archive rows
of slip_event_paths.py, of this script and of the run's records.

    python notes_flag_long_run.py REPO_ROOT

Every anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_7515 = "reader's output go to `research_records/e2x2_link/usbmon_start/`.\n"

SECTION = r"""
### 75.16 A long run with the flag: no playback slip in 4.7 hours, and one capture packet of zeros

The user ran the slip test with the playback-first flag set (Section 75.7) for 14 openings of 1200 s at 192 kHz, from
03:10 to 08:12 on 15 December, to see whether the flag holds over hours. Every opening's kernel lines show the flag at
work ("12 URBs submitted for EP 0x1"). The run had no slip of the kind seen so far and one event of a new kind.
`scripts_archive/e2x2_rate/slip_event_paths.py` sorts every event of every run by the path its zeros came from
(Table 168; output and data in `research_records/e2x2_link/slip_test/linux_playback_first_1200s/`).

**Which path an event comes from.** Inputs 1 and 2 are analog, cabled from output 1, and input 3 is the device's
digital loopback of output 3 (Section 65). Silence that the playback inserts reaches the analog inputs through the
converters, their filters and the cable, with the inputs' noise on top, so it shows as exact zeros on the digital input
alone. Zeros inserted after the converters, in the capture's path, show as exact zeros on every input at once. All 177
events of the Linux runs without the flag, and the 5 of the Windows runs, had exact zeros on the digital input at most:
they came from the playback.

*Table 168. Every run of the slip test on the E2x2 at 192 kHz, with its events sorted by the path their zeros came
from; an early opening is one whose first event came within 10 s.*

| Run | Flag | Openings, length | Recorded (s) | Openings with a playback slip | Playback slips | Early openings | Capture-path events |
|---|---|---|---|---|---|---|---|
| Linux, 13 Dec, power on and off (Section 70.4) | Cleared | 23, 100 s | 2300 | 20 | 26 | 14 | 0 |
| Linux, night of 13 to 14 Dec (Section 74.1) | Cleared | 64, 500 s | 32 000 | 60 | 96 | 31 | 0 |
| Linux, 14 Dec, afternoon (Section 74.7) | Cleared | 20, 1200 s | 24 000 | 20 | 29 | 6 | 0 |
| Linux, 14 Dec, evening (Section 75.11) | Set | 8, 500 s | 4000 | 0 | 0 | 0 | 0 |
| Linux, 14 Dec, evening, the control (Section 75.12) | Cleared | 8, 500 s | 4000 | 8 | 11 | 0 | 0 |
| Linux, night of 14 to 15 Dec, capture first (Section 75.13) | Cleared | 8, 500 s | 4000 | 8 | 15 | 5 | 0 |
| Linux, 15 Dec, 03:10 to 08:12 | Set | 14, 1200 s | 16 800 | 0 | 0 | 0 | 1 |
| Windows, 13 Dec (Section 72) | None | 47, up to 100 s | 4655 | 5 | 5 | 1 | 0 |

**The flag removes the playback slips, early and late.** None of the 14 openings had a playback slip, where all 20
openings of 1200 s without the flag had. Of the 34 openings of the two runs, the 20 that slipped all fall among those
without the flag with the chance (Fisher's exact test, one-sided)

$$
p = \frac{\binom{20}{20}\binom{14}{0}}{\binom{34}{20}} = \frac{1}{1\,391\,975\,640} = 7.2 \times 10^{-10} .
$$

At the decaying rate of Eq. (274) as Table 166's last row fits it, $\lambda_0 = 3.772 \times 10^{-3}$ per s and
$\tau = 374.1$ s, Eq. (275) gives for one opening from $t_a = 20$ s to its end at $t_b = 1200.6$ s

$$
\mu = 3.772 \times 10^{-3} \times 374.1 \times \left( e^{-20/374.1} - e^{-1200.6/374.1} \right)
    = 1.4111 \times (0.9479 - 0.0404) = 1.281 ,
$$

and $14 \times 1.281 = 17.9$ for the fourteen, of which none came, a chance of $e^{-17.9} = 1.6 \times 10^{-8}$. No
opening slipped within 10 s either. A night earlier without the flag, 18 of the 35 openings started between 03:00 and
07:59 had (Section 74.1; `slip_event_paths.py --hours 3 7`), and 0 of 14 against 18 of 35 comes with
$p = 3.9 \times 10^{-4}$ (Fisher's exact test, one-sided). The flag therefore removes the slips of the first seconds as
well; the evening's runs of Sections 75.11 and 75.12 could not show it, since the control had none either.

**One capture packet of zeros.** In opening 10, 1058.214 s after the streams started, at about 06:43, all three inputs
stepped back by 24 frames, one packet, with a run of exactly 24 zero frames on each of them at the same moment. The
exact zeros on the analog inputs place it after the converters: the device sent one packet of zeros where two packets
of captured frames belonged, since 24 zeros in place of 48 frames give the step of $24 - 48 = -24$ frames. The host did
not make it: Linux inserts no zeros of its own and takes a capture packet's received bytes even when its status
reports an error (`pcm.c`, lines 1335 to 1345 [U25]), the driver logged no such packet in that opening with its debug
messages on, and the engine's counters show no gap and no lost frame. The event lies 3.63 s from the nearest point of
the lattice of Eq. (270), beyond its largest residual of 2.19 s. lib_xua's capture FIFO sends packets of zeros while it
refills after an underflow and drops its oldest packets when it overflows (`decouple.xc` v3.5.1, lines 1044 to 1057
and 572 to 610 [U26]); the two in turn would leave this mark, which is an inference. It is the only event of its kind
in every run recorded: one in 20 800 s of openings with the flag against none in 66 300 s of Linux openings without
it, where a common rate would put the single event among the flag's with the chance
$20\,800 / (20\,800 + 66\,300) = 0.24$, so it is not tied to the flag.

With the flag, then, the E2x2 played 5.8 hours of openings without a playback slip, early or late; what remains is a
rarer fault in its capture path, once in that time. Whether it recurs at a steady rate takes longer runs.
"""

OLD_7511 = "either, so the flag did not remove these early slips; it removed the later ones.\n"
NEW_7511 = ("either, so the evening's runs could not show whether the flag removes these early slips. Its long run in the night\n"
            "of Section 75.16 had none in 14 openings, at hours at which half the openings without it had slipped within\n"
            "10 s a night earlier.\n")

OLD_749 = "in a night would tell the two apart.\n\n## 75. How the E2x2's samples cross USB"
NEW_749 = ("in a night would tell the two apart. With the flag, the 14 openings of a later night had no slip within 10 s at\n"
           "all (Section 75.16).\n\n## 75. How the E2x2's samples cross USB")

OLD_7514 = "began in lasted 500 s. Without the flag the openings slip again after a refill, so neither their start nor a refill"
NEW_7514 = ("began in lasted 500 s, and 1200 s in each of the 14 openings of Section 75.16. Without the flag the openings slip\n"
            "again after a refill, so neither their start nor a refill")

ANCHOR_ROW = "| `e2x2_rate/notes_usbmon_start.py` |"
ROWS = (
    "| `e2x2_rate/slip_event_paths.py` | Sorts every event of the slip test by the path its zeros came from (plan Section "
    "75.16): exact zeros on the analog inputs 1 and 2 as well as on the digital loopback, input 3, mean zeros inserted "
    "after the converters, in the capture's path; exact zeros on the digital input alone, or none, mean silence from "
    "the playback. Prints each capture-path event (each event with `--all`) and per run the openings, recorded "
    "seconds, openings with a playback slip, playback slips, openings with a first event within 10 s and "
    "capture-path events (plan Table 168); with `--hours H1 H2 --against NAME` the openings started in those hours "
    "whose first event came within 10 s, against NAME's by Fisher's exact test. Arguments: `NAME=FILE` per run, "
    "`--window 0.05`, `--all`, `--hours H1 H2`, `--against NAME`. | "
    "`../research_records/e2x2_link/slip_test/linux_playback_first_1200s/event_paths.txt` |\n"
    "| `e2x2_rate/notes_flag_long_run.py` | Adds plan Section 75.16 (the long run with the playback-first flag: no "
    "playback slip in 14 openings of 1200 s, none within 10 s at night, one capture packet of zeros; Table 168), "
    "corrects Section 75.11 on the early slips, adds a sentence to Sections 74.9 and 75.14, and adds this row, that "
    "of `slip_event_paths.py` and that of the run's records. Argument: the repository's root. | Historical |\n")

ANCHOR_RECORDS = "| `../research_records/e2x2_link/slip_test/linux_sequenced/` |"
ROW_RECORDS = (
    "| `../research_records/e2x2_link/slip_test/linux_playback_first_1200s/` | The long run with the playback-first "
    "flag as recorded, 14 openings of 1200 s with the kernel's debug lines (no access-point address in them), and the "
    "output of `slip_event_paths.py` over every run of the slip test. | Plan Section 75.16 |\n")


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
    if "### 75.16 " in p:
        sys.exit("Section 75.16 is already there")
    for old, what in ((END_7515, "the end of Section 75.15"), (OLD_7511, "Section 75.11's sentence on the early slips"),
                      (OLD_749, "the end of Section 74.9"), (OLD_7514, "Section 75.14's 'What follows'")):
        once(p, old, what)
    if not p[p.index(END_7515) + len(END_7515):].lstrip("\n").startswith("## 76."):
        sys.exit("Section 75.15 is followed by something other than Section 76")
    for old, what in ((ANCHOR_ROW, "the archive row of notes_usbmon_start.py"),
                      (ANCHOR_RECORDS, "the archive row of the sequenced run's records")):
        once(a, old, what)
    texts = (SECTION, NEW_7511, NEW_749, NEW_7514)
    longest = max(len(line) for t in texts for line in t.splitlines() if not line.startswith("|"))
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p.replace(END_7515, END_7515 + SECTION).replace(OLD_7511, NEW_7511).replace(OLD_749, NEW_749)
    p = p.replace(OLD_7514, NEW_7514)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROWS + a[j:]
    j = a.index("\n", a.index(ANCHOR_RECORDS)) + 1
    a = a[:j] + ROW_RECORDS + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 75.16 added, Sections 75.11, 74.9 and 75.14 updated (longest prose line {longest}); three archive "
          f"rows added")


if __name__ == "__main__":
    main()
