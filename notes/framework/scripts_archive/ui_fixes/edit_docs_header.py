"""interfaces.md Sections 8 (the state's status_detail), 8.3, 8.4 and 9, and usability_review.md 4.3, after the header in
two rows of ui_audit.md (decision 2; SHR-1, SHR-2, SHR-17, SHR-19) was built: row 2's reserved slots, the status line
that shows trouble only with the pages' own states, one wording for a lost connection, the gateway's text for breaks
in the input. Each changed paragraph or list item is wrapped again at 120 characters. Argument: the repository root.
"""
import re
import sys
import textwrap

ROOT = sys.argv[1]

# (file, old text, new text): old matched with any run of white space between its words, once in the file
EDITS = [
    ("interfaces.md",
     "`level` (`ok`, `warning` or `error`), `platform`",
     "`level` (`ok`, `warning` or `error`), `status_detail` (text, usually empty: what the status sums up, at present "
     "the counts of the breaks in the input; the pages put it in the status line's tooltip), `platform`"),
    ("interfaces.md",
     "Every page (`index.html`, `generator.html`, `lockin.html`, `fra.html`, `meters.html`, `files.html`) has the same "
     "header and loads `web/header.js` last:",
     "Every page (`index.html`, `generator.html`, `lockin.html`, `fra.html`, `sweeps.html`, `impedance.html`, "
     "`meters.html`, `files.html`, `filters.html`, `calibration.html`) has the same header and loads `web/header.js` "
     "last. The header has two rows whose height never follows what they show: row 1 the title, the links, the output "
     "icon and Stop output, which wraps whole items only when the window is too narrow for it; row 2 "
     "(`div.header-line`, 20 px high) the status line, the input and output clipping badges and Stop output's reply, "
     "each in room of its own, so that no message moves anything else:"),
    ("interfaces.md",
     "Scope and spectrum, Generator, Lock-in, FRA, Meters and Files, in that order, each opening in a window of its own "
     "(`target` `scm-main`, `scm-generator`, `scm-lockin`, `scm-fra`, `scm-meters`, `scm-files`);",
     "Scope and spectrum, Generator, Lock-in, FRA, Sweeps, Impedance, Meters, Files, Filters and Calibration, in that "
     "order, each opening in a window of its own (`target` `scm-main`, `scm-generator`, `scm-lockin`, `scm-fra`, "
     "`scm-sweeps`, `scm-impedance`, `scm-meters`, `scm-files`, `scm-filters`, `scm-calibration`);"),
    ("interfaces.md",
     "The gateway's reply shows beside it for 5 s.",
     "The gateway's reply shows for 5 s at the right end of row 2, under the button, in a slot of fixed width (16em of "
     "its 12 px type) cut with an ellipsis, with the full text as its title; a page request the gateway could not read "
     "(usability review 2.8) shows there too, and a Stop without a gateway says \"The gateway is not reachable.\""),
    ("interfaces.md",
     "\"No output stream\" or \"No connection to the gateway\".",
     "\"No output stream\" or \"The gateway is not reachable\", and \"Connecting to the gateway\" before the header's "
     "connection opens."),
    ("interfaces.md",
     "Shown only when they apply: \"Input clipping\" and \"Output clipping\" in the error colour",
     "In row 2, before the Stop reply, \"Input clipping\" and \"Output clipping\" in the error colour"),
    ("interfaces.md",
     "A falling count (a reopened stream) is not a rise.",
     "A falling count (a reopened stream) is not a rise. Off, each keeps its room (the class `off`, "
     "`visibility: hidden`), never the `hidden` attribute."),
    ("interfaces.md",
     "(header.js in Node with stand-ins: the marked link, the indicators, the clipping hold, the Stop reply cleared, a "
     "folding box kept),",
     "(header.js in Node with stand-ins: the marked link, the indicators, the clipping hold with the badges switched by "
     "their class, the Stop reply and its title cleared, a folding box kept, the status line's rule for ok, warning and "
     "error with the page states and the lost connection; from the markup of the ten pages the same two-row outline "
     "with no element hidden by the attribute, and the stylesheet's reserved slots), `pages_header_check.py` (in a "
     "browser: the outline on every page, and with the longest status, both badges and a Stop reply written at once "
     "the header's height, `main`'s top, Stop output and every slot unchanged within 0.5 px; the fonts drawn, Section "
     "9),"),
    ("interfaces.md",
     "says \"running, with breaks in the input (see the counters)\" while",
     "says \"running, with breaks in the input\" (in the caution colour) while"),
    ("interfaces.md",
     "beyond one of each per stream session. The first packet",
     "beyond one of each per stream session; the state's `status_detail` gives the counts (\"3 gap events, 1 repeated "
     "packet\"), which the pages put in the status line's tooltip, and the main page's Engine panel lists the counters "
     "themselves. The first packet"),
    ("interfaces.md",
     "The header wraps whole items.",
     "The header keeps two rows (Section 8.3): row 1 wraps whole items only when the window is too narrow for it, and "
     "no status, badge or reply in row 2 changes the header's height or moves anything else."),
    ("usability_review.md",
     "- **4.3:** the header wraps whole items.",
     "- **4.3:** the header wraps whole items. Replaced by the user's decision on the audit (`ui_audit.md`, decision 2): "
     "two rows, row 1 the title, the links, the output icon and Stop output, row 2 reserved slots for the status, both "
     "clipping badges and the Stop reply; the status shows warnings and errors only, and a page's own state "
     "(\"sweeping\", \"measuring\"); `interfaces.md` Section 8.3."),
]

