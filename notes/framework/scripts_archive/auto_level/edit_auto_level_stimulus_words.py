"""The automatic level's visible words say Stimulus, as every page names what a measurement plays (ui_audit.md,
GEN-23, FRA-17, IMP-27, SWP-21), at the user's word: the FRA and Sweeps pages' Drive level panels become Stimulus
level (their titles, their canvases' names, the Sweeps page's box in Plots), the Impedance page's tip of Input held says
"the stimulus at the resistor's top", and the comments and the checks' names follow. The data's names (drive_dbfs,
the CSV columns, the elements' ids) stay. Exact text replacements, each checked to occur once; a second run changes
nothing. Line ends kept. Runs after edit_auto_level_pages.py and edit_auto_level_scripts.py.

Usage: python edit_auto_level_stimulus_words.py <repository root>
"""
import pathlib
import sys

EDITS = {
    "frontend/web/fra.html": [
        ('<div class="plot-head"><h2>Drive level</h2><button type="button" class="info" id="fra-drive-help-i"',
         '<div class="plot-head"><h2>Stimulus level</h2><button type="button" class="info" id="fra-drive-help-i"'),
        ('<canvas id="fra-drive" aria-label="Drive level against frequency"></canvas>',
         '<canvas id="fra-drive" aria-label="Stimulus level against frequency"></canvas>'),
    ],
    "frontend/web/sweeps.html": [
        ('<div class="plot-head"><h2>Drive level</h2><button type="button" class="info" id="sw-p-drive-help-i"',
         '<div class="plot-head"><h2>Stimulus level</h2><button type="button" class="info" id="sw-p-drive-help-i"'),
        ('<canvas id="sw-c-drive" aria-label="Drive level against the axis chosen"></canvas>',
         '<canvas id="sw-c-drive" aria-label="Stimulus level against the axis chosen"></canvas>'),
        ('<label for="sw-q-drive">Drive level</label>', '<label for="sw-q-drive">Stimulus level</label>'),
    ],
    "frontend/web/impedance.js": [
        ("// sweep's drive set point by point, the current through the device held by default",
         "// sweep's stimulus set point by point, the current through the device held by default"),
        ("current; U2, the voltage across the device; or U1, the drive at the resistor's top.",
         "current; U2, the voltage across the device; or U1, the stimulus at the resistor's top."),
    ],
    "frontend/web/fra.js": [
        ("// The secondary plots fold to their heading (Coherence, SNR, Drive level, Distortion, Room acoustics), each "
         "remembered\n// in this browser, as the main page's plots are (app.js): the minimize button's glyph and title "
         "say what a click\n// does.\n",
         "// The secondary plots fold to their heading (Coherence, SNR, Stimulus level, Distortion, Room acoustics), each\n"
         "// remembered in this browser, as the main page's plots are (app.js): the minimize button's glyph and title say "
         "what a\n// click does.\n"),
    ],
    "frontend/web/sweeps.js": [
        ("// or a stop rule acted, or, on the Drive level plot, where the automatic level kept it outside the band,",
         "// or a stop rule acted, or, on the Stimulus level plot, where the automatic level kept it outside the band,"),
        ("// The Drive level plot, ticked in Plots, only for a sweep made with the automatic level, whose points carry their",
         "// The Stimulus level plot, ticked in Plots, only for a sweep made with the automatic level, whose points carry"),
        ("\n// marks (framework_plan.md, Section 143.7).\nfunction showDrivePanel() {",
         "\n// their marks (framework_plan.md, Section 143.7).\nfunction showDrivePanel() {"),
    ],
    "frontend/checks/fra_page_check.js": [
        ("// The Drive level panel (framework_plan.md, Section 143.7)", "// The Stimulus level panel (framework_plan.md, Section 143.7)"),
        ('check("Drive level: a stepped run without', 'check("Stimulus level: a stepped run without'),
        ('check("Drive level: a run with the automatic', 'check("Stimulus level: a run with the automatic'),
        ('check("Drive level: the result bar', 'check("Stimulus level: the result bar'),
        ('checkText("Drive level: the CSV\'s header', 'checkText("Stimulus level: the CSV\'s header'),
        ('checkText("Drive level: the 1 kHz line', 'checkText("Stimulus level: the 1 kHz line'),
    ],
    "frontend/checks/sweeps_page_check.js": [
        ("// it: the inner sweep named Automatic level, the Drive level plot shown, the marks in the CSV.",
         "// it: the inner sweep named Automatic level, the Stimulus level plot shown, the marks in the CSV."),
        ('yes("  a result made with it: the Drive level plot shown"', 'yes("  a result made with it: the Stimulus level plot shown"'),
        ('yes("  a sweep made without it: the Drive level plot hidden"',
         'yes("  a sweep made without it: the Stimulus level plot hidden"'),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = pathlib.Path(sys.argv[1])
    for rel, edits in EDITS.items():
        p = root / rel
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        n = 0
        for old, new in edits:
            if text.count(old) == 0 and new in text:
                continue
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times: {old[:90]!r}")
            text = text.replace(old, new)
            n += 1
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(rel, n, "edits")


if __name__ == "__main__":
    main()
