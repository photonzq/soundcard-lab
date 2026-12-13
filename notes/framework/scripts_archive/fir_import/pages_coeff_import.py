"""The pages' coefficient import (plan Section 62): the generator filter's block list (filterblocks.js) gains the kind
"coefficients" edited with CoeffParse.editor (coeffparse.js), genfilter.js gives a new block the rate of its view and
shows a design that is not linear phase without a delay, the Filters page gains the panel "Imported coefficients"
whose settings go with the sides', and style.css lays out the boxes. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/filterblocks.js", [
    ("""// generator's filter editor (genfilter.js) uses it, and the Filters page can, with the same kinds.""",
     """// generator's filter editor (genfilter.js) uses it, and the Filters page can, with the same kinds. A block of kind
// "coefficients" holds coefficients designed by another tool, edited with CoeffParse.editor (coeffparse.js, loaded
// before this file; interfaces.md, Section 32)."""),
    ("""    const KINDS = ["highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic", "response"];
    const KIND_NAMES = {highpass: "High-pass", lowpass: "Low-pass", peaking: "Peaking", notch: "Notch",
                        lowshelf: "Low shelf", highshelf: "High shelf", graphic: "Graphic equaliser",
                        response: "FIR from a response"};""",
     """    const KINDS = ["highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic", "response",
                   "coefficients"];
    const KIND_NAMES = {highpass: "High-pass", lowpass: "Low-pass", peaking: "Peaking", notch: "Notch",
                        lowshelf: "Low shelf", highshelf: "High shelf", graphic: "Graphic equaliser",
                        response: "FIR from a response", coefficients: "Coefficients (imported)"};"""),
    ("""        response: {points: [[20, 0], [20000, 0]], taps: 255},
    };""",
     """        response: {points: [[20, 0], [20000, 0]], taps: 255},
        coefficients: {form: "fir", fs_hz: 48000, gain: 1, label: "", fir: [1]},
    };"""),
    ("""    // A new block of a kind, with its defaults.
    const create = kind => Object.assign({kind, bypass: false}, copy(DEFAULTS[kind]));""",
     """    // A new block of a kind, with its defaults; a coefficients block designed at options.fs when given.
    const create = (kind, options) => {
        const b = Object.assign({kind, bypass: false}, copy(DEFAULTS[kind]));
        if (kind === "coefficients" && options && options.fs > 0) b.fs_hz = options.fs;
        return b;
    };"""),
    ("""        response: b => `FIR from ${(b.points || []).length} point${(b.points || []).length === 1 ? "" : "s"}`,
    };""",
     """        response: b => `FIR from ${(b.points || []).length} point${(b.points || []).length === 1 ? "" : "s"}`,
        coefficients: b => `coefficients${b.label ? " from " + b.label : ""}`,
    };"""),
    ("""                numField(form, b, "taps", "Taps", {min: "15", max: "4095", step: "2"});
            } else {""",
     """                numField(form, b, "taps", "Taps", {min: "15", max: "4095", step: "2"});
            } else if (b.kind === "coefficients") {
                CoeffParse.editor(form, b, {prefix: `${o.prefix}${uid++}`, changed: o.changed,
                    limits: "A filter holds at most 48 sections and 4095 taps; noise and sweeps take at most 1023 taps."});
            } else {"""),
])

edit("frontend/web/genfilter.js", [
    ("""        "everything by (L - 1)/(2 fs), and features narrower than about 2 fs/L are lost. A filter holds at most " +
        "48 sections and 4095 taps; noise and sweeps take at most 1023 taps.";
    const PHASE_ABOUT = "The FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would otherwise " +
        "turn by 360° every 1/delay hertz; the group delay includes it.";""",
     """        "everything by (L - 1)/(2 fs), and features narrower than about 2 fs/L are lost. Coefficients (imported): " +
        "second-order sections, zeros and poles with a gain, or FIR taps of any length and shape, designed with " +
        "another tool at the output's sample rate, pasted or loaded from a .csv or .txt file. A filter holds at " +
        "most 48 sections and 4095 taps; noise and sweeps take at most 1023 taps.";
    const PHASE_ABOUT = "A linear-phase FIR's constant delay, (L - 1)/(2 fs), is taken out of the phase, which would " +
        "otherwise turn by 360° every 1/delay hertz; the group delay includes it. An FIR that is neither symmetric nor " +
        "antisymmetric has no constant delay, and its phase keeps its own delay.";"""),
    ("""        if (a.taps) parts.push(`${a.taps} taps`, `${+Number(a.delay_ms).toPrecision(3)} ms`);""",
     """        if (a.taps) parts.push(`${a.taps} taps`, a.delay_ms === null ? "not linear phase" :
                                                             `${+Number(a.delay_ms).toPrecision(3)} ms`);"""),
    ("""            if (m.taps) parts.push(`${m.taps} taps, delay ${Number(m.delay_ms.toPrecision(4))} ms`);""",
     """            if (m.taps) parts.push(m.delay_ms === null ? `${m.taps} taps, not linear phase` :
                                   `${m.taps} taps, delay ${Number(m.delay_ms.toPrecision(4))} ms`);"""),
    ("""        blocks().push(FilterBlocks.create(kindSel.value));""",
     """        blocks().push(FilterBlocks.create(kindSel.value, {fs: view_ ? view_.fs : 48000}));"""),
])

