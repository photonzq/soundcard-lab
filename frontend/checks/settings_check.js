// Runs the header's Settings dialog (web/settings.js) together with the header (web/header.js), the display settings
// (web/display.js) and the replies' rule (web/replies.js) in Node against a stand-in for the page's document, the
// WebSocket, fetch and the timers, as every page loads them (interfaces.md, Section 9.7; framework_plan.md, Section 78).
// It checks that every page loads settings.js after display.js and before its own scripts and that no page keeps the
// old rate script; the gear in the header and the dialog's four sections; the gear, Close and Escape opening and
// shutting the dialog; the display settings reaching display.js; the header's part: the dialog's requests sent on the
// page's connection, or on the header's own where the page registers none, its replies read with the page's number or
// with the header's own connection's number (every reply on the X-Y window, which has no replies.js), every state
// reaching it, its lists off while the connection is lost; Shut down telling the header, whose own connection then
// stays closed; and the presets (framework_plan.md, Sections 86.8 to 86.16): the list fetched when the dialog opens,
// Save and its second click replacing, the replies, Load and From a file opening the load window with a ticked box
// per section, the load request, a load refused, the report the header passes on, and Delete. The dialog's lists and
// requests themselves are checked with the main page in page_logic_check.js. No browser is used.
//
//     node frontend/checks/settings_check.js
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

