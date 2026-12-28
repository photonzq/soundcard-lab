// Runs the shared header's script (web/header.js) in Node against a stand-in for the page's document, the WebSocket,
// fetch, the timers and localStorage, feeds it state messages, and checks the page links, the output indicator, the
// clipping badges with their hold time, which a falling count (a counters reset) ends at once (switched by the class
// "off", which keeps their room), the Stop reply with its title clearing itself, a folding box remembered, and the
// status line that the pages write through ScmHeader: empty
// at the level "ok", the text at "warning" and "error" with the gateway's detail in the title, a page's own state
// ("sweeping", "measuring") alone in the accent colour or before a trouble, the lost connection in one wording. Then,
// from the markup of the ten pages: the same two-row header on each, its slots in the same order, and the links. Last,
// the lists' titles: every list shows its selected text as its title unless the page set one itself. No browser is
// used.
//
//     node frontend/checks/header_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}

// ---- stand-ins ------------------------------------------------------------------------------------------------------
function node(props) {
    const listeners = {};
    return Object.assign({
        insertAdjacentHTML() {}, hidden: false, textContent: "", title: "", className: "", attrs: {},
        setAttribute(k, v) { this.attrs[k] = v; },
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        fire(t, ev) { for (const fn of listeners[t] || []) fn(ev || {}); },
        dispatchEvent(ev) { this.fire(ev.type, ev); },
        get classList() {
            const el = this, list = () => el.className.split(/\s+/).filter(Boolean);
            return {
                contains: c => list().includes(c),
                toggle: (c, on) => {
                    const has = list().includes(c), want = on === undefined ? !has : Boolean(on);
                    if (want && !has) el.className = [...list(), c].join(" ");
                    if (!want && has) el.className = list().filter(x => x !== c).join(" ");
                    return want;
                },
            };
        },
    }, props);
}
const links = ["/", "/generator", "/lockin", "/fra"].map(h => node({href: h}));
const badge = () => node({className: "small status-error clip-badge off"});  // as in the pages' markup
const ids = {"hdr-health": node({}), "hdr-health-clear": node({className: "slot-hidden"}), "hdr-rec": node({}), "hdr-rec-stop": node({}),
             "hdr-remote": node({hidden: true}),  // inserted hidden, as header.js writes it
             "hdr-output": node({}), "hdr-clip-in": badge(), "hdr-clip-out": badge(),
             "status": node({textContent: "connecting to the gateway", className: ""})};
const stopButton = node({}), stopMessage = node({});
const off = id => ids[id].classList.contains("off") && !ids[id].hidden;  // off by its class, never by hidden
const fold = node({id: "fold-tone", open: false});
const store = {};
let clock = 0;
const timers = [];
const sockets = [];
class FakeSocket {
    constructor(url) { this.url = url; this.sent = []; this.closed = false; sockets.push(this); }
    send(m) { this.sent.push(JSON.parse(m)); }
    close() { this.closed = true; }
}
const sandbox = {
    console, JSON, Math, String, Number, Boolean, URL, Event: class { constructor(t) { this.type = t; } },
    location: {pathname: "/generator", host: "127.0.0.1:8765", href: "http://127.0.0.1:8765/generator"},
    document: {
        getElementById: id => ids[id] || null,
        querySelector: sel => sel === ".stop-message" ? stopMessage : sel === ".stop-engine" ? stopButton : null,
        querySelectorAll: sel => sel === ".page-links a" ? links : sel === "details[id]" ? [fold] : [],
    },
    window: {localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }}},
    Date: class extends Date { static now() { return clock; } },  // a browser's Date, its now() the check's clock
    setTimeout: (fn, ms) => { timers.push({at: clock + ms, fn, every: 0}); return timers.length; },
    clearTimeout: id => { if (timers[id - 1]) timers[id - 1].fn = null; },
    setInterval: (fn, ms) => { timers.push({at: clock + ms, fn, every: ms}); return timers.length; },
    WebSocket: FakeSocket,
    fetch: async () => ({json: async () => ({message: "Output stopped."})}),
};
function advance(ms) {  // run the timers due in the next ms
    const end = clock + ms;
    for (;;) {
        const due = timers.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
        if (!due) break;
        clock = due.at;
        const fn = due.fn;
        if (due.every) due.at += due.every; else due.fn = null;
        fn();
    }
    clock = end;
}
store["scm-ui:/generator:fold-tone"] = "1";  // a box the user left open
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox, {filename: "header.js"});

console.log("header");
check("this page's link marked (index of the marked link)", links.findIndex(a => a.attrs["aria-current"] === "page"), 1, 0);
check("a folding box left open is open again (1 = yes)", fold.open ? 1 : 0, 1, 0);
// no page registered a connection (this stand-in page has none): the header opens its own after a second
check("no page connection registered: no connection of the header's own at once (count)", sockets.length, 0, 0);
advance(1000);
check("  one of its own after a second (count)", sockets.length, 1, 0);
const ws = sockets[0];
ws.onopen();
const v = ws.sent[0];
check("the header's connection asks for no traces and no readout (1 = yes)",
      v.type === "views" && !v.scope && !v.spectrum && !v.spectrogram && v.readout === false ? 1 : 0, 1, 0);
const stream = n => ({counters: {clipped_samples: n}});
const state = (extra) => Object.assign({type: "state", tone: {on: false}, sources: [], fra_phase: "idle",
                                        input: stream(0), output: stream(0)}, extra);
const deliver = m => ws.onmessage({data: JSON.stringify(m)});
ws.readyState = 1;
const activeRecorder = {alive: true, pid: 101, name: "sample", streams: [{seconds: 64.7}]};
deliver(state({record: {running: [activeRecorder]}}));
check("elapsed recording time in every tab", ids["hdr-rec"].textContent === "REC 1:04" ? 1 : 0, 1, 0);
ids["hdr-rec-stop"].fire("click");
const stopRecording = ws.sent.pop();
check("stop targets only the active recorder", stopRecording.type === "record" &&
      stopRecording.action === "stop" && stopRecording.pid === 101 ? 1 : 0, 1, 0);
