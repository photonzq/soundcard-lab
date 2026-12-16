// Runs the header's Settings dialog (web/settings.js) together with the header (web/header.js), the display settings
// (web/display.js) and the replies' rule (web/replies.js) in Node against a stand-in for the page's document, the
// WebSocket, fetch and the timers, as every page loads them (interfaces.md, Section 9.7; framework_plan.md, Section 78).
// It checks that every page loads settings.js after display.js and before its own scripts and that no page keeps the
// old rate script; the gear in the header and the dialog's three sections; the gear, Close and Escape opening and
// shutting the dialog; the display settings reaching display.js; the header's part: the dialog's requests sent on the
// page's connection, or on the header's own where the page registers none, its replies read with the page's number or
// with the header's own connection's number (every reply on the X-Y window, which has no replies.js), every state
// reaching it, its lists off while the connection is lost; and Shut down telling the header, whose own connection then
// stays closed. The dialog's lists and requests themselves are checked with the main page in page_logic_check.js. No
// browser is used.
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
    const scripts = [...fs.readFileSync(path.join(WEB, page), "utf8").matchAll(/<script src="\/static\/([\w.]+)"><\/script>/g)]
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
            options: [], dataset: {}, style: {}, attrs: {}, open: false,
            setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; },
            addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
            fire(t, ev) { for (const fn of listeners[t] || []) fn(Object.assign({target: el}, ev || {})); },
            add(o) { this.options.push(o); if (this.options.length === 1) this.value = o.value; },
            insertAdjacentHTML(where, text) { parse(text); this.inserted = (this.inserted || []).concat(where); },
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
        Object.defineProperty(el, "innerHTML", {set(v) { if (v === "") this.options = []; }, get() { return ""; }});
        return el;
    }
    const attrs = text => Object.fromEntries([...text.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]]));
    function parse(text) {
        for (const m of text.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
            const a = attrs(m[1]);
            const opts = [...m[2].matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)</g)]
                .map(o => ({value: o[1], text: o[3], title: attrs(o[2]).title || ""}));
            elements[a.id] = node(a.id, {tagName: "SELECT", options: opts, value: opts.length ? opts[0].value : ""});
        }
        for (const m of text.matchAll(/<(\w+)\b([^>]*\bid="([\w-]+)"[^>]*)>/g)) {
            if (elements[m[3]]) continue;
            const a = attrs(m[2]);
            elements[m[3]] = node(m[3], {tagName: m[1].toUpperCase(), type: a.type || "", title: a.title || "",
                                         ariaLabel: a["aria-label"] || "", disabled: /\bdisabled\b/.test(m[2])});
        }
        for (const m of text.matchAll(/<h3>([^<]*)/g)) headings.push(m[1]);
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
        fetch: (url, options) => { fetches.push({url, options}); return Promise.resolve(opts.fetchReply()); },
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
                 "in-reopen", "out-reopen", "dev-reply", "dev-refresh-note", "hdr-redraw", "hdr-lowpower", "shutdown",
                 "shutdown-msg", "hdr-settings-close", "set-audio-about", "hdr-display-about", "set-engine-about"];
    const missing = ids.filter(id => !E[id]);
    check(`the dialog's elements are there${missing.length ? " (missing " + missing.join(", ") + ")" : ""} (missing)`,
          missing.length, 0, 0);
    check(`its sections in order: ${P.headings.join(", ")} (1 = Audio interface, Display, Engine)`,
          yes(P.headings.join("|") === "Audio interface|Display|Engine"), 1, 0);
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

    console.log("the header's part, with the page's connection");
    P.run("ScmReplies").hello({type: "page", id: 7});  // the page's own script takes its page message (replies.js)
    pageWs.receive(state());
    check("a state on the page's connection reaches the dialog: the input list filled, the device in use (1 = yes)",
          yes(E["in-device"].options.length === 1 && E["in-device"].value === "{usb}"), 1, 0);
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
    check("asked first, then one POST to /shutdown (1 = yes)",
          yes(P.confirms.some(t => /Shut down the instrument\?/.test(t)) && P.fetches.length === 1 &&
              P.fetches[0].url === "/shutdown" && P.fetches[0].options.method === "POST"), 1, 0);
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

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exit(failed.length ? 1 : 0);
})();
