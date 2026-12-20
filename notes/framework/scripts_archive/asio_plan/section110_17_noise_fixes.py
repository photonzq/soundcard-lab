"""Wording fixes in plan Section 110.17's paragraph on the run with noise (section110_17_noise.py): the heading names
the analog and the digital loop, the offset's sentence agrees in number, the two analog qualities are tied to their
inputs, and the long callback is given as a share of the half. Refuses unless every anchor occurs exactly once; then
nothing is written. Keeps the plan's line endings.

    python section110_17_noise_fixes.py"""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
PAIRS = [
    ("**With noise on the outputs, the E2x2's loops come back 52.7 and 75 frames sooner than the driver's latencies\n"
     "say.**",
     "**With noise on the outputs, the E2x2's analog and digital loops come back 52.7 and 75 frames sooner than the\n"
     "driver's latencies say.**"),
    ("Eq. (447)'s offset, and every mapping built on the driver's latencies, the stamps' among\n"
     "them, is therefore off by 52.7 frames (0.275 ms) on this path.",
     "Eq. (447)'s offset is therefore off by 52.7 frames (0.275 ms) on this path, and so is\n"
     "every mapping built on the driver's latencies, the stamps' among them."),
    ("and the quality is\n  0.6915 and 0.6969.",
     "and the quality is\n  0.6915 on input 1 and 0.6969 on input 2."),
    ("One callback took 0.658 ms, half the\nhalf, against 0.100 ms at most with silent outputs.",
     "One callback took 0.658 ms, 49 % of\nthe half, against 0.100 ms at most with silent outputs."),
]


def main():
    raw = PLAN.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, _ in PAIRS:
        if text.count(old) != 1:
            sys.exit(f"an anchor occurs {text.count(old)} times: nothing written\n{old[:80]}")
    for old, new in PAIRS:
        text = text.replace(old, new)
    PLAN.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Section 110.17: wording fixed")


if __name__ == "__main__":
    main()
