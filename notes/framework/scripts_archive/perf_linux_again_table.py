"""The frame-rate benchmark on the Linux computer again (perf_matrix_remote.sh), beside the earlier run in
performance_review.md ("On the Linux computer", whose cells hold the cable's value, then the wireless network's): prints a
markdown table of the new run with the earlier values of the same link, and the figures the reading needs.
Run:  python perf_linux_again_table.py <performance_review.md> <summary.json> <link: cable|wifi>
"""
import json
import re
import sys
from pathlib import Path

review, summary, link = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
idx = 0 if link == "cable" else 1
text = review.read_text(encoding="utf-8")
sec = text[text.index("### On the Linux computer"):text.index("## The engine on weak computers")]
earlier = {}
for line in sec.splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) != 12 or not re.fullmatch(r"\d+", cells[0]):
        continue
    persist = {"off": "off", "32 traces": "records:32", "infinite": "infinite:0"}[cells[1]]
    rate = 10 if cells[2] == "-" else int(cells[2])

    def pick(c):
        if c in ("-", ""):
            return None
        parts = [p.strip() for p in c.split(",")]
        return float(parts[idx]) if len(parts) > idx else None

    earlier[(int(cells[0]), persist, rate)] = {
        "pictures": pick(cells[3]), "scope": pick(cells[4]), "drawn": pick(cells[5]), "rx": pick(cells[6]),
        "sg_sd": pick(cells[7]), "main": pick(cells[8]), "browser": pick(cells[9]), "engine": pick(cells[10]),
        "gateway": pick(cells[11])}
rows = json.loads(summary.read_text(encoding="utf-8"))
names = {"off": "off", "records:32": "32 traces", "infinite:0": "infinite"}
fmt = lambda v, d=1: "-" if v is None else f"{v:.{d}f}"
print("| `--fps` | Persistence | `--persist-rate` | Pictures received, earlier → now | Scope traces received, earlier → now "
      "| Drawn frames | Received (kB/s) | Spectrogram interval sd (ms) | Main thread (%), earlier → now | Browser CPU (%) "
      "| Engine CPU (%), earlier → now | Gateway CPU (%), earlier → now |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    key = (r["fps"], r["persist"], r["rate"])
    e = earlier.get(key, {})
    if "error" in r:
        print(f"| {r['fps']} | {names[r['persist']]} | {r['rate']} | failed ({r['error']}) |")
        continue
    pics = "-" if r["persist"] == "off" else f"{fmt(e.get('pictures'))} → {fmt(r['pictures_per_s'])}"
    print(f"| {r['fps']} | {names[r['persist']]} | {'-' if r['persist'] == 'off' else r['rate']} | {pics} | "
          f"{fmt(e.get('scope'))} → {fmt(r['scope_per_s'])} | {fmt(r['drawn_per_s'])} | {fmt(r['rx_kB_per_s'], 0)} | "
          f"{fmt(r.get('spectrogram_sd_ms'))} | {fmt(e.get('main'))} → {fmt(r['main_busy_pct'])} | "
          f"{fmt(r['browser_cpu_pct'], 0)} | {fmt(e.get('engine'))} → {fmt(r.get('engine_cpu_pct'))} | "
          f"{fmt(e.get('gateway'))} → {fmt(r.get('gateway_cpu_pct'))} |")
ok = [r for r in rows if "error" not in r]
print()
for k in ("drawn_per_s", "main_busy_pct", "engine_cpu_pct", "gateway_cpu_pct", "rx_kB_per_s"):
    v = [r[k] for r in ok if r.get(k) is not None]
    print(k, "min %.1f max %.1f" % (min(v), max(v)) if v else "none")
