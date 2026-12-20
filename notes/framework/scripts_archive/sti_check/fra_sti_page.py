"""One-off edit of the clone's FRA page (fra.html, fra.css, fra.js) for the STI panel and its Levels dialog
(framework_plan.md, Section 106). Archived as scripts_archive/sti_check/fra_sti_page.py."""
import sys
from pathlib import Path

R = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = R / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")
    print("edited", rel)


PANEL_HELP = (
    "The speech transmission index of the measured impulse response, by IEC 60268-16:2020's indirect method. Each "
    "octave from 125 Hz to 8 kHz (base-10 midbands, edges at 10^±0.15 of the midband) is filtered by an 8th-order "
    "Butterworth band-pass run on the time-reversed response, over the part the room parameters analyse, and its "
    "modulation transfer m(F) = |∫h²(t)·e^(−j2πFt)dt| / ∫h²(t)dt is taken at the fourteen modulation frequencies "
    "F = 10^(n/10) Hz from 0.63 to 12.5 Hz. The levels set in Levels… then lower it: the background noise by "
    "1/(1 + 10^(−ρ/10)), ρ being the octave's speech level less its noise level in dB; and, where the levels are in "
    "dB SPL, masking from the octave below and the hearing threshold by I/(I + Iam + Irt), with I the octave's speech "
    "and noise intensity, Iam the masking of IEC 60268-16's Table A.2 and Irt the reception threshold of its Table A.3. "
    "Each m gives an apparent signal-to-noise ratio 10·log10(m/(1−m)) clipped to ±15 dB, its transmission index "
    "(SNR + 15)/30, and the octave's MTI is their mean; the STI is Σαk·MTIk − Σβk·√(MTIk·MTIk+1) with the male "
    "weights αk and βk of Table A.1. Response alone is the STI without any level: a quiet room heard loud enough. "
    "Noise and Hearing are the two factors applied to each octave's transfer. INR is the octave's impulse-to-noise "
    "ratio from the room parameters; under 20 dB the response's own noise lowers the transfer. An octave partly "
    "outside the band measured is noted: the sweep should run from 89 Hz to 11.2 kHz at least. The plot shows m "
    "against F for each octave, with the levels applied.")

DIALOG_HELP = (
    "The speech level and the background noise at the listener, per octave from 125 Hz to 8 kHz. Speech: Speech "
    "spectrum at a level takes IEC 60268-16's male speech spectrum (its Table A.4) at the A-weighted level typed, "
    "60 dB(A) for normal and 66 dB(A) for raised vocal effort; Typed takes the seven levels in dB SPL of the table; "
    "Measured takes the octave levels of the FRA page's response input while the test noise plays at the talker's "
    "level: on the Generator page, Periodic noise with Spectrum Speech, IEC 60268-16, its level set so that a sound "
    "level meter 1 m in front of the loudspeaker reads the speech level; then, with the microphone at the listener, "
    "Measure speech. Noise: None leaves the noise out; Measured takes the octave levels with the system silent "
    "(Measure noise); Typed takes the seven levels in dB SPL of the table; From a recording analyses a WAV file or a "
    "recording of the data folder, the channel given (1, 2, … or mix), as if recorded through the response input. "
    "Measuring time is how long Measure noise and Measure speech average, after a quarter of a second for the octave "
    "filters to settle. With both measured, the speech alone is the measured level less the noise, power from power; "
    "the noise's effect needs only their difference, so it holds without a calibration. Masking and the threshold "
    "need levels in dB SPL, which the Calibration page's sound pressure calibration of the response input gives; "
    "without it they are left out, and the panel says so. Measured levels are shown in dB re a full-scale sine "
    "(dBFS) as measured.")

