"""The Windows table of performance_review.md, "Faster frame rates": perf_matrix.py's summaries with the engine before
and after its timing fix, the pictures, scope traces and engine CPU of both, the other columns after.

    python frame_rate_table.py BEFORE_DIR AFTER_DIR > table.md"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
b = {s["case"]: s for s in json.loads((Path(sys.argv[1]) / "summary.json").read_text(encoding="utf-8"))}
a = {s["case"]: s for s in json.loads((Path(sys.argv[2]) / "summary.json").read_text(encoding="utf-8"))}
print("| `--fps` | Persistence | `--persist-rate` | Pictures received, before → after | Scope traces received, before → after "
      "| Drawn frames | Received (kB/s) | Main thread (%) | Browser CPU (%) | Engine CPU (%), before → after | Gateway CPU (%) |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for k, s in a.items():
    o = b[k]
    pers = {"off": "off", "records:32": "32 traces", "infinite:0": "infinite"}[s["persist"]]
    rate = "-" if s["persist"] == "off" else str(s["rate"])
    pic = "-" if s["persist"] == "off" else f"{o['pictures_per_s']:.1f} → {s['pictures_per_s']:.1f}"
    print(f"| {s['fps']} | {pers} | {rate} | {pic} | {o['scope_per_s']:.1f} → {s['scope_per_s']:.1f} | {s['drawn_per_s']:.1f} "
          f"| {s['rx_kB_per_s']:.0f} | {s['main_busy_pct']:.1f} | {s['browser_cpu_pct']:.0f} | {o['engine_cpu_pct']:.1f} → "
          f"{s['engine_cpu_pct']:.1f} | {s['gateway_cpu_pct']:.1f} |")
