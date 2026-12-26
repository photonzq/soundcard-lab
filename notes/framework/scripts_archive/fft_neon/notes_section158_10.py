r"""Plan Section 158.10: FFTW's NEON code and the ARMv8 counter in the AArch64 dependency build, as built and inspected
(the user's decision: the patch as a CMake script, NEON and the counter on by default on AArch64, inspected statically).
Inserts section158_10.md, beside this script, at the end of Section 158 (before the next "## " heading, or at the end of
the plan), wrapped by notes_section158.py's renderer; and corrects 158.9's sentence on config.h, which with the options
off defines the same macros and gains one comment line. Idempotent. The file keeps its line endings.

Usage: python notes_section158_10.py <repository root>"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_section158 import render, wrap  # noqa: E402

OLD = ("The generated `config.h` and the list of compiled files are therefore the same as without the patch, and so is "
       "the library.")
NEW = ("The generated `config.h` therefore defines the same macros as without the patch (it gains only the comment line "
       "`/* #undef HAVE_ARMV8_CNTVCT_EL0 */`), the same files are compiled, and the library is the same.")


def main():
    plan = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    # 158.9's bullet on what the patch does with NEON off: joined, corrected and wrapped again
    start = text.find("- **What it does when NEON is off.**")
    if start < 0:
        raise SystemExit("158.9's bullet is not in the plan")
    end = text.find("\n\n", start)
    bullet = " ".join(text[start:end].split())
    if NEW not in bullet:
        if OLD not in bullet:
            raise SystemExit("158.9's bullet does not hold the sentence to correct")
        bullet = bullet.replace(OLD, NEW)
        text = text[:start] + wrap(bullet[2:], first="- ", rest="  ") + text[end:]
        print("158.9's sentence on config.h corrected")
    if "\n### 158.10 " not in text:
        m = re.search(r"^## 158\. ", text, re.M)
        if not m:
            raise SystemExit("Section 158 is not in the plan")
        nxt = re.search(r"^## \d+\. ", text[m.end():], re.M)
        body = render((HERE / "section158_10.md").read_text(encoding="utf-8"))
        if nxt:
            at = m.end() + nxt.start()
            text = text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
        else:
            text = text.rstrip("\n") + "\n\n" + body
        print(f"Section 158.10 inserted: {len(body.splitlines())} lines")
    else:
        print("Section 158.10 is in the plan already")
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


if __name__ == "__main__":
    main()
