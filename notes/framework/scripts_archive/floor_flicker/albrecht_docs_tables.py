"""framework_plan.md Section 63.8 and Table 124's row "Albrecht's window as read": Albrecht's Tables 1 and 2 named as
[A13]'s, so that they cannot be read as the plan's own Tables 1 and 2; the paragraphs re-wrapped by
windows_docs_wrap.fill. Run from the repository root after albrecht_docs.py."""
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from windows_docs_wrap import reflow  # noqa: E402

PLAN = ROOT / "notes" / "framework" / "framework_plan.md"
SUBS = [  # (old, new, expected count within Section 63.8)
    ("and Table 2 prints sidelobe levels", "and its Table 2 prints sidelobe levels", 1),
    ("Table 1 itself fixes the sign.", "[A13]'s Table 1 itself fixes the sign.", 1),
    ("Table 1 gives the 7-term window's coefficients as", "[A13]'s Table 1 gives the 7-term window's coefficients as", 1),
    ("([A13], p. 3084), and Table 2 its parameters,", "(p. 3084), and its Table 2 the window's parameters,", 1),
    ("Table 1's sixteen digits agree", "[A13]'s Table 1 agrees, in its sixteen digits,", 1),
    ("as Table 1 prints them", "as [A13]'s Table 1 prints them", 2),
    ("noise bandwidth to Table 2's,", "noise bandwidth to [A13]'s Table 2,", 1),
]
ROW_OLD = ("| Table 1's 7-term digits against [A14]'s to $8.7 \\times 10^{-16}$; Table 2's highest sidelobe, coherent gain, "
           "scallop loss, ENBW and 3.0-dB and 6.0-dB bandwidths from Table 1 through Eqs. (249) and (250),")
ROW_NEW = ("| [A13]'s Table 1 (7-term window) against [A14]'s digits to $8.7 \\times 10^{-16}$; [A13]'s Table 2 (highest "
           "sidelobe, coherent gain, scallop loss, ENBW and 3.0-dB and 6.0-dB bandwidths) from its Table 1 through "
           "Eqs. (249) and (250),")


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    lines = raw.split("\r\n")
    start = next(k for k, l in enumerate(lines) if l.startswith("### 63.8 "))
    end = next(k for k, l in enumerate(lines) if l.startswith("## 64. "))
    # join each paragraph onto one line first, so that a phrase broken across lines is found
    lines, _ = reflow(lines, start, end)
    end = next(k for k, l in enumerate(lines) if l.startswith("## 64. "))
    body = "\r\n".join(lines[start:end])
    flat = body.replace("\r\n", "\x00")
    paragraphs = flat.split("\x00\x00")
    joined = "\x00\x00".join(" ".join(p.split("\x00")) if not p.startswith("###") else p for p in paragraphs)
    for old, new, count in SUBS:
        n = joined.count(old)
        if n != count:
            sys.exit(f"Section 63.8: '{old}' found {n} times, expected {count}")
        joined = joined.replace(old, new)
    lines = lines[:start] + joined.replace("\x00", "\r\n").split("\r\n") + lines[end:]
    end = next(k for k, l in enumerate(lines) if l.startswith("## 64. "))
    lines, n = reflow(lines, start, end)
    text = "\r\n".join(lines)
    if text.count(ROW_OLD) != 1:
        sys.exit("Table 124's row on Albrecht's window not found once")
    text = text.replace(ROW_OLD, ROW_NEW)
    PLAN.write_bytes(text.encode("utf-8"))
    print(f"Section 63.8: {len(SUBS)} kinds of names changed, {n} paragraphs re-wrapped; Table 124's row changed")


if __name__ == "__main__":
    main()
