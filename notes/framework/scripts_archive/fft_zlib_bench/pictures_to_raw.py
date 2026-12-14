"""Writes the persistence pictures that frontend/tools/persist_measure.py --save-pictures kept (<case>.npz: w, h and
values, one picture per row, channel by channel) as raw bytes for compbench (performance_review.md, "The FFT engines
and zlib on the Linux computer"): <case>.raw holds the pictures one after another, each as the gateway codes it (all
channels, row by row), and index.txt one line per case: the case, the bytes of one picture and the number of pictures.

    python pictures_to_raw.py <folder of .npz> <output folder>
"""
import sys
from pathlib import Path

import numpy as np


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    lines = []
    for f in sorted(src.glob("*.npz")):
        d = np.load(f)
        v = np.ascontiguousarray(d["values"], dtype=np.uint8)
        pictures = v.reshape(v.shape[0], -1)  # each picture: its channels one after another, as the gateway codes it
        (dst / f"{f.stem}.raw").write_bytes(pictures.tobytes())
        lit = float((pictures > 0).mean()) * 100.0
        lines.append(f"{f.stem} {pictures.shape[1]} {pictures.shape[0]}")
        print(f"{f.stem}: {pictures.shape[0]} pictures of {pictures.shape[1]} bytes "
              f"({int(d['w'][0])} x {int(d['h'][0])} per channel), {lit:.2f} % lit")
    (dst / "index.txt").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
