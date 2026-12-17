"""Adds the fields the presets' first changes put in the gateway's state (framework_plan.md, Section 86.14) to
gateway/src/state_defaults.inc: `fra_settings` (the FRA page's form as the page starts it, which now lives in the
gateway), and `sweep_settings`, `meters_layout` and `spectrum_view` as null (unset until the first page sends its own,
kept in its browser). The top-level keys stay in alphabetical order. The file is written as one literal and laid out
again by gateway_port/state_defaults_lines.py, run afterwards from the repository's root. Refuses to run twice.

Run:  python state_defaults_presets.py REPOSITORY_ROOT
      python notes/framework/scripts_archive/gateway_port/state_defaults_lines.py   (from the root)
"""
import json
import sys
from pathlib import Path

FRA = {"method": "stepped", "excitation": 0, "mode": "single", "response": 0, "reference": 0, "normalize": True,
       "low_hz": 100.0, "high_hz": 10000.0, "points": 20, "level_dbfs": -24.0, "level": "peak", "settle_ms": 70.0,
       "dwell_ms": 240.0, "sweep_s": 2.0, "order": 15, "repeats": 4, "timeout_s": 10.0, "trigger_level": 0.05,
       "tail_s": 1.0, "filtered": False,
       "gate": {"start_ms": -5.0, "end_ms": 50.0, "taper_ms": None, "at_peak": True}}
NEW = {"fra_settings": FRA, "meters_layout": None, "spectrum_view": None, "sweep_settings": None}


def main():
    inc = Path(sys.argv[1]) / "gateway" / "src" / "state_defaults.inc"
    raw_bytes = inc.read_bytes()
    nl = "\r\n" if b"\r\n" in raw_bytes else "\n"
    raw = raw_bytes.decode("utf-8").replace("\r\n", "\n")
    start = raw.index("static const char kStateDefaults[]")
    head = raw[:start]
    text = "".join(part.split(')json"')[0] for part in raw[start:].split('R"json(')[1:])
    data = json.loads(text)
    for k in NEW:
        if k in data:
            raise SystemExit(f"{k} is already in the defaults")
    merged = dict(data)
    merged.update(NEW)
    ordered = {k: merged[k] for k in sorted(merged)}
    out = json.dumps(ordered, separators=(",", ":"), ensure_ascii=False)
    body = head + "static const char kStateDefaults[] =\n    R\"json(" + out + ")json\";\n"
    inc.write_bytes(body.replace("\n", nl).encode("utf-8"))
    print("added", ", ".join(NEW), "; now lay the file out with state_defaults_lines.py")


if __name__ == "__main__":
    main()
