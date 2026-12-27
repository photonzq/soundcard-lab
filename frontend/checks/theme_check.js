// Plain checks of the pages' light and dark theme (framework_plan.md, Section 165.7; interfaces.md, Section 9): the head
// script theme_boot.js and the choice it takes from the display settings, display.js passing a choice on, and the dark
// values of style.css against the plan's Table 388. Each check prints its value, the reference, the error and the
// tolerance.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const WEB = path.join(__dirname, "..", "web");
let failures = 0;
function check(name, value, reference, tolerance) {
    const ok = typeof reference === "string" ? value === reference : Math.abs(value - reference) <= tolerance;
    if (!ok) failures++;
    const err = typeof reference === "string" ? (ok ? "0" : "differs") : String(value - reference);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${JSON.stringify(value)}, reference ${JSON.stringify(reference)}, ` +
                `error ${err}, tolerance ${tolerance}`);
}

// A page with storage, a media query whose answer the check sets, and a root element with a dataset.
function page(stored, systemDark) {
    const query = {matches: systemDark, listeners: [], addEventListener(type, fn) { this.listeners.push(fn); }};
    const events = [];
    const root = {dataset: {}};
    const sandbox = {
        localStorage: {getItem: k => (k === "scm-display" ? stored : null), setItem(k, v) { stored = v; }},
        matchMedia: () => query,
        document: {documentElement: root, dispatchEvent: e => events.push(e.type), addEventListener() {}},
        Event: class { constructor(type) { this.type = type; } },
        requestAnimationFrame: () => 0, setTimeout, clearTimeout, console,
    };
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(fs.readFileSync(path.join(WEB, "theme_boot.js"), "utf8"), sandbox, {filename: "theme_boot.js"});
    return {sandbox, query, root, events};
}

console.log("theme_boot.js: the choice kept by the browser, applied before the first paint");
{
    const p = page(JSON.stringify({theme: "dark"}), false);
    check("Dark on a light system: the page is dark", p.root.dataset.theme, "dark", 0);
    check("  one theme event", p.events.length, 1, 0);
}
{
    const p = page(JSON.stringify({theme: "light"}), true);
    check("Light on a dark system: the page is light", p.root.dataset.theme, "light", 0);
}
{
    const p = page(JSON.stringify({theme: "system"}), true);
    check("System on a dark system: the page is dark", p.root.dataset.theme, "dark", 0);
    p.query.matches = false;
    for (const fn of p.query.listeners) fn();
    check("  the system turns light: the page follows", p.root.dataset.theme, "light", 0);
    check("  and raises the theme event again", p.events.length, 2, 0);
    p.sandbox.ScmTheme.set("dark");
    check("  a choice of Dark from the gear: the page is dark", p.root.dataset.theme, "dark", 0);
    p.query.matches = true;
    for (const fn of p.query.listeners) fn();
    check("  the system's change no longer moves it (events)", p.events.length, 3, 0);
}
{
    const p = page("{not json", false);
    check("unreadable storage: System, so the system's light", p.root.dataset.theme, "light", 0);
    check("  ScmTheme.choice", p.sandbox.ScmTheme.choice, "system", 0);
}
{
    const p = page(JSON.stringify({theme: "purple"}), true);
    check("an unknown choice: System, so the system's dark", p.root.dataset.theme, "dark", 0);
}

console.log("display.js: the theme kept with the display settings and passed to theme_boot.js");
{
    const p = page(JSON.stringify({theme: "light", redraw: 20}), false);
    vm.runInContext(fs.readFileSync(path.join(WEB, "display.js"), "utf8"), p.sandbox, {filename: "display.js"});
    const D = p.sandbox.ScmDisplay;
    check("the stored choice read", D.settings.theme, "light", 0);
    check("  the other settings kept beside it", D.settings.redraw, 20, 0);
    D.set({theme: "dark"});
    check("set({theme: 'dark'}) darkens the page", p.root.dataset.theme, "dark", 0);
    check("  and is stored", JSON.parse(p.sandbox.localStorage.getItem("scm-display")).theme, "dark", 0);
    D.set({redraw: 30});
    check("another setting keeps the theme in storage",
          JSON.parse(p.sandbox.localStorage.getItem("scm-display")).theme, "dark", 0);
    D.set({theme: "nonsense"});
    check("an unknown choice is stored as System", D.settings.theme, "system", 0);
    check("  which follows the light system", p.root.dataset.theme, "light", 0);
}

console.log("style.css: the dark values (framework_plan.md, Table 388)");
{
    const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
    const block = sel => {
        const at = css.indexOf(sel);
        return at < 0 ? "" : css.slice(at, css.indexOf("}", at));
    };
    const vars = text => Object.fromEntries([...text.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map(m => [m[1], m[2].trim()]));
    const light = vars(block(":root {")), dark = vars(block(':root[data-theme="dark"] {'));
    const missing = Object.keys(dark).filter(k => !(k in light));
    check("every variable of the dark block is one of the light theme's (missing)", missing.join(" "), "", 0);
    const TABLE_388 = {
        "--page": "#202020", "--panel": "#FFFFFF0D", "--panel-stroke": "#00000019", "--plot": "#2C2C2C",
        "--grid": "#FFFFFF15", "--zero": "#FFFFFF24", "--frame": "#FFFFFF18", "--axis-stroke": "#FFFFFF8B",
        "--text": "#FFFFFF", "--text2": "#FFFFFFC5", "--text-disabled": "#FFFFFF5D", "--ok": "#6CCB5F",
        "--warning": "#FCE100", "--error": "#FF99A4", "--accent-fill": "var(--accent-light2, #479EF5)",
        "--accent-text": "var(--accent-light3, #479EF5)", "--button-fill-rest": "#FFFFFF0F",
        "--button-stroke-rest": "#FFFFFF8B", "--button-fill-disabled": "#FFFFFF0B",
        "--button-stroke-disabled": "#FFFFFF12", "--surface-stroke": "#75757566", "--shade": "white",
    };
    for (const [k, v] of Object.entries(TABLE_388)) check(`dark ${k}`, dark[k], v, 0);
    for (const k of ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"])
        check(`the trace colour ${k} stays (not redefined in the dark)`, k in dark ? "redefined" : "kept", "kept", 0);
    check("color-scheme: dark in the dark block", /color-scheme:\s*dark/.test(block(':root[data-theme="dark"] {')) ? 1 : 0,
          1, 0);
    const shade = (css.match(/var\(--accent-dark[12]/g) || []).length;
    check("the accent's shade names appear only in the two role definitions", shade, 2, 0);
}

console.log("the pages: theme_boot.js in each head");
for (const f of fs.readdirSync(WEB).filter(n => n.endsWith(".html")).sort()) {
    const html = fs.readFileSync(path.join(WEB, f), "utf8");
    const head = html.slice(0, html.indexOf("</head>"));
    check(`${f}: theme_boot.js in the head, after the stylesheets`,
          head.includes('<script src="/static/theme_boot.js"></script>') &&
          head.lastIndexOf("stylesheet") < head.indexOf("theme_boot.js") ? 1 : 0, 1, 0);
}

console.log(failures ? `${failures} checks failed` : "all checks passed");
process.exitCode = failures ? 1 : 0;
