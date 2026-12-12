r"""gateway/src/fra.cpp and fra.h: the room-acoustic parameters (interfaces.md, Section 13.4) computed once when an
impulse result arrives (room_acoustics.cpp), sent as `fra_room` after the impulse (and its harmonics), replayed to a
new subscriber of the `fra` view, and forgotten with the impulse. Each replacement must occur exactly once (the places
that forget the impulse: every one). Argument: the repository root.

    python room_gateway.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(rel, s, crlf):
    (ROOT / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


rel = "gateway/src/fra.cpp"
s, crlf = load(rel)
REP = [
    ('#include "sweep_harmonics.h"\n', '#include "room_acoustics.h"\n#include "sweep_harmonics.h"\n'),
    ("std::string g_harmonics_json;", "std::string g_room_json;  // fra_room of the impulse kept (Section 13.4)\nstd::string g_harmonics_json;"),
    ("""            if (harm.ok) {
                yyjson_mut_doc* hd = yyjson_mut_doc_new(nullptr);
                g_harmonics_json = json_text(hd, sweep_harmonics_json(hd, harm));
                yyjson_mut_doc_free(hd);
                emit_view(g_harmonics_json);
            }""",
     """            if (harm.ok) {
                yyjson_mut_doc* hd = yyjson_mut_doc_new(nullptr);
                g_harmonics_json = json_text(hd, sweep_harmonics_json(hd, harm));
                yyjson_mut_doc_free(hd);
                emit_view(g_harmonics_json);
            }
            // The room-acoustic parameters, once per run, after the impulse (interfaces.md, Section 13.4): eight
            // octave filters and the decay fits, milliseconds.
            const RoomResult room = room_acoustics(g_impulse);
            if (room.ok) {
                yyjson_mut_doc* rd = yyjson_mut_doc_new(nullptr);
                g_room_json = json_text(rd, room_acoustics_json(rd, room));
                yyjson_mut_doc_free(rd);
                emit_view(g_room_json);
            }"""),
    ("""        if (!g_harmonics_json.empty()) emit_page(page, g_harmonics_json);""",
     """        if (!g_harmonics_json.empty()) emit_page(page, g_harmonics_json);
        if (!g_room_json.empty()) emit_page(page, g_room_json);"""),
    ("""const std::string& fra_harmonics_json() { return g_harmonics_json; }""",
     """const std::string& fra_harmonics_json() { return g_harmonics_json; }
const std::string& fra_room_json() { return g_room_json; }"""),
]
for a, b in REP:
    if s.count(a) != 1:
        raise SystemExit(f"{rel}: {s.count(a)} occurrences of {a[:60]!r}")
    s = s.replace(a, b)
n = s.count("g_harmonics_json.clear();")
import re
s = re.sub(r"\n( *)g_harmonics_json\.clear\(\);", lambda m: m.group(0) + "\n" + m.group(1) + "g_room_json.clear();", s)
print("forget sites:", n)
save(rel, s, crlf)
rel = "gateway/src/fra.h"
s, crlf = load(rel)
a = "const std::string& fra_harmonics_json();\n"
if s.count(a) != 1:
    raise SystemExit("fra.h anchor")
s = s.replace(a, a + "// fra_room of the impulse kept (interfaces.md, Section 13.4), empty when it has none.\nconst std::string& fra_room_json();\n")
save(rel, s, crlf)
