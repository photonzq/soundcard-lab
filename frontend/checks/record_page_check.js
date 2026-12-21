// Runs the Record panel's script (web/record.js) in Node against a stand-in for the document and the WebSocket, feeds
// it the gateway's state messages (field `record`), operates its controls, and checks the messages it sends and the
// lists it shows; the name field cleared from the state once the recording started (ui_audit.md, FIL-12), and the lost
// connection (FIL-24). No browser and no gateway are used.
//
//     node frontend/checks/record_page_check.js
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

// ---- stand-ins: elements made from the markup the script writes into the panel --------------------------------------
const elements = {}, made = [];
function makeElement(tag, a) {
    const listeners = {};
    const el = {tagName: tag.toUpperCase(), id: a.id, dataset: {}, hidden: false, value: "", open: false,
                textContent: "", className: "", forId: a.for, _html: "",
                get innerHTML() { return this._html; },
                set innerHTML(v) { this._html = v; if (this === root) parse(v); },
                addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
                fire(type, ev) { (listeners[type] || []).forEach(fn => fn(ev || {})); },
                querySelector() { return null; },
                querySelectorAll(sel) {
                    const m = /^\[data-([\w-]+)\]$/.exec(sel);
                    return m ? made.filter(e => e.dataset[m[1]] !== undefined) : [];
                }};
    for (const k of Object.keys(a)) if (k.startsWith("data-")) el.dataset[k.slice(5)] = a[k];
    return el;
}
function attrsOf(text) {
    const a = {};
    for (const m of text.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) a[m[1]] = m[2] === undefined ? true : m[2];
    return a;
}
function parse(html) {
    for (const m of html.matchAll(/<(\w+)\b([^>]*)>/g)) {
        const a = attrsOf(m[2]);
        if (!a.id && !Object.keys(a).some(k => k.startsWith("data-"))) continue;
        const el = makeElement(m[1], a);
        if (m[1] === "select") {  // the selected option
            const body = html.slice(m.index, html.indexOf("</select>", m.index));
            const opts = [...body.matchAll(/<option value="([^"]*)"( selected)?/g)];
            el.value = (opts.find(o => o[2]) || opts[0])[1];
        } else if (typeof a.value === "string") el.value = a.value;
        made.push(el);
        if (a.id) elements[a.id] = el;
    }
}
const root = makeElement("div", {id: "rec-panel"});
elements["rec-panel"] = root;

const sent = [];
let socket = null;
class FakeSocket {
    constructor(url) { this.url = url; this.readyState = 1; socket = this; }
    send(m) { sent.push(JSON.parse(m)); }
}
FakeSocket.OPEN = 1;
const store = {};
const sandbox = {
    console, JSON, Object, Array, Math, Number, String, parseFloat, parseInt, isFinite,
    document: {getElementById: id => elements[id] || null},
    location: {host: "127.0.0.1:8765"},
    WebSocket: FakeSocket,
    setTimeout: () => {},
    sessionStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; }},
};
vm.createContext(sandbox);
for (const f of ["replies.js", "record.js"]) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const $ = id => elements[id];
const last = () => sent[sent.length - 1];
const deliver = m => socket.onmessage({data: JSON.stringify(m)});

console.log("record panel");
check("the panel is built inside #rec-panel (1 = its fields exist)",
      ["rec-streams", "rec-length", "rec-seconds", "rec-pre", "rec-dir", "rec-name", "rec-start"].every(id => $(id)) ? 1 : 0, 1, 0);
socket.onopen();
const v = last();
check("its socket asks for the state only (1 = views all off)",
      v.type === "views" && !v.scope && !v.spectrum && !v.spectrogram ? 1 : 0, 1, 0);
const labelOf = id => made.find(e => e.tagName === "LABEL" && e.forId === id);
check("until stopped: the length field and its label hidden (1 = yes)",
      $("rec-seconds").hidden && labelOf("rec-seconds").hidden ? 1 : 0, 1, 0);

const settingsIn = {streams: "input,output", seconds: null, pre: 0.5, dir: "D:\\rec"};
function stateMsg(over) {
    return {type: "state", record: Object.assign({settings: settingsIn, running: [], finished: [], starting: [],
                                                 message: "", level: "ok", default_dir: "C:\\x"}, over || {})};
}
deliver(stateMsg());
check("the fields follow the gateway's settings (1 = streams, pre, folder)",
      $("rec-streams").value === "input,output" && String($("rec-pre").value) === "0.5" && $("rec-dir").value === "D:\\rec" ? 1 : 0, 1, 0);
check("the box's summary states them (1 = yes)",
      $("rec-sum").textContent === "Recording: input and output, until stopped, from 0.5 s before the start, to D:\\rec" ? 1 : 0, 1, 0);

check("no size limit: the GB field and its label hidden (1 = yes)",
      $("rec-limit-gb").hidden && labelOf("rec-limit-gb").hidden ? 1 : 0, 1, 0);
$("rec-limit").value = "size";
$("rec-limit").fire("change");
check("a size limit: the GB field shown, the message carries 1 GB (1 = yes)",
      !$("rec-limit-gb").hidden && last().limit_gb === 1 ? 1 : 0, 1, 0);
$("rec-export").value = "h5";
$("rec-export").fire("change");
check("the export format goes to the gateway, and the summary names it (1 = h5, 'then HDF5')",
      last().export === "h5" && $("rec-sum").textContent.includes("at most 1 GB, then HDF5") ? 1 : 0, 1, 0);
// The estimate on two lines of fixed room (ui_audit.md, FIL-3): the size with the length and the rate, and the free
// space with how long it lasts, its live numbers in boxes; or that it does not fit, in the caution colour. Each line is
// one line (class msg-line) with its full text as its title; the rules are in the panel's information bubble.
const plain = el => el.innerHTML.replace(/<[^>]*>/g, "");
const est = () => ({size: plain($("rec-est-size")), free: plain($("rec-est-free")), sizeEl: $("rec-est-size"),
                    freeEl: $("rec-est-free")});
check("FIL-3: two estimate lines, each one line, in the panel before Record (1 = yes)",
      $("rec-est-size") && $("rec-est-free") && /msg-line/.test($("rec-est-size").className) &&
      /msg-line/.test($("rec-est-free").className) &&
      root.innerHTML.indexOf('id="rec-est-free"') < root.innerHTML.indexOf('id="rec-start"') ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1.2e11, free_seconds: 1.2e11 / 387200,
                             seconds: 2582.64, bytes: 1e9, limit_seconds: 2582.64},
                  settings: Object.assign({}, settingsIn, {limit_gb: 1, export: "h5"})}));
