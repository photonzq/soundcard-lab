// The Files page (notes/framework/interfaces.md, Section 8.2), after LabOne's File Manager and history lists: the
// Record panel (record.js), the snapshots of the results with their history, links that download each current result
// as CSV, and the data folder's recordings, snapshots, presets and your own files with their downloads and Delete, and
// the upload of files into the data folder.
//
// The snapshots' history and options travel in the gateway's state (field `files`) and change with `files` messages;
// the folder's contents come from GET /api/files, its presets from GET /api/presets and your files from
// GET /api/data/files, read every three seconds (every second during conversion) and after each change. A preset's
// Delete is a `preset` message (framework_plan.md, Section 86.13), an upload is POST /api/data/upload (Section 86.18).
// Downloads are plain links to the gateway (/api/trace, /api/download, /api/zip, /api/wav), so the browser
// saves them in its download folder as it saves any file.
//
// Each panel answers on its own line (interfaces.md, Section 8.3; ui_audit.md, FIL-10): the Snapshots panel on
// #snap-msg with the gateway's `files.message`, the data folder on #files-msg, beside its tables, with the gateway's
// `files.folder_message`. A click while the gateway is unreachable says so on the line of the panel clicked
// (FIL-24).
"use strict";

const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
// The current results as the pages name them, grouped by the page that shows them (ui_audit.md, FIL-14): the page's
// link name, then each result's name on that page, with what it holds in the link's title.
const TRACE_PAGES = [
    ["Scope and spectrum", [
        ["scope", "Scope", "The input's samples of the scope's trace shown, at full rate, with the time from the trigger"],
        ["spectrum", "Spectrum", "The spectrum in dBFS, with the cross-spectrum's row while it is on"],
        ["measurements", "Measurements", "The measurements of the main page, a row each"]]],
    ["Generator", [
        ["out_scope", "Output in time", "The generator page's preview of the output in time"],
        ["out_spectrum", "Output spectrum", "The generator page's preview of the output's spectrum"]]],
    ["FRA", [
        ["fra", "Stepped sine", "The FRA page's stepped-sine result: gain, phase, coherence and distortion per frequency"],
        ["fra_impulse", "Impulse response", "The impulse response of the FRA page's newest swept measurement"],
        ["fra_gated", "Impulse gate", "The response of the gated impulse, the newest one a page asked for"]]],
    ["Lock-in", [
        ["lockin", "Demodulators", "The lock-in's newest snapshot: a row per demodulator"],
        ["lockin_stream", "History", "The lock-in's history: X and Y of each demodulator with a value in it, against time"]]],
    ["Impedance", [
        ["impedance", "Result", "The Impedance page's corrected sweep with every representation and the flags, naming " +
            "the calibration set and the steps skipped"]]],
    ["Meters", [["meters", "Meters", "The newest interval of the meters: a row per quantity, a column per input channel"],
        ["meters_log", "Trend log", "The gateway's log of the Meters trend's traces, in full-scale units: a row per value"]]],
    ["Correlation", [["correlation", "Correlations",
                      "The correlation page's rows against lag while entries run, with each row's automatic peak"]]],
];
// fmsg: the state message that brought fstate, for the replies' tags (replies.js)
let ws = null, fstate = null, fmsg = null, optsSynced = false, listing = null;
let pmsg = null;  // the state message that brought the presets' reply (a Delete of the Presets table refused)
// the state message that brought the Calibration and Impedance pages' replies (a Delete of the Calibrations or the
// Impedance fixture sets table refused; framework_plan.md, Section 97)
let cimsg = null;

// The lost connection in the words of every page (header.js): a change the page could not send, and the age of data
// that stopped coming (interfaces.md, Section 8.3).
const UNREACHABLE = "the gateway is not reachable";
const NOT_SENT = UNREACHABLE + "; the last change was not sent";
const clock = t => new Date(t).toTimeString().slice(0, 8);

// The page's own note per line, "snap" (the Snapshots panel) or "folder" (the data folder): NOT_SENT after a click
// that could not be sent, until that panel's next request goes out.
const notes = {snap: "", folder: ""};
const connected = () => Boolean(ws && ws.readyState === WebSocket.OPEN);

// Sends a request of the panel `line`; true when it went to the gateway.
function send(m, line) {
    if (connected()) {
        ws.send(JSON.stringify(m));
        if (line && notes[line]) {
            notes[line] = "";
            showLine(line);
        }
        return true;
    }
    if (line) notSent(line);
    return false;
}

function notSent(line) {
    notes[line] = NOT_SENT;
    showLine(line);
}

function showLine(line) {
    if (line === "snap") showSnapLine();
    else showFolderLine();
}

// Sizes always in MB with one decimal, so that a column of them lines up and keeps its unit (interfaces.md, Section 9).
function size(b) {
    return (b / 1e6).toFixed(1) + " MB";
}