HTML_PANEL = """        <div id="fra-sti-panel" class="panel plot fra-room-panel fra-sti-panel" hidden>
            <div class="plot-head">
                <h2>Speech intelligibility (STI)</h2><button type="button" class="info" id="fra-sti-help-i" data-info="fra-sti-help" aria-label="Information">&#xE946;</button><span id="fra-sti-help" class="info-pop" popover="manual">""" + PANEL_HELP + """</span>
                <span id="fra-sti-cursor" class="cursor-readout small value"></span>
                <button id="fra-sti-levels" type="button" title="Opens the levels the index takes: the speech and the background noise at the listener">Levels…</button>
                <span class="caption" data-panel="sti"><button type="button" id="fra-sti-min" data-act="min" title="Minimize" aria-label="Minimize">&#xE921;</button></span>
            </div>
            <p id="fra-sti-value" class="fra-sti-value"></p>
            <p id="fra-sti-note" class="small msg-line" role="status"></p>
            <div class="fra-room-body fra-sti-body">
                <div class="fra-room-table-wrap">
                    <table id="fra-sti-table" class="counters small fra-room-table fra-sti-table">
                        <colgroup>
                            <col style="width: 6.5em"><col style="width: 7ch"><col style="width: 9ch"><col style="width: 9ch">
                            <col style="width: 9ch"><col style="width: 7ch"><col style="width: 8ch"><col style="width: 7ch"><col>
                        </colgroup>
                        <thead><tr>
                            <th>Band</th><th class="num">MTI</th><th class="num">Response alone</th><th class="num">Speech (dB)</th>
                            <th class="num">Noise (dB)</th><th class="num">Noise</th><th class="num">Hearing</th>
                            <th class="num">INR (dB)</th><th>Note</th>
                        </tr></thead>
                        <tbody id="fra-sti-rows"></tbody>
                    </table>
                </div>
                <canvas id="fra-sti-mtf" aria-label="Modulation transfer against modulation frequency, per octave"></canvas>
            </div>
        </div>
"""

HTML_DIALOG = """<dialog id="fra-sti-dialog" class="floating fra-sti-dialog" aria-labelledby="fra-sti-d-title">
    <h2><span id="fra-sti-d-title" tabindex="-1" autofocus>STI levels</span><button type="button" class="info" id="fra-sti-d-help-i" data-info="fra-sti-d-help" aria-label="Information">&#xE946;</button><span id="fra-sti-d-help" class="info-pop" popover="manual">""" + DIALOG_HELP + """</span></h2>
    <div class="form fra-sti-form">
        <label for="fra-sti-speech-src">Speech</label>
        <select id="fra-sti-speech-src">
            <option value="curve">Speech spectrum at a level</option>
            <option value="measured">Measured, test noise playing</option>
            <option value="typed">Typed per octave</option>
        </select>
        <label for="fra-sti-dba">Speech level (dB(A))</label>
        <input id="fra-sti-dba" type="number" min="20" max="120" step="0.5">
        <label for="fra-sti-noise-src">Noise</label>
        <select id="fra-sti-noise-src">
            <option value="none">None</option>
            <option value="measured">Measured, system silent</option>
            <option value="typed">Typed per octave</option>
            <option value="file">From a recording</option>
        </select>
        <label for="fra-sti-file">Recording</label>
        <input id="fra-sti-file" type="text" placeholder="name in the data folder" spellcheck="false">
        <label for="fra-sti-file-ch">Channel</label>
        <input id="fra-sti-file-ch" type="text" value="1" spellcheck="false">
        <label for="fra-sti-time">Measuring time (s)</label>
        <input id="fra-sti-time" type="number" min="1" max="600" step="1">
    </div>
    <table class="counters small fra-sti-levels">
        <thead><tr><th></th><th class="num">125</th><th class="num">250</th><th class="num">500</th><th class="num">1k</th><th class="num">2k</th><th class="num">4k</th><th class="num">8k</th></tr></thead>
        <tbody id="fra-sti-level-rows"></tbody>
    </table>
    <p id="fra-sti-progress" class="small msg-line" role="status"></p>
    <div class="buttons dialog-buttons">
        <button id="fra-sti-measure-noise" type="button" title="Measures the octave levels of the response input for the measuring time, with the system silent">Measure noise</button>
        <button id="fra-sti-measure-speech" type="button" title="Measures the octave levels of the response input for the measuring time, while the test noise plays at the speech level">Measure speech</button>
        <button id="fra-sti-analyse" type="button" title="Analyses the recording named into octave levels">Analyse recording</button>
        <button id="fra-sti-cancel" type="button" title="Stops the measurement under way; the levels before it stay">Cancel</button>
        <button id="fra-sti-close" type="button">Close</button>
    </div>
</dialog>
"""

