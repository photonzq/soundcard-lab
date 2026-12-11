// Runs the Files page's script (web/replies.js and web/files.js, as files.html loads them) in Node against stand-ins for
// the browser's document, fetch and WebSocket, feeds it state messages with the field `files`, and checks the Snapshots
// panel's reply line (interfaces.md, Section 8.3; ui_audit.md, decision 4, FIL-11, FIL-12): a reply tagged for this
// page's connection or not tagged at all (the gateway's own), never one tagged for another page or for an HTTP route
// (-2: another page's Snapshot button), and a refusal only, in the error colour, its line kept. The Record panel's replies (record.js)
// are checked in record_page_check.js. No browser, gateway or engine is used.
//
//     node frontend/checks/files_replies_check.js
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

// ---- stand-ins ------------------------------------------------------------------------------------------------------
const elements = {};
function element(id) {
    const listeners = {};
    elements[id] = {id, textContent: "", title: "", className: "", hidden: false, checked: false, value: "",
                    innerHTML: "", dataset: {}, style: {}, open: false,
                    addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
                    fire(t, ev) { (listeners[t] || []).forEach(fn => fn(ev || {target: this})); }};
    return elements[id];
}
const html = fs.readFileSync(path.join(WEB, "files.html"), "utf8");
for (const m of html.matchAll(/\bid="([\w-]+)"/g)) element(m[1]);
let socket = null;
const sent = [];
class FakeSocket {
    constructor() { this.readyState = 1; socket = this; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;
const sandbox = {
    console, JSON, Object, Array, Math, Number, String, parseInt, Map, Set, Date,
    document: {getElementById: id => elements[id] || element(id), activeElement: null},
    location: {host: "127.0.0.1:8765"},
    WebSocket: FakeSocket,
    fetch: () => new Promise(() => {}),  // the folder's listing never comes: not what is checked here
    setTimeout: () => 0,
    setInterval: () => 0,
    confirm: () => true,
    sessionStorage: {getItem: () => null, setItem() {}},
};
vm.createContext(sandbox);
for (const f of ["replies.js", "files.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const deliver = m => socket.onmessage({data: JSON.stringify(m)});
const line = () => ({text: elements["snap-msg"].textContent, cls: elements["snap-msg"].className,
                     kept: !elements["snap-msg"].hidden});
function filesState(message, level, replies) {
    const s = {type: "state", status: "running", level: "ok",
               files: {autosave: false, formats: ["csv"], hdf5: false, message, level, items: [], available: []}};
    if (replies !== undefined) s.replies = replies;
    return s;
}

// ---- the reply line -------------------------------------------------------------------------------------------------
console.log("the Snapshots panel's reply line");
check("files.html loads replies.js before record.js and files.js (1 = yes)",
      yes(html.indexOf("/static/replies.js") >= 0 && html.indexOf("/static/replies.js") < html.indexOf("/static/record.js") &&
          html.indexOf("/static/record.js") < html.indexOf("/static/files.js")), 1, 0);
socket.onopen();
check("the page's socket asks for the state only (1 = yes)", yes(sent[0] && sent[0].type === "views" && !sent[0].scope), 1, 0);
deliver({type: "page", id: 6});
check("the page message is taken: this page is connection 6", vm.runInContext("ScmReplies.page", sandbox), 6, 0);
const NOTHING = "Nothing to take: no trace has arrived yet.";
deliver(filesState(NOTHING, "error", {"files.message": 3}));
check("a Snapshot refused on page 3: not shown here, its line kept (1 = yes; FIL-11)",
      yes(line().text === "" && line().kept), 1, 0);
deliver(filesState(NOTHING, "error", {"files.message": -2}));
check("a Snapshot of another page through the HTTP route (tagged -2): not shown here (1 = yes; FIL-11)",
      yes(line().text === "" && line().kept), 1, 0);
deliver(filesState(NOTHING, "error", {}));
check("a reply without a tag in a tagging state, the gateway's own: shown (1 = yes)",
      yes(line().text === NOTHING && /status-error/.test(line().cls)), 1, 0);
deliver(filesState(NOTHING, "error", {"files.message": 6}));
check("the same refusal of this page's Take a snapshot: shown, in the error colour (1 = yes)",
      yes(line().text === NOTHING && /status-error/.test(line().cls)), 1, 0);
deliver(filesState(NOTHING, "error"));
check("a state without replies: shown as before (1 = yes)", yes(line().text === NOTHING), 1, 0);
for (const plain of ["Took snap-20261211-120000 (scope, spectrum), saved to D:\\data\\snapshots\\snap-20261211-120000.",
                     "Saved 3 snapshots.", "Discarded.", "Deleted snapshot snap-1.", "Deleted recording rec-a (4 files)."]) {
    deliver(filesState(plain, "ok", {"files.message": 6}));
    check(`this page's plain '${plain}': not shown (1 = yes; FIL-12)`, yes(line().text === "" && !/status-/.test(line().cls)),
          1, 0);
}
const GONE = "That snapshot is no longer in the history.";
deliver(filesState(GONE, "ok", {"files.message": 6}));
check("'That snapshot is no longer in the history.', which Discard gives at the level ok: shown as a refusal (1 = yes)",
      yes(line().text === GONE && /status-error/.test(line().cls)), 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