function link(href, text, title) {
    return `<a href="${esc(href)}" download${title ? ` title="${esc(title)}"` : ""}>${esc(text)}</a>`;
}

// The lists and tables are written again every second or every three seconds. So that the focus, a selection and a
// click on a button survive (ui_audit.md, FIL-18), an element's content is written only when its HTML differs from
// what was written last, and then only the nodes that changed, as showIn does in plot.js (which this page does not
// load); an element holding the user's selection is left as it is until the selection goes.
const written = new Map();
function selectionIn(el) {
    const s = typeof getSelection === "function" ? getSelection() : null;
    if (!s || s.isCollapsed || !s.rangeCount || typeof el.contains !== "function") return false;
    return el.contains(s.anchorNode) || el.contains(s.focusNode);
}
function morphNodes(a, b) {
    const an = a.childNodes, bn = b.childNodes;
    if (an.length !== bn.length) { a.replaceChildren(...Array.from(bn, n => n.cloneNode(true))); return; }
    for (let i = 0; i < an.length; i++) {
        const x = an[i], y = bn[i];
        if (x.nodeType !== y.nodeType || x.nodeName !== y.nodeName) { a.replaceChild(y.cloneNode(true), x); continue; }
        if (x.nodeType === 3) { if (x.data !== y.data) x.data = y.data; continue; }
        if (x.nodeType !== 1) continue;
        for (const at of Array.from(y.attributes)) if (x.getAttribute(at.name) !== at.value) x.setAttribute(at.name, at.value);
        for (const at of Array.from(x.attributes)) if (!y.hasAttribute(at.name)) x.removeAttribute(at.name);
        morphNodes(x, y);
    }
}
function rebuild(el, html) {
    if (written.get(el) === html || selectionIn(el)) return;
    written.set(el, html);
    const t = el.childNodes && typeof el.replaceChildren === "function" ? document.createElement("template") : null;
    if (!t || !t.content) { el.innerHTML = html; return; }  // (the checks' stand-in elements)
    t.innerHTML = html;
    morphNodes(el, t.content);
}

// How a recorded stream ended (interfaces.md, Section 15.5): "complete" and "stopped" in the text colour, the engine
// stopping or the stream reopening in the caution colour, a write error in the error colour; missed frames in the
// caution colour (ui_audit.md, FIL-30).
const ENDED_CLASS = {"engine stopped": "status-warning", "stream reopened": "status-warning", "write error": "status-error"};
function endedHtml(ended) {
    const cls = ENDED_CLASS[ended];
    return cls ? `<span class="${cls}">${esc(ended)}</span>` : esc(ended);
}

// ---- snapshots ------------------------------------------------------------------------------------------------------

function sendOptions() {
    const formats = [];
    if ($("snap-csv").checked) formats.push("csv");
    if ($("snap-h5").checked && !$("snap-h5").hidden) formats.push("hdf5");
    send({type: "files", action: "options", autosave: $("snap-auto").checked, formats}, "snap");
}

function optsSummary(f) {
    const names = f.formats.map(x => x === "csv" ? "CSV" : "HDF5").join(" and ");
    return `Saving: ${f.autosave ? "at once" : "when asked"}, as ${names || "CSV"}`;
}

// The Snapshots panel's reply line: the gateway's reply to this page's own request or its own (replies.js;
// interfaces.md, Section 8.3; ui_audit.md, FIL-11), a refusal only: one at the level "error" (files.cpp: "Nothing to
// take: no trace has arrived yet.", a save's failure), or "That snapshot is no longer in the history.", which Discard
// gives at the level "ok". The plain confirmations ("Took snap-… (11 results), saved.", "Saved 3 snapshots.",
// "Discarded.") are not shown (FIL-12). The data folder's deletions answer on the folder's line (folderReply).
function filesReply(m, f) {
    const t = f && f.message && ScmReplies.mine(m, "files.message") ? f.message : "";
    return t && (f.level === "error" || /no longer in the history/.test(t)) ? t : "";
}

// A message line written only where it changed, so that a selection in it survives the state messages.
function setLine(msg, text, cls) {
    if (msg.textContent !== text) msg.textContent = text;
    if (msg.title !== text) msg.title = text;
    if (msg.className !== cls) msg.className = cls;
}

// The line under the Snapshots panel's buttons: the page's own note, else the gateway's refusal. One line, cut with an
// ellipsis (style.css), the full text as its title.
function showSnapLine() {
    const text = notes.snap || filesReply(fmsg, fstate);
    setLine($("snap-msg"), text, "small" + (text ? " status-error" : ""));
}

