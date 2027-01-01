// Runs the Files page's script (web/files.js) in Node against a stand-in for the document, the WebSocket and fetch,
// feeds it the gateway's state (field `files`) and a listing of the data folder, and checks what the page shows: the
// saving summary before the first state (ui_audit.md, FIL-29), the tables' action cells in the text font with Zip and
// Delete in every row, Delete disabled while a recording runs (FIL-7, FIL-25, FIL-26), the recorder's warnings and
// errors in their colours (FIL-30), that the lists and tables are written only when their content changes (FIL-18),
// and the lost connection (FIL-24): a click says on its panel's line that it was not sent, and the folder's line says
// since when the tables are old while the listing cannot be read; and the Presets table (framework_plan.md,
// Section 86.13): its rows, links and Delete, and a refused Delete on the folder's line; and a stream's normalized copy
// (framework_plan.md, Section 164.4): its button, the message a click sends, its share done while it is made and its
// link, the handling of refusals by request and the order of overlapping polls. No browser and no gateway are used.
//
//     node frontend/checks/files_page_check.js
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

// ---- stand-ins: an element per id in files.html, counting the writes of its content --------------------------------
const html = fs.readFileSync(path.join(WEB, "files.html"), "utf8");
const elements = {};
function element(tag, id, text) {
    const listeners = {};
    const el = {tagName: tag.toUpperCase(), id, hidden: false, checked: false, value: "", title: "", className: "",
                textContent: text || "", dataset: {}, open: false, writes: 0, _html: "",
                get innerHTML() { return this._html; },
                set innerHTML(v) { this.writes++; this._html = v; this.textContent = String(v).replace(/<[^>]*>/g, ""); },
                addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
                fire(type, ev) { (listeners[type] || []).forEach(fn => fn(ev || {})); }};
    elements[id] = el;
    return el;
}
for (const m of html.matchAll(/<(\w+)\b([^>]*\bid="([\w-]+)"[^>]*)>([^<]*)/g)) {
    const el = element(m[1], m[3], m[4]);
    if (/\bchecked\b/.test(m[2])) el.checked = true;
}
const sent = [], confirms = [];
let socket = null;
class FakeSocket {
    constructor(url) { this.url = url; this.readyState = 1; socket = this; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;
const intervals = new Map();  // drive the page's clock by hand, including a busy third tick
const sandbox = {
    console, JSON, Object, Array, Math, Number, String, Map, parseInt, isFinite, Date,
    document: {getElementById: id => elements[id] || null, activeElement: null},
    location: {host: "127.0.0.1:8765"},
    WebSocket: FakeSocket,
    fetch: async () => ({ok: false}),  // the listing is given to showListing directly below
    setTimeout: () => 0,
    setInterval: (fn, ms) => intervals.set(ms, fn),
    confirm: text => { confirms.push(text); return true; },
};
const summaryAtLoad = elements["snap-opts-sum"].textContent;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(WEB, "files.js"), "utf8"), sandbox, {filename: "files.js"});
const run = code => vm.runInContext(code, sandbox);
const $ = id => elements[id];

console.log("files page");
// FIL-29: no claim of HDF5 before the gateway says what it saves; FIL-26: one heading "Snapshots", one "Saved snapshots"
check(`the saving summary before the first state ("${summaryAtLoad}") (1 = '-', no format named)`,
      summaryAtLoad === "Saving: -" ? 1 : 0, 1, 0);
const headings = [...html.matchAll(/<h2\b[^>]*>([^<]*)/g)].map(m => m[1].trim());
check(`the headings name the two lists of snapshots apart (${headings.join(" | ")}) (1 = yes)`,
      headings.filter(h => h === "Snapshots").length === 1 && headings.includes("Saved snapshots") ? 1 : 0, 1, 0);
const FILES = {autosave: true, formats: ["csv"], hdf5: false, message: "", level: "ok", available: ["scope", "spectrum"],
               items: [{id: 1, name: "snap-20261210-162038", saved: false, traces: [{key: "scope"}, {key: "spectrum"}]}]};
socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
check(`the first state's summary ("${$("snap-opts-sum").textContent}") (1 = at once, as CSV)`,
      $("snap-opts-sum").textContent === "Saving: at once, as CSV" ? 1 : 0, 1, 0);

// ---- the data folder: a recording running, one ended with trouble, a snapshot -----------------------------------------
const LISTING = {dir: "D:\\rec", hdf5: false, snapshots: [{name: "snap-1", files: [{file: "scope.csv", bytes: 2000000}]}],
    recordings: [
        {name: "rec-run", running: true, bytes: 12345678, streams: [{stream: "input", phase: "recording", sidecar: "rec-run_input.json"}]},
        {name: "rec-old", running: false, bytes: 2000000, streams: [
            {stream: "input", phase: "ended", seconds: 12.5, sample_rate: 48000, channels: 2, ended: "stream reopened",
             frames_missed: 12, sidecar: "rec-old_input.json", wav: false},
            {stream: "output", phase: "ended", seconds: 12.5, sample_rate: 48000, channels: 2, ended: "write error",
             frames_missed: 0, sidecar: "rec-old_output.json", wav: true},
            {stream: "filtered", phase: "ended", seconds: 12.5, sample_rate: 48000, channels: 2, ended: "complete",
             frames_missed: 0, sidecar: "rec-old_filtered.json", wav: true}]}]};
