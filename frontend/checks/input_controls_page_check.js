// Checks the main page's line and dialog of the input's controls (web/inputcontrols.js; notes/framework/interfaces.md,
// Section 28.7). The markup of index.html: the line, the button, the non-modal dialog and its parts. The script, run in
// Node against stand-in elements and fed stand-in states (a card opened directly, PipeWire's shared input, no
// mapping): the total gain in the line and the fold's summary, the table's rows and their setting cells, the outside
// sources' lines shown and hidden with their room kept, the microphones offered, the messages that the lists, Set,
// the microphone, the channels and Refresh send, a table or a list not rebuilt while the user is in it, and the dialog
// opened with show() and shut by Close and Escape. No browser, gateway or engine is used.
//
//     node frontend/checks/input_controls_page_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const WEB = path.join(__dirname, "..", "web");
const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
const yes = b => (b ? 1 : 0);

// ---- the markup ---------------------------------------------------------------------------------------------------
const html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
const css = ["style.css", "index.css"].map(f => fs.readFileSync(path.join(WEB, f), "utf8")).join("\n");
const src = fs.readFileSync(path.join(WEB, "inputcontrols.js"), "utf8");
const attrsOf = text => Object.fromEntries([...text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)].map(m => [m[1], m[2] ?? true]));
const tagOf = id => {
    const m = new RegExp(`<(\\w+)\\b([^>]*\\bid="${id}"[^>]*)>`).exec(html);
    return m ? Object.assign(attrsOf(m[2]), {tag: m[1]}) : null;
};
console.log("markup");
const IDS = ["ic-line", "ic-open", "ic-summary", "ic-dialog", "ic-src-pipewire", "ic-src-codec", "ic-src-mixer", "ic-table",
             "ic-route", "ic-mic", "ic-channels", "ic-reply", "ic-refresh", "ic-close", "ic-kinds", "ic-kinds-i"];
const missing = IDS.filter(id => !tagOf(id));
check(`the ids of Section 28.7 in index.html${missing.length ? " (missing " + missing.join(", ") + ")" : ""}`, missing.length, 0, 0);
const fold = html.slice(html.indexOf('<details id="proc-fold">'), html.indexOf("</details>", html.indexOf('<details id="proc-fold">')));
check("the line and the button sit in the Input fold (1 yes)", yes(fold.includes('id="ic-line"') && fold.includes('id="ic-open"')), 1, 0);
const summary = /<summary>([\s\S]*?)<\/summary>/.exec(fold)[1];
check("the fold's summary keeps proc-summary and adds ic-summary (1 yes)",
      yes(summary.includes('id="proc-summary"') && summary.includes('id="ic-summary"')), 1, 0);
check('the button reads "Gain and microphone…" (1 yes)', yes(/id="ic-open"[^>]*>Gain and microphone&hellip;</.test(html)), 1, 0);
const dlgTag = tagOf("ic-dialog") || {};
check("ic-dialog is a dialog of class floating (1 yes)",
      yes(dlgTag.tag === "dialog" && String(dlgTag.class).split(" ").includes("floating")), 1, 0);
check("ic-dialog is labelled by an element of the page (1 yes)", yes(!!dlgTag["aria-labelledby"] && !!tagOf(dlgTag["aria-labelledby"])), 1, 0);
check("the dialog's information icon names its bubble, popover manual (1 yes)",
      yes((tagOf("ic-kinds-i") || {})["data-info"] === "ic-kinds" && (tagOf("ic-kinds") || {}).popover === "manual"), 1, 0);
const bubble = /id="ic-kinds"[^>]*>([\s\S]*?)<\/span>/.exec(html);  // the kinds in the words of the Kind column
check("the bubble explains analog, digital, unknown and PipeWire's part in plain text (1 yes)",
      yes(!!bubble && /analog/i.test(bubble[1]) && /digital/i.test(bubble[1]) && /0 dB/.test(bubble[1]) &&
          /unknown/i.test(bubble[1]) && /PipeWire/.test(bubble[1]) && !/<math/.test(bubble[1])), 1, 0);
