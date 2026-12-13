"""Brings the Files part's reference CSV of the lock-in history up to the deliberate change of Save CSV
(interfaces.md, Section 16.2): the new title line, and in the info the time basis, the index rate and per demodulator
whether it is on now and the times of its first and last value; the values and the other info fields stay. In
gateway/checks/data/files_traces.json the keys csv/lockin_stream and csv_calibrated/lockin_stream; in
files_snapshots.json the snapshot folders' lockin_stream.csv, their sizes in the listing and the trace's title in each
state. Also the Lock-in strip chart's and the Files page's link texts. Run once from the repository's root:

    python notes/framework/scripts_archive/perf/lockin_history_reference.py"""
import json
from pathlib import Path

ROOT = Path.cwd()
OLD_TITLE = ("# Lock-in history: X and Y of the demodulators that are on, in FS rms; the time is the lock-in frame's "
             "index divided by the output rate")
NEW_TITLE = ("# Lock-in history: X and Y of each demodulator with a value in it, in FS rms, an empty cell where it was "
             "off; the time in seconds as the info's time_basis says")


def update_csv(text):
    sep = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(sep)
    assert lines[0] == OLD_TITLE, lines[0]
    lines[0] = NEW_TITLE
    k = next(i for i, l in enumerate(lines) if l.startswith("# info: "))
    info = json.loads(lines[k][len("# info: "):])
    head = next(i for i, l in enumerate(lines) if l.startswith("time_s,"))
    rows = [l.split(",") for l in lines[head + 1:] if l]
    cols = lines[head].split(",")
    new = {}
    for key in ("sample_rate", "frames", "kept_at_most", "first_index", "last_index"):
        new[key] = info.pop(key)
    new["time_basis"] = "the lock-in frame's index divided by the output rate"
    new["index_rate"] = new["sample_rate"]
    dm = {}
    for j, rec in info.pop("demodulators").items():
        c = cols.index("X" + j)
        times = [float(r[0]) for r in rows if r[c] != ""]
        dm[j] = {"on": True, **rec, "first_s": times[0], "last_s": times[-1]}
    new["demodulators"] = dm
    new.update(info)  # the calibration, as annotate adds it after
    lines[k] = "# info: " + json.dumps(new)
    return sep.join(lines)


def rewrite_json(rel, change):
    """Load a reference file, let change() edit it, and write it back in the file's own layout (the indent and
    character escaping that reproduce it, and its line ends)."""
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    d = json.loads(raw)
    lf = raw.replace("\r\n", "\n")
    layout = next((ind, ea) for ind in (None, 1, 2, 4) for ea in (True, False)
                  if json.dumps(d, indent=ind, ensure_ascii=ea) in (lf, lf.rstrip("\n")))
    change(d)
    out = json.dumps(d, indent=layout[0], ensure_ascii=layout[1])
    if lf.endswith("\n"):
        out += "\n"
    if "\r\n" in raw:
        out = out.replace("\n", "\r\n")
    p.write_bytes(out.encode("utf-8"))
    print("updated", rel)


def traces(d):
    for part in ("csv", "csv_calibrated"):
        d[part]["lockin_stream"] = update_csv(d[part]["lockin_stream"])
    print(d["csv"]["lockin_stream"].split("\n")[2][:600])


def snapshots(d):
    """The snapshot folders' lockin_stream.csv, their sizes in the listing, and the trace's title in each state."""
    sizes = {}
    for folder, files in d["files"].items():
        if "lockin_stream.csv" in files:
            files["lockin_stream.csv"] = update_csv(files["lockin_stream.csv"])
            sizes[folder] = len(files["lockin_stream.csv"].encode("utf-8"))
    for snap in d["listing"]:
        for f in snap["files"]:
            if f["file"] == "lockin_stream.csv" and snap["name"] in sizes:
                f["bytes"] = sizes[snap["name"]]
    titles = 0

    def walk(o):
        nonlocal titles
        if isinstance(o, dict):
            if o.get("key") == "lockin_stream" and o.get("title") == OLD_TITLE[2:]:
                o["title"] = NEW_TITLE[2:]
                titles += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d["steps"])
    print(f"  {len(sizes)} snapshot files, {titles} titles in the states")


rewrite_json("gateway/checks/data/files_traces.json", traces)
rewrite_json("gateway/checks/data/files_snapshots.json", snapshots)


def replace_once(rel, a, b):
    q = ROOT / rel
    s = q.read_bytes().decode("utf-8")
    assert s.count(a) == 1, (rel, s.count(a))
    q.write_bytes(s.replace(a, b).encode("utf-8"))
    print("edited", rel)


replace_once("frontend/web/files.js",
             "The lock-in's history: X and Y of each demodulator that is on, against time",
             "The lock-in's history: X and Y of each demodulator with a value in it, against time")
replace_once("frontend/web/lockin.html",
             'title="The gateway\'s recent history of X and Y of the demodulators that are on, with the settings"',
             'title="The gateway\'s recent history of X and Y of each demodulator with a value in it, with the settings '
             'of those that are on"')
