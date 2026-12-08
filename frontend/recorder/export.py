"""Export a recording's raw frames as a WAV file (32-bit float) or, past the WAV limit of 2^32 bytes, as RF64 (EBU Tech
3306), with the sample rate and channels from its sidecar (notes/framework/recording.md, Section 5).

    python frontend/recorder/export.py NAME_input.json [--format auto|wav|rf64] [--out FILE]

The sidecar and the block log stay beside the export; the export holds the samples only."""
import argparse
import json
import struct
import sys
from pathlib import Path

WAVE_FORMAT_IEEE_FLOAT = 3
CHUNK = 16 * 1024 * 1024


def fmt_chunk(rate, channels):
    """fmt chunk of 32-bit float samples, with cbSize = 0 as for any format other than PCM."""
    block = channels * 4
    return b"fmt " + struct.pack("<IHHIIHHH", 18, WAVE_FORMAT_IEEE_FLOAT, channels, rate, rate * block, block, 32, 0)


def export(sidecar, out=None, fmt="auto"):
    side = json.loads(Path(sidecar).read_text(encoding="utf-8"))
    raw = Path(sidecar).with_name(side["files"]["samples"])
    rate, channels = int(side["sample_rate"]), int(side["channels"])
    data_bytes = raw.stat().st_size
    frames = data_bytes // (channels * 4)
    fmtc = fmt_chunk(rate, channels)
    fact = b"fact" + struct.pack("<II", 4, frames & 0xFFFFFFFF)
    wav_riff = 4 + len(fmtc) + len(fact) + 8 + data_bytes
    if fmt == "auto":
        fmt = "wav" if wav_riff < 2 ** 32 else "rf64"
    out = Path(out) if out else raw.with_suffix(".wav")
    with open(raw, "rb") as src, open(out, "wb") as dst:
        if fmt == "wav":
            if wav_riff >= 2 ** 32:
                raise ValueError("too long for a WAV file: use rf64")
            dst.write(b"RIFF" + struct.pack("<I", wav_riff) + b"WAVE" + fmtc + fact)
            dst.write(b"data" + struct.pack("<I", data_bytes))
        else:
            ds64 = b"ds64" + struct.pack("<IQQQI", 28, 0, data_bytes, frames, 0)  # RIFF size filled in below
            dst.write(b"RF64" + struct.pack("<I", 0xFFFFFFFF) + b"WAVE" + ds64 + fmtc + fact)
            dst.write(b"data" + struct.pack("<I", 0xFFFFFFFF))
        while True:
            b = src.read(CHUNK)
            if not b:
                break
            dst.write(b)
        if data_bytes % 2:
            dst.write(b"\0")  # chunks are padded to an even length
        if fmt == "rf64":
            total = dst.tell()
            dst.seek(20)  # ds64 body: riffSize, the file's size less 8
            dst.write(struct.pack("<Q", total - 8))
    return out, fmt, frames


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sidecar")
    ap.add_argument("--format", choices=("auto", "wav", "rf64"), default="auto")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out, fmt, frames = export(a.sidecar, a.out, a.format)
    print(f"wrote {out} ({fmt}, {frames} frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
