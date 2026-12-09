"""Renumber the generator filter's contract from Section 24 to Section 25 of interfaces.md (main's Section 24 became
the scope's persistence), and the pointers to it in framework_plan.md Section 31 and tonebench_analysis.md.

Only the generator filter's own section and its own pointers change. The notes keep the line ends they have in the
checkout. Each replacement must find its text exactly once, or the script stops before writing.
Run:  python renumber_gen_filter_contract.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent.parent
IFACE = FRAMEWORK / "interfaces.md"
PLAN = FRAMEWORK / "framework_plan.md"
TONEBENCH = FRAMEWORK.parent / "tonebench_analysis.md"
CRLF, LF = "\r\n", "\n"


def read(p):
    raw = open(p, encoding="utf-8", newline="").read()
    return raw.replace(CRLF, LF), CRLF in raw


def write(p, s, crlf):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s.replace(LF, CRLF) if crlf else s)


def once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{old[:60]!r} found {n} times")
    return text.replace(old, new)


def main():
    t, crlf = read(IFACE)
    start = t.index("## 24. A filter on each generator source")
    end = t.index(LF + "## ", start + 3)
    sec = t[start:end]
    sec = sec.replace("## 24. A filter on each generator source", "## 25. A filter on each generator source")
    for k in range(1, 7):
        sec = sec.replace(f"### 24.{k} ", f"### 25.{k} ")
        sec = sec.replace(f"Section 24.{k}", f"Section 25.{k}")
    assert "24." not in sec.replace("(0 to 47)", ""), [ln for ln in sec.split(LF) if "24." in ln]
    write(IFACE, t[:start] + sec + t[end:], crlf)
    print("interfaces.md: Section 25")

    t, crlf = read(PLAN)
    t = once(t, "The interface contract is `interfaces.md`, Section 24; the figures",
             "The interface contract is `interfaces.md`, Section 25; the figures")
    write(PLAN, t, crlf)
    print("framework_plan.md: pointer to Section 25")

    t, crlf = read(TONEBENCH)
    t = once(t, "(`framework/interfaces.md`, Section 24; `framework/framework_plan.md`, Section 31)",
             "(`framework/interfaces.md`, Section 25; `framework/framework_plan.md`, Section 31)")
    write(TONEBENCH, t, crlf)
    print("tonebench_analysis.md: pointer to Section 25")


if __name__ == "__main__":
    main()
