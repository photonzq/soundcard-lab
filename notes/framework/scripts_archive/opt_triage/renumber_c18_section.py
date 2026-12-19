"""C18's plan section moved from the number claimed, Section 102, to Section 103, since another session committed its own
Section 102 first (with equations up to 414 and Figure 287): the section's text (section102.md becomes section103.md),
its equations 407-409 becoming 415-417 and its figures 287-291 becoming 288-292 (Table 243 stays), and the references in
the code that commit 5ac243fe made (lockin.cpp, lockin.h, dsp_checks.cpp). Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent

EQ = {"407": "415", "408": "416", "409": "417"}
FIG = {"287": "288", "288": "289", "289": "290", "290": "291", "291": "292"}


def renumber_text(s):
    s = s.replace("## 102. ", "## 103. ")
    s = re.sub(r"### 102\.(\d)", r"### 103.\1", s)
    s = s.replace("Section 102.4", "Section 103.4")
    s = re.sub(r"\\tag\{(40[789])\}", lambda m: "\\tag{" + EQ[m.group(1)] + "}", s)
    s = re.sub(r"Eq\. \((40[789])\)", lambda m: "Eq. (" + EQ[m.group(1)] + ")", s)
    s = re.sub(r"Eq\. (40[789])\b", lambda m: "Eq. " + EQ[m.group(1)], s)
    s = re.sub(r"Figure (28[7-9]|29[01])\b", lambda m: "Figure " + FIG[m.group(1)], s)
    return s


old = here / "section102.md"
new = here / "section103.md"
text = renumber_text(old.read_text(encoding="utf-8"))
for leftover in ("102.", "407", "408", "409", "Figure 287"):
    if leftover in text and leftover != "102.":
        sys.exit(f"section text still holds {leftover}")
new.write_text(text, encoding="utf-8")
old.unlink()
print("section103.md written, section102.md removed")


def edit(rel, change):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    t = change(s)
    if t == s:
        sys.exit(f"{rel}: nothing changed")
    p.write_bytes(t.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def code(s):
    s = s.replace("framework_plan.md, Section 102", "framework_plan.md, Section 103")
    s = s.replace("(framework_plan.md, Section\n// 102)", "(framework_plan.md, Section\n// 103)")  # lockin.h's wrapped line
    s = re.sub(r"\(Eq\. (40[789])", lambda m: "(Eq. " + EQ[m.group(1)], s)
    s = re.sub(r"\(Eq\. (40[789]);", lambda m: "(Eq. " + EQ[m.group(1)] + ";", s)
    return s


edit("engine/src/lockin.cpp", code)
edit("engine/src/lockin.h", code)
edit("engine/diagnostics/dsp_checks.cpp", code)
for rel in ("engine/src/lockin.cpp", "engine/src/lockin.h", "engine/diagnostics/dsp_checks.cpp"):
    s = (root / rel).read_text(encoding="utf-8")
    for bad in ("Section 102", "Section\n// 102", "Eq. 407", "Eq. 408", "Eq. 409"):
        if bad in s:
            sys.exit(f"{rel} still holds {bad}")
print("code references renumbered")
