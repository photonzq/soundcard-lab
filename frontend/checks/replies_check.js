// Checks web/replies.js, the pages' shared rule of replies by origin (interfaces.md, Section 8.3; ui_audit.md, decision
// 4), in Node: ScmReplies.hello takes the gateway's page message; ScmReplies.mine(state, path) says whether a reply
// stored in a state message is shown on this page: yes for a state without replies, yes for a reply whose path the
// replies do not tag (the gateway's own, shown on every page that shows its panel), yes when they name this
// connection's number for the path; no for a reply tagged with another page's number or with -2 (a request that came
// over an HTTP route, which names no page), and no for a tagged reply before the page message; a panel with a
// connection of its own (ScmReplies.connection) keeps a number of its own. Then, from the markup and the scripts of the
// ten pages: each page loads replies.js once, before its own scripts and before header.js; every page script takes its
// connection's page message; header.js never takes it into the page's tracker, only its own connection's into a tracker
// of its own, for the Settings dialog's replies (settings.js). No browser, gateway or engine is used.
//
//     node frontend/checks/replies_check.js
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

// ---- the rule ------------------------------------------------------------------------------------------------------
console.log("ScmReplies");
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(WEB, "replies.js"), "utf8"), sandbox, {filename: "replies.js"});
const R = sandbox.ScmReplies;
const tagged = (path, n) => ({type: "state", tone: {message: "refused: no output stream"}, replies: {[path]: n}});
const untagged = {type: "state", tone: {message: "refused: no output stream"}};
check("before the page message: its number is null (1 = yes)", yes(R.page === null), 1, 0);
check("before the page message: a state without replies is shown (1 = mine)", yes(R.mine(untagged, "tone.message")), 1, 0);
check("before the page message: a tagged reply is not this page's (0 = not mine)", yes(R.mine(tagged("tone.message", 3),
      "tone.message")), 0, 0);
check("before the page message: an untagged reply of a tagging state, the gateway's own, is shown (1 = mine)",
      yes(R.mine({type: "state", replies: {}}, "tone.message")), 1, 0);
R.hello({type: "page", id: 3});
check("the page message {type: page, id: 3}: this connection's number", R.page, 3, 0);
check("a reply tagged 3 for its path is mine (1 = mine)", yes(R.mine(tagged("tone.message", 3), "tone.message")), 1, 0);
check("a reply tagged 4, another page's, is not (0)", yes(R.mine(tagged("tone.message", 4), "tone.message")), 0, 0);
check("a tag for another path does not tag this one: the reply is the gateway's own, shown (1)",
      yes(R.mine(tagged("sources.2.message", 4), "tone.message")), 1, 0);
check("a list element's path, its index from 0 (1 = mine)",
      yes(R.mine(tagged("sources.2.message", 3), "sources.2.message")), 1, 0);
check("a tagging state without a tag for the path, a reply the gateway made on its own: shown (1)",
      yes(R.mine({type: "state", replies: {}}, "tone.message")), 1, 0);
check("a reply tagged -2, a request over an HTTP route (the Snapshot button's POST /api/snapshot): not shown (0)",
      yes(R.mine(tagged("files.message", -2), "files.message")), 0, 0);
check("a state without replies, a gateway that does not tag: shown as before (1 = mine)",
      yes(R.mine(untagged, "tone.message")), 1, 0);
check("replies null, read as absent (1 = mine)", yes(R.mine({type: "state", replies: null}, "tone.message")), 1, 0);
check("no state at all (1 = mine, as a state without replies)", yes(R.mine(null, "tone.message")), 1, 0);
check("the number compared strictly: the text \"3\" is not 3 (0)", yes(R.mine(tagged("tone.message", "3"), "tone.message")),
      0, 0);
R.hello({type: "page", id: 7});
check("a connection made again: the new page message's number", R.page, 7, 0);
check("  the old number's replies are no longer mine (0)", yes(R.mine(tagged("tone.message", 3), "tone.message")), 0, 0);
check("  the new number's are (1)", yes(R.mine(tagged("tone.message", 7), "tone.message")), 1, 0);
check("the number 0 is a number like any other (1 = mine after hello with id 0)",
      yes((R.hello({type: "page", id: 0}), R.mine(tagged("tone.message", 0), "tone.message"))), 1, 0);
R.hello({type: "page"});
check("a page message without a number: none kept (1 = null)", yes(R.page === null), 1, 0);
check("  and a tagged reply is then not mine (0)", yes(R.mine(tagged("tone.message", 0), "tone.message")), 0, 0);
R.hello({type: "page", id: 7});
const P = R.connection();
check("a panel's own connection starts without a number (1 = null)", yes(P.page === null), 1, 0);
P.hello({type: "page", id: 21});
check("the panel's page message gives it its own number", P.page, 21, 0);
check("  the page's number is unchanged", R.page, 7, 0);
check("  the panel's reply tagged 21 is the panel's (1)", yes(P.mine(tagged("record.message", 21), "record.message")), 1, 0);
check("  and not the page's (0)", yes(R.mine(tagged("record.message", 21), "record.message")), 0, 0);
check("  the panel shows a state without replies as before (1)", yes(P.mine(untagged, "record.message")), 1, 0);

