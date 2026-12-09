"""The Generator page's pass-through and control outputs (interfaces.md, Section 23.5): two kinds in the source
dialog, with their fields, and a box with the pass-through's settings and status; the explanations behind information
icons. Edits frontend/web/generator.html and generator.js; each anchor must occur once.
Run from the repository root:  python passthrough_page.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def patch(rel, edits):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


def info(ident, text):
    return (f'<button type="button" class="info" id="{ident}-i" data-info="{ident}" aria-label="Information">'
            f'&#xE946;</button><span id="{ident}" class="info-pop" popover="manual">{text}</span>')


RING_HELP = ("Filtered: the input after the Filters page's filter and the calibration's equaliser, as the scope shows "
             "it; a change of that filter cuts one frame, heard as a short silence. Raw: the input as the interface "
             "gives it.")
GAIN_HELP = ("The output is the gain times the input frame read L frames earlier, n_in = n_out - L. Above 0 dB it "
             "amplifies, which the gain limit allows only when raised (below). The level limit still holds the output "
             "at full scale or below.")
CQ_HELP = ("The newest value of a fast lock-in demodulator (Lock-in page, Feedback): X, Y or R in FS rms, or the "
           "phase in rad; or the controller's actuator value in its own units. The output is the scale times the "
           "value plus the offset, in FS. The value is taken at every render block and the output moves to it in a "
           "straight line over the block; while the value is not valid the last one is held. Most interfaces couple "
           "their outputs through a capacitor, so a slow value reaches the jack only as its changes: use an output "
           "coupled down to DC.")
MARGIN_HELP = ("Added to the least offset that the engine measures over the first second, so that the input frames "
               "are there when the render thread reads them. A shorter margin lowers the latency by the difference "
               "and makes missing frames likelier when the capture thread wakes late. The ramps at missing frames last "
               "the margin, at most the generator's ramp.")
LATENCY_HELP = ("0: the least latency the interface allows plus the margin, measured each time the pass-through "
                "starts. A value: the latency D from input jack to output jack, the same in every run, D = L + Delta "
                "frames with Delta the offset measured on the Lock-in page; refused if below the least plus the "
                "margin. Without a measured offset the latency shown leaves out the converters' and the drivers' part.")
LIMIT_HELP = ("The highest gain a pass-through source may be started with, 0 dB unless raised, so that a loop through "
              "the air from a loudspeaker to a microphone, whose coupling is below 0 dB, cannot howl. Up to 40 dB. It "
              "holds for sources started after it is set.")
STATE_HELP = ("Measuring: one second, while the engine finds the least offset (silence). Playing: L is the offset in "
              "frames, the latency is (L + Delta) / fs. Headroom: how far the input is ahead of what the render "
              "thread needs; a headroom that drifts means the input and the output run from different clocks. Missing: "
              "input frames played as silence since the offset was chosen.")

HTML_FIELDS = (
    '        <label for="d-input" data-kind="pass">Input</label>\n'
    '        <select id="d-input" data-kind="pass"><option value="0" selected>Input 1</option></select>\n'
    f'        <label for="d-ring" data-kind="pass">Signal{info("d-ring-help", RING_HELP)}</label>\n'
    '        <select id="d-ring" data-kind="pass">\n'
    '            <option value="0" selected>Filtered</option>\n'
    '            <option value="1">Raw</option>\n'
    '        </select>\n'
    f'        <label for="d-gain" data-kind="pass">Gain (dB){info("d-gain-help", GAIN_HELP)}</label>\n'
    '        <input id="d-gain" data-kind="pass" type="number" min="-60" max="40" step="0.5" value="0">\n'
    f'        <label for="d-cq" data-kind="control">Value{info("d-cq-help", CQ_HELP)}</label>\n'
    '        <select id="d-cq" data-kind="control">\n'
    '            <option value="0" selected>X (FS rms)</option>\n'
    '            <option value="1">Y (FS rms)</option>\n'
    '            <option value="2">R (FS rms)</option>\n'
    '            <option value="3">Phase (rad)</option>\n'
    '            <option value="4">Controller output</option>\n'
    '        </select>\n'
    '        <label for="d-demod" data-kind="control">Fast demodulator</label>\n'
    '        <select id="d-demod" data-kind="control">\n'
    '            <option value="0" selected>1</option>\n'
    '            <option value="1">2</option>\n'
    '        </select>\n'
    '        <label for="d-scale" data-kind="control">Scale (FS per unit)</label>\n'
    '        <input id="d-scale" data-kind="control" type="number" step="any" value="1">\n'
    '        <label for="d-offset" data-kind="control">Offset (FS)</label>\n'
    '        <input id="d-offset" data-kind="control" type="number" min="-1" max="1" step="0.01" value="0">\n')

HTML_BOX = (
    '    <details id="d-pass" data-kind="pass">\n'
    '        <summary id="d-pass-sum">Pass-through: off</summary>\n'
    '        <div class="form">\n'
    f'            <label for="d-pmargin">Margin{info("d-pmargin-help", MARGIN_HELP)}</label>\n'
    '            <select id="d-pmargin">\n'
    '                <option value="0.5">0.5 ms</option>\n'
    '                <option value="1">1 ms</option>\n'
    '                <option value="2" selected>2 ms</option>\n'
    '                <option value="5">5 ms</option>\n'
    '            </select>\n'
    f'            <label for="d-platency">Latency (ms, 0: least){info("d-platency-help", LATENCY_HELP)}</label>\n'
    '            <input id="d-platency" type="number" min="0" step="any" value="0">\n'
    f'            <label for="d-plimit">Gain limit (dB){info("d-plimit-help", LIMIT_HELP)}</label>\n'
    '            <input id="d-plimit" type="number" min="-60" max="40" step="1" value="0">\n'
    '        </div>\n'
    '        <div class="buttons"><button id="d-pset">Set the pass-through</button></div>\n'
    f'        <p class="small"><span id="d-pstate" class="value"></span>{info("d-pstate-help", STATE_HELP)}</p>\n'
    '        <p id="d-pmsg" class="small"></p>\n'
    '    </details>\n'
    '    <p id="d-pass-warn" class="small status-warning" hidden>Microphone and loudspeaker: the pass-through can howl.'
    '</p>\n')

patch("frontend/web/generator.html", [
    ('            <option value="dc">DC</option>\n        </select>\n',
     '            <option value="dc">DC</option>\n'
     '            <option value="pass">Pass-through of an input</option>\n'
     '            <option value="control">Control output</option>\n        </select>\n'),
    ('        <label for="d-shape" data-kind="wave">Shape</label>\n',
     HTML_FIELDS + '        <label for="d-shape" data-kind="wave">Shape</label>\n'),
    ('        <label for="d-ramp" data-kind="wave white pink periodic multitone mls dc">Ramp (ms)</label>\n'
     '        <input id="d-ramp" data-kind="wave white pink periodic multitone mls dc" type="number" min="0" step="any"\n',
     '        <label for="d-ramp" data-kind="wave white pink periodic multitone mls dc pass control">Ramp (ms)</label>\n'
     '        <input id="d-ramp" data-kind="wave white pink periodic multitone mls dc pass control" type="number" min="0"'
     ' step="any"\n'),
    ('    <details id="d-bursts">\n', HTML_BOX + '    <details id="d-bursts">\n'),
])

patch("frontend/web/generator.js", [
    ('    case "dc": t = `DC, ${u.volts ? voltText(s.value * u.k) : s.value + " FS"}`; break;\n',
     '    case "dc": t = `DC, ${u.volts ? voltText(s.value * u.k) : s.value + " FS"}`; break;\n'
     '    case "pass": t = `Pass-through of input ${Number(s.input) + 1} (${s.sub === 1 ? "raw" : "filtered"}), ` +\n'
     '        `${Number(s.gain_db).toFixed(1)} dB`; break;\n'
     '    case "control": t = (s.sub === 4 ? "Controller output" : `${CQ_NAMES[s.sub] || "X"} of fast demodulator ` +\n'
     '        `${Number(s.demod) + 1}`) + ` × ${s.scale} + ${s.offset} FS`; break;\n'),
    ('const SUB_FIELD = {wave: "d-shape", sweep: "d-sweep", white: "d-dist", periodic: "d-colour", multitone: "d-phases"};\n',
     'const SUB_FIELD = {wave: "d-shape", sweep: "d-sweep", white: "d-dist", periodic: "d-colour", multitone: "d-phases",\n'
     '                   pass: "d-ring", control: "d-cq"};\n'
     'const CQ_NAMES = ["X", "Y", "R", "Phase", "Controller output"];\n'),
    ('                       "t-phase"];\n',
     '                       "t-phase", "d-input", "d-ring", "d-gain", "d-cq", "d-demod", "d-scale", "d-offset",\n'
     '                       "d-pmargin", "d-platency", "d-plimit"];\n'),
    ('    follow("d-tones", s.tones.map(t => t[0]).join(" "));\n',
     '    follow("d-tones", s.tones.map(t => t[0]).join(" "));\n'
     '    inputOptions();\n'
     '    follow("d-input", String(s.input)); follow("d-gain", s.gain_db); follow("d-demod", String(s.demod));\n'
     '    follow("d-scale", s.scale); follow("d-offset", s.offset);\n'),
    ('const DIALOG_NUM = ["d-freq", "d-freq2", "d-level", "d-volts", "d-value", "d-duty", "d-phase", "d-length", "d-fade",\n'
     '                    "d-repeat", "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon"];\n',
     'const DIALOG_NUM = ["d-freq", "d-freq2", "d-level", "d-volts", "d-value", "d-duty", "d-phase", "d-length", "d-fade",\n'
     '                    "d-repeat", "d-order", "d-seed", "d-ramp", "d-bperiod", "d-bon", "d-gain", "d-scale",\n'
     '                    "d-offset"];\n'),
    ('            ramp_ms: num("d-ramp", 10), tones, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0)};\n',
     '            ramp_ms: num("d-ramp", 10), tones, burst_period: num("d-bperiod", 0), burst_on: num("d-bon", 0),\n'
     '            input: parseInt($("d-input").value, 10) || 0, gain_db: num("d-gain", 0),\n'
     '            demod: parseInt($("d-demod").value, 10) || 0, scale: num("d-scale", 1), offset: num("d-offset", 0)};\n'
     '}\n'
     '\n'
     '// The pass-through\'s inputs: one option per channel of the input stream.\n'
     'function inputOptions() {\n'
     '    const n = Math.max(1, state && state.input ? state.input.channels : 1), sel = $("d-input");\n'
     '    if (sel.options.length === n) return;\n'
     '    const keep = sel.value;\n'
     '    sel.innerHTML = "";\n'
     '    for (let c = 0; c < n; c++) sel.add(new Option(`Input ${c + 1}`, String(c)));\n'
     '    if (Number(keep) < n) sel.value = keep;\n'
     '}\n'
     '\n'
     '// The pass-through\'s settings and status (interfaces.md, Section 23.5), and the warning of an acoustic loop.\n'
     'function passBox() {\n'
     '    const p = state.passthrough;\n'
     '    if (!p) return;\n'
     '    follow("d-pmargin", String(p.margin_ms)); follow("d-platency", p.latency_ms); follow("d-plimit", p.gain_limit_db);\n'
     '    const ms = v => `${Number(v).toFixed(1)} ms`;\n'
     '    let sum = `Pass-through: ${p.state}`;\n'
     '    if (p.state === "playing" && p.latency_now_ms !== null) sum += `, ${ms(p.latency_now_ms)}`;\n'
     '    $("d-pass-sum").textContent = sum;\n'
     '    let t = "";\n'
     '    if (p.state === "playing") {\n'
     '        t = `Latency ${ms(p.latency_now_ms)}${p.delta_measured ? "" : " (offset not measured)"}, L ${p.L} frames, ` +\n'
     '            `headroom ${ms(p.headroom_ms)} (least ${ms(p.headroom_min_ms)}), drift ${p.drift} frames, ` +\n'
     '            `missing ${p.missing} frames`;\n'
     '    } else if (p.state === "refused") {\n'
     '        t = `Refused: the latency set is below the least the interface allows plus the margin (least offset ` +\n'
     '            `${p.least} frames)`;\n'
     '    }\n'
     '    $("d-pstate").textContent = t;\n'
     '    $("d-pstate").className = "value" + (p.state === "refused" || p.state === "rates differ" ? " status-error" : "");\n'
     '    $("d-pmsg").textContent = p.message || "";\n'
     '    $("d-pass-warn").hidden = !(p.acoustic && $("d-kind").value === "pass");\n'),
    ('        if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;\n',
     '        if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;\n'
     '        passBox();\n'),
    ('$("d-close").addEventListener("click", () => $("src-dialog").close());\n',
     '$("d-close").addEventListener("click", () => $("src-dialog").close());\n'
     '$("d-pset").addEventListener("click", () => {\n'
     '    if (!fieldNote("d-pmsg", badFields(["d-platency", "d-plimit"]))) return;\n'
     '    send({type: "passthrough", margin_ms: parseFloat($("d-pmargin").value), latency_ms: num("d-platency", 0),\n'
     '          gain_limit_db: num("d-plimit", 0)});\n'
     '    for (const id of ["d-pmargin", "d-platency", "d-plimit"]) delete $(id).dataset.edited;\n'
     '});\n'),
])
