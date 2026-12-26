r"""Plan Section 158.9: the NEON patch leaves the x86-64 build as it is (the user's question), and should carry
FFTW's later fix of HAVE_SIMD. Inserts section158_9.md, beside this script, at the end of Section 158 (before the
next "## " heading, or at the end of the plan), wrapped at 120 columns by notes_section158.py's renderer.
Idempotent: does nothing when the plan already holds "### 158.9 "; stops when Section 158 is missing. The file
keeps its line endings.

Usage: python notes_section158_9.py <repository root>"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_section158 import render  # noqa: E402


def main():
    plan = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if "\n### 158.9 " in text:
        print("Section 158.9 is in the plan already")
        return
    m = re.search(r"^## 158\. ", text, re.M)
    if not m:
        raise SystemExit("Section 158 is not in the plan")
    nxt = re.search(r"^## \d+\. ", text[m.end():], re.M)
    body = render((HERE / "section158_9.md").read_text(encoding="utf-8"))
    if nxt:
        at = m.end() + nxt.start()
        text = text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
    else:
        text = text.rstrip("\n") + "\n\n" + body
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"Section 158.9 inserted: {len(body.splitlines())} lines")


if __name__ == "__main__":
    main()