STATUS_ITEM = (
    "4. **The status line**, at the left of row 2, taking the room the badges and the reply leave, on one line cut "
    "with an ellipsis, its full text as its title. It shows trouble only: the gateway's `status` while its `level` is "
    "`warning` or `error`, in that level's colour, with `status_detail` in brackets in the title; and the page's own "
    "words about its connection: \"connecting to the gateway\" until the first state, \"the gateway is not reachable; "
    "retrying\" while its WebSocket is closed, \"the gateway is not reachable; the last change was not sent\" when a "
    "change could not be sent. While all is well it is empty: the gateway's \"running\" at the level `ok` is not shown. "
    "A page may put its own state in front: the Sweeps page \"sweeping\" while the state's `sweep.running`, the FRA "
    "page \"measuring\" while its own run aligns, measures or analyzes; in the accent text colour while nothing is "
    "wrong, otherwise before the trouble and in its colour (\"sweeping · running, with breaks in the input\"). The "
    "pages write it through `ScmHeader` (header.js): `gateway(m, pageState)`, `connection(socket, m, pageState)`, "
    "`retrying()`, `notSent()`, `status(text, level, pageState, detail)`; `ScmHeader.last` holds the last call for the "
    "checks. The page scripts call it as `globalThis.ScmHeader?.…`, since they load before header.js.")

ITEM = re.compile(r"^(\s*)(\d+\.|-)\s")


def block(lines, i):
    """The paragraph or list item holding line i, [start, end), and the indent of its continuation lines; a table row
    is a block of its own."""
    if lines[i].startswith("|"):
        return i, i + 1, ""
    s = i
    while s > 0 and lines[s - 1].strip() and not lines[s - 1].startswith("#") and not ITEM.match(lines[s]) \
            and not lines[s].startswith("|"):
        s -= 1
    e = i + 1
    while e < len(lines) and lines[e].strip() and not ITEM.match(lines[e]) and not lines[e].startswith("#"):
        e += 1
    m = ITEM.match(lines[s])
    indent = " " * (len(m.group(0))) if m else ""
    return s, e, indent


def rewrap(lines, s, e, indent):
    joined = " ".join(l.strip() for l in lines[s:e])
    lines[s:e] = textwrap.wrap(joined, width=120, subsequent_indent=indent, break_long_words=False,
                               break_on_hyphens=False)


def main():
    files = {}
    for name in ("interfaces.md", "usability_review.md"):
        with open(f"{ROOT}/notes/framework/{name}", encoding="utf-8", newline="") as f:
            src = f.read()
        files[name] = [src, "\r\n" if "\r\n" in src else "\n"]
    for name, old, new in EDITS:
        src, eol = files[name]
        lines = src.split(eol)
        pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
        hits = []
        for i in range(len(lines)):
            if not lines[i].strip() or lines[i].startswith("#"):
                continue
            s, e, indent = block(lines, i)
            if s != i:
                continue
            joined = " ".join(l.strip() for l in lines[s:e])
            if pat.search(joined):
                hits.append((s, e, indent, joined))
        if len(hits) != 1 or len(pat.findall(hits[0][3])) != 1:
            sys.exit(f"{name}: not found once: {old[:60]}")
        s, e, indent, joined = hits[0]
        if lines[s].startswith("|"):  # a table row stays one line
            lines[s:e] = [pat.sub(lambda m: new, l) for l in lines[s:e]]
        else:
            lines[s:e] = [pat.sub(lambda m: new, joined)]
            rewrap(lines, s, s + 1, indent)
        files[name][0] = eol.join(lines)
    # the status line as item 4 of Section 8.3's list, the items after it renumbered
    src, eol = files["interfaces.md"]
    lines = src.split(eol)
    k = [i for i, l in enumerate(lines) if l.startswith("4. **Its own connection.**")]
    if len(k) != 1:
        sys.exit("item 4 of Section 8.3 not found once")
    k = k[0]
    j = [i for i in range(k, k + 40) if lines[i].startswith("5. **The layout kept across reloads**")]
    if len(j) != 1:
        sys.exit("item 5 of Section 8.3 not found")
    lines[j[0]] = "6." + lines[j[0]][2:]
    lines[k] = "5." + lines[k][2:]
    lines[k:k] = textwrap.wrap(STATUS_ITEM, width=120, subsequent_indent="   ", break_long_words=False,
                               break_on_hyphens=False)
    files["interfaces.md"][0] = eol.join(lines)
    for name, (src, eol) in files.items():
        with open(f"{ROOT}/notes/framework/{name}", "w", encoding="utf-8", newline="") as f:
            f.write(src)


if __name__ == "__main__":
    main()