let e1 = est();
check(`FIL-3: the size line ("${e1.size}") (1 = 'Size: 1.00 GB, 43 min 3 s (387 kB/s)')`,
      e1.size === "Size: 1.00 GB, 43 min 3 s (387 kB/s)" && e1.sizeEl.title === e1.size ? 1 : 0, 1, 0);
check(`FIL-3: the free line ("${e1.free}") (1 = 'Free: 120.00 GB, about 86.1 h', numbers in boxes)`,
      e1.free === "Free: 120.00 GB, about 86.1 h" && e1.freeEl.title === e1.free &&
      (e1.freeEl.innerHTML.match(/class="fw"/g) || []).length === 2 && !/status-/.test(e1.freeEl.className) ? 1 : 0, 1, 0);
// The text of the panel's bubble as it reads, its heads' and items' tags left out (framework_plan.md, Section 78.6)
const aboutText = () => ((root.innerHTML.match(/id="rec-about" class="info-pop"[^>]*>([\s\S]*?)<\/span><\/h2>/) || [])[1] || "")
    .replace(/<[^>]*>/g, "");
check("FIL-3: the rules are not on the lines but in the panel's bubble (1 = yes)",
      !/size limit stops|needs about the same/.test(e1.size + e1.free) &&
      /Size limit set to Stop at a size stops it at Stop at \(GB\)/.test(aboutText()) &&
      /<h2>Record<button type="button" class="info" id="rec-about-i" data-info="rec-about"/.test(root.innerHTML) ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1.5e9, free_seconds: 3874,
                             seconds: 2582.64, bytes: 1e9, limit_seconds: 2582.64},
                  settings: Object.assign({}, settingsIn, {limit_gb: 1, export: "h5"})}));
e1 = est();
check(`FIL-3: a recording that would not fit with its export ("${e1.free}") (1 = said, caution colour)`,
      e1.free === "Does not fit: needs 2.00 GB with the HDF5 file, 1.50 GB free" &&
      e1.freeEl.className.includes("status-warning") && e1.freeEl.className.includes("msg-line") ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: null, streams: {}, free_bytes: null, free_seconds: null, seconds: null,
                             bytes: null, limit_seconds: null}}));
e1 = est();
check(`no rate yet ("${e1.size}" / "${e1.free}") (1 = said, the free line '-')`,
      e1.size.startsWith("Size: not known") && e1.free === "Free: -" ? 1 : 0, 1, 0);
deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1.2e11, free_seconds: 3e5, seconds: null,
                             bytes: null, limit_seconds: null}}));
check(`no length: the size per hour ("${est().size}") (1 = yes)`,
      est().size === "Size: 1.39 GB per hour (387 kB/s)" ? 1 : 0, 1, 0);
// Durations are rounded to whole seconds before they are split into minutes and seconds (ui_audit.md, FIL-28).
for (const [s, text] of [[119.6, "2 min 0 s"], [3599.6, "1.0 h"], [59.96, "1 min 0 s"], [59.94, "59.9 s"],
                         [2582.64, "43 min 3 s"]]) {
    deliver(stateMsg({estimate: {bytes_per_s: 387200, streams: {}, free_bytes: 1e9, free_seconds: s, seconds: null,
                                 bytes: null, limit_seconds: null}}));
    check(`${s} s of free space reads "${text}" (1 = yes)`, est().free.endsWith(`about ${text}`) ? 1 : 0, 1, 0);
}
// The third estimate line (interfaces.md, Section 15.5, the folder's file-size limit): its room always kept; the stream
// whose file reaches the folder's limit first, in the caution colour, without a length and with a length past it (not
// started); nothing for a length within it; on a disk without a limit, the WAV export's change to RF64, not a caution.
const fileLine = () => ({text: plain($("rec-est-file")), el: $("rec-est-file")});
check("the file-size line: a third one-line estimate line before Record (1 = yes)",
      $("rec-est-file") && /msg-line/.test($("rec-est-file").className) &&
      root.innerHTML.indexOf('id="rec-est-free"') < root.innerHTML.indexOf('id="rec-est-file"') &&
      root.innerHTML.indexOf('id="rec-est-file"') < root.innerHTML.indexOf('id="rec-start"') ? 1 : 0, 1, 0);
const stereo = {rate: 48000, channels: 2, bytes_per_s: 387200, file_seconds: 11184.81, wav_seconds: 11184.81};
const ntfsIn = {rate: 48000, channels: 2, bytes_per_s: 387200, file_seconds: null, wav_seconds: 11184.81};
for (const [what, est, settings, text, caution] of [
    ["FAT32, no length", {streams: {input: stereo}, file_limit_bytes: 4294967295, file_system: "FAT32", seconds: null},
     {export: "none"}, "FAT32 stops a file at 4.29 GB: the input stops after 3.1 h", true],
    ["FAT32, 3.5 h", {streams: {input: stereo}, file_limit_bytes: 4294967295, file_system: "FAT32", seconds: 12600},
     {export: "none"}, "Too long: FAT32 stops the input file at 4.29 GB (3.1 h); not started", true],
    ["FAT32, 1 h", {streams: {input: stereo}, file_limit_bytes: 4294967295, file_system: "FAT32", seconds: 3600},
     {export: "none"}, "", false],
    ["a FAT file system of no known name, no length", {streams: {output: stereo}, file_limit_bytes: 4294967295,
     file_system: null, seconds: null}, {export: "none"},
     "The folder's file system stops a file at 4.29 GB: the output stops after 3.1 h", true],
    ["NTFS, WAV export, no length", {streams: {input: ntfsIn}, file_limit_bytes: null, file_system: "NTFS",
     seconds: null}, {export: "wav"}, "The WAV export becomes RF64 past 3.1 h", false],
    ["NTFS, WAV export, 4 h", {streams: {input: ntfsIn}, file_limit_bytes: null, file_system: "NTFS", seconds: 14400},
     {export: "wav"}, "Exported as RF64: the input passes WAV's 4.29 GB at 3.1 h", false],
    ["NTFS, WAV export, 1 h", {streams: {input: ntfsIn}, file_limit_bytes: null, file_system: "NTFS", seconds: 3600},
     {export: "wav"}, "", false],
    ["NTFS, no export, no length", {streams: {input: ntfsIn}, file_limit_bytes: null, file_system: "NTFS",
     seconds: null}, {export: "none"}, "", false]]) {
    deliver(stateMsg({estimate: Object.assign({bytes_per_s: 387200, free_bytes: 1.2e11, free_seconds: 3e5, bytes: null,
                                               limit_seconds: null}, est),
                      settings: Object.assign({}, settingsIn, settings)}));
    const f = fileLine();
    check(`the file-size line, ${what} ("${f.text}") (1 = '${text}', ${caution ? "" : "not "}in the caution colour)`,
          f.text === text && f.el.title === text && /status-warning/.test(f.el.className) === caution &&
          /msg-line/.test(f.el.className) ? 1 : 0, 1, 0);
}
check("the bubble names the file-size limit and RF64 (1 = yes)",
      /file system limits a file's size[\s\S]*RF64/.test(aboutText()) ? 1 : 0,
      1, 0);
