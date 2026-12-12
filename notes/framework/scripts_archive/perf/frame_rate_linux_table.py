"""The Linux tables of performance_review.md, "Faster frame rates": perf_matrix.py's summaries over the cable and over
Wi-Fi side by side (the gateway and the engine on the Linux computer, the page on the Windows one).

    python frame_rate_linux_table.py CABLE_DIR WIFI_DIR > table.md"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
c = {s["case"]: s for s in json.loads((Path(sys.argv[1]) / "summary.json").read_text(encoding="utf-8"))}
w = {s["case"]: s for s in json.loads((Path(sys.argv[2]) / "summary.json").read_text(encoding="utf-8"))}


def pair(a, b, key, d=1):
    fa = "-" if a is None or a.get(key) is None else f"{a[key]:.{d}f}"
    fb = "-" if b is None or b.get(key) is None else f"{b[key]:.{d}f}"
    return f"{fa}, {fb}"


print("| `--fps` | Persistence | `--persist-rate` | Pictures received | Scope traces received | Drawn frames | Received (kB/s) "
      "| Spectrogram interval sd (ms) | Main thread (%) | Browser CPU (%) | Engine CPU (%) | Gateway CPU (%) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for k, a in c.items():
    b = w.get(k)
    if "error" in a:
        continue
    pers = {"off": "off", "records:32": "32 traces", "infinite:0": "infinite"}[a["persist"]]
    rate = "-" if a["persist"] == "off" else str(a["rate"])
    pic = "-" if a["persist"] == "off" else pair(a, b, "pictures_per_s")
    print(f"| {a['fps']} | {pers} | {rate} | {pic} | {pair(a, b, 'scope_per_s')} | {pair(a, b, 'drawn_per_s')} "
          f"| {pair(a, b, 'rx_kB_per_s', 0)} | {pair(a, b, 'spectrogram_sd_ms')} | {pair(a, b, 'main_busy_pct')} "
          f"| {pair(a, b, 'browser_cpu_pct', 0)} | {pair(a, b, 'engine_cpu_pct')} | {pair(a, b, 'gateway_cpu_pct')} |")
