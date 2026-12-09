"""Usability review Sections 6, 8 and 9 on the main page, the generator page and the FRA page, and the gateway's check
of the cross-spectrum's pair.

app.js: the measurements' harmonic rows up to the Harmonics setting; "Input packets" and the measured rate in
fixed-width boxes; a plot closed with its Close button remembered across reloads (the box's change event); the two
channels of the cross-spectrum kept different.
index.html: data-persist on the view-only display settings; ASCII minus signs in option labels; the tone's name and the
generator trigger's tones 1 to 4; button names that say what they act on; tooltips.
generator.html: the same for the preview's view settings, the tone dialog and its bin lock.
fra.js / fra.html: H1 and H2 named as estimators, the distortion plot's harmonics named and coloured as its traces;
Save CSV and Save WAV as on the other pages; "about" for the gate's resolution; one disconnection text; tooltips on
Full record and Fit gate.
gateway.py: a pair of one channel twice is not taken.

Every replacement must match exactly once. Run once: python usability_5_to_9_pages.py <path to frontend>
"""
import sys
from pathlib import Path

TONE_TITLE = ("The engine's tones: tone 1 is the tone generator of these pages; tones 2 to 4 are left for other "
              "programs that drive the engine")
LOCK_TITLE = ("Plays the centre of the main page's spectrum bin nearest to the frequency asked for, so that a "
              "rectangular window shows the tone without leakage. The bin follows the FFT length of the Spectrum panel "
              "on the main page, not the generator preview's.")

APP = [
    ('    const h = k => x => { const e = x.harmonics.find(y => y.n === k); return e ? cell(e.dbc, 1) : "-"; };\n',
     '    const h = k => x => { const e = x.harmonics.find(y => y.n === k); return e ? cell(e.dbc, 1) : "-"; };\n'
     '    // a row per harmonic the measurement reports, 2 up to the Harmonics setting (usability review 9), not 2 to 5\n'
     '    const nh = Math.max(1, ...sp.filter(x => x).map(x => Math.max(1, ...x.harmonics.map(y => y.n))));\n'
     '    let harmonicRows = "";\n'
     '    for (let k = 2; k <= nh; k++) harmonicRows += row(`Harmonic ${k} (dBc)`, sp, h(k));\n'),
    ('        row("H2 (dBc)", sp, h(2)) + row("H3 (dBc)", sp, h(3)) + row("H4 (dBc)", sp, h(4)) + '
     'row("H5 (dBc)", sp, h(5)) +\n',
     '        harmonicRows +\n'),
    ('        e += `<div>Input packets: ${m.input.counters.packets}</div>`;\n',
     '        e += `<div>Input packets: ${fnum(m.input.counters.packets, 10, 0, false)}</div>`;\n'),
    ('measured ${s.measured_rate_hz.toFixed(2)} Hz, ',
     'measured ${fnum(s.measured_rate_hz, 6, 2, false)} Hz, '),
    # Close: through the box's change event, so that the shared header remembers it (usability review 8)
    ('    else if (act === "close") setOpen(v, false);\n',
     '    else if (act === "close") {\n'
     '        const box = $("show-" + v);\n'
     '        box.checked = false;\n'
     '        if (typeof Event === "function" && box.dispatchEvent) box.dispatchEvent(new Event("change"));\n'
     '        else setOpen(v, false);\n'
     '    }\n'),
    # the cross-spectrum's two channels are different ones (usability review 9)
    ('    const a = parseInt($("cross-a").value || "0", 10) + 1, b = parseInt($("cross-b").value || "1", 10) + 1;\n',
     '    // each list offers every channel but the one chosen in the other: a channel with itself is its own spectrum\n'
     '    for (const [id, other] of [["cross-a", "cross-b"], ["cross-b", "cross-a"]])\n'
     '        for (const o of $(id).options || []) o.disabled = o.value === $(other).value;\n'
     '    const a = parseInt($("cross-a").value || "0", 10) + 1, b = parseInt($("cross-b").value || "1", 10) + 1;\n'),
]

