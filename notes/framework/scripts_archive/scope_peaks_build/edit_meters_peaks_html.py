"""The Meters page's gear for how the peaks are read (framework_plan.md, Sections 155.8 and 155.11): the toolbar's
group "Peaks" with its gear, the popup "Peaks from" with its three choices and its information bubble, a sentence in
the readings' bubble, and the popup's layout. The bubble's equations are written in LaTeX here and converted to MathML
(latex2mathml) when the script runs, as for the page's other bubbles. Run once on the page before the change; it stops
at the first anchor that is not found exactly once.

    python edit_meters_peaks_html.py <repository root>
"""
import re
import sys
from pathlib import Path

from latex2mathml.converter import convert

PAGE = Path(sys.argv[1]) / "frontend" / "web" / "meters.html"


def math(text):
    """Prose with $...$ (inline) LaTeX, to HTML with MathML."""
    return re.sub(r"\$(.+?)\$", lambda m: convert(m.group(1).strip()), text, flags=re.S)


def icon(pid):
    return f'<button type="button" class="info" id="{pid}-i" data-info="{pid}" aria-label="Information">&#xE946;</button>'


def bubble(pid, parts):
    """A bubble of (kind, text) parts: "text" a paragraph, "head" a heading, "item" an item."""
    body = "".join(f'<span class="info-{kind}">{math(text)}</span>' for kind, text in parts)
    return f'<span id="{pid}" class="info-pop info-math" popover="manual">{body}</span>'


PEAKS_HELP = [
    ("text", "How each update interval's Peak, Maximum, Minimum, Peak to peak and Crest factor and the Peak hold are "
             "read, on every channel. Every other reading, the main page's input levels, the clip marks, the "
             "measurements and the other pages keep the samples."),
    ("head", "Samples"),
    ("item", "• The largest and smallest samples. A peak that falls between samples reads low: a single peak by up to "
             "0.44 dB for a tone below $0.10\\,f_s$, 3.01 dB below $0.25\\,f_s$ and 16.1 dB below $0.45\\,f_s$, "
             "$f_s$ being the sample rate."),
    ("head", "A parabola through the samples"),
    ("item", "• At each sample beyond both its neighbours, the vertex of the parabola through the three. A single peak "
             "reads at most 0.031 dB low below $0.10\\,f_s$, 1.07 dB below $0.25\\,f_s$ and 12.7 dB below "
             "$0.45\\,f_s$, and never high. It costs next to nothing and comes one frame late."),
    ("head", "Four points a frame and a parabola"),
    ("item", "• Two half-band steps, Kaiser-windowed sincs of 32 and 8 taps, give four points a frame, and the vertex "
             "of the parabola through each point beyond both its neighbours is read. A single peak reads within "
             "−0.085 and +0.033 dB of the true peak up to $0.45\\,f_s$, the +0.033 dB being the filters' ripple."),
    ("item", "• It costs 24 multiplies a frame per channel, and the peaks come 18 frames late, 0.375 ms at 48 kHz. "
             "After a break in the data the steps start afresh, and their first frames are read as samples."),
    ("head", "True peak and OVER"),
    ("item", "• With a parabola or four points a frame these readings are named True peak, True maximum, True "
             "minimum, True peak to peak, True crest factor and True peak hold, in the panels, the trend and its CSV, "
             "and each result records the method."),
    ("item", "• A Peak panel shows OVER for an interval whose true peak exceeds full scale while no sample reaches it: "
             "an overload between the samples, which a DAC's interpolation filter or a sample-rate converter may "
             "clip."),
    ("item", "• A new choice starts the holds again."),
]

# The toolbar's group after Update every: the label and the gear, the Settings glyph as on the other pages' gears.
TOOLBAR_ANCHOR = '<option value="1">1 s</option>\n            </select></span>\n'
TOOLBAR = (TOOLBAR_ANCHOR +
           '        <span class="meter-group"><label for="mt-peaks-gear">Peaks</label><button type="button" '
           'id="mt-peaks-gear" class="refine-gear" title="Peaks from" aria-label="Peaks from">&#xE713;</button></span>\n')

# The popup, not modal (meters.js opens it with show(); Close and Escape shut it); header.js makes its heading the title
# bar and moves Close into it. The title takes the focus on opening, not the information icon after it.
DIALOG_ANCHOR = "</main>\n<script src=\"/static/display.js\"></script>\n"
DIALOG = ("</main>\n"
          '<dialog id="mt-peaks-dialog" class="floating peaks-dialog" aria-labelledby="mt-peaks-title">\n'
          '    <h2><span id="mt-peaks-title" tabindex="-1" autofocus>Peaks from</span>' + icon("mt-peaks-help") +
          bubble("mt-peaks-help", PEAKS_HELP) + "</h2>\n"
          '    <div class="peaks-choices" role="radiogroup" aria-labelledby="mt-peaks-title">\n'
          '        <label><input type="radio" name="mt-peaks" value="samples"> Samples</label>\n'
          '        <label><input type="radio" name="mt-peaks" value="parabola"> A parabola through the samples</label>\n'
          '        <label><input type="radio" name="mt-peaks" value="oversample" checked> Four points a frame and a '
          "parabola</label>\n"
          "    </div>\n"
          '    <div class="buttons dialog-buttons"><button id="mt-peaks-close" type="button">Close</button></div>\n'
          "</dialog>\n"
          '<script src="/static/display.js"></script>\n')

# The readings' bubble: after Peak hold, where the gear changes them.
HOLD_ANCHOR = ('<span class="info-item">• Peak hold is the largest <math xmlns="http://www.w3.org/1998/Math/MathML" '
               'display="inline"><mrow><mo stretchy="false">&#x0007C;</mo><mi>x</mi><mo stretchy="false">&#x0007C;'
               '</mo></mrow></math> since Reset Leq and holds.</span>')
HOLD = (HOLD_ANCHOR +
        '<span class="info-item">• Peaks from, the gear beside Peaks, can read these six between the samples, by a '
        "parabola or by four points a frame; they are then named True peak, True maximum and so on, and the gear's "
        "information icon gives each method's accuracy.</span>")

# The popup's choices one under the other (layout only).
STYLE_ANCHOR = ".meter-group { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }\n"
STYLE = (STYLE_ANCHOR +
         "/* The popup of Peaks from (plan Section 155.11): its three choices one under the other. */\n"
         ".peaks-choices { display: flex; flex-direction: column; gap: 6px; }\n")

text = PAGE.read_text(encoding="utf-8")
for anchor, new in [(TOOLBAR_ANCHOR, TOOLBAR), (DIALOG_ANCHOR, DIALOG), (HOLD_ANCHOR, HOLD), (STYLE_ANCHOR, STYLE)]:
    n = text.count(anchor)
    if n != 1:
        sys.exit(f"anchor found {n} times: {anchor[:60]!r}")
    text = text.replace(anchor, new)
PAGE.write_text(text, encoding="utf-8", newline="\n")
print("meters.html: the Peaks group, the Peaks from popup, the readings' sentence and the popup's layout")