$("rec-limit").value = "none";
$("rec-limit").fire("change");
$("rec-export").value = "none";
$("rec-export").fire("change");

$("rec-length").value = "time";
$("rec-length").fire("change");
check("a set time: the length field and its label shown (1 = yes)",
      !$("rec-seconds").hidden && !labelOf("rec-seconds").hidden ? 1 : 0, 1, 0);
let m = last();
check("a settings message carries the length, 10 s by default (1 = yes)",
      m.type === "record" && !m.action && m.seconds === 10 && m.streams === "input,output" ? 1 : 0, 1, 0);
$("rec-name").value = " take 1 ";
$("rec-start").fire("click");
m = last();
check("Record: a start message with the settings and the trimmed name (1 = yes)",
      m.action === "start" && m.name === "take 1" && m.seconds === 10 && m.pre === 0.5 && m.dir === "D:\\rec" ? 1 : 0, 1, 0);

// A number field shown that is empty or out of range is named with its range, and nothing is sent (ui_audit.md,
// FIL-20; interfaces.md, Section 8.3): no recording until stopped for an empty length, none without the limit asked for.
const refusedWith = (what, text) => {
    const n = sent.length;
    $("rec-start").fire("click");
    check(`Record with ${what} sends nothing (messages)`, sent.length - n, 0, 0);
    check(`  and says "${text}" in the error colour (1 = yes)`,
          $("rec-msg").textContent === text && $("rec-msg").className.includes("status-error") ? 1 : 0, 1, 0);
};
$("rec-seconds").value = "";
refusedWith("an empty length", "Length (s): a number of at least 0.1");
deliver(stateMsg());
check("  the refusal stays through the next state message (1 = yes)",
      $("rec-msg").textContent === "Length (s): a number of at least 0.1" ? 1 : 0, 1, 0);
$("rec-seconds").value = "0";
refusedWith("a length of 0", "Length (s): a number of at least 0.1");
let nChange = sent.length;
$("rec-seconds").fire("change");
check("a change to a length of 0 is not stored either (messages)", sent.length - nChange, 0, 0);
$("rec-seconds").value = "10";
$("rec-limit").value = "size";
$("rec-limit-gb").value = "";
refusedWith("an empty size limit", "Stop at (GB): a number of at least 0.001");
$("rec-limit-gb").value = "1";
$("rec-pre").value = "-1";
refusedWith("a start in the past of -1 s", "Start in the past (s): a number from 0 to 3600");
$("rec-pre").value = "";
$("rec-seconds").value = "";
refusedWith("two fields wrong", "Length (s): a number of at least 0.1; Start in the past (s): a number from 0 to 3600");
$("rec-limit").value = "none";
$("rec-limit-gb").value = "";  // hidden with no size limit: not checked
$("rec-seconds").value = "10";
$("rec-pre").value = "0.5";
$("rec-name").value = "take 2";
$("rec-start").fire("click");
m = last();
check("with the fields right again Record sends the start (1 = yes)",
      m.action === "start" && m.name === "take 2" && m.seconds === 10 && m.limit_gb === null && m.pre === 0.5 ? 1 : 0, 1, 0);
check("  and the refusal is gone (1 = yes)", $("rec-msg").textContent === "" ? 1 : 0, 1, 0);

deliver(stateMsg({
    running: [{pid: 4242, name: "take-1", dir: "D:\\rec", alive: true, streams: [
                  {file: "take-1_input", frames: 96000, seconds: 2, frames_missed: 3, queue_seconds: 0.25, ended: null, error: null},
                  {file: "take-1_output", frames: 96000, seconds: 2, frames_missed: 0, queue_seconds: 0, ended: null, error: null}]},
              {pid: 99, name: "old", dir: "D:\\rec", alive: false, streams: []}],
    starting: ["take-2"],
    finished: [{file: "rec-a_input.json", name: "rec-a", stream: "input", device: "Mic <1>", started_utc: "", sample_rate: 48000,
                channels: 2, frames: 4800, seconds: 0.1, frames_missed: 0, ended: "complete", error: null, exported: null,
                exporting: false},
               {file: "rec-b_input.json", name: "rec-b", stream: "input", device: "Mic", started_utc: "", sample_rate: 48000,
                channels: 2, frames: 4800, seconds: 0.1, frames_missed: 0, ended: "stopped", error: null,
                exported: "rec-b_input.wav", exporting: false}],
    message: "Recording take-1 (process 4242) to D:\\rec."}));
const run = $("rec-running").innerHTML, done = $("rec-done").innerHTML;
const runText = run.replace(/<[^>]*>/g, "");  // the numbers sit in fixed-width boxes
check("running: take-1's two streams with their time, missed frames and queue (1 = yes; FIL-16)",
      run.includes("take-1") && runText.includes("input: 2.0 s, 3 missed frames, queue 0.25 s") &&
      runText.includes("output: 2.0 s, 0 missed frames") ? 1 : 0, 1, 0);
check("FIL-16: the line's groups never break inside, the length in a box of 12 characters (1 = yes)",
      run.includes('<span style="white-space: nowrap">input: <span class="fw" style="width:12ch">2.0 s</span></span>') &&
      run.includes('<span style="white-space: nowrap">queue <span class="fw" style="width:5ch">0.25</span> s</span>') ? 1 : 0,
      1, 0);
check("running: one Stop button for take-1, a Forget button for the recorder that is gone (1 = yes)",
      (run.match(/data-act="stop" data-pid="4242"/g) || []).length === 1 && run.includes('data-act="forget" data-pid="99"') ? 1 : 0, 1, 0);
check("running: a recorder still starting is listed (1 = yes)", run.includes("take-2") && run.includes("starting") ? 1 : 0, 1, 0);
check("finished: an Export button for rec-a, the WAV's name for rec-b (1 = yes)",
      done.includes('data-act="export" data-file="rec-a_input.json"') && done.includes("rec-b_input.wav") ? 1 : 0, 1, 0);
check("finished: a device name is escaped (1 = yes)", done.includes("Mic &lt;1&gt;") ? 1 : 0, 1, 0);
check("finished box's summary counts them (1 = yes)",
      $("rec-done-sum").textContent === "Finished recordings: the newest 2 in D:\\rec" ? 1 : 0, 1, 0);