const show = d => run(`showListing(${JSON.stringify(d)})`);
show(LISTING);
const recs = $("rec-files").innerHTML, snaps = $("snap-files").innerHTML;
const rows = recs.split("<tr>").slice(1);
const runRow = rows.find(r => r.includes("rec-run")) || "", oldRow = rows.find(r => r.includes("rec-old")) || "";
// FIL-25: the action cells are not number cells (td.num sets the monospaced font); the sizes are
check("FIL-25: no link or button in a number cell (1 = yes)",
      !/<td class="num">[^<]*<(a|button)\b/.test(recs + snaps) && (recs + snaps).includes('<td class="act">') ? 1 : 0, 1, 0);
check("FIL-25: the sizes stay in number cells (count of size cells)",
      ((recs + snaps).match(/<td class="num">[\d.]+ MB<\/td>/g) || []).length, 3, 0);
// FIL-26: "Zip" for a recording as for a snapshot, its contents in the title
check("FIL-26: the recording's zip link reads Zip, with a title (1 = yes)",
      />Zip<\/a>/.test(runRow) && runRow.includes('title="Every file of this recording in one zip"') &&
      !recs.includes("raw files") ? 1 : 0, 1, 0);
// FIL-7: the running recording's row holds the same cells as the others, its Delete disabled with the reason
check("FIL-7: the running recording's Delete is there, disabled, titled 'Stop the recording first' (1 = yes)",
      /<button data-act="delete_recording" data-name="rec-run" disabled title="Stop the recording first">Delete<\/button>/
          .test(runRow) ? 1 : 0, 1, 0);
check("FIL-7: the ended recording's Delete is enabled (1 = yes)",
      /<button data-act="delete_recording" data-name="rec-old">Delete<\/button>/.test(oldRow) ? 1 : 0, 1, 0);
check("FIL-7: no 'recording' mark beside the name; the Streams cell says it (1 = yes)",
      runRow.startsWith("<td>rec-run</td>") && runRow.includes("input: recording") ? 1 : 0, 1, 0);
const css = fs.readFileSync(path.join(WEB, "files.css"), "utf8");
// a rule of files.css for the six tables of the data folder, the selector list in the page's order
const TABLES = ["rec-files", "snap-files", "pre-files", "cal-files", "set-files", "data-files"];
const cssRule = (suffix, body) => css.includes(TABLES.map(t => "#" + t + suffix).join(", ") + " " + body);
check("FIL-7, LAY-9: files.css gives a fixed layout, Size 11 characters (6.5em), the actions one line at the right, " +
      "a long name cut with an ellipsis (1 = yes)",
      // the six tables of the data folder, the Calibrations and Impedance fixture sets among them (plan Section 97)
      cssRule("", "{ table-layout: fixed; }") && cssRule(" col.f-size", "{ width: 6.5em; }") &&
      cssRule(" td.act", "{ text-align: right; white-space: nowrap; }") &&
      cssRule(" td:first-child", "{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }") ? 1 : 0, 1, 0);
const n0 = sent.length;
run("onFolderClick")({target: {dataset: {act: "delete_recording", name: "rec-run"}, disabled: true}});
check("FIL-7: a click on the disabled Delete asks nothing and sends nothing (questions + messages)",
      confirms.length + sent.length - n0, 0, 0);
// FIL-30: the recorder's warnings in the caution colour, its errors in the error colour
check("FIL-30: a stream reopened and 12 frames missed in the caution colour (1 = yes)",
      oldRow.includes('<span class="status-warning">stream reopened</span>') &&
      oldRow.includes('<span class="status-warning">12 frames missed</span>') ? 1 : 0, 1, 0);
check("FIL-30: a write error in the error colour (1 = yes)",
      oldRow.includes('<span class="status-error">write error</span>') ? 1 : 0, 1, 0);
check("FIL-30: a complete stream in the text colour (1 = yes)",
      oldRow.includes("channels, complete") ? 1 : 0, 1, 0);

// ---- FIL-18: written only when the content changes ------------------------------------------------------------------
const w = id => $(id).writes;
const before = {rec: w("rec-files"), snap: w("snap-files"), list: w("snap-list"), links: w("trace-links")};
show(LISTING);
show(LISTING);
socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
check("FIL-18: the same listing and state again: no table, list or link written again (writes)",
      w("rec-files") - before.rec + w("snap-files") - before.snap + w("snap-list") - before.list +
      w("trace-links") - before.links, 0, 0);
