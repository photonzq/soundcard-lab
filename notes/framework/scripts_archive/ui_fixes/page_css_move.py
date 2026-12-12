"""The rules of frontend/web/style.css that a single page uses, moved into that page's own stylesheet (ui_audit.md,
SHR-21): new index.css, generator.css, lockin.css, fra.css and files.css, each linked right after style.css; the
Calibration page's two rules appended to its <style> block, which comes after the style.css link. Each rule keeps its
comment, its text and its order; a comment that described a moved rule and one that stays is kept with the one that
stays and given a pointer, and the moved rule a comment of its own (.plot.minimized, .plot-head .scales + .caption,
.wire.live); #run, #li-hold, left alone in style.css by the main page's group, gets a comment of its own.

Which page uses a rule was read with page_css_usage.py and by eye: .block and .out-device are the Generator page's
only (the other pages' hits are the words "block" in MathML's display="block" and "the block records", and the main
page's id out-device); the colour keys .trace-key-1 to 4 stay, since calibration.js builds them ("trace-key-" + n),
and .wire stays, since the Impedance page's schematic takes the class wire. Each chunk is found by its first line and
the selectors of its rules in order; the script writes nothing when one is not found once, when a new stylesheet
exists already or when a page links it already. Keeps each file's line endings (CRLF). Checks at the end that the
rules of the old style.css are, as text, the rules of the new style.css and of the pages' stylesheets together.

    python notes/framework/scripts_archive/ui_fixes/page_css_move.py [frontend/web]
"""
import re
import sys
from collections import Counter
from pathlib import Path

WEB = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4] / "frontend" / "web"
NL = "\r\n"

# page: [(first line of the chunk, the selectors of its rules in order, comment put before it in the page's sheet)]
MOVES = {
    "index": [
        ("/* Windows' processing of the input (interfaces.md Section 17.3): the caution colour labels the warning. */",
         [".proc-warning p, .proc-changed p", ".proc-buttons",
          "#proc-fold > summary, #out-fold > summary, .panel-fold > summary",
          "#proc-fold > summary h2, #out-fold > summary h2, .panel-fold > summary h2"], None),
        (".plot.minimized {", [".plot.minimized"],
         "/* A minimized plot panel is only its heading (usability review 4.1). */"),
        (".plot-head .scales + .caption { margin-left: 0; }", [".plot-head .scales + .caption"],
         "/* The window buttons right after the scale controls: the scales' own auto margin puts both at the right. */"),
        ("/* Window controls of the plot panels: the browser's own buttons showing the caption glyphs of the Windows icon "
         "font,", [".plot-head .caption", ".caption button"], None),
        (".panel.minimized {", [".panel.minimized", ".panel.minimized canvas", ".plots.maximized > .panel:not(.maxed)"],
         None),
        ("/* The main page's dialog of the input's controls (inputcontrols.js; interfaces.md, Section 28.7): layout only. "
         "The", ["dialog.ic-dialog", ".ic-sources", ".ic-sources p", "#ic-table", "#ic-table td", "#ic-table .ic-num",
                 ".ic-reply"], None),
        ("/* Main page reserved reply lines and fixed-width toggle buttons. */",
         ["#m-msg, #tone-msg, #src-msg, #counters-msg, #proc-reply, #out-reply, #scope-msg, #persist-msg, #spec-msg",
          ".plot-head > #scope-info", ".plot-head > #scope-persist", ".plot-head > #spec-info, .plot-head > #sgram-info",
          "#scope-y-val", "#avg-sum, #cross-sum"], None),
        ("#scope-run { min-width: 7.5em; }", ["#scope-run", "#avg-hold", "#tone-toggle", "#src-start"], "compact"),
    ],
    "generator": [
        ("/* The generator page: the block diagram beside the preview of the output. */",
         ["main.generator > .diagram-panel", ".diagram", ".diagram svg", ".block", ".block-head",
          ".block-name, .block-title", ".block-head > .block-name", ".block-text", ".junction", ".bus-label",
          ".in-label", ".io-symbol", ".io-glyph", ".sum-block", ".sum-sign", ".diagram .lim-sign", ".lim-sign polyline",
          ".sum-clipped", ".out-device", ".out-device .block-text"], None),
        (".wire.live {", [".wire.live"],
         "/* The path of a block that plays in the accent fill colour; idle wires keep the plot frame's colour (.wire in" + NL +
         "   style.css). */"),
        ("/* The three lines under the diagram (generator.js, showDiagLines; ui_audit.md, GEN-1): what plays, the "
         "refusals, the", [".diag-state", ".diag-state > p", "#d-msg, #t-msg, #out-counters-msg", "#d-state, #t-state"],
         None),
        ("/* The filter editor of a generator slot (genfilter.js; interfaces.md, Section 25.5): layout only. It floats "
         "like the", ["dialog.gf-dialog", "dialog.gf-dialog[open]", "dialog.gf-dialog > *",
                      "dialog.gf-dialog > .gf-blocks", "dialog.gf-dialog .form", ".gf-block", ".gf-block-head",
                      ".gf-block-head .block-name", ".gf-bands", ".gf-band", ".gf-band input", ".gf-add", ".gf-plot",
                      ".gf-plot canvas", ".gf-plot.gf-pz canvas", ".gf-plot.gf-pz .plot-head select", ".gf-pz-list",
                      ".block-buttons", ".filter-box", ".filter-text"], None),
        (".filter-box .none {", [".filter-box .none", ".row-add"], None),
    ],
    "lockin": [
        ("/* Lock-in reserved message lines, stable summary lines, and fixed-layout readout/statistics tables. */",
         ["#li-msg", "#li-p-msg, #li-f-msg, #li-c-msg, #li-d-msg, #li-filter-info, #li-stats-msg", "#li-filter-info",
          "#li-stats-msg", "#li-pending, #li-p-pending, #li-f-pending, #li-c-pending",
          "#li-p-pending, #li-f-pending, #li-c-pending", ".li-row2", ".li-state-line", "#li-hist-info, #li-hist-cap",
          "#li-refn-label", "#li-d-sum, #li-fb-sum", "table.li-read-table, table.li-stats-table", "table.li-read-table",
          "table.li-stats-table", "table.li-read-table td:nth-child(10), table.li-read-table th:nth-child(10)",
          "table.li-read-table td:nth-child(11)"], None),
    ],
    "fra": [
        ("/* A reserved warning line with a link the ellipsis never cuts (fra.js, showShared): two lines of room, the "
         "text cut", [".msg-line-link", ".msg-line-link > span", ".msg-line-link > a"], None),
        (".fra-main #fra-devices, .fra-main #fra-reference-warn { margin-bottom: 8px; }",
         [".fra-main #fra-devices, .fra-main #fra-reference-warn"], None),
        (".fra-result-main {", [".fra-result-main"], "compact"),
        ("#fra-margins-info {", ["#fra-margins-info", ".fra-result-bar #fra-legend", ".fra-h1"], "compact"),
        (".fra-h2 {", [".fra-h2", ".fra-coherence-panel", ".fra-zoom", ".fra-phase-mode", ".fra-phase-mode input",
                       ".fra-phase-controls", ".fra-phase-controls .fra-phase-mode", "#fra-gate-form .form"], "compact"),
    ],
    "files": [
        ("/* The Files page's names (recordings, snapshots) are never broken at their hyphens (usability review 4.4). */",
         ["#rec-files td:first-child, #snap-files td:first-child", "#rec-files td.num, #snap-files td.num",
          "#rec-files td.act, #snap-files td.act"], None),
    ],
    "calibration": [
        ("#cal-files {", ["#cal-files", "#cal-comp-tol"], None),
    ],
}

