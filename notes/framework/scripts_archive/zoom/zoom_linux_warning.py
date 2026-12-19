"""The zoom's one warning in a Linux release build of main (at eb6b29bc, on the Linux test computer): GCC's
-Wunused-function on window_name_of in gateway/src/zoom.cpp, a helper defined but never used (the gateway checks the
window's name against the list of windows when it stores the setting, and send_set turns the name into its code).

1. gateway/src/zoom.cpp: window_name_of removed; nothing the gateway does changes.
2. framework_plan.md: the last paragraph of Section 99.14 says what that build showed, in place of "no Linux build".

The functions take and return the files' text with LF line endings; run as a script, it edits both files in place
(keeping their line endings) and refuses if a passage is not there exactly once.

Run:  python zoom_linux_warning.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent            # notes/framework/scripts_archive/zoom
PLAN = HERE.parents[1] / "framework_plan.md"      # notes/framework/framework_plan.md
GATEWAY_ZOOM = HERE.parents[3] / "gateway" / "src" / "zoom.cpp"
WIDTH = 120

OLD_FUNCTION = ('std::string window_name_of(const char* name) {\n'
                '    return window_code(name) >= 0 ? std::string(name) : std::string("hft144d");\n'
                '}\n'
                '\n')

PARAGRAPH_START = "**The other checks pass as before on this build.**"
OLD_SENTENCE = "Like the rest of the zoom, the change has had no live run with an interface and no Linux build."
NEW_SENTENCES = ("Like the rest of the zoom, the change has had no live run with an interface. A release build of main "
                 "on the Linux test computer, at eb6b29bc, which holds this change, compiled the zoom with one warning: "
                 "GCC's `-Wunused-function` on `window_name_of` in `gateway/src/zoom.cpp`, a helper never used, since the "
                 "gateway checks the window's name against the list of windows when it stores the setting and "
                 "`send_set` turns the name into its code. The helper is removed, which changes nothing the gateway "
                 "does.")


def words_of(text):
    """Split at spaces outside $...$ and `...`, so that no inline formula or code span is split."""
    words, cur, in_math, in_code = [], "", False, False
    for ch in text:
        if ch == "$" and not in_code:
            in_math = not in_math
        elif ch == "`" and not in_math:
            in_code = not in_code
        if ch == " " and not in_math and not in_code:
            if cur:
                words.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        words.append(cur)
    return words


def wrap(text, width=WIDTH):
    lines, line = [], ""
    for w in words_of(text):
        if line and len(line) + 1 + len(w) > width:
            lines.append(line)
            line = w
        else:
            line = f"{line} {w}" if line else w
    lines.append(line)
    if max(len(s) for s in lines) > width:
        raise SystemExit("a word longer than the line")
    return lines


def edit_gateway(src):
    if src.count(OLD_FUNCTION) != 1:
        raise SystemExit("window_name_of is not there once")
    return src.replace(OLD_FUNCTION, "")


def edit_plan(text):
    lines = text.split("\n")
    starts = [k for k, s in enumerate(lines) if s.startswith(PARAGRAPH_START)]
    if len(starts) != 1:
        raise SystemExit("Section 99.14's last paragraph is not there once")
    a = starts[0]
    b = next(k for k in range(a + 1, len(lines)) if lines[k] == "")
    par = " ".join(lines[a:b])
    if par.count(OLD_SENTENCE) != 1:
        raise SystemExit("the sentence on the Linux build is not there once")
    lines[a:b] = wrap(par.replace(OLD_SENTENCE, NEW_SENTENCES))
    return "\n".join(lines)


def main():
    for path, edit in ((GATEWAY_ZOOM, edit_gateway), (PLAN, edit_plan)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        new = edit(raw.replace("\r\n", "\n"))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new.replace("\n", "\r\n") if crlf else new)
        print(f"{path.name}: edited")


if __name__ == "__main__":
    main()
