"""The merge of main's "The pages on weak computers" (1a29f16) with the benchmark again on the Linux computer in
performance_review.md: both sections kept, main's first; the benchmark's figure becomes Figure 4 (main took Figure 3),
and its paragraph on the page cites the main page's own work that main's section measured before and after the display
changes. Run in a clone whose merge stopped on this file: python perf_linux_again_merge.py <repository root>
"""
import re
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes/framework/performance_review.md"
s = p.read_text(encoding="utf-8")
m = re.search(r"^<<<<<<< HEAD\n(.*?)^=======\n(.*?)^>>>>>>> origin/main\n", s, flags=re.S | re.M)
if not m:
    raise SystemExit("no conflict block")
ours, theirs = m.group(1), m.group(2)
for a, b in [
    ("![Figure 3](figures/performance_linux_again.png)", "![Figure 4](figures/performance_linux_again.png)"),
    ("Figure 3. The benchmark on the Linux computer over the wireless network,",
     "Figure 4. The benchmark on the Linux computer over the wireless network,"),
    ("""Three causes can share this: the
15 % to 30 % more traces it handled, the pages' new display code (the shared frame clock of `display.js`, which
schedules every plot that changed in one frame), and other programs on the laptop, where other sessions of work were
running builds and checks during the run. A profile of the main page alone (`perf_profile.py --pages main
--cpu-profile`, on an otherwise idle laptop) would tell them apart; it is the next measurement to make.""",
     """The pages' new display code is an
unlikely cause: the section above measured the main page's own work before and after it on the Linux computer, at the
full clock and with the same animation-frame loop, and found the main thread busy 18.8 % before and 17.3 % after. That
leaves the 15 % to 30 % more traces the page handled here and the laptop's other load, since other sessions of work
were running builds and checks on it during the run; a profile of the main page alone on an otherwise idle laptop
(`perf_profile.py --pages main --cpu-profile`) would separate the two."""),
]:
    if ours.count(a) != 1:
        raise SystemExit(f"not found once in our side:\n{a[:80]}")
    ours = ours.replace(a, b)
merged = theirs.rstrip("\n") + "\n\n" + ours
s = s[:m.start()] + merged + s[m.end():]
if "<<<<<<<" in s or ">>>>>>>" in s:
    raise SystemExit("markers left")
p.write_text(s, encoding="utf-8")
print("performance_review.md merged")
