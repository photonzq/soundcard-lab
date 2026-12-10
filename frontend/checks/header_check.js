// Runs the shared header's script (web/header.js) in Node against a stand-in for the page's document, the WebSocket,
// fetch, the timers and localStorage, feeds it state messages, and checks the page links, the output indicator, the
// clipping badges with their hold time, the Stop message clearing itself, and a folding box remembered. No browser is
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
        hidden: false, textContent: "", title: "", attrs: {},
        setAttribute(k, v) { this.attrs[k] = v; },
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        fire(t, ev) { for (const fn of listeners[t] || []) fn(ev || {}); },
        dispatchEvent(ev) { this.fire(ev.type, ev); },
    }, props);
}
const links = ["/", "/generator", "/lockin", "/fra"].map(h => node({href: h}));
const ids = {"hdr-output": node({hidden: true}), "hdr-clip-in": node({hidden: true}), "hdr-clip-out": node({hidden: true})};
const stopButton = node({}), stopMessage = node({});
const fold = node({id: "fold-tone", open: false});
const store = {};
let clock = 0;
const timers = [];
const sockets = [];
class FakeSocket {
    constructor(url) { this.url = url; this.sent = []; sockets.push(this); }
    send(m) { this.sent.push(JSON.parse(m)); }
}
const sandbox = {
    console, JSON, Math, String, Number, URL, Event: class { constructor(t) { this.type = t; } },
    location: {pathname: "/generator", host: "127.0.0.1:8765", href: "http://127.0.0.1:8765/generator"},
    document: {
        getElementById: id => ids[id] || null,
        querySelector: sel => sel === ".stop-message" ? stopMessage : sel === ".stop-engine" ? stopButton : null,
        querySelectorAll: sel => sel === ".page-links a" ? links : sel === "details[id]" ? [fold] : [],
    },
    window: {localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }}},
    Date: {now: () => clock},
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
const ws = sockets[0];
ws.onopen();
const v = ws.sent[0];
check("the header's connection asks for no traces (1 = yes)",
      v.type === "views" && !v.scope && !v.spectrum && !v.spectrogram ? 1 : 0, 1, 0);
const stream = n => ({counters: {clipped_samples: n}});
const state = (extra) => Object.assign({type: "state", tone: {on: false}, sources: [], fra_phase: "idle",
                                        input: stream(0), output: stream(0)}, extra);
const deliver = m => ws.onmessage({data: JSON.stringify(m)});
deliver(state({}));
const icon = ids["hdr-output"];
const SPEAKER = "\uE767", MUTE = "\uE74F";
check("nothing plays, output open: the mute glyph in the text colour (1 = yes)",
      icon.textContent === MUTE && icon.className === "output-icon" && !icon.hidden ? 1 : 0, 1, 0);
check(`  its tooltip ("${icon.title}") (1 = says nothing is sending)`, icon.title.includes("nothing is sending") ? 1 : 0, 1, 0);
check("no clipping: no input badge (1 = hidden)", ids["hdr-clip-in"].hidden ? 1 : 0, 1, 0);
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
check("input clipped samples rise: badge shown (1 = yes)", ids["hdr-clip-in"].hidden ? 0 : 1, 1, 0);
check("output not clipping: no output badge (1 = hidden)", ids["hdr-clip-out"].hidden ? 1 : 0, 1, 0);
advance(4000);
check("4 s later: badge still held (1 = shown)", ids["hdr-clip-in"].hidden ? 0 : 1, 1, 0);
advance(2000);
check("6 s later, no new clipping: badge gone (1 = hidden)", ids["hdr-clip-in"].hidden ? 1 : 0, 1, 0);
deliver(state({input: stream(3)}));  // a reopened stream counts from zero again: not a rise
check("count falls (stream reopened): no badge (1 = hidden)", ids["hdr-clip-in"].hidden ? 1 : 0, 1, 0);

(async () => {
    stopButton.fire("click");
    await new Promise(r => global.setImmediate ? setImmediate(r) : process.nextTick(r));
    await new Promise(r => process.nextTick(r));
    check(`Stop output: the engine's reply shown ("${stopMessage.textContent}") (1 = yes)`,
          stopMessage.textContent === "Output stopped." ? 1 : 0, 1, 0);
    advance(5100);
    check("the reply cleared after 5 s (1 = yes)", stopMessage.textContent === "" ? 1 : 0, 1, 0);
    fold.open = false;
    fold.fire("toggle");
    check("folding a box is remembered (1 = yes)", store["scm-ui:/generator:fold-tone"] === "0" ? 1 : 0, 1, 0);

    // Every page's header holds the same links in the same order, Sweeps after FRA (interfaces.md, Sections 8.3 and
    // 26.4), each opening in its own named window.
    console.log("the links of every page");
    const WEB = path.join(__dirname, "..", "web");
    const LINKS = [["/", "scm-main", "Scope and spectrum"], ["/generator", "scm-generator", "Generator"],
                   ["/lockin", "scm-lockin", "Lock-in"], ["/fra", "scm-fra", "FRA"], ["/sweeps", "scm-sweeps", "Sweeps"],
                   ["/impedance", "scm-impedance", "Impedance"], ["/meters", "scm-meters", "Meters"],
                   ["/files", "scm-files", "Files"], ["/filters", "scm-filters", "Filters"],
                   ["/calibration", "scm-calibration", "Calibration"]];
    const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
    for (const page of pages) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        const nav = /<nav class="page-links"[^>]*>([\s\S]*?)<\/nav>/.exec(html);
        const got = nav ? [...nav[1].matchAll(/<a (?:id="[^"]*" )?href="([^"]*)" target="([^"]*)">([^<]*)<\/a>/g)]
            .map(m => [m[1], m[2], m[3]]) : [];
        check(`${page}: the ten links in order, Sweeps after FRA (1 = yes)`,
              JSON.stringify(got) === JSON.stringify(LINKS) ? 1 : 0, 1, 0);
    }
    check("the pages with the shared header (sweeps.html among them)", pages.filter(p =>
        fs.readFileSync(path.join(WEB, p), "utf8").includes('class="page-links"')).length, 10, 0);
    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();
