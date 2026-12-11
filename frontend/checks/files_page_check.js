// Runs the Files page's script (web/files.js) in Node against a stand-in for the document, the WebSocket and fetch,
// feeds it the gateway's state (field `files`) and a listing of the data folder, and checks what the page shows: the
// saving summary before the first state (ui_audit.md, FIL-29), the tables' action cells in the text font with Zip and
// Delete in every row, Delete disabled while a recording runs (FIL-7, FIL-25, FIL-26), the recorder's warnings and
// errors in their colours (FIL-30), and that the lists and tables are written only when their content changes (FIL-18).
// No browser and no gateway are used.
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
const sandbox = {
    console, JSON, Object, Array, Math, Number, String, Map, parseInt, isFinite, Date,
    document: {getElementById: id => elements[id] || null, activeElement: null},
    location: {host: "127.0.0.1:8765"},
    WebSocket: FakeSocket,
    fetch: async () => ({ok: false}),  // the listing is given to showListing directly below
    setTimeout: () => 0,
    setInterval: () => 0,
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
const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
check("FIL-7: style.css gives the Size cells a least width and the action cells one line at the right (1 = yes)",
      /#rec-files td\.num, #snap-files td\.num \{ width: 11ch; \}/.test(css) &&
      /#rec-files td\.act, #snap-files td\.act \{ text-align: right; white-space: nowrap; \}/.test(css) ? 1 : 0, 1, 0);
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

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