HEADERS = {
    "index": "/* The Scope and spectrum page (index.html): the rules that only this page uses. The rules that several pages" + NL +
             "   share are in style.css, which the page loads first (ui_audit.md, SHR-21). */",
    "generator": "/* The Generator page (generator.html) with its filter editor (genfilter.js, filterblocks.js, polezero.js): the" + NL +
                 "   rules that only this page uses. The rules that several pages share are in style.css, which the page loads" + NL +
                 "   first (ui_audit.md, SHR-21). */",
    "lockin": "/* The Lock-in page (lockin.html): the rules that only this page uses. The rules that several pages share are in" + NL +
              "   style.css, which the page loads first (ui_audit.md, SHR-21). */",
    "fra": "/* The FRA page (fra.html): the rules that only this page uses. The rules that several pages share are in" + NL +
           "   style.css, which the page loads first; the FRA page's rules that the Sweeps or the Impedance page also takes" + NL +
           "   (.fra-settings, .fra-main, .fra-result-bar and others) are there too (ui_audit.md, SHR-21). */",
    "files": "/* The Files page (files.html): the rules that only this page uses. The rules that several pages share are in" + NL +
             "   style.css, which the page loads first (ui_audit.md, SHR-21). */",
}

# comments of style.css that described a moved rule and one that stays: [old, new], each found once
STYLE_EDITS = [
    ("   fit a 720 px window; a minimized one is only its heading. */",
     "   fit a 720 px window; a minimized one is only its heading (.plot.minimized in index.css). */"),
    ("/* Idle wires in the plot frame's colour; the path of a block that plays in the accent fill colour. */",
     "/* Idle wires in the plot frame's colour; the path of a block that plays in the accent fill colour (.wire.live in" + NL +
     "   generator.css). */"),
    (NL + "#run, #li-hold { min-width: 9.5em; }",
     NL + "/* Toggle buttons of a fixed width on two pages: the main page's Run and the Lock-in page's Hold. */" + NL +
     "#run, #li-hold { min-width: 9.5em; }"),
]

STYLE_LINK = '<link rel="stylesheet" href="/static/style.css">'


def fail(msg):
    sys.exit(f"stopped, nothing written: {msg}")


def norm(s):
    return " ".join(s.split())