JS_SECTION = r"""
// ---- speech transmission index (interfaces.md, Section 13.6; framework_plan.md, Section 106) ---------------------
const STI_BANDS = ["125", "250", "500", "1k", "2k", "4k", "8k"];
function stiShown() {
    if (!stiResult || !impulse || stiResult.run !== impulse.run) return null;
    if (!result || result.method !== "impulse" || result.run !== stiResult.run) return null;  // the one picked last's
    return stiResult;
}

function stiNum(v, d) { return typeof v === "number" && Number.isFinite(v) ? v.toFixed(d) : "-"; }

function stiSourceText(r) {
    const s = stiState?.speech || {};
    const speech = r.speech_source === "curve" ? "speech spectrum at " + stiNum(s.dba, 1) + " dB(A)" :
        r.speech_source === "measured" ? "speech measured" : "speech typed";
    const noise = r.noise_source === "none" ? "no noise" : r.noise_source === "measured" ? "noise measured" :
        r.noise_source === "file" ? "noise from a recording" : "noise typed";
    return speech + ", " + noise;
}

function showSti() {
    const r = impulseMode() ? stiShown() : null;
    el("sti-panel").hidden = !r;
    if (!r) return;
    const value = el("sti-value");
    const alone = "response alone " + stiNum(r.sti_response, 3);
    if (typeof r.sti === "number" && Number.isFinite(r.sti))
        value.textContent = "STI " + r.sti.toFixed(3) + " · " + alone + " · " + stiSourceText(r);
    else value.textContent = "STI not given · " + alone;
    value.title = value.textContent;
    const note = el("sti-note");
    const parts = [r.message, r.levels_note].filter(Boolean);
    if (r.sti !== null && !r.auditory_applied && r.speech_source)
        parts.push("masking and the threshold left out");
    note.textContent = [...new Set(parts)].join("; ");
    note.className = "small msg-line" + (r.message || r.sti === null ? " status-warning" : "");
    note.title = note.textContent;
    const rows = (r.bands || []).map(b => {
        const tr = document.createElement("tr");
        const add = (text, cls = "", tip = "") => {
            const td = document.createElement("td");
            td.textContent = text;
            if (cls) td.className = cls;
            if (tip) td.title = tip;
            tr.append(td);
        };
        add(b.label.endsWith("k") ? b.label.slice(0, -1) + " kHz" : b.label + " Hz", "",
            stiNum(b.low_hz, 1) + " to " + stiNum(b.high_hz, 1) + " Hz");
        add(stiNum(b.mti, 3), "num");
        add(stiNum(b.mti_response, 3), "num");
        add(stiNum(b.speech_db, 1), "num");
        add(stiNum(b.noise_db, 1), "num");
        add(stiNum(b.c_noise, 3), "num");
        add(stiNum(b.c_aud, 3), "num");
        add(stiNum(b.inr_db, 1), "num");
        add(b.note || "", b.note ? "status-warning" : "", b.note || "");
        return tr;
    });
    el("sti-rows").replaceChildren(...rows);
    requestDraw("sti");
}

function drawSti() {
    if (!stiPlot.visible) return;
    const p = stiPlot;
    p.begin();
    const r = impulseMode() ? stiShown() : null;
    if (!r || !r.bands || !r.bands.length) {
        p.frame("Hz", "m");
        p.message(r?.message || "No transfer");
        return;
    }
    const lx0 = Math.log10(0.5), lx1 = Math.log10(16);
    const xpos = f => p.pw * (Math.log10(f) - lx0) / (lx1 - lx0);
    const ypos = v => p.ph * (1 - v);
    for (const f of [0.63, 1, 2, 4, 8, 12.5]) p.gridX(xpos(f), String(f));
    for (let v = 0; v <= 1.0001; v += 0.2) p.gridY(ypos(v), v.toFixed(1));
    p.clip();
    const c = p.ctx;
    const withLevels = typeof r.sti === "number" && Number.isFinite(r.sti);
    r.bands.forEach((b, k) => {
        const m = withLevels ? b.m_eff : b.m;
        if (!Array.isArray(m)) return;
        c.strokeStyle = cssVar(TRACES[k % TRACES.length]);
        c.lineWidth = 1.5;
        c.beginPath();
        m.forEach((v, n) => {
            const x = p.m.l + xpos(r.mod_hz[n]), y = p.m.t + ypos(Math.max(0, Math.min(1, v)));
            if (n) c.lineTo(x, y); else c.moveTo(x, y);
        });
        c.stroke();
        c.fillStyle = c.strokeStyle;
        c.font = FONT;
        c.textAlign = "left";
        c.textBaseline = "middle";
        const last = m[m.length - 1];
        c.fillText(b.label, p.m.l + xpos(r.mod_hz[m.length - 1]) + 4, p.m.t + ypos(Math.max(0, Math.min(1, last))));
    });
    p.unclip();
    p.frame("modulation frequency (Hz)", "m");
}

// The Levels dialog: opened with show(), never modal; its fields follow the state's "sti" unless one has the focus.
const STI_ROWS = [["speech", "typed_db", "Speech typed (dB SPL)", true], ["speech", "measured_dbfs", "Speech measured (dBFS)"],
                  ["noise", "typed_db", "Noise typed (dB SPL)", true], ["noise", "measured_dbfs", "Noise measured (dBFS)"],
                  ["noise", "file_dbfs", "Noise of the recording (dBFS)"]];
function stiBuildLevelRows() {
    el("sti-level-rows").replaceChildren(...STI_ROWS.map(([part, key, label, editable]) => {
        const tr = document.createElement("tr");
        const th = document.createElement("th");
        th.textContent = label;
        tr.append(th);
        for (let k = 0; k < STI_BANDS.length; ++k) {
            const td = document.createElement("td");
            td.className = "num";
            if (editable) {
                const inp = document.createElement("input");
                inp.type = "number";
                inp.step = "0.1";
                inp.id = `fra-sti-${part}-${key}-${k}`;
                inp.setAttribute("aria-label", `${label}, ${STI_BANDS[k]}`);
                inp.addEventListener("change", () => stiSendTyped(part));
                td.append(inp);
            } else {
                td.id = `fra-sti-${part}-${key}-${k}`;
            }
            tr.append(td);
        }
        return tr;
    }));
}

function stiSendTyped(part) {
    const vals = STI_BANDS.map((_, k) => {
        const v = parseFloat(el(`sti-${part}-typed_db-${k}`).value);
        return Number.isFinite(v) ? v : null;
    });
    stiSend({action: "settings", [part]: {typed_db: vals}});
}

function stiSend(fields) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(Object.assign({type: "sti"}, fields)));
}

function showStiDialog() {
    const s = stiState;
    if (!s) return;
    const focused = document.activeElement;
    const setField = (id, v) => { const f = el(id); if (f && f !== focused && v !== undefined && v !== null && String(v) !== f.value) f.value = String(v); };
    setField("sti-speech-src", s.speech?.source);
    setField("sti-dba", s.speech?.dba);
    setField("sti-noise-src", s.noise?.source);
    setField("sti-file", s.noise?.file);
    setField("sti-file-ch", s.noise?.file_channel);
    setField("sti-time", s.measure_s);
    for (const [part, key, , editable] of STI_ROWS) {
        const arr = s[part]?.[key];
        for (let k = 0; k < STI_BANDS.length; ++k) {
            const v = Array.isArray(arr) ? arr[k] : null;
            const id = `sti-${part}-${key}-${k}`;
            if (editable) setField(id, typeof v === "number" ? v : "");
            else put(el(id), "textContent", typeof v === "number" ? v.toFixed(1) : "-");
        }
    }
    const st = s.status || {};
    const busy = Boolean(st.measuring);
    const prog = el("sti-progress");
    const text = busy ? `Measuring ${st.measuring === "file" ? "the recording" : st.measuring}: ` +
        `${stiNum(st.done_s, 1)} of ${stiNum(st.total_s, 1)} s` : (st.message || "");
    put(prog, "textContent", text);
    put(prog, "title", text);
    put(prog, "className", "small msg-line" + (!busy && st.message && !/measured\.$/.test(st.message) ? " status-warning" : ""));
    for (const b of ["sti-measure-noise", "sti-measure-speech", "sti-analyse"]) put(el(b), "disabled", busy);
    put(el("sti-cancel"), "disabled", !busy);
    const curve = s.speech?.source === "curve", file = s.noise?.source === "file";
    put(el("sti-dba"), "disabled", !curve);
    put(el("sti-file"), "disabled", !file);
    put(el("sti-file-ch"), "disabled", !file);
}

function stiOpen() {
    const dlg = el("sti-dialog");
    showStiDialog();
    if (!dlg.open) dlg.show();
    const panel = el("sti-panel").getBoundingClientRect(), r = dlg.getBoundingClientRect();
    dlg.style.left = Math.round(Math.max(8, Math.min(panel.left, window.innerWidth - r.width - 8))) + "px";
    dlg.style.top = Math.round(Math.max(8, Math.min(panel.top - r.height - 8, window.innerHeight - r.height - 8))) + "px";
}

stiBuildLevelRows();
el("sti-levels").addEventListener("click", stiOpen);
el("sti-close").addEventListener("click", () => el("sti-dialog").close());
el("sti-speech-src").addEventListener("change", e => stiSend({action: "settings", speech: {source: e.target.value}}));
el("sti-noise-src").addEventListener("change", e => stiSend({action: "settings", noise: {source: e.target.value}}));
el("sti-dba").addEventListener("change", e => {
    const v = parseFloat(e.target.value);
    if (Number.isFinite(v)) stiSend({action: "settings", speech: {dba: v}});
});
el("sti-file").addEventListener("change", e => stiSend({action: "settings", noise: {file: e.target.value.trim()}}));
el("sti-file-ch").addEventListener("change", e => stiSend({action: "settings", noise: {file_channel: e.target.value.trim()}}));
el("sti-time").addEventListener("change", e => {
    const v = parseFloat(e.target.value);
    if (Number.isFinite(v)) stiSend({action: "settings", measure_s: v});
});
el("sti-measure-noise").addEventListener("click", () => stiSend({action: "measure", what: "noise"}));
el("sti-measure-speech").addEventListener("click", () => stiSend({action: "measure", what: "speech"}));
el("sti-analyse").addEventListener("click", () => stiSend({action: "measure", what: "file"}));
el("sti-cancel").addEventListener("click", () => stiSend({action: "cancel"}));
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it (an Escape that a field or
// a dropdown used first does not).
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if (el("sti-dialog").open) el("sti-dialog").close();
});
el("sti-csv").addEventListener("click", () => {
    const r = stiShown();
    if (!r || !r.bands || !r.bands.length) return;
    const num = v => (typeof v === "number" && Number.isFinite(v) ? String(v) : "");
    const textCell = s => (!s ? "" : /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s);
    const mods = (r.mod_hz || []).map(f => f.toFixed(2));
    const cols = ["band", "centre_hz", "low_hz", "high_hz", "mti", "mti_response", "speech_db", "noise_db", "c_noise",
                  "c_aud", "inr_db", ...mods.map(f => "m_" + f + "_hz"), ...mods.map(f => "m_eff_" + f + "_hz"), "note"];
    const lines = r.bands.map(b => [b.label, num(b.centre_hz), num(b.low_hz), num(b.high_hz), num(b.mti),
        num(b.mti_response), num(b.speech_db), num(b.noise_db), num(b.c_noise), num(b.c_aud), num(b.inr_db),
        ...(b.m || []).map(num), ...(b.m_eff || []).map(num), textCell(b.note || "")].join(","));
    const head = [...CsvTime.header(CsvTime.now()), "# sti," + num(r.sti) + ",sti_response," + num(r.sti_response) +
        ",speech," + r.speech_source + ",noise," + r.noise_source + ",auditory_applied," + r.auditory_applied];
    const url = URL.createObjectURL(new Blob([[...head, cols.join(","), ...lines, ""].join("\r\n")], {type: "text/csv"}));
    downloadFile(url, fileStem("impulse", r.run) + "-sti.csv");
    setTimeout(() => URL.revokeObjectURL(url), 1000);
});
"""

