"""interfaces.md Sections 8.1, 8.3, 8.5 and 25.5 after the generator page's block geometry and lines of ui_audit.md
GEN-1, GEN-3 to GEN-6, GEN-8 and GEN-10 to GEN-12 were built: two summary lines per block, the blocks' width from
their heads, three lines under the diagram, the filter boxes' and the output device's state first, the dialogs'
state lines. A changed paragraph is wrapped again at 120 characters. Argument: the repository root.
"""
import re
import sys
import textwrap

ROOT = sys.argv[1]
PATH = ROOT + "/notes/framework/interfaces.md"

EDITS = [
    # 8.1, Blocks
    ("a Settings button and a line that states what the block plays. The settings open",
     "a Settings button and two lines under them: what the block plays (its kind, shape, frequency or range) and how "
     "much (its level in the units chosen, Section 22.6, with the volts, its phase and its bursts); an input's row reads "
     "\"Filtered\" or \"Raw\" over its gain, the FRA excitation's row \"Measuring\" while the measurement aligns or "
     "measures and \"Idle\" otherwise. The geometry is fixed for each build from what does not change with the state: a "
     "block is 70 px high and the rows stand 78 px apart; the blocks' width is that of the widest row head (On box, "
     "name, buttons) as the page's fonts draw it, measured at each build and held between 230 and 300 px, the diagram "
     "being built once more when it changed, and again when a font that arrives later changes it; a longer name is cut "
     "with an ellipsis before the buttons, which are never cut. Every line of a block, a filter box and the output "
     "device is one line tall, cut with an ellipsis where it does not fit, its full text as its title. The settings "
     "open"),
    # 8.1, Routing
    ("unticking the last one is refused with a note, and its On box",
     "unticking the last one is refused with a note on the refusals line under the diagram, and its On box"),
    # 8.1, Sum and output
    ("Above it are the outputs' symbols; the output device's name and format stand at the diagram's top left.",
     "Above it are the outputs' symbols; the output device's name and, under it, its state first and its format "
     "(\"Running · 48000 Hz, 2 channels, float32, shared, buffer 480 frames\") stand at the diagram's top left."),
    # 8.1, checks
    ("`generator_render_check.py` (headless Edge against a stand-in gateway, no engine),",
     "`generator_render_check.py` (headless Edge against a stand-in gateway, no engine; it also counts the lines that "
     "the ellipsis cuts and the row buttons past their block's inner edge, and checks the three lines under the diagram "
     "at 16 px each),"),
    # 8.5, Pages
    ("While the measurement plays (`fra_out.playing`), a row whose signal shares an output with the excitation, and the "
     "excitation's own row, say so in the caution colour; the line under the diagram carries no FRA note (the FRA page "
     "has it), and when no measurement plays the rows say nothing of the FRA.",
     "The excitation's row reads \"Measuring\" while the measurement plays (`fra_out.playing`) and \"Idle\" otherwise. "
     "While it plays, the rows whose signals share an output with the excitation, and the excitation's own row, are "
     "drawn in the caution colour, and no text of the FRA's is written under the diagram (the FRA page has it); when no "
     "measurement plays the rows say nothing of the FRA."),
    # 25.5, the filter boxes
    ("it adds \"(not loaded)\" as a warning when the engine does not have the filter, says so when every block is "
     "bypassed, and warns of a filter the engine reports that the gateway does not know.",
     "its second line starts with \"Not loaded\" as a warning when the engine does not have the filter (\"Not loaded · "
     "2 sections, 255 taps, 2.66 ms\"), so that the ellipsis never cuts the warning; the box says so when every block "
     "is bypassed, and warns of a filter the engine reports that the gateway does not know (\"Filter of an earlier "
     "session\", with \"Off or Apply replaces it.\" in its title). Each line is cut with an ellipsis where the box is "
     "too narrow, and the box always has a title: the gateway's full summary (with \"(not loaded)\"), or what the box "
     "says."),
]

# 8.1: a new bullet before Preview
UNDER = ("- **Under the diagram.** Three lines, always there and one line tall each, cut with an ellipsis, the full text "
         "as title: what plays (\"Playing: Tone generator, Source 3.\" or \"Nothing plays.\"); the refusals in the error "
         "colour (first the page's own note, such as a refused routing click or Add, which goes at the user's next "
         "press of the pointer or of a key on the page, then the engine's refusals by row); the warnings in the caution "
         "colour (the engine's replies taken with a reservation, such as \"Tone generator: held at the level limit.\", "
         "and outputs whose factors differ from a block's first output), rows with the same text named together. A row "
         "with a warning there is drawn in the caution colour; plain confirmations are not shown.")
PREVIEW = "- **Preview.** The time plot and the spectrum of kinds 5 and 6"

# 8.3: a new paragraph after the one on replies (it ends with "file's fields.")
DIALOGS = ("On the generator page the source and tone dialogs' state lines say \"Playing\" or \"Off\" with what the row "
           "does not show (a multitone's crest factor, a sweep's length, the bin of a locked tone), and the engine's "
           "reply only when it is a refusal or a warning, in their colours; two lines are reserved for each, the rest "
           "cut, the full text as title. A dialog that grows past the window's bottom moves up, and one taller than "
           "the window scrolls.")
AFTER = "New and Load drop the edits of the file's fields."


def para_bounds(lines, i):
    """The paragraph (or bullet) holding line i: [start, end)."""
    s = i
    while (s > 0 and lines[s - 1].strip() and not lines[s - 1].startswith("#") and
           not lines[s].startswith("- ")):
        s -= 1
    e = i + 1
    while e < len(lines) and lines[e].strip() and not lines[e].startswith("- ") and not lines[e].startswith("#"):
        e += 1
    return s, e


def wrap(text, bullet):
    if bullet:
        return textwrap.wrap(text, width=120, initial_indent="", subsequent_indent="  ",
                             break_long_words=False, break_on_hyphens=False)
    return textwrap.wrap(text, width=120, break_long_words=False, break_on_hyphens=False)


def main():
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    for old, new in EDITS:
        pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
        # find the line where the match starts, within the joined text of its paragraph
        hit = None
        for i in range(len(lines)):
            if not lines[i].strip() or lines[i].startswith("#"):
                continue
            s, e = para_bounds(lines, i)
            joined = " ".join(l.strip() for l in lines[s:e])
            if pat.search(joined):
                hit = (s, e, joined)
                break
        if hit is None:
            sys.exit("not found: " + old[:60])
        s, e, joined = hit
        if len(pat.findall(joined)) != 1:
            sys.exit("not unique: " + old[:60])
        text = pat.sub(lambda m: new, joined)
        bullet = lines[s].startswith("- ")
        lines[s:e] = wrap(text, bullet)
    k = next(i for i, l in enumerate(lines) if l.startswith(PREVIEW))
    lines[k:k] = wrap(UNDER, True)
    k = next(i for i in range(1, len(lines)) if lines[i].rstrip() == AFTER.split(" of the ")[1] and
             lines[i - 1].rstrip().endswith(AFTER.split(" of the ")[0] + " of the"))
    lines[k + 1:k + 1] = [""] + wrap(DIALOGS, False)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
