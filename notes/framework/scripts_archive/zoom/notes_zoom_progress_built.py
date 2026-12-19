"""Plan Section 99.14 and interfaces.md Section 40: the record in progress transformed only when an output or a reset
came, as the user chose after Section 99.13 left it open.

1. framework_plan.md: the Section 99 opening names 99.14; 99.13's paragraph on the remedy says the user chose it; Section
   99.14 is added after 99.13 (what the worker keeps and under which key, why the key needs no more, what goes on as
   before, and check 7 of zoom_checks with its numbers from research_records/zoom/zoom_checks_output.txt).
2. interfaces.md: Section 40.1's sentence on the record in progress, and Section 40.6's line on zoom_checks (check 7).

Every new or rewrapped line stays within 120 characters, and no inline formula is split across lines. Each passage
must be there exactly once, or nothing is written.

Run:  python notes_zoom_progress_built.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent            # notes/framework/scripts_archive/zoom
PLAN = HERE.parents[1] / "framework_plan.md"      # notes/framework/framework_plan.md
INTERFACES = HERE.parents[1] / "interfaces.md"
WIDTH = 120

HEADING = "### 99.14 The record in progress is transformed only when an output or a reset came, as the user chose"

PARAGRAPHS = [
    "The user chose the change that Section 99.13 left open. The worker (`worker_pass` in `zoom.cpp`) now keeps the "
    "record in progress's line powers and its noise bandwidth while a key of three numbers holds: the reset count (the "
    "epoch), the record's first output and its number of outputs $n$. It computes the window over $n$ and the two real "
    "transforms only when the key changes, that is when an output or a reset came since the last transform; while the "
    "key holds it reads the record's clipping mark again, although only an output can change that mark. A change of "
    "the window, the points, the stages or the demodulator makes a new zoom (`zoom_same_record`), so the key need not "
    "hold them. Results still go out at the update rate, so nothing that the window shows changes. A count of these "
    "transforms, `progress_transforms` in the engine's `Zoom`, lets the checks see them.",

    "**A seventh check in `zoom_checks` shows the transforms skipped and the centre line kept.** It feeds the whole "
    "zoom (demodulator 1 on a 1000 Hz oscillator, $m = 6$, $N = 128$, HFT144D, 30 updates a second) a carrier of "
    "amplitude 0.5 at the centre frequency: three records and 64 outputs of a fourth. The carrier's line reads "
    "$-6.02060$ dBFS against $20\\log_{10}0.5 = -6.02060$ dBFS, an error of $7.1\\times10^{-8}$ dB, in the average and "
    "in the record in progress, and the lines 7 to 20 either side of it read at most $-293$ dBFS. With the input then "
    "stopped for 0.6 s, the worker published 18 results and transformed the record in progress 0 times; its $n$ stayed "
    "at 64 and every one of its lines stayed equal. One more output (64 frames) made $n = 65$ and one transform. In "
    "eight runs the stopped input never brought a transform, and the runs that printed the count saw 9 to 19 results "
    "in the 0.6 s. The output is in `research_records/zoom/zoom_checks_output.txt`.",

    "**The other checks pass as before on this build.** The build (Windows, release, no compiler warning) passes the "
    "engine's diagnostics, the layout check, every gateway check but `engine_link_check`, which starts an engine of its "
    "own, and every page check. Like the rest of the zoom, the change has had no live run with an interface and no "
    "Linux build.",
]

OLD_OPENING = ("as decided, 99.10 and 99.11 the questions the build raised and their answers, 99.12 the zoom spectrum as "
               "built, and\n99.13 a performance review's remarks set against the build.\n")
NEW_OPENING_TEXT = ("as decided, 99.10 and 99.11 the questions the build raised and their answers, 99.12 the zoom spectrum "
                    "as built, 99.13 a performance review's remarks set against the build, and 99.14 the change to the "
                    "record in progress that they led to, as built.")

REMEDY = "**The review's remedy for the repeats applies, and the user decides on it.**"
REMEDY_ADD = " The user chose it afterwards; Section 99.14 has it as built."

OLD_IF_401 = ("At the update rate it transforms the record in progress, the $n$ outputs since the last completed record "
              "($n \\ge 16$, else none), under the window over $n$, the samples padded with zeros to $N$, and publishes a "
              "result;")
NEW_IF_401 = ("At the update rate it publishes a result with the record in progress, the $n$ outputs since the last "
              "completed record ($n \\ge 16$, else none), transformed under the window over $n$, the samples padded with "
              "zeros to $N$; it transforms that record again only when an output or a reset came since its last "
              "transform, and keeps its lines meanwhile (plan Section 99.14);")
OLD_IF_406 = "a missing reference, a demodulator off and a band outside the input's."
NEW_IF_406 = ("a missing reference, a demodulator off and a band outside the input's; and a carrier on the centre line, "
              "its level in the average and in the record in progress, with the record in progress transformed once per "
              "output and not at every update (check 7).")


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


def wrap(text, width=WIDTH, first="", rest=""):
    lines, line = [], first
    for w in words_of(text):
        prefix = first if not lines else rest
        if line != prefix and len(line) + 1 + len(w) > width:
            lines.append(line)
            line = rest + w
        else:
            line = line + (" " if line != prefix else "") + w
    lines.append(line)
    if max(len(s) for s in lines) > width:
        raise SystemExit("a word longer than the line")
    return lines


def block(lines, start_pred, end_pred):
    """The indices [i, j) of the block whose first line satisfies start_pred, up to the first line satisfying end_pred."""
    hits = [k for k, s in enumerate(lines) if start_pred(s)]
    if len(hits) != 1:
        raise SystemExit(f"a block's first line found {len(hits)} times")
    i = hits[0]
    j = next(k for k in range(i + 1, len(lines)) if end_pred(lines[k]))
    return i, j


def edit_plan(text):
    lines = text.split("\n")
    # the opening: the two lines from "as decided, 99.10" rewrapped with 99.14
    i = [k for k, s in enumerate(lines) if s.startswith("as decided, 99.10 and 99.11")]
    if len(i) != 1 or "\n".join(lines[i[0]:i[0] + 2]) + "\n" != OLD_OPENING:
        raise SystemExit("Section 99's opening is not as expected")
    lines[i[0]:i[0] + 2] = wrap(NEW_OPENING_TEXT)
    # 99.13's paragraph on the remedy: one sentence added, the paragraph rewrapped
    a, b = block(lines, lambda s: s.startswith(REMEDY), lambda s: s == "")
    par = " ".join(lines[a:b])
    if REMEDY_ADD.strip() in par:
        raise SystemExit("99.13 says it already")
    lines[a:b] = wrap(par + REMEDY_ADD)
    text = "\n".join(lines)
    if "\n### 99.14 " in text:
        raise SystemExit("Section 99.14 is there already")
    section = "\n\n".join([HEADING] + ["\n".join(wrap(p)) for p in PARAGRAPHS])
    if text.count("\n\n## 100. ") != 1:
        raise SystemExit("the start of Section 100 is not there once")
    return text.replace("\n\n## 100. ", "\n\n" + section + "\n\n## 100. ")


def edit_interfaces(text):
    lines = text.split("\n")
    # 40.1: the lines holding the sentence on the record in progress, rewrapped
    a = [k for k, s in enumerate(lines) if s.startswith("it is lost and counted. At the update rate it transforms")]
    if len(a) != 1:
        raise SystemExit("interfaces 40.1's sentence not found once")
    a = a[0]
    b = next(k for k in range(a, len(lines)) if lines[k].startswith("previous result. Where records complete"))
    par = " ".join(lines[a:b])
    if par.count(OLD_IF_401) != 1:
        raise SystemExit("interfaces 40.1's sentence differs")
    lines[a:b] = wrap(par.replace(OLD_IF_401, NEW_IF_401))
    # 40.6: the bullet on zoom_checks, rewrapped as a list item
    a, b = block(lines, lambda s: s.startswith("- `engine/diagnostics/zoom_checks`"), lambda s: s.startswith("- "))
    item = " ".join(s.strip() for s in lines[a:b])[2:]
    if item.count(OLD_IF_406) != 1:
        raise SystemExit("interfaces 40.6's line on zoom_checks differs")
    lines[a:b] = wrap(item.replace(OLD_IF_406, NEW_IF_406), first="- ", rest="  ")
    return "\n".join(lines)


def main():
    for path, edit in ((PLAN, edit_plan), (INTERFACES, edit_interfaces)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        new = edit(raw.replace("\r\n", "\n"))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new.replace("\n", "\r\n") if crlf else new)
        print(f"{path.name}: edited")


if __name__ == "__main__":
    main()
