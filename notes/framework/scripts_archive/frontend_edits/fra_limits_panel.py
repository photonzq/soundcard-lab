"""The FRA page's limit lines move from the tools bar above the plots into a Limits panel of the side column, after the
Measurements panel (the user's request): Load… (the old Limits… button), Clear, the information icon in the heading, and
the verdict line under the buttons, its whole text, hidden while there is nothing to say; the emptied tools bar and its
style rules go. fra.html, fra.js (showLimits) and style.css follow. Each anchor must occur exactly once; the files keep
their line ends.
Usage: python fra_limits_panel.py <repository root>
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
BAR = re.compile(r'        <div class="fra-result-bar fra-tools-bar">\n            <span class="fra-tools">(?P<inner>.*?)</span>\n'
                 r'        </div>\n', re.S)
HELP = re.compile(r'<button type="button" class="info" id="fra-limits-help-i" data-info="fra-limits-help" '
                  r'aria-label="Information">&#xE946;</button><span id="fra-limits-help" class="info-pop" popover="manual">'
                  r'(?P<text>.*?)</span>', re.S)
GATE = '        <section id="fra-gate-panel" class="panel" hidden>\n'


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def html(t):
    assert 'id="fra-limits-panel"' not in t, "done already"
    bars = BAR.findall(t)
    assert len(bars) == 1, "the tools bar"
    m = BAR.search(t)
    inner = m.group("inner")
    assert 'id="fra-limits-load"' in inner and 'id="fra-store"' not in inner, "the bar holds the limits alone"
    h = HELP.search(inner)
    assert h, "the limits' information"
    panel = (
        '        <section id="fra-limits-panel" class="panel">\n'
        '            <h2>Limits<button type="button" class="info" id="fra-limits-help-i" data-info="fra-limits-help" '
        'aria-label="Information">&#xE946;</button><span id="fra-limits-help" class="info-pop" popover="manual">'
        + h.group("text") + '</span></h2>\n'
        '            <div class="buttons">\n'
        '                <button type="button" id="fra-limits-load" title="Reads upper and lower limits of the magnitude '
        'from a CSV file">Load&#x2026;</button><input id="fra-limits-file" type="file" accept=".csv,.txt" hidden>'
        '<button type="button" id="fra-limits-clear" title="Forgets the limits" disabled>Clear</button>\n'
        '            </div>\n'
        '            <p id="fra-limits-info" class="small" hidden></p>\n'
        '        </section>\n')
    t = t[:m.start()] + t[m.end():]
    assert t.count(GATE) == 1, "the gate panel"
    return t.replace(GATE, panel + GATE)


JS = [
    ('    let text = "", cls = "small value";\n', '    let text = "", cls = "small";\n'),
    ('    put(info, "textContent", text);\n    put(info, "title", text);\n    put(info, "className", cls);\n}\n',
     '    put(info, "textContent", text);\n    put(info, "title", text);\n    put(info, "className", cls);\n'
     '    put(info, "hidden", !text);  // its whole text under the buttons, no room while there is nothing to say\n}\n'),
]
STYLE = [
    (".fra-tools { display: flex; align-items: baseline; gap: 6px; min-width: 0; }\n"
     ".fra-tools .value { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }\n", ""),
]


def replace_all(reps):
    def fn(t):
        for old, new in reps:
            assert t.count(old) == 1, old[:60]
            t = t.replace(old, new)
        return t
    return fn


edit(ROOT / "frontend/web/fra.html", html)
edit(ROOT / "frontend/web/fra.js", replace_all(JS))
edit(ROOT / "frontend/web/style.css", replace_all(STYLE))
print("done: the Limits panel in the side column, the tools bar gone")
