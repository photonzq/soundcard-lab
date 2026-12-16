// The input's controls on the main page (notes/framework/interfaces.md, Section 28.7): the total gain and the
// microphone in use in the Input fold, and the non-modal dialog that lists the gains acting on the input with their
// kinds, offers the analog and unknown ones, chooses PipeWire's microphone and the channel mapping. The state's
// input_controls (Section 28.6) feeds it; its controls send {"type": "input_controls", "action": ...}. Loaded after
// app.js, whose $, send, esc and state it uses; app.js's showState calls showInputControls with every state.
"use strict";

// The outside sources' lines in the dialog, in the contract's order, with the words used when a source gives no message.
const IC_SOURCES = [["pipewire", "PipeWire's tools"], ["codec", "The codec's description"], ["mixer", "The card's mixer"]];
const IC_QUIET = ["ok", "not_used"];  // the statuses that show no line
let icState = null;       // the state's input_controls as last received
let icMessage = null;     // the state message that brought it, for its reply's origin (replies.js)
let icTableShown = null;  // the table's markup as last written (rebuilt only when it changes)
let icRouteKey = null;    // the microphone list as last written

// A gain as the page writes it: one decimal and its sign, "+36.0 dB", "0.0 dB", "-12.0 dB"; "-" when not known
// (interfaces.md, Section 9: a missing value is the hyphen-minus).
function icDb(v) {
    if (v === null || v === undefined || !isFinite(v)) return "-";
    const r = Math.round(v * 10) / 10;
    return (r > 0 ? "+" : "") + (r === 0 ? "0.0" : r.toFixed(1)) + " dB";
}

// The setting cell of one control: a choice of positions or a number for a writable analog or unknown control, words
// for the others.
function icSetting(c, mode) {
    if (c.kind === "digital") {
        if (c.place === "endpoint" && !c.in_path) return "bypassed in Exclusive mode";  // the mode's name (MAIN-19)
        if (c.set_by_engine && Number.isFinite(c.value_db) && Math.abs(c.value_db) < 0.05) return "kept at 0 dB";
        if (c.set_by_engine) return "nearest available step";
        return "0 dB not confirmed";
    }
    if (!c.writable) return c.place === "card" && mode === "pipewire" ? "set by PipeWire" : "-";
    const name = esc(c.name);
    if (c.steps && c.steps.length) {
        const known = c.value_step !== null && c.value_step !== undefined;
        const opts = (known ? "" : '<option value="" selected disabled>-</option>') +
            c.steps.map((s, k) => `<option value="${s}"${k === c.value_step ? " selected" : ""}>${icDb(s)}</option>`).join("");
        return `<select data-ic="${c.index}" aria-label="${name}">${opts}</select>`;
    }
    const lim = (c.min_db !== null && c.min_db !== undefined ? ` min="${c.min_db}"` : "") +
                (c.max_db !== null && c.max_db !== undefined ? ` max="${c.max_db}"` : "");
    const val = c.value_db !== null && c.value_db !== undefined ? ` value="${Math.round(c.value_db * 10) / 10}"` : "";
    return `<input type="number" id="ic-num-${c.index}" class="ic-num" data-ic-num="${c.index}"${lim} step="0.5"${val} ` +
           `aria-label="${name} in dB"> dB <button type="button" data-ic-set="${c.index}">Set</button>`;
}

function icTableHtml(ic) {
    const list = ic ? ic.controls || [] : [];
    if (!list.length) return "<tr><td>No controls are listed.</td></tr>";
    return '<tr><th>Control</th><th>Kind</th><th class="num">Value</th><th>Setting</th></tr>' + list.map(c =>
        `<tr><td>${c.place === "pipewire" ? "<strong>Combined route gain</strong> (PipeWire)" : esc(c.name)}${c.in_path ? "" : ' <span class="small">(not on the microphone in use)</span>'}</td>` +
        `<td title="${esc(c.where || "")}">${c.place === "pipewire" ? "combined" : esc(c.kind)}</td><td class="num">${icDb(c.value_db)}</td>` +
        `<td>${icSetting(c, ic.mode)}</td></tr>`).join("");
}

