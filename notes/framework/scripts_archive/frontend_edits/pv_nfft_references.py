"""The gateway checks' reference data for the preview spectrum's new default length, 32768 points (8192 before;
pv_nfft_default.py):

- preview_messages.json: the state's preview.nfft that came from the default, in the closed state and in messages 0 to
  18 (message 18's 1000 is refused; message 19 sets 512), from 8192 to 32768.
- preview_monitor.json: the case "default settings, two channels" was computed at 8192 points (its four ticks do not
  fill one frame of 32768); it keeps its recorded values with its length set to 8192, and its name says so.
- files_snapshots.json and files_traces.json: the preview's settings saved in out_scope.csv and out_spectrum.csv
  ('"gen_phase_deg": ..., "nfft": 8192, "window"', not the main spectrum's own "settings": {"nfft": 8192), and the
  listing's size of each such file, one byte more.

The files keep their formatting (JSON with an indent of 1, as they round-trip). Run from the repository's root."""
import json
import re
from pathlib import Path

DATA = Path("gateway/checks/data")


def load(name):
    raw = (DATA / name).read_bytes().decode("utf-8")
    return json.loads(raw), ("\r\n" if "\r\n" in raw else "\n")


def save(name, d, nl):
    (DATA / name).write_bytes(json.dumps(d, indent=1, ensure_ascii=True).replace("\n", nl).encode("utf-8"))


# preview_messages.json and preview_monitor.json are compact JSON on one line: edited as text, so that nothing else
# of them changes. In preview_messages.json the only 8192s are those 20 states (no message sets 8192).
p = DATA / "preview_messages.json"
t = p.read_bytes().decode("utf-8")
assert t.count('"nfft": 8192') == 20
p.write_bytes(t.replace('"nfft": 8192', '"nfft": 32768').encode("utf-8"))
print("preview_messages.json: 20 states")

p = DATA / "preview_monitor.json"
t = p.read_bytes().decode("utf-8")
old = '"name": "default settings, two channels", "settings": {}'
assert t.count(old) == 1
t = t.replace(old, '"name": "default settings with the FFT length at 8192 points, two channels", "settings": {"nfft": 8192}')
p.write_bytes(t.encode("utf-8"))
print("preview_monitor.json: the case's length set to 8192")

# files_snapshots.json, files_traces.json
PATTERN = re.compile(r'("gen_phase_deg": [^,]+, "nfft": )8192(, "window": )')


def fix_strings(node, deltas, path=()):
    if isinstance(node, dict):
        return {k: fix_strings(v, deltas, path + (k,)) for k, v in node.items()}
    if isinstance(node, list):
        return [fix_strings(v, deltas, path + (i,)) for i, v in enumerate(node)]
    if isinstance(node, str):
        new, n = PATTERN.subn(r"\g<1>32768\g<2>", node)
        if n:
            deltas[path] = len(new.encode("utf-8")) - len(node.encode("utf-8"))
        return new
    return node


for name in ("files_snapshots.json", "files_traces.json"):
    d, nl = load(name)
    deltas = {}
    d = fix_strings(d, deltas)
    grown = 0
    for snap in d.get("listing", []) if isinstance(d, dict) else []:
        for f in snap.get("files", []):
            delta = deltas.get(("files", snap.get("name"), f.get("file")))
            if delta and isinstance(f.get("bytes"), int):
                f["bytes"] += delta
                grown += 1
    save(name, d, nl)
    print(f"{name}: {len(deltas)} texts changed, {grown} listed sizes grown")
