r"""Plan Section 61.5: after an unplugged interface comes back, reopening the input leaves the output lost (the user's
report from the Linux test computer), what the code does, and the ways to make it one step (cases, none chosen), with
two small fixes. Inserts section61_5.md, beside this script, at the end of Section 61 (before "## 62. "), wrapped at
120 columns by fft_neon/notes_section158.py's renderer. Idempotent: does nothing when the plan already holds
"### 61.5 ". The file keeps its line endings.

Usage: python notes_section61_5.py <repository root>"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fft_neon"))
from notes_section158 import render  # noqa: E402


def main():
    plan = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if "\n### 61.5 " in text:
        print("Section 61.5 is in the plan already")
        return
    m = re.search(r"^## 62\. ", text, re.M)
    if not m or not re.search(r"^### 61\.4 ", text, re.M):
        raise SystemExit("Section 61.4 or Section 62 is not in the plan")
    body = render((HERE / "section61_5.md").read_text(encoding="utf-8"))
    at = m.start()
    text = text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"Section 61.5 inserted: {len(body.splitlines())} lines")


if __name__ == "__main__":
    main()
