"""Bring the Impedance check's reference data up to the automatic level (framework_plan.md, Section 143).

The Impedance page's settings gain "auto_level", the automatic level's settings with the page's defaults (off, the
current held, i.e. U1 - U2, "difference"), placed after "interp" as the gateway writes them. The reference data are
maintained, not frozen. In gateway/checks/data/impedance_service.json this adds the record to every state's cfg and
every current set's cfg, and the same lines to the current set's text and to the saved sets' file texts, in their own
indent and line ends. The pages' messages (msg.data.cfg) are what a page sent and are left alone. The file is checked
to round-trip through json before it is edited and is written back in its own format; a second run changes nothing.

Usage: python reference_impedance_auto_level.py <gateway/checks/data>
"""
import json
import os
import sys

DEFAULTS = [("on", False), ("hold", "difference"), ("target_dbfs", -1.0), ("band_db", 2.0), ("ceiling_dbfs", -0.5),
            ("other_ceiling_dbfs", -0.5), ("start_dbfs", -15.5), ("tries", 4)]


def load(path):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    fmt = {"crlf": crlf, "indent": 1 if text.startswith("{\n") else None, "ascii": "\\u" in text,
           "final": text.endswith("\n")}
    data = json.loads(text)
    if dump_text(data, fmt) != raw:
        sys.exit(f"{path}: does not round-trip through json unchanged; not edited")
    return data, fmt


def dump_text(data, fmt):
    s = json.dumps(data, indent=fmt["indent"], ensure_ascii=fmt["ascii"])
    if fmt["final"]:
        s += "\n"
    return s.replace("\n", "\r\n") if fmt["crlf"] else s


def with_auto_level(cfg):
    """The cfg with "auto_level" after "interp" (the gateway's order); unchanged when it has one."""
    if "auto_level" in cfg:
        return cfg, 0
    out = {}
    for k, v in cfg.items():
        out[k] = v
        if k == "interp":
            out["auto_level"] = dict(DEFAULTS)
    if "auto_level" not in out:
        sys.exit("a cfg without interp: " + json.dumps(cfg)[:200])
    return out, 1


def text_with_auto_level(text):
    """The set's text (indent 1 per level, the cfg at depth 1) with the same record after the cfg's interp line."""
    if '"auto_level"' in text:
        return text, 0
    nl = "\r\n" if "\r\n" in text else "\n"
    key = nl + '  "interp": '
    if text.count(key) != 1:
        sys.exit(f"the interp line is not unique in a set text ({text.count(key)} found)")
    k = text.index(key)
    end = text.index(nl, k + len(nl))
    lines = ["  \"auto_level\": {"]
    for i, (name, v) in enumerate(DEFAULTS):
        lines.append(f"   \"{name}\": {json.dumps(v)}" + ("," if i + 1 < len(DEFAULTS) else ""))
    lines.append("  }")
    return text[:end] + "," + nl + nl.join(lines) + text[end:], 1


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = os.path.join(sys.argv[1], "impedance_service.json")
    data, fmt = load(p)
    n = {"state": 0, "current_set": 0, "current_set_text": 0, "set_file": 0}
    for e in data["events"]:
        st = e.get("state")
        if isinstance(st, dict) and isinstance(st.get("cfg"), dict):
            st["cfg"], k = with_auto_level(st["cfg"])
            n["state"] += k
        cs = e.get("current_set")
        if isinstance(cs, dict) and isinstance(cs.get("cfg"), dict):
            cs["cfg"], k = with_auto_level(cs["cfg"])
            n["current_set"] += k
        if isinstance(e.get("current_set_text"), str):
            e["current_set_text"], k = text_with_auto_level(e["current_set_text"])
            n["current_set_text"] += k
        sf = e.get("set_file")
        if isinstance(sf, dict) and isinstance(sf.get("text"), str):
            sf["text"], k = text_with_auto_level(sf["text"])
            n["set_file"] += k
    open(p, "w", encoding="utf-8", newline="").write(dump_text(data, fmt))
    print(p, n)


if __name__ == "__main__":
    main()
