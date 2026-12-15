r"""After main's renumbering of plan Section 44 (dfcffecd: equations from Section 44.3 on +6, tables and figures +1 in
Sections 75 and 76) was merged into the branch of the X-Y window's colour grading (framework_plan.md, Section 76.7):
the two conflicts resolved, main's renumbered line kept and the branch's additions after it (the caption of Figure
183, formerly 182, before Section 76.7; the archive row of xy_grading_notes.py before the branch's rows), then the
numbers in the branch's additions shifted: its own Eq. 278, Table 161 and Figure 183 become 284, 162 and 184, and the
Eq. 274 and Figure 181 it cites become 280 and 182. In interfaces.md the two citations of the plan's equations in
Sections 33.4 and 33.5, in engine/src/persistence.cpp the comment's, and in the archive README the branch's row.
Argument: the repository root.

    python xy_grade_merge_renumber.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def read(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(rel, s, crlf):
    (ROOT / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"wrote {rel}")


def resolve(s):
    """Each conflict: main's lines (theirs) in place of as many lines at the start of the branch's (ours), which hold
    the same lines before the renumbering; the rest of the branch's lines after them."""
    out, lines, i = [], s.split("\n"), 0
    while i < len(lines):
        if not lines[i].startswith("<<<<<<< "):
            out.append(lines[i])
            i += 1
            continue
        j = lines.index("=======", i)
        k = next(n for n in range(j, len(lines)) if lines[n].startswith(">>>>>>> "))
        ours, theirs = lines[i + 1:j], lines[j + 1:k]
        out += theirs + ours[len(theirs):]
        print(f"   a conflict of {len(ours)} lines of the branch and {len(theirs)} of main: main's, then "
              f"{len(ours) - len(theirs)} of the branch's")
        i = k + 1
    return "\n".join(out)


def shift(text, pairs):
    for old, new in pairs:
        text = text.replace(old, new)
    return text


# the plan: the conflict, then the numbers from Section 76.7 to the end of the file
s, crlf = read("notes/framework/framework_plan.md")
s = resolve(s)
at = s.index("### 76.7 ")
s = s[:at] + shift(s[at:], [("Figure 183", "Figure 184"), ("Figure 181", "Figure 182"), ("tag{278}", "tag{284}"),
                            ("Eq. (278)", "Eq. (284)"), ("Eq. (274)", "Eq. (280)"), ("Table 161", "Table 162")])
write("notes/framework/framework_plan.md", s, crlf)

s, crlf = read("notes/framework/scripts_archive/README.md")
s = resolve(s)
old = "Section 76.7 (Eq. 278, Table 161, Figure 183)"
assert s.count(old) == 1, old
s = s.replace(old, "Section 76.7 (Eq. 284, Table 162, Figure 184)")
write("notes/framework/scripts_archive/README.md", s, crlf)

s, crlf = read("notes/framework/interfaces.md")
for old, new in [("(plan, Eq. 278)", "(plan, Eq. 284)"), ("(plan, Eq. 274)", "(plan, Eq. 280)")]:
    assert s.count(old) == 1, old
    s = s.replace(old, new)
write("notes/framework/interfaces.md", s, crlf)

s, crlf = read("engine/src/persistence.cpp")
old = "(Eq. 274)"
assert s.count(old) == 1, old
write("engine/src/persistence.cpp", s.replace(old, "(Eq. 280)"), crlf)