check("the source lines and the reply carry no hidden attribute (count)",
      ["ic-src-pipewire", "ic-src-codec", "ic-src-mixer", "ic-reply"].filter(id => (tagOf(id) || {}).hidden).length, 0, 0);
check("the stylesheets never put them out of the layout (display: none on .ic-sources, #ic-src-*, .ic-reply; count)",
      [...css.matchAll(/([^{}]*)\{([^}]*)\}/g)].filter(m => /ic-src|ic-sources|ic-reply/.test(m[1]) && /display:\s*none/.test(m[2])).length, 0, 0);
check("the stylesheets reserve their room (a fixed height for .ic-sources, a min-height for .ic-reply; 1 yes)",
      yes(/\.ic-sources\s*\{[^}]*\bheight:\s*\d+px/.test(css) && /\.ic-reply\s*\{[^}]*min-height/.test(css)), 1, 0);
check("the script never opens the dialog as a modal one (showModal calls, count)", (src.match(/showModal\s*\(/g) || []).length, 0, 0);
const order = ["app.js", "inputcontrols.js"].map(f => html.indexOf(`<script src="/static/${f}">`));
check("index.html loads inputcontrols.js after app.js (1 yes)", yes(order[0] >= 0 && order[1] > order[0]), 1, 0);
const chOpts = [...html.matchAll(/<option value="(\w+)"[^>]*>([^<]*)</g)].filter(m => ["LR", "LL", "RR", "RL"].includes(m[1]));
check('the channel choices LR "In 1 left, In 2 right", LL, RR, RL "In 1 right, In 2 left" (1 yes)',
      yes(chOpts.map(m => m[1]).join() === "LR,LL,RR,RL" && chOpts[0][2] === "In 1 left, In 2 right" &&
          chOpts[1][2] === "Both from left" && chOpts[2][2] === "Both from right" && chOpts[3][2] === "In 1 right, In 2 left"), 1, 0);

// ---- stand-ins -----------------------------------------------------------------------------------------------------
const elements = {};
let writes = {};  // innerHTML writes per element
function element(id, props) {
    const listeners = {};
    const el = Object.assign({id, tagName: "DIV", value: "", textContent: "", hidden: false, disabled: false, style: {},
        className: "", title: "", dataset: {}, options: [], open: false, opened: [],
        add(o) { this.options.push(o); if (this.options.length === 1) this.value = o.value; },
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        fire(t, ev) { (listeners[t] || []).forEach(fn => fn(Object.assign({target: this}, ev || {}))); },
        contains(t) { return t === this || !!(t && t.inside === this.id); },
        getBoundingClientRect: () => ({left: 940, top: 60, width: 320, height: 300, right: 1260, bottom: 360}),
        show() { this.open = true; this.opened.push("show"); },
        showModal() { this.open = true; this.opened.push("showModal"); },
        close() { this.open = false; }}, props);
    Object.defineProperty(el, "innerHTML", {
        get() { return this._html || ""; },
        set(v) { this._html = v; writes[id] = (writes[id] || 0) + 1; if (v === "") this.options = []; },
    });
    elements[id] = el;
    return el;
}
for (const id of IDS) {
    const t = tagOf(id) || {};
    element(id, {tagName: String(t.tag || "div").toUpperCase(), hidden: !!t.hidden, disabled: !!t.disabled});
}
elements["ic-channels"].value = "LR";
elements["ic-dialog"].getBoundingClientRect = () => ({left: 0, top: 0, width: 600, height: 400});
element("in-panel").getBoundingClientRect = () => ({left: 940, top: 60, width: 320, height: 300});

const sent = [];
const docListeners = {};
const appSrc = fs.readFileSync(path.join(WEB, "app.js"), "utf8");
const escSrc = /function esc\(t\) \{[\s\S]*?\n\}/.exec(appSrc)[0];  // the page's own escaping, from app.js
const sandbox = {
    console, Math, JSON, Object, Array, String, Number, parseFloat, parseInt, isFinite,
    window: {innerHeight: 720, innerWidth: 1280},
    document: {
        getElementById: id => elements[id] || element(id),
        activeElement: null,
        addEventListener(t, fn) { (docListeners[t] = docListeners[t] || []).push(fn); },
    },
    Option: function (text, value) { this.text = text; this.value = value; this.disabled = false; },
    send: m => sent.push(JSON.parse(JSON.stringify(m))),
    state: null,
};
vm.createContext(sandbox);
vm.runInContext("const $ = id => document.getElementById(id);\n" + escSrc, sandbox);
vm.runInContext(fs.readFileSync(path.join(WEB, "replies.js"), "utf8"), sandbox, {filename: "replies.js"});  // as index.html
vm.runInContext(src, sandbox, {filename: "inputcontrols.js"});
const E = elements;
const show = ic => sandbox.showInputControls({input_controls: ic});
const last = () => sent[sent.length - 1] || {};
const keydown = ev => (docListeners.keydown || []).forEach(fn => fn(Object.assign({defaultPrevented: false}, ev)));

// The table's markup read back: rows of cells, each cell's text (tags removed) and markup.
function rows() {
    return [...E["ic-table"].innerHTML.matchAll(/<tr>([\s\S]*?)<\/tr>/g)].map(r =>
        [...r[1].matchAll(/<t[dh]\b[^>]*>([\s\S]*?)<\/t[dh]>/g)].map(c => ({html: c[1], text: c[1].replace(/<[^>]*>/g, "")})));
}
function selectIn(cell) {
    const m = /<select\b([^>]*)>([\s\S]*?)<\/select>/.exec(cell.html);
    if (!m) return null;
    const opts = [...m[2].matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)</g)].map(o => ({value: o[1], selected: / selected/.test(o[2]), text: o[3]}));
    return {attrs: attrsOf(m[1]), opts};
}
const inputIn = cell => { const m = /<input\b([^>]*)>/.exec(cell.html); return m ? attrsOf(m[1]) : null; };
const buttonIn = cell => { const m = /<button\b([^>]*)>([^<]*)</.exec(cell.html); return m ? Object.assign(attrsOf(m[1]), {text: m[2]}) : null; };
const dataset = a => Object.fromEntries(Object.keys(a).filter(k => k.startsWith("data-"))
    .map(k => [k.slice(5).replace(/-(\w)/g, (_, ch) => ch.toUpperCase()), a[k]]));
