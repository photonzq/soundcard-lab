"""Adds plan Section 77.5 (what holding the lock-in's data and the feedback's output on a reported run of exact zeros
would take, and what it cannot undo: the mechanisms in place, where the run must be known, the lock-in's cases, the
phase step left by the frames lost, Eq. 292, and the size of the change) at the end of Section 77, a row of Table 17
for the open decision, and the archive row of this script.

    python notes_zero_run_lockin_hold.py REPO_ROOT

Every anchor must occur exactly once; the script stops without writing anything otherwise. The plan and the archive
index keep their own line endings (CRLF in a Windows checkout with autocrlf, LF otherwise)."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

END_774 = """- a level condition, which the user left out for every converter (Section 77.1), taken up again for 16 bits.
"""

SECTION = r"""
### 77.5 Holding the lock-in and the feedback on a reported run is a small change, but no hold undoes the shift

A dropout in the capture path like the one of Section 75.16 disturbs a lock-in measurement in two ways. The zeros pass
through the demodulators' low-pass filters and disturb their outputs for about a settling time, and the frames lost
with them shift the input's frames for good. This subsection works out what holding the lock-in's data and the
feedback's output on a reported run would take, and what it would not fix. Nothing of it is built.

**The pieces are in place.**

- The lock-in bank restarts on a break. A piece of the capture stream that follows a break (`after_break`) starts
  every filter again and breaks every PLL's lock (`engine/src/live.cpp`, `lockin_piece`, from line 592;
  `lockin_restart`); its outputs count as settled again only after the chain's settling time (`lockin_settled`); and
  the lock-in stream, which the gateway records to disk, marks the break with a new session (`BLK_SESSION_START`), so
  that the record shows it.
- The overload flag shows how a suspicion can follow a demodulator's outputs. A clipped sample sets it, and it holds
  for 7 time constants of the sections, or $T + K(D-1)$ frames for a synchronous mean (`engine/src/lockin.cpp`, line
  204), in the status word that the gateway and the pages read (`live.cpp`, line 499, bit 4).
- The feedback controller holds its actuator while its fast measurement is not valid, and once valid outputs return it
  rebases, keeping the actuator and the integral (`engine/src/feedback.cpp`, lines 484 to 511).

**Where the run must be known.** The check finds a run in the capture thread as the ingest writes a packet's frames
(`zero_runs_scan`) and reports it to the gateway through the event ring. The feedback's fast lock-in is fed in the same
thread at the end of the same call (`fast_feed`, called last in `ingest_packet`), so the ingest can make the fast
measurement invalid before the frames with the run are demodulated, and the controller then holds by its existing
rule, with no other thread involved. The lock-in bank runs in the processing thread and reads the capture stream
through its block records, which the ingest writes before the frames; a flag in them would therefore come one read
late. A count of exact zeros in the bank's own feed (`lockin_feed`), one comparison per sample of each demodulated
channel as the overload flag makes, finds the run at the same sample, with the same rule and length (`kZeroRunFlag`).
The run is known at its 11th zero, so at most one output can come between its first zero and the 11th, and that
output's filter has seen at most 10 of the zeros.

**What the lock-in could do on a run.** These are the cases, none chosen (Table 17):

- start the affected demodulators' filters again at the run, as after a break, mark the lock-in stream with a new
  session, and let the settled flag wait the settling time: the data after the run come from fresh filters, and the
  record shows the cut;
- give the affected demodulators' outputs as NaN for the overload flag's hold after the run, as the bank gives the
  outputs of a demodulator whose means are not whole (`engine/src/lockin.h`, `LockinOutput`), with the filters running
  on: the record holds no value that the zeros touched;
- only flag the outputs for that hold, as the overload flag does, and leave the values and the record as they are.

**What no hold undoes.** The event of Section 75.16 took 48 frames and gave 24 zeros, so after it the input's frames
came 24 earlier against the output's. A demodulator whose reference is the generator's tone then reads its phase off by