const grown = JSON.parse(JSON.stringify(LISTING));
grown.recordings[0].bytes = 23456789;
show(grown);
check("FIL-18: the running recording grew: its table written once, the snapshots' table not (writes)",
      (w("rec-files") - before.rec) * 10 + (w("snap-files") - before.snap), 10, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope"]})})});
check("FIL-18: a result less: the links written once, the snapshot list not (writes)",
      (w("trace-links") - before.links) * 10 + (w("snap-list") - before.list), 10, 0);

// ---- FIL-24: a click while the gateway is unreachable ------------------------------------------------------------------
// It is said on the line of the panel clicked, in the words of the other pages, and nothing is sent or asked; the
// other panel's line is left alone; the panel's next request that goes out ends the note.
console.log("the lost connection");
const NOT_SENT = "the gateway is not reachable; the last change was not sent";
const said = id => $(id).textContent === NOT_SENT && $(id).title === NOT_SENT && /status-error/.test($(id).className);
socket.readyState = 3;
let nSent = sent.length, nAsked = confirms.length;
run("onFolderClick")({target: {dataset: {act: "delete_recording", name: "rec-old"}}});
check("Delete while unreachable: asks nothing, sends nothing (questions + messages)",
      confirms.length - nAsked + sent.length - nSent, 0, 0);
check("  the folder's line says it was not sent (1 = yes), the Snapshots line not (1 = empty)",
      (said("files-msg") ? 10 : 0) + ($("snap-msg").textContent === "" ? 1 : 0), 11, 0);
for (const [what, act] of [["Take a snapshot", () => $("snap-take").fire("click")],
                           ["Save all unsaved", () => $("snap-save-all").fire("click")],
                           ["Discard", () => run("onSnapClick")({target: {dataset: {act: "discard", id: "1"}}})],
                           ["Save", () => run("onSnapClick")({target: {dataset: {act: "save", id: "1"}}})],
                           ["a saving option", () => { $("snap-auto").checked = false; $("snap-auto").fire("change"); }]]) {
    $("snap-msg").textContent = "";
    act();
    check(`${what} while unreachable: nothing sent or asked, said on the Snapshots line (1 = yes)`,
          confirms.length === nAsked && sent.length === nSent && said("snap-msg") ? 1 : 0, 1, 0);
}
check("  the folder's line keeps its own note (1 = yes)", said("files-msg") ? 1 : 0, 1, 0);
socket.readyState = 1;  // connected again
$("snap-take").fire("click");
check("connected again: Take a snapshot goes out and the Snapshots line's note goes (1 = yes)",
      sent.length === nSent + 1 && sent[nSent].action === "snapshot" && $("snap-msg").textContent === "" ? 1 : 0, 1, 0);
check("  the folder's note stays until the folder's next request (1 = yes)", said("files-msg") ? 1 : 0, 1, 0);
nSent = sent.length;
run("onFolderClick")({target: {dataset: {act: "delete_snapshot", name: "snap-1"}}});
check("the next Delete is asked, goes out, and the folder's note goes (1 = yes)",
      confirms.length === nAsked + 1 && sent.length === nSent + 1 && sent[nSent].action === "delete_snapshot" &&
      $("files-msg").textContent === "" ? 1 : 0, 1, 0);

// ---- FIL-6, FIL-8, FIL-14, FIL-22, FIL-23 --------------------------------------------------------------------------------
console.log("the folder's heading and line, the snapshot rows, the CSV links, the exports' progress");
const panelHtml = (/<div class="plot-head"><h2>Data folder<\/h2>[\s\S]*?<\/table>\s*<\/div>/.exec(html) || [""])[0];
check("FIL-6: the folder's heading and its line sit above the tables' scrolling box (1 = yes)",
      /<p id="files-msg" class="small"><\/p>\s*<div id="files-tables" style="flex: 1; min-height: 0; overflow: auto">/
          .test(panelHtml) && panelHtml.indexOf('id="rec-files"') > panelHtml.indexOf('id="files-tables"') ? 1 : 0, 1, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {items: [
    {id: 1, name: "snap-20261210-162038", saved: false, traces: [{key: "scope"}, {key: "spectrum"}]},
    {id: 2, name: "snap-20261210-162040", saved: true, traces: [{key: "scope"}]}]})})});
const snapRows = $("snap-list").innerHTML.split("</div>").filter(Boolean);
check(`FIL-8: one row per snapshot, of a fixed height (${snapRows.length} rows) (1 = yes)`,
      snapRows.length === 2 && snapRows.every(r => /height: 26px/.test(r)) ? 1 : 0, 1, 0);
check("FIL-8: '2 results' with the names in its title, no line of keys (1 = yes)",
      snapRows[0].includes('title="scope, spectrum">2 results</span>') && snapRows[1].includes('title="scope">1 result</span>') &&
      !/<div class="small">/.test($("snap-list").innerHTML) ? 1 : 0, 1, 0);
check("FIL-8: a saved snapshot's row says 'saved' in the buttons' place (1 = yes)",
      snapRows[1].includes('<span class="small">saved</span>') && snapRows[0].includes('data-act="save"') ? 1 : 0, 1, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope", "spectrum",
    "measurements", "out_scope", "fra", "fra_gated", "lockin_stream", "meters"]})})});
const linksText = $("trace-links").innerHTML.replace(/<[^>]*>/g, "|").replace(/\|+/g, "|");
check(`FIL-14: the CSV links by page, in the pages' names (${linksText}) (1 = yes)`,
      $("trace-links").innerHTML.includes(">Scope</a>") && $("trace-links").innerHTML.includes(">Output in time</a>") &&
      $("trace-links").innerHTML.includes(">Stepped sine</a>") && $("trace-links").innerHTML.includes(">Impulse gate</a>") &&
      $("trace-links").innerHTML.includes(">History</a>") && /<div>Generator: <a /.test($("trace-links").innerHTML) &&
      !/\(/.test(linksText) ? 1 : 0, 1, 0);
check("FIL-14: the details in the links' titles (1 = yes)",
      /href="\/api\/trace\/lockin_stream.csv" download title="The lock-in's history: X and Y/.test($("trace-links").innerHTML)
          ? 1 : 0, 1, 0);
// the Impedance page's result in a group of its own, named as that page names it, not under Other (plan Section 83.6)
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope", "impedance"]})})});
check("FIL-14: the Impedance page's result under Impedance, as Result, not under Other (1 = yes)",
      /<div>Impedance: <a [^>]*>Result<\/a>/.test($("trace-links").innerHTML) &&
      !/Other/.test($("trace-links").innerHTML) ? 1 : 0, 1, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: Object.assign({}, FILES, {available: ["scope", "spectrum",
    "measurements", "out_scope", "fra", "fra_gated", "lockin_stream", "meters"]})})});
