"""Plan Section 162.7: the 2D drawing before and after the table of every code's colour, from the five runs of
sgram16_bench.py --coded --choices 2d (before: main 62dde517, run first, then after the first two runs of the other
had failed for a missing folder of the copied tree, twice more, the third between the two runs after the table; JSON
in the ignored research_records/waterfall_webgl/local/): for each window the time a row takes on the page, the draw
after a change of the colour map and the stream's processor time, as the mean of the runs with each run.

    python table_bench_summary.py
"""
import json
import statistics
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[2] / "research_records" / "waterfall_webgl" / "local"
RUNS = {"before": ["table_before.json", "table_before2.json", "table_before3.json"],
        "after": ["table_after.json", "table_after2.json"]}


def main():
    data = {}
    for which, names in RUNS.items():
        for n in names:
            for c in json.loads((LOCAL / n).read_text())["cases"]:
                if not c.get("skipped"):
                    data.setdefault((which, c["case"]), []).append(c)
    for case in ("1400x900@1", "1400x900@2", "2560x1350@1"):
        parts = []
        for which in ("before", "after"):
            runs = data[(which, case)]
            row = [r["parts"]["row_us"] for r in runs]
            cm = [r["parts"]["cmap_ms"] for r in runs]
            st = [r["stream"]["all"] for r in runs]
            parts.append(f"{which}: row {statistics.mean(row):5.1f} us ({', '.join(f'{v:.1f}' for v in row)}), "
                         f"colour map {statistics.mean(cm):5.1f} ms ({', '.join(f'{v:.1f}' for v in cm)}), "
                         f"stream {statistics.mean(st):4.1f} % ({', '.join(f'{v:.1f}' for v in st)})")
        b = statistics.mean(r["parts"]["row_us"] for r in data[("before", case)])
        a = statistics.mean(r["parts"]["row_us"] for r in data[("after", case)])
        bc = statistics.mean(r["parts"]["cmap_ms"] for r in data[("before", case)])
        ac = statistics.mean(r["parts"]["cmap_ms"] for r in data[("after", case)])
        print(f"{case:12s} " + "  ".join(parts) + f"  -> row x{a / b:.2f}, colour map x{ac / bc:.2f}")


if __name__ == "__main__":
    main()