$$
\Delta\varphi = 2\pi h f \, \frac{\Delta n}{f_s} \tag{292}
$$

where $h$ is the harmonic, $f$ the tone's frequency, $\Delta n$ the frames lost net and $f_s$ the sample rate. For
$h = 1$, $f = 1$ kHz, $\Delta n = 48 - 24 = 24$ and $f_s = 192$ kHz,

$$
\Delta\varphi = 2\pi \times 1 \times 1000\ \mathrm{Hz} \times \frac{24}{192\,000\ \mathrm{Hz}} = \frac{\pi}{4}
= 0.785\ \mathrm{rad} ,
$$

45°, for the rest of the stream. A hold only moves the moment at which that step shows. The run's length does not give
$\Delta n$ (here 24 zeros against a step of $-24$ frames), so only a new measurement of the delay between output and
input after the run (the bank's $\Delta$, `lockin_set_delta`) could undo the step. A demodulator on a PLL reference
finds its phase again when a restart breaks the lock, and a ratio of two demodulators on inputs of the same capture
stream does not see the step, since both inputs lose the same frames. Playback slips that come back through the
converters give no exact zeros (Section 69.5) and so set off no hold; with the playback-first flag the E2x2 had none
in 5.8 hours (Section 75.16).

**The size of the change.** The feedback's hold is a call from the ingest when a run is reported, and a check. The
lock-in's is a count in `lockin_feed` with one of the three actions above, the status bit or the stream's new session
for the pages and the record, and checks in `core_checks` alike for each. Both build on mechanisms that exist, and
neither changes how the threads work together. Which action the lock-in takes, and whether the feedback holds as well,
are open (Table 17).
"""

ROW_16BIT_PREFIX = "| Runs of exact zeros on a 16-bit converter (Section 77.4) |"
ROW_NEW = ("| Holding the lock-in and the feedback on a run of exact zeros (Section 77.5) | Start the affected demodulators "
           "again and mark the lock-in stream; give their outputs as NaN for the overload flag's hold; or only flag them; "
           "and whether the feedback's actuator holds as well | Before it is built |\n")

ANCHOR_ROW = "| `e2x2_rate/notes_zero_check_back.py` |"
ROW = ("| `e2x2_rate/notes_zero_run_lockin_hold.py` | Adds plan Section 77.5 (holding the lock-in's data and the "
       "feedback's output on a reported run of exact zeros: the mechanisms in place, where the run must be known, the "
       "lock-in's cases, the phase step left by the frames lost, Eq. 292, the size of the change), a row of Table 17 "
       "and this row. Argument: the repository's root. | Historical |\n")


def eol(path):
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    p_eol, a_eol = eol(plan), eol(archive)
    if "### 77.5 " in p or "\\tag{292}" in p:
        sys.exit("Section 77.5 or Eq. 292 is already there")
    if p.count(END_774) != 1 or not p.endswith(END_774):
        sys.exit("the end of Section 77.4 is not the end of the plan, or not found once")
    rows = [ln for ln in p.splitlines() if ln.startswith(ROW_16BIT_PREFIX)]
    if len(rows) != 1:
        sys.exit(f"Table 17's 16-bit row: found {len(rows)} times")
    if a.count(ANCHOR_ROW) != 1:
        sys.exit("the archive row of notes_zero_check_back.py not found once")
    longest = max(len(ln) for ln in SECTION.splitlines())
    if longest > 120:
        sys.exit(f"a line of the new text has {longest} characters")
    p = p + SECTION
    p = p.replace(rows[0] + "\n", rows[0] + "\n" + ROW_NEW)
    j = a.index("\n", a.index(ANCHOR_ROW)) + 1
    a = a[:j] + ROW + a[j:]
    plan.write_text(p, encoding="utf-8", newline=p_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"Section 77.5 added (longest line {longest}), a row of Table 17, the archive row")


if __name__ == "__main__":
    main()
