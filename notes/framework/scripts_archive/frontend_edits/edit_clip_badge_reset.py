"""The header's clipping badges (web/header.js) and the Generator's limiter symbol (web/generator.js): a falling count of
clipped samples, which a reset of the stream's counters gives (the x beside the input's clipped samples in the main
page's Input panel, Reset counters, the header's Clear) as does a reopened stream, ends the 5-s hold at once, so the
badge goes off on every page with the next state. Checks for it in header_check.js and generator_page_check.js;
interfaces.md's two passages on the rule (and the header badges keeping their room when off, as the code does); the
scripts_archive row. Every passage must match exactly once, or nothing is written. Run from the repository root."""
import sys
import textwrap
from pathlib import Path

ROOT = Path.cwd()


def wrap_comment(text, prefix="// ", width=120):
    return "\n".join(textwrap.wrap(text, width=width, initial_indent=prefix, subsequent_indent=prefix,
                                   break_long_words=False, break_on_hyphens=False)) + "\n"


HEADER_JS = [
    ("    // A clip badge shows while the stream's count of clipped samples has risen in the last HOLD_MS, so that a short\n"
     "    // overload is still seen; its tooltip gives the count since the stream opened. Off, it keeps its room (the class\n"
     "    // \"off\" hides it by visibility), so that nothing beside it moves.\n",
     "    // A clip badge shows while the stream's count of clipped samples has risen in the last HOLD_MS, so that a short\n"
     "    // overload is still seen; its tooltip gives the count since the stream opened. A falling count is not a rise and\n"
     "    // ends the hold at once: the stream's counters were reset (the × beside the input's clipped samples, Reset\n"
     "    // counters, the header's Clear, from any page) or the stream reopened, so the badge goes off with the next state\n"
     "    // on every page and shows again at the next rise. Off, it keeps its room (the class \"off\" hides it by\n"
     "    // visibility), so that nothing beside it moves.\n"),
    ("        if (c.last !== null && n > c.last) c.at = now;\n"
     "        c.last = n;\n",
     "        if (c.last !== null && n > c.last) c.at = now;\n"
     "        else if (c.last !== null && n < c.last) c.at = -Infinity;  // counters reset or stream reopened: the hold ends\n"
     "        c.last = n;\n"),
]
GENERATOR_JS = [
    ("// The output's clipping state for the limiter's symbol, by the header badges' rule (header.js, HOLD_MS): clipping\n"
     "// while the output stream's count of clipped samples has risen within the last 5 s, so that a short overload is seen.\n",
     "// The output's clipping state for the limiter's symbol, by the header badges' rule (header.js, HOLD_MS): clipping\n"
     "// while the output stream's count of clipped samples has risen within the last 5 s, so that a short overload is seen;\n"
     "// a falling count (the output's counters reset, or the stream reopened) ends the hold at once.\n"),
    ("    if (outClip.last !== null && n > outClip.last) outClip.at = now;\n"
     "    outClip.last = n;\n",
     "    if (outClip.last !== null && n > outClip.last) outClip.at = now;\n"
     "    else if (outClip.last !== null && n < outClip.last) outClip.at = -Infinity;  // a falling count ends the hold\n"
     "    outClip.last = n;\n"),
]
HC_DOC_OLD = ("// clipping badges with their hold time (switched by the class \"off\", which keeps their room), the Stop reply with its\n"
              "// title clearing itself, a folding box remembered, and the status line that the pages write through ScmHeader: empty\n")
HC_DOC_NEW = wrap_comment("clipping badges with their hold time, which a falling count (a counters reset) ends at once (switched "
                          "by the class \"off\", which keeps their room), the Stop reply with its title clearing itself, a "
                          "folding box remembered, and the status line that the pages write through ScmHeader: empty")
HC_IN_OLD = ("deliver(state({input: stream(3)}));  // a reopened stream counts from zero again: not a rise\n"
             "check(\"count falls (stream reopened): badge off (1 = yes)\", off(\"hdr-clip-in\") ? 1 : 0, 1, 0);\n")
HC_IN_NEW = HC_IN_OLD + (
    "// A reset of the counters (the × beside the input's clipped samples, Reset counters, the header's Clear) makes the\n"
    "// count fall: the badge goes off with that state, within the hold, and shows again at the next rise.\n"
    "deliver(state({input: stream(20)}));\n"
    "check(\"the input clips again: badge shown (1 = yes)\", off(\"hdr-clip-in\") ? 0 : 1, 1, 0);\n"
    "advance(1000);\n"
    "deliver(state({input: stream(0)}));\n"
    "check(\"1 s later its counters are reset (the count falls to 0): badge off at once, within the 5 s hold (1 = yes)\",\n"
    "      off(\"hdr-clip-in\") ? 1 : 0, 1, 0);\n"
    "advance(1000);\n"
    "check(\"  still off a second later, when the header is written again (1 = yes)\", off(\"hdr-clip-in\") ? 1 : 0, 1, 0);\n"
    "deliver(state({input: stream(4)}));\n"
    "check(\"  a rise after the reset: badge shown again (1 = yes)\", off(\"hdr-clip-in\") ? 0 : 1, 1, 0);\n")
HC_OUT_OLD = ("check(\"  its class list otherwise as in the markup (1 = yes)\",\n"
              "      ids[\"hdr-clip-out\"].className === \"small status-error clip-badge\" ? 1 : 0, 1, 0);\n")
