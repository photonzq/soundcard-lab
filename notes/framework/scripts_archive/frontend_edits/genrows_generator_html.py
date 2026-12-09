r"""frontend/web/generator.html: the rows and filter boxes (interfaces.md, Section 25.5). The tone and source dialogs
lose their filter lines; the source dialog's Kind list offers Sine, and the tone dialog gets a Kind list (Sine and the
source kinds) with its explanation behind an information icon; the Add button and the icon giving the reason it is
disabled sit after the diagram, which generator.js moves them into. Keeps line endings.
Usage: python genrows_generator_html.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/web/generator.html"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
KINDS = """            <option value="wave">Square, triangle or sawtooth</option>
            <option value="white">White noise</option>
            <option value="pink">Pink noise</option>
            <option value="sweep">Sine sweep</option>
            <option value="periodic">Periodic noise</option>
            <option value="multitone">Multitone</option>
            <option value="mls">Maximum-length sequence</option>
            <option value="dc">DC</option>
"""
pairs = [
('        <div id="diagram" class="diagram"></div>\n',
 '        <div id="diagram" class="diagram"></div>\n'
 '        <div id="row-add-box" class="row-add"><button type="button" id="row-add">Add</button><button type="button" '
 'class="info" id="row-add-full-i" data-info="row-add-full" aria-label="Information" hidden>&#xE946;</button><span '
 'id="row-add-full" class="info-pop" popover="manual">Every tone slot (Tone 2 to 4) and every source slot (Source 1 '
 'to 8) has a row. Remove a row with its × button to add another.</span></div>\n'),
('            <option value="wave" selected>Square, triangle or sawtooth</option>\n',
 '            <option value="sine">Sine</option>\n'
 '            <option value="wave" selected>Square, triangle or sawtooth</option>\n'),
('zero mean, peak to peak <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow><mn>2</mn><mi>a</mi>'
 '</mrow></math>.</span></label>',
 'zero mean, peak to peak <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow><mn>2</mn><mi>a</mi>'
 '</mrow></math>. Sine moves the row to a free tone slot (Tone 2 to 4), which the lock-in can take as its reference, '
 'with its frequency, level, phase, outputs and filter.</span></label>'),
('    <p>Filter: <span id="d-filter" class="value">none</span> <button type="button" id="d-filter-edit">Edit…</button>'
 '</p>\n', ''),
('    <p>Filter: <span id="t-filter" class="value">none</span> <button type="button" id="t-filter-edit">Edit…</button>'
 '</p>\n', ''),
('        <label for="t-freq">Frequency (Hz)',
 '        <label for="t-kind" id="t-kind-lab">Kind<button type="button" class="info" id="t-kind-help-i" '
 'data-info="t-kind-help" aria-label="Information">&#xE946;</button><span id="t-kind-help" class="info-pop" '
 'popover="manual">A kind other than Sine moves the row to a free source slot (Source 1 to 8) with its frequency, '
 'level, phase, outputs and filter. The lock-in takes tones only as its reference.</span></label>\n'
 '        <select id="t-kind">\n            <option value="sine" selected>Sine</option>\n' + KINDS +
 '        </select>\n'
 '        <label for="t-freq">Frequency (Hz)'),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