function showFiles(f, m) {
    fstate = f;
    fmsg = m;
    if (f.folder_level === "error" && f.norm_request && ScmReplies.mine(m, "files.folder_message"))
        normalizationFailed(f.norm_request);
    // the boxes show what the gateway saves at every state (usability review 3.4): a change made on another page, or the
    // gateway's falling back to CSV when both are unticked, shows here; a box the user is on keeps its tick
    const keep = el => document.activeElement === el;
    if (!keep($("snap-auto"))) $("snap-auto").checked = f.autosave;
    if (!keep($("snap-csv"))) $("snap-csv").checked = f.formats.includes("csv");
    if (!keep($("snap-h5"))) $("snap-h5").checked = f.formats.includes("hdf5");
    $("snap-h5").hidden = $("snap-h5-label").hidden = !f.hdf5;  // HDF5 only where the gateway has h5py
    optsSynced = true;
    $("snap-opts-sum").textContent = optsSummary(f);
    $("snap-opts-sum").title = $("snap-opts-sum").textContent;
    showSnapLine();
    showFolderLine();
    // One row per snapshot, of a fixed height (that of its buttons), so that Save giving way to "saved" moves nothing:
    // its name, how many results it holds with their names in the title, and Save and Discard or "saved" (ui_audit.md,
    // FIL-8).
    const LINE = 'style="display: flex; align-items: center; gap: 8px; height: 26px; margin-top: 2px"';
    rebuild($("snap-list"), f.items.map(s => {
        const act = s.saved ? `<span class="small">saved</span>` :
            `<span><button data-act="save" data-id="${s.id}">Save</button> <button data-act="discard" data-id="${s.id}">Discard</button></span>`;
        const n = s.traces.length, what = s.traces.map(t => t.key).join(", ");
        return `<div ${LINE}><span style="white-space: nowrap">${esc(s.name)}</span>` +
               `<span class="small" style="flex: 1; white-space: nowrap" title="${esc(what)}">${n} result${n === 1 ? "" : "s"}</span>` +
               `${act}</div>`;
    }).join(""));
    $("snap-save-all").hidden = !f.items.some(s => !s.saved);
    // The links by the page that shows each result, in that page's words (FIL-14).
    const have = new Set(f.available);
    const groups = TRACE_PAGES.map(([page, list]) => [page, list.filter(([k]) => have.has(k))]).filter(([, l]) => l.length);
    const named = new Set(TRACE_PAGES.flatMap(([, l]) => l.map(([k]) => k)));
    const other = f.available.filter(k => !named.has(k));  // a result a newer gateway offers that this page does not name
    if (other.length) groups.push(["Other", other.map(k => [k, k, ""])]);
    rebuild($("trace-links"), groups.length ? groups.map(([page, list]) => `<div>${esc(page)}: ` +
        list.map(([k, name, title]) => link(`/api/trace/${k}.csv`, name, title)).join(", ") + "</div>").join("") :
        "No result has arrived yet.");
}

// ---- the data folder ------------------------------------------------------------------------------------------------

// A recording's WAV and HDF5 files: a plain download once the export exists; before that the gateway first writes the
// file into the data folder, which takes a while for a long recording, so the link says so (usability review 5.5).
// While an export runs, the gateway's or one this page asked for, its progress stands in the link's place, in the
// recording's row (ui_audit.md, FIL-6, FIL-22, FIL-23): the share written so far, which the listing reads from the
// export's temporary file, in a fixed box. A second click while it runs does nothing (the link is gone; the gateway
// refuses a second request too), and an export that ends without its file is said on the folder's line.
const KINDS = {wav: {label: "WAV", route: "wav", ext: ".wav"}, h5: {label: "HDF5", route: "h5", ext: ".h5"}};
const exporting = new Map();  // "SIDECAR|wav" or "SIDECAR|h5" -> {name, stream, kind, at, seen}: this page's exports
let exportFailed = "";  // the folder line's note of an export of this page's that ended without its file

function exportCell(name, s, kind) {
    const k = KINDS[kind], href = `/api/${k.route}/${s.sidecar}`, file = s.sidecar.replace(/\.json$/, k.ext);
    if (s[kind]) return link(href, k.label);
    if (s[kind + "_exporting"] || exporting.has(s.sidecar + "|" + kind)) {
        const done = s[kind + "_done"];
        const pct = typeof done === "number" ? String(Math.floor(100 * done)) : "-";
        return `<span style="white-space: nowrap" title="${esc(`Writing ${file} into the data folder; the download ` +
               "starts when it is done")}">${k.label} <span class="fw" style="width:3ch">${pct}</span> %</span>`;
    }
    return `<a href="${esc(href)}" download data-export="${kind}" data-side="${esc(s.sidecar)}" ` +
           `data-name="${esc(name)}" data-stream="${esc(s.stream)}" ` +
           `title="${esc(`Writes ${file} into the data folder first, then downloads it; a long recording takes a while`)}"` +
           `>Export as ${k.label}</a>`;
}