const EXPORTS = {dir: "D:\\rec", hdf5: true, snapshots: [], recordings: [
    {name: "rec-x", running: false, bytes: 8000, streams: [
        {stream: "input", phase: "ended", seconds: 1, sample_rate: 1000, channels: 2, ended: "complete", frames_missed: 0,
         sidecar: "rec-x_input.json", wav: false, h5: false, wav_exporting: false, h5_exporting: false,
         wav_done: null, h5_done: null}]}]};
const rowOf = () => $("rec-files").innerHTML;
show(EXPORTS);
check("FIL-22: no export runs: 'Export as WAV' and 'Export as HDF5' links (1 = yes)",
      rowOf().includes(">Export as WAV</a>") && rowOf().includes(">Export as HDF5</a>") ? 1 : 0, 1, 0);
let prevented = 0;
const clickExport = kind => run("onFolderClick")({target: {dataset: {export: kind, side: "rec-x_input.json", name: "rec-x",
                                                                     stream: "input"}},
                                                  preventDefault: () => { prevented++; }});
clickExport("wav");
show(EXPORTS);  // (the page draws the row again after the click, in a timer the stand-in does not run)
check("FIL-22: after the click the row shows the export's progress in the link's place (1 = yes)",
      /WAV <span class="fw" style="width:3ch">-<\/span> %/.test(rowOf()) && !rowOf().includes(">Export as WAV</a>") &&
      prevented === 0 ? 1 : 0, 1, 0);
clickExport("wav");
check("FIL-22: a second click while it runs is refused (the link not followed) (1 = yes)", prevented === 1 ? 1 : 0, 1, 0);
const running = JSON.parse(JSON.stringify(EXPORTS));
Object.assign(running.recordings[0].streams[0], {wav_exporting: true, wav_done: 0.4237, h5_exporting: true, h5_done: 0.5});
show(running);
check(`FIL-22, FIL-23: the share written from the listing, in fixed boxes (${rowOf().replace(/<[^>]*>/g, "")}) (1 = yes)`,
      /WAV <span class="fw" style="width:3ch">42<\/span> %/.test(rowOf()) &&
      /HDF5 <span class="fw" style="width:3ch">50<\/span> %/.test(rowOf()) ? 1 : 0, 1, 0);