const num = i => sandbox.document.getElementById("ic-num-" + i);  // the number field the table's markup makes
const kept = id => E[id].style.display !== "none" && !E[id].hidden;

// ---- a card opened directly -----------------------------------------------------------------------------------------
const sourcesOk = [{part: "pipewire", status: "not_used", tool: "", message: ""},
                   {part: "codec", status: "ok", tool: "", message: ""},
                   {part: "mixer", status: "ok", tool: "", message: ""}];
const cardState = () => ({mode: "card", card: "hw:CARD=PCH", microphone: "Microphone", channel_map: "LR",
    base_volume: null, route_volume: null, updates: 3, total_db: 20, message: "",
    controls: [
        {index: 0, name: "Mic Boost", kind: "analog", place: "card", writable: true, in_path: true, set_by_engine: false,
         min_db: 0, max_db: 30, value_db: 20, steps: [0, 10, 20, 30], value_step: 2, where: "node 0x18, Pin Complex, Conn = Jack"},
        {index: 1, name: "Capture", kind: "digital", place: "card", writable: true, in_path: true, set_by_engine: true,
         min_db: -17.25, max_db: 30, value_db: 0, steps: [-17.25, 0, 30], value_step: 1, where: "node 0x08, Audio Input"},
        {index: 2, name: "Internal Mic Boost", kind: "unknown", place: "card", writable: true, in_path: false, set_by_engine: false,
         min_db: -10, max_db: 36, value_db: 12, steps: [], value_step: null, where: "no codec description"},
        {index: 3, name: "Front Mic", kind: "analog", place: "card", writable: false, in_path: true, set_by_engine: false,
         min_db: null, max_db: null, value_db: null, steps: [], value_step: null, where: "node 0x19"}],
    routes: [], sources: sourcesOk.map(s => Object.assign({}, s))});