// The exports' replies on their own line, under the start and stop replies (ui_audit.md, FIL-2).
const expLine = () => $("rec-export-msg") || {textContent: "(no such line)", className: ""};
check("no export reply: its line is empty (1 = yes)", expLine().textContent === "" ? 1 : 0, 1, 0);
deliver(stateMsg({message: "Recording take-1 (process 4242) to D:\\rec.",
                  export_message: "Export of rec-a_input to WAV failed: disk full", export_level: "error"}));
check("an export's failure shows on its own line in the error colour (1 = yes)",
      expLine().textContent === "Export of rec-a_input to WAV failed: disk full" &&
      expLine().className.includes("status-error") ? 1 : 0, 1, 0);
check("  and the start reply's plain confirmation 'Recording take-1 … to D:\\rec.' is not shown, its line kept (1 = yes)",
      $("rec-msg").textContent === "" && !$("rec-msg").hidden && !$("rec-msg").className.includes("status-error") ?
      1 : 0, 1, 0);
deliver(stateMsg({export_message: "Wrote rec-a_input.wav (WAV, 4800 frames).", export_level: "ok"}));
check("an export's success, a plain confirmation, leaves that line empty (1 = yes; ui_audit.md, FIL-12)",
      expLine().textContent === "" && !expLine().className.includes("status-error") ? 1 : 0, 1, 0);
check("the panel puts the export line right after the reply line (1 = yes)",
      root.innerHTML.indexOf('id="rec-export-msg"') > root.innerHTML.indexOf('id="rec-msg"') &&
      root.innerHTML.indexOf('id="rec-export-msg"') < root.innerHTML.indexOf('id="rec-running"') ? 1 : 0, 1, 0);

$("rec-running").fire("click", {target: {dataset: {act: "stop", pid: "4242"}}});
m = last();
check("Stop: a stop message for process 4242 (1 = yes)", m.action === "stop" && m.pid === 4242 ? 1 : 0, 1, 0);
$("rec-running").fire("click", {target: {dataset: {act: "forget", pid: "99"}}});
check("Forget: a forget message for process 99 (1 = yes)", last().action === "forget" && last().pid === 99 ? 1 : 0, 1, 0);
$("rec-done").fire("click", {target: {dataset: {act: "export", file: "rec-a_input.json"}}});
m = last();
check("Export: an export message naming the sidecar (1 = yes)", m.action === "export" && m.file === "rec-a_input.json" ? 1 : 0, 1, 0);
const n = sent.length;
$("rec-done").fire("click", {target: {dataset: {}}});
check("a click beside the buttons sends nothing", sent.length - n, 0, 0);

// Warnings of the recorder in the caution colour, errors in the error colour (ui_audit.md, FIL-30): missed frames, a
// stream that ended because the engine stopped or the stream reopened, and a write error with the disk's message.
deliver(stateMsg({
    running: [{pid: 4242, name: "take-1", dir: "D:\\rec", alive: true, streams: [
        {file: "take-1_input", frames: 96000, seconds: 2, frames_missed: 12, queue_seconds: 0.25, ended: null, error: null},
        {file: "take-1_output", frames: 96000, seconds: 2, frames_missed: 0, queue_seconds: 0, ended: "stream reopened",
         error: null},
        {file: "take-1_filtered", frames: 96000, seconds: 2, frames_missed: 0, queue_seconds: 0, ended: "write error",
         error: "disk full"}]}],
    finished: [{file: "rec-c_input.json", name: "rec-c", stream: "input", device: "Mic", started_utc: "", sample_rate: 48000,
                channels: 2, frames: 4800, seconds: 0.1, frames_missed: 7, ended: "engine stopped", error: null,
                exported: null, exporting: false}]}));
const run2 = $("rec-running").innerHTML, done2 = $("rec-done").innerHTML;
check("FIL-30: 12 missed frames in the caution colour (1 = yes)",
      /<span class="status-warning"><span class="fw"[^>]*>12<\/span> missed frames<\/span>/.test(run2) ? 1 : 0, 1, 0);
check("FIL-30: in the list above, 3 missed in the caution colour and 0 missed in the text colour (1 = yes)",
      /<span class="status-warning"><span class="fw"[^>]*>3<\/span> missed frames<\/span>/.test(run) &&
      !/status-warning"><span class="fw"[^>]*>0</.test(run) ? 1 : 0, 1, 0);
check("FIL-30: a stream reopened in the caution colour (1 = yes)",
      run2.includes('<span class="status-warning">stream reopened</span>') ? 1 : 0, 1, 0);
check("FIL-30: a write error in the error colour (1 = yes)", run2.includes('<span class="status-error">write error</span>') ? 1 : 0,
      1, 0);
check("FIL-16: the recorder's error on a line of its own, in the error colour, with its title (1 = yes)",
      run2.includes('<div class="small msg-line status-error" title="disk full">disk full</div>') &&
      !run2.includes("</span>; <span") ? 1 : 0, 1, 0);
const long = runDurText => {
    deliver(stateMsg({running: [{pid: 3, name: "long-1", dir: "D:\\rec", alive: true, streams: [
        {file: "long-1_input", frames: 1, seconds: runDurText, frames_missed: 0, queue_seconds: 0, ended: null, error: null}]}]}));
    return $("rec-running").innerHTML.replace(/<[^>]*>/g, "");
};
for (const [s, text] of [[59.94, "59.9 s"], [754.4, "12 min 34 s"], [100000, "27 h 46 min"], [3599.6, "1 h 0 min"]])
    check(`FIL-16: a running length of ${s} s reads "${text}" (1 = yes)`, long(s).includes(`input: ${text}, `) ? 1 : 0, 1, 0);
check("FIL-30: a finished recording's engine stop and missed frames in the caution colour (1 = yes)",
      done2.includes('<span class="status-warning">engine stopped</span>') &&
      done2.includes('<span class="status-warning">7 frames missed</span>') ? 1 : 0, 1, 0);
check("FIL-30: a complete recording keeps the text colour (1 = no colour on 'complete')",
      !/status-\w+">complete/.test(done) && done.includes("complete") ? 1 : 0, 1, 0);

// The lists are written only when their content changes, so that the focus and a click on Stop survive the state
// messages that come every second (ui_audit.md, FIL-18).
let writes = 0;
const runningEl = $("rec-running");
Object.defineProperty(runningEl, "innerHTML", {get() { return this._html; }, set(v) { writes++; this._html = v; },
                                               configurable: true});
const RUN = [{pid: 7, name: "take-9", dir: "D:\\rec", alive: true, streams: [
    {file: "take-9_input", frames: 4800, seconds: 1, frames_missed: 0, queue_seconds: 0.1, ended: null, error: null}]}];
deliver(stateMsg({running: RUN}));
const w1 = writes;
deliver(stateMsg({running: RUN}));
deliver(stateMsg({running: RUN}));
check("FIL-18: the running list is not written again while it does not change (writes)", writes - w1, 0, 0);
deliver(stateMsg({running: [Object.assign({}, RUN[0], {streams: [Object.assign({}, RUN[0].streams[0], {seconds: 2})]})]}));
check("FIL-18: a new length is written (writes)", writes - w1, 1, 0);

// The streams of the filtered input only while an input filter is on (interfaces.md, Section 9.1; ui_audit.md,
// FIL-27); a filtered stream the settings hold stays listed while it is chosen.
const filtOpts = made.filter(e => e.tagName === "OPTION" && e.dataset.filtered !== undefined);
const shownFilt = () => filtOpts.filter(o => !o.hidden).map(o => o.value).join(",");
check("FIL-27: three filtered choices in the list, hidden in the markup (1 = yes)",
      filtOpts.length === 3 && (root.innerHTML.match(/data-filtered hidden/g) || []).length === 3 ? 1 : 0, 1, 0);
deliver(Object.assign(stateMsg(), {filter: {active: false}}));
check(`FIL-27: no input filter: the filtered choices hidden (shown: "${shownFilt()}") (1 = none)`,
      shownFilt() === "" ? 1 : 0, 1, 0);
deliver(Object.assign(stateMsg(), {filter: {active: true}}));
check(`FIL-27: an input filter on: all three offered (shown: "${shownFilt()}") (1 = yes)`,
      shownFilt() === "filtered,filtered,output,input,filtered" ? 1 : 0, 1, 0);
$("rec-streams").value = "filtered,output";
$("rec-streams").fire("change");
deliver(Object.assign(stateMsg(), {filter: {active: false}}));
check(`FIL-27: the filter off while a filtered stream is chosen: that one stays (shown: "${shownFilt()}") (1 = yes)`,
      shownFilt() === "filtered,output" ? 1 : 0, 1, 0);
$("rec-streams").value = "input";
$("rec-streams").fire("change");
check("FIL-27: once another stream is chosen it leaves the list (1 = none shown)", shownFilt() === "" ? 1 : 0, 1, 0);
deliver(stateMsg());
check("FIL-27: a state without a filter field counts as no filter (1 = none shown)", shownFilt() === "" ? 1 : 0, 1, 0);

deliver(stateMsg({message: "take-3 did not record: no engine", level: "error"}));
check("an error reply is shown in the error colour (1 = yes)",
      $("rec-msg").className.includes("status-error") && $("rec-msg").textContent.includes("no engine") ? 1 : 0, 1, 0);
// FIL-19: the form follows the gateway's settings for a field the user is not in and has not changed: a value the
// page sent stays while the states carry it, and gives way to the gateway's when three states have not.
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10})}));
check("FIL-19: the set time the page sent, which the state carries, is kept (1 = yes)", $("rec-length").value === "time" ? 1 : 0,
      1, 0);