// A stream's normalized copy for listening in other programs (framework_plan.md, Section 164.4, the user's choices):
// Normalize asks the gateway to add NAME_STREAM.norm.wav to the recording, 24-bit, one gain for all its channels that
// brings its largest sample to −1 dBFS; the recording's own files stay as they are. While the copy is made, its share
// done stands in the button's place, as an export's does; once it is there, a link downloads it, the gain in its
// title. The 5 s grace period covers a click awaiting acknowledgement. Once the gateway reports the task, only
// the listing tells us how long it runs. Other pages can start tasks too.
const normalizing = new Map();  // sidecar -> {request, at, seen} for clicks on this page
let nextNormRequest = 0;

function normCell(s, blocked) {
    const file = s.sidecar.replace(/\.json$/, ".norm.wav");
    // The last block can reach 100% before close and rename succeed. Only a published file gets a link.
    if (s.norm) return link(`/api/download/${file}`, "Normalized WAV", s.norm_note || file);
    if (s.norm_making || normalizing.has(s.sidecar)) {
        const pct = s.norm_making && typeof s.norm_done === "number" ? String(Math.floor(100 * s.norm_done)) : "-";
        const title = `Preparing ${file}. The download link will appear when the file is ready.`;
        return `<span style="white-space: nowrap" title="${esc(title)}">Normalize ` +
               `<span class="fw" style="width:3ch">${pct}</span> %</span>`;
    }
    if (blocked) return `<button type="button" disabled title="${esc(blocked)}">Normalize</button>`;
    return `<button type="button" data-act="normalize" data-side="${esc(s.sidecar)}" ` +
           `title="${esc(`Adds ${file} to the recording, its largest sample at −1 dBFS`)}">Normalize</button>`;
}

function followNormalizing() {
    if (!listing || !normalizing.size) return;
    const streams = new Map();
    for (const r of listing.recordings) for (const s of r.streams) streams.set(s.sidecar, s);
    for (const [side, pending] of normalizing) {
        const s = streams.get(side);
        if (s?.norm_making && !s.norm) pending.seen = true;
        else if (!s || s.norm || pending.seen || Date.now() - pending.at > 5000) normalizing.delete(side);
    }
}

// State messages repeat the last folder reply. Match the click as well as the page, even if the user retries
// the same file or two streams fail with identical text. A worker failure can follow a listing still showing
// progress, so ask for a fresh listing then. An immediate refusal can restore the button from the current one.
function normalizationFailed(request) {
    for (const [side, pending] of normalizing) {
        if (pending.request !== request) continue;
        normalizing.delete(side);
        if (pending.seen) refresh();
        else if (listing) showListing(listing);
        return;
    }
}

// The exports this page started, against the new listing: one whose file the listing shows is done; one the gateway
// runs is seen; one that does not run and has no file, once seen or 5 s after the click, ended without it.
function followExports() {
    if (!listing || !exporting.size) return;
    const streams = new Map();
    for (const r of listing.recordings) for (const s of r.streams) streams.set(s.sidecar, s);
    for (const [key, e] of [...exporting.entries()]) {
        const s = streams.get(key.slice(0, key.lastIndexOf("|")));
        if (!s || s[e.kind]) { exporting.delete(key); continue; }
        if (s[e.kind + "_exporting"]) { e.seen = true; continue; }
        if (e.seen || Date.now() - e.at > 5000) {
            exporting.delete(key);
            exportFailed = `The export of ${e.name}'s ${e.stream} to ${KINDS[e.kind].label} ended without its file.`;
        }
    }
}

// The data folder's line (#files-msg, beside the folder's tables and above them, out of their scroll; two lines of
// room, cut with an ellipsis by style.css, the full text as its title). Show a request that could not be sent first,
// then a refusal of this page's deletion or normalization, a stale listing, or a failed export, in that order.
// The recording row itself shows progress and the finished file (ui_audit.md, FIL-10, FIL-12).
let listingAt = Date.now(), listingStale = null;  // when the last listing came; since when none has (null: it comes)
let folderDismissed = null;  // dismissed text, or the previous normalization request number during a retry

function folderReply() {
    const f = fstate;
    const t = f && f.folder_message && ScmReplies.mine(fmsg, "files.folder_message") ? f.folder_message : "";
    // a preset's Delete refused (preset.cpp: "Not deleted: no preset FILE in the data folder's presets.")
    const p = pmsg && pmsg.presets;
    const pt = p && p.level === "error" && /^Not deleted/.test(p.message || "") &&
        ScmReplies.mine(pmsg, "presets.message") ? p.message : "";
    // a calibration's or a fixture set's Delete refused, as the owning page answers it (calibration.cpp: "refused:
    // ...", shown as "Calibration not deleted: ..."; impedance.cpp: "The set was not deleted: ...")
    const cf = cimsg?.calibration?.messages?.file;
    const ct = cf && cf.level === "error" && ScmReplies.mine(cimsg, "calibration.messages.file.text") ?
        "Calibration not deleted: " + String(cf.text || "").replace(/^refused: /, "") : "";
    const im = cimsg?.impedance;
    const it = im && im.levels?.sets === "error" && /^The set was not deleted/.test(im.messages?.sets || "") &&
        ScmReplies.mine(cimsg, "impedance.messages.sets") ? im.messages.sets : "";
    if (t && f.folder_level === "error" && t !== folderDismissed &&
        (!f.norm_request || f.norm_request !== folderDismissed)) return t;
    for (const x of [pt, ct, it]) if (x && x !== folderDismissed) return x;
    return "";
}