// ---- the pages -----------------------------------------------------------------------------------------------------
console.log("the ten pages, the X–Y window, the 3D waterfall and the zoom spectrum");
const pages = fs.readdirSync(WEB).filter(f => f.endsWith(".html")).sort();
check("pages in web/ (eleven and the three windows)", pages.length, 14, 0);
// The X-Y window and the 3D waterfall (interfaces.md, Sections 33 and 35) have no connection to the gateway of their
// own: the main page hands them its traces, pictures and spectrogram rows, and the header keeps its own connection,
// which never takes a page message. So they load no replies.js, and their scripts open no WebSocket.
const NO_CONNECTION = {"xy.html": "xy.js", "waterfall.html": "waterfall.js"};
for (const [page, script] of Object.entries(NO_CONNECTION)) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8"), js = fs.readFileSync(path.join(WEB, script), "utf8");
    check(`${page}: no connection of its own (${script} opens no WebSocket) and no replies.js (1 = yes)`,
          yes(!/new WebSocket\(/.test(js) && !html.includes("/static/replies.js")), 1, 0);
}
// each page's own scripts: those after replies.js other than the shared ones
const SHARED = new Set(["display.js", "settings.js", "colormaps.js", "plot.js", "units.js", "save.js", "header.js",
                         "replies.js", "theme_boot.js"]);
for (const page of pages.filter(p => !NO_CONNECTION[p])) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    const scripts = [...html.matchAll(/<script src="\/static\/([\w.]+)"><\/script>/g)].map(m => m[1]);
    const at = scripts.indexOf("replies.js");
    const own = scripts.filter(s => !SHARED.has(s));
    const before = at >= 0 && own.every(s => scripts.indexOf(s) > at) && scripts.indexOf("header.js") > at &&
        (scripts.indexOf("plot.js") < 0 || scripts.indexOf("plot.js") < at);
    check(`${page}: replies.js once, after plot.js where it loads, before ${own.join(", ")} and header.js (1 = yes)`,
          yes(scripts.filter(s => s === "replies.js").length === 1 && before), 1, 0);
}
// every script that keeps a connection of a page takes its page message; the header's connection does not
const TAKES = {"app.js": "ScmReplies.hello(m)", "generator.js": "ScmReplies.hello(m)", "lockin.js": "ScmReplies.hello(m)",
               "fra.js": "ScmReplies.hello(m)", "sweeps.js": "ScmReplies.hello(m)", "impedance.js": "ScmReplies.hello(m)",
               "meters.js": "ScmReplies.hello(m)", "files.js": "ScmReplies.hello(m)", "filters.js": "ScmReplies.hello(m)",
               "calibration.js": "ScmReplies.hello(m)", "record.js": "replies.hello(m)",
               // the zoom spectrum window has a connection of its own (interfaces.md, Section 40.5)
               "zoomspectrum.js": "ScmReplies.hello(m)",
               "correlation.js": "ScmReplies.hello(m)"};
for (const [file, call] of Object.entries(TAKES)) {
    const src = fs.readFileSync(path.join(WEB, file), "utf8");
    check(`${file}: takes its connection's page message (1 = yes)`,
          yes(/m\.type === "page"/.test(src) && src.includes(call)), 1, 0);
}
const scriptsWithSocket = fs.readdirSync(WEB).filter(f => f.endsWith(".js") &&
    /new WebSocket\(/.test(fs.readFileSync(path.join(WEB, f), "utf8"))).sort();
check(`every script with a connection of its own is listed above or is header.js (${scriptsWithSocket.join(", ")})`,
      scriptsWithSocket.filter(f => !(f in TAKES) && f !== "header.js").length, 0, 0);
const header = fs.readFileSync(path.join(WEB, "header.js"), "utf8");
check("header.js never gives a page message to the page's tracker, so the page's number stays the page's (1 = yes)",
      yes(!/ScmReplies\.hello|m\.type === "page"/.test(header)), 1, 0);
check("  its own connection's page message goes to a tracker of its own, for the Settings dialog (1 = yes)",
      yes(/const ownReplies = globalThis\.ScmReplies\?\.connection\?\.\(\)/.test(header) &&
          /ownReplies\?\.hello\(/.test(header)), 1, 0);
check("record.js keeps a tracker of its own (1 = yes)",
      yes(fs.readFileSync(path.join(WEB, "record.js"), "utf8").includes("ScmReplies.connection()")), 1, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