HC_OUT_NEW = HC_OUT_OLD + (
    "deliver(state({output: stream(0)}));\n"
    "check(\"the output's counters reset (Generator, the header's Clear): output badge off at once (1 = yes)\",\n"
    "      off(\"hdr-clip-out\") ? 1 : 0, 1, 0);\n")
HEADER_CHECK = [(HC_DOC_OLD, HC_DOC_NEW), (HC_IN_OLD, HC_IN_NEW), (HC_OUT_OLD, HC_OUT_NEW)]
GP_DOC_OLD = "// clipping while the output's clipped samples rose within the last 5 s, as the header's badge (header.js, HOLD_MS)\n"
GP_DOC_NEW = wrap_comment("clipping while the output's clipped samples rose within the last 5 s, as the header's badge "
                          "(header.js, HOLD_MS); a falling count (a counters reset) ends it at once")
GP_OLD = ("deliver(stateMsg(outWith(3), srcs));\n"
          "check(\"a rise after the reset: clipping again (1 = yes)\", limRed() ? 1 : 0, 1, 0);\n")
GP_NEW = GP_OLD + (
    "run(\"Date.now = () => 1007000\");\n"
    "deliver(stateMsg(outWith(0), srcs));\n"
    "check(\"the counters reset 1 s after that rise, within the 5 s hold: not clipping at once (1 = yes)\", !limRed() ? 1 : 0,\n"
    "      1, 0);\n")
GENERATOR_CHECK = [(GP_DOC_OLD, GP_DOC_NEW), (GP_OLD, GP_NEW)]
INTERFACES = [
    ("  stream's `clipped_samples` has risen within the last 5 s (the rule of the header's clipping badge), and greyed\n"
     "  without an output stream; its tooltip, the strip's (\"Sum and level limit: the output clips\" or \"does not clip\")\n",
     "  stream's `clipped_samples` has risen within the last 5 s and has not fallen since (the rule of the header's\n"
     "  clipping badge), and greyed without an output stream; its tooltip, the strip's\n"
     "  (\"Sum and level limit: the output clips\" or \"does not clip\")\n"),
    ("   \"Input clipping\" and \"Output clipping\" in the error colour while the stream's `clipped_samples` count has risen\n"
     "   within the last 5 s, so that a short overload is still seen, with the count since the stream opened in the tooltip. A\n"
     "   falling count (a reopened stream) is not a rise. Off, each gives its room back to the status line.\n",
     "   \"Input clipping\" and \"Output clipping\" in the error colour while the stream's `clipped_samples` count has risen\n"
     "   within the last 5 s, so that a short overload is still seen, with the count since the stream opened or its counters\n"
     "   were reset in the tooltip. A falling count is not a rise and ends the hold at once: the stream's counters were reset\n"
     "   (the × beside the input's clipped samples in the main page's Input panel, Reset counters in its Engine panel or on\n"
     "   the Generator page, the header's Clear on any page) or the stream reopened, so the badge goes off on every page with\n"
     "   the next state and shows again at the next rise. Off, each keeps its room (the class `off` hides it by visibility),\n"
     "   so that nothing beside it moves.\n"),
]
ROW_AFTER_START = "| `frontend_edits/edit_checks_xy_popup.py` |"
ROW = ("| `frontend_edits/edit_clip_badge_reset.py` | The header's clipping badges (`header.js`) and the Generator's limiter "
       "symbol (`generator.js`): a falling count of clipped samples, from a reset of the counters (the × beside the "
       "input's clipped samples, Reset counters, the header's Clear) or a reopened stream, ends the 5-s hold at once; its "
       "checks in `header_check.js` and `generator_page_check.js`; `interfaces.md`'s two passages on the rule, whose "
       "header badges now keep their room when off, as the code does. Run from the repository root. | Historical |\n")

FILES = {
    "frontend/web/header.js": HEADER_JS,
    "frontend/web/generator.js": GENERATOR_JS,
    "frontend/checks/header_check.js": HEADER_CHECK,
    "frontend/checks/generator_page_check.js": GENERATOR_CHECK,
    "notes/framework/interfaces.md": INTERFACES,
}


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit(f"{rel}: mixed line endings; nothing written")
    return raw.replace("\r\n", "\n"), "\r\n" if crlf else "\n"


def main():
    out = {}
    for rel, edits in FILES.items():
        text, eol = load(rel)
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{rel}: a passage found {n} times, expected 1:\n{old[:100]}\nnothing written")
            text = text.replace(old, new)
            longest = max(len(l) for l in new.split("\n"))
            if longest > 120:
                sys.exit(f"{rel}: a new line of {longest} characters; nothing written")
        out[rel] = (text, eol)
    rel = "notes/framework/scripts_archive/README.md"
    text, eol = load(rel)
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER_START)]
    if len(at) != 1 or any(l.startswith("| `frontend_edits/edit_clip_badge_reset.py`") for l in lines):
        sys.exit(f"{rel}: the row to follow found {len(at)} times, or this row is there already; nothing written")
    lines.insert(at[0] + 1, ROW.rstrip("\n"))
    out[rel] = ("\n".join(lines), eol)
    for rel, (text, eol) in out.items():
        (ROOT / rel).write_bytes(text.replace("\n", eol).encode("utf-8"))
        print(f"{rel}: written")


if __name__ == "__main__":
    main()
