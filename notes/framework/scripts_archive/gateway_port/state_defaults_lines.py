"""Rewrite gateway/src/state_defaults.inc as one short string literal per line, the compiler joining them, so that a
changed default shows as its own line in a diff; the joined JSON text stays byte for byte as it was (checked here
before writing). The source is indented by the JSON's nesting, outside the literals, so the text itself keeps no spaces;
small objects and lists stay on one line, and the fields of a larger one are packed into lines of at most 120
characters. Also corrects the header of the file and of gateway/src/defaults.h, which named a generator and a Python
gateway that are gone. Run from the repository's root; it can run again on its own output."""
import json
from pathlib import Path

INC = Path("gateway/src/state_defaults.inc")
WIDTH = 120          # the repository's line length
BASE = 4             # the literals' indent under the declaration
STEP = 2             # per level of nesting
WRAP = len('R"json(') + len(')json"')

HEADER = """\
// The compiled gateway's state when it starts, before a page or an engine has changed anything: every part's default
// settings and the shape of every field the pages read, as one JSON text, which defaults.cpp parses once
// (state_default, store_default, default_copy). Maintained by hand. A default changed here is changed with the part's
// own fallback where its code reads the field (jnum(c, "nfft", 32768) and the like) and with the gateway checks'
// reference data that records it (gateway/checks/data). The text is written as one short string literal per line,
// which the compiler joins, indented by the JSON's nesting outside the literals, so that the text itself has no spaces
// and a changed default shows as its own line in a diff (scripts_archive/gateway_port/state_defaults_lines.py writes
// this layout). It was first taken from the retired Python gateway's state message at start-up.
"""


def compact(v):
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def budget(level):
    return WIDTH - BASE - STEP * level - WRAP


def render(v, prefix, suffix, level):
    """Lines (level, text) for value v written after prefix ('"key":' or '') and before suffix (',' or '')."""
    one = prefix + compact(v) + suffix
    if len(one) <= budget(level) or not isinstance(v, (dict, list)) or not v:
        return [(level, one)]
    items = list(v.items()) if isinstance(v, dict) else [(None, x) for x in v]
    opener, closer = ("{", "}") if isinstance(v, dict) else ("[", "]")
    lines = [(level, prefix + opener)]
    packed = ""  # fields that fit in a line, packed together
    for i, (k, x) in enumerate(items):
        p = (json.dumps(k, ensure_ascii=False) + ":") if k is not None else ""
        s = "" if i == len(items) - 1 else ","
        sub = render(x, p, s, level + 1)
        if len(sub) == 1:
            if packed and len(packed) + len(sub[0][1]) > budget(level + 1):
                lines.append((level + 1, packed))
                packed = ""
            packed += sub[0][1]
        else:
            if packed:
                lines.append((level + 1, packed))
                packed = ""
            lines.extend(sub)
    if packed:
        lines.append((level + 1, packed))
    lines.append((level, closer + suffix))
    return lines


raw_bytes = INC.read_bytes()
nl = "\r\n" if b"\r\n" in raw_bytes else "\n"  # the file's own line endings, kept
raw = raw_bytes.decode("utf-8").replace("\r\n", "\n")
start = raw.index("static const char kStateDefaults[]")
text = "".join(part.split(')json"')[0] for part in raw[start:].split('R"json(')[1:])  # the literals joined
data = json.loads(text)
assert compact(data) == text, "the text is not in the compact form this layout keeps"
lines = render(data, "", "", 0)
joined = "".join(t for _, t in lines)
assert joined == text, "the lines do not join to the same text"
assert all(')json"' not in t for _, t in lines)
body = "\n".join(" " * (BASE + STEP * lvl) + 'R"json(' + t + ')json"' for lvl, t in lines)
INC.write_bytes((HEADER + "static const char kStateDefaults[] =\n" + body + ";\n").replace("\n", nl).encode("utf-8"))
longest = max(BASE + STEP * lvl + WRAP + len(t) for lvl, t in lines)
print(f"{INC}: {len(lines)} lines, {len(text)} bytes of JSON unchanged, longest source line {longest}")

H = Path("gateway/src/defaults.h")
hb = H.read_bytes()
hnl = "\r\n" if b"\r\n" in hb else "\n"
h = hb.decode("utf-8").replace("\r\n", "\n")
old = ("// The Python gateway's state at start-up (state_defaults.inc, made by gateway/tools/make_state_defaults.py): each part\n"
       "// starts its settings from its fields, so that the pages see the same fields with the same values.\n")
new = ("// The gateway's state at start-up (state_defaults.inc, maintained by hand): each part starts its settings from its\n"
       "// fields, so that the pages see the same fields with the same values.\n")
if old in h:
    H.write_bytes(h.replace(old, new).replace("\n", hnl).encode("utf-8"))
    print(f"{H}: header corrected")


# The readers of the file: gateway/tools/smoke_check.py joins every literal (it took a single one), and the plan's
# description of the gateway (Section 36) says the file is maintained by hand.
def replace_once(path, old, new):
    p = Path(path)
    b = p.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    if old in t:
        assert t.count(old) == 1, (path, old[:60])
        p.write_bytes(t.replace(old, new).replace("\n", eol).encode("utf-8"))
        print(f"{path}: updated")


replace_once("gateway/tools/smoke_check.py",
             "those of the Python gateway's default state (gateway/src/state_defaults.inc).",
             "those of the gateway's default state (gateway/src/state_defaults.inc).")
replace_once("gateway/tools/smoke_check.py",
             """    return json.loads(re.search(r'R"json\\((.*)\\)json"', text, re.S).group(1))""",
             """    # the JSON text is written as one string literal per line, which the compiler joins
    return json.loads("".join(re.findall(r'R"json\\((.*?)\\)json"', text, re.S)))""")
replace_once("notes/framework/framework_plan.md",
             "come from the Python gateway's default state (`gateway/src/state_defaults.inc`, written by\n"
             "`gateway/tools/make_state_defaults.py`).",
             "come from the gateway's default state (`gateway/src/state_defaults.inc`, first written from the Python gateway's\n"
             "state message by `make_state_defaults.py`, now maintained by hand as one string literal per line).")