// A source's entry; the contract lists one for each of the three parts (an array with "part", or keyed by the part).
function icSource(ic, part) {
    if (!ic || !ic.sources) return null;
    return Array.isArray(ic.sources) ? ic.sources.find(s => s.part === part) || null : ic.sources[part] || null;
}

// Share one line for quiet diagnostics. Keep the active editor intact during state updates.
function icShowDialog(ic) {
    for (const [part, label] of IC_SOURCES) {
        const el = $("ic-src-" + part), s = icSource(ic, part);
        const shown = !!s && !IC_QUIET.includes(s.status);
        const text = shown ? s.message || `${label}: ${String(s.status).replace(/_/g, " ")}.` : "";
        if (el.textContent !== text) el.textContent = text;
        el.style.visibility = shown ? "visible" : "hidden";
        el.title = shown && s.tool ? s.tool : "";
    }
    const digital = $("ic-digital");
    if (digital) {
        const stages = (ic?.controls || []).filter(c => c.in_path && c.place !== "pipewire");
        const known = stages.filter(c => c.kind === "digital");
        const unknown = stages.some(c => c.kind === "unknown");
        const off = known.some(c => Number.isFinite(c.value_db) && Math.abs(c.value_db) >= 0.05);
        const verified = known.length && known.every(c => c.set_by_engine && Number.isFinite(c.value_db));
        // a space first: the sentence follows the bubble's last sentence on the same line (index.html, ic-kinds)
        digital.textContent = " " + (off ? "Digital gain differs from 0 dB." :
            verified ? "Known digital stages verified at 0 dB." : "Digital gain unverified.") +
            (unknown ? " Some active stages are unclassified." : "");
        digital.className = off ? "status-warning" : "";
        const info = $("ic-kinds");
        if (typeof info.showPopover !== "function") $("ic-kinds-i").title = info.innerText;
    }
    const table = $("ic-table"), html = icTableHtml(ic), a = document.activeElement;
    const busy = !!a && table.contains(a) && (a.tagName === "SELECT" || a.tagName === "INPUT");
    if (html !== icTableShown && !busy) {
        table.innerHTML = html;
        icTableShown = html;
    }
    // The microphone: a choice among PipeWire's routes in shared mode, the microphone in use in words otherwise.
    const sel = $("ic-route"), routes = ic && ic.mode === "pipewire" ? ic.routes || [] : [];
    sel.hidden = !routes.length;
    $("ic-mic").hidden = !!routes.length;
    $("ic-mic").textContent = ic && ic.microphone ? ic.microphone : "-";
    if (routes.length && document.activeElement !== sel) {
        const key = JSON.stringify(routes.map(r => [r.name, r.description, r.available]));
        if (key !== icRouteKey) {
            sel.innerHTML = "";
            for (const r of routes) {
                const o = new Option((r.description || r.name) + (r.available === "no" ? " (not available)" : ""), r.name);
                o.disabled = r.available === "no";
                sel.add(o);
            }
            icRouteKey = key;
        }
        const active = routes.find(r => r.active);
        if (active) sel.value = active.name;
    }
    if (!routes.length) icRouteKey = null;
    const ch = $("ic-channels");
    ch.disabled = !ic;
    if (ic && ic.channel_map && document.activeElement !== ch) ch.value = ic.channel_map;
    $("ic-refresh").disabled = !ic;
    // the reply to this page's own request only (replies.js), and only a refusal or a warning (Section 8.3)
    const reply = ic && ScmReplies.mine(icMessage, "input_controls.message") ? ic.message || "" : "";
    const kind = icReplyKind(reply);
    $("ic-reply").textContent = kind ? reply : "";
    $("ic-reply").title = $("ic-reply").textContent;
    $("ic-reply").className = "small ic-reply" + (kind ? " status-" + kind : "");
}

