"""framework_plan.md, Section 25's paragraph on order tracking: whole orders as the shaft's harmonics and suborders as
fractions of its speed [H13, pp. 9-10; H1, p. 8], why resampling at fixed angles keeps an order in one place while the
speed changes, and how a resonance moves across the orders instead. The passage must match exactly once, or nothing
is written. Run from this folder."""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"
OLD = ("later test without running the machine at 120 RPM again [H12, p. 2-55]. A tachometer gives the shaft's position "
       "with\n")
NEW = ("later test without running the machine at 120 RPM again [H12, p. 2-55]. Whole orders are the shaft's harmonics, and an\n"
       "order map also shows suborders, fractions of the shaft's speed [H13, pp. 9–10], resolved in steps down to 1/128\n"
       "[H1, p. 8]. Resampling at fixed angles keeps an order in its place while the speed changes: a component of order $o$\n"
       "is $A\\cos(2\\pi o \\theta + \\varphi_0)$, $\\theta$ the shaft's angle in revolutions, so its frequency in time,\n"
       "$o\\,n/60$ with $n$ in RPM, moves with the speed and smears across an FFT's bins during a run-up, while against\n"
       "$\\theta$ it stays at $o$ cycles per revolution. A resonance of the structure keeps its frequency instead, and so\n"
       "moves across the orders as the speed changes. A tachometer gives the shaft's position with\n")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("plan: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    if text.count(OLD) != 1:
        sys.exit(f"plan: the passage found {text.count(OLD)} times, expected 1; nothing written")
    if max(len(l) for l in NEW.split("\n")) > 120:
        sys.exit("plan: a new line over 120 characters; nothing written")
    text = text.replace(OLD, NEW)
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print("plan: Section 25's order-tracking paragraph extended")


if __name__ == "__main__":
    main()
