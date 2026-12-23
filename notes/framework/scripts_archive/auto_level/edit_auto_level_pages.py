"""The automatic level's markup and styles on the FRA, Impedance and Sweeps pages (framework_plan.md, Section 143.7):
each page's level field in a row with a gear (auto_level_ui.js, loaded before the page's script), the FRA page's Drive
level panel after its SNR panel, its flex share beside the SNR's, and the Impedance page's layout of the row. Exact
text replacements, each checked to occur once; a second run changes nothing. Line ends kept.

Usage: python edit_auto_level_pages.py <repository root>
"""
import pathlib
import sys

GEAR = ('<button type="button" id="{p}-auto-gear" class="refine-gear"{attrs} title="Automatic level" '
        'aria-label="Automatic level">&#xE713;</button>')

FRA_DRIVE_PANEL = (
    '        <div id="fra-drive-panel" class="panel plot fra-drive-panel" hidden>\n'
    '            <div class="plot-head"><h2>Drive level</h2><button type="button" class="info" id="fra-drive-help-i" '
    'data-info="fra-drive-help" aria-label="Information">&#xE946;</button><div id="fra-drive-help" class="info-pop" '
    'popover="manual"><span class="info-text">The stimulus peak each point was measured at, which the automatic level '
    'set (the gear beside the level field). A point kept outside the band is drawn hollow: at a ceiling, turned back, '
    'or at the count of measurements. A point left out, its input still at full scale at its last measurement, is drawn '
    'in the error colour at the drive of that measurement.</span></div><span id="fra-drive-cursor" '
    'class="cursor-readout small value"></span><span class="caption" data-panel="drive"><button type="button" '
    'id="fra-drive-min" data-act="min" title="Minimize" aria-label="Minimize">&#xE921;</button></span></div>\n'
    '            <canvas id="fra-drive" aria-label="Drive level against frequency"></canvas>\n'
    '        </div>\n')

SW_DRIVE_PANEL = (
    '        <div id="sw-p-drive" class="panel plot" data-quantity="drive" hidden>\n'
    '            <div class="plot-head"><h2>Drive level</h2><button type="button" class="info" id="sw-p-drive-help-i" '
    'data-info="sw-p-drive-help" aria-label="Information">&#xE946;</button><span id="sw-p-drive-help" '
    'class="info-pop" popover="manual">The stimulus peak each point was measured at, which the automatic level set '
    '(the gear beside Start level), shown for a sweep made with it. A ring marks a point kept outside the band: at a '
    'ceiling, turned back, or at the count of measurements; a point left out, its input still at full scale at its '
    'last measurement, is ringed as clipping.</span><span id="sw-p-drive-cursor" class="cursor-readout small"></span>'
    '</div>\n'
    '            <canvas id="sw-c-drive" aria-label="Drive level against the axis chosen"></canvas>\n'
    '        </div>\n')

EDITS = {
    "frontend/web/fra.html": [
        ('<input id="fra-level" data-negative-level type="number" max="0" step="0.5" value="-24" data-fra-generated '
         'required>',
         '<span class="auto-level-row" data-fra-generated><input id="fra-level" data-negative-level type="number" '
         'max="0" step="0.5" value="-24" data-fra-generated required>' + GEAR.format(p="fra", attrs=" data-fra-step") +
         '</span>'),
        ('<script src="/static/refine_ui.js"></script>',
         '<script src="/static/refine_ui.js"></script>\n<script src="/static/auto_level_ui.js"></script>'),
        ('        <div id="fra-distortion-panel" class="panel plot" hidden>',
         FRA_DRIVE_PANEL + '        <div id="fra-distortion-panel" class="panel plot" hidden>'),
    ],
    "frontend/web/style.css": [
        ("dialog.refine-dialog .form { grid-template-columns: auto 90px; }\n",
         "dialog.refine-dialog .form { grid-template-columns: auto 90px; }\n\n"
         "/* The automatic level's gear beside a level field (auto_level_ui.js; framework_plan.md, Section 143.7): the "
         "field, or\n"
         "   the greyed Auto standing in its place, and the gear side by side in the field column, the gear the "
         "refinement's.\n"
         "   Layout only: the controls keep their default look. */\n"
         ".auto-level-row { display: flex; align-items: center; gap: 6px; min-width: 0; }\n"
         ".auto-level-row > input { flex: 1 1 0; min-width: 0; }\n"
         ".auto-level-row > .auto-level-hide { display: none; }\n"
         "dialog.auto-level-dialog .form { grid-template-columns: auto 100px; }\n"),
    ],
    "frontend/web/fra.css": [
        (".fra-coherence-panel, .fra-snr-panel { flex: 0.65; }",
         ".fra-coherence-panel, .fra-snr-panel, .fra-drive-panel { flex: 0.65; }"),
    ],
    "frontend/web/impedance.html": [
        ('<input id="imp-level" data-negative-level type="number" max="0" step="0.5" value="-20">',
         '<span class="auto-level-row"><input id="imp-level" data-negative-level type="number" max="0" step="0.5" '
         'value="-20">' + GEAR.format(p="imp", attrs="") + '</span>'),
        ('<script src="/static/impedance.js"></script>',
         '<script src="/static/auto_level_ui.js"></script>\n<script src="/static/impedance.js"></script>'),
    ],
    "frontend/web/sweeps.html": [
        ('<input id="sw-lstart" data-negative-level type="number" max="0" step="any" value="-60" required '
         'data-persist>',
         '<span class="auto-level-row"><input id="sw-lstart" data-negative-level type="number" max="0" step="any" '
         'value="-60" required data-persist>' + GEAR.format(p="sw", attrs="") + '</span>'),
        ('<input id="sw-lstop" data-negative-level type="number" max="0" step="any" value="0" required data-persist>',
         '<span class="auto-level-row"><input id="sw-lstop" data-negative-level type="number" max="0" step="any" '
         'value="0" required data-persist></span>'),
        ('<script src="/static/refine_ui.js"></script>',
         '<script src="/static/refine_ui.js"></script>\n<script src="/static/auto_level_ui.js"></script>'),
        ('            <canvas id="sw-c-imd" aria-label="Intermodulation against the axis chosen"></canvas>\n'
         '        </div>\n',
         '            <canvas id="sw-c-imd" aria-label="Intermodulation against the axis chosen"></canvas>\n'
         '        </div>\n' + SW_DRIVE_PANEL),
        ('<label for="sw-q-imd">Intermodulation</label><input id="sw-q-imd" type="checkbox" data-q="imd" '
         'data-persist>',
         '<label for="sw-q-imd">Intermodulation</label><input id="sw-q-imd" type="checkbox" data-q="imd" '
         'data-persist>\n        <label for="sw-q-drive">Drive level</label><input id="sw-q-drive" type="checkbox" '
         'data-q="drive" checked data-persist>'),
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
            if new in text and old not in text.replace(new, ""):
                continue
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times: {old[:80]}")
            text = text.replace(old, new)
            n += 1
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(rel, n, "edits")


if __name__ == "__main__":
    main()
