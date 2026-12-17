"""Second part of the reference data's update for interfaces.md, Section 37 (after update_reference_data.py): the
snapshots' listing in files_snapshots.json gives each file's size in bytes, and each trace CSV of a snapshot grew by the
info line's two new keys, ', "written": "<ISO>", "written_unix": <Unix>' at the check's t0. The script adds that
length to every .csv entry of every listing, after checking it against the snapshot's scope.csv text in the reference
(its UTF-8 length must equal the new size), and rewrites the file in its own JSON form, as update_reference_data.py
does. Running it twice is refused by that same check.

    python update_reference_listing.py <repository root>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
DATA = Path(sys.argv[1]) / "gateway" / "checks" / "data"
NAME = "files_snapshots.json"


def iso_unix(t):
    import datetime as dt
    ms = round(t * 1000)
    x = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=ms)
    iso = x.astimezone(dt.timezone(dt.timedelta(minutes=-300))).isoformat(timespec="milliseconds")
    return iso, f"{ms // 1000}.{ms % 1000:03d}"


path = DATA / NAME
text = path.read_text(encoding="utf-8")
obj = json.loads(text)
for indent in (None, 1, 2, 4):
    for seps in ((", ", ": "), (",", ":"), (",", ": ")):
        for tail in ("", "\n"):
            if json.dumps(obj, indent=indent, separators=seps) + tail == text:
                kw, end = dict(indent=indent, separators=seps), tail
                break
        else:
            continue
        break
    else:
        continue
    break
else:
    raise SystemExit("no json.dumps settings give the file back unchanged")

iso, unix = iso_unix(obj["t0"])
grow = len(f', "written": "{iso}", "written_unix": {unix}'.encode("utf-8"))
changed = 0


def walk(x):
    global changed
    if isinstance(x, dict):
        if "files" in x and isinstance(x["files"], list) and all(isinstance(f, dict) for f in x["files"]):
            for f in x["files"]:
                if isinstance(f.get("file"), str) and f["file"].endswith(".csv") and isinstance(f.get("bytes"), int):
                    f["bytes"] += grow
                    changed += 1
        for v in x.values():
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)


walk(obj)
# the check: a snapshot's scope.csv text in the reference has the new size
sizes = {}


def find_scope(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "scope.csv" and isinstance(v, str):
                sizes.setdefault("text", len(v.encode("utf-8")))
            find_scope(v)
    elif isinstance(x, list):
        for v in x:
            find_scope(v)


find_scope(obj)
listed = [f["bytes"] for f in obj["listing"][0]["files"] if f["file"] == "scope.csv"]
print(f"t0 {obj['t0']}: each CSV grows by {grow} bytes; {changed} entries; scope.csv listed {listed[0]}, its "
      f"reference text {sizes.get('text')} bytes")
if not listed or sizes.get("text") != listed[0]:
    raise SystemExit("the listed size of scope.csv does not match its reference text: not written")
path.write_text(json.dumps(obj, **kw) + end, encoding="utf-8", newline="")
print(f"{NAME}: written")