console.log("a card opened directly");
let ic = cardState();
show(ic);
check('the line reads "Gain +20.0 dB, Microphone" (1 yes)', yes(E["ic-line"].textContent === "Gain +20.0 dB, Microphone"), 1, 0);
check('the summary adds ", gain +20.0 dB" (1 yes)', yes(E["ic-summary"].textContent === ", gain +20.0 dB"), 1, 0);
check("the button is enabled (1 yes)", yes(!E["ic-open"].disabled), 1, 0);
check("while the dialog is closed the table is not written (writes)", writes["ic-table"] || 0, 0, 0);
E["ic-open"].fire("click");
check("the button opens the dialog (1 open)", yes(E["ic-dialog"].open), 1, 0);
check("opened with show(), never showModal() (1 yes)", yes(E["ic-dialog"].opened.join() === "show"), 1, 0);
check("placed left of the side panel: left 940 - 600 - 12 = 328 px", parseFloat(E["ic-dialog"].style.left), 328, 0);
check("level with the Input panel: top 60 px", parseFloat(E["ic-dialog"].style.top), 60, 0);
let R = rows();
check("the table: a heading and one row per control (rows)", R.length, 5, 0);
check("heading Control, Kind, Value, Setting (1 yes)", yes(R[0].map(c => c.text).join() === "Control,Kind,Value,Setting"), 1, 0);
check('row 1: Mic Boost, analog, "+20.0 dB" (1 yes)',
      yes(R[1][0].text === "Mic Boost" && R[1][1].text === "analog" && R[1][2].text === "+20.0 dB"), 1, 0);
let s1 = selectIn(R[1][3]);
check("row 1: a writable analog control with steps offers a list of its 4 positions (options)", s1 ? s1.opts.length : -1, 4, 0);
check('row 1: the positions read "0.0 dB", "+10.0 dB", "+20.0 dB", "+30.0 dB" (1 yes)',
      yes(!!s1 && s1.opts.map(o => o.text).join() === "0.0 dB,+10.0 dB,+20.0 dB,+30.0 dB"), 1, 0);
check("row 1: the position in use (value_step 2, +20 dB) selected (selected option's dB)",
      s1 ? parseFloat((s1.opts.find(o => o.selected) || {value: NaN}).value) : NaN, 20, 0);
check('row 2: the digital control reads "kept at 0 dB", value "0.0 dB", no list (1 yes)',
      yes(R[2][3].text === "kept at 0 dB" && R[2][2].text === "0.0 dB" && !selectIn(R[2][3]) && !inputIn(R[2][3])), 1, 0);
const in3 = inputIn(R[3][3]), b3 = buttonIn(R[3][3]);
check("row 3: an unknown control without steps: a number field, min -10, max 36, step 0.5, value 12 (1 yes)",
      yes(!!in3 && in3.type === "number" && in3.min === "-10" && in3.max === "36" && in3.step === "0.5" && in3.value === "12"), 1, 0);
check("row 3: with a Set button (1 yes)", yes(!!b3 && b3.text === "Set"), 1, 0);
check('row 3: not on the microphone in use, so noted "(not on the microphone in use)" (1 yes)',
      yes(R[3][0].text === "Internal Mic Boost (not on the microphone in use)"), 1, 0);
check('row 1: on the microphone in use, no note (1 yes)', yes(!/not on the microphone/.test(R[1][0].text)), 1, 0);
check('row 4: not writable in card mode: setting "-", value "-" (1 yes)',
      yes(R[4][3].text === "-" && R[4][2].text === "-"), 1, 0);
check("the sources ok or not used: the three lines empty (characters)",
      E["ic-src-pipewire"].textContent.length + E["ic-src-codec"].textContent.length + E["ic-src-mixer"].textContent.length, 0, 0);
check("the empty lines keep their room: visibility hidden, never hidden or display none (1 yes)",
      yes(["pipewire", "codec", "mixer"].every(p => E["ic-src-" + p].style.visibility === "hidden" && kept("ic-src-" + p))), 1, 0);