INDEX = [
    ('<select id="xaxis">', '<select id="xaxis" data-persist>'),
    ('<select id="vrange">', '<select id="vrange" data-persist>'),
    ('<select id="ybottom">', '<select id="ybottom" data-persist>'),
    ('<label for="rta-on">Octave bands (RTA)</label>\n                <input id="rta-on" type="checkbox">',
     '<label for="rta-on" title="Sums the spectrum into fractional-octave bands (IEC 61260-1, base 10) and draws them '
     'as bars over it, as a real-time analyser shows them">Octave bands (RTA)</label>\n'
     '                <input id="rta-on" type="checkbox" data-persist>'),
    ('<select id="rta-bands" data-rta="on">', '<select id="rta-bands" data-rta="on" data-persist>'),
    ('<select id="sg-orient">', '<select id="sg-orient" data-persist>'),
    ('<select id="sg-history">', '<select id="sg-history" data-persist>'),
    ('<select id="sg-cmap">', '<select id="sg-cmap" data-persist>'),
    ('<select id="sg-top">', '<select id="sg-top" data-persist>'),
    ('<select id="sg-bottom">', '<select id="sg-bottom" data-persist>'),
    ('<label for="spec-triggered">Trigger with scope</label>',
     '<label for="spec-triggered" title="Each FFT frame starts at the scope\'s trigger, one frame per trigger, so '
     'that a repeating event is analysed from the same point; off, the frames follow each other with the overlap">'
     'Trigger with scope</label>'),
    ('<label for="thyst" data-trig="edge window pulse">Hysteresis (FS)</label>',
     '<label for="thyst" data-trig="edge window pulse" title="The signal must first come back this far past the '
     'level before the next crossing counts, so that noise on a slow edge does not trigger again and again">'
     'Hysteresis (FS)</label>'),
    ('<label for="tholdoff">Holdoff (ms)</label>',
     '<label for="tholdoff" title="After a trigger, crossings within this time are ignored">Holdoff (ms)</label>'),
    ('<input id="tdelta" data-trig="generator" type="number" step="any" value="0">',
     '<input id="tdelta" data-trig="generator" type="number" step="any" value="0" title="The offset between the '
     'output\'s and the input\'s frame numbers, shared with the Lock-in page, where it can be measured">'),
    ('<label for="tgtone" data-trig="generator">Tone</label>',
     f'<label for="tgtone" data-trig="generator" title="{TONE_TITLE}">Tone</label>'),
    ('<option value="0" selected>Tone generator (tone 0)</option>',
     '<option value="0" selected>Tone 1 (the tone generator)</option>\n'
     '                    <option value="1">Tone 2 (other programs)</option>\n'
     '                    <option value="2">Tone 3 (other programs)</option>\n'
     '                    <option value="3">Tone 4 (other programs)</option>'),
    ('<option value="real">Real part (preferred)</option>',
     '<option value="real" title="The real part of the averaged cross-spectrum, which the noise the two channels do '
     'not share does not bias; it assumes the common signal arrives in phase on both">Real part (preferred)</option>'),
    ('<option value="magnitude">Magnitude</option>',
     '<option value="magnitude" title="The magnitude of the averaged cross-spectrum, never negative, but with the '
     'residue of the uncorrelated noise as a bias">Magnitude</option>'),
    ('<option value="raw">Shared, raw</option>',
     '<option value="raw" title="Shared with other programs, with Windows\' processing (effects) bypassed">'
     'Shared, raw</option>'),
    ('<option value="default">Shared, Windows&rsquo; processing</option>',
     '<option value="default" title="Shared with other programs, through the effects Windows applies to the device">'
     'Shared, Windows&rsquo; processing</option>'),
    ('<option value="exclusive">Exclusive</option>\n                </select>\n            </div>\n'
     '            <p id="proc-line"',
     '<option value="exclusive" title="This program alone uses the device, without Windows\' mixing or effects">'
     'Exclusive</option>\n                </select>\n            </div>\n            <p id="proc-line"'),
    ('<button id="run">Hold</button>',
     '<button id="run" title="Freezes the scope, the spectrum and the spectrogram on this page; the engine goes on '
     'measuring">Hold plots</button>'),
    ('<button id="scope-run">Stop</button><button id="scope-single">Single</button>',
     '<button id="scope-run">Stop scope</button><button id="scope-single" title="Takes one triggered trace and '
     'stops">Single trace</button>'),
    ('<button id="avg-restart">Restart</button><button id="avg-hold">Stop</button>',
     '<button id="avg-restart" title="Drops the average and starts it again">Restart averaging</button>'
     '<button id="avg-hold" title="Stop: adds no more FFT frames and keeps the average; Continue: adds them again">'
     'Stop averaging</button>'),
    ('<summary><h2>Tone generator</h2> <span id="sum-tone" class="small"></span></summary>',
     '<summary><h2>Tone generator</h2> <span class="small">(tone 1)</span> <span id="sum-tone" class="small"></span>'
     '</summary>'),
    ('<label for="tone-lock-bin">Lock to FFT bin</label>',
     f'<label for="tone-lock-bin" title="{LOCK_TITLE}">Lock to a spectrum bin</label>'),
    ('<label for="level">Level (dBFS)</label>',
     '<label for="level" title="The peak amplitude in dB relative to full scale; a full-scale sine is 0 dBFS">'
     'Peak level (dBFS)</label>'),
    ('<button id="tone-toggle">Start</button>', '<button id="tone-toggle">Start tone</button>'),
    ('<button id="src-start">Start</button>', '<button id="src-start">Start source 1</button>'),
    ('<label for="src-level" data-kind="wave white pink sweep periodic multitone mls">Level (dBFS)</label>',
     '<label for="src-level" data-kind="wave white pink sweep periodic multitone mls">Peak level (dBFS)</label>'),
]

