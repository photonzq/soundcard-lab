"""Write the minimarathon's results (stream_live_check.py --pure --minutes 10 --report) into plan Section 48.2: a
paragraph, Table 97 with one row per record given, and Figure 138 (fig_stream_playback.py's plot of the first record).
Run from the repository's root: python stream_minimarathon_notes.py <repository root> <label>=<record.json> ...
The labels name the computers (for example Windows=mini_win.json Linux=mini_linux.json); the table's rows follow.
"""
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
RUNS = [(a.split("=", 1)[0], json.loads(Path(a.split("=", 1)[1]).read_text(encoding="utf-8"))) for a in sys.argv[2:]]


def summary(r):
    # the steady state: away from the first 3 s (the prefill) and the last 7 s (the ring draining after the file's last
    # frame was written)
    dur = r["frames"] / r["fs"]
    s = [x for x in r["seconds"] if x.get("state") == "playing" and x.get("position_s") is not None and
         3.0 <= x["position_s"] <= dur - 7.0]
    fill = [x["fill_s"] for x in s if x.get("fill_s") is not None]
    eng = [x["engine_cpu"] for x in s if x.get("engine_cpu") is not None]
    gw = [x["gateway_cpu"] for x in s if x.get("gateway_cpu") is not None]
    rss = [x["gateway_rss_mb"] for x in s if x.get("gateway_rss_mb") is not None]
    mean = lambda v: sum(v) / len(v) if v else float("nan")
    return {"under": max((x.get("underruns") or 0) for x in r["seconds"]),
            "starved": max((x.get("starved_frames") or 0) for x in r["seconds"]),
            "fill_min": min(fill) if fill else float("nan"), "fill_mean": mean(fill),
            "eng": mean(eng), "gw": mean(gw), "rss_min": min(rss) if rss else float("nan"),
            "rss_max": max(rss) if rss else float("nan")}


rows = []
for label, r in RUNS:
    m = summary(r)
    rows.append(f"| {label} | {r['fs']} | {r['frames']:,} | {r['compared']:,} | {r['mismatched']} | {r['missed']} | "
                f"{m['under']} | {m['starved']} | {m['fill_min']:.2f} / {m['fill_mean']:.2f} | {m['eng']:.2f} | "
                f"{m['gw']:.2f} | {m['rss_min']:.0f} to {m['rss_max']:.0f} | {'yes' if r['ended'] else 'no'} |")
first_label, first = RUNS[0]
m0 = summary(first)
text = f"""
**The minimarathon.** A file played without a break for ten minutes, as the user asked: `stream_live_check.py --pure
--minutes 10 --level-dbfs -15` writes a float32 two-channel file of tones at 997 Hz and 1499 Hz, each at $-15$ dBFS
peak, plays it with its second channel on a new row (outputs 1 and 2) through the engine and gateway it starts, and
compares every frame the engine rendered with the file's, reading the output ring every 20 ms. Each second it records
the position, the frames read ahead, the underruns and the frames compared, differing and missed, and the engine's and
the gateway's processor use (`psutil`, in % of one core). Table 97 gives the results, Figure 138 the
{first_label} run's record.

*Table 97. The minimarathon: ten minutes of a two-channel file at $-15$ dBFS, every frame compared with the file.
Read ahead: least and mean in the steady state (from 3 s to 7 s before the end, outside the prefill and the final
drain); processor and memory: over the same seconds.*

| Computer | $f_s$ (Hz) | Frames in the file | Frames compared | Differing | Missed by the reader | Underruns | Gap frames | Read ahead (s) | Engine (% of a core) | Gateway (% of a core) | Gateway memory (MB) | Ended by itself |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + f"""

![Figure 138](figures/framework_stream_minimarathon.png)

*Figure 138. The minimarathon on {first_label}: the frames read ahead in the ring (top) and the engine's and the
gateway's processor use (bottom) against the position in the file. Drawing: `scripts_archive/fig_stream_playback.py`
from the run's record.*

"""
plan = ROOT / "notes/framework/framework_plan.md"
s = plan.read_text(encoding="utf-8")
anchor = "## 49. Loudspeaker Thiele"
if s.count(anchor) != 1 or "**The minimarathon.**" in s:
    raise SystemExit("the anchor is not there once, or the paragraph is there already")
s = s.replace(anchor, text.lstrip("\n") + anchor)
plan.write_text(s, encoding="utf-8")
print("plan Section 48.2: the minimarathon's paragraph, Table 97 and Figure 138 written")
