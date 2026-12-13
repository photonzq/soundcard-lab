"""Brings the Files part's reference CSV of the lock-in history (gateway/checks/data/files_traces.json, keys
csv/lockin_stream and csv_calibrated/lockin_stream) up to the deliberate change of Save CSV (interfaces.md, Section
16.2): the new title line, and in the info the time basis, the index rate and per demodulator whether it is on now and
the times of its first and last value. The values and the other info fields stay. Also the Lock-in strip chart's and
the Files page's link texts. Run once from the repository's root:

    python notes/framework/scripts_archive/perf/lockin_history_reference.py"""
import json
from pathlib import Path

ROOT = Path.cwd()
OLD_TITLE = ("# Lock-in history: X and Y of the demodulators that are on, in FS rms; the time is the lock-in frame's "
             "index divided by the output rate")
NEW_TITLE = ("# Lock-in history: X and Y of each demodulator with a value in it, in FS rms, an empty cell where it was "
             "off; the time in seconds as the info's time_basis says")


def update_csv(text):
    lines = text.split("\n")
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
    return "\n".join(lines)


p = ROOT / "gateway/checks/data/files_traces.json"
raw = p.read_bytes().decode("utf-8")
d = json.loads(raw)
# the file's own layout: the indent and character escaping that reproduce it, and its line ends
lf = raw.replace("\r\n", "\n")
layout = next((ind, ea) for ind in (None, 1, 2, 4) for ea in (True, False)
              if json.dumps(d, indent=ind, ensure_ascii=ea) in (lf, lf.rstrip("\n")))
for part in ("csv", "csv_calibrated"):
    d[part]["lockin_stream"] = update_csv(d[part]["lockin_stream"])
out = json.dumps(d, indent=layout[0], ensure_ascii=layout[1])
if lf.endswith("\n"):
    out += "\n"
if "\r\n" in raw:
    out = out.replace("\n", "\r\n")
p.write_bytes(out.encode("utf-8"))
print("updated", p.relative_to(ROOT))
print(d["csv"]["lockin_stream"].split("\n")[2][:600])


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
