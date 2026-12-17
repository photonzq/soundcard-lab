"""The raw impedances of the example set quoted in ../../calibration_file_format.md, Section 3.6 (its Eq. 3): for each
of the three frequencies and the open, short and load steps, h = H / H_thru and Z_raw = R h / (1 - h) with R the set's
cfg.r.ohm, printed with |H|, |H_thru| and |h|. (It was first run as a one-line command; kept here as the record.)

    python example_set_raw_impedance.py   (from this folder)
"""
import json
from pathlib import Path

d = json.loads((Path(__file__).resolve().parents[1].parent / "research_records" / "calibration_format" /
                "example_impedance_set.json").read_text(encoding="utf-8"))
R = d["cfg"]["r"]["ohm"]
st = d["steps"]
for i in range(len(st["thru"]["f"])):
    g = complex(st["thru"]["re"][i], st["thru"]["im"][i])
    for k in ("open", "short", "load"):
        H = complex(st[k]["re"][i], st[k]["im"][i])
        h = H / g
        Z = R * h / (1 - h)
        print(i, k, "|H|=%.6f |g|=%.6f |H/g|=%.6f Zraw=%s" % (abs(H), abs(g), abs(h), Z))
