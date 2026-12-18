"""race_audit.md: RACE-12, found while fixing RACE-1 (a command's result overwritten before its client reads it), with
its row in Tables 1 and 6, its section, and its options in Table 7. Outside the fixes agreed; no code changed.
Usage: python note_race12.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/race_audit.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def once(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"{n} matches for {old[:70]!r}")
    s = s.replace(old, new)


ROW1_AFTER = ("| RACE-11 | A lossy reader can keep samples or block records that are being overwritten | ARM only (latent) | "
              "not on x86 | a release fence after each count publish |\n")
once(ROW1_AFTER, ROW1_AFTER +
     "| RACE-12 | A command's result can be overwritten before its client reads it (found while fixing RACE-1) | any CPU "
     "| rare in use; the check of the command ring fails on a loaded machine | the poll tells a reused record from a "
     "pending one and checks it again after the copy |\n")

SECTION = r"""## RACE-12. A command's result can be overwritten before its client reads it

This was found while fixing RACE-1, after the audit, and lies outside the fixes agreed (RACE-1 to RACE-11). Nothing has
been changed for it.

The command ring has 256 records. The engine finishes a command by setting its record's status and moving `done_count`
past it (`command_finish`, `engine/src/command_ring.h`). From then on the record counts as free: the room check of a
new reservation (reserved minus done below 256) lets the 256th command after it take the same record. The client reads
its result by polling the record (`command_poll` in `command_ring.h`, used by the gateway's `engine_link.cpp`;
`Engine.command` in `frontend/scm_client/engine.py`), and takes it only while the record's `seq` is its own number
plus one.

- **The interleaving.**
  1. Client A's command $n$ is executed, and its record holds the result.
  2. Before A polls again, A's thread is held up: descheduled, or stopped in a debugger.
  3. Client B sends 256 commands. Each waits for its own result, so the ring never holds more than two, and the 256th,
     command $n + 256$, takes A's record: its `seq` becomes 0, then $n + 257$.
  4. A polls. `seq` is not $n + 1$, so A reads "pending" until its timeout, although its command ran.

  There is a second form. If B's command takes the record while A is copying the result, after A checked `seq` and
  before the copy ends, A returns a mix of its own and B's fields as a finished command. Neither `command_poll` nor
  `Engine.command` reads `seq` again after the copy.
- **How it was found.** The check "command ring, two clients and the engine" (`check_ring` in
  `engine/diagnostics/command_checks.cpp`) failed once in the Windows build of RACE-1. Run alone, it passed 25 times out
  of 25. With four copies running at once on the machine's 8 logical processors, it failed in 9 runs of 32, and in 3
  runs of 32 with `command_submit` as it was before RACE-10, so the RACE-10 change did not bring it in. Every failure
  had all 6000 commands executed and one command timed out without its result, which is the first form above. The
  check's two clients send commands back to back, a few microseconds apart, so 256 of them pass within a few
  milliseconds, less than one time slice of the scheduler.
- **The consequence in use.** The gateway polls every 1 ms (about 15.6 ms on Windows) and the other clients (a Python
  script, the recorder) send commands at a similar pace, so 256 commands take seconds. A client would have to be held
  up that long. The page then reports a timeout for a command that ran, which is the case RACE-5 deals with. The torn
  result of the second form needs the hold-up to fall inside a copy of 256 bytes, and is far rarer still.

"""
once("## The fixes: their design, and the choices to make\n", SECTION +
     "## The fixes: their design, and the choices to make\n")

once("| RACE-11 | fixed:", "| RACE-11 | fixed:")  # Table 6 has its RACE-11 row
lines = s.split("\n")
t6 = [i for i, l in enumerate(lines) if l.startswith("*Table 6.")][0]
r11 = [i for i, l in enumerate(lines) if i > t6 and l.startswith("| RACE-11 | ")][0]
lines.insert(r11 + 1, "| RACE-12 | open: found while fixing RACE-1, outside the fixes agreed; the options are in Table 7, "
                      "none chosen |")
s = "\n".join(lines)

OPTIONS = r"""### RACE-12: a result whose record has been reused

The problem in plain terms: a finished command's record is free for the 256th command after it, whether or not its
client has read the result. A client held up that long waits for its timeout, and in a rarer case takes another
command's result. RACE-12 lies outside the fixes agreed, so these options wait for a decision.

*Table 7. The options for RACE-12.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| A. The poll recognises a reused record (recommended) | `command_poll` and `Engine.command` read `seq`, copy the record, and read `seq` again. A `seq` past $n + 1$, before or after the copy, means a later command has taken the record, and the poll answers at once with a new status, "result lost" (a return value only, never stored in the ring) | The client says at once that its command ran but its result was overwritten by later commands, instead of waiting 2 s and saying the engine did not answer. A torn result can no longer be taken. The result itself is still lost, so the page is corrected as after a timeout (RACE-5). The check counts lost results apart from wrong ones and fails only on wrong ones | `command_ring.h`, `engine.py`, the gateway's text for the new status (`engine_link.cpp`), the check, interfaces.md. No change of layout |
| B. A record is reused only after its client has read it | The client marks its record read. A reservation waits for that mark on the record it would take, and takes the record anyway after a time limit, for a client that died | No result is lost while its client lives. A client that is held up holds back every other client once the ring has wrapped round to its record, for up to the time limit | The record's layout (a read mark), `command_submit`, both clients and the abandon logic; the ring's version and interfaces.md |
| C. A larger ring | 4096 records instead of 256; the mapping grows from 64 KiB to 1 MiB | A client must be held up 16 times longer. Both forms stay possible | One constant; the mapping's size in interfaces.md |
| D. Only the check is changed | The check's clients pause between commands, or the check reports lost results without failing | The check stops failing on a loaded machine. The behaviour in use stays as described above | The check only |

Option A is recommended: it costs one more load per poll, closes the torn copy, and replaces a misleading timeout with
a clear message.

"""
once("## What was checked and found correct\n", OPTIONS + "## What was checked and found correct\n")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("RACE-12 written")
