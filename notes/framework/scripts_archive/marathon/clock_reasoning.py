"""framework_plan.md Section 41.5: which clock the card's -19.06 ppm is measured against, how well that clock keeps
UTC, and the one-crystal reading stated as the inference it is. Run from the repository's root."""
from pathlib import Path
p = Path("notes/framework/framework_plan.md"); raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
o = """the size of the card's offset. The machine's timer is sped up by 19.05 ppm to keep time, and the card, left as it is,
then appears 19.06 ppm slow: both run from the same crystal, which is about 19 ppm slow. For a recording this means
that its sample index is the card's time, and converting it to the machine's clock takes the rate fitted over the span
in question, which here moved by a few parts per million between the service's polls."""
n = """the size of the card's offset.

The measurement is a ratio: the card's frames counted against the seconds of `CLOCK_MONOTONIC`, and by itself it
cannot say which of the two runs off. What decides it is that `CLOCK_MONOTONIC` is not the machine's crystal as it is:
the kernel runs it from the uncorrected clock, `CLOCK_MONOTONIC_RAW`, sped up by the frequency correction $f$ that the
time service sets so that it keeps UTC. Over the run the service held it to UTC within a few milliseconds (its last
poll reported a jitter of 2.9 ms), so the mean rate over the $T = 10\\,800$ s is known to about

$$\\frac{2 \\times 2.9\\ \\mathrm{ms}}{10\\,800\\ \\mathrm{s}} = 0.5\\ \\mathrm{ppm},$$

taking an offset error of 2.9 ms at each end, and the card ran $-19.1 \\pm 0.5$ ppm against UTC: it is slow, not the
machine's clock. Against the uncorrected clock, $\\mathrm{MONOTONIC} = \\mathrm{RAW} \\times (1 + f)$ with $f = 19.05$
ppm, the card would read

$$-19.06\\ \\mathrm{ppm} + 19.05\\ \\mathrm{ppm} = -0.01\\ \\mathrm{ppm},$$

the same rate as the machine's own crystal. That points to one crystal, about 19 ppm slow, driving both the card's
sample clock and the machine's timer. It is an inference: $f$ was read once, after the run, and the card was not timed
against `CLOCK_MONOTONIC_RAW` directly. For a recording, the sample index is the card's time; converting it to the
machine's clock takes the rate fitted over the span in question, which here moved by a few parts per million between
the service's polls, and converting it to true time takes the card's own offset, here 19 ppm, 1.6 s a day."""
assert s.count(o) == 1
s = s.replace(o, n)
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", p)