// ---- every page loads it ------------------------------------------------------------------------------------------
console.log("the pages' scripts");
const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
for (const page of pages) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    // theme_boot.js in the head (framework_plan.md, Section 165.7); the body's scripts after it
    const head = html.slice(0, html.indexOf("</head>"));
    check(`${page}: the head loads theme_boot.js, the only script there (1 = yes)`,
          yes((head.match(/<script src="[^"]+"/g) || []).join(" ") === '<script src="/static/theme_boot.js"'), 1, 0);
    const scripts = [...html.slice(head.length).matchAll(/<script src="\/static\/([\w.]+)"><\/script>/g)]
        .map(m => m[1]);
    check(`${page}: settings.js second, right after display.js, header.js last, no rates.js (1 = yes)`,
          yes(scripts[0] === "display.js" && scripts[1] === "settings.js" && scripts.at(-1) === "header.js" &&
              !scripts.includes("rates.js")), 1, 0);
}
check("rates.js is gone from web/ (its rate lists are settings.js's) (1 = yes)",
      yes(!fs.existsSync(path.join(WEB, "rates.js"))), 1, 0);

// ---- a stand-in document ------------------------------------------------------------------------------------------
// Markup inserted by a script becomes elements: every tag with an id, the lists with their options, the dialog with
// show() and close(), the headings' texts kept for the checks.
function makePage(opts) {
    const elements = {}, docListeners = {}, timers = [], sockets = [], fetches = [], confirms = [];
    const headings = [];
    let clock = 0;
    function node(id, props) {
        const listeners = {};
        const el = Object.assign({
            id, value: "", checked: false, textContent: "", title: "", className: "", disabled: false, hidden: false,
            options: [], dataset: {}, style: {}, attrs: {}, open: false, clicks: 0,
            setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; },
            click() { this.clicks++; },
            addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
            fire(t, ev) { for (const fn of listeners[t] || []) fn(Object.assign({target: el}, ev || {})); },
            add(o) { this.options.push(o); if (this.options.length === 1) this.value = o.value; },
            insertAdjacentHTML(where, text) {
                this.owned = (this.owned || []).concat(parse(text));
                this.markup = (this.markup || "") + text;
                this.inserted = (this.inserted || []).concat(where);
            },
            getBoundingClientRect: () => ({left: 900, top: 0, right: 932, bottom: 28, width: 32, height: 28}),
            show() { this.open = true; }, close() { this.open = false; },
            get classList() {
                const list = () => el.className.split(/\s+/).filter(Boolean);
                return {contains: c => list().includes(c),
                        toggle: (c, on) => {
                            const has = list().includes(c), want = on === undefined ? !has : Boolean(on);
                            if (want && !has) el.className = [...list(), c].join(" ");
                            if (!want && has) el.className = list().filter(x => x !== c).join(" ");
                            return want;
                        }};
            },
        }, props);
        // markup set into an element is kept, and its tags with an id become elements, as inserted markup does; the
        // elements made by the element's earlier markup are gone, as in a browser
        Object.defineProperty(el, "innerHTML", {
            set(v) {
                for (const id of this.owned || []) delete elements[id];
                this.html = v;
                this.markup = v;
                this.owned = v === "" ? [] : parse(v);
                if (v === "") this.options = [];
            },
            get() { return this.html || ""; }});
        return el;
    }
    const attrs = text => Object.fromEntries([...text.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]]));
    function parse(text) {
        const made = [];
        for (const m of text.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
            const a = attrs(m[1]);
            const opts = [...m[2].matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)</g)]
                .map(o => ({value: o[1], text: o[3], title: attrs(o[2]).title || ""}));
            elements[a.id] = node(a.id, {tagName: "SELECT", options: opts, value: opts.length ? opts[0].value : ""});
            made.push(a.id);
        }
        for (const m of text.matchAll(/<(\w+)\b([^>]*\bid="([\w-]+)"[^>]*)>/g)) {
            if (elements[m[3]]) continue;
            const a = attrs(m[2]);
            elements[m[3]] = node(m[3], {tagName: m[1].toUpperCase(), type: a.type || "", title: a.title || "",
                                         ariaLabel: a["aria-label"] || "", disabled: /\bdisabled\b/.test(m[2]),
                                         checked: /\bchecked\b/.test(m[2]), href: a.href || ""});
            made.push(m[3]);
        }
        for (const m of text.matchAll(/<h3>([^<]*)/g)) headings.push(m[1]);
        return made;
    }
    const headerEnd = node("header-end"), headerMsgs = node("header-msgs");
    const stopMessage = node("stop-message"), stopButton = node("stop-engine");
    for (const id of ["status", "hdr-output", "hdr-clip-in", "hdr-clip-out"]) elements[id] = node(id);
    class FakeSocket {
        constructor(url) {
            this.url = url; this.sent = []; this.readyState = 0; this.listeners = {};
            sockets.push(this);
        }
        addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
        send(m) { this.sent.push(JSON.parse(m)); }
        close() { this.closed = true; this.readyState = 3; }
        open() { this.readyState = 1; this.onopen?.(); for (const fn of this.listeners.open || []) fn({}); }
        receive(m) {
            const data = typeof m === "string" ? m : JSON.stringify(m);
            this.onmessage?.({data});
            for (const fn of this.listeners.message || []) fn({data});
        }
        drop() { this.readyState = 3; this.onclose?.(); for (const fn of this.listeners.close || []) fn({}); }
    }
    const store = {};
    const sandbox = {
        console, JSON, Math, String, Number, Boolean, Object, Array, Promise, Error,
        Event: class { constructor(t) { this.type = t; } },
        Option: function (text, value) { this.text = text; this.value = value; },
        location: {pathname: opts.pathname || "/lockin", host: "127.0.0.1:8765", href: "http://127.0.0.1:8765/"},
        localStorage: {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }},
        innerWidth: 1280, innerHeight: 720, devicePixelRatio: 1,
        requestAnimationFrame: () => 0,
        document: {
            getElementById: id => elements[id] || null,
            querySelector: sel => ({".header-end": headerEnd, ".header-msgs": headerMsgs, ".stop-message": stopMessage,
                                    ".stop-engine": stopButton})[sel] || null,
            querySelectorAll: sel => (sel === "select" ? Object.values(elements).filter(e => e.tagName === "SELECT")
                                      : sel === "dialog.floating" ? [elements["hdr-settings"]].filter(Boolean) : []),
            body: {insertAdjacentHTML: (where, text) => parse(text)},
            addEventListener(t, fn) { (docListeners[t] = docListeners[t] || []).push(fn); },
            activeElement: null, hidden: false,
        },
        window: {localStorage: null, addEventListener() {}},
        Date: {now: () => clock},
        setTimeout: (fn, ms) => { timers.push({at: clock + ms, fn, every: 0}); return timers.length; },
        clearTimeout: id => { if (timers[id - 1]) timers[id - 1].fn = null; },
        setInterval: (fn, ms) => { timers.push({at: clock + ms, fn, every: ms}); return timers.length; },
        WebSocket: FakeSocket,
        fetch: (url, options) => { fetches.push({url, options}); return Promise.resolve(opts.fetchReply(url)); },
        confirm: text => { confirms.push(text); return true; },
        scmSockets: opts.pageSocket ? [opts.pageSocket(FakeSocket)] : undefined,
    };
    vm.createContext(sandbox);
    for (const f of opts.scripts) vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
    const advance = ms => {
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
    };
    const docEvent = (t, ev) => (docListeners[t] || []).forEach(fn => fn(Object.assign({defaultPrevented: false}, ev)));
    return {sandbox, elements, sockets, timers, fetches, confirms, headings, headerEnd, headerMsgs, stopMessage, advance, docEvent,
            run: code => vm.runInContext(code, sandbox), pending: () => timers.filter(t => t.fn && !t.every).length};
}
const settle = async () => { for (let i = 0; i < 50; i++) await new Promise(r => setImmediate(r)); };
const ALL = ["display.js", "settings.js", "replies.js", "header.js"];
const stream = (dir, extra) => Object.assign({direction: dir, device: "USB interface", device_id: "{usb}", state: "running",
    share_mode: "shared", rate: 48000, channels: 2, format: "float32", counters: {clipped_samples: 0, gap_events: 0}},
    extra || {});