def find_chunk(text, first, selectors):
    """(start, end) of the lines from the line `first` through the line that closes the last of `selectors`."""
    if text.count(NL + first) != 1:
        fail(f"the line {first[:60]!r} is not found once")
    start = text.index(NL + first) + len(NL)
    pos = start
    for sel in selectors:
        while True:
            m = re.match(r"\s+|/\*.*?\*/", text[pos:], re.S)
            if not m:
                break
            pos += m.end()
        brace = text.index("{", pos)
        if norm(text[pos:brace]) != sel:
            fail(f"expected the rule {sel!r}, found {norm(text[pos:brace])!r}")
        close = text.index("}", brace)
        if "{" in text[brace + 1:close]:
            fail(f"a nested block in {sel!r}")
        pos = close + 1
    eol = text.index(NL, pos)
    rest = text[pos:eol].strip()
    if rest and not (rest.startswith("/*") and rest.endswith("*/")):
        fail(f"text after the rule {selectors[-1]!r}: {rest!r}")
    return start, eol + len(NL)


def rules_of(css):
    """Counter of (selectors, declarations) of every rule, comments taken out, @media blocks named."""
    clean = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    out = Counter()
    for m in re.finditer(r"(@media[^{]*)\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}|([^{}@]+)\{([^{}]*)\}", clean):
        if m.group(1):
            for r in re.finditer(r"([^{}]+)\{([^{}]*)\}", m.group(2)):
                out[(norm(m.group(1)) + " " + norm(r.group(1)), norm(r.group(2)))] += 1
        else:
            out[(norm(m.group(3)), norm(m.group(4)))] += 1
    return out


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    style = read(WEB / "style.css")
    if style.count(NL) != style.count("\n") or NL * 3 in style:
        fail("style.css is not CRLF throughout, or has two blank lines in a row")
    spans = []
    taken = {}
    for page, chunks in MOVES.items():
        for first, selectors, lead in chunks:
            s, e = find_chunk(style, first, selectors)
            spans.append((s, e))
            taken.setdefault(page, []).append((style[s:e], lead))
    spans.sort()
    for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
        if s2 < e1:
            fail("two chunks overlap")

    # the new style.css: the chunks out, a blank line left where two met, the comments' pointers
    new_style = style
    for s, e in reversed(spans):
        new_style = new_style[:s] + new_style[e:]
    while NL * 3 in new_style:
        new_style = new_style.replace(NL * 3, NL * 2)
    new_style = new_style.rstrip(NL) + NL
    for old, new in STYLE_EDITS:
        if new_style.count(old) != 1:
            fail(f"the comment {old.strip()[:60]!r} is not found once")
        new_style = new_style.replace(old, new)

    # the pages' sheets
    outputs = {}
    for page, chunks in taken.items():
        html_path = WEB / f"{page}.html"
        html = read(html_path)
        if html.count(STYLE_LINK) != 1:
            fail(f"{page}.html does not link style.css once")
        if page == "calibration":
            head = html[:html.index("</head>")]
            if not (head.count("<style>") == 1 and head.index(STYLE_LINK) < head.index("<style>")):
                fail("calibration.html: no single <style> block after the style.css link")
            block = "".join(text for text, _ in chunks)
            if "#cal-files" in html:
                fail("calibration.html has #cal-files already")
            html = html.replace(NL + "</style>", NL + block.rstrip(NL) + NL + "</style>", 1)
            outputs[html_path] = html
            continue
        css_path = WEB / f"{page}.css"
        link = f'<link rel="stylesheet" href="/static/{page}.css">'
        if css_path.exists() or link in html:
            fail(f"{page}.css exists or is linked already")
        parts = [HEADERS[page]]
        for text, lead in chunks:
            body = text.rstrip(NL)
            if lead == "compact":
                parts[-1] = parts[-1] + NL + body
            elif lead:
                parts.append(lead + NL + body)
            else:
                parts.append(body)
        outputs[css_path] = (NL * 2).join(parts) + NL
        outputs[html_path] = html.replace(STYLE_LINK, STYLE_LINK + NL + link, 1)

    # the rules, as text, are the same before and after
    before = rules_of(style)
    after = rules_of(new_style)
    for path, text in outputs.items():
        if path.suffix == ".css":
            after += rules_of(text)
        elif path.name == "calibration.html":
            after += rules_of(re.search(r"<style>(.*?)</style>", text, re.S).group(1))
    before += rules_of(re.search(r"<style>(.*?)</style>", read(WEB / "calibration.html"), re.S).group(1))
    if before != after:
        fail(f"the rules differ: {sorted((before - after).items())[:3]} / {sorted((after - before).items())[:3]}")

    write(WEB / "style.css", new_style)
    for path, text in outputs.items():
        write(path, text)
    moved = {p: sum(len(rules_of(t)) for t, _ in c) for p, c in taken.items()}
    print(f"style.css: {sum(rules_of(style).values())} rules before, {sum(rules_of(new_style).values())} after, "
          f"{style.count(NL)} lines before, {new_style.count(NL)} after")
    for page, n in moved.items():
        print(f"  {n:3d} rules to {page}")
    print("the rules as text: the same before and after")


if __name__ == "__main__":
    main()