check("card mode: the microphone as text, no list (1 yes)",
      yes(E["ic-route"].hidden && !E["ic-mic"].hidden && E["ic-mic"].textContent === "Microphone"), 1, 0);
check("the channels follow the state (LR) (1 yes)", yes(E["ic-channels"].value === "LR"), 1, 0);
check("the reply empty, its room kept (1 yes)", yes(E["ic-reply"].textContent === "" && kept("ic-reply")), 1, 0);

// the messages
const target = (a, value) => ({tagName: "SELECT", dataset: dataset(a), value});
E["ic-table"].fire("change", {target: target(s1.attrs, s1.opts[3].value)});
let mm = last();
check('choosing +30 dB in row 1 sends {"type":"input_controls","action":"set","index":0,"db":30} (1 yes)',
      yes(mm.type === "input_controls" && mm.action === "set" && mm.index === 0 && mm.db === 30 && Object.keys(mm).length === 4), 1, 0);
let n = sent.length;
num(2).value = "15.5";
E["ic-table"].fire("click", {target: {tagName: "BUTTON", dataset: dataset(b3)}});
mm = last();
check("Set in row 3 with 15.5 typed sends set, index 2, db 15.5 (1 yes)",
      yes(sent.length === n + 1 && mm.action === "set" && mm.index === 2 && mm.db === 15.5), 1, 0);
num(2).value = "-4";
E["ic-table"].fire("keydown", {key: "Enter", target: {tagName: "INPUT", dataset: dataset(in3)}});
mm = last();
check("Enter in row 3's field with -4 typed sends set, index 2, db -4 (1 yes)", yes(mm.action === "set" && mm.index === 2 && mm.db === -4), 1, 0);
n = sent.length;
num(2).value = "";
E["ic-table"].fire("click", {target: {tagName: "BUTTON", dataset: dataset(b3)}});
check("Set with the field empty sends nothing (messages)", sent.length - n, 0, 0);
E["ic-table"].fire("change", {target: {tagName: "INPUT", dataset: dataset(in3), value: "3"}});
check("a change of the number field alone sends nothing (messages)", sent.length - n, 0, 0);
E["ic-channels"].value = "RL";
E["ic-channels"].fire("change");
mm = last();
check('the channels swapped send {"type":"input_controls","action":"channels","map":"RL"} (1 yes)',
      yes(mm.type === "input_controls" && mm.action === "channels" && mm.map === "RL"), 1, 0);
E["ic-refresh"].fire("click");
mm = last();
check('Refresh sends {"type":"input_controls","action":"refresh"} (1 yes)',
      yes(mm.type === "input_controls" && mm.action === "refresh" && Object.keys(mm).length === 2), 1, 0);
check("the channels list, which the user just left on RL, follows the state again once not in use: back to LR (1 yes)",
      yes((show(ic), E["ic-channels"].value === "LR")), 1, 0);

// rebuilt only when changed, and not while the user is in one of its lists or fields
let w = writes["ic-table"];
show(cardState());
check("the same state again: the table is not rewritten (writes)", writes["ic-table"] - w, 0, 0);
ic = cardState(); ic.controls[0].value_step = 3; ic.controls[0].value_db = 30; ic.total_db = 30;
sandbox.document.activeElement = {tagName: "SELECT", inside: "ic-table"};
show(ic);
check("a new value while a list in the table has the focus: the table is not rewritten (writes)", writes["ic-table"] - w, 0, 0);
check("the line follows meanwhile: \"Gain +30.0 dB, Microphone\" (1 yes)", yes(E["ic-line"].textContent === "Gain +30.0 dB, Microphone"), 1, 0);
sandbox.document.activeElement = {tagName: "INPUT", inside: "ic-table"};
show(ic);
check("nor while a number field in the table has the focus (writes)", writes["ic-table"] - w, 0, 0);
sandbox.document.activeElement = null;
show(ic);
check("the focus gone: the table is rewritten once (writes)", writes["ic-table"] - w, 1, 0);
s1 = selectIn(rows()[1][3]);
check("row 1 then has +30 dB selected (dB)", parseFloat((s1.opts.find(o => o.selected) || {value: NaN}).value), 30, 0);
sandbox.document.activeElement = E["ic-channels"];
ic.channel_map = "RR";
show(ic);
check("the channels list is not set while it has the focus (1 = still LR)", yes(E["ic-channels"].value === "LR"), 1, 0);
sandbox.document.activeElement = null;
show(ic);
check("and set once it has not (1 = RR)", yes(E["ic-channels"].value === "RR"), 1, 0);
// The dialog's reply (interfaces.md, Section 8.3; ui_audit.md, decision 4): only a refusal, in the error colour, or a
// warning, in the caution colour; a plain confirmation such as "control set" leaves the line empty, its room kept.
ic.message = "control set";
show(ic);
check('the plain confirmation "control set" is not shown, the line kept (1 yes)',
      yes(E["ic-reply"].textContent === "" && kept("ic-reply")), 1, 0);