$("rec-pre").value = "2";
$("rec-pre").fire("change");  // sent; the stand-in gateway keeps 0.5
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10})}));
check("FIL-19: a sent value the state does not carry yet stays (1 = 2 kept)", String($("rec-pre").value) === "2" ? 1 : 0, 1, 0);
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10})}));
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10})}));
check(`FIL-19: after three states without it, the gateway's value (${$("rec-pre").value}) (1 = 0.5)`,
      String($("rec-pre").value) === "0.5" ? 1 : 0, 1, 0);
$("rec-pre").value = "1.5";
$("rec-pre").fire("input");  // typed, not sent
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10, pre: 0.25})}));
check("FIL-19: a value typed and not sent is not overwritten by the state (1 = 1.5 kept)",
      String($("rec-pre").value) === "1.5" ? 1 : 0, 1, 0);
$("rec-pre").value = "0.25";
$("rec-pre").fire("input");
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10, pre: 0.25, streams: "output"})}));
check("FIL-19: another window's change shows in a field not being edited (1 = streams 'output')",
      $("rec-streams").value === "output" ? 1 : 0, 1, 0);
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10, pre: 0.25, streams: "output", pre: 0.75})}));
check("FIL-19: a field typed back to the gateway's value follows the gateway again (1 = 0.75)",
      String($("rec-pre").value) === "0.75" ? 1 : 0, 1, 0);
deliver(stateMsg({settings: Object.assign({}, settingsIn, {seconds: 10})}));

// Replies by origin and kind (interfaces.md, Section 8.3; ui_audit.md, decision 4, FIL-12): the panel keeps a
// connection of its own, and shows the replies tagged with that connection's number, refusals and warnings only.
console.log("replies by origin and kind");
deliver({type: "page", id: 21});
check("the page message is taken by the panel's own tracker (its number 21; the page's own stays unset) (1 = yes)",
      vm.runInContext("ScmReplies.page", sandbox) === null ? 1 : 0, 1, 0);
const recSaid = (over, replies) => {
    const s = stateMsg(over);
    if (replies !== undefined) s.replies = replies;
    deliver(s);
    return {text: $("rec-msg").textContent, cls: $("rec-msg").className, exp: expLine().textContent};
};
const FAILED = {message: "take-3 did not record: no engine", level: "error"};
let rs = recSaid(FAILED, {"record.message": 5});
check("a failure of another page's (or panel's) request, number 5: not shown (1 = empty)", rs.text === "" ? 1 : 0, 1, 0);
rs = recSaid(FAILED, {"record.message": 21});
check("the same failure of this panel's request: shown, error colour (1 = yes)",
      rs.text === FAILED.message && rs.cls.includes("status-error") ? 1 : 0, 1, 0);
rs = recSaid(FAILED, {});
check("no tag in a tagging state, the gateway's own: shown (1 = yes)", rs.text === FAILED.message ? 1 : 0, 1, 0);
rs = recSaid(FAILED, {"record.message": -2});
check("a reply tagged -2, a request over an HTTP route: not shown (1 = empty)", rs.text === "" ? 1 : 0, 1, 0);
rs = recSaid(FAILED);
check("a state without replies: shown as before (1 = yes)", rs.text === FAILED.message ? 1 : 0, 1, 0);
rs = recSaid({message: "Asked recorder 4242 to stop.", level: "ok"}, {"record.message": 21});
check("this panel's plain 'Asked recorder 4242 to stop.': not shown (1 = empty)", rs.text === "" ? 1 : 0, 1, 0);
rs = recSaid({message: "take-4 ended: no output", level: "ok"}, {"record.message": 21});
check("'take-4 ended: no output' at the level ok: a warning, caution colour (1 = yes)",
      rs.text === "take-4 ended: no output" && rs.cls.includes("status-warning") ? 1 : 0, 1, 0);