function showFolderLine() {
    const trouble = notes.folder || folderReply() ||
        (listingStale !== null ? `no data since ${clock(listingStale)}: ${UNREACHABLE}` : "") || exportFailed;
    setLine($("files-msg"), trouble, "small" + (trouble ? " status-error" : ""));
}

function showListing(d) {
    listing = d;
    followExports();
    followNormalizing();
    showFolderLine();
    $("dir").textContent = d.dir;
    $("dir").title = d.dir;
    // The Size column has a fixed least width and the action column the same content in every row (Zip and Delete, the
    // latter disabled while the recording runs), so that no column changes its width as a running recording grows or
    // ends (ui_audit.md, FIL-7); the Streams cell says "recording" while it runs. The action cells keep the text font.
    const recs = d.recordings.map(r => {
        // A Record panel export occupies the whole recording, including its other streams. Existing downloads
        // and the progress of a conversion already underway stay available.
        const blocked = r.running ? "Wait for the recording to finish" :
            r.panel_exporting ? "Wait for the Record panel export to finish" : "";
        const streams = r.streams.map(s => {
            const ended = s.phase === "ended";
            const t = `${esc(s.stream)}: ` + (ended ?
                esc(`${s.seconds !== null ? s.seconds.toFixed(2) + " s" : "length not recorded"}, ${s.sample_rate} Hz, ` +
                    `${s.channels} channels, `) + endedHtml(s.ended) +
                (s.frames_missed ? `, <span class="status-warning">${esc(s.frames_missed)} frames missed</span>` : "") :
                "recording");
            const files = !ended ? "" : " " + exportCell(r.name, s, "wav") +
                (d.hdf5 ? " " + exportCell(r.name, s, "h5") : "") + " " + normCell(s, blocked);
            return `<div>${t}${files}</div>`;
        }).join("");
        const act = link(`/api/zip/recording/${r.name}`, "Zip", "Every file of this recording in one zip") + " " +
            (r.running ? `<button data-act="delete_recording" data-name="${esc(r.name)}" disabled ` +
                         `title="Stop the recording first">Delete</button>`
                       : `<button data-act="delete_recording" data-name="${esc(r.name)}">Delete</button>`);
        return `<tr><td>${esc(r.name)}</td>` +
               `<td class="small">${streams}</td><td class="num">${size(r.bytes)}</td><td class="act">${act}</td></tr>`;
    });
    rebuild($("rec-files"), recs.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col class=\"f-act\"></colgroup><tr><th>Recording</th><th>Streams</th><th class=\"num\">Size</th><th></th></tr>" +
        recs.join("") : "<tr><td class=\"small\">No recordings in this folder.</td></tr>");
    const snaps = d.snapshots.map(s => {
        const files = s.files.map(f => link(`/api/download/snapshots/${s.name}/${f.file}`, f.file)).join(" ");
        const bytes = s.files.reduce((a, f) => a + f.bytes, 0);
        return `<tr><td>${esc(s.name)}</td><td class="small">${files}</td><td class="num">${size(bytes)}</td>` +
               `<td class="act">${link(`/api/zip/snapshot/${s.name}`, "Zip", "Every file of this snapshot in one zip")} ` +
               `<button data-act="delete_snapshot" data-name="${esc(s.name)}">Delete</button></td></tr>`;
    });
    rebuild($("snap-files"), snaps.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col class=\"f-act\"></colgroup><tr><th>Snapshot</th><th>Files</th><th class=\"num\">Size</th><th></th></tr>" +
        snaps.join("") : "<tr><td class=\"small\">No saved snapshots in this folder.</td></tr>");
    showPresetFiles();
}

