"""impedance.js and impedance_page_check.js: a member of a resistor's group (the reference resistor's or the
standard's ohms, extra part, capacitance or inductance) is sent alone when it changes (race_audit.md RACE-14, option
14-B), which the gateway's spec_update already merges, so that a member a stale state put back is not sent with it.
The check: the standard's C sent alone. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/impedance.js", [
    ("""for (const prefix of ["r", "std"]) {
    for (const part of ["ohm", "extra", "c", "l"]) {
        $(prefix + "-" + part).addEventListener("change", () => {
            if (part !== "extra" && !numberOk($(prefix + "-" + part), imp?.cfg?.[prefix]?.[SPEC_KEYS[part]])) return;
            if (part === "extra") showSpec(prefix, specOf(prefix));
            settings({[prefix]: specOf(prefix)});
        });
    }
}""",
     """// A member of the group goes alone, which the gateway merges into the group it keeps (spec_update), so that a member
// a state built before the gateway read an earlier change put back is not sent with it (race_audit.md, RACE-14).
for (const prefix of ["r", "std"]) {
    for (const part of ["ohm", "extra", "c", "l"]) {
        $(prefix + "-" + part).addEventListener("change", () => {
            if (part !== "extra" && !numberOk($(prefix + "-" + part), imp?.cfg?.[prefix]?.[SPEC_KEYS[part]])) return;
            if (part === "extra") showSpec(prefix, specOf(prefix));
            const key = part === "extra" ? "extra" : SPEC_KEYS[part];
            settings({[prefix]: {[key]: specOf(prefix)[key]}});
        });
    }
}"""),
])

edit("frontend/checks/impedance_page_check.js", [
    ("""checkText("12000 entered: input_ohm sent", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", input_ohm: 12000}));
""",
     """checkText("12000 entered: input_ohm sent", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", input_ohm: 12000}));
// RACE-14 (race_audit.md, option 14-B): a member of a resistor's group goes alone, so that a member a stale state put
// back is not sent with it
socket.sent.length = 0;
$("std-c").value = "0.9";
$("std-c").dispatch("change");
checkText("RACE-14: a resistor's member is sent alone (the standard's C)", JSON.stringify(socket.sent.at(-1) || {}),
          JSON.stringify({type: "impedance", action: "settings", std: {c_pf: 0.9}}));
"""),
])