deliver(state({record: {running: [activeRecorder, {...activeRecorder, pid: 102}]}}));
check("multiple recordings require a choice in Files", ids["hdr-rec-stop"].hidden &&
      ids["hdr-rec"].textContent === "REC × 2" ? 1 : 0, 1, 0);
deliver(state({}));
check("no recording hides the indicator", ids["hdr-rec"].hidden ? 1 : 0, 1, 0);
const clearHidden = () => ids["hdr-health-clear"].classList.contains("slot-hidden") && !ids["hdr-health-clear"].hidden;
check("no gaps or underruns hides health clear button, its room kept (slot-hidden)", clearHidden() ? 1 : 0, 1, 0);
deliver(state({input: {state: "running", rate: 48000, share_mode: "shared", buffer_frames: 480, counters: {gap_events: 2, clipped_samples: 0}},
               output: {state: "running", counters: {gap_events: 0, clipped_samples: 0}},
               status: "running, with breaks in the input", level: "warning"}));
check("gaps show the header health clear button", clearHidden() ? 0 : 1, 1, 0);
ids["hdr-health-clear"].fire("click");
const resetCounters = ws.sent.pop();
check("clicking health clear resets both stream counters",
      resetCounters && resetCounters.type === "counters" && resetCounters.action === "reset" && resetCounters.streams === "both" ? 1 : 0, 1, 0);
deliver(state({}));
check("after counters clear, health clear button hides again", clearHidden() ? 1 : 0, 1, 0);
// the gateway's status of the input's runs of exact zeros (plan Section 77): no gap, but the × shows to clear it
deliver(state({input: {state: "running", rate: 192000, share_mode: "exclusive", buffer_frames: 38400,
                       counters: {gap_events: 0, clipped_samples: 0, zero_runs: 1}},
               output: {state: "running", counters: {gap_events: 0, clipped_samples: 0}},
               status: "running, runs of exact zeros in the input", level: "warning"}));
check("runs of exact zeros show the header health clear button", clearHidden() ? 0 : 1, 1, 0);
check("runs of exact zeros leave the summary in the text colour (the count is on the Input panel only)",
      ids["hdr-health"].classList.contains("status-warning") ? 0 : 1, 1, 0);
ids["hdr-health-clear"].fire("click");
const resetZeroRuns = ws.sent.pop();
check("its click resets both stream counters, the runs' count with them",
      resetZeroRuns && resetZeroRuns.type === "counters" && resetZeroRuns.streams === "both" ? 1 : 0, 1, 0);
deliver(state({}));
check("after the reset, health clear button hides again", clearHidden() ? 1 : 0, 1, 0);
const icon = ids["hdr-output"];
const SPEAKER = "\uE767", MUTE = "\uE74F";
check("nothing plays, output open: the mute glyph in the text colour (1 = yes)",
      icon.textContent === MUTE && icon.className === "output-icon" && !icon.hidden ? 1 : 0, 1, 0);
check(`  its tooltip ("${icon.title}") (1 = says nothing is sending)`, icon.title.includes("nothing is sending") ? 1 : 0, 1, 0);
check("no clipping: input badge off by its class (1 = yes)", off("hdr-clip-in") ? 1 : 0, 1, 0);
deliver(state({tone: {on: true}, sources: [{on: true}, {playing: true}, {}]}));
check("tone and two sources: the speaker glyph in the success colour (1 = yes)",
      icon.textContent === SPEAKER && icon.className === "output-icon status-ok" ? 1 : 0, 1, 0);
check(`  its tooltip ("${icon.title}") (1 = names them)`, icon.title === "Sending output: tone 1, 2 sources" ? 1 : 0, 1, 0);
check("  and the same for screen readers (1 = yes)", icon.attrs["aria-label"] === icon.title ? 1 : 0, 1, 0);
deliver(state({fra_phase: "measuring"}));
check(`an FRA sweep: tooltip ("${icon.title}") (1 = names the FRA)`, icon.title === "Sending output: FRA" ? 1 : 0, 1, 0);
deliver(state({sweep: {running: true, slot: "tone0"}}));
check(`a sweep of the Sweeps page: tooltip ("${icon.title}") (1 = names the sweep)`,
      icon.title === "Sending output: sweep" && icon.textContent === SPEAKER ? 1 : 0, 1, 0);
deliver(state({tones: [{on: false}, {on: true}, {on: false}]}));
check(`tone 3 of the generator page: tooltip ("${icon.title}") (1 = names it)`,
      icon.title === "Sending output: tone 3" && icon.textContent === SPEAKER ? 1 : 0, 1, 0);
deliver(state({output: null}));
check("no output stream: the mute glyph greyed (1 = yes)",
      icon.textContent === MUTE && icon.className === "output-icon output-none" && icon.title === "No output stream" ? 1 : 0,
      1, 0);
deliver(state({}));
advance(1000);
deliver(state({input: stream(12)}));
check("input clipped samples rise: badge shown (1 = yes)",
      !ids["hdr-clip-in"].classList.contains("off") && !ids["hdr-clip-in"].hidden ? 1 : 0, 1, 0);
check(`  its tooltip ("${ids["hdr-clip-in"].title}") gives the count (1 = yes)`,
      ids["hdr-clip-in"].title.startsWith("12 clipped samples") ? 1 : 0, 1, 0);
check("output not clipping: output badge off (1 = yes)", off("hdr-clip-out") ? 1 : 0, 1, 0);
advance(4000);
check("4 s later: badge still held (1 = shown)", ids["hdr-clip-in"].classList.contains("off") ? 0 : 1, 1, 0);
advance(2000);
check("6 s later, no new clipping: badge off (1 = yes)", off("hdr-clip-in") ? 1 : 0, 1, 0);
deliver(state({input: stream(3)}));  // a reopened stream counts from zero again: not a rise
check("count falls (stream reopened): badge off (1 = yes)", off("hdr-clip-in") ? 1 : 0, 1, 0);
// A reset of the counters (the × beside the input's clipped samples, Reset counters, the header's Clear) makes the
// count fall: the badge goes off with that state, within the hold, and shows again at the next rise.
deliver(state({input: stream(20)}));
check("the input clips again: badge shown (1 = yes)", off("hdr-clip-in") ? 0 : 1, 1, 0);
advance(1000);
deliver(state({input: stream(0)}));
check("1 s later its counters are reset (the count falls to 0): badge off at once, within the 5 s hold (1 = yes)",
      off("hdr-clip-in") ? 1 : 0, 1, 0);