// The presets of the data folder's presets folder (framework_plan.md, Section 86.13; GET /api/presets), newest first,
// with Download and Delete; a snapshot's own preset is its preset.json, among its files above.
let presetList = null;
function showPresetFiles() {
    if (!presetList) return;
    const rows = presetList.filter(p => p.source === "preset").map(p => {
        const when = (p.saved_utc || "").replace("T", " ").replace(/:\d\dZ$/, " UTC");
        const what = [p.note, when && "saved " + when].filter(Boolean).join(", ");
        return `<tr><td>${esc(p.name || p.file)}</td><td class="small">${esc(what)}</td>` +
               `<td class="num">${size(p.bytes || 0)}</td>` +
               `<td class="act">${link("/api/preset/file/" + p.file.split("/").map(encodeURIComponent).join("/"),
                                       "JSON", "Download " + p.file)} ` +
               `<button data-act="delete_preset" data-name="${esc(p.file)}">Delete</button></td></tr>`;
    });
    rebuild($("pre-files"), rows.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col class=\"f-act\"></colgroup><tr><th>Preset</th><th>Note</th><th class=\"num\">Size</th><th></th></tr>" +
        rows.join("") : "<tr><td class=\"small\">No presets in this folder.</td></tr>");
}

// The Calibration page's files and the Impedance page's fixture calibration sets (framework_plan.md, Section 97;
// GET /api/calibrations), by name, each with its note, its size, a JSON download from its page's own route and
// Delete, which sends that page's own request.
let calList = null, setList = null;
const fileWhen = t => Number.isFinite(t) && t > 0 ? new Date(t * 1000).toLocaleString() : "";
function showCalFiles() {
    if (calList) {
        const rows = calList.map(c => {
            const what = [c.in_force ? "in force" : "", c.note, fileWhen(c.mtime) && "saved " + fileWhen(c.mtime)]
                .filter(Boolean).join(", ");
            return `<tr><td title="${esc(c.file)}">${esc(c.name)}</td><td class="small">${esc(what)}</td>` +
                   `<td class="num">${size(c.bytes || 0)}</td>` +
                   `<td class="act">${link("/calibration/file/" + encodeURIComponent(c.name) + ".json", "JSON",
                                           "Download " + c.file)} ` +
                   `<button data-act="delete_cal" data-name="${esc(c.name)}"` +
                   `${c.in_force ? " data-force=\"1\"" : ""}>Delete</button></td></tr>`;
        });
        rebuild($("cal-files"), rows.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col " +
            "class=\"f-act\"></colgroup><tr><th>Calibration</th><th>Note</th><th class=\"num\">Size</th>" +
            "<th></th></tr>" +
            rows.join("") : "<tr><td class=\"small\">No calibrations in this folder.</td></tr>");
    }
    if (setList) {
        const rows = setList.map(s => {
            const steps = (s.steps || []).join(" ");
            const what = [s.comment, steps && "steps " + steps, fileWhen(s.saved_at) && "saved " + fileWhen(s.saved_at)]
                .filter(Boolean).join(", ");
            return `<tr><td title="${esc(s.file)}">${esc(s.name)}</td><td class="small">${esc(what)}</td>` +
                   `<td class="num">${size(s.bytes || 0)}</td>` +
                   `<td class="act">${link("/impedance/sets/" + encodeURIComponent(s.name) + ".json", "JSON",
                                           "Download " + s.file)} ` +
                   `<button data-act="delete_set" data-name="${esc(s.name)}">Delete</button></td></tr>`;
        });
        rebuild($("set-files"), rows.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col " +
            "class=\"f-act\"></colgroup><tr><th>Set</th><th>Note</th><th class=\"num\">Size</th><th></th></tr>" +
            rows.join("") : "<tr><td class=\"small\">No fixture calibration sets in this folder.</td></tr>");
    }
}

// Your files: the files of the data folder's subfolders that are not the program's own (framework_plan.md, Section
// 86.18; GET /api/data/files), by name, each with a download link named by its kind (WAV, CSV) and Delete.
let dataList = null;
const dataHref = rel => "/api/data/file/" + rel.split("/").map(encodeURIComponent).join("/");
function showDataFiles() {
    if (!dataList) return;
    const rows = dataList.map(f => {
        const ext = (/\.([A-Za-z0-9]+)$/.exec(f.file) || ["", "file"])[1].toUpperCase();
        const when = Number.isFinite(f.mtime) && f.mtime > 0 ? new Date(f.mtime * 1000).toLocaleString() : "";
        return `<tr><td title="${esc(f.file)}">${esc(f.file)}</td><td class="small">${esc(when)}</td>` +
               `<td class="num">${size(f.bytes || 0)}</td>` +
               `<td class="act">${link(dataHref(f.file), ext, "Download " + f.file)} ` +
               `<button data-act="delete_file" data-name="${esc(f.file)}">Delete</button></td></tr>`;
    });
    rebuild($("data-files"), rows.length ? "<colgroup><col><col class=\"f-what\"><col class=\"f-size\"><col class=\"f-act\"></colgroup><tr><th>File</th><th>Modified</th><th class=\"num\">Size</th><th></th></tr>" +
        rows.join("") : "<tr><td class=\"small\">No files of yours in this folder's subfolders.</td></tr>");
}