const EXPF = {export_message: "Export of rec-a_input to WAV failed: disk full", export_level: "error"};
rs = recSaid(EXPF, {"record.export_message": 5});
check("an export's failure of number 5's request: not shown (1 = empty)", rs.exp === "" ? 1 : 0, 1, 0);
rs = recSaid(EXPF, {"record.export_message": 21});
check("an export's failure of this panel's request: shown (1 = yes)", rs.exp === EXPF.export_message ? 1 : 0, 1, 0);
rs = recSaid({export_message: "Exporting rec-a_input to WAV.", export_level: "ok"}, {"record.export_message": 21});
check("this panel's plain 'Exporting … to WAV.': not shown (1 = empty)", rs.exp === "" ? 1 : 0, 1, 0);
deliver(stateMsg());
$("rec-box").open = true;
$("rec-box").fire("toggle");
check("the settings box's open state is kept for the session (1 = stored)", store["open:rec-box"] === "1" ? 1 : 0, 1, 0);

// The name field is cleared from the state, once the recording it names has started (a recorder of that name in
// `running` that was not listed at the press, or a finished stream of that name that was not), not from the reply's
// text "Starting NAME …" (ui_audit.md, FIL-12).
console.log("the name field, cleared from the state");
const press = name => {
    $("rec-name").value = name;
    $("rec-start").fire("click");
    return last();
};
const T5 = {pid: 5555, name: "take-5", dir: "D:\\rec", alive: true, streams: []};
m = press("take-5");
check("Record sends the name (1 = yes)", m.action === "start" && m.name === "take-5" ? 1 : 0, 1, 0);
deliver(stateMsg({message: "Starting take-5 (process 5555).", starting: ["take-5"]}));
check("'Starting take-5 (process 5555).' with take-5 still starting: the name stays (1 = yes)",
      $("rec-name").value === "take-5" ? 1 : 0, 1, 0);
deliver(stateMsg({message: "Recording take-5 (process 5555) to D:\\rec.", running: [T5]}));
check("take-5 in the running list with a process not listed at the press: the name cleared (1 = yes)",
      $("rec-name").value === "" ? 1 : 0, 1, 0);
press("take-5");  // take-5 runs already (process 5555 listed at the press): the gateway refuses the name
deliver(stateMsg({message: "A recording named take-5 is already in D:\\rec; choose another name.", level: "error",
                  running: [T5]}));
check("the same name again while take-5 runs: refused, the name stays to be corrected (1 = yes)",
      $("rec-name").value === "take-5" ? 1 : 0, 1, 0);
press("bad name!");
deliver(stateMsg({message: "A name may hold letters, digits, dots, hyphens and underscores only.", level: "error",
                  running: [T5]}));
check("a refused name: it stays (1 = yes)", $("rec-name").value === "bad name!" ? 1 : 0, 1, 0);
press("short-1");
deliver(stateMsg({running: [T5], finished: [{file: "short-1_input.json", name: "short-1", stream: "input", device: "Mic",
                  started_utc: "", sample_rate: 48000, channels: 2, frames: 480, seconds: 0.01, frames_missed: 0,
                  ended: "complete", error: null, exported: null, exporting: false}]}));
check("a recording so short that it is finished before it is listed as running: the name cleared (1 = yes)",
      $("rec-name").value === "" ? 1 : 0, 1, 0);
press("take-7");
$("rec-name").value = "take-8";  // the user types the next name before the state comes
deliver(stateMsg({running: [T5, {pid: 7777, name: "take-7", dir: "D:\\rec", alive: true, streams: []}]}));
check("take-7 started after the user typed take-8: take-8 stays (1 = yes)", $("rec-name").value === "take-8" ? 1 : 0, 1, 0);
deliver(stateMsg({running: [T5]}));
$("rec-name").value = "";

// While the gateway is unreachable a click says so on the panel's reply line and sends nothing, and the running list
// shows "-" for its values with since when and why in each line's title (ui_audit.md, FIL-24; interfaces.md, 8.3).
console.log("the lost connection");
const NOT_SENT = "the gateway is not reachable; the last change was not sent";
const TAKE9 = {pid: 9, name: "take-9", dir: "D:\\rec", alive: true, streams: [
    {file: "take-9_input", frames: 4800, seconds: 12.5, frames_missed: 3, queue_seconds: 0.1, ended: null, error: null}]};
deliver(stateMsg({running: [TAKE9], starting: ["take-10"]}));
const liveText = () => runningEl.innerHTML.replace(/<[^>]*>/g, "");
check("connected: take-9's values in the running list (1 = yes)",
      liveText().includes("input: 12.5 s, 3 missed frames, queue 0.10 s") && liveText().includes("starting") ? 1 : 0, 1, 0);
socket.readyState = 3;
socket.onclose();
const staleTitle = (/title="([^"]*)"/.exec(runningEl.innerHTML) || [])[1] || "";
check(`connection lost: every value "-" (${liveText()}) (1 = yes)`,
      liveText().includes("input: -, - missed frames, queue - s") && !liveText().includes("12.5") &&
      !liveText().includes("starting") && runningEl.innerHTML.includes('data-act="stop" data-pid="9"') ? 1 : 0, 1, 0);
check(`  the line's title "${staleTitle}" says since when and why (1 = yes)`,
      /^no data since \d\d:\d\d:\d\d: the gateway is not reachable$/.test(staleTitle) ? 1 : 0, 1, 0);
const nLost = sent.length;
const notSentShown = () => $("rec-msg").textContent === NOT_SENT && $("rec-msg").className.includes("status-error") &&
    $("rec-msg").title === NOT_SENT;
$("rec-name").value = "take-11";
$("rec-start").fire("click");
check("Record while unreachable: nothing sent, the reply line says so in the error colour (1 = yes)",
      sent.length === nLost && notSentShown() ? 1 : 0, 1, 0);
$("rec-msg").textContent = "";
$("rec-running").fire("click", {target: {dataset: {act: "stop", pid: "9"}}});
check("Stop while unreachable: nothing sent, said on the reply line (1 = yes)",
      sent.length === nLost && notSentShown() ? 1 : 0, 1, 0);
$("rec-msg").textContent = "";
$("rec-pre").value = "1";
$("rec-pre").fire("change");
check("a changed setting while unreachable: nothing sent, said on the reply line (1 = yes)",
      sent.length === nLost && notSentShown() ? 1 : 0, 1, 0);