edit("frontend/web/fra.html", [
    ('                <button id="fra-room-csv" type="button" hidden title="Saves the ISO 3382 room parameters per band of the measurement picked last, as CSV">Save room</button>\n',
     '                <button id="fra-room-csv" type="button" hidden title="Saves the ISO 3382 room parameters per band of the measurement picked last, as CSV">Save room</button>\n'
     '                <button id="fra-sti-csv" type="button" hidden title="Saves the speech transmission index of the measurement picked last, per octave, as CSV">Save STI</button>\n'),
    ('                <canvas id="fra-room-decay" aria-label="Schroeder decay curve against time"></canvas>\n            </div>\n        </div>\n',
     '                <canvas id="fra-room-decay" aria-label="Schroeder decay curve against time"></canvas>\n            </div>\n        </div>\n' + HTML_PANEL),
    ('</main>\n', '</main>\n' + HTML_DIALOG),
])

edit("frontend/web/fra.css", [
    (".panel.minimized canvas, .panel.minimized .fra-room-body, .panel.minimized #fra-room-note, .panel.minimized #fra-dist-note { display: none; }",
     ".panel.minimized canvas, .panel.minimized .fra-room-body, .panel.minimized #fra-room-note, .panel.minimized #fra-dist-note { display: none; }\n"
     ".panel.minimized #fra-sti-note, .panel.minimized #fra-sti-value { display: none; }"),
    ("#fra-room-decay { flex: none; height: 170px; width: 100%; }",
     "#fra-room-decay { flex: none; height: 170px; width: 100%; }\n"
     "/* Speech intelligibility (interfaces.md, Section 13.6): the index on its own line, the octaves' table, the transfer\n"
     "   plot; the Levels dialog's table of seven levels per source. */\n"
     ".fra-sti-value { margin: 2px 0; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n"
     "#fra-sti-mtf { flex: none; height: 170px; width: 100%; }\n"
     ".fra-sti-levels input { width: 6ch; }\n"
     ".fra-sti-levels th { text-align: left; white-space: nowrap; }"),
])