// Upload: each file chosen sent in turn into the folder given (POST /api/data/upload), the replies on the line under
// the button, which keeps its room. A file whose name exists is sent again with replace=1 only after the user says so.
function setUpLine(text, cls) {
    setLine($("up-msg"), text, "small msg-line" + (cls ? " " + cls : ""));
}
async function uploadOne(file, dir, replace) {
    const url = `/api/data/upload?dir=${encodeURIComponent(dir)}&name=${encodeURIComponent(file.name)}` +
                (replace ? "&replace=1" : "");
    const r = await fetch(url, {method: "POST", body: file});
    let a = {};
    try { a = await r.json(); } catch (e) { a = {ok: false, message: `Not uploaded: the gateway answered ${r.status}.`}; }
    return {status: r.status, answer: a};
}
async function upload() {
    const input = $("up-file");
    const files = input && input.files ? Array.from(input.files) : [];
    if (!files.length) {
        setUpLine("Choose the files to upload first.", "status-error");
        return;
    }
    const dir = $("up-dir").value.trim();
    const said = [];
    let failed = false;
    for (const f of files) {
        setUpLine(`Uploading ${f.name}…`);
        try {
            let {status, answer} = await uploadOne(f, dir, false);
            if (status === 409 && answer.exists) {
                if (!confirm(`${answer.file} exists in the data folder. Replace it?`)) {
                    said.push(`${answer.file} kept as it was.`);
                    continue;
                }
                ({status, answer} = await uploadOne(f, dir, true));
            }
            if (!answer.ok) failed = true;
            said.push(answer.message || `${f.name}: the gateway answered ${status}.`);
        } catch (e) {
            failed = true;
            said.push(`${f.name}: not uploaded, ${UNREACHABLE}.`);
        }
    }
    setUpLine(said.join(" "), failed ? "status-error" : "");
    if (input) input.value = "";
    refresh();
}

// The listing; when it cannot be fetched, the folder's line says since when the tables are old (interfaces.md,
// Section 8.3: no page shows old data as if it were live).
// The periodic poll, clicks and manual refresh can overlap. Parse all four responses before changing any table,
// then ignore a batch (including a failure) if a newer one has already finished. Comparing with the last *started*
// request instead could starve the display on a connection slower than the poll interval.
let refreshStarted = 0, refreshApplied = 0;
async function readListing(url) {
    const r = await fetch(url, {cache: "no-store"});
    return r.ok ? r.json() : null;
}

async function refresh() {
    const seq = ++refreshStarted;
    try {
        const [files, presets, data, c] = await Promise.all(
            ["/api/files", "/api/presets", "/api/data/files", "/api/calibrations"].map(readListing));
        if (seq < refreshApplied) return;
        refreshApplied = seq;
        if (c) {
            calList = c.calibrations || [];
            setList = c.fixture_sets || [];
            showCalFiles();
        }
        if (presets) presetList = presets.items || [];
        if (data) {
            dataList = data.items || [];
            showDataFiles();
        }
        if (files) {
            showListing(files);
            listingAt = Date.now();
            listingStale = null;
        }
    } catch (e) {
        if (seq < refreshApplied) return;
        refreshApplied = seq;
        if (listingStale === null) listingStale = listingAt;
    }
    showFolderLine();
}