check("FIL-6: the progress is in the row, not on the folder's line (1 = yes)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
show(EXPORTS);  // the WAV export, seen running, has stopped without its file
check(`FIL-22: an export that ended without its file is said on the folder's line ("${$("files-msg").textContent}") (1 = yes)`,
      $("files-msg").textContent === "The export of rec-x's input to WAV ended without its file." &&
      /status-error/.test($("files-msg").className) && rowOf().includes(">Export as WAV</a>") ? 1 : 0, 1, 0);
const done = JSON.parse(JSON.stringify(EXPORTS));
Object.assign(done.recordings[0].streams[0], {wav: true, wav_done: 1});
clickExport("wav");
show(done);
check("FIL-22: once written, the WAV link, and the note goes at the next action (1 = yes)",
      rowOf().includes(">WAV</a>") && $("files-msg").textContent === "" ? 1 : 0, 1, 0);

// ---- a stream's normalized copy (framework_plan.md, Section 164.4) -------------------------------------------------
const NORM = JSON.parse(JSON.stringify(EXPORTS));
Object.assign(NORM.recordings[0].streams[0], {norm: false, norm_note: null, norm_making: false, norm_done: null});
show(NORM);
check("the normalized copy: a Normalize button that names the stream's sidecar (1 = yes)",
      rowOf().includes('<button type="button" data-act="normalize" data-side="rec-x_input.json"') &&
      rowOf().includes(">Normalize</button>") ? 1 : 0, 1, 0);
const sentBefore = sent.length, confirmsBefore = confirms.length;
const clickNorm = (side = "rec-x_input.json") => run("onFolderClick")({target: {dataset: {act: "normalize", side}}});
clickNorm();
const normAsk = sent[sent.length - 1];
check("  a click sends files/normalize with the sidecar and asks nothing (1 = yes)",
      sent.length === sentBefore + 1 && normAsk.type === "files" && normAsk.action === "normalize" &&
      normAsk.sidecar === "rec-x_input.json" && normAsk.norm_request > 0 && confirms.length === confirmsBefore ? 1 : 0, 1, 0);
clickNorm();
check("  a repeat click before the first redraw sends nothing", sent.length - sentBefore, 1, 0);
show(NORM);
check("  then its progress in the button's place until the listing shows the copy (1 = yes)",
      /Normalize <span class="fw" style="width:3ch">-<\/span> %/.test(rowOf()) &&
      !rowOf().includes(">Normalize</button>") ? 1 : 0, 1, 0);
const normMaking = JSON.parse(JSON.stringify(NORM));
Object.assign(normMaking.recordings[0].streams[0], {norm_making: true, norm_done: 0.731});
show(normMaking);
check("  the share done from the listing, in a fixed box (1 = yes)",
      /Normalize <span class="fw" style="width:3ch">73<\/span> %/.test(rowOf()) ? 1 : 0, 1, 0);
const closing = JSON.parse(JSON.stringify(normMaking));
closing.recordings[0].streams[0].norm_done = 1;
sandbox.Date = class extends Date { static now() { return Date.now() + 120000; } };
show(closing);
check("  two minutes later, 100% still waits for publication (1 = yes)",
      rowOf().includes('width:3ch">100</span> %') && !rowOf().includes(".norm.wav\" download") &&
      !rowOf().includes(">Normalize</button>") ? 1 : 0, 1, 0);
sandbox.Date = Date;
const normMade = JSON.parse(JSON.stringify(NORM));
Object.assign(normMade.recordings[0].streams[0], {norm: true,
    norm_note: "Normalized copy of rec-x_input.f32: gain +39.00 dB, sample peak -40.00 dBFS to -1.00 dBFS"});
show(normMade);
check("  once made, a link that downloads it, the gain in its title (1 = yes)",
      rowOf().includes('<a href="/api/download/rec-x_input.norm.wav" download title="Normalized copy of ' +
                       'rec-x_input.f32: gain +39.00 dB') && rowOf().includes(">Normalized WAV</a>") ? 1 : 0, 1, 0);

// Panel exports block every stream of the recording. A link exporting the same WAV does not.
const pair = JSON.parse(JSON.stringify(NORM));
const rec = pair.recordings[0];
rec.streams[0].wav_exporting = true;
rec.streams.push({...rec.streams[0], stream: "output", sidecar: "rec-x_output.json", wav_exporting: false});
rec.panel_exporting = true;
show(pair);
check("  both streams wait for a panel export", (rowOf().match(/disabled title="Wait for the Record panel/g) || []).length, 2, 0);
rec.panel_exporting = false;
show(pair);
check("  a link's export permits normalization", (rowOf().match(/data-act="normalize"/g) || []).length, 2, 0);

// Two streams can be pending together. Replay the last state after a retry, as a live gateway does.
vm.runInContext(fs.readFileSync(path.join(WEB, "replies.js"), "utf8"), sandbox);
socket.onmessage({data: JSON.stringify({type: "page", id: 4})});
const refuseNorm = (id, page = 4) => socket.onmessage({data: JSON.stringify({type: "state",
    replies: {"files.folder_message": page}, files: {...FILES, folder_level: "error", norm_request: id,
        folder_message: "Not normalized: every sample is 0."}})});
clickNorm();
const first = sent[sent.length - 1].norm_request;
clickNorm("rec-x_output.json");
show(pair);
refuseNorm(first, 9);
check("  another page's refusal leaves both pending", run("normalizing.size"), 2, 0);
refuseNorm(first);
check("  a refusal restores just that button immediately, without another poll (1 = yes)",
      rowOf().includes('data-side="rec-x_input.json" title="Adds') && run("normalizing.has('rec-x_output.json')") &&
      !rowOf().includes('data-side="rec-x_output.json" title="Adds') && /^Not normalized/.test($("files-msg").textContent)
          ? 1 : 0, 1, 0);
clickNorm();
const retry = sent[sent.length - 1].norm_request;
show(pair);
refuseNorm(first);
check("  the previous refusal cannot cancel the retry or repeat the message (1 = yes)",
      first !== retry && run("normalizing.size") === 2 && !$("files-msg").textContent ? 1 : 0, 1, 0);
refuseNorm(retry);
check("  a new refusal with the same text is shown (1 = yes)",
      run("normalizing.size") === 1 && /^Not normalized/.test($("files-msg").textContent) ? 1 : 0, 1, 0);
socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
show(normMade);

async function pollChecks() {
    const tick = intervals.get(1000);
    let polls = 0;
    sandbox.fetch = async url => { if (url === "/api/files") polls++; return {ok: false}; };
    tick(); tick(); tick();
    check("  idle, one poll in three seconds", polls, 1, 0);
    show(normMaking);  // task discovered on the server, no click on this page
    tick(); tick(); tick();
    check("  during conversion, one poll each second including the third", polls, 4, 0);
    show(normMade);
    tick(); tick();
    check("  after publication, back to the idle interval", polls, 4, 0);

    // A worker can also fail after its progress has appeared. The page should request fresh state immediately
    // and leave the error visible, even when the next timer tick is still a second away.
    show(NORM);
    clickNorm();
    show(normMaking);
    sandbox.fetch = async url => ({ok: url === "/api/files", json: async () => NORM});
    refuseNorm(sent[sent.length - 1].norm_request);
    await new Promise(setImmediate);
    check("  a worker failure refreshes the button without waiting for a tick (1 = yes)",
          rowOf().includes(">Normalize</button>") && /^Not normalized/.test($("files-msg").textContent) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});

    // Hold the older JSON body even though its HTTP headers have arrived. No part of the old batch may
    // overwrite the newer one. A late network error must also leave the fresh listing marked reachable.
    let release, fail;
    const slowBody = new Promise(resolve => { release = resolve; });
    const lateError = new Promise((_, reject) => { fail = reject; });
    const batch = (files, item) => async url => ({ok: true, json: async () =>
        url === "/api/files" ? files : {items: [{file: item}], calibrations: [{file: item}]}});
    sandbox.fetch = batch(normMaking, "current");
    const current = run("refresh()");
    sandbox.fetch = batch(slowBody, "old");
    const slow = run("refresh()");
    await current;
    check("  a newer poll still waiting for its data allows progress to advance (1 = yes)",
          rowOf().includes('width:3ch">73</span> %') ? 1 : 0, 1, 0);
    sandbox.fetch = () => lateError;
    const stale = run("refresh()");
    sandbox.fetch = batch(normMade, "new");
    await run("refresh()");
    release(normMaking);
    fail(new Error("late failure"));
    await Promise.all([slow, stale]);
    check("  a late response cannot undo the link or change the other tables (1 = yes)",
          rowOf().includes(">Normalized WAV</a>") &&
          run("[presetList, dataList, calList].every(list => list[0].file === 'new')") ? 1 : 0, 1, 0);
    check("  a late error leaves a newer success reachable (1 = yes)", !$("files-msg").textContent ? 1 : 0, 1, 0);
}

// ---- the folder's tables while the listing cannot be read: since when they are old (interfaces.md, Section 8.3) ----
async function listingChecks() {
    await pollChecks();
    sandbox.fetch = async () => { throw new TypeError("Failed to fetch"); };
    await run("refresh()");
    const t = $("files-msg").textContent;
    check(`the listing cannot be read: the folder's line "${t}" (1 = since when, in the error colour)`,
          /^no data since \d\d:\d\d:\d\d: the gateway is not reachable$/.test(t) && $("files-msg").title === t &&
          /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    await run("refresh()");
    check("  a second failure keeps the time of the last listing (1 = same text)",
          $("files-msg").textContent === t ? 1 : 0, 1, 0);
    sandbox.fetch = async () => ({ok: true, json: async () => LISTING});
    await run("refresh()");
    check("the listing read again: the line empty (1 = yes)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);

    // ---- the presets of the data folder (framework_plan.md, Section 86.13) -------------------------------------------
    console.log("the presets");
    const PRESETS = {items: [
        {file: "presets/bench A.json", name: "bench A", note: "E2x2 <loop>", saved_utc: "2026-12-15T10:00:00Z",
         source: "preset", bytes: 2500000},
        {file: "snapshots/snap-1/preset.json", name: "snapshot snap-1", note: "", saved_utc: "2026-12-14T09:00:00Z",
         source: "snapshot", bytes: 3000}]};
    const asked = [];
    sandbox.fetch = async url => { asked.push(url); return {ok: true, json: async () => (url === "/api/presets" ? PRESETS : LISTING)}; };
    await run("refresh()");
    const pre = $("pre-files").innerHTML;
    const preRows = pre.split("<tr>").slice(2);
    check("the listing and the presets are both fetched (1 = yes)",
          asked.includes("/api/files") && asked.includes("/api/presets") ? 1 : 0, 1, 0);
    check(`one row per preset of the presets folder, the snapshot's left to its row (${preRows.length} rows) (1 = yes)`,
          preRows.length === 1 && preRows[0].startsWith("<td>bench A</td>") && !pre.includes("snap-1") ? 1 : 0, 1, 0);
    check("  its note escaped and its time, its size in a number cell (1 = yes)",
          preRows[0].includes('<td class="small">E2x2 &lt;loop&gt;, saved 2026-12-15 10:00 UTC</td>') &&
          preRows[0].includes('<td class="num">2.5 MB</td>') ? 1 : 0, 1, 0);
    check("  JSON links to the file, the space escaped, and Delete names it (1 = yes)",
          preRows[0].includes('<a href="/api/preset/file/presets/bench%20A.json" download title="Download presets/bench A.json">JSON</a>') &&
          preRows[0].includes('<button data-act="delete_preset" data-name="presets/bench A.json">Delete</button>') ? 1 : 0, 1, 0);
    check("  the same columns as the other tables (1 = yes)",
          pre.startsWith('<colgroup><col><col class="f-what"><col class="f-size"><col class="f-act"></colgroup>') ? 1 : 0, 1, 0);
    const nS = sent.length, nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_preset", name: "presets/bench A.json"}}});
    check("Delete asks first, then sends a preset message (1 = yes)",
          confirms.length === nQ + 1 && /Delete the preset presets\/bench A\.json/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "preset" && sent[nS].action === "delete" &&
          sent[nS].file === "presets/bench A.json" ? 1 : 0, 1, 0);
    sandbox.ScmReplies = {mine: (m, key) => key === "presets.message" && m.replies && m.replies[key] === 4, hello() {}};
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"presets.message": 4},
        presets: {message: "Not deleted: no preset presets/x.json in the data folder's presets.", level: "error"}})});
    check("a Delete refused shows on the folder's line in the error colour (1 = yes)",
          /^Not deleted/.test($("files-msg").textContent) && /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"presets.message": 9},
        presets: {message: "Not deleted: no preset presets/x.json in the data folder's presets.", level: "error"}})});
    check("  another page's refusal does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    sandbox.fetch = async url => ({ok: true, json: async () => (url === "/api/presets" ? {items: []} : LISTING)});
    await run("refresh()");
    check("no preset: the table says so (1 = yes)",
          $("pre-files").innerHTML === '<tr><td class="small">No presets in this folder.</td></tr>' ? 1 : 0, 1, 0);

    await calFilesChecks();
    await dataFilesChecks();
}

