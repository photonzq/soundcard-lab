"""The one-off explorations run inline while building the frame-drops note (e2x2_frame_drops.md), kept as functions so
that they can be run again. Each prints what it found; none writes into the repository except `previews`, which
writes reduced copies of figures into a folder given on the command line.

    python explore_oneoffs.py windows_records SLIP_TEST_DIR
        the structure of windows/compare.json, the records per Windows results file, and the failed starts per file
        (how the arguments of the Windows figure were recovered)
    python explore_oneoffs.py png_diff OLD.png NEW.png
        whether two renders have the same size and the bounding box of the pixels that differ (re-renders against the
        committed figures; a box around the changed text only means the arguments are right)
    python explore_oneoffs.py previews OUTDIR PNG [PNG ...]
        a copy of each figure at a quarter of its size in OUTDIR, for reading by eye
    python explore_oneoffs.py line_endings FILE [FILE ...]
        CRLF and LF counts of each file (before patching a file, to keep its line endings)
    python explore_oneoffs.py table_order NOTE.md
        the line of each table's first citation, skipping the plan's tables (forward references show as out of order)"""
import json
import re
import sys
from pathlib import Path


def windows_records(slip_dir):
    d = Path(slip_dir) / "windows"
    comp = json.loads((d / "compare.json").read_text(encoding="utf-8"))
    for group, val in comp.get("windows", {}).items():
        print(f"group {group!r}: openings {val.get('openings')}, stepped {val.get('stepped')}")
    for f in sorted(d.glob("*.jsonl")):
        rows = [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
        failed = [str(r.get("failed"))[:70] for r in rows if r.get("failed")]
        print(f"{f.name}: {len(rows)} lines, {len(rows) - len(failed)} recorded, first {rows[0].get('started')}, "
              f"failed {failed}")


def png_diff(a, b):
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    print(ia.size, ib.size, ImageChops.difference(ia, ib).getbbox() if ia.size == ib.size else "sizes differ")


def previews(out, pngs):
    from PIL import Image
    Path(out).mkdir(parents=True, exist_ok=True)
    for p in pngs:
        im = Image.open(p)
        w, h = im.size
        im.resize((w // 4, h // 4)).save(Path(out) / Path(p).name)
        print("wrote", Path(out) / Path(p).name)


def line_endings(files):
    for f in files:
        b = Path(f).read_bytes()
        print(f, "CRLF", b.count(b"\r\n"), "LF", b.count(b"\n"))


def table_order(note):
    t = Path(note).read_text(encoding="utf-8").split("\n## References\n")[0]
    first = {}
    for m in re.finditer(r"Tables? (\d+)", t):
        pre = t[max(0, m.start() - 40):m.start()]
        if "framework_plan.md" in pre or "plan's" in pre:
            continue
        n = int(m.group(1))
        if n not in first:
            first[n] = t.count("\n", 0, m.start()) + 1
    print(sorted(first.items(), key=lambda kv: kv[1]))


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    {"windows_records": lambda: windows_records(args[0]), "png_diff": lambda: png_diff(args[0], args[1]),
     "previews": lambda: previews(args[0], args[1:]), "line_endings": lambda: line_endings(args),
     "table_order": lambda: table_order(args[0])}[cmd]()


if __name__ == "__main__":
    main()
