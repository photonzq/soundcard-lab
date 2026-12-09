"""Usability review Sections 6, 8 and 9 on the Lock-in page (frontend/web/lockin.js and lockin.html).

lockin.js: the held mark on the lock-in plots and its Plot class, the Hold button named as on the main page, the
reference number named "Tone" (1: the tone generator) or "PLL", and the X-Y plot held with the strip chart.
lockin.html: units on the controller's gains, limits and slew; the tone fields named as on the other pages; tooltips;
the X-Y plot's heading; data-persist on the view-only plot settings; the Hold button's first label.

Every replacement must match exactly once. Run once: python usability_5_to_9_lockin.py <path to frontend/web>
"""
import sys
from pathlib import Path

JS = [
    # the held mark, as plot.js draws it
    ("    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture\n",
     "    // A plot the user has held: \"held\" at the top right of the plot area in the caution colour (usability review\n"
     "    // 6.8; the same as plot.js).\n"
     "    held(text = \"held\") {\n"
     "        const c = this.ctx;\n"
     "        c.font = FONT;\n"
     "        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;\n"
     "        const x = this.m.l + this.pw - w - 4;\n"
     "        c.fillStyle = cssVar(\"--plot\");\n"
     "        c.fillRect(x, this.m.t + 2, w, 18);\n"
     "        c.fillStyle = cssVar(\"--warning\");\n"
     "        c.textAlign = \"left\"; c.textBaseline = \"top\";\n"
     "        c.fillText(text, x + 6, this.m.t + 5);\n"
     "    }\n"
     "\n"
     "    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture\n"),
    ("    $(\"li-refn-label\").textContent = ref === \"pll\" ? \"PLL number\" : \"Tone number\";\n",
     "    $(\"li-refn-label\").textContent = ref === \"pll\" ? \"PLL number\" : \"Tone (1: the tone generator)\";\n"),
    ("    $(\"li-hold\").textContent = holding ? \"Run\" : \"Hold\";\n",
     "    $(\"li-hold\").textContent = holding ? \"Resume plots\" : \"Hold plots\";\n"),
]

HTML = [
    ('<label for="li-c-kp">Proportional gain</label>',
     '<label for="li-c-kp" id="li-c-kp-label">Proportional gain (FS peak per FS rms)</label>'),
    ('<label for="li-c-ki">Integral gain (per s)</label>',
     '<label for="li-c-ki" id="li-c-ki-label">Integral gain (FS peak per FS rms per s)</label>'),
    ('<label for="li-c-min" id="li-c-min-label">Actuator minimum</label>',
     '<label for="li-c-min" id="li-c-min-label">Actuator minimum (FS peak)</label>'),
    ('<label for="li-c-max" id="li-c-max-label">Actuator maximum</label>',
     '<label for="li-c-max" id="li-c-max-label">Actuator maximum (FS peak)</label>'),
    ('<label for="li-c-slew">Slew limit (per s, 0: none)</label>',
     '<label for="li-c-slew" id="li-c-slew-label" title="The largest change of the tone\'s amplitude, phase or '
     'frequency per second; 0 sets no limit">Slew limit (FS peak per s, 0: none)</label>'),
    ('<label for="li-refn" id="li-refn-label">Tone number</label>',
     '<label for="li-refn" id="li-refn-label" title="Tone 1 is the tone generator of the main and generator pages; '
     'tones 2 to 4 are left for other programs that drive the engine">Tone (1: the tone generator)</label>'),
    ('<label for="li-f-tone">Tone number</label>',
     '<label for="li-f-tone" title="Tone 1 is the tone generator of the main and generator pages; tones 2 to 4 are '
     'left for other programs that drive the engine">Tone (1: the tone generator)</label>'),
    ('<label for="li-c-tone">Tone number</label>',
     '<label for="li-c-tone" title="The tone the controller sets: tone 1 is the tone generator of the main and '
     'generator pages">Tone (1: the tone generator)</label>'),
    ('<label for="li-c-sp" id="li-c-sp-label">Setpoint (FS rms)</label>',
     '<label for="li-c-sp" id="li-c-sp-label" title="The value of the held quantity the controller keeps">'
     'Setpoint (FS rms)</label>'),
    ('<div class="plot-head"><h2>X against Y</h2></div>',
     '<div class="plot-head"><h2>X-Y plot</h2><span class="small">Y up, X across</span></div>'),
    ('<label for="li-harm">Harmonic</label>',
     '<label for="li-harm" title="Demodulates at this multiple of the reference frequency, for example 2 for the '
     'second harmonic of a tone">Harmonic</label>'),
    ('<label for="li-f-harm">Harmonic</label>',
     '<label for="li-f-harm" title="Demodulates at this multiple of the reference frequency">Harmonic</label>'),
    ('<label for="li-plock">Lock limit (rad rms)</label>',
     '<label for="li-plock" title="The PLL counts as locked while the rms of its phase error stays below this">'
     'Lock limit (rad rms)</label>'),
    ('<div class="buttons"><button id="li-set">Set</button><button id="li-off">Off</button>\n'
     '                <button id="li-auto">Auto phase</button><button id="li-reset">Restart</button>',
     '<div class="buttons"><button id="li-set" title="Sends these settings to the selected demodulator and switches '
     'it on">Set</button><button id="li-off" title="Switches the selected demodulator off">Off</button>\n'
     '                <button id="li-auto" title="Sets the phase offset to the mean phase over the statistics '
     'window, so that θ reads about 0 and Y about 0">Auto phase</button><button id="li-reset" title="Starts the '
     'selected demodulator\'s filters again from zero; its settings stay">Restart</button>'),
    ('<div class="buttons"><button id="li-f-set">Set</button><button id="li-f-off">Off</button>',
     '<div class="buttons"><button id="li-f-set" title="Sends these settings to the selected fast demodulator and '
     'switches it on">Set</button><button id="li-f-off" title="Switches the selected fast demodulator off">Off'
     '</button>'),
    ('<div class="buttons"><button id="li-c-set">Set</button><button id="li-c-off">Off</button>',
     '<div class="buttons"><button id="li-c-set" title="Sends these settings to the controller and starts it">Set'
     '</button><button id="li-c-off" title="Stops the controller; the tone keeps its present value">Off</button>'),
    ('<select id="li-quantity">', '<select id="li-quantity" data-persist>'),
    ('<input id="li-persist" type="number" min="0" step="any" value="10">',
     '<input id="li-persist" type="number" min="0" step="any" value="10" data-persist>'),
    ('<select id="li-fade">', '<select id="li-fade" data-persist>'),
    ('<span class="buttons"><button id="li-hold">Hold</button></span>',
     '<span class="buttons"><button id="li-hold" title="Freezes the strip chart, the X-Y plot, the phasors and the '
     'statistics below the chart; the history goes on filling">Hold plots</button></span>'),
]


def apply(path, pairs):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


if __name__ == "__main__":
    web = Path(sys.argv[1])
    apply(web / "lockin.js", JS)
    apply(web / "lockin.html", HTML)
