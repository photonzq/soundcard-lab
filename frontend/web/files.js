// The Files page (notes/framework/interfaces.md, Section 8.2), after LabOne's File Manager and history lists: the
// Record panel (record.js), the snapshots of the results with their history, links that download each current result
// as CSV, and the data folder's recordings and snapshots with their downloads and Delete.
//
// The snapshots' history and options travel in the gateway's state (field `files`) and change with `files` messages;
// the folder's contents come from GET /api/files, read every three seconds and after each change. Downloads are plain
// links to the gateway (/api/trace, /api/download, /api/zip, /api/wav), so the browser saves them in its download
// folder as it saves any file.
//
// Each panel answers on its own line (interfaces.md, Section 8.3; ui_audit.md, FIL-10): the Snapshots panel on
// #snap-msg with the gateway's `files.message`, the data folder on #files-msg, beside its tables, with the gateway's
// `files.folder_message`. A click while the gateway is unreachable says so on the line of the panel clicked
// (FIL-24).
"use strict";

const $ = id => document.getElementById(id);
const esc = t => String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
const TRACE_NAMES = {scope: "Scope (the input's samples)", spectrum: "Spectrum", measurements: "Measurements",
                     out_scope: "Output trace (generator page)", out_spectrum: "Output spectrum (generator page)",
                     fra: "Frequency response (stepped sine)", fra_impulse: "Impulse response (swept)",
                     fra_gated: "Frequency response (gated impulse)", lockin: "Lock-in demodulators",
                     lockin_stream: "Lock-in history (X and Y over time)", meters: "Meters (the newest interval)"};
// fmsg: the state message that brought fstate, for the replies' tags (replies.js)
let ws = null, fstate = null, fmsg = null, optsSynced = false, listing = null;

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
// gives at the level "ok". The plain confirmations ("Took snap-… (…), saved to ….", "Saved 3 snapshots.",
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
    const LINE = 'style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 6px"';
    rebuild($("snap-list"), f.items.map(s => {
        const act = s.saved ? `<span class="small">saved</span>` :
            `<span><button data-act="save" data-id="${s.id}">Save</button> <button data-act="discard" data-id="${s.id}">Discard</button></span>`;
        const what = s.traces.map(t => t.key).join(", ");
        return `<div ${LINE}><span>${esc(s.name)}</span>${act}</div><div class="small">${esc(what)}</div>`;
    }).join(""));
    $("snap-save-all").hidden = !f.items.some(s => !s.saved);
    rebuild($("trace-links"), f.available.length ?
        f.available.map(k => `<div>${link(`/api/trace/${k}.csv`, TRACE_NAMES[k] || k)}</div>`).join("") :
        "No result has arrived yet.");
}

// ---- the data folder ------------------------------------------------------------------------------------------------

// A recording's WAV: a plain download once the export exists; before that the gateway first writes the WAV into the
// data folder, which takes a while for a long recording, so the link says so and the page counts the seconds until
// the listing shows the WAV (usability review 5.5), with the fraction written so far as the listing reports it.
const exporting = new Map();  // sidecar -> {name, at}

function wavLink(name, s) {
    const href = `/api/wav/${s.sidecar}`;
    if (s.wav) return link(href, "WAV");
    const file = s.sidecar.replace(/\.json$/, ".wav");
    return `<a href="${esc(href)}" download data-wav="${esc(s.sidecar)}" data-name="${esc(name)}" ` +
           `title="${esc(`Writes ${file} into the data folder first, then downloads it; a long recording takes a while`)}"` +
           `>Export as WAV</a>`;
}

// A recording's HDF5 file (the samples, the block records and the sidecar in one file): a plain download once it
// exists, otherwise the gateway writes it first.
function h5Link(s) {
    if (!listing || !listing.hdf5) return "";
    const href = `/api/h5/${s.sidecar}`;
    if (s.h5) return " " + link(href, "HDF5");
    const file = s.sidecar.replace(/\.json$/, ".h5");
    return ` <a href="${esc(href)}" download title="${esc(`Writes ${file} into the data folder first, then downloads it; ` +
           "a long recording takes a while")}">Export as HDF5</a>`;
}

// The WAV exports this page started and the listing does not show done yet, as a text ("" for none).
function exportsText() {
    if (listing) for (const r of listing.recordings) for (const s of r.streams) if (s.wav) exporting.delete(s.sidecar);
    if (!exporting.size) return "";
    const now = Date.now(), done = {};
    if (listing) for (const r of listing.recordings) for (const s of r.streams) done[s.sidecar] = s.wav_done;
    return [...exporting.entries()].map(([side, e]) =>
        `Exporting ${e.name} to WAV in the data folder: ` +
        (typeof done[side] === "number" ? `${Math.floor(100 * done[side])} % written, ` : "") +
        `${Math.round((now - e.at) / 1000)} s so far; the download starts when the export is done.`).join(" ");
}

// The data folder's line (#files-msg, beside the folder's tables; two lines of room, cut with an ellipsis by
// style.css, the full text as its title). In this order: the page's own note (a Delete that could not be sent); the
// gateway's reply to this page's own deletion (files.folder_message; replies.js), a refusal only, at the level "error"
// (record_web.cpp: "Choose a finished recording that is available to delete.", "No recording NAME in the data
// folder.", "NAME is still recording; stop it first.", a removal that failed; files_data.cpp: "No snapshot NAME in the
// data folder."), until the page's next action in the folder; since when the listing has not come, while it cannot be
// read ("no data since hh:mm:ss: the gateway is not reachable"); the WAV exports the page started. The plain "Deleted
// recording NAME (N files)." and "Deleted snapshot NAME." are not shown (ui_audit.md, FIL-10, FIL-12).
let listingAt = Date.now(), listingStale = null;  // when the last listing came; since when none has (null: it comes)
let folderDismissed = null;  // a refusal shown when the user next acted in the folder (an export link), hidden since