// What a reply to the dialog's requests is (the gateway's input_controls.cpp, outcome and do_*; the engine's replies to
// codes 67 to 69 and 75): "error" for a refusal ("Setting control 2 (Mic Boost) to 30 dB was refused: …", "… was not
// done: …", "The gain was not set: …", "The microphone was not chosen: …", "The channels were not set: …", "The request
// was not sent: …"), "warning" for "kept; the input is not stereo", null for a plain confirmation ("control set",
// "microphone chosen", "channels mapped", "input controls listed", "The input's controls were listed again."), which is
// not shown.
function icReplyKind(text) {
    const t = text || "";
    if (!t) return null;
    if (/^kept;/.test(t)) return "warning";
    if (/\bnot (done|set|chosen|sent)\b|refused|failed/i.test(t)) return "error";
    return null;
}

function showInputControls(m) {
    const ic = m.input_controls || null;
    icState = ic;
    icMessage = m;
    const gain = ic ? (ic.total_db !== null && ic.total_db !== undefined ? "Gain " + icDb(ic.total_db) : "Gain: not known") : "";
    // written only when changed: this runs at every state
    const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
    put($("ic-line"), ic ? gain + (ic.microphone ? ", " + ic.microphone : "") : "Gain: not reported");
    put($("ic-summary"), ic && ic.total_db !== null && ic.total_db !== undefined ? ", gain " + icDb(ic.total_db) : "");
    if ($("ic-open").disabled !== !ic) $("ic-open").disabled = !ic;
    if ($("ic-dialog").open) icShowDialog(ic);
}

// Opened with show(), never as a modal dialog: the plots and the panels stay in use. It floats left of the side panel,
// level with the Input panel, and stays inside the window.
function icOpen() {
    const dlg = $("ic-dialog");
    icTableShown = null;
    icShowDialog(icState);
    if (!dlg.open) dlg.show();
    const panel = $("in-panel").getBoundingClientRect(), r = dlg.getBoundingClientRect();
    dlg.style.left = Math.round(Math.max(8, panel.left - r.width - 12)) + "px";
    dlg.style.top = Math.round(Math.max(8, Math.min(panel.top, window.innerHeight - r.height - 8))) + "px";
}

const icSend = fields => send(Object.assign({type: "input_controls"}, fields));

function icSetFromField(i) {
    const db = parseFloat($("ic-num-" + i).value);
    if (isFinite(db)) icSend({action: "set", index: i, db});
}

$("ic-open").addEventListener("click", icOpen);
$("ic-close").addEventListener("click", () => $("ic-dialog").close());
$("ic-refresh").addEventListener("click", () => icSend({action: "refresh"}));
$("ic-route").addEventListener("change", () => icSend({action: "route", name: $("ic-route").value}));
$("ic-channels").addEventListener("change", () => icSend({action: "channels", map: $("ic-channels").value}));
// The table is rewritten as a whole, so its lists, fields and buttons are handled where they sit.
$("ic-table").addEventListener("change", e => {
    const el = e.target;
    if (!el || !el.dataset || el.dataset.ic === undefined) return;
    const db = parseFloat(el.value);
    if (isFinite(db)) icSend({action: "set", index: parseInt(el.dataset.ic, 10), db});
});
$("ic-table").addEventListener("click", e => {
    const el = e.target;
    if (el && el.dataset && el.dataset.icSet !== undefined) icSetFromField(parseInt(el.dataset.icSet, 10));
});
$("ic-table").addEventListener("keydown", e => {
    const el = e.target;
    if (e.key === "Enter" && el && el.dataset && el.dataset.icNum !== undefined) icSetFromField(parseInt(el.dataset.icNum, 10));
});
// A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it, as on the generator page.
// An Escape that closes a dropdown list or that a field used first does not.
document.addEventListener("keydown", e => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if ($("ic-dialog").open) $("ic-dialog").close();
});
if (state) showInputControls(state);  // a state that came while this file loaded
