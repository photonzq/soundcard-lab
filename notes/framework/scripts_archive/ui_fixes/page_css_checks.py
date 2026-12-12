"""The Node page checks that read a rule of style.css which page_css_move.py moved to a page's own stylesheet
(ui_audit.md, SHR-21) read it there: files_page_check.js from files.css (FIL-7), fra_page_check.js from fra.css
(FRA-15), generator_page_check.js from generator.css (the diagram's lines, GEN-1 to GEN-10), genfilter_page_check.js
from style.css and generator.css together (GEN-18: the roots' list, and no one-line rule over the two-line ones in
either), input_controls_page_check.js from style.css and index.css together (the dialog's reserved lines),
lockin_units_check.js from lockin.css (LCK-4, LCK-5, LCK-8) and page_logic_check.js from index.css (MAIN-3, MAIN-5,
MAIN-17, MAIN-20); header_check.js looks for an old .fra-header rule in fra.css as well as in style.css. Exact text
replacements, each required once; writes nothing if one is not found; keeps each file's line endings. Run from the
repository root:

    python notes/framework/scripts_archive/ui_fixes/page_css_checks.py
"""
import sys
from pathlib import Path

CHECKS = Path("frontend/checks")

EDITS = {
    "files_page_check.js": [
        ('const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");\r\n'
         'check("FIL-7: style.css gives the Size cells',
         'const css = fs.readFileSync(path.join(WEB, "files.css"), "utf8");\r\n'
         'check("FIL-7: files.css gives the Size cells'),
    ],
    "fra_page_check.js": [
        ('    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");\r\n'
         '    const col = /#fra-gate-form',
         '    const css = fs.readFileSync(path.join(WEB, "fra.css"), "utf8");\r\n'
         '    const col = /#fra-gate-form'),
    ],
    "generator_page_check.js": [
        ("// diagram, the blocks' width from their heads with a stand-in font's widths, and the rules of style.css that keep each\r\n"
         "// line one line tall. No browser and no engine are used; drawing calls are recorded, not rendered.",
         "// diagram, the blocks' width from their heads with a stand-in font's widths, and the rules of generator.css that keep\r\n"
         "// each line one line tall. No browser and no engine are used; drawing calls are recorded, not rendered."),
        ("// Each kind of line keeps one line's height whether or not it has text (style.css), and the rows' lines, the filter\r\n"
         "// boxes' lines and the dialogs' state lines are reserved and cut with an ellipsis.",
         "// Each kind of line keeps one line's height whether or not it has text (generator.css), and the rows' lines, the\r\n"
         "// filter boxes' lines and the dialogs' state lines are reserved and cut with an ellipsis."),
        ('const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8").replace(',
         'const css = fs.readFileSync(path.join(WEB, "generator.css"), "utf8").replace('),
        ('check("style.css: each line under the diagram', 'check("generator.css: each line under the diagram'),
        ('check("style.css: a row\'s summary line', 'check("generator.css: a row\'s summary line'),
        ('check("style.css: a row\'s name gives way', 'check("generator.css: a row\'s name gives way'),
        ('check("style.css: the dialogs\' state lines', 'check("generator.css: the dialogs\' state lines'),
    ],
    "genfilter_page_check.js": [
        ('    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");\r\n'
         '    const pzRule =',
         '    const css = ["style.css", "generator.css"].map(f => fs.readFileSync(path.join(WEB, f), "utf8")).join("\\n");\r\n'
         '    const pzRule ='),
    ],
    "header_check.js": [
        ('    check("style.css: no .fra-header rule left (count)", (css.match(/\\.fra-header\\b/g) || []).length, 0, 0);',
         '    const fraCss = fs.readFileSync(path.join(WEB, "fra.css"), "utf8");\r\n'
         '    check("style.css and fra.css: no .fra-header rule left (count)", ((css + fraCss).match(/\\.fra-header\\b/g) || [])\r\n'
         '        .length, 0, 0);'),
    ],
    "input_controls_page_check.js": [
        ('const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");',
         'const css = ["style.css", "index.css"].map(f => fs.readFileSync(path.join(WEB, f), "utf8")).join("\\n");'),
        ('check("the stylesheet never puts them out of the layout (display: none',
         'check("the stylesheets never put them out of the layout (display: none'),
        ('check("the stylesheet reserves their room (a fixed height',
         'check("the stylesheets reserve their room (a fixed height'),
    ],
    "lockin_units_check.js": [
        ('const styleCss = fs.readFileSync(path.join(WEB, "style.css"), "utf8");',
         'const lockinCss = fs.readFileSync(path.join(WEB, "lockin.css"), "utf8");'),
        ("/#li-p-pending, #li-f-pending, #li-c-pending \\{ flex: 1 1 0; min-width: 0;/.test(styleCss)",
         "/#li-p-pending, #li-f-pending, #li-c-pending \\{ flex: 1 1 0; min-width: 0;/.test(lockinCss)"),
        ("/#li-filter-info \\{ grid-column: 1 \\/ -1;/.test(styleCss)",
         "/#li-filter-info \\{ grid-column: 1 \\/ -1;/.test(lockinCss)"),
        ('check("LCK-8: its line\'s room reserved (min-height in style.css; 1 = yes)",',
         'check("LCK-8: its line\'s room reserved (min-height in lockin.css; 1 = yes)",'),
        ("/#li-stats-msg \\{\\s*min-height: 16px;/.test(styleCss)",
         "/#li-stats-msg \\{\\s*min-height: 16px;/.test(lockinCss)"),
    ],
    "page_logic_check.js": [
        ('    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");\r\n'
         '    const rule = sel => (new RegExp(',
         '    const css = fs.readFileSync(path.join(WEB, "index.css"), "utf8");\r\n'
         '    const rule = sel => (new RegExp('),
    ],
}


def main():
    out = {}
    for name, edits in EDITS.items():
        path = CHECKS / name
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        if "\r\n" not in text:
            sys.exit(f"stopped, nothing written: {name} is not CRLF")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"stopped, nothing written: {name}: {old[:70]!r} found {text.count(old)} times")
            text = text.replace(old, new)
        out[path] = text
    for path, text in out.items():
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"edited {path}")


if __name__ == "__main__":
    main()
