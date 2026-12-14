"""The mix knob's frames in a log of hid_windows_watch.py (framework_plan.md, Section 66.5): the count of changes of
register 11 01, their range, the step sizes, the times of the first and last, and the gaps between changes while the
knob turned (below 0.5 s). Argument: the log file."""
import re
import sys

ev = [(float(t), int(v)) for t, v in
      re.findall(r"t =\s+([\d.]+) s: 11 01 = (-?\d+)", open(sys.argv[1], encoding="utf-8").read())]
vals = [v for _, v in ev]
steps = [b - a for a, b in zip(vals, vals[1:])]
gaps = [round((t2 - t1) * 1000) for (t1, _), (t2, _) in zip(ev, ev[1:])]
print("changes:", len(ev), "range", min(vals), "to", max(vals), "from", vals[0], "to", vals[-1])
print("step sizes:", sorted(set(steps)))
print("first at t =", ev[0][0], "s, last at", ev[-1][0], "s")
small = sorted(g for g in gaps if g < 500)
print("gap between changes while turning: min", small[0], "ms, median", small[len(small) // 2], "ms")