const devices = {refreshes: 1, inputs: [{id: "{usb}", name: "USB interface", default: true, in_use: true, exclusive: true}],
                 outputs: [{id: "{usb}", name: "USB interface", default: true, in_use: true, exclusive: true}]};
const state = extra => Object.assign({type: "state", status: "running", level: "ok", tone: {on: false}, sources: [],
    tones: [], fra_phase: "idle", input: stream("input"), output: stream("output"), devices}, extra || {});

(async () => {
    // ---- a page with a connection of its own, the main case -------------------------------------------------------
    console.log("the dialog and the gear");
    let pageWs = null;
    const okReply = () => ({ok: true, status: 200, json: async () => ({message: "The engine and the gateway stop."})});
    const P = makePage({scripts: ALL, fetchReply: okReply,
                        pageSocket: FakeSocket => { pageWs = new FakeSocket("ws://page"); pageWs.readyState = 1; return pageWs; }});
    const E = P.elements;
    // the header in one row (interfaces.md, Section 8.3): the gear before the output indicator, the acquisition summary
    // and its Clear after the messages (next to the status line), the recording's indicator after Stop output's reply
    check("the gear before the output indicator, the summary after the messages, the recording's indicator after the " +
          "reply (1 = yes)",
          yes(E["hdr-settings-open"] && JSON.stringify(E["hdr-output"].inserted) === '["beforebegin"]' &&
              JSON.stringify(P.headerMsgs.inserted) === '["afterend"]' &&
              JSON.stringify(P.stopMessage.inserted) === '["afterend"]' && !P.headerEnd.inserted), 1, 0);
    const ids = ["hdr-settings", "in-device", "in-mode", "in-rate", "out-device", "out-mode", "out-rate", "dev-refresh",
                 "in-reopen", "out-reopen", "dev-reply", "dev-refresh-note", "hdr-redraw", "hdr-lowpower", "hdr-gl",
                 "hdr-wfgl", "shutdown", "both-reopen",
                 "shutdown-msg", "hdr-settings-close", "set-audio-about", "hdr-display-about", "set-engine-about",
                 "set-presets-about", "pre-name", "pre-note", "pre-save", "pre-download", "pre-list", "pre-load",
                 "pre-file-open", "pre-file", "pre-delete", "pre-reply", "pre-load-dialog", "pre-load-about",
                 "pre-sections", "pre-load-line", "pre-go", "pre-load-close", "pre-report", "pre-report-title",
                 "pre-report-list", "pre-report-close"];
    const missing = ids.filter(id => !E[id]);
    check(`the dialog's elements are there${missing.length ? " (missing " + missing.join(", ") + ")" : ""} (missing)`,
          missing.length, 0, 0);
    check(`its sections in order: ${P.headings.join(", ")} (1 = Audio interface, Presets, Display, Engine)`,
          yes(P.headings.join("|") === "Audio interface|Presets|Display|Engine"), 1, 0);
    check("the gear's title and label say Settings (1 = yes)",
          yes(E["hdr-settings-open"].title === "Settings" && E["hdr-settings-open"].ariaLabel === "Settings"), 1, 0);
    const dlg = E["hdr-settings"], gear = E["hdr-settings-open"];
    dlg.getBoundingClientRect = () => ({left: 0, top: 0, width: 360, height: 400, right: 360, bottom: 400});
    gear.fire("click");
    check("the gear opens the dialog, not as a modal one (1 = open)", yes(dlg.open), 1, 0);
    check("  under the gear, its right edge at the gear's (left px)", parseFloat(dlg.style.left), 932 - 360, 0);
    check("  6 px below it (top px)", parseFloat(dlg.style.top), 28 + 6, 0);
    gear.fire("click");
    check("the gear again shuts it (1 = shut)", yes(!dlg.open), 1, 0);
    gear.fire("click");
    E["hdr-settings-close"].fire("click");
    check("Close shuts it (1 = shut)", yes(!dlg.open), 1, 0);
    gear.fire("click");
    P.docEvent("keydown", {key: "Escape"});
    check("Escape shuts it (1 = shut)", yes(!dlg.open), 1, 0);

    console.log("the display settings");
    E["hdr-redraw"].value = "15";
    E["hdr-redraw"].fire("change");
    E["hdr-lowpower"].checked = true;
    E["hdr-lowpower"].fire("change");
    check("Plot redraws and Low-power drawing reach display.js (1 = 15 frames/s and low power)",
          yes(P.run("ScmDisplay.settings.redraw") === 15 && P.run("ScmDisplay.settings.lowPower") === true), 1, 0);
    E["hdr-gl"].value = "2d";
    E["hdr-gl"].fire("change");
    check("Spectrogram drawing reaches display.js (1 = 2D canvas; framework_plan.md, Section 156.9)",
          yes(P.run("ScmDisplay.settings.gl") === "2d"), 1, 0);
    E["hdr-wfgl"].value = "webgl";
    E["hdr-wfgl"].fire("change");
    check("3D drawing reaches display.js apart from the spectrogram's (1 = WebGL, the spectrogram's still 2D; " +
          "framework_plan.md, Sections 156.11 and 181.5)",
          yes(P.run("ScmDisplay.settings.wf") === "webgl" && P.run("ScmDisplay.settings.gl") === "2d"), 1, 0);
    P.run("ScmDisplay.set({wf: '2d'})");
    check("  a change from another page shows in the list (1 = 2D canvas)", yes(E["hdr-wfgl"].value === "2d"), 1, 0);

    console.log("the header's part, with the page's connection");
    P.run("ScmReplies").hello({type: "page", id: 7});  // the page's own script takes its page message (replies.js)
    pageWs.receive(state());
    check("a state on the page's connection reaches the dialog: the input list filled, the device in use (1 = yes)",
          yes(E["in-device"].options.length === 1 && E["in-device"].value === "{usb}"), 1, 0);
    // the program's build after the Licences link (framework_plan.md, Section 38.12)
    const versionLine = () => (E["hdr-version"] ? E["hdr-version"].textContent : "(no element)");
    check(`a state without the program's build: the line after Licences empty ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === ""), 1, 0);
    pageWs.receive(state({program: {build: 1919, commit: "04e9c2c7", dirty: false, version: "1919+04e9c2c7"}}));
    check(`build 1919 at 04e9c2c7: named after Licences ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === " · soundcardlab build 1919 (04e9c2c7)"), 1, 0);
    pageWs.receive(state({program: {build: 0, commit: "04e9c2c7", dirty: true, version: "unnumbered+04e9c2c7.dirty"}}));
    check(`an unnumbered build from changed sources ("${versionLine()}"; 1 = yes)`,
          yes(versionLine() === " · soundcardlab, an unnumbered build (04e9c2c7, changed sources)"), 1, 0);
    pageWs.receive(state());
    const before = pageWs.sent.length;
    E["in-mode"].value = "exclusive";
    E["in-mode"].fire("change");
    const asked = pageWs.sent.slice(before).filter(m => m.type === "input").pop();
    check("the dialog's request goes on the page's connection, the header opening none (1 = input exclusive sent there)",
          yes(asked && asked.action === "exclusive" && P.sockets.length === 1 && P.sockets[0] === pageWs), 1, 0);
    pageWs.receive(state({input_message: "reopen failed; input as before", replies: {input_message: 7}}));
    check(`its reply, tagged with the page's number, shows ("${E["dev-reply"].textContent}"; 1 = yes)`,
          yes(E["dev-reply"].textContent === "reopen failed; input as before" &&
              /status-error/.test(E["dev-reply"].className)), 1, 0);
    pageWs.receive(state({input_message: "reopen failed; input as before", replies: {input_message: 9}}));
    check("  a reply to another page's request does not (1 = empty)", yes(E["dev-reply"].textContent === ""), 1, 0);
    pageWs.drop();
    check("the connection lost: the dialog's lists and buttons are off (1 = yes)",
          yes(["in-device", "in-mode", "out-device", "out-mode", "dev-refresh", "in-reopen", "out-reopen"]
              .every(id => E[id].disabled)), 1, 0);
    pageWs.readyState = 1;
    pageWs.receive(state());
    check("  and on again with the next state (1 = yes)",
          yes(["in-device", "in-mode", "out-device", "out-mode", "dev-refresh"].every(id => !E[id].disabled)), 1, 0);

    console.log("Shut down");
    E.shutdown.fire("click");
    await settle();
    const posts = P.fetches.filter(f => !f.url.startsWith("/api/"));  // opening the dialog fetched the presets' list
    check("asked first, then one POST to /shutdown (1 = yes)",
          yes(P.confirms.some(t => /Shut down the instrument\?/.test(t)) && posts.length === 1 &&
              posts[0].url === "/shutdown" && posts[0].options.method === "POST"), 1, 0);
    check("the header is told: its flag set and its status line saying so (1 = yes)",
          yes(P.run("ScmHeader.isShutDown") === true && /shut down from this page/.test(E.status.textContent)), 1, 0);
    check("  the button is off and the lists too (1 = yes)", yes(E.shutdown.disabled && E["in-device"].disabled), 1, 0);
    pageWs.receive(state());
    check("  a state after it leaves the lists off (1 = yes)", yes(E["in-device"].disabled), 1, 0);

    // ---- a page that registers no connection: the header's own ----------------------------------------------------
    console.log("the header's own connection");
    const Q = makePage({scripts: ALL, fetchReply: okReply});
    Q.advance(1000);
    check("no page connection: the header opens its own after a second (connections)", Q.sockets.length, 1, 0);
    const own = Q.sockets[0];
    own.open();
    own.receive({type: "page", id: 3});
    own.receive(state());
    const n = own.sent.length;
    Q.elements["dev-refresh"].fire("click");
    check("the dialog's request goes on the header's own connection (1 = devices refresh sent there)",
          yes(own.sent.slice(n).some(m => m.type === "devices" && m.action === "refresh")), 1, 0);
    own.receive(state({output_message: "reopen failed; output as before", replies: {output_message: 3}}));
    check("its reply, tagged with the header's own connection's number, shows (1 = yes)",
          yes(Q.elements["dev-reply"].textContent === "reopen failed; output as before"), 1, 0);
    check("  the page's own tracker keeps no number (null = the page's number stays the page's)",
          Q.run("ScmReplies.page") === null ? 1 : 0, 1, 0);
    own.receive(state({output_message: "reopen failed; output as before", replies: {output_message: 4}}));
    check("  a reply tagged with another number does not show (1 = empty)",
          yes(Q.elements["dev-reply"].textContent === ""), 1, 0);
    Q.elements.shutdown.fire("click");
    await settle();
    const pendingBefore = Q.pending();
    own.drop();
    check("shut down from this page: the header's own connection is not opened again (reconnections scheduled)",
          Q.pending() - pendingBefore, 0, 0);

    // ---- the X-Y window: no replies.js ------------------------------------------------------------------------------
    console.log("the X-Y window");
    const X = makePage({scripts: ["display.js", "settings.js", "header.js"], fetchReply: okReply, pathname: "/xy"});
    X.advance(1000);
    const xo = X.sockets[0];
    xo.open();
    xo.receive(state({input_message: "reopen failed; input as before", replies: {input_message: 12}}));
    check("without replies.js the dialog shows the replies (1 = shown)",
          yes(X.elements["dev-reply"].textContent === "reopen failed; input as before"), 1, 0);

    // ---- the presets (framework_plan.md, Sections 86.8 to 86.16) ----------------------------------------------------
    console.log("the presets");
    const listed = {items: [
        {file: "presets/bench A.json", name: "bench A", note: "E2x2 loop", saved_utc: "2026-12-15T10:00:00Z",
         source: "preset", sections: ["audio_interface", "generator", "lockin"]},
        {file: "snapshots/snap1/preset.json", name: "snapshot snap1", note: "", saved_utc: "2026-12-14T09:00:00Z",
         source: "snapshot", sections: ["lockin"]}]};
    const bench = {format: "soundcard-preset", version: 1, program: "dev+abc1234", saved_utc: "2026-12-15T10:00:00Z",
        name: "bench A", note: "E2x2 loop", sections: {
            lockin: {demods: [{on: true}, {on: false}, {on: true}]},
            audio_interface: {input: {name: "E2x2*"}, output: {name: "E2x2*"}},
            generator: {signals: {"Tone 1": {on: true}, "Tone 2": {on: false}}},
            zzz: {}, "bad key": {}}};
    const reply = (body, ok = true) => ({ok, status: ok ? 200 : 404, json: async () => body, text: async () => body});
    let rWs = null;
    const R = makePage({scripts: ALL, pageSocket: FakeSocket => { rWs = new FakeSocket("ws://page"); rWs.readyState = 1; return rWs; },
                        fetchReply: url => (url === "/api/presets" ? reply(listed)
                            : url === "/api/preset/file/presets/bench%20A.json" ? reply(bench)
                            : reply("no preset there", false))});
    const logged = [];
    R.sandbox.console = {log: t => logged.push(String(t)), warn: () => {}, error: () => {}, info: () => {}};
    const F = R.elements;
    const sectionsText = E => E["pre-sections"].markup || "";
    R.run("ScmReplies").hello({type: "page", id: 5});
    rWs.receive(state({presets: {message: "", level: "ok", loading: false}}));
    check("Download the current settings is a link to /api/preset/current.json (1 = yes)",
          yes(F["pre-download"].tagName === "A" && F["pre-download"].href === "/api/preset/current.json"), 1, 0);
    F["hdr-settings-open"].fire("click");
    await settle();
    check("opening the dialog fetches the list (fetches of /api/presets)",
          R.fetches.filter(f => f.url === "/api/presets").length, 1, 0);
    check(`  the list holds both, the snapshot's marked ("${F["pre-list"].options.map(o => o.text).join(" | ")}"; 1 = yes)`,
          yes(F["pre-list"].options.length === 2 && /^bench A/.test(F["pre-list"].options[0].text) &&
              /^Snapshot: snapshot snap1/.test(F["pre-list"].options[1].text)), 1, 0);
    check("  Load and Delete on for a preset of the presets folder (1 = yes)",
          yes(!F["pre-load"].disabled && !F["pre-delete"].disabled), 1, 0);
    F["pre-list"].value = "snapshots/snap1/preset.json";
    F["pre-list"].fire("change");
    check("  a snapshot's: Load on, Delete off (1 = yes)", yes(!F["pre-load"].disabled && F["pre-delete"].disabled), 1, 0);
    F["pre-list"].value = "presets/bench A.json";
    F["pre-list"].fire("change");

    console.log("Save");
    const sentOf = (from, type) => rWs.sent.slice(from).filter(m => m.type === type);
    let mark = rWs.sent.length;
    F["pre-name"].value = " bench A ";
    F["pre-note"].value = "E2x2 loop";
    F["pre-save"].fire("click");
    let s1 = sentOf(mark, "preset")[0];
    check("Save sends the name, trimmed, and the note, not replacing (1 = yes)",
          yes(s1 && s1.action === "save" && s1.name === "bench A" && s1.note === "E2x2 loop" && s1.replace === false), 1, 0);
    rWs.receive(state({presets: {message: "A preset named bench A exists; save again to replace it, or choose another " +
                                          "name.", level: "warning"}, replies: {"presets.message": 5}}));
    check("  the gateway's warning shows in the caution colour (1 = yes)",
          yes(/exists/.test(F["pre-reply"].textContent) && /status-warning/.test(F["pre-reply"].className)), 1, 0);
    mark = rWs.sent.length;
    F["pre-save"].fire("click");
    s1 = sentOf(mark, "preset")[0];
    check("  Save again replaces (1 = replace true)", yes(s1 && s1.replace === true), 1, 0);
    const before2 = R.fetches.filter(f => f.url === "/api/presets").length;
    rWs.receive(state({presets: {message: "Saved presets/bench A.json.", level: "ok"}, replies: {"presets.message": 5}}));
    await settle();
    check("  Saved: the line says so and the list is fetched again (1 = yes)",
          yes(F["pre-reply"].textContent === "Saved presets/bench A.json." && !/status-/.test(F["pre-reply"].className) &&
              R.fetches.filter(f => f.url === "/api/presets").length === before2 + 1), 1, 0);
    rWs.receive(state({presets: {message: "Saved presets/other.json.", level: "ok"}, replies: {"presets.message": 8}}));
    check("  another page's reply does not show (1 = empty)", yes(F["pre-reply"].textContent === ""), 1, 0);

    console.log("Load");
    F["pre-load"].fire("click");
    await settle();
    const w = F["pre-load-dialog"];
    check("Load fetches the preset by its path, the space escaped (1 = yes)",
          yes(R.fetches.some(f => f.url === "/api/preset/file/presets/bench%20A.json")), 1, 0);
    const boxes = ["audio_interface", "generator", "lockin", "zzz"];
    check("  the load window opens, not as a modal one, with its name, note and program (1 = yes)",
          yes(w.open && /bench A · E2x2 loop · saved 2026-12-15T10:00:00Z · by dev\+abc1234/.test(F["pre-load-about"].textContent)),
          1, 0);
    check("  one ticked box per section in the program's order, the unknown one too, none for a key no id takes (1 = yes)",
          yes(boxes.every(k => F["pre-sec-" + k] && F["pre-sec-" + k].checked) && !/bad key/.test(sectionsText(F)) &&
              /Audio interface[\s\S]*Generator[\s\S]*Lock-in[\s\S]*zzz/.test(sectionsText(F))), 1, 0);
    check("  the Generator's Start the outputs as saved, ticked (1 = yes)", yes(F["pre-start"] && F["pre-start"].checked), 1, 0);
    check("  the summaries: the devices, the rows playing, the demodulators on (1 = yes)",
          yes(/E2x2\*, E2x2\*/.test(sectionsText(F)) && /2 rows, 1 on/.test(sectionsText(F)) &&
              /2 demodulators on/.test(sectionsText(F))), 1, 0);
    F["pre-sec-generator"].checked = false;
    F["pre-sec-generator"].fire("change");
    check("  the Generator unticked turns its Start box off (1 = off)", yes(F["pre-start"].disabled), 1, 0);
    F["pre-sec-generator"].checked = true;
    F["pre-sec-generator"].fire("change");
    F["pre-sec-lockin"].checked = false;
    F["pre-start"].checked = false;
    mark = rWs.sent.length;
    F["pre-go"].fire("click");
    let ld = sentOf(mark, "preset")[0];
    check("  Load sends the file, the ticked sections and the Start box (1 = yes)",
          yes(ld && ld.action === "load" && ld.file === "presets/bench A.json" && !ld.preset &&
              JSON.stringify(ld.sections) === '["audio_interface","generator","zzz"]' && ld.start_outputs === false), 1, 0);
    check("  the window says it is loading, its Load off (1 = yes)",
          yes(F["pre-load-line"].textContent === "Loading…" && F["pre-go"].disabled), 1, 0);
    rWs.receive(state({presets: {message: "Loading presets/bench A.json: Audio interface…", level: "ok", loading: true},
                       replies: {"presets.message": 5}}));
    check("  the step under way shows in the window (1 = yes)",
          yes(F["pre-load-line"].textContent === "Loading presets/bench A.json: Audio interface…"), 1, 0);
    rWs.receive(state({presets: {message: "A preset is loading; wait until it ends.", level: "error"},
                       replies: {"presets.message": 5}}));
    check("a load refused shows in the window, its Load on again (1 = yes)",
          yes(/A preset is loading/.test(F["pre-load-line"].textContent) && !F["pre-go"].disabled), 1, 0);
    boxes.forEach(k => { F["pre-sec-" + k].checked = false; });
    mark = rWs.sent.length;
    F["pre-go"].fire("click");
    check("  nothing ticked: nothing sent, the window says so (1 = yes)",
          yes(sentOf(mark, "preset").length === 0 && /Tick at least one/.test(F["pre-load-line"].textContent)), 1, 0);

    console.log("the report");
    rWs.receive(JSON.stringify({type: "preset_report", name: "presets/bench A.json", skipped: 1, notes: 1, lines: [
        {section: "audio_interface", kind: "set", text: "Audio interface: the input E2x2 found by the pattern"},
        {section: "audio_interface", kind: "note", text: "Audio interface: the input name \"E2x2*\" also matches <B>"},
        {section: "zzz", kind: "skipped", text: "Section zzz skipped: this program has no such section."}]}));
    const rep = F["pre-report"];
    check("the report the header passes on opens the report window and shuts the load window (1 = yes)",
          yes(rep.open && !w.open), 1, 0);
    check(`  its title counts the skipped ("${F["pre-report-title"].textContent}"; 1 = yes)`,
          yes(F["pre-report-title"].textContent === "Loaded presets/bench A.json: 1 skipped"), 1, 0);
    const html = F["pre-report-list"].html || "";
    check("  each line listed, the skipped one marked and in the caution colour, the text escaped (1 = yes)",
          yes((html.match(/<p/g) || []).length === 3 && /class="status-warning">Skipped: Section zzz/.test(html) &&
              /Note: Audio interface/.test(html) && /&lt;B&gt;/.test(html) && !/<B>/.test(html)), 1, 0);
    check("  every line written in the browser's console (lines)",
          logged.filter(t => t.startsWith('preset "presets/bench A.json"')).length, 3, 0);
    R.docEvent("keydown", {key: "Escape"});
    check("  Escape shuts it (1 = shut)", yes(!rep.open), 1, 0);

    console.log("From a file");
    F["pre-file-open"].fire("click");
    check("From a file opens the file picker (clicks)", F["pre-file"].clicks, 1, 0);
    const inline = Object.assign({}, bench, {name: "from disk", sections: {meters: {panels: [{}, {}]}}});
    F["pre-file"].files = [{text: async () => JSON.stringify(inline)}];
    F["pre-file"].fire("change");
    await settle();
    check("  a preset file opens the load window with its sections (1 = yes)",
          yes(w.open && F["pre-sec-meters"] && F["pre-sec-meters"].checked && !F["pre-sec-generator"] && !F["pre-start"]),
          1, 0);
    mark = rWs.sent.length;
    F["pre-go"].fire("click");
    ld = sentOf(mark, "preset")[0];
    check("  Load sends the preset itself, not a file (1 = yes)",
          yes(ld && ld.preset && ld.preset.name === "from disk" && !ld.file &&
              JSON.stringify(ld.sections) === '["meters"]' && ld.start_outputs === true), 1, 0);
    F["pre-load-close"].fire("click");
    F["pre-file"].files = [{text: async () => JSON.stringify({format: "something else"})}];
    F["pre-file"].fire("change");
    await settle();
    check("  another file: not opened, the line says why (1 = yes)",
          yes(!w.open && /Not opened: the file is not a preset/.test(F["pre-reply"].textContent) &&
              /status-error/.test(F["pre-reply"].className)), 1, 0);

    console.log("Delete");
    mark = rWs.sent.length;
    F["pre-delete"].fire("click");
    const del = sentOf(mark, "preset")[0];
    check("Delete asks first, then sends the file (1 = yes)",
          yes(R.confirms.some(t => /Delete presets\/bench A\.json/.test(t)) && del && del.action === "delete" &&
              del.file === "presets/bench A.json"), 1, 0);

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();