function folderReply() {
    const f = fstate;
    const t = f && f.folder_message && ScmReplies.mine(fmsg, "files.folder_message") ? f.folder_message : "";
    return t && f.folder_level === "error" && t !== folderDismissed ? t : "";
}

function showFolderLine() {
    const trouble = notes.folder || folderReply() ||
        (listingStale !== null ? `no data since ${clock(listingStale)}: ${UNREACHABLE}` : "");
    setLine($("files-msg"), trouble || exportsText(), "small" + (trouble ? " status-error" : ""));
}

function showListing(d) {
    listing = d;
    $("dir").textContent = d.dir;
    $("dir").title = d.dir;
    // The Size column has a fixed least width and the action column the same content in every row (Zip and Delete, the
    // latter disabled while the recording runs), so that no column changes its width as a running recording grows or
    // ends (ui_audit.md, FIL-7); the Streams cell says "recording" while it runs. The action cells keep the text font.
    const recs = d.recordings.map(r => {
        const streams = r.streams.map(s => {
            const ended = s.phase === "ended";
            const t = `${esc(s.stream)}: ` + (ended ?
                esc(`${s.seconds !== null ? s.seconds.toFixed(2) + " s" : "length not recorded"}, ${s.sample_rate} Hz, ` +
                    `${s.channels} channels, `) + endedHtml(s.ended) +
                (s.frames_missed ? `, <span class="status-warning">${esc(s.frames_missed)} frames missed</span>` : "") :
                "recording");
            return `<div>${t}${ended ? " " + wavLink(r.name, s) + h5Link(s) : ""}</div>`;
        }).join("");
        const act = link(`/api/zip/recording/${r.name}`, "Zip", "Every file of this recording in one zip") + " " +
            (r.running ? `<button data-act="delete_recording" data-name="${esc(r.name)}" disabled ` +
                         `title="Stop the recording first">Delete</button>`
                       : `<button data-act="delete_recording" data-name="${esc(r.name)}">Delete</button>`);
        return `<tr><td>${esc(r.name)}</td>` +
               `<td class="small">${streams}</td><td class="num">${size(r.bytes)}</td><td class="act">${act}</td></tr>`;
    });
    rebuild($("rec-files"), recs.length ? "<tr><th>Recording</th><th>Streams</th><th class=\"num\">Size</th><th></th></tr>" +
        recs.join("") : "<tr><td class=\"small\">No recordings in this folder.</td></tr>");
    const snaps = d.snapshots.map(s => {
        const files = s.files.map(f => link(`/api/download/snapshots/${s.name}/${f.file}`, f.file)).join(" ");
        const bytes = s.files.reduce((a, f) => a + f.bytes, 0);
        return `<tr><td>${esc(s.name)}</td><td class="small">${files}</td><td class="num">${size(bytes)}</td>` +
               `<td class="act">${link(`/api/zip/snapshot/${s.name}`, "Zip", "Every file of this snapshot in one zip")} ` +
               `<button data-act="delete_snapshot" data-name="${esc(s.name)}">Delete</button></td></tr>`;
    });
    rebuild($("snap-files"), snaps.length ? "<tr><th>Snapshot</th><th>Files</th><th class=\"num\">Size</th><th></th></tr>" +
        snaps.join("") : "<tr><td class=\"small\">No saved snapshots in this folder.</td></tr>");
}

// The listing; when it cannot be fetched, the folder's line says since when the tables are old (interfaces.md,
// Section 8.3: no page shows old data as if it were live).
async function refresh() {
    try {
        const r = await fetch("/api/files", {cache: "no-store"});
        if (r.ok) {
            showListing(await r.json());
            listingAt = Date.now();
            listingStale = null;
        }
    } catch (e) {
        if (listingStale === null) listingStale = listingAt;
    }
    showFolderLine();
}

// Delete asks first: the files are removed from the disk, not moved to the recycle bin. While the gateway is
// unreachable it asks nothing and says that the request was not sent.
function onFolderClick(ev) {
    const b = ev.target;
    if (b && b.dataset && b.dataset.wav) {  // the browser follows the link; the page notes the export meanwhile
        exporting.set(b.dataset.wav, {name: b.dataset.name, at: Date.now()});
        folderDismissed = folderReply() || folderDismissed;  // the user's next action in the folder ends the refusal
        notes.folder = "";
        showFolderLine();
        return;
    }
    if (!b || !b.dataset || !b.dataset.act || b.disabled) return;
    if (!connected()) {
        notSent("folder");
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
    ws.onopen = () => {
        optsSynced = false;
        send({type: "views", scope: false, spectrum: false, spectrogram: false});  // the state only
    };
    ws.onmessage = ev => {
        if (typeof ev.data !== "string") return;
        const m = JSON.parse(ev.data);
        if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
        if (m.type !== "state") return;
        globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only
        if (m.files) showFiles(m.files, m);
    };
    ws.onclose = () => {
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
$("refresh").addEventListener("click", refresh);
if (typeof sessionStorage !== "undefined") {
    const d = $("snap-opts"), k = "open:snap-opts";
    if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
    d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
}
connect();
refresh();
setInterval(refresh, 3000);
setInterval(() => { if (exporting.size) showFolderLine(); }, 1000);