advance(1000);
check("  still off a second later, when the header is written again (1 = yes)", off("hdr-clip-in") ? 1 : 0, 1, 0);
deliver(state({input: stream(4)}));
check("  a rise after the reset: badge shown again (1 = yes)", off("hdr-clip-in") ? 0 : 1, 1, 0);
// A program's change over the REST routes (the state's remote; interfaces.md, Section 39.2): the note shows for 5 s
// after a change, among the messages after Stop output's reply, and not again for the same change.
const note = ids["hdr-remote"];
check("no program's change: the note hidden (1 = yes)", note && note.hidden ? 1 : 0, 1, 0);
deliver(state({remote: {address: "192.0.2.7", type: "tone", time: 1766000000, count: 1}}));
check(`a program's change: the note shows ("${note.textContent}") (1 = yes)`,
      !note.hidden && note.textContent === "A program at 192.0.2.7 sent tone" ? 1 : 0, 1, 0);
advance(4000);
check("  4 s later: still shown (1 = yes)", note.hidden ? 0 : 1, 1, 0);
advance(2000);
check("  6 s later: hidden (1 = yes)", note.hidden ? 1 : 0, 1, 0);
deliver(state({remote: {address: "192.0.2.7", type: "tone", time: 1766000000, count: 1}}));
check("  the same change in a later state: not shown again (1 = yes)", note.hidden ? 1 : 0, 1, 0);
deliver(state({remote: {address: "192.0.2.7", type: "fra", time: 1766000010, count: 2}}));
check("  the next change: shown again, with its type (1 = yes)",
      !note.hidden && note.textContent === "A program at 192.0.2.7 sent fra" ? 1 : 0, 1, 0);
advance(6000);
deliver(state({output: stream(5)}));
deliver(state({output: stream(9)}));
check("output clipped samples rise: output badge shown (1 = yes)", ids["hdr-clip-out"].classList.contains("off") ? 0 : 1,
      1, 0);
check("  its class list otherwise as in the markup (1 = yes)",
      ids["hdr-clip-out"].className === "small status-error clip-badge" ? 1 : 0, 1, 0);
deliver(state({output: stream(0)}));
check("the output's counters reset (Generator, the header's Clear): output badge off at once (1 = yes)",
      off("hdr-clip-out") ? 1 : 0, 1, 0);
deliver(state({input: null, output: null}));
check("no streams: both badges off (count of badges off)", (off("hdr-clip-in") ? 1 : 0) + (off("hdr-clip-out") ? 1 : 0),
      2, 0);