ic.message = "not set, see the status";
show(ic);
check("a refusal shown, in the error colour (1 yes)",
      yes(E["ic-reply"].textContent === "not set, see the status" && /status-error/.test(E["ic-reply"].className)), 1, 0);
const REF = 'Setting control 1 (Mic Boost) to 30 dB was refused: the control cannot be set in this mode (the engine\'s ' +
    'reply: "not writable in this mode").';
ic.message = REF;
show(ic);
check("the gateway's refusal of a gain: shown, error colour (1 yes)",
      yes(E["ic-reply"].textContent === REF && /status-error/.test(E["ic-reply"].className)), 1, 0);
ic.message = "kept; the input is not stereo";
show(ic);
check('"kept; the input is not stereo": a warning, in the caution colour (1 yes)',
      yes(E["ic-reply"].textContent === ic.message && /status-warning/.test(E["ic-reply"].className)), 1, 0);
ic.message = "The channels were set to RR.";
show(ic);
check('the plain "The channels were set to RR.": not shown (1 yes)', yes(E["ic-reply"].textContent === ""), 1, 0);
// Replies by origin (replies.js): the reply shows only when the state's replies name this page's connection or do not tag it (the gateway's own).
vm.runInContext('ScmReplies.hello({type: "page", id: 4})', sandbox);
check("the page message is taken: connection 4", vm.runInContext("ScmReplies.page", sandbox), 4, 0);
const showTagged = (msg, page) => sandbox.showInputControls({input_controls: Object.assign({}, ic, {message: msg}),
    replies: page === undefined ? {} : {"input_controls.message": page}});
showTagged(REF, 8);
check("a refusal of page 8's request: not shown here (1 yes)", yes(E["ic-reply"].textContent === "" && kept("ic-reply")), 1, 0);
showTagged(REF, 4);
check("the same refusal of this page's request: shown (1 yes)", yes(E["ic-reply"].textContent === REF), 1, 0);
showTagged(REF);
check("a reply without a tag in a tagging state, the gateway's own: shown (1 yes)", yes(E["ic-reply"].textContent === REF), 1, 0);
showTagged(REF, -2);
check("a reply tagged -2, a request over an HTTP route: not shown (1 yes)", yes(E["ic-reply"].textContent === ""), 1, 0);
ic.message = REF;
show(ic);
check("a state without replies: shown as before (1 yes)", yes(E["ic-reply"].textContent === REF), 1, 0);
ic.message = "";
show(ic);

// shut by Escape and by Close
keydown({key: "Escape", defaultPrevented: true});
check("an Escape that a list or a field used first leaves it open (1 open)", yes(E["ic-dialog"].open), 1, 0);
keydown({key: "Enter"});
check("another key leaves it open (1 open)", yes(E["ic-dialog"].open), 1, 0);
keydown({key: "Escape"});
check("Escape shuts it (0 closed)", yes(E["ic-dialog"].open), 0, 0);
E["ic-open"].fire("click");
E["ic-close"].fire("click");
check("Close shuts it (0 closed)", yes(E["ic-dialog"].open), 0, 0);
check("every opening by show() (1 yes)", yes(E["ic-dialog"].opened.every(x => x === "show")), 1, 0);

