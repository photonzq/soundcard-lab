"""Maintains gateway/checks/data/preview_messages.json and preview_monitor.json for the preview's modulator trigger and
its longer spans (framework_plan.md, Section 100.12; interfaces.md, Sections 8.10 and 42.2):

- every preview record (the state message's field "preview") gains "gen_part": 0, after "gen_number", where
  preview_state adds it (gateway/src/preview.cpp) while no page has set it;
- the message {"span": 5} now keeps 5 s, the span being held within 1e-4 to 10 s rather than to 1 s: the record that
  follows it gets span 5.0. A record whose span is 1.0 after another message (such as {"span": true}) is left as it is.

Nothing else changes (maintained, not frozen). Each file is written back in the form it has (compact or indented json,
CRLF or LF); if dumping what was read does not give back the text read, it stops rather than reformat the file.

Run:  python update_preview_reference.py <repository root>
"""
import json
import sys
from pathlib import Path


def load(path):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    data = json.loads(text)
    tail = "\n" if text.endswith("\n") else ""
    if text == json.dumps(data, ensure_ascii=False) + tail:
        form = "compact"
    elif text == json.dumps(data, indent=1, ensure_ascii=False) + "\n":
        form = "indented"
    else:
        raise SystemExit(f"{path.name} is in neither the compact nor the indented json form; stop rather than reformat")
    return data, crlf, tail, form


def save(path, data, crlf, tail, form):
    out = (json.dumps(data, ensure_ascii=False) + tail) if form == "compact" else (
        json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    path.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))


def with_part(rec):
    """The record with "gen_part": 0 after "gen_number" (a dict keeps its order); unchanged if it has gen_part."""
    if "gen_part" in rec or "gen_number" not in rec:
        return rec, False
    out = {}
    for k, v in rec.items():
        out[k] = v
        if k == "gen_number":
            out["gen_part"] = 0
    return out, True


def walk(x, count):
    """Every dict that is a preview record (it has gen_ref and gen_number) gets gen_part, wherever it lies."""
    if isinstance(x, dict):
        for k in list(x.keys()):
            v = x[k]
            if isinstance(v, dict) and "gen_ref" in v and "gen_number" in v:
                x[k], done = with_part(v)
                count[0] += done
            walk(x[k], count)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            if isinstance(v, dict) and "gen_ref" in v and "gen_number" in v:
                x[i], done = with_part(v)
                count[0] += done
            walk(x[i], count)


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
    data_dir = root / "gateway" / "checks" / "data"
    for name in ("preview_messages.json", "preview_monitor.json"):
        path = data_dir / name
        data, crlf, tail, form = load(path)
        count = [0]
        walk(data, count)
        spans = 0
        if name == "preview_messages.json":
            for m in data["messages"]:
                msg = m.get("message", {})
                span = msg.get("span")
                # a number above a second (not a bool, which json gives as True) is now kept up to 10 s
                if isinstance(span, (int, float)) and not isinstance(span, bool) and span > 1.0:
                    m["preview"]["span"] = float(min(span, 10.0))
                    spans += 1
        save(path, data, crlf, tail, form)
        print(f"{name}: {count[0]} preview records gained gen_part, {spans} spans above a second kept ({form} json)")


if __name__ == "__main__":
    main()
