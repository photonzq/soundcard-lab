"""Add a computer's minimarathon (stream_live_check.py --pure --report) as a row of plan Table 97, after the rows there,
with the same summary as stream_minimarathon_notes.py (the steady state from 3 s to 7 s before the end), and print the
figures for the paragraph that reads the results.
Run from the repository's root: python stream_minimarathon_add_row.py <repository root> <label> <record.json>
"""
import json
import sys
from pathlib import Path

ROOT, LABEL, REC = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
r = json.loads(REC.read_text(encoding="utf-8"))
dur = r["frames"] / r["fs"]
s = [x for x in r["seconds"] if x.get("state") == "playing" and x.get("position_s") is not None and
     3.0 <= x["position_s"] <= dur - 7.0]
fill = [x["fill_s"] for x in s if x.get("fill_s") is not None]
eng = [x["engine_cpu"] for x in s if x.get("engine_cpu") is not None]
gw = [x["gateway_cpu"] for x in s if x.get("gateway_cpu") is not None]
rss = [x["gateway_rss_mb"] for x in s if x.get("gateway_rss_mb") is not None]
mean = lambda v: sum(v) / len(v)
under = max((x.get("underruns") or 0) for x in r["seconds"])
starved = max((x.get("starved_frames") or 0) for x in r["seconds"])
row = (f"| {LABEL} | {r['fs']} | {r['frames']:,} | {r['compared']:,} | {r['mismatched']} | {r['missed']} | {under} | "
       f"{starved} | {min(fill):.2f} / {mean(fill):.2f} | {mean(eng):.2f} | {mean(gw):.2f} | {min(rss):.0f} to "
       f"{max(rss):.0f} | {'yes' if r['ended'] else 'no'} |")
plan = ROOT / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
head = "| Computer | $f_s$ (Hz) | Frames in the file |"
i = t.index(head)
j = t.index("\n\n", i)  # the end of the table
if f"\n| {LABEL} |" in t[i:j]:
    raise SystemExit(f"Table 97 has a row for {LABEL} already")
t = t[:j] + "\n" + row + t[j:]
plan.write_text(t, encoding="utf-8")
print(row)
print(f"steady fill {min(fill):.3f}-{max(fill):.3f} s, engine {mean(eng):.2f} % (max {max(eng):.1f}), gateway "
      f"{mean(gw):.2f} % (max {max(gw):.1f}), gateway memory {min(rss):.1f}-{max(rss):.1f} MB")