// ---- PipeWire's shared input ----------------------------------------------------------------------------------------
console.log("PipeWire's shared input");
const PW_MISSING = "PipeWire's tool pw-dump was not found on this computer's PATH, so the program shows the card's gains " +
    "but cannot set PipeWire's volume or choose the microphone. Install PipeWire's tools: the package pipewire-bin on " +
    "Ubuntu and Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE.";
const pwState = () => ({mode: "pipewire", card: "hw:CARD=PCH", microphone: "Internal Microphone", channel_map: "LR",
    base_volume: 0.4, route_volume: 0.8, updates: 1, total_db: null, message: "",
    controls: [
        {index: 0, name: "Mic Boost", kind: "analog", place: "card", writable: false, in_path: true, set_by_engine: false,
         min_db: 0, max_db: 30, value_db: 20, steps: [0, 10, 20, 30], value_step: 2, where: "node 0x18"},
        {index: 1, name: "Capture", kind: "digital", place: "card", writable: false, in_path: true, set_by_engine: false,
         min_db: -17.25, max_db: 30, value_db: 0, steps: [-17.25, 0, 30], value_step: 1, where: "node 0x08"},
        {index: 2, name: "PipeWire volume", kind: "unknown", place: "pipewire", writable: true, in_path: true, set_by_engine: false,
         min_db: null, max_db: null, value_db: 6.02, steps: [], value_step: null, where: "PipeWire's route volume"}],
    routes: [{name: "analog-input-internal-mic", description: "Internal Microphone", available: "yes", active: true},
             {name: "analog-input-headset-mic", description: "Headset Microphone", available: "no", active: false},
             {name: "analog-input-linein", description: "Line In", available: "unknown", active: false}],
    sources: [{part: "pipewire", status: "missing", tool: "pw-dump", message: PW_MISSING},
              {part: "codec", status: "ok", tool: "", message: ""},
              {part: "mixer", status: "failed", tool: "", message: ""}]});
ic = pwState();
show(ic);
check('the total not known: "Gain: not known, Internal Microphone" (1 yes)',
      yes(E["ic-line"].textContent === "Gain: not known, Internal Microphone"), 1, 0);
check("the summary adds nothing then (characters)", E["ic-summary"].textContent.length, 0, 0);
E["ic-open"].fire("click");
R = rows();
check('row 1: the card\'s analog control, not writable in shared mode: "set by PipeWire" (1 yes)',
      yes(R[1][3].text === "set by PipeWire" && !selectIn(R[1][3])), 1, 0);
check('row 2: a digital control away from unity reports "0 dB not confirmed" (1 yes)',
      yes(R[2][3].text === "0 dB not confirmed"), 1, 0);
const in2 = inputIn(R[3][3]);
check("row 3: PipeWire's volume, unknown, writable, no steps: a number field without min or max, value 6 (1 yes)",
      yes(!!in2 && in2.type === "number" && in2.min === undefined && in2.max === undefined && in2.value === "6" && !!buttonIn(R[3][3])), 1, 0);
check('row 3: its value "+6.0 dB" (1 yes)', yes(R[3][2].text === "+6.0 dB"), 1, 0);
check("PipeWire's tools missing: its line shows the source's message (1 yes)",
      yes(E["ic-src-pipewire"].textContent === PW_MISSING && E["ic-src-pipewire"].style.visibility === "visible"), 1, 0);
check("its line names the tool in its title (1 yes)", yes(E["ic-src-pipewire"].title === "pw-dump"), 1, 0);
check("the codec ok: its line empty, its room kept (1 yes)",
      yes(E["ic-src-codec"].textContent === "" && E["ic-src-codec"].style.visibility === "hidden" && kept("ic-src-codec")), 1, 0);
check('the mixer failed without a message: "The card\'s mixer: failed." (1 yes)',
      yes(E["ic-src-mixer"].textContent === "The card's mixer: failed." && E["ic-src-mixer"].style.visibility === "visible"), 1, 0);
