// Runs web/save.js, the Snapshot buttons' script that every page with a Snapshot button loads, in Node against a
// stand-in for the document and for the gateway's answer to POST /api/snapshot, and checks the reply line
// (ui_audit.md, MTR-3 and SHR-5): one line on every page (the stylesheet's rule), the full answer as its title, the
// visible text "Took <name>." for a snapshot taken, a refusal in full and in the error colour, the line's other classes
// kept, and the line not cleared after a time. No browser and no gateway are used.
//
//     node frontend/checks/save_snapshot_check.js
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

// ---- stand-ins: a button, the reply line, the gateway's answer --------------------------------------------------------
function element(className) {
    const listeners = {};
    const el = {className, textContent: "", title: "", disabled: false,
        addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
        fire(t) { return Promise.all((listeners[t] || []).map(fn => fn({}))); }};
    el.classList = {
        list: () => el.className.split(/\s+/).filter(Boolean),
        toggle(c, on) {
            const has = this.list().includes(c), want = on === undefined ? !has : Boolean(on);
            el.className = want ? [...new Set([...this.list(), c])].join(" ") : this.list().filter(x => x !== c).join(" ");
            return want;
        },
        contains(c) { return this.list().includes(c); },
    };
    return el;
}
const button = element(""), line = element("small");
let answer = null, timers = [], cleared = 0;  // the timers save.js starts: [function, ms], kept to be fired here
const sandbox = {
    console, String, Boolean, Promise,
    document: {
        querySelectorAll: sel => (sel === "[data-snapshot]" ? [button] : []),
        querySelector: sel => (sel === "[data-snapshot-msg]" ? line : null),
    },
    fetch: async () => {
        if (answer instanceof Error) throw answer;
        return {json: async () => answer};
    },
    setTimeout: (fn, ms) => { timers.push([fn, ms]); return timers.length; },
    clearTimeout: () => { cleared++; },
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(WEB, "save.js"), "utf8"), sandbox, {filename: "save.js"});

(async () => {
    console.log("the reply line");
    const TAKEN = "Took snap-20261210-162038 (fra, fra_gated, fra_impulse, lockin, meters, out_spectrum), saved to " +
        "C:/data/snapshots/snap-20261210-162038.";
    answer = {message: TAKEN, level: "ok"};
    await button.fire("click");
    check(`a snapshot taken and saved: the line reads its name alone ("${line.textContent}"; 1 = yes)`,
          yes(line.textContent === "Took snap-20261210-162038."), 1, 0);
    check("  the full answer, with the traces and the folder, is its title (1 = yes)", yes(line.title === TAKEN), 1, 0);
    check("  not in the error colour, its class small kept (1 = yes)",
          yes(line.className === "small" && !line.classList.contains("status-error")), 1, 0);
    check("  the button usable again (1 = enabled)", yes(!button.disabled), 1, 0);
    check("  one timer started to clear the line (timers)", timers.length, 1, 0);
    check("  after 5 s (ms)", timers.length ? timers[0][1] : NaN, 5000, 0);
    timers[0][0]();
    check("  when it fires, the line and its title are empty and keep their class (1 = yes)",
          yes(line.textContent === "" && line.title === "" && line.className === "small"), 1, 0);
    timers = [];

    answer = {message: "Took snap-20261210-162100 (meters).", level: "ok"};
    await button.fire("click");
    check(`a snapshot taken, not saved: its name alone ("${line.textContent}"; 1 = yes)`,
          yes(line.textContent === "Took snap-20261210-162100." && line.title === answer.message), 1, 0);

    const clearedBefore = cleared;
    answer = {message: "Nothing to take: no trace has arrived yet.", level: "error"};
    timers = [];
    await button.fire("click");
    check("a refusal: no timer, it stays until the next snapshot (timers)", timers.length, 0, 0);
    check("  a new snapshot cancels a clear still pending (clearTimeout calls)", cleared - clearedBefore, 1, 0);
    check("a refusal: the whole answer, in the error colour, the title the same (1 = yes)",
          yes(line.textContent === answer.message && line.title === answer.message &&
              line.classList.contains("status-error") && line.classList.contains("small")), 1, 0);

    answer = {message: "Took snap-20261210-162200 (meters).", level: "ok"};
    await button.fire("click");
    check("a snapshot taken after a refusal: the error colour goes (1 = yes)",
          yes(!line.classList.contains("status-error") && line.textContent === "Took snap-20261210-162200."), 1, 0);

    answer = new Error("refused");
    await button.fire("click");
    check("no gateway: 'The gateway is not reachable.' in the error colour (1 = yes)",
          yes(line.textContent === "The gateway is not reachable." && line.classList.contains("status-error")), 1, 0);

    check("shortText: an answer that does not start 'Took <name> (' is left as it is (1 = yes)",
          yes(vm.runInContext("ScmSnapshot.shortText('Took snapshot 3.', 'ok')", sandbox) === "Took snapshot 3."), 1, 0);

    console.log("the stylesheet's rule and the pages");
    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
    const rule = (/\n\[data-snapshot-msg\]\s*\{([^}]*)\}/.exec(css) || [])[1] || "";
    check("[data-snapshot-msg]: one line, cut with an ellipsis, 16 px also when empty (1 = yes)",
          yes(/white-space:\s*nowrap/.test(rule) && /overflow:\s*hidden/.test(rule) &&
              /text-overflow:\s*ellipsis/.test(rule) && /min-height:\s*16px/.test(rule)), 1, 0);
    for (const page of fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort()) {
        const html = fs.readFileSync(path.join(WEB, page), "utf8");
        if (!html.includes("data-snapshot ") && !html.includes("data-snapshot>")) continue;
        const lines = [...html.matchAll(/<\w+\b([^>]*\bdata-snapshot-msg\b[^>]*)>/g)].map(m => m[1]);
        check(`${page}: one reply line, not hidden by the attribute, save.js loaded (1 = yes)`,
              yes(lines.length === 1 && !/\shidden\b/.test(lines[0]) && html.includes("/static/save.js")), 1, 0);
    }

    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
    process.exitCode = failed.length ? 1 : 0;
})();
