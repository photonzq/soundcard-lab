"""Updates the gateway checks' reference data (gateway/checks/data) for the time lines of interfaces.md, Section 37:
every CSV the checks compare now states when it was written. The check programs fix the CSV clock at their own t0
and the UTC offset at -05:00 (csv_time_set_for_check), so the expected texts are:

  - a trace CSV (files_traces.json, files_snapshots.json, files_calexport.json): its "# info: {...}" line ends with
    "written": "<ISO>", "written_unix": <Unix>, at files_snapshots.json's t0, the clock of files_check;
  - the impedance sweep's CSV (impedance_service.json, the texts with a "# interpolation: " line): the lines
    "# written: <ISO>" and "# written_unix: <Unix>" after that line, at impedance_service.json's t0.

Each file is rewritten in exactly its own JSON form: the script first finds the json.dumps settings that give back the
file unchanged and stops if none does, so that the diff holds only the new fields. It stops as well if a file already
has them. The references for the times are Python's datetime, independent of the gateway's code.

    python update_reference_data.py <repository root>
"""
import datetime as dt
import json
import sys
from pathlib import Path

DATA = Path(sys.argv[1]) / "gateway" / "checks" / "data"
OFFSET_MIN = -300  # the checks' fixed UTC offset (csv_time_set_for_check)


def iso(t):
    ms = round(t * 1000)
    x = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=ms)
    return x.astimezone(dt.timezone(dt.timedelta(minutes=OFFSET_MIN))).isoformat(timespec="milliseconds")


def unix(t):
    ms = round(t * 1000)
    return f"{'-' if ms < 0 else ''}{abs(ms) // 1000}.{abs(ms) % 1000:03d}"


def dump_settings(text, obj):
    """The json.dumps keyword arguments (and the trailing text) that give back `text` from `obj` exactly."""
    for indent in (None, 1, 2, 4):
        for seps in ((", ", ": "), (",", ":"), (",", ": ")):
            for ascii_ in (True, False):
                kw = dict(indent=indent, separators=seps, ensure_ascii=ascii_)
                out = json.dumps(obj, **kw)
                for tail in ("", "\n", "\r\n"):
                    if out + tail == text:
                        return kw, tail
    raise SystemExit("no json.dumps settings give the file back unchanged")


def walk(x, fn):
    if isinstance(x, dict):
        return {k: walk(v, fn) for k, v in x.items()}
    if isinstance(x, list):
        return [walk(v, fn) for v in x]
    if isinstance(x, str):
        return fn(x)
    return x


def update(name, fn):
    path = DATA / name
    text = path.read_text(encoding="utf-8")
    obj = json.loads(text)
    kw, tail = dump_settings(text, obj)
    count = [0]

    def counted(s):
        s2 = fn(s)
        count[0] += s2 != s
        return s2
    new = walk(obj, counted)
    path.write_text(json.dumps(new, **kw) + tail, encoding="utf-8", newline="")
    print(f"{name}: {count[0]} texts updated")


def info_line(written):
    add = f'"written": "{iso(written)}", "written_unix": {unix(written)}'

    def fn(s):
        if "# info: {" not in s:
            return s
        lines = s.split("\n")
        for i, line in enumerate(lines):
            body = line[:-1] if line.endswith("\r") else line
            cr = "\r" if line.endswith("\r") else ""
            if body.startswith("# info: {") and body.endswith("}"):
                if '"written": ' in body:
                    raise SystemExit("a text already has the written time")
                body = body[:-1] + ("" if body == "# info: {}" else ", ") + add + "}"
                lines[i] = body + cr
        return "\n".join(lines)
    return fn


def impedance_lines(written):
    def fn(s):
        if "\n# interpolation: " not in s:
            return s
        if "\n# written: " in s:
            raise SystemExit("a text already has the written time")
        a = s.index("\n# interpolation: ") + 1
        eol = s.index("\n", a)
        nl = "\r\n" if s[eol - 1] == "\r" else "\n"
        insert = f"# written: {iso(written)}{nl}# written_unix: {unix(written)}{nl}"
        return s[:eol + 1] + insert + s[eol + 1:]
    return fn


t_files = json.loads((DATA / "files_snapshots.json").read_text(encoding="utf-8"))["t0"]
t_imp = json.loads((DATA / "impedance_service.json").read_text(encoding="utf-8"))["t0"]
print(f"files_check's t0 {t_files} -> {iso(t_files)} ({unix(t_files)}); impedance_check's t0 {t_imp} -> {iso(t_imp)}")
for name in ("files_traces.json", "files_snapshots.json", "files_calexport.json"):
    update(name, info_line(t_files))
update("impedance_service.json", impedance_lines(t_imp))
