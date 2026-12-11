"""interfaces.md Sections 8.3 and 8.5 after the message lines that were shown and hidden with `hidden` were given their
room (ui_audit.md FLT-3, SWP-6, FRA-2, FRA-9, IMP-9, MAIN-4): the rule for every page's message lines in 8.3, the FRA
page's shared-output note in 8.5. A changed paragraph is wrapped again at 120 characters. Argument: the repository root.
"""
import re
import sys
import textwrap

PATH = sys.argv[1] + "/notes/framework/interfaces.md"

OLD_FRA = ("while playing, \"…: a run's response would contain it.\" before), with a link to the generator page.")
NEW_FRA = ("while playing, \"…: a run's response would contain it.\" before), with a link to the generator page beside it; the "
           "note has two lines of room, kept while there is nothing to say, and names the inputs' pass-through rows "
           "\"input 1\" and \"input 2\" (the slots of `generator.inputs`), as the generator page does, rather than by "
           "their source numbers.")

RULE = ("A message line keeps its room on every page (the user's rule: a message never moves another element unless the "
        "page is really out of room). A status, reply or warning line is always in the layout, one or two lines tall "
        "(`.msg-line` and `.msg-line-2` of `style.css`), cut with an ellipsis where it is longer and with its full text "
        "as its title; a line with nothing to say is left empty, or hidden by its visibility when its text is fixed, "
        "and never taken out of the layout with `hidden`.")
AFTER = "New and Load drop the edits of the file's fields."


def para_bounds(lines, i):
    s = i
    while (s > 0 and lines[s - 1].strip() and not lines[s - 1].startswith("#") and
           not lines[s].startswith("- ")):
        s -= 1
    e = i + 1
    while e < len(lines) and lines[e].strip() and not lines[e].startswith("- ") and not lines[e].startswith("#"):
        e += 1
    return s, e


def main():
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    pat = re.compile(r"\s+".join(re.escape(w) for w in OLD_FRA.split()))
    hits = []
    for i in range(len(lines)):
        if not lines[i].strip() or lines[i].startswith("#"):
            continue
        s, e = para_bounds(lines, i)
        if s != i and not (i == 0):
            continue  # each paragraph once, from its first line
        joined = " ".join(l.strip() for l in lines[s:e])
        if pat.search(joined):
            hits.append((s, e, joined))
    if len(hits) != 1:
        sys.exit(f"the FRA sentence found {len(hits)} times")
    s, e, joined = hits[0]
    lines[s:e] = textwrap.wrap(pat.sub(lambda m: NEW_FRA, joined), width=120, break_long_words=False,
                               break_on_hyphens=False)
    want = AFTER.split(" of the ")
    k = [i for i in range(1, len(lines)) if lines[i].rstrip() == want[1] and
         lines[i - 1].rstrip().endswith(want[0] + " of the")]
    if len(k) != 1:
        sys.exit("the replies paragraph not found once")
    lines[k[0] + 1:k[0] + 1] = [""] + textwrap.wrap(RULE, width=120, break_long_words=False, break_on_hyphens=False)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