GEN_HTML = [
    ('<select id="pv-vrange">', '<select id="pv-vrange" data-persist>'),
    ('<select id="pv-xaxis">', '<select id="pv-xaxis" data-persist>'),
    ('<select id="pv-bottom">', '<select id="pv-bottom" data-persist>'),
    ('<h2 id="t-title">Tone</h2>', '<h2 id="t-title">Tone generator (tone 1)</h2>'),
    ('<label for="t-lock-bin">Lock to FFT bin</label>',
     f'<label for="t-lock-bin" title="{LOCK_TITLE}">Lock to a bin of the main page\'s spectrum</label>'),
    ('<label for="t-level">Level (dBFS)</label>',
     '<label for="t-level" title="The peak amplitude in dB relative to full scale; a full-scale sine is 0 dBFS">'
     'Peak level (dBFS)</label>'),
    ('<label for="d-level" data-kind="wave white pink sweep periodic multitone mls">Level (dBFS)</label>',
     '<label for="d-level" data-kind="wave white pink sweep periodic multitone mls">Peak level (dBFS)</label>'),
]

FRA_JS = [
    ('    {id: "distortion", unit: "dBc", rows: [6, 7, 8, 9], labels: ["THD ", "H2 ", "H3 ", "H4 "]},',
     '    // the harmonics by number, not "H2": H1 and H2 name the estimators of the response on this page\n'
     '    {id: "distortion", unit: "dBc", rows: [6, 7, 8, 9], labels: ["THD ", "2nd ", "3rd ", "4th "]},'),
    ('" ms · 1/T ≈ " + m.gate_resolution_hz.toFixed(1) + " Hz"',
     '" ms, resolution 1/T about " + m.gate_resolution_hz.toFixed(1) + " Hz"'),
    ('message: "Waiting to reconnect."', 'message: "The gateway is not reachable; retrying."'),
    ('    el("zoom").textContent = fullImpulse ? "Fit gate" : "Full record";\n',
     '    el("zoom").textContent = fullImpulse ? "Fit gate" : "Full record";\n'
     '    el("zoom").title = fullImpulse ? "Shows the gate with 10 ms either side" : "Shows the whole impulse '
     'recording";\n'),
]

FRA_HTML = [
    ('<span id="fra-legend" class="small" hidden><span class="fra-h1">H1</span> <span class="fra-h2">H2</span></span>',
     '<span id="fra-legend" class="small" hidden><span class="fra-h1" title="H1 = G_xy / G_xx: unbiased by noise at '
     'the measured input">H1 estimator</span> <span class="fra-h2" title="H2 = G_yy / G_yx: unbiased by noise at the '
     'reference input">H2 estimator</span></span>'),
    ('<span class="small" style="margin-left: auto">THD · H2 · H3 · H4</span>',
     '<span class="small" style="margin-left: auto"><span class="trace-key-1">THD</span> '
     '<span class="trace-key-2">2nd</span> <span class="trace-key-3">3rd</span> '
     '<span class="trace-key-4">4th harmonic</span></span>'),
    ('<button id="fra-export" type="button" disabled>Export CSV</button>',
     '<button id="fra-export" type="button" disabled>Save CSV</button>'),
    ('<button id="fra-wav" type="button">Export WAV</button>',
     '<button id="fra-wav" type="button" title="The impulse response as a WAV file">Save WAV</button>'),
    ('<span id="status" class="status-error">Connecting to the gateway</span>',
     '<span id="status" class="status-error">connecting to the gateway</span>'),
    ('<button id="fra-zoom" class="fra-zoom" type="button">Full record</button>',
     '<button id="fra-zoom" class="fra-zoom" type="button" title="Shows the whole impulse recording">Full record'
     '</button>'),
]

GATEWAY = [
    ('        if "pair" in m:\n            c["pair"] = [int(m["pair"][0]), int(m["pair"][1])]\n',
     '        if "pair" in m and int(m["pair"][0]) != int(m["pair"][1]):  # one channel twice is its own spectrum\n'
     '            c["pair"] = [int(m["pair"][0]), int(m["pair"][1])]\n'),
]


def apply(path, pairs, minus=False):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:80]!r}")
        s = s.replace(old, new)
    if minus:  # option labels such as "-200 dBFS" in ASCII (usability review 9)
        k = s.count(">\u2212")
        s = s.replace(">\u2212", ">-")
        print(f"{path.name}: {k} minus signs")
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


if __name__ == "__main__":
    fe = Path(sys.argv[1])
    apply(fe / "web" / "app.js", APP)
    apply(fe / "web" / "index.html", INDEX, minus=True)
    apply(fe / "web" / "generator.html", GEN_HTML, minus=True)
    apply(fe / "web" / "fra.js", FRA_JS)
    apply(fe / "web" / "fra.html", FRA_HTML)
    apply(fe / "gateway.py", GATEWAY)
