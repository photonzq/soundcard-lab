"""Copies the floor-flicker records (framework_plan.md, Section 63) into research_records/floor_flicker/: the per-frame
band levels engine/diagnostics/floor_flicker_tool wrote (frames_1000.csv, frames_997.csv), the rows of its spectra
that Figure 160 draws (SciPy's flat top in frames 20 to 22 and HFT144D in frame 20 of the 1 kHz tone), and the printed
outputs of the tool and of flicker_reference.py. Arguments: the tool's output folder and the two printed outputs."""
import argparse
import csv
import shutil
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "research_records" / "floor_flicker"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tool_out", type=Path)
    ap.add_argument("tool_printed", type=Path)
    ap.add_argument("reference_printed", type=Path)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("frames_1000.csv", "frames_997.csv"):
        shutil.copyfile(a.tool_out / name, OUT / name)
    keep = {("flattop", 20), ("flattop", 21), ("flattop", 22), ("hft144d", 20)}
    with open(a.tool_out / "spectra_1000.csv", newline="") as f, \
            open(OUT / "spectra_1000_figure.csv", "w", newline="") as g:
        r, w = csv.DictReader(f), None
        for row in r:
            if (row["window"], int(row["frame"])) in keep:
                if w is None:
                    w = csv.DictWriter(g, fieldnames=r.fieldnames)
                    w.writeheader()
                w.writerow(row)
    shutil.copyfile(a.tool_printed, OUT / "floor_flicker_tool_output.txt")
    shutil.copyfile(a.reference_printed, OUT / "flicker_reference_output.txt")
    for p in sorted(OUT.iterdir()):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
