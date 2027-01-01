r"""Plan Section 29.9: New already empties the calibration in force, but the next start loads the old file again
(current.txt), and nothing on the page says that it clears (the user's report), with the ways to give a clear way back
to no calibration (cases, none chosen). Inserts section29_9.md, beside this script, at the end of Section 29 (before
"## 30. "), wrapped at 120 columns by fft_neon/notes_section158.py's renderer. Idempotent: does nothing when the plan
already holds "### 29.9 ". The file keeps its line endings.

Usage: python notes_section29_9.py <repository root>"""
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
    if "\n### 29.9 " in text:
        print("Section 29.9 is in the plan already")
        return
    m = re.search(r"^## 30\. ", text, re.M)
    if not m or not re.search(r"^### 29\.8 ", text, re.M):
        raise SystemExit("Section 29.8 or Section 30 is not in the plan")
    body = render((HERE / "section29_9.md").read_text(encoding="utf-8"))
    at = m.start()
    text = text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"Section 29.9 inserted: {len(body.splitlines())} lines")


if __name__ == "__main__":
    main()
