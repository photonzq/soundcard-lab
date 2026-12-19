"""Maintains gateway/checks/data/gen_messages.json for the rows' modulation (framework_plan.md, Section 100.12;
interfaces.md, Section 42): the state's field "generator" gains "modulation" and "modulation_messages", both empty while
no row is modulated, after "engine_slots", where genmod_state adds them (gateway/src/genmod.cpp). Every step's
fields.generator gets the two keys; nothing else changes (maintained, not frozen).

The file is written back in the form it has (compact or indented json, CRLF or LF); if dumping what was read does not
give back the text read, it stops rather than reformat the file.

Run:  python update_gen_messages.py <repository root>
"""
import json
import sys
from pathlib import Path


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
    ref = root / "gateway" / "checks" / "data" / "gen_messages.json"
    raw = ref.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    data = json.loads(text)
    compact = json.dumps(data, ensure_ascii=False) + ("\n" if text.endswith("\n") else "")
    indented = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    if text == compact:
        form = "compact"
    elif text == indented:
        form = "indented"
    else:
        raise SystemExit("the reference is in neither the compact nor the indented json form; stop rather than reformat")
    changed = 0
    for step in data["steps"]:
        gen = step.get("fields", {}).get("generator")
        if not isinstance(gen, dict) or "modulation" in gen:
            continue
        gen["modulation"] = {}
        gen["modulation_messages"] = {}
        changed += 1
    out = (json.dumps(data, ensure_ascii=False) + ("\n" if text.endswith("\n") else "")) if form == "compact" else (
        json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    ref.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
    print(f"{changed} steps' generator fields gained modulation and modulation_messages ({form} json)")


if __name__ == "__main__":
    main()