// ---- the calibration files and the fixture calibration sets (framework_plan.md, Section 97) ------------------------------
async function calFilesChecks() {
    console.log("the calibrations and the impedance fixture sets");
    const CALS = {calibrations: [
        {file: "bench A.json", name: "bench A", note: "E2x2 <line>", created: "2026-12-10 09:00:00", instruments: "DMM",
         bytes: 12000, mtime: 1766000000, in_force: true},
        {file: "old.json", name: "old", note: "", created: "", instruments: "", bytes: 800, mtime: 0, in_force: false}],
        fixture_sets: [{file: "fix 1.json", name: "fix 1", comment: "10 ohm", saved_at: 1766000000,
                        steps: ["thru", "open", "short"], bytes: 40000, mtime: 1766000000}]};
    const asked = [];
    sandbox.fetch = async url => { asked.push(url); return {ok: true, json: async () => (url === "/api/calibrations" ? CALS : url === "/api/presets" ? {items: []} : LISTING)}; };
    await run("refresh()");
    check("the calibrations are fetched with the other lists (1 = yes)", asked.includes("/api/calibrations") ? 1 : 0, 1, 0);
    const cal = $("cal-files").innerHTML, calRows = cal.split("<tr>").slice(2);
    const local = new Date(1766000000 * 1000).toLocaleString();
    check(`one row per calibration file (${calRows.length} rows), the name with the file in its title (1 = yes)`,
          calRows.length === 2 && calRows[0].startsWith('<td title="bench A.json">bench A</td>') ? 1 : 0, 1, 0);
    check("  in force, the note escaped and the time saved; the size in a number cell (1 = yes)",
          calRows[0].includes(`<td class="small">in force, E2x2 &lt;line&gt;, saved ${local}</td>`) &&
          calRows[0].includes('<td class="num">0.0 MB</td>') ? 1 : 0, 1, 0);
    check("  a file without a note or time: an empty note cell (1 = yes)",
          calRows[1].includes('<td class="small"></td>') ? 1 : 0, 1, 0);
    check("  JSON links to the Calibration page's own route, the space escaped, and Delete names it (1 = yes)",
          calRows[0].includes('<a href="/calibration/file/bench%20A.json" download title="Download bench A.json">JSON</a>') &&
          calRows[0].includes('<button data-act="delete_cal" data-name="bench A" data-force="1">Delete</button>') &&
          calRows[1].includes('<button data-act="delete_cal" data-name="old">Delete</button>') ? 1 : 0, 1, 0);
    check("  the same columns as the other tables (1 = yes)",
          cal.startsWith('<colgroup><col><col class="f-what"><col class="f-size"><col class="f-act"></colgroup>' +
                         "<tr><th>Calibration</th><th>Note</th>") ? 1 : 0, 1, 0);
    const set = $("set-files").innerHTML, setRows = set.split("<tr>").slice(2);
    check(`one row per fixture set (${setRows.length} rows): its comment, steps and time saved (1 = yes)`,
          setRows.length === 1 && setRows[0].startsWith('<td title="fix 1.json">fix 1</td>') &&
          setRows[0].includes(`<td class="small">10 ohm, steps thru open short, saved ${local}</td>`) ? 1 : 0, 1, 0);
    check("  JSON links to the Impedance page's own route, and Delete names it (1 = yes)",
          setRows[0].includes('<a href="/impedance/sets/fix%201.json" download title="Download fix 1.json">JSON</a>') &&
          setRows[0].includes('<button data-act="delete_set" data-name="fix 1">Delete</button>') ? 1 : 0, 1, 0);
    let nS = sent.length, nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_cal", name: "bench A", force: "1"}}});
    check("Delete of the calibration in force asks first, saying it stays in force, then sends the Calibration page's " +
          "own request (1 = yes)",
          confirms.length === nQ + 1 && /^Delete the calibration bench A from the disk\? This cannot be undone\. It is the calibration in force: it stays in force, marked not saved, until another is loaded or No calibration is pressed on the Calibration page\.$/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "calibration" && sent[nS].action === "file" &&
          sent[nS].op === "delete" && sent[nS].name === "bench A" ? 1 : 0, 1, 0);
    nS = sent.length; nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_cal", name: "old"}}});
    check("  another calibration's question does not say so (1 = yes)",
          /^Delete the calibration old from the disk\? This cannot be undone\.$/.test(confirms[nQ]) &&
          sent.length === nS + 1 ? 1 : 0, 1, 0);
    nS = sent.length; nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_set", name: "fix 1"}}});
    check("Delete of a fixture set asks first, then sends the Impedance page's own request (1 = yes)",
          confirms.length === nQ + 1 && /^Delete the fixture calibration set fix 1 from the disk\?/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "impedance" && sent[nS].action === "set_delete" &&
          sent[nS].name === "fix 1" ? 1 : 0, 1, 0);
    const keepReplies = sandbox.ScmReplies;
    sandbox.ScmReplies = {mine: (m, key) => m.replies && m.replies[key] === 4, hello() {}};
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 4},
        calibration: {messages: {file: {text: "refused: could not delete bench A", level: "error", channel: null}}}})});
    check(`a calibration's Delete refused shows on the folder's line ("${$("files-msg").textContent}") (1 = yes)`,
          $("files-msg").textContent === "Calibration not deleted: could not delete bench A" &&
          /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 9},
        calibration: {messages: {file: {text: "refused: could not delete bench A", level: "error", channel: null}}}})});
    check("  another page's refusal does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"calibration.messages.file.text": 4},
        calibration: {messages: {file: {text: "deleted bench A", level: "ok", channel: null}}}})});
    check("  a Delete done is not shown (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    const NOT = "The set was not deleted: there is no saved set fix 1";
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"impedance.messages.sets": 4},
        impedance: {messages: {sets: NOT}, levels: {sets: "error"}}})});
    check("a fixture set's Delete refused shows on the folder's line (1 = yes)",
          $("files-msg").textContent === NOT && /status-error/.test($("files-msg").className) ? 1 : 0, 1, 0);
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES, replies: {"impedance.messages.sets": 4},
        impedance: {messages: {sets: "The set was not loaded: the file is not JSON"}, levels: {sets: "error"}}})});
    check("  another refusal of the sets' panel does not (1 = empty)", $("files-msg").textContent === "" ? 1 : 0, 1, 0);
    sandbox.ScmReplies = keepReplies;
    socket.onmessage({data: JSON.stringify({type: "state", files: FILES})});
    sandbox.fetch = async url => ({ok: true, json: async () => (url === "/api/calibrations" ? {calibrations: [], fixture_sets: []} : url === "/api/presets" ? {items: []} : LISTING)});
    await run("refresh()");
    check("no calibration and no set: each table says so (1 = yes)",
          $("cal-files").innerHTML === '<tr><td class="small">No calibrations in this folder.</td></tr>' &&
          $("set-files").innerHTML === '<tr><td class="small">No fixture calibration sets in this folder.</td></tr>'
          ? 1 : 0, 1, 0);
}

