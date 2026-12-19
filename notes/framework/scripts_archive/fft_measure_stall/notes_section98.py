"""framework_plan.md: Section 98 (section98.md, beside this script) at the end, after Section 97: a long FFT's first
measurement holding the engine's loop, what stops, what measuring buys, the ways out and the decisions left to the user.
apply(text) works on the plan's text; run as a script it edits the plan in place. Run from the repository's root."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def section():
    t = (HERE / "section98.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    in_table = False
    for n, line in enumerate(t.split("\n"), 1):
        if len(line) > 120 and not line.startswith("|"):
            raise SystemExit(f"section98.md line {n} is {len(line)} characters")
    return t


def apply(text):
    if "\n## 98. " in text:
        raise SystemExit("Section 98 is there already")
    if "\n## 97. " not in text:
        raise SystemExit("Section 97 is not there: Section 98 follows it")
    return text.rstrip("\n") + "\n\n" + section() + "\n"


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/framework_plan.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = apply(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("Section 98 appended")
