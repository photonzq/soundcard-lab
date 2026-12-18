"""Section 89's remedy for a weak path, tried on a loop (framework_plan.md, Section 89.8): with an engine running, Align
delay (code 79) of the time given at the level given on output 1, found on input 1; the delay kept is read back; then a
stepped run (code 70) of 8 points from 100 Hz to 10 kHz on output 1, response input 1, no reference input, which uses
the delay kept and plays no pilot. Prints each reply and end, and the run's offset from the FRA status.

Run on the computer under test, from the repository's frontend folder, with an engine running:
    python linux_align_probe.py [Align time s, default 3] [level dBFS, default -16]
"""
import sys
import time

sys.path.insert(0, ".")
from scm_client.engine import Engine  # noqa: E402

T = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
LEVEL = float(sys.argv[2]) if len(sys.argv) > 2 else -16.0
CMD_FRA_START, CMD_FRA_STATUS, CMD_FRA_ALIGN = 70, 72, 79
PHASES = ["idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing"]
packed = (1 << 32) | 0  # output 1


def wait_end(eng, limit):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        s = eng.command(CMD_FRA_STATUS, 0, (), (0,))
        phase = int(s["results"][1])
        if phase in (3, 4, 5):
            return PHASES[phase], s["reply"], int(s["results"][2]), int(s["results"][3])
        time.sleep(0.25)
    return "timeout", "", 0, 0


eng = Engine("align-probe")
eng.connect()
r = eng.command(CMD_FRA_ALIGN, 0, (LEVEL, T), (1, packed, 0, 0))
print(f"Align delay {T:g} s at {LEVEL:g} dBFS:", r["reply"])
print("  its end:", wait_end(eng, T + 15))
k = eng.command(CMD_FRA_ALIGN, 0, (), (0,))
print(f"  delay kept: {k['results'][0]} frames, quality {k['results'][1]:.4f} (6/sqrt(N) = {6 / (T * 48000) ** 0.5:.4f}),"
      f" age {k['results'][2]:.1f} s, packed {int(k['results'][3])}")
r = eng.command(CMD_FRA_START, 0, (100.0, 10000.0, LEVEL, 0.07, 0.24, 0.0), (8, packed, 0, -1))
print("stepped run, 8 points, one input:", r["reply"], "run", int(r["results"][0]))
print("  its end:", wait_end(eng, 60))
eng.close()