// ---- your files of the data folder and the upload (framework_plan.md, Section 86.18) -------------------------------------
async function dataFilesChecks() {
    console.log("your files and the upload");
    const DATA = {items: [{file: "files/speech.wav", bytes: 2000000, mtime: 1765900000},
                          {file: "sounds/tone 1.csv", bytes: 1500000, mtime: 1765900100}]};
    sandbox.fetch = async url => ({ok: true, json: async () => (url === "/api/data/files" ? DATA : url === "/api/presets" ? {items: []} : LISTING)});
    await run("refresh()");
    const html = $("data-files").innerHTML, rows = html.split("<tr>").slice(2);
    check("the table: a row per file, by its name relative to the data folder (rows)", rows.length, 2, 0);
    check("  its link named by the kind, the space escaped, and Delete (1 = yes)",
          rows[1].includes('<a href="/api/data/file/sounds/tone%201.csv" download title="Download sounds/tone 1.csv">CSV</a>') &&
          rows[1].includes('<button data-act="delete_file" data-name="sounds/tone 1.csv">Delete</button>') &&
          rows[0].includes(">WAV</a>") ? 1 : 0, 1, 0);
    check("  its size in a number cell and the columns of the other tables (1 = yes)",
          rows[1].includes('<td class="num">1.5 MB</td>') &&
          html.startsWith('<colgroup><col><col class="f-what"><col class="f-size"><col class="f-act"></colgroup>') ? 1 : 0, 1, 0);
    const nS = sent.length, nQ = confirms.length;
    run("onFolderClick")({target: {dataset: {act: "delete_file", name: "sounds/tone 1.csv"}}});
    check("Delete asks first, then sends files delete_file with the name (1 = yes)",
          confirms.length === nQ + 1 && /Delete sounds\/tone 1\.csv from the disk/.test(confirms[nQ]) &&
          sent.length === nS + 1 && sent[nS].type === "files" && sent[nS].action === "delete_file" &&
          sent[nS].name === "sounds/tone 1.csv" ? 1 : 0, 1, 0);
    // the upload: nothing chosen; a file that exists, replaced after the question; one kept
    $("up-file").files = [];
    await run("upload()");
    check("Upload with no file chosen: says so on its line (1 = yes)",
          $("up-msg").textContent === "Choose the files to upload first." && /status-error/.test($("up-msg").className) ? 1 : 0,
          1, 0);
    const posts = [];
    const file = {name: "tone 1.csv", size: 8};
    sandbox.fetch = async (url, opts) => {
        if (opts && opts.method === "POST") {
            posts.push({url, body: opts.body});
            const again = url.includes("replace=1");
            return {status: again ? 200 : 409, ok: again, json: async () => (again
                ? {ok: true, file: "sounds/tone 1.csv", message: "Uploaded sounds/tone 1.csv (0.0 MB)."}
                : {ok: false, exists: true, file: "sounds/tone 1.csv", message: "sounds/tone 1.csv exists in the data folder; upload again to replace it."})};
        }
        return {ok: true, json: async () => (url === "/api/data/files" ? DATA : url === "/api/presets" ? {items: []} : LISTING)};
    };
    $("up-dir").value = " sounds ";
    $("up-file").files = [file];
    const nQ2 = confirms.length;
    await run("upload()");
    check("Upload: the folder and the name in the request, the file as its body (1 = yes)",
          posts.length === 2 && posts[0].url === "/api/data/upload?dir=sounds&name=tone%201.csv" && posts[0].body === file ? 1 : 0, 1, 0);
    check("  a name that exists: asked, then sent again with replace=1 (1 = yes)",
          confirms.length === nQ2 + 1 && /sounds\/tone 1\.csv exists in the data folder\. Replace it\?/.test(confirms[nQ2]) &&
          posts[1].url.endsWith("&replace=1") ? 1 : 0, 1, 0);
    check(`  the line says what was done ("${$("up-msg").textContent}") (1 = yes)`,
          $("up-msg").textContent === "Uploaded sounds/tone 1.csv (0.0 MB)." && !/status-error/.test($("up-msg").className) ? 1 : 0,
          1, 0);
    const keepConfirm = sandbox.confirm;
    sandbox.confirm = () => false;
    posts.length = 0;
    $("up-file").files = [file];
    await run("upload()");
    sandbox.confirm = keepConfirm;
    check("  the question answered No: nothing sent again, the file kept (1 = yes)",
          posts.length === 1 && $("up-msg").textContent === "sounds/tone 1.csv kept as it was." ? 1 : 0, 1, 0);
}

listingChecks().then(() => {
    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
});
