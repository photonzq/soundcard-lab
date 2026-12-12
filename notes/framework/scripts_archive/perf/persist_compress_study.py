"""How well the persistence pictures compress, and what it costs: zero-run coding (runs of zero bytes as a count,
then a count of literal bytes and the bytes), zlib (deflate) at levels 1 and 6 on the raw bytes, and zlib level 1
after the zero-run coding. Reads the pictures that frontend/tools/persist_measure.py --save-pictures kept.

    python compress_study.py DIR"""
import sys
import time
import zlib
from pathlib import Path

import numpy as np


def varint(n, out):
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)


def zero_runs(b):
    """Tokens: (zero run, literal count, literal bytes) until the end."""
    z = b == 0
    # boundaries between zero and non-zero stretches
    edges = np.flatnonzero(np.diff(z.astype(np.int8))) + 1
    starts = np.concatenate(([0], edges))
    ends = np.concatenate((edges, [len(b)]))
    out = bytearray()
    i = 0
    n = len(starts)
    zrun = 0
    while i < n:
        s, e = starts[i], ends[i]
        if z[s]:
            zrun = e - s
            i += 1
            if i < n:
                s, e = starts[i], ends[i]
                varint(int(zrun), out)
                varint(int(e - s), out)
                out += b[s:e].tobytes()
                i += 1
            else:
                varint(int(zrun), out)
                varint(0, out)
        else:
            varint(0, out)
            varint(int(e - s), out)
            out += b[s:e].tobytes()
            i += 1
    return bytes(out), n


def main():
    d = Path(sys.argv[1])
    print(f"{'case':28s} {'raw kB':>7s} {'lit %':>6s} {'runs':>6s} {'zrun kB':>8s} {'z1 kB':>7s} {'z1 ms':>6s} "
          f"{'z6 kB':>7s} {'z6 ms':>6s} {'zrun+z1 kB':>10s} {'zrun+z1 ms':>10s}")
    for f in sorted(d.glob("*.npz")):
        a = np.load(f)
        vals = a["values"]
        rows = []
        for k in range(vals.shape[0]):
            b = np.ascontiguousarray(vals[k].reshape(-1))
            raw = b.tobytes()
            zr, runs = zero_runs(b)
            t = time.perf_counter()
            for _ in range(5):
                z1 = zlib.compress(raw, 1)
            t1 = (time.perf_counter() - t) / 5
            t = time.perf_counter()
            for _ in range(5):
                z6 = zlib.compress(raw, 6)
            t6 = (time.perf_counter() - t) / 5
            t = time.perf_counter()
            for _ in range(5):
                zz = zlib.compress(zr, 1)
            tz = (time.perf_counter() - t) / 5
            rows.append((len(raw), float(np.mean(b != 0)), runs, len(zr), len(z1), t1, len(z6), t6, len(zz), tz))
        r = np.mean(np.array(rows), axis=0)
        print(f"{f.stem:28s} {r[0]/1e3:7.1f} {100*r[1]:6.1f} {r[2]:6.0f} {r[3]/1e3:8.1f} {r[4]/1e3:7.1f} "
              f"{1e3*r[5]:6.2f} {r[6]/1e3:7.1f} {1e3*r[7]:6.2f} {r[8]/1e3:10.1f} {1e3*r[9]:10.2f}")


if __name__ == "__main__":
    main()
