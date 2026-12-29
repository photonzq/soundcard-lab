"""The free run's Delay field renamed from fra-delay to fra-x-delay (framework_plan.md, Section 176.11): fra-delay is
the group delay plot's canvas, and fra-delay-help its information bubble. A one-off fix after edit_fra_page_external.py
and edit_fra_js_external.py, which info_icons_check.js caught as repeated ids. Run from the repository's root; each
replacement must match exactly once (the label's whole opening, so that the plot's own bubble is left alone)."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        assert n == 1, (path, n, old)
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


edit("frontend/web/fra.html", [
    ('<label for="fra-delay" data-fra-free hidden>Delay (ms)<button type="button" class="info" id="fra-delay-help-i" '
     'data-info="fra-delay-help" aria-label="Information">&#xE946;</button><span id="fra-delay-help" class="info-pop" '
     'popover="manual">How long the response lags',
     '<label for="fra-x-delay" data-fra-free hidden>Delay (ms)<button type="button" class="info" '
     'id="fra-x-delay-help-i" data-info="fra-x-delay-help" aria-label="Information">&#xE946;</button><span '
     'id="fra-x-delay-help" class="info-pop" popover="manual">How long the response lags'),
    ('<input id="fra-delay" type="number" min="0" step="any" value="0" data-fra-free',
     '<input id="fra-x-delay" type="number" min="0" step="any" value="0" data-fra-free'),
])
edit("frontend/web/fra.js", [
    ('if (freeMode() && !(get("delay") >= 0)) return {key: "delay",',
     'if (freeMode() && !(get("x-delay") >= 0)) return {key: "x-delay",'),
    ('delay_s: get("delay") / 1000,', 'delay_s: get("x-delay") / 1000,'),
    ('delay_ms: "delay",', 'delay_ms: "x-delay",'),
])
