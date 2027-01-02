r"""Plan Section 105.1: the output's volume and mute as a third line at the Generator diagram's top left, and the
folded Output line removed, at the user's word. Inserts section105_1.md, beside this script, at the end of Section 105
(before "## 106. "), wrapped at 120 columns by fft_neon/notes_section158.py's renderer. Idempotent: does nothing when
the plan already holds "### 105.1 ". The file keeps its line endings.

Usage: python notes_section105_1.py <repository root>"""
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
    if "\n### 105.1 " in text:
        print("Section 105.1 is in the plan already")
        return
    m = re.search(r"^## 106\. ", text, re.M)
    if not m or not re.search(r"^## 105\. ", text, re.M):
        raise SystemExit("Section 105 or Section 106 is not in the plan")
    body = render((HERE / "section105_1.md").read_text(encoding="utf-8"))
    at = m.start()
    text = text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"Section 105.1 inserted: {len(body.splitlines())} lines")


if __name__ == "__main__":
    main()
