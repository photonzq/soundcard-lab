"""framework_plan.md: Section 44, a time channel (planned): how precisely the computer's clock gives a sample's time,
the design that records a GPS pulse beside the signal, and the choices left; Eqs. 145-147, Figures 117-119, Tables
85-86, references TS1 and TS2. Argument: the section's text file. Run from the repository's root."""
import sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8").rstrip("\n") + "\n"
p = Path("notes/framework/framework_plan.md"); raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
o = "\n## References\n"
assert s.count(o) == 1
s = s.replace(o, "\n" + text + o)
refs = """- [TS1] chrony, Examples, last updated 2026-08-27: Section 1, "Client using public servers" (the system clock
  usually within a few milliseconds, significantly worse on asymmetric routes; 2 to 3 ms most of the time in the test,
  excursions to about 8 ms); Section 2, "Client using local server and software timestamping" (stable to about 2 µs, a
  constant error of about 5 µs from asymmetric software timestamps); Section 3, "Client using local server and hardware
  timestamping" (stable to a few tens of nanoseconds; about 250 ns against the server's reference clock if the error of
  asymmetric PCIe latency is not larger than 100 ns). https://chrony-project.org/examples.html
- [TS2] chrony, Frequently Asked Questions, last updated 2026-08-27: Section 2.7, "How can I improve the accuracy of
  the system clock with NTP sources?" (the `hwtimestamp` directive; with hardware timestamping, good switches and short
  polling, sub-microsecond accuracy and stability of a few tens of nanoseconds might be possible).
  https://chrony-project.org/faq.html
"""
s = s.rstrip("\n") + "\n" + refs
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", p)