const route = E["ic-route"];
check("shared mode with routes: the microphone is a list, the text hidden (1 yes)", yes(!route.hidden && E["ic-mic"].hidden), 1, 0);
check("the list holds the 3 routes (options)", route.options.length, 3, 0);
check('the unavailable route reads "Headset Microphone (not available)" and is disabled (1 yes)',
      yes(route.options[1].text === "Headset Microphone (not available)" && route.options[1].disabled), 1, 0);
check("the available and the unknown ones are offered (1 yes)",
      yes(!route.options[0].disabled && !route.options[2].disabled && route.options[2].text === "Line In"), 1, 0);
check("the active route selected (1 yes)", yes(route.value === "analog-input-internal-mic"), 1, 0);
route.value = "analog-input-linein";
route.fire("change");
mm = last();
check('choosing Line In sends {"type":"input_controls","action":"route","name":"analog-input-linein"} (1 yes)',
      yes(mm.type === "input_controls" && mm.action === "route" && mm.name === "analog-input-linein" && Object.keys(mm).length === 3), 1, 0);
w = writes["ic-route"] || 0;
sandbox.document.activeElement = route;
const ic2 = pwState();
ic2.routes.push({name: "analog-input-rear-mic", description: "Rear Microphone", available: "yes", active: false});
show(ic2);
check("a new route list while the list has the focus: not rebuilt, the choice kept (1 yes)",
      yes((writes["ic-route"] || 0) === w && route.options.length === 3 && route.value === "analog-input-linein"), 1, 0);
sandbox.document.activeElement = null;
show(ic2);
check("the focus gone: rebuilt with 4 routes, the active one selected (1 yes)",
      yes(route.options.length === 4 && route.value === "analog-input-internal-mic"), 1, 0);
w = writes["ic-route"];
show(ic2);
check("the same routes again: not rebuilt (writes)", writes["ic-route"] - w, 0, 0);
ic2.sources[0] = {part: "pipewire", status: "ok", tool: "", message: ""};
show(ic2);
check("PipeWire's tools ok again: the line empties and keeps its room (1 yes)",
      yes(E["ic-src-pipewire"].textContent === "" && E["ic-src-pipewire"].style.visibility === "hidden" && kept("ic-src-pipewire")), 1, 0);
const pv = inputIn(rows()[3][3]);
num(2).value = "-3";
E["ic-table"].fire("click", {target: {tagName: "BUTTON", dataset: dataset(buttonIn(rows()[3][3]))}});
mm = last();
check("Set on PipeWire's volume with -3 typed sends set, index 2, db -3 (1 yes)",
      yes(!!pv && mm.action === "set" && mm.index === 2 && mm.db === -3), 1, 0);

// ---- no mapping -----------------------------------------------------------------------------------------------------
console.log("no mapping from the engine");
show(null);
check('the line reads "Gain: not reported" (1 yes)', yes(E["ic-line"].textContent === "Gain: not reported"), 1, 0);
check("the summary adds nothing (characters)", E["ic-summary"].textContent.length, 0, 0);
check("the button is disabled (1 yes)", yes(E["ic-open"].disabled), 1, 0);
check("the open dialog: no controls listed (1 yes)", yes(rows().length === 1 && rows()[0][0].text === "No controls are listed."), 1, 0);
check("no source lines, their room kept (1 yes)",
      yes(["pipewire", "codec", "mixer"].every(p => E["ic-src-" + p].textContent === "" && E["ic-src-" + p].style.visibility === "hidden")), 1, 0);
check("the microphone as a dash, the list hidden (1 yes)", yes(route.hidden && E["ic-mic"].textContent === "-"), 1, 0);
check("Refresh and the channels disabled (1 yes)", yes(E["ic-refresh"].disabled && E["ic-channels"].disabled), 1, 0);
keydown({key: "Escape"});
check("Escape shuts it (0 closed)", yes(E["ic-dialog"].open), 0, 0);

console.log(failed.length ? `FAILED: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
