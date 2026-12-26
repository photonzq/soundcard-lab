"""The meters' reference data of the gateway's meters check (gateway/checks/data/filter_meters.json) with the fields
that results layout version 15 adds to the meters message (framework_plan.md, Section 155.11; interfaces.md, Section
19.2): per channel "over", a true peak above full scale while no sample reached it (bit 8 of column 0, the flags),
after "clipped"; and "peaks", how the interval's peaks were read (column 36: 0 samples, 1 parabola, 2 oversample; a
result without the column reads "samples"), after "channels". The Python gateway that first wrote the file is retired,
so the file is kept as maintained data, in the compact form it has. Run once; it stops if the fields are there.

    python update_filter_meters_reference.py <repository root>
"""
import json
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "gateway" / "checks" / "data" / "filter_meters.json"
NAMES = {0: "samples", 1: "parabola", 2: "oversample"}

text = PATH.read_text(encoding="utf-8")
data = json.loads(text)
if json.dumps(data, separators=(",", ":")) != text:
    sys.exit("the file is not in the compact form this script writes back")
for case in data["decode"]:
    decoded = case["decoded"]
    if "peaks" in decoded:
        sys.exit("the fields are there already")
    rows = []
    for values, channel in zip(case["values"], decoded["channels"]):
        row = {}
        for key, value in channel.items():
            row[key] = value
            if key == "clipped":
                row["over"] = (int(values[0]) & 8) != 0
        rows.append(row)
    decoded["channels"] = rows
    first = case["values"][0]
    decoded["peaks"] = NAMES.get(int(first[36]) if len(first) > 36 else 0, "samples")
PATH.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8", newline="")
print(f"{PATH.name}: over and peaks in {len(data['decode'])} decoded results")
