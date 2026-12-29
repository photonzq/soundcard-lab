// The Record panel (notes/framework/interfaces.md, Sections 8, 15.5 and 15.6): starts the recorder with the streams, the
// length, the time before the start and the folder, or arms it on a trigger, once or repeatedly (recording.md, Section
// 7); lists the recordings that run, with their length so far, missed frames and queue, an armed recorder with its
// state and progress bar, and a Stop (and Disarm) button each; and lists the finished recordings of the folder with an
// Export button.
//
// The panel fills the element with id "rec-panel" and keeps its own WebSocket to the gateway, which sends it the
// state (field `record`) and none of the traces, so it needs nothing from the page's other scripts and can sit on any
// page. Its settings are shared by every page of the gateway. It follows Section 9.1: the settings sit in a folded box
// whose summary states them, a field shows only where it applies, and the boxes keep their open state for the session.
"use strict";

(function () {
    const root = document.getElementById("rec-panel");
    if (!root) return;
    const $r = id => document.getElementById(id);
    let sock = null, rstate = null;

    // The explanations sit behind the panel's information icon, not in the options and labels (interfaces.md, Section
    // 9.3; ui_audit.md, FIL-13), and the estimate's rules with them (FIL-3).
    root.innerHTML = `
        <h2>Record<button type="button" class="info" id="rec-about-i" data-info="rec-about" aria-label="Information">&#xE946;</button><span id="rec-about" class="info-pop" popover="manual"><span class="info-text">The panel records the Streams chosen into the Folder as the engine delivers them: the 32-bit float samples (.f32), the block records (.blocks) and a sidecar (.json), always.</span><span class="info-head">What Record writes</span><span class="info-item">• When it ends, also save as: WAV saves the recording when it ends as WAV too, 32-bit float (RF64 past 4 GB); HDF5 as one file with the samples, the block records and the sidecar. Either needs about the recording's size again.</span><span class="info-item">• Start in the past (s) takes frames the engine's ring still holds, as far back as the recorder reaches (with the engine's default ring, about 10.6 s at 48 kHz).</span><span class="info-item">• An empty Folder is the default folder, ~/ the home folder; an empty Name is rec- with the date and time.</span><span class="info-head">Size, free space and the file system</span><span class="info-item">• The Size line gives what the recording writes, 4 bytes per sample of each channel of each stream at its sample rate, for the Length (s) or per hour; a GB here is 10⁹ bytes.</span><span class="info-item">• Size limit set to Stop at a size stops it at Stop at (GB).</span><span class="info-item">• The Free line gives the free space on the folder's disk and how long it lasts at that rate. A recording with a length or a size limit that would not fit, with its export, is not started.</span><span class="info-item">• The third line warns when the folder's file system limits a file's size (FAT32: 4.29 GB, which Windows also reports for Google Drive's drive): a recording with a length or a size limit whose file would pass it is not started, and one without stops there with a write error.</span><span class="info-item">• With the WAV export, a file past WAV's 4.29 GB is saved as RF64, which the third line notes.</span><span class="info-head">Recording on a trigger: Arm once, Arm repeatedly</span><span class="info-item">• They start a recorder that waits for the Trigger (its box below) and records each event into files of its own, named by the Name as a prefix (rec when it is empty), the trigger's date and time and the event's number: NAME‑YYYYMMDD‑HHMMSS‑N.</span><span class="info-item">• An event runs from Start in the past (s) before its first trigger, as far as the ring reaches, to Time after the last trigger (s) after its last; a trigger within that time extends the event.</span><span class="info-item">• Armed once, it ends after one event; armed repeatedly, it records every event until Disarm, which lets an event that runs finish, or Stop, which ends it at once.</span><span class="info-item">• A length and a size limit apply to Record only.</span><span class="info-item">• The bar shows the time since the event's last trigger against the time after it.</span><span class="info-item">• Before arming, the folder's disk must hold one event of the two times, with its export.</span></span></h2>
        <details id="rec-box">
            <summary id="rec-sum" class="summary-line">Recording: input, until stopped</summary>
            <div class="form">
                <label for="rec-streams">Streams</label>
                <select id="rec-streams">
                    <option value="input" selected>Input</option>
                    <option value="output">Output</option>
                    <option value="input,output">Input and output</option>
                    <option value="filtered" data-filtered hidden>Filtered input</option>
                    <option value="filtered,output" data-filtered hidden>Filtered input and output</option>
                    <option value="input,filtered" data-filtered hidden>Input and filtered input</option>
                </select>
                <label for="rec-length">Length</label>
                <select id="rec-length">
                    <option value="stop" selected>Until stopped</option>
                    <option value="time">A set time</option>
                </select>
                <label for="rec-seconds" data-reclen="time">Length (s)</label>
                <input id="rec-seconds" data-reclen="time" type="number" min="0.1" step="any" value="10">
                <label for="rec-limit">Size limit</label>
                <select id="rec-limit">
                    <option value="none" selected>None</option>
                    <option value="size">Stop at a size</option>
                </select>
                <label for="rec-limit-gb" data-reclimit="size">Stop at (GB)</label>
                <input id="rec-limit-gb" data-reclimit="size" type="number" min="0.001" step="any" value="1">
                <label for="rec-export">When it ends, also save as</label>
                <select id="rec-export" title="Besides the raw files: WAV, 32-bit float (RF64 past 4 GB), or HDF5 (the samples, the block records and the sidecar in one file)">
                    <option value="none" selected>Nothing more</option>
                    <option value="wav">WAV</option>
                    <option value="h5">HDF5</option>
                </select>
                <label for="rec-pre">Start in the past (s)</label>
                <input id="rec-pre" type="number" min="0" max="3600" step="any" value="0">
                <label for="rec-dir" class="span-2">Folder</label>
                <input id="rec-dir" class="span-2" type="text">
                <label for="rec-name" class="span-2">Name</label>
                <input id="rec-name" class="span-2" type="text" placeholder="rec-yyyymmdd-hhmmss">
            </div>
        </details>
        <details id="rec-trig-box">
            <summary id="rec-trig-sum" class="summary-line">Trigger: -</summary>
            <div class="form">
                <label for="rec-post">Time after the last trigger (s)</label>
                <input id="rec-post" type="number" min="0.001" max="86400" step="any" value="10">
                <label for="rec-ttype">Trigger type</label>
                <select id="rec-ttype">
                    <option value="edge" selected>Edge</option>
                    <option value="window">Window</option>
                    <option value="pulse">Pulse width</option>
                    <option value="generator">Generator tone</option>
                </select>
                <label for="rec-tchan" data-rtrig="edge window pulse">Trigger channel</label>
                <select id="rec-tchan" data-rtrig="edge window pulse">
                    <option value="0" selected>Ch1</option>
                    <option value="1">Ch2</option>
                </select>
                <label for="rec-tslope" data-rtrig="edge">Slope</label>
                <select id="rec-tslope" data-rtrig="edge">
                    <option value="rising" selected>Rising</option>
                    <option value="falling">Falling</option>
                    <option value="either">Either</option>
                </select>
                <label for="rec-tlevel" data-rtrig="edge pulse">Trigger level (FS)</label>
                <input id="rec-tlevel" data-rtrig="edge pulse" type="number" data-si-prefix min="-1" max="1" step="0.001" value="0">
                <label for="rec-thyst" data-rtrig="edge window pulse">Hysteresis (FS)</label>
                <input id="rec-thyst" data-rtrig="edge window pulse" type="number" data-si-prefix min="0" max="1" step="0.001" value="0">
                <label for="rec-twlow" data-rtrig="window">Window low (FS)</label>
                <input id="rec-twlow" data-rtrig="window" type="number" data-si-prefix min="-1" max="1" step="0.001" value="-0.5">
                <label for="rec-twhigh" data-rtrig="window">Window high (FS)</label>
                <input id="rec-twhigh" data-rtrig="window" type="number" data-si-prefix min="-1" max="1" step="0.001" value="0.5">
                <label for="rec-twwhen" data-rtrig="window">Fires when the signal</label>
                <select id="rec-twwhen" data-rtrig="window">
                    <option value="exit" selected>leaves the window</option>
                    <option value="enter">enters the window</option>
                </select>
                <label for="rec-tpneg" data-rtrig="pulse">Pulse polarity</label>
                <select id="rec-tpneg" data-rtrig="pulse">
                    <option value="0" selected>Above the level</option>
                    <option value="1">Below the level</option>
                </select>
                <label for="rec-tpcond" data-rtrig="pulse">Pulse width is</label>
                <select id="rec-tpcond" data-rtrig="pulse">
                    <option value="shorter" selected>shorter than the minimum</option>
                    <option value="longer">longer than the maximum</option>
                    <option value="inside">between the two</option>
                    <option value="outside">outside the two</option>
                </select>
                <label for="rec-tpmin" data-rtrig="pulse">Minimum width (ms)</label>
                <input id="rec-tpmin" data-rtrig="pulse" type="number" min="0" step="any" value="1">
                <label for="rec-tpmax" data-rtrig="pulse">Maximum width (ms)</label>
                <input id="rec-tpmax" data-rtrig="pulse" type="number" min="0" step="any" value="2">
                <label for="rec-tgtone" data-rtrig="generator">Tone</label>
                <select id="rec-tgtone" data-rtrig="generator">
                    <option value="0" selected>Tone 1 (the tone generator)</option>
                    <option value="1">Tone 2 (generator page)</option>
                    <option value="2">Tone 3 (generator page)</option>
                    <option value="3">Tone 4 (generator page)</option>
                </select>
                <label for="rec-tgphase" data-rtrig="generator">Trigger phase (degrees)</label>
                <input id="rec-tgphase" data-rtrig="generator" type="number" min="0" max="360" step="any" value="0">
            </div>
            <p id="rec-trig-est" class="small msg-line">Each event: -</p>
        </details>
        <div id="rec-est"><p id="rec-est-size" class="small msg-line">Size: -</p><p id="rec-est-free" class="small msg-line">Free: -</p><p id="rec-est-file" class="small msg-line"></p></div>
        <div class="buttons"><button id="rec-start">Record</button><button id="rec-arm-once">Arm once</button><button id="rec-arm-repeat">Arm repeatedly</button></div>
        <p id="rec-msg" class="small"></p>
        <p id="rec-export-msg" class="small"></p>
        <div id="rec-running"></div>
        <details id="rec-done-box">
            <summary id="rec-done-sum" class="summary-line">Finished recordings: none</summary>
            <div id="rec-done"></div>
        </details>`;

    const esc = t => String(t).replace(/[&<>"]/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[ch]));
    const fix = (v, d) => v === null || v === undefined ? "-" : Number(v).toFixed(d);
    // a live number in a fixed-width box of the monospaced font, adding no characters (interfaces.md, Section 9)
    const box = (t, w) => `<span class="fw" style="width:${w}ch">${t}</span>`;
    const STREAM_NAMES = {"input": "input", "output": "output", "input,output": "input and output",
                          "filtered": "filtered input", "filtered,output": "filtered input and output",
                          "input,filtered": "input and filtered input"};
    const EXPORT_NAMES = {wav: "WAV", h5: "HDF5"};
    // Sizes in decimal units (1 GB = 10^9 bytes), durations in h, min and s. A duration is rounded before it is split,
    // so that 119.6 s reads "2 min 0 s" and 59.96 s "1 min 0 s", never "1 min 60 s" or "60.0 s".
    const bytes = b => b >= 1e9 ? `${(b / 1e9).toFixed(2)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` :
                       `${Math.round(b / 1e3)} kB`;
    const dur = s => {
        if (Math.round(s * 10) < 600) return `${s.toFixed(1)} s`;
        const t = Math.round(s);
        return t >= 3600 ? `${(t / 3600).toFixed(1)} h` : `${Math.floor(t / 60)} min ${t % 60} s`;
    };
    // A running recording's length so far, in h, min and s (ui_audit.md, FIL-16): tenths of a second below a minute,
    // whole seconds below an hour, then hours and minutes, in a box twelve characters wide ("999 h 59 min").
    const runDur = s => {
        if (s === null || s === undefined || !isFinite(s)) return "-";
        if (Math.round(s * 10) < 600) return `${s.toFixed(1)} s`;
        const t = Math.round(s);
        return t < 3600 ? `${Math.floor(t / 60)} min ${t % 60} s` : `${Math.floor(t / 3600)} h ${Math.floor(t % 3600 / 60)} min`;
    };
    const nowrap = html => `<span style="white-space: nowrap">${html}</span>`;
    // How a stream ended (interfaces.md, Section 15.5): "complete" and "stopped" in the text colour, the engine
    // stopping or the stream reopening in the caution colour, a write error in the error colour (ui_audit.md, FIL-30).
    const ENDED_CLASS = {"engine stopped": "status-warning", "stream reopened": "status-warning",
                         "write error": "status-error"};
    const endedHtml = ended => (ENDED_CLASS[ended] ? `<span class="${ENDED_CLASS[ended]}">${esc(ended)}</span>`
                                                   : esc(ended || ""));

    // The lists are written again every second. So that the focus, a selection and a click on Stop survive
    // (ui_audit.md, FIL-18), a list's content is written only when its HTML differs from what was written last, and
    // then only the nodes that changed, as showIn does in plot.js (the panel needs no other script); a list holding the
    // user's selection is left as it is until the selection goes.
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

    // The lost connection in the words of every page (header.js; interfaces.md, Section 8.3; ui_audit.md, FIL-24): a
    // change the panel could not send is said on its reply line, and the running list shows "-" for its values while
    // nothing comes, with since when and why in each line's title.
    const UNREACHABLE = "the gateway is not reachable";
    const clock = t => new Date(t).toTimeString().slice(0, 8);
    let stateAt = Date.now(), staleSince = null;  // when the last state came; since when none has (null: they come)
    const staleText = () => `no data since ${clock(staleSince)}: ${UNREACHABLE}`;

    // A request of the user's; true when it went to the gateway. Otherwise the reply line says that it was not sent,
    // until the panel's next request goes out.
    function send(m) {
        if (sock && sock.readyState === WebSocket.OPEN) {
            sock.send(JSON.stringify(m));
            if (ownMsg && ownMsg.notSent) {
                ownMsg = null;
                showMsg();
            }
            return true;
        }
        refuse(UNREACHABLE + "; the last change was not sent");
        ownMsg.notSent = true;
        return false;
    }

    // The number fields shown, checked before a message is sent (interfaces.md, Section 8.3): an empty field or one
    // outside its range is named with its range on the reply line, and nothing is sent, so that no field silently
    // becomes a default (a length of "until stopped", no size limit, a start at 0 s).
    const NUMBER_FIELDS = [
        {id: "rec-seconds", label: "Length (s)", min: 0.1, max: null, shown: () => $r("rec-length").value === "time"},
        {id: "rec-limit-gb", label: "Stop at (GB)", min: 0.001, max: null, shown: () => $r("rec-limit").value === "size"},
        {id: "rec-pre", label: "Start in the past (s)", min: 0, max: () => preTop(), shown: () => true},
        {id: "rec-post", label: "Time after the last trigger (s)", min: 0.001, max: 86400, shown: () => true},
        {id: "rec-tlevel", label: "Trigger level (FS)", min: -1, max: 1, shown: () => trigShown("rec-tlevel")},
        {id: "rec-thyst", label: "Hysteresis (FS)", min: 0, max: 1, shown: () => trigShown("rec-thyst")},
        {id: "rec-twlow", label: "Window low (FS)", min: -1, max: 1, shown: () => trigShown("rec-twlow")},
        {id: "rec-twhigh", label: "Window high (FS)", min: -1, max: 1, shown: () => trigShown("rec-twhigh")},
        {id: "rec-tpmin", label: "Minimum width (ms)", min: 0, max: null, shown: () => trigShown("rec-tpmin")},
        {id: "rec-tpmax", label: "Maximum width (ms)", min: 0, max: null, shown: () => trigShown("rec-tpmax")},
        {id: "rec-tgphase", label: "Trigger phase (degrees)", min: 0, max: 360, shown: () => trigShown("rec-tgphase")}];
    // a trigger field shows for the trigger types its data-rtrig names (all of them without one)
    function trigShown(id) {
        const t = $r(id).dataset.rtrig;
        return !t || t.split(" ").includes($r("rec-ttype").value);
    }
    function fieldProblems() {
        const out = [];
        for (const f of NUMBER_FIELDS) {
            if (!f.shown()) continue;
            const text = String($r(f.id).value).trim(), v = Number(text);
            const max = typeof f.max === "function" ? f.max() : f.max;
            if (text === "" || !isFinite(v) || v < f.min || (max !== null && v > max))
                out.push(`${f.label}: a number ` + (max === null ? `of at least ${f.min}` : `from ${f.min} to ${max}`));
        }
        return out.join("; ");
    }

    // How far back a start in the past reaches, from the gateway (record.pre_max_s: the ring's slack of the stream it
    // has open, less the recorder's tenth of a second), rounded down to a tenth; null while it is not known. The field
    // takes at most that, and 3600 s, the gateway's own limit, while it is not known (ui_audit.md, FIL-21).
    function preReach() {
        const r = rstate && rstate.pre_max_s;
        return typeof r === "number" && isFinite(r) && r >= 0 ? Math.floor(r * 10 + 1e-9) / 10 : null;
    }
    function preTop() {
        const r = preReach();
        return r === null ? 3600 : r;
    }

    // The panel keeps a connection of its own, so its replies are those of that connection (replies.js): a reply to
    // another page's or another panel's request, or one made before the panel connected, is not shown here.
    const replies = ScmReplies.connection();
    let rmsg = null;  // the state message that brought rstate
    const own = path => replies.mine(rmsg, path);

    // What a reply of the recorder is (record.cpp, say and the start's and stop's replies): "error" at the level
    // "error" (a bad name, a recording already starting, a recorder that did not register or record, a stop that
    // found no recorder); "warning" for a recording that ended at once without an error ("… ended: …"); null for a
    // plain confirmation ("Starting ….", "Recording … to ….", "Asked recorder … to stop.", "Forgot the status of
    // recorder …"), which is not shown (interfaces.md, Section 8.3; ui_audit.md, FIL-12).
    const recKind = (t, level) => !t ? null : level === "error" ? "error" : / ended: /.test(t) ? "warning" : null;

    // The reply line: the gateway's reply to this panel's own request (or its own) when it is a refusal or a warning,
    // or the page's own refusal, which stays until the gateway's reply changes or the user presses Record again.
    let ownMsg = null;
    function showMsg() {
        const msg = $r("rec-msg"), gateway = rstate ? rstate.message || "" : "";
        if (ownMsg && gateway !== ownMsg.over) ownMsg = null;
        const kind = ownMsg ? "error" : own("record.message") ? recKind(gateway, rstate && rstate.level) : null;
        msg.textContent = ownMsg ? ownMsg.text : kind ? gateway : "";
        msg.title = msg.textContent;
        msg.className = "small" + (kind ? " status-" + kind : "");
    }
    function refuse(text) {
        ownMsg = {text, over: rstate ? rstate.message || "" : ""};
        showMsg();
    }

    // The form's fields that the gateway stores, and each one's value in a state's settings: a field follows it at every
    // state while the user is not in it and has not changed it (edited), and keeps a value it sent until a state carries
    // it or SENT_WAIT states have not (the gateway refused or changed it); then the gateway's value shows (interfaces.md,
    // Section 8.3; ui_audit.md, FIL-19). The folder shows empty while it is the default, which is its placeholder; a
    // length and a size limit that are off leave their fields as they are. null: leave the field alone.
    const SENT_WAIT = 3;
    // The trigger's fields (recording.md, Section 7) and the settings' fields they show (rec.settings.trigger, the
    // scope's own names; widths in ms on the page and in s in the settings).
    const TRIG = {"rec-ttype": "type", "rec-tchan": "channel", "rec-tslope": "slope", "rec-tlevel": "level",
                  "rec-thyst": "hysteresis", "rec-twlow": "low", "rec-twhigh": "high", "rec-twwhen": "window_when",
                  "rec-tpneg": "pulse_negative", "rec-tpcond": "pulse_condition", "rec-tpmin": "width_min",
                  "rec-tpmax": "width_max", "rec-tgtone": "gen_tone", "rec-tgphase": "gen_phase_deg"};
    const ms = v => typeof v === "number" ? Number((v * 1000).toPrecision(12)) : null;
    const FORM = ["rec-streams", "rec-length", "rec-seconds", "rec-limit", "rec-limit-gb", "rec-export", "rec-pre", "rec-dir",
                  "rec-post", ...Object.keys(TRIG)];
    function stateValues(rec) {
        const c = rec.settings || {}, t = c.trigger || {};
        const out = {"rec-streams": c.streams, "rec-length": c.seconds ? "time" : "stop", "rec-seconds": c.seconds || null,
                     "rec-limit": c.limit_gb ? "size" : "none", "rec-limit-gb": c.limit_gb || null,
                     "rec-export": c.export || "none", "rec-pre": c.pre,
                     "rec-dir": c.dir === undefined || c.dir === null ? null : c.dir === rec.default_dir ? "" : c.dir,
                     "rec-post": c.post === undefined ? null : c.post};
        for (const [id, key] of Object.entries(TRIG)) out[id] = t[key] === undefined ? null : t[key];
        out["rec-tpneg"] = t.pulse_negative === undefined ? null : t.pulse_negative ? "1" : "0";
        out["rec-tpmin"] = ms(t.width_min);
        out["rec-tpmax"] = ms(t.width_max);
        return out;
    }
    function follow(el, value) {
        if (value === null || value === undefined) return;
        const v = String(value);
        if (el.dataset.sent !== undefined) {
            el.dataset.wait = String(Number(el.dataset.wait) - 1);
            if (v !== el.dataset.sent && Number(el.dataset.wait) > 0) return;  // not carried yet
            delete el.dataset.sent;
            delete el.dataset.wait;
        }
        if (el.dataset.edited) {
            if (document.activeElement === el || String(el.value) !== v) return;
            delete el.dataset.edited;  // the user put the gateway's value back
        }
        if (document.activeElement !== el && String(el.value) !== v) el.value = v;
    }
    function markSent() {
        for (const id of FORM) {
            const el = $r(id);
            delete el.dataset.edited;
            el.dataset.sent = String(el.value);
            el.dataset.wait = String(SENT_WAIT);
        }
    }

    function settings() {
        const pre = parseFloat($r("rec-pre").value), sec = parseFloat($r("rec-seconds").value);
        const gb = parseFloat($r("rec-limit-gb").value), post = parseFloat($r("rec-post").value);
        return {type: "record", streams: $r("rec-streams").value,
                seconds: $r("rec-length").value === "time" && isFinite(sec) && sec > 0 ? sec : null,
                pre: isFinite(pre) && pre > 0 ? pre : 0, dir: $r("rec-dir").value,
                limit_gb: $r("rec-limit").value === "size" && isFinite(gb) && gb > 0 ? gb : null,
                export: $r("rec-export").value, post: isFinite(post) && post > 0 ? post : 10};
    }
    // The panel's own trigger, sent only when one of its fields changed: until then the gateway's follows the scope's.
    function trigger() {
        const num = id => parseFloat($r(id).value);
        return {type: $r("rec-ttype").value, channel: parseInt($r("rec-tchan").value, 10), slope: $r("rec-tslope").value,
                level: num("rec-tlevel"), hysteresis: num("rec-thyst"), low: num("rec-twlow"), high: num("rec-twhigh"),
                window_when: $r("rec-twwhen").value, pulse_negative: $r("rec-tpneg").value === "1",
                pulse_condition: $r("rec-tpcond").value, width_min: num("rec-tpmin") / 1000,
                width_max: num("rec-tpmax") / 1000, gen_tone: parseInt($r("rec-tgtone").value, 10),
                gen_phase_deg: num("rec-tgphase")};
    }
    const TRIG_WORDS = {edge: "edge", window: "window", pulse: "pulse width", generator: "generator tone"};
    // the trigger's summary in the words of its fields
    function trigText() {
        const t = $r("rec-ttype").value, ch = `Ch${parseInt($r("rec-tchan").value, 10) + 1}`;
        if (t === "edge") return `${$r("rec-tslope").value} edge on ${ch} at ${$r("rec-tlevel").value} FS`;
        if (t === "window") return `${ch} ${$r("rec-twwhen").value === "enter" ? "enters" : "leaves"} ` +
                                   `${$r("rec-twlow").value} to ${$r("rec-twhigh").value} FS`;
        if (t === "pulse") return `pulse width on ${ch} at ${$r("rec-tlevel").value} FS`;
        return `tone ${parseInt($r("rec-tgtone").value, 10) + 1} at ${$r("rec-tgphase").value} degrees`;
    }

    // Only the length's field where a length is set, and the trigger's fields of its type; the summaries state what a
    // recording started or armed now would be.
    function fields() {
        const timed = $r("rec-length").value === "time";
        root.querySelectorAll("[data-reclen]").forEach(el => { el.hidden = !timed; });
        const sized = $r("rec-limit").value === "size";
        root.querySelectorAll("[data-reclimit]").forEach(el => { el.hidden = !sized; });
        const ttype = $r("rec-ttype").value;
        root.querySelectorAll("[data-rtrig]").forEach(el => { el.hidden = !el.dataset.rtrig.split(" ").includes(ttype); });
        const own = rstate && rstate.settings && rstate.settings.trigger_own;
        const pre = parseFloat($r("rec-pre").value), post = parseFloat($r("rec-post").value);
        const tt = `Trigger: ${trigText()}${own ? "" : " (the scope's)"}; ${isFinite(pre) ? pre : 0} s before, ` +
                   `${isFinite(post) ? post : "-"} s after the last`;
        if ($r("rec-trig-sum").textContent !== tt) $r("rec-trig-sum").textContent = tt;
        if ($r("rec-trig-sum").title !== tt) $r("rec-trig-sum").title = tt;
        const s = settings();
        let t = `Recording: ${STREAM_NAMES[s.streams]}, ` + (s.seconds ? `${s.seconds} s` : "until stopped");
        if (s.limit_gb) t += `, at most ${s.limit_gb} GB`;
        if (s.export !== "none") t += `, then ${EXPORT_NAMES[s.export]}`;
        // a start in the past as far back as the recorder reaches (ui_audit.md, FIL-21): the field holds more only when
        // it came from another window or the stream changed, and the recorder then takes what its ring holds
        const reach = preReach();
        if (s.pre > 0) t += reach !== null && s.pre > reach ? `, from ${reach} s before the start, as far as the ring reaches`
                                                            : `, from ${s.pre} s before the start`;
        // the folder only when it is not the default one, whose path the field shows as its placeholder (FIL-4)
        if (s.dir && s.dir !== (rstate && rstate.default_dir)) t += `, to ${s.dir}`;
        // written only when it changed, as it is drawn again at every state (a selection in it stays)
        if ($r("rec-sum").textContent !== t) $r("rec-sum").textContent = t;
        if ($r("rec-sum").title !== t) $r("rec-sum").title = t;
    }

    // A recording's line: its name and its button, side by side (layout only), then a small line per stream.
    const LINE = 'style="display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 6px"';
    const line = (name, act) => `<div ${LINE}><span>${name}</span>${act}</div>`;

    // While no state comes (the panel's connection lost), every value is "-", and the line's title says since when and
    // why; the names and buttons stay, so that a click is answered (it is said not to be sent).
    function showRunning(list, starting) {
        const out = [], stale = staleSince !== null;
        const why = stale ? ` title="${esc(staleText())}"` : "";
        for (const r of list) {
            const t = r.trigger && r.alive ? r.trigger : null;
            // Disarm and Stop side by side at the right: one item of the line's flex row
            const acts = !r.alive ? `<button data-act="forget" data-pid="${r.pid}">Forget</button>`
                : t && t.armed ? `<span><button data-act="disarm" data-pid="${r.pid}">Disarm</button> ` +
                                 `<button data-act="stop" data-pid="${r.pid}">Stop</button></span>`
                : `<button data-act="stop" data-pid="${r.pid}">Stop</button>`;
            out.push(line(esc(r.name), acts));
            if (!r.alive) {
                out.push(`<div class="small">ended without removing its status file</div>`);
                continue;
            }
            if (t) {  // armed (interfaces.md, Section 15.6): its state, then its bar, each line always there
                out.push(armedLines(t, r.streams || [], stale, why));
                continue;
            }
            for (const s of r.streams) {
                const what = (s.file || "").split("_").pop();
                // A stream's line in groups that never break inside (ui_audit.md, FIL-16): its length so far in h, min
                // and s, its missed frames and its queue, each in a box; the line wraps only between the groups.
                if (stale) {
                    out.push(`<div class="small"${why}>${nowrap(`${esc(what)}: ${box("-", 12)}`)}, ` +
                             `${nowrap(`${box("-", 6)} missed frames`)}, ${nowrap(`queue ${box("-", 5)} s`)}</div>`);
                    continue;
                }
                // missed frames and a stream that ended early in the caution colour, an error in the error colour
                const missed = `${box(s.frames_missed || 0, 6)} missed frames`;
                const st = s.ended ? nowrap(`${esc(what)}: ${endedHtml(s.ended)}`) :
                    `${nowrap(`${esc(what)}: ${box(runDur(s.seconds), 12)}`)}, ` +
                    nowrap(s.frames_missed ? `<span class="status-warning">${missed}</span>` : missed) +
                    `, ${nowrap(`queue ${box(fix(s.queue_seconds, 2), 5)} s`)}`;
                out.push(`<div class="small">${st}</div>`);
                // the recorder's error on a line of its own, in the error colour, cut with an ellipsis, in full as title
                if (s.error) out.push(`<div class="small msg-line status-error" title="${esc(s.error)}">${esc(s.error)}</div>`);
            }
        }
        for (const name of starting)
            out.push(line(esc(name), `<span class="small"${why}>${stale ? "-" : "starting"}</span>`));
        rebuild($r("rec-running"), out.join(""));
    }

    // An armed recorder's two lines of fixed room: its state (waiting, or the event with its length so far, its bursts
    // and its missed frames) and the bar, the time since the event's last trigger against the time after it, as the
    // recorder reports it (record.trigger.progress), empty while it waits.
    function armedLines(t, streams, stale, why) {
        const how = t.mode === "once" ? "once" : "repeatedly";
        let st;
        if (stale) st = "-";
        else if (t.event !== null && t.event !== undefined) {
            const missed = streams.reduce((a, s) => a + (s.frames_missed || 0), 0);
            st = `Event ${esc(t.event)}: ${box(runDur(t.event_seconds), 12)}, ${box(t.bursts, 4)} burst` +
                 (t.bursts === 1 ? "" : "s") + (missed ? `, <span class="status-warning">${missed} missed frames</span>` : "") +
                 (t.armed ? "" : ", disarmed");
        } else if (!t.trigger_on) st = `<span class="status-warning">Armed ${how}, but no trigger is set in the engine</span>`;
        else st = `Armed ${how}, waiting; ${box(t.events, 4)} event` + (t.events === 1 ? "" : "s");
        const p = !stale && typeof t.progress === "number" ? Math.min(Math.max(t.progress, 0), 1) : 0;
        const since = !stale && typeof t.progress === "number" ? fix(t.progress * t.post_seconds, 1) : "-";
        const errors = streams.filter(s => s.error).map(s => `<div class="small msg-line status-error" title="${esc(s.error)}">` +
                                                         `${esc(s.error)}</div>`).join("");
        return `<div class="small msg-line"${why}>${st}</div>` +
               `<div class="small rec-bar"${why}><progress max="1" value="${p}"></progress> ` +
               `${box(since, 6)} of ${esc(fix(t.post_seconds, 1))} s</div>` + errors;
    }

    function showFinished(list, dir) {
        $r("rec-done-sum").textContent = list.length ?
            `Finished recordings: the newest ${list.length} in ${dir}` : `Finished recordings: none in ${dir}`;
        $r("rec-done-sum").title = $r("rec-done-sum").textContent;
        rebuild($r("rec-done"), list.map(f => {
            let act;
            if (f.exporting) act = `<span class="small">exporting</span>`;
            else if (f.exported) act = `<span class="small">${esc(f.exported)}</span>`;
            else act = `<button data-act="export" data-file="${esc(f.file)}">Export</button>`;
            let info = esc(`${fix(f.seconds, 2)} s, ${f.sample_rate} Hz, ${f.channels} channels, `) + endedHtml(f.ended);
            if (f.frames_missed) info += `, <span class="status-warning">${esc(f.frames_missed)} frames missed</span>`;
            return line(`${esc(f.name)}, ${esc(f.stream)}`, act) +
                   `<div class="small" title="${esc(f.device)}">${info}</div>`;
        }).join(""));
    }

    // The streams with the filtered input are offered only while an input filter is on (interfaces.md, Sections 9.1
    // and 20.5; ui_audit.md, FIL-27), from the state's `filter`; one the settings hold stays in the list while it is
    // chosen, so that the list shows what the gateway records (without a filter the filtered stream equals the input).
    let filterOn = false;
    function filteredChoices() {
        const chosen = $r("rec-streams").value;
        root.querySelectorAll("[data-filtered]").forEach(o => { o.hidden = !filterOn && o.value !== chosen; });
    }

    // What a recording started now would take, from the gateway's estimate (interfaces.md, Section 15.5), on two lines
    // of fixed room (ui_audit.md, FIL-3): its size, for its length or per hour, with the rate; and the free space on the
    // folder's disk with how long it lasts, its live numbers in boxes, or, in the caution colour, that it does not fit
    // with its export. Each line is cut with an ellipsis, its full text as its title; the rules are in the panel's
    // information bubble.
    function estimateLine(el, html, cls) {
        rebuild(el, html);
        const text = html.replace(/<[^>]*>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
        if (el.title !== text) el.title = text;
        if (el.className !== cls) el.className = cls;
    }
    function showEstimate(rec) {
        const e = rec.estimate;
        let size = "Size: -", free = "Free: -", fits = true;
        if (e && !e.bytes_per_s) size = "Size: not known until every stream chosen is open";
        else if (e) {
            const rate = `(${bytes(e.bytes_per_s)}/s)`;
            size = e.seconds ? `Size: ${bytes(e.bytes)}, ${dur(e.seconds)} ${rate}` :
                `Size: ${bytes(e.bytes_per_s * 3600)} per hour ${rate}`;
        }
        if (e && e.free_bytes !== null && e.free_bytes !== undefined) {
            const exp = rec.settings.export !== "none", need = e.bytes ? e.bytes * (exp ? 2 : 1) : 0;
            fits = !need || need <= e.free_bytes;
            free = !fits ? `Does not fit: needs ${bytes(need)}` + (exp ? ` with the ${EXPORT_NAMES[rec.settings.export]} file` : "") +
                           `, ${bytes(e.free_bytes)} free` :
                `Free: ${box((e.free_bytes / 1e9).toFixed(2), 7)} GB` + (e.free_seconds ? `, about ${box(dur(e.free_seconds), 10)}` : "");
        }
        estimateLine($r("rec-est-size"), esc(size), "small msg-line");
        estimateLine($r("rec-est-free"), fits ? free : esc(free), "small msg-line" + (fits ? "" : " status-warning"));
        // The third line, its room always kept: the stream whose file reaches the folder's file-size limit first, in
        // the caution colour, or that the WAV export becomes RF64; empty when neither applies.
        let file = "", warn = false;
        const streams = e && e.streams ? Object.entries(e.streams) : [];
        const first = key => streams.filter(([, s]) => s[key]).sort((a, b) => a[1][key] - b[1][key])[0];
        const span = e && e.seconds ? e.seconds + (Number(rec.settings.pre) || 0) : null;
        const name = k => k === "filtered" ? "filtered input" : k;
        const lim = e && e.file_limit_bytes ? first("file_seconds") : null;
        if (lim) {
            const fsName = e.file_system || "The folder's file system";
            if (span === null) {
                file = `${fsName} stops a file at ${bytes(e.file_limit_bytes)}: the ${name(lim[0])} stops after ` +
                       dur(lim[1].file_seconds);
                warn = true;
            } else if (span > lim[1].file_seconds) {
                file = `Too long: ${fsName} stops the ${name(lim[0])} file at ${bytes(e.file_limit_bytes)} ` +
                       `(${dur(lim[1].file_seconds)}); not started`;
                warn = true;
            }
        }
        const wav = !warn && rec.settings.export === "wav" ? first("wav_seconds") : null;
        if (wav && (span === null || span > wav[1].wav_seconds))
            file = span === null ? `The WAV export becomes RF64 past ${dur(wav[1].wav_seconds)}` :
                `Exported as RF64: the ${name(wav[0])} passes WAV's 4.29 GB at ${dur(wav[1].wav_seconds)}`;
        estimateLine($r("rec-est-file"), esc(file), "small msg-line" + (warn ? " status-warning" : ""));
        // one event of a recording on a trigger at its least: the times before and after (recording.md, Section 7.9)
        estimateLine($r("rec-trig-est"), esc(e && e.event_bytes ? `Each event: at least ${bytes(e.event_bytes)}` : "Each event: -"),
                     "small msg-line");
    }

    function showRecord(rec) {
        rstate = rec;
        // the form follows the gateway's settings at every state, field by field, except a field the user is in or
        // has changed and not yet sent (ui_audit.md, FIL-19)
        for (const [id, value] of Object.entries(stateValues(rec))) follow($r(id), value);
        const h5 = $r("rec-export").querySelector('option[value="h5"]');
        if (h5) h5.hidden = !rec.hdf5;  // HDF5 only where the gateway can write it
        // the default folder as the empty field's placeholder (FIL-17); the start in the past at most as far as it reaches
        if ($r("rec-dir").placeholder !== (rec.default_dir || "")) $r("rec-dir").placeholder = rec.default_dir || "";
        // the whole folder and name as the fields' titles, for a value longer than the field (ui_audit.md, REN-15)
        for (const id of ["rec-dir", "rec-name"]) {
            const f = $r(id), t = f.value || f.placeholder;
            if (f.title !== t) f.title = t;
        }
        if (String($r("rec-pre").max) !== String(preTop())) $r("rec-pre").max = String(preTop());
        fields();
        showMsg();
        // the exports' replies on their own line, apart from the start and stop replies (interfaces.md, Section 15.5):
        // this panel's own, refusals and failures only ("Export of … failed: …", "Choose a finished recording in …");
        // "Exporting … to WAV." (the list says "exporting") and "Wrote …" are plain confirmations, not shown
        const exp = $r("rec-export-msg");
        exp.textContent = rec.export_message && rec.export_level === "error" && own("record.export_message") ?
            rec.export_message : "";
        exp.title = exp.textContent;
        exp.className = "small" + (exp.textContent ? " status-error" : "");
        showEstimate(rec);
        showRunning(rec.running, rec.starting || []);
        showFinished(rec.finished, rec.settings.dir);
    }

    // The buttons of the two lists.
    function onListClick(ev) {
        const b = ev.target;
        if (!b || !b.dataset || !b.dataset.act) return;
        if (b.dataset.act === "export") send({type: "record", action: "export", file: b.dataset.file});
        else send({type: "record", action: b.dataset.act, pid: parseInt(b.dataset.pid, 10)});
    }

    // The name is cleared once the recording it names has started, as the state shows it (interfaces.md, Section 8;
    // ui_audit.md, FIL-12), not from the reply's text: a recorder of that name in `running` whose process was not
    // listed when Record was pressed, or a finished stream of that name that was not. A refused start (a name in use,
    // the folder full) leaves the name, so that it can be corrected; a name the user has changed since, or is editing,
    // stays.
    let started = null;  // {name, pids, done}: the name sent with Record, the processes and finished names then listed
    function startedNow(rec) {
        if (!started) return false;
        if ((rec.running || []).some(r => r.name === started.name && !started.pids.has(r.pid))) return true;
        return (rec.finished || []).some(f => f.name === started.name && !started.done.has(f.name));
    }
    function clearStartedName(rec) {
        if (!startedNow(rec)) return;
        const field = $r("rec-name");
        if (document.activeElement !== field && field.value.trim() === started.name) field.value = "";
        started = null;
    }

    function connect() {
        sock = new WebSocket(`ws://${location.host}/ws`);
        sock.onopen = () => {
            // the state only; sent past send(), which answers the user's own requests
            sock.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false, readout: false}));
        };
        sock.onmessage = ev => {
            if (typeof ev.data !== "string") return;
            const m = JSON.parse(ev.data);
            if (m.type === "page") replies.hello(m);  // this panel's connection's number (replies.js)
            if (m.type === "state") {
                stateAt = Date.now();
                staleSince = null;
            }
            if (m.type === "state" && m.record) {
                rmsg = m;
                showRecord(m.record);
                clearStartedName(m.record);
            }
            if (m.type === "state") {  // after the settings, so that a filtered stream they hold stays listed
                filterOn = Boolean(m.filter && m.filter.active);
                filteredChoices();
            }
        };
        sock.onclose = () => {
            if (staleSince === null) {  // the list's values stop being live (each retry closes again: kept)
                staleSince = stateAt;
                if (rstate) showRunning(rstate.running, rstate.starting || []);
            }
            if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): no gateway
            setTimeout(connect, 1000);
        };
    }

    // A changed setting is stored by the gateway; one that a field shown cannot give is named and not sent. A change of
    // a trigger field sends the whole trigger, which makes it the panel's own (recording.md, Section 7.9).
    function changed(ev) {
        fields();
        filteredChoices();  // a filtered stream left while no filter is on leaves the list
        const problems = fieldProblems();
        if (problems) {
            refuse(problems);
            return;
        }
        ownMsg = null;
        showMsg();
        const m = settings();
        if (ev && ev.target && TRIG[ev.target.id] !== undefined) m.trigger = trigger();
        if (send(m)) markSent();
    }
    FORM.forEach(id => {
        $r(id).addEventListener("change", ev => changed(Object.assign({target: $r(id)}, ev)));
        // typing in a field marks it as changed and not sent, so that the state does not overwrite it (FIL-19)
        $r(id).addEventListener("input", () => { $r(id).dataset.edited = "1"; });
    });
    // Record; the name is cleared once the recording has started (clearStartedName), so that the next one does not
    // reuse it.
    $r("rec-start").addEventListener("click", () => {
        const problems = fieldProblems();
        if (problems) {
            refuse(problems);
            return;
        }
        ownMsg = null;
        showMsg();
        const name = $r("rec-name").value.trim();
        if (!send(Object.assign(settings(), {action: "start", name}))) return;
        markSent();
        started = !name ? null : {name, pids: new Set(((rstate && rstate.running) || []).map(r => r.pid)),
                                  done: new Set(((rstate && rstate.finished) || []).map(f => f.name))};
    });
    // Arm once and Arm repeatedly (recording.md, Section 7.6): the name is the events' prefix, kept for the next arming.
    for (const [id, mode] of [["rec-arm-once", "once"], ["rec-arm-repeat", "repeat"]])
        $r(id).addEventListener("click", () => {
            const problems = fieldProblems();
            if (problems) {
                refuse(problems);
                return;
            }
            ownMsg = null;
            showMsg();
            if (send(Object.assign(settings(), {action: "arm", mode, name: $r("rec-name").value.trim()}))) markSent();
        });
    $r("rec-running").addEventListener("click", onListClick);
    $r("rec-done").addEventListener("click", onListClick);
    if (typeof sessionStorage !== "undefined") {
        ["rec-box", "rec-trig-box", "rec-done-box"].forEach(id => {
            const d = $r(id), k = "open:" + id;
            if (sessionStorage.getItem(k) !== null) d.open = sessionStorage.getItem(k) === "1";
            d.addEventListener("toggle", () => sessionStorage.setItem(k, d.open ? "1" : "0"));
        });
    }
    // A page that lists the folder itself (the Files page) leaves out the panel's list of finished recordings.
    if (root.dataset.finished === "off") $r("rec-done-box").hidden = true;
    fields();
    connect();
})();