socket.readyState = 1;  // connected again
deliver(stateMsg({running: [TAKE9]}));
check("connected again: the running list's values are live (1 = yes)",
      liveText().includes("input: 12.5 s, 3 missed frames") && !/title="no data/.test(runningEl.innerHTML) ? 1 : 0, 1, 0);
check("  the note stays until the panel's next request (1 = yes)", notSentShown() ? 1 : 0, 1, 0);
check("  the start pressed while unreachable leaves the name alone (1 = take-11 kept)",
      $("rec-name").value === "take-11" ? 1 : 0, 1, 0);
$("rec-running").fire("click", {target: {dataset: {act: "stop", pid: "9"}}});
check("the next Stop goes out and the note goes (1 = yes)",
      last().action === "stop" && last().pid === 9 && $("rec-msg").textContent === "" ? 1 : 0, 1, 0);

// FIL-13: the options and labels without their explanations, which are in the panel's bubble and the list's title.
console.log("the panel's texts, the folder and the start in the past");
const exportList = (/<select id="rec-export"[^>]*>([\s\S]*?)<\/select>/.exec(root.innerHTML) || [])[1] || "";
const optionTexts = [...exportList.matchAll(/<option value="(none|wav|h5)"[^>]*>([^<]*)</g)].map(m => m[2]);
check(`FIL-13: the export options ("${optionTexts.join('", "')}") (1 = 'Nothing more', 'WAV', 'HDF5')`,
      optionTexts.join("|") === "Nothing more|WAV|HDF5" ? 1 : 0, 1, 0);
check("FIL-13: the export list's title says what each writes (1 = yes)",
      /<select id="rec-export" title="[^"]*RF64 past 4 GB[^"]*block records[^"]*">/.test(root.innerHTML) ? 1 : 0, 1, 0);
check("FIL-13: the name's label is 'Name', the default as placeholder (1 = yes)",
      /<label for="rec-name"[^>]*>Name<\/label>/.test(root.innerHTML) && $("rec-name").placeholder === undefined &&
      /id="rec-name" [^>]*type="text" placeholder="rec-yyyymmdd-hhmmss"/.test(root.innerHTML) ? 1 : 0, 1, 0);
// REN-15: the folder and the name over the form's whole width, their labels above them
check("REN-15: Folder and Name take the form's whole width (1 = yes)",
      /<label for="rec-dir" class="span-2">/.test(root.innerHTML) && /id="rec-dir" class="span-2"/.test(root.innerHTML) &&
      /<label for="rec-name" class="span-2">/.test(root.innerHTML) && /id="rec-name" class="span-2"/.test(root.innerHTML) ?
      1 : 0, 1, 0);
// FIL-4, FIL-17: the default folder is the field's placeholder, the field empty while the default is in force, and the
// summary names a folder only when it is another one.
deliver(stateMsg({settings: Object.assign({}, settingsIn, {dir: "C:\\x", seconds: null, pre: 0})}));
check(`FIL-17: the default folder in force: the field empty, the default its placeholder ("${$("rec-dir").placeholder}") (1 = yes)`,
      $("rec-dir").value === "" && $("rec-dir").placeholder === "C:\\x" ? 1 : 0, 1, 0);
check(`FIL-4: the summary does not name the default folder ("${$("rec-sum").textContent}") (1 = yes)`,
      !$("rec-sum").textContent.includes("C:\\x") && !$("rec-sum").textContent.includes(" to ") ? 1 : 0, 1, 0);
$("rec-dir").value = "";
$("rec-dir").fire("change");
check("FIL-17: an empty folder field is sent as empty, which the gateway takes as the default (1 = yes)",
      last().type === "record" && last().dir === "" ? 1 : 0, 1, 0);
for (let k = 0; k < 3; k++)  // the empty field sent waits up to three states for the gateway to carry it (FIL-19)
    deliver(stateMsg({settings: Object.assign({}, settingsIn, {dir: "E:\\takes", seconds: null, pre: 0})}));
check(`FIL-4: another folder is named ("${$("rec-sum").textContent}") (1 = yes)`,
      $("rec-sum").textContent.endsWith(", to E:\\takes") && $("rec-dir").value === "E:\\takes" ? 1 : 0, 1, 0);
// FIL-21: the start in the past at most as far back as the recorder reaches (record.pre_max_s), else 3600 s.
deliver(stateMsg({pre_max_s: 10.6234, settings: Object.assign({}, settingsIn, {seconds: null, pre: 0})}));
check(`FIL-21: the field's max follows the reach, rounded down to a tenth (${$("rec-pre").max}) (1 = 10.6)`,
      String($("rec-pre").max) === "10.6" ? 1 : 0, 1, 0);
$("rec-pre").value = "20";
refusedWith("a start 20 s in the past, beyond the reach", "Start in the past (s): a number from 0 to 10.6");
$("rec-pre").value = "5";
$("rec-pre").fire("change");
check(`FIL-21: within the reach the summary says it ("${$("rec-sum").textContent}") (1 = yes)`,
      $("rec-sum").textContent.includes(", from 5 s before the start") ? 1 : 0, 1, 0);
deliver(stateMsg({pre_max_s: 10.6234, settings: Object.assign({}, settingsIn, {seconds: null, pre: 30})}));
deliver(stateMsg({pre_max_s: 10.6234, settings: Object.assign({}, settingsIn, {seconds: null, pre: 30})}));
deliver(stateMsg({pre_max_s: 10.6234, settings: Object.assign({}, settingsIn, {seconds: null, pre: 30})}));
check(`FIL-21: a setting beyond the reach (another window's) reads as far as it goes ("${$("rec-sum").textContent}") (1 = yes)`,
      $("rec-sum").textContent.includes(", from 10.6 s before the start, as far as the ring reaches") ? 1 : 0, 1, 0);
deliver(stateMsg({pre_max_s: null, settings: Object.assign({}, settingsIn, {seconds: null, pre: 30})}));
check(`FIL-21: the reach not known: 3600 s as before (${$("rec-pre").max}) (1 = yes)`,
      String($("rec-pre").max) === "3600" && $("rec-sum").textContent.includes(", from 30 s before the start") ? 1 : 0, 1, 0);

// ---- recording on a trigger (recording.md, Section 7; interfaces.md, Section 15.6) ----
console.log("recording on a trigger");
const scopeTrig = {type: "edge", channel: 1, slope: "falling", level: 0.25, hysteresis: 0.01, low: -0.5, high: 0.5,
                   window_when: "exit", pulse_condition: "shorter", pulse_negative: false, width_min: 0.001,
                   width_max: 0.002, gen_tone: 0, gen_phase_deg: 0};
const trigSettings = (over, own) => Object.assign({}, settingsIn, {seconds: null, pre: 2, post: 10, limit_gb: null,
    trigger: Object.assign({}, scopeTrig, over || {}), trigger_own: !!own});
const trigEst = {bytes_per_s: 387200, event_bytes: 387200 * 12, streams: {}, free_bytes: 1e11, free_seconds: 3e5,
                 seconds: null, bytes: null, limit_seconds: null};
for (let k = 0; k < 4; k++) deliver(stateMsg({settings: trigSettings(), estimate: trigEst}));
check("the trigger's fields follow the gateway's, the scope's until set (1 = level 0.25, Ch2, falling, 1 ms)",
      String($("rec-tlevel").value) === "0.25" && String($("rec-tchan").value) === "1" &&
      $("rec-tslope").value === "falling" && String($("rec-tpmin").value) === "1" ? 1 : 0, 1, 0);
check(`the trigger's summary ("${$("rec-trig-sum").textContent}") (1 = the scope's, the two times)`,
      $("rec-trig-sum").textContent === "Trigger: falling edge on Ch2 at 0.25 FS (the scope's); 2 s before, 10 s after the last"
          ? 1 : 0, 1, 0);
check(`one event's least size ("${plain($("rec-trig-est"))}") (1 = 'Each event: at least 4.6 MB')`,
      plain($("rec-trig-est")) === "Each event: at least 4.6 MB" ? 1 : 0, 1, 0);
check("the edge's fields shown, the window's hidden (1 = yes)",
      !$("rec-tslope").hidden && !labelOf("rec-tslope").hidden && $("rec-twlow").hidden && labelOf("rec-twlow").hidden
          ? 1 : 0, 1, 0);
$("rec-pre").value = "3";
$("rec-pre").fire("change");
check("a change of another field sends no trigger (1 = pre 3, no trigger)",
      last().pre === 3 && last().trigger === undefined ? 1 : 0, 1, 0);
$("rec-tlevel").value = "0.3";
$("rec-tlevel").fire("change");
const tm = last().trigger || {};
check("a change of a trigger field sends the whole trigger (1 = level 0.3, Ch2, falling, 0.001 s, tone 0)",
      tm.level === 0.3 && tm.channel === 1 && tm.slope === "falling" && tm.width_min === 0.001 && tm.gen_tone === 0 &&
      tm.pulse_negative === false ? 1 : 0, 1, 0);
$("rec-ttype").value = "window";
$("rec-ttype").fire("change");
check("window: its fields shown, the edge's slope and level hidden, the hysteresis kept (1 = yes)",
      !$("rec-twlow").hidden && !$("rec-twwhen").hidden && $("rec-tslope").hidden && $("rec-tlevel").hidden &&
      !$("rec-thyst").hidden ? 1 : 0, 1, 0);
check("window: the trigger sent with type window (1 = yes)", last().trigger && last().trigger.type === "window" ? 1 : 0,
      1, 0);
$("rec-ttype").value = "generator";
$("rec-ttype").fire("change");
check("generator: the tone and phase shown, the channel hidden (1 = yes)",
      !$("rec-tgtone").hidden && !$("rec-tgphase").hidden && $("rec-tchan").hidden ? 1 : 0, 1, 0);
$("rec-ttype").value = "edge";
$("rec-ttype").fire("change");
$("rec-post").value = "0";
refusedWith("a time after the trigger of 0", "Time after the last trigger (s): a number from 0.001 to 86400");
$("rec-post").value = "10";
$("rec-name").value = "take";
$("rec-arm-once").fire("click");
check("Arm once sends arm, once, the name as the prefix and the times (1 = yes)",
      last().action === "arm" && last().mode === "once" && last().name === "take" && last().post === 10 &&
      last().pre === 3 ? 1 : 0, 1, 0);
$("rec-arm-repeat").fire("click");
check("Arm repeatedly sends arm, repeat (1 = yes)", last().action === "arm" && last().mode === "repeat" ? 1 : 0, 1, 0);
const armedRow = (t, streams) => ({pid: 77, name: "take", alive: true, streams: streams || [],
    trigger: Object.assign({mode: "repeat", state: "armed", armed: true, trigger_on: true, events: 0, event: null,
                            bursts: null, event_seconds: null, progress: null, post_seconds: 10, finished: [],
                            ended: null}, t)});
const runHtml = () => $("rec-running").innerHTML, armText = () => plain($("rec-running"));
const smallLines = () => (runHtml().match(/<div class="small/g) || []).length;
deliver(stateMsg({running: [armedRow({})], settings: trigSettings({}, true), estimate: trigEst}));
check(`armed, waiting ("${armText()}") (1 = Disarm and Stop, the state, an empty bar)`,
      /data-act="disarm" data-pid="77"/.test(runHtml()) && /data-act="stop" data-pid="77"/.test(runHtml()) &&
      armText().includes("Armed repeatedly, waiting; 0 events") &&
      /<progress max="1" value="0"><\/progress>/.test(runHtml()) ? 1 : 0, 1, 0);
const waitingLines = smallLines();
deliver(stateMsg({running: [armedRow({state: "recording", event: 3, bursts: 2, event_seconds: 4.2, progress: 0.3,
                                      events: 2}, [{file: "take-20261217-101010-3_input", frames_missed: 0}])],
                  settings: trigSettings({}, true), estimate: trigEst}));
check(`an event ("${armText()}") (1 = its number, length, bursts, the bar at 0.3, 3.0 of 10.0 s)`,
      armText().includes("Event 3: 4.2 s, 2 bursts") && /<progress max="1" value="0.3"><\/progress>/.test(runHtml()) &&
      armText().includes("3.0 of 10.0 s") ? 1 : 0, 1, 0);
check(`the armed lines keep their number during an event (${smallLines()} vs ${waitingLines}) (1 = the same)`,
      smallLines() === waitingLines ? 1 : 0, 1, 0);
$("rec-running").fire("click", {target: {dataset: {act: "disarm", pid: "77"}}});
check("Disarm sends disarm with the process (1 = yes)", last().action === "disarm" && last().pid === 77 ? 1 : 0, 1, 0);
deliver(stateMsg({running: [armedRow({state: "recording, disarmed", armed: false, event: 3, bursts: 2,
                                      event_seconds: 6.0, progress: 0.9, events: 2})],
                  settings: trigSettings({}, true), estimate: trigEst}));
check(`disarmed during an event ("${armText()}") (1 = no Disarm, Stop kept, said)`,
      !/data-act="disarm"/.test(runHtml()) && /data-act="stop" data-pid="77"/.test(runHtml()) &&
      armText().includes(", disarmed") ? 1 : 0, 1, 0);
deliver(stateMsg({running: [armedRow({trigger_on: false})], settings: trigSettings({}, true), estimate: trigEst}));
check(`armed with no trigger in the engine ("${armText()}") (1 = said, in the caution colour)`,
      /status-warning">Armed repeatedly, but no trigger is set in the engine/.test(runHtml()) ? 1 : 0, 1, 0);
deliver(stateMsg({running: [], settings: trigSettings({}, true), estimate: trigEst}));
check(`the panel's own trigger: the summary drops "the scope's" ("${$("rec-trig-sum").textContent}") (1 = yes)`,
      !$("rec-trig-sum").textContent.includes("the scope's") ? 1 : 0, 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
