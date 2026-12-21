"""framework_plan.md, Section 37.5, after the third full run (07cef767): the four failures fixed on the user's word and
run again on the loop (loopback_page_check.py's loop gain from -40 dB up, pages_header_check.py's outline and reply,
histogram_live_check.py's message after Hold off, and the engine's name for the Linux shared stream behind
preset_live_check.py), what remains, and a correction of the third run's sentence on preset_live_check.py, which
wrongly said the computer has no "Default input". EDITS is also what the commit applies to HEAD's plan. Each
paragraph rewrapped at 120 columns with inline mathematics and code kept whole. Run from the repository's root."""
import pathlib
import re
import sys
import textwrap

PLAN = pathlib.Path("notes/framework/framework_plan.md")


def rewrap(par, width=120, first="", rest=""):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


OLD_ITEM = """- Three as before: `histogram_live_check.py` counted 36 860 samples in 1 s where it asks 38 400, `preset_live_check.py`
  skips the presets' "Default input" and "Default output", which this computer does not have, and
  `pages_header_check.py` fails on the header's outline and the Stop reply as at a2954c52.
"""
NEW_ITEM = rewrap("""Three as before: `histogram_live_check.py` counted 36 860 samples in 1 s where it asks 38 400,
`preset_live_check.py` found a preset's own input and output, "Default input" and "Default output", not present when
loading it on the computer that saved it (the engine's fault, below), and `pages_header_check.py` fails on the
header's outline and the Stop reply as at a2954c52.""", first="- ", rest="  ") + "\n"

ANCHOR = "`packaging/package_check_linux.py` in full (94 checks).\n"

HEAD_PAR = rewrap("""**The failures fixed after the third run.** On the user's word four more were fixed, and each passes when run
again on the loop, the engine rebuilt without a compiler warning:""")
ITEMS = [
    """`loopback_page_check.py` takes any loop gain at 1 kHz from $-40$ dB up (`--min-loop-gain`, the user's limit), as
the interface's gains are set by hand on its front panel and change between runs, in place of $-20.4$ dB within 1 dB;
the FRA's gain near 1 kHz must agree with the tone's on input 1 within 1 dB, so that the FRA's absolute gain is still
checked. It reads $-37.11$ and $-37.13$ dB on the two inputs and $-37.11$ dB in the FRA, 0.001 dB from the tone's.""",
    """`pages_header_check.py` expected the header's outline without the remote-control mark `span#hdr-remote`, which
`header.js` has placed after Stop output's reply since 79fe687d, and its Stop reply of about 110 characters fitted the
messages' room of 680 px at the check's 1600 px, so that it was rightly not cut. The outline now holds the mark, and
the reply is four times as long (2165 px), as the status's test text is four times its sentence; it is cut, with its
text in its title, on every page.""",
    """`histogram_live_check.py` took the newest message 1 s after Hold off, which can be up to a message interval
older and count only part of that second; it takes the first message that arrives at least 1 s after Hold off, and
counts 49 660 samples where it asks 38 400.""",
    """`preset_live_check.py` had found a fault of the engine on Linux, not of the check: the device list names
PipeWire's default "Default input (PipeWire)" and "Default output (PipeWire)", but the shared stream open on it called
itself "Default input" or "Default output", so that a preset saved in shared mode named a device the list does not
hold and skipped its own audio interface when loaded on the same computer. The stream now takes the name the list
gives it (`engine/src/alsa_stream.cpp`; `interfaces.md`, Section 27.3; `preset_file_format.md`), and the check finds
both directions "already open as the preset has it", nothing skipped.""",
]
TAIL = rewrap("""The suite was not run again as a whole after these. Of the run's failures, `retune_live_check.py` and
`lockin_end_to_end_check.py` remain, which need more of the tone at the inputs in shared mode than the loop now
returns ($2.0 \\times 10^{-5}$ FS rms).""")

EDITS = [(OLD_ITEM, NEW_ITEM),
         (ANCHOR, ANCHOR + "\n" + HEAD_PAR + "\n\n" +
          "\n".join(rewrap(i, first="- ", rest="  ") for i in ITEMS) + "\n\n" + TAIL + "\n")]


def apply(text):
    if "**The failures fixed after the third run.**" in text:
        sys.exit("written already")
    for old, new in EDITS:
        if text.count(old) != 1:
            sys.exit(f"anchor found {text.count(old)} times: {old[:60]!r}")
        text = text.replace(old, new)
    return text


def main():
    PLAN.write_text(apply(PLAN.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print("Section 37.5: the fixes after the third run written")


if __name__ == "__main__":
    main()