(async () => {
    stopButton.fire("click");
    await new Promise(r => global.setImmediate ? setImmediate(r) : process.nextTick(r));
    await new Promise(r => process.nextTick(r));
    check(`Stop output: the engine's reply shown ("${stopMessage.textContent}") (1 = yes)`,
          stopMessage.textContent === "Output stopped." ? 1 : 0, 1, 0);
    check("  with the full text as its title, for a reply cut by its slot (1 = yes)",
          stopMessage.title === "Output stopped." ? 1 : 0, 1, 0);
    advance(5100);
    check("the reply and its title cleared after 5 s (1 = yes)",
          stopMessage.textContent === "" && stopMessage.title === "" ? 1 : 0, 1, 0);
    sandbox.fetch = async () => { throw new TypeError("Failed to fetch"); };
    stopButton.fire("click");
    for (let k = 0; k < 4; k++) await new Promise(r => setImmediate(r));
    check(`Stop output without a gateway: "${stopMessage.textContent}" (1 = says it is not reachable)`,
          stopMessage.textContent === "The gateway is not reachable." ? 1 : 0, 1, 0);
    advance(5100);
    deliver({type: "state", tone: {on: false}, sources: [], fra_phase: "idle", input: stream(0), output: stream(0),
             request_message: "12:00:00: a generator request was not understood (ValueError: bad number)"});
    // the page that sent it shows it under its panel; the header shows it nowhere (interfaces.md, Section 8.3; SHR-6)
    check("a request the gateway could not read: not in the Stop reply's slot nor the status line (1 = yes)",
          !stopMessage.textContent.includes("not understood") && !stopMessage.title.includes("not understood") &&
          !ids.status.textContent.includes("not understood") ? 1 : 0, 1, 0);
    deliver({type: "state", tone: {on: false}, sources: [], fra_phase: "idle", input: stream(0), output: stream(0),
             request_message: "12:00:00: a filter request was not understood (ValueError: bad number)",
             replies: {request_message: 1}});
    sockets[0].onmessage({data: JSON.stringify({type: "page", id: 1})});
    check("not even when the state tags it with the header's own connection (1 = yes)",
          !stopMessage.textContent.includes("not understood") ? 1 : 0, 1, 0);
    const headerSrc = fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8");
    check("header.js reads no request_message and never calls ScmReplies.hello (1 = yes)",
          !/m\.request_message|\.request_message\b/.test(headerSrc) && !/ScmReplies\.hello/.test(headerSrc) ? 1 : 0, 1, 0);
    fold.open = false;
    fold.fire("toggle");
    check("folding a box is remembered (1 = yes)", store["scm-ui:/generator:fold-tone"] === "0" ? 1 : 0, 1, 0);

    // ---- the status line, written by the pages through ScmHeader (interfaces.md, Section 8.3) ----------------------
    console.log("the status line");
    const H = sandbox.ScmHeader, line = ids.status;
    const shows = (text, cls, title) => line.textContent === text && line.className === cls &&
        line.title === (title === undefined ? text : title) ? 1 : 0;
    check("before any call: the page's first text stays, in the plain colour (1 = 'connecting to the gateway')",
          shows("connecting to the gateway", "", "") && H.last === null ? 1 : 0, 1, 0);
    H.connection({readyState: 0}, null, "");
    check("socket still connecting: the line is left as it is (1 = yes)", line.textContent === "connecting to the gateway" ?
          1 : 0, 1, 0);
    H.connection({readyState: 1}, null, "");
    check("socket open, no state yet: the line is left as it is (1 = yes)",
          line.textContent === "connecting to the gateway" ? 1 : 0, 1, 0);
    const gw = (status, level, detail) => ({type: "state", status, level, status_detail: detail || ""});
    H.gateway(gw("running", "ok"));
    check("the gateway's 'running' at the level ok: empty, no colour, no title (1 = yes)", shows("", "", ""), 1, 0);
    check("  the call is kept for the checks (1 = level ok, from a state)",
          H.last.level === "ok" && H.last.text === "running" && H.last.fromState ? 1 : 0, 1, 0);
    H.gateway(gw("engine found", "ok"));
    check("any text at the level ok stays hidden (1 = yes)", shows("", ""), 1, 0);
    H.gateway(gw("running, with breaks in the input", "warning", "3 gap events, 1 repeated packet"));
    check("a warning: its text in the caution colour, the detail in the title (1 = yes)",
          shows("running, with breaks in the input", "status-warning",
                "running, with breaks in the input (3 gap events, 1 repeated packet)"), 1, 0);
    H.gateway(gw("no engine running (no directory mapping)", "error"));
    check("an error: its text in the error colour, the same title (1 = yes)",
          shows("no engine running (no directory mapping)", "status-error"), 1, 0);
    H.gateway(gw("running", "ok"));
    check("all well again: empty (1 = yes)", shows("", ""), 1, 0);
    H.gateway(gw("running", "ok"), "sweeping");
    check("a page's own state while all is well: alone, in the accent colour (1 = 'sweeping')",
          shows("sweeping", "accent-text"), 1, 0);
    H.connection({readyState: 1}, gw("running", "ok"), "measuring");
    check("the same through connection() on the FRA page (1 = 'measuring')", shows("measuring", "accent-text"), 1, 0);
    H.gateway(gw("running, with breaks in the input", "warning", "2 gap events"), "sweeping");
    check("a page's state and a warning: both, in the caution colour (1 = yes)",
          shows("sweeping · running, with breaks in the input", "status-warning",
                "sweeping · running, with breaks in the input (2 gap events)"), 1, 0);
    H.gateway(gw("input stream open", "warning"), "");
    check("the page's state ended, the warning stays alone (1 = yes)", shows("input stream open", "status-warning"), 1, 0);
    H.retrying();
    check(`the page's socket lost: "${line.textContent}" (1 = the one wording, in the error colour)`,
          shows("the gateway is not reachable; retrying", "status-error") && !H.last.fromState ? 1 : 0, 1, 0);
    H.gateway(gw("running", "ok"));
    H.notSent();
    check(`a change made without a connection: "${line.textContent}" (1 = yes)`,
          shows("the gateway is not reachable; the last change was not sent", "status-error"), 1, 0);
    H.connection({readyState: 3}, gw("running", "ok"), "sweeping");
    check("connection() with a closed socket: retrying, whatever the old state (1 = yes)",
          shows("the gateway is not reachable; retrying", "status-error"), 1, 0);
    H.connection({readyState: 0}, null, "");
    check("then a new socket still connecting: retrying stays (1 = yes)",
          line.textContent === "the gateway is not reachable; retrying" ? 1 : 0, 1, 0);
    H.status("a page's own warning", "warning");
    check("status(text, level): any text at a level (1 = yes)", shows("a page's own warning", "status-warning"), 1, 0);
    const long = "the engine stopped (its heartbeat stopped) ".repeat(8).trim();
    H.gateway(gw(long, "error"));
    check("a long text: the whole of it, for the slot's ellipsis, and the same title (1 = yes)",
          shows(long, "status-error"), 1, 0);
    // the output icon's tooltip when the header's own socket closes, in the same wording
    ws.onclose();
    check(`the header's socket lost: the icon's tooltip "${icon.title}" (1 = says not reachable)`,
          icon.title === "The gateway is not reachable" && icon.className === "output-icon output-none" ? 1 : 0, 1, 0);
    check("  and both badges off (count of badges off)", (off("hdr-clip-in") ? 1 : 0) + (off("hdr-clip-out") ? 1 : 0), 2, 0);

    // Every page's header holds the same links in the same order, Sweeps after FRA (interfaces.md, Sections 8.3 and
    // 26.4), each opening in its own named window.
    console.log("the links of every page");
    const WEB = path.join(__dirname, "..", "web");
    const LINKS = [["/", "scm-main", "Scope and spectrum"], ["/generator", "scm-generator", "Generator"],
                   ["/lockin", "scm-lockin", "Lock-in"], ["/fra", "scm-fra", "FRA"], ["/sweeps", "scm-sweeps", "Sweeps"],
                   ["/impedance", "scm-impedance", "Impedance"], ["/meters", "scm-meters", "Meters"],
                   ["/files", "scm-files", "Files"], ["/filters", "scm-filters", "Filters"],
                   ["/calibration", "scm-calibration", "Calibration"],
                   ["/correlation", "scm-correlation", "Correlation"]];
    const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const nav = /<nav class="page-links"[^>]*>([\s\S]*?)<\/nav>/.exec(html);
        const got = nav ? [...nav[1].matchAll(/<a (?:id="[^"]*" )?href="([^"]*)" target="([^"]*)">([^<]*)<\/a>/g)]
            .map(m => [m[1], m[2], m[3]]) : [];
        check(`${page}: the eleven links in order, Sweeps after FRA, Correlation last (1 = yes)`,
              JSON.stringify(got) === JSON.stringify(LINKS) ? 1 : 0, 1, 0);
    }
    // The windows a page opens (the X-Y window, from the main page's scope, the 3D waterfall, from its spectrogram, and
    // the zoom spectrum, from its spectrum and the Lock-in page; interfaces.md, Sections 33, 35 and 40) carry the shared
    // header but have no link of their own: their heading and title are their own name.
    const POPUPS = {"xy.html": "X–Y", "waterfall.html": "3D waterfall", "zoomspectrum.html": "Zoom spectrum"};
    check("the pages with the shared header (sweeps.html among them), and the three windows", pages.filter(p =>
        fs.readFileSync(path.join(WEB, p), "utf8").includes('class="page-links"')).length,
          11 + Object.keys(POPUPS).length, 0);
    // Each page's heading and window title are its link's name (ui_audit.md, SHR-16), a window's its own name.
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const own = POPUPS[page] ? [null, null, POPUPS[page]] :
            LINKS.find(l => l[0] === (page === "index.html" ? "/" : "/" + page.replace(/\.html$/, "")));
        const h1 = (/<h1>([^<]*)<\/h1>/.exec(html) || [])[1], title = (/<title>([^<]*)<\/title>/.exec(html) || [])[1];
        check(`${page}: heading and window title are the link's name ("${h1}", "${title}") (1 = yes)`,
              own && h1 === own[2] && title === own[2] ? 1 : 0, 1, 0);
    }

    // The same one row on every page, each part in the same place (interfaces.md, Section 8.3): the title, the links,
    // and the row's right end: the messages (Stop output's reply, both badges off by their class, the status line last,
    // next to where header.js puts the acquisition summary), the output icon and Stop output; no second row. The
    // outline lists each element's tag, id and classes by depth; the links inside the nav are checked above.
    console.log("the header's one row on every page");
    const OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    span.header-msgs",
                     "      span.stop-message.small", "      span#hdr-clip-in.small.status-error.clip-badge.off",
                     "      span#hdr-clip-out.small.status-error.clip-badge.off", "      span#status",
                     "    span#hdr-output.output-icon.output-none", "    button.stop-engine"];
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const hd = /<header\b[^>]*>[\s\S]*?<\/header>/.exec(html);
        const outline = [], hiddenTags = [];
        let depth = 0, inLink = false;
        for (const m of (hd ? hd[0] : "").matchAll(/<(\/?)(\w+)([^>]*)>/g)) {
            const [, close, tag, rest] = m;
            if (tag === "a") { inLink = !close; continue; }
            if (inLink) continue;
            if (close) { depth--; continue; }
            const id = /\bid="([^"]*)"/.exec(rest), cls = /\bclass="([^"]*)"/.exec(rest);
            outline.push("  ".repeat(depth) + tag + (id ? "#" + id[1] : "") +
                         (cls ? "." + cls[1].trim().split(/\s+/).join(".") : ""));
            if (/\shidden\b/.test(rest)) hiddenTags.push(tag + (id ? "#" + id[1] : ""));
            depth++;
        }
        const same = JSON.stringify(outline) === JSON.stringify(OUTLINE);
        check(`${page}: the header's outline as on every page (1 = yes${same ? "" : "; got " + outline.join(" | ")})`,
              same ? 1 : 0, 1, 0);
        check(`${page}: elements of the header hidden by the attribute (count; ${hiddenTags.join(", ") || "none"})`,
              hiddenTags.length, 0, 0);
    }
    // The stylesheet: no second row; the messages packed at the right end before the summary, shrinking with it and cut
    // at their left edge, never over the links; the status line and the reply cut with an ellipsis; a badge that is
    // off and an empty reply take no room there (the generic .clip-badge.off keeps its room by visibility elsewhere);
    // no rule of the FRA's old wrapping header.
    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
    const rule = sel => { const m = new RegExp("(?:^|\\n)" + sel.replace(/[.#>]/g, c => "\\" + c) + "\\s*\\{([^}]*)\\}")
        .exec(css); return m ? m[1] : ""; };
    check("style.css: .clip-badge.off hides by visibility, keeping its room (1 = yes)",
          /visibility:\s*hidden/.test(rule(".clip-badge.off")) && !/display/.test(rule(".clip-badge.off")) ? 1 : 0, 1, 0);
    check("style.css: no rule of a second header row (.header-line) left (count)", (css.match(/\.header-line\b/g) || [])
        .length, 0, 0);
    // their minimum width is the room header.js keeps for them while one shows (plan Section 68.8), 0 otherwise
    check("style.css: the messages packed at the right, shrinking, cut at their edge (1 = yes)",
          ["flex: 0 1 auto", "min-width: var(--hdr-msgs-min, 0px)", "display: flex", "justify-content: flex-end",
           "overflow: hidden"]
              .every(d => rule(".header-msgs").includes(d)) ? 1 : 0, 1, 0);
    check("style.css: the status line and the reply at most the messages' width, with an ellipsis (1 = yes)",
          ["max-width: 100%", "overflow: hidden", "text-overflow: ellipsis"]
              .every(d => rule(".header-msgs > #status, .header-msgs > .stop-message, .header-msgs > #hdr-remote")
                  .includes(d)) ? 1 : 0, 1, 0);
    check("style.css: in the header a badge that is off and an empty reply take no room (1 = yes)",
          /display:\s*none/.test(rule(".header-msgs > .stop-message:empty, .header-msgs > .clip-badge.off")) ? 1 : 0,
          1, 0);
    const fraCss = fs.readFileSync(path.join(WEB, "fra.css"), "utf8");
    check("style.css and fra.css: no .fra-header rule left (count)", ((css + fraCss).match(/\.fra-header\b/g) || [])
        .length, 0, 0);
    // One wording for a lost connection (ui_audit.md, SHR-17): the pages' scripts and markup say "not reachable"
    const OLD = /Could not reach the gateway|No connection to the gateway/g;
    const oldWords = fs.readdirSync(WEB).filter(f => /\.(js|html)$/.test(f))
        .flatMap(f => (fs.readFileSync(path.join(WEB, f), "utf8").match(OLD) || []).map(w => `${f}: ${w}`));
    check(`older wordings of a lost connection in web/ (count; ${oldWords.join("; ") || "none"})`, oldWords.length, 0, 0);
    // Every page with the status line has a script of its own that writes it: one that passes its state to
    // ScmHeader.gateway or ScmHeader.connection, or a window that sets scmStatusFromHeader for the header's own
    // connection. Without one the line keeps the markup's first text, "connecting to the gateway", as the zoom
    // spectrum window did.
    const FEEDS = /ScmHeader\?\.(?:gateway|connection)\(|scmStatusFromHeader\s*=\s*true/;
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        if (!html.includes('id="status"')) continue;
        const own = [...html.matchAll(/<script src="\/static\/([^"]+\.js)"><\/script>/g)].map(m => m[1])
            .filter(f => f !== "header.js" && FEEDS.test(fs.readFileSync(path.join(WEB, f), "utf8")));
        check(`${page}: a script of its own writes the status line (${own.join(", ") || "none"}) (1 = yes)`,
              own.length > 0 ? 1 : 0, 1, 0);
    }

    // ---- the titles of the lists (ui_audit.md, SWP-14, FRA-15, LCK-20, GEN-17, IMP-22, FIL-13) ----------------------
    // header.js run whole once more, in a document holding three lists: one whose title the page set itself (as
    // units.js does), two without. Every list without a title of the page's shows its selected option's text as its
    // title: at once for the user's choice (a change event, caught in the capture phase), within a second for a value
    // a script set; a title the page sets later is left alone until the page empties it again.
    console.log("the titles of the lists");
    const list = (texts, selected, title) => node({tagName: "SELECT", title: title || "", dataset: {}, multiple: false,
        selectedIndex: selected, options: texts.map(t => ({text: t, label: t}))});
    const lists = {
        units: list(["Full scale (dBFS, FS)", "Volts (dBV, V)"], 0, "Calibration bench"),
        preset: list(["(choose)", "Audio band, 20 Hz to 20 kHz"], 0),
        win: list(["Blackman-Harris, 7 terms", "Hann"], 0),
        empty: list([], -1),
    };
    const docListeners = [], timers2 = [];
    let clock2 = 0;
    const ids2 = {};
    const sandbox2 = {
        console, JSON, Math, String, Number, Boolean, URL, Array, Event: sandbox.Event,
        location: sandbox.location, window: {}, Date: {now: () => clock2},
        document: {
            getElementById: id => (ids2[id] = ids2[id] || node({})),
            querySelector: () => node({}),
            querySelectorAll: sel => (sel === "select" ? Object.values(lists) : []),
            addEventListener: (type, fn, capture) => docListeners.push({type, fn, capture: capture === true}),
        },
        setTimeout: (fn, ms) => { timers2.push({at: clock2 + ms, fn, every: 0}); return timers2.length; },
        clearTimeout: id => { if (timers2[id - 1]) timers2[id - 1].fn = null; },
        setInterval: (fn, ms) => { timers2.push({at: clock2 + ms, fn, every: ms}); return timers2.length; },
        WebSocket: FakeSocket,
        fetch: sandbox.fetch,
    };
    const advance2 = ms => {
        const end = clock2 + ms;
        for (;;) {
            const due = timers2.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
            if (!due) break;
            clock2 = due.at;
            const fn = due.fn;
            if (due.every) due.at += due.every; else due.fn = null;
            fn();
        }
        clock2 = end;
    };
    const userPicks = (sel, i) => {
        sel.selectedIndex = i;
        for (const l of docListeners.filter(x => x.type === "change")) l.fn({target: sel});
    };
    vm.createContext(sandbox2);
    vm.runInContext(fs.readFileSync(path.join(WEB, "header.js"), "utf8"), sandbox2, {filename: "header.js"});
    check(`a list without a title shows its selected text as its title ("${lists.win.title}") (1 = yes)`,
          lists.win.title === "Blackman-Harris, 7 terms" && lists.preset.title === "(choose)" ? 1 : 0, 1, 0);
    check("  and is marked as titled by the header (data-auto-title) (1 = yes)",
          lists.win.dataset.autoTitle === "Blackman-Harris, 7 terms" ? 1 : 0, 1, 0);
    check(`a title the page set itself is kept ("${lists.units.title}") (1 = yes)`,
          lists.units.title === "Calibration bench" && lists.units.dataset.autoTitle === undefined ? 1 : 0, 1, 0);
    check("a list with no option: an empty title (1 = yes)", lists.empty.title === "" ? 1 : 0, 1, 0);
    check("one change listener on the document, in the capture phase (count)",
          docListeners.filter(l => l.type === "change" && l.capture).length, 1, 0);
    userPicks(lists.win, 1);
    check(`the user picks Hann: the title follows at once ("${lists.win.title}") (1 = yes)`,
          lists.win.title === "Hann" ? 1 : 0, 1, 0);
    userPicks(lists.units, 1);
    check("  a change on the list with the page's own title leaves that title (1 = yes)",
          lists.units.title === "Calibration bench" ? 1 : 0, 1, 0);
    lists.preset.selectedIndex = 1;  // a value set by a script: no change event
    check("a value set by a script: the old title until the next pass (1 = yes)",
          lists.preset.title === "(choose)" ? 1 : 0, 1, 0);
    advance2(1000);
    check(`  and its text within a second ("${lists.preset.title}") (1 = yes)`,
          lists.preset.title === "Audio band, 20 Hz to 20 kHz" ? 1 : 0, 1, 0);
    lists.win.title = "The window of the preview";  // the page sets a title of its own later
    userPicks(lists.win, 0);
    advance2(1000);
    check("a title the page set later is not overwritten, at a change or the next pass (1 = yes)",
          lists.win.title === "The window of the preview" ? 1 : 0, 1, 0);
    check("  and the header's mark is dropped (1 = yes)", lists.win.dataset.autoTitle === undefined ? 1 : 0, 1, 0);
    lists.win.title = "";  // the page empties it again
    advance2(1000);
    check("a title the page empties again is the selected text once more (1 = yes)",
          lists.win.title === "Blackman-Harris, 7 terms" ? 1 : 0, 1, 0);
    let threw = "";
    try { for (const l of docListeners.filter(x => x.type === "change")) l.fn({target: {tagName: "INPUT"}}); }
    catch (e) { threw = String(e); }
    check(`a change of a field that is not a list is ignored (1 = yes${threw ? "; " + threw : ""})`, threw ? 0 : 1, 1, 0);
    // other checks run parts of header.js cut at its section heads: the lists' part sits outside those parts
    const hsrc = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
    const at = s => hsrc.indexOf("    // ---- " + s);
    check("header.js: the lists' part after the current page's, before the information icons' (1 = yes)",
          at("the titles of the lists") > at("the current page") &&
          at("the titles of the lists") < at("information icons") ? 1 : 0, 1, 0);

    // ---- one connection per tab (performance_review.md) ----------------------------------------------------------
    console.log("one connection per tab");
    {
        const ids3 = {"hdr-output": node({}), "hdr-clip-in": badge(), "hdr-clip-out": badge(),
                      "status": node({textContent: "", className: ""})};
        const own3 = [], timers3 = [];
        let clock3 = 0;
        class Sock3 {
            constructor() { this.sent = []; this.closed = false; own3.push(this); }
            send(m) { this.sent.push(JSON.parse(m)); }
            close() { this.closed = true; }
        }
        const pageSocket = () => {
            const ls = {message: [], close: []};
            return {ls, addEventListener: (t, fn) => (ls[t] = ls[t] || []).push(fn),
                    fire: (t, ev) => (ls[t] || []).forEach(fn => fn(ev))};
        };
        const early = pageSocket();
        const sandbox3 = Object.assign({}, sandbox, {
            document: {getElementById: id => ids3[id] || null, querySelector: () => node({}),
                       querySelectorAll: () => []},
            window: {localStorage: {getItem: () => null, setItem: () => {}}},
            Date: {now: () => clock3},
            setTimeout: (fn, ms) => { timers3.push({at: clock3 + ms, fn, every: 0}); return timers3.length; },
            clearTimeout: id => { if (timers3[id - 1]) timers3[id - 1].fn = null; },
            setInterval: (fn, ms) => { timers3.push({at: clock3 + ms, fn, every: ms}); return timers3.length; },
            WebSocket: Sock3,
            scmSockets: [early],  // the page's connection, registered before header.js runs
        });
        const advance3 = ms => {
            const end = clock3 + ms;
            for (;;) {
                const due = timers3.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
                if (!due) break;
                clock3 = due.at;
                const fn = due.fn;
                if (due.every) due.at += due.every; else due.fn = null;
                fn();
            }
            clock3 = end;
        };
        vm.createContext(sandbox3);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox3,
                        {filename: "header.js"});
        advance3(3000);
        check("a page's registered connection: the header opens none of its own (count)", own3.length, 0, 0);
        early.fire("message", {data: JSON.stringify(state({}))});
        check("  the state on it reaches the header: the output icon drawn (1 = yes)",
              ids3["hdr-output"].textContent === "\uE74F" ? 1 : 0, 1, 0);
        early.fire("message", {data: '{"type":"readout","broken": '});  // not a state: not even parsed
        early.fire("message", {data: new ArrayBuffer(8)});  // a binary trace: left alone
        check("  the other messages are left unparsed (no error; 1 = yes)", 1, 1, 0);
        early.fire("close", {});
        check("  the page's connection closing says the gateway is not reachable (1 = yes)",
              ids3["hdr-output"].title === "The gateway is not reachable" ? 1 : 0, 1, 0);
        // a page that registers after the header's own connection opened: its connection replaces it
        const sandbox4 = Object.assign({}, sandbox3, {scmSockets: undefined});
        vm.createContext(sandbox4);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox4,
                        {filename: "header.js"});
        const before = own3.length;
        advance3(1000);
        check("no page connection: the header's own after a second (count)", own3.length - before, 1, 0);
        const late = pageSocket();
        vm.runInContext("globalThis.scmSockets", sandbox4).push(late);
        check("  a page registering later closes it and is listened to instead (1 = yes)",
              own3[own3.length - 1].closed && late.ls.message.length === 1 ? 1 : 0, 1, 0);
    }

    {
        // The connection over a slow or unreliable link (interfaces.md, Section 8): the page's redraw limit goes to the
        // gateway when its connection opens and when the setting changes; the gateway's report of dropped messages
        // shows in the status line; a connection on which nothing came for 6 s is closed, so that the page connects
        // again.
        const ids5 = {"status": node({textContent: "", className: ""})};
        let clock5 = 0;
        const timers5 = [], displayListeners = [];
        const display = {settings: {redraw: 15, lowPower: false}, onChange: fn => displayListeners.push(fn)};
        const sock = {readyState: 1, sent: [], closed: false, ls: {},
                      send(m) { this.sent.push(JSON.parse(m)); }, close() { this.closed = true; },
                      addEventListener(t, fn) { (this.ls[t] = this.ls[t] || []).push(fn); },
                      fire(t, ev) { (this.ls[t] || []).forEach(fn => fn(ev)); }};
        const sandbox5 = Object.assign({}, sandbox, {
            document: {getElementById: id => ids5[id] || null, querySelector: () => node({}), querySelectorAll: () => []},
            window: {localStorage: {getItem: () => null, setItem: () => {}}},
            Date: {now: () => clock5},
            setTimeout: (fn, ms) => { timers5.push({at: clock5 + ms, fn, every: 0}); return timers5.length; },
            clearTimeout: id => { if (timers5[id - 1]) timers5[id - 1].fn = null; },
            setInterval: (fn, ms) => { timers5.push({at: clock5 + ms, fn, every: ms}); return timers5.length; },
            scmSockets: [sock], ScmDisplay: display,
        });
        const advance5 = ms => {
            const end = clock5 + ms;
            for (;;) {
                const due = timers5.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
                if (!due) break;
                clock5 = due.at;
                const fn = due.fn;
                if (due.every) due.at += due.every; else due.fn = null;
                fn();
            }
            clock5 = end;
        };
        vm.createContext(sandbox5);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox5,
                        {filename: "header.js"});
        const rates = () => sock.sent.filter(m => m.type === "display").map(m => m.max_rate);
        check("the page's redraw limit sent to the gateway on an open connection (max_rate)", rates()[0], 15, 0);
        display.settings.redraw = 10;
        displayListeners.forEach(fn => fn(display.settings));
        check("  and again when the setting changes (max_rate)", rates()[rates().length - 1], 10, 0);
        sock.fire("message", {data: '{"type":"readout"}'});  // any message keeps the connection
        sock.fire("message", {data: '{"type":"queue","dropped":3,"dropped_bytes":40000,"kinds":{},"waiting_bytes":0}'});
        vm.runInContext("ScmHeader.status('', 'ok')", sandbox5);
        check("the gateway's drop report shown in the status line (1 = yes)",
              ids5.status.textContent.includes("3 messages dropped") && ids5.status.className === "status-warning" ? 1 : 0,
              1, 0);
        advance5(3500);
        vm.runInContext("ScmHeader.status('', 'ok')", sandbox5);
        check("  and gone a few seconds after the last report (1 = yes)", ids5.status.textContent === "" ? 1 : 0, 1, 0);
        sock.fire("message", {data: '{"type":"readout"}'});  // any message keeps the connection
        advance5(5000);
        check("messages within 6 s: the connection is kept (1 = yes)", sock.closed ? 0 : 1, 1, 0);
        advance5(2000);
        check("nothing for 6 s: the connection is closed, to be opened again (1 = yes)", sock.closed ? 1 : 0, 1, 0);
        check("  and the line says why (1 = yes)", ids5.status.textContent.includes("nothing from the gateway") ? 1 : 0,
              1, 0);
    }

    {
        // Shut down from the main page (app.js; interfaces.md, Section 8): the line says so from then on, also when the
        // connection's loss that follows would say retrying, and when a late state arrives. A header of its own, on
        // the first one's elements, after every other check.
        const sandbox6 = Object.assign({}, sandbox, {scmSockets: undefined});
        vm.createContext(sandbox6);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox6,
                        {filename: "header.js"});
        const H6 = vm.runInContext("ScmHeader", sandbox6);
        const said = "the engine and the gateway were shut down from this page; start them again on their computer";
        H6.shutDown();
        check(`shut down: "${line.textContent}" (1 = that wording, in the caution colour)`,
              shows(said, "status-warning") ? 1 : 0, 1, 0);
        H6.retrying();
        H6.connection({readyState: 3}, null, "");
        H6.gateway({status: "running", level: "ok"});
        check("  and it stays through retrying, a closed socket and a late state (1 = yes)",
              shows(said, "status-warning") ? 1 : 0, 1, 0);
    }

    {
        // A window without a connection of its own (the 3D waterfall's, the X-Y window's) asks the header to write the
        // status line from its own connection's states (scmStatusFromHeader), which a page's script does otherwise.
        const ids7 = {"status": node({textContent: "connecting to the gateway", className: ""}),
                      "hdr-output": node({}), "hdr-clip-in": badge(), "hdr-clip-out": badge()};
        let clock7 = 0;
        const timers7 = [];
        const sandbox7 = Object.assign({}, sandbox, {
            document: {getElementById: id => ids7[id] || null, querySelector: () => node({}), querySelectorAll: () => []},
            window: {localStorage: {getItem: () => null, setItem: () => {}}},
            Date: {now: () => clock7},
            setTimeout: (fn, ms) => { timers7.push({at: clock7 + ms, fn, every: 0}); return timers7.length; },
            clearTimeout: id => { if (timers7[id - 1]) timers7[id - 1].fn = null; },
            setInterval: (fn, ms) => { timers7.push({at: clock7 + ms, fn, every: ms}); return timers7.length; },
            scmSockets: undefined, scmStatusFromHeader: true,
        });
        const advance7 = ms => {
            const end = clock7 + ms;
            for (;;) {
                const due = timers7.filter(t => t.fn && t.at <= end).sort((a, b) => a.at - b.at)[0];
                if (!due) break;
                clock7 = due.at;
                const fn = due.fn;
                if (due.every) due.at += due.every; else due.fn = null;
                fn();
            }
            clock7 = end;
        };
        vm.createContext(sandbox7);
        vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "header.js"), "utf8"), sandbox7,
                        {filename: "header.js"});
        const before7 = sockets.length;
        advance7(1000);
        const ws7 = sockets[sockets.length - 1];
        check("a window without a connection: the header's own after a second (count)", sockets.length - before7, 1, 0);
        ws7.onopen();
        ws7.readyState = 1;
        const line7 = ids7.status;
        check("  before any state the line keeps its first text (1 = 'connecting to the gateway')",
              line7.textContent === "connecting to the gateway" ? 1 : 0, 1, 0);
        ws7.onmessage({data: JSON.stringify(state({status: "running", level: "ok"}))});
        check(`  the gateway's 'running' at the level ok empties it ("${line7.textContent}"; 1 = empty)`,
              line7.textContent === "" ? 1 : 0, 1, 0);
        ws7.onmessage({data: JSON.stringify(state({status: "input stream open", level: "warning"}))});
        check(`  a warning shows ("${line7.textContent}"; 1 = input stream open, in the caution colour)`,
              line7.textContent === "input stream open" && line7.className === "status-warning" ? 1 : 0, 1, 0);
        ws7.onclose();
        check(`  its connection lost: "${line7.textContent}" (1 = the gateway is not reachable; retrying)`,
              line7.textContent === "the gateway is not reachable; retrying" && line7.className === "status-error" ?
              1 : 0, 1, 0);
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();
