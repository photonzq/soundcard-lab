"""The FRA page's measurement history in fra.html (interfaces.md, Section 30.6): Store, Clear, the Compare list with
Overlay and their information leave the tools bar (Limits stays there); a Measurements panel in the side column, after
the run's settings and before the impulse gate, holds the list, the buttons Delete, Ref, Save and Save norm., the list
"Relative to Ref" (Off, Difference, Ratio) and a note line; fra_history.js is loaded before fra.js.
Each anchor must occur exactly once and the panel must not be there yet; the file keeps its line ends.
Usage: python fra_history_html.py <repository root>
"""
import re
import sys
from pathlib import Path

PAGE = Path(sys.argv[1]) / "frontend/web/fra.html"

PANEL = """        <section id="fra-history-panel" class="panel fra-history">
            <h2>Measurements<button type="button" class="info" id="fra-history-help-i" data-info="fra-history-help" aria-label="Information">&#xE946;</button><span id="fra-history-help" class="info-pop info-math" popover="manual">Every measurement is kept here, in this browser, newest first, until it is deleted. A click shows a measurement on the magnitude, phase and group-delay plots, in the colour of its square, or hides it; the coherence, SNR, distortion, loop and limit results, the result line and Save CSV belong to the measurement picked last, outlined. The buttons act on that one: Delete removes it for good; Ref marks it as the reference, or unmarks it; Save writes its result as CSV; Save norm. writes it relative to the reference: the gain as <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow><mn>20</mn><msub><mi>log</mi><mn>10</mn></msub><mo stretchy="false">|</mo><mi>H</mi><mo>/</mo><msub><mi>H</mi><mi>ref</mi></msub><mo stretchy="false">|</mo></mrow></math> in dB and as the ratio, the phase difference in degrees within ±180°. Relative to Ref draws every measurement shown against the reference: Difference in dB and degrees, Ratio as <math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow><mo stretchy="false">|</mo><mi>H</mi><mo stretchy="false">|</mo><mo>/</mo><mo stretchy="false">|</mo><msub><mi>H</mi><mi>ref</mi></msub><mo stretchy="false">|</mo></mrow></math> and degrees, the reference read at each measurement's frequencies by linear interpolation of its dB and degrees against the logarithm of the frequency, and left out beyond its first and last frequency. With a reference input the relative curves use H1. 1k Norm marks a measurement normalized at 1 kHz.</span></h2>
            <div id="fra-history-list" class="fra-history-list" role="group" aria-label="Measurements"></div>
            <div class="buttons fra-history-buttons">
                <button id="fra-hist-del" type="button" disabled title="Deletes the measurement picked last, for good">Delete</button>
                <button id="fra-hist-ref" type="button" disabled title="Marks the measurement picked last as the reference, or unmarks it">Ref</button>
                <button id="fra-hist-save" type="button" disabled title="Saves the measurement picked last as CSV">Save</button>
                <button id="fra-hist-save-rel" type="button" disabled title="Saves the measurement picked last relative to the reference, as CSV">Save norm.</button>
            </div>
            <div class="form fra-history-form">
                <label for="fra-compare">Relative to Ref</label>
                <select id="fra-compare" data-persist disabled>
                    <option value="off" selected>Off</option>
                    <option value="difference">Difference</option>
                    <option value="ratio">Ratio</option>
                </select>
            </div>
            <p id="fra-history-note" class="small msg-line"></p>
        </section>
"""

GATE = '        <section id="fra-gate-panel" class="panel" hidden>\n'
STORE = re.compile(r'            <span class="fra-tools"><button type="button" id="fra-store" .*?<span id="fra-stored-info" '
                   r'class="small value">Nothing stored</span></span>\n', re.S)
SCRIPT = '<script src="/static/fra.js"></script>\n'


def main():
    raw = PAGE.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    assert 'id="fra-history-panel"' not in t, "the panel is there already"
    assert t.count(GATE) == 1 and t.count(SCRIPT) == 1, "anchors"
    found = STORE.findall(t)
    assert len(found) == 1, "the Store span"
    t = STORE.sub("", t)
    t = t.replace(GATE, PANEL + GATE)
    t = t.replace(SCRIPT, '<script src="/static/fra_history.js"></script>\n' + SCRIPT)
    PAGE.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("done: fra.html's Measurements panel, Store and Compare out of the tools bar, fra_history.js loaded")


if __name__ == "__main__":
    main()
