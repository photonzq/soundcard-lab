"""Puts the generator filter's line into the Generator page's tone and source dialogs and the FRA page's setup, and
loads genfilter.js before each page's own script (interfaces.md, Section 24.5). Keeps each file's line endings.
Usage: python edit_pages.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:60])
        t = t.replace(old, new)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/generator.html", [
    ('    </details>\n    <p id="d-units-warn" class="small status-warning" hidden></p>\n',
     '    </details>\n    <p class="small">Filter: <span id="d-filter" class="value">none</span> '
     '<button type="button" id="d-filter-edit">Edit…</button></p>\n'
     '    <p id="d-units-warn" class="small status-warning" hidden></p>\n'),
    ('    </div>\n    <p id="t-units-warn" class="small status-warning" hidden></p>\n',
     '    </div>\n    <p class="small">Filter: <span id="t-filter" class="value">none</span> '
     '<button type="button" id="t-filter-edit">Edit…</button></p>\n'
     '    <p id="t-units-warn" class="small status-warning" hidden></p>\n'),
    ('<script src="/static/units.js"></script>\n<script src="/static/generator.js"></script>\n',
     '<script src="/static/units.js"></script>\n<script src="/static/genfilter.js"></script>\n'
     '<script src="/static/generator.js"></script>\n'),
])

edit("frontend/web/fra.html", [
    ('                <p id="fra-filtered-note" class="small accent-text" hidden>',
     '                <p class="small">Excitation filter: <span id="fra-gf-sum" class="value">none</span> '
     '<button type="button" id="fra-gf-edit">Edit…</button><button type="button" class="info" id="fra-gf-about-i" '
     'data-info="fra-gf-about" aria-label="Information">&#xE946;</button><span id="fra-gf-about" class="info-pop" '
     'popover="manual">The filter on the excitation\'s generator slot: the stepped sine and the impulse methods\' '
     'sweeps and noises play through it, and the result contains it, since nothing divides it out; with a cable from '
     'the output to the input the result is the filter. The level sweep plays on tone 1 and takes that tone\'s filter, '
     'set on the Generator page. The filter cannot change while a measurement runs.</span></p>\n'
     '                <p id="fra-filtered-note" class="small accent-text" hidden>'),
    ('<script src="/static/fra_math.js"></script>\n<script src="/static/fra.js"></script>\n',
     '<script src="/static/fra_math.js"></script>\n<script src="/static/genfilter.js"></script>\n'
     '<script src="/static/fra.js"></script>\n'),
])
