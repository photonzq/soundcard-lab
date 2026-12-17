"""Compact renderings of the two example files: objects indented by one space, each list of scalars or of short lists on
one line, for quoting in the format document."""
import json
import sys
from pathlib import Path

ex = Path(sys.argv[1])


def scalar(v):
    return json.dumps(v)


def flat(v):
    return not isinstance(v, (dict, list)) or (isinstance(v, list) and all(
        not isinstance(x, (dict, list)) or (isinstance(x, list) and all(not isinstance(y, (dict, list)) for y in x))
        for x in v))


def render(v, level, out, omit=()):
    pad = " " * level
    if isinstance(v, dict):
        out.append("{")
        items = list(v.items())
        for i, (k, x) in enumerate(items):
            sep = "," if i < len(items) - 1 else ""
            if (level, k) in omit:
                out.append(f"\n{pad} {json.dumps(k)}: …{sep}")
                continue
            out.append(f"\n{pad} {json.dumps(k)}: ")
            render(x, level + 1, out, omit)
            out.append(sep)
        out.append(f"\n{pad}}}")
    elif isinstance(v, list) and flat(v):
        if v and isinstance(v[0], list):
            out.append("[\n" + ",\n".join(f"{pad} " + json.dumps(x) for x in v) + f"\n{pad}]")
        else:
            out.append(json.dumps(v))
    elif isinstance(v, list):
        out.append("[")
        for i, x in enumerate(v):
            out.append(f"\n{pad} ")
            render(x, level + 1, out, omit)
            if i < len(v) - 1:
                out.append(",")
        out.append(f"\n{pad}]")
    else:
        out.append(scalar(v))


s = json.loads((ex / "example_impedance_set.json").read_text(encoding="utf-8"))
for step in ("open", "short", "load"):
    s["steps"][step]["settings"] = "__SAME__"
out = []
render(s, 0, out)
print("".join(out).replace('"__SAME__"', "…"))
print("=" * 40)
c = json.loads((ex / "example_calibration.json").read_text(encoding="utf-8"))
out = []
render(c, 0, out)
print("".join(out))