edit("frontend/web/fra.js", [
    ("let roomResult = null;      // the newest fra_room (interfaces.md, Section 13.4); shown with the impulse of its run\n",
     "let roomResult = null;      // the newest fra_room (interfaces.md, Section 13.4); shown with the impulse of its run\n"
     "let stiResult = null;       // the newest fra_sti (interfaces.md, Section 13.6); shown with the impulse of its run\n"
     "let stiState = null;        // the state's \"sti\": the levels' settings and the measurement's status\n"),
    ('const roomPlot = new Plot(el("room-decay"), 18, () => requestDraw.now("room"), {boxedAxes: true});\n',
     'const roomPlot = new Plot(el("room-decay"), 18, () => requestDraw.now("room"), {boxedAxes: true});\n'
     'const stiPlot = new Plot(el("sti-mtf"), 18, () => requestDraw.now("sti"), {boxedAxes: true});\n'),
    ('const requestDraw = ScmDisplay.scheduler([...RESPONSE_PLOTS, "impulse", "room", "polar"], due => {\n    if (due.has("room")) drawRoomDecay();\n',
     'const requestDraw = ScmDisplay.scheduler([...RESPONSE_PLOTS, "impulse", "room", "sti", "polar"], due => {\n    if (due.has("room")) drawRoomDecay();\n    if (due.has("sti")) drawSti();\n'),
    ('const FOLDABLE = ["coherence", "snr", "distortion", "room"];', 'const FOLDABLE = ["coherence", "snr", "distortion", "room", "sti"];'),
    ('        if (v === "room") requestDraw("room");\n', '        if (v === "room" || v === "sti") requestDraw(v);\n'),
    ("    showUnitsNote(unitsNote(gainScale(data), data));\n    requestDraw([...RESPONSE_PLOTS, \"impulse\", \"polar\"]);\n    showRoom();\n}\n",
     "    showUnitsNote(unitsNote(gainScale(data), data));\n    requestDraw([...RESPONSE_PLOTS, \"impulse\", \"polar\"]);\n    showRoom();\n    showSti();\n}\n"),
    ("                impulse = impulseSamples = gatedResult = steppedResult = loadingImpulse = sweepHarmonics = roomResult = null;\n",
     "                impulse = impulseSamples = gatedResult = steppedResult = loadingImpulse = sweepHarmonics = roomResult = null;\n"
     "                stiResult = null;\n"),
    ("            followSettings(m.fra_settings);  // before the rows are laid out, which read the method and the mode\n",
     "            followSettings(m.fra_settings);  // before the rows are laid out, which read the method and the mode\n"
     "            stiState = m.sti || null;\n"
     "            showStiDialog();\n"),
    ('        else if (m.type === "fra_room") {\n            roomResult = m;\n            displayResult();\n        }\n',
     '        else if (m.type === "fra_room") {\n            roomResult = m;\n            displayResult();\n        }\n'
     '        else if (m.type === "fra_sti") {\n            stiResult = m;\n            displayResult();\n        }\n'),
    ('    put(el("room-csv"), "hidden", !(roomNow && roomNow.bands && roomNow.bands.length));\n',
     '    put(el("room-csv"), "hidden", !(roomNow && roomNow.bands && roomNow.bands.length));\n'
     '    const stiNow = stiShown();\n    put(el("sti-csv"), "hidden", !(stiNow && stiNow.bands && stiNow.bands.length));\n'),
    ('el("room-band").addEventListener("change", () => { roomCursor = null; showRoom(); });\n',
     JS_SECTION + '\nel("room-band").addEventListener("change", () => { roomCursor = null; showRoom(); });\n'),
])
