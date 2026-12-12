"""Add the phase trigger's fields (interfaces.md, Section 8.9) to the preview's reference data.

The reference files gateway/checks/data/preview_messages.json and preview_monitor.json hold the state message's
preview record after each step, written by the earlier Python implementation, which had no phase trigger. The gateway's
record now also carries gen_ref, gen_number and gen_phase_deg (the phase trigger's settings, at their defaults in these
references, whose messages never set them), trigger_used ("free" for a free-running preview, "level" otherwise, as no
reference step chooses the phase trigger), trigger_note (empty: the chosen trigger is in use) and next_trace_s (null:
the phase trigger is not waiting). This script adds them to every preview record (an object under the key "preview",
or under "open" for the record right after a case's monitor opens, that has the keys "trigger" and "open", which the
page messages under "message" and the cases' "settings" never have together), and writes each file back in its own
format: Python's json.dumps with its default separators, on one line, with or without the final newline as before.

Usage: python preview_reference_phase_fields.py <gateway/checks/data>
"""
import json
import os
import sys


def add_fields(rec):
    """The record with the new fields: the settings after "pixels", the trigger in use at the end."""
    out = {}
    for k, v in rec.items():
        out[k] = v
        if k == "pixels":
            out["gen_ref"] = "tone"
            out["gen_number"] = 0
            out["gen_phase_deg"] = 0.0
    for k in ("gen_ref", "gen_number", "gen_phase_deg"):  # a record without "pixels" gets them at the end
        if k not in out:
            out[k] = {"gen_ref": "tone", "gen_number": 0, "gen_phase_deg": 0.0}[k]
    out["trigger_used"] = "free" if rec.get("trigger") == "free" else "level"
    out["trigger_note"] = ""
    out["next_trace_s"] = None
    return out


def walk(v, count):
    if isinstance(v, dict):
        res = {}
        for k, x in v.items():
            if k in ("preview", "open") and isinstance(x, dict) and "trigger" in x and "open" in x:
                if "trigger_used" in x:  # already added: left as it is
                    res[k] = x
                else:
                    res[k] = add_fields(x)
                    count[0] += 1
            else:
                res[k] = walk(x, count)
        return res
    if isinstance(v, list):
        return [walk(x, count) for x in v]
    return v


def main():
    folder = sys.argv[1]
    for name in ("preview_messages.json", "preview_monitor.json"):
        path = os.path.join(folder, name)
        with open(path, "r", encoding="utf-8", newline="") as f:
            text = f.read()
        data = json.loads(text)
        newline = "\n" if text.endswith("\n") else ""
        # the file's own format, checked before anything is changed
        if json.dumps(data) + newline != text:
            sys.exit(f"{name}: not in json.dumps' default format; nothing written")
        count = [0]
        data = walk(data, count)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(data) + newline)
        print(f"{name}: {count[0]} preview records given the phase trigger's fields")


if __name__ == "__main__":
    main()
