"""The Impedance equation's greyed terms carry a class instead of a fixed colour (ui_audit.md, IMP-23): the generator
make_impedance_equations.js turns KaTeX's mathcolor="#A0A0A0" (from \\textcolor) into class="imp-grey" as it writes,
the pre-rendered impedance_equations.js gets the same replacement (64 terms) so that it stays in step without KaTeX,
impedance.css colours .imp-grey with the palette's disabled text colour, and the page's check reads that rule.
Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/impedance_grey_class.py
"""
import sys

EDITS = [
    ("frontend/tools/make_impedance_equations.js",
     "// measures it; a skipped step's term is greyed through \\textcolor, which KaTeX's MathML output turns into a mathcolor\n"
     "// attribute. With four steps",
     "// measures it; a skipped step's term is greyed through \\textcolor, which KaTeX's MathML output turns into a mathcolor\n"
     "// attribute, written here as the class imp-grey, which impedance.css colours with the palette's disabled text colour\n"
     "// (ui_audit.md, IMP-23). With four steps", 1),
    ("frontend/tools/make_impedance_equations.js",
     'const tex = (s, display = false) => katex.renderToString(s, {output: "mathml", displayMode: display, throwOnError: true});\n',
     'const tex = (s, display = false) => katex.renderToString(s, {output: "mathml", displayMode: display, throwOnError: true})\n'
     '    .replaceAll(`mathcolor="${GREY}"`, \'class="imp-grey"\');\n', 1),
    ("frontend/web/impedance_equations.js", 'mathcolor=\\"#A0A0A0\\"', 'class=\\"imp-grey\\"', 64),
    ("frontend/web/impedance.css",
     '/* The equation\'s greyed terms (impedance_equations.js writes them with mathcolor="#A0A0A0") in the palette\'s disabled\n'
     '   text colour (ui_audit.md, IMP-23); an author rule outranks the presentational attribute. */\n'
     '.imp-eq [mathcolor="#A0A0A0" i] { color: var(--text-disabled); }\n',
     '/* The equation\'s greyed terms (impedance_equations.js marks them with the class imp-grey) in the palette\'s disabled\n'
     '   text colour (ui_audit.md, IMP-23). */\n'
     '.imp-eq .imp-grey { color: var(--text-disabled); }\n', 1),
    ("frontend/checks/impedance_page_check.js",
     '          /\\.imp-eq \\[mathcolor="#A0A0A0" i\\] \\{ color: var\\(--text-disabled\\); \\}/.test(css) &&\n'
     '          !/#A0A0A0;/i.test(css) ? 1 : 0, 1, 0);\n',
     '          /\\.imp-eq \\.imp-grey \\{ color: var\\(--text-disabled\\); \\}/.test(css) && !/#A0A0A0/i.test(css) &&\n'
     '          !/mathcolor=\\\\"#A0A0A0/i.test(fs.readFileSync(path.join(WEB, "impedance_equations.js"), "utf8")) ? 1 : 0, 1, 0);\n', 1),
]


def main():
    texts = {}
    for path, old, new, count in EDITS:
        text = texts.get(path) or open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        old, new = old.replace("\n", eol), new.replace("\n", eol)
        if text.count(old) != count:
            sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}, {count} expected; nothing written")
        texts[path] = text.replace(old, new)
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path} written")


if __name__ == "__main__":
    main()