// Delete asks first: the files are removed from the disk, not moved to the recycle bin. While the gateway is
// unreachable it asks nothing and says that the request was not sent.
function onFolderClick(ev) {
    const b = ev.target;
    if (b && b.dataset && b.dataset.export) {  // the browser follows the link; the page follows the export meanwhile
        const key = b.dataset.side + "|" + b.dataset.export;
        if (exporting.has(key)) {  // asked already: no second export of the same file (FIL-22)
            if (typeof ev.preventDefault === "function") ev.preventDefault();
            return;
        }
        exporting.set(key, {name: b.dataset.name, stream: b.dataset.stream, kind: b.dataset.export, at: Date.now(),
                            seen: false});
        folderDismissed = folderReply() || folderDismissed;  // the user's next action in the folder ends the refusal
        notes.folder = "";
        exportFailed = "";
        showFolderLine();
        // the progress in the link's place once the click is over (a link taken out of the page during its click would
        // not be followed), and the listing again soon
        setTimeout(() => { if (listing) showListing(listing); }, 0);
        setTimeout(refresh, 1000);
        return;
    }
    if (!b || !b.dataset || !b.dataset.act || b.disabled) return;
    exportFailed = "";
    if (!connected()) {
        notSent("folder");
        return;
    }
    if (b.dataset.act === "delete_preset") {
        if (!confirm(`Delete the preset ${b.dataset.name} from the disk? This cannot be undone.`)) return;
        folderDismissed = null;
        if (send({type: "preset", action: "delete", file: b.dataset.name}, "folder")) setTimeout(refresh, 300);
        return;
    }
    if (b.dataset.act === "delete_cal") {
        const force = b.dataset.force === "1" ?
            " It is the calibration in force: it stays in force, marked not saved, until another is loaded or No " +
            "calibration is pressed on the Calibration page." : "";
        if (!confirm(`Delete the calibration ${b.dataset.name} from the disk? This cannot be undone.${force}`)) return;
        folderDismissed = null;
        if (send({type: "calibration", action: "file", op: "delete", name: b.dataset.name}, "folder"))
            setTimeout(refresh, 300);
        return;
    }
    if (b.dataset.act === "delete_set") {
        if (!confirm(`Delete the fixture calibration set ${b.dataset.name} from the disk? This cannot be undone.`))
            return;
        folderDismissed = null;
        if (send({type: "impedance", action: "set_delete", name: b.dataset.name}, "folder")) setTimeout(refresh, 300);
        return;
    }
    if (b.dataset.act === "delete_file") {
        if (!confirm(`Delete ${b.dataset.name} from the disk? This cannot be undone.`)) return;
        folderDismissed = null;
        if (send({type: "files", action: "delete_file", name: b.dataset.name}, "folder")) setTimeout(refresh, 300);
        return;
    }
    if (b.dataset.act === "normalize") {  // a stream's normalized copy (framework_plan.md, Section 164.4): no question
        const side = b.dataset.side;
        if (normalizing.has(side)) return;
        const request = ++nextNormRequest;
        if (!send({type: "files", action: "normalize", sidecar: side, norm_request: request}, "folder")) return;
        folderDismissed = fstate?.norm_request || null;
        normalizing.set(side, {request, at: Date.now(), seen: false});
        setTimeout(() => { if (listing) showListing(listing); }, 0);
        setTimeout(refresh, 500);
        return;
    }
    const what = b.dataset.act === "delete_recording" ? "recording" : "snapshot";
    if (!confirm(`Delete the ${what} ${b.dataset.name} and all its files from the disk? This cannot be undone.`)) return;
    folderDismissed = null;
    if (send({type: "files", action: b.dataset.act, name: b.dataset.name}, "folder")) setTimeout(refresh, 300);
}

// Discard drops a snapshot that was never saved, so it asks first, as Delete does (usability review 5.2).
function onSnapClick(ev) {
    const b = ev.target;
    if (!b || !b.dataset || !b.dataset.act) return;
    if (!connected()) {
        notSent("snap");
        return;
    }
    if (b.dataset.act === "discard") {
        const s = fstate ? fstate.items.find(x => x.id === parseInt(b.dataset.id, 10)) : null;
        if (!confirm(`Discard the unsaved snapshot${s ? " " + s.name : ""}? It was never written to the disk.`)) return;
    }
    if (send({type: "files", action: b.dataset.act, id: parseInt(b.dataset.id, 10)}, "snap")) setTimeout(refresh, 300);
}

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.onopen = () => {
        optsSynced = false;
        send({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false});  // the state only
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        if (m.type !== "state") return;
        globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only
        if (m.presets) {  // a preset's Delete refused shows on the folder's line
            pmsg = m;
            showFolderLine();
        }
        if (m.calibration || m.impedance) {  // so does a calibration's or a fixture set's
            cimsg = m;
            showFolderLine();
        }
        if (m.files) showFiles(m.files, m);
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

$("snap-take").addEventListener("click", () => {
    if (send({type: "files", action: "snapshot"}, "snap")) setTimeout(refresh, 500);
});
$("snap-save-all").addEventListener("click", () => {
    if (send({type: "files", action: "save_all"}, "snap")) setTimeout(refresh, 500);
});
["snap-auto", "snap-csv", "snap-h5"].forEach(id => $(id).addEventListener("change", sendOptions));
$("snap-list").addEventListener("click", onSnapClick);
$("rec-files").addEventListener("click", onFolderClick);
$("snap-files").addEventListener("click", onFolderClick);
$("pre-files").addEventListener("click", onFolderClick);
$("cal-files").addEventListener("click", onFolderClick);
$("set-files").addEventListener("click", onFolderClick);
$("data-files").addEventListener("click", onFolderClick);
$("up-go").addEventListener("click", upload);
$("refresh").addEventListener("click", refresh);
if (typeof sessionStorage !== "undefined") {
    const d = $("snap-opts"), k = "open:snap-opts";
    if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
    d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
}
connect();
refresh();
// Use one clock so a busy third tick sends only one poll. A reload loses the local map, but the listing still
// reports any normalization in progress, including one started in another browser.
let pollTick = 0;
setInterval(() => {
    if (++pollTick % 3 === 0 || exporting.size || normalizing.size ||
        listing?.recordings.some(r => r.panel_exporting || r.streams.some(s => s.norm_making))) refresh();
}, 1000);