edit("frontend/web/generator.html", [
    ("""<script src="/static/filterblocks.js"></script>""",
     """<script src="/static/coeffparse.js"></script>
<script src="/static/filterblocks.js"></script>"""),
])

edit("frontend/web/filters.html", [
    ("""                <input type="number" id="f-lowpass-corner" min="0.1" step="any" value="20000">
            </div>
        </div>""",
     """                <input type="number" id="f-lowpass-corner" min="0.1" step="any" value="20000">
            </div>
        </div>
        <div class="panel">
            <h2><label><input type="checkbox" id="f-co-on"> Imported coefficients</label></h2>
            <div class="form" id="f-co-fields"></div>
        </div>"""),
    ("""<script src="/static/filters.js"></script>""",
     """<script src="/static/coeffparse.js"></script>
<script src="/static/filters.js"></script>"""),
])

edit("frontend/web/filters.js", [
    ("""// loads the edited filter into the engine; a corner can be dragged on the magnitude plot.""",
     """// loads the edited filter into the engine; a corner can be dragged on the magnitude plot. The panel "Imported
// coefficients" adds coefficients designed by another tool (coeffparse.js; interfaces.md, Section 32), whose sections
// follow the sides' and whose taps run with the Gaussian low-pass's."""),
    ("""function settings() {
    const s = {highpass: sideSettings("highpass"), lowpass: sideSettings("lowpass")};""",
     """// The imported part as sent: its coefficients while it is on, {on: false} otherwise.
function importedSettings() {
    if (!$("f-co-on").checked) return {on: false};
    const out = {on: true};
    for (const k of ["form", "fs_hz", "gain", "label", "sos", "zeros", "poles", "fir"]) if (k in imported) out[k] = imported[k];
    return out;
}

function settings() {
    const s = {highpass: sideSettings("highpass"), lowpass: sideSettings("lowpass"), imported: importedSettings()};"""),
    ("""function setForm(cfg) {
    for (const side of SIDES) {""",
     """// The settings into the form; with withImported, the imported part too (on as cfg has it, and its coefficients when
// it has them), so that a preset leaves the imported part as it is.
function setForm(cfg, withImported) {
    if (withImported) {
        const im = cfg && cfg.imported;
        $("f-co-on").checked = !!(im && im.on);
        if (im && im.on) coEditor.load(im);
        importedControls();
    }
    for (const side of SIDES) {"""),
    ("""    presetBubble(f);
    setForm(appliedCfg());
    ready = true;""",
     """    presetBubble(f);
    if (sampleRate() > 0) coEditor.load({fs_hz: sampleRate()});  // a new import is designed at the input's rate
    setForm(appliedCfg(), true);
    ready = true;"""),
    ("""    const norm = c => JSON.stringify(SIDES.map(s => c && c[s] && c[s].on ? [c[s].type, c[s].order, +c[s].corner_hz] : null));""",
     """    const coeffs = im => im && im.on ? Object.keys(im).filter(k => k !== "on").sort().map(k => [k, im[k]]) : null;
    const norm = c => JSON.stringify(SIDES.map(s => c && c[s] && c[s].on ? [c[s].type, c[s].order, +c[s].corner_hz] : null)
                                     .concat([coeffs(c && c.imported)]));"""),
    ("""$("f-same").addEventListener("change", () => {
    $("f-channel").disabled = $("f-same").checked;
    $("f-preset").value = "";
    setForm(appliedCfg());""",
     """// The imported part (interfaces.md, Section 32): its fields from CoeffParse.editor, disabled while it is off.
const imported = {form: "fir", fs_hz: 48000, gain: 1, label: "", fir: [1]};
const coEditor = CoeffParse.editor($("f-co-fields"), imported, {
    prefix: "f-co",
    changed: () => { $("f-preset").value = ""; schedulePreview(); },
    limits: "The input filter holds at most 16 sections with the high-pass, the low-pass and the calibration's " +
        "equaliser, and 255 taps with the Gaussian low-pass's.",
});
function importedControls() { coEditor.setDisabled(!$("f-co-on").checked); }
importedControls();
$("f-co-on").addEventListener("change", () => { importedControls(); $("f-preset").value = ""; schedulePreview(); });
$("f-same").addEventListener("change", () => {
    $("f-channel").disabled = $("f-same").checked;
    $("f-preset").value = "";
    setForm(appliedCfg(), true);"""),
    ("""$("f-channel").addEventListener("change", () => {
    $("f-preset").value = "";
    setForm(appliedCfg());""",
     """$("f-channel").addEventListener("change", () => {
    $("f-preset").value = "";
    setForm(appliedCfg(), true);"""),
    ("""$("f-revert").addEventListener("click", () => { $("f-preset").value = ""; setForm(appliedCfg()); schedulePreview(); });""",
     """$("f-revert").addEventListener("click", () => { $("f-preset").value = ""; setForm(appliedCfg(), true); schedulePreview(); });"""),
])

edit("frontend/web/style.css", [
    ("""/* A field whose value is long (a folder, a file name) takes the form's whole width, its label above it (REN-15). */
.form > .span-2 { grid-column: 1 / -1; }""",
     """/* A field whose value is long (a folder, a file name) takes the form's whole width, its label above it (REN-15). */
.form > .span-2 { grid-column: 1 / -1; }

/* Imported coefficients (coeffparse.js): each box across the form under its label and Load file button. */
.coeff-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 4px; }
.coeff-text { width: 100%; box-sizing: border-box; resize: vertical; }
.form > .coeff-status { margin: 0; }"""),
])
