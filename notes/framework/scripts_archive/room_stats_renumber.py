"""Renumbers this work's equations, tables and figure after Section 54 took Eqs. 222 to 225, Figures 150 to 152 and
Tables 106 to 108 on main: Eqs. 222-226 become 226-230, Tables 106-107 become 109-110 and Figure 150 becomes 153, in
plan Section 47's new paragraphs, in this work's README rows, in the check's comment and in the archived scripts. The
Python scripts' equation references, which counted from the scatter law, are mapped to the plan's numbers. Also
resolves the README's merge conflict by keeping both sets of rows. Run once from this folder."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
PLAN = HERE.parent / "framework_plan.md"
README = HERE / "README.md"

EQ = {"222": "226", "223": "227", "224": "228", "225": "229", "226": "230"}
TAB_FIG = [("Table 106", "Table 109"), ("Table 107", "Table 110"), ("Tables 106 and 107", "Tables 109 and 110"),
           ("Figure 150", "Figure 153")]


def read(p: Path):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(p: Path, s: str, crlf: bool) -> None:
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def plan_numbers(s: str) -> str:
    """Equation tags and references, and table and figure numbers, all in the plan's numbering."""
    s = re.sub(r"(\\tag\{|Eq\. \(|Eqs\. \(|\) to \()(22[2-6])(?=[)}])", lambda m: m.group(1) + EQ[m.group(2)], s)
    for a, b in sorted(TAB_FIG, key=lambda x: -len(x[0])):
        s = s.replace(a, b)
    return s


def sub_once(s: str, a: str, b: str, name: str) -> str:
    if s.count(a) != 1:
        raise SystemExit(f"{name}: '{a[:60]}' found {s.count(a)} times")
    return s.replace(a, b)


def main() -> None:
    # the plan: only between this work's first paragraph and Section 47's live results
    s, crlf = read(PLAN)
    start = s.index("**Why the check failed with gcc")
    end = s.index("**Live results.** On the Windows test computer (Surface")
    block = plan_numbers(s[start:end])
    write(PLAN, s[:start] + block + s[end:], crlf)

    # the README: keep both sides of the conflict, renumber only this work's rows
    s, crlf = read(README)
    m = re.search(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", s, flags=re.S)
    if m:
        s = s[:m.start()] + m.group(1) + m.group(2) + s[m.end():]
    lines = s.split("\n")
    mine = ("`room_acoustics_stats.cpp`", "`room_acoustics_gccnoise.cpp`", "`room_stats_data.py`",
            "`room_tolerance_numbers.py`", "`fig_room_stats.py`", "`room_stats_notes.py`")
    lines = [plan_numbers(l) if l.startswith(tuple("| " + x for x in mine)) else l for l in lines]
    lines.append("| `room_stats_renumber.py` | Renumbers this work's equations, tables and figure after Section 54 took "
                 "the same numbers on main, maps the scripts' equation references to the plan's, and resolves the "
                 "README's conflict. | Historical |")
    write(README, "\n".join(lines).rstrip("\n") + "\n", crlf)

    # the check's comment and the archived C++ program
    p = ROOT / "gateway" / "checks" / "room_acoustics_check.cpp"
    s, crlf = read(p)
    write(p, sub_once(s, "Section 47, Table 106", "Section 47, Table 109", p.name), crlf)
    p = HERE / "room_acoustics_stats.cpp"
    s, crlf = read(p)
    write(p, sub_once(s, "Table 106 and Figure 150", "Table 109 and Figure 153", p.name), crlf)

    # the Python scripts: their equation references counted the scatter law as 222; the plan's is 227
    script_eq = {"222": "227", "223": "228", "224": "229", "225": "230"}
    for name in ("room_stats_data.py", "room_tolerance_numbers.py", "fig_room_stats.py"):
        p = HERE / name
        s, crlf = read(p)
        s = re.sub(r"(Eq\. \(|Eq\. )(22[2-5])(?=[)])", lambda m: m.group(1) + script_eq[m.group(2)], s)
        s = s.replace("Eqs. 222 to 225", "Eqs. 226 to 230")
        for a, b in sorted(TAB_FIG, key=lambda x: -len(x[0])):
            s = s.replace(a, b)
        s = s.replace("Tables 106 and\n107", "Tables 109 and\n110")
        write(p, s, crlf)

    # the note script: its text is in the plan's numbering
    p = HERE / "room_stats_notes.py"
    s, crlf = read(p)
    s = plan_numbers(s)
    s = s.replace("(Eqs. 222 to 226, Tables", "(Eqs. 226 to 230, Tables")
    write(p, s, crlf)
    print("renumbered")


if __name__ == "__main__":
    main()
